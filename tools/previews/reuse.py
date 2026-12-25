"""What setup can use again of an earlier run of Build pictures: finished pictures and the index of the game's files.

A picture lies under a key that holds what changes it and nothing else: the game's files, three.js, the way it is drawn and its piece.
Up to 0.42.6 the scripts of setup, Python, Pillow, Node and the browser's file were in it too, so every update of Edge or Chrome made
all pictures again. The idea comes from pull requests #141 and #142 by gabriel-laurino.
"""
from pathlib import PurePosixPath
import re
import shutil
import sys
import uuid

from bundle import digest, encode, filehash, image, patient
from export import HERE
import inputs

# The way pictures are drawn. One more when a change makes a picture look different: then all of them are made again, once.
DRAWING=1
# The scripts that draw, with the checksum (line ends as LF) of each text that draws what DRAWING says. tests/picture_cache.py is red
# as long as a changed one is not entered here: a new number above when pictures change by it, one more checksum here when they do not.
DRAWN_BY={
    'render.mjs':('8e350ee480e828b04524fef8bc31b11db07f4e32b5bcab51df8c8aae5ab47788',),
    'export.py':('745503ca3019f9475ff375f15c51165b39fe0cbeda5999832ad9942124a18af5',),
    'wardrobe.py':('6822ca0bec650a6977813afad2105202ca097503e2c9a78491f2495978b4f1fc',),
    'npc.py':('92719365c56a95ea26b74a8b9deb113a1af1ee8e4cdb8cd516cc131251f763e3',),
    'npc_style.py':('eaa14b97df52adb708392981f032d26c1d1b24cc3de6e61289cf8d9c37805e11',),
    'decals.py':('d3bf3ad961661df87550b17ac99c68b957f48531e5c9345d5baa5bbfdc11f7b1',),
    'tints.py':('df0ceb864b77529514856c98cbef13f793b5d641e0fb1f8c5f6dc81eac2c9230',),
    'serve.mjs':('25cec8d888e20df16105c5b6e97c7e590af917d19996078d57127d915081d11e',
                 'a5ca842182f275f41b8496ebeb5348a321662c3355a379684fd115877676ba42',
                 'ff06f31a8c464620d87884bbfa1628c61c5bb56e7db86badbda8f209ca25b347'),
}
# What a row says about its piece and no script above reads: a new name or kind makes no new picture. Everything else counts, new words too.
SILENT=frozenset('name kind single character guid drawable_hash layer layer_source hides_sub parts source'.split())

# The five sets of scripts released from 0.37.1 to 0.42.6. Their checksums named the folder of the pictures in those versions.
ORDER='''install_cards.py previews.py inputs.py generate.py bundle.py export.py wardrobe.py npc.py npc_style.py decals.py tints.py serve.mjs
browser_lifecycle.mjs render.mjs'''.split()
SAME={'previews.py':'2ea3f713ec59248107b99593f1f0acea776d83bb544ec49f43e683917b3c3964',
      'bundle.py':'05c3ee853d1254d46f452620bf7370ce430fb1e3b9bd4be7c5b9229d524842ed',
      **{name:texts[0] for name,texts in DRAWN_BY.items()}}
CARDS2='9920faf7705019b5a81f33cd6ccaf30a9d760e1312e75b20cd5aba0da14e11c7'
INPUTS1='ab68121928f05a92e92ca6af70789a8762f6d9627b6645c37a48e962c795771e'
INPUTS3='af570fdd6df698d5da1203a2ccbc2e2df3ad9e6d0a3e90936426cde81587a268'
MAKE3='c7e5e9f628bd2abd025bd1053dfb9a312925c1cf3d9649a28e937677beb0dc78'
LIFE='56f19b360913d9778fd80f70cf3444b71cbc709959c811063eff2e42fc088e25'
RELEASED=(  # versions, did every browser count (or only the first), install_cards.py, inputs.py, generate.py, serve.mjs, browser_lifecycle.mjs
    ('0.37.1 to 0.37.2',False,'aadddea65c6ce31a435f4df7769a7f07cb996c3c9f2da2f247c5c972315dff8c',INPUTS1,
     'f7bc96419c248408ce8e979dec0caf6a82f2290ec21c3af261df99bf98345acb',DRAWN_BY['serve.mjs'][0],None),
    ('0.38.0 to 0.38.5',False,CARDS2,INPUTS1,
     '0126ec12492f30c8e6332621b3bb60cc95bd11f594368b49434a04ff858f5303',DRAWN_BY['serve.mjs'][0],None),
    ('0.38.5 PreviewFix1 to 0.40.1',True,CARDS2,'76e933f9683cd4deecd6a34b4004b56c69e40eeba7690dfedb624ea928c83d74',
     MAKE3,DRAWN_BY['serve.mjs'][1],None),
    ('0.41.0 to 0.42.1',True,CARDS2,INPUTS3,MAKE3,DRAWN_BY['serve.mjs'][2],LIFE),
    ('0.42.2 to 0.42.6',True,'9631a32ddc1f2f950e01f036df26b4bc1638ef06ad2f6d0282d8bccf3716bd52',INPUTS3,MAKE3,DRAWN_BY['serve.mjs'][2],LIFE),
)


def folder(a,game):
    """Where the pictures of these game files lie. Scripts somebody changed on their own PC get a folder of their own."""
    texts=[[name,inputs.texthash(HERE/name)] for name in DRAWN_BY]
    known=all(sha in DRAWN_BY[name] for name,sha in texts)
    key=digest(encode([DRAWING,[] if known else texts,filehash(a.three),game,a.format]))
    return a.out/'cards'/(('drawn%d-'%DRAWING if known else 'edited-')+key[:20])


