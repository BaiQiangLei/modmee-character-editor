"""A build folder of another version stops the build with one plain sentence (#131).

A player found an old converter with network code in their own build/ folder: left over from 0.42.0, and no later build
removes it. The head of the real CMakeLists.txt is run with the real cmake on a stand-in source (no compiler needed).
Without cmake on the PATH only the texts are looked at, and the output says so.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / "source/CMakeLists.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
bad = 0


def check(ok, what, more=""):
    global bad
    bad += not ok
    print(("ok     " if ok else "WRONG  ") + what + ("  | " + more if not ok and more else ""))


head = text[:text.index("function(modmee_identity")].replace("project(modmee CXX)", "project(modmee NONE)")
assert "project(modmee NONE)" in head
cmake = shutil.which("cmake")
if cmake:
    with tempfile.TemporaryDirectory(prefix="modmee-build-") as tmp:
        tmp = Path(tmp)
        source = tmp / "source"
        (source / "src").mkdir(parents=True)

        def configure(folder, version, listing=head, make=True):
            (source / "CMakeLists.txt").write_text(listing, encoding="utf-8")
            (source / "src/plugin.cpp").write_text(f'#define CORE_VERSION "{version}"\n', encoding="utf-8")
            r = subprocess.run([cmake, "-G", "Unix Makefiles", "-DCMAKE_MAKE_PROGRAM=" + (sys.executable if make else ""), "-S", str(source),
                                "-B", str(tmp / folder)], capture_output=True, text=True, timeout=60)
            return r.returncode, " ".join((r.stdout + r.stderr).split())

        code, said = configure("fresh", "0.42.5")
        check(code == 0, "an empty folder is taken", said[-400:])
        code, said = configure("fresh", "0.42.5")
        check(code == 0, "the same version again is taken", said[-400:])
        code, said = configure("fresh", "0.42.6")
        check(code != 0 and "made for 0.42.5, the source is 0.42.6" in said and "Build in an empty folder" in said,
              "another version stops and says why", said[-400:])
        code, said = configure("fresh", "0.42.5")
        check(code == 0, "its own version still builds there", said[-400:])
        # as every version up to 0.42.4 left it: configured, without the entry of this check
        plain = 'cmake_minimum_required(VERSION 3.20)\nproject(modmee NONE)\n'
        code, said = configure("old", "0.42.0", plain)
        assert code == 0, said
        code, said = configure("old", "0.42.5")
        check(code != 0 and "made for an older version" in said and "Build in an empty folder" in said,
              "a folder of 0.42.0 stops and says why", said[-400:])
        # a first try that failed for another reason is no other version
        broken = head.replace("project(modmee NONE)", "project(modmee NONE)\nmessage(FATAL_ERROR \"no compiler\")")
        code, said = configure("stopped", "0.42.5", broken)
        assert code != 0 and "no compiler" in said, said
        code, said = configure("stopped", "0.42.5")
        check(code == 0, "a first try that stopped for another reason can go on", said[-400:])
else:
    print("NOT RUN: no cmake here, so only the texts were looked at")

stop = text.find("message(FATAL_ERROR \"This build folder was made for")
check(0 < stop < text.index("project(modmee CXX)"), "the check stands before anything is set up")
for n in ("REBUILD.md", "README.md"):
    check("empty folder" in (ROOT / n).read_text(encoding="utf-8"), n + " says to build in an empty folder")
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
