"""A saved character ("Save current character", Replace, Rename) is written beside the game, and the place holds either the
old file or the new one, whole.

Until 0.42.6 the game's own thread did it: a file is written, read back and moved onto its place, then its recovery copy the
same way. A disk that had to wake up held the game that long; a disk that was full, or a file another program held, lost the
save. The production code of either tree runs here over a disk that takes its time, is full, holds a file, loses half of
what it was given, or belongs to a game that is killed: before every single thing the disk is asked, and in the middle of
every write. "power": what the disk had not confirmed at that moment is zeros afterwards."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

import _sleep_in

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
creator, plugin, impex, thumbs = ((src / n).read_text() for n in ("creator.inc", "plugin.cpp", "impex.inc", "thumbs.inc"))
new = (src / "slots_beside.inc").exists()


def part(text, start, stop, end=False):
    pos = text.index(start)
    stop_at = text.index(stop, pos)
    return text[pos:stop_at + (len(stop) if end else 0)]


def fn(text, start):
    return part(text, start, "\n}\n", True)


def line(text, start):
    return part(text, start, "\n", True)


disk = r"""
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fcntl.h>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <unordered_map>
#include <vector>
#include "core/asker.hpp"
#include "core/body_finish.hpp"
#include "core/document.hpp"
#include "core/file_lane.hpp"
#include "core/last_answer.hpp"
#include "core/npc_variant.hpp"
#include "core/view.hpp"
#include "impex_fmt.h"
namespace finish = modmee::finish;
namespace fs = std::filesystem;
using DWORD = unsigned long;
constexpr DWORD ERROR_FILE_NOT_FOUND = 2, ERROR_ACCESS_DENIED = 5, ERROR_SHARING_VIOLATION = 32, ERROR_LOCK_VIOLATION = 33, ERROR_FILE_EXISTS = 80,
                ERROR_DISK_FULL = 112, ERROR_ALREADY_EXISTS = 183;
