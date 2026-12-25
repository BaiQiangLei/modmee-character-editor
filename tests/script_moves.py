#!/usr/bin/env python3
"""F5's copy belongs to a game script that runs the mod (script_moves.inc: f5_best_script, f5_follows_script).

The mod gets one turn per picture, inside whichever game script comes first, and F5's copy can only be touched from the script
that made it. In players' logs of 0.23 to 0.42.0 another script came first a few seconds after F5 had opened, and F5 answered
once or twice a second until it was closed. Here the plugin's own text runs (creator.inc, plugin.cpp, script_moves.inc) in a
small stand-in for the game: one script has the turn in each picture, and a copy touched from another one stops the test.
Red on 0.42.6: there F5 never gets out of it, and the next visit begins with the same script again. (The counting alone:
script_share.py.)
"""
import pathlib
import subprocess
import sys
import tempfile

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1])
src = root / "source/src"
creator, plugin = (src / "creator.inc").read_text(), (src / "plugin.cpp").read_text()
later = (src / "script_moves.inc").exists()


def cut(text, first, end, keep_end=False):
    i = text.index(first)
    j = text.index(end, i)
    return text[i:j + len(end) if keep_end else j]


def body(text, first):
    return cut(text, first, "\n}\n", True)


def line(text, first):
    return cut(text, first, "\n", True)


tick = body(creator, "void cc_doll_tick()\n{")
world = cut((root / "tests/editor_copy.py").read_text(), "int checks = 0, wrong = 0;", "// ---- the rest of the plugin")
asks_who = "uintptr_t current_program(int& slot) { slot = 0; return running; }"
assert asks_who in world
world = world.replace(asks_who, "int asked_who = 0;\n" + asks_who.replace("slot = 0;", "slot = 0, ++asked_who;"))
leaves = cut(tick, "        // Two people of the same model share a who key", "            editor_pose::stop();\n")
asks = line(tick, "        const bool attempt=")
owner = cut(plugin, "    if (g_subj.on) {\n        // (12-11, the owner's fight", "    if (ini_look_back())\n")
counts = cut(plugin, '    STEADY("script program", prog_note(););\n', '    tk_lap("script program");\n')
reads = line(plugin, "        const bool on = v ==") + cut(plugin, "        for (const MendKey& s : MEND_0427_KEYS)\n", "                c.*s.at = on;\n", True) + \
    line(plugin, '        if (k == "f5_best_script")') if later else ""
# F5's clicks come out of the queue, and between two copies the turn ends there (what else asks for the clicks in cc_tick is not needed)
clicks = cut(creator, "    std::vector<CcEv> evs;\n    {\n        std::unique_lock<std::mutex> lk(g_ccui.mx, std::defer_lock);\n", "    g_panel_loading.store(false);\n", True) + \
    (cut(creator, "    if (script_moves::between()) {", "\n    }\n", True) if later else "")

