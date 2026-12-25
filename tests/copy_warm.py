"""F5 opened again: the clothes of its last copy stay loaded for a while (modmee.ini copy_warm=1; off by itself, a GUESS).

The game here is a small stand-in: a piece of clothing is in memory while a body wears it or a collection asks for it, falls
out the moment nobody does, and costs its picture 3.5 ms when it has to be loaded once more. Over it run the plugin's own
steps: dressing the copy, the close, the rules for letting go, the line in the log. Counted are the pieces loaded once more
at the second opening and the game's longest picture. That the real game's long pictures come from this loading only the game
can show; what is proven here is that nothing falls out while it is held, and that nothing stays held."""
import re
import subprocess
import tempfile
from pathlib import Path

from _group import stand_in

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
creator = (src / "creator.inc").read_text()
later = (src / "copy_warm.inc").exists()


def cut(first, end, keep=False, text=creator):
    i = text.index(first)
    j = text.index(end, i + len(first))
    return text[i:j + len(end) if keep else j]


def between(first, end):  # what stands between two lines: the hooks, empty in the old text
    i = creator.index(first) + len(first)
    return creator[i:creator.index(end, i)]


tick = cut("void cc_doll_tick()\n{", "\n}\n")
dressing = cut("        if (!gone && d.mir == 1 &&", "        if (!gone && !(g_pe.on && variants::ui.page==")
leaving = cut("            if (coll_valid(d.coll))\n                coll_release(d.coll);\n            ch_left(d, relook, gone);", "            d = n;\n", True)
assert dressing in tick and leaving in tick
came = between("        } else if (d.ptr && d.who) {\n", "            // F5 can open before the player has a verified base.")
opened = between("    cc_menu_controls();  // claim the opening frame and release the trainer page on close\n    if (g_cc.open) {\n", "        ++g_shape_starts;")
each = between('    tk_lap("the stand-in: who, walk");\n', "    cc_doll_tick();\n")
stopped = between("    if (coll_valid(d.coll))\n        coll_release(d.coll);\n", "    ch_left(d, false, true);\n")
unload = between("    holds_drop();\n", "    if (g_ccm.st)\n")
assert later == all("copy_warm::" in x for x in (came, opened, each, stopped, unload))

