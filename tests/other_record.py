"""The body the game keeps for the character who is NOT played (#40).

The game builds every new actor of Lucia and Jason from two lists it keeps for each of them: the body ("appearance") and
the clothes ("wardrobe"). #40's log (0.41.0, issues/logs/40-36600480): Jason is played, Lucia's kept body has 25 pieces of
both leads and no face, head, torso and legs, and so each of her actors comes hollow, in every cutscene and in the world,
for the whole session. Up to 0.42.6 only the played one's kept body was put right (orig_store_tick).

A made-up game here: a store of lists for the natives the production code calls, no window, no file. The code under test is
cut out of orig.inc and dressgate.inc and includes story_body.inc as it is, so the same test runs on another tree:

    python3 tests/other_record.py [a tree]        (431a1ad: red by what it does, not by a name that is missing)

Every scene runs for Lucia and for Jason as the one not played.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source/src"
orig = (src / "orig.inc").read_text()
gate = (src / "dressgate.inc").read_text()


def section(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def function(text, start):
    return section(text, start, "\n}\n") + "\n}\n"


def main_part(text):
    """orig.inc from the transaction to the end of the unplayed one's tick; the file part (orig_backup_slot) is a double."""
    return section(text, "struct OrigCollection {", "std::vector<Item> orig_game_baseline(") + \
        section(text, "bool orig_store_repair(", "void orig_store_tick()\n")


program = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <map>
#include <string>
#include <vector>
#include "zrox_tables.hpp"
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0x072b3ff4;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
using List = std::vector<Item>;
template<size_t N> bool in(const uint32_t (&a)[N], uint32_t h) { return std::binary_search(a, a+N, h); }
bool is_wearable(uint32_t h) { return in(zt::WARDROBE,h) || in(zt::CLOTHING,h); }
bool contains(const List& v, uint32_t h) { return std::any_of(v.begin(), v.end(), [=](Item i){return i.h == h;}); }
uint32_t wd_slot(uint32_t) { return 0; }
constexpr uint32_t GT_MAX = 255;
#include "story_body.inc"

// ---- the made-up game ------------------------------------------------------------------------------------------------
double g_now = 100;
std::vector<std::string> logs, order;
void logf(const char* f, ...) { char b[2048]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); logs.push_back(b); }
void gt_say(const char* f, ...) { char b[2048]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); logs.push_back(b); }
struct Handle { uint64_t v = 0; bool valid() const { return v != 0; } };
namespace vise {
struct NativeCall {
    std::vector<uint64_t> a; uint64_t r = 0;
    void push_u32(uint32_t x) { a.push_back(x); }
    void push_bool(bool x) { a.push_back(x); }
    uint64_t return_u64() const { return r; }
    bool return_bool() const { return r != 0; }
};
}
namespace bsn { constexpr uint64_t IS_SAVE_IN_PROGRESS = 1, IS_AUTOSAVE_QUEUED = 2, IS_ENTITY_DEAD = 3; }
constexpr uint32_t APPEARANCE = 0x3db5f65a, WARDROBE = 0x9d26590d;
struct Game {
    std::map<std::pair<uint32_t,uint32_t>, List> store;   // (who, key) -> what the game keeps
    std::map<uint32_t, uint32_t> active;                  // who -> the active wardrobe key
    std::map<uint32_t, List> coll;                        // collections; the store's own ones are made for each read
    uint32_t next = 10;
    bool saving = false, queued = false, dead = false, refuses = false, wrong = false, backupFails = false;
    int reads = 0, writes = 0, backups = 0, dressed = 0, looks = 0;
    std::function<void()> onRead;                         // called before a kept body is handed out
} game;
uint32_t coll_new() { game.coll[game.next] = {}; return game.next++; }
bool coll_valid(uint32_t c) { return game.coll.count(c) != 0; }
void coll_release(uint32_t c) { game.coll.erase(c); }
bool coll_insert(uint32_t c, uint32_t h, uint32_t v) { game.coll[c].push_back({h, v}); return true; }
List coll_items(uint32_t c) { return game.coll[c]; }
bool call(uint64_t f, vise::NativeCall& n)
{
    if (f == bsn::IS_SAVE_IN_PROGRESS) { n.r = game.saving; return true; }
    if (f == bsn::IS_AUTOSAVE_QUEUED) { n.r = game.queued; return true; }
    const uint32_t who = static_cast<uint32_t>(n.a[0]);
    if (f == 0x191BF9A5317725A0ULL) { n.r = game.active[who]; return true; }
    if (f == 0x0E21C2761D0FB0EBULL) {
        const uint32_t key = static_cast<uint32_t>(n.a[1]);
        if (key == APPEARANCE) { ++game.reads; if (game.onRead) game.onRead(); }
        const auto it = game.store.find({who, key});
        if (it == game.store.end()) return false;
        n.r = coll_new();
        game.coll[static_cast<uint32_t>(n.r)] = it->second;
        return true;
    }
    if (f == 0xFE3B247C095DE5E5ULL) {
        ++game.writes;
        order.push_back("write");
        if (game.refuses) { n.r = 0; return true; }
        List v = game.coll[static_cast<uint32_t>(n.a[1])];
        if (game.wrong && game.writes % 2) v.pop_back();  // what arrives is not what was asked for; the way back is exact
        game.store[{who, static_cast<uint32_t>(n.a[2])}] = v;
        n.r = 1;
        return true;
    }
    return false;
}
int bs_q(uint64_t, Handle) { return game.dead; }
uint32_t g_who_played = 0, g_load_over_gen = 1, g_wd_gen = 1, g_cc_who = 0;
bool g_pool_ok = true, g_gt_on = true, g_gt_test = false, g_bs_on = false, g_load_screen = false, g_story_manual = false,
     g_story_editor_hide = false, g_own_back_real = false, g_ol_back_real = false, g_ol_backing_real = false;
