"""Lucia has the slider "Breasts apart" on Body -> Chest, as Jason (modmee.ini lucia_apart=1; found in #139).

Her list of sliders came without the two values of it. The program reads both lists with the mod's own code, once from the files
and once without them (the copy inside the mod), and moves the slider both ways. A list measured on the player's PC stays as
it is, with the switch on and off.

    python3 tests/lucia_apart.py [another tree]
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
src = root / "source/src"
creator = (src / "creator.inc").read_text()
later = "g_cfg.lucia_apart" in creator


def cut(first, after):
    assert creator.count(first) == 1, first
    i = creator.index(first)
    return creator[i:creator.index(after, i)]


code = r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <iterator>
#include <map>
#include <set>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#include "builtin_lists.inc"
constexpr uint32_t PERSCHAR_LUCIA = 0x1111u, PERSCHAR_JASON = 0x072b3ff4u;
struct Config { bool lucia_apart = true; } g_cfg;
std::filesystem::path g_dir;
uint32_t g_cc_who = PERSCHAR_LUCIA;
double g_now = 0, g_cc_save_at = 0;
bool g_cc_dirty = false;
void logf(const char*, ...) {}
FILE* _wfopen(const char* p, const wchar_t*) { return fopen(p, "rb"); }
std::string trim(std::string s) {
    const auto a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? std::string() : s.substr(a, b - a + 1);
}
constexpr float CC_MIN_CTL = -0.5f, CC_MAX_CTL = 1.5f;
std::map<uint32_t, float> g_cc_over;
void cc_retry_slider(uint32_t, bool = true) {}
float cc_base_of(uint32_t) { return 0; }
struct { int page = 0; } g_cc;
""" + cut("struct CcCtl {\n", "bool g_cc_dirty = false;") + cut("bool cc_other() {", "// the size the slider starts from") + \
    cut("std::string cc_lower(std::string s)\n", "constexpr int CC_NAREAS = 8;") + cut("constexpr int CC_NAREAS = 8;", "// ---- the panel: an own window on its own thread.") + \
    cut("void cc_touch()\n{\n    g_cc_dirty", "// the muscle controls the \"Muscle\" slider moves together") + cut("const CcPair* cc_pair_of(uint32_t id)\n", "// the \"whole body\" sliders") + \
    cut("// what the page's sliders show, in order: a control with two inputs once\n", "        // shop-ui (12-10 \"make it nice\")") + r"""    }
    return v;
}
int failed = 0;
void want(bool right, const char* who, const char* what) { if (!right) ++failed; printf("%s %s: %s\n", right ? "PASS" : "FAIL", who, what); }
constexpr uint32_t APART = 0xb3e7142fu, TOGETHER = 0x36c800c8u;
int rows(uint32_t id) {  // how many rows of the page Chest are this slider
    for (g_cc.page = 0; g_cc.page < int(g_cc_groups.size()) && g_cc_groups[g_cc.page] != "Chest";) ++g_cc.page;
    const auto v = cc_page_ctls();
    return int(std::count_if(v.begin(), v.end(), [&](const CcCtl* c) { return c->id == id; }));
}
void has_it(const char* who) {
    cc_ctl_load();
    want(g_cc_ctls.size() > 100, who, "the list is there");
    want(rows(APART) == 1 && rows(TOGETHER) == 0, who, "one row Breasts apart on the page Chest");
    std::set<uint32_t> ids;
    for (const auto& c : g_cc_ctls) ids.insert(c.id);
    want(ids.size() == g_cc_ctls.size(), who, "no value stands twice in the list");
    if (!cg_has(APART)) return;
    const CcPair* p = cc_pair_of(APART);
    want(p && p == cc_pair_of(TOGETHER) && !strcmp(p->label, "Breasts apart"), who, "its two values are one slider");
    float lo = 0, hi = 0;
    cg_pair_range(APART, TOGETHER, lo, hi);
    want(lo == -CC_MAX_CTL && hi == CC_MAX_CTL, who, "it goes both ways");
    g_cc_over.clear();
    cg_pair_add(APART, TOGETHER, .5f, false);
    want(g_cc_over == std::map<uint32_t, float>{{APART, .5f}}, who, "to the right: further apart, nothing else");
    cg_pair_add(APART, TOGETHER, -.75f, false);
    want(g_cc_over == std::map<uint32_t, float>{{TOGETHER, .25f}}, who, "to the left: closer together, nothing else");
    cg_pair_add(APART, TOGETHER, 0, true);
    want(g_cc_over.empty(), who, "reset: as the game has it");
}
int main(int argc, char** argv) {
    namespace fs = std::filesystem;
    const fs::path plugins = argv[1], tmp = argv[2];
    fs::create_directories(tmp / "files"), fs::create_directories(tmp / "bare"), fs::create_directories(tmp / "own");
    for (const char* f : {"modmee_controls_default.txt", "modmee_controls_default_072b3ff4.txt"}) fs::copy_file(plugins / f, tmp / "files" / f);
    fs::copy_file(plugins / "modmee_controls_default.txt", tmp / "own/modmee_controls_default.txt");
    for (const char* dir : {"files", "bare"}) {
        g_dir = tmp / dir;
        const std::string from = std::string(dir) == "files" ? ", from the file" : ", from inside the mod";
        g_cc_who = PERSCHAR_LUCIA, has_it(("Lucia" + from).c_str());
        g_cc_who = PERSCHAR_JASON, has_it(("Jason" + from).c_str());
""" + (r"""
        g_cfg.lucia_apart = false;
        cc_ctl_load();
        want(rows(APART) == 1, ("Jason" + from).c_str(), "lucia_apart=0 is not about him");
        g_cc_who = PERSCHAR_LUCIA, cc_ctl_load();
        want(g_cc_ctls.size() > 100 && !rows(APART) && !rows(TOGETHER), ("Lucia" + from).c_str(), "lucia_apart=0: no such slider, as in 0.42.5");
        g_cfg.lucia_apart = true;
""" if later else "") + r"""
    }
    // a list measured on the player's PC
    g_dir = tmp / "own", g_cc_who = PERSCHAR_LUCIA;
    for (const bool on : {true, false}) for (const bool there : {true, false}) {
        FILE* f = fopen((g_dir / "modmee_controls.txt").c_str(), "wb");
        fprintf(f, "# modmee-measure 2: x\n377b0101 3.0000 Chest | Breast\n");
        if (there) fprintf(f, "b3e7142f 2.5000 Chest | Breast\n36c800c8 2.4000 Chest | Breast\n");
        fclose(f);
        g_cfg.lucia_apart = on;
        cc_ctl_load();
        want(g_cc_ctls.size() == (there ? 3u : 1u) && rows(APART) == int(there), "Lucia, her own measured list", "stays as it is");
    }
    return failed != 0;
}
"""
with tempfile.TemporaryDirectory(prefix="modmee-lucia-apart-") as tmp:
    file = Path(tmp) / "test.cpp"
    file.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-w", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(src), str(file), "-o", tmp + "/test"], check=True)
    subprocess.run([tmp + "/test", str(root / "plugins"), tmp + "/run"], check=True, timeout=60)
print("PASS Lucia and Jason both have the slider Breasts apart")