code = r'''
#include <algorithm>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>
''' + ('#include "core/copy_warm.hpp"\n#define LATER 1\n' if later else "#define LATER 0\n") + r'''
namespace vise { struct NativeHandle { uint64_t lo = 0, hi = 0; bool valid() const { return lo || hi; } }; }
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
struct SpawnTask {};
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0xd15ea5e0;
constexpr uint64_t CC_DOLL_MODEL = 0x6B13, CC_DOLL_JASON = 0xFBF1;
int failed = 0;
std::string scene;
void check(bool ok, const std::string& what) { std::printf("  %s: %s%s\n", ok ? "ok" : "FAILED", scene.c_str(), what.c_str()); failed += !ok; }
std::vector<std::string> lines;
void logf(const char* f, ...) { char b[2048]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); lines.push_back(b); }
std::string last(const char* what) { for (auto i = lines.rbegin(); i != lines.rend(); ++i) if (i->find(what) != i->npos) return *i; return {}; }

// ---- the game
double g_now = 100;
int64_t clock_us = 1;                    // the wall clock the pictures are measured with
std::set<uint32_t> memory;               // the pieces that are loaded
struct Coll { std::vector<Item> items; bool asked = false; };
std::map<uint32_t, Coll> colls;          // collections given out and not released
uint32_t coll_next = 0x10000;
bool no_colls = false, no_requests = false;
struct Body { std::vector<Item> wears; };
std::map<uint64_t, Body> bodies;
std::map<uint16_t, uint32_t> words;      // a model asked for with its outfit
bool in_car = false, is_dead = false;
int loaded_anew = 0;
double worst = 0;                        // the longest picture since it was set to 0
bool referenced(uint32_t h)
{
    for (auto& [c, x] : colls) if (x.asked) for (auto& i : x.items) if (i.h == h) return true;
    for (auto& [b, x] : bodies) for (auto& i : x.wears) if (i.h == h) return true;
    for (auto& [w, m] : words) if (h == 0xE0000000 + m) return true;
    return false;
}
void falls_out() { for (auto i = memory.begin(); i != memory.end();) i = referenced(*i) ? std::next(i) : memory.erase(i); }
uint32_t coll_new() { if (no_colls) return 0xFFFFFFFF; const uint32_t c = coll_next++; colls[c]; return c; }
bool coll_valid(uint32_t c) { return (c & 0xFFFF) != 0xFFFF; }
void coll_release(uint32_t c) { if (!coll_valid(c)) return; if (!colls.erase(c)) check(false, "a collection was given back twice"); falls_out(); }
void ol_drop(uint32_t& c) { if (coll_valid(c)) coll_release(c); c = 0xFFFFFFFF; }
bool coll_insert(uint32_t c, uint32_t h, uint32_t v) { colls.at(c).items.push_back({h, v}); return true; }
std::vector<Item> coll_items(uint32_t c, bool* complete = nullptr) { if (complete) *complete = true; return colls.at(c).items; }
using StreamId = std::pair<uint64_t, uint64_t>;
bool stream_start(uint32_t c, StreamId& id) { id = {}; if (!coll_valid(c) || no_requests) return false; colls.at(c).asked = true; id = {c, 1}; return true; }
bool request_loaded(StreamId id)
{
    const auto at = colls.find(uint32_t(id.first));
    return id.second && at != colls.end() && at->second.asked && std::all_of(at->second.items.begin(), at->second.items.end(), [](const Item& i) { return memory.count(i.h) > 0; });
}
bool stream_apply(vise::NativeHandle h, uint32_t c, StreamId id) { if (!request_loaded(id)) return false; bodies.at(h.lo).wears = colls.at(c).items; return true; }
std::vector<Item> capture(vise::NativeHandle h) { const auto b = bodies.find(h.lo); return b == bodies.end() ? std::vector<Item>{} : b->second.wears; }
bool coll_capture(uint32_t c, vise::NativeHandle h) { colls.at(c).items = capture(h); return !colls.at(c).items.empty(); }
bool exists(vise::NativeHandle h) { return bodies.count(h.lo) > 0; }
void delete_ped(vise::NativeHandle& h) { bodies.erase(h.lo); h = {}; falls_out(); }
vise::NativeHandle real_player_ped() { return {1, 1}; }
int cc_q(uint64_t what, vise::NativeHandle) { return what == 0xE2DA35F466854298ULL ? in_car : what == 0x18AFB44582A4E077ULL ? is_dead : -1; }
constexpr uint32_t INVALID_MODEL_ID = 0xFFFF;
constexpr uint16_t MODEL_REQUEST_INDEX_MASK = 0x7FFF;
struct IdOut { uint32_t v = 0; };
bool g_wear_ok = true;
uint32_t model_id_of(uint64_t m) { return uint32_t(m & 0xFFF); }
std::vector<std::pair<uint32_t, bool>> model_outfits(uint64_t) { return {{7, true}}; }
bool model_outfit_id(uint32_t, uint32_t, IdOut&) { return true; }
uint16_t request_model_wearing(uint32_t mid, const IdOut&) { static uint16_t n = 0; words[++n] = mid; return n; }
bool model_outfit_loaded(uint32_t mid, const IdOut&) { return memory.count(0xE0000000 + mid) > 0; }
void ol_word_drop(uint16_t& w) { if (w) words.erase(w); w = 0; falls_out(); }

// ---- the rest of the plugin, as far as these steps call it
struct { bool copy_warm = true, hold_again = true; } g_cfg;
struct { bool open = false; } g_cc;
struct { bool on = false; uint32_t who = 0, real_who = 0; } g_subj;
struct { bool on = false; } g_pe;
struct { double next = 0; } g_ol;
struct { double freq = 1; int64_t t_start = 0; double last_ms = 0; } g_tkp;
int64_t tk_qpc() { return clock_us; }
double tk_ms(int64_t d) { return d / 1000.0; }
uint32_t g_who_played = PERSCHAR_JASON, g_load_over_gen = 0;
bool g_load_now = false, g_load_screen = false, g_game_cut = false, g_ol_kick = false;
double g_next = 0, g_cc_made_sweep_at = 0;
uintptr_t g_doll_leaving = 0;
extern float g_ccam_doll_up;
''' + cut("struct CcDoll {\n", "} g_doll;\n", True) + r'''
void ch_left(const CcDoll&, bool, bool) {}
void doll_forget(uintptr_t) {}
void wd_copy_reset() {}
void cc_orphan_add(vise::NativeHandle, uintptr_t, uint64_t, double, bool, uintptr_t) {}
void cc_env_sync(vise::NativeHandle, int, int) {}
void insert_items(uint32_t c, const std::vector<Item>& items, int*, std::string*) { for (auto& i : items) coll_insert(c, i.h, i.v); }
bool wd_preview_complete(const std::vector<Item>& a, const std::vector<Item>& b) { return a == b; }
bool wd_exact_same(const std::vector<Item>& a, const std::vector<Item>& b) { return a == b; }
namespace group_pick { void shutdown() {} }
namespace look_click { void new_visit() {} }  // a saved look that was tried on when F5 closed: look_click.py
''' + stand_in("group_kits_of", "group_kit_of") + cut("struct OutfitHold {\n", "// An outfit asked for only to try it") + cut("void holds_tick()\n{", "// A person's putting back ends") + \
    cut("bool mirror_loading(const CcDoll& d)\n{", "\n}\n", True) + \
    ('#define MODMEE_LOCAL_GARMENTS\n#include "copy_warm.inc"\nbool copy_warm::import_piece(uint32_t h) { return h == 0xAD000001; }\n' if later else "") + r'''
constexpr uint32_t OWN_GARMENT = 0xAD000001;
std::vector<Item> him, copy_comes_in;    // what the played one wears; what the game puts on a fresh copy
std::vector<uint64_t> people;            // whom his clothes belong to
double spawned = 0;
void doll_tick()
{
    CcDoll& d = g_doll;
    if (d.st == CcDoll::Off) { if (d.want && g_cc.open) d.st = CcDoll::Ask; return; }
    if (d.st == CcDoll::Ask) {           // as in the plugin: closed before the game was asked for a copy, there is none
        if (!d.want || !g_cc.open) { d.st = CcDoll::Off; return; }
        d.who = d.want_who, d.mirror = him, d.mirror_owners = people;
        d.st = CcDoll::Wait, spawned = g_now;
        return;
    }
    if (d.st == CcDoll::Wait) {          // the game's part: the copy comes 0.05 s after it was asked for, F5 open or not
        mirror_loading(d);
        if (g_now - spawned < 0.05) return;
        static uint64_t id = 10;
        bodies[++id].wears = copy_comes_in;
        d.h = {id, 1}, d.ptr = 0x1000 * id, d.owner = 1, d.st = CcDoll::On;
        // (the setup: the hook's place in the plugin's text)
''' + came + r'''
        g_subj = {true, d.who, g_who_played}, d.mir = 1;
        return;
    }
    const bool gone = !exists(d.h), relook = false, moves = false;
    const uint64_t look_to = 0;
''' + dressing + r'''
    if (!d.want || !g_cc.open || gone) {
        g_subj = {false, 0, g_who_played};
''' + leaving + r'''
    }
}
double g_cost = 0;                       // what the plugin's own tick costs in this test's clock (0)
void picture()                           // one picture of the game: what is asked for and missing is loaded, eight pieces at most
{
    std::set<uint32_t> missing;
    auto need = [&](uint32_t h) { if (!memory.count(h)) missing.insert(h); };
    for (auto& [c, x] : colls) if (x.asked) for (auto& i : x.items) need(i.h);
    for (auto& [b, x] : bodies) for (auto& i : x.wears) need(i.h);
    for (auto& [w, m] : words) need(0xE0000000 + m);
    double ms = 17;
    int n = 0;
    for (uint32_t h : missing) if (n++ < 8) memory.insert(h), ++loaded_anew, ms += 3.5;
    worst = std::max(worst, ms);
    clock_us += int64_t(ms * 1000), g_now += ms / 1000;
    g_tkp.t_start = clock_us, g_tkp.last_ms = 0.4;
    if (g_load_now || g_load_screen) return;  // (the plugin touches nothing during a load)
''' + each + r'''
    doll_tick();
    static double held = 0;
    if (g_now >= held) held = g_now + 0.25, holds_tick();
}
void runs(double seconds) { for (const double end = g_now + seconds; g_now < end;) picture(); }
void f5()
{
    g_cc.open = !g_cc.open;
    if (g_cc.open) {
''' + opened + r'''
        g_doll.want_who = g_who_played, g_doll.want = true;
    } else
        g_doll.want = false;
}
void visit(double seconds) { f5(); runs(seconds); f5(); runs(0.2); }
void unload() {
    holds_drop();
''' + unload + r'''
}
void script_stops() {                    // the copy's game script has ended: its record is given up from another one
    CcDoll& d = g_doll;
''' + stopped + r'''
    bodies.erase(d.h.lo), g_subj = {}, g_cc.open = false, d = CcDoll{};
}
size_t held() { size_t n = 0; for (auto& [c, x] : colls) n += x.asked; return n; }
void fresh(const char* name, bool on)
{
    unload();
    if (g_doll.h.valid()) delete_ped(g_doll.h);
    g_doll = CcDoll{}, g_subj = {}, g_cc.open = false;
    check(colls.empty() && words.empty(), "nothing is left asked for when the plugin is unloaded");
    scene = std::string(name) + ": ";
    g_now += 1000, bodies.clear(), memory.clear(), lines.clear();
    g_cfg.copy_warm = on, g_who_played = PERSCHAR_JASON, g_load_now = g_load_screen = g_game_cut = in_car = is_dead = no_colls = no_requests = false;
    him.clear(), copy_comes_in.clear();
    for (uint32_t i = 0; i < 37; ++i) him.push_back({0x37000000 + i, 1});
    for (uint32_t i = 0; i < 30; ++i) copy_comes_in.push_back({0x30000000 + i, 1});
    people = {0x101, 0x102, 0x103, 0x104, 0x105, 0x106};
}
int again(double wait) { runs(wait); loaded_anew = 0, worst = 0; f5(); runs(2); const int n = loaded_anew; f5(); runs(0.2); return n; }
int main()
{
    for (const bool on : {false, true}) {
        fresh(on ? "copy_warm=1" : "copy_warm=0", on);
        visit(5);
        for (const double wait : {0.5, 10.0, 60.0, 170.0}) {
            const int n = again(wait);
            char b[160];
            std::snprintf(b, sizeof b, "opened again after %.1f s: %d pieces loaded once more, the game's longest picture %.1f ms", wait, n, worst);
            check(on ? n == 0 && worst < 17.1 : n >= 67 && worst > 40, b);
        }
        check(held() == (on ? 2u : 0u) && words.size() == 6, on ? "two collections and his six people are held while F5 is closed" : "F5 closed: no collection is held, as before");
        runs(29);
        check(on == !words.empty(), on ? "his people stay as long as the clothes" : "his people go 30 s after their last use, as before");
        runs(155);
        check(colls.empty() && memory.size() == words.size(), "after three minutes nothing is held any more");
        check(!on || last("F5 copy: its clothes are let go").find("(long enough): 30 it came in, 37 it wore") != std::string::npos, "the log says when and why");
        runs(31);
        check(words.empty() && memory.empty(), "and half a minute later his people are gone as well");
        const std::string said = last("F5 opening: ");
        if (LATER) {
            float usual = 0, top = 0, at = 0;
            size_t n = 0;
            const bool read = std::sscanf(said.c_str(), "F5 opening: %zu pictures of the game in %*f s, usually %f ms; the longest %f at %f s", &n, &usual, &top, &at) == 4;
            check(read && n > 60 && usual == 17 && std::abs(top - worst) < 0.1 && (on || (at > 0 && at < 1)) && said.find(on ? "its clothes were held and in memory" : "copy_warm=0") != said.npos &&
                      said.find("170.2 s after the last close") != said.npos, "the log's line has the opening's pictures: " + said);
        }
    }
#if LATER
    struct Way { const char* what; const char* why; void (*go)(); };
    for (const Way& w : {Way{"a load", "the game loaded", [] { g_load_now = true; runs(3); check(held() == 2, "during the load nothing is touched"); g_load_now = false, ++g_load_over_gen; }},
                         Way{"a scene", "a scene of the game", [] { g_game_cut = true; }}, Way{"his death", "the character died", [] { is_dead = true; }},
                         Way{"a car", "in a car", [] { in_car = true; }}, Way{"another character", "another character is played", [] { g_who_played = PERSCHAR_LUCIA; }},
                         Way{"the switch", "switched off", [] { g_cfg.copy_warm = false; }}}) {
        fresh(w.what, true);
        visit(5), runs(5);
        check(held() == 2, "held before");
        w.go();
        runs(0.3);
        check(colls.empty() && last("are let go").find(w.why) != std::string::npos, "let go within 0.3 s");
    }
    for (int now = 0; now < 5; ++now) {  // the close itself comes at such a moment
        const char* names[] = {"closed in a car", "closed on the other one's copy", "closed when the copy was already gone", "the game gives no collection", "the game takes no request"};
        fresh(names[now], true);
        visit(5);
        f5(), runs(3);
        if (now == 0) in_car = true;
        if (now == 1) g_doll.who = PERSCHAR_LUCIA;
        if (now == 2) bodies.erase(g_doll.h.lo);
        if (now == 3) no_colls = true;
        if (now == 4) no_requests = true;
        f5(), runs(0.5);
        check(colls.empty() && g_doll.st == CcDoll::Off, "nothing is held, nothing is left over");
    }
    fresh("the copy's game script ends", true);
    visit(5), f5(), runs(3);
    script_stops();
    check(colls.empty(), "nothing is held, nothing is left over");
    fresh("his own garment and new clothes", true);
    him.push_back({OWN_GARMENT, 1});
    visit(5);
    check(memory.size() == 67 + 6 && !memory.count(OWN_GARMENT), "a garment of the player's own is never held: it may have to leave the game's list");
    f5(), runs(2);
    him.assign(3, Item{0x38000000, 2}), bodies.at(g_doll.h.lo).wears = him;  // changed in F5
    f5(), runs(0.2);
    check(again(20) == 0 && !memory.count(0x37000000), "what the copy wore at the close counts, the clothes before it are let go");
    fresh("a hundred visits in a row", true);
    size_t most = 0;
    for (int i = 0; i < 100; ++i) visit(0.6 + i % 3), runs(i % 7), most = std::max(most, colls.size());
    check(most == 2, "never more than two collections are held");
    for (const double open : {0.001, 0.03, 0.09}) {
        char b[80];
        std::snprintf(b, sizeof b, "F5 closed again after %.3f s", open);
        fresh(b, true);
        visit(5), runs(100), f5(), runs(open), f5(), runs(1);
        check(g_doll.st == CcDoll::Off && held() == 2 && again(3) == 0, "what was held before the copy was dressed stays held");
        runs(120);
        check(held() == 2, "for three minutes after this close, not after the one before");
        runs(61);
        check(held() == 0, "and no longer");
    }
    fresh("the last one", true);
#endif
    std::printf("copy_warm: %d wrong\n", failed);
    return failed ? 1 : 0;
}
float g_ccam_doll_up = 0;
'''
with tempfile.TemporaryDirectory(prefix="copy_warm_") as tmp:
    file, exe = Path(tmp) / "copy_warm.cpp", Path(tmp) / "copy_warm"
    file.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-everything", "-I", src, file, "-o", exe], check=True)
    out = subprocess.run([exe], timeout=60, capture_output=True, text=True)
print(out.stdout, out.stderr[-3000:], sep="")
raise SystemExit(out.returncode)
