"""What the menu of F5 hands to Windows (panel_dirty).

The menu is a window as large as the game's. The shipped loop of its thread, the shipped hand-over and the shipped rules
for "draw again" run against a simulated window: every call that gives Windows a picture is carried out on a picture of
our own, so after each step the window must show exactly what was drawn. Counted: pictures drawn, points drawn and points
handed over, while the menu comes up, a row lights up, the list moves, the curtain stands, RESET is armed, and while
nothing changes at all.

All of it runs a second time with panel_plain=1 (#30, 0.42.5): the way F5 was shown until 0.25.4, for Linux players who cannot
see it. There the window has one colour that is not there, and the simulated one keeps Windows' rule that a window goes one of
the two ways until its layered style was off for a moment.

And on Wine (#74, 0.42.8), whose window differs in one rule: how see-through all of it is goes only into the part that is handed
over with it. With panel_float=1 the window is one line less high, no point of it is empty, and it shows the body's dots itself.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
creator = (src / "creator.inc").read_text()
shop = (src / "shopui.inc").read_text()
panel = (src / "core/panel.hpp").read_text()
NEW = "struct SuShown {" in shop


def between(text, start, end, last=False):
    a = text.index(start)
    b = text.index(end, a)
    return text[a:b + (len(end) if last else 0)]


presentation = between(panel, "struct Presentation {", "\n};", True)
anim = between(shop, "struct SuAnim {", "} g_sua;", True) + "\nbool g_su_still = false;\n"
if NEW:
    anim += between(shop, "constexpr double SU_STEP_MS", "// Wait for the next picture")
    anim += between(shop, "void su_again_at(ULONGLONG t)", "\n}", True) + "\n"
spin = between(shop, "int su_spin_phase()", "\n}" if NEW else "\n", True) + "\n"
present = between(shop, "struct SuShown {" if NEW else "// put the bitmap on the window", "// the same picture as a PNG" if "// the same picture as a PNG" in shop else "bool su_save_png(")
present = present[:present.rindex("}\n") + 2]
if (src / "panel_plain.inc").exists():  # (read in here: a window and a drawing surface are numbers in this test)
    line = next(l for l in present.splitlines() if l.startswith('#include "panel_plain.inc"'))
    present = present.replace(line, (src / "panel_plain.inc").read_text().replace("GetDC(wnd) : nullptr", "GetDC(wnd) : 0"))
FLOAT = (src / "panel_float.inc").exists()
if FLOAT:
    line = next(l for l in present.splitlines() if l.startswith('#include "panel_float.inc"'))
    floating = (src / "panel_float.inc").read_text().replace("HDC mem = nullptr;", "HDC mem = 0;")
    # (where the window is put, and that it belongs to the game's: tests/panel_float.py)
    placed = between(floating, "bool pf_place(HWND wnd,", "\n}\n", True)
    floating = floating.replace(placed, "bool pf_place(HWND, HWND, int, int, int, int) { g_pf.on = g_cfg.panel_float && g_wine; g_pf.fresh = g_pf.on; return g_pf.on; }\n")
    present = present.replace(line, "const char* pp_wine();\n" + floating)
# the curtain and RESET: what they ask for (their pictures are drawn by the stand-in below)
curtain = between(shop, "        const double tn = su_motion_ms();\n        const float dt = g_sua.curtain_t" if NEW else
                  "        const ULONGLONG tn = GetTickCount64();\n        const float dt = g_sua.curtain_t", "            const float ca = ") + "        }\n"
reset = between(shop, "        if (armed) {  // (drawn again when" if NEW else "        if (armed)\n            g_sua.busy = true;", "        }\n" if NEW else ";", True)
# the thread's loop, from the fade to the end of a drawn picture
loop = between(creator, "        static ULONGLONG fade_t0 = 0;", "        if (fg == game) {  // open and the game")
loop += between(creator, "        if (g_sua.again &&" if NEW else "        if (frame.due(v.ver,", "            if (!presented) {")
tail = between(creator, "            if (g_sua.busy)  // the list" if not NEW else "            if (!g_sua.busy && !g_sua.covered", "                // (review: not while a slider")
loop += tail + "                ++rehovers;\n            }\n        }\n"
if NEW:
    loop += between(creator, "        else if (g_cfg.panel_dirty && frame.ready && alpha", "        if (!frame.ready) continue;")
wait = between(creator, "        if (!moving || !shown ||" if NEW else "        MsgWaitForMultipleObjects(0, nullptr", "        MSG m;")
slid = between(creator, "void cc_slid(CcWin& w)", "\n}", True) if NEW else "void cc_slid(CcWin& w) { w.dirty = true; }"

code = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <string>
#include <vector>
''' + ('#include "core/last_picture.hpp"\n' if NEW else "") + r'''
using ULONGLONG = uint64_t;
using LONGLONG = int64_t;
using BYTE = uint8_t;
using BOOL = int;
using HWND = int;
using HDC = int;
using HANDLE = int;
struct LARGE_INTEGER { LONGLONG QuadPart; };
struct POINT { long x, y; };
struct SIZE { long cx, cy; };
struct RECT { long left, top, right, bottom; };
struct BLENDFUNCTION { BYTE op, flags, SourceConstantAlpha, format; };
struct UPDATELAYEREDWINDOWINFO { uint32_t cbSize; HDC hdcDst; const POINT* pptDst; const SIZE* psize; HDC hdcSrc; const POINT* pptSrc; uint32_t crKey; const BLENDFUNCTION* pblend; uint32_t dwFlags; const RECT* prcDirty; };
constexpr int AC_SRC_OVER = 0, AC_SRC_ALPHA = 1, ULW_ALPHA = 2, HWND_TOPMOST = -1, SWP_NOACTIVATE = 16, SWP_SHOWWINDOW = 64;
constexpr bool FALSE = false;
constexpr int LWA_COLORKEY = 1, LWA_ALPHA = 2, GWL_EXSTYLE = -20, BI_RGB = 0, DIB_RGB_COLORS = 0;
constexpr long WS_EX_LAYERED = 0x80000;
struct BITMAPINFO { struct { uint32_t biSize; int biWidth, biHeight; uint16_t biPlanes, biBitCount; uint32_t biCompression; } bmiHeader; };
using HMODULE = const wchar_t*;
const char* g_wine = nullptr;
const char* wine_version() { return g_wine; }
HMODULE GetModuleHandleW(const wchar_t* n) { return n; }
void* GetProcAddress(HMODULE, const char*) { return g_wine ? reinterpret_cast<void*>(&wine_version) : nullptr; }
#define nullptr_dc 0
double now_ms = 1000;
ULONGLONG GetTickCount64() { return static_cast<ULONGLONG>(std::floor(std::floor(now_ms / 15.625) * 15.625)); }
int QueryPerformanceFrequency(LARGE_INTEGER* f) { f->QuadPart = 10000000; return 1; }
int QueryPerformanceCounter(LARGE_INTEGER* t) { t->QuadPart = static_cast<LONGLONG>(now_ms * 10000); return 1; }
struct { bool smooth_motion = true, panel_dirty = true, panel_plain = false, panel_float = false; } g_cfg;
std::string said;
void logf(const char* f, ...)
{
    char b[600];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    said += b;
}
int wrong = 0;
void check(bool ok, const std::string& what) { if (!ok) ++wrong, printf("FAILED: %s\n", what.c_str()); }

// ---- the picture being drawn, and the window as Windows shows it
int W = 1920, H = 1080, x = 0, y = 0;
struct { HDC mem = 5; void* bits = nullptr; int W = 0, H = 0; } g_su;
std::vector<uint32_t> bitmap, screen;
std::vector<BYTE> strength;  // Wine: how much of each point is shown, as handed over with it. On Windows it is one number for the whole window
bool in_full() { return std::all_of(strength.begin(), strength.end(), [](BYTE a) { return a == 255; }); }
// bitmaps and the surfaces they are selected into, for panel_float's own picture
struct Dib { int w = 0, h = 0; std::vector<uint32_t> p; };
using HBITMAP = Dib*;
using HGDIOBJ = Dib*;
std::vector<Dib*> dc_has(100);
int surfaces = 0, bitmaps = 0;
constexpr int SRCCOPY = 0;
HDC CreateCompatibleDC(const void*) { static int next = 10; ++surfaces; return next++; }
void DeleteDC(HDC) { --surfaces; }
HGDIOBJ SelectObject(HDC dc, HGDIOBJ b) { std::swap(dc_has.at(dc), b); return b; }
void DeleteObject(Dib* b) { if (b) --bitmaps; delete b; }
HBITMAP CreateDIBSection(const void*, const BITMAPINFO* bi, uint32_t, void** bits, const void*, uint32_t)
{
    assert(bi->bmiHeader.biHeight < 0 && bi->bmiHeader.biBitCount == 32);
    ++bitmaps;
    auto* b = new Dib{bi->bmiHeader.biWidth, -bi->bmiHeader.biHeight, {}};
    b->p.resize(static_cast<size_t>(b->w) * b->h);
    *bits = b->p.data();
    return b;
}
void BitBlt(HDC to, int, int, int, int, HDC from, int, int, int) { dc_has.at(to)->p = dc_has.at(from)->p; }
int screen_alpha = -1, screen_x = 0, screen_y = 0;
bool refuse_part = false, refuse_alpha = false, deaf_alpha = false, refuse_all = false;
uint64_t handed = 0, painted_points = 0;
int calls_whole = 0, calls_part = 0, calls_alpha = 0, drawn = 0, rehovers = 0;
// 0 neither way yet, 1 every point its own (UpdateLayeredWindow), 2 one colour that is not there (SetLayeredWindowAttributes)
int way = 0, mixed = 0;
long style = WS_EX_LAYERED;
long GetWindowLongPtrW(HWND, int at) { assert(at == GWL_EXSTYLE); return style; }
void SetWindowLongPtrW(HWND, int, long to)
{
    if (!(to & WS_EX_LAYERED)) way = 0, screen.assign(screen.size(), 0);  // (what it had to show is gone)
    style = to;
}
BOOL SetLayeredWindowAttributes(HWND, uint32_t key, BYTE alpha, uint32_t what)
{
    assert(key == 0x010001 && what == (LWA_COLORKEY | LWA_ALPHA));
    if (way == 1 || !(style & WS_EX_LAYERED)) return ++mixed, 0;
    way = 2, ++calls_alpha, screen_alpha = alpha;
    return 1;
}
int SetDIBitsToDevice(HDC, int px, int py, uint32_t w, uint32_t h, int sx, int sy, uint32_t from, uint32_t lines, const void* bits, const BITMAPINFO* bi, uint32_t)
{
    if (refuse_all) return 0;
    if (way != 2) return ++mixed, 0;
    assert(!sx && !sy && !from && lines == h && bi->bmiHeader.biWidth == int(w) && bi->bmiHeader.biHeight == -int(h) && bi->bmiHeader.biBitCount == 32);
    assert(px >= 0 && py >= 0 && px + int(w) <= W && py + int(h) <= H && w && h);
    if (screen.size() != bitmap.size()) screen.assign(bitmap.size(), 0);
    for (uint32_t row = 0; row < h; ++row)
        std::copy_n(static_cast<const uint32_t*>(bits) + size_t(row) * w, w, screen.data() + size_t(py + row) * W + px);
    screen_x = x, screen_y = y;  // (it stands where SetWindowPos put it)
    ++(int(w) == W && int(h) == H ? calls_whole : calls_part), handed += uint64_t(w) * h;
    return int(h);
}
HDC GetDC(HWND) { return 7; }
void ReleaseDC(HWND, HDC) {}
void GdiFlush() {}
BOOL UpdateLayeredWindow(HWND, HDC, const POINT* dst, const SIZE* size, HDC mem, const POINT*, uint32_t, const BLENDFUNCTION* bf, uint32_t)
{
    if (!mem) {  // only how see-through it is
        if (way == 2) return ++mixed, 0;
        ++calls_alpha;
        if (refuse_alpha) return 0;
        if (!deaf_alpha) screen_alpha = bf->SourceConstantAlpha;
        if (!deaf_alpha && !g_wine) strength.assign(strength.size(), bf->SourceConstantAlpha);  // (Wine says yes and nothing changes)
        return 1;
    }
    if (refuse_all) return 0;
    if (way == 2) return ++mixed, 0;
    way = 1, ++calls_whole, handed += static_cast<uint64_t>(size->cx) * size->cy;
    screen = bitmap, screen_alpha = bf->SourceConstantAlpha, screen_x = dst->x, screen_y = dst->y;
    strength.assign(screen.size(), bf->SourceConstantAlpha);
    return 1;
}
BOOL UpdateLayeredWindowIndirect(HWND, const UPDATELAYEREDWINDOWINFO* u)
{
    if (way == 2) return ++mixed, 0;
    if (refuse_part || refuse_all) return 0;
    if (g_cfg.panel_float && u->hdcSrc != g_su.mem) {  // panel_float's own picture, one line less high
        const Dib& from = *dc_has.at(u->hdcSrc);
        assert(u->cbSize == sizeof *u && u->psize->cx == W && u->psize->cy == H - 1 && from.w == W && from.h == H);
        const RECT r = u->prcDirty ? *u->prcDirty : RECT{0, 0, W, H - 1};
        assert(r.left >= 0 && r.top >= 0 && r.right <= W && r.bottom <= H - 1 && r.left < r.right && r.top < r.bottom);
        way = 1;
        if (!u->prcDirty) screen.assign(from.p.size(), 0), strength.assign(from.p.size(), 255);
        for (long y = r.top; y < r.bottom; ++y) {
            std::copy_n(from.p.data() + y * W + r.left, r.right - r.left, screen.data() + y * W + r.left);
            std::fill_n(strength.data() + y * W + r.left, r.right - r.left, u->pblend->SourceConstantAlpha);
        }
        screen_alpha = u->pblend->SourceConstantAlpha, screen_x = u->pptDst->x, screen_y = u->pptDst->y;
        ++(u->prcDirty ? calls_part : calls_whole), handed += static_cast<uint64_t>(r.right - r.left) * (r.bottom - r.top);
        return 1;
    }
    assert(u->cbSize == sizeof *u && u->psize->cx == W && u->psize->cy == H && screen.size() == bitmap.size());
    const RECT r = *u->prcDirty;
    assert(r.left >= 0 && r.top >= 0 && r.right <= W && r.bottom <= H && r.left < r.right && r.top < r.bottom);
    for (long y = r.top; y < r.bottom; ++y)
        std::copy_n(bitmap.data() + y * W + r.left, r.right - r.left, screen.data() + y * W + r.left),
            std::fill_n(strength.data() + y * W + r.left, r.right - r.left, u->pblend->SourceConstantAlpha);
    if (!g_wine) strength.assign(strength.size(), u->pblend->SourceConstantAlpha);
    screen_alpha = u->pblend->SourceConstantAlpha, screen_x = u->pptDst->x, screen_y = u->pptDst->y;
    ++calls_part, handed += static_cast<uint64_t>(r.right - r.left) * (r.bottom - r.top);
    return 1;
}
struct CcView { uint32_t ver = 1; int load = 0, load_slot = 0, load_ms = 0; uint32_t load_key = 0; std::string load_who, load_how; int text = 0; } g_view;
struct CcWin { int W = 0, H = 0, scroll = 0, hover_row = -1; bool dirty = true, slid = false, rehover = false, interactive = false; ULONGLONG reset_arm = 0; } g_ccw;
''' + slid + "\n" + anim + "\n" + spin + presentation + r'''
struct { std::atomic<float> panel_ratio{0}; } g_ccui;
constexpr int PANEL = 741;  // the left part with its soft edge, at 1080 points
int su_list_cols(int w) { return std::min(PANEL, w); }
''' + present + r'''
void box(int x0, int y0, int x1, int y1, uint32_t colour, int cols)
{
    for (int y = std::max(0, y0); y < std::min(H, y1); ++y)
        for (int x = std::max(0, x0); x < std::min({W, x1, cols}); ++x)
            bitmap[static_cast<size_t>(y) * W + x] = colour;
}
// The menu in short: the list (rows of 58 points, one lit), the note, the buttons on the right, the curtain with its spinner,
// RESET. What it asks for next is the shipped code's word.
bool su_render(const CcView& v, CcWin& w, int, int, int cols = 0)
{
    if (!cols) cols = W;
    ++drawn, painted_points += static_cast<uint64_t>(cols) * H;
    if (static_cast<int>(bitmap.size()) != W * H) bitmap.assign(W * H, 0);
    g_su.W = W, g_su.H = H, g_su.bits = bitmap.data();
''' + ("    g_sua.over = g_sua.covered = false, g_sua.again = 0;\n" if NEW else "") + r'''
    g_sua.busy = false;
    box(0, 0, W, H, 0, cols);  // (Clear)
    if (std::fabs(static_cast<float>(w.scroll) - g_sua.scroll) >= 0.5f)
        g_sua.scroll += (static_cast<float>(w.scroll) - g_sua.scroll) * 0.3f, g_sua.busy = true;
    else
        g_sua.scroll = static_cast<float>(w.scroll);
    const int at = static_cast<int>(g_sua.scroll);
    for (int i = at / 58; i * 58 - at < H - 300; ++i)
        box(20, 140 + i * 58 - at, 700, 140 + i * 58 - at + 54, i == w.hover_row ? 0xff705030u : 0xff202028u + static_cast<uint32_t>(i % 200), cols);
    box(20, H - 100, 700, H - 60, 0xff000000u + static_cast<uint32_t>(v.text), cols);
    box(W - 400, H - 90, W - 40, H - 40, 0xff334455u, cols);
    box(PANEL - 27, 0, PANEL - 10, H, 0x90402010u, cols), box(PANEL - 10, 0, PANEL, H, 0x30101010u, cols);  // (the panel's soft edge)
    box(4, 4, 8, 8, 0xff010001u, cols);  // (a point of the very colour that is not there in the old way)
    {
''' + curtain + r'''
        if (g_sua.curtain > 0) {
            box(PANEL - 27, 0, W, H, 0xff000000u + static_cast<uint32_t>(g_sua.curtain * 200), cols);
            if (v.load > 0) box(1300 + su_spin_phase() * 12, 500, 1310 + su_spin_phase() * 12, 510, 0xffd0a040u, cols);
        }
    }
    const bool armed = w.reset_arm && GetTickCount64() < w.reset_arm + 4000;
    {
''' + reset + r'''
    }
    if (armed) box(W - 400, H - 90, W - 300, H - 40, 0xffff3344u, cols);
    now_ms += 1.0 + 3.0 * cols / W;  // (what drawing takes)
    return true;
}
void SetWindowPos(HWND, int, int, int, int, int, int) {}
// ---- the thread
const HWND wnd = 3, game = 4;
const HANDLE pace = 9;
Presentation frame;
bool shown = false, moving = false;
int lw = 0, lh = 0, lx = 0, ly = 0;
double painted = 0, pause = 0;  // (named rest below: C has a function called so)
constexpr int QS_ALLINPUT = 0;
bool input = false;  // a message is there already: no wait
void MsgWaitForMultipleObjects(int, const HANDLE*, bool, int ms, int) { if (!input) now_ms += ms; input = false; }
bool su_pace(HANDLE, double ms) { if (!input) now_ms += std::clamp(ms, 0.5, 15.0); input = false; return true; }
struct { struct { bool open = true; uint32_t ver = 1; } v; } g_open;
void turn()
{
    #define g_ccw g_open
''' + wait + r'''
    #undef g_ccw
    const CcView& v = g_view;
    const bool moved = !shown || W != lw || H != lh || x != lx || y != ly;
    for (bool once = true; once; once = false) {
''' + loop + r'''
    }
}
std::vector<uint32_t> dots;  // the body's dots, as they were painted for their own window (panel_float)
int dots_w = 0, dots_h = 0;
void same(const char* where)
{
    if (!frame.ready) return;  // (a refused picture comes a little later)
    bool right = screen_x == x && screen_y == y && screen.size() == bitmap.size();
    if (right && g_cfg.panel_float)
        for (size_t i = 0; i < bitmap.size() - static_cast<size_t>(W); ++i) {  // an empty point is black at 1 of 255, a dot 175 of 255 solid under F5's own points
            const uint32_t p = bitmap[i], a = p >> 24, dot = i / W < size_t(dots_h) && i % W < size_t(dots_w) ? dots[i / W * dots_w + i % W] : 0x010001u;
            uint32_t want = a ? p : 0x01000000u;
            if (dot != 0x010001u && a < 255) {
                const double left = (255 - a) / 255.;
                want = static_cast<uint32_t>(std::lround(a + 175 * left)) << 24;
                for (int s = 0; s < 24; s += 8) want |= static_cast<uint32_t>(std::min(255l, std::lround((p >> s & 255) + (dot >> s & 255) * 175 / 255. * left))) << s;
            }
            for (int s = 0; s < 32; s += 8) right &= std::abs(int(screen[i] >> s & 255) - int(want >> s & 255)) <= (dot == 0x010001u ? 0 : 1);
            if (!right) { printf("  point %zu,%zu: %08x, not %08x\n", i % W, i / W, screen[i], want); break; }
        }
    else if (right && !g_cfg.panel_plain) right = screen == bitmap;
    else if (right)
        for (size_t i = 0; i < bitmap.size(); ++i) {  // faint points: the colour that is not there; all others solid
            const uint32_t p = bitmap[i], rgb = p & 0xffffff, want = (p >> 24) < 96 ? 0x010001u : rgb == 0x010001u ? 0x010101u : rgb;
            if (screen[i] != want) { right = false; break; }
        }
    check(right, std::string("the window shows what was drawn: ") + where);
}
struct Count { int drawn; uint64_t painted, handed; double ms; };
template <class F>
Count run(const char* what, double ms, F each)
{
    drawn = 0, painted_points = 0, handed = 0, calls_whole = calls_part = calls_alpha = 0;
    const double from = now_ms;
    for (int i = 0; now_ms - from < ms; ++i) {
        each(i, now_ms - from);
        turn();
        same(what);
    }
    printf("  %-46s %4d pictures drawn, %6.1f million points drawn, %6.2f million handed over (%d whole, %d in part, %d fade steps)\n", what, drawn, painted_points / 1e6, handed / 1e6,
           calls_whole, calls_part, calls_alpha);
    return {drawn, painted_points, handed, now_ms - from};
}
void settle() { for (int i = 0; i < 120; ++i) turn(); }
int main(int argc, char** argv)
{
    const std::string way_name = argc > 1 ? argv[1] : "";
    const bool plain = g_cfg.panel_plain = way_name == "plain", floating = g_cfg.panel_float = way_name == "float", windows = way_name == "windows";
    puts(plain ? "panel_plain=1, the way of 0.25.4 (#30):" : floating ? "panel_float=1 on Wine (#74):" : windows ? "the usual way on Windows:" : "the usual way on Wine:");
    g_wine = plain || windows ? nullptr : "11.0";
    const double whole = 1920.0 * 1080;
    const auto none = [](int, double) {};
    Count c = run("the menu comes up (0.3 s)", 300, none);
    check(screen_alpha == 255 && in_full(), "after 0.3 s it stands there in full");
    check(windows ? said.empty() : plain ? said.find("panel_plain=1") != said.npos && said.find("Wine") == said.npos : said.find("Wine 11.0. If F5 opens and cannot be seen there, write panel_plain=1") != said.npos,
          "modmee.log says which way it goes, and on Wine what to try");
    check(windows ? calls_alpha >= 5 : plain || !calls_alpha, "on Windows it gets less see-through step by step, on Wine it is there at once (" + std::to_string(calls_alpha) + " steps)");
    check(c.handed <= 2 * whole && c.drawn <= 2, "coming up is one picture that gets less see-through, not a new one in every step (" + std::to_string(c.drawn) + " drawn)");
    settle();
    c = run("nothing changes (5 s)", 5000, none);
    check(c.drawn == 0 && c.handed == 0, "nothing changes: nothing is drawn");
    c = run("the same rows come again (5 times)", 1000, [](int i, double) { if (i % 12 == 0 && i < 60) ++g_view.ver; });
    check(c.handed == 0, "a picture like the last one is not handed over (" + std::to_string(c.handed) + " points were)");
    c = run("the mouse goes over 20 rows (1 s)", 1000, [](int i, double) {
        if (i % 3 == 0 && i < 60) { g_ccw.hover_row = i / 3 % 12; cc_slid(g_ccw); input = true; } });
    check(c.handed < (1 + 20 * 0.06) * whole, "a row that lights up hands over its row, not the whole window (" + std::to_string(c.handed / 1000000) + " million points for 20 rows)");
    check(c.painted < 20 * 0.42 * whole, "and only the list is drawn for it");
    g_ccw.hover_row = -1;
    c = run("the wheel moves the list 10 times (2 s)", 2000, [](int i, double t) {
        static int turns = 0;
        if (i == 0) turns = 0;
        if (t >= turns * 200.0 && turns < 10) { ++turns; g_ccw.scroll += 174; cc_slid(g_ccw); input = true; } });
    check(c.handed / std::max(1, c.drawn) < 0.40 * whole, "a moving list hands over the list, not the window");
    check(c.painted / std::max(1, c.drawn) < 0.42 * whole, "and nothing right of it is drawn");
    settle();
    g_view.load = 1, ++g_view.ver;
    c = run("the curtain stands (3 s)", 3000, none);
    check(c.drawn <= 34, "the curtain stands: a picture for each step of its spinner, not as many as there can be (" + std::to_string(c.drawn) + " in 3 s)");
    check(c.handed < 2 * whole, "and only the spinner is handed over (" + std::to_string(c.handed / 1000000) + " million points)");
    check(rehovers <= 12, "no made-up mouse movement under the curtain");
    const int r0 = rehovers;
    g_view.load = 0, ++g_view.ver;
    c = run("it lifts (0.4 s)", 400, none);
    check(g_sua.curtain == 0 && c.drawn >= 8, "it lifts in many small steps");
    check(rehovers == r0 + 1, "and then the row under the mouse is lit once");
    settle();
    g_ccw.reset_arm = GetTickCount64(), g_ccw.dirty = true;
    c = run("RESET waits for its second press (5 s)", 5000, none);
    check(c.drawn == 2, "RESET is drawn when it is pressed and when its time is up (" + std::to_string(c.drawn) + ")");
    g_ccw.reset_arm = 0;
    // the window moves, changes its size, is hidden and comes again
    x = 100, y = 50;
    run("the game's window is moved", 100, none);
    W = 1600, H = 900;
    run("and gets another size", 100, none);
    check(static_cast<int>(screen.size()) == W * H, "the window has the new size");
    W = 1920, H = 1080, x = y = 0;
    settle();
    shown = false;
''' + ("    g_sush.pic.forget();\n" if NEW else "") + r'''
    screen.assign(static_cast<size_t>(W) * H, 0x12345678u);  // (whatever Windows kept of a hidden window)
    c = run("it is hidden and comes again", 300, none);
    check(screen_alpha == 255 && in_full(), "and stands there in full again");
    // the usual case: it comes up with the loading cover, whose spinner changes a small part of it all the while
    shown = false;
''' + ("    g_sush.pic.forget();\n" if NEW else "") + r'''
    screen.assign(static_cast<size_t>(W) * H, 0x12345678u);
    g_view.load = 1, ++g_view.ver;
    c = run("it comes up with the loading cover", 1500, none);
    check(screen_alpha == 255 && in_full(), "the loading cover: all of F5 stands there in full, not only the part that was drawn last");
    g_view.load = 0, ++g_view.ver;
    settle();
''' + (r'''
    if (plain) {
        refuse_all = true, g_ccw.hover_row = 32, g_ccw.dirty = true;
        turn(), turn();
        check(!frame.ready, "a refused picture is known as one");
        refuse_all = false;
        run("the screen takes nothing for a while", 700, none);
        check(frame.ready, "and drawn again");
        // the switch is changed while F5 is open, there and back
        g_cfg.panel_plain = false, g_ccw.hover_row = 33, cc_slid(g_ccw);
        run("panel_plain=0 while it is open", 200, none);
        check(way == 1 && calls_whole >= 1 && screen_alpha == 255, "the usual way again, all of it");
        g_cfg.panel_plain = true, g_ccw.hover_row = 34, cc_slid(g_ccw);
        run("and 1 again", 200, none);
        check(way == 2 && calls_whole >= 1 && screen_alpha == 255, "the old way again, all of it");
        shown = false, g_sush.pic.forget();
        run("it is hidden and comes again", 100, none);  // (and the switch changes while it still comes up)
        g_cfg.panel_plain = false;
        turn();  // (here the window loses its picture, the next turn draws it)
        run("the switch in the middle of coming up", 400, none);
        check(way == 1 && screen_alpha == 255, "it stands there in full");
        g_cfg.panel_plain = true;
    } else if (floating) {
        refuse_all = true, g_ccw.hover_row = 32, g_ccw.dirty = true;
        turn(), turn();
        check(!frame.ready, "a refused picture is known as one");
        refuse_all = false;
        run("the screen takes nothing for a while", 700, none);
        check(frame.ready, "and drawn again");
        c = run("a line changes twice a second (20 s)", 20000, [](int, double t) { static int n = 0; if (static_cast<int>(t / 500) != n) n = static_cast<int>(t / 500), ++g_view.ver, ++g_view.text; });
        check(calls_whole >= 3 && calls_whole <= 5 && calls_part >= 30, "the whole picture goes every five seconds, else only the line (" + std::to_string(calls_whole) + ")");
''' + (r'''
        // the dots of the body: one in the view, one that lies half under the panel's soft edge
        dots_w = 1500, dots_h = H;
        Dib painted_dots{dots_w, dots_h, std::vector<uint32_t>(static_cast<size_t>(dots_w) * dots_h, 0x010001u)};
        const auto dot_at = [&](int cx, int cy, uint32_t colour) { for (int j = -9; j <= 9; ++j) for (int i = -9; i <= 9; ++i) if (i * i + j * j < 80) painted_dots.p[static_cast<size_t>(cy + j) * dots_w + cx + i] = colour; };
        dot_at(1200, 500, 0xffb038u), dot_at(PANEL - 12, 300, 0x40e0d0u);
        dc_has[90] = &painted_dots;
        const auto shows = [&](const char* what) { dots = painted_dots.p; pf_take_dots(90, dots_w, dots_h); check(su_present(wnd, x, y, 255, false), "the dots are taken"); same(what); };
        shows("the dots of the body");
        check(screen[static_cast<size_t>(500) * W + 1200] >> 24 == 175 && screen[static_cast<size_t>(500) * W + 1300] == 0x01000000u, "a dot in the view, and next to it the game shines through");
        g_ccw.hover_row = 6, cc_slid(g_ccw);
        run("a row lights up beside the dots", 300, none);
        painted_dots.p.assign(painted_dots.p.size(), 0x010001u), dot_at(1240, 520, 0xffb038u);
        shows("a dot is dragged");
        check(screen[static_cast<size_t>(495) * W + 1200] == 0x01000000u, "where it was, nothing is left of it");
        dots_w = dots_h = 0, dots.clear(), pf_no_dots();
        check(su_present(wnd, x, y, 255, false), "the dots go"), same("without dots");
        // the switch is changed while the game runs: F5 comes up the usual way again, and nothing is left over
        g_cfg.panel_float = false, shown = false, g_sush.pic.forget(), pf_free();
        run("panel_float=0: it comes up the usual way", 300, none);
        check(screen_alpha == 255 && in_full() && !surfaces && !bitmaps, "all of it, and its own picture is given back");
''' if FLOAT else "") + r'''
    } else {
    // Windows says no: everything goes the old way, and the picture is still right
    refuse_part = true;
    c = run("Windows takes no parts: 5 rows light up", 500, [](int i, double) { if (i % 6 == 0 && i < 30) { g_ccw.hover_row = 31 + i / 6; cc_slid(g_ccw); } });
    check(calls_whole == 5, "then the whole picture goes, as before");
    refuse_part = false, g_sush.refused = 0;
    g_ccw.hover_row = -1, cc_slid(g_ccw);
    settle();
    shown = false, g_sush.pic.forget(), refuse_alpha = true;
    run("Windows takes no fade steps", 400, none);
    check(screen_alpha == 255, "then the menu still stands there in full");
    shown = false, g_sush.pic.forget(), refuse_alpha = false, deaf_alpha = true;
    run("Windows says yes to them and does nothing", 400, none);
    check(screen_alpha == 255, "then too");
    deaf_alpha = false;
    refuse_all = true, g_ccw.hover_row = 32, g_ccw.dirty = true;
    turn(), turn();
    check(!frame.ready, "a refused picture is known as one");
    refuse_all = false;
    run("Windows takes nothing for a while", 700, [](int, double) {});
    check(frame.ready, "and drawn again");
    // every 5 s in which something changes the whole picture goes once
    c = run("a line changes twice a second (20 s)", 20000, [](int, double t) { static int n = 0; if (static_cast<int>(t / 500) != n) n = static_cast<int>(t / 500), ++g_view.ver, ++g_view.text; });
    check(calls_whole >= 3 && calls_whole <= 5, "the whole picture goes every five seconds (" + std::to_string(calls_whole) + ")");
    // the switch
    g_cfg.panel_dirty = false;
    g_ccw.hover_row = 33, cc_slid(g_ccw);
    c = run("panel_dirty=0: a row lights up", 200, none);
    check(calls_part == 0 && calls_whole == c.drawn && c.drawn >= 1 && c.painted == static_cast<uint64_t>(c.drawn * whole), "panel_dirty=0: the whole window, as before");
    }
    check(!mixed, "no call of the one way while the window goes the other (" + std::to_string(mixed) + ")");
    // the comparison itself, against a search of every point
    std::mt19937 rng(7);
    for (int round = 0; round < 4000; ++round) {
        const int w = 1 + static_cast<int>(rng() % 40), h = 1 + static_cast<int>(rng() % 24), cols = static_cast<int>(rng() % (w + 3));
        std::vector<uint32_t> a(static_cast<size_t>(w) * h), b;
        for (auto& p : a) p = rng() % 3;
        b = a;
        for (int k = static_cast<int>(rng() % 6); k > 0; --k) b[rng() % b.size()] = rng() % 3;
        modmee::LastPicture L;
        const auto first = L.changed(a.data(), w, h, cols);
        if (first.x0 || first.y0 || first.x1 != w || first.y1 != h) { check(false, "nothing kept: all of it"); break; }
        L.keep(a.data(), w, h, first);
        int x0 = w, y0 = h, x1 = 0, y1 = 0;
        for (int yy = 0; yy < h; ++yy)
            for (int xx = 0; xx < std::min(cols, w); ++xx)
                if (a[yy * w + xx] != b[yy * w + xx]) x0 = std::min(x0, xx), x1 = std::max(x1, xx + 1), y0 = std::min(y0, yy), y1 = std::max(y1, yy + 1);
        const auto got = L.changed(b.data(), w, h, cols);
        if (x0 >= x1 ? !got.empty() : got.x0 != x0 || got.x1 != x1 || got.y0 != y0 || got.y1 != y1) { check(false, "the smallest rectangle around what differs"); break; }
        if (!got.empty()) L.keep(b.data(), w, h, got);
        if (!L.changed(b.data(), w, h, cols).empty()) { check(false, "kept is kept"); break; }
    }
''' if NEW else "") + r'''
    if (wrong) { printf("%d failed\n", wrong); return 1; }
    puts("PASS only what changed is drawn and handed over");
}
'''
code = code.replace("GetDC(nullptr)", "GetDC(0)").replace("pause", "rest").replace("ReleaseDC(nullptr,", "ReleaseDC(0,").replace("HWND wnd = nullptr;", "HWND wnd = 0;")
code = code.replace("UpdateLayeredWindow(wnd, nullptr, nullptr, nullptr, nullptr, nullptr, 0,", "UpdateLayeredWindow(wnd, 0, nullptr, nullptr, 0, nullptr, 0,")
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "t.cpp").write_text(code)
    exe = Path(d) / "panel_part"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-variable", "-Wno-unused-function", "-Wno-unused-but-set-variable", "-Wno-misleading-indentation", "-Wno-dangling-else",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", f"-I{src}", str(Path(d) / "t.cpp"), "-o", str(exe)], check=True)
    runs = [subprocess.Popen([exe, *way], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for way in ([], ["windows"], ["plain"], *([["float"]] if FLOAT else []))]
    for r in runs:
        print(r.communicate()[0], end="")
    assert not any(r.returncode for r in runs), [r.returncode for r in runs]
