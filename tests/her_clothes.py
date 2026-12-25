"""0.42.8 lucia_clothes_back: Lucia gets her own clothes back when somebody's whole look comes off her.

The way back, the request on its way, the noting in the look step, the list of a whole look (plugin.cpp), the row "Back to the
original" (orig.inc), the rules for clothes (dressgate.inc) and the wardrobe's wait (wear_ui.inc) are the mod's own code, cut out
of the sources. The game is a stand-in with two bodies: Lucia in the street and F5's copy of her. All clothes here are made up.
In 0.42.7 her own head and body came back and the other person's clothes stayed on her. Run with python3 tests/her_clothes.py.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
plugin, gate, orig, wear_ui, wear, repair = [(src / n).read_text() for n in (
    "plugin.cpp", "dressgate.inc", "orig.inc", "wear_ui.inc", "wear.inc", "story_repair.inc")]


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


new = (src / "her_clothes.inc").exists()
given = (src / "look_given_up.inc").exists()      # 0.42.9: who waits for her look asks look_wanted()
code = r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>
#include "zrox_tables.hpp"
#include "core/wardrobe.hpp"
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0x072b3ff4;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
using List = std::vector<Item>;
template<size_t N> bool in(const uint32_t (&a)[N], uint32_t h) { return std::binary_search(a, a + N, h); }
bool is_wearable(uint32_t h) { return in(zt::WARDROBE, h) || in(zt::CLOTHING, h); }
bool contains(const List& v, uint32_t h) { return std::any_of(v.begin(), v.end(), [=](const Item& i) { return i.h == h; }); }
uint32_t wd_slot(uint32_t) { return 0; }
#include "story_body.inc"

// ---- the clothes: 0xC1kknnnn is wardrobe piece n of kind k, 0xC2nnnnnn a garment of the game outside the wardrobe's kinds ----
constexpr Item cloth(int kind, uint32_t n, uint32_t colour = 1) { return {0xC1000000u | uint32_t(kind) << 16 | n, colour}; }
int wd_kind_of(uint32_t h) { return h >> 24 == 0xC1 ? int(h >> 16 & 0xFF) : -1; }
bool wd_piece_of_item(uint32_t h) { return wd_kind_of(h) >= 0; }
bool ol_clothing(uint32_t h) { return h >> 24 == 0xC1 || h >> 24 == 0xC2; }
int pg_cls(uint32_t) { return 0; }
bool g_stack_clothes = false;

// ---- the game ----
struct Ped { uint64_t lo = 0, hi = 0; bool valid() const { return lo; } };
namespace vise { using NativeHandle = Ped; }
double g_now = 1000, g_load_since = 0, g_next = 0;
uint32_t g_load_over_gen = 1, g_who_played = PERSCHAR_LUCIA, g_cc_who = PERSCHAR_LUCIA;
std::map<uint64_t, List> bodies;            // 1 Lucia in the street, 2 F5's copy (or stand-in) of her, 3 Jason in the street
struct { bool on = false, cross = false, look_in = false; uint32_t real_who = 0, who = 0; uintptr_t ptr = 200; double since = 0; } g_subj;
struct { bool on = false; } g_pe;
struct { bool open = false; } g_cc;
Ped real_player_ped() { return g_who_played == PERSCHAR_JASON || (g_subj.on && g_subj.real_who == PERSCHAR_JASON) ? Ped{3, 30} : Ped{1, 10}; }
Ped player_ped() { return g_subj.on ? Ped{2, 20} : real_player_ped(); }
uintptr_t real_player_ptr() { return real_player_ped().lo * 100; }
uintptr_t player_ptr() { return player_ped().lo * 100; }
bool exists(Ped p) { return bodies.count(p.lo); }
List capture(Ped p) { const auto it = bodies.find(p.lo); return it == bodies.end() ? List{} : it->second; }
bool telling = false;
std::vector<std::string> told;
void logf(const char* f, ...) { char b[900]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); told.push_back(b); if (telling) puts(b); }

// ---- the settings and the state of the look machine ----
constexpr uint64_t DEFAULT_SOURCE_MODEL = 1;
constexpr uint32_t SRC_NOISE_LAYER = 5, SRC_GLASSES = 6;
struct { bool enabled = false, body_meshes = true, frame = false, glasses = true, skip_noise = true, own_clothes_back = true, lucia_clothes_back = true, look_keeps_f5 = true, look_given_up = true;
         uint64_t src_model = 0, head_model = 0; std::set<uint32_t> skip; } g_cfg;
bool src_default() { return g_cfg.src_model == DEFAULT_SOURCE_MODEL; }
bool a_mans_look = false, whole = true;
bool src_cross() { return a_mans_look; }
bool full_pick(uint32_t who, uint64_t model) { return who == PERSCHAR_LUCIA && model && whole; }
bool full_pending(uint32_t) { return false; }
bool full_reselect(uint32_t) { return false; }
bool src_never(uint32_t) { return false; }
std::set<uint32_t> g_old;
int g_cc_marks = 0;
int skin_mark(uint32_t) { return 0; }
struct { void clear() {} } g_custom_text;
struct { uintptr_t submitted = 0; } g_lc;
std::vector<int> g_wd_kind_slots{1};
constexpr size_t GT_MAX = 255;
List g_src_items;
struct OlState { enum { Off, Back }; List items, own; int st = 0; uint32_t who = 0; } g_ol;
double g_ol_put_at = -1e9;
bool g_ol_back_real = false, g_ol_backing_real = false, g_ol_kick_real = false, g_bs_on = false, g_load_now = false, g_gt_on = true;
bool g_was_enabled = false, g_own_back_real = false, g_pending_soft = false;
int g_shape_base_at = 0;
struct Shape {} g_src_dofs, g_lucia_dofs;
const Shape* g_shape_base = nullptr;
struct SrcBack {} g_src_back;
double g_cc_size = 0, g_other_size = 1;
constexpr float CC_MIN_SIZE = 1;
bool lucia_defaults(uintptr_t) { return false; }
void restore_shape(uintptr_t) {}
void frame_restore() {}
bool frame_set(uintptr_t, float) { return true; }
uint32_t gt_who_of(uintptr_t) { return g_who_played; }
bool game_layers(uint32_t) { return false; }
void own_learn(const List&) {}
void glasses_watch(const List&, uintptr_t) {}
bool shower_active(uint32_t) { return false; }
bool story_saving() { return false; }
bool who_fresh() { return true; }
int wd_at_place(int) { return 0; }
std::map<int, List> f5_picks;               // the clothes chosen in F5
std::map<int, List> wardrobe_clothes() { return f5_picks; }

// ---- a request for an outfit: its files take `loading` seconds ----
bool coll_valid(uint32_t c) { return c != 0xFFFFFFFF; }
void coll_release(uint32_t) {}
uint32_t g_pending = 0xFFFFFFFF;
Ped g_pending_ped;
double g_pending_at = 0, loading = 0.3;
std::pair<uint64_t, uint64_t> g_pending_id;
List g_pending_reset, requested;
int asked = 0, applied = 0, refuse = 0;
struct LookBackend1021 {
    enum class Decision { Wait, Discard, Apply };
    struct { void reset() {} } delivery;
    Decision poll(bool same, double elapsed, bool loaded) { return !same || elapsed > 30 ? Decision::Discard : loaded ? Decision::Apply : Decision::Wait; }
    bool apply(Ped p, uint32_t, const std::pair<uint64_t, uint64_t>&) { bodies[p.lo] = requested; ++applied; return true; }
} g_look_backend;
bool request_loaded(const std::pair<uint64_t, uint64_t>&) { return g_now - g_pending_at >= loading; }
bool dress(Ped ped, const List& items, const char*)
{
    if (refuse > 0) { --refuse; return false; }
    ++asked;
    g_pending_reset.clear();
    g_pending = 7, g_pending_ped = ped, g_pending_at = g_now, requested = items;
    return true;
}
struct WdPut {
    int st = 0;
    double at = 0;
    List want;
    void drop() { st = 0; }
    bool ask(const List& l, std::string*) { want = l, st = 1, at = g_now; ++asked; return true; }
    int poll(Ped p) { if (g_now - at < loading) return 0; st = 0; bodies[p.lo] = want; ++applied; return 1; }
} g_wd_keep, g_wd_copy;
"""
code += part(wear, "bool wd_additive(int k)", "// kinds that can be taken off altogether")
code += part(wear, "inline bool wd_full_body(int k)", "// Clothing categories can compete")
code += fn(plugin, "bool is_body_mesh(uint32_t h)")
code += part(gate, "struct GtGame {", "uint32_t g_gt_game_gen")
code += part(gate, "inline bool gt_outer_top(int k)", "bool gt_in_related(int k, uint32_t h)")
code += part(gate, "struct ShowerOutfit {", "// Set by wheel_gear.inc when the core loads")
code += fn(gate, "bool gt_preview_piece(const Item& i)\n{")
code += part(gate, "std::vector<Item> companion_clothes(const std::vector<Item>& row) {", "// Keep the selected face/body.")
code += fn(repair, "std::vector<Item> story_restore(")
code += r"""
List orig_appearance(uint32_t who)
{
    List l;
    if (who == PERSCHAR_LUCIA) for (const auto& p : story_body::lucia) l.push_back({p.h, p.variant});
    else for (const auto& p : story_body::jason) l.push_back({p.h, p.variant});
    return l;
}
List orig_sorted(List l) { std::sort(l.begin(), l.end(), [](Item a, Item b) { return a.h < b.h; }); return l; }
bool orig_slot(uint32_t w) { return w == PERSCHAR_LUCIA || w == PERSCHAR_JASON; }
const char* orig_name(uint32_t w) { return w == PERSCHAR_JASON ? "Jason" : "Lucia"; }
struct Guard { enum { Idle }; uint32_t who = 0; int state = 0; void request(uint32_t, uint32_t) {} void begin() {} } g_orig_guard, checks_of[2];
using OrigGuard = Guard;
Guard& original_check(uint32_t w) { return checks_of[w == PERSCHAR_JASON]; }
void reset_layers(uint32_t) {}
"""
code += '#include "her_clothes.inc"\n' if new else "namespace her_clothes { bool on_its_way() { return false; } }\n"
code += part(orig, "struct OrigDue {", "bool orig_pe_on()") + part(orig, "inline OrigDue& orig_due_of(", "// the row's Undo:")
code += fn(orig, "void orig_cancel(uint32_t who)\n{") + fn(orig, "std::string orig_what(uint32_t who)\n{") + fn(orig, "void orig_ask(uint32_t who)\n{")
code += fn(orig, "std::vector<Item> reset_outfit(") + fn(orig, "std::vector<Item> reset_body(")
code += fn(orig, "void orig_tick_one(OrigDue& d)\n{")
code += part(plugin, "std::vector<Item> want_from_plain(const std::vector<Item>& lucia_in)\n{", "    const bool cross = src_cross() && !src_default();") + "    return lucia_in;\n}\n"
if given:
    code += "enum class Stage { Ready, Broken } g_stage = Stage::Ready;\nbool g_pool_ok = true;\n#include \"look_given_up.inc\"\n" + part(plugin, "bool look_rests() {", "\n") + "\n"
