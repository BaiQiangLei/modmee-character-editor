#!/usr/bin/env python3
"""garment_over: an imported garment that goes over another one lies outside of it (gs_over.hpp).

Every garment used to be fitted alone on the bare skin, so which of two lay outside was chance. The pairs are made here (see
garment_over.cpp), fitted and saved by the converter, and the upper one is fitted again with "over 0" and "layer <id>" in its plan.
Then lines from the skin outwards say on how much of what both cover the lower one comes out, standing as built and in five poses.
A converter that does not know the two lines (0.42.6 and before) is measured with the fit it makes without them.

Also: room for the game's own clothes ("over 20"), also where a loose shirt hangs over the waist ("over 14"), a hood that stays outside of the jacket, a lower garment that is not saved any
more, the switch garment_over=0, and that a plan without the lines gives the same garment as ever.
MODMEE_GAME_REFERENCE=<folder with the bodies made from the game's files> repeats the pairs on the real bodies.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import math
import os
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import garment_pose as pose  # (the flags of the build)

root = Path(__file__).resolve().parents[1]
# name: what lies below, how it is worn (width, depth), what goes over it, kind; so many cm2 both cover at least, so many % must
# show without the two lines. The game shows only one import of a type, so the second and the third are worn together; the other
# two ask the same of sleeves and of legs.
PAIRS = {'a loose shirt under a jacket': ('tee', 1.05, 1.16, 'sloping', 'top', 1500, 15), 'a jacket under a vest': ('sloping', 1.0, 1.10, 'vest', 'vest', 1500, 15),
         'wide trousers under a shirt': ('trousers', 1.10, 1.25, 'tee', 'top', 300, 0), 'wide trousers under trousers': ('trousers', 1.06, 1.12, 'trousers', 'bottom', 900, 15)}
LOOSE = 8  # so many % of a loose shirt may still show through a jacket with 14 mm of room
wrong = []


def check(ok, what):
    if not ok:
        wrong.append(what)


def run(*a, fails=False):
    r = subprocess.run([str(q) for q in a], capture_output=True, text=True, timeout=300)
    if r.returncode and not fails:
        raise SystemExit('%s: %s' % (' '.join(str(q) for q in a[1:4]), (r.stdout + r.stderr)[-1500:]))
    return r.stdout if not r.returncode else None


def hooded(shirt, out):
    """the shirt with a hood that lies on the back: a flat cushion that begins 4.5 cm off its cloth (a model file: y up, the back at -z)"""
    lines = shirt.read_text().splitlines()
    v = [tuple(map(float, l.split()[1:])) for l in lines if l.startswith('v ')]
    wide = max(q[0] for q in v)
    sleeve = [q[1] for q in v if q[0] > wide - 0.02]
    chest = sum(sleeve) / len(sleeve) - 0.10
    back = min(q[2] for q in v if abs(q[0]) < 0.04 and abs(q[1] - chest) < 0.03)
    rings, turns, at, faces = 10, 20, [], []
    for i in range(rings + 1):
        for k in range(turns):
            a, b = math.pi * i / rings, 2 * math.pi * k / turns
            at.append((0.12 * math.sin(a) * math.cos(b), chest + 0.10 * math.cos(a), back - 0.057 + 0.012 * math.sin(a) * math.sin(b)))
    for i in range(rings):
        for k in range(turns):
            a, b, c, d = (len(v) + 1 + r * turns + q % turns for r, q in ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)))
            faces += ['f %d %d %d' % (a, b, c), 'f %d %d %d' % (a, c, d)]
    out.write_text('\n'.join([l for l in lines if not l.startswith('f ')] + ['v %.6f %.6f %.6f' % q for q in at] + [l for l in lines if l.startswith('f ')] + faces) + '\n')


class Wardrobe:
    """one lead's Modmee folder: garments are made, fitted and saved into it"""

    def __init__(self, exe, folder, sex, reference):
        self.exe, self.sex, self.plugins, self.real = exe, sex, folder / 'plugins', bool(reference)
        (self.plugins / 'modmee_garments').mkdir(parents=True)
        if reference:
            (self.plugins / 'modmee_garments/reference').symlink_to(reference)
        self.folder, self.count = folder, 0
        self.tail = [self.plugins] if reference else []

    def fit(self, shape, kind, width=1.0, depth=1.0, lines=(), save=True, label='Garment'):
        """-> (job folder, the saved garment's id), or (None, None) when the converter refuses the plan"""
        self.count += 1
        job = self.folder / ('job%d' % self.count)
        job.mkdir()
        model = self.folder / (shape + '.obj')
        if not model.is_file():
            run(self.exe, 'make', 'tee' if shape == 'hood' else shape, self.sex, model)
            if shape == 'hood':
                hooded(model, model)
        b = model.read_bytes()
        (job / 'plan.txt').write_text('\n'.join([
            'Modmee garment plan 1', 'source ' + str(model), 'source_sha256 ' + hashlib.sha256(b).hexdigest(), 'source_size %d' % len(b), 'sex %d' % self.sex,
            'kind ' + kind, 'parts 0', 'colours 8', 'size 1.0000', 'width %.4f' % width, 'depth %.4f' % depth, 'length 1.0000', 'offset 0.0000 0.0000 0.0000',
            'turn 0.0000 0.0000 0.0000', 'label ' + label, *lines, 'end']) + '\n')
        if run(self.exe, 'fit', '--job', job, '--plugins', self.plugins, fails=bool(lines)) is None:
            return None, None
        if not save:
            return job, None
        return job, re.search(r'^OK save (\S+)', run(self.exe, 'save', '--job', job, '--plugins', self.plugins), re.M)[1]

    def through(self, low, top):
        said = run(self.exe, 'through', self.sex, low / 'fit.mgf', top / 'fit.mgf', *self.tail)
        got = {m[1]: tuple(map(float, m.groups()[1:])) for m in re.finditer(r'(\w+) both (\S+) through (\S+) middle (\S+) worst (\S+)', said)}
        assert tuple(got) == pose.POSES, said
        return got

    def height(self, job, mm):
        return tuple(map(float, re.search(r'covered (\S+) low (\S+) back (\S+)', run(self.exe, 'height', self.sex, job / 'fit.mgf', mm, *self.tail)).groups()))


