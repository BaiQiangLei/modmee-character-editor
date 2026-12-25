"""No saved game may hold an eye piece of own_eyes.inc, offline. No game data: every record in here is made here.

The pieces are known only while Modmee runs. A game started without Modmee passes over them, and Jason has no eyes then.

1. core/own_eyes_save.hpp on private copies as the game's save fills them: ours out, his own ones in, nothing else changes,
   and what is laid out in another way is neither read nor written.
2. The real own_eyes.inc with the real way into the save (vise_wardrobe.inc) in the small game of own_eyes.py. That game does
   what the real one does: a purchase at a barber, three seconds later the stored look made anew from what he wears, and a
   save at any moment. After each save it is started without Modmee: he has to have his own eyes, and all he had besides.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
eyes = {'__file__': str(root / 'tests/own_eyes.py')}
exec(compile((root / 'tests/own_eyes.py').read_text().split('\ndef main():')[0], 'own_eyes.py', 'exec'), eyes)
src = root / 'source/src'

rules = r'''
#include "core/own_eyes_save.hpp"
#include <cstdio>
#include <cstdlib>
#include <vector>
#define CHECK(x) ((x) ? void() : (printf("FAIL line %d: %s\n", __LINE__, #x), exit(1)))
namespace oe = own_eyes;
struct Item {
    uint32_t h, v;
    bool operator==(const Item&) const = default;
};
using List = std::vector<Item>;
template <class T> void put(uint8_t* p, size_t at, T v) { memcpy(p + at, &v, sizeof v); }
template <class T> T get(const uint8_t* p, size_t at) { T v; memcpy(&v, p + at, sizeof v); return v; }
constexpr uint32_t JASON = 0x072b3ff4u, LUCIA = 0xd058819fu;
struct Outfit {
    uint32_t key = 0;
    List v;
    uint32_t spare = 3;  // room behind the last piece
};
struct Person {
    uint32_t who = 0;
    std::vector<Outfit> v;
};
// The game's copy. Everything in it that is not a piece is filled with a pattern, and so are the pairs behind the last piece.
struct Copy {
    alignas(16) uint8_t self[0x40];
    std::vector<uint64_t> records;
    std::vector<std::vector<uint64_t>> outfits;
    std::vector<std::vector<std::vector<Item>>> pairs;
    uint8_t* record(size_t r) { return reinterpret_cast<uint8_t*>(records.data()) + r * 0x130; }
    uint8_t* outfit(size_t r, size_t k) { return reinterpret_cast<uint8_t*>(outfits[r].data()) + k * 0x30; }
    explicit Copy(const std::vector<Person>& all) : records(all.size() * 0x130 / 8, 0x5a5a5a5a5a5a5a5aull)
    {
        memset(self, 0x5a, sizeof self);
        put(self, 0x10, all.empty() ? uint64_t(0) : uint64_t(records.data())), put(self, 0x18, uint16_t(all.size()));
        for (size_t r = 0; r < all.size(); ++r) {
            const auto& p = all[r];
            outfits.emplace_back(p.v.size() * 0x30 / 8, 0x5a5a5a5a5a5a5a5aull), pairs.emplace_back();
            put(record(r), 0, p.who), put(record(r), 0x10, uint64_t(outfits[r].data())), put(record(r), 0x18, uint16_t(p.v.size()));
            for (size_t k = 0; k < p.v.size(); ++k) {
                List l = p.v[k].v;
                l.resize(l.size() + p.v[k].spare, {0x5a5a5a5a, 0x5a5a5a5a});
                pairs[r].push_back(l);
                auto* o = outfit(r, k);
                put(o, 0, p.v[k].key), put(o, 8, uint32_t(l.size())), put(o, 0x0c, uint32_t(p.v[k].v.size())), put(o, 0x10, uint64_t(pairs[r][k].data()));
            }
        }
    }
    oe::Cleaned clean() { return oe::clean(reinterpret_cast<uintptr_t>(self)); }
    List read(size_t r, size_t k) { return List(pairs[r][k].begin(), pairs[r][k].begin() + get<uint32_t>(outfit(r, k), 0x0c)); }
    // everything the copy consists of, but for the addresses
    std::vector<uint8_t> bytes()
    {
        std::vector<uint8_t> b(self, self + sizeof self);
        const auto add = [&](const void* p, size_t n) { b.insert(b.end(), static_cast<const uint8_t*>(p), static_cast<const uint8_t*>(p) + n); };
        add(records.data(), records.size() * 8);
        for (const auto& o : outfits) add(o.data(), o.size() * 8);
        for (const auto& r : pairs) for (const auto& p : r) add(p.data(), p.size() * sizeof(Item));
        return b;
    }
};
int main()
{
    const uint32_t a = oe::id_of(2, 0), b = oe::id_of(1, 7);
    const Item own{oe::OWN, oe::BASE}, hers{0x9b098d4eu, oe::BASE}, head{0x1ffa54dc, oe::BASE}, beard{0x300, 0x44}, shirt{0x101, 9}, cap{0x102, 8};
    // what a copy usually is: nothing of ours in it, and not one byte changes
    const std::vector<Person> usual{{LUCIA, {{0x3db5f65a, {head, hers, beard}}, {0x9d26590d, {shirt}}}}, {JASON, {{0x3db5f65a, {head, own, beard}}, {0x9d26590d, {shirt, cap}}, {0xebb951c3, {}}}}};
    {
        Copy c(usual);
        const auto before = c.bytes();
        const auto r = c.clean();
        CHECK(r.outfits == 4 && !r.ours && !r.odd && c.bytes() == before);  // (an empty outfit is not one of them)
        Copy none({});
        CHECK(!none.clean().outfits && !none.clean().odd);
    }
    // ours in every place of every outfit of everybody
    for (size_t r = 0; r < 2; ++r)
        for (size_t k = 0; k < usual[r].v.size(); ++k)
            for (size_t i = 0; i < usual[r].v[k].v.size(); ++i)
                for (const uint32_t id : {a, b}) {
                    auto all = usual;
                    auto& v = all[r].v[k].v;
                    const bool looks = k == 0 && i == 1;  // the eyes of a look; anywhere else one of ours stands in the place of another piece
                    v[i] = {id, oe::BASE};
                    Copy c(all);
                    const auto n = c.clean();
                    CHECK(n.outfits == 4 && n.ours == 1 && n.id == id && !n.odd);
                    const Item back = r ? own : hers;
                    List want = v;
                    want[i] = back;
                    if (k == 0 && !looks) want.erase(want.begin() + i);  // (his own ones are in that look already)
                    CHECK(c.read(r, k) == want);
                    for (size_t x = 0; x < 2; ++x)
                        for (size_t y = 0; y < usual[x].v.size(); ++y)
                            if (x != r || y != k) CHECK(c.read(x, y) == usual[x].v[y].v);
                    CHECK(!c.clean().ours);  // once is enough
                }
    // two of ours, and ours beside his own: one pair of eyes
    for (const List& v : {List{{a, 1}, head, {b, 2}}, List{own, {a, 1}, head}, List{{a, 1}, own, {b, 2}, head}}) {
        Copy c({{JASON, {{0x3db5f65a, v, 0}}}});
        const auto n = c.clean();
        const List now = c.read(0, 0);
        CHECK(n.ours == (v.size() == 4 ? 2u : v[2] == Item{b, 2} ? 2u : 1u) && now.size() == 2 && std::count(now.begin(), now.end(), own) == 1 && std::count(now.begin(), now.end(), head) == 1);
    }
    // laid out in another way: said, not read, not written; the parts beside it are done all the same
    const std::vector<Person> one{{JASON, {{0x3db5f65a, {head, {a, 1}}}, {0x9d26590d, {shirt, {b, 1}}}}}};
    const auto odd = [&](const char* what, auto spoil, uint32_t still) {
        Copy c(one);
        spoil(c);
        const auto before = c.bytes();
        const auto n = c.clean();
        if (!n.odd || n.ours != still || (!still && c.bytes() != before)) printf("FAIL: %s: odd %d, %u of ours\n", what, n.odd, n.ours), exit(1);
        if (still) CHECK(c.pairs[0][0][1].h == a && c.read(0, 1) == (List{shirt, own}));
    };
    odd("no list of people", [](Copy& c) { put(c.self, 0x10, uint64_t(0)); }, 0);
    odd("a crooked address", [](Copy& c) { put(c.self, 0x10, uint64_t(c.records.data()) + 4); }, 0);
    odd("an address that is none", [](Copy& c) { put(c.self, 0x10, uint64_t(0x9000000000000000ull)); }, 0);
    odd("too many people", [](Copy& c) { put(c.self, 0x18, uint16_t(5000)); }, 0);
    odd("no list of outfits", [](Copy& c) { put(c.record(0), 0x10, uint64_t(0x20)); }, 0);
    odd("too many outfits", [](Copy& c) { put(c.record(0), 0x18, uint16_t(2000)); }, 0);
    odd("more pieces than there is room", [](Copy& c) { put(c.outfit(0, 0), 8, 1u); }, 1);
    odd("too many pieces", [](Copy& c) { put(c.outfit(0, 0), 8, 900u), put(c.outfit(0, 0), 0x0c, 900u); }, 1);
    odd("no pieces where some should be", [](Copy& c) { put(c.outfit(0, 0), 0x10, uint64_t(0)); }, 1);
    puts("own eyes, the save's copy: ours out, his own in, all else as it was, an odd layout left alone: PASS");
}
'''

last = eyes['last'].split('// The way it is meant:')[0] + r'''
const auto OURS = [](uint32_t h) { return rules::ours(h); };
List& look() { return stored[2][ORIG_APPEARANCE]; }
// A start without Modmee: the game drops what it does not know.
List without_modmee(const List& v) { List out; for (const auto& i : v) if (!rules::ours(i.h)) out.push_back(i); return out; }
int eyes_in(const List& v) { return int(std::count_if(v.begin(), v.end(), [](const Item& i) { return is_eye(i.h); })); }
int bad_saves, with_ours;                                 // of all saves so far
List as_his_own(List v) { for (auto& i : v) if (rules::ours(i.h)) i = {JASON_EYE, rules::BASE}; return v; }
void save_now() {
    const auto had = stored;
    game_saves(); with_ours += list_has(had.at(2).at(ORIG_APPEARANCE), OURS);
    const auto& his = written[2][ORIG_APPEARANCE];
    const bool right = eyes_in(without_modmee(his)) == 1 && orig_sorted(his) == orig_sorted(as_his_own(had.at(2).at(ORIG_APPEARANCE))) && written[2][CLOTHES] == had.at(2).at(CLOTHES) && written[1] == had.at(1);
    bad_saves += !right;
}
bool elsewhere;                                           // the game saves, and nobody is asked
void saves_in(double s) {                                 // as the log of a real game has it: the flag is up for about a second
    in(s, [] { g_bs_sv = 1; }); in(s + 0.3, [] { if (!elsewhere) save_now(); }); in(s + 1, [] { g_bs_sv = 0; });
}
// A purchase at the barber's: the new piece goes on over what he wears, and his stored look is made anew from that later.
uint32_t bought = 0x400;
void write_look() { look().clear(); for (const auto& i : worn(me)) if (i.h != 0x101 && i.h != 0x103) look().push_back(i); }
void buys(double later = 3.2) {
    List v; for (const auto& i : worn(me)) if (i.h != bought) v.push_back(i);
    v.push_back({++bought, rules::BASE}); dress(me, v); in(later, write_look);
}

// Every moment of a save around the one in which the game writes his look down.
void purchase(int way) {
    begin(way); seconds(3);
    want(way_on(me) == way && !list_has(look(), OURS), "he wears the piece, and what the game keeps of him has his own eyes");
    int n = 0;
    for (const double after : {-1.0, -0.31, -0.3, -0.29, -0.1, 0.0, 0.1, 0.5, 1.0, 1.5, 1.7, 2.0, 2.5, 4.0}) {
        buys(); saves_in(3.2 + after); seconds(3.2 + 1 / 60.0); n += list_has(look(), OURS); seconds(6);
        want(!list_has(look(), OURS) && eyes_in(look()) == 1 && list_has(look(), [](uint32_t h) { return h == bought; }), "a few seconds later his own ones stand in his stored look, with what he bought");
    }
    want(n == 14, "(each time the game had written our piece into his stored look)");
    printf("    (%d saves, in %d of them the game held our piece at that moment)\n", saves, with_ours);
    want(saves == 14 && with_ours >= 4 && !bad_saves, "in every saved game he has his own eyes and all else he had");
    want(said("stood in what it writes down, the save has his own eyes instead") == with_ours, "the log names each of them");
    want(way_on(me) == way && shows(me, COLOUR[2]) && bare[0] == 0 && !said("stays off"), "and he still wears the colour");
    end();
}
// The save at the same instant as the stored look, over ten minutes of play, F5 and other clothes in between.
void ten_minutes(int way) {
    begin(way); seconds(3);
    for (int i = 0; i < 10; ++i) {
        saves_in(61 * i + 20 + 0.1 * i); in(61 * i + 16.8, [] { buys(); });
        in(61 * i + 40, [] { build(doll, clothes(2, false), JASONS); f5(true); }); in(61 * i + 50, [] { f5(false); });
        in(61 * i + 55, [] { List v; for (const auto& p : worn(me)) v.push_back({rules::plain(p.h), p.v}); dress(me, v); });  // an outfit of the game's
    }
    seconds(620);
    printf("    (%d saves, in %d of them the game held our piece at that moment)\n", saves, with_ours);
    want(saves == 10 && with_ours >= 5 && !bad_saves, "every saved game has his own eyes");
    want(way_on(me) == way && !said("stays off"), "and he still wears the colour");
    end();
}
// F5 stays open for a while with one of ours in his stored look, and the game saves meanwhile.
void f5_open(int way) {
    begin(way); seconds(3); build(doll, clothes(2, false), JASONS); f5(true); write_look(); saves_in(2); saves_in(62); const int n = look_stores; seconds(65);
    want(look_stores == n && list_has(look(), OURS), "(with F5 open the stored look is left alone)");
    want(saves == 2 && with_ours == 2 && !bad_saves, "both saved games have his own eyes");
    f5(false); seconds(6); end();
}
// Another version of the game, or another mod in that place: no piece is made at all.
uintptr_t other_mod(uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d) { return save_writer(a, b, c, d); }
void no_way_in(int way) {
    put(SAVE_ENTRY, uintptr_t(&other_mod)); begin(way); seconds(10);
    want(eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]) && !pieces_put && !wholes_put && ai::rows.size() == size_t(way == 2 ? 4 : 3), "no piece of ours is made: his own eyes, the colour on their material as always");
    want(said("stays off until the game is started again: the game's saves cannot be kept clean") == 1 && ptr(SAVE_ENTRY) == uintptr_t(&other_mod), "the log says why, and the other mod is left alone");
    buys(); saves_in(4); seconds(8); want(!bad_saves && !with_ours, "nothing of ours in a save"); end();
}
void gives_up(const char* why, double within = 8) {
    seconds(within);
    want(said(why) == 1 && eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]), "it is off for this start, his own eyes are back on, the log says why");
    want(!list_has(look(), OURS), "and none of ours is in what the game keeps of him");
    buys(); saves_in(4); seconds(8); want(eyes_on(me) == JASON_EYE && !list_has(look(), OURS), "it stays that way"); end();
}
void by_another_way(int way) {
    begin(way); seconds(3); elsewhere = true; write_look(); saves_in(1);
    gives_up("stays off until the game is started again: the game saved without coming through here");
}
void taken_away(int way) {
    begin(way); seconds(3); saves_in(1); seconds(4); want(way_on(me) == way, "one save, all is well");
    put(SAVE_ENTRY, uintptr_t(&save_writer)); write_look();
    gives_up("stays off until the game is started again: another mod has taken away");
}
void in_front(int way) {  // a mod that puts its own there and calls what it found
    begin(way); seconds(3); static uintptr_t found; found = ptr(SAVE_ENTRY);
    put(SAVE_ENTRY, uintptr_t(+[](uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d) { return reinterpret_cast<vw::SaveFn>(found)(a, b, c, d); }));
    write_look(); saves_in(0.1); seconds(8);
    want(way_on(me) == way && with_ours == 1 && !bad_saves && !said("stays off"), "the saves still come through here"); end();
}
void odd_layout(int way) {
    begin(way); seconds(3); odd_copy = true; elsewhere = true; in(1, [] { g_bs_sv = 1; game_saves(); }); in(2, [] { g_bs_sv = 0; });
    gives_up("stays off until the game is started again: a save of the game was not laid out as known");
}
// The switch goes back to 0 while one of ours stands in his stored look: nothing is made any more, and the save is still looked at.
void switched_off(int way) {
    begin(way); seconds(3); buys(1); saves_in(0.9); seconds(1.1); g_cfg.jason_eyes = false; g_cfg.jason_eyes_way = 0; seconds(8);
    want(eyes_on(me) == JASON_EYE && !bad_saves && with_ours == 1 && !list_has(look(), OURS), "0 while the game runs: his own eyes, on him, in his stored look and in the save"); end();
}
// This part of Modmee ends (a new core, or the game closes): he may still wear the piece, so the way into the save stays.
void core_ends(int way) {
    begin(way); seconds(3); write_look(); eye_piece::shutdown(); vw::guard_out(); save_now();
    want(with_ours == 1 && !bad_saves && ptr(SAVE_ENTRY) != uintptr_t(&save_writer), "a save after that has his own eyes too");
}
void core_ends_unused(int) {
    begin(0); seconds(3); want(ptr(SAVE_ENTRY) == uintptr_t(&save_writer), "the switch at 0: the way into the save is as the game has it");
    want(vw::guard_in(), "(the game's wardrobe uses it)"); eye_piece::shutdown(); vw::guard_out();
    want(ptr(SAVE_ENTRY) == uintptr_t(&save_writer), "and it is given back as before");
}

// ---- a saved game that is broken already
const Item HEAD{0x1ffa54dc, rules::BASE}, WHISKERS{BEARD, rules::BASE}, INK{0x555, 0x44};
void old_one(int way, uint32_t who, int slot) {
    const List was{HEAD, {rules::id_of(2, uint32_t(slot)), rules::BASE}, INK, WHISKERS};
    const size_t from = mark(); begin(way, who); look() = was; ++g_load_over_gen; seconds(12);
    want(orig_sorted(look()) == orig_sorted({HEAD, {JASON_EYE, rules::BASE}, INK, WHISKERS}), "his own eyes stand in it, and all else as it was");
    want(said("the look the game keeps for Jason held the coloured eye piece", from) == 1 && said("verified=1", from) == 1, "the log says so once");
    if (!way) want(!pieces_put && !wholes_put && backups == 1 && ptr(SAVE_ENTRY) == uintptr_t(&save_writer), "also with the switch at 0, with a backup file, and nothing else was done");
    save_now(); want(!bad_saves, "the next save has them"); end();
}
void old_save(int way) { old_one(way, 2, 0); }  // 0.42.6 with eye_jason=1 or 2 has left its piece in it, and this start may make the same id for itself
void old_save_other_id(int way) { old_one(way, 2, 9); }
void old_save_lucia(int way) { old_one(way, 1, 0); }  // the same while Lucia is played
void old_save_left_alone(int) {
    const List was{HEAD, {rules::id_of(2, 0), rules::BASE}, WHISKERS};
    g_cfg.eyes_in_save = false; begin(0); look() = was; const size_t from = mark(); seconds(20);
    want(look() == was && !look_stores && !said("OWN EYES", from), "eyes_in_save=0 and no colour of ours: as in 0.42.6, nothing is touched");
}
void no_eyes(int) {
    begin(0);
    const auto one = [](const char* what, uint32_t who, const List& was, bool repaired, bool on = true) {
        g_who_played = who; me = bodies[who]; g_cfg.eyes_in_save = on; ++g_load_over_gen; look() = was; backups = look_stores = 0; const size_t from = mark(); seconds(12);
        List now = was; if (repaired) now.push_back({JASON_EYE, rules::BASE});
        want(orig_sorted(look()) == orig_sorted(now) && look_stores == repaired && backups == repaired && said("had no eyes", from) == repaired, what);
    };
    one("his own head and no eyes: his own ones go in, once, with a backup file", 2, {HEAD, INK, WHISKERS}, true);
    one("the same while Lucia is played", 1, {HEAD, INK, WHISKERS}, true);
    one("eyes_in_save=0: left as it is", 2, {HEAD, INK, WHISKERS}, false, false);
    one("another head: nobody's business here", 2, {{0x51481f61, rules::BASE}, WHISKERS}, false);
    one("other eyes: his choice", 2, {HEAD, {LUCIA_EYE, rules::BASE}, WHISKERS}, false);
    story_body::placeless = {0x666};
    one("a piece whose place is not known could be his eyes: left alone", 2, {HEAD, {0x666, 1}, WHISKERS}, false);
    active_key = 0x1234; one("an outfit of the story's is on: later", 2, {HEAD, WHISKERS}, false);
    active_key = CLOTHES; const size_t from = mark(); seconds(5); want(eyes_in(look()) == 1 && said("had no eyes", from) == 1, "and then they go in");
    want(!pieces_put && !wholes_put, "nothing was put on him"); end();
}
void not_now(int) {
    begin(0); const List was{HEAD, {rules::id_of(2, 0), rules::BASE}, WHISKERS}; f5(true); look() = was; ++g_load_over_gen;
    const auto wait = [&](const char* what, bool& flag) { flag = true; seconds(10); want(look() == was && !look_stores, what); flag = false; };
    seconds(10); want(look() == was && !look_stores, "with F5 open nothing is written"); g_bs_sv = 1; f5(false); seconds(10); want(look() == was && !look_stores, "nor while the game saves"); g_bs_sq = 1; g_bs_sv = 0; seconds(10); want(look() == was && !look_stores, "nor while a save is due"); g_load_now = true; g_bs_sq = 0;
    wait("nor while it loads", g_load_now); wait("nor on the loading screen", g_load_screen); wait("nor while his original outfit is due", orig_due);
    g_pool_ok = false; seconds(10); want(look() == was && !look_stores, "nor with a pool that is not known"); g_pool_ok = true;
    seconds(5); want(!list_has(look(), OURS) && eyes_in(look()) == 1, "then it is"); end();
}
void refused(int) {  // the game does not take what is written, or takes something else
    begin(0); const List was{HEAD, {rules::id_of(2, 0), rules::BASE}, WHISKERS}; look() = was;
    ++g_load_over_gen; no_backup = true; seconds(20); want(look() == was && !look_stores && said("verified=0"), "no backup file: nothing is written, and the log says so"); no_backup = false;
    ++g_load_over_gen; int asked = 0; on_store = [&](uint32_t, List&) { ++asked; return false; }; seconds(600);
    want(look() == was && asked && asked <= 9, "the game says no: it stays as it is, and it is not asked for ever");
    bool second = false; const auto odd = [&](uint32_t, List& v) { if (!second) v.pop_back(); second = !second; return true; };
    ++g_load_over_gen; on_store = odd; size_t from = mark(); seconds(3);
    want(said("the old one is back: 0", from) == 1 && !list_has(look(), OURS), "something else than asked for was written, and the old look has a piece this start does not know: the log says so");
    item(rules::id_of(2, 0), 0, 1, 2); look() = was; second = false; ++g_load_over_gen; from = mark(); seconds(1.5);
    want(look() == was && said("the old one is back: 1", from) == 1, "the same with a piece it knows: the old look is back, whole"); on_store = {};
    ++g_load_over_gen; seconds(6); want(eyes_in(look()) == 1 && !list_has(look(), OURS), "after the next load it works"); end();
}

int main(int, char** v) {
    const std::string c = v[1]; const int way = atoi(v[2]);
    g_cfg.eyes_in_save = *v[3] == '1';
    const std::map<std::string, void (*)(int)> all{{"purchase", purchase}, {"ten_minutes", ten_minutes}, {"f5_open", f5_open}, {"no_way_in", no_way_in}, {"by_another_way", by_another_way}, {"taken_away", taken_away},
        {"in_front", in_front}, {"odd_layout", odd_layout}, {"switched_off", switched_off}, {"core_ends", core_ends}, {"core_ends_unused", core_ends_unused}, {"old_save", old_save}, {"old_save_other_id", old_save_other_id}, {"old_save_lucia", old_save_lucia}, {"old_save_left_alone", old_save_left_alone},
        {"no_eyes", no_eyes}, {"not_now", not_now}, {"refused", refused}};
    all.at(c)(way);
    if (bad || (v[4] && !strcmp(v[4], "log"))) for (const auto& l : lines) printf("      %s\n", l.c_str());
    return bad != 0;
}
'''
# (case, jason_eyes, eyes_in_save). With a colour on, no save gets the coloured pair whatever eyes_in_save says: that switch is only about
# the saved games of somebody who has no colour on.
CASES = [(c, w, s) for s in (1, 0) for c in ('purchase', 'ten_minutes', 'f5_open', 'no_way_in', 'by_another_way', 'taken_away', 'in_front', 'odd_layout', 'switched_off', 'core_ends') for w in (1, 2)] + [
    ('core_ends_unused', 0, 1), *[(c, w, s) for c in ('old_save', 'old_save_other_id', 'old_save_lucia') for w, s in ((0, 1), (2, 1), (2, 0))], ('old_save_left_alone', 0, 0), ('no_eyes', 0, 1), ('not_now', 0, 1), ('refused', 0, 1)]


def main():
    wanted = sys.argv[1:]
    red = 0
    if (src / 'core/own_eyes_save.hpp').exists():
        eyes['run']('save', rules)
    else:
        red = 1
        print('FAILED: there is no core/own_eyes_save.hpp: nothing goes through what the game writes down')
    with TemporaryDirectory(prefix='mm-own-eyes-save-') as d:
        cpp, exe = Path(d) / 'game.cpp', Path(d) / 'game'
        cpp.write_text(eyes['game'].replace('@REAL@', eyes['world']) + last)
        subprocess.run([*eyes['GAME_FLAGS'], str(cpp), '-o', str(exe), '-lpthread'], check=True)

        def one(case):
            return case, subprocess.run([str(exe), case[0], str(case[1]), str(case[2]), *(['log'] if wanted else [])], capture_output=True, text=True, timeout=100)
        with ThreadPoolExecutor(3) as jobs:
            done = list(jobs.map(one, [c for c in CASES if not wanted or c[0] in wanted]))
    for (name, way, save), r in done:
        print(f"{'ok' if not r.returncode else 'FAILED'} {name} jason_eyes={way} eyes_in_save={save}")
        print(r.stdout[-9000:] + r.stderr[-3000:], end='')
        red += r.returncode != 0
    if red:
        raise SystemExit(f'{red} of {len(done) + 1} parts failed')
    print(f'own eyes in the save: PASS, {len(done)} cases')


main()
