"""The game never waits for the menu's own thread (modmee.ini panel_handover=1).

F5 is drawn by a thread of its own. It copies the view the game hands over, up to a thousand rows with their texts, and up to
0.42.4 it held the one lock of both threads meanwhile: when Windows took its processor away in the middle of that, the game
stood still until it had it back (`input and profile` 5 to 9 ms and `editor: rows to the screen` 10 ms in the runs of
23 December; that this was the cause is not proven).

Here the menu's thread loses its processor for 60 ms in the middle of every copy. The hand-over is the production code of both
threads: the menu's loop, its clicks, the end of cc_publish_rows and the tick's place for the clicks. Counted is the longest
time the game's thread spends in them; and the newest view, a closing and every click have to arrive.

    python3 tests/panel_handover.py [another tree]
"""
from pathlib import Path
import subprocess
import sys
import tempfile

import _in_time

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
src = root / "source/src"
creator = (src / "creator.inc").read_text()
later = "bool cc_panel_lock(" in creator


def cut(first, after, start=0):
    assert creator.count(first, start) >= 1, first
    i = creator.index(first, start)
    return creator[i:creator.index(after, i)]


view = (src / "core/view.hpp").read_text().replace("#pragma once\n", "", 1)
assert view.count("    std::vector<CcRow> rows;\n") == 1
view = view.replace("struct CcView {", """thread_local bool on_the_menus_thread = false;
std::atomic<int> copying{0};
struct LosesItsProcessor {  // in the middle of a copy, on the menu's thread only
    LosesItsProcessor() = default;
    LosesItsProcessor(const LosesItsProcessor&) {}
    LosesItsProcessor& operator=(const LosesItsProcessor&) {
        if (on_the_menus_thread) { ++copying; std::this_thread::sleep_for(std::chrono::milliseconds(60)); --copying; }
        return *this;
    }
    bool operator==(const LosesItsProcessor&) const { return true; }
};
struct CcView {""", 1).replace("    std::vector<CcRow> rows;\n", "    std::vector<CcRow> rows;\n    LosesItsProcessor gone;\n", 1).replace(
    '#include "menu.hpp"', '#include "core/menu.hpp"').replace('#include "', '#include "')