constexpr int MOVEFILE_REPLACE_EXISTING = 1, MOVEFILE_WRITE_THROUGH = 8, WD_N = 39;
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0x072b3ff4;
// ---- the disk: a file it opens takes 1.5 ms, a move 3 ms, one it has to confirm 20 ms
const std::thread::id script = std::this_thread::get_id();
int waited_us = 0;                 // what the script thread waited for it
std::atomic<bool> stopped{false};  // it does not answer (only asked of another thread)
std::atomic<bool> full{false};     // it takes half of a write and no more
std::atomic<bool> lying{false};    // the same, and it says that all is well
std::atomic<bool> no_write{false}; // a folder without write permission
std::atomic<int> asked{0}, moves{0};
int kill_at = 0;                   // the game is killed when that is asked
bool power = false;                // and the power goes with it
std::mutex held_mx;
std::map<std::string, std::chrono::steady_clock::time_point> held_until;  // another program has these files open
std::map<std::string, bool> confirmed;                                    // written files, and whether the disk said they are on it
void hold(const fs::path& file, int ms) { std::lock_guard l(held_mx); held_until[file.string()] = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms); }
bool is_held(const std::string& file) { std::lock_guard l(held_mx); const auto it = held_until.find(file); return it != held_until.end() && std::chrono::steady_clock::now() < it->second; }
void ask(int us) {
    if (++asked == kill_at) {
        if (power) {
            std::lock_guard l(held_mx);
            for (const auto& [file, ok] : confirmed) {
                std::error_code ec;
                const auto n = fs::file_size(file, ec);
                if (!ok && !ec) std::ofstream(file, std::ios::binary) << std::string(n, '\0');
            }
        }
        _exit(77);
    }
    if (std::this_thread::get_id() == script) { waited_us += us; return; }
    while (stopped) std::this_thread::sleep_for(std::chrono::milliseconds(1));
}
thread_local DWORD last = 0;
DWORD GetLastError() { return last; }
void SetLastError(DWORD e) { last = e; }
struct Open { std::string file; int fd = -1; };
std::map<FILE*, Open*> open_files;
ssize_t open_write(void* c, const char* b, size_t n) {
    auto& o = *static_cast<Open*>(c);
    const size_t half = n / 2;
    if (::write(o.fd, b, half) != ssize_t(half)) std::abort();
    ask(0);
    if (lying) return ssize_t(n);
    if (full) { errno = ENOSPC; last = ERROR_DISK_FULL; return 0; }
    if (::write(o.fd, b + half, n - half) != ssize_t(n - half)) std::abort();
    return ssize_t(n);
}
int open_close(void* c) {
    auto* o = static_cast<Open*>(c);
    const int r = ::close(o->fd);
    std::lock_guard l(held_mx);
    std::erase_if(open_files, [&](const auto& x) { return x.second == o; });
    delete o;
    return r;
}
FILE* _wfopen(const char* p, const wchar_t* m) {
    const std::wstring mode(m);
    if (!std::strcmp(p, "NUL")) return std::fopen("/dev/null", "wb");
    ask(1500);
    if (mode[0] == L'r') {
        if (is_held(p)) { last = ERROR_SHARING_VIOLATION, errno = EACCES; return nullptr; }
        FILE* f = std::fopen(p, "rb");
        if (!f) last = ERROR_FILE_NOT_FOUND;
        return f;
    }
    if (no_write) { last = ERROR_ACCESS_DENIED, errno = EACCES; return nullptr; }
    const int fd = ::open(p, O_WRONLY | O_CREAT | (mode == L"wbx" ? O_EXCL : O_TRUNC), 0644);
    if (fd < 0) { last = errno == EEXIST ? ERROR_FILE_EXISTS : ERROR_FILE_NOT_FOUND; return nullptr; }
    auto* o = new Open{p, fd};
    FILE* f = fopencookie(o, "wb", {nullptr, open_write, nullptr, open_close});
    std::lock_guard l(held_mx);
    open_files[f] = o;
    confirmed[p] = false;
    return f;
}
FILE* _fileno(FILE* f) { return f; }
int _commit(FILE* f) {
    ask(20000);
    if (full) { last = ERROR_DISK_FULL, errno = ENOSPC; return -1; }
    std::lock_guard l(held_mx);
    confirmed[open_files.at(f)->file] = true;
    return 0;
}
bool MoveFileExW(const char* a, const char* b, int flags) {
    ask(flags & MOVEFILE_WRITE_THROUGH ? 20000 : 3000);
    if (no_write || is_held(b)) { last = ERROR_ACCESS_DENIED; return false; }
    if (!(flags & MOVEFILE_REPLACE_EXISTING) && fs::exists(b)) { last = ERROR_ALREADY_EXISTS; return false; }
    if (std::rename(a, b)) { last = ERROR_FILE_NOT_FOUND; return false; }
    ++moves;
    std::lock_guard l(held_mx);
    confirmed[b] = confirmed[a];
    confirmed.erase(a);
    return true;
}
bool DeleteFileW(const char* p) { ask(1500); return std::remove(p) == 0; }
struct SYSTEMTIME { unsigned short wYear = 2026, wMonth = 12, wDay = 24, wHour = 20, wMinute = 5, wSecond = 7; };
void GetLocalTime(SYSTEMTIME* t) { *t = {}; }
unsigned long long GetTickCount64() { static unsigned long long n = 5000; return ++n; }
"""

editor = r"""
// ---- what the places need of the editor
std::string log_text;
std::mutex log_mx;
void logf(const char* format, ...) {
    char b[1200];
    std::string f = format;
    for (size_t i; (i = f.find("%ls")) != std::string::npos;) f.erase(i + 1, 1);  // (a path's letters are not wide here)
    va_list a;
    va_start(a, format);
    vsnprintf(b, sizeof b, f.c_str(), a);
    va_end(a);
    std::lock_guard l(log_mx);
    log_text += std::string(b) + "\n";
}
struct { bool save_worker = true, saves_beside = true, pages_beside = true, slots_beside = true, street_looks = true; } g_cfg;
modmee::FileLane& g_disk = *new modmee::FileLane;
modmee::Asker& g_folders = *new modmee::Asker;
double tick_spent() { return 0; }
fs::path g_dir;
double g_now = 100;
uint32_t g_cc_who = PERSCHAR_LUCIA, g_who_played = PERSCHAR_LUCIA;
fs::path cc_char_file_of(uint32_t w) { return g_dir / (w == PERSCHAR_JASON ? "jason.txt" : "lucia.txt"); }
fs::path cc_char_file() { return cc_char_file_of(g_cc_who); }
bool cc_other() { return g_cc_who != PERSCHAR_LUCIA; }
bool lc_unconfirmed() { return false; }
void fc_cancel(const char*) {}
void cc_cmp(bool) {}
bool ui3 = false;
bool cc_ui3_on() { return ui3; }
std::string cc_look_name() { return "cs_mandy"; }
std::string cc_head_name() { return ""; }
struct StreetLook {};
std::string g_street_lost;
void street_write(FILE*) {}  // tests/street_look.py
void street_note() {}
void street_line(const char*, StreetLook&) {}
std::string street_name(const StreetLook&) { return "somebody"; }
namespace body_preset {
struct Choice { uint64_t body = 0; };
void write(FILE*) {}
Choice parse(const char*) { return {}; }
std::string name(uint64_t) { return "?"; }
}
namespace facecopy { bool face_key(const char*) { return true; } }
std::vector<std::pair<std::string, std::string>> g_people{{"cs_mandy", "Mandy"}};
uint64_t g_full_model = 0;
void cpy_write(FILE*) {}
std::string g_walk_pick = "walkstyle 0", g_cc_note;
float g_cc_size = 1.0f;
int g_cc_warmth = 0, g_cc_skin = 12, g_cc_zone[3] = {}, g_cc_wet = 0, g_cc_marks = 0;
finish::Settings g_finish;
void hc_write(FILE*) {}
uint32_t g_cc_head = 0;
std::map<uint32_t, float> g_cc_over{{0x10, .5f}, {0x11, .25f}};
constexpr int FS_N = 1, JG_N = 1, CF_N = 1;
float g_fs_v[FS_N] = {0.25f}, g_jg_v[JG_N] = {0.f}, g_cf_v[CF_N] = {0.f};
struct { const char* key; } FS_CTLS[FS_N] = {{"jaw_width"}}, CF_CTLS[CF_N] = {{"tops"}};
struct { const char* key; float def; } JG_CTLS[JG_N] = {{"chest", 0.f}};
void cm_write(FILE*) {}
int su_wear_for_file() { return 0; }
std::string odd;  // one more line of the look, which nobody can read again
void wd_write_both(FILE* f, int) { std::fprintf(f, "wear 4 0000abcd:00000000\n%s", odd.c_str()); }
std::map<fs::path, modmee::Document> pending_unused;
bool g_cc_dirty = false;
double g_cc_save_at = 0;
constexpr int P_SAVED = 1, P_WHO = 2;
struct { int page = P_SAVED, sel = 0; bool open = true; } g_cc;
std::vector<int> g_cc_undo;
struct { bool on = false; } g_pe;
double g_pe_slots_at = -1e9;
modmee::LastAnswer<int> g_pe_slots_look;
void cc_row(CcView& v, int kind, std::string text) { auto& r = v.rows.emplace_back(); r.kind = kind, r.text = std::move(text); }
constexpr uint32_t SU_TB_PORTRAIT = 0xffffffff;
std::map<uint32_t, int> have;          // whether a portrait is there (2: not known)
std::vector<int> portraits;            // the places a picture was taken for
void tb_set_have(uint32_t, uint32_t key, int h) { have[key] = h; }
void tb_after_slot_save(int n) { portraits.push_back(n); }
"""

old_tree = r"""
namespace slotsave { void tick() {} void end() {} bool busy(int) { return false; } void rows(CcView&) {} std::deque<int> going; }
"""

program = disk + editor + _sleep_in.profile + line(thumbs, "uint32_t tb_slot_key(") + line(creator, "constexpr int SU_STRIP_N") + line(creator, "inline std::string su_look_title(") + \
    fn(plugin, "std::string trim(std::string s)") + part(creator, "std::map<std::filesystem::path,modmee::Document> cc_pending_files;", "namespace saved_part") + r"""
