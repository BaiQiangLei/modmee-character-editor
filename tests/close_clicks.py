"""A click made in the same moment as F5 is done, and F5 always closes (modmee.ini close_clicks=1; found in #141).

Up to 0.42.5 the tick closed F5 first and took the waiting clicks afterwards: a game that stood still for a moment read both in
one tick, and the click was gone. Here the tick's own lines run with the real close gate (wear_ui.inc) and the real lock of the
menu's thread. The rest of the tick is a stand-in: closed - the clicks are dropped, open - they are done.

    python3 tests/close_clicks.py [another tree]
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
src = root / "source/src"
creator = (src / "creator.inc").read_text()
wear = (src / "wear_ui.inc").read_text()
later = "struct CloseAfterClicks {" in creator


def cut(text, first, after):
    assert text.count(first) == 1, first
    i = text.index(first)
    return text[i:text.index(after, i)]


tick = cut(creator, "    if (pad_toggle && g_cc.open) cc_pad_closing(g_cpad.combo);\n", '    tk_lap("F5: the menu\'s clicks");\n')
the_x = cut(creator, "        if (e.type == 5) {\n            if (g_cc.open", "        if (variants::ui.page==variants::Browser::Preview")
esc = cut(creator, "                if (ph.b) cc_pad_closing(cpad::B);\n", "            }\n        }\n    }\n    cc_publish_rows(")
code = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#include "core/menu.hpp"
using CcEv = editor_input::Event;
struct Config { bool close_clicks = true, panel_handover = true, f5_close_sure = true, pad = true, pad_lock = true; } g_cfg;
void tk_lap(const char*) {}
void logf(const char*, ...) {}
uint64_t g_ms = 1000;
uint64_t GetTickCount64() { return g_ms; }
double g_now = 100;
// the editor, its copy of the character and the clothes just picked
using Outfit = std::vector<int>;
struct { bool open = true, cmp = false; } g_cc;
struct { bool on = true, tick = true; uintptr_t ptr = 7; uint32_t who = 1; int h = 1; } g_subj;
struct { bool on = false; } g_pe;
uint32_t g_cc_who = 1, g_load_over_gen = 0, g_wd_gen = 5, g_wd_cancel_gen = 0;
std::string g_cc_note, g_cc_later_note;
bool su_tryon_on() { return false; }
bool wd_additive(int) { return true; }
bool exists(int) { return true; }
Outfit capture(int) { return {}; }
struct Set { std::map<int, Outfit> kinds; bool has(int k) const { return kinds.count(k) != 0; } };
struct {
    bool on = false;  // a piece just picked still goes on
    uintptr_t actor = 7;
    uint32_t who = 1, gen = 5, load = 0;
    Set selected;
    struct { Set set; } before;
    bool current() const { return on; }
    bool missing(const Outfit&) const { return on; }
} g_wd_fitting;
struct { double until = 0; } g_wd_outer;
""" + cut(wear, "struct WdCloseWhenFitted {\n", "// Retry a hidden pick or a saved pick") + r"""
// the pad
namespace cpad { constexpr uint32_t RIGHT = 8, RB = 0x200, B = 0x2000; }
struct { uint32_t combo = cpad::RB | cpad::RIGHT, was = 0, closing = 0; uint64_t closing_until = 0; } g_cpad;
struct Hit { bool toggle = false, b = false; } ph;
""" + cut(creator, "void cc_pad_closing(uint32_t buttons)\n", "bool g_import_panel=false;") + r"""
// the menu
struct { std::mutex mx; std::vector<CcEv> ev; bool owed = false; } g_ccui;
""" + cut(creator, "bool cc_panel_lock(", "// made: rows built earlier in this tick") + r"""
void cc_publish() { g_ccui.owed = false; }
""" + cut((src / "rows_rest.inc").read_text(), "bool cc_rows_camera(", "// The tick of an open menu that was asked for nothing") + r"""
bool ch_hold() { return false; }
bool g_load_now = false, g_load_screen = false;
void tk_game_sample() {}
void cc_remember_entry() {}
int toggles = 0, refusals = 0;   // how often F5 was opened or closed; how often its question may keep it open still
uint32_t kept = 0;               // the pad's buttons the game must not take after the close
void cc_toggle() {
    ++toggles;
    if (g_cc.open && refusals) { --refusals; return; }
    g_cc.open = !g_cc.open;
    if (!g_cc.open) kept = g_cpad.closing;
}
""" + (cut(creator, "struct CloseAfterClicks {\n", "void cc_tick()\n{\n") if later else "") + r"""
std::vector<int> done;           // the clicks the menu has carried out
bool f5 = false, front = true, key_esc = false;
int at_the_end = 0;              // a click that comes while the tick is at work, just before its keys are read
void press(const std::vector<CcEv>& evs) {
    for (const CcEv& e : evs) {
""" + the_x + r"""
        done.push_back(e.a);
        if (e.a == 77) g_wd_fitting.on = true, g_wd_fitting.selected.kinds[3] = {77};  // a card: that piece goes on from here
    }
    if (at_the_end) g_ccui.ev.push_back(CcEv{4, at_the_end}), at_the_end = 0;
    if (key_esc || ph.b) {
""" + esc + r"""
    }
}
void tick() {
    g_now += 1 / 60.;
    g_ms += 17;
    if (g_cc.open) g_cpad.closing = 0;  // cc_menu_controls, in every frame
    bool pad_toggle = ph.toggle;
""" + tick + r"""
    if (!g_cc.open) return;
    press(evs);
}
// the keys and buttons of one tick
void step(bool key = false, bool pad = false, bool esc = false, bool b = false) {
    f5 = key, ph.toggle = pad, key_esc = esc, ph.b = b;
    tick();
    f5 = ph.toggle = key_esc = ph.b = false;
}
void click(int what, int type = 4) { g_ccui.ev.push_back(CcEv{type, what}); }
int failed = 0;
void want(bool right, const char* what) { if (!right) ++failed; printf("%s %s\n", right ? "PASS" : "FAIL", what); }
void fresh() {
    g_cc = {}, g_cc.open = true, g_wd_fitting = {}, g_wd_close_fit = {}, g_cpad = {}, g_cfg = {};
    g_ccui.ev.clear(), done.clear(), toggles = refusals = 0, kept = 0, at_the_end = 0;
    step();  // (what the round before left over)
    toggles = 0;
}
bool did(std::vector<int> all) { return done == all; }
// the menu's thread keeps its lock during f
template <class F> void busy(F&& f) {
    std::atomic<int> at{0};
    std::thread menu([&] { std::lock_guard<std::mutex> l(g_ccui.mx); at = 1; while (at == 1) std::this_thread::yield(); });
    while (!at) std::this_thread::yield();
    f();
    at = 2;
    menu.join();
}
int until_closed(int most) { for (int i = 1; i <= most; ++i) { step(); if (!g_cc.open) return i; } return -1; }
int main(int argc, char** argv) {
    const bool old = argc > 1;  // close_clicks=0
    fresh(); g_cfg.close_clicks = !old;
    click(11); click(12); step(true);
    if (old) {
        want(!g_cc.open && did({}), "close_clicks=0: as in 0.42.5, F5 closes first");
        fresh(); g_cfg.close_clicks = false;
        step(true); want(!g_cc.open && toggles == 1, "close_clicks=0: F5 closes in its tick");
        step(true); want(g_cc.open && toggles == 2, "close_clicks=0: F5 opens in its tick");
        click(13); step(false, false, true);
        want(!g_cc.open && did({13}), "close_clicks=0: Esc closes in its tick, after the clicks of that tick");
        return failed != 0;
    }
    want(did({11, 12}), "two clicks waited when F5 was pressed: both are done");
    want(g_cc.open ? until_closed(1) == 1 && toggles == 1 : did({11, 12}), "... and F5 closes one tick later, once");
    for (int i = 0; i < 20; ++i) step();
    want(!g_cc.open && toggles == 1, "... and stays closed");
    step(true);
    want(g_cc.open && toggles == 2, "F5 opens it again in its tick, with nothing left over");
    for (int i = 0; i < 20; ++i) step();
    want(g_cc.open && toggles == 2, "... and it stays open");

    fresh(); step(true);
    want(!g_cc.open && toggles == 1, "nothing waits: F5 closes in its tick");
    click(14); step(); step();
    want(!g_cc.open && did({}), "a click after the close does nothing");

    fresh(); click(15, editor_input::Rotate); click(1, editor_input::Zoom); step(true);
    want(!g_cc.open, "the camera turned with the mouse holds nothing up");

    fresh(); click(21);
    busy([] { step(true); step(); });
    want(g_cc.open, "the menu's thread is busy while a click waits: F5 waits too");
    step(); step();
    want(!g_cc.open && did({21}) && toggles == 1, "... the click is done, then F5 closes");

    fresh(); int ticks = 0;
    busy([&] { step(true); ticks = g_cc.open ? 1 + until_closed(60) : 1; });
    want(!g_cc.open && ticks <= 6, "the menu's thread never lets go: F5 closes all the same, within six ticks");

    fresh(); g_cfg.panel_handover = false; click(22); step(true); step();
    want(!g_cc.open && did({22}) && toggles == 1, "panel_handover=0: the same");

    fresh(); click(31, editor_input::Slider); step(true);
    for (ticks = 1; g_cc.open && ticks < 60; ++ticks) { click(31, editor_input::Slider); step(); }
    want(!g_cc.open && ticks <= 6 && done.size() >= 4, "a slider dragged without a rest: F5 closes within six ticks");

    fresh(); click(0, 5); step(true); step(); step();
    want(!g_cc.open && toggles == 1, "the X and F5 in one tick: closed once, and it stays closed");

    fresh(); click(41); g_cpad.was = g_cpad.combo; step(false, true);
    for (int i = 0; i < 9 && g_cc.open; ++i) step();
    want(!g_cc.open && did({41}) && toggles == 1, "the controller's buttons for closing: the click is done, then F5 closes");
    want(kept == g_cpad.combo, "... and the game does not get the buttons that are still held");
    fresh(); g_cpad.was = g_cpad.combo; step(false, true);
    want(!g_cc.open && kept == g_cpad.combo, "... nor when nothing waited");

    fresh(); at_the_end = 51; step(false, false, true);
    for (int i = 0; i < 9 && g_cc.open; ++i) step();
    want(!g_cc.open && did({51}) && toggles == 1, "Esc: a click that came in the middle of the tick is done, then F5 closes");
    fresh(); at_the_end = 52; g_cpad.was = cpad::B; step(false, false, false, true);
    for (int i = 0; i < 9 && g_cc.open; ++i) step();
    want(!g_cc.open && did({52}) && toggles == 1 && kept == cpad::B, "B on the controller: the same, and the game does not get the button");
    fresh(); step(false, false, true);
    want(!g_cc.open && toggles == 1, "Esc with nothing waiting closes in its tick");

    // a card clicked together with F5: the piece goes on first, as with a card clicked a moment before F5
    fresh(); click(77); step(true);
    for (int i = 0; i < 30; ++i) step();
    want(g_cc.open && did({77}), "a card clicked together with F5: F5 waits until the piece is on");
    g_wd_fitting.on = false; step();
    want(!g_cc.open && toggles == 1, "... and closes then");
    fresh(); click(77); step(true);
    ticks = until_closed(400);
    want(ticks > 150 && ticks < 200 && toggles == 1, "... or after three seconds, when it does not go on");
    fresh(); click(77); step(true); step(); step();
    want(g_cc.open, "... it still waits");
    step(true); step();
    want(!g_cc.open && toggles == 1, "... and F5 pressed again skips the wait");
    fresh(); click(77); step(); step(true); step();
    want(g_cc.open, "a card, then F5: it waits for the piece");
    g_wd_fitting.on = false; click(78); step();
    for (int i = 0; i < 9 && g_cc.open; ++i) step();
    want(!g_cc.open && did({77, 78}) && toggles == 1, "a click in the tick in which that wait ends is done too");

    fresh(); refusals = 1; click(61); step(true); step();
    want(g_cc.open && toggles == 1, "changes that are not saved: F5 asks once and stays open");
    for (int i = 0; i < 20; ++i) step();
    want(g_cc.open && toggles == 1, "... it does not answer its own question");
    step(true);
    want(!g_cc.open && toggles == 2, "... and the second press closes it");

    fresh(); front = false; click(71); step(true); step(); front = true;
    want(g_cc.open && toggles == 0, "another program's window is in front: F5 is not meant");
    return failed != 0;
}
"""
with tempfile.TemporaryDirectory(prefix="modmee-close-clicks-") as tmp:
    file = Path(tmp) / "test.cpp"
    file.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-w", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread",
                    "-I", str(src), str(file), "-o", tmp + "/test"], check=True)
    now = subprocess.run([tmp + "/test"], timeout=60).returncode
    old = subprocess.run([tmp + "/test", "old"], timeout=60).returncode
assert now == 0, "with close_clicks=1"
assert old == 0, "with close_clicks=0"
print("PASS a click made together with F5 counts, and F5 always closes")
