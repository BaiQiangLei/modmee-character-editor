"""What "Build pictures" uses again of an earlier run (tools/previews/reuse.py; the idea of pull requests #141 and #142).

Whole runs of generate.run() with stand-ins for the game, SixNG, Node and the browser; every picture is made up. Counted is what a player
waits for: how many pictures are drawn again and which steps of the index run again.

    python3 tests/picture_cache.py [another tree] [a word of the cases wanted]
"""
from collections import namedtuple
import contextlib
import functools
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch
import uuid
import zipfile
import zlib

sys.dont_write_bytecode = True
home = Path(__file__).resolve().parents[1]
root = Path(sys.argv[1] if len(sys.argv) > 1 else home).resolve()
folder = tempfile.TemporaryDirectory(prefix='modmee-pictures-')
base = Path(folder.name).resolve()
tools = base / 'previews'  # A copy: the cases change the scripts as an update of setup does.
shutil.copytree(root / 'tools/previews', tools, ignore=shutil.ignore_patterns('node_modules', '__pycache__', '*.zip'))
sys.path.insert(0, str(tools))
import PIL
from PIL import Image, ImageDraw
import bundle, export, generate, inputs, install_cards
from bundle import digest, encode

spec = importlib.util.spec_from_file_location('released', home / 'tools/previews/reuse.py')
released = importlib.util.module_from_spec(spec)  # The table of the released scripts, for another tree too.
spec.loader.exec_module(released)

SLOTS = ['watch', 'neck', 'ears', 'bracelet', 'ring']
MODELS = export.MODELS
BASE = {body: {} for body in MODELS}


def piece(i, body):
    kind = (23, 22, 21, 24, 25, 3, 16)[i % 7]
    mesh = f'{body}_{i:03d}'
    return dict(state='44e21c90', single=True, body=body, character=body, model=MODELS[body], item='%08x' % (4096 + i), kind=kind,
                name=f'Piece {i}', slot=export.slot(kind), drawable=mesh, drawable_hash=export.joaat(mesh), guid=None, layer=None, hides=[],
                hides_sub=[], layer_source='unknown', style={'colour': [255, i, 9, 9]}, parts=[], accessories=[], asset=mesh)


def draw(row, game='own'):
    """A made-up picture that shows everything a real one depends on."""
    return paint(digest(encode([row[k] for k in ('body', 'state', 'item', 'drawable', 'asset', 'style', 'accessories')] + [game])))


@functools.cache
def paint(seed):
    seed = bytes.fromhex(seed)
    im = Image.new('RGBA', (192, 192), (0, 0, 0, 0))
    pen = ImageDraw.Draw(im)
    for i in range(8):
        pen.rectangle((20 * i + 10, 60, 20 * i + 28, 130), (*seed[3 * i:3 * i + 3], 255))
    out = io.BytesIO()
    im.save(out, format='PNG')
    return out.getvalue()


class Stop(KeyboardInterrupt):
    """Pause, a game start, or the PC goes off."""