#include "pages_beside.inc"
#include "sharing_files.inc"
namespace sharing { modmee::LastAnswer<int> seen; bool rename(const std::string&) { return false; } }
""" + (part(creator, "struct CcSlot;\nnamespace slotsave {", "struct CcSlot {") if new else "") + part(creator, "struct CcSlot {", "void cc_slot_wardrobe(int n);") + r"""
int loads = 0;
""" + part(creator, "void cc_slot_load(int n)\n{", "    modmee::Document document;") + "    ++loads;\n}\n" + fn(creator, "void cc_slot_del(int n)\n{") + \
    (fn(impex, "std::string ix_file_bytes(") if new else "") + fn(impex, "bool ix_put_file(") + fn(impex, "bool ix_rename(") + \
    ('#include "slots_beside.inc"\n' if new else old_tree) + f"constexpr bool new_way = {str(new).lower()};\n" + r"""
// ---- the test
int failed = 0, worst = 0, quiet_ticks = 15;
void check(bool ok, const std::string& what) { std::printf("  %s: %s\n", ok ? "ok" : "FAILED", what.c_str()); failed += !ok; }
void tick(double dt = 0.02) {
    g_now += dt;
    waited_us = 0;
    slotsave::tick();
    cc_slots_page();
    worst = std::max(worst, waited_us);
}
// A save, or the list of the page. It is asked for itself: a thread can begin many ms late, and a save that was given
// before the first list was there has no place in F5 yet (busy() does not name it).
bool on_its_way() { return !slotsave::going.empty() || g_cc_slots_look.on_its_way() || g_cc_slots_at < -1e8; }
void settle(double seconds = 0) {  // the clock of the game goes on so long, then until nothing is on its way
    for (double t = 0; t < seconds; t += 0.02) { tick(); std::this_thread::sleep_for(std::chrono::microseconds(200)); }
    for (int quiet = 0; quiet < quiet_ticks;) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        tick(0);
        quiet = on_its_way() ? 0 : quiet + 1;
    }
}
template <class F> int cost(F f) { waited_us = 0; f(); return waited_us; }
std::string text(const fs::path& p) { std::ifstream f(p, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
bool has(const std::string& s, const std::string& what) { return s.find(what) != std::string::npos; }
fs::path at(int n, uint32_t who = PERSCHAR_LUCIA) { return sharing::slot(who, n); }
bool whole(const fs::path& p) { modmee::Document d; return d.parse(text(p), WD_N); }
std::string skin(const fs::path& p) {  // which look a file holds
    modmee::Document d;
    if (!d.parse(text(p), WD_N)) return fs::exists(p) ? "not whole" : "no file";
    for (const auto& l : d.lines) if (l.rfind("skin ", 0) == 0) return l.substr(5);
    return "?";
}
std::string name_of(const fs::path& p) {
    std::istringstream s(text(p));
    for (std::string l; std::getline(s, l);) if (auto n = ix::saved_name(l); !n.empty()) return n;
    return "";
}
std::vector<std::string> files_in(const char* folder) {
    std::vector<std::string> all;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(sharing::home() / folder, ec)) if (e.is_regular_file()) all.push_back(text(e.path()));
    std::sort(all.begin(), all.end());
    return all;
}
int stages() {  // what an unfinished save leaves behind
    int n = 0;
    std::error_code ec;
    for (const auto& e : fs::recursive_directory_iterator(g_dir, ec)) n += e.path().extension() == ".pending" || e.path().extension() == ".stage";
    return n;
}
std::string listed(int n) {  // what F5 shows in that place
    for (const auto& s : g_cc_slots) if (s.n == n) return s.custom.empty() ? "(no name)" : s.custom;
    return "";
}
bool any_row(const char* what) { CcView v; slotsave::rows(v); return std::any_of(v.rows.begin(), v.rows.end(), [&](const CcRow& r) { return has(r.text, what); }); }
void wear(int look) { g_cc_skin = look; }  // the character looks different now
void save(int want = 0) { cc_slot_new(want); }
bool rename(int n, const std::string& name) { g_slot_edit = {n, g_cc_who, name, false}; const bool ok = ix_rename(n, name); if (ok) g_slot_edit = {}; return ok; }
void opened() { g_cc_slots_at = -1e9; settle(); }  // Saved characters is open and shows its list
void folder(const fs::path& to) { g_dir = to; fs::create_directories(to); g_cc_slots.clear(); g_slot_edit = {}; portraits.clear(); g_cc_note.clear(); opened(); }

// what each of the three makes, the old way: in the end the new way has to leave the same bytes
struct Made { std::string fresh, named, replaced; std::vector<std::string> recovery, removed; };
Made three(const fs::path& to) {
    Made m;
    folder(to);
    wear(12); save(); settle();
    m.fresh = text(at(1));
    rename(1, "Evening"); settle();
    m.named = text(at(1));
    wear(20); cc_slot_replace(1); settle();
    m.replaced = text(at(1));
    m.recovery = files_in("recovery"), m.removed = files_in("removed");
    return m;
}

void fine(const fs::path& home) {
    g_cfg.slots_beside = false;
    const Made before = three(home / "old way");
    check(whole(at(1)) && skin(at(1)) == "20" && name_of(at(1)) == "Evening" && before.recovery.size() == 4 && before.removed.size() == 1, "slots_beside=0: as 0.42.6");
    g_cfg.slots_beside = true;
    const Made now = three(home / "beside");
    check(now.fresh == before.fresh && !now.fresh.empty(), "a new place: the same bytes");
    check(now.named == before.named && now.replaced == before.replaced, "Rename and Replace: the same bytes, a replaced place keeps its name");
    // (the old way has one more: a named look that is replaced lies there without its name for a moment)
    check(now.recovery.size() == 3 && std::includes(before.recovery.begin(), before.recovery.end(), now.recovery.begin(), now.recovery.end()) &&
              now.removed == before.removed, "the same recovery copies, the same look in removed");
    check(!stages(), "nothing unfinished is left");

    // how long the game waits
    folder(home / "time");
    worst = 0;
    const int a = cost([] { save(); });
    settle();
    const int b = cost([] { rename(1, "Evening"); });
    settle();
    wear(21);
    const int c = cost([] { cc_slot_replace(1); });
    settle();
    std::printf("  the game waits for the disk: Save %.1f ms, Rename %.1f ms, Replace %.1f ms, the longest tick after them %.1f ms\n", a / 1000., b / 1000., c / 1000., worst / 1000.);
    check(a < 1000 && b < 1000 && c < 1000 && worst < 1000, "saving costs no picture");
    check(skin(at(1)) == "21" && name_of(at(1)) == "Evening" && listed(1) == "Evening", "and the character is saved");
    check(portraits == std::vector<int>{1, 1}, "its portrait is taken after Save and after Replace");
}

void seen(const fs::path& home) {  // the player sees that it is being saved, and when it is done
    folder(home / "seen");
    stopped = true;
    save();
    const auto on_way = g_cc_note;
    check(slotsave::busy(1) && listed(1) == "(no name)" && has(on_way, "Saving"), "the place is there at once, F5 says that it is being saved: \"" + on_way + "\"");
    check(g_slot_edit.n == 1 && g_slot_edit.replace, "and its naming box is open");
    check(!fs::exists(at(1)) && portraits.empty(), "nothing is said to be saved before it is");
    cc_slot_load(1);
    const bool waits = !loads && has(g_cc_note, "still being saved");
    cc_slot_del(1);
    check(waits && has(g_cc_note, "still being saved") && slotsave::busy(1), "loading or removing it waits, and F5 says so");
    for (int i = 0; i < 200; ++i) tick();  // four seconds, the list is read again meanwhile
    check(listed(1) == "(no name)" && worst < 1000, "it stays on the page while the list is read again");
    // typed and pressed Enter before the file is there
    check(ix_rename(1, "Quick"), "a name typed meanwhile is taken");
    g_slot_edit = {};
    stopped = false;
    settle();
    check(name_of(at(1)) == "Quick" && skin(at(1)) == "21" && listed(1) == "Quick", "and the file has it");
    check(has(g_cc_note, "Saved as Quick"), "F5 says when it is done: \"" + g_cc_note + "\"");
    cc_slot_load(1);
    check(loads == 1, "then it loads");
    check(portraits.empty(), "no portrait four seconds later: the character may look different by then");
}

void twice(const fs::path& home) {
    folder(home / "twice");
    stopped = true;
    wear(1); save(); g_slot_edit = {};
    wear(2); save(); g_slot_edit = {};
    check(listed(1) == "(no name)" && listed(2) == "(no name)", "two saves one after the other: two places");
    stopped = false;
    settle();
    check(skin(at(1)) == "1" && skin(at(2)) == "2", "each holds the look of its press");
    stopped = true;
    wear(3); cc_slot_replace(1);
    wear(4); cc_slot_replace(1);
    rename(1, "First"); rename(1, "Second");
    stopped = false;
    settle();
    check(skin(at(1)) == "4" && name_of(at(1)) == "Second" && listed(1) == "Second", "a second save of the same place waits for the first, the last one stays");
    check(files_in("removed").size() == 2 && skin(at(2)) == "2", "both looks that gave way are in removed, the other place is as it was");
    // the place is taken by another program (or a second game) before the file is there
    stopped = true;
    wear(5); save();
    const bool third = listed(3) == "(no name)" && g_slot_edit.n == 3;
    std::ofstream(at(3), std::ios::binary) << text(at(2));
    stopped = false;
    settle();
    check(third && skin(at(3)) == "2" && skin(at(4)) == "5", "a place taken meanwhile is not written over: the next free one is used");
    check(listed(4) == "(no name)" && g_slot_edit.n == 4, "and the page and the naming box follow it");
    g_slot_edit = {};
    // Jason is played before her file is there
    stopped = true;
    wear(6); save(); g_slot_edit = {};
    g_cc_who = PERSCHAR_JASON;
    g_cc_slots.clear();
    for (int i = 0; i < 20; ++i) tick();
    const std::string his = g_cc_note = "his";
    stopped = false;
    settle();
    check(skin(at(5)) == "6" && listed(5).empty() && g_cc_note == his, "another character comes meanwhile: her file is hers, his page says nothing of it");
    g_cc_who = PERSCHAR_LUCIA;
    opened();
    check(listed(5) == "(no name)", "back to her: it is on the page");
    // every place is used
    for (int n = 1; n <= 40; ++n) if (!fs::exists(at(n))) std::ofstream(at(n), std::ios::binary) << text(at(2));
    opened();
    save();
    settle();
    check(has(g_cc_note, "All 40 places are taken") && !any_row("Not saved yet"), "all places used: F5 says it as before");
    // F5 believes that a place is free, and another program has just taken it: there is no place for the look, nor for what was
    // pressed on it meanwhile. Until 0.42.7 nobody heard of the second one, not even modmee.log
    fs::remove(at(40));
    opened();
    stopped = true;
    wear(7); save(); g_slot_edit = {};
    const bool showed = listed(40) == "(no name)";
    wear(8); cc_slot_replace(40);
    rename(40, "Lost");
    std::ofstream(at(40), std::ios::binary) << text(at(2));
    log_text.clear();
    stopped = false;
    settle();
    check(showed && skin(at(40)) == "2" && name_of(at(40)).empty() && has(g_cc_note, "All 40 places are taken") && !any_row("Not saved yet"), "the last place is taken meanwhile: the file there stays, F5 says why");
    check(has(log_text, "saving a character failed") && has(log_text, "replacing a character failed") && has(log_text, "renaming a character failed"),
          "what was pressed on that look is not dropped without a word");
}

void broken(const fs::path& home) {  // the disk refuses, for a while or for longer
    folder(home / "full");
    wear(1); save(); g_slot_edit = {}; settle();
    full = true;
    wear(2); save(); settle();
    const std::string said = g_cc_note;
    check(!fs::exists(at(2)) && listed(2).empty() && !slotsave::busy(2), "a full disk: no half file, and F5 shows none");
    check(has(said, "Save failed") && has(said, "keeps it") && any_row("Not saved yet: a character"), "F5 says it: \"" + said + "\"");
    wear(3);  // the player goes on
    settle(12);
    check(!fs::exists(at(2)) && g_cc_note == said, "still full: nothing more is said");
    full = false;
    settle(6);
    check(skin(at(2)) == "2" && listed(2) == "(no name)" && !any_row("Not saved yet"), "room again: what was saved then is saved now");
    full = true;
    const std::string one = text(at(1));
    wear(4); cc_slot_replace(1); settle();
    check(text(at(1)) == one && has(g_cc_note, "Replace failed"), "Replace on a full disk: the old file is as it was");
    rename(2, "Two"); settle();
    check(name_of(at(2)).empty() && has(g_cc_note, "Could not rename"), "Rename on a full disk: the old file is as it was");
    full = false;
    settle(6);
    check(skin(at(1)) == "4" && name_of(at(2)) == "Two" && files_in("removed").size() == 1 && !stages(), "both are done when there is room, the old look is in removed once");

    folder(home / "typed");
    stopped = full = true;
    wear(7); save();
    g_slot_edit.name = "Typed", g_slot_edit.replace = false;
    stopped = false;
    settle();
    check(!g_slot_edit.n && any_row("Not saved yet: Typed"), "a name being typed when the disk refuses is kept with the look");
    full = false;
    settle(6);
    check(skin(at(1)) == "7" && name_of(at(1)) == "Typed", "and saved with it");

    folder(home / "held");
    wear(1); save(); g_slot_edit = {}; settle();
    hold(at(1), 300);
    wear(2); cc_slot_replace(1); settle();
    check(skin(at(1)) == "2", "a file another program holds for 0.3 s: the save waits for it");
    hold(at(1), 3600000);
    wear(3); cc_slot_replace(1);
    rename(1, "Held");
    settle();
    { std::lock_guard l(held_mx); }
    check(skin(at(1)) == "2" && name_of(at(1)).empty(), "held for longer: the old file is as it was");
    { std::lock_guard l(held_mx); held_until.clear(); }
    settle(6);
    check(skin(at(1)) == "3" && name_of(at(1)) == "Held", "both are done when it is free");

    folder(home / "no write");
    no_write = true;
    wear(1); save(); settle();
    check(!fs::exists(at(1)) && any_row("Not saved yet"), "a folder without write permission: kept");
    save(); settle();  // the player tries it again
    no_write = false;
    settle(6);
    check(skin(at(1)) == "1" && !fs::exists(at(2)), "and written once when it may be, also when Save was pressed again meanwhile");
    check(!stages(), "nothing unfinished is left");

    // a file that is not whole
    folder(home / "cut");
    wear(1); save(); g_slot_edit = {}; settle();
    rename(1, "Whole"); settle();
    const std::string good = text(at(1)), half = good.substr(0, good.size() / 2);
    std::ofstream(at(1), std::ios::binary) << half;
    rename(1, "Other"); settle();
    check(text(at(1)) == half && !any_row("Not saved yet"), "a file cut off in the middle is not renamed: \"" + g_cc_note + "\"");
    wear(2); cc_slot_replace(1); settle();
    check(text(at(1)) == half, "nor replaced");
    std::ofstream(at(1), std::ios::binary) << good;
    lying = true;
    wear(3); cc_slot_replace(1); settle();
    save(); settle();
    check(text(at(1)) == good && !fs::exists(at(2)), "a disk that loses half of what it was given and says that all is well: read back before it takes the place");
    lying = false;
    settle(6);
    check(skin(at(1)) == "3" && name_of(at(1)) == "Whole" && skin(at(2)) == "3", "saved when the disk works again");

    // a look with a line that nobody can read again (0.42.7 wrote it, and only the next load said so; no way to such a line is known)
    folder(home / "unreadable");
    wear(1); save(); g_slot_edit = {}; settle();
    rename(1, "Good"); settle();
    const std::string old = text(at(1));
    const auto copies = files_in("recovery");
    const auto too_many = [] { std::string s = "wear 5"; for (int i = 0; i < 65; ++i) s += " 0000abc" + std::string(1, char('0' + i % 10)) + ":00000000"; return s + "\n"; };
    odd = too_many();
    log_text.clear();
    wear(2); save(); settle();
    check(!fs::exists(at(2)) && listed(2).empty() && !g_slot_edit.n && !stages(), "a look with a line that nobody can read is not written, and F5 shows none");
    check(has(g_cc_note, "Save failed. This look could not be read back") && has(log_text, "nobody could load it: line ") && has(log_text, "\"wear\", 1176 letters"),
          "F5 says it, modmee.log names the line: \"" + g_cc_note + "\"");
    g_cc_note = "later";
    settle(12);
    check(g_cc_note == "later" && !any_row("Not saved yet") && !fs::exists(at(2)), "it would not get better: it is not tried again");
    wear(3); cc_slot_replace(1); settle();
    check(text(at(1)) == old && files_in("removed").empty() && files_in("recovery") == copies && listed(1) == "Good" && has(g_cc_note, "could not be read back"),
          "nor does it replace another look, and nothing of that one is moved away");
    // the disk refuses a look, and what is pressed on it meanwhile cannot be read: the kept one takes it over, and says so when its turn comes
    odd.clear();
    full = stopped = true;
    wear(4); save(); g_slot_edit = {};
    odd = too_many();
    wear(5); cc_slot_replace(2);
    stopped = false;
    settle();
    const bool kept = any_row("Not saved yet");
    full = false;
    settle(6);
    check(kept && !fs::exists(at(2)) && !any_row("Not saved yet") && has(g_cc_note, "could not be read back"), "the same for a look that waited for the disk");
    odd.clear();
    wear(6); save(); settle();
    check(skin(at(2)) == "6" && skin(at(1)) == "1" && name_of(at(1)) == "Good", "the next look is saved as always");

    // Remove, while a rename of that place is kept
    folder(home / "removed");
    wear(1); save(); g_slot_edit = {}; settle();
    full = true;
    rename(1, "Ghost"); settle();
    full = false;
    cc_slot_del(1);
    settle(6);
    check(!fs::exists(at(1)) && listed(1).empty(), "a removed character does not come back");
}

void later(const fs::path& home, int what_comes) {
    // The disk refuses one save and takes the next one. F5 had shown the first in that same place, and it comes later: the
    // place, its row, its naming box and what is pressed there belong to the second.
    folder(home / (what_comes ? "later, pressed" : "later, typing"));
    full = true;
    wear(1); save(); settle();
    full = false;
    wear(2); save(); settle();
    check(skin(at(1)) == "2" && g_slot_edit.n == 1 && any_row("Not saved yet"), "the disk refuses a save and takes the next one, which is being named");
    stopped = true;
    for (int i = 0; i < 300; ++i) tick();  // six seconds: the first one is tried again
    check(slotsave::going.size() == 1 && listed(1) == "(no name)" && !slotsave::busy(1), "the first one is on its way again: the place of the second is not said to be saving");
    if (what_comes == 0) {  // it lands while the name is being typed
        stopped = false;
        settle();
        check(skin(at(2)) == "1" && g_slot_edit.n == 1, "it gets a place of its own, the naming box stays where it was opened");
        g_slot_edit = {};
    } else {  // Enter, or Replace, before it lands
        rename(1, "Second");
        wear(3); cc_slot_replace(1);
        stopped = false;
        settle();
        check(skin(at(2)) == "1" && name_of(at(2)).empty(), "it gets a place of its own, without the name of the other");
        check(skin(at(1)) == "3" && name_of(at(1)) == "Second", "what was pressed on the second went to the second");
    }
    check(listed(1) == (what_comes ? "Second" : "(no name)") && listed(2) == "(no name)" && !any_row("Not saved yet"), "F5 shows both");
}

void letters(const fs::path& home) {
    const std::vector<std::string> names{"J\xc3\xbcrgen \xc3\x84\xc3\x96\xc3\x9c\xc3\x9f", "\xe4\xb8\xad\xe6\x96\x87\xe5\x90\x8d\xe5\xad\x97", "\xed\x95\x9c\xea\xb5\xad\xec\x96\xb4 \xec\x9d\xb4\xeb\xa6\x84"};
    folder(home / "\xc3\x9c\x62\x65r \xe4\xb8\xad\xe6\x96\x87 \xed\x95\x9c\xea\xb5\xad\xec\x96\xb4");  // the game's folder as well
    for (int i = 0; i < 3; ++i) {
        wear(i + 1); save(); g_slot_edit = {}; settle();
        rename(i + 1, names[size_t(i)]); settle();
        check(name_of(at(i + 1)) == names[size_t(i)] && listed(i + 1) == names[size_t(i)] && has(g_cc_note, names[size_t(i)]), "the name \"" + names[size_t(i)] + "\"");
    }
    wear(9); cc_slot_replace(2); settle();
    check(skin(at(2)) == "9" && name_of(at(2)) == names[1] && whole(at(2)), "it stays when the place is replaced");
}

void ends(const fs::path& home) {  // the game is closed while it saves
    folder(home / "ends");
    wear(1); save(); rename(1, "Last");
    slotsave::end();
    check(skin(at(1)) == "1" && name_of(at(1)) == "Last" && whole(at(1)), "the game is closed while it saves: the file is whole");
    full = true;
    wear(2); save(); settle();
    full = false;
    slotsave::end();
    check(skin(at(2)) == "2", "what was kept gets one more chance at the end");
    portraits.clear();
    full = true;
    wear(3); save();
    slotsave::end();
    check(!fs::exists(at(3)) && portraits.empty() && has(log_text, "not saved when the game ended"), "what the disk refuses to the end is in the log");
    full = false;
}

// ---- the game is killed while it saves: at every single thing the disk is asked. A game of its own for each (fork).
template <class F> int in_its_own_game(F f) {
    std::fflush(stdout);
    const pid_t game = fork();
    if (!game) { const int r = f(); std::fflush(stdout); _exit(r); }
    int end = 0;
    waitpid(game, &end, 0);
    return WIFEXITED(end) ? WEXITSTATUS(end) : 256 + WTERMSIG(end);
}
void kills(const fs::path& home, bool off) {
    struct Case { const char* what; std::string skin, name, skin_then, name_then; };
    int runs = 0, wrong = 0;
    const auto bad = [&](const std::string& s) { if (++wrong <= 12) std::printf("  FAILED: %s\n", s.c_str()); };
    quiet_ticks = 3;
    for (const Case& c : {Case{"new", "no file", "", "20", ""}, {"replace", "12", "Evening", "20", "Evening"}, {"rename", "12", "Evening", "12", "Later"}}) {
        const std::string what = c.what;
        int k = 1, how = 77;
        for (; how == 77 && k < 200; ++k, ++runs) {
            const std::string when = what + ", killed at " + std::to_string(k) + (off ? " with the power" : "");
            g_dir = home / (what + std::to_string(k));
            fs::create_directories(sharing::home());
            if (what != "new") std::ofstream(at(1)) << "# name Evening\n# Modmee profile 2\nlook cs_mandy\nsize 1.0000\nskin 12\n# End Modmee profile 2\n";
            how = in_its_own_game([&] {
                opened();
                power = off, asked = 0, kill_at = k;
                wear(20);
                if (what == "new") save();
                if (what == "replace") cc_slot_replace(1);
                if (what == "rename") rename(1, "Later");
                settle();
                return 0;
            });
            if (how && how != 77) bad(when + ": the game ends with " + std::to_string(how));
            const std::string look = skin(at(1)), name = name_of(at(1));
            if (!(look == c.skin && name == c.name) && !(look == c.skin_then && name == c.name_then)) bad(when + ": the place holds " + look + " \"" + name + "\"");
            if (!how && !(look == c.skin_then && name == c.name_then)) bad(when + ": not saved at the end");
            if (what == "replace" && look == "20" && files_in("removed").empty()) bad(when + ": the look that gave way is gone");
            if (in_its_own_game([&] { opened(); wear(50); const int n = look == "no file" ? 1 : 2; save(); settle(); return skin(at(n)) == "50" && listed(n) == "(no name)" ? 0 : 1; }))
                bad(when + ": the game started again does not save");
        }
        std::printf("  %s%s: killed at each of %d points\n", c.what, off ? ", and the power with it" : "", k - 2);
        if (new_way && k - 2 < 45) bad(what + ": only " + std::to_string(k - 2) + " points, the test looked before the save was done");
    }
    check(!wrong, "killed " + std::to_string(runs) + " times while it saves: the place holds the old file or the new one, whole" + (wrong ? " - not in " + std::to_string(wrong) : ""));
}

int main(int, char** v) {
    const std::string what = v[1];
    const fs::path home = fs::path(v[2]);
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    if (what == "killed" || what == "power") kills(home, what == "power");  // (first: a game that has threads cannot be copied)
    if (what == "fine") fine(home), seen(home);
    if (what == "twice") twice(home);
    if (what == "broken") broken(home), later(home, 0), later(home, 1);
    if (what == "letters") letters(home), ends(home);
    g_disk.stop();
    std::printf("%d failed\n", failed);
    return failed != 0;
}
"""


def build(folder, *flags):
    (folder / "slots.cpp").write_text(program)
    subprocess.run(["clang++", "-std=c++20", *(flags or ("-fsanitize=address,undefined", "-fno-sanitize-recover=all")), "-Wno-format", "-Wno-format-security", "-pthread",
                    "-I", str(src), "-I", str(root / "tests"), str(folder / "slots.cpp"), "-o", str(folder / "slots")], check=True)
    return folder / "slots"


if __name__ == "__main__":
    os.environ.setdefault("LC_ALL", "C.UTF-8")
    with TemporaryDirectory() as tmp:
        exe = build(Path(tmp), *sys.argv[1:])
        bad = False

        def group(what):
            home = Path(tmp) / what
            home.mkdir()
            return what, subprocess.run([str(exe), what, str(home)], timeout=120, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

        with ThreadPoolExecutor(2) as pool:
            for what, ran in pool.map(group, ("killed", "power", "broken", "fine", "twice", "letters")):
                print(f"{what}\n{ran.stdout}", end="", flush=True)
                bad |= ran.returncode != 0
    if bad:
        raise SystemExit("FAILED")
    if new:
        assert "    slotsave::end();\n" in fn(creator, "void cc_shutdown()"), "a save on its way is not waited for at the end"
        assert "g_disk.stop();" in part(plugin, "void core_shutdown()", 'logf("core unloaded");'), "the file lane outlives the DLL"
    print("PASS a saved character is written beside the game: the old file or the new one, whole, and nothing is lost")
