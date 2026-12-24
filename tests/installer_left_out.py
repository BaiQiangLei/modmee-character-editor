"""0.42.5 comes without modmee_online.exe and without the VISE update, and setup is right about both (#132, #116, #131).

Microsoft Defender deletes many downloads that have modmee_online.exe or VISE's vise-luau.asi in them. So this version has no
modmee_online.exe, and setup no longer brings VISE 0.8.0 for an older VISE. This compiles the real setup code and lets it install,
update, undo and recover with a made-up package that has neither. It needs a C# compiler: the one of Windows, or mcs and mono on
the PATH. Without one only the second part runs, and the output says so.
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "installer"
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
    with tempfile.TemporaryDirectory(prefix="modmee-left-out-") as tmp:
        tmp = Path(tmp)
        # the list inside setup: the test makes packages of its own
        (tmp / "files").write_text(hashlib.sha256(b"new").hexdigest() + "  editor/plugins/modmee.asi\n", newline="\n")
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
        made = subprocess.run([*build, "/warnaserror+", "/target:exe", "/out:" + str(tmp / "leftout.exe"), "/resource:" + str(tmp / "files") + ",files",
                               "/reference:System.Web.Extensions.dll", *sources, str(ROOT / "tests/installer_left_out.cs")],
                              capture_output=True, text=True)
        check(made.returncode == 0, "setup and its test compile" + (made.stdout + made.stderr)[:1500] * bool(made.returncode))
        if made.returncode == 0:
            (tmp / "work").mkdir()
            done = subprocess.run([*start, str(tmp / "leftout.exe"), str(tmp / "work")], capture_output=True, text=True, timeout=120)
            print(done.stdout.rstrip(), done.stderr[:1500], sep="\n")
            check(done.returncode == 0 and re.search(r"^PASS \d+ checks of what this version leaves out$", done.stdout, re.M) is not None,
                  "the program that is not there, and VISE as it is")
else:
    print("NOT RUN: no C# compiler here, so only the texts were looked at")

window = (SETUP / "Window.cs").read_text(encoding="utf-8")
check("CheckBox" not in window and "upgrade" not in window.lower(), "the window has no VISE box")
check(window.count("tx.Dropped()") == 2, "the window says what this version leaves out: on the page and in the question")
sys.path.insert(0, str(ROOT / "tools"))
import package_lmb  # noqa: E402
import package_universal  # noqa: E402
check("modmee_online.exe" not in package_lmb.BINARIES and "character.bin" not in package_lmb.BINARIES and len(package_lmb.BINARIES) == 3, "neither package has modmee_online.exe or character.bin")
check(not hasattr(package_universal, "RUNTIME"), "the universal package has no file of VISE")
where = "https://github.com/letilav0/VISE/releases"
for n in ("installer/START.txt", "README.md"):
    text = " ".join((ROOT / n).read_text(encoding="utf-8").replace("*", "").replace("`", "").split())
    check("modmee_online.exe is not in the package" in text, n + ": the program is not in the package")
    check("the editor itself searches" in text and "own Sketchfab API token" in text.replace("own API token", "own Sketchfab API token"), n + ": where search and downloads are")
    check(where in text, n + ": where the newest VISE is")
    old = re.findall(r"[^.]*(?:VISE (?:check)?box|Also update VISE|optional (?:VISE )?(?:update|upgrade)|runtime payload|runtime\\licenses)[^.]*\.", text)
    check(not old, n + ": nothing about the VISE update of the older setups" + ": " * bool(old) + " | ".join(old)[:700])
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
