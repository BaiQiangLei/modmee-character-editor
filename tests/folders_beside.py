"""Import a garment file: no question about a folder, a file or a drive is asked on the game's own thread.

On 23 December one click on that row held the game for 8.3 seconds (0.42.4): the click asked Windows for the player's
folders and for every drive and read the Downloads folder, one after the other, on the game's thread. The production page
(gs_ui.hpp) and the game's own list of places (garment_studio.inc) run here on a file layer that answers every question
about the player's folders after 10 seconds, and never for one drive and one folder. Counted: how long a press and a tick
hold the game. Seconds are the test's own clock, moved by its ticks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess

import _in_time

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
ui, inc, plugin = ((src / n).read_text() for n in ("garment_studio/gs_ui.hpp", "garment_studio.inc", "plugin.cpp"))
new = "virtual bool ask(" in ui
first = '    // The places of "Import a garment file" (gs_places.hpp)' if new else "    std::vector<std::pair<std::string, std::filesystem::path>> places_;"
places = inc[inc.index(first):inc.index("    bool beside(std::function<void()> work) override")]
own = inc[inc.index("struct OwnTime {"):inc.index("double g_tick_most")] if "struct OwnTime {" in inc else ""
code = r"""
#include "garment_studio/gs_util.hpp"
#include <cassert>
#include <cstdarg>
#include <mutex>
#include <thread>
#include "spent.h"
#undef NDEBUG
// ---- the file layer
std::thread::id script = std::this_thread::get_id();
std::string base;
std::atomic<double> now_{1000};   // the test's clock, seconds
std::atomic<bool> the_end{false};    // the test ends: everything answers
std::atomic<int> dead_calls{0};
double held = 0;                  // seconds the game's thread waited for an answer
std::mutex delays_mx;
std::map<std::string, double> delays;
constexpr double NEVER = 1e9;
void touch(const std::string& what, bool entry = false) {  // entry: what a list knows of one of its entries
    double wait = 0;
    {
        std::lock_guard lk(delays_mx);
        const auto it = delays.find(what);
        if (it != delays.end()) wait = it->second;
    }
    if (!wait || (entry && wait == NEVER)) return;
    if (std::this_thread::get_id() == script) { held += wait; return; }
    if (wait == NEVER) ++dead_calls;
    const double until = now_ + wait;
    while (now_ < until && !the_end) std::this_thread::sleep_for(std::chrono::microseconds(100));
    if (what == "E:\\") std::this_thread::sleep_for(std::chrono::milliseconds(300));  // (the log line measures real time)
}
namespace std::slowfs {
using namespace std::filesystem;
inline path real(const path& p) {
    const std::string s = p.string();
    if (s.size() < 3 || s[1] != ':') return p;
    std::string rest = s.substr(3);
    std::replace(rest.begin(), rest.end(), '\\', '/');
    return path(base) / (std::string("drive_") + s[0]) / rest;
}
inline void look(const path& p) { touch(p.string()); }
inline bool is_directory(const path& p, error_code& ec) { look(p); return filesystem::is_directory(real(p), ec); }
inline bool is_regular_file(const path& p, error_code& ec) { look(p); return filesystem::is_regular_file(real(p), ec); }
inline file_status symlink_status(const path& p, error_code& ec) { touch(p.string(), true); return filesystem::symlink_status(real(p), ec); }
struct directory_iterator : filesystem::directory_iterator {
    directory_iterator() = default;
    directory_iterator(const path& p, error_code& ec) : filesystem::directory_iterator((look(p), real(p)), ec) {}
    directory_iterator(const path& p, directory_options o, error_code& ec) : filesystem::directory_iterator((look(p), real(p)), o, ec) {}
};
}
namespace mgs::slow { namespace fs = std::slowfs; }
""" + r"""
// ---- the production page on it
#include "slow_ui.hpp"
#include "core/file_lane.hpp"
""" + ('#include "core/asker.hpp"\n' if new else "") + r"""
using namespace mgs;
// ---- Windows, as far as the list of places asks it
using DWORD = uint32_t; using UINT = unsigned; using ULONGLONG = unsigned long long; using PWSTR = wchar_t*; using HRESULT = int;
struct KNOWNFOLDERID { const char* name; };
constexpr KNOWNFOLDERID FOLDERID_Downloads{"Downloads"}, FOLDERID_Documents{"Documents"}, FOLDERID_Desktop{"Desktop"};
constexpr UINT DRIVE_REMOVABLE = 2, DRIVE_FIXED = 3, DRIVE_REMOTE = 4;
#define SUCCEEDED(x) ((x) >= 0)
HRESULT known_folder(const KNOWNFOLDERID& id, PWSTR* p) {
    touch("windows");
    const std::wstring w = (std::filesystem::path(base) / id.name).wstring();
    *p = static_cast<PWSTR>(malloc((w.size() + 1) * sizeof(wchar_t)));
    std::copy(w.c_str(), w.c_str() + w.size() + 1, *p);
    return 0;
}
void CoTaskMemFree(void* p) { free(p); }
ULONGLONG GetTickCount64() { return ULONGLONG(now_ * 1000); }
std::atomic<uint32_t> letters{0b111100};  // C D E F
DWORD GetLogicalDrives() { return letters; }
UINT GetDriveTypeW(const wchar_t* r) {
    const char l = char(r[0]);
    touch(std::string("type ") + l);
    return l == 'E' ? DRIVE_REMOVABLE : l == 'F' ? DRIVE_REMOTE : DRIVE_FIXED;
}
std::mutex log_mx;
std::vector<std::string> log_;
void logf(const char* f, ...) {
    char b[1000];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    std::lock_guard lk(log_mx);
    log_.push_back(b);
}
bool logged(const std::string& what) {
    std::lock_guard lk(log_mx);
    return std::any_of(log_.begin(), log_.end(), [&](auto& l) { return l.find(what) != std::string::npos; });
}
size_t lines(const std::string& what) {
    std::lock_guard lk(log_mx);
    return size_t(std::count_if(log_.begin(), log_.end(), [&](auto& l) { return l.find(what) != std::string::npos; }));
}
int64_t tk_qpc() { return int64_t(now_ * 1e6); }
double tk_ms(int64_t d) { return double(d) / 1000; }
""" + own + r"""
struct { bool studio_worker = true, folders_beside = true; } g_cfg;
""" + ("modmee::Asker g_folders;\n" if new else "") + r"""
struct Host : ui::Host {
    fs::path plugins_, game_, hint;
    int lead_ = 2;
    std::vector<std::string> started;
    std::vector<fs::path> saved_game;
    double now() override { return now_; }
    int lead() override { return lead_; }
    uint64_t identity() override { return 1; }
    bool free_to_wear(std::string&) override { return true; }
    fs::path plugins() override { return plugins_; }
    fs::path game() override { touch("game"); return game_; }
    std::vector<fs::path> reference_hints() override { return hint.empty() ? std::vector<fs::path>{} : std::vector<fs::path>{hint}; }
    bool set_game_dir(const fs::path& d, std::string&) override { """ + ("" if new else "gamefiles::is_game_dir(d); ") + r"""saved_game.push_back(d); return true; }
""" + (r"""    std::atomic<int> checked{0};
    bool check_game_dir(const fs::path& d, std::string&) override { ++checked; return gamefiles::is_game_dir(d); }
""" if new else "") + r"""
    bool start(const std::vector<std::string>& a, std::string&) override { started = a; return true; }
    void cancel() override {}
    int poll(int&, std::string&, std::string&) override { return 0; }
    bool worn(const lib::Entry&) override { return false; }
    bool equip(const lib::Entry&, std::string&) override { return true; }
    bool take_off(const lib::Entry&, std::string&) override { return true; }
    void changed() override {}
    modmee::FileLane lane;
    bool beside(std::function<void()> work) override { return lane.give(std::move(work)); }
    ~Host() { the_end = true; lane.stop(); }
""" + places + r"""
};
int failed = 0;
void check(bool ok, const char* what) { printf("  %s: %s\n", ok ? "ok" : "FAILED", what); fflush(stdout); failed += !ok; }
struct F5 {
    Host& h;
    ui::Studio s;
    double worst = 0;  // ms, of a press or a tick with its rows
    double waited = 0; // seconds of it spent on an answer, by the clock of the test: exact on every computer
    std::vector<ui::Row> rows;
    explicit F5(Host& host) : h(host), s(host) {}
    template <class F> void timed(F f) {
        held = 0;
        const Spent t;
        f();
        rows.clear();
        s.rows([&](const ui::Row& r) { rows.push_back(r); });
        waited = std::max(waited, held);
        worst = std::max(worst, held * 1000 + t.ms());
    }
    void tick(double dt = .5) {
        now_ = now_ + dt;
        std::this_thread::sleep_for(std::chrono::microseconds(500));
        timed([&] { s.tick(); });
    }
    void run(double seconds) { for (double t = 0; t < seconds; t += .5) tick(); }
    // real time as well: on a busy machine the threads get to their answers later than the clock of the test says
    template <class F> void till(F done) { for (int i = 0; i < 4000 && !done(); ++i) tick(.02); }
    void until(const std::string& what) { till([&] { return says(what); }); }
    void press(int act, int arg = 0) { timed([&] { s.press(act, arg); }); }
    // Two questions. An answer takes 10 s here, so a wait for one is wrong in the first run already. What else holds the
    // game is real time, and there a small server with other work was late by 43 ms by itself.
    void never_waits(const char* what) {
        check(waited == 0, what);
        Spent::limit(worst < 100, "and nothing else holds the game");
    }
    bool click(const std::string& text) {  // on the row, as the player sees it
        for (const auto& r : rows)
            if (r.act && r.text.find(text) != std::string::npos) { press(r.act, r.arg); return true; }
        printf("  no row %s\n", text.c_str());
        ++failed;
        return false;
    }
    bool says(const std::string& what) const {
        return std::any_of(rows.begin(), rows.end(), [&](auto& r) { return r.text.find(what) != std::string::npos || r.value.find(what) != std::string::npos; });
    }
    std::string text() const { std::string o; for (auto& r : rows) o += std::to_string(r.act) + "|" + r.text + "|" + r.value + "\n"; return o; }
};
void file(const fs::path& p) { std::filesystem::create_directories(p.parent_path()); std::ofstream(p) << "x"; }
int main(int, char** v) {
    base = v[1];
    const fs::path b = base, downloads = b / "Downloads", import = b / "Documents" / "Modmee" / "Import";
    for (const auto& p : {downloads / "shirt.glb", downloads / "Hat.obj", downloads / "notes.txt", downloads / "person.character", downloads / "sub" / "coat.fbx",
                          downloads / "gone" / "never.glb", import / "cap.glb", b / "Desktop" / "x", b / "drive_E" / "boots.glb", b / "drive_D" / "d.glb",
                          b / "GTA" / "packs.rpf", b / "GTA" / "mods" / "m.txt", b / "tools" / "vicerpf.exe"}) file(p);
    std::string plain;
    {   // the page as 0.42.4 shows it, on drives that answer at once
        g_cfg.folders_beside = false;
        Host h;
        h.plugins_ = b / "plugins";
        F5 f(h);
        f.tick(), f.press(ui::Browse), f.tick(), f.tick();
        plain = f.text();
        check(f.says("shirt.glb") && f.says("Drive D:") && f.says("Drive E:") && !f.says("Drive F:") && f.says("Modmee Import folder"), "the page with drives that answer at once");
        g_cfg.folders_beside = true;
    }
    the_end = false;
    const auto slow = [&](double seconds) {
        std::lock_guard lk(delays_mx);
        delays.clear();
        for (const auto& p : {downloads, import, downloads / "sub", b / "GTA", b / "GTA" / "packs.rpf", b / "tools", b / "hint" / (std::string(ref::CARRIER) + ref::LODS[0] + ".zdd")})
            delays[p.string()] = seconds;
        for (const char* n : {"windows", "type C", "type D", "type E", "type F", "E:\\", "game"}) delays[n] = seconds;
        delays[(downloads / "gone").string()] = NEVER;
    };
    Host h;
    h.plugins_ = b / "plugins", h.game_ = b / "GTA", h.hint = b / "hint";
    slow(10);
    F5 f(h);
    f.run(3);
    f.worst = 0;
    f.press(ui::Browse);
    const double click = f.worst;
    f.run(120);
    printf("  every answer after 10 seconds. The click on Import a garment file: %.1f ms of the game's thread, the longest tick after it %.1f ms\n", click, f.worst);
    f.never_waits("neither the click nor a tick waits for a folder or a drive");
    check(f.text() == plain, "and the page is the one 0.42.4 shows");
""" + (r"""
    // the log names every step that kept the page waiting, while it waits and when its answer is there
    const auto named = [&](const std::string& step) { return lines(step + " has not answered for 3 seconds") == 1; };
    check(named("Windows' answer for Downloads, Documents and Desktop") && named("drive C:") && named("drive D:") && named("drive E:") && named("drive F:") &&
              named("a folder") && lines("the check of the game files has not answered for 3 seconds") >= 1,
          "a question without an answer is named in the log after three seconds, once each time it is asked");
    check(logged("asking for drive E: took 10000 ms") && logged("a folder with ") && logged("the check of the game files took "), "and with its time when the answer is there");
    // what the page says meanwhile, and that it can be left
    f.press(ui::Back), f.run(1), f.press(ui::Browse);
    check(f.says("Reading the folder...") && !f.says("No folders or model files here") && !f.says("shirt.glb"), "while the folder is read the page says so");
    f.run(7);
    check(f.says("takes its time"), "and after 5 seconds that the drive takes its time");
    f.press(ui::Back);
    check(f.s.page == ui::Page::Home, "Back leaves the page at once");
    f.run(60);
    check(f.s.page == ui::Page::Home && !f.s.looking() && f.s.note.empty(), "and the late answer changes nothing");

    // a folder that never answers
    f.press(ui::Browse), f.run(60);
    f.worst = 0;
    f.click("[ ] gone");
    f.run(20);
    for (int i = 0; i < 40; ++i) f.press(ui::Back), f.tick(), f.press(ui::Browse), f.tick();  // tried again and again
    check(dead_calls == 1 && f.says("takes its time"), "a folder that never answers is asked once, however often it is opened");
    check(lines("a folder has not answered for 3 seconds") >= 2, "and named in the log, which had no line for it until 0.42.6");
    f.click("Drive E:");
    f.run(40), f.until("boots.glb");
    check(f.says("boots.glb") && !f.says("Reading the folder"), "a drive that answers is listed meanwhile");
    f.click("Downloads");
    f.run(60), f.until("[ ] sub");
    f.click("[ ] sub"), f.run(60), f.until("coat.fbx");
    check(f.says("coat.fbx"), "so is a folder below the player's own");
    f.click("Up one folder"), f.run(60), f.until("shirt.glb");
    check(f.says("shirt.glb"), "and the way back up");
    printf("  the longest of them: %.1f ms\n", f.worst);
    f.never_waits("none of it waits for an answer");

    // a drive whose kind is never told: not shown, asked once, the others are there
    f.press(ui::Back);
    { std::lock_guard lk(delays_mx); delays["type D"] = NEVER; }
    dead_calls = 0;
    f.press(ui::Browse), f.run(60), f.until("Drive E:"), f.until("Drive C:");
    check(dead_calls == 1 && f.says("Drive E:") && f.says("Drive C:"), "a drive that never answers is asked once and holds up no other");
    check(logged("entries took"), "a folder that took long is in the log with its time");
    for (const auto& l : log_) if (l.find(base) != std::string::npos) check(false, "no name of a folder of the player's in the log");

    // the other rows of the page
    f.press(ui::Back);
    f.press(ui::Browse, 3), f.run(60), f.until("It holds packs.rpf");
    check(f.says("[ ] mods") && f.says("It holds packs.rpf"), "the game folder's page knows packs.rpf");
    f.worst = 0;
    f.click("Use this folder");
    check(h.saved_game.empty() && f.says("Looking at that folder..."), "Use this folder: the check runs beside the game");
    f.run(60), f.until("Game folder saved");
    check(h.saved_game == std::vector<fs::path>{b / "GTA"} && f.s.page == ui::Page::Reference && f.says("Game folder saved"), "then it is saved");
    f.press(ui::Browse, 3), f.run(60), f.until("Use this folder");
    f.click("Use this folder"), f.tick(), f.press(ui::Back), f.run(60);
    check(h.saved_game.size() == 1, "left before the answer: nothing is saved");
    f.press(ui::Browse, 2), f.s.folder = b / "tools", f.press(ui::Browse, 2), f.run(60), f.until("vicerpf.exe");
    f.click("vicerpf.exe");
    check(h.started.empty(), "vicerpf.exe: the game folder is looked for beside the game");
    f.run(30), f.till([&] { return !h.started.empty(); });
    check(f.s.run == ui::Run::Reference && !h.started.empty() && h.started.back() == (b / "GTA").string(), "then vicerpf starts with it");
    f.s.run = ui::Run::None, f.s.page = ui::Page::Reference, h.started.clear();
    for (const char* lod : ref::LODS) file(b / "hint" / (std::string(ref::CARRIER) + lod + ".zdd"));
    f.press(ui::ReferenceAuto), f.run(40), f.till([&] { return !h.started.empty(); });
    check(h.started.size() == 5 && h.started.back() == (b / "hint").string(), "Look again finds the converter's folder, late");
    printf("  the longest of them: %.1f ms\n", f.worst);
    f.never_waits("none of it waits for an answer");
    f.s.run = ui::Run::None, f.s.page = ui::Page::Home;

    // .character files are in the first list of a page opened for a character (up to 0.42.4 only in the second)
    f.s.folder = downloads;
    f.s.from_local("Somebody", true), f.run(60), f.until("person.character");
    check(f.says("person.character"), "a .character file is in the first list");

    // opened before the player's folders are known
    {
        Host h2;
        h2.plugins_ = b / "plugins";
        F5 g(h2);
        g.tick(), g.press(ui::Browse);
        check(g.says("Looking for your folders and drives"), "before any place is known the page says what it waits for");
        g.press(ui::Back), g.run(5);
        check(g.s.page == ui::Page::Home && g.s.folder.empty() && !g.s.looking(), "and can be left");
        g.press(ui::Browse), g.run(80), g.until("shirt.glb");
        check(g.says("shirt.glb"), "opened again, it goes to Downloads as soon as that is known");
    }

""" + (r"""    // a step on the game's own thread that takes long has its name in the log as well
    {
        const size_t before = lines("of the game's own time");
        double most = 0;
        const auto step = [&](const OwnTime&, double ms) { now_ = now_ + ms / 1000; };
        step(OwnTime{"the press on ", nullptr, ui::press_words(ui::Browse)}, 20);
        check(lines("of the game's own time") == before, "a press of 20 ms is no line");
        step(OwnTime{"the press on ", nullptr, ui::press_words(ui::Browse)}, 8300);
        check(lines("the press on Import a garment file took 8300 ms of the game's own time") == 1, "a press that holds the game is named with its time");
        for (const double ms : {60., 60., 55., 90., 90.}) step(OwnTime{"a tick", &most}, ms);
        check(lines("a tick took 60 ms") == 1 && lines("a tick took 55 ms") == 0 && lines("a tick took 90 ms") == 1, "a tick only when it is longer than ever before");
    }
""" if own else r"""    check(false, "a step on the game's own thread that takes long has its name in the log");
""") + r"""
    {   // nothing of the player's own names is in the log
        std::lock_guard lk(log_mx);
        int told = 0;
        for (const auto& l : log_)
            for (const std::string& name : {base, std::string("shirt"), std::string("gone"), std::string("coat"), std::string("sub"), std::string("GTA")})
                if (l.find(name) != std::string::npos) printf("  in the log: %s\n", l.c_str()), ++told;
        check(!told, "no name of a folder or a file of the player's is in the log");
    }

    // the end: a thread that hangs in a dead drive does not hold the end up, and keeps the code it comes back to
    the_end = false;
    int stayed = 0, given_up = 0;
    { std::lock_guard lk(delays_mx); delays["stuck"] = NEVER; }
    std::atomic<bool> taken{false}, back{false};  // (dead_calls would count a late question of a part before this one as well)
    modmee::Asker a;
    check(a.give([&] { taken = true; touch("stuck"); back = true; }) && a.give([] {}), "two questions, one of them without an answer");
    for (int i = 0; i < 5000 && !taken; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    const auto t = std::chrono::steady_clock::now();
    const size_t left = a.stop(std::chrono::milliseconds(200), [&](auto) { ++given_up; }, [&] { ++stayed; });
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count();
    check(left == 1 && stayed == 1 && given_up > 1 && ms < 2000, "the end waits at most its time, asks Windows to end the call and keeps the code");
    check(!a.give([] {}), "after the end nothing is taken any more");
    the_end = true;
    for (int i = 0; i < 2000 && !back; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    check(back, "the late answer finds everything it needs");
    modmee::Asker quick;
    std::atomic<int> done{0};
    for (int i = 0; i < 200; ++i) quick.give([&] { ++done; });
    for (int i = 0; i < 2000 && done < 200; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    check(done == 200 && quick.stop(std::chrono::milliseconds(2000), [](auto) {}, [&] { ++stayed; }) == 0 && stayed == 1, "threads that are done are joined");
    g_folders.stop(std::chrono::milliseconds(2000), [](auto) {}, [] {});
""" if new else "") + r"""
    printf("%d failed\n", failed);
    fflush(stdout);
    return Spent::end(failed);
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    # the page's own headers, with the slow file layer in place of the disk
    for name in ("gs_ui", "gs_places"):
        text = src / "garment_studio" / f"{name}.hpp"
        if text.exists():
            (t / f"slow_{name[3:]}.hpp").write_text(text.read_text())
    page = (t / "slow_ui.hpp").read_text().replace('#include "gs_', '#include "garment_studio/gs_')
    includes = page[:page.index("namespace mgs::ui {")]
    page = includes + "namespace mgs::ui {\nnamespace fs = mgs::slow::fs;\n" + page[page.index("namespace mgs::ui {") + len("namespace mgs::ui {"):]
    # the checks of a game folder and of the reference files ask the disk as well
    helpers = ""
    for header, start, end in (("gs_util.hpp", "inline bool is_link(", "\n}\n"), ("gs_gamefiles.hpp", "inline bool is_game_dir(", "\n}\n"), ("gs_reference.hpp", "inline bool has_carrier_files(", "\n}\n")):
        whole = (src / "garment_studio" / header).read_text()
        part = whole[whole.index(start):]
        helpers += part[:part.index(end) + len(end)]
    helpers = "namespace mgs::ui {\nnamespace fs = mgs::slow::fs;\nusing mgs::ref::CARRIER;\nusing mgs::ref::LODS;\n" + helpers + r"""
namespace slow_gamefiles {
using namespace mgs::gamefiles;
inline bool is_game_dir(const fs::path& d) { return ui::is_game_dir(d); }
inline fs::path chosen_game_dir(const fs::path& d) { return mgs::gamefiles::chosen_game_dir(d, [](const fs::path& x) { return ui::is_game_dir(x); }); }
}
namespace slow_ref {
using namespace mgs::ref;
inline bool has_carrier_files(const fs::path& d) { return ui::has_carrier_files(d); }
}
}
"""
    page = page[:len(includes)] + helpers + page[len(includes):].replace("gamefiles::", "slow_gamefiles::").replace("ref::", "slow_ref::")
    (t / "slow_ui.hpp").write_text(page)
    main = code.replace("gamefiles::is_game_dir(d)", "ui::is_game_dir(d)")
    (t / "folders.cpp").write_text(main)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-DMGS_TEST_PINS", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread", "-I", str(src), "-I", str(t), "-I", str(Path(__file__).resolve().parent),
                    str(t / "folders.cpp"), "-o", str(t / "folders")], check=True)
    _in_time.run(t / "folders", t, limit=60)
if new:
    assert "return g_cfg.folders_beside && g_folders.give(std::move(work));" in inc, "the game's host does not use its threads"
    end = plugin[plugin.index("void core_shutdown()"):]
    assert end.index("g_folders.stop(") < end.index('logf("core unloaded");') and "GET_MODULE_HANDLE_EX_FLAG_PIN" in end[end.index("g_folders.stop("):end.index("g_prep.stop();")], "a thread that hangs would come back to code that is gone"
    assert "SetThreadErrorMode(SEM_FAILCRITICALERRORS" in plugin, "a drive without a disk in it could show a message box of Windows"
print("PASS the player's folders and drives are asked for beside the game")
