"""garment_putback: "Put back the last deleted" after a garment was saved again with other colours only (0.42.7).

A saved garment's id is its name and the fit's shape. Saved again with other colours only it keeps that id, and the old one
goes to the trash. Until 0.42.6 the old one was then refused at every press ("a saved garment of that name exists again") and
stood in the way of everything deleted before it. Now the two change places (garment_studio/gs_library.hpp restore_last).

Run python3 tests/garment_putback.py [another tree]: with 0.42.6 the steps are red.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here.parent
source = root / 'source/src/garment_studio'

# what F5 gives the converter and what it says afterwards
ui = (source / 'gs_ui.hpp').read_text(encoding='utf-8')
helper = (source / 'helper_main.cpp').read_text(encoding='utf-8')
wrong = 0
for what, ok in (
        ('F5 tells the converter what is worn', '{"--worn", on}' in ui and 'if (h_.worn(x))' in ui[ui.index('case Restore: '):][:700]),
        ('the converter hands it on', 'split(a.get("--worn"), \',\')' in helper),
        ('F5 says when two changed places', '" in its place"' in helper and 'answer.ends_with(" in its place")' in ui)):
    print('PASS' if ok else 'FAIL', what)
    wrong += not ok

with tempfile.TemporaryDirectory(prefix='modmee-putback-') as tmp:
    exe = Path(tmp) / 'garment_putback'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-pthread', '-DMGS_TEST_PINS', '-I' + str(root / 'source/src'), str(here / 'garment_putback.cpp'), '-o', str(exe)], check=True)
    wrong += subprocess.run([str(exe)], env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0', TMPDIR=tmp)).returncode != 0
sys.exit('FAIL garment_putback' if wrong else 0)
