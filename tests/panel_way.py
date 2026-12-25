"""Which way F5's picture goes (panel_tape, panel_direct, 0.42.8): the way of 0.42.7 in every uncertain case.

1. The rule alone (core/panel_way.hpp), for every combination of what is known: straight to the screen only when nothing at all stands
   against it, and what nobody found out counts as standing against it.
2. The shipped code (panel_way.inc, panel_direct.inc, panel_tape.inc, su_render, su_present, su_free) on a Windows of our own
   (soft_glass.hpp, soft_d2d.hpp). Pages change at random, F5 comes up, is moved, gets another size, is put away and opened again. What a
   screen would show is compared with the page drawn at once, point for point:
   - no switch: nothing of the new ways is touched, no file of Windows is loaded, no window made;
   - panel_direct: the same picture (one step of 255 at most, from the mask below it), the mouse in the same places, nothing copied back;
   - EVERY call to Windows refused in its turn, also in the middle of a movement: the picture stands there the usual way at once, and it is
     exactly the one of 0.42.7; opened again, it is tried again; refused three times, never again in this run;
   - the graphics card goes away; the game takes the screen for itself; a remote session; an enlarged window; a call the list of steps does not
     know; panel_plain, panel_software and the switches themselves changed while the game runs;
   - Wine, and a Windows without one of the files or functions (each in a run of its own): no try at all;
   - nothing is kept (address sanitizer, counted things, windows and window classes).
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
shop = (src / "shopui.inc").read_text()


def between(a, b, last=False):
    i = shop.index(a)
    j = shop.index(b, i + len(a))
    return shop[i:j + (len(b) if last else 0)]


gfx = between("enum SuFont {", "} g_su;", True) + "\n" + between("template <class T> void su_rel(T*& p)", "\n}\n", True)
free = between("void su_ways_free();", "bool su_init()")
begin = between("    ID2D1RenderTarget* rt = su_paper_begin(w, W, H);", "    const float s = w.s;\n    rt->BeginDraw();")
end = between("    const double end0 = su_motion_ms();\n    const HRESULT ended = su_paper_end(rt, W, H);", "\n}\n", True)
render = between("bool su_render(const CcView& v, CcWin& w, int W, int H, int cols = 0)", "\n}\n", True)
present = between("struct SuShown {", "// the bitmap as a PNG with its see-through-ness")
# F5 on Linux (#74) has tests of its own (own_icons.py, panel_float.py, panel_part.py). Here all of Windows' fonts are there and panel_float is off
SIGNS, FLOAT = '#include "own_icons_panel.inc"', '#include "panel_float.inc"'
if SIGNS in free:
    free = free.replace(SIGNS, "void oi_free() {}  //", 1)
if FLOAT in present:
    present = present.replace(FLOAT, "struct { bool on = false; } g_pf;\nbool pf_present(HWND, int, int, int, bool, int) { assert(!\"panel_float is off\"); return false; }  //", 1)

code = r'''
#include "soft_glass.hpp"
#include "core/last_picture.hpp"
#include "core/panel.hpp"
#include "core/panel_tape.hpp"
#include "core/panel_way.hpp"
#include <atomic>
#include <ctime>
#include <functional>
using namespace soft;
using HBITMAP = const void*;
using HGDIOBJ = const void*;
struct IDWriteInlineObject : IUnknown {};
struct { bool panel_tape = false, panel_direct = false, panel_plain = false, panel_software = false, panel_dirty = true; } g_cfg;
std::string said;
void logf(const char* f, ...)
{
    char b[600];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    said += b, said += "\n";
}
double su_motion_ms() { return now_ms; }
void SelectObject(HDC, HGDIOBJ) {}
void DeleteObject(HBITMAP) {}
void DeleteDC(HDC d) { delete d; }
std::atomic<HWND> g_cc_wnd{nullptr};
struct { ID2D1Bitmap* bm = nullptr; const void* owner = nullptr; uint32_t shown = 0; } g_su_studio;
void su_thumbs_free();
double g_su_end_ms = 0;
//GFX
//FREE
#include "soft_page.hpp"
struct CcView { uint32_t ver = 1; Page page; } g_view;
struct CcWin { bool dirty = false; float s = 1; } g_ccw;
void su_thumbs_free()
{
    for (ID2D1Bitmap*& b : pics) su_rel(b);
    pics.clear();
}
float screen_dpi = 96;
int drawn_before = 0, drawn_points = 0;  // what targets that are gone did
DcTarget* dc() { return static_cast<DcTarget*>(g_su.rt); }
bool su_init()  // (as the real one: everything is made once)
{
    if (g_su.ok) return true;
    g_su.f = new Factory, g_su.dw = new Letters;
    auto* t = new DcTarget;
    t->dpi = screen_dpi;
    g_su.rt = t, g_su.soft = g_cfg.panel_software, g_su.ok = true;
    return true;
}
bool su_fonts(float s)
{
    if (g_su.fmt_s == s && g_su.fmt[0]) return true;
    su_free_fmt();
    su_rel(note);
    for (int i = 0; i < 3; ++i) {
        fonts[i] = new Font, fonts[i]->size = (9.5f + 2 * i) * s;
        g_su.fmt[i] = fonts[i];
    }
    return g_su.fmt_s = s, true;
}
bool su_target(int W, int H)
{
    if (g_su.mem && g_su.W == W && g_su.H == H) return true;
    su_free_surface();
    g_su.mem = new Dib{std::vector<uint32_t>(static_cast<size_t>(W) * H), W, H};
    g_su.bits = g_su.mem->px.data(), g_su.W = W, g_su.H = H;
    return true;
}
void make_pictures(ID2D1RenderTarget* rt)
{
    for (int k = 0; k < 4; ++k) {
        std::vector<uint32_t> px(32 * 32);
        for (size_t i = 0; i < px.size(); ++i) px[i] = 0xFF000000 | static_cast<uint32_t>(i * 7919 * static_cast<size_t>(k + 3)) % 0xFFFFFF;
        ID2D1Bitmap* b = nullptr;
        rt->CreateBitmap({32, 32}, px.data(), 128, nullptr, &b);
        pics.push_back(b);
    }
}
#include "panel_tape.inc"
int painted = 0;
bool su_paint_into(const CcView& v, CcWin& w, int W, int H, int cols)
{
//BEGIN
    ++painted;
    if (pics.empty()) make_pictures(rt);
    rt->BeginDraw();
    draw(rt, v.page);
//END
//RENDER
//PRESENT
#include "panel_way.inc"

// ---- the thread of F5's window in short (cc_ui_thread) ----
int X = 100, Y = 50;  // the game's window on the screen
HWND own = nullptr;
modmee::panel::Presentation frame;
bool shown = false;
int lw = 0, lh = 0, lx = 0, ly = 0, alpha = 0;
uint64_t fade_t0 = 0;
void turn(double ms = 16)
{
    now_ms += ms;
    const bool moved = !shown || W != lw || H != lh || X != lx || Y != ly;
    if (!shown) fade_t0 = GetTickCount64();
    const uint64_t fade_ms = GetTickCount64() - fade_t0;
    alpha = fade_ms < 180 ? static_cast<int>(40 + 215 * fade_ms / 180) : 255;
    if (moved) {
        SetWindowPos(own, HWND_TOPMOST, X, Y, W, H, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        shown = true, lw = W, lh = H, lx = X, ly = Y;
    }
    if (frame.due(g_view.ver, moved || g_ccw.dirty, GetTickCount64())) {
        g_ccw.dirty = false;
        const bool ready = su_render(g_view, g_ccw, W, H, W);
        const bool presented = ready && su_present(own, X, Y, alpha, moved, W);
        frame.complete(g_view.ver, presented, GetTickCount64());
        su_count(1, 1, 1);
    } else if (g_cfg.panel_dirty && frame.ready && alpha != g_sush.alpha)
        su_present_alpha(own, alpha);
}
void put_away()
{
    ShowWindow(own, SW_HIDE);
    shown = false;
    g_sush.pic.forget();
    su_glass_hide();
}
HWND glass()
{
    for (HWND w : windows)
        if (w->owner) return w;
    return nullptr;
}
bool direct() { return glass() && glass()->shown; }
// ---- the page drawn at once, as in 0.42.7 ----
DcTarget* whole = nullptr;
std::vector<ID2D1Bitmap*> its_pics;
Dib want;
void at_once()
{
    want = {std::vector<uint32_t>(static_cast<size_t>(W) * H), W, H};
    std::swap(pics, its_pics);
    if (pics.empty()) make_pictures(whole);
    const RECT all{0, 0, W, H};
    whole->BindDC(&want, &all);
    whole->BeginDraw();
    const bool strange = std::exchange(g_view.page.strange, false);
    draw(whole, g_view.page);
    g_view.page.strange = strange;
    const HRESULT hr = whole->EndDraw(nullptr, nullptr);
    assert(hr == S_OK);
    std::swap(pics, its_pics);
}
int worst = 0;           // steps of 255 the picture is off, straight to the screen
int edges = 0;           // points where the mouse goes another way than in 0.42.7 (all of them at an edge)
[[noreturn]] void wrong(const char* when, const char* what, int x, int y, uint32_t is, uint32_t should)
{
    std::fflush(stdout);
    std::fprintf(stderr, "WRONG %s: %s at %d,%d: %08x, not %08x (%s)\n%s", when, what, x, y, is, should, direct() ? "straight to the screen" : "the usual way", said.c_str());
    std::_Exit(1);
}
void right(const char* when)
{
    at_once();
    const bool plain = g_cfg.panel_plain, glassy = direct();
    for (int y = 0; y < H; ++y)
        for (int x = 0; x < W; ++x) {
            const uint32_t p = want.px[static_cast<size_t>(y) * W + x], one = pp_point(p);
            const uint32_t should = !plain ? Card::over(GAME, p, static_cast<float>(alpha) / 255.f) : one == PP_KEY ? GAME : Card::over(GAME, one | 0xFF000000u, static_cast<float>(alpha) / 255.f);
            const uint32_t is = screen(X + x, Y + y);
            int off = 0;
            for (int i = 0; i < 32; i += 8) off = std::max(off, std::abs(static_cast<int>(is >> i & 255) - static_cast<int>(should >> i & 255)));
            if (off > (glassy ? 1 : 0)) wrong(when, "the picture", x, y, is, should);
            if (glassy) worst = std::max(worst, off);
            const bool there = plain ? one != PP_KEY : p >> 24 != 0, takes = takes_mouse(X + x, Y + y);
            if (there == takes) continue;
            if (!glassy) wrong(when, "the mouse", x, y, takes, there);
            if (g_view.page.card < .02f && x >= 158 && x < 252 && y >= 38 && y < 132) continue;  // (a card that is all but gone still takes it)
            bool edge = false;
            for (int b = std::max(0, y - 1); b <= std::min(H - 1, y + 1); ++b)
                for (int a = std::max(0, x - 1); a <= std::min(W - 1, x + 1); ++a) edge |= (want.px[static_cast<size_t>(b) * W + a] >> 24 != 0) == takes;
            if (!edge) wrong(when, "the mouse", x, y, takes, there);
            ++edges;
        }
}
void settled(const char* when)  // a picture that was refused comes a moment later, and one that a refused step of the fade asked for
{
    for (int k = 0; k < 3 && (!frame.ready || g_ccw.dirty); ++k) turn(20);
    if (!frame.ready || g_ccw.dirty) wrong(when, "no picture", 0, 0, 0, 0);
    right(when);
}
void next() { change(g_view.page), ++g_view.ver; }
void reset(bool tape, bool straight, int wide = 260, int high = 190)
{
    if (shown) put_away();
    su_free();
    g_su_glass.refused = 0, g_su_glass.refused_now = false;
    g_su_way = {}, g_sush = {}, frame = {}, g_ccw = {};
    g_pp = {};
    for (HWND w : windows) *w = {WS_EX_LAYERED | WS_EX_TOPMOST};
    assert(windows.size() == 1 && classes.empty() && goals.empty());
    g_cfg = {}, g_cfg.panel_tape = tape, g_cfg.panel_direct = straight;
    names.clear(), refused.clear(), always.clear(), said.clear();
    asked = refuse_at = 0, removed = S_OK, busy = 5, remote = false, screen_dpi = 96, handed = 0, painted = 0;
    X = 100, Y = 50, W = wide, H = high;
    rnd.seed(11);
    fresh(g_view.page), ++g_view.ver;
    now_ms += 10000;
}
void comes_up(const char* when) { for (int k = 0; k < 7; ++k) turn(35), settled(when); }
void live(const char* when, int n) { for (int k = 0; k < n; ++k) next(), turn(), settled(when); }

void rule()
{
    using namespace modmee::way;
    static_assert(sizeof(Facts) == 11);  // (a new fact has to be thought of here as well)
    static_assert(choose({}).way == Drawn::AsBefore);
    int straight = 0, steps = 0;
    const auto of = [](unsigned bits) {
        Facts f;
        bool b[11];
        for (int i = 0; i < 11; ++i) b[i] = bits >> i & 1;
        std::memcpy(static_cast<void*>(&f), b, 11);
        return f;
    };
    for (unsigned bits = 0; bits < 1u << 11; ++bits) {
        const Facts f = of(bits);
        const Choice c = choose(f);
        const bool any = f.steps_on || f.direct_on, list = f.calls_known && f.points && f.windows && f.own_points, all = list && f.card && f.functions && f.healthy && f.shared && f.here;
        const Drawn is = f.direct_on && all ? Drawn::Direct : f.steps_on && list ? Drawn::BySteps : Drawn::AsBefore;
        assert(c.way == is);
        assert((c.why != nullptr) == (any && !(f.direct_on ? c.way == Drawn::Direct : c.way == Drawn::BySteps)));  // it says why not
        straight += is == Drawn::Direct, steps += is == Drawn::BySteps;
        for (int i = 2; i < 11; ++i)  // knowing less never leads to a newer way
            assert(static_cast<int>(choose(of(bits & ~(1u << i))).way) <= static_cast<int>(c.way));
    }
    assert(straight == 2);  // (panel_tape on or off)
    std::printf("the rule: %d combinations, %d of them straight to the screen, %d from the steps\n", 1 << 11, straight, steps);
}
void no_switch()
{
    reset(false, false);
    comes_up("no switch"), live("no switch", 60);
    put_away(), turn(), settled("no switch, opened again");
    for (const std::string& n : names) assert(n.rfind("UpdateLayeredWindow", 0) == 0);
    assert(!loaded && !g_su_paper.to && !g_su_paper.pictures && g_su_paper.made.empty() && said.find("its picture is drawn") == said.npos && windows.size() == 1);
    assert(dc()->ends == painted && dc()->given == static_cast<uint64_t>(painted) * W * H);
}
void straight()
{
    for (const bool tape : {false, true}) {
        reset(tape, true);
        rnd.seed(tape ? 5 : 6);
        comes_up("straight to the screen");
        assert(direct() && g_su_glass.x == X && glass()->owner == own);
        const DWORD ex = glass()->ex;  // takes no mouse, no focus, has no picture of its own, stands on no list of windows
        assert(ex & WS_EX_TRANSPARENT && ex & WS_EX_LAYERED && ex & WS_EX_NOACTIVATE && ex & WS_EX_NOREDIRECTIONBITMAP && ex & WS_EX_TOOLWINDOW && ex & WS_EX_TOPMOST);
        assert(su_glass_proc(glass(), WM_NCHITTEST, 0, 0) == HTTRANSPARENT && su_glass_proc(glass(), WM_MOUSEACTIVATE, 0, 0) == MA_NOACTIVATE);
        assert(own->ex == (WS_EX_LAYERED | WS_EX_TOPMOST));  // F5's own window stays what it was
        for (int k = 0; k < 200; ++k) {
            next();
            if (k % 60 == 20) X += 7, Y -= 3;                     // the game's window is moved
            if (k % 60 == 40) W = 230 + any(60), H = 170 + any(40);  // ... and gets another size
            if (k % 90 == 50) put_away();                          // F5 is closed and opened again
            turn(k % 3 ? 16 : 45), settled("straight to the screen");
            assert(direct() && glass()->w == W && glass()->h == H);
        }
        g_view.page.own = false, ++g_view.ver, turn(), settled("straight to the screen");  // (words laid out anew are new words)
        const auto calls = names.size();
        const int commits = count("Commit");
        for (int k = 0; k < 5; ++k) ++g_view.ver, turn();  // the same rows come again
        for (size_t i = calls; i < names.size(); ++i)
            if (names[i] != "SHQueryUserNotificationState") wrong("the same rows come again", names[i].c_str(), 0, 0, 0, 0);
        assert(count("Commit") == commits);
        assert(!dc()->ends && !dc()->binds && !dc()->given);  // nothing came back from the graphics card
        assert(count("D3D11CreateDevice") == 1 && count("CreateWindowExW") == 1);
        assert(said.find("straight to the screen (panel_direct)\n") != said.npos);
    }
    std::printf("straight to the screen: 400 pictures, at most %d of 255 off; the mouse differs at %d points in all of them, each at an edge\n", worst, edges);
}
void refuse_each()
{
    std::map<std::string, std::pair<int, int>> table;  // how often a call was the refused one; how often F5 went on the usual way
    int n = 1;
    for (;; ++n) {
        reset(n & 1, true, 170, 110);
        refuse_at = n;
        bool away = false;
        for (int k = 0; k < 22; ++k) {
            if (k > 6) next();
            if (k == 10) X += 9;
            if (k == 14) W += 12, H -= 6;
            if (k == 18) put_away();
            turn(k < 7 ? 30 : 16), settled("a refused call");
            away |= !refused.empty() && !direct();
        }
        if (refused.empty()) break;  // (more calls than there are)
        ++table[refused].first, table[refused].second += away;
        if (away) assert(said.find("the usual way") != said.npos || said.find("full screen") != said.npos || refused.rfind("UpdateLayered", 0) == 0);
        refuse_at = 0;
        now_ms += 3000;
        put_away(), comes_up("opened again after a refused call");
        if (!direct()) wrong("opened again after a refused call", refused.c_str(), 0, 0, 0, 0);
        live("opened again after a refused call", 3);
    }
    std::printf("every call refused in its turn (%d games of F5): F5 stood there the usual way, the same picture point for point\n", n - 1);
    for (const auto& [k, v] : table) std::printf("  %-34s %3d times, %3d of them on the usual way\n", k.c_str(), v.first, v.second);
    for (const char* k : {"D3D11CreateDevice", "the graphics card as IDXGIDevice", "Direct2D as ID2D1Factory1", "Direct2D: CreateDevice", "CreateDeviceContext", "DCompositionCreateDevice2", "RegisterClassW", "CreateWindowExW",
                          "SetLayeredWindowAttributes", "CreateTargetForHwnd", "CreateVisual", "CreateEffectGroup", "the target: SetRoot", "CreateSurface", "the visual: SetContent", "the surface: BeginDraw",
                          "the surface: EndDraw", "the effect: SetOpacity", "the visual: SetEffect", "Commit", "UpdateLayeredWindow", "SHQueryUserNotificationState"})
        if (!table.count(k) || !table[k].second) wrong("a refused call", k, table[k].first, table[k].second, 0, 0);
    assert(table["UpdateLayeredWindowIndirect"].first && table.size() == 23);
    // refused for good: three tries in a run, then no more
    for (const char* k : {"D3D11CreateDevice", "CreateTargetForHwnd", "Commit", "the surface: EndDraw"}) {
        reset(false, true, 170, 110);
        always = k;
        for (int i = 0; i < 6; ++i) comes_up("refused for good"), live("refused for good", 4), put_away();
        if (count("D3D11CreateDevice") != 3) wrong("refused for good", k, count("D3D11CreateDevice"), 0, 0, 0);
        assert(!glass() && classes.empty() && goals.empty());
        always.clear();
        comes_up("it would go again now"), assert(!direct());  // (not asked again before the game is started anew)
    }
}
void on_the_way()
{
    for (const bool tape : {false, true}) {
        const auto usual = [&](const char* when, bool steps = true) {
            settled(when);
            if (direct()) wrong(when, "still straight to the screen", 0, 0, 0, 0);
            const auto is = g_su_way.way;
            assert(is == (tape && steps ? modmee::way::Drawn::BySteps : modmee::way::Drawn::AsBefore));
        };
        const auto way = [&](const char* when, bool straight, bool steps = true) {
            now_ms += 2500;  // (whether the game has the screen for itself is asked every 2 s, with a picture)
            live(when, 6);
            if (straight) assert(direct());
            else usual(when, steps);
        };
        reset(tape, true);
        comes_up("the graphics card goes away"), live("the graphics card goes away", 5), assert(direct());
        removed = DXGI_ERROR_DEVICE_REMOVED, next(), turn();
        removed = S_OK;
        usual("the graphics card goes away"), way("the graphics card goes away", false);
        put_away(), comes_up("... and another one is there"), way("... and another one is there", true);
        busy = 3, way("the game takes the screen for itself", false);
        busy = 5, way("... and gives it back", true);
        remote = true, way("a remote session", false), remote = false, way("... ends", true);
        // the switches, changed while the game runs
        g_cfg.panel_direct = false, way("panel_direct is switched off", false), assert(!glass() && classes.empty());
        g_cfg.panel_direct = true, way("... and on", true);
        g_cfg.panel_plain = true, way("panel_plain is switched on", false, false), assert(own->way == 2);
        g_cfg.panel_plain = false, way("... and off", true), assert(own->way == 1);
        g_pp_auto = true, g_cfg.panel_plain = true, way("panel_says puts it on by itself", false, false), g_pp_auto = false, g_cfg.panel_plain = false, way("... and off", true);
        g_cfg.panel_software = true, way("panel_software is switched on", false), g_cfg.panel_software = false, way("... and off", true);
        g_cfg.panel_tape = !tape, live("panel_tape is changed", 4), assert(direct()), g_cfg.panel_tape = tape, live("... and back", 4), assert(direct());
        g_ccw.s = 1.25f, g_ccw.dirty = true, live("another size of the menu", 4), assert(direct());
        g_cfg.panel_direct = false, g_cfg.panel_tape = false, live("everything off", 4), assert(!g_su_paper.to && g_su_way.way == modmee::way::Drawn::AsBefore);
        const int ends = dc()->ends;
        live("everything off", 4), assert(dc()->ends == ends + 4);
        // an enlarged window
        reset(tape, true), screen_dpi = 120, comes_up("an enlarged window"), usual("an enlarged window", false), assert(!count("D3D11CreateDevice"));
        // a step nobody knows: this picture the old way, and no list of steps any more in this run
        reset(tape, true), comes_up("a call the list does not know"), assert(direct());
        g_view.page.strange = true, ++g_view.ver, turn(), usual("a call the list does not know", false);
        g_view.page.strange = false, put_away(), comes_up("... opened again"), usual("... opened again", false);
        assert(said.find("a picture had a step it does not know") != said.npos);
        reset(tape, tape), comes_up("the end");
    }
    reset(true, false);  // only what changed is drawn, the usual way
    comes_up("panel_tape alone"), live("panel_tape alone", 120), assert(!glass() && !count("D3D11CreateDevice"));
}
// the same changes in each of the three ways
void numbers()
{
    struct { const char* name; bool tape, straight; } const WAY[] = {{"0.42.7", false, false}, {"panel_tape", true, false}, {"panel_direct", false, true}};
    std::printf("the same 100 changes of a page, %d points each:      drawn and copied back   handed to Windows   straight to the screen\n", W * H);
    uint64_t before = 0;
    for (const auto& w : WAY) {
        reset(w.tape, w.straight);
        comes_up(w.name);
        const uint64_t given = dc()->given, h0 = handed, d0 = g_suct.direct;
        const int ends = dc()->ends;
        live(w.name, 100);
        std::printf("  %-14s %3d pictures, %9llu points copied back, %9llu handed over, %3llu straight\n", w.name, dc()->ends - ends, static_cast<unsigned long long>(dc()->given - given),
                    static_cast<unsigned long long>(handed - h0), static_cast<unsigned long long>(g_suct.direct - d0));
        if (!w.tape && !w.straight) before = dc()->given - given;
        else assert(dc()->given - given < before / 2);
    }
}
int main(int argc, char** argv)
{
    const std::string how = argc > 1 ? argv[1] : "";
    photo.assign(192, 0xFF405060);
    whole = new DcTarget;
    own = new Wnd{WS_EX_LAYERED | WS_EX_TOPMOST};
    windows.insert(own), g_cc_wnd = own;
    if (how.empty()) {
        auto part = [t0 = clock()](void (*f)()) mutable {
            f();
            std::printf("  (%.1f s)\n", static_cast<double>(clock() - t0) / CLOCKS_PER_SEC), t0 = clock();
            std::fflush(stdout);
        };
        part(rule), part(no_switch), part(straight), part(refuse_each), part(on_the_way), part(numbers);
    } else {  // Wine, or a Windows without one of the files or functions: once in a run
        if (how == "wine") wine = "11.0";
        else missing = how;
        for (const bool tape : {true, false}) {
            reset(tape, true, 170, 110);
            comes_up(how.c_str()), live(how.c_str(), 25);
            put_away(), comes_up(how.c_str());
            assert(!glass() && !count("D3D11CreateDevice") && !count("CreateWindowExW") && classes.empty());
            assert(g_su_way.way == (tape && how != "wine" ? modmee::way::Drawn::BySteps : modmee::way::Drawn::AsBefore));
            assert(said.find(how == "wine" ? "this runs on Wine" : "this Windows does not have it") != said.npos);
        }
        if (how == "wine") assert(!loaded);
        std::printf("%s: no try, the usual way\n", how == "wine" ? "Wine" : ("without " + how).c_str());
    }
    // the end of F5's thread: nothing is left
    su_free();
    su_rel(note);
    for (ID2D1Bitmap*& b : its_pics) su_rel(b);
    whole->Release();
    if (alive) std::printf("still there: %d things\n", alive);
    assert(!alive && windows.size() == 1 && classes.empty() && goals.empty());
    delete own;
    std::puts("PASS panel_way");
}
'''
code = code.replace("//GFX", gfx).replace("//FREE", free).replace("//BEGIN", begin).replace("//END", end).replace("//RENDER", render).replace("//PRESENT", present)
with tempfile.TemporaryDirectory(prefix="modmee-panel-way-") as d:
    cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
    cpp.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O2", "-g1", "-Wall", "-Wno-unused-function", "-Wno-unknown-pragmas", "-Wno-unused-variable", "-Wno-format", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", f"-I{src}", f"-I{root / 'tests'}", str(cpp), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
    for how in ("wine", "d3d11.dll", "dcomp.dll", "shell32.dll", "D3D11CreateDevice", "DCompositionCreateDevice2", "SHQueryUserNotificationState"):
        out = subprocess.run([exe, how], check=True, capture_output=True, text=True).stdout
        assert "PASS panel_way" in out, out
        print(out.splitlines()[0])
print("PASS panel_way (all runs)")
