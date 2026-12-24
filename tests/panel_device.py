"""What F5 is drawn with (panel_software), and how the time of one picture is told apart.

The shipped code that makes the drawing device and the shipped start of a picture run against a simulated Direct2D that
notes which kind of device was asked for. Demanded: without the switch everything is as before; with it the processor
draws; a Windows that refuses that draws the usual way; the switch may change while the game runs, and the picture after
that is a whole one, because the new bitmap is empty.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
shop = (root / "source/src/shopui.inc").read_text()


def between(start, end):
    a = shop.index(start)
    return shop[a:shop.index(end, a)]


def function(start):
    a = shop.index(start)
    return shop[a:shop.index("\n}\n", a) + 3]


NEW = "void su_count(double ms, double drawn, double end)" in shop
code = r'''
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <vector>
using HRESULT = int;
#define FAILED(x) ((x) < 0)
#define SUCCEEDED(x) ((x) >= 0)
#define __uuidof(x) 0
struct IUnknown {};
struct IDWriteFactory {};
struct CcView {};
struct CcWin { bool dirty = false; float s = 1; };
struct ID2D1DCRenderTarget { int type; };
enum { D2D1_RENDER_TARGET_TYPE_DEFAULT, D2D1_RENDER_TARGET_TYPE_SOFTWARE, D2D1_RENDER_TARGET_TYPE_HARDWARE };
enum { DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED, D2D1_RENDER_TARGET_USAGE_NONE, D2D1_FEATURE_LEVEL_DEFAULT };
enum { D2D1_FACTORY_TYPE_SINGLE_THREADED, DWRITE_FACTORY_TYPE_SHARED };
struct D2D1_RENDER_TARGET_PROPERTIES { int type; };
namespace D2D1 {
int PixelFormat(int, int) { return 0; }
D2D1_RENDER_TARGET_PROPERTIES RenderTargetProperties(int type, int, float, float, int, int) { return {type}; }
}
bool no_soft = false, no_device = false;
std::vector<int> asked;  // the kinds of device asked for, in order
struct ID2D1Factory {
    ID2D1DCRenderTarget made{};
    HRESULT CreateDCRenderTarget(const D2D1_RENDER_TARGET_PROPERTIES* p, ID2D1DCRenderTarget** out)
    {
        asked.push_back(p->type);
        if (no_device || (no_soft && p->type == D2D1_RENDER_TARGET_TYPE_SOFTWARE))
            return -1;
        made.type = p->type;
        *out = &made;
        return 0;
    }
} factory;
IDWriteFactory writer;
HRESULT D2D1CreateFactory(int, ID2D1Factory** f) { *f = &factory; return 0; }
HRESULT DWriteCreateFactory(int, int, IUnknown** f) { *f = reinterpret_cast<IUnknown*>(&writer); return 0; }
struct { bool panel_software = false; } g_cfg;
struct {
    ID2D1Factory* f = nullptr;
    IDWriteFactory* dw = nullptr;
    ID2D1DCRenderTarget* rt = nullptr;
    int W = 0, H = 0;
    bool ok = false, soft = false;
    std::atomic<bool> by_cpu{false};
} g_su;
int freed = 0;
void su_free() { ++freed; g_su.f = nullptr, g_su.dw = nullptr, g_su.rt = nullptr, g_su.W = g_su.H = 0, g_su.ok = false; }
bool su_target(int W, int H) { g_su.W = W, g_su.H = H; return true; }
bool su_fonts(float) { return true; }
struct Drawn { int type, cols; };
std::vector<Drawn> drawn;
bool su_paint_into(const CcView&, CcWin&, int, int, int cols = 0) { drawn.push_back({g_su.rt->type, cols}); return true; }
''' + function("bool su_init()") + function("bool su_render(") + (between("struct SuCount {", "bool su_present(") if NEW else "") + r'''
bool menu(const CcView& v, CcWin& w, int W, int H, [[maybe_unused]] int cols = 0) { return su_render(v, w, W, H''' + (", cols" if "int W, int H, int cols = 0)" in shop else "") + r'''); }
int wrong = 0;
void check(bool ok, const char* what) { if (!ok) ++wrong, printf("FAILED: %s\n", what); }
int main()
{
    CcView v;
    CcWin w;
    constexpr int CARD = D2D1_RENDER_TARGET_TYPE_DEFAULT, CPU = D2D1_RENDER_TARGET_TYPE_SOFTWARE;
    // off: as before
    check(menu(v, w, 2560, 1440) && menu(v, w, 2560, 1440, 600), "a menu without the switch is drawn");
    check(asked == std::vector<int>{CARD} && !freed && !g_su.by_cpu, "with one device of the usual kind");
    check(drawn.size() == 2 && drawn[0].cols == 0 && drawn[1].cols == 600 && !w.dirty, "and only the list's columns when only they moved");
    // on while the game runs: the next picture, asked for as a list that moved
    g_cfg.panel_software = true;
    check(menu(v, w, 2560, 1440, 600), "the switch goes on: the menu is drawn");
    check(freed == 1 && asked == std::vector<int>{CARD, CPU} && g_su.by_cpu, "by the processor, the old device is given back");
    check(drawn.back().type == CPU && drawn.back().cols == 0, "in all its columns: the new bitmap is empty");
    check(w.dirty, "and the next picture is a whole one too, which goes to the window in full");
    w.dirty = false;
    check(menu(v, w, 2560, 1440, 600) && freed == 1 && asked.size() == 2 && drawn.back().cols == 600 && !w.dirty, "after that it goes on as usual, with the same device");
    // off again
    g_cfg.panel_software = false;
    check(menu(v, w, 2560, 1440, 600) && freed == 2 && asked.back() == CARD && !g_su.by_cpu && drawn.back().type == CARD && drawn.back().cols == 0, "the switch goes off: the usual device again");
    w.dirty = false;
    // a Windows that has no such device
    g_cfg.panel_software = no_soft = true;
    asked.clear(), freed = 0;
    check(menu(v, w, 2560, 1440) && asked == std::vector<int>{CPU, CARD} && drawn.back().type == CARD && !g_su.by_cpu, "refused by Windows: the menu is drawn the usual way");
    w.dirty = false;
    for (int i = 0; i < 50; ++i)
        menu(v, w, 2560, 1440, 600);
    check(asked.size() == 2 && freed == 1 && !w.dirty, "and it is not asked again in every picture");
    // no device at all: as before, false and tried again with the next picture
    su_free(), no_device = true;
    check(!menu(v, w, 2560, 1440) && !g_su.ok, "no device at all: not drawn");
    no_device = no_soft = false;
    check(menu(v, w, 2560, 1440) && g_su.by_cpu, "and drawn as soon as there is one");
''' + (r'''
    // the time of a picture, told apart
    su_count(25.0, 21.0, 18.5);
    su_count(5.0, 4.0, 1.5);
    check(g_suct.us == 30000 && g_suct.longest == 25000 && g_suct.end_us == 20000 && g_suct.give_us == 5000, "in all, Direct2D's last call, the hand-over");
    su_count(3.0, 4.0, -1.0);  // (a clock that went back)
    check(g_suct.us == 33000 && g_suct.end_us == 20000 && g_suct.give_us == 5000, "never less than nothing");
''' if NEW else r'''
    check(false, "the time of a picture is not told apart");
''') + r'''
    if (wrong) { printf("%d failed\n", wrong); return 1; }
    puts("PASS F5 is drawn as before, or with the processor when asked, and its time is told apart");
}
'''
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "t.cpp").write_text(code)
    exe = Path(d) / "panel_device"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-function", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", str(Path(d) / "t.cpp"), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
