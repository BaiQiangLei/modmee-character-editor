"""Every switch of 0.42.5's work against stops of the game can be found and does something.

As smooth_keys.py for 0.42.3: each key of QUIET_KEYS stands in Config with the default the settings file is written with, in
the text of modmee.ini and in the README's table, and the code asks for it."""
from pathlib import Path
import re
from _tried import says_if_tried

root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
readme = (root / "README.md").read_text()
assert "constexpr QuietKey QUIET_KEYS[]" in plugin, "0.42.4 has no switches against stops of the game"
table = plugin[plugin.index("constexpr QuietKey QUIET_KEYS[]"):]
table = table[:table.index("\n};")]
keys = re.findall(r'\{"(\w+)", &Config::(\w+), "([^"]+)"\}', table)
assert len(keys) == table.count("&Config::") and len({k for k, _, _ in keys}) == len(keys) >= 1
config = plugin[plugin.index("struct Config {"):plugin.index("struct SmoothKey {")]
ini = plugin[plugin.index("const char* DEFAULT_INI ="):]
ini = ini[:ini.index(";\n")]
code = "\n".join(p.read_text(errors="replace") for p in sorted((root / "source/src").rglob("*")) if p.suffix in (".inc", ".cpp", ".hpp"))
for loop in ("c.*s.at = on;", "g_cfg.*s.at"):
    assert any(loop in part[:200] for part in plugin.split("for (const QuietKey& s : QUIET_KEYS)")[1:]), "the keys are not read or not said: " + loop
for key, field, what in keys:
    assert key == field, f"{key}: the key and the field have one name"
    default = re.search(rf"\b{key} = (true|false)\b", config)
    assert default, f"{key}: no such field in Config"
    line = re.search(rf'"{key}=([01])\\n"', ini)
    assert line, f"{key}: not in the settings file Modmee writes"
    assert (line[1] == "1") == (default[1] == "true"), f"{key}: the settings file says {line[1]}, the code starts with {default[1]}"
    row = re.search(rf"^\| `{key}` \| ([01]) \(the default; new in 0\.42\.5\): (.+) \|$", readme, re.M)
    assert row, f"{key}: no row in the README's table"
    assert row[1] == line[1] and "0 = " in row[2], f"{key}: the README has to say what 0 does"
    assert re.search(rf"\bg_cfg\.{key}\b", code), f"{key}: nothing in the code asks for it"
    guess = "GUESS" in what
    assert not guess or says_if_tried(row[2]), f"{key}: a guess is called one, or the README says what was seen on which day"
print(f"PASS {len(keys)} switches of 0.42.5: field, settings file, README and code")
