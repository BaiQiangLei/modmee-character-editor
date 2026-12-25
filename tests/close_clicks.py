"""A click made in the same moment as F5 is done, and F5 always closes (modmee.ini close_clicks=1; found in #141).

Up to 0.42.5 the tick closed F5 first and took the waiting clicks afterwards: a game that stood still for a moment read both in
one tick, and the click was gone. Here the tick's own lines run with the real close gate (wear_ui.inc) and the real lock of the
menu's thread. The rest of the tick is a stand-in: closed - the clicks are dropped, open - they are done.

And a close that waits for clothes is never forgotten (f5_close_kept=1, 0.42.7): up to 0.42.6 F5 stayed open without a word when
something changed in those seconds.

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
struct Config { bool close_clicks = true, panel_handover = true, f5_close_sure = true, f5_close_kept = true, pad = true, pad_lock = true; } g_cfg;
void tk_lap(const char*) {}
namespace script_moves { bool between() { return false; } }  // F5's copy is made again from another script: script_moves.py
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
    // (as WdFitting::owner and current: it belongs to this copy, this character, this load and this outfit)
    bool current() const
    {
        return on && g_cc.open && !g_pe.on && g_subj.on && g_subj.ptr == actor && who == g_cc_who && load == g_load_over_gen && gen == g_wd_gen;
    }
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
        if (e.a == 88 || e.a == 89) g_wd_fitting.on = true, g_wd_fitting.gen = ++g_wd_gen, g_wd_fitting.selected.kinds[3] = {e.a};  // another one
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
bool close_kept = true;
void fresh() {
    g_cc = {}, g_cc.open = true, g_wd_fitting = {}, g_wd_close_fit = {}, g_cpad = {}, g_cfg = {};
    g_cfg.f5_close_kept = close_kept;
    g_wd_gen = 5, g_cc_who = 1, g_load_over_gen = 0, g_subj = {}, g_pe = {}, g_wd_outer = {};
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
// F5 waits for the piece just picked (card 77), and then something else happens
int waits_then(void (*change)(), int most = 400) {
    fresh(); click(77); step(true); step(); step();
    if (!g_cc.open || !g_wd_close_fit.actor) return -2;
    change();
    return until_closed(most);
}
int kept_checks(bool kept) {
    // (what the code of 0.42.6 does with f5_close_kept=0: it forgets the close)
    auto all = [&](int ticks, int from, int to, const char* what) {
        want((kept ? ticks >= from && ticks <= to : ticks == -1) && toggles == (kept ? 1 : 0), what);
    };
    all(waits_then([] { g_subj.ptr = 8; }), 1, 1, "the copy of the character is made again while F5 waits for a piece: it closes");
    all(waits_then([] { g_cc_who = 2; }), 1, 1, "... the other character came: it closes");
    all(waits_then([] { ++g_load_over_gen; }), 1, 1, "... a saved game was loaded: it closes");
    all(waits_then([] { ++g_wd_gen, g_wd_fitting.on = false; }), 1, 1, "... the outfit changed by itself: it closes");
    all(waits_then([] { g_cc.cmp = true; }), 1, 1, "... before and after are compared: it closes");
    all(waits_then([] { g_subj.on = false; }), 1, 1, "... the copy is away: it closes");
    all(waits_then([] { g_pe.on = true; }), 1, 1, "... a person of the world is being edited: it closes, or asks its question");
    // another piece is picked: F5 waits for that one, and the whole wait gets no longer
    int ticks = waits_then([] { click(88); step(); step(); }, 30);
    want(g_cc.open && ticks == -1, "another piece is picked while F5 waits: it waits for that one");
    if (kept) want(g_wd_close_fit.actor != 0, "... and the close is still asked");
    g_wd_fitting.on = false; step();
    want(kept ? !g_cc.open && toggles == 1 && did({77, 88}) : g_cc.open, kept ? "... and closes when it is on" : "... and has forgotten the close");
    all(waits_then([] { click(88); step(); }), 150, 180, "... or three seconds after F5 was pressed, when it does not go on");
    // somebody picks one piece after the other
    fresh(); click(77); step(true);
    for (ticks = 1; g_cc.open && ticks < 900; ++ticks) { if (ticks % 20 == 0) click(88 + ticks / 20 % 2); step(); }
    want(kept ? ticks <= 186 && toggles == 1 : ticks == 900, "one piece after the other: F5 closes three seconds after it was pressed");
    // many extra layers
    fresh(); g_wd_outer.until = g_now + 14; click(77); step(true);
    ticks = until_closed(1200);
    want(kept ? ticks > 270 && ticks <= 302 : ticks > 800, "extra layers that take 14 seconds: F5 closes after five");
    // a second press skips the wait, also in the tick in which something changes
    fresh(); click(77); step(true); step(); click(88); step(); step(); step(true); step();
    want(kept ? !g_cc.open && toggles == 1 : true, "pressed again after another piece was picked: it closes at once");
    fresh(); click(77); step(true); step(); ++g_wd_gen, g_wd_fitting.gen = g_wd_gen; step(true);
    want(kept ? !g_cc.open && toggles == 1 : true, "... also in the very tick");
    // what F5 asks stays a question: it does not close over it
    fresh(); refusals = 1; click(77); step(true); step(); g_pe.on = true;
    for (int i = 0; i < 30; ++i) step();
    want(g_cc.open && toggles == (kept ? 1 : 0), "changes of a person that are not saved: F5 asks once and stays open");
    // closed by something else while it waited: nothing is left over that would close the next one
    fresh(); click(77); step(true); step(); g_cc.open = false; step(); step(); g_cc.open = true; g_wd_fitting.on = false;
    for (int i = 0; i < 30; ++i) step();
    want(g_cc.open && toggles == 0, "F5 was closed by something else meanwhile: the next one stays open");
    return failed != 0;
}
int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "kept") return kept_checks(true);
    if (argc > 1 && std::string(argv[1]) == "forgotten") { close_kept = false; return kept_checks(false); }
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
    kept = subprocess.run([tmp + "/test", "kept"], timeout=60).returncode
    forgotten = subprocess.run([tmp + "/test", "forgotten"], timeout=60).returncode
assert now == 0, "with close_clicks=1"
assert old == 0, "with close_clicks=0"
assert kept == 0, "with f5_close_kept=1"
assert forgotten == 0, "with f5_close_kept=0"
print("PASS a click made together with F5 counts, F5 always closes, and a close that waits for clothes is not forgotten")