class Place:
    """One player's PC: a game, a browser, setup's tools and the private picture folder."""
    def __init__(self, pieces=20, name='LocalCards', out=None):
        self.dir = Path(tempfile.mkdtemp(dir=base))
        for d in ('game', 'source', 'plugins'):
            (self.dir / d).mkdir()
        for n, text in (('game/AppxManifest.xml', '<x/>'), ('game/game_scarlett_master.exe', 'game'), ('game/packs.rpf', 'RPF9 packs'),
                        ('game/data.rpf', 'RPF9 data'), ('node.exe', 'node 22'), ('msedge.exe', 'edge 1'), ('chrome.exe', 'chrome 1'),
                        ('three.module.js', "REVISION='169'"), ('source/wardrobe.inc', 'list'), ('source/hairfit.inc', 'hair'),
                        ('plugins/modmee.asi', 'asi')):
            (self.dir / n).write_text(text)
        with zipfile.ZipFile(self.dir / 'six.zip', 'w') as z:
            z.writestr('sixng.exe', 'six')
        d = self.dir
        self.a = SimpleNamespace(game=d / 'game', source=d / 'source', out=out or d / name, plugins=None, six_zip=d / 'six.zip',
                                 three=d / 'three.module.js', node=d / 'node.exe', browsers=[d / 'msedge.exe', d / 'chrome.exe'],
                                 browser=d / 'msedge.exe', body='both', slots=SLOTS, story=True, npc=False, all=False, format='png',
                                 strict=False, catalog=[d / 'source/wardrobe.inc', d / 'source/hairfit.inc'], runner=[])
        self.rows = {f'{b}:{4096 + i:08x}': piece(i, b) for b in MODELS for i in range(pieces)}
        self.stop_step = self.stop_batch = self.during = None
        self.free = 100

    @property
    def all(self):
        return len(self.rows)

    # -- the stand-ins
    def six(self, *args):
        step = ('index', 'materials', 'pso', 'texture-users', 'ped-parts', 'clothing', 'barbershop',
                *('look ' + m for m in MODELS.values()), 'ped-variations').index(
            args[2] if args[0] == 'shops' else 'look ' + args[1] if args[0] == 'ped-look' else args[0]) + 1
        self.steps.append(step)
        names = {1: ['work/index.bin', 'work/names/a.bin'], 2: ['work/materials.bin'], 3: ['master/11ccb2000.json'], 4: ['work/users.bin'],
                 5: [f'parts/{m}/parts.json' for m in MODELS.values()], 6: ['shops-clothing.json'], 7: ['shops-barbershop.json'],
                 8: ['ped-look-%s.json' % [*MODELS.values()][0]], 9: ['ped-look-%s.json' % [*MODELS.values()][1]],
                 10: ['ped-variations-story.json']}[step]
        text = b'{"resource":"made up@%d"}' % step
        for i, name in enumerate(names):
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            if step == self.stop_step:
                Path(name).write_bytes(text[:7])
                raise Stop('step %d' % step)
            Path(name).write_bytes(text)
        return text

    def mapped(self, a, meta, scope, story=None):
        for n in ('map.json', 'base.json'):
            (meta / n).write_text('{}')
        return json.loads(json.dumps(self.rows)), BASE

    def render(self, a, scope, rows, base):
        self.batches += 1
        # SixNG writes files of its own while it is asked for meshes.
        (Path(os.environ['SIXNG_WORK']) / f'mesh-{uuid.uuid4().hex}.bin').write_bytes(b'mesh')
        for n, r in enumerate(rows.values()):
            if self.batches == self.stop_batch and n == min(3, len(rows) - 1):
                raise Stop('batch %d' % self.batches)
            path = Path('cards/A') / r['body'] / r['state'] / (r['item'] + '.png')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(draw(r))
            self.drawn += 1
        if self.during:
            self.during()
        return Path('cards').resolve(), []

    @contextlib.contextmanager
    def ready(self):
        self.drawn, self.batches, self.steps, self.said = 0, 0, [], io.StringIO()
        disk = namedtuple('usage', 'total used free')(1 << 40, 0, self.free << 30)
        with patch.object(inputs, 'setup', lambda a: None), patch.object(inputs, 'game_version', lambda g: None), \
             patch.object(inputs, 'ZIP_SHA', bundle.filehash(self.a.six_zip)), patch.object(generate, 'six', self.six), \
             patch.object(generate, 'mapped', self.mapped), patch.object(generate, 'render', self.render), \
             patch('shutil.disk_usage', lambda p: disk), patch('os.fsync', lambda f: None):
            yield

    def run(self):
        with self.ready(), contextlib.redirect_stdout(self.said):
            self.result = generate.run(SimpleNamespace(**vars(self.a)), time.monotonic())
        self.right()
        return self.drawn, self.steps

    def game(self):
        with self.ready():
            return inputs.game_key(self.a)

    def stopped(self):
        try:
            self.run()
        except Stop:
            return
        raise AssertionError('The run was not stopped')

    def right(self):
        """The finished pack holds every piece, each with the picture that belongs to it."""
        for body, number in (('female', 1), ('male', 2)):
            data = (self.result / 'states/44e21c90/stock.msc').read_bytes()
            entries = bundle.validate(data, 'png')
            mine = [r for r in self.rows.values() if r['body'] == body]
            assert len([k for k in entries if k[0] == number]) == len(mine), 'pieces are missing in the pack'
            for r in mine:
                at, n = entries[number, int(r['item'], 16)]
                assert data[at:at + n] == draw(r), 'a wrong picture in the pack: ' + r['name']


