"""Setup goes on without the two programs that a virus scanner may block or take away, and keeps no copy of an old one (#132, #116, #131).

Several virus scanners call modmee_garment.exe of the versions up to 0.42.3 a trojan, and one player's scanner named
modmee_online.exe of 0.42.4 too. Up to 0.42.4 setup did not start when one of them was missing in the package, and it copied
every file it replaced into Modmee-backups, where a scanner then found the fresh copy. This compiles the real setup code
and lets it install, update, undo, recover and fail on made-up folders with lines of text in the place of programs. It needs a
C# compiler: the one of Windows, or mcs and mono on the PATH. Without one only the second part runs, and the output says so.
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
PROGRAMS = ("modmee_garment.exe", "modmee_online.exe")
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
    with tempfile.TemporaryDirectory(prefix="modmee-backup-") as tmp:
        tmp = Path(tmp)
        # the list inside setup names what the package of this version has: the converter and no modmee_online.exe. The test makes packages of its own
        (tmp / "files").write_text(hashlib.sha256(b"new").hexdigest() + "  editor/plugins/modmee_core/" + PROGRAMS[0] + "\n", newline="\n")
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
        made = subprocess.run([*build, "/warnaserror+", "/target:exe", "/out:" + str(tmp / "backup.exe"), "/resource:" + str(tmp / "files") + ",files",
                               "/reference:System.Web.Extensions.dll", *sources, str(ROOT / "tests/installer_backup.cs")],
                              capture_output=True, text=True)
        check(made.returncode == 0, "setup and its test compile" + (made.stdout + made.stderr)[:1500] * bool(made.returncode))
        if made.returncode == 0:
            (tmp / "work").mkdir()
            done = subprocess.run([*start, str(tmp / "backup.exe"), str(tmp / "work")], capture_output=True, text=True, timeout=240)
            print(done.stdout.rstrip(), done.stderr[:1500], sep="\n")
            check(done.returncode == 0 and re.search(r"^PASS \d+ checks of old converters in backups$", done.stdout, re.M) is not None,
                  "updates, undo, recovery and old backups")
else:
    print("NOT RUN: no C# compiler here, so only the texts were looked at")

window = (SETUP / "Window.cs").read_text(encoding="utf-8")
code = {p.name: p.read_text(encoding="utf-8") for p in sorted(SETUP.glob("*.cs"))}
check(not [n for n, text in code.items() if "trojan" in text.lower()], "the window calls no file a trojan")
# Every release has new ones, and the two lists are easily forgotten. So the newest entry of both must be the version before this one.
# A program that the package no longer has (modmee_online.exe since 0.42.5) gets no new ones: its list ends with the last version that had it.
sys.path.insert(0, str(ROOT / "tools"))
import package_lmb                      # the packer's own list of the programs
this = re.search(r'AssemblyInformationalVersion\("([\d.]+)"\)', window).group(1)
readme = (ROOT / "README.md").read_text(encoding="utf-8")
told = re.findall(r"^\*\*New in (\d+\.\d+\.\d+)\*\*$", readme, re.M)
before = next((v for v in told if v != this), "not in README.md")
lists = dict(re.findall(r'new Helper\("(\w+\.exe)"(.*?)\n        \}\);', code["Installation.cs"], re.S))
for name in PROGRAMS:
    # one program in two versions is one entry with both behind it (0.42.8 has the converter of 0.42.7); the last one counts
    newest = (re.findall(r'^\s*\{ "[0-9a-f]{64}", \d+ \}, // (?:\d+\.\d+\.\d+, )*(\d+\.\d+\.\d+)$', lists.get(name, ""), re.M) or ["none"])[-1]
    gone = re.search("`" + re.escape(name) + r"`, not in the package since (\d+\.\d+\.\d+)\b", readme)
    check(bool(gone) == (name not in package_lmb.BINARIES), f"README.md says {'since when ' + name + ' is not' if gone else 'that ' + name + ' is'} in the package, and so does the packer")
    last = told[told.index(gone[1]) + 1] if gone and gone[1] in told[:-1] else before
    check(newest in (before, last), f"the version before {this} is {before}, and the newest {name} on the list is the one of {newest}" + (
        ", the last version that had it") * (newest == last != before) + (
        f". Add SHA-256 and size of {name} in the public ZIP of {last} to Helper (installer/Installation.cs), or only {last} behind the last entry when it is that same file") * (newest not in (before, last)))
check(window.count("tx.Note") >= 2, "the window shows the sentence after an install and after an undo")
check("tx.Except()" in window and window.count("tx.Missing(") >= 2, "the window says before the install what is not copied and what is missing")
for n in ("installer/START.txt", "README.md"):
    text = " ".join((ROOT / n).read_text(encoding="utf-8").replace("*", "").replace("`", "").split())
    check("Affected items" in text, n + ": where a scanner shows which file it means")
    check("Modmee-backups" in text and "copy of an old modmee_garment.exe or modmee_online.exe" in text, n + ": what the copy in Modmee-backups is")
    check(f"keeps no copy of modmee_garment.exe and modmee_online.exe from the versions up to {before}" in text, n + ": which programs setup keeps no copy of")
    check("goes on without modmee_garment.exe" in text, n + ": which files may be missing")
    check(not re.search(r"(turn|switch)(ing)? (it |the scanner |your scanner |defender )?off (your |the )?(virus )?(scanner|defender)|add an exclusion|exclude the folder|unblock", text, re.I),
          n + ": no advice against the scanner")
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
