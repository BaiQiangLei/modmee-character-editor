"""Fingers of an imported character on the game's own finger joints.

Measured against the game's rest skeleton and seen right in the game on 25 December 2026. On since 0.42.9: modmee.ini
imported_fingers=0 turns it off for the next import, and pack.py --fingers does it whatever the file says. Without it the skin
of a finger hangs on the hand, as in 0.42.8 and before, and the finger stays as stiff as the file made it. With it every
finger the file has joints for is laid onto the finger of the game's rest skeleton, joint on joint and with the palm turned
the same way, and its skin hangs on the game's finger joints. Where the file stops at the wrist, finger_shape.py finds the
fingers by the shape of the hand and gives them their joints first. A hand whose fingers are not clearly found stays as it was.
When something in here breaks, the character comes in without it, as with imported_fingers=0 (alone, pack.fitted).
"""
from contextlib import contextmanager
import re
from types import SimpleNamespace
import unicodedata

import numpy as np

ON = False

# The left hand of the FR1 rest skeleton in metres, axes as in finished.REST, right hand mirrored. Per finger, thumb first:
# its joints from the palm outwards, then the end of the skin at its tip, which has no joint. The first joint of the four
# long fingers lies inside the palm, near the wrist.
REST = [
    [[.5057, -.1844, .0313], [.5030, -.2279, .0180], [.5041, -.2526, -.0008], [.5066, -.2716, -.0222]],
    [[.5187, -.1819, .0381], [.5477, -.2295, .0124], [.5567, -.2573, -.0192], [.5533, -.2673, -.0402], [.5448, -.2740, -.0633]],
    [[.5242, -.1739, .0343], [.5595, -.2112, .0028], [.5735, -.2388, -.0319], [.5698, -.2508, -.0560], [.5611, -.2604, -.0808]],
    [[.5280, -.1659, .0315], [.5637, -.1951, -.0071], [.5784, -.2136, -.0372], [.5751, -.2243, -.0605], [.5643, -.2323, -.0824]],
    [[.5311, -.1573, .0260], [.5653, -.1791, -.0164], [.5779, -.1866, -.0410], [.5788, -.1930, -.0602], [.5716, -.2001, -.0798]],
]
HAND = (7, 10)          # the left and the right hand among the seventeen main joints (wholechar.NAMES)
WORDS = (('thumb', '親指'), ('index', 'pointer', 'forefinger', '人指', '人差'), ('mid', '中指'), ('ring', '薬指'),
         ('pink', 'little', '小指'))
PALM = re.compile('meta|carpal|palm|inhand|in_hand')
TIP = re.compile('end|tip|nub|eff|top')


class Broken(Exception):
    """The part about the fingers broke, not the import."""


@contextmanager
def alone():
    """Around each step that is about the fingers only. No memory left and a missing library are about the whole import and
    go through as they are. So does a cancel, which is no Exception."""
    try:
        yield
    except (MemoryError, ImportError):
        raise
    except Exception as error:
        raise Broken from error


def plain(name):
    return unicodedata.normalize('NFKC', str(name or '')).split('|')[-1].split(':')[-1].lower()


def says(name):
    """The finger a joint's name speaks of: 0 the thumb to 4 the little finger. None when it speaks of none."""
    text = plain(name)
    return next((k for k, words in enumerate(WORDS) if any(w in text for w in words)), None)


def counted(names):
    """Rigs that number their fingers. Biped and Source: Finger0, Finger01, Finger02 is the thumb, Finger1, Finger11 the next."""
    found = {k: int(m[1]) for k, name in names.items() if (m := re.search(r'finger[ _.-]*(\d)', plain(name)))}
    every = set(found.values())
    first = 0 if 0 in every else 1
    return {k: n-first for k, n in found.items() if n-first < 5} if first == 0 or every == {1, 2, 3, 4, 5} else {}


def chain(members, above):
    """The longest line of joints among those of one finger, from the palm outwards. Helpers beside it are left out."""
    up = {}
    for k in members:
        n = above[k]
        while n >= 0 and n not in members:
            n = above[n]
        up[k] = n
    best = {}
    def line(k):
        if k not in best:
            best[k] = [k]+max((line(c) for c in members if up[c] == k), key=len, default=[])
        return best[k]
    return max((line(k) for k in sorted(members) if up[k] < 0), key=len, default=[])