def old_names(p):
    """What the folder of the pictures was called, version by version: worked out here once more, from the old text of tool_key."""
    a, names = p.a, {}
    for versions, every, cards, read, make, serve, life in released.RELEASED:
        sums = dict(released.SAME, **{'install_cards.py': cards, 'inputs.py': read, 'generate.py': make, 'serve.mjs': serve})
        if life:
            sums['browser_lifecycle.mjs'] = life
        files = [[n, sums[n]] for n in released.ORDER if n in sums]
        for f in [a.three, a.node] + (a.browsers if every else a.browsers[:1]):
            files.append([f.name, bundle.filehash(f)])
        engine = digest(json.dumps([PIL.__version__, sys.version, files], sort_keys=True, separators=(',', ':')).encode())
        names[versions] = digest(json.dumps([p.game(), engine, a.format], sort_keys=True, separators=(',', ':')).encode())[:20]
    return names


def fill(p, name, rows=None, game='own'):
    """Pictures as 0.37.1 to 0.42.6 left them: under the complete row, each with its checksum. Returns their paths."""
    paths = []
    for r in p.rows.values() if rows is None else rows:
        key = digest(encode(['story', digest(encode(BASE)), r]))
        path = p.a.out / 'cards' / name / key[:2] / (key + '.png')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(draw(r, game))
        path.with_suffix('.sha').write_text(digest(path.read_bytes()))
        paths.append(path)
    return paths


def before(versions='0.42.2 to 0.42.6', pieces=20):
    """A PC on which an older version has built all pictures."""
    p = Place(pieces)
    p.run()
    shutil.rmtree(p.a.out / 'cards')
    shutil.rmtree(p.a.out / 'packs')
    p.old = old_names(p)[versions]
    p.cards = fill(p, p.old)
    return p


def picture_of(folder):
    """Every file of a folder with its bytes, to see afterwards that nothing was touched."""
    return {f.relative_to(folder).as_posix(): f.read_bytes() for f in sorted(folder.rglob('*')) if f.is_file()}


@contextlib.contextmanager
def changed(*names):
    """An update of setup: another text in these scripts."""
    old = {n: (tools / n).read_bytes() for n in names}
    for n in names:
        (tools / n).write_bytes(old[n] + (b'// ' if n.endswith('.mjs') else b'# ') + b'a new version\n')
    try:
        yield
    finally:
        for n, text in old.items():
            (tools / n).write_bytes(text)


def same(got, want, what=''):
    assert got == want, f'{what + ": " if what else ""}{got[0]} pictures drawn again and index steps {got[1]}, expected {want[0]} and {want[1]}'


WHOLE = list(range(1, 11))
cases = []


def case(f):
    cases.append(f)
    return f


@case
def first_build():
    """The first build draws every picture once; the next one finds the finished pack"""
    p = Place()
    same(p.run(), (p.all, WHOLE))
    same(p.run(), (0, []))
    assert 'Verified cache hit' in p.said.getvalue()


@case
def setup_update():
    """An update of setup's own scripts draws nothing again"""
    p = Place()
    p.run()
    for name in ('install_cards.py', 'previews.py', 'inputs.py', 'generate.py', 'bundle.py', 'browser_lifecycle.mjs'):
        with changed(name):
            same(p.run(), (0, []), name)


@case
def browser_update():
    """An update of Edge, Chrome, Node, Python or Pillow draws nothing again, nor does a browser that was removed"""
    p = Place()
    p.run()
    for name in ('msedge.exe', 'chrome.exe', 'node.exe'):
        (p.dir / name).write_text(name + ' 2')
        same(p.run(), (0, []), name)
    with patch.object(sys, 'version', '3.14.0 (made up)'):
        same(p.run(), (0, []), 'Python')
    with patch.object(PIL, '__version__', '99.0.0'):
        same(p.run(), (0, []), 'Pillow')
    p.a.browsers = p.a.browsers[1:]
    same(p.run(), (0, []), 'only one browser left')


@case
def update_while_drawing():
    """Edge updates itself while the pictures are drawn: the run ends with a finished pack"""
    p = Place()
    p.during = lambda: (p.dir / 'msedge.exe').write_text('edge 2')
    same(p.run(), (p.all, WHOLE))