fixture = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <atomic>
#include <mutex>
#include <string>
#include <utility>
#include <vector>
namespace vise { struct NativeHandle { uint64_t lo = 0, hi = 0; bool valid() const { return lo || hi; } }; struct Vec3 { float x = 0, y = 0, z = 0; }; }
using vise::NativeHandle;
using DWORD = unsigned long;
struct Item { uint32_t h = 0; };
struct SpawnTask { uintptr_t prog = 0; };
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0xd15ea5e0;
constexpr uint64_t CC_DOLL_MODEL = 0x6B13, CC_DOLL_JASON = 0xFBF1, PED_TASK_TYPE_HASH = 1;
''' + world + r'''
struct Config { bool editor_copy_watch = true, f5_follows_script = true, f5_best_script = true, f5_worst_script = false; } g_cfg;
struct MendKey { const char* key; bool Config::* at; };
constexpr MendKey MEND_0427_KEYS[] = {{"f5_best_script", &Config::f5_best_script}, {"f5_follows_script", &Config::f5_follows_script}};
void setting(const std::string& k, const std::string& v)   // one line of modmee.ini
{
    [[maybe_unused]] Config& c = g_cfg;
''' + reads + r'''
}
#define STEADY(what, ...) __VA_ARGS__
uintptr_t story = 0;   // the script of the game's story
template <class T> bool rd(uintptr_t a, T& v) { v = T(story && a == story + 0x10 ? 0xE435BF6C : a >> 4); return true; }   // the number of a script's name
struct { bool open = false; } g_cc;
struct { bool held = false; } g_ccam;
uint32_t g_who_played = PERSCHAR_LUCIA;
struct Subj { bool on = false, tick = false, cross = false; uintptr_t ptr = 0, owner = 0; NativeHandle h; uint32_t who = 0, real_who = 0; double seen = 0, since = 0; } g_subj;
struct { bool on = false; int session = 0; } g_pe;
enum class OlState { Off, Busy, Back, On };
struct { OlState st = OlState::Off; uint32_t who = 0; double next = 0; uint32_t coll = 0; } g_ol;
bool ol_busy() { return g_ol.st != OlState::Off && g_ol.st != OlState::On; }
void ol_drop(uint32_t&) {}
bool g_ol_picked_in_subj = false, g_ol_own_asked = false, g_wd_changed_in_subj = false;
bool asking = false, importing = false;
bool wd_copy_asking() { return asking; }
uint64_t look_wanted = 0;   // the person of the other sex whose look is on
uint64_t cc_doll_look_want(uint32_t, uint64_t, bool) { return look_wanted; }
bool coll_valid(uint32_t c) { return c != 0xFFFFFFFF; }
void coll_release(uint32_t& c) { c = 0xFFFFFFFF; }
void hh_clear_targets() {}
bool tw_other_thread() { return false; }
void cc_cam_lamp() {}
void wd_copy_reset() {}
uintptr_t g_doll_leaving = 0;
void doll_forget(uintptr_t) {}
void cc_env_sync(NativeHandle, uintptr_t, uint64_t) {}
double g_cc_made_sweep_at = 0;
int orphans = 0;
void cc_orphan_add(NativeHandle, uintptr_t, uint64_t, double, bool, uintptr_t) { ++orphans; }
bool same_h(NativeHandle a, NativeHandle b) { return a.valid() && a.lo == b.lo && a.hi == b.hi; }
std::map<uintptr_t, bool> cannot;   // scripts that cannot make a person
uint32_t program_token(uintptr_t p, uint64_t) { return !cannot[p]; }
''' + cut(plugin, "struct ProgStat {\n", "std::string prog_text()") + line(plugin, "bool prog_frequent()") + \
    cut(creator, "struct CcDoll {\n", "} g_doll;\n", True) + r'''