def notes(job):
    return [x[5:] for x in (job / 'fit.txt').read_text().splitlines() if x.startswith('note ')]


def pair(w, name, who):
    low_shape, width, depth, top_shape, kind, least, shows = PAIRS[name]
    low, low_id = w.fit(low_shape, 'bottom' if low_shape == 'trousers' else 'top', width, depth, label='The lower one')
    plain, _ = w.fit(top_shape, kind, save=False)
    top, _ = w.fit(top_shape, kind, lines=('over 0', 'layer ' + low_id), save=False)
    before = w.through(low, plain)
    after = w.through(low, top) if top else before
    worst = max(after, key=lambda p: after[p][1])
    print('%-32s %-18s both %5.0f cm2, the lower one comes out on %5.1f %%, was %5.1f %% (%s; %.1f and %.1f mm between them, middle and worst 1 %%)'
          % (name, who, after['built'][0], after[worst][1], before[worst][1], worst, after[worst][2], after[worst][3]))
    check(before['built'][0] > least, '%s, %s: the two cover only %.0f cm2 together' % (name, who, before['built'][0]))
    check(before['built'][1] >= shows, '%s, %s: fitted alone the lower one comes out on %.1f %% only, so this pair shows nothing' % (name, who, before['built'][1]))
    check(top is not None, '%s, %s: the converter does not know "over" and "layer"' % (name, who))
    # (the built-in body is only an outline; what the game shows is the other one)
    built, moved = (10, 20) if w.real else (before['built'][1] / 2, before[worst][1] / 2)
    check(after['built'][1] <= built, '%s, %s: standing as built the lower one comes out on %.1f %% of what both cover' % (name, who, after['built'][1]))
    check(after[worst][1] <= moved, '%s, %s, %s: the lower one comes out on %.1f %% of what both cover' % (name, who, worst, after[worst][1]))
    if top:
        check('fitted over The lower one' in notes(top), '%s, %s: the fit does not say over what it was made: %s' % (name, who, notes(top)))


def room(w, who):
    """so many mm all over the skin for the game's clothes, which Modmee cannot see"""
    plain, _ = w.fit('tee', 'top', save=False)
    wide, _ = w.fit('tee', 'top', lines=('over 20',), save=False)
    was, now = w.height(plain, 20), w.height(wide or plain, 20)
    print('%-32s %-18s lower than 20 mm on %5.1f %% of what it covers, was %5.1f %%' % ('room for the game\'s clothes', who, now[1], was[1]))
    check(was[1] > 5, 'room, %s: the plain fit is lower than 20 mm on %.1f %% only, so this shows nothing' % (who, was[1]))  # (0.42.6: 10 % on the built-in bodies, their cloth is cut loose; 40 % and more on the game's)
    check(now[1] <= 2, 'room, %s: %.1f %% of the cloth lies lower than the 20 mm asked for' % (who, now[1]))


