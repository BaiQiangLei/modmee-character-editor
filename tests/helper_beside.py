"""The converter behind Custom clothing is started, given its files and stopped beside the game.

Until 0.42.4 a press such as Item, Fit it, Save or Edit the fit wrote the job's files, started modmee_garment.exe and read
what came out of it on the game's own thread: as long as Windows (or a virus scanner that wants to see the program first)
took for that, the game stood still. The production page (gs_ui.hpp) and the production runner (garment_studio.inc) run
here on a stand-in for Windows: every one of Modmee's own files answers after 10 seconds, the program starts after 8, and
the drive of one original file never answers. Counted: how long a press and a tick hold the game. Seconds are the test's
own clock, moved by its ticks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import _in_time

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
ui, inc, plugin, workshop, files, projects = ((src / n).read_text() for n in (
    "garment_studio/gs_ui.hpp", "garment_studio.inc", "plugin.cpp", "furrvi_workshop.inc", "furrvi_files.hpp", "garment_studio/gs_furrvi.hpp"))
new = "virtual bool start_with(" in ui
looks = "furrvi_beside(" in workshop  # what the picked file belongs to (FurrVI Studio's projects) is asked beside the game too
runner = inc[inc.index("// ---------------------------------------------------------------- the hidden converter"):
             inc.index("// ---------------------------------------------------------------- wearing, once F5 is closed")]
code = r"""
#include "garment_studio/gs_util.hpp"
#include "garment_studio/gs_fitfile.hpp"
#include "garment_studio/gs_plan.hpp"
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <cstdarg>
#include <map>
#include <mutex>
#include <thread>
#include "spent.h"
#undef NDEBUG
// ---- the clock and the disk
const std::thread::id script = std::this_thread::get_id();
std::atomic<double> now_{1000};      // the test's clock, seconds
std::atomic<double> file_takes{0}, start_takes{0};
std::atomic<bool> over{false};       // the test ends: everything answers
double held = 0;                     // seconds the game's thread waited for an answer
std::string gone_drive = "/dead/";   // whatever lies there never answers
void wait_for(double seconds) {
    if (seconds <= 0) return;
    if (std::this_thread::get_id() == script) { held += seconds; return; }
    const double until = now_ + seconds;
    while (now_ < until && !over) std::this_thread::sleep_for(std::chrono::microseconds(100));
}
void touch(const std::filesystem::path& p) { wait_for(p.string().starts_with(gone_drive) ? 1e9 : file_takes.load()); }
namespace std::slowfs {
using namespace std::filesystem;
inline bool is_directory(const path& p, error_code& ec) { touch(p); return filesystem::is_directory(p, ec); }
inline bool is_regular_file(const path& p, error_code& ec) { touch(p); return filesystem::is_regular_file(p, ec); }
inline bool create_directories(const path& p, error_code& ec) { touch(p); return filesystem::create_directories(p, ec); }
inline uintmax_t remove_all(const path& p, error_code& ec) { touch(p); return filesystem::remove_all(p, ec); }
inline file_time_type last_write_time(const path& p, error_code& ec) { touch(p); return filesystem::last_write_time(p, ec); }
inline uintmax_t file_size(const path& p, error_code& ec) { touch(p); return filesystem::file_size(p, ec); }
struct directory_iterator : filesystem::directory_iterator {
    directory_iterator() = default;
    template <class... A> directory_iterator(const path& p, A&&... a) : filesystem::directory_iterator((touch(p), p), a...) {}
};
struct ifstream : std::ifstream {
    template <class... A> ifstream(const path& p, A&&... a) : std::ifstream((touch(p), p), a...) {}
};
}
namespace mgs::slow {
template <class... A> std::string read_text(const std::filesystem::path& p, A&&... a) { touch(p); return mgs::read_text(p, a...); }
template <class... A> std::vector<uint8_t> read_file(const std::filesystem::path& p, A&&... a) { touch(p); return mgs::read_file(p, a...); }
template <class... A> void write_text_atomic(const std::filesystem::path& p, A&&... a) { touch(p); mgs::write_text_atomic(p, a...); }
template <class... A> void write_file_atomic(const std::filesystem::path& p, A&&... a) { touch(p); mgs::write_file_atomic(p, a...); }
inline bool is_link(const std::filesystem::path& p) { touch(p); return mgs::is_link(p); }
}
struct TestClock {  // (furrvi_files.hpp asks again after five seconds)
    using rep = int64_t; using period = std::nano; using duration = std::chrono::nanoseconds; using time_point = std::chrono::time_point<TestClock>;
    static constexpr bool is_steady = true;
    static time_point now() { return time_point(duration(int64_t(now_ * 1e9))); }
};
#include "slow_ui.hpp"
#include "slow_projects.hpp"
#include "slow_files.hpp"
#include "models/wire.hpp"
#include "core/file_lane.hpp"
""" + ('#include "core/asker.hpp"\n#include "core/last_answer.hpp"\n' if new else "") + r"""
using namespace mgs;
// ---- Windows, as far as the runner asks it
using HANDLE = struct Thing*; using DWORD = uint32_t; using BOOL = int; using SIZE_T = size_t; using ULONGLONG = unsigned long long;
constexpr DWORD STILL_ACTIVE = 259;
struct Pipe { std::mutex mx; std::condition_variable cv; std::string data; bool over = false; };
struct Program {
    std::mutex mx;
    std::condition_variable cv;
    DWORD code = STILL_ACTIVE;
    std::wstring line;
    std::shared_ptr<Pipe> out;
    std::thread thread;
    void end(DWORD c) {
        { std::lock_guard lk(mx); if (code == STILL_ACTIVE) code = c; }
        cv.notify_all();
        { std::lock_guard lk(out->mx); out->over = true; }
        out->cv.notify_all();
    }
    bool wait(double seconds) {  // false: it was ended
        std::unique_lock lk(mx);
        const double until = now_ + seconds;
        while (now_ < until && !over && code == STILL_ACTIVE) cv.wait_for(lk, std::chrono::microseconds(200));
        return code == STILL_ACTIVE;
    }
    ~Program() { if (thread.joinable()) thread.join(); }
};
struct Thing { std::shared_ptr<Pipe> pipe; std::shared_ptr<Program> program, inside; };
std::atomic<int> things{0};
HANDLE thing(Thing t) { ++things; return new Thing(std::move(t)); }
BOOL CloseHandle(HANDLE h) {
    assert(h);
    if (h->inside) h->inside->end(2);  // (a job object ends with its last handle)
    --things;
    delete h;
    return 1;
}
struct SECURITY_ATTRIBUTES { DWORD size; void* d; BOOL inherit; };
constexpr BOOL TRUE = 1;
constexpr DWORD HANDLE_FLAG_INHERIT = 1, GENERIC_READ = 1, FILE_SHARE_READ = 1, FILE_SHARE_WRITE = 2, OPEN_EXISTING = 3, STARTF_USESTDHANDLES = 1, STARTF_USESHOWWINDOW = 2, SW_HIDE = 0;
constexpr DWORD CREATE_NO_WINDOW = 1, CREATE_SUSPENDED = 2, BELOW_NORMAL_PRIORITY_CLASS = 4, EXTENDED_STARTUPINFO_PRESENT = 8;
constexpr DWORD JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 1, JOB_OBJECT_LIMIT_JOB_MEMORY = 2, JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 4, JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 8;
constexpr int PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 1, JobObjectExtendedLimitInformation = 9;
const HANDLE INVALID_HANDLE_VALUE = reinterpret_cast<HANDLE>(-1);
using LPPROC_THREAD_ATTRIBUTE_LIST = unsigned char*;
struct STARTUPINFOW { DWORD cb, dwFlags, wShowWindow; HANDLE hStdInput, hStdOutput, hStdError; };
struct STARTUPINFOEXW { STARTUPINFOW StartupInfo; unsigned char* lpAttributeList; };
struct PROCESS_INFORMATION { HANDLE hProcess, hThread; DWORD dwProcessId; };
struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION { struct { DWORD LimitFlags; } BasicLimitInformation; SIZE_T JobMemoryLimit; };
DWORD last_error = 0;
DWORD GetLastError() { return last_error; }
BOOL CreatePipe(HANDLE* r, HANDLE* w, SECURITY_ATTRIBUTES*, DWORD) { const auto p = std::make_shared<Pipe>(); *r = thing({p, {}, {}}), *w = thing({p, {}, {}}); return 1; }
BOOL SetHandleInformation(HANDLE, DWORD, DWORD) { return 1; }
HANDLE CreateFileW(const wchar_t*, DWORD, DWORD, SECURITY_ATTRIBUTES*, DWORD, DWORD, void*) { return thing({}); }
BOOL InitializeProcThreadAttributeList(unsigned char* l, int, int, SIZE_T* n) { *n = 8; return l != nullptr; }
BOOL UpdateProcThreadAttribute(unsigned char*, int, int, void*, SIZE_T, void*, void*) { return 1; }
void DeleteProcThreadAttributeList(unsigned char*) {}
std::atomic<int> starting{0}, started{0};
std::atomic<bool> refuse{false};
void converter(Program& p);
BOOL CreateProcessW(const char*, wchar_t* line, void*, void*, BOOL, DWORD flags, void*, const wchar_t*, STARTUPINFOW* si, PROCESS_INFORMATION* pi) {
    assert(flags & CREATE_SUSPENDED);
    ++starting;
    wait_for(start_takes);
    --starting;
    if (refuse) { last_error = 225; return 0; }  // (what Windows says when a scanner refuses the program)
    ++started;
    auto p = std::make_shared<Program>();
    p->line = line, p->out = si->hStdOutput->pipe;
    pi->hProcess = thing({{}, p, {}}), pi->hThread = thing({{}, p, {}}), pi->dwProcessId = 77;
    return 1;
}
void ResumeThread(HANDLE t) { const auto p = t->program; p->thread = std::thread([q = p.get()] { converter(*q); }); }
HANDLE CreateJobObjectW(void*, void*) { return thing({}); }
BOOL SetInformationJobObject(HANDLE, int, void*, size_t) { return 1; }
BOOL AssignProcessToJobObject(HANDLE j, HANDLE p) { j->inside = p->program; return 1; }
BOOL TerminateProcess(HANDLE p, DWORD c) { p->program->end(c); return 1; }
BOOL TerminateJobObject(HANDLE j, DWORD c) { if (j->inside) j->inside->end(c); return 1; }
void AllowSetForegroundWindow(DWORD) {}
BOOL GetExitCodeProcess(HANDLE p, DWORD* c) { std::lock_guard lk(p->program->mx); *c = p->program->code; return 1; }
BOOL WriteFile(HANDLE, const char*, DWORD n, DWORD* w, void*) { *w = n; return 1; }
BOOL ReadFile(HANDLE h, char* b, DWORD n, DWORD* got, void*) {
    const auto p = h->pipe;
    std::unique_lock lk(p->mx);
    p->cv.wait(lk, [&] { return p->over || !p->data.empty(); });
    *got = DWORD(std::min<size_t>(n, p->data.size()));
    std::copy_n(p->data.begin(), *got, b);
    p->data.erase(0, *got);
    return *got != 0;
}
template <class H> void CancelSynchronousIo(H) {}
ULONGLONG GetTickCount64() { return ULONGLONG(now_ * 1000); }
void Sleep(DWORD ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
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
// ---- the converter: what it writes and says
Fitted garment;
void converter(Program& p) {
    std::string line;
    for (const wchar_t c : p.line) line += char(c);
    const auto say = [&](const std::string& s) { { std::lock_guard lk(p.out->mx); p.out->data += s + "\n"; } p.out->cv.notify_all(); };
    const auto at = line.find("--job ");
    const fs::path job = at == std::string::npos ? fs::path() : fs::path(line.substr(at + 6, line.find(' ', at + 6) - at - 6));
    say("PROGRESS 40 Reading");
    if (!p.wait(3)) return;
    std::string answer;
    if (line.find(" inspect ") != std::string::npos) {
        const auto from = trim(mgs::read_text(job / "source.txt", 1 << 16));
        assert(from.ends_with("shirt.glb") || from.ends_with("fitted.glb"));  // its files are there before it starts
        std::ofstream(job / "inspect.txt") << pipe::INSPECT_TITLE << "\nsource_sha256 " << std::string(64, 'a') << "\nsource_size 1\nformat glb\nkind top\npart 0 100 aabbcc 0 0 0 Body\nend\n";
        answer = "inspect";
    } else if (line.find(" fit ") != std::string::npos) {
        const Plan plan = parse_plan(mgs::read_text(job / "plan.txt", 1 << 16));
        mgs::write_file_atomic(job / "fit.mgf", mgf_write(garment));
        std::ofstream(job / "fit.txt") << "shape_key " << plan.shape_key() << "\nnote Good\n";
        answer = "fit";
    } else if (line.find(" save ") != std::string::npos) {
        (void)parse_plan(mgs::read_text(job / "plan.txt", 1 << 16));
        answer = "save shirt-1 kit";
    }
    say("OK " + answer);
    p.end(0);
}
// ---- the production runner
std::filesystem::path g_dir;
double g_now = 1000;
std::wstring ix_w(const std::string& s) { return std::wstring(s.begin(), s.end()); }
""" + ("modmee::Asker g_folders;\n" if new else "") + r"""struct { bool helper_beside = true; } g_cfg;
namespace gstudio {
""" + runner.replace("std::filesystem::is_regular_file(exe, ec)", "std::slowfs::is_regular_file(exe, ec)") + r"""
}
// ---- what the picked file belongs to (furrvi_workshop.inc)
ui::Studio* the_studio = nullptr;
std::map<std::string, std::string> kept;
void ini_set(const char* k, const std::string& v) { kept[k] = v; }
""" + (workshop[workshop.index("namespace furrvi_import {"):workshop.index("// The other way: a saved garment or an imported character as a .glb file")] +
       workshop[workshop.index("void furrvi_finished()"):]).replace("gstudio::g_studio", "(*the_studio)").replace("mgs::studio::", "mgs::slowstudio::").replace("furrvi::", "slowfurrvi::") + r"""
struct Host : ui::Host {
    fs::path plugins_;
    std::vector<std::string> equipped;
    double now() override { return now_; }
    int lead() override { return 2; }
    uint64_t identity() override { return 1; }
    bool free_to_wear(std::string&) override { return true; }
    fs::path plugins() override { return plugins_; }
    fs::path game() override { return {}; }
    std::vector<std::pair<std::string, fs::path>> places() override { return {{"Downloads", plugins_ / "Downloads"}}; }
    bool start(const std::vector<std::string>& a, std::string& why) override { return gstudio::start(a, why); }
""" + (r"""    bool ask_own(std::function<void()> work) override { return g_cfg.helper_beside && g_folders.give(std::move(work)); }
    bool start_with(const std::function<void()>& before, const std::vector<std::string>& args, std::function<void()> after, std::string& why) override { return gstudio::start(args, why, before, """ + ("furrvi_beside(args, std::move(after))" if looks else "std::move(after)") + r"""); }
    bool ask(std::function<void()> work) override { return g_folders.give(std::move(work)); }
""" if new else "") + r"""    void cancel() override { gstudio::cancel(); }
    int poll(int& p, std::string& s, std::string& a) override { return gstudio::poll(p, s, a); }
    bool worn(const lib::Entry&) override { return false; }
    bool equip(const lib::Entry& e, std::string&) override { equipped.push_back(e.id); return true; }
    bool take_off(const lib::Entry&, std::string&) override { return true; }
    void changed() override {}
    modmee::FileLane lane;
    bool beside(std::function<void()> work) override { return lane.give(std::move(work)); }
    ~Host() { over = true; lane.stop(); }
};
int failed = 0;
void check(bool ok, const char* what) { printf("  %s: %s\n", ok ? "ok" : "FAILED", what); fflush(stdout); failed += !ok; }
struct F5 {
    Host& h;
    ui::Studio s;
    double worst = 0;  // ms, of a press or a tick with its rows
    double waited = 0; // seconds of it spent on a file or a start, by the clock of the test: exact on every computer
    std::vector<ui::Row> rows;
    explicit F5(Host& host) : h(host), s(host) { the_studio = &s; }
    template <class F> void timed(F f) {
        held = 0;
        g_now = now_;
        const Spent t;
        f();
        furrvi_finished();
        rows.clear();
        s.rows([&](const ui::Row& r) { rows.push_back(r); });
        waited = std::max(waited, held);
        worst = std::max(worst, held * 1000 + t.ms());
    }
    void tick(double dt = .25) {
        now_ = now_ + dt;
        std::this_thread::sleep_for(std::chrono::microseconds(700));
        timed([&] { furrvi_finished(), s.tick(); });
    }
    bool until(ui::Page p, double most = 400) { for (double t = 0; t < most && s.page != p; t += .25) tick(); return s.page == p; }
    bool idle(double most = 400) { for (double t = 0; t < most && (s.run != ui::Run::None""" + (" || s.reading()" if new else "") + r"""); t += .25) tick(); return s.run == ui::Run::None; }
    void press(int act, int arg = 0) { timed([&] { s.press(act, arg); }); }
    bool says(const std::string& what) const {
        return std::any_of(rows.begin(), rows.end(), [&](auto& r) { return r.text.find(what) != std::string::npos || r.value.find(what) != std::string::npos; });
    }
    double part(const char* what) { const double w = worst; worst = 0; printf("  %-62s %10.1f ms\n", what, w); fflush(stdout); return w; }
};
int main(int, char** v) {
    const fs::path base = v[1], plugins = base / "plugins";
    g_dir = plugins;
    fs::create_directories(plugins / "modmee_core"), fs::create_directories(plugins / "Downloads");
    std::ofstream(plugins / "modmee_core" / "modmee_garment.exe") << "x";
    std::ofstream(plugins / "Downloads" / "shirt.glb") << "x";
    auto& f = garment;
    f.sex = 2;
    f.pos.assign(9000, V3{0, 0, 1}), f.nrm.assign(9000, V3{0, 0, 1}), f.uv.assign(9000, V2{0, 0});
    f.region.assign(9000, 0), f.weld.assign(9000, 0), f.joint.assign(9000, {}), f.weight.assign(9000, {});
    f.idx = {0, 1, 2}, f.auto_colours = {{1, 2, 3}}, f.colours = {{1, 2, 3}}, f.region_area = {1};
    // two saved garments: the original file of one is where it was, that of the other lies on a drive that is gone
    for (const bool dead : {false, true}) {
        Plan plan;
        plan.source = dead ? fs::path("/dead/drive/shirt.glb") : plugins / "Downloads" / "shirt.glb";
        plan.source_sha256 = std::string(64, 'a'), plan.source_size = 1, plan.sex = 2, plan.parts = {0}, plan.label = dead ? "Far" : "Near";
        lib::Entry e;
        e.id = dead ? "far-1" : "near-1", e.label = plan.label, e.sex = 2, e.created = dead ? 1 : 2;
        const auto fit = mgf_write(garment);
        e.source_sha256 = plan.source_sha256, e.plan_sha256 = sha256_hex(plan.text()), e.fit_sha256 = sha256_hex(fit);
        const auto dir = lib::lead_dir(plugins, 2) / e.id;
        fs::create_directories(dir);
        mgs::write_file_atomic(dir / "fit.mgf", fit), mgs::write_text_atomic(dir / "plan.txt", plan.text());
        mgs::write_text_atomic(dir / "fit.txt", "shape_key " + plan.shape_key() + "\n");
        std::ofstream(dir / picnote::PICTURE_NAME) << "x";
        std::ofstream(dir / "entry.txt") << lib::entry_text(e);
    }
    fs::create_directories(lib::jobs_dir(plugins) / "jold");
    // a garment finished in FurrVI Studio, in a Workshop Modmee does not know yet
    const fs::path shop = base / "Workshop";
    fs::create_directories(shop / "Red");
    std::ofstream(shop / "Red" / "fit.json") << R"({"name":"Red Shirt","body":"lucia","host":{"id":"top_fr1_x"}})";
    {
        std::string glb = "glTF";
        for (const uint32_t n : {2u, 24u, 4u, 0x4E4F534Au}) glb.append(reinterpret_cast<const char*>(&n), 4);
        std::ofstream(shop / "Red" / "fitted.glb", std::ios::binary) << glb << "{}  ";
    }
    setenv("APPDATA", (base / "appdata").c_str(), 1);
    double worst = 0, waited = 0;
    int left = 0;
    {
        Host h;
        h.plugins_ = plugins;
        F5 f(h);
        for (int i = 0; i < 40; ++i) f.tick();
        f.worst = f.waited = 0;
        file_takes = 10, start_takes = 8;
        const auto step = [&](const char* what) {
            waited = std::max(waited, f.waited), f.waited = 0;
            worst = std::max(worst, f.part(what));
        };

        f.press(ui::Browse);
        for (int i = 0; i < 400 && f.s.items.empty(); ++i) f.tick();
        check(f.s.items.size() == 1, "the garment file is listed");
        f.press(ui::Item, 0);
        check(f.s.page == ui::Page::Working && f.says("Cancel"), "the page says that it is working, and can be left");
        check(f.until(ui::Page::Meshes) && f.s.inspected.parts.size() == 1, "a garment file is chosen and read");
        step("Item: job folder, start, answer");
        f.press(ui::Fit);
        check(f.until(ui::Page::Adjust) && f.s.exact && f.s.shown.size() == 9000, "and fitted");
        step("Fit it: plan, start, fitted garment");
        f.press(ui::Save);
        check(f.idle() && f.says("Saved for"), "and saved");
        step("Save");

        // Edit the fit
        const auto open = [&](const std::string& label) {
            for (const auto& r : f.rows)
                if (r.kind == 6 && r.text.find(label) != std::string::npos) { f.press(r.act, r.arg); break; }
            for (const auto& r : f.rows)
                if (r.text.find("Edit") == 0 && r.act == ui::Edit) { f.press(r.act, r.arg); return; }
            printf("  no Edit row for %s\n", label.c_str());
            ++failed;
        };
        open("Near");
""" + ("        check(f.s.waiting() && f.says(\"Opening Near...\"), \"the page says what it waits for\");\n" if new else "") + r"""        check(f.until(ui::Page::Adjust) && f.s.exact && f.s.plan.label == "Near" && f.s.fit.pos.size() == 9000, "Edit the fit opens the saved garment");
        for (int i = 0; i < 200; ++i) f.tick();
        check(!f.says("was moved") && f.s.exact, "its original file is where it was");
        step("Edit the fit");
        const auto job = f.s.job();
        check(std::filesystem::exists(job / "fit.mgf") && std::filesystem::exists(job / "fit.txt") && std::filesystem::exists(job / "plan.txt") == false && std::filesystem::exists(job / "source.txt"), "its files are in a job folder of its own");
        f.press(ui::Save);
        check(f.idle() && f.says("Saved for"), "and it can be saved again without a new fit");
        step("Save it again");
        open("Far");
        check(f.until(ui::Page::Adjust) && f.s.plan.label == "Far", "a garment whose original lies on a drive that never answers opens as well");
        for (int i = 0; i < 100; ++i) f.tick();
        step("Edit the fit, the original on a drive that never answers");
        f.press(ui::Back);

        // what was made in FurrVI Studio is known as such, wherever the player picks it
        const auto finished = [&] {
            f.press(ui::Open), f.press(ui::Browse);
            for (int i = 0; i < 400 && f.s.items.empty(); ++i) f.tick();
            f.s.items = {{"fitted.glb", "", shop / "Red" / "fitted.glb", false}};
            f.press(ui::Item, 0);
            return f.until(ui::Page::Meshes) && f.s.plan.label == "Red Shirt" && f.s.plan.sex == 2 && f.s.plan.parts.size() == 1 && f.says("FurrVI Studio");
        };
        kept.clear();
        check(finished(), "a garment finished in FurrVI Studio is known as one when its parts are shown");
        for (int i = 0; i < 1000 && kept.empty(); ++i) f.tick();
        check(kept["furrvi_workshop"] == shop.string(), "and its Workshop is remembered");
        step("Item: a garment finished in FurrVI Studio");
        kept.clear();
        std::ofstream(plugins / "modmee.ini") << "furrvi_workshop=/dead/Workshop\n";
        check(finished(), "no import waits for a Workshop on a drive that never answers");
        for (int i = 0; i < 1000; ++i) f.tick();
        check(kept.empty(), "and the one in modmee.ini stays");
        step("The same, with that Workshop on a drive that never answers");
        std::ofstream(plugins / "modmee.ini") << "furrvi_studio=0\n";
        f.tick(10);
        check(!finished() && f.s.page == ui::Page::Meshes && f.s.plan.label == "fitted" && kept.empty(), "furrvi_studio=0: a file like any other");
        step("The same, with furrvi_studio=0");
        std::filesystem::remove(plugins / "modmee.ini");

""" + (r"""        // left while the program is still being started
        now_ = now_ + 1;
        f.press(ui::Browse);
        for (int i = 0; i < 400 && f.s.items.empty(); ++i) f.tick();
        f.press(ui::Item, 0);
        const int before = started;
        for (int i = 0; i < 400 && !starting; ++i) f.tick();
        check(starting == 1 && f.s.run == ui::Run::Inspect, "the program is being started");
        f.press(ui::Cancel);
        check(f.s.run == ui::Run::None && f.s.page != ui::Page::Working, "Cancel leaves the page at once");
        f.press(ui::Item, 0);
        check(f.s.run == ui::Run::Inspect, "and the next one can begin while Windows still thinks about the first");
        check(f.until(ui::Page::Meshes) && f.s.inspected.parts.size() == 1 && started == before + 2, "it comes through; the first was ended before it did anything");
        step("Cancel while it starts, and again");
        // Windows or a scanner refuses the program
        refuse = true;
        f.press(ui::Fit);
        check(f.idle() && f.says("error 225") && f.s.note_bad, "a program that may not start: the page says so");
        refuse = false;
        f.press(ui::Retry);
        check(f.until(ui::Page::Adjust) && f.s.exact, "Try again writes its files again and goes on");
        step("A program that is refused, and again");
        check(logged("ms to start it"), "a slow start is in the log");
        // the folder of the job cannot be written
        const auto was = f.s.job();
        std::filesystem::remove_all(was);
        std::ofstream(was) << "in the way";
        f.press(ui::Fit);
        check(f.idle() && f.s.note_bad, "files that cannot be written: said on the page, nothing is thrown at the game");
        step("Files that cannot be written");
        // the old way
        g_cfg.helper_beside = false;
        file_takes = 0, start_takes = 0;
        for (int i = 0; i < 200; ++i) f.tick();
        f.press(ui::Open), f.press(ui::Browse);
        for (int i = 0; i < 400 && f.s.items.empty(); ++i) f.tick();
        f.worst = 0;
        start_takes = 8;
        f.press(ui::Item, 0);
        check(f.worst >= 8000, "helper_beside=0: started inside the picture, as in 0.42.4");
        start_takes = 0;
        check(f.until(ui::Page::Meshes), "and it works that way too");
        f.press(ui::Fit);
        check(f.until(ui::Page::Adjust) && f.s.exact, "with its fit");
        f.tick(10);
        kept.clear();
        file_takes = 1;
        check(finished() && kept["furrvi_workshop"] == shop.string() && f.worst >= 5000, "what was made in FurrVI Studio is asked inside the picture then");
        file_takes = 0;
        g_cfg.helper_beside = true;
        // the end, while it runs
        f.press(ui::Fit);
        for (int i = 0; i < 40; ++i) f.tick();
""" if new else "") + r"""        // left while it works
        if (f.s.run == ui::Run::None) f.press(ui::Open), f.press(ui::Browse), f.press(ui::Item, 0);
        f.worst = f.waited = 0;
        f.timed([&] { gstudio::stop(true); });
        step("The end, while it runs");
        over = true;
""" + ("        left = int(g_folders.stop(std::chrono::milliseconds(3000), [](std::thread::native_handle_type) {}, [] {}));\n" if new else "") + r"""    }
    printf("  longest the game was held: %.1f ms\n", worst);
    // Two questions: a file takes 10 s here and a start 8 s, so a wait for one is wrong in the first run already. What else holds
    // the game is real time, and there a small server with other work was late by 70 ms by itself.
    check(waited == 0, "no press and no tick waits for a file or for the start of the converter");
    Spent::limit(worst < 100, "and nothing else holds the game");
    check(left == 0 && things == 0, "nothing is left open");
    printf("%d failed\n", failed);
    return Spent::end(failed);
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    page = ui.replace('#include "gs_', '#include "garment_studio/gs_')
    at = page.index("namespace mgs::ui {") + len("namespace mgs::ui {")
    names = ("read_text", "read_file", "write_text_atomic", "write_file_atomic")
    body = page[at:]
    for name in names:
        body = body.replace(name + "(", "slow::" + name + "(")
    page = page[:at] + "\nnamespace fs = std::slowfs;\n" + body
    (t / "slow_ui.hpp").write_text(page)
    page = projects.replace('#include "gs_', '#include "garment_studio/gs_').replace('"../furrvi_looks.hpp"', '"furrvi_looks.hpp"')
    page = page.replace("namespace mgs::studio {", "namespace mgs::studio {}\nnamespace mgs::slowstudio {\nusing namespace studio;\nnamespace fs = std::slowfs;").replace("std::ifstream", "std::slowfs::ifstream")
    for name in ("read_text", "read_file", "is_link"):
        page = page.replace(name + "(", "slow::" + name + "(")
    (t / "slow_projects.hpp").write_text(page)
    (t / "slow_files.hpp").write_text(files.replace("namespace furrvi {", "namespace slowfurrvi {\nusing namespace furrvi;").replace("std::filesystem::", "std::slowfs::").replace("std::ifstream", "std::slowfs::ifstream")
                                      .replace("std::chrono::steady_clock", "TestClock"))
    (t / "helper.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-DMGS_TEST_PINS", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread", "-I", str(src), "-I", str(t), "-I", str(Path(__file__).resolve().parent),
                    str(t / "helper.cpp"), "-o", str(t / "helper")], check=True)
    _in_time.run(t / "helper", t, limit=60)
if new:
    assert "return g_cfg.helper_beside && g_folders.give(std::move(work));" in inc and "gstudio::start(args, why, before, furrvi_beside(args, std::move(after)));" in inc, "the game's host does not use its threads"
    equip = inc[inc.index("    bool equip(const mgs::lib::Entry& e"):inc.index("g_pending.push_back(p);")]
    assert "if (!g_cfg.helper_beside) try {" in equip and "there(e.kit_there, kit)" in equip, "Wear reads the saved garment in the picture"
    assert "if (!s.note.empty() && !s.waiting())" in inc, "the footer would keep saying that a garment is being opened"
    end = plugin[plugin.index("void core_shutdown()"):]
    assert end.index("gs_shutdown()") < end.index("g_folders.stop("), "a converter that still runs would hold the end of the game"
print("PASS the converter is started, given its files and stopped beside the game")