int g_gt_pend = -1;
uint32_t g_pending = 0xFFFFFFFF;
std::atomic<uint32_t> g_story_dresses{0}, g_outfit_epoch{0};
struct { bool on = false; uint32_t who = 0, real_who = 0; } g_subj;
struct { bool open = false; } g_cc;
struct { bool on = false; } g_pe;
struct { int st = 0; } g_wd_keep;
struct { bool dress_gate = true, enabled = false, body_meshes = true, other_record = true; uint64_t src_model = 0; } g_cfg;
bool look_wanted(){return g_cfg.enabled;}  // look_given_up.inc: tests/look_given_up.py
enum class Stage { Init, WaitModel, BuildSrc, Ready, Broken };
Stage g_stage = Stage::Init;
uint64_t g_src_active = 0;
List g_src_items;
std::map<uint32_t,int> g_wd_kind_slots{{1, 1}};
bool fresh = true, cut = false, storySaving = false, swapped = false, naked = false, changing = false;
uintptr_t real_player_ptr() { return g_who_played ? 0x1000 + (g_who_played & 0xff) : 0; }
Handle real_player_ped() { return {real_player_ptr()}; }
bool exists(Handle h) { return h.valid(); }
bool who_fresh() { return fresh; }
bool story_saving() { return storySaving; }
bool shower_active(uint32_t) { return false; }
bool bs_is_body(Handle) { return swapped; }
bool un_manual_on() { return naked; }
bool ch_hold() { return changing; }
const char* bs_unsafe(Handle, bool) { return cut ? "a cutscene is running" : g_load_screen ? "a loading screen" : ""; }
const char* gt_why_not(uint32_t who)
{
    if (!g_cfg.dress_gate) return "off in the ini";
    if (g_load_screen) return "a loading screen";
    if (storySaving) return "a save is in progress or queued";
    if (g_cc.open || g_subj.on) return "the editor is open";
    return who == PERSCHAR_LUCIA || who == PERSCHAR_JASON ? "" : "not Lucia or Jason";
}
uint32_t gt_who_of(uintptr_t p) { return p == real_player_ptr() ? g_who_played : 0; }
bool story_model(uint32_t who, uintptr_t p) { return p && who == g_who_played; }
// the looks somebody chose: Lucia's is in memory (g_src_items), Jason's is a file
std::map<uint32_t, List> chosen;
const List* story_look(uint32_t who)
{
    if (who == PERSCHAR_LUCIA && g_cfg.enabled && g_stage == Stage::Ready && !g_src_items.empty()) return &g_src_items;
    return who == g_who_played && chosen.count(who) ? &chosen[who] : nullptr;
}
struct CompanionChoice { uint64_t model = 0; List source; bool valid(const List&) const { return true; } };
CompanionChoice read_companion(uint32_t who)
{
    ++game.looks;
    if (who == PERSCHAR_LUCIA) return g_cfg.enabled && g_stage == Stage::Ready ? CompanionChoice{g_src_active, g_src_items} : CompanionChoice{};
    return chosen.count(who) ? CompanionChoice{7, chosen[who]} : CompanionChoice{};
}
List wself_look_of(uint32_t who) { return read_companion(who).source; }
bool wself_selected(uint32_t, const List&) { return false; }
bool story_ok(uint32_t who, const List& v) { return story_body::own(who, story_body::inspect(v)); }
std::map<uint32_t, List> worn;
List capture(Handle) { return worn[g_who_played]; }
int wd_kind_of(uint32_t) { return 0; }
bool gt_preview_piece(const Item& i) { return is_wearable(i.h); }
void prime_portrait(const List&) {}
struct { uint32_t who = 0; List items; bool kill = false; } g_ol;
bool ol_busy() { return false; }
bool ol_on() { return false; }
const char* orig_name(uint32_t w) { return w == PERSCHAR_LUCIA ? "Lucia" : "Jason"; }
bool orig_slot(uint32_t w) { return w == PERSCHAR_LUCIA || w == PERSCHAR_JASON; }
bool orig_backup_slot(uint32_t, uint32_t, const List&, const List&)
{
    ++game.backups;
    order.push_back("backup");
    return !game.backupFails;
}
@PRODUCTION@

