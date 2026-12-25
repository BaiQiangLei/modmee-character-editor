"""Fingers found by the shape of the hand, for a character whose file has no joints for them (part of imported_fingers).

GUESS: measured against the game's rest skeleton, not yet seen in the running game. Many files stop at the wrist: seventeen
main joints and nothing for the fingers, or one joint for all of them. Their skin still says where the fingers are. Measured
along the skin from the wrist, each finger is a branch of its own that meets the next one only at the web between them.
Five clear branches are a hand, three long ones with a thumb the hand of a cartoon figure. Then each one gets the joints of
the game's finger at the places they have in the game's own hand, and fingers.place goes on as if the file had brought them.
Mittens, paws and hands with anything unclear stay in one piece, as before.
"""
from types import SimpleNamespace

import numpy as np

from tools.fingers import HAND, REST

# How much of a finger, from the first joint that sticks out of the palm to the tip, lies before the web; from the game's own hand,
# where this search finds all ten fingers within 3 mm of the joints.
HIDDEN = [.31, .36, .31, .31, .37]
LEVELS = (.04, .2, .36, .52, .68, .82)


def tree(d, graph):
    """The branches of the skin, seen from the tips: (length, tip, web, vertex at the tip), the longest first."""
    order = np.argsort(-d, kind='stable')
    up, birth, out = np.full(len(d), -1), {}, []
    start, near = graph.indptr, graph.indices

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for i in order:
        if not np.isfinite(d[i]):
            continue
        roots = {root(k) for k in near[start[i]:start[i+1]] if up[k] >= 0}
        if not roots:
            up[i] = i
            birth[i] = d[i]
            continue
        old = max(roots, key=lambda r: (birth[r], -r))
        up[i] = old
        for r in roots-{old}:
            out.append((birth[r]-d[i], birth[r], d[i], int(r), int(old)))
            up[r] = old
    last = {root(i) for i in np.flatnonzero(up >= 0)}
    out.extend((birth[r], birth[r], 0., int(r), -1) for r in last)
    return sorted(out, reverse=True)