@case
def game_changes_while_drawing():
    """A game file changes while the pictures are drawn: no pack is made of it"""
    p = Place()
    p.during = lambda: (p.dir / 'game/packs.rpf').write_text('RPF9 other packs')
    try:
        p.run()
    except ValueError as e:
        assert 'Inputs changed' in str(e), e
    else:
        raise AssertionError('A pack was made of two games')


@case
def one_piece():
    """A new name or kind of a piece draws nothing again; another colour or mesh draws this one picture"""
    p = Place()
    p.run()
    row = p.rows['female:00001002']
    row['name'], row['guid'], row['layer_source'] = 'A better name', 'f00d', 'mesh'
    (p.dir / 'source/wardrobe.inc').write_text('a new list')
    same(p.run(), (0, []), 'name')
    row['style'] = {'colour': [255, 1, 2, 3]}
    (p.dir / 'source/wardrobe.inc').write_text('another new list')
    same(p.run(), (1, []), 'colour')


@case
def drawing_changes():
    """Another three.js or a changed drawing script draws all again, beside the old ones; back again, nothing"""
    p = Place()
    p.run()
    for name in ('render.mjs', 'export.py', 'serve.mjs'):
        with changed(name):
            same(p.run(), (p.all, []), name)
        same(p.run(), (0, []), 'back from ' + name)
    three = p.a.three.read_text()
    p.a.three.write_text(three + ' ')
    same(p.run(), (p.all, []), 'three.js')
    p.a.three.write_text(three)
    same(p.run(), (0, []), 'back')


@case
def older_versions():
    """The pictures of every version from 0.37.1 to 0.42.6 are taken over, and the old folder stays as it was"""
    for versions in [r[0] for r in released.RELEASED]:
        p = before(versions)
        there = picture_of(p.a.out / 'cards' / p.old)
        same(p.run(), (0, []), versions)
        assert picture_of(p.a.out / 'cards' / p.old) == there, 'the old pictures were touched'
        same(p.run(), (0, []), versions + ', next run')


@case
def older_version_new_browser():
    """They are taken over too when Edge and Node were updated since, so that no old name can be worked out any more"""
    p = before('0.41.0 to 0.42.1')
    (p.dir / 'msedge.exe').write_text('edge 2')
    (p.dir / 'node.exe').write_text('node 24')
    assert p.old not in old_names(p).values()
    there = picture_of(p.a.out / 'cards' / p.old)
    same(p.run(), (0, []))
    assert picture_of(p.a.out / 'cards' / p.old) == there, 'the old pictures were touched'


@case
def browser_away():
    """Edge replaces its own file at this very moment: that ends no build, and the old pictures are still found"""
    p = before('0.41.0 to 0.42.1')
    (p.dir / 'msedge.exe').unlink()
    same(p.run(), (0, []))


