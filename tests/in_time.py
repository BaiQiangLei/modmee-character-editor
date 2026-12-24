"""_in_time.py forgives a late run, never a late program: three runs at most, and any other failure ends the test in its first run."""
from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib
import io
import subprocess

import _in_time

bad = 0
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    # how the program ends in its first, second and third run -> does the test pass, and after how many runs
    for name, ends, good, runs in (("in time", (0, 0, 0), True, 1), ("late once", (3, 0, 0), True, 2), ("late twice", (3, 3, 0), True, 3), ("always late", (3, 3, 3), False, 3),
                                   ("a check fails", (1, 0, 0), False, 1), ("late, then a check fails", (3, 1, 0), False, 2), ("killed", (-9, 0, 0), False, 1)):
        folder = t / name.replace(" ", "_").replace(",", "")
        folder.mkdir()
        program = folder / "program"
        program.write_text("#!/bin/sh\n[ -z \"$(ls -A \"$1\")\" ] || exit 9\necho x > \"$1/x\"\necho run >> \"$2\"\nset -- " + " ".join(map(str, ends)) +
                           " \"$2\"\nn=$(wc -l < \"$4\")\nshift $((n - 1))\n[ \"$1\" = -9 ] && kill -9 $$\nexit $1\n")
        program.chmod(0o755)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                _in_time.run(program, folder, str(folder / "count"))
            passed = True
        except SystemExit as e:
            passed = e.code in (0, None)
        count = len((folder / "count").read_text().split())
        ok = passed == good and count == runs
        print("PASS" if ok else "FAIL", f"{name}: {'passes' if passed else 'fails'} after {count} run{'s' * (count > 1)}")
        bad += not ok
    # a program with spent.h: what it ends with
    (t / "end.cpp").write_text('#include "spent.h"\nint main(int, char** v) { Spent::limit(v[1][0] == \'1\', "the limit"); return Spent::end(v[1][1] == \'1\' ? 0 : 2); }\n')
    subprocess.run(["clang++", "-std=c++20", "-I", str(Path(__file__).resolve().parent), str(t / "end.cpp"), "-o", str(t / "end")], check=True)
    for what, code in (("11", 0), ("01", _in_time.LATE), ("10", 1), ("00", 1)):
        got = subprocess.run([str(t / "end"), what], capture_output=True).returncode
        print("PASS" if got == code else "FAIL", f"spent.h: limit {'kept' if what[0] == '1' else 'not kept'}, checks {'kept' if what[1] == '1' else 'failed'}: ends with {got}")
        bad += got != code
if bad:
    raise SystemExit("in_time: FAILED")