int closes = 0;
void ch_left(const CcDoll&, bool relook, bool) { closes += !relook; }
namespace copy_warm { void leaves(const CcDoll&, bool, bool) {} }
void cc_doll_alone(CcDoll&) {}
namespace keys_kept { int looked = 0; void note() { ++looked; } }   // the keys are looked at for F5: tests/keys_kept.py
''' + ('#include "core/script_share.hpp"\n#include "script_moves.inc"\nbool script_moves::import_on() { return importing; }\n' if later else "") + r'''
int turns_f5 = 0, copies = 0;
std::vector<double> made_at;
void copy_tick()
{
    CcDoll& d = g_doll;
''' + cut(tick, "    if (d.st == CcDoll::Off) {\n", "    if (d.st == CcDoll::Ask) {\n") + r'''
    if (d.st == CcDoll::Ask) {
''' + asks + r'''
        if (!attempt || cannot[running]) return;
''' + ('        logf("stand-in: asked for a copy %s", script_moves::asked_from().c_str());\n' if later else "") + r'''        Body& b = arrives(d.made_of(), running, true);
        d.look = look_wanted;
        d.h = b.h, d.owner = running, d.ptr = b.at, d.at = g_now, d.st = CcDoll::Setup;
        return;
    }
    if (!in_owner_script(d.owner)) return;
    if (d.st == CcDoll::Setup) {   // dressed and shown half a second later
        if (g_now - d.at < 0.5) return;
        d.st = CcDoll::On, d.ptr_next = 0;
        ++copies, made_at.push_back(g_now);
        if (d.model) { g_pe.on = true, g_pe.session = 1; return; }
        const uint32_t real = g_subj.real_who ? g_subj.real_who : g_who_played;
        g_subj = Subj{};
        g_subj.on = g_subj.tick = true, g_subj.ptr = d.ptr, g_subj.owner = d.owner, g_subj.h = d.h, g_subj.who = d.who, g_subj.real_who = real, g_subj.seen = g_subj.since = g_now;
        if (!d.hinted) g_wd_changed_in_subj = g_ol_picked_in_subj = false;   // as at the copy's arrival in creator.inc
        g_who_played = d.who;
        return;
    }
    if (d.st == CcDoll::On) {
        const bool gone = !exists(d.h);
''' + cut(tick, "        // A look of the other sex came or went", "        // Two people of the same model share a who key") + leaves + r'''
            if (g_subj.on) {
                const uint32_t real = g_subj.real_who;
''' + cut(tick, "                if (relook && g_ol.who == d.who) {", "                if (!relook && !gone && d.ptr && g_subj.who == real && real == PERSCHAR_JASON") + \
    cut(tick, "                if (!relook)  // (made again for another look", "                g_subj = Subj{};\n", True) + r'''
                g_subj.real_who = real;
                g_who_played = real;
            }
''' + cut(tick, "            if (coll_valid(d.coll))\n                coll_release(d.coll);\n            ch_left(d, relook, gone);", "            d = n;\n        }\n", True) + r'''
    }
}
// F5's clicks: put into the queue by its own thread, taken out of it in the mod's turn (cc_tick)
struct CcEv { int n = 0; };
struct { std::mutex mx; std::vector<CcEv> ev; } g_ccui;
std::atomic<uint64_t> g_editor_beat{0};
std::atomic<bool> g_panel_loading{false};
uint64_t GetTickCount64() { return uint64_t(g_now * 1000); }
bool cc_panel_lock(std::unique_lock<std::mutex>& lk) { return lk.try_lock(); }
void tk_lap(const char*) {}
struct Done { int n; uint32_t who; bool copy; };
std::vector<Done> done;
void f5_works()
{
''' + clicks + r'''
    ++turns_f5;
    for (const CcEv& e : evs) done.push_back({e.n, g_who_played, g_subj.on});
}
void mod_tick()
{
''' + counts + r'''''' + owner + r'''
    if (g_cc.open) f5_works();   // the menu, the clicks, the camera: all of F5 comes after the wait above
    copy_tick();
}
// one turn a picture: `lead` has it, and `other` in every n-th
uintptr_t lead = 0xA1, other = 0xB1;
int nth = 8, picture = 0, phase = 0;
double fps = 30;
void runs(double seconds, std::function<void()> each = {})
{
    for (double t = 0; t < seconds; t += 1 / fps) {
        g_now += 1 / fps;
        running = ++picture % nth ? lead : other;
        mod_tick();
        if (each) each();
    }
    running = 0;
}
void falls_behind() { lead = lead == 0xA1 ? 0xB1 : 0xA1, other = lead == 0xA1 ? 0xB1 : 0xA1, nth = 21; }   // log 0.41.1: a turn every 0.7 s
struct Told { int n = 0, own = 0, all = 0; double stood = 0, rate = 0, pause = 0; };
Told told()   // the log's lines about how often F5 had a turn: how many, and the numbers of the last one
{
    Told t;
    for (const auto& l : said_lines)
        if (const auto at = l.find("the copy stood for "); at != l.npos) {
            void* script;
            unsigned number;
            ++t.n;
            assert(sscanf(l.c_str() + at, "the copy stood for %lf s, its game script %p (number %x) had %d of the mod's %d turns: %lf a second, the longest pause %lf s",
                          &t.stood, &script, &number, &t.own, &t.all, &t.rate, &t.pause) == 7);
        }
    return t;
}
double per_second(double seconds) { const int from = turns_f5; runs(seconds); return (turns_f5 - from) / seconds; }
void fresh(const char* name)
{
    scene = name;
    g_now += 5000, pool.clear(), said_lines.clear(), made_at.clear();
    g_doll = CcDoll{}, g_subj = Subj{}, g_pe = {}, g_cc.open = false, g_ol = {}, g_cfg = {}, g_progs.clear(), cannot.clear();
    g_prog_win = g_now, look_wanted = 0, asking = importing = false, g_wd_changed_in_subj = g_ol_picked_in_subj = false;
    story = 0, lead = 0xA1, other = 0xB1, nth = 8, fps = 30, picture = phase, turns_f5 = copies = deletes = orphans = closes = 0;
    g_who_played = PERSCHAR_LUCIA, g_ccui.ev.clear(), done.clear();
''' + ('    script_moves::g_turns = {}, script_moves::g_left = {}, script_moves::g_move = {}, script_moves::g_stood = {};\n' if later else '') + r'''    arrives(0x1A50, 0, false);
    runs(9);
}
void toggle() { g_cc.open = !g_cc.open, g_doll.want = g_cc.open, g_doll.want_who = g_who_played, g_doll.up = 0; }