// ---- the scenes ------------------------------------------------------------------------------------------------------
using namespace story_body;
int total = 0, fails = 0;
std::string at;
void check(const std::string& what, bool ok)
{
    ++total;
    fails += !ok;
    printf("%s %s: %s\n", ok ? "PASS" : "FAIL", at.c_str(), what.c_str());
}
List parts(uint32_t w)
{
    List v;
    const auto add = [&](const auto& t) { for (const Part& p : t) v.push_back({p.h, p.variant}); };
    if (w == PERSCHAR_LUCIA) add(lucia); else add(jason);
    return v;
}
List without_body(List v) { std::erase_if(v, [](Item i) { return essential(place(i.h)); }); return v; }
// #40's kept body: pieces of both leads, no face, head, torso and legs
List both(uint32_t w)
{
    auto v = without_body(parts(w));
    const auto theirs = without_body(parts(w == PERSCHAR_LUCIA ? PERSCHAR_JASON : PERSCHAR_LUCIA));
    for (size_t i = 0; i < theirs.size() && i < 6; ++i)
        if (!contains(v, theirs[i].h)) v.insert(v.begin() + i, theirs[i]);
    return v;
}
bool own_body(uint32_t w) { return own(w, inspect(game.store[{w, APPEARANCE}])); }
const List clothes{{0x18cd978d, 0x22}, {0xdc09f658, 0x1e2f0834}};
int load_no = 1;
double evidenceFrom = 0;
uint32_t U = 0, P = 0;  // the one not played, the played one
void begin(uint32_t unplayed, const List& kept)
{
    U = unplayed;
    P = U == PERSCHAR_LUCIA ? PERSCHAR_JASON : PERSCHAR_LUCIA;
    game = Game{};
    order.clear(), logs.clear(), worn.clear(), chosen.clear();
    g_cfg = {};
    g_stage = Stage::Init, g_src_active = 0, g_src_items.clear();
    g_hollow_fix = 1, g_both_leads = true;
    g_pool_ok = g_gt_on = fresh = true;
    g_bs_on = g_load_screen = g_story_manual = g_own_back_real = g_ol_back_real = g_ol_backing_real = false;
    cut = storySaving = swapped = naked = changing = false;
    g_subj = {}, g_cc = {}, g_pe = {}, g_wd_keep = {};
    g_gt_pend = -1, g_pending = 0xFFFFFFFF;
    g_who_played = g_cc_who = P;
    g_load_over_gen = ++load_no;  // each scene is a new load
    g_now += 100;
    for (const uint32_t w : {U, P}) {
        game.active[w] = WARDROBE;
        game.store[{w, WARDROBE}] = clothes;
        game.store[{w, APPEARANCE}] = parts(w);
    }
    game.store[{U, APPEARANCE}] = kept;
    worn[P] = parts(P);
}
// The two calls orig_tick makes for this, sixty times a second
void ticks(double seconds)
{
    for (double end = g_now + seconds; g_now < end; g_now += 1 / 60.0) { orig_copy_evidence(); orig_other_tick(); }
}
void later(double seconds) { g_now += seconds; }
int said(const char* text) { return static_cast<int>(std::count_if(logs.begin(), logs.end(), [&](const std::string& l) { return l.find(text) != std::string::npos; })); }
bool others_untouched() { return game.store[{U, WARDROBE}] == clothes && game.store[{P, WARDROBE}] == clothes && game.store[{P, APPEARANCE}] == parts(P); }

