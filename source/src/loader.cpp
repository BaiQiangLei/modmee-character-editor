// modmee.asi - the VISE plugin is only this loader. It runs modmee_core.dll (the actual
// mod) from a fresh copy and swaps in a new build whenever that file changes, so the mod can be
// updated while the game runs. VISE itself only loads plugins at game start.
//
// SPDX-License-Identifier: GPL-3.0-or-later
// The core is built on research and data from Z-ROX: credit KLVS and Z-ROX.

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>

#include <vise.hpp>
#include "vise_compat.hpp"
#include "script_host.hpp"
#include "log_place.hpp"
#include "core/settings_text.hpp"
#include <algorithm>
#include <atomic>
#include <chrono>
#include <memory>

#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <iterator>
#include <string>
#include <string_view>

namespace {
#include "note_window.inc"

using init_fn = int (*)(const vise_host_api_v1*, const wchar_t*);
using tick_fn = void (*)(double);
using shutdown_fn = void (*)();

const vise_host_api_v1* g_api = nullptr;
vise_handle_t g_tick{};
std::filesystem::path g_dir, g_core_dir, g_core_src;
std::wstring g_base;  // the name of this .asi without the ending: every file of the mod starts with it
std::atomic<bool> g_log_elsewhere{false};  // 0.42.7: the log cannot be written there, so it is elsewhere (log_place.hpp)
bool g_stand_down = false;
bool g_hot = false;  // #18: VISE loaded a copy of this .asi from plugins\.vise-hot (its plugin watch)
HMODULE g_core = nullptr;
std::filesystem::path g_core_copy;
tick_fn g_core_tick = nullptr;
shutdown_fn g_core_shutdown = nullptr;
// ZIP timestamps can be localized on extraction and even land hours in
// the future. They identify changes, never how long a copy has settled.
struct CoreStamp {
    FILETIME modified{};
    DWORD high = 0, low = 0;
    bool operator==(const CoreStamp& b) const {
        return high == b.high && low == b.low && CompareFileTime(&modified, &b.modified) == 0;
    }
};
CoreStamp g_loaded{}, g_candidate{};
bool g_observing = false, g_missing = false;
ULONGLONG g_stable_since = 0, g_retry_after = 0;
ULONGLONG g_next_check = 0;
int g_failures = 0;

void logf(const char* fmt, ...)
{
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    FILE* f = _wfopen((g_dir / (g_base + L".log")).c_str(), L"ab");
    if (!f) {  // 0.42.7: it cannot be written there (log_place.hpp)
        const bool fresh = !g_log_elsewhere.load();
        f = modmee::open_elsewhere(g_base + L".log", fresh);
        if (f && !g_log_elsewhere.exchange(true))
            fprintf(f, "[loader] %ls.log could not be written in %ls, so it is here for this start of the game\n", g_base.c_str(), g_dir.c_str());
    }
    if (f) {
        SYSTEMTIME st;
        GetLocalTime(&st);
        fprintf(f, "%02d:%02d:%02d.%03d [loader] %s\n", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds, buf);
        fclose(f);
    }
}

// #18 (12-11): where the mod's files are and the name they start with. With enable_plugin_watch = true VISE 0.4.0
// loads a copy of the .asi, plugins\.vise-hot\modmee.<n>.<pid>.asi: the core, the ini and the log stay in the real
// plugins folder under the real name (before, the loader looked for modmee.<n>.<pid>_core in .vise-hot - no core, and
// the log went into that hidden copy folder).
void set_paths(const std::filesystem::path& self)
{
    g_dir = self.parent_path();
    std::wstring base = self.stem().wstring();
    if (_wcsicmp(g_dir.filename().c_str(), L".vise-hot") == 0) {
        g_hot = true;
        g_dir = g_dir.parent_path();
        for (int k = 0; k < 2; ++k) {  // ".<pid>", then ".<n>"
            const size_t dot = base.rfind(L'.');
            if (dot == std::wstring::npos || dot == 0 || dot + 1 >= base.size() ||
                base.find_first_not_of(L"0123456789", dot + 1) != std::wstring::npos)
                break;
            base.resize(dot);
        }
    }
    g_base = base;
    g_core_dir = g_dir / (g_base + L"_core");
    g_core_src = g_core_dir / (g_base + L"_core.dll");
}

// One setting of modmee.ini: the core reads the settings, and it may not be there. As there, the last line with the key counts, and
// the file may be saved in every way Windows has for text (core/settings_text.hpp). false: it has no such line.
bool ini_line(const char* form, char (&value)[24])
{
    std::string text;
    if (FILE* f = _wfopen((g_dir / (g_base + L".ini")).c_str(), L"rb")) {
        char part[4096];
        for (size_t n; (n = fread(part, 1, sizeof part, f)) != 0;)
            text.append(part, n);
        fclose(f);
    }
    modmee::settings_text(text);
    bool found = false;
    for (size_t at = 0, end; at < text.size(); at = end + 1) {
        end = std::min(text.find('\n', at), text.size());
        char v[24] = {};
        if (sscanf(text.substr(at, end - at).c_str(), form, v) == 1)
            memcpy(value, v, sizeof v), found = true;
    }
    return found;
}
bool ini_on(const char* v) { return !strcmp(v, "1") || !strcmp(v, "true") || !strcmp(v, "on") || !strcmp(v, "yes"); }

#include "last_start.inc"  // 0.42.7: modmee.log says how the last start ended

// #18: which VISE this is: the version from vise-bundle.json next to vise_core.dll (the runner bundle ships it;
// vise_core.dll has no version resource), or "unknown" and why. `core` gets the path of vise_core.dll.
std::string vise_version(std::filesystem::path& core)
{
    std::string ver = "unknown";
    if (HMODULE m = GetModuleHandleW(L"vise_core.dll")) {
        wchar_t p[MAX_PATH] = {};
        if (GetModuleFileNameW(m, p, MAX_PATH))
            core = p;
    }
    if (!core.empty()) {
        if (FILE* f = _wfopen((core.parent_path() / L"vise-bundle.json").c_str(), L"rb")) {
            char b[4096] = {};
            const size_t n = fread(b, 1, sizeof b - 1, f);
            fclose(f);
            b[n] = 0;
            if (const char* v = strstr(b, "\"version\"")) {
                v = strchr(v + 9, '"');
                const char* e = v ? strchr(v + 1, '"') : nullptr;
                if (v && e && e - v < 40)
                    ver = std::string(v + 1, e);
            }
        } else
            ver = "unknown (no vise-bundle.json next to vise_core.dll)";
    } else
        ver = "unknown (vise_core.dll not loaded under that name)";
    return ver;
}

// ... and for the log: that version, and the host's ABI against the one this build was made for.
std::string vise_text(const vise_host_api_v1* host)
{
    std::filesystem::path core;
    const std::string ver = vise_version(core);
    char b[512];
    snprintf(b, sizeof b, "VISE version %s, host ABI %u.%u (table %u bytes) - this build needs ABI %d.%d+ (%u bytes); vise_core.dll: %ls",
             ver.c_str(), host && host->size>=8 ? host->abi_major : 0u, host && host->size>=8 ? host->abi_minor : 0u,
             host ? host->size : 0u, VISE_ABI_MAJOR, int(modmee::compat::editor_minor),
             modmee::compat::editor_bytes, core.empty() ? L"?" : core.c_str());
    return b;
}

namespace vise_note { HWND game_window(); }
#include "start_note.inc"  // 0.42.7: why the core does not run, in plain words, in the log and on the screen

void unload_core()
{
    if (!g_core)
        return;
    if (g_core_shutdown)
        g_core_shutdown();
    FreeLibrary(g_core);
    g_core = nullptr;
    g_core_tick = nullptr;
    g_core_shutdown = nullptr;
    std::error_code ec;
    std::filesystem::remove(g_core_copy, ec);
}

// Loads the current core build from a copy (the build itself stays free to overwrite).
bool load_core(const CoreStamp& expected)
{
    // A paused copy can have the same size and timestamp for several polls.
    // Hold a read handle which excludes writers and replacements through the
    // copy. Keep an already running core intact if the source is still busy.
    HANDLE file = CreateFileW(g_core_src.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) {
        const DWORD why = GetLastError();
        logf("core not readable yet (error %lu)", why);
        return start_note::found(start_note::UNREADABLE, why);
    }
    BY_HANDLE_FILE_INFORMATION info{};
    const bool asked = GetFileInformationByHandle(file, &info) != 0;
    if (const CoreStamp inside{info.ftLastWriteTime, info.nFileSizeHigh, info.nFileSizeLow}; !asked || inside != expected) {
        // 0.42.7: nobody can write it while it is held here. A drive that gives two answers for ever kept Modmee off without a word.
        static CoreStamp before{};
        const bool steady = asked && inside == before && start_note::third(start_note::UNREADABLE, ERROR_SHARING_VIOLATION);
        before = inside;
        if (!steady) {
            CloseHandle(file);
            return start_note::found(start_note::UNREADABLE, ERROR_SHARING_VIOLATION);
        }
        logf("the core's date or size is another one when it is open, and stays like that: it is loaded as it is");
    }
    wchar_t name[64];
    swprintf(name, 64, L"live_%llu.dll", static_cast<unsigned long long>(GetTickCount64()));
    auto copy = g_core_dir / name;
    const bool copied = CopyFileW(g_core_src.c_str(), copy.c_str(), TRUE) != 0;
    const DWORD err = copied ? ERROR_SUCCESS : GetLastError();
    CloseHandle(file);
    if (!copied) {
        logf("could not copy the core (error %lu)", err);
        if (!start_note::in_place(" start_in_place = %7[0-9a-z]", err))
            return start_note::found(start_note::NO_COPY, err);
        copy.clear();  // then the file itself
    }
    HMODULE next = LoadLibraryW(copied ? copy.c_str() : g_core_src.c_str());
    if (!next) {
        const DWORD why = GetLastError();
        logf("could not load the core (error %lu)", why);
        if (copied)
            DeleteFileW(copy.c_str());
        return start_note::found(start_note::NO_LOAD, why);
    }
    auto init = reinterpret_cast<init_fn>(GetProcAddress(next, "core_init"));
    const auto tick = reinterpret_cast<tick_fn>(GetProcAddress(next, "core_tick"));
    const auto shutdown = reinterpret_cast<shutdown_fn>(GetProcAddress(next, "core_shutdown"));
    if (!init || !tick || !shutdown) {
        logf("the core lacks its entry points");
        FreeLibrary(next);
        if (copied)
            DeleteFileW(copy.c_str());
        return start_note::found(start_note::OTHER_VERSION);
    }
    unload_core();
    g_core = next;
    g_core_copy = copy;
    g_core_tick = tick;
    g_core_shutdown = shutdown;
    const int st = init(g_api, g_dir.c_str());
    logf("core loaded (%ls), init=%d", (copied ? g_core_copy : g_core_src).filename().c_str(), st);
    if (st != 0) {
        unload_core();
        return start_note::found(start_note::NO_LOAD, ERROR_DLL_INIT_FAILED);
    }
    g_loaded = expected;
    start_note::runs();
    if (!copied)
        start_note::stop(start_note::NOT_SAVING, err);
    vise::Host(g_api).log(VISE_LOG_INFO, "[modmee] core loaded, init=0");
    return true;
}

// Versions before 0.20.0 were called lucia_mandy.asi, with the core in lucia_mandy_core. Two loaders
// would run the mod twice, so an old one found next to this one is switched off (renamed to .off; a
// loaded file can be renamed, not deleted). If it is already running in this session it keeps the
// session and this loader stands down until the next start of the game.
const wchar_t OLD_ASI[] = L"lucia_mandy.asi";
bool old_running() { return GetModuleHandleW(OLD_ASI) != nullptr; }

void retire_old()
{
    if (g_base == L"lucia_mandy")
        return;  // this is the old one under its old name
    std::error_code ec;
    const auto old = g_dir / OLD_ASI, off = g_dir / L"lucia_mandy.asi.off";
    const bool running = old_running();
    bool gone = true;
    if (std::filesystem::exists(old, ec)) {
        std::filesystem::remove(off, ec);
        const bool ok = gone = MoveFileExW(old.c_str(), off.c_str(), MOVEFILE_REPLACE_EXISTING) != 0;
        logf("an older version (lucia_mandy.asi) is installed too: %s", ok ? "switched off (renamed to lucia_mandy.asi.off)"
                                                                            : "could not be renamed - please delete it");
    }
    if (running) {
        g_stand_down = true;
        logf("the older version is already running in this session: this one waits. Start the game once more.");
        start_note::stop(gone ? start_note::OLDER_RUNS : start_note::OLDER_STAYS);
        return;
    }
    std::filesystem::remove(off, ec);
    if (std::filesystem::exists(g_dir / (g_base + L".log"), ec))
        std::filesystem::remove(g_dir / L"lucia_mandy.log", ec);  // the old loader's last lines; the log went on under the new name
    if (std::filesystem::exists(g_dir / L"lucia_mandy_core", ec)) {
        std::filesystem::remove_all(g_dir / L"lucia_mandy_core", ec);
        logf("removed the older version's folder lucia_mandy_core");
    }
}

void VISE_CALL on_tick(void*, double dt)
{
    start_note::turn(GetTickCount64());
    if (g_stand_down)
        return;
    // File stability and retry delays are wall time. Some hosts tick with
    // zero game delta. Keep the original delta for the core itself.
    const ULONGLONG now = GetTickCount64();
    if (now >= g_next_check) {
        g_next_check = now + 1000;
        if (g_base != L"lucia_mandy" && old_running()) {
            logf("the older version (lucia_mandy.asi) got loaded as well: this one stops for this session. Delete lucia_mandy.asi and start the game again.");
            unload_core();
            g_stand_down = true;
            start_note::stop(start_note::OLDER_STAYS);
            return;
        }
        WIN32_FILE_ATTRIBUTE_DATA fa{};
        const bool have = GetFileAttributesExW(g_core_src.c_str(), GetFileExInfoStandard, &fa) != 0;
        if (!have) {
            const DWORD error = GetLastError();
            g_observing = false;
            if (!g_missing) {
                logf("core file unavailable (error %lu) at %ls", error, g_core_src.c_str());
                vise::Host(g_api).log(VISE_LOG_WARN, "[modmee] cannot read the core. Check plugins/modmee_core/modmee_core.dll");
                g_missing = true;
            }
            if (g_core && (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND)) {
                logf("core file removed - unloading");
                unload_core();
            }
            start_note::found(error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND ? start_note::MISSING : start_note::UNREADABLE, error);
        } else {
            g_missing = false;
            const CoreStamp current{fa.ftLastWriteTime, fa.nFileSizeHigh, fa.nFileSizeLow};
            if ((g_core && current == g_loaded) || (!current.high && !current.low) || (fa.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) {
                g_observing = false;
                if (!g_core)  // 0.42.7: up to 0.42.6 not even modmee.log had a line about it
                    start_note::found(fa.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY ? start_note::NO_FILE : start_note::EMPTY);
            } else if (!g_observing || g_candidate != current) {
                g_candidate = current;
                g_observing = true;
                g_stable_since = now;
                g_retry_after = 0;
                g_failures = 0;
            } else if (now - g_stable_since >= 1000 && now >= g_retry_after) {
                if (load_core(current)) {
                    g_observing = false;
                } else {
                    ++g_failures;
                    g_retry_after = now + (g_failures < 3 ? 2000 : 30000);
                    if (g_failures == 1)
                        vise::Host(g_api).log(VISE_LOG_WARN, "[modmee] core load failed, retrying. See plugins/modmee.log");
                }
            }
        }
    }
    if (g_core_tick)
        g_core_tick(dt);
}

// VISE itself is what keeps Modmee off: too old, too new, or without something Modmee needs. The core never runs then, so it can
// say nothing (offnote.inc is the note for another mod in the way), VISE sends no tick, and up to 0.42.5 only modmee.log told the
// player why F5 does nothing. Now a note over the game says it and names the VISE that is installed and the one that is needed.
// It comes by itself, once per start of the game, on a thread of its own that ends with it. No key is read for it.
// GUESS: how it looks over the game. The words and when it comes: tests/vise_note.py. modmee.ini vise_note=0: only the log.
namespace vise_note {
constexpr ULONGLONG SETTLED_MS = 5000;  // the game's window has been in front for so long

struct Note {
    std::wstring text;
    HMODULE self = nullptr;
};

bool wanted()  // on when modmee.ini does not say
{
    char v[24] = {};
    return !ini_line(" vise_note = %7[0-9a-z]", v) || ini_on(v);
}

std::wstring words(const vise_host_api_v1* host, const char* missing)
{
    const auto wide = [](const std::string& s) {
        std::wstring w;
        for (const char c : s)
            w += c >= ' ' && c <= '~' ? static_cast<wchar_t>(c) : L'?';
        return w;
    };
    const bool told = host && host->size >= 8;  // else not even its interface is known
    const unsigned major = told ? host->abi_major : 0, minor = told ? host->abi_minor : 0;
    std::filesystem::path core;
    const std::string version = vise_version(core);
    const std::wstring installed = L"Installed: VISE" + (version.rfind("unknown", 0) == 0 ? L", version unknown" : L" " + wide(version)) +
                                   (told ? L" (plugin interface " + std::to_wstring(major) + L"." + std::to_wstring(minor) + L")" : L"") + L"\n";
    const wchar_t* off = L", so Modmee stays off and its keys do nothing.\n\n";
    const wchar_t* needed = L"Needed: VISE 0.3.0 or newer (plugin interface 1.1 or a later 1.x)\n\n";
    const wchar_t* end = L"This note goes away by itself and does not come again until the next start.";
    if (told && major <= 1 && (major == 0 || minor < modmee::compat::editor_minor))
        return std::wstring(L"This VISE is too old for Modmee") + off + installed + needed +
               L"Close the game, install the newest VISE from github.com/letilav0/VISE and start the game again. If VISE came with your runner, "
               L"update the runner.\n\n" + end;
    if (told && major > 1)
        return std::wstring(L"This VISE is newer than this Modmee knows") + off + installed + needed +
               L"Get the newest Modmee. If there is none for this VISE yet, go back to the VISE you had before.\n\n" + end;
    return L"This VISE does not give Modmee everything it needs (missing: " + wide(missing) + L")" + off + installed + needed +
           L"Press F4. If VISE's own menu does not open either, VISE does not work with this game yet. Update VISE and the runner. If that does not "
           L"help, please send us modmee.log from the plugins folder.\n\n" + end;
}

HWND game_window()  // the game's window while it is in front (a small one belongs to whatever starts the game)
{
    RECT r{};
    const HWND wnd = note_window::game_in_front() ? GetForegroundWindow() : nullptr;
    return wnd && GetClientRect(wnd, &r) && r.right >= 640 && r.bottom >= 360 ? wnd : nullptr;
}

DWORD WINAPI run(LPVOID given)
{
    HMODULE self = nullptr;
    {
        const std::unique_ptr<Note> note(static_cast<Note*>(given));
        self = note->self;
        HWND game = nullptr;
        for (ULONGLONG since = 0;;) {
            Sleep(250);
            const HWND front = game_window();
            const ULONGLONG now = GetTickCount64();
            if (!front || front != game)
                game = front, since = now;
            else if (now - since >= SETTLED_MS)
                break;
        }
        const std::atomic<bool> quit{false};
        if (!start_note::g_began.load())  // (0.42.7: ScriptHook VI was refused, and VISE has started this file since)
            note_window::show(game, {L"Modmee did not start", note->text.c_str()}, quit, false);
    }
    FreeLibraryAndExitThread(self, 0);  // VISE may have let go of this file long ago: the thread held it
    return 0;
}

void say_words(std::wstring text)
{
    if (!wanted())
        return;
    // once per start, also when VISE tries this file again (its plugin watch): the name goes with the process
    const HANDLE once = CreateMutexW(nullptr, FALSE, (L"Local\\ModmeeViseNote_" + std::to_wstring(GetCurrentProcessId())).c_str());
    if (!once || GetLastError() == ERROR_ALREADY_EXISTS) {
        if (once)
            CloseHandle(once);
        return;
    }
    auto note = std::make_unique<Note>();
    note->text = std::move(text);
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&run), &note->self))
        return;
    const HANDLE thread = CreateThread(nullptr, 0, &run, note.get(), 0, nullptr);
    if (!thread) {
        FreeLibrary(note->self);
        return;
    }
    note.release();  // the thread's
    CloseHandle(thread);
    logf("a note on the screen says so when the game's window is in front (modmee.ini vise_note=0: none)");
}
void say(const vise_host_api_v1* host, const char* missing) { say_words(words(host, missing)); }
}  // namespace vise_note

}  // namespace