def shell(v, faces, on, down):
    """Per piece of skin, the biggest first: its points, how they hang together, and how far each is from the arm."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components, dijkstra
    ids = np.flatnonzero(on)
    at = np.full(len(v), -1)
    at[ids] = np.arange(len(ids))
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = np.unique(np.sort(e[on[e].all(1)], axis=1), axis=0)
    if not len(e):
        return
    size = np.linalg.norm(v[e[:, 0]]-v[e[:, 1]], axis=1)+1e-9
    a, b = at[e[:, 0]], at[e[:, 1]]
    graph = coo_matrix((np.r_[size, size], (np.r_[a, b], np.r_[b, a])), shape=(len(ids),)*2).tocsr()
    _, piece = connected_components(graph, directed=False)
    for k in np.argsort(-np.bincount(piece), kind='stable'):
        mine = np.flatnonzero(piece == k)
        if len(mine) < 40:
            return
        far = v[ids[mine]]@down
        first = mine[far <= far.min()+.06*np.ptp(far)]
        d = dijkstra(graph, directed=False, indices=first, min_only=True)
        yield ids, graph, d


def middle(p, d, edges, level):
    """The middle of the ring of skin at this distance from the arm."""
    a, b = edges[(d[edges[:, 0]] < level) & (d[edges[:, 1]] >= level)].T
    if not len(a):
        return None
    t = ((level-d[a])/(d[b]-d[a]))[:, None]
    ring = p[a]*(1-t)+p[b]*t
    return (ring.min(0)+ring.max(0)+2*ring.mean(0))/4


def digit(v, ids, graph, d, tip, web):
    """One finger: its skin, and the line through its middle from the web to the tip."""
    skin, todo = {tip}, [tip]
    while todo:
        i = todo.pop()
        for k in graph.indices[graph.indptr[i]:graph.indptr[i+1]]:
            if d[k] > web and k not in skin:
                skin.add(k)
                todo.append(k)
    skin = np.array(sorted(skin))
    if len(skin) < 5:
        return None
    rows = np.repeat(np.arange(graph.shape[0]), np.diff(graph.indptr))
    inside = np.zeros(len(d), bool)
    inside[skin] = True
    edges = np.column_stack([rows, graph.indices])[inside[graph.indices]]
    p, long_ = v[ids], d[tip]-web
    line = [c for c in (middle(p, d, edges, web+t*long_) for t in LEVELS) if c is not None]
    if len(line) < 3:
        return None
    line = np.array(line)
    ahead = line[-1]-line[-3]
    ahead = ahead/max(np.linalg.norm(ahead), 1e-9)
    reach = np.quantile((p[skin]-line[-1])@ahead, .98)
    line = np.vstack([line, line[-1]+ahead*max(reach, 0)])
    return SimpleNamespace(skin=skin, line=line, tip=d[tip], web=web, long=np.linalg.norm(np.diff(line, axis=0), axis=1).sum(),
                           out=np.clip((d[skin]-web)/(.3*long_), 0, 1))


def along(line, way):
    """The point so far along a line; before its start and behind its end straight on."""
    step = np.linalg.norm(np.diff(line, axis=0), axis=1)
    at = np.r_[0, np.cumsum(step)]
    k = int(np.clip(np.searchsorted(at, way, 'right')-1, 0, len(step)-1))
    return line[k]+(line[k+1]-line[k])*((way-at[k])/max(step[k], 1e-9))


def hand(v, faces, on, elbow, wrist):
    """The fingers of one hand, thumb first, each with its joints from the palm outwards. None when they are not clear."""
    down = wrist-elbow
    down = down/max(np.linalg.norm(down), 1e-9)
    for ids, graph, d in shell(v, faces, on, down):
        found = tree(d, graph)
        top = found[0][1]
        long_ = [row for row in found[1:] if row[0] > .1*top]
        if len(long_) > 4 and long_[4][0] < .5*long_[3][0]:
            long_ = long_[:4]                       # what is left is a cuff or a bump
        if len(long_) not in (3, 4):
            continue
        rows = found[:1]+long_
        # A branch ends where it meets the first of the others.
        webs = [max([r[2]]+[s[2] for s in rows if s[4] == r[3]]) for r in rows]
        digits = [digit(v, ids, graph, d, r[3], w) for r, w in zip(rows, webs)]
        if None in digits:
            continue
        got = sort(digits, wrist)
        if got is not None:
            return got, ids
    return None


def sort(digits, wrist):
    """Thumb, then the long fingers from the one beside it to the little one."""
    thumb = min(digits, key=lambda g: g.tip+g.web)
    rest = [g for g in digits if g is not thumb]
    base = np.array([g.line[0] for g in rest])
    across = np.linalg.svd(base-base.mean(0))[2][0]
    if (thumb.line[0]-base.mean(0))@across > 0:
        across = -across
    rest = [rest[k] for k in np.argsort(base@across)]
    way = [(g.line[-1]-g.line[0])/np.linalg.norm(g.line[-1]-g.line[0]) for g in rest]
    mean = np.mean(way, 0)
    mean = mean/np.linalg.norm(mean)
    own = thumb.line[-1]-thumb.line[0]
    size = [g.long for g in rest]
    if (min(w@mean for w in way) < np.cos(np.radians(40)) or max(size) > 2.6*min(size)
            or np.linalg.norm(thumb.line[0]-wrist) > .95*np.linalg.norm(base-wrist, axis=1).mean()
            or own@mean/np.linalg.norm(own) > np.cos(np.radians(8)) and thumb.web > .8*min(g.web for g in rest)):
        return None
    return [thumb]+rest


def joints(digits, wrist):
    """Where the joints of the game's fingers sit in these: (slots, places, end) per finger."""
    out = []
    for k, g in enumerate(digits):
        game = np.linalg.norm(np.diff(REST[k][1:] if k else REST[k], axis=0), axis=1)
        if k:
            whole = g.long/(1-HIDDEN[k])
            steps = np.r_[0, np.cumsum(game)]/game.sum()*whole-(whole-g.long)
            out.append(([1, 2, 3], [along(g.line, s) for s in steps[:3]], g.line[-1]))
        else:                                       # of the thumb the last joint and a little of the one before it stick out
            whole = g.long/(1-HIDDEN[0])
            steps = np.r_[0, np.cumsum(game[1:])]/game[1:].sum()*whole-(whole-g.long)
            first, second = along(g.line, steps[0]), along(g.line, steps[1])
            out.append(([0, 1, 2], [wrist+.39*(first-wrist), first, second], g.line[-1]))
    return out


def ramp(way, at, half):
    """0 before a joint, 1 behind it, half of each at the joint itself."""
    return np.clip((way-at)/(2*max(half, 1e-6))+.5, 0, 1)


def beside(p, line):
    """How far along a line of joints each point is (less than 0 before the first) and how far beside it."""
    best = np.full(len(p), np.inf)
    way = np.zeros(len(p))
    done = 0.
    for k, (a, b) in enumerate(zip(line, line[1:])):
        size = np.linalg.norm(b-a)
        t = (p-a)@(b-a)/max(size*size, 1e-12)
        far = np.linalg.norm(p-(a+np.clip(t, 0, 1)[:, None]*(b-a)), axis=1)
        near = far < best
        best[near] = far[near]
        way[near] = done+size*np.clip(t[near], None if k == 0 else 0, None if k == len(line)-2 else 1)
        done += size
    return way, best


