"""Setup says in plain words what is wrong with a file of its package (#116, #132).

Up to 0.42.4 a file that a virus scanner had taken away, a file it did not let anybody read, a ZIP that was never
unpacked and a file of another version all read "Package incomplete or changed". The first part compiles the installer's
own file check and lets it look at a small package that is damaged in each of these ways. It needs a C# compiler: the one
of Windows, or mcs and mono on the PATH. Without one only the second part runs, and the output says so.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "installer"
FILES = ("editor/plugins/modmee.asi", "editor/plugins/modmee_core/modmee_core.dll", "editor/plugins/modmee_core/modmee_garment.exe",
         "editor/plugins/modmee_core/modmee_online.exe", "editor/plugins/modmee_people.txt")
bad = 0


def check(ok, what):
    global bad
    bad += not ok
    print(("ok     " if ok else "WRONG  ") + what)


def compiler():
    csc = Path(os.environ.get("SystemRoot", "/none")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if csc.is_file():
        return [str(csc), "/nologo"], []
    mcs, mono = shutil.which("mcs"), shutil.which("mono")
    return ([mcs, "-langversion:5"], [mono]) if mcs and mono else (None, None)


build, start = compiler()
if build:
    with tempfile.TemporaryDirectory(prefix="modmee-words-") as tmp:
        tmp = Path(tmp)
        package = tmp / "package" / "payload"
        rows = []
        for n in FILES:
            f = package / n
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"content of " + n.encode())
            rows.append(hashlib.sha256(f.read_bytes()).hexdigest() + "  " + n + "\n")
        (tmp / "files").write_text("".join(rows), newline="\n")
        sources = []
        for n in ("Installation.cs", "LmbConfig.cs", "Transaction.cs"):
            text = (SETUP / n).read_text(encoding="utf-8")
            if n == "Installation.cs" and os.sep != "\\":
                # the one line that knows only the separator of Windows
                line = "root.TrimEnd('\\\\') + \"\\\\\", StringComparison.OrdinalIgnoreCase"
                assert text.count(line) == 1, "Files.At"
                text = text.replace(line, "root.TrimEnd('/') + \"/\", StringComparison.OrdinalIgnoreCase")
            (tmp / n).write_text(text, encoding="utf-8")
            sources.append(str(tmp / n))
        made = subprocess.run([*build, "/warnaserror+", "/target:exe", "/out:" + str(tmp / "words.exe"), "/resource:" + str(tmp / "files") + ",files",
                               "/reference:System.Web.Extensions.dll", *sources, str(ROOT / "tests/installer_words.cs")],
                              capture_output=True, text=True)
        check(made.returncode == 0, "the installer's file check compiles" + (made.stdout + made.stderr)[:1500] * bool(made.returncode))
        if made.returncode == 0:
            done = subprocess.run([*start, str(tmp / "words.exe"), str(package)], capture_output=True, text=True, timeout=60)
            print(done.stdout.rstrip(), done.stderr[:1500], sep="\n")
            check(done.returncode == 0 and "ALL OK" in done.stdout, "what setup says about a damaged package")
else:
    print("NOT RUN: no C# compiler here, so only the texts were looked at")

code = (SETUP / "Installation.cs").read_text(encoding="utf-8")
moves = (SETUP / "Transaction.cs").read_text(encoding="utf-8")
check("Package incomplete or changed. Re-extract" not in code, "one sentence for every fault is gone")
check("issues/116" in code and "leave your scanner on" in code, "it asks to leave the scanner on and names the place to report")
check(moves.count("Payload.Use(row.Key") == 2, "copying a file and putting it in place name the file as well")
for n in ("installer/START.txt", "README.md"):
    text = " ".join((ROOT / n).read_text(encoding="utf-8").split())
    check("This application could not be started" in text, n + ": the start that fails once right after unpacking")
    check("incomplete or changed" not in text, n + ": no word of the old message")
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
