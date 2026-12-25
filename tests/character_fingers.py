"""The fingers of an imported character (tools/characters/tools/fingers.py, pack.py --fingers, modmee.ini imported_fingers).

A made-up body in a T-pose with straight fingers goes through the whole converter, and the three model files on disk are read
back: with the switch each finger lies on the finger joints of the game and closes with them; without it the skin of every
finger hangs on the hand, as in 0.42.7, and no finger joint of the game moves it.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import _garment_fixtures as f
from _browser_character import textured
import _finished_fixture as F

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [p for p in sys.path if not p.endswith('tools/clothing/app')]
for name in [n for n in sys.modules if n.split('.')[0] == 'gta6imp']:
    del sys.modules[name]
sys.path.insert(0, str(ROOT/'tools/characters'))
import pack  # noqa: E402
from gta6imp import autofit, autokit as K, writer as W  # noqa: E402
from tools import custom_rig as C, finger_shape, fingers, finished, wholechar  # noqa: E402

MAIN = ['mixamorig:'+n for n in ('Hips', 'Spine', 'Spine2', 'Neck', 'Head')]+[
    'mixamorig:'+s+n for part in (('Arm', 'ForeArm', 'Hand'), ('UpLeg', 'Leg', 'Foot')) for s in ('Left', 'Right') for n in part]
TABLE = dict(zip(['skel_'+s for s in F.STEMS], MAIN))
GAME = ['SKEL_%s_Finger%d%d' % (s, d, k) for s in 'LR' for d in range(5) for k in range(4 if d else 3)]

# How the fingers of one hand are called: finger 0..4 and joint 0, 1, ... from the palm outwards.
STYLES = {
    'mixamo': lambda s, d, k: 'mixamorig:%sHand%s%d' % (s, 'Thumb Index Middle Ring Pinky'.split()[d], k+1),
    'sketchfab': lambda s, d, k: 'mixamorig:%sHand%s%d_0%d' % (s, 'Thumb Index Middle Ring Pinky'.split()[d], k+1, 20+4*d+k),
    'unreal': lambda s, d, k: '%s_0%d_%s' % ('thumb index middle ring pinky'.split()[d], k+1, s[0].lower()),
    'vroid': lambda s, d, k: 'J_Bip_%s_%s%d' % (s[0], 'Thumb Index Middle Ring Little'.split()[d], k+1),
    'rigify': lambda s, d, k: 'DEF-%s.0%d.%s' % ('thumb f_index f_middle f_ring f_pinky'.split()[d], k+1, s[0]),
    'biped': lambda s, d, k: 'Bip01 %s Finger%d%s' % (s[0], d, k or ''),
    'source': lambda s, d, k: 'ValveBiped.Bip01_%s_Finger%d%s' % (s[0], d, k or ''),
    'counted': lambda s, d, k: '%s_finger%d_%d' % (s[0].lower(), d+1, k+1),
    'mmd': lambda s, d, k: ('左' if s == 'Left' else '右')+'親指 人指 中指 薬指 小指'.split()[d]+'０１２３'[k+(d > 0)],
    'words': lambda s, d, k: '%s %s %s' % (s, 'thumb index middle ring little'.split()[d], 'proximal intermediate distal'.split()[k]),
}


def bones(style='mixamo', joints=3, palm=False, tip=False, digits=range(5), size=1., thick=.0085):
    """T-pose, palms down, straight fingers: main joints, bones and skin for the fixture."""
    at = F.main_joints('fr1').copy()
    for start, s in ((5, 1), (8, -1)):
        at[start:start+3] = [[.157*s, .015, .40], [.42*s, .015, .40], [.66*s, .015, .40]]
    extra, tubes = [], []
    for s, side in ((1, 'Left'), (-1, 'Right')):
        wrist, hand = at[7 if s > 0 else 10], 'SKEL_%s_Hand' % side[0]
        def m(p):
            return wrist+np.array(p)*size*[s, 1, 1]
        for d in digits:
            if d:
                y = -.033+.022*(d-1)
                line = [m([.095, y, 0])+np.array([s, 0, 0])*size*t for t in (0, .044, .071, .096)]
            else:
                line = [m([.025, -.028, -.008])+np.array([.72*s, -.69, 0])*size*t for t in (0, .044, .074, .102)]
            line = line[:joints]+line[-1:]
            names = [STYLES[style](side, d, k) for k in range(joints)]
            up = hand
            if d and palm:
                name = 'metacarpal_%d_%s' % (d, side) if style != 'unreal' else '%s_metacarpal_%s' % (
                    'thumb index middle ring pinky'.split()[d], side[0].lower())
                extra.append((name, up, m([.03, y*.6, 0]), None))
                up = name
            for k, name in enumerate(names):
                extra.append((name, up, line[k], None))
                up = name
            if tip:
                extra.append((STYLES[style](side, d, joints), up, line[-1], None))
            centres, shares = [m([.045, y*.8, 0]) if d else m([.012, -.012, -.004])], [[(hand, 1.)]]
            for k, name in enumerate(names):
                before = hand if k == 0 else names[k-1]
                centres.append(line[k])
                shares.append([(before, .5), (name, .5)])
                for t in (.25, .5, .75) if k < joints-1 else (.25, .5, .75, .97):
                    centres.append(line[k]*(1-t)+line[k+1]*t)
                    shares.append([(name, 1.)])
            tubes.append((centres, thick*size, shares))
    return at, extra, tubes


def flesh(digits=range(5), grown=0., back=0., spread=0., bend=0., roll=0., size=1., step=.0055):
    """The left hand in one piece, as most models have it: palm and fingers share their skin, and nothing marks a finger but its shape.
    Small cubes whose corners are shared, smoothed. grown: so far the fingers hang together. back: so much nearer to the wrist the
    first long one begins. The angles are in degrees."""
    spot = np.stack(np.meshgrid(np.arange(-5, 38), np.arange(-22, 12), np.arange(-6, 5), indexing='ij'), -1)
    p = spot*step
    ends = .094-back*(p[..., 1] < -.019)
    full = (p[..., 0] > -.022) & (p[..., 0] < ends) & (abs(p[..., 1]) < .040) & (abs(p[..., 2]) < .012)
    lines = {d: (np.array([.09-back*(d == 1), -.033+.022*(d-1), 0]), np.array([.191, -.033+.022*(d-1), 0])) for d in digits if d}
    if 0 in digits:
        lines[0] = np.array([.025, -.028, -.003]), np.array([.025, -.028, -.003])+np.array([.72, -.69, 0])*.102
    for d, (a, b) in lines.items():
        t = np.clip((p-a)@(b-a)/((b-a)@(b-a)), 0, 1)
        full |= np.linalg.norm(p-a-t[..., None]*(b-a), axis=-1) < (.0076 if d else .0095)
    full |= (p[..., 0] > 0) & (p[..., 0] < ends+grown) & (abs(p[..., 1]) < .040) & (abs(p[..., 2]) < .0076)
    quads = []
    solid = np.pad(full, 1)
    for axis in range(3):
        for way in (0, 1):
            free = full & ~np.roll(solid, 1-2*way, axis)[1:-1, 1:-1, 1:-1]
            u, w = np.eye(3, dtype=int)[[(axis+1) % 3, (axis+2) % 3]]
            corner = spot[free]+way*np.eye(3, dtype=int)[axis]
            ring = np.stack([corner, corner+u, corner+u+w, corner+w], 1)
            quads.append(ring if way else ring[:, ::-1])
    P, at = np.unique(np.vstack(quads).reshape(-1, 3), axis=0, return_inverse=True)
    P, at = (P-.5)*step, at.reshape(-1, 4)
    T = np.vstack([at[:, [0, 1, 2]], at[:, [0, 2, 3]]])
    e = np.vstack([at[:, [k, (k+1) % 4]] for k in range(4)])
    e = np.vstack([e, e[:, ::-1]])
    for _ in range(4):
        total = np.zeros_like(P)
        np.add.at(total, e[:, 0], P[e[:, 1]])
        P = .5*P+.5*total/np.bincount(e[:, 0], minlength=len(P))[:, None]
    straight = P.copy()
    for d in [d for d in digits if d]:
        mine = (straight[:, 0] > .097) & (abs(straight[:, 1]-(-.033+.022*(d-1))) < .0105)
        for x in (.166, .139, .095):
            here = mine & (straight[:, 0] > x)
            P[here] = (P[here]-[x, 0, 0])@turn([0, 1, 0], bend).T+[x, 0, 0]
        base = np.array([.095, -.033+.022*(d-1), 0])
        P[mine] = (P[mine]-base)@turn([0, 0, 1], spread*(d-2.5)).T+base
    P = P@turn([1, 0, 0], roll).T*size
    N = np.zeros_like(P)
    face = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]])
    for k in range(3):
        np.add.at(N, T[:, k], face)
    return P, N/np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None], T


def model(path, rename=None, more=(), whole=None, skeleton=True, **kw):
    """whole: hands in one piece without any finger joint, as flesh() builds them"""
    at, extra, tubes = bones(**(kw if whole is None else dict(digits=())))
    skins = []
    if whole is not None:
        P, N, T = flesh(**whole)
        skins = [(P+at[7], N, T, 'SKEL_L_Hand'), (P*[-1, 1, 1]+at[10], N*[-1, 1, 1], T[:, ::-1], 'SKEL_R_Hand')]
    F.model(path, rename=lambda n: TABLE.get(n.lower(), 'helper_'+n[-2:] if n.startswith('BM_') else (rename or (lambda x: x))(n)),
            joints=at, extra=[*extra, *more], tubes=tubes, skins=skins, skinned=skeleton)
    return path if skeleton else bare(path)


def bare(path):
    """the same figure as nothing but skin: no skeleton in the file at all"""
    raw = path.read_bytes()
    size = struct.unpack('<I', raw[12:16])[0]
    doc = json.loads(raw[20:20+size])
    del doc['skins']
    doc['scenes'][0]['nodes'] = doc['scenes'][0]['nodes'][-1:]
    text = json.dumps(doc).encode()
    text += b' '*(-len(text) % 4)
    path.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 20+len(text)+len(raw)-20-size, len(text), b'JSON')+text+raw[20+size:])
    return path


def decode(stage, profile):
    """places, joints and weights of every level of the converted model on disk"""
    out = []
    for suffix in ('+hi', '', '+lo'):
        data = (stage/'kits/additem-arm3-f'/(profile['stem']+'_whole'+suffix+'.zdd')).read_bytes()
        dr = W.Drawable(data[16:], W.u32(data, 8) & 0x7ffffff0, profile['stem']+'_whole'+suffix)
        for i, table in enumerate(K.palettes(dr)):
            geo = dr.geometry(i)
            j, w = (np.frombuffer(geo['raw'][k][1], 'u1').reshape(-1, 4) for k in (8, 6))
            out.append((geo['pos'], table[j], w/255.))
    assert len(out) == 4
    return out


def turn(axis, degrees):
    a = np.radians(degrees)
    x = np.array(axis)/np.linalg.norm(axis)
    k = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]])
    return np.eye(3)+np.sin(a)*k+(1-np.cos(a))*k@k


def bent(level, side, finger, degrees=(60, 70, 45)):
    """The skin after the game has closed one finger: each joint turns about its own place, the next ones go along."""
    pos, joint, weight = level
    rest = np.array(fingers.REST[finger])*[1-2*side, 1, 1]
    first = 1 if finger else 0
    curl = np.cross(rest[first+1]-rest[first], rest[first+2]-rest[first+1])      # the rest pose is bent a little already
    out = pos.astype(float).copy()
    R, t = np.eye(3), np.zeros(3)
    for k in range(3):
        slot = first+k
        spot = rest[slot]
        R2 = turn(curl, degrees[k])
        t = R@(spot-R2@spot)+t
        R = R@R2
        w = (weight*(joint == np.uint32(K.joaat('SKEL_%s_Finger%d%d' % ('LR'[side], finger, slot))))).sum(1)[:, None]
        out += w*(pos@R.T+t-pos)
    return out


def share(level, name):
    _, joint, weight = level
    return (weight*(joint == np.uint32(K.joaat(name)))).sum(1)


def beside(p, a, b):
    """distance of points from the line between two joints"""
    d = b-a
    t = np.clip((p-a)@d/(d@d), 0, 1)
    return np.linalg.norm(p-a-t[:, None]*d, axis=1)


with TemporaryDirectory(prefix='character-fingers-') as tmp:
    tmp = Path(tmp)
    rig = tmp/'rig'
    rig.mkdir()
    pins = {}
    native = {f.joaat(n) for n in f.NATIVE} | {f.joaat(n) for n in GAME}
    fill = sorted({f.joaat('modmee_test_joint_%02d' % i) for i in range(120)}-native)
    full = sorted(native | set(fill[:72-len(native)]))

    def body(table):
        """made-up body files whose joint table holds what `table` says"""
        with patch.object(f, 'palette72', lambda: table):
            for name, (buf, v) in {**f.body_files(2, True), **f.carrier_files()}.items():
                if name.startswith('gilet'):
                    buf, v = textured(buf, v)
                (rig/(name+'.zdd')).write_bytes(buf)
                pins[name] = (v, hashlib.sha256(buf).hexdigest().upper())
    body(full)
    profile = pack.slots()[0]
    count = 0

    def convert(path, on=True):
        global count
        count += 1
        stage = tmp/('stage%d' % count)
        stage.mkdir()
        note = io.StringIO()
        with contextlib.ExitStack() as during:
            during.enter_context(patch.object(autofit, 'REFERENCES', pins))
            during.enter_context(contextlib.redirect_stdout(note))
            during.enter_context(patch.object(pack, 'atlas'))
            during.enter_context(patch.object(pack.installation, 'verify_assets'))
            during.enter_context(patch.object(fingers, 'ON', on))
            during.enter_context(patch.object(wholechar, 'LIMBS_ON_JOINTS', False))
            pack.convert(path, rig, stage, profile)
        convert.printed = note.getvalue().splitlines()
        convert.files = {str(p.relative_to(stage)): p.read_bytes() for p in (stage/'kits').rglob('*') if p.is_file()}
        return decode(stage, profile), pack.import_notes(stage).get('fingers')

    plain = model(tmp/'plain.glb')

    # 0, as in 0.42.7: all of it on the hand, and closing the game's finger moves nothing
    old, said = convert(plain, False)
    assert said is None
    for level in old:
        assert not any(share(level, n).any() for n in GAME)
        for side in (0, 1):
            for d in range(5):
                assert np.array_equal(bent(level, side, d), level[0])

    # 1: every finger on the game's, in all four levels
    new, said = convert(plain)
    assert said == {'L': 5, 'R': 5}, said
    for level in new:
        for side in (0, 1):
            mirror = np.array([1-2*side, 1, 1])
            centre = (np.array(fingers.REST[2][1])*mirror+finished.rest('fr1')[fingers.HAND[side]])/2      # of the palm
            for d in range(5):
                rest = np.array(fingers.REST[d])*mirror
                first = 1 if d else 0
                for k in range(3):
                    s = share(level, 'SKEL_%s_Finger%d%d' % ('LR'[side], d, first+k))
                    skin = level[0][s > .9]
                    assert len(skin) >= 30, (side, d, k, len(skin))
                    far = beside(skin, rest[first+k], rest[first+k+1])
                    assert far.max() < .014, (side, d, k, far.max())
                    assert np.linalg.norm(skin.mean(0)-(rest[first+k]+rest[first+k+1])/2) < .009, (side, d, k)
                tip = np.linalg.norm(level[0]-rest[-1], axis=1) < .012
                assert tip.sum() >= 8, (side, d, tip.sum())
                closed = bent(level, side, d)
                before, after = (np.linalg.norm(p[tip].mean(0)-centre) for p in (level[0], closed))
                if d:
                    assert before > .085 and after < .06, (side, d, before, after)
                # The finger keeps its length and its thickness while it closes.
                last = share(level, 'SKEL_%s_Finger%d%d' % ('LR'[side], d, first+2)) > .99
                a, b = level[0][last], closed[last]
                assert abs(np.linalg.norm(a-a[0], axis=1)-np.linalg.norm(b-b[0], axis=1)).max() < 1e-4
    # The hand hangs on the wrist of the game: the skin that forearm and hand share lies at the end of the game's forearm.
    for level, right in [(x, True) for x in new]+[(x, False) for x in old]:
        for side in (0, 1):
            elbow, wrist = finished.rest('fr1')[[fingers.HAND[side]-1, fingers.HAND[side]]]
            cuff = level[0][(share(level, 'BM_%s_Forearm' % 'LR'[side]) > .2) & (share(level, 'SKEL_%s_Hand' % 'LR'[side]) > .2)]
            assert len(cuff) >= 8 and (np.linalg.norm(cuff.mean(0)-wrist) < .06) == right, (side, right, cuff.mean(0), wrist)
            assert not right or beside(cuff.mean(0)[None], elbow, wrist) < .02, (side, beside(cuff.mean(0)[None], elbow, wrist))
    # Nothing but arms and hands has moved.
    for a, b in zip(old, new):
        ids, weight = a[1], a[2]
        arm = [np.uint32(K.joaat(n % s)) for s in 'LR' for n in ('BM_%s_UpperArm', 'BM_%s_Forearm', 'SKEL_%s_Hand')]
        legs = (weight*np.isin(ids, [np.uint32(K.joaat(n % s)) for s in 'LR' for n in ('BM_%s_Calf', 'BM_%s_Foot')])).sum(1) > .99
        assert len(a[0]) == len(b[0]) and legs.any() and np.linalg.norm(a[0][legs]-b[0][legs], axis=1).max() < .004
    print('PASS each finger lies on the finger joints of the game and closes with them, in all four levels; without the switch no finger joint moves it')

    # Something in the part about the fingers breaks: the character comes in all the same, file for file as without the switch.
    mitts = model(tmp/'mitts.glb', whole={})
    stiff = {}
    for path in (plain, mitts):
        convert(path, False)
        stiff[path] = convert.files
        assert sum(n.endswith('.zdd') for n in convert.files) >= 3 and not any(x.startswith('Fingers') for x in convert.printed)
        convert(path)
        assert convert.files.keys() == stiff[path].keys() and convert.files != stiff[path]
    broken = IndexError('index 5 is out of\nbounds in C:\\some/where')
    note = 'left on the hand, as with imported_fingers=0: IndexError index 5 is out of bounds in C: some where'
    for path, owner, name in ((plain, fingers, 'split'), (plain, fingers, 'hold'), (plain, fingers, 'known'), (plain, fingers, 'fit'),
                              (plain, finger_shape, 'add'), (mitts, finger_shape, 'hand'), (mitts, fingers, 'place')):
        with patch.object(owner, name, side_effect=broken) as part:
            _, said = convert(path)
        assert part.call_count == 1, (name, part.call_count)
        assert convert.files == stiff[path], name
        assert said == note and [x for x in convert.printed if x.startswith('Fingers')] == ['Fingers '+note], (name, said, convert.printed)
    # No memory left, a missing library and a cancel end the import as ever, and so does what breaks beside the fingers.
    for owner, name, error in ((fingers, 'split', MemoryError()), (fingers, 'place', ImportError('no such library')), (fingers, 'hold', KeyboardInterrupt()),
                               (finger_shape, 'add', SystemExit(3)), (C, 'align_arms', ValueError('not the fingers')),
                               (wholechar, 'weights', IndexError('not the fingers'))):
        with patch.object(owner, name, side_effect=error) as part:
            try:
                convert(plain)
            except BaseException as got:
                assert got is error, (name, got)
            else:
                raise AssertionError(name+': the import went on')
        assert part.call_count == 1, (name, part.call_count)
    print('PASS when the part about the fingers breaks, the import goes on as without the switch and says why; anything else ends it as before')

    # The names of the usual programs, joints that only mark the tip, joints inside the palm, two and one joint per finger.
    # From here on without writing the files: fitted skin, weights and joints are looked at directly.
    def fitted(path, on=True, table=None, static=False):
        with contextlib.ExitStack() as during:
            during.enter_context(patch.object(autofit, 'REFERENCES', pins))
            during.enter_context(contextlib.redirect_stdout(io.StringIO()))
            during.enter_context(patch.object(fingers, 'ON', on))
            during.enter_context(patch.object(wholechar, 'LIMBS_ON_JOINTS', False))
            if table or not hasattr(fitted, 'b'):
                fitted.b = autofit.load_rig(rig, 'fr1')
            obj = C.prepare(path, static=static)
            p, _ = fingers.place(obj, fitted.b) if getattr(obj, 'fingers', None) else wholechar.retarget(obj, fitted.b)
        ids = getattr(obj, 'bones', None)
        ids = np.array([K.joaat(n) for n in wholechar.NATIVE], '<u4') if ids is None else ids
        return (p, np.tile(ids, (len(p), 1)), obj.w), obj.credit.get('fingers')

    cases = [(s, dict(style=s)) for s in STYLES]+[
        ('tips', dict(tip=True)), ('palm joints', dict(style='unreal', palm=True)), ('palm and tips', dict(style='unreal', palm=True, tip=True)),
        ('two joints', dict(joints=2)), ('one joint and a tip', dict(joints=1, tip=True)), ('four fingers', dict(digits=(0, 1, 2, 4))),
        ('big hands', dict(size=1.6)), ('small hands', dict(size=.6))]
    for title, kw in cases:
        level, said = fitted(model(tmp/'case.glb', **kw))
        digits = kw.get('digits', range(5))
        assert said == {'L': len(digits), 'R': len(digits)}, (title, said)
        joints = kw.get('joints', 3)
        for side in (0, 1):
            for d in digits:
                rest = np.array(fingers.REST[d])*[1-2*side, 1, 1]
                first = 1 if d else 0
                for k in range(joints):
                    skin = level[0][share(level, 'SKEL_%s_Finger%d%d' % ('LR'[side], d, first+k)) > .9]
                    assert len(skin) >= 30, (title, side, d, k, len(skin))
                    if joints == 3:
                        far = beside(skin, rest[first+k], rest[first+k+1])
                        assert far.max() < .017, (title, side, d, k, far.max())
                tip = np.linalg.norm(level[0]-rest[-1], axis=1) < (.012 if joints == 3 else .035)
                assert tip.any(), (title, side, d)
    print('PASS %d kinds of hands: %s' % (len(cases), ', '.join(t for t, _ in cases)))

    # A file that stops at the wrist: one skin for palm and fingers, all of it on the hand. The shape shows where the fingers are.
    def shaped(title, level, digits, few, much=.9):
        for side in (0, 1):
            mirror = np.array([1-2*side, 1, 1])
            centre = (np.array(fingers.REST[2][1])*mirror+finished.rest('fr1')[fingers.HAND[side]])/2
            own = {d: sum(share(level, 'SKEL_%s_Finger%d%d' % ('LR'[side], d, k)) for k in range(4 if d else 3)) for d in digits}
            for d in digits:
                rest = np.array(fingers.REST[d])*mirror
                first = 1 if d else 0
                for k in range(0 if d else 1, 3):           # the ball of the thumb is shared with the palm
                    skin = level[0][share(level, 'SKEL_%s_Finger%d%d' % ('LR'[side], d, first+k)) > much]
                    assert len(skin) >= few, (title, side, d, k, len(skin))
                    far = beside(skin, rest[first+k], rest[first+k+1])
                    assert far.max() < (.02 if k and much > .8 else .034), (title, side, d, k, far.max())
                assert d or much < .8 or .3 < share(level, 'SKEL_%s_Finger00' % 'LR'[side]).max(), (title, side)
                tip = (np.linalg.norm(level[0]-rest[-1], axis=1) < .012) & (own[d] > .97)
                assert tip.sum() >= 10, (title, side, d, tip.sum())
                closed = bent(level, side, d)
                before, after = (np.linalg.norm(p[tip].mean(0)-centre) for p in (level[0], closed))
                assert not d or before > .085 and after < .06, (title, side, d, before, after)
                moved = np.linalg.norm(closed-level[0], axis=1)
                assert moved[tip].min() > .03, (title, side, d, moved[tip].min())
                for other in digits:
                    if other != d:
                        assert moved[own[other] > .97].max() < .004, (title, side, d, other, moved[own[other] > .97].max())
            # Two thirds of a finger stick out of the palm, as in the game's own hand: there lies the skin between two of them.
            webs = []
            for a, b in zip(digits[1:], digits[2:]):
                both = level[0][(own[a] > .2) & (own[b] > .2)]
                for rest in (np.array(fingers.REST[d][1:])*mirror for d in (a, b)):
                    if len(both):
                        webs.append(np.linalg.norm(both-rest[-1], axis=1).min()/np.linalg.norm(np.diff(rest, axis=0), axis=1).sum())
            assert much < .8 or webs and .58 < min(webs) and max(webs) < .8, (title, side, webs)
    whole = [
        ('straight', {}), ('spread', dict(spread=9)), ('half bent', dict(bend=18)), ('turned about the arm', dict(roll=70)),
        ('all of that', dict(spread=7, bend=14, roll=-40)), ('three long fingers', dict(digits=(0, 1, 2, 4))),
        ('big', dict(size=1.4)), ('small', dict(size=.7))]
    for title, kw in whole:
        level, said = fitted(model(tmp/'whole.glb', whole=kw))
        digits = range(len(kw.get('digits', range(5))))
        assert said == {'L': len(digits), 'R': len(digits)}, (title, said)
        shaped(title, level, digits, 20)
    # The importer gives a figure without any skeleton one of its own, with a rough guess for the wrist: the base of the thumb gets
    # little skin there. A quarter of the thumb hung on the forearm.
    level, said = fitted(model(tmp/'whole.glb', whole={}, skeleton=False), static=True)
    assert said == {'L': 5, 'R': 5}, said
    shaped('no skeleton', level, range(5), 20, .5)
    levels, said = convert(model(tmp/'whole.glb', whole={}))
    assert said == {'L': 5, 'R': 5}, said
    for level in levels:
        shaped('written', level, range(5), 10)
    print('PASS hands without any finger joint, by their shape: %s, and a figure without a skeleton' % ', '.join(t for t, _ in whole))

    # Left as it was: hands without finger joints, with too few, or a body whose table lacks the finger joints
    def same(path, table=None):
        (a, _), (b, said) = fitted(path, False, table), fitted(path)
        assert said is None and all(np.array_equal(x, y) for x, y in zip(a, b))
    same(model(tmp/'none.glb', digits=()))
    same(model(tmp/'two.glb', digits=(0, 1, 2)))
    same(model(tmp/'paws.glb', size=3.2, thick=.02))             # far too big for the game's hand: a mascot keeps its paws
    same(model(tmp/'names.glb', rename=lambda n: 'x%d' % (sum(map(ord, n)) % 9973)))
    same(model(tmp/'mitten.glb', whole=dict(grown=.11)))
    same(model(tmp/'thumbless.glb', whole=dict(digits=(1, 2, 3, 4))))
    same(model(tmp/'thumbless.glb', whole=dict(digits=(1, 2, 3, 4), back=.016)))      # four side by side: the outer one is no thumb
    same(model(tmp/'three.glb', whole=dict(digits=(0, 2, 3))))
    body(sorted({f.joaat(n) for n in f.NATIVE} | set(fill[:72-len(f.NATIVE)])))
    same(plain, True)
    print('PASS a hand whose fingers are not clearly found, or a body without finger joints, comes out exactly as without the switch')

    # The converter program of 0.42.7 knows nothing of the fingers and hands over what it always did, so pack.py looks into modmee.ini
    # itself, as Modmee reads it: the last line with that name counts, and Windows may have saved the file as UTF-16. A file of 0.42.8 or
    # before has no such line, and setup leaves it as it is: then the switch is on, as it is in Modmee.
    class Enough(Exception):
        pass

    def asked(raw, *more, browser=True):
        """whether an import with this modmee.ini (None: there is none) puts the fingers on the joints"""
        plugins = tmp/'plugins'
        plugins.mkdir(exist_ok=True)
        (plugins/'modmee.ini').unlink(missing_ok=True)
        if raw is not None:
            (plugins/'modmee.ini').write_bytes(raw if isinstance(raw, bytes) else raw.encode())
        words = [str(plain), '--rig', str(rig), '--plugins', str(plugins), *more]
        if browser:
            words += ['--browser-sha', hashlib.sha256(plain.read_bytes()).hexdigest(), '--browser-job', str(tmp)]
        with patch.object(sys, 'argv', ['pack.py']+words), patch.object(fingers, 'ON', None), \
                patch.object(pack.installation, 'check_plugins', side_effect=Enough):
            try:
                pack.main()
            except Enough:
                return fingers.ON
        raise AssertionError('the import did not begin')
    on, off = 'imported_fingers=1\n', 'imported_fingers=0\n'
    for raw in (on, ' imported_fingers = 1 \r\nimported_turns=0\r\n', off+on, 'x=1\nimported_fingers=1', 'imported_fingers=on\n', '# größe\n'+on,
                '\ufeff'+on, ('# größe\n'+on).encode('utf-16'), on.encode('utf-16-be'), b'\xff\xfe\x80\n'+on.encode()):
        assert asked(raw) is True, raw
    for raw in (None, '', '# '+off, ';'+off, 'my_'+off, 'imported_fingers\n0\n', 'imported_holds=0\n'):
        assert asked(raw) is True, raw
    for raw in (off, on+off, 'imported_fingers=\n', 'imported_fingers=2\n', off.encode('utf-16')):
        assert asked(raw) is False, raw
    default = re.search(r'\bbool imported_fingers = (true|false);', (ROOT/'source/src/plugin.cpp').read_text(encoding='utf-8'))[1] == 'true'
    assert asked(None) is default, 'the tools and Modmee start with the same value'
    # By hand it is the same file, and the option does it whatever the file says.
    assert asked(on, browser=False) is True and asked(None, browser=False) is True and asked(off, browser=False) is False
    assert asked(off, '--fingers', browser=False) is True
    print('PASS an import takes the switch from modmee.ini, from F5 and by hand, on without a line; the option --fingers does it in any case')
