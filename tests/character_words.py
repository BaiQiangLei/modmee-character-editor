"""What the character tools say when something of the player's is not as they need it (pack.py by hand and from F5).

Until 0.42.6 these ended in a traceback, in the name of a file alone, or in words like "invalid or ambiguous joint override".
Made-up model and rig files only; pack.py runs as its own program, as a player starts it.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import _garment_fixtures as f
from _browser_character import textured

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT/'tools/characters/pack.py'
ENV = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
wrong = []


def said(program, *args):
    """What it printed, and the reason it ended with."""
    p = subprocess.run([sys.executable, *map(str, program), *map(str, args)], capture_output=True, text=True, env=ENV, timeout=170)
    reasons = [line for line in p.stderr.splitlines() if line.startswith('Import failed - ')]
    if p.returncode == 0 or 'Traceback' in p.stderr or len(reasons) != 1:
        return f'(exit {p.returncode}, no reason: {" ".join(p.stderr.split())[-160:]})'
    return reasons[0].removeprefix('Import failed - ')


def expect(case, got, *words, f5=False):
    # F5 shows 180 characters and no message that could hold a path.
    good = all(w in got for w in words) and not (f5 and (len(got) > 180 or '/' in got or '\\' in got))
    print('  %-34s %s %s' % (case, 'ok ' if good else 'BAD', got[:230]))
    if not good:
        wrong.append(case)


with tempfile.TemporaryDirectory(prefix='modmee-words-') as tmp:
    tmp = Path(tmp)
    # No packages at all (-S leaves them out), by hand and from F5.
    bare = ['-S', '-IB', PACK]
    expect('no packages, by hand', said(bare, tmp/'hero.glb', '--rig', tmp), 'has no NumPy, SciPy, Pillow', '-m pip install', '-m venv')
    expect('no packages, from F5', said(bare, tmp/'hero.glb', '--rig', tmp, '--browser-job', tmp), 'MODMEE_MODEL_PYTHON has no NumPy, SciPy, Pillow',
           'user folder do not count', f5=True)

    rig, pins = tmp/'rig', {}
    rig.mkdir()
    for name, (buf, v) in {**f.body_files(2, True), **f.carrier_files()}.items():
        if name.startswith('gilet'):
            buf, v = textured(buf, v)
        (rig/(name+'.zdd')).write_bytes(buf)
        pins[name] = (v, hashlib.sha256(buf).hexdigest().upper())
    # The same program with the checksums of the made-up rig files (tests/_browser_character.py does it the same way).
    here = tmp/'pinned.py'
    here.write_text(f'import runpy, sys\nsys.path.insert(0, {str(PACK.parent)!r})\nfrom gta6imp import autofit\n'
                    f'autofit.REFERENCES = {pins!r}\nrunpy.run_path({str(PACK)!r}, run_name="__main__")\n')
    pinned = ['-B', here]
    model = tmp/'hero.glb'
    model.write_bytes(f.rigged_shirt_glb(full=True))
    raw = model.read_bytes()
    doc = json.loads(raw[20:20+struct.unpack_from('<I', raw, 12)[0]])
    check = [model, '--rig', rig, '--check']

    # The check is through without character.bin, the import would stop: the check says so.
    p = subprocess.run([sys.executable, *map(str, pinned), *map(str, check)], capture_output=True, text=True, env=ENV, timeout=170)
    expect('a check without character.bin', p.stdout.strip().splitlines()[-1] if p.returncode == 0 else p.stderr[-160:], 'no character.bin',
           'unpack their whole download')

    joints = [doc['nodes'][i]['name'] for i in doc['skins'][0]['joints']]
    assert 'root' not in joints
    expect('a joint the model has not', said(pinned, *check, '--joint', 'root=Hips'), 'no joint named root', *joints[:3])
    material = doc['materials'][0]['name']
    expect('a colour for no material', said(pinned, *check, '--set', '7=FFFFFF'), 'no material 7', material)
    picture = tmp/'blue.png'
    picture.write_bytes(f.png(4, 4, bytes([0, 0, 255, 255])*16))
    expect('a picture for no material', said(pinned, *check, '--texture', f'7={picture}'), 'no material 7', material)

    empty = tmp/'empty rig'
    empty.mkdir()
    expect('no body files, by hand', said([PACK], model, '--rig', empty, '--check'), 'Modmee reads all six files out of your game', 'vicerpf.exe', 'Game files')
    expect('body files of another version', said([PACK], model, '--rig', rig, '--check'), 'game version 1.0.2.1')

    game = tmp/'game'
    (game/'plugins').mkdir(parents=True)
    place = [model, '--rig', rig, '--plugins']
    expect('no Modmee in the folder', said(pinned, *place, game), 'no modmee.asi', 'plugins folder')
    (game/'plugins/modmee.asi').write_bytes(b'inert fixture')
    (game/'plugins/modmee_core').mkdir()  # (the source has no character.bin of its own; this is the place of an older Modmee)
    (game/'plugins/modmee_core/character.bin').write_bytes(b'inert fixture')
    expect('the folder above', said(pinned, *place, game), 'one folder deeper')
    expect('refresh in the folder above', said(pinned, '--refresh-slot', '2', '--plugins', game), 'one folder deeper')
    expect('refresh an empty slot', said(pinned, '--refresh-slot', '2', '--plugins', game/'plugins'), 'Slot 2 is empty')
    expect('select an empty slot', said(pinned, '--select', '2', '--plugins', game/'plugins'), 'Slot 2 is empty')

if not wrong:
    # Every name and every number of missing packages fits F5's line.
    # (The fixtures loaded the clothing tools' gta6imp; here it is the character tools' one.)
    sys.path[:] = [str(PACK.parent), *(p for p in sys.path if not p.endswith('tools/clothing/app'))]
    for name in [n for n in sys.modules if n.split('.')[0] == 'gta6imp']:
        del sys.modules[name]
    import needs
    from gta6imp import autofit
    for name in autofit.REFERENCES:
        for text in (autofit.absent(name, True), autofit.other_version(name)):
            assert len(text) <= 180 and '/' not in text and '\\' not in text, text
    packages = needs.PACKAGES
    for n in (1, 2, 3):
        needs.PACKAGES = tuple((f'modmee_nowhere_{i}', name) for i, (_, name) in enumerate(packages[-n:]))
        assert len(needs.wrong(True)) <= 180, needs.wrong(True)
    needs.PACKAGES = packages
    assert needs.wrong(True) == needs.wrong(False) == ''
if wrong:
    raise SystemExit('FAIL character words: %s' % ', '.join(wrong))
print('PASS character words: thirteen mistakes, each named with what to do about it; F5\'s sentences fit its line')
