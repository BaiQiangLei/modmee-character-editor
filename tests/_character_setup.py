"""The three settings of the optional character tools, each wrong by itself: the converter's answer names the one to mend.

Until 0.42.6 every mistake got the words for "nothing is set up", and MODMEE_FR1_RIG was needed although Modmee makes the
six body files itself. Called by tests/garment_studio.py with the converter it built; a stand-in takes pack.py's place.
"""
import json
import sys

BODY = ('hand_fr1_000_nude_cull+hi', 'feet_fr1_000_nude_cull+hi', 'player_story000_00_head_fr1_lat_000_m+hi')
CARRIER = 'giletlifevest_mr1_000_regular_c_full_ws20'
KEYS = ('MODMEE_MODEL_PYTHON', 'MODMEE_CHARACTER_PACK', 'MODMEE_FR1_RIG')


def exercise(run, answer, helper, job, sha, clean_env, base):
    base.mkdir()
    plugins, rig, tools = base/'plugins', base/'my rig', base/'the tools'
    for folder in (plugins, rig, tools):
        folder.mkdir()
    pack, told = tools/'pack.py', tools/'told.json'
    pack.write_text('import json, pathlib, sys\npathlib.Path(__file__).with_name("told.json").write_text(json.dumps(sys.argv))\n')
    good = dict(zip(KEYS, (sys.executable, str(pack), str(rig))))
    argv = ['avatar', '--job', job, '--plugins', plugins, '--sha', sha]

    def says(expect=1, **change):
        env = dict(clean_env, **good)
        for key, value in change.items():
            env.pop('MODMEE_' + key)
            if value is not None:
                env['MODMEE_' + key] = str(value)
        told.unlink(missing_ok=True)
        text = answer(run(helper, *argv, expect=expect, env=env), 'FAIL')
        assert told.is_file() == (expect == 0), text
        assert len(text) <= 180 and '/' not in text and '\\' not in text, (len(text), text)
        return text if expect else json.loads(told.read_text())

    says(0)
    for change, words in (
            (dict(MODEL_PYTHON=None), 'MODMEE_MODEL_PYTHON is not set'),
            (dict(MODEL_PYTHON='python'), 'MODMEE_MODEL_PYTHON is not the full path of a python.exe'),
            (dict(MODEL_PYTHON=tools), 'MODMEE_MODEL_PYTHON is not the full path of a python.exe'),
            (dict(CHARACTER_PACK=None), 'MODMEE_CHARACTER_PACK is not set'),
            (dict(CHARACTER_PACK=tools), 'MODMEE_CHARACTER_PACK is not the full path of pack.py'),
            (dict(FR1_RIG=base/'nothing here'), 'MODMEE_FR1_RIG is not the full path of a folder'),
            (dict(FR1_RIG=None), "The game's body files are not there yet"),
            (dict(MODEL_PYTHON=None, CHARACTER_PACK=None), 'optional setup')):
        text = says(**change)
        assert words in text, (change, text)
        assert sum(key in text for key in KEYS) <= 1, text  # one thing to mend at a time

    # Explorer's "Copy as path" brings quotes along.
    quoted = says(0, **{key.removeprefix('MODMEE_'): f' "{value}" ' for key, value in good.items()})
    assert quoted[0] == str(pack) and quoted[quoted.index('--rig')+1] == str(rig), quoted
    # Modmee's own folder counts as soon as it holds all six, and only when the player named no other.
    own = plugins/'modmee_garments'/'reference'
    own.mkdir(parents=True)
    names = [*BODY, *(CARRIER + lod for lod in ('+hi', '', '+lo'))]
    for name in names[:-1]:
        (own/(name+'.zdd')).write_bytes(b'x')
    assert "The game's body files are not there yet" in says(FR1_RIG=None)
    (own/(names[-1]+'.zdd')).write_bytes(b'x')
    for change, folder in ((dict(FR1_RIG=None), own), ({}, rig)):
        got = says(0, **change)
        assert got[got.index('--rig')+1] == str(folder), got

    # The pack.py of 0.42.5 and 0.42.6 ends in Python's own words when a package or a part of the tools is missing.
    for module, words in (('numpy', 'has no NumPy'), ('scipy.spatial', 'has no SciPy'), ('PIL', 'has no Pillow'),
                          ('gta6imp', 'The character tools are not complete')):
        pack.write_text(f'print("Traceback (most recent call last):")\nraise ModuleNotFoundError("No module named {module!r}")\n')
        text = says()
        assert words in text, text
    # Names of files stay whole.
    pack.write_text('raise SystemExit("Import failed - Missing character catalogue (modmee_people.txt)")\n')
    assert says() == 'Missing character catalogue (modmee_people.txt)'
    print('PASS character tools: every wrong setting is named by itself, quoted paths count, Modmee\'s own body files are found')
