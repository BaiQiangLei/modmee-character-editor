"""A switch that got a new name in 0.42.7 or later is decided by the new name only.

0.42.6 wrote group_people=0 into every modmee.ini, because the game had made none of the other people of a group. 0.42.7 shows
them, and a player who updates keeps the old file: so the switch is called group_rows now, and a line with the old name changes
nothing, whatever it says and wherever it stands. The same for eye_jason, which is jason_eyes since 0.42.7. The settings, their
tables and the loop that goes through modmee.ini run here as they stand in plugin.cpp. Since 0.42.8 modmee.log names such a line.
"""
from pathlib import Path
import re
import subprocess
import tempfile

RENAMED = {
    # 0.42.7
    "group_people": "group_rows",
    "eye_jason": "jason_eyes",
    # 0.42.8, one line per switch, under the line of its part
    # - clothes and looks in the game
    # - the Character page and saved looks
    "place_loads": "look_click",
    # - F5 on Linux
    # - how F5 opens and draws
    # - the time while F5 is open, and the way from a person to a saved look
    # - what the log says for a test in the game
}
root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
readme = (root / "README.md").read_text()


def cut(start, end):
    i = plugin.index(start)
    return plugin[i:plugin.index(end, i)]


ini = cut("const char* DEFAULT_INI =", ";\n") + ";\n"
source = "\n".join(p.read_text(errors="replace") for p in sorted((root / "source/src").rglob("*")) if p.suffix in (".inc", ".cpp", ".hpp"))
names = cut("constexpr RenamedKey RENAMED_KEYS[] = {", "\n};")
assert dict(re.findall(r'\{"(\w+)", "(\w+)"\}', names)) == RENAMED, "RENAMED_KEYS of plugin.cpp and this list are not the same"
source = source.replace(names, "")
for old, new in RENAMED.items():
    assert f"Config::{old}" not in source and f"g_cfg.{old}" not in source and f'"{old}"' not in source, f"{old}: the code still knows it"
    assert f'"{old}=' not in ini and f'"{new}=' in ini, f"{old}: Modmee still writes it, or does not write {new}"
    above = ini[:ini.index(f'"{new}=')].split('\\n"\n')[-7:]
    assert any(old in x for x in above) and any("does nothing any more" in x for x in above), f"{new}: modmee.ini does not say what became of {old}"
    row = re.search(rf"^\| `{new}` \| .+ \|$", readme, re.M)
    assert row and f"`{old}" in row[0] and "does nothing any more" in row[0], f"{new}: its row in the README does not say what became of {old}"
    assert not re.search(rf"^\| `{old}` \|", readme, re.M), f"{old}: still a row of its own in the README"

config = "\n".join(x for x in plugin.split("\n") if x.startswith("constexpr uint32_t PERSCHAR_")) + "\n" + cut("struct Item {", "\n};") + "\n};\n" + cut("struct Config {", "\nstruct SmoothKey {")
tables = cut("struct SmoothKey {", "\nConfig g_cfg;") + "\n" + cut("struct SteadyKey {", "\nint wd_sex_of_model(")
reader = cut("    Config c;\n    std::string bad_key;", "    if (!c.picked_seen && (c.enabled || c.source_model))")
code = r"""#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#define logf(...) ((void)0)
#define MM_BASE "modmee"
#define MM_NAME "modmee"
bool g_ct_off = false;  // content_tags
""" + "\n".join(x for x in plugin.split("\n") if re.match(r'#include "core/', x)) + "\n" + config + "\n" + tables + "\nConfig g_cfg;\n" + ini + \
    cut("std::string trim(std::string s)", "// editor_key=") + cut("bool editor_key_parse(", "\n}\n") + "\n}\n" + r"""
bool ini_waits(size_t, char*, size_t) { return false; }
bool ini_line(const std::string& text, size_t& at, char* line, size_t room)
{
    if (at >= text.size())
        return false;
    const size_t end = std::min(text.find('\n', at), text.size());
    snprintf(line, room, "%s", text.substr(at, end - at).c_str());
    at = end + 1;
    return true;
}
std::string g_old_names;  // what the log says of lines with an old name
Config read(const std::string& text)
{
""" + reader + r"""    g_old_names = old_names;
    return c;
}
std::string all(const Config& c)  // every switch of every table, and what else a file of 0.42.6 decides
{
    std::string s = std::to_string(c.enabled) + std::to_string(c.source_model) + c.editor_key + std::to_string(c.jason_eyes_way);
    const auto add = [&](const auto& table) {
        for (const auto& k : table)
            s += std::string(" ") + k.key + (c.*k.at ? "=1" : "=0");
    };
    add(SMOOTH_KEYS), add(MEND_KEYS), add(QUIET_KEYS), add(MEND_0426_KEYS), add(MEND_0427_KEYS), add(MEND_0428_KEYS), add(MEND_0429_KEYS), add(MEND_0430_KEYS), add(STEADY_KEYS);
    return s;
}
int bad = 0, good = 0;
void check(bool ok, const std::string& what) { ok ? ++good : ++bad; if (!ok) printf("FAILED: %s\n", what.c_str()); }
void renamed(const std::string& was, const std::string& now, bool Config::*at)
{
    const std::string whole = DEFAULT_INI, mine = "enabled=1\r\nsource_model=95460bfdb3907738\r\neditor_key=F7\r\nundo_waits=0\r\n";
    const bool on = Config{}.*at;
    read(mine);
    check(g_old_names.empty(), "the log names an old switch where there is none: " + g_old_names);
    read(mine + was + "=1\r\n");
    check(g_old_names == was + " (it is called " + now + " now)", was + ": the log does not say what became of it: " + g_old_names);
    for (const std::string v : {"0", "1", "2", "true", "", " 1 # mine"}) {
        const std::string line = was + "=" + v + "\r\n", say = line.substr(0, line.size() - 2) + ": ";
        for (const std::string& file : {std::string(), mine, whole})
            check(all(read(line + file)) == all(read(file)) && all(read(file + line)) == all(read(file)), say + "a file of " + std::to_string(file.size()) + " letters says something else with it");
        check(read(line).*at == on && read(mine + line).*at == on, say + now + " is not what it is by itself any more");
        for (const bool want : {false, true}) {
            const std::string fresh = now + (want ? "=1\r\n" : "=0\r\n");
            check(read(line + fresh).*at == want && read(fresh + line).*at == want, say + "it speaks into " + fresh.substr(0, fresh.size() - 2));
        }
    }
    check(read(whole).*at == on, now + ": the file Modmee writes and the code do not start with the same");
}
int main()
{
""" + "".join(f'    renamed("{old}", "{new}", &Config::{new});\n' for old, new in RENAMED.items()) + r"""    printf("%s: %d checks of the switches with a new name are right, %d are not\n", bad ? "FAIL" : "PASS", good, bad);
    return bad != 0;
}
"""
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "renamed_switches.cpp"
    path.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I" + str(root / "source/src"), str(path), "-o", str(path.with_suffix(""))], check=True)
    subprocess.run([str(path.with_suffix(""))], check=True, timeout=120)