// 0.42.7: the only thing done here. `reserved` is set when the whole program ends, not when just this file is let go (last_start.inc).
extern "C" BOOL WINAPI DllMain(HINSTANCE, DWORD reason, LPVOID reserved)
{
    if (reason == DLL_PROCESS_DETACH && reserved)
        last_start::goodbye();
    return TRUE;
}

VISE_PLUGIN_ENTRY(const vise_host_api_v1* host, vise_plugin_info_v1* info)
{
    if(g_api)return VISE_ERR_ALREADY_REGISTERED;
    // #18 (12-11, "F5 does nothing", no modmee.log anywhere): the paths first, so a check that fails says which one in
    // modmee.log (before, the loader returned without a word and VISE's list simply had no Modmee)
    HMODULE self = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&on_tick), &self);
    wchar_t path[MAX_PATH] = {};
    GetModuleFileNameW(self, path, MAX_PATH);
    set_paths(std::filesystem::path(path));
    const vise::Host api(host);
    if (const auto st = modmee::compat::editor(host); st != VISE_OK) {
        logf("NOT STARTED: incompatible or incomplete VISE host (status %d) - %s.", int(st), vise_text(host).c_str());
        vise_note::say(host, "some of its functions");
        return st;
    }
    const bool tick = api.has_capability("script_tick"), natives = api.has_natives();
    if (!tick || !natives) {
        logf("NOT STARTED: this VISE has no %s%s%s - %s. Check VISE in game. The offline host lacks game natives.", tick ? "" : "script_tick",
             !tick && !natives ? " and no " : "", natives ? "" : "natives", vise_text(host).c_str());
        api.log(VISE_LOG_WARN, tick ? "[modmee] not started: VISE has no natives" : "[modmee] not started: VISE has no script_tick");
        vise_note::say(host, tick ? "natives" : natives ? "script_tick" : "script_tick and natives");
        return VISE_ERR_NOT_SUPPORTED;
    }
    if (const auto st = vise::fill_info(info, "Modmee Character Editor", "0.4.4", "Modmee (built on KLVS and Z-ROX research)"); st != VISE_OK) {
        logf("NOT STARTED: VISE refused the plugin's name (status %d) - %s", int(st), vise_text(host).c_str());
        vise_note::say(host, "its list of plugins");
        return st;
    }
    std::error_code ec;
    info->abi_minor = modmee::compat::editor_minor;
    // the log of a version before 0.20.0 goes on under the new name
    if (g_base != L"lucia_mandy" && !std::filesystem::exists(g_dir / (g_base + L".log"), ec))
        std::filesystem::rename(g_dir / L"lucia_mandy.log", g_dir / (g_base + L".log"), ec);
    std::filesystem::create_directories(g_core_dir, ec);
    // copies left by an earlier session
    for (const auto& e : std::filesystem::directory_iterator(g_core_dir, ec))
        if (e.path().filename().wstring().rfind(L"live_", 0) == 0)
            std::filesystem::remove(e.path(), ec);
    g_api = host;
    const std::string last = last_start::read((g_dir / (g_base + L".log")).wstring(), " last_start = %7[0-9a-z]");
    logf("---- loader 0.4.4 started; core at %ls%s", g_core_src.c_str(), g_hot ? " (VISE runs this .asi from its plugins\\.vise-hot copy: the files stay here)" : "");
    last_start::say(last);
    if (!modmee::compat::models(host))
        logf("Editor available. Imported characters require a VISE host with ABI 1.6 and hooks.");
    logf("%s; this .asi: %ls", vise_text(host).c_str(), path);
    retire_old();
    if (const auto st = api.register_tick(on_tick, nullptr, &g_tick); st != VISE_OK) {
        logf("register_tick failed: %d", int(st));
        vise_note::say(host, "script_tick");
        g_api=nullptr;
        return st;
    }
    start_note::watch(" start_note = %7[0-9a-z]");
    api.log(VISE_LOG_INFO, "[modmee] loader started");
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1* host)
{
    if (!host || host != g_api)
        return;
    start_note::leave();
    vise::Host(host).unregister_tick(g_tick);
    unload_core();
    g_api = nullptr;
}

