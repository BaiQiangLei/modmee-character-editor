"""What modmee.log says of a switch is what its row in the README says.

The lines "config: <switch>=1 (0.42.5, not played: ..." come with every report of a player. After the test in the game on 24
December 2026 eight rows of the README said what was seen; the lines of the log still said "not played" of all of them. This
runs the production code that writes those lines and compares each with the row, so that one cannot change without the other.
Run python3 tests/log_words.py [another tree].
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from _tried import says_if_tried

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
readme = (root / "README.md").read_text()


def cut(start, end):
    i = plugin.index(start)
    return plugin[i:plugin.index(end, i)]


config = "\n".join(x for x in plugin.split("\n") if x.startswith("constexpr uint32_t PERSCHAR_")) + "\n" + cut("struct Item {", "\n};") + "\n};\n" + cut("struct Config {", "\nstruct SmoothKey {")
tables = cut("struct SmoothKey {", "\nConfig g_cfg;") + "\n" + cut("struct SteadyKey {", "\nint wd_sex_of_model(")
lines = cut('    logf("config: garment_muscles=%d', "    if (!bad_key.empty())\n")
code = r"""#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#define logf said
void said(const char* f,...){va_list a;va_start(a,f);vprintf(f,a);va_end(a);putchar('\n');}
""" + "\n".join(x for x in plugin.split("\n") if re.match(r'#include "core/', x)) + "\n" + config + "\n" + tables + "\nConfig g_cfg;\nint main(){\n" + lines + "}\n"
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "log_words.cpp"
    path.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-I" + str(root / "source/src"), str(path), "-o", str(path.with_suffix(""))], check=True)
    said = subprocess.run([str(path.with_suffix(""))], check=True, capture_output=True, text=True).stdout.splitlines()

SEEN = re.compile(r"seen (?:right|wrong|to help|not to help) in the game on \d{1,2} [A-Z][a-z]+ 20\d\d\b", re.I)
wrong, compared = [], 0
for line in said:
    first = re.match(r"config: (\w+)=(-?\d+) ?(.*)$", line)
    if not first:
        continue
    row = re.search(rf"^\| `{first[1]}` \| (.+) \|$", readme, re.M)
    if not row:
        continue
    there, here = SEEN.search(row[1]), SEEN.search(first[3])
    compared += 1
    if (there and there[0].lower()) != (here and here[0].lower()):
        wrong.append(f"{first[1]}: the README says {there[0] if there else 'nothing was seen'!r}, the log {here[0] if here else first[3][:40]!r}")
    if here and "not played" in first[3]:
        wrong.append(f"{first[1]}: seen and not played in one line")
    if "not played" in first[3] and "Not tried in the game yet" not in row[1]:  # (a row can tell of the game in words of its own)
        wrong.append(f"{first[1]}: the log says 'not played', the README has no 'Not tried in the game yet'")
    if any(v in first[3] for v in ("0.42.5", "0.42.6", "0.42.7", "0.42.8", "0.42.9", "0.43.0")):  # the newest ones say one of the two, always
        if not (here or "not played" in first[3] or "GUESS" in first[3]):
            wrong.append(f"{first[1]}: the log says nothing about the game")
for table, version in (("MEND_KEYS", "0.42.5"), ("MEND_0426_KEYS", "0.42.6"), ("MEND_0427_KEYS", "0.42.7"), ("MEND_0428_KEYS", "0.42.8"),
                       ("MEND_0429_KEYS", "0.42.9"), ("MEND_0430_KEYS", "0.43.0")):
    part = cut(f"constexpr MendKey {table}[]", "\n};")
    for key in re.findall(r'\{"(\w+)", &Config::', part):
        if sum(x.startswith(f"config: {key}=") and f"({version}, " in x for x in said) != 1:
            wrong.append(f"{key}: not one line of the log with {version}")
for w in wrong:
    print("WRONG", w)
if not wrong:
    print(f"PASS {compared} lines of the log say of the game what the README says")
sys.exit(bool(wrong))
