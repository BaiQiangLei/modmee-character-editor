"""Every switch of 0.42.5's repairs can be found and does something.

Each key of MEND_KEYS has to stand in Config with the default the settings file is written with, in the text of modmee.ini, in
the README's table (what 0 does, and whether the game has shown it), and has to be asked for somewhere in the code. All of them
are read and written to the log by the table, so a new one cannot be forgotten there.
"""
from pathlib import Path
import re
from _tried import says_if_tried

root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
readme = (root / "README.md").read_text()
assert "constexpr MendKey MEND_KEYS[]" in plugin, "0.42.4 has no such table"
table = plugin[plugin.index("constexpr MendKey MEND_KEYS[]"):]
table = table[:table.index("\n};")]
keys = re.findall(r'\{"(\w+)", &Config::(\w+), "([^"]+)"\}', table)
assert len(keys) == table.count("&Config::") and len({k for k, _, _ in keys}) == len(keys) >= 2
config = plugin[plugin.index("struct Config {"):plugin.index("struct SmoothKey {")]
ini = plugin[plugin.index("const char* DEFAULT_INI ="):]
ini = ini[:ini.index(";\n")]
code = "\n".join(p.read_text(errors="replace") for p in sorted((root / "source/src").rglob("*")) if p.suffix in (".inc", ".cpp", ".hpp"))
for key, field, what in keys:
    assert key == field, f"{key}: the key and the field have one name"
    default = re.search(rf"\b{key} = (true|false);", config)
    assert default, f"{key}: no such field in Config"
    line = re.search(rf'"{key}=([01])\\n"', ini)
    assert line, f"{key}: not in the settings file Modmee writes"
    assert (line[1] == "1") == (default[1] == "true"), f"{key}: the settings file says {line[1]}, the code starts with {default[1]}"
    assert ini[:line.start()].rstrip().endswith('\\n"') and "# " in ini[:line.start()].splitlines()[-1] + ini[:line.start()].splitlines()[-2], \
        f"{key}: no words about it in the settings file"
    row = re.search(rf"^\| `{key}` \| ([01]) \(the default; new in 0\.42\.5\): (.+) \|$", readme, re.M)
    assert row, f"{key}: no row in the README's table"
    assert row[1] == line[1] and "0 = " in row[2], f"{key}: the README has to say what 0 does"
    assert says_if_tried(row[2]), f"{key}: the README has to say that nobody has played it, or what was seen on which day"
    assert re.findall(rf"\b(?:g_cfg|c)\.{key}\b", code), f"{key}: nothing in the code asks for it"
assert plugin.count("for (const MendKey& s : MEND_KEYS)") == 1 and plugin.count("for (const MendKey& k : MEND_KEYS)") == 1
print(f"PASS {len(keys)} switches: field, settings file, README and code")
