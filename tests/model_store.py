"""model_store: room for a download is asked for before it starts, and a refused last step keeps the finished file (0.42.7).

Until 0.42.6 a full store of downloaded models was said only after the whole file had arrived, without the name of the folder;
one folder in there that is no model refused every further download; and a refused last step threw the file away and left its
copy beside the store for good. See source/src/models/store_room.hpp.

Run python3 tests/model_store.py [another tree]: with 0.42.6 the steps are red. The page itself is in model_browser.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here.parent
source = root / 'source/src'
from _garment_fixtures import rigged_shirt_glb  # noqa: E402

wrong = 0


def check(ok, what):
    global wrong
    print('PASS' if ok else 'FAIL', what)
    wrong += not ok


read = lambda name: (root / name).read_text(encoding='utf-8')
page, ui, room = read('source/src/models/browser.inc'), read('source/src/garment_studio/gs_ui.hpp'), source / 'models/store_room.hpp'
check(page.count('.plugins=g_host.plugins(),.id=c.id') == 2, 'the page says where the store is, for the listing and for the file')
check('lib::clean_incoming(jobs.parent_path()' in ui, 'the first look at Custom clothing clears what earlier sessions left')
words = [w.replace('\\\\', '\\') for w in re.findall(r'constexpr const char\* Store\w+="((?:[^"\\]|\\.)*)";', room.read_text(encoding='utf-8'))] if room.exists() else []
for code in ('ko-KR', 'zh-CN'):
    pack = dict(line.split('\t', 1) for line in read(f'plugins/modmee_language.{code}.tsv').splitlines() if '\t' in line)
    check(len(words) == 3 and all(pack.get(w, w) != w for w in words) and all(('plugins\\modmee_garments\\sketchfab' in pack[w]) == ('plugins\\' in w) for w in words),
          f'the three new messages are in the {code} pack')
manual = read('GARMENT-STUDIO.md')
check('asks for room before the download starts' in manual and 'move incomplete incoming folders out' not in manual, 'the manual says the same')

with tempfile.TemporaryDirectory(prefix='modmee-store-') as tmp:
    exe, glb = Path(tmp) / 'model_store', Path(tmp) / 'shirt.glb'
    glb.write_bytes(rigged_shirt_glb())
    subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-pthread', '-I' + str(source), str(here / 'model_store.cpp'), '-o', str(exe)], check=True)
    wrong += subprocess.run([str(exe), str(glb)], env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0', TMPDIR=tmp)).returncode != 0
sys.exit('FAIL model_store' if wrong else 0)