def find(raw, above, place, groups, load, points, owner):
    """The fingers of both hands: joint numbers per finger from the palm outwards, with the slot each one takes in the game
    and the point where the finger ends. A hand needs at least three long fingers."""
    hands = []
    for side, hand in enumerate(HAND):
        below = {}
        for k in (k for k, g in enumerate(groups) if g == hand):
            top = k
            while above[top] >= 0 and groups[above[top]] == hand:
                top = above[top]
            below.setdefault(top, []).append(k)
        if not below:
            continue
        wrist, mine = max(below.items(), key=lambda row: (len(row[1]), -row[0]))
        # Below the wrist only: what its own name says is no finger.
        mine = [k for k in mine if k != wrist]
        said = {k: says(raw[k]) for k in mine}
        if all(v is None for v in said.values()):
            said = counted({k: raw[k] for k in mine})
        fingers = []
        for f in range(5):
            line = chain({k for k, v in said.items() if v == f}, above)
            total = sum(load[k] for k in line)
            if total < 1e-3:
                continue
            # The last joint of many rigs only marks the tip: no skin, or its name says so.
            end = None
            while len(line) > 1 and (load[line[-1]] < .002*total or len(line) > 3 and TIP.search(plain(raw[line[-1]]))):
                end = place[line.pop()]
            slots = list(range(len(line)))
            if f:
                near, far = [np.linalg.norm(place[k]-place[wrist]) for k in line[:2]] if len(line) > 2 else (1, 1)
                inside = near < .5*far or len(line) > 2 and bool(PALM.search(plain(raw[line[0]])))
                slots = [s+(not inside) for s in slots]
            slots = [s for s in slots if s < (4 if f else 3)]
            line = line[:len(slots)]
            last = place[line[-1]]
            before = last-place[line[-2] if len(line) > 1 else wrist]
            step = np.linalg.norm(before)
            skin = points[owner == line[-1]]-last
            middle = skin.mean(0) if len(skin) > 3 else np.zeros(3)
            # Where the last joint points: to the tip, or to the middle of its skin, or on as the finger went.
            along = next((d for d in (np.zeros(3) if end is None else end-last, middle)
                          if np.linalg.norm(d) > .1*step and np.dot(d, before) > .3*step*np.linalg.norm(d)), before)
            if min(step, np.linalg.norm(along)) < 1e-9:
                continue
            along = along/np.linalg.norm(along)
            # As far as its own skin reaches, so that the tip ends where the game's does.
            reach = float(np.quantile(skin@along, .98)) if len(skin) > 3 else 0.
            if reach < .1*step:
                reach = np.linalg.norm(end-last) if end is not None else .6*step
            fingers.append(SimpleNamespace(finger=f, joints=line, slots=slots, end=last+along*reach))
        if sum(c.finger > 0 for c in fingers) >= 3:
            hands.append(SimpleNamespace(side=side, fingers=fingers))
    return hands


