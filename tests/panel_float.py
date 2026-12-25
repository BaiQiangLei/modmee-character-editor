"""#74, Linux: F5's window belongs to the game's window (panel_float=1), and on Windows nothing of it changes.

A tiling desktop put F5 beside the game, others put it behind the game, and the desktop's own rule for its view made the loading
cover stay for ever. The shipped lines that make, place and show F5's three windows run here and every call to Windows is written
down. On Windows, whatever panel_float says, and on Linux with panel_float=0 the calls are those of 0.42.7, word for word. On Linux
with panel_float=1: owned by the game's window before it is seen, one line less high than the screen, active at once, no second and
third window, and the mouse over the view reaches the code of those two.
"""
from _steady_fixture import cut, run, src

creator = (src / "creator.inc").read_text()
plugin = (src / "plugin.cpp").read_text()
faults = []
# the three windows are made with the styles of 0.42.7
for line in (
    'HWND wnd = CreateWindowExW(WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW, cls, L"Modmee", WS_POPUP, 0, 0, 10, 10, nullptr, nullptr, hi, nullptr);',
    'g_cgw.catch_w = CreateWindowExW(WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, cls, L"Modmee body", WS_POPUP, 0, 0, 10, 10, nullptr, nullptr, hi, nullptr);',
    'g_cgw.marks_w = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, cls, L"Modmee dots", WS_POPUP, 0, 0, 10, 10, nullptr, nullptr, hi, nullptr);',
):
    if creator.count(line) != 1:
        faults.append("another window style than in 0.42.7: " + line[:60])
if creator.count("CreateWindowExW(") != 3:
    faults.append("F5 has another number of windows than three")
place = cut(creator, "        if (moved) {\n            g_ccw.W = W;", "        if (fg == game) {  // open and the game")
below = cut(creator, "        const int gw = cc_lay().hx1, gh = cr.bottom;", "    if (pace)\n        CloseHandle(pace);")
below = below[:below.rindex("    }")]
inc = src / "panel_float.inc"
if inc.exists():
    text = inc.read_text()
    float_code = cut(text, "constexpr uint32_t PF_EMPTY", "// F5's point p") + "void pf_free() { ++freed, g_pf = PanelFloat{}; }\n" + cut(text, "// F5 comes up, or the game's window moved", "void pf_no_dots()")
    float_code += (src / "panel_float_view.inc").read_text()
    if "bool panel_float = false;" not in plugin or 'MEND_0430_KEYS' not in plugin or '"panel_float"' not in plugin:
        faults.append("panel_float is not a switch that is off")
else:
    faults.append("nothing in F5 knows a Linux desktop that places windows by itself")
    float_code = "struct { bool on = false; } g_pf;\nbool pf_view(HWND, UINT, WPARAM, LPARAM, LRESULT&) { return false; }\n"
program = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
using namespace std::string_literals;
struct Wnd { const char* name; Wnd* owner; }; using HWND = Wnd*; using UINT = unsigned; using WPARAM = uintptr_t; using LPARAM = intptr_t; using LRESULT = intptr_t; using LONG_PTR = intptr_t;
using BOOL = int; using DWORD = uint32_t; using HDC = void*; using HBITMAP = void*; using HGDIOBJ = void*;
struct POINT { long x, y; }; struct RECT { long left, top, right, bottom; };
#define LOWORD(v) static_cast<uint16_t>(v)
#define HIWORD(v) static_cast<uint16_t>(static_cast<uint32_t>(v) >> 16)
Wnd window[] = {{"F5", nullptr}, {"mouse", nullptr}, {"dots", nullptr}, {"game", nullptr}, {"game 2", nullptr}, {"topmost", nullptr}};
const HWND HWND_TOPMOST = &window[5];
constexpr UINT SWP_NOACTIVATE = 0x10, SWP_SHOWWINDOW = 0x40, GW_OWNER = 4;
constexpr int GWLP_HWNDPARENT = -8;
constexpr UINT WM_SETCURSOR = 0x20, WM_MOUSEMOVE = 0x200, WM_LBUTTONDOWN = 0x201, WM_LBUTTONUP = 0x202, WM_RBUTTONDOWN = 0x204, WM_RBUTTONUP = 0x205, WM_MBUTTONDOWN = 0x207, WM_MOUSEWHEEL = 0x20A, WM_CAPTURECHANGED = 0x215, WM_KEYDOWN = 0x100;
std::vector<std::string> calls;
std::string log_line;
int freed = 0, presents = 0, paints = 0;
bool on_wine = false, refuses = false;
const char* pp_wine() { return on_wine ? "9.0" : nullptr; }
BOOL SetWindowPos(HWND w, HWND after, int x, int y, int cx, int cy, UINT flags)
{
    char t[160];
    snprintf(t, sizeof t, "%s after %s at %d,%d %dx%d%s%s", w->name, after->name, x, y, cx, cy, flags & SWP_NOACTIVATE ? " passive" : "", flags & SWP_SHOWWINDOW ? " shown" : "");
    if (flags & ~(SWP_NOACTIVATE | SWP_SHOWWINDOW)) strcat(t, " and more");
    calls.push_back(t);
    return 1;
}
LONG_PTR SetWindowLongPtrW(HWND w, int what, LONG_PTR to)
{
    HWND o = reinterpret_cast<HWND>(to);
    calls.push_back(w->name + " belongs to "s + (o ? o->name : "nobody") + (what == GWLP_HWNDPARENT ? "" : "?"));
    if (!refuses) w->owner = o;
    return 0;
}
HWND GetWindow(HWND w, UINT) { return w->owner; }
DWORD GetEnvironmentVariableA(const char* name, char* to, DWORD n) { snprintf(to, n, "%s", !strcmp(name, "XDG_CURRENT_DESKTOP") ? "sway" : "wayland-1"); return 1; }
void logf(const char* form, ...) { char t[400]; va_list a; va_start(a, form); vsnprintf(t, sizeof t, form, a); va_end(a); log_line = t; }
struct { bool panel_float = false; } g_cfg;
struct CcView { uint64_t import_id = 0; bool open = true; };
struct { CcView v; int W = 0, H = 0; bool dirty = false; } g_ccw;
struct CgWin { HWND catch_w = &window[1], marks_w = &window[2]; int W = 0, H = 0, GW = 0, GH = 0, drag = -1; bool dirty = false, shown = false, orbit = false; } g_cgw;
struct { void* bits = nullptr; int W = 0, H = 0; } g_su;
constexpr bool CC_GRAB = true;
struct { int hx1 = 1500; } lay;
auto& cc_lay() { return lay; }
void cg_paint() { ++paints; }
void cg_hide() { g_cgw.shown = false; }
bool su_present(HWND, int, int, int, bool, int = 0) { ++presents; return true; }
HWND captured = nullptr;
HWND GetCapture() { return captured; }
POINT mouse{};
BOOL GetCursorPos(POINT* p) { *p = mouse; return 1; }
BOOL ScreenToClient(HWND, POINT*) { return 1; }
LRESULT cg_catch(HWND h, UINT m, WPARAM, LPARAM) { calls.push_back("the view's code hears "s + std::to_string(m) + " of " + h->name); return 7; }
""" + float_code + r"""
struct Shown { bool shown = false; int lw = 0, lh = 0, lx = 0, ly = 0; } s;
void turn(HWND wnd, HWND game, int x, int y, int W, int H)  // the thread's loop, once
{
    bool& shown = s.shown; int &lw = s.lw, &lh = s.lh, &lx = s.lx, &ly = s.ly;
    const CcView v = g_ccw.v; const RECT cr{0, 0, W, H}; const POINT o{x, y}; const int alpha = 255;
    const bool moved = !shown || W != lw || H != lh || x != lx || y != ly;
""" + place + below + r"""
}
int wrong = 0;
void must(const char* what, std::vector<std::string> want)
{
    if (calls != want) {
        ++wrong;
        printf("FAILED: %s, panel_float=%d, %s:\n", on_wine ? "Linux" : "Windows", g_cfg.panel_float, what);
        for (size_t i = 0; i < std::max(calls.size(), want.size()); ++i)
            printf("    %-70s%s\n", i < calls.size() ? calls[i].c_str() : "(nothing)", i < want.size() ? want[i].c_str() : "(nothing)");
    }
    calls.clear();
}
void check(bool ok, const char* what) { if (!ok) ++wrong, printf("FAILED: %s\n", what); }
int main(int argc, char** argv)
{
    on_wine = strchr(argv[1], 'w'), g_cfg.panel_float = strchr(argv[1], '1');
    const HWND wnd = &window[0], game = &window[3], other = &window[4];
    const bool on = on_wine && g_cfg.panel_float;
    const auto old_way = [](const char* at, const char* size, const char* view) {
        return std::vector<std::string>{"F5 after topmost at "s + at + " " + size + " passive shown", "dots after F5 at "s + at + " " + view + " passive shown", "mouse after dots at "s + at + " " + view + " passive shown"};
    };
    turn(wnd, game, 0, 0, 1920, 1080);
    must("F5 comes up", on ? std::vector<std::string>{"F5 belongs to game", "F5 after topmost at 0,0 1920x1079 shown"} : old_way("0,0", "1920x1080", "1500x1080"));
    check(g_cgw.shown && g_cgw.W == 1500 && g_cgw.H == 1080 && paints == 1, "the view's dots are not painted once");
    check(presents == on, "the dots reach the screen with F5's own picture only where they have no window");
    check(on == log_line.starts_with("F5: its window belongs to the game's window (panel_float=1, #74, not tried in the game yet): taken, 1920 x 1080, Wine 9.0, desktop \"sway\", Wayland"), "the log says it once, and only then");
    log_line.clear();
    turn(wnd, game, 0, 0, 1920, 1080);
    must("nothing moved", {});
    turn(wnd, game, 40, 30, 1280, 720);
    must("the game's window was moved", on ? std::vector<std::string>{"F5 after topmost at 40,30 1280x719 shown"} : old_way("40,30", "1280x720", "1500x720"));
    check(log_line.empty(), "the log says it again for the same window of the game");
    s = {};
    turn(wnd, other, 40, 30, 1280, 720);  // the game has another window now
    must("another window of the game", on ? std::vector<std::string>{"F5 belongs to game 2", "F5 after topmost at 40,30 1280x719 shown"} : old_way("40,30", "1280x720", "1500x720"));
    g_ccw.v.import_id = 3;
    turn(wnd, other, 40, 30, 1280, 720);
    must("the import page has no view", {});
    g_ccw.v.import_id = 0, g_cgw.shown = true;
#if FLOAT
    // the mouse: F5's own picture is empty from 100 to 200, a list left of it, a bar right of it
    std::vector<uint32_t> pic(300 * 40, 0xFF202020);
    for (int y = 0; y < 40; ++y) for (int x = 100; x < 200; ++x) pic[y * 300 + x] = 0;
    g_su = {pic.data(), 300, 40}, g_cgw.W = 280, g_cgw.H = 40;
    const auto at = [](int x, int y) { return static_cast<LPARAM>(static_cast<uint32_t>(y & 0xFFFF) << 16 | (x & 0xFFFF)); };
    const auto hears = [&](const char* what, UINT m, int x, int y, bool view, bool taken) {
        LRESULT r = 0;
        mouse = {x, y};
        const bool t = pf_view(wnd, m, 0, m == WM_SETCURSOR ? 1 : at(x, y), r);
        check(t == (taken && on) && r == (t ? 7 : 0), what);
        must(what, view && on ? std::vector<std::string>{"the view's code hears "s + std::to_string(m) + " of F5"} : std::vector<std::string>{});
    };
    for (const UINT m : {WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_MBUTTONDOWN, WM_MOUSEMOVE, WM_SETCURSOR}) {
        hears("the mouse over the view", m, 150, 20, true, true);
        hears("the mouse over the list", m, 50, 20, false, false);
        hears("the mouse over the bar", m, 230, 20, false, false);
        hears("the mouse right of the view", m, 290, 20, false, false);
        hears("the mouse outside", m, 150, 60, false, false);
    }
    hears("a key", WM_KEYDOWN, 150, 20, false, false);
    hears("the wheel (F5 sends it to the view itself)", WM_MOUSEWHEEL, 150, 20, false, false);
    captured = wnd;
    hears("a slider is held and the mouse is over the view", WM_MOUSEMOVE, 150, 20, false, false);
    g_cgw.orbit = true;
    hears("the view is held and the mouse is over the list", WM_MOUSEMOVE, 50, 20, true, true);
    hears("the view is let go over the list", WM_LBUTTONUP, 50, 20, true, true);
    hears("somebody else takes the mouse", WM_CAPTURECHANGED, 0, 0, true, false);
    g_cgw.orbit = false, captured = nullptr;
    hears("the mouse was not held", WM_CAPTURECHANGED, 0, 0, false, false);
    g_cgw.shown = false;
    hears("there is no view", WM_LBUTTONDOWN, 150, 20, false, false);
    if (on) {  // switched off while F5 is up: the next time it comes up everything is as it was
        g_cfg.panel_float = false, s = {}, g_cgw.shown = false;
        turn(wnd, other, 0, 0, 1920, 1080);
        auto want = old_way("0,0", "1920x1080", "1500x1080");
        want.insert(want.begin(), "F5 belongs to nobody");
        must("panel_float was switched off", want);
        check(freed == 1 && !g_pf.on, "what it held is not given back");
        g_cfg.panel_float = refuses = true, s = {}, log_line.clear();
        turn(wnd, other, 0, 0, 1920, 1080);
        calls.clear();
        check(log_line.find("): REFUSED, ") != std::string::npos, "the log does not say that it was refused");
    }
#endif
    if (!wrong) printf("PASS %s, panel_float=%s: %s\n", on_wine ? "Linux" : "Windows", strchr(argv[1], '1') ? "1" : "0", on ? "one window that belongs to the game's" : "every call as in 0.42.7");
    return wrong != 0;
}
"""
run({"float": ("#define FLOAT " + str(int(inc.exists())) + "\n" + program, [("0",), ("1",), ("w0",), ("w1",)])})
assert not faults, "; ".join(faults)