void scenes(uint32_t who, bool priv)
{
    const std::string n = orig_name(who);
    const auto broken = both(who);
    if (!both_leads(who, broken) || own(who, inspect(broken))) { printf("FAIL the made-up list is not #40's\n"); ++fails; }
    const auto name = [&](const char* s) { at = n + " not played, " + (priv ? "private build, " : "") + s; };

    name("#40, after the load");
    begin(who, broken);
    ticks(1.0);
    const bool early = game.writes != 0;
    ticks(4.0);
    check("the kept body has their own face, head, torso and legs again", own_body(who));
    check("within five seconds, after two equal reads, not in the first second", !early && game.writes == 1);
    check("the backup file first, then one write", order == std::vector<std::string>{"backup", "write"});
    check("the clothes of both and the body of the played one are untouched", others_untouched());
    const auto good = game.store[{who, APPEARANCE}];
    bool stay = true;  // everything that was theirs is there in its order and variant
    List keeps, has;
    for (const auto& i : broken) if (contains(parts(who), i.h)) keeps.push_back(i);
    for (const auto& i : good) if (contains(broken, i.h)) has.push_back(i);
    stay = keeps == has;
    check("their own hair, teeth and the rest stay, nothing of the other lead", stay && good.size() == parts(who).size());
    check("one line that says so", said("(not played): the body the game keeps") == 1 && said("verified=1 (1 of 3)") == 1);
    ticks(60);
    check("a minute later: no further write", game.writes == 1 && game.store[{who, APPEARANCE}] == good);

    name("a record with their own pieces only and no body");
    begin(who, without_body(parts(who)));
    orig_record_due(who);  // an actor of theirs was seen hollow
    ticks(4);
    check("put right as well", own_body(who) && game.writes == 1 && others_untouched());

    const struct { const char* name; std::function<void(bool)> set; } holds[] = {
        {"a cutscene", [](bool on) { cut = on; }},
        {"a save", [](bool on) { game.saving = on; }},
        {"a save in the queue", [](bool on) { game.queued = on; }},
        {"a loading screen", [](bool on) { g_load_screen = on; }},
        {"F5 is open", [](bool on) { g_cc.open = on; }},
        {"the played one is dead", [](bool on) { game.dead = on; }},
        {"Naked is on", [](bool on) { naked = on; }},
        {"another body is worn (Body swap)", [](bool on) { swapped = on; }},
        {"a change of character is going on", [](bool on) { changing = on; }},
        {"clothes are on their way", [](bool on) { g_wd_keep.st = on; }},
    };
    for (const auto& h : holds) {
        name((std::string("seen hollow while ") + h.name + " goes on").c_str());
        begin(who, broken);
        h.set(true);
        orig_record_due(who);
        for (int i = 0; i < 20 * 60; ++i) { orig_other_tick(); later(1 / 60.0); }
        check("nothing is written meanwhile", game.writes == 0 && game.backups == 0 && game.store[{who, APPEARANCE}] == broken);
        check("one line that it waits", said("is looked at as soon as nothing else is going on") == 1);
        h.set(false);
        for (int i = 0; i < 3 * 60; ++i) { orig_other_tick(); later(1 / 60.0); }
        check("put right after it", own_body(who) && game.writes == 1 && others_untouched());
    }

    name("their own whole body");
    begin(who, parts(who));
    orig_record_due(who);
    ticks(20);
    check("no write, no line", game.writes == 0 && !said("(not played)"));

    // A whole look somebody chose for them: the game kept it as it was worn. That is theirs to keep.
    const List look = [&] {
        List v = without_body(parts(who));
        std::erase_if(v, [](Item i) { return place(i.h) == story_body::hair; });
        v.push_back({0xda41b1ae, base}), v.push_back({0x806b7d17, base}), v.push_back({0x2d338191, base});
        return v;
    }();
    const auto choose = [&](bool ready) {
        if (who == PERSCHAR_JASON) { chosen[who] = look; return; }
        g_cfg.enabled = true, g_cfg.src_model = 9;
        if (ready) g_stage = Stage::Ready, g_src_active = 9, g_src_items = look; else g_stage = Stage::BuildSrc;
    };
    name("the look somebody chose, whole");
    begin(who, look);
    choose(true);
    orig_record_due(who);
    ticks(20);
    check("not touched", game.writes == 0 && game.store[{who, APPEARANCE}] == look);
    name("#40 with a chosen look");
    begin(who, broken);
    choose(true);
    ticks(5);
    check("put right with their own body", own_body(who) && game.writes == 1);
    if (who == PERSCHAR_LUCIA) {
        name("#40, her chosen look is still loading");
        begin(who, broken);
        choose(false);
        ticks(8);
        check("nothing is written meanwhile", game.writes == 0);
        choose(true);
        ticks(4);
        check("put right after it", own_body(who) && game.writes == 1);
    }

    name("the game refuses the write");
    begin(who, broken);
    game.refuses = true;
    ticks(5);
    const int first = game.writes;
    orig_record_due(who);
    ticks(10);
    check("tried once, the record as it was, not again for the same record", first == 1 && game.writes == 1 && game.store[{who, APPEARANCE}] == broken);
    name("something else arrives than was asked for");
    begin(who, broken);
    game.wrong = true;
    ticks(5);
    check("the old record is back, exactly", game.writes == 2 && game.store[{who, APPEARANCE}] == broken && said("rollback verified=1") == 1);
    name("the backup file cannot be written");
    begin(who, broken);
    game.backupFails = true;
    ticks(5);
    check("no write", game.backups >= 1 && game.writes == 0 && game.store[{who, APPEARANCE}] == broken);

    name("the game breaks it again and again");
    begin(who, broken);
    int fixed = 0;
    for (int i = 0; i < 6; ++i) {
        game.store[{who, APPEARANCE}] = broken;
        orig_record_due(who);
        ticks(5);
        fixed += own_body(who);
    }
    check("three times in one load, then it stays with the game", fixed == 3 && game.writes == 3);
    g_load_over_gen = ++load_no;
    orig_record_due(who);
    ticks(5);
    check("a new load counts from the beginning", own_body(who) && game.writes == 4);

    name("the record changes while it is read");
    begin(who, broken);
    int flip = 0;
    game.onRead = [&] { auto v = broken; v[2].v = 1000 + flip++; game.store[{who, APPEARANCE}] = v; };
    orig_record_due(who);
    for (int i = 0; i < 30 * 60; ++i) { orig_other_tick(); later(1 / 60.0); }
    check("at most four looks at it, no write", game.reads >= 2 && game.reads <= 4 && game.writes == 0);

    name("the player changes to them before it is done");
    begin(who, broken);
    cut = true;
    orig_record_due(who);
    for (int i = 0; i < 60; ++i) { orig_other_tick(); later(1 / 60.0); }
    cut = false;
    std::swap(U, P);
    g_who_played = g_cc_who = P;  // now the broken one is played: orig_store_tick's business
    worn[P] = parts(P);
    for (int i = 0; i < 5 * 60; ++i) { orig_other_tick(); later(1 / 60.0); }
    check("not touched here", game.writes == 0 && game.store[{who, APPEARANCE}] == broken);

    name("other_record=0");
    begin(who, broken);
    g_cfg.other_record = false;
    ticks(20);
    check("as in 0.42.6: the broken record stays", game.writes == 0 && !said("(not played)"));
    name("hollow_fix=0");
    begin(who, broken);
    g_hollow_fix = 0, g_both_leads = false;  // (as the ini reader sets both)
    ticks(20);
    check("nothing", game.writes == 0 && !said("(not played)"));
    name("dress_gate=0");
    begin(who, broken);
    g_cfg.dress_gate = false;
    orig_record_due(who);
    ticks(20);
    check("nothing, and nothing waits", game.writes == 0 && !said("(not played)"));
}
int main(int argc, char** argv)
{
#ifdef MODMEE_ANATOMY
    const bool priv = true;
#else
    const bool priv = false;
#endif
    scenes(PERSCHAR_LUCIA, priv);
    scenes(PERSCHAR_JASON, priv);
    printf("%d of %d checks of the body the game keeps passed\n", total - fails, total);
    return fails != 0;
}
"""

production = section(orig, "constexpr uint32_t ORIG_APPEARANCE", "std::vector<Item> orig_appearance(uint32_t who)") + \
    section(orig, "std::vector<Item> orig_sorted(", "bool orig_match_say(") + \
    section(gate, "struct CopyAppearance {", "// Only prepare known-good inputs on the script tick.") + \
    section(gate, "struct CopyRecovery {", "std::vector<Item> gt_recover_display(") + \
    main_part(orig) + function(orig, "void orig_copy_evidence() {")

if __name__ == "__main__":
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        for build in ([], ["-DMODMEE_ANATOMY"]):
            exe = Path(tmp) / "other_record"
            subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", *build, "-I", src, "-x", "c++", "-", "-o", exe],
                           input=program.replace("@PRODUCTION@", production), cwd=tmp, text=True, check=True)
            done = subprocess.run([exe], cwd=tmp, text=True, stdout=subprocess.PIPE)
            if done.returncode:
                print(done.stdout, end="")
            else:
                print(done.stdout.splitlines()[-1])
            failed |= done.returncode != 0
    if failed:
        raise SystemExit("FAIL other_record")
    print("PASS other_record")
