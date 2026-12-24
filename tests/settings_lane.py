"""Nobody waits for modmee.ini (modmee.ini settings_beside=1).

Up to 0.42.4 the game's own thread asked for the file once a second, all the time, and a setting switched in F5 read it on
the spot: 25 ms for every try while another program held it, up to seven (one switched setting took 43 ms in the game on
23 December; that the file was held is likely, not proven). Here every answer of the disk takes 250 ms. Counted is the
longest tick of the script thread; and a file edited by hand, one that is deleted or held, and the settings chosen in F5
have to end up as before.

    python3 tests/settings_lane.py [another tree]
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import _in_time

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
src = root / "source/src"
plugin = (src / "plugin.cpp").read_text()
later = (src / "settings_beside.inc").exists()


def cut(a, b):
    i = plugin.index(a)
    return plugin[i:plugin.index(b, i)]


code = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#include "spent.h"
#include "core/file_lane.hpp"
#define MM_BASE "modmee"
#define MM_NAME "modmee"
using DWORD = unsigned long;
struct FILETIME { long t = 0; };
constexpr DWORD ERROR_FILE_NOT_FOUND = 2, ERROR_PATH_NOT_FOUND = 3, ERROR_ACCESS_DENIED = 5, ERROR_SHARING_VIOLATION = 32, ERROR_LOCK_VIOLATION = 33;
constexpr int GetFileExInfoStandard = 0, MOVEFILE_REPLACE_EXISTING = 1;
struct WIN32_FILE_ATTRIBUTE_DATA { FILETIME ftLastWriteTime; };
std::filesystem::path g_dir;
double g_now = 100, g_cfg_check = -10;
FILETIME g_cfg_time;
std::thread::id script = std::this_thread::get_id();
std::atomic<int> answer{0};             // ms the disk takes for every question
std::atomic<int> asked{0}, wrote{0};    // questions of the script thread; how often modmee.ini was written
std::atomic<long> written{1};
std::atomic<bool> held{false};          // another program has it open
thread_local DWORD last = 0;
void disk() {
    if (std::this_thread::get_id() == script) ++asked;
    if (answer) std::this_thread::sleep_for(std::chrono::milliseconds(answer.load()));
}
DWORD GetLastError() { return last; }
void Sleep(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
int GetFileAttributesExW(const char* p, int, WIN32_FILE_ATTRIBUTE_DATA* d) {
    disk();
    if (!std::filesystem::exists(p)) { last = ERROR_FILE_NOT_FOUND; return 0; }
    d->ftLastWriteTime.t = written;
    return 1;
}
int CompareFileTime(const FILETIME* a, const FILETIME* b) { return a->t < b->t ? -1 : a->t > b->t; }
FILE* _wfopen(const char* p, const wchar_t* m) {
    disk();
    const bool ini = std::filesystem::path(p).extension() == ".ini";
    if (held && ini) { last = ERROR_SHARING_VIOLATION; return nullptr; }
    FILE* f = fopen(p, *m == 'r' ? "rb" : "wb");
    if (!f) last = ERROR_FILE_NOT_FOUND;
    else if (*m != 'r' && ini) ++written, ++wrote;
    return f;
}
bool MoveFileExW(const char* a, const char* b, int) {
    disk();
    if (held) { last = ERROR_SHARING_VIOLATION; return false; }
    if (std::rename(a, b)) return false;
    ++written, ++wrote;
    return true;
}
void logf(const char*, ...) {}
void group_switch() {}  // (#51: group_memory.py)
const char* DEFAULT_INI = "enabled=0\n# the defaults\n";
struct { bool ini_once = true, settings_beside = true; } g_cfg;
modmee::FileLane g_disk;
""" + cut("std::string trim(std::string s)", "// editor_key=") + r"""
std::string made;  // the lines the settings were made from last
int parsed = 0;
bool ini_waits(size_t n, char* line, size_t room);
""" + ('#include "settings_beside.inc"\n' if later else "") + cut("FILE* open_held(", "bool ini_waits(") + cut("void load_cfg(bool force)\n{", "    Config c;\n") + r"""
    ++parsed, made.clear();
    char line[8192];
    size_t at = 0, waiting = 0;
    (void)at;
""" + ("    while (ini_line(text, at, line, sizeof line) || ini_waits(waiting++, line, sizeof line)) made += line;\n" if later else
        "    while (fgets(line, sizeof line, f) || ini_waits(waiting++, line, sizeof line)) made += line;\n    fclose(f);\n") + "}\n" + \
    cut("std::map<std::string, std::string> g_ini_wait;", "// ------------------------------------------------------------------------------------------------\n// \"Become someone\"") + r"""
double longest = 0;
template <class F> void took(F f) {
    const Spent t;
    f();
    longest = std::max(longest, t.ms());
}
void tick(double dt = .02) {
    g_now += dt;
    took([] {
""" + (cut("    if (ini_look_back())\n", "    // A layout mismatch cannot be fixed") if later else cut("    if (g_now - g_cfg_check >= 1.0) {", "    // A layout mismatch cannot be fixed")) + r"""
    });
}
template <class F> bool within(double seconds, F done) {  // of the game; a tick is 2 ms of real time, so the disk's 250 ms are 2.5 s
    for (const double end = g_now + seconds; g_now < end; tick()) {
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return done();
}
void rest() { answer = 0; within(4, [] { return false; }); }
std::string disk_text() { std::ifstream f(g_dir / "modmee.ini", std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
void by_hand(const std::string& t) { std::ofstream(g_dir / "modmee.ini", std::ios::binary) << t; ++written; }
bool has(const std::string& t, const char* what) { return t.find(what) != std::string::npos; }
int failed = 0;
#define SAY(x, what) do { if (!(x)) { std::printf("FAIL: %s (line %d)\n", what, __LINE__); std::fflush(stdout); ++failed; } } while (0)
double run(const char* what) {
    const std::string mine = "# mine\r\nenabled=0\r\neditor_key=F7\r\n";
    by_hand(mine);
    load_cfg(true);
    rest();
    answer = 250;
    // the game runs and nothing happens
    longest = 0, asked = 0;
    const int before = parsed;
    within(8, [] { return false; });
    const double idle = longest;
    const int quiet = asked;
    SAY(parsed == before, "the same file was read again");
    // a setting switched in F5, as wd_clothes_filter_press does it
    longest = 0;
    took([] { ini_set("wear_any", "1"); load_cfg(true); });
    SAY(has(made, "wear_any=1"), "a setting does not count at once");
    within(1, [] { return false; });
    took([] { ini_set("wear_any", "0"); load_cfg(true); });  // and back, while the file is being written
    SAY(made.rfind("wear_any=0") != std::string::npos && made.rfind("wear_any=0") > (made.rfind("wear_any=1") == std::string::npos ? 0 : made.rfind("wear_any=1")), "the newer choice does not count");
    bool back = false;
    SAY(within(40, [&] { back |= !made.ends_with("wear_any=0\n"); return disk_text() == mine + "wear_any=0\n" && g_ini_wait.empty(); }), "the choice is not in the file");
    within(6, [&] { back |= !made.ends_with("wear_any=0\n"); return false; });
    SAY(!back, "the old value came back for a moment");
    const double clicked = longest;
    // another program holds the file (a scanner, a backup, an editor)
    held = true, longest = 0;
    took([] { ini_set("wear_any", "1"); load_cfg(true); });
    within(3, [] { return false; });
    const double kept = longest;
    held = false;
    SAY(within(80, [&] { return disk_text() == mine + "wear_any=1\n"; }), "a setting chosen while the file was held is lost");
    rest(), answer = 250;
    // edited by hand while the game runs
    longest = 0;
    by_hand(mine + "wear_any=1\nui3=0\n");
    SAY(within(12, [] { return has(made, "ui3=0"); }), "a line written by hand is not read");
    by_hand(mine + "wear_any=1\nui3=1\n");
    took([] { ini_set("glasses", "0"); });  // (and a setting in the same moment)
    SAY(within(60, [] { return has(made, "ui3=1") && has(made, "glasses=0") && has(disk_text(), "ui3=1") && has(disk_text(), "glasses=0") && g_ini_wait.empty(); }),
        "by hand and in F5 at the same time: one of them is lost");
    // not readable for a while, then deleted: the player's settings stay, then the defaults are there
    held = true;
    by_hand(mine);
    within(6, [] { return false; });
    SAY(has(made, "glasses=0"), "a file that is held was taken for an empty one");
    held = false;
    SAY(within(12, [&] { return made == mine; }), "the file is not read once it is free again");
    std::filesystem::remove(g_dir / "modmee.ini");
    SAY(within(20, [] { return has(made, "# the defaults") && has(disk_text(), "# the defaults"); }), "a deleted file does not come back with the defaults");
    const double hand = longest;
    answer = 0;
    ini_set("game_dir", "D:\\GTA");
    ini_settle();
    SAY(has(disk_text(), "game_dir=D:\\GTA") && g_ini_wait.empty(), "the end of the game: not in the file");
    within(3, [] { return false; });
    SAY(has(made, "game_dir=D:\\GTA"), "a setting written on the spot is not in the settings");
    const double most = std::max({idle, clicked, kept, hand});
    std::printf("%s: longest tick with nothing to do %.1f ms (%d questions to the disk in 8 s), a setting switched %.1f ms, while the file is held %.1f ms, edited by hand %.1f ms\n", what, idle, quiet, clicked, kept, hand);
    return most;
}
int main(int, char** v) {
    g_dir = v[1];
    const double now = run("every answer of the disk takes 250 ms");
    Spent::limit(now < 25, "the game does not wait for modmee.ini");
""" + (r"""
    // switched off while a look is on its way: the file is not asked for in every tick from then on
    rest(), answer = 250;
    SAY(within(3, [] { return g_ini_look != nullptr; }), "no look at the file");
    g_cfg.settings_beside = false;
    within(4, [] { return false; }), rest(), asked = 0;
    within(5, [] { return false; });
    SAY(asked <= 6, "settings_beside=0 asks for the file in every tick");
    SAY(run("... with settings_beside=0") > 240, "settings_beside=0 does not ask as before");
""" if later else "") + r"""
    g_disk.stop();
    if (const int end = Spent::end(failed)) return end;
    std::printf("PASS modmee.ini is looked at and read beside the game: longest tick %.1f ms\n", now);
}
"""
with TemporaryDirectory(prefix="settings-lane-") as tmp:
    t = Path(tmp)
    (t / "lane.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security", "-pthread", "-I", str(src), "-I", str(Path(__file__).resolve().parent),
                    str(t / "lane.cpp"), "-o", str(t / "lane")], check=True)
    _in_time.run(t / "lane", t)
