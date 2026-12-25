"""What F5 says while "Play as" waits (source/src/core/play_wait.hpp, play_says_why).

Every reason that bs_unsafe() can give has its sentence, and no sentence stands there for a reason that is no longer given. The
sentences, and the others of the same panel, have a line in both language packs, and all of them fit on one line of the panel:
UiLanguage::display() knows only whole sentences, half of a broken one would stay English.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
swap = (src / "bodyswap.inc").read_text(encoding="utf-8")
unsafe = swap[swap.index("const char* bs_unsafe(vise::NativeHandle me, bool start)\n{"):].split("\n}\n", 1)[0]
reasons = [r for r in re.findall(r'return "([^"]*)";', unsafe) if r]
assert len(reasons) > 10, "bs_unsafe() is written in another way now"
table = (src / "core/play_wait.hpp").read_text(encoding="utf-8")
says = dict(re.findall(r'^    \{"([^"]+)", "([^"]*)"\},$', table, re.M))
assert set(says) == set(reasons), sorted(set(says) ^ set(reasons))
assert [r for r in says if not says[r]] == ["the editor"], "a reason without words"
rest = re.search(r'    return "([^"]+)";\n\}\n// and after', table)[1]

imported = (src / "imported.inc").read_text(encoding="utf-8")
tick = imported[imported.index("bool playtick(double dt)"):].split("\n}\n", 1)[0]
begins = tick[tick.index("if(begin){"):tick.index("PLAY21 test starting")]
others = re.findall(r'"([A-Z][^"]* [^"]*)"', re.sub(r'logf\("[^"]*"|fail\("[^"]*"', "", begins))
assert {"Waiting for the save window to clear...", "Resuming the same model...", "Preparing the preview...",
        "Return to the game to continue"} <= set(others), others
panel = [s for s in says.values() if s] + [rest] + [s for s in others if s != "Opening character..."]
notes = ["Import paused. Try again.", "Import timed out. Try again.", "Switch cancelled."]


def wide(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


for s in panel:
    assert s.isascii() and len(s) <= 45, (len(s), s)
for pack in ("ko-KR", "zh-CN"):
    lines = [l.split("\t") for l in (root / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8").split("\n")
             if "\t" in l and l[0] != "#"]
    have = {l[0]: l[1].strip() for l in lines if len(l) == 2}
    missing = [s for s in panel + notes if not have.get(s)]
    assert not missing, (pack, missing)
    long = [(wide(have[s]), have[s]) for s in panel if wide(have[s]) > 45]
    assert not long, (pack, long)

code = '#include "core/play_wait.hpp"\n#include <string>\nint main(){using namespace modmee;int bad=0;\n'
for r, s in says.items():
    code += f'bad+=std::string(play_wait("{r}"))!="{s}";\n'
    code += f'bad+=std::string(play_late("{s}"))!="{s if s and not s.startswith("Waiting") else "Import timed out. Try again."}";\n'
code += f'bad+=*play_wait("")!=0;bad+=std::string(play_wait("something new"))!="{rest}";return bad;}}\n'
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / "wait"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-I", src, "-x", "c++", "-", "-o", exe], input=code.encode(), check=True)
    subprocess.run([exe], check=True)
print(f"PASS {len(says)} reasons have their words, {len(panel)} sentences of the panel stand in both language packs and fit on one line")