def token(scope,base_id,row):
    return digest(encode([scope,base_id,{k:v for k,v in row.items() if k not in SILENT}]))


def released(a,game):
    """The names the folder of the pictures had in 0.37.1 to 0.42.6, with the Python, Node and browser of today."""
    import PIL
    tools=[(p.name,filehash(p)) for p in (a.three,a.node,*a.browsers)]
    names=[]
    for _,every,cards,read,make,serve,life in RELEASED:
        sums={**SAME,'install_cards.py':cards,'inputs.py':read,'generate.py':make,'serve.mjs':serve,'browser_lifecycle.mjs':life}
        scripts=[(name,sums[name]) for name in ORDER if sums[name]]
        engine=digest(encode([PIL.__version__,sys.version,scripts+(tools if every else tools[:3])]))
        names.append(digest(encode([game,engine,a.format]))[:20])
    return names


def earlier(a,game):
    """The folders of 0.37.1 to 0.42.6 with pictures of these very game files, each with the time its pictures must not be older than.

    A name that can be worked out again proves the game's files. After an update of the browser no old name can. Then this counts: each run
    writes the index of its game's files into index/<game> before it draws the first picture. So when there is one game only, and it is this
    one, every picture that is not older than its index was made from these files.
    """
    cards,index=a.out/'cards',a.out/'index'
    old=[p for p in sorted(cards.iterdir()) if re.fullmatch('[0-9a-f]{20}',p.name) and p.is_dir()] if cards.is_dir() else []
    if DRAWING!=1 or not folder(a,game).name.startswith('drawn') or not old:
        return []  # Those versions all drew the first way.
    try:
        exact=released(a,game)
    except OSError:
        exact=[]  # Edge or Chrome is being updated at this very moment.
    found=[(p,0) for p in old if p.name in exact]
    games=[p.name for p in index.iterdir() if re.fullmatch('[0-9a-f]{20}',p.name)] if index.is_dir() else []
    if games==[game[:20]]:
        # An index that was put aside belongs to the same game: a new one takes its place at once.
        times=[p.stat().st_mtime_ns for p in index.glob('*/shops-clothing.json')]
        if times:
            found+=[(p,min(times)) for p in old if p.name not in exact]
    return found


def old_picture(folders,scope,base_id,row,fmt):
    """The bytes of a picture an earlier version made of this row, or None. Whatever is wrong with an old file: then it does not count."""
    name=digest(encode([scope,base_id,row]))
    for place,since in folders:
        path=place/name[:2]/(name+'.'+fmt)
        try:
            for p in (place,path.parent,path,path.with_suffix('.sha')):
                inputs.safe_path(p)
            st=path.stat()
            if st.st_mtime_ns<since or st.st_size>262144:
                continue
            data=path.read_bytes()
            if path.with_suffix('.sha').read_text('ascii')==digest(data):
                image(data,fmt)
                return data
        except Exception:
            pass
    return None


def keep(path,data):
    """Copy a checked picture to its new place, its checksum last. A torn copy does not match its checksum, and the old one is still there.

    So no file is renamed and no copy waits for the disk: there are thousands, and a virus scanner may hold each one for a moment.
    """
    path.parent.mkdir(parents=True,exist_ok=True)
    for p,blob in ((path,data),(path.with_suffix('.sha'),digest(data).encode())):
        p.unlink(missing_ok=True)
        p.write_bytes(blob)


def set_aside(root,names):
    """Files a stopped step left in the index after its last checkpoint: they move next to it, and the step starts again without them."""
    aside=root.with_name('unused-'+uuid.uuid4().hex[:8])  # Shorter than the folder's own name: no path gets too long.
    for name in sorted(names):
        inputs.safe_path(root/name)
        (aside/name).parent.mkdir(parents=True,exist_ok=True)
        patient((root/name).rename,aside/name)  # Held for longer, it ends the run. It is no damage, for which all steps are made again.
    # The step may ask for a new folder. Leave none behind that is empty now.
    for name in sorted({str(p) for n in names for p in PurePosixPath(n).parents}-{'.'},key=len,reverse=True):
        if not any((root/name).iterdir()):
            (root/name).rmdir()
    print('Put aside',len(names),'unfinished index files of the last run',flush=True)


def sweep(out,pack=None):
    """Delete what earlier runs left behind and nobody reads any more. Only called under the lock of this folder.

    Before a build: the scratch folder of a run that was stopped. Once a build is finished (pack is the folder of its pack): index files that
    were put aside, and the packs of other versions, which can be put together again from the pictures. Only folders with the very names
    given here go, never through a link. Pictures and the index of another game stay.
    """
    hexa='[0-9a-f]'
    left=[(out,'job-[a-z0-9_]{8}')] if not pack else [
        (out/'index',f'unused-(?:{hexa}{{8}}|{hexa}{{32}})'),(out/'packs',f'{hexa}{{20}}'),(pack,f'(?:pending|damaged)-{hexa}{{32}}')]
    gone=0
    for place,name in left:
        try:
            found=[p for p in sorted(place.iterdir()) if p!=pack and re.fullmatch(name,p.name)]
        except OSError:
            continue
        for p in found:
            try:
                inputs.safe_path(p)
                if p.is_dir():
                    shutil.rmtree(p,ignore_errors=True)
                    gone+=not p.exists()
            except (OSError,ValueError):
                pass
    if gone:
        print('Deleted',gone,'leftover folders of earlier runs',flush=True)
