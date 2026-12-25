"""#74, Linux: the desktop closes F5's window (its close key, the X in its overview).

The window was destroyed by that: F5 stayed open without a window, the game got neither the keys nor the mouse back, and F5 did not
come up again until the next start of the game. On Linux it is now the X in F5. On Windows nothing is different.
"""
from _steady_fixture import cut, run, src

creator = (src / "creator.inc").read_text()
proc = cut(creator, "LRESULT CALLBACK cc_wndproc(HWND h, UINT m, WPARAM wp, LPARAM lp)\n{", "    switch (m) {\n")
program = r"""
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
struct HWND__ {}; using HWND = HWND__*; using UINT = unsigned; using WPARAM = uintptr_t; using LPARAM = intptr_t; using LRESULT = intptr_t;
#define CALLBACK
#define LOWORD(v) static_cast<uint16_t>(v)
#define HIWORD(v) static_cast<uint16_t>(static_cast<uint32_t>(v) >> 16)
constexpr UINT WM_CLOSE = 0x10, WM_ERASEBKGND = 0x14, WM_MOUSEACTIVATE = 0x21, WM_MOUSEFIRST = 0x200, WM_MOUSEMOVE = 0x200, WM_LBUTTONDOWN = 0x201, WM_MOUSELAST = 0x20E;
constexpr LRESULT MA_NOACTIVATE = 3;
namespace editor_input { constexpr int Close = 77; }
struct Box { bool contains(int x, int y) const { return x < 10 && y < 10; } };
namespace modmee::panel { Box import_button(float) { return {}; } }
struct CcView { bool open = true, model_edit = false; uint64_t import_id = 0; };
struct CcWin { CcView v; bool interactive = true; float s = 1; } g_ccw;
struct { HWND catch_w = nullptr, marks_w = nullptr; } g_cgw;
std::vector<std::string> did;
bool on_wine = false;
const char* pp_wine() { return on_wine ? "9.0" : nullptr; }
void cc_ev(int e) { did.push_back(e == 5 ? "its X" : e == editor_input::Close ? "the import page's X" : "another event"); }
LRESULT DefWindowProcW(HWND, UINT m, WPARAM, LPARAM) { if (m == WM_CLOSE) did.push_back("destroyed"); return 0; }
LRESULT cg_catch(HWND h, UINT m, WPARAM wp, LPARAM lp) { return DefWindowProcW(h, m, wp, lp); }  // (as it ends for a message it does not know)
void cc_pointer_check(HWND) {}
bool pf_view(HWND, UINT, WPARAM, LPARAM, LRESULT&) { return false; }
""" + proc + r"""
    return DefWindowProcW(h, m, wp, lp);  // (what the switch below it does with a message it does not know)
}
int wrong = 0;
HWND__ window[3];
void close(const char* what, int which, const char* must)
{
    did.clear();
    cc_wndproc(&window[which], WM_CLOSE, 0, 0);
    std::string now;
    for (const auto& d : did) now += (now.empty() ? "" : ", ") + d;
    if (now.empty()) now = "nothing";
    if (now != must) ++wrong, printf("FAILED: %s, %s: %s, not %s\n", on_wine ? "Linux" : "Windows", what, now.c_str(), must);
}
int main(int argc, char** argv)
{
    on_wine = argc > 1;
    g_cgw.catch_w = &window[1], g_cgw.marks_w = &window[2];
    const auto fresh = [] { g_ccw.v = {}, g_ccw.interactive = true; };
    close("F5 is open", 0, on_wine ? "its X" : "destroyed");
    g_ccw.interactive = false;
    close("its loading cover stands", 0, on_wine ? "its X" : "destroyed");
    fresh(), g_ccw.v.import_id = 4;
    close("the import page", 0, "the import page's X");  // (on Windows this was right already)
    g_ccw.v.model_edit = true;
    close("a model is worked on", 0, on_wine ? "its X" : "destroyed");
    fresh();
    close("the window that takes the view's mouse", 1, on_wine ? "its X" : "destroyed");
    close("the window with the dots", 2, on_wine ? "its X" : "destroyed");
    g_ccw.v.open = false;
    close("F5 is shut", 0, on_wine ? "nothing" : "destroyed");
    // and everything else goes its way as before
    fresh(), did.clear();
    if (cc_wndproc(&window[2], WM_ERASEBKGND, 0, 0) != 1 || cc_wndproc(&window[2], WM_MOUSEACTIVATE, 0, 0) != MA_NOACTIVATE || cc_wndproc(&window[0], WM_MOUSEMOVE, 0, 0) || !did.empty())
        ++wrong, puts("FAILED: other messages of the windows");
    if (!wrong) printf("PASS %s\n", on_wine ? "Linux: a close key of the desktop is the X in F5, its window stays" : "Windows: as in 0.42.7");
    return wrong != 0;
}
"""
run({"closed": (program, [(), ("wine",)])})