void scenes()
{
    fresh("an ordinary visit");
    toggle();
    runs(120);
    WANT(copies == 1 && deletes == 0 && g_subj.on && g_subj.owner == 0xA1);
    WANT(per_second(10) > 24);
    toggle(), runs(1);
    WANT(deletes == 1 && closes == 1 && !g_subj.on && pool.size() == 1);
    runs(20);
    {
        const Told t = told();   // the log says once how often F5 had a turn
        WANT(t.n == 1 && t.stood > 128 && t.stood < 131 && t.rate > 25 && t.rate < 27 && t.pause < 0.1 && t.own * 8 > t.all * 7 - 16 && t.own < t.all);
    }
    toggle(), runs(1.5), toggle(), runs(3);
    WANT(copies == 2 && told().n == 1);   // F5 was open for a moment only

    fresh("F5 is closed: the game is asked once a picture which script runs");
    {
        const int from = picture;
        asked_who = 0, runs(20);
        WANT(picture - from >= 600 && asked_who == picture - from);
    }

    // ---- f5_best_script: the script the copy is made from
    fresh("the script that left F5 waiting is not taken again");
    g_cfg.f5_follows_script = false;
    toggle(), runs(4);
    WANT(g_subj.owner == 0xA1);
    falls_behind(), runs(10), toggle(), runs(3);
    WANT(copies == 1 && deletes == 1 && !g_subj.on);
    for (int visit = 2; visit < 5; ++visit) {
        lead = 0xA1, other = 0xB1, nth = 3, runs(20);   // F5 closed: it has two thirds of the turns again, the other one a third
        toggle(), runs(4);
        WANT(copies == visit && g_subj.owner == 0xB1);
        toggle(), runs(3);
    }

    fresh("the script that ran most until a moment ago");
    g_cfg.f5_follows_script = false;
    runs(60), falls_behind(), nth = 8, runs(1.8);   // 0xA1 had seven of eight turns, now 0xB1 has them
    toggle(), runs(3);
    WANT(copies == 1 && g_subj.owner == 0xB1);

    for (const double visit : {15., 8.}) {
        fresh("another script runs most for a moment, but F5 was quick on this one before");   // as after a change of character
        g_cfg.f5_follows_script = false;
        toggle(), runs(visit), toggle(), runs(5);
        const auto shared = [&] { nth = (picture + 1) % 5 < 2 ? 1 : 1 << 30; };   // it has two turns of five, the other one three
        lead = 0xB1, other = 0xA1, shared(), runs(4, shared), toggle(), runs(2, shared);
        lead = 0xA1, other = 0xB1, nth = 21, runs(2);   // and then the other one goes to sleep
        const bool known = visit > 10;   // (eight seconds say too little)
        WANT(copies == 2 && g_subj.owner == uintptr_t(known ? 0xA1 : 0xB1) && said("and was quick on it before") == known);
        WANT((per_second(10) > 24) == known);
    }

    for (const uintptr_t who : {0xA1, 0}) {
        fresh("the game's story script is taken from the first visit on, also when another one runs more just then");
        g_cfg.f5_follows_script = false, story = who;
        const auto shared = [&] { nth = (picture + 1) % 5 < 2 ? 1 : 1 << 30; };   // it has two turns of five, as shortly after a change of character
        lead = 0xB1, other = 0xA1, shared(), runs(4, shared), toggle(), runs(2, shared);
        lead = 0xA1, other = 0xB1, nth = 21, runs(2);   // and then the other one goes to sleep
        WANT(copies == 1 && g_subj.owner == uintptr_t(who ? 0xA1 : 0xB1) && said("it is the game's story script") == bool(who));
        WANT((per_second(10) > 24) == bool(who));
        toggle(), runs(3), toggle();
        for (int visit = 2; who && visit < 5; ++visit) {
            runs(4);
            WANT(copies == visit && g_subj.owner == 0xA1);
            lead = 0xB1, other = 0xA1, nth = 21, runs(8);   // F5 has to wait for it once: it is taken again all the same
            WANT(said("has not run the mod"));
            lead = 0xA1, other = 0xB1, nth = 3, runs(1), toggle(), runs(20), toggle();
        }
    }

    for (const uintptr_t who : {0xA1, 0}) {
        fresh("one turn of the game's story script is enough");   // seen in the game: the other one had 98 of 106, and F5 was slow for 45 s
        g_cfg.f5_follows_script = false, story = who;
        lead = 0xB1, other = 0xA1, nth = 13, runs(6), toggle(), runs(2);
        lead = 0xA1, other = 0xB1, nth = 21, runs(2);
        WANT(copies == 1 && g_subj.owner == uintptr_t(who ? 0xA1 : 0xB1));
        WANT((per_second(10) > 24) == bool(who));
        toggle(), runs(3), lead = other = 0xB1, runs(3), said_lines.clear(), toggle(), runs(3);   // it has gone: nobody waits for it
        WANT(copies == 2 && g_subj.owner == 0xB1 && !said("it is the game's story script"));
    }

    fresh("nobody waits longer for a copy than before");
    for (int shared = 2; shared < 7; ++shared) {
        nth = shared, runs(7);
        const double from = g_now;
        const size_t n = made_at.size();
        toggle(), runs(4);
        WANT(made_at.size() == n + 1 && made_at.back() - from < 1);
        toggle(), runs(2);
    }

    fresh("no script that can make a person runs often");
    cannot[0xA1] = true, nth = 60, runs(9);
    toggle(), runs(5);
    WANT(copies == 1 && g_subj.owner == 0xB1);

    fresh("f5_best_script=0");
    g_cfg.f5_best_script = g_cfg.f5_follows_script = false;
    toggle(), runs(4), falls_behind(), runs(10), toggle(), runs(3);
    lead = 0xA1, other = 0xB1, nth = 3, runs(20), toggle(), runs(4);
    WANT(copies == 2 && g_subj.owner == 0xA1);   // as in 0.42.6

    // ---- f5_follows_script: a new copy when that script goes to sleep
    fresh("another script comes first from the fourth second on");
    toggle();
    runs(4);
    g_wd_changed_in_subj = g_ol_picked_in_subj = true;   // something was picked in this visit
    falls_behind();
    WANT(per_second(1.2) < 6);
    runs(6);
    const double after = per_second(20);
    if (after < 20) printf("  F5 has %.1f turns a second\n", after);
    WANT(after > 20);
    WANT(copies == 2 && deletes == 1 && orphans == 1 && g_subj.on && g_subj.owner == 0xB1 && g_cc.open);
    WANT(closes == 0 && g_wd_changed_in_subj && g_ol_picked_in_subj);   // it still counts at the close
    WANT(g_subj.real_who == PERSCHAR_LUCIA && g_subj.who == PERSCHAR_LUCIA && g_doll.hinted);
    WANT(made_at.size() == 2 && made_at[1] - made_at[0] < 4 + 2.2 + 1);   // two seconds of it, its script's next turn, and a new copy
    WANT(said("made again from a script that runs often") && said("not tried in the game yet") && said("the same body, from another game script"));
    toggle(), runs(2);
    WANT(!g_subj.on && deletes == 2 && pool.size() == 1 && closes == 1);
    toggle(), runs(3);
    WANT(g_subj.on && copies == 3);

    fresh("clicks and the other lead");   // Lucia is played, Jason stands in F5
    toggle(), g_doll.want_who = PERSCHAR_JASON, runs(4);
    WANT(g_subj.on && g_subj.who == PERSCHAR_JASON && g_subj.real_who == PERSCHAR_LUCIA);
    falls_behind();
    {
        int n = 0;
        done.clear();
        const int first = picture - turns_f5 - keys_kept::looked;
        runs(12, [&] { g_ccui.ev.push_back({++n}); });   // one click in every picture, also while there is no copy
        runs(0.2);   // the last ones are taken in the next turn of its script
        WANT(picture - turns_f5 - keys_kept::looked == first);   // and in every picture the keys are looked at, by F5 or for it
        WANT(copies == 2 && n > 300 && int(done.size()) == n);
        bool order = true, his = true;
        for (size_t i = 0; i < done.size(); ++i) order = order && done[i].n == int(i) + 1, his = his && done[i].copy && done[i].who == PERSCHAR_JASON;
        WANT(order);   // none lost, none twice
        WANT(his);     // none on the played one, who is somebody else
    }

    fresh("a slow computer, twelve pictures a second");
    fps = 12, toggle(), runs(4), falls_behind(), runs(12);
    WANT(copies == 2 && per_second(10) > 9);

    fresh("a few turns a second, and no long pause");   // our own starts of the game: a whole visit like that, and nothing in the log
    g_cfg.f5_follows_script = false;
    toggle(), runs(4), falls_behind(), nth = 8, runs(60), toggle(), runs(3);
    {
        const Told t = told();
        WANT(copies == 1 && !said("has not run the mod") && t.n == 1 && t.rate > 3 && t.rate < 7 && t.pause > 0.2 && t.pause < 0.4);
    }
    lead = 0xA1, other = 0xB1, nth = 3, runs(20), toggle(), runs(4);   // it has most of the turns again, and is not taken again
    WANT(copies == 2 && g_subj.owner == 0xB1);
    g_cfg.f5_follows_script = true, lead = 0xB1, other = 0xA1, nth = 8, runs(4), falls_behind(), nth = 8, runs(8);
    WANT(copies == 3 && g_subj.owner == 0xA1 && !said("has not run the mod") && per_second(10) > 24 && told().n == 2);

    fresh("the game's story script goes to sleep itself");   // never seen; the new copy does not go back to it
    story = 0xA1, toggle(), runs(4), falls_behind(), runs(10);
    WANT(copies == 2 && g_subj.owner == 0xB1 && per_second(10) > 20);

    fresh("a short gap of one second");
    toggle(), runs(4), falls_behind(), runs(1);
    lead = 0xA1, other = 0xB1, nth = 8, runs(30);
    WANT(copies == 1 && deletes == 0 && g_subj.owner == 0xA1);

    fresh("the turns are shared");   // a third of them is enough for F5
    toggle(), runs(4), falls_behind(), nth = 3, runs(60);
    WANT(copies == 1);

    fresh("the other script cannot make a person");
    cannot[0xB1] = true;
    toggle(), runs(4), falls_behind(), runs(60);
    WANT(copies == 1 && deletes == 0 && g_subj.owner == 0xA1 && g_subj.on);

    for (int what = 0; what < 2; ++what) {
        fresh(what == 0 ? "his look machine is at work" : "a look comes from a file");
        toggle(), runs(4), falls_behind();
        what == 0 ? (g_ol.st = OlState::Busy, true) : importing = true;
        runs(12);
        WANT(copies == 1 && deletes == 0);
        importing = false, g_ol.st = OlState::Off;
        runs(4);
        WANT(copies == 2 && g_subj.owner == 0xB1);
    }

    fresh("clothes are on their way onto the copy");   // four seconds are left to them
    toggle(), runs(4), falls_behind(), asking = true, runs(5);
    WANT(copies == 1 && deletes == 0);
    runs(4);
    WANT(copies == 2);

    fresh("his own look was asked back");   // the played one still wears the other one, and a new copy would come in that
    toggle(), runs(4), falls_behind(), g_ol_own_asked = true, runs(30);
    WANT(copies == 1 && deletes == 0);
    g_ol_own_asked = false;

    fresh("Jason wears another man's look");
    g_who_played = PERSCHAR_JASON;
    toggle(), runs(4), falls_behind();
    g_ol.st = OlState::On, g_ol.who = PERSCHAR_JASON;
    double left = 0;
    runs(12, [&] { if (!left && deletes == 1) left = g_now; });
    WANT(copies == 2 && left > 0 && g_ol.next >= left + 7.9);   // it must not start on the played one in between
    g_who_played = PERSCHAR_LUCIA;

    fresh("a look of the other sex stays the body");
    look_wanted = 0x9999;
    toggle(), runs(4), falls_behind();
    uint64_t hint = 0;
    runs(12, [&] { if (deletes == 1 && !hint) hint = g_doll.hint; });
    WANT(copies == 2 && hint == 0x9999 && g_doll.look == 0x9999);

    fresh("whoever makes the copy falls behind four seconds later");
    toggle();
    {
        double at = 0;
        int seen = 0;
        runs(1200, [&] {
            if (copies != seen) seen = copies, at = g_now;
            if (at && g_now - at > 4 && g_subj.owner == lead) falls_behind();
        });
        WANT(copies <= 1 + 2 * 3 + 1);   // three in ten minutes
        double least = 1e9;
        for (size_t i = 2; i < made_at.size(); ++i) least = std::min(least, made_at[i] - made_at[i - 1]);   // from the first move on
        if (least < 9.5) printf("  %%d copies, %%.1f s apart at least\n", copies, least);
        WANT(!%d || (copies > 2 && least >= 9.5));   // the copies stand half a second after they were asked for
    }

    fresh("F5 closed and opened again just after");   // the ordinary script has nearly all turns again: the copy is its own
    toggle(), runs(4), falls_behind(), runs(6);
    WANT(copies == 2);
    toggle(), lead = 0xA1, other = 0xB1, nth = 8, runs(7), toggle(), runs(3);
    WANT(copies == 3 && g_subj.owner == 0xA1);

    fresh("F5 is closed in the picture in which the copy would go");
    toggle(), runs(4), falls_behind();
    runs(15, [&] { if (g_cc.open && deletes == 0 && running == 0xB1 && said("has not run the mod")) toggle(); });
    runs(3);
    WANT(!g_cc.open && deletes == 1 && copies == 1 && closes == 1 && pool.size() == 1);

    fresh("the script it goes to has no turn any more");
    toggle(), runs(4), falls_behind();
    runs(15, [&] { if (deletes == 1 && lead == 0xB1) lead = 0xC1, other = 0xA1; });
    WANT(copies == 2 && g_subj.on && per_second(5) > 20);

    fresh("the game refuses the new copy");   // F5 works on the played one then, and the clicks do not wait for ever
    toggle(), runs(4), falls_behind();
    runs(12, [&] { if (deletes == 1) g_doll.want = false; });
    done.clear(), g_ccui.ev = {{1}, {2}}, runs(1);
    WANT(!%d || (copies == 1 && deletes == 1 && !g_subj.on && done.size() == 2));

    fresh("a person of the world in F5");   // a draft: never taken away
    g_doll.model = 0x77;
    toggle(), runs(4), falls_behind(), runs(30);
    WANT(copies == 1 && deletes == 0 && g_pe.on);

    // for a test in the game: the copy is made from the script that runs least, F5 stands still at once
    fresh("f5_best_script=2");
    setting("f5_best_script", "2"), setting("f5_follows_script", "0"), nth = 21, runs(5);
    toggle(), runs(4);
    WANT(copies == 1 && g_subj.owner == 0xB1 && per_second(10) < 3 && said("has not run the mod"));
    setting("f5_follows_script", "1"), runs(5);
    WANT(copies == 2 && deletes == 1 && g_subj.owner == 0xA1 && per_second(10) > 24);
    toggle(), runs(3), toggle(), runs(2);   // and with the next visit again
    WANT(copies == 3 && g_subj.owner == 0xB1);
    toggle(), setting("f5_best_script", "1"), runs(9), toggle(), runs(4);
    WANT(copies == 4 && g_subj.owner == 0xA1);

    fresh("f5_follows_script=0");
    g_cfg.f5_follows_script = false;
    toggle(), runs(4), falls_behind(), runs(30);
    WANT(copies == 1 && deletes == 0 && g_subj.owner == 0xA1);
}
int main(int argc, char** argv)
{
    // the other script has every n-th picture: which one a scene starts with must not matter (script_moves.py . 1: all 21 of them)
    for (phase = 0; phase < 21 && !wrong; phase += argc > 1 ? std::max(atoi(argv[1]), 1) : 7) scenes();
    printf("script_moves: %%d checks, %%d wrong\n", checks, wrong);
    return wrong ? 1 : 0;
}
'''.replace("%d ||", ("1" if later else "0") + " ||").replace("%%", "%")

with tempfile.TemporaryDirectory(prefix="script_moves_") as tmp:
    source, exe = pathlib.Path(tmp) / "script_moves.cpp", pathlib.Path(tmp) / "script_moves"
    source.write_text(fixture)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-Wno-everything", "-I", str(src), source, "-o", exe], check=True)
    sys.exit(subprocess.run([exe] + sys.argv[2:], timeout=300).returncode)
