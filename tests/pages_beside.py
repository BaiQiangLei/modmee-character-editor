"""F5's pages show the player's own files (saved looks, saved outfits, imported characters, files to import ...) and read them
again every few seconds while they are open. Up to 0.42.4 the game's own thread did that: a disk that was asleep or a virus
scanner held the game each time.

The production code of eight lists runs here on a file layer that answers every question after 10 seconds. Counted: how long
one picture of the page holds the game. Seconds are the test's own clock, moved by its ticks; what a page really waits is
measured too."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import _slots

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
read = lambda n: (src / n).read_text()
creator, outfits, imported, colours, impex, importer, store, launcher = map(read, (
    "creator.inc", "outfitlib.inc", "imported.inc", "material_colours.inc", "impex.inc", "import_ui.inc", "outfitlib.h", "furrvi_files.hpp"))
new = (src / "pages_beside.inc").exists()


def part(text, start, stop, after=""):
    pos = text.index(start, text.index(after) + len(after))
    return text[pos:text.index(stop, pos)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


street = read("street_look.inc") if (src / "street_look.inc").exists() else ""  # the name of somebody who is not on the list
if street:
    street = part(street, "struct StreetLook {", "uint64_t lc_model();") + fn(street, "std::string street_name(") + fn(street, "void street_line(")


def slow(text):  # every question goes through the test's file layer
    return text.replace("std::filesystem::", "std::slowfs::").replace("std::ifstream", "std::slowfs::ifstream")


code = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstring>
#include <cwchar>
#include <cwctype>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#include "spent.h"
#undef NDEBUG
// ---- the file layer
std::thread::id script = std::this_thread::get_id();
std::atomic<double> now_{1000};      // the test's clock, seconds
std::atomic<double> answer{0};       // every question about a file is answered after so many of them
std::atomic<bool> over{false};       // the test ends: everything answers
std::atomic<int> asking{0};          // questions on their way beside the game
double held = 0;                     // seconds the game's thread waited for an answer
int questions = 0;                   // that the game's thread asked
void touch() {
    if (std::this_thread::get_id() == script) { held += answer; ++questions; return; }
    const double from = now_;
    ++asking;
    while (now_ < from + answer && !over) std::this_thread::sleep_for(std::chrono::microseconds(20));
    --asking;
}
namespace std::slowfs {
using namespace std::filesystem;
template <class... A> auto exists(const path& p, A&&... a) { touch(); return filesystem::exists(p, a...); }
inline bool exists(file_status s) { return filesystem::exists(s); }
template <class... A> auto is_directory(const path& p, A&&... a) { touch(); return filesystem::is_directory(p, a...); }
template <class... A> auto is_regular_file(const path& p, A&&... a) { touch(); return filesystem::is_regular_file(p, a...); }
inline bool is_regular_file(file_status s) { return filesystem::is_regular_file(s); }
template <class... A> auto create_directories(const path& p, A&&... a) { touch(); return filesystem::create_directories(p, a...); }
template <class... A> auto last_write_time(const path& p, A&&... a) { touch(); return filesystem::last_write_time(p, a...); }
template <class... A> auto file_size(const path& p, A&&... a) { touch(); return filesystem::file_size(p, a...); }
template <class... A> auto symlink_status(const path& p, A&&... a) { touch(); return filesystem::symlink_status(p, a...); }
struct directory_iterator : filesystem::directory_iterator {
    directory_iterator() = default;
    template <class... A> directory_iterator(const path& p, A&&... a) : filesystem::directory_iterator((touch(), p), a...) {}
};
struct ifstream : std::ifstream {
    template <class... A> ifstream(const path& p, A&&... a) : std::ifstream((touch(), p), a...) {}
};
}
FILE* _wfopen(const char* p, const wchar_t*) { touch(); return fopen(p, "rb"); }
// ---- Windows, as far as the lists ask it
using DWORD = unsigned; using HANDLE = void*; using PWSTR = char*;
constexpr DWORD INVALID_FILE_ATTRIBUTES = ~0u, FILE_ATTRIBUTE_REPARSE_POINT = 1024, IO_REPARSE_TAG_SYMLINK = 1, IO_REPARSE_TAG_MOUNT_POINT = 2;
HANDLE const INVALID_HANDLE_VALUE = nullptr;
struct WIN32_FIND_DATAW { DWORD dwReserved0 = 0; };
DWORD GetFileAttributesW(const char*) { touch(); return 0; }
HANDLE FindFirstFileW(const char*, WIN32_FIND_DATAW*) { touch(); return nullptr; }
void FindClose(HANDLE) {}
std::string documents;
constexpr int FOLDERID_Documents = 0;
#define SUCCEEDED(x) ((x) >= 0)
int SHGetKnownFolderPath(int, int, void*, PWSTR* p) { touch(); *p = strdup(documents.c_str()); return 0; }
void CoTaskMemFree(void* p) { free(p); }
uint64_t GetTickCount64() { return uint64_t(now_ * 1000); }
// ---- the mod, as far as the lists need it
namespace fs = std::filesystem;
fs::path g_dir;
double g_now = 1000;
void logf(const char*, ...) {}
constexpr uint32_t PERSCHAR_LUCIA = 0xD058819F, PERSCHAR_JASON = 0x072B3FF4;
uint32_t g_cc_who = PERSCHAR_LUCIA;
struct { bool pages_beside = true, street_looks = true, additem = true, import_ui = true, import_add_open = false; } g_cfg;
std::vector<std::pair<std::string, std::string>> g_people;
std::string trim(std::string s) {
    while (!s.empty() && isspace((unsigned char)s.back())) s.pop_back();
    s.erase(0, std::min(s.find_first_not_of(" \t"), s.size()));
    return s;
}
std::string ix_u8(const std::wstring& w) { return std::string(w.begin(), w.end()); }
struct CcRow { int kind = 0, act = 0, arg = 0; std::string text, value; int transaction = 0, pic = -1; };
struct CcView { std::vector<CcRow> rows; };
void cc_row(CcView& v, int kind, const std::string& text, int act = 0, int arg = 0, const std::string& value = {}, bool = false) { v.rows.push_back({kind, act, arg, text, value}); }
#include "impex_fmt.h"
#include "slow_outfitlib.h"
#include "slow_furrvi_files.hpp"
#include "core/model_list.hpp"
#include "characters/slot_kits.inc"
#include "import_ui_rows.h"
namespace facecopy { bool face_key(const char*) { return true; } }
namespace body_preset {
struct Line { uint64_t body = 0; };
Line parse(const char*) { return {}; }
std::string name(uint64_t) { return "?"; }
}
""" + (r"""
#include "core/asker.hpp"
#include "core/last_answer.hpp"
double tick_spent() { return 0; }
modmee::Asker& g_folders = *new modmee::Asker;
#define MODMEE_LOCAL_GARMENTS
#include "slow_pages_beside.inc"
#undef MODMEE_LOCAL_GARMENTS
""" if new else "") + r"""
CcView v;
// ---- 1 and 2: the saved characters, of the character edited and of everybody (creator.inc)
namespace saved {
""" + _slots.IDLE + street + slow(part(creator, "struct CcSlot {", "struct SlotEdit {") + part(creator, "std::vector<CcSlot> g_cc_slots;", "void cc_start_name(int n)") +
           part(creator, "struct PeSlot {", "void pe_look_pick(int i);")) + r"""
void looks() {
""" + slow(part(creator, "\n", 'cc_row(v, 2, who + "\'s saved characters");', 'v.keys = "Enter: load   Ctrl+F: copy face')) + r"""
}
void people() {
""" + slow(part(creator, "sharing::rows(v);\n", 'cc_row(v, 2, "PUT A SAVED CHARACTER ON "').replace("sharing::rows(v);\n", "")) + r"""
}
}
// ---- 3: the saved outfits (outfitlib.inc)
namespace outfit {
""" + slow(part(outfits, "constexpr int A_OUTFIT_PAGE", "olib::Store& su_outfit_store()") + fn(outfits, "olib::Store& su_outfit_store()") +
           (part(outfits, "void su_outfits_listed()", "// The fingerprint the list shows") if new else fn(outfits, "void su_outfits_scan("))) + r"""
void page() {
""" + slow(part(creator, "\n", "const int body = wd_clothing_body();", 'v.keys = "Up/Down choose   Enter: put that outfit on')) + r"""
}
}
// ---- 4: imported characters (imported.inc)
namespace character {
int g_who_played = 1, sex = 1;
bool g_npc_browse = false;
int wd_body_sex() { return sex; }
bool picker = false, blocked32[8]{};
modmee::models::Slot library[8];
std::string note, g_cc_note;
struct { bool cross = false; } g_subj;
struct { bool on = false; } g_pe;
struct { int get() { return 1; } } g_host;
namespace modmee::compat { bool models(int) { return true; } }
namespace modmee { using namespace ::modmee; }
struct {
    bool pending() const { return false; }
    bool busy() const { return false; }
    unsigned sequence() const { return 18; }
    void cancel() {}
} importSwitch;
void release() {}
namespace panel { void hide() {} }
namespace row { bool lead() { return true; } }
""" + slow(part(imported, "int choice=-1;", "    if(action!=981")) + r"""}
void page() { rows(v); }
}
// ---- 5: the colours of an export (material_colours.inc)
namespace colour {
struct Colour { int base = 0, rgb = 0; bool edited = false; void reset() { rgb = base; } void read(int x) { rgb = x; } };
constexpr int limit = 96;
struct Entry { std::string name, key; Colour colour; };
struct Session { std::string ticket; std::vector<Entry> entries; int current = 0; bool sent = false, stockCopy = false, profile = false; } session;
""" + slow(fn(colours, "Session load(") + fn(colours, "Session shared(")) + \
    slow(part(colours, "modmee::LastAnswer<Session>" if new else "void rows(CcView& view)", "    if (session.sent || ")) + r"""}
void page() { rows(v); }
}
// ---- 6: the folder of the shared characters (impex.inc)
namespace shared {
std::map<uint32_t, bool> g_ix_probe;
int g_ix_probe_left = 0, g_ix_probe_asked = 0;
bool ix_known(uint32_t) { return true; }
fs::path ix_dir() { return fs::path(documents) / "Modmee" / "Characters"; }
bool ix_read(const std::wstring& name, std::string& text, std::string& why, const fs::path& dir = ix_dir()) {
    FILE* f = _wfopen((dir / name).c_str(), L"rb");
    if (!f) return why = "cannot be opened", false;
    char b[4096];
    for (size_t n; (n = fread(b, 1, sizeof b, f)) > 0;) text.append(b, n);
    fclose(f);
    return true;
}
""" + slow(part(impex, "struct IxCard {", "// the real path of an open file") + part(impex, "bool ix_parse(" if new else "bool ix_load(", "// ---- Import\n")) + r"""
void page() {
""" + slow(part(impex, "\n", 'cc_row(v, 2, "Shared characters");', "void ix_rows(CcView& v)\n{")) + r"""
}
}
// ---- 7: the files to import (import_ui.inc)
namespace import {
namespace imp { fs::path kit_dir() { return g_dir / "modmee_kits"; } }
namespace iu {
IuView g_v;
std::vector<fs::path> g_files;
double g_scan_at = -1e9;
""" + slow(part(importer, "std::filesystem::path g_drop;" if new else "std::filesystem::path drop_dir()", "// GUESS (12-11): a core change is on its way") +
           part(importer, "// One look at the folder (pages_beside" if new else "void scan()\n{", "// ---- the converter: a hidden process")) + r"""
}
void page() {
    IuView& s = iu::g_v;
    s.st = IU_FILES;
""" + slow(part(importer, "    if (!g_cfg.pages_beside)\n        iu::drop_dir();" if new else "    iu::drop_dir();", "    if (s.st == IU_BODY)")) + r"""
}
}
// ---- 8: FurrVI Studio's files (furrvi_files.hpp)
void launcher_page() { """ + ("furrvi_seen();" if new else "furrvi::files(g_dir);") + r""" }
bool launcher_there() { return """ + ("furrvi_seen().there" if new else "furrvi::files(g_dir).there") + r"""; }

// ---- the player's files
void put(const fs::path& p, const std::string& text = "x\n") {
    fs::create_directories(p.parent_path());
    std::ofstream(p, std::ios::binary) << text;
}
void look_of(uint32_t who, int n, const std::string& name) {
    char f[64];
    snprintf(f, sizeof f, "character_%08x_%d.txt", who, n);
    put(g_dir / "modmee_saved" / f, "# name " + name + "\nlook own_" + name + "\nc 1 2\n");
}
void outfit_file(int n) {
    char b[200];
    snprintf(b, sizeof b, "modmee outfit\nsex 1\nname Look %d\nwear 0 %x:00000000\n", n, 0x1a2b00 + n);
    put(g_dir / "modmee_saved" / olib::fileName(n), b);
}
struct Page { const char* what; std::function<void()> build; std::function<bool()> there; };
double most = 0, real = 0;
void build(const Page& p) {
    held = 0, questions = 0;
    v.rows.clear();
    const Spent t;
    p.build();
    real = t.ms();
    most = std::max(most, held * 1000 + real);
}
void step(double seconds) {
    g_now += seconds, now_ = g_now;
    std::this_thread::sleep_for(std::chrono::microseconds(60));
}
int bad = 0;
void check(bool ok, const std::string& what) { printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str()); fflush(stdout); bad += !ok; }
bool says(const char* s) { return std::any_of(v.rows.begin(), v.rows.end(), [&](auto& r) { return r.text.find(s) != std::string::npos; }); }
void settle() {  // no question on its way any more
    const double was = answer;
    answer = 0;
    for (int i = 0; i < 400 && (asking || i < 20); ++i) step(.01), std::this_thread::sleep_for(std::chrono::microseconds(200));
    answer = was;
}
""" + (r"""void under_way() {  // a look at the saved looks is on its way, and the clock stands still
    for (int i = 0; i < 3; ++i) step(2), saved::looks();
    for (int i = 0; i < 1000 && !asking; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(asking == 1);
}
""" if new else "") + r"""int main(int, char** argv) {
    const fs::path base = argv[1];
    g_dir = base / "game" / "plugins";
    documents = (base / "Documents").string();
    setenv("APPDATA", (base / "Roaming").c_str(), 1);
    for (int n : {1, 2, 7}) look_of(PERSCHAR_LUCIA, n, "Lucia" + std::to_string(n));
    look_of(PERSCHAR_JASON, 3, "Jason3");
    for (int n = 1; n <= 12; ++n) outfit_file(n);
    for (int i : {0, 2}) {
        const auto r = g_dir / "modmee_characters" / std::to_string(i);
        for (auto f : {"modmee_people.txt", "modmee.log", "pack/verified.txt"}) put(r / f);
        put(r / "custom.txt", "Somebody\n");
        put(g_dir / ("modmee_character_" + std::to_string(i) + ".asi"));
    }
    put(g_dir / "modmee_characters" / "selected.txt", "2 " + std::to_string(kit32[2]));
    put(g_dir / "modmee_materials.tsv", "0123456789abcdef0123456789abcdef\n808080\tTee\n");
    put(base / "Documents/Modmee/Characters/friend.txt", "# a friend's\n");
    put(base / "Documents/Modmee/Import/coat.glb", std::string(3000, 'x'));
    for (auto f : {"modmee_conv/.venv/Scripts/python.exe", "modmee_conv/app/conv.py", "modmee_kits/additem-hosts.txt", "modmee_conv/ready.txt"}) put(g_dir / f);
    put(base / "Roaming/com.furrvi.launcher/studio/looks/looks.txt");
    const std::vector<Page> pages = {
        {"saved looks", [] { saved::looks(); }, [] { return saved::g_cc_slots.size() == 3; }},
        {"saved characters for a person", [] { saved::people(); }, [] { return saved::g_pe_slots.size() == 16; }},
        {"saved outfits", [] { outfit::page(); }, [] { return outfit::g_su_outfits.size() == 12; }},
        {"imported characters", [] { character::page(); }, [] { return character::library[0].installed && character::library[2].name == "Somebody"; }},
        {"colours of an export", [] { colour::page(); }, [] { return colour::session.entries.size() == 1; }},
        {"shared characters", [] { shared::page(); }, [] { return shared::g_ix_cards.size() == 1; }},
        {"files to import", [] { import::page(); }, [] { return import::iu::g_files.size() == 1 && import::iu::g_v.conv_missing.empty(); }},
        {"FurrVI Studio", [] { launcher_page(); }, [] { return launcher_there(); }},
    };
    // A disk that needs 10 seconds for every question: a page opens, stays open for 30 minutes, a picture every second.
    answer = 10;
    double worst = 0;
    for (const auto& p : pages) {
        most = 0;
        int longs = 0, pictures = 0;
        bool there = false;
        while (pictures < 1800) {
            build(p), ++pictures;
            longs += held > 0;
            const bool now = p.there();
            if (now && !there) printf("      %s: the list is there after %d s\n", p.what, pictures - 1);
            there |= now;
            if (longs && pictures == 200) break;
            step(1);
        }
        char b[300];
        snprintf(b, sizeof b, "%s, every answer after 10 s: the longest picture holds the game %.1f ms, %d of %d pictures ask by themselves", p.what, most, longs, pictures);
        check(longs == 0, b);
        check(there, std::string(p.what) + ": the list comes");
        worst = std::max(worst, most);
        settle();
    }
    printf("LONGEST %.1f ms\n", worst);
""" + (r"""
    // What the page says until then, and what a picture really waits.
    answer = 0;
    settle();
    {
        // A disk that is awake: the list is there with the first picture, as before (4 ms at the most are waited for it).
        int first = 0, tries = 0;
        for (; tries < 5 && first < 8; ++tries) {
            first = 0;
            for (const auto& p : pages) {
                settle();
                saved::g_cc_slots_look = {}, saved::g_pe_slots_look = {}, outfit::g_su_outfits_look = {}, character::placesLook = {}, colour::filesLook = {},
                shared::g_ix_look = {}, import::iu::g_look = {};
                saved::g_cc_slots_at = saved::g_pe_slots_at = outfit::g_su_outfits_at = character::placesAt = colour::filesAt = shared::g_ix_cards_at = import::iu::g_scan_at = g_furrvi_at = -1e9;
                saved::g_cc_slots.clear(), saved::g_pe_slots.clear(), outfit::g_su_outfits.clear(), colour::session = {}, shared::g_ix_cards.clear(), import::iu::g_files.clear();
                build(p);
                first += p.there();
            }
        }
        char b[200];
        snprintf(b, sizeof b, "a disk that is awake: %d of 8 lists are there with the first picture (try %d)", first, tries);
        check(first == 8, b);
        double longest = 0;
        for (const auto& p : pages)
            for (int i = 0; i < 200; ++i) build(p), longest = std::max(longest, real), check(held == 0 || bad, std::string(p.what) + " asks by itself"), step(.1);
        printf("      a disk that is awake: the longest of 1600 pictures took %.2f ms\n", longest);
    }
    """.replace('check(held == 0 || bad, std::string(p.what) + " asks by itself"), ', 'assert(held == 0), ') + r"""
    {   // A disk that never answers: nothing waits for it, and it is not asked twice.
        settle();
        answer = 1e9;
        for (const auto& p : pages) {
            double longest = 0;
            g_now += 100, now_ = g_now;
            for (int i = 0; i < 120; ++i) build(p), assert(held == 0), longest = std::max(longest, real), g_now += 1;
            printf("      %s, no answer: the longest of 120 pictures took %.2f ms\n", p.what, longest);
        }
        for (int i = 0; i < 100 && asking < 8; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        check(asking == 8, "a disk that never answers has one question for each list, not one for every picture (" + std::to_string(asking) + ")");
        check(saved::g_cc_slots.size() == 3 && outfit::g_su_outfits.size() == 12, "the pages keep the lists they had");
        settle();
        answer = 0;
    }
    using saved::g_cc_slots;
    {   // The first look at a slow disk: the page says so, and no empty list is taken for the truth.
        g_cc_slots.clear();
        saved::g_cc_slots_look = {}, saved::g_cc_slots_at = -1e9;
        answer = 10;
        saved::looks();
        check(g_cc_slots.empty() && page_reading(saved::g_cc_slots_look, g_cc_who), "until the first answer the page knows that it is still reading");
        settle();
    }
    {   // A change of the mod's own while a look is on its way: the older answer never undoes it.
        answer = 0;
        for (int i = 0; i < 50 && g_cc_slots.size() != 3; ++i) step(1), saved::looks();
        assert(g_cc_slots.size() == 3);
        answer = 1;
        under_way();
        look_of(PERSCHAR_LUCIA, 9, "Lucia9");
        saved::cc_slots_scan();  // (as the mod does after a save)
        check(g_cc_slots.size() == 4, "a look just saved is in the list at once");
        bool lost = false;
        for (int i = 0; i < 100; ++i) step(.5), saved::looks(), lost |= g_cc_slots.size() != 4;
        check(!lost, "and an older answer does not take it out again");
        settle();
    }
    {   // Another character's list is never shown for this one's.
        answer = 1;
        under_way();
        g_cc_who = PERSCHAR_JASON;
        bool wrong = false;
        int came = 0;
        for (int i = 0; i < 300; ++i) {
            saved::looks();
            for (auto& s : g_cc_slots) wrong |= s.custom != "Jason3";
            came += !g_cc_slots.empty();
            step(.5);
        }
        check(!wrong && came, "after a change of character only that character's looks are shown");
        g_cc_who = PERSCHAR_LUCIA;
        settle();
    }
    {   // A folder that changes behind the mod's back.
        answer = 0;
        step(4), shared::page(), settle(), step(4), shared::page();
        put(fs::path(documents) / "Modmee/Characters/second.txt", "# another\n");
        for (int i = 0; i < 50 && shared::g_ix_cards.size() != 2; ++i) step(1), shared::page();
        check(shared::g_ix_cards.size() == 2, "a file put into the folder meanwhile appears");
    }
    {   // The last answer itself: an exception is no answer, no thread means that the caller reads by itself.
        modmee::LastAnswer<int> a;
        auto here = [](auto job) { job(); return true; };
        a.ask(1, here, []() -> int { throw 1; });
        check(!a.take(1) && a.reading(1) && !a.on_its_way(), "a look that failed is no answer, and it can be asked again");
        a.ask(1, here, [] { return 5; });
        const auto got = a.take(1);
        check(got && *got == 5 && !a.reading(1) && a.reading(2) && !a.take(1), "an answer comes once and belongs to whom it was asked about");
        a.ask(1, here, [] { return 6; });
        a.again();
        check(!a.take(1) && !a.reading(1), "an answer from before a change is dropped, the list stays known");
        check(!a.ask(1, [](auto) { return false; }, [] { return 7; }) && !a.on_its_way(), "without a thread nothing is on its way");
    }
    // pages_beside = 0: the game reads the files itself, as in 0.42.4.
    settle();
    g_cfg.pages_beside = false;
    answer = 10;
    int old = 0;
    for (const auto& p : pages) {
        bool asked = false;
        for (int i = 0; i < 8; ++i) step(1), build(p), asked |= held > 0;
        if (std::string(p.what) == "FurrVI Studio") asked = true;  // (its five seconds are real ones)
        old += asked;
    }
    check(old == 8, "pages_beside=0: the game's own thread reads them again");
""" if new else "") + r"""
    over = true;
    fflush(stdout);
    _Exit(bad ? 1 : 0);
}
"""
with TemporaryDirectory() as d:
    d = Path(d)
    (d / "slow_outfitlib.h").write_text(slow(store))
    (d / "slow_furrvi_files.hpp").write_text(slow(launcher))
    if new:
        (d / "slow_pages_beside.inc").write_text(slow(read("pages_beside.inc")))
    (d / "main.cpp").write_text(code)
    exe = d / "test"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread",
                    "-Wno-format-security", "-I", str(d), "-I", str(src), "-I", str(Path(__file__).resolve().parent), str(d / "main.cpp"), "-o", str(exe)], check=True)
    r = subprocess.run([str(exe), str(d / "files")], env={"PATH": "/usr/bin:/bin", "ASAN_OPTIONS": "detect_leaks=0"}, timeout=110)
    if r.returncode:
        raise SystemExit("a page of F5 holds the game while it reads files")

# The other lists on those pages, by their text: nothing asks a folder in a picture of the page any more.
if not new:
    raise SystemExit("0.42.4: the pages read their files on the game's own thread")
sharing, wear, studio, body = map(read, ("sharing.inc", "wear_ui.inc", "furrvi_studio.inc", "ui1.inc"))
assert "page_look(seen,about(),scanned,5," in sharing and "scan()" not in fn(sharing, "void rows(CcView& v)"), "shared people"
assert "page_look(look, 0, at, 1.0, core_swap_pending_now" in importer
assert "furrvi::files(" not in wear + outfits and studio.count("furrvi::files(") == 1, "only the Refresh of the FurrVI page reads at once"
assert "cc_slots_page();" in body and "pe_slots_page();" in body and "Reading your saved looks..." in body
assert "Reading the folder..." in read("import_ui_rows.h") and "Reading your imported characters..." in imported
print("Page lists beside the game verified")