def split(j, b, graph, body, tables):
    """A column of weights of its own for each finger joint, behind the seventeen. Returns (tables, hands), hands None
    when there is nothing to do: then everything stays as it was."""
    from tools import custom_rig as C
    nodes, skin = body.nodes, C.pick(j['skins'], body.main)
    mats = C.bind_matrices(j, b, skin)
    flat = abs(np.linalg.det(mats[:, :3, :3])) < 1e-18
    place = np.linalg.inv(np.where(flat[:, None, None], np.eye(4), mats))[:, :3, 3]
    raw = [str(j['nodes'][n].get('name') or '') for n in nodes]
    # A VRM names the joints of its fingers in a table of its own, whatever the nodes are called.
    ext = j.get('extensions', {})
    human = ext.get('VRMC_vrm', {}).get('humanoid', {}).get('humanBones', {})
    human = human or {row['bone']: row for row in ext.get('VRM', {}).get('humanoid', {}).get('humanBones', [])}
    for label, row in human.items():
        if says(label) is not None and row.get('node') in body.order:
            raw[body.order[row['node']]] = label
    above = []
    for n in nodes:
        up = body.above(body.parent.get(n))
        above.append(-1 if up is None else up)
    groups = [int(g) for g in body.groups]
    load, points, owner = np.zeros(len(nodes)), [], []
    for i, (_, matrix) in tables.items():               # hands are often a mesh of their own with a skin of its own
        ids = np.array([body.order[n] for n in C.pick(j['skins'], i)['joints']])
        weight, at, holder = C.skin_load(j, b, graph, i, len(ids))
        np.add.at(load, ids, weight)
        points.append(at if matrix is None else at@matrix[:3, :3].T+matrix[:3, 3])
        owner.append(ids[holder])
    hands = find(raw, above, place, groups, load, np.vstack(points), np.concatenate(owner))
    if not hands:
        return tables, None
    column = 17
    own = {}
    for hand in hands:
        hand.at = []
        for c in hand.fingers:
            c.columns, c.points = [], []
            for k in c.joints:
                own[k] = column
                c.columns.append(column)
                c.points.append(len(hand.at))
                hand.at.append(place[k])
                column += 1
            c.points.append(len(hand.at))
            hand.at.append(c.end)
    mapping = np.array(groups)
    for k in range(len(nodes)):
        n = k
        while n >= 0 and n not in own and groups[n] == groups[k]:
            n = above[n]
        if n in own:
            mapping[k] = own[n]         # helpers and tips follow the finger joint they hang on
    out = {body.main: (mapping, tables[body.main][1])}
    for i in tables:
        if i != body.main:
            ids = C.pick(j['skins'], i)['joints']
            out[i] = (mapping[[body.order[n] for n in ids]], tables[i][1])
    body.groups = mapping
    return out, SimpleNamespace(hands=hands, columns=column)


def hold(obj, found, axes):
    """While arms are posed the fingers count as part of their hand. Their joints go along as points on it."""
    obj.fingers = found
    found.w, w = obj.w, obj.w[:, :17].copy()
    at, shares, row = [], [], 0
    for hand in found.hands:
        hand.rows = slice(row, row+len(hand.at))
        row += len(hand.at)
        for c in hand.fingers:
            w[:, HAND[hand.side]] += obj.w[:, c.columns].sum(1)
        at.append(axes(np.array(hand.at)))
        shares.append(np.tile(np.eye(17)[HAND[hand.side]], (len(hand.at), 1)))
    obj.w = w
    found.ghost = SimpleNamespace(v=np.vstack(at), w=np.vstack(shares), joints=obj.joints.copy())


def drop(obj, hand):
    """This hand stays one piece, as without the switch."""
    f = obj.fingers
    for c in hand.fingers:
        f.w[:, HAND[hand.side]] += f.w[:, c.columns].sum(1)
        f.w[:, c.columns] = 0.
    f.hands = [h for h in f.hands if h is not hand]


def names(hand):
    return {k: 'SKEL_%s_Finger%d%d' % ('LR'[hand.side], c.finger, s) for c in hand.fingers for k, s in zip(c.columns, c.slots)}


def known(obj, b):
    """Only what the game's body has a joint for. Returns whether a finger is left."""
    from gta6imp import autokit as K
    palette = {int(h) for d in b.parts for h in K.palettes(d)[0]}
    for hand in list(obj.fingers.hands):
        if any(K.joaat(n) not in palette for n in names(hand).values()):
            drop(obj, hand)
    if not obj.fingers.hands:
        obj.fingers = None
    return obj.fingers is not None


def frame(along, across):
    """Axes of a palm: towards the knuckles, across them, and out of it."""
    x = along/np.linalg.norm(along)
    z = np.cross(along, across)
    z = z/np.linalg.norm(z)
    return np.column_stack([x, np.cross(z, x), z])


def swing(a, c):
    """The smallest turn that brings direction a to direction c."""
    a, c = a/np.linalg.norm(a), c/np.linalg.norm(c)
    v, cos = np.cross(a, c), float(np.dot(a, c))
    if cos < -.999:
        raise ValueError('a finger points the other way')
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3)+k+k@k/(1+cos)


