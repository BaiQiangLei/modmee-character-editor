"""The older clothing import (tools/clothing) reads a stranger's model without asking for more memory than the model holds.

Its model library (trimesh 4 and 5) makes an array for every accessor as large as the file says, also when the accessor names no
data at all, and load_model made a copy of a mesh for every node it hangs on. trimesh 5 also asks for as much memory as the next
part of a .glb says it is long, before it looks. The import runs beside the game and its process has no memory limit. The stand-in
below does the same with a file's numbers as the library does, but only counts the bytes.
"""
import json
import struct
import sys
import tracemalloc
import types
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools/clothing/app'))
sys.dont_write_bytecode = True
from gta6imp import autofit  # noqa: E402

SHAPE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
KIND = {5121: '<u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
MB = 1 << 20
asked = 0


class Mesh:
    def __init__(self, v, f):
        self.vertices, self.faces, self.visual = v, f, None
        self.vertex_normals = np.tile([0., 0., 1.], (len(v), 1))


class Graph:
    def __init__(self, nodes):
        self.at = {'node %d' % i: 'mesh %d' % n['mesh'] for i, n in enumerate(nodes) if 'mesh' in n}
        self.nodes_geometry = list(self.at)

    def __getitem__(self, name):
        return np.eye(4), self.at[name]


def library(source, file_type=None, force=None, process=None):
    """what trimesh does with the parts of a .glb (exchange/gltf: load_glb) and with accessors (_read_buffers): the bytes it asks
    for are counted, not taken"""
    global asked
    raw = Path(source).read_bytes() if isinstance(source, str) else source.read()
    if raw[:4] == b'glTF':
        n, _ = struct.unpack_from('<II', raw, 12)
        js, data, at = json.loads(raw[20:20+n]), [], 20+n
        while at+8 <= len(raw):
            n, kind = struct.unpack_from('<I4s', raw, at)
            asked, at = asked+n, at+8+n
            if at > len(raw):
                raise ValueError('chunk was not expected length!')
            if kind == b'BIN\0':
                data.append(raw[at-n:at])
    else:
        js = json.loads(raw)
        data = [(Path(source).parent/b['uri']).read_bytes() for b in js['buffers']]
    views = js.get('bufferViews', [])
    asked += sum(v['byteLength'] for v in views)
    asked += sum(a['count']*SHAPE[a['type']]*np.dtype(KIND[a['componentType']]).itemsize for a in js['accessors'])

    def rows(k):
        a = js['accessors'][k]
        v = views[a['bufferView']]
        at = v.get('byteOffset', 0)+a.get('byteOffset', 0)
        return np.frombuffer(data[v['buffer']], KIND[a['componentType']], a['count']*SHAPE[a['type']], at).reshape(-1, SHAPE[a['type']])
    meshes = {}
    for i, m in enumerate(js['meshes']):
        p = m['primitives'][0]
        if 'bufferView' in js['accessors'][p['attributes']['POSITION']]:
            meshes['mesh %d' % i] = Mesh(rows(p['attributes']['POSITION']), rows(p['indices']).reshape(-1, 3))
    return types.SimpleNamespace(graph=Graph(js['nodes']), geometry=meshes)


sys.modules['trimesh'] = types.SimpleNamespace(load=library)


def model(points=8, faces=12, nodes=1, extra=(), views=1):
    """a small whole model: points round a box, faces over them; extra = further accessors, views = copies of the same view"""
    v = (np.arange(points*3, dtype='<f4').reshape(-1, 3) % 7)/7
    f = (np.arange(faces*3, dtype='<u4') % points)
    blob = v.tobytes()+f.tobytes()
    js = dict(asset=dict(version='2.0'), buffers=[dict(byteLength=len(blob))],
              bufferViews=[dict(buffer=0, byteLength=v.nbytes)]*views+[dict(buffer=0, byteOffset=v.nbytes, byteLength=f.nbytes)],
              accessors=[dict(bufferView=0, componentType=5126, count=points, type='VEC3'),
                         dict(bufferView=views, componentType=5125, count=faces*3, type='SCALAR'), *extra],
              meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
              nodes=[dict(mesh=0)]*nodes, scenes=[dict(nodes=list(range(nodes)))], scene=0)
    return js, blob, v, f.reshape(-1, 3)


def write(path, js, blob, tail=b''):
    if path.suffix == '.gltf':
        js = dict(js, buffers=[dict(js['buffers'][0], uri='model.bin')])
        path.with_name('model.bin').write_bytes(blob)
        path.write_text(json.dumps(js))
        return
    t = json.dumps(js).encode()
    t += b' '*(-len(t) % 4)
    path.write_bytes(b'glTF'+struct.pack('<II', 2, 28+len(t)+len(blob)+len(tail))+struct.pack('<I4s', len(t), b'JSON')+t
                     + struct.pack('<I4s', len(blob), b'BIN\0')+blob+tail)


def run(path):
    """-> (the model or None, why not, MB the library was asked for, MB this process took at most)"""
    global asked
    asked = 0
    tracemalloc.start()
    try:
        m, why = autofit.load(path), ''
    except Exception as e:
        m, why = None, '%s: %s' % (type(e).__name__, e)
    most = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return m, why, asked/MB, most/MB


wrong, checks = [], 0


def check(name, good, said):
    global checks
    checks += 1
    print('%-4s %s: %s' % ('ok' if good else 'BAD', name, said))
    if not good:
        wrong.append(name)


nothing = dict(componentType=5126, type='VEC3')  # an accessor that names no data: allowed, it means zeros
with TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # models as people make them: every kind of file, one with a packed mesh's accessor that names no data, and two with something
    # behind the last part that a reader has to leave alone
    for name, ext, given in (('a .glb', '.glb', {}), ('a .vrm', '.vrm', {}), ('a .gltf with its .bin', '.gltf', {}),
                             ('200,000 points', '.glb', dict(points=200000, faces=100000)),
                             ('three copies of a mesh', '.glb', dict(points=900, faces=1500, nodes=3)),
                             ('an accessor without data', '.glb', dict(extra=[dict(nothing, count=60000)])),
                             ('seven bytes behind the last part', '.glb', dict(tail=b'\xff'*7)),
                             ('a part of a kind of its own', '.glb', dict(tail=struct.pack('<I4sI', 4, b'MINE', 1)))):
        tail = given.pop('tail', b'')
        js, blob, v, f = model(**given)
        write(tmp/('model'+ext), js, blob, tail)
        m, why, _, _ = run(tmp/('model'+ext))
        n = given.get('nodes', 1)
        want = np.concatenate([f+k*len(v) for k in range(n)])
        good = m is not None and np.array_equal(m['V'], np.tile(v.astype(float), (n, 1))) and np.array_equal(m['F'], want)
        check(name, good, why or '%d points, %d triangles' % (len(m['V']), len(m['F'])))
    # models that ask for far more than they hold
    for name, given in (('2,000,000,000 points without data', dict(extra=[dict(nothing, count=2*10**9)])),
                        ('the same, evened out by a count below zero', dict(extra=[dict(nothing, count=n) for n in (2*10**9, -2*10**9)])),
                        ('5000 accessors over the same bytes', dict(points=30000, extra=[dict(nothing, bufferView=0, count=30000)]*5000)),
                        ('5000 views of the same bytes', dict(points=30000, views=5000)),
                        ('a mesh on 1500 nodes', dict(points=1000, faces=1000, nodes=1500)),
                        ('nine stray bytes behind the last part', dict(last=struct.pack('<I', 4*10**9)+b'\x9c\x11\x07\x42\0')),
                        ('a first part of 4 GB', dict(first=4*10**9))):
        first, last = given.pop('first', None), given.pop('last', b'')
        js, blob, _, _ = model(**given)
        write(tmp/'model.glb', js, blob, last)
        if first:
            raw = (tmp/'model.glb').read_bytes()
            (tmp/'model.glb').write_bytes(raw[:12]+struct.pack('<I', first)+raw[16:])
        m, why, lib, most = run(tmp/'model.glb')
        size = (tmp/'model.glb').stat().st_size/1024
        check(name, m is None and lib < 1024 and most < 64,
              '%d KB, the library was asked for %d MB, the import took %d MB, %s' % (size, lib, most, why[:80] or 'not refused'))
if wrong:
    sys.exit('older import: %d of %d wrong: %s' % (len(wrong), checks, ', '.join(wrong)))
print('older import: 8 whole models read, 7 that ask for far more than they hold refused')
