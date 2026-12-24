"""Every switch of 0.42.6's repairs can be found and does something.

As mend_keys.py for 0.42.5: each key of MEND_0426_KEYS stands in Config with the default the settings file is written with, in
the text of modmee.ini and in the README's table (what 0 does, and whether the game has shown it), and the code asks for it.
"""
from pathlib import Path
import re
from _tried import says_if_tried

root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
readme = (root / "README.md").read_text()
loader = (root / "source/src/loader.cpp").read_text()
assert "constexpr MendKey MEND_0426_KEYS[]" in plugin, "0.42.5 has no such table"
table = plugin[plugin.index("constexpr MendKey MEND_0426_KEYS[]"):]
table = table[:table.index("\n};")]
keys = re.findall(r'\{"(\w+)", &Config::(\w+), "([^"]+)"\}', table)
assert len(keys) == table.count("&Config::") and len({k for k, _, _ in keys}) == len(keys) >= 1
config = plugin[plugin.index("struct Config {"):plugin.index("struct SmoothKey {")]
ini = plugin[plugin.index("const char* DEFAULT_INI ="):]
ini = ini[:ini.index(";\n")]
code = "\n".join(p.read_text(errors="replace") for p in sorted((root / "source/src").rglob("*")) if p.suffix in (".inc", ".cpp", ".hpp"))
for key, field, what in keys:
    assert key == field, f"{key}: the key and the field have one name"
    default = re.search(rf"\b{key} = (true|false)\b", config)
    assert default, f"{key}: no such field in Config"
    line = re.search(rf'"{key}=([012])\\n"', ini)  # (2: eye_jason has a second way)
    assert line, f"{key}: not in the settings file Modmee writes"
    assert (line[1] != "0") == (default[1] == "true"), f"{key}: the settings file says {line[1]}, the code starts with {default[1]}"
    way = re.search(rf"\bint {key}_way = (\d);", config)
    assert way[1] == line[1] if way else line[1] in "01", f"{key}: the settings file says {line[1]}, the code {way[1] if way else 'knows on and off only'}"
    before = ini[:line.start()].splitlines()
    assert "# " in before[-1] + before[-2], f"{key}: no words about it in the settings file"
    row = re.search(rf"^\| `{key}` \| ([012]) \(the default; new in 0\.42\.6\): (.+) \|$", readme, re.M)
    assert row, f"{key}: no row in the README's table"
    assert row[1] == line[1] and "0 = " in row[2], f"{key}: the README has to say what 0 does"
    assert says_if_tried(row[2]), f"{key}: the README has to say that nobody has played it, or what was seen on which day"
    # (vise_note is asked for by the loader, which reads that one line of the settings file itself: the core is not there then)
    assert re.findall(rf"\bg_cfg\.{key}\b", code) or f'" {key} = %7[0-9a-z]"' in loader, f"{key}: nothing in the code asks for it"
assert plugin.count("for (const MendKey& s : MEND_0426_KEYS)") == 1 and plugin.count("for (const MendKey& k : MEND_0426_KEYS)") == 1
print(f"PASS {len(keys)} switches of 0.42.6: field, settings file, README and code")