def spoil(p):
    """Damage in an old folder, one picture each. Returns how many."""
    def bit(f):
        data = bytearray(f.read_bytes())
        data[len(data) // 2] ^= 4
        f.write_bytes(data)

    def signed(f, data):
        f.write_bytes(data)
        f.with_suffix('.sha').write_text(digest(data))

    def png(size, colour):
        out = io.BytesIO()
        Image.new('RGBA', size, colour).save(out, format='PNG')
        return out.getvalue()

    def huge(data):  # Its head says 60000 x 60000. Pillow has an error of its own kind for that.
        head = b'IHDR' + struct.pack('>II', 60000, 60000) + data[24:29]
        return data[:12] + head + struct.pack('>I', zlib.crc32(head)) + data[33:]

    def linked(f, link):
        aside = p.dir / ('elsewhere-' + f.name)
        f.rename(aside)
        link(aside, f)

    ways = [bit, lambda f: f.with_suffix('.sha').unlink(), lambda f: f.with_suffix('.sha').write_text('0' * 64),
            lambda f: f.with_suffix('.sha').write_bytes(b'\xff\xfe' * 40), lambda f: f.write_bytes(b''), lambda f: f.unlink(),
            lambda f: signed(f, b'no picture at all, but its checksum is right'), lambda f: signed(f, f.read_bytes()[:200]),
            lambda f: signed(f, png((192, 192), (0, 0, 0, 0))), lambda f: signed(f, png((64, 64), (9, 9, 9, 255))),
            lambda f: signed(f, f.read_bytes() + bytes(300000)), lambda f: signed(f, huge(f.read_bytes())), lambda f: (f.unlink(), f.mkdir()),
            lambda f: linked(f, os.symlink), lambda f: linked(f, os.link)]
    for way, f in zip(ways, p.cards[5:]):
        way(f)
    return len(ways)


@case
def damaged():
    """Damaged pictures of an older version are drawn again, only these, and the others are taken over"""
    for browser in ('edge 1', 'edge 2'):
        p = before('0.41.0 to 0.42.1')
        n = spoil(p)
        (p.dir / 'msedge.exe').write_text(browser)
        same(p.run(), (n, []), browser)
        same(p.run(), (0, []), 'next run')


@case
def damaged_now():
    """Damage in the folder of today: only these pictures are drawn again"""
    p = Place()
    p.run()
    cards = sorted((p.a.out / 'cards').glob('*/*/*.png'))
    cards[0].write_bytes(cards[0].read_bytes()[:-9])
    cards[1].with_suffix('.sha').unlink()
    cards[2].write_bytes(b'')
    shutil.rmtree(p.a.out / 'packs')
    same(p.run(), (3, []))


@case
def linked_folder():
    """A link in place of an old folder is not followed and does not stop the run"""
    p = before('0.41.0 to 0.42.1')
    old = p.a.out / 'cards' / p.old
    away = p.dir / 'somewhere else'
    old.rename(away)
    os.symlink(away, old)
    p.a.out.joinpath('cards', 'f' * 20).write_text('a file, no folder')
    same(p.run(), (p.all, []))


@case
def foreign():
    """Pictures of another game in the same place are not taken, the own ones beside them are"""
    p = before('0.41.0 to 0.42.1')
    other = Place(out=p.a.out)
    other.run()
    fill(p, 'a' * 20, game='another game')  # A name nobody can work out, and two games: whose are they?
    same(p.run(), (0, []))
    shutil.rmtree(p.a.out / 'cards' / p.old)
    for f in (p.a.out / 'cards').glob('drawn*'):
        shutil.rmtree(f)
    shutil.rmtree(p.a.out / 'packs')
    same(p.run(), (p.all, []), 'only the foreign ones are left')


@case
def older_than_the_index():
    """Without a name that can be worked out, a picture counts only if it is not older than the index of its game"""
    p = before('0.41.0 to 0.42.1')
    (p.dir / 'msedge.exe').write_text('edge 2')
    for f in p.cards[:7]:
        os.utime(f, (1, 1))
    same(p.run(), (7, []))
    p = before('0.41.0 to 0.42.1')
    (p.dir / 'msedge.exe').write_text('edge 2')
    shutil.rmtree(p.a.out / 'index')
    same(p.run(), (p.all, WHOLE), 'no index at all')


@case
def two_games():
    """Two installations of the game share the folder and never each other's pictures"""
    p = Place()
    q = Place(out=p.a.out)
    same(p.run(), (p.all, WHOLE))
    same(q.run(), (q.all, WHOLE))
    (p.dir / 'msedge.exe').write_text('edge 2')
    same(p.run(), (0, []))
    same(q.run(), (0, []))
    (p.dir / 'game/packs.rpf').write_text('RPF9 a new version of the game')
    same(p.run(), (p.all, WHOLE), 'an update of the game')


@case
def stopped_index():
    """Stopped in any step of the index: the next run starts with this step, not with the first"""
    for step in WHOLE:
        p = Place(3)
        p.stop_step = step
        p.stopped()
        assert p.steps == WHOLE[:step]
        p.stop_step = None
        same(p.run(), (p.all, WHOLE[step - 1:]), 'stopped in step %d' % step)
        # Before the first checkpoint the whole folder is put aside, later only the unfinished file.
        assert ('Put aside 1 unfinished' if step > 1 else 'Rebuilding in a clean folder') in p.said.getvalue(), 'the unfinished file was not put aside'
        now = [f.read_bytes() for f in (p.a.out / 'index' / p.game()[:20]).rglob('*') if f.is_file()]
        assert len(now) > 10 and b'{"resou' not in now, 'the unfinished file is still there'


@case
def held_file():
    """A virus scanner holds the unfinished index file for a moment: the next run still starts with the step that was stopped"""
    p = Place(3)
    p.stop_step = 7
    p.stopped()
    p.stop_step = None
    rename, held = Path.rename, []

    def refused(self, target):
        if len(held) < 3 and 'index' in self.parts and self.is_file():
            held.append(self)
            raise PermissionError(13, 'The process cannot access the file because it is being used by another process', str(self))
        return rename(self, target)
    with patch.object(Path, 'rename', refused), patch.object(time, 'sleep', lambda s: None):
        same(p.run(), (p.all, WHOLE[6:]))
    assert len(held) == 3


@case
def held_too_long():
    """The unfinished index file stays open in another program: the run stops and says why, and the finished steps are not made again"""
    p = Place(3)
    p.stop_step = 7
    p.stopped()
    p.stop_step = None
    rename = Path.rename

    def refused(self, target):
        if 'index' in self.parts and self.is_file():
            raise PermissionError(13, 'The process cannot access the file because it is being used by another process', str(self))
        return rename(self, target)
    with patch.object(Path, 'rename', refused), patch.object(time, 'sleep', lambda s: None):
        try:
            p.run()
        except RuntimeError as e:
            assert 'another program' in str(e) and 'shops-barbershop.json' in str(e), e
        else:
            raise AssertionError(f'It did not stop: index steps {p.steps} were made')
    same(p.run(), (p.all, WHOLE[6:]))


@case
def looked_into():
    """A virus scanner opens every new file for a moment: pictures, packs and the pack in the plugins folder still get their names"""
    p = Place(5)
    p.a.plugins = p.dir / 'plugins'
    install, progress, tries = install_cards.install, install_cards.progress, {}
    idle = lambda: ['idle']

    def slowly(step):
        def g(old, new, **more):
            tries[str(new)] = tries.get(str(new), 0) + 1
            if tries[str(new)] < 4:
                raise PermissionError(13, 'Access is denied', str(old))
            return step(old, new, **more)
        return g
    for text in ('the first pack', 'another list'):  # The second one keeps a copy of the first.
        p.rows['female:00001002']['style'] = {'colour': [255, 1, 2, len(text)]}
        (p.dir / 'source/wardrobe.inc').write_text(text)
        with patch.object(install_cards, 'progress', lambda *x: progress(*x, idle)), patch.object(os, 'replace', slowly(os.replace)), \
             patch.object(os, 'rename', slowly(os.rename)), patch.object(time, 'sleep', lambda s: None):
            p.run()
            install(p.result, p.a.plugins, 'png', idle)
    names = [Path(n).name for n in tries]
    assert {'stock.msc', 'progress.msc', 'manifest.json', 'current', 'checkpoint'} <= set(names) and p.result.name in names, names
    assert any(n.endswith('.png') for n in names) and any(n.endswith('.bak') for n in names), names
    assert all(n > 3 for n in tries.values()), tries


@case
def stopped_drawing():
    """Stopped while drawing: the next run goes on after the last finished batch and leaves the index alone"""
    p = Place()
    p.stop_batch = 2
    p.stopped()
    left = p.all - sum(1 for f in (p.a.out / 'cards').glob('*/*/*.png'))
    assert 0 < left < p.all
    p.stop_batch = None
    same(p.run(), (left, []))


@case
def stopped_take_over():
    """Stopped while old pictures are taken over: nothing is lost, the next run takes the rest"""
    p = before('0.41.0 to 0.42.1')
    write, count = Path.write_bytes, []

    def off(self, data):
        if self.is_relative_to(p.a.out / 'cards'):
            count.append(self)
            if len(count) == 21:
                write(self, data[:40])
                raise Stop('the PC goes off')
        return write(self, data)
    there = picture_of(p.a.out / 'cards' / p.old)
    with patch.object(Path, 'write_bytes', off):
        p.stopped()
    assert p.drawn == 0 and picture_of(p.a.out / 'cards' / p.old) == there
    same(p.run(), (0, []))


@case
def index_changed():
    """A file of the index that is no longer as it was: all steps again, the finished pictures stay"""
    for spoiled in (lambda i: (i / 'work/index.bin').write_bytes(b'other'), lambda i: (i / 'master/11ccb2000.json').unlink(),
                    lambda i: (i / 'checkpoint').write_bytes(b'\xff' * 90), lambda i: (i / 'checkpoint').unlink()):
        p = Place(5)
        p.run()
        shutil.rmtree(p.a.out / 'packs')
        spoiled(next((p.a.out / 'index').iterdir()))
        same(p.run(), (0, WHOLE))


@case
def pointer():
    """A damaged pointer or note of the finished pack: the pack is put together again, no picture is drawn"""
    for text in (b'', b'\xff\xfe\x00', b'0' * 64, b'../../..', None):
        p = Place(5)
        p.run()
        pack = p.result.parent
        if text is None:
            (p.result / 'manifest.json').write_bytes(b'{')
        else:
            (pack / 'current').write_bytes(text)
        same(p.run(), (0, []), str(text))


@case
def little_room():
    """20 GB of free space are asked for when the index is made, not when every picture is there"""
    p = before('0.41.0 to 0.42.1')
    p.free = 5
    same(p.run(), (0, []))
    p = Place()
    for wanted in ('20', '8'):  # First there is no index, then there is one but no picture.
        p.free = 5
        try:
            p.run()
        except OSError as e:
            assert f'Need {wanted} GiB' in str(e) and not p.steps and not p.drawn, e
        else:
            raise AssertionError('Drawn without room')
        p.free = 100
        p.run()
        for name in ('packs', 'cards'):
            shutil.rmtree(p.a.out / name)


@case
def leftovers():
    """A stopped run's scratch folder goes at the next start, index files put aside and older packs after a finished build, nothing else"""
    p = before('0.41.0 to 0.42.1')
    out, away = p.a.out, p.dir / 'elsewhere'
    scratch, later = ['job-abcd_123'], ['index/unused-0123abcd', 'index/unused-' + 'a' * 32, 'packs/' + 'b' * 20]
    stay = ['job-1', 'job-abcd_123.old', 'My job-abcd_123', 'index/unused-mine', 'index/' + 'c' * 20, 'packs/mine', 'cards/' + 'd' * 20]
    for f in [away] + [out / n / 'deeper' for n in scratch + later + stay]:
        f.mkdir(parents=True)
        (f / 'file.bin').write_bytes(b'x')
    links = ['job-link_123', 'index/unused-fedcba98', 'packs/' + 'e' * 20]
    for name in links + [n + '/inside' for n in scratch + later]:
        os.symlink(away, out / name)
    for f in p.cards[:5]:
        f.unlink()
    p.stop_batch = 1
    p.stopped()
    assert not (out / scratch[0]).exists() and all((out / n / 'deeper/file.bin').exists() for n in later + stay), 'after a stopped run'
    p.stop_batch = None
    same(p.run(), (5, []))
    left = [n for n in scratch + later if (out / n).exists()]
    assert not left, f'left behind: {left}'
    with changed('previews.py'):
        same(p.run(), (0, []))
        assert len([f for f in (out / 'packs').iterdir() if not f.is_symlink()]) == 2, 'the pack of the version before is still there'
    assert all((out / n / 'deeper/file.bin').exists() for n in stay) and all((out / n / 'file.bin').exists() for n in links), 'too much went'


@case
def no_right_to_write():
    """No right to write: the run says so, and nothing old is lost"""
    p = before('0.41.0 to 0.42.1')
    there = picture_of(p.a.out)
    make = Path.mkdir

    def refused(self, *args, **kw):
        if self.is_relative_to(p.a.out) and self.parent != p.a.out and not self.exists():
            raise PermissionError(13, 'Permission denied', str(self))
        return make(self, *args, **kw)
    with patch.object(Path, 'mkdir', refused):
        try:
            p.run()
        except PermissionError:
            pass
        else:
            raise AssertionError('Said nothing')
    now = picture_of(p.a.out)
    assert all(now.get(k) == v for k, v in there.items()), 'something old is gone'
    same(p.run(), (0, []))


@case
def letters():
    """A folder with letters the Windows code page lacks: the finished pack gets into the plugins folder"""
    p = Place(5, name='Löcal Кэш 絵 %20 #1')
    p.a.plugins = p.dir / 'plugins'
    idle = lambda: ['idle']
    install, progress = install_cards.install, install_cards.progress
    for _ in range(2):  # The second run finds the pack at once.
        with p.ready(), patch.object(generate, 'options', lambda: SimpleNamespace(**vars(p.a))), \
             patch.object(install_cards, 'install', lambda *x: install(*x, idle)), \
             patch.object(install_cards, 'progress', lambda *x: progress(*x, idle)), \
             patch.object(sys, 'stdout', io.TextIOWrapper(io.BytesIO(), encoding='cp1252')):
            generate.main()
        assert (p.a.plugins / 'modmee_thumbs/stock.msc').is_file()


@case
def known_scripts():
    """Every drawing script is entered in reuse.py as it is now, and none of them reads a word that is left out of the key"""
    import reuse
    p = Place(1)
    for name, texts in reuse.DRAWN_BY.items():
        now = inputs.texthash(root / 'tools/previews' / name)
        assert now in texts, (f'{name} has changed. Does a picture look different? Then raise DRAWING in tools/previews/reuse.py, '
                              f'otherwise enter {now} for it in DRAWN_BY.')
    assert set(inputs.SCRIPTS) - set(reuse.DRAWN_BY) == {'install_cards.py', 'previews.py', 'inputs.py', 'generate.py', 'bundle.py',
                                                       'browser_lifecycle.mjs', 'reuse.py'}, 'a new script: does it draw?'
    texts = {n: (tools / n).read_text(encoding='utf8') for n in ('render.mjs', 'serve.mjs', 'tints.py', 'decals.py', 'npc_style.py')}
    texts['export.export'] = inspect.getsource(export.export)
    texts['generate.render'] = inspect.getsource(generate.render) + inspect.getsource(generate.render_cards)
    for name, text in texts.items():
        for word in reuse.SILENT:
            assert not re.search(r"\b(?:r|row|x)(?:\.%s\b|\[['\"]%s['\"]\]|\.get\(['\"]%s['\"])" % (word, word, word), text), (name, word)
    row = p.rows['male:00001000']
    want = reuse.token('story', 'x', row)
    for word in row:
        other = reuse.token('story', 'x', dict(row, **{word: 'something else'}))
        assert (other == want) == (word in reuse.SILENT), word
    assert reuse.token('story', 'x', dict(row, new_word=1)) != want, 'a word nobody knows yet must count'


@case
def released_scripts():
    """The checksums of the released versions in reuse.py are those of our own history"""
    commits = ('a6634d8', 'd7e22da', 'dd337c9', '31e798c', '5c16538')
    got = 0
    for commit, (versions, every, cards, read, make, serve, life) in zip(commits, released.RELEASED, strict=True):
        sums = dict(released.SAME, **{'install_cards.py': cards, 'inputs.py': read, 'generate.py': make, 'serve.mjs': serve})
        if life:
            sums['browser_lifecycle.mjs'] = life
        for name in released.ORDER:
            r = subprocess.run(['git', '-C', home, 'show', f'{commit}:tools/previews/{name}'], capture_output=True)
            if not r.returncode:
                assert digest(r.stdout) == sums.get(name), (versions, name)
                got += 1
        r = subprocess.run(['git', '-C', home, 'show', f'{commit}:tools/previews/inputs.py'], capture_output=True, text=True)
        if not r.returncode:
            assert ('*a.browsers' in r.stdout) == every, versions
            assert set(re.search(r"^SCRIPTS='([^']*)'", r.stdout, re.M).group(1).split()) == set(sums), versions
    print('         compared with %d files of the history%s' % (got, '' if got else ' (a copy without it)'))


word = sys.argv[2] if len(sys.argv) > 2 else ''
red = []
try:
    for f in cases:
        if word not in f.__name__ + ' ' + f.__doc__:
            continue
        start = time.monotonic()
        try:
            f()
            why = ''
        except (Exception, SystemExit) as e:
            red.append(f.__name__)
            why = f'\n         {type(e).__name__}: {e}'.rstrip()
            if not isinstance(e, AssertionError):
                why += '\n         ' + traceback.format_exc().strip().splitlines()[-3].strip()
        print(f"{'RED ' if why else 'ok  '} {f.__name__}: {f.__doc__}{why} ({time.monotonic() - start:.1f}s)", flush=True)
finally:
    os.chdir(home)
    folder.cleanup()
if red:
    sys.exit(f'{len(red)} red: ' + ', '.join(red))
print('PASS pictures and index of earlier runs are used again: updates of setup and browser, versions since 0.37.1, damaged, foreign and stopped ones')