loop = cut("            DispatchMessageW(&m);\n        }\n", "        const CcView& v = g_ccw.v;\n        // Release outside").split("        }\n", 1)[1]
hand = cut("    finder_ui::draw(v);\n", "void cc_publish() { cc_publish_rows(nullptr, 0); }").split("\n", 1)[1]
clicks = cut("        cc_toggle();\n    }\n", "    g_editor_beat.store(GetTickCount64());  // the F5 window's input").split("    }\n", 1)[1]
code = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#include "spent.h"
#include "core/rows_pace.hpp"
using HANDLE = void*;
using HWND = void*;
constexpr int WM_NULL = 0;
""" + view + r"""
struct Config { bool panel_handover = true; } g_cfg;
void tk_lap(const char*) {}
uint64_t GetTickCount64() { return 1; }
std::atomic<int> woken{0};
int PostMessageW(HWND, int, int, int) { ++woken; return 1; }
std::atomic<uint64_t> g_panel_asked{0};
double g_now = 100;
modmee::RowsPace g_rows;
struct { bool open = false; } g_cc;
""" + cut("constexpr int CG_MAX", "std::atomic<HWND> g_cc_wnd{nullptr};") + "std::atomic<HWND> g_cc_wnd{&g_now};\n" + cut("struct CcUi {", "BOOL CALLBACK cc_enum") + r"""
struct { CcView v; } g_ccw;
struct { CgPub p; bool dirty = false; } g_cgw;
""" + cut("void cc_ev(int type, int a = 0, float f = 0)\n", "int cc_px(float v)") + (cut("// One of the menu's locks for the game's thread.", "// made: rows built earlier in this tick") if later else "") + r"""
int g_text = 0;          // what the rows say: the game's state
uint64_t g_import = 0;   // an import's own panel stands there
CcView built() {         // a page of clothes
    CcView v;
    v.open = g_cc.open;
    v.sel = g_text;
    v.rows.resize(300);
    for (auto& r : v.rows) r.text = "a jacket of the wardrobe with a long name", r.act = 7;
    v.rows[0].text = std::to_string(g_text);
    return v;
}
void cc_publish() {
    CcView v = built();
    const uint64_t built_from = uint64_t(g_text);
""" + hand + r"""
namespace script_moves { bool between() { return false; } }  // F5's copy is made again from another script: script_moves.py
std::vector<CcEv> got;   // the clicks the game has read
void clicks() {
""" + clicks + r"""
    got.insert(got.end(), evs.begin(), evs.end());
}
// The menu's thread: its loop without the window. It shows what it has (seen) and clicks now and then.
std::atomic<int> seen{-1}, clicking{0};
std::atomic<bool> seen_open{false};
int clicked = 0;
void menu() {
    on_the_menus_thread = true;
    while (!g_ccui.quit.load()) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
""" + loop + r"""
        seen = g_ccw.v.rows.empty() ? -1 : std::stoi(g_ccw.v.rows[0].text);
        seen_open = g_ccw.v.open;
        if (clicking.load() > 0) --clicking, cc_ev(editor_input::Surprise, ++clicked);
    }
}
double longest = 0;
void tick() {  // the game's thread: the clicks, then the rows when something changed or 0.1 s passed (rows_once)
    g_now += .02;
    const Spent t;
    clicks();
    if (g_cc.open && !g_rows.rest(g_now, uint64_t(g_text), false)) cc_publish();
    longest = std::max(longest, t.ms());
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
}
template <class F> bool within(int ms, F done) {
    for (const auto t = std::chrono::steady_clock::now(); !done();) {
        if (std::chrono::steady_clock::now() - t > std::chrono::milliseconds(ms)) return false;
        tick();
    }
    return true;
}
#define SAY(x, what) do { if (!(x)) { std::printf("FAIL: %s (line %d)\n", what, __LINE__); std::fflush(stdout); ++failed; } } while (0)
int failed = 0;
double busy(const char* what) {  // the page changes in nearly every tick, clicks come in
    longest = 0;
    got.clear();
    const int first = clicked;
    clicking = 40;
    for (int i = 0; i < 300; ++i) { if (i % 2) ++g_text; tick(); }
    const double ms = longest;
    SAY(within(20000, [] { return !clicking.load(); }), "the menu's thread stood still");
    const int last = g_text;
    SAY(within(20000, [&] { return seen.load() == last && !copying.load(); }), "the newest rows never reached the menu");
    tick();
    SAY(got.size() == size_t(clicked - first), "a click was lost");
    for (size_t i = 0; i < got.size(); ++i) SAY(got[i].a == first + int(i) + 1, "the clicks came in another order");
    std::printf("%s: the longest tick waited %.1f ms\n", what, ms);
    return ms;
}
int main() {
    std::thread other(menu);
    g_cc.open = true;
    cc_publish();
    SAY(within(20000, [] { return seen_open.load() && seen.load() == g_text; }), "F5 never opened");
    SAY(woken.load() == 1, "the hidden panel was not woken at the opening");
    const double now = busy("The menu's thread away for 60 ms in every copy");
    Spent::limit(now < 25, "the game does not wait for the menu's thread");

    // Closed while the menu's thread is in the middle of a copy: nothing is built for a closed menu, so it has to be told
    // by the tick after.
    for (int round = 0; round < 6; ++round) {
        g_cc.open = true, ++g_text;
        cc_publish();
        SAY(within(20000, [] { return seen_open.load() && copying.load() == 0; }), "F5 did not open again");
        ++g_text;
        cc_publish();
        for (int i = 0; i < 4000 && !copying.load(); ++i) std::this_thread::sleep_for(std::chrono::microseconds(100));
        SAY(copying.load() == 1, "the menu's thread did not copy");
        longest = 0;
        const Spent t;
        g_cc.open = false;
        cc_publish();
        const double ms = t.ms();
        Spent::limit(ms < 25, "the closing does not wait for the menu's thread");
        SAY(within(20000, [] { return !seen_open.load(); }), "the menu stayed open");
    }

    // The panel of an import stands there: the editor's rows never replace it.
    {
        std::this_thread::sleep_for(std::chrono::milliseconds(150));
        g_ccui.view.import_id = 5;
        const uint32_t was = g_ccui.view.ver;
        g_cc.open = true, ++g_text;
        for (int i = 0; i < 20; ++i) tick();
        SAY(g_ccui.view.import_id == 5 && g_ccui.view.ver == was, "the editor wrote over an import's panel");
        g_ccui.view.import_id = 0;
        SAY(within(20000, [] { return seen.load() == g_text; }), "the editor did not come back after an import");
    }
""" + (r"""
    g_cfg.panel_handover = false;
    SAY(busy("... with panel_handover=0") > 40, "panel_handover=0 does not wait as before");
""" if later else "") + r"""
    g_ccui.quit = true;
    other.join();
    if (const int end = Spent::end(failed)) return end;
    std::printf("PASS the menu's hand-over: the longest tick waited %.1f ms, every click, the newest rows and every closing arrived\n", now);
}
"""
with tempfile.TemporaryDirectory(prefix="panel-handover-") as tmp:
    exe = Path(tmp) / "panel_handover"
    made = subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread", "-I", str(src), "-I", str(Path(__file__).resolve().parent),
                           "-x", "c++", "-", "-o", str(exe)], input=code, text=True, capture_output=True)
    assert not made.returncode, made.stderr[:8000]
    _in_time.run(exe, tmp)
