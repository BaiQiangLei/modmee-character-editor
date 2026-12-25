"""Setup's program has the file beside it that names its .NET Framework ("This application could not be started").

The part of Windows that starts a .NET program must know which version it wants. It looks for <program>.config beside it and
reads the version from there; without such a file it reads it out of the program itself. Right after unpacking a download that
read can fail, and Windows says "This application could not be started" (code 0x80131700, no runtime found) before a line of
setup has run. Mono looks for the version in the same two places, so the second part shows it there: a program whose own
statement is of no use starts without a complaint once the file is beside it. It needs mcs and mono on the PATH.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as xml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_universal as pack  # noqa: E402

bad = 0


def check(ok, what):
    global bad
    bad += not ok
    print(("ok     " if ok else "WRONG  ") + what)


file = ROOT / "installer" / (pack.EXE + ".config")
there = file.is_file()
check(there, f"{file.name} is in installer/")
if there:
    tree = xml.fromstring(file.read_bytes())
    rows = [(e.tag, e.attrib) for e in tree.iter()]
    # No sku: with one Windows would refuse to start setup on an older .NET 4, where it starts today.
    check(rows == [("configuration", {}), ("startup", {}), ("supportedRuntime", {"version": "v4.0"})], "it names version 4 and changes nothing else")
packer = (ROOT / "tools/package_universal.py").read_text(encoding="utf-8")
check(packer.count("CONFIG") >= 3, "it is laid beside the program for the build and in the finished package (tests/universal.py looks into one)")
for name in ("installer/START.txt", "README.md"):
    check(pack.EXE + ".config" in (ROOT / name).read_text(encoding="utf-8"), name + " says which of the two files is setup")

mcs, mono = shutil.which("mcs"), shutil.which("mono")
if mcs and mono:
    with tempfile.TemporaryDirectory(prefix="modmee-config-") as tmp:
        folder = Path(tmp)
        (folder / "a.cs").write_text('class A { static int Main() { System.Console.WriteLine("runs on " + System.Environment.Version); return 7; } }')
        subprocess.run([mcs, f"-out:{folder / pack.EXE}", str(folder / "a.cs")], check=True, capture_output=True)
        good = (folder / pack.EXE).read_bytes()
        at = good.index(b"BSJB") + 16  # the metadata of the program begins with the version it was built for
        assert good[at:at + 10] == b"v4.0.30319"
        unreadable = good[:at] + b"v9.9.99999" + good[at + 10:]

        def start(program, beside):
            (folder / pack.EXE).write_bytes(program)
            (folder / file.name).unlink(missing_ok=True)
            if beside:
                (folder / file.name).write_bytes(beside)
            ran = subprocess.run([mono, str(folder / pack.EXE)], capture_output=True, text=True, timeout=30)
            return ran.returncode, ran.stdout, "runtime version supported by this application is unavailable" in ran.stdout + ran.stderr

        plain = start(good, None)
        check(plain[0] == 7 and not plain[2], "Mono starts the program without the file, when it can read the version in it")
        check(start(unreadable, None)[2], "Mono finds no version when it cannot, as Windows did")
        if there:
            check(start(good, file.read_bytes()) == plain, "with the file beside it the program starts as before")
            got = start(unreadable, file.read_bytes())
            check(got[0] == 7 and not got[2], "with the file beside it the version in the program is not needed")
            check(start(good, file.read_bytes().replace(b"v4.0", b"v9.9"))[2], "(the file is really read: with another version in it Mono complains)")
else:
    print("NOT RUN: mcs and mono are not here, so only the files were looked at")
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