def loose(w, who):
    """a loose shirt of the game hangs straight from the chest to the seat. Modmee cannot see it, so the room alone has to reach there"""
    shirt = w.folder / 'shirt'
    shirt.mkdir()
    run(w.exe, 'hang', w.sex, shirt / 'fit.mgf', *w.tail)
    plain, _ = w.fit('sloping', 'top', save=False)
    wide, _ = w.fit('sloping', 'top', lines=('over 14',), save=False)
    before, after = (w.through(shirt, q or plain) for q in (plain, wide))
    worst = max(after, key=lambda p: after[p][1])
    print('%-32s %-18s both %5.0f cm2, the shirt comes out on %5.1f %% as built, %5.1f %% at worst (%s), was %5.1f and %5.1f %% on the bare skin'
          % ('a loose shirt of the game', who, after['built'][0], after['built'][1], after[worst][1], worst, before['built'][1], before[worst][1]))
    check(before['built'][0] > 900, 'a loose shirt, %s: the two cover only %.0f cm2 together' % (who, before['built'][0]))
    check(before['built'][1] >= 15, 'a loose shirt, %s: fitted on the skin the shirt comes out on %.1f %% only, so this shows nothing' % (who, before['built'][1]))
    check(after['built'][1] <= LOOSE, 'a loose shirt, %s: with 14 mm of room the shirt still comes out on %.1f %%' % (who, after['built'][1]))


def the_rest(w, who):
    plain, _ = w.fit('tee', 'top', save=False)
    # a hood on the back is worn outside of the jacket: the jacket goes over the shirt, not over the hood
    hood, hood_id = w.fit('hood', 'top', label='With a hood')
    if hood:
        over, _ = w.fit('sloping', 'top', lines=('over 0', 'layer ' + hood_id), save=False)
        if over:
            back, hood_back = w.height(over, 5)[2], w.height(hood, 5)[2]
            print('%-32s %-18s the hood lies %.0f mm off the back, the jacket %.0f mm' % ('a hood', who, hood_back, back))
            check(hood_back > 55, 'hood, %s: the hood made here lies only %.0f mm off the back' % (who, hood_back))
            check(back < hood_back - 15, 'hood, %s: the jacket was lifted over the hood (%.0f mm off the back)' % (who, back))
    # not saved any more
    gone, _ = w.fit('tee', 'top', lines=('over 0', 'layer not-there-12345678'), save=False)
    check(gone is not None and any('not saved any more' in n for n in notes(gone)), '%s: a garment under it that is gone is not said' % who)
    if gone:
        check((gone / 'fit.mgf').read_bytes() == (plain / 'fit.mgf').read_bytes(), '%s: over nothing it is not the plain fit' % who)
    # the switch
    (w.plugins / 'modmee.ini').write_text('garment_over=0\n')
    off, _ = w.fit('tee', 'top', lines=('over 20',), save=False)
    (w.plugins / 'modmee.ini').unlink()
    check(off is not None and (off / 'fit.mgf').read_bytes() == (plain / 'fit.mgf').read_bytes(), '%s: with garment_over=0 it is not the plain fit' % who)
    if off:
        check(any('garment_over=0' in n for n in notes(off)), '%s: with garment_over=0 the fit does not say why it lies on the skin' % who)
    # what the plan must not hold
    for lines in (('over 31',), ('over -1',), ('over',), ('layer the-lower-one-12345678',), ('over 0', 'layer ../x'), ('over 0', *['layer the-lower-one-12345678'] * 9)):
        job = w.folder / 'bad'
        job.mkdir(exist_ok=True)
        text = (plain / 'plan.txt').read_text()
        (job / 'plan.txt').write_text(text.replace('end\n', '\n'.join(lines) + '\nend\n'))
        r = subprocess.run([str(w.exe), 'fit', '--job', str(job), '--plugins', str(w.plugins)], capture_output=True, text=True, timeout=300)
        check(r.returncode and 'bad line' in r.stdout + r.stderr, '%s: the plan was taken with %s' % (who, ' / '.join(lines)[:60]))


def main():
    reference = os.environ.get('MODMEE_GAME_REFERENCE')
    with TemporaryDirectory(prefix='modmee-over-') as t:
        tmp = Path(t)
        exe = tmp / 'over'
        subprocess.run([*pose.FLAGS, '-I', str(root / 'tests'), str(root / 'tests/garment_over.cpp'), '-o', str(exe)], check=True)
        bodies = [(s, None) for s in (1, 2)]
        if reference and Path(reference).is_dir():
            bodies += [(s, Path(reference).resolve()) for s in (1, 2)]
        else:
            print('skipped: the bodies made from the game\'s files (MODMEE_GAME_REFERENCE is not set)')
        work = []
        for sex, ref in bodies:
            who = ('Lucia' if sex == 2 else 'Jason') + (', game\'s body' if ref else '')
            for i, (what, a) in enumerate([*((pair, (n,)) for n in PAIRS), (room, ()), (loose, ()), (the_rest, ())]):
                if what is the_rest and ref:
                    continue
                folder = tmp / ('%d-%d-%d' % (sex, bool(ref), i))
                folder.mkdir()
                work.append((what, folder, sex, ref, a, who))
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda q: q[0](Wardrobe(exe, q[1], q[2], q[3]), *q[4], q[5]), work))
    if wrong:
        print('garment_over: FAIL (%d)' % len(wrong))
        for x in wrong:
            print('  ' + x)
        return 1
    print('garment_over: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