code += "void look_step(Ped ped, uintptr_t pptr, bool is_lucia, uint32_t who)\n{\n"
code += part(plugin, "    if (coll_valid(g_pending)) {\n        using Decision=LookBackend1021::Decision;", "    if (g_stage == Stage::WaitModel) {")
code += "    if (!is_lucia) return;\n"
code += part(plugin, f"    if (!{'look_wanted()' if given else 'g_cfg.enabled'}) {{\n        // Load and subsequent re-dresses are checked", "        // the character creator works on Lucia herself too") + "        return;\n    }\n"
code += part(plugin, "    g_was_enabled = true;\n    g_own_back_real = false;", "    // Never learn the outgoing player's pieces")
code += part(plugin, "    if (!game_layers(PERSCHAR_LUCIA)) {\n        own_learn(now);", "    // The wardrobe owns the entire close")
code += "    const auto want = want_from_plain(now);\n    if (orig_sorted(want) != orig_sorted(now)) dress(ped, want, \"the look\");\n}\n"
code += "std::string waits_for;\nvoid held(const char* why) { waits_for = why; }\nvoid keeper_guard()\n{\n    waits_for.clear();\n"
code += part(wear_ui, "    if (g_who_played == PERSCHAR_JASON && (g_ol_back_real || g_ol_backing_real)) {", "    if (g_now - g_ol_put_at < 0.5) {") + "}\n"
code += r"""
// ---- the player ----
using story_body::base;
const Item SHIRT = cloth(1, 1), JEANS = cloth(10, 1), SHOES = cloth(19, 1), WATCH = cloth(23, 1), SCARF{0xC2000001, 1};
const List HERS{SHIRT, JEANS, SHOES, WATCH, SCARF};
const Item HAT = cloth(17, 5), F5_TOP = cloth(1, 6);
const List OTHER{cloth(6, 7), cloth(19, 7)};                       // an outfit of the game: a one-piece and shoes
const List VICKI{{0xda41b1ae, base}, {0x806b7d17, base}, {0x2d338191, base}, cloth(4, 2), cloth(11, 2), cloth(19, 2), {0xC2000002, 1}};
const List DANA{{0xc98dae8b, base}, {0x8c352341, base}, {0x6326fdcb, base}, cloth(2, 3), cloth(12, 3), cloth(19, 3)};
int checks = 0, failed = 0;
void check(const std::string& name, bool ok) { ++checks; failed += !ok; if (!ok) printf("FAIL %s\n", name.c_str()); }
List her(const List& clothes) { List l = orig_appearance(PERSCHAR_LUCIA); l.insert(l.end(), clothes.begin(), clothes.end()); return l; }
List with(List a, const List& b) { a.insert(a.end(), b.begin(), b.end()); return a; }
List without(List a, Item x) { std::erase(a, x); return a; }
List& on(int body) { return bodies[body]; }
bool wears(int body, const List& clothes) { return companion_clothes(on(body)) == companion_clothes(clothes); }
bool herself(int body) { return story_body::own(PERSCHAR_LUCIA, story_body::inspect(on(body))); }
void game_record(const List& all) { auto& g = g_gt_game[PERSCHAR_LUCIA]; g = {}; g.actor = 100, g.load = g_load_over_gen, g.pieces = all, g.from_game = true, g.at = g_now;
    g.stripped_on = story_body::stripped(PERSCHAR_LUCIA, all) ? 100 : 0; }
void run(double seconds = 3)
{
    for (const double end = g_now + seconds; g_now < end;) {
        g_now += 0.05;
        const auto ped = player_ped();
        look_step(ped, player_ptr(), g_subj.on ? g_subj.who == PERSCHAR_LUCIA : g_who_played == PERSCHAR_LUCIA, PERSCHAR_LUCIA);
        for (auto& d : g_orig_dues) orig_tick_one(d);
    }
}
void start(bool on_record = true)
{
    g_now += 100; ++g_load_over_gen; g_load_since = g_now;
    for (auto& d : g_orig_dues) d = OrigDue{};
    g_subj = {}; g_cc.open = false; g_who_played = g_cc_who = PERSCHAR_LUCIA; f5_picks.clear();
    g_cfg.enabled = g_was_enabled = g_own_back_real = false; g_cfg.src_model = 0; g_src_items.clear(); a_mans_look = false, whole = true;
    g_pending = 0xFFFFFFFF, g_pending_reset.clear(); loading = 0.3; refuse = 0; g_ol_put_at = -1e9;
    bodies = {{1, her(HERS)}, {3, orig_appearance(PERSCHAR_JASON)}};
    g_gt_game.clear();
    if (on_record) game_record(on(1));
    asked = applied = 0;
    told.clear();
    run(1);
}
void f5() { on(2) = on(1); g_subj.on = g_cc.open = true; g_subj.who = g_subj.real_who = PERSCHAR_LUCIA; g_subj.ptr += 0; g_subj.since = g_now; run(0.5); }
void shut() { g_subj.on = g_cc.open = false; run(); }
void look(const List& person, uint64_t id = 77) { g_src_items = person; g_cfg.src_model = id; g_cfg.enabled = true; run(); }
void own_look() { g_cfg.enabled = false; run(); }                                      // "Lucia's own look", or Undo of the look
void original() { f5_picks.clear(); g_cfg.enabled = false; orig_ask(PERSCHAR_LUCIA); run(); }     // "Back to the original Lucia"
void restart_with(const List& person, const List& record)                               // the game is started with the look on
{
    start(false);
    if (!record.empty()) game_record(record);
    on(1) = person; g_src_items = person; g_cfg.src_model = 77; g_cfg.enabled = true;
#ifdef NEW
    her_clothes::brought.clear(), her_clothes::before.clear(), her_clothes::game_then.clear(), her_clothes::before_load = 0, her_clothes::seen_on = 0;
#endif
    run();
}
int said(const char* what) { return int(std::count_if(told.begin(), told.end(), [&](const std::string& l) { return l.find(what) != std::string::npos; })); }

int main()
{
    // 1 the case from the test game: worn in the street, then "Back to the original Lucia" in F5
    start(); f5(); look(VICKI); shut();
    check("the look is on her with its clothes", contains(on(1), VICKI[0].h) && wears(1, VICKI));
    f5(); original();
    check("back to the original: F5 shows her own head and body", herself(2));
    check("back to the original: F5 shows her own clothes", wears(2, HERS));
    check("she herself still wears the look while F5 is open", wears(1, VICKI));
    shut();
    check("F5 closed: her own head and body", herself(1));
    check("F5 closed: her own clothes", wears(1, HERS));
    { const int n = asked; run(20); check("and nothing goes on again", n == asked && wears(1, HERS)); }
    // 2 the same with "Lucia's own look"
    start(); f5(); look(VICKI); shut(); f5(); own_look();
    check("own look: F5 shows her own clothes", wears(2, HERS) && herself(2));
    shut();
    check("own look: she wears them", wears(1, HERS) && herself(1));
    // 3 tried on and undone in one visit: she never had it
    start(); f5(); look(VICKI); own_look();
    check("undone in F5: the copy wears her clothes", wears(2, HERS) && herself(2));
    shut();
    check("undone in F5: she still does", wears(1, HERS) && herself(1));
    // 4 two people, one after the other
    start(); f5(); look(VICKI); look(DANA, 78); shut(); f5(); original(); shut();
    check("two looks in one visit: her own clothes", wears(1, HERS));
    start(); f5(); look(VICKI); shut(); f5(); look(DANA, 78); shut(); f5(); original();
    check("two looks in two visits: F5 shows her own clothes", wears(2, HERS));
    shut();
    check("two looks in two visits: her own clothes", wears(1, HERS));
    // ... and a second round starts from what she wears then
    f5(); look(VICKI); shut(); f5(); original(); shut();
    check("the next look and back again: her own clothes", wears(1, HERS));
    // 5 a hat out of the item wheel, put on while she had the look
    start(); f5(); look(VICKI); shut(); on(1).push_back(HAT); f5(); original(); shut();
    check("the hat she put on since stays, and her clothes come back", wears(1, with(HERS, {HAT})));
    // 6 a top chosen in F5 while she had the look: it stays, her own shirt does not go on under it
    start(); f5(); look(VICKI); shut();
    std::erase(on(1), VICKI[3]); on(1).push_back(F5_TOP); f5(); own_look(); shut();
    check("the top she chose since stays in place of her shirt", wears(1, with(without(HERS, SHIRT), {F5_TOP})));
    // ... one of the look's own garments, chosen in F5: it is hers now
    start(); f5(); look(VICKI); f5_picks[4] = {VICKI[3]}; own_look();
    check("a jacket of the look, chosen on the Clothes page, stays, over her own shirt", wears(2, with(HERS, {VICKI[3]})));
    // ... a kind taken off in F5 stays off
    start(); f5(); look(VICKI); f5_picks[23] = {}; own_look();
    check("the watch she took off in F5 does not come back", wears(2, without(HERS, WATCH)));
    // 7 the game gave her another outfit meanwhile: on her over the look, or still under it
    start(); f5(); look(VICKI); shut();
    game_record(her(OTHER)); on(1) = with({VICKI[0], VICKI[1], VICKI[2]}, OTHER);
    f5(); original(); shut();
    check("the game's newer outfit, worn with the look, stays", wears(1, OTHER) && herself(1));
    start(); f5(); look(VICKI); shut(); game_record(her(OTHER)); f5(); original(); shut();
    check("the game's newer outfit, hidden by the look, is hers", wears(1, OTHER));
    // 8 the game was started with the look on her: its record says what is hers
    restart_with(VICKI, her(HERS)); f5(); original(); shut();
    check("after a start with the look on: the clothes on the game's record", wears(1, HERS) && herself(1));
    // 9 the record is an answer to our own list (the look's head): it does not say what is hers
    start(); f5(); look(VICKI); shut(); game_record(VICKI); f5(); original(); shut();
    check("the game asked for our own list again: still her own clothes", wears(1, HERS));
    restart_with(VICKI, VICKI); f5(); original(); shut();
    check("nothing says what is hers: she keeps what she wears", wears(1, VICKI) && herself(1));
    // 10 Jason is played and F5 shows a stand-in of Lucia
    start(); g_who_played = PERSCHAR_LUCIA; on(2) = her(HERS); g_subj.on = g_cc.open = true, g_subj.who = PERSCHAR_LUCIA, g_subj.real_who = PERSCHAR_JASON;
    run(0.5); look(VICKI); own_look();
    check("a stand-in of Lucia gets its own clothes back", wears(2, HERS) && herself(2));
    // 11 the look has her shirt in another colour, and one piece just like hers
    start(); { List same = VICKI; same.push_back({SHIRT.h, 9}); same.push_back(WATCH); f5(); look(same); shut(); f5(); original(); shut(); }
    check("her shirt comes back in her colour, the same watch stays", wears(1, HERS));
    // 12 the wardrobe waits while her own look is on its way to her, and not for ever
    start(); f5(); look(VICKI); shut(); f5(); original(); loading = 2;
    g_subj.on = g_cc.open = false; run(0.2); keeper_guard();
    check("the wardrobe waits while her clothes are on their way", !waits_for.empty());
    run(5); keeper_guard();
    check("and goes on after them", waits_for.empty() && wears(1, HERS));
    start(); f5(); look(VICKI); shut(); keeper_guard();
    check("it does not wait for a look going on", waits_for.empty());
    // 13 slow files, and an outfit of the game that comes in between
    start(); f5(); look(VICKI); shut(); f5(); original(); loading = 4; asked = 0; shut(); run(10);
    check("slow files: asked for once, then on", asked == 1 && wears(1, HERS));
    start(); f5(); look(VICKI); shut(); f5(); original(); loading = 2; g_subj.on = g_cc.open = false; run(1);
    game_record(her(OTHER)); on(1) = her(OTHER); run(12);
    check("an outfit of the game that comes in between is not covered", wears(1, OTHER) && herself(1));
    // 14 the game does not take the first request: the row's own step does it
    start(); f5(); look(VICKI); shut(); f5(); original(); refuse = 1; shut(); run(5);
    check("the first request refused: her own clothes all the same", wears(1, HERS) && herself(1));
    // 15 nothing of a look on her: nothing to do
    start(); { const int n = asked; f5(); original(); shut(); check("no look on: nothing goes on", asked == n && wears(1, HERS)); }
    // 16 only the face of somebody (not a whole look): her clothes were never taken
    start(); f5(); whole = false; g_cfg.src_model = 77; g_src_items = VICKI; g_cfg.enabled = true; run(); own_look(); shut();
    check("a pick that leaves her clothes alone: they stay", wears(1, HERS));
    // 17 a whole man's look brings his clothes too
    start(); f5(); look(VICKI); on(1) = VICKI; g_subj.on = g_cc.open = false; run(); on(1) = with({VICKI[0], VICKI[1], VICKI[2]}, {}); f5(); original(); shut();
    check("the look's clothes left the game's memory: she does not stand there with nothing on", wears(1, HERS));
    // 18 a child's piece on the record is never put on her
    restart_with(VICKI, with(her(HERS), {{zt::CHILD_ITEMS[0], 1}})); f5(); original(); shut();
    check("a child's piece never goes on", !contains(on(1), zt::CHILD_ITEMS[0]) && !contains(on(2), zt::CHILD_ITEMS[0]));
    // 19 what the row says, for both of them
    g_subj = {};
    for (const bool way : {true, false}) {
        g_cfg.lucia_clothes_back = way, g_cfg.own_clothes_back = !way;
        const std::string l = orig_what(PERSCHAR_LUCIA), j = orig_what(PERSCHAR_JASON);
        check(way ? "the row says that a look's clothes go (Lucia)" : "the row says that a look's clothes go (Jason)",
              (way ? l : j).find("give way to their own") != std::string::npos);
        check(way ? "switched off for Jason, it says that he keeps them" : "switched off for Lucia, it says that she keeps them",
              (way ? j : l).find("keep their current clothes") != std::string::npos);
    }
    // 20 the switch at 0 is 0.42.7: her own body, the look's clothes
    g_cfg.lucia_clothes_back = false;
    start(); f5(); look(VICKI); shut(); f5(); original(); shut();
    check("lucia_clothes_back=0: as in 0.42.7", wears(1, VICKI) && herself(1));
    keeper_guard();
    check("lucia_clothes_back=0: the wardrobe does not wait", waits_for.empty());
    g_cfg.lucia_clothes_back = true;
    // 21 the log says it once per body
    start(); f5(); look(VICKI); shut(); f5(); original(); shut();
    check("one log line for the copy and one for her", said("Lucia's own look again") == 2 && said("come off the editor's copy") == 1);
#ifdef GIVEN
    // 22 her look could not be read (0.42.9, look_given_up): she stays herself in her own clothes, and somebody chosen after it comes off again as ever
    start(); { const int n = asked; g_stage = Stage::Broken; g_cfg.src_model = DEFAULT_SOURCE_MODEL; g_cfg.enabled = true; run();
        check("a look that was given up: nothing goes on, her clothes stay", asked == n && wears(1, HERS) && herself(1) && !look_wanted()); }
    g_stage = Stage::Ready; f5(); look(VICKI, 78); shut(); f5(); original(); shut();
    check("somebody chosen after it, then the original: her own clothes", wears(1, HERS) && herself(1));
#endif
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "her"
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-fsanitize=address,undefined", *(["-DNEW"] if new else []), *(["-DGIVEN"] if given else []), "-I", src,
                    "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
print("PASS Lucia gets her own clothes back")