def fit(hand, q, wrist, goal):
    """How palm and finger pieces of one hand move: per column (from, matrix, to). None when the hand is too different."""
    game = [np.array(r)*[1-2*hand.side, 1, 1] for r in REST]
    long = [c for c in hand.fingers if c.finger]
    knuckle = [q[c.points[c.slots.index(1)]] for c in long]
    aim = [game[c.finger][1] for c in long]
    a, l = np.mean(knuckle, 0)-wrist, knuckle[-1]-knuckle[0]
    A, L = np.mean(aim, 0)-goal, aim[-1]-aim[0]
    if np.linalg.norm(a) < 1e-3 or np.linalg.norm(np.cross(a, l)) < 1e-5:
        return None
    E, G = frame(a, l), frame(A, L)
    turn = G@E.T
    wide = np.dot(G[:, 1], L)/np.dot(E[:, 1], l)            # the space between the fingers sets how thick they become
    tall = np.linalg.norm(A)/np.linalg.norm(a)
    if not (.4 < wide < 2.5 and .4 < tall < 2.5) or np.trace(turn) < 1+2*np.cos(np.radians(100)):
        return None
    palm = np.column_stack([A, L, G[:, 2]*wide])@np.linalg.inv(np.column_stack([a, l, E[:, 2]]))
    if np.linalg.svd(palm)[1].max() > 3:
        return None
    pieces = {HAND[hand.side]: (wrist, palm, goal)}
    for c in hand.fingers:
        for i, (column, slot) in enumerate(zip(c.columns, c.slots)):
            if c.finger and slot == 0:
                pieces[column] = pieces[HAND[hand.side]]    # inside the palm
                continue
            here, there = q[c.points[i]], game[c.finger][slot]
            old = q[c.points[i+1]]-here
            stop = game[c.finger][slot+1]
            new = stop-there
            size = np.linalg.norm(new)
            if i == len(c.columns)-1:                       # fewer joints than the game's finger: the last one takes the rest
                size += sum(np.linalg.norm(np.diff(game[c.finger][slot+1:], axis=0), axis=1))
            long_ = np.linalg.norm(old)
            if long_ < 1e-6:
                return None
            x = old/long_
            grow = np.clip(size/long_, .4, 2.5)
            try:
                R = swing(turn@x, new)@turn
            except ValueError:
                return None
            pieces[column] = here, R@(wide*np.eye(3)+(grow-wide)*np.outer(x, x)), there
    return pieces


def place(obj, b):
    """wholechar.retarget with the hands on the game's: each piece by itself, mixed by the skin's own weights."""
    from gta6imp import autokit as K
    from tools import wholechar as W
    f = obj.fingers
    while known(obj, b):
        _, goal = p, t = W.retarget(obj, b)
        every = np.vstack([obj.v, f.ghost.v, obj.joints])
        q = W.retarget(SimpleNamespace(v=every, joints=obj.joints, fingers=f), b)[0][len(obj.v):]
        wrists = q[-17:]
        moves = [fit(hand, q[hand.rows], wrists[HAND[hand.side]], goal[HAND[hand.side]]) for hand in f.hands]
        if None in moves:
            drop(obj, f.hands[moves.index(None)])
            continue
        out = p.copy()
        for pieces in moves:
            for column, (here, matrix, there) in pieces.items():
                w = f.w[:, column]
                on = w > 0
                out[on] += w[on, None]*((p[on]-here)@matrix.T+there-p[on])
        label, main = dict(enumerate(W.NATIVE)), {k: k for k in range(17)}
        for hand in f.hands:
            label.update(names(hand))
            main.update({k: HAND[hand.side] for k in names(hand)})
        used = sorted(label)
        obj.w = f.w[:, used]
        obj.bones = np.array([K.joaat(label[k]) for k in used], '<u4')
        obj.main = np.array([main[k] for k in used])
        obj.credit['fingers'] = {'LR'[h.side]: len(h.fingers) for h in f.hands}
        print('Fingers on the joints of the game:', obj.credit['fingers'])
        return out, t
    return W.retarget(obj, b)
