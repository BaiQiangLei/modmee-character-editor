"""Setup shows a way on when Recover cannot go back.

An installation that was stopped in the middle (a power cut, a virus scanner, a full disk) waits for Recover, and Install waits with
it. When the list in its backup is cut off, a copy is gone or somebody changed a file since, Recover is refused every time, and
players had to rename Modmee-backups by hand. This compiles the real setup code and tries it on made-up folders. It needs a C#
compiler: the one of Windows, or mcs and mono on the PATH. Without one only the texts are looked at, and the output says so.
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
# Rights stop nobody who is root. Without these two privileges they do, so that a file the system refuses can be tried here, too.
if start and os.sep == "/" and os.geteuid() == 0:
    less = ["setpriv", "--bounding-set=-dac_override,-dac_read_search"]
    if shutil.which(less[0]) and subprocess.run([*less, "true"], capture_output=True).returncode == 0:
        start = [*less, *start]
if build:
    with tempfile.TemporaryDirectory(prefix="modmee-aside-") as tmp:
        tmp = Path(tmp)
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
        made = subprocess.run([*build, "/warnaserror+", "/target:exe", "/out:" + str(tmp / "aside.exe"), "/resource:" + str(tmp / "files") + ",files",
                               "/reference:System.Web.Extensions.dll", *sources, str(ROOT / "tests/installer_aside.cs")],
                              capture_output=True, text=True)
        check(made.returncode == 0, "setup and its test compile" + (made.stdout + made.stderr)[:1500] * bool(made.returncode))
        if made.returncode == 0:
            (tmp / "work").mkdir()
            done = subprocess.run([*start, str(tmp / "aside.exe"), str(tmp / "work")], capture_output=True, text=True, timeout=240)
            print(done.stdout.rstrip(), done.stderr[:1500], sep="\n")
            check(done.returncode == 0 and re.search(r"^PASS \d+ checks of the way on$", done.stdout, re.M) is not None, "Recover is refused, and there is a way on")
else:
    print("NOT RUN: no C# compiler here, so only the texts were looked at")

window = (SETUP / "Window.cs").read_text(encoding="utf-8")
offer = window[window.find("void GoOn("):].split("[STAThread]")[0] if "void GoOn(" in window else ""
check("tx.Stuck) GoOn(tx,e.Message)" in window, "the window asks when Recover cannot go back")
check("AsideQuestion(reason)" in offer and "OKCancel" in offer and "Button2" in offer and offer.find("AsideQuestion") < offer.find("return;") < offer.find("SetAside(last)"),
      "it moves the backup only after a click on OK, and Cancel is the button that Enter presses")
check("setup offers another way to go on" in window, "the window says beside Recover that there is another way")
for n in ("installer/START.txt", "README.md"):
    text = " ".join((ROOT / n).read_text(encoding="utf-8").replace("*", "").replace("`", "").split())
    check("When Recover cannot go back, setup offers to move the backup of the stopped operation to Modmee-backups-old. It deletes nothing, and Install Modmee works again after that." in text,
          n + ": what setup offers when Recover cannot go back")
print("PASS" if not bad else f"FAIL {bad}")
sys.exit(bool(bad))