def share(p, digits, rows, places):
    """What each point of the hand's skin follows: one column per joint of each finger, in their order. The rest is the palm's."""
    out = np.zeros((len(p), sum(len(s) for s, _, _ in places)))
    tracks, knuckles = [], []
    for slots, at, end in places:
        line = np.array([*at, end])
        size = np.linalg.norm(np.diff(line, axis=0), axis=1)
        tracks.append((*beside(p, line), size))
        knuckles.append(line[1] if slots[0] == 0 else line[0])
    owner = np.full(len(p), -1)
    for k, mine in enumerate(rows):
        owner[mine] = k
    gap = np.mean(np.linalg.norm(np.diff(knuckles[1:], axis=0), axis=1))
    near = np.array([t[1] for t in tracks[1:]])
    side = np.exp(-(near**2-near.min(0)**2)/(2*(.3*gap)**2))    # skin between two knuckles goes with both
    side /= side.sum(0)
    # The ball of the thumb: all of it on the line of its joints, less and less towards the palm.
    way, far, size = tracks[0]
    room = np.linalg.norm(knuckles[0]-knuckles[1])
    ball = np.clip((.75*room-far)/(.45*room), 0, 1)
    ball = np.where(owner == 0, 1., np.where(owner > 0, 0., ball))
    first = 0
    for k, ((slots, _, _), (way, _, size)) in enumerate(zip(places, tracks)):
        if k:
            much = np.where(owner == k, 1., np.where(owner >= 0, 0., side[k-1]*(1-ball)))
            half = [.5*HIDDEN[k]*size.sum()]
        else:
            much, half = ball, [.35*size[0]]
        half += [.22*min(size[i-1], size[i]) for i in range(1, len(slots))]
        starts = np.r_[0, np.cumsum(size)][:len(slots)]
        over = [ramp(way, a, h) for a, h in zip(starts, half)]
        if k == 0:
            over[0] = np.where(owner == 0, 1., over[0])
        for i in range(len(slots)):
            here = over[i]*np.prod(over[:i], axis=0)
            then = here*over[i+1] if i+1 < len(slots) else 0.
            out[:, first+i] = much*(here-then)
        first += len(slots)
    return out


def add(obj):
    """After the arms are posed: each hand the file gave no fingers gets those its shape shows."""
    from scipy.spatial import cKDTree
    f = getattr(obj, 'fingers', None)
    if f is None:
        f = SimpleNamespace(hands=[], columns=17, w=obj.w.copy(),
                            ghost=SimpleNamespace(v=np.zeros((0, 3)), w=np.zeros((0, 17)), joints=obj.joints.copy()))
    faces = obj.inv[obj.faces]
    new = []
    for side, column in enumerate(HAND):
        if any(h.side == side for h in f.hands):
            continue
        wrist = obj.joints[column]
        got = hand(obj.v, faces, obj.w[:, column] > .5, obj.joints[column-1], wrist)
        if got is None:
            continue
        digits, ids = got
        places = joints(digits, wrist)
        for g in digits:            # what sticks out of the palm hangs on the hand alone, not on the forearm too
            skin = ids[g.skin]
            other = f.w[skin]*g.out[:, None]
            other[:, column] = 0
            f.w[skin] -= other
            f.w[skin, column] += other.sum(1)
        mine = np.flatnonzero(obj.w[:, column] > 0)
        seat = np.full(len(obj.v), -1)
        seat[ids] = np.arange(len(ids))
        columns = share(obj.v[ids], digits, [g.skin for g in digits], places)
        found = SimpleNamespace(side=side, fingers=[], at=[], rows=None, shape=True)
        new.append((found, column, places, mine, seat, columns, ids))
    if not new:
        return obj
    for found, column, places, mine, seat, columns, ids in new:
        # Towards the wrist, where the arm has the greater share: as the nearest skin of the hand.
        row = np.where(seat[mine] >= 0, seat[mine], cKDTree(obj.v[ids]).query(obj.v[mine])[1])
        rows = columns[row]*f.w[mine, column][:, None]
        full = np.zeros((len(obj.v), columns.shape[1]))
        full[mine] = rows
        f.w[mine, column] -= rows.sum(1)
        f.w = np.column_stack([f.w, full])
        for k, (slots, at, end) in enumerate(places):
            c = SimpleNamespace(finger=k, slots=slots, joints=[], end=end, columns=[], points=[])
            for p in at:
                c.columns.append(f.columns)
                f.columns += 1
                c.points.append(len(found.at))
                found.at.append(p)
            c.points.append(len(found.at))
            found.at.append(end)
            found.fingers.append(c)
        start = len(f.ghost.v)
        found.rows = slice(start, start+len(found.at))
        f.ghost.v = np.vstack([f.ghost.v, found.at])
        f.ghost.w = np.vstack([f.ghost.w, np.tile(np.eye(17)[column], (len(found.at), 1))])
        f.hands.append(found)
    f.w = np.maximum(f.w, 0)
    obj.fingers = f
    return obj