// Use the same core, paths, update checks and shutdown as the VISE entry.
// The host owns the script thread. Never poll or call natives off that thread.
namespace modmee::scripts {
static vise_host_api_v1 bridge{};
static const Host* current=nullptr;
static HMODULE module=nullptr;
static std::chrono::steady_clock::time_point last{};
static void frame(void*){
    if(!current || current->blocked()) {last={};return;}
    auto now=std::chrono::steady_clock::now();
    double dt=last.time_since_epoch().count()?std::chrono::duration<double>(now-last).count():0.;
    last=now;
    on_tick(nullptr,dt>1.?0.:dt);
}
static void VISE_CALL report(void*,vise_log_level_t,vise_str_view_t s){
    if(current && current->log && s.data)current->log(std::string(s.data,s.len).c_str());
}
static vise_status_t VISE_CALL capability(void*,vise_str_view_t s,int32_t* v){
    if(!s.data || !v)return VISE_ERR_INVALID_ARG;
    std::string_view name(s.data,s.len);
    *v=name=="natives" || name=="script_tick";
    return VISE_OK;
}
static vise_status_t VISE_CALL subscribe(void*,vise_tick_fn fn,void* user,vise_handle_t* h){
    if(fn!=on_tick || user || !h || !current || current->tick(module,frame,nullptr)!=0)
        return VISE_ERR_UNAVAILABLE;
    *h={1,1};return VISE_OK;
}
static vise_status_t VISE_CALL unsubscribe(void*,vise_handle_t){
    if(current)current->remove(module);
    return VISE_OK;
}
}
extern "C" __declspec(dllexport) int shvi_plugin_load(const modmee::scripts::Host* api){
    using namespace modmee::scripts;
    if(g_api || current)return -5;  // it runs already, through VISE
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
        reinterpret_cast<LPCWSTR>(&shvi_plugin_load),&module)) return -6;
    if(!supported(api)){  // up to 0.42.6 without a word anywhere (0.42.7)
        wchar_t path[MAX_PATH]={};
        GetModuleFileNameW(module,path,MAX_PATH);
        set_paths(std::filesystem::path(path));
        const bool told=api && api->size>=8, off=told && api->size>=sizeof(Host) && api->major==1 && api->minor>=5 && api->blocked && api->blocked();
        const std::string has=told?std::to_string(api->major)+"."+std::to_string(api->minor):"unknown";
        logf("NOT STARTED: ScriptHook VI %s (interface %s, %u bytes; needed: 1.5 or a later 1.x, %u bytes). VISE 0.3.0 or newer runs Modmee too.",
             off?"has scripts switched off just now":"lacks something that Modmee needs",has.c_str(),told?unsigned(api->size):0u,unsigned(sizeof(Host)));
        last_start::g_refused_here=true;  // VISE may still start it in this same run of the game
        vise_note::say_words(off?std::wstring(L"ScriptHook VI has scripts switched off just now, so Modmee stays off and its keys do nothing.\n\n"
                                              L"Start the game again offline, in the story. Modmee also runs with VISE 0.3.0 or newer.\n\n"
                                              L"This note goes away by itself and does not come again until the next start.")
                                :L"This ScriptHook VI is not one that Modmee can use, so Modmee stays off and its keys do nothing.\n\nInstalled: plugin interface "+
                                 std::wstring(has.begin(),has.end())+L"\nNeeded: plugin interface 1.5 or a later 1.x\n\nUpdate ScriptHook VI, or install VISE 0.3.0 or "
                                 L"newer: Modmee runs with either of them.\n\nThis note goes away by itself and does not come again until the next start.");
        return -5;
    }
    bridge={};bridge.size=modmee::compat::editor_bytes;
    bridge.abi_major=1;bridge.abi_minor=1;bridge.ctx=const_cast<Host*>(api);
    bridge.log=report;bridge.query_capability=capability;
    bridge.register_tick=subscribe;bridge.unregister_tick=unsubscribe;bridge.invoke_native=invoke;
    current=api;last={};start_note::g_script_hook=true;
    vise_plugin_info_v1 info{};
    if(vise_plugin_init(&bridge,&info)!=VISE_OK){current=nullptr;return -6;}
    logf("ScriptHook VI host ABI 1.%u, editor only",unsigned(api->minor));
    return 0;
}
extern "C" __declspec(dllexport) void shvi_plugin_unload(){
    using namespace modmee::scripts;
    if(current && g_api==&bridge)vise_plugin_shutdown(&bridge);
    current=nullptr;module=nullptr;
}
