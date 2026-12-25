"""Jason's own eyes with a chosen colour (jason_eyes=1 or 2; it was eye_jason in 0.42.6), offline. No game data: every record in
here is made here.

1. core/own_eyes.hpp: the private ids (no two alike, none of them taken for another), a worn list never shows one of them,
   the copied item names our picture in the state that is worn and nothing else of it changes, a state it does not have comes
   from its parent as the game looks one up, what is read back is checked to the last field, and nothing puts eyes on in a
   circle.
2. The real own_eyes.inc with the real pool of the game around it left out: a body that wears clothes, an item list and a
   table of picture names of its own. The colour goes on and comes off again; every refusal leaves him with his own eyes.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
src = root / 'source/src'
FLAGS = ['clang++', '-std=c++20', '-O1', '-g', '-I', str(src), '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
         '-Wall', '-Wextra', '-Wshadow', '-Werror']

GAME_FLAGS = ['clang++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-but-set-variable',
              '-Wno-missing-field-initializers', '-Wno-ignored-attributes', '-Wno-return-type', '-Wno-dangling-else', '-I', str(src),
              '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined']

first = r'''
#include "core/own_eyes.hpp"
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <memory>
#include <set>
#include <vector>
#define CHECK(x) ((x) ? void() : (printf("FAIL line %d: %s\n", __LINE__, #x), exit(1)))
namespace oe = own_eyes;
struct Item {
    uint32_t h = 0, v = 0;
    bool operator==(const Item&) const = default;
};
using List = std::vector<Item>;
struct Mem {
    int bad = -1, reads = 0;
    bool read(uint64_t at, void* out, size_t n)
    {
        if (reads++ == bad) return false;
        memcpy(out, reinterpret_cast<const void*>(at), n);
        return true;
    }
};
List hidden(List v) { v.resize(oe::hide(v.data(), uint32_t(v.size()))); return v; }

void ids()
{
    std::set<uint32_t> all, places;
    for (int way : {1, 2})
        for (uint32_t i = 0; i < oe::PER_WAY; ++i) {
            const uint32_t h = oe::id_of(way, i);
            CHECK(all.insert(h).second && oe::ours(h) && oe::way_of(h) == way && oe::plain(h) == oe::OWN);
            places.insert(h >> 7);
            for (const uint32_t near : {h - 1, h + 1, h - 2, h + 2, h ^ 0x80000000u, h + 0x40, h - 0x40}) CHECK(!oe::ours(near) && oe::plain(near) == near && !oe::way_of(near));
        }
    CHECK(all.size() == oe::SLOTS && places.size() == oe::SLOTS);
    for (const uint32_t h : {0u, 1u, 0xffffffffu, oe::OWN, 0x9b098d4eu, 0x1ce34b65u, oe::FIRST - oe::STEP, oe::FIRST + oe::SLOTS * oe::STEP, oe::BASE, oe::PLACE})
        CHECK(!oe::ours(h) && oe::plain(h) == h);
}
void lists()
{
    const uint32_t a = oe::id_of(1, 0), b = oe::id_of(2, 5);
    const Item own{oe::OWN, oe::BASE}, shirt{11, 1}, shoes{12, 2};
    CHECK(hidden({}) == List{});
    CHECK((hidden({shirt, own, shoes}) == List{shirt, own, shoes}));
    CHECK((hidden({shirt, {a, oe::BASE}, shoes}) == List{shirt, own, shoes}));
    CHECK((hidden({{b, 77}}) == List{own}));                                       // (whatever state it is in)
    CHECK((hidden({{a, oe::BASE}, shirt, own}) == List{shirt, own}));              // his own is there already: only once
    CHECK((hidden({own, {a, oe::BASE}, {b, oe::BASE}}) == List{own}));
    CHECK((hidden({{a, oe::BASE}, {b, oe::BASE}, shoes}) == List{own, shoes}));
    CHECK((hidden({{oe::OWN, 5}, {a, oe::BASE}}) == List{{oe::OWN, 5}}));
    List v{shirt, own, shoes};
    CHECK(oe::put_in(v, a) && (v == List{shirt, {a, oe::BASE}, shoes}));
    CHECK(!oe::put_in(v, b) && v[1].h == a);                                       // one of ours is in it already
    v = {shirt, shoes};
    CHECK(!oe::put_in(v, a) && (v == List{shirt, shoes}));                         // somebody else's eyes, or none
    v = {{oe::OWN, 0x6fa34840u}, shirt};
    CHECK(!oe::put_in(v, a) && v[0].h == oe::OWN);                                 // his eyes in another state (a closed one)
    v = {own, shirt, own};
    CHECK(!oe::put_in(v, a));
    v = {shirt, own};
    CHECK(!oe::put_in(v, 0) && !oe::put_in(v, shirt.h) && (v == List{shirt, own}));
}
// ---- an item of the game and its insert
template <class T> void put(uint8_t* p, size_t at, T v) { memcpy(p + at, &v, sizeof v); }
struct Thing {
    alignas(16) uint8_t rec[oe::ITEM];
    std::vector<uint8_t> states;
    Thing(uint32_t id, uint32_t n, uint32_t base, uint64_t map)
    {
        for (size_t i = 0; i < sizeof rec; ++i) rec[i] = uint8_t(i * 7 + 3);
        states.resize(n * oe::STATE);
        for (size_t i = 0; i < states.size(); ++i) states[i] = uint8_t(i * 13 + 5);
        for (uint32_t i = 0; i < n; ++i) {
            uint8_t* s = states.data() + i * oe::STATE;
            put(s, 0, i == base ? oe::BASE : 0x100u + i), put(s, 8, uint64_t(0x1000 + i)), put(s, 0x10, i == base ? map : uint64_t(0x2000 + i));
            put(s, 0x18, uint64_t(0x3000 + i)), put(s, 0x20, uint64_t(0x4000 + i));
        }
        put(rec, 0, id), put(rec, 4, 0xaabbccddu), put(rec, 8, n), put(rec, 0x0c, n), put(rec, 0x18, oe::PLACE);
        arm();
    }
    void arm() { put(rec, 0x10, uint64_t(states.data())); }
    uint64_t at() const { return uint64_t(rec); }
};
constexpr uint64_t PICTURE = 0x59d446bc9ed24408ull;
void copies()
{
    for (const uint32_t donor : {oe::OWN, 0x1ce34b65u})
        for (uint32_t n = 1; n <= oe::MOST_STATES; ++n)
            for (uint32_t base = 0; base < n; ++base) {
                Thing d(donor, n, base, donor == oe::OWN ? oe::OWN_MAP : 0x47a0ull);
                const std::vector<uint8_t> before(d.rec, d.rec + oe::ITEM), states = d.states;
                const uint32_t id = oe::id_of(donor == oe::OWN ? 1 : 2, n);
                Mem m;
                oe::Kit k;
                CHECK(oe::copy_of(m, [&](uint32_t h) { return h == donor ? d.at() : 0; }, donor, id, PICTURE, k).empty());
                CHECK(k.n == n && k.base == base && k.from == donor && k.map() == PICTURE && k.model() == 0x1000 + base);
                // the donor is what it was, and the copy differs from it in the id and in that one picture
                CHECK(!memcmp(d.rec, before.data(), oe::ITEM) && d.states == states);
                CHECK(oe::field<uint32_t>(k.rec, 0) == id && !memcmp(k.rec + 4, d.rec + 4, oe::ITEM - 4));
                for (size_t i = 0; i < n * oe::STATE; ++i)
                    if (i < base * oe::STATE + 0x10 || i >= base * oe::STATE + 0x18) CHECK(k.states[i] == states[i]);
                // the game takes a deep copy of what arm() hands over
                const auto* r = static_cast<const uint8_t*>(oe::arm(k));
                CHECK(oe::field<uint64_t>(r, 0x10) == uint64_t(k.states.data()));
                Thing made(id, n, base, PICTURE);
                memcpy(made.rec, r, oe::ITEM);
                made.states.assign(k.states.data(), k.states.data() + n * oe::STATE);
                made.arm();
                CHECK(oe::check(m, made.at(), k).empty());
                put(made.rec, 0x28, uint64_t(0x123456));  // (a field of the game's own)
                CHECK(oe::check(m, made.at(), k).empty());
                // everything it has to hold, one field at a time
                for (const size_t at : {0x00, 0x04, 0x0c, 0x18, 0x1c, 0x20, 0x21, 0x22, 0x24}) {
                    made.rec[at] ^= 1;
                    CHECK(!oe::check(m, made.at(), k).empty());
                    made.rec[at] ^= 1;
                }
                put(made.rec, 8, n - 1);
                CHECK(!oe::check(m, made.at(), k).empty());
                put(made.rec, 8, n + 3);  // (more room than states: the game's own business)
                CHECK(oe::check(m, made.at(), k).empty());
                for (const uint64_t p : {uint64_t(0), uint64_t(d.states.data()), uint64_t(k.states.data())}) {
                    put(made.rec, 0x10, p);
                    CHECK(!oe::check(m, made.at(), k).empty());
                }
                made.arm();
                for (uint32_t i = 0; i < n; ++i)
                    for (const size_t at : {0x00, 0x08, 0x10, 0x18, 0x20, 0x27}) {
                        made.states[i * oe::STATE + at] ^= 1;
                        CHECK(!oe::check(m, made.at(), k).empty());
                        made.states[i * oe::STATE + at] ^= 1;
                    }
                CHECK(oe::check(m, made.at(), k).empty() && !oe::check(m, 0, k).empty());
                for (int bad = 0; bad <= int(n); ++bad) {
                    Mem broken;
                    broken.bad = bad;
                    CHECK(!oe::check(broken, made.at(), k).empty());
                }
            }
    // what is refused and why, and then nothing of the kit is touched
    const uint32_t id = oe::id_of(1, 0);
    const auto no = [&](const char* what, const char* reason, uint32_t donor, uint32_t as, uint64_t picture, std::function<void(Thing&)> spoil, int bad = -1) {
        Thing d(oe::OWN, 3, 1, oe::OWN_MAP);
        spoil(d);
        Mem m;
        m.bad = bad;
        oe::Kit k;
        const std::string why = oe::copy_of(m, [&](uint32_t h) { return h == donor ? d.at() : 0; }, donor, as, picture, k);
        if (why != reason || k.n || k.from || k.donor_states) printf("FAIL: %s: \"%s\", not \"%s\"\n", what, why.c_str(), reason), exit(1);
    };
    const auto fine = [](Thing&) {};
    const char *args = "no picture or no id of our own", *laid = "it is not laid out as in 1.0.2.1", *list = "its states cannot be read", *names = "it names another model or picture than expected";
    no("no picture", args, oe::OWN, id, 0, fine);
    no("not an id of ours", args, oe::OWN, 0x1234, PICTURE, fine);
    no("a copy of a copy", args, id, id, PICTURE, fine);
    no("another item stands there", laid, 0x1ce34b65u, id, PICTURE, fine);
    no("not a piece for the eyes", laid, oe::OWN, id, PICTURE, [](Thing& d) { put(d.rec, 0x18, 0x378ad10cu); });
    no("too many states", list, oe::OWN, id, PICTURE, [](Thing& d) { put(d.rec, 8, 40u), put(d.rec, 0x0c, oe::MOST_STATES + 1); });
    no("less room than states", list, oe::OWN, id, PICTURE, [](Thing& d) { put(d.rec, 8, 2u); });
    no("no list of states", list, oe::OWN, id, PICTURE, [](Thing& d) { put(d.rec, 0x10, uint64_t(0)); });
    no("no states, and its parent is not there", oe::NOT_THERE, oe::OWN, id, PICTURE, [](Thing& d) { put(d.rec, 8, 0u), put(d.rec, 0x0c, 0u); });
    no("the state that is worn is missing, and its parent is not there", oe::NOT_THERE, oe::OWN, id, PICTURE, [](Thing& d) { put(d.states.data(), oe::STATE, 0x55u); });
    no("it is there twice", "it has the state that is worn twice", oe::OWN, id, PICTURE, [](Thing& d) { put(d.states.data(), 0, oe::BASE); });
    no("no model", names, oe::OWN, id, PICTURE, [](Thing& d) { put(d.states.data(), oe::STATE + 8, uint64_t(0)); });
    no("no picture of its own", names, oe::OWN, id, PICTURE, [](Thing& d) { put(d.states.data(), oe::STATE + 0x10, uint64_t(0)); });
    no("another picture than his", names, oe::OWN, id, PICTURE, [](Thing& d) { put(d.states.data(), oe::STATE + 0x10, uint64_t(9)); });
    no("our picture is on it already", names, oe::OWN, id, oe::OWN_MAP, fine);
    no("the record cannot be read", "it cannot be read", oe::OWN, id, PICTURE, fine, 0);
    no("the states cannot be read", list, oe::OWN, id, PICTURE, fine, 1);
}
// A state that an item does not have: the game takes it from the parent, or from the parent's parent, and so on.
void parents()
{
    const uint32_t id = oe::id_of(2, 3), donor = 0x1ce34b65u;
    std::vector<std::unique_ptr<Thing>> all;  // the game's list: the donor, its parent 0x5001, that one's parent 0x5002, ...
    const auto add = [&](uint32_t h, uint32_t n, uint32_t base, uint32_t parent, uint32_t place) {
        all.push_back(std::make_unique<Thing>(h, n, base, 0x47a0));
        put(all.back()->rec, 4, parent), put(all.back()->rec, 0x18, place);
    };
    const auto find = [&](uint32_t h) {
        for (const auto& t : all)
            if (oe::field<uint32_t>(t->rec, 0) == h) return t->at();
        return uint64_t(0);
    };
    const auto why = [&](int bad = -1) {
        Mem m;
        m.bad = bad;
        oe::Kit k;
        std::string s = oe::copy_of(m, find, donor, id, PICTURE, k);
        CHECK(s.empty() == (k.n != 0));
        return s;
    };
    constexpr uint32_t NONE = 99;
    for (uint32_t own = 0; own <= oe::MOST_STATES; ++own)  // its own states: others than the one that is worn
        for (uint32_t far = 1; far <= uint32_t(oe::DEEPEST); ++far)
            for (uint32_t base = 0; base < 3; ++base) {
                all.clear();
                add(donor, own, NONE, 0x5001, oe::PLACE);
                for (uint32_t i = 1; i <= far; ++i) add(0x5000 + i, i == far ? 3 : i % 2, i == far ? base : NONE, 0x5001 + i, i);
                const Thing &d = *all.front(), &from = *all.back();
                std::vector<uint8_t> before;
                for (const auto& t : all) before.insert(before.end(), t->rec, t->rec + oe::ITEM), before.insert(before.end(), t->states.begin(), t->states.end());
                if (far == uint32_t(oe::DEEPEST) || own == oe::MOST_STATES) {
                    CHECK(why() == (far == uint32_t(oe::DEEPEST) ? "neither it nor a parent of it has a state of the usual name" : "it has no room for the state of its parent"));
                    continue;
                }
                Mem m;
                oe::Kit k;
                CHECK(oe::copy_of(m, find, donor, id, PICTURE, k).empty());
                CHECK(k.n == own + 1 && k.base == own && k.from == 0x5000 + far && k.map() == PICTURE && k.model() == 0x1000 + base);
                // the record is the donor's but for the id and the number of states; the state behind its own ones is the parent's but for the picture
                CHECK(oe::field<uint32_t>(k.rec, 0) == id && oe::field<uint32_t>(k.rec, 4) == 0x5001 && oe::field<uint32_t>(k.rec, 8) == own + 1 && oe::field<uint32_t>(k.rec, 0x0c) == own + 1);
                CHECK(!memcmp(k.rec + 0x18, d.rec + 0x18, oe::ITEM - 0x18));
                for (size_t i = 0; i < own * oe::STATE; ++i) CHECK(k.states[i] == d.states[i]);
                for (size_t i = 0; i < oe::STATE; ++i)
                    if (i < 0x10 || i >= 0x18) CHECK(k.states[own * oe::STATE + i] == from.states[base * oe::STATE + i]);
                std::vector<uint8_t> after;
                for (const auto& t : all) after.insert(after.end(), t->rec, t->rec + oe::ITEM), after.insert(after.end(), t->states.begin(), t->states.end());
                CHECK(before == after);
                // read back: with states of its own it is right, with the donor's or the parent's it is not
                Thing made(id, own + 1, own, PICTURE);
                memcpy(made.rec, oe::arm(k), oe::ITEM);
                made.states.assign(k.states.data(), k.states.data() + (own + 1) * oe::STATE);
                made.arm();
                CHECK(oe::check(m, made.at(), k).empty());
                for (const uint64_t p : {uint64_t(d.states.data()), uint64_t(from.states.data())}) {
                    put(made.rec, 0x10, p);
                    CHECK(!oe::check(m, made.at(), k).empty());
                }
            }
    all.clear();
    CHECK(why() == oe::NOT_THERE);  // the donor itself
    add(donor, 1, NONE, 0x5001, oe::PLACE);
    CHECK(why() == oe::NOT_THERE);
    add(0x5001, 2, NONE, 0, oe::PLACE);
    CHECK(why() == "neither it nor a parent of it has a state of the usual name");
    put(all.back()->rec, 4, donor);  // a circle
    CHECK(why() == "neither it nor a parent of it has a state of the usual name");
    put(all.back()->rec, 4, 0x5001u);
    CHECK(why() == "neither it nor a parent of it has a state of the usual name");
    for (const uint32_t i : {0u, 1u}) put(all.back()->states.data(), i * oe::STATE, oe::BASE);
    CHECK(why() == "it has the state that is worn twice");
    put(all.back()->states.data(), 0, 0x55u);
    CHECK(why().empty());
    put(all.back()->states.data(), oe::STATE + 0x10, uint64_t(0));
    CHECK(why() == "it names another model or picture than expected");
    put(all.back()->states.data(), oe::STATE + 0x10, uint64_t(0x47a0));
    CHECK(why().empty());
    CHECK(why(0) == "it cannot be read" && why(1) == "its states cannot be read" && why(2) == "it cannot be read" && why(3) == "its states cannot be read");
    put(all.back()->rec, 0, 0x5009u);
    CHECK(why() == oe::NOT_THERE);
}
void when()
{
    // a body that takes everything off again: three rounds of three, a second apart, and then never again
    oe::Puts p;
    int n = 0;
    double last = -9;
    for (double t = 0; t < 600; t += 0.05)
        if (p.may(t)) {
            CHECK(t - last >= oe::Puts::PAUSE);
            p.asked(t), last = t, ++n;
        }
    CHECK(n == oe::Puts::TRIES * oe::Puts::ROUNDS && p.over() && last < 70);
    // one that keeps it: the count starts anew, so a dress every few minutes costs nothing
    p = {};
    n = 0;
    double off = 0;  // when the game takes it off again
    bool on = false;
    for (double t = 0; t < 3600; t += 0.05) {
        if (on && t >= off) on = false;
        if (on) p.is_on(t);
        else if (p.may(t)) p.asked(t), on = true, off = t + 20, ++n;
    }
    CHECK(!p.over() && n > 150);
    // on for a moment only does not count as held
    p = {};
    n = 0, on = false;
    for (double t = 0; t < 3600; t += 0.05) {
        if (on && t >= off) on = false;
        if (on) p.is_on(t);
        else if (p.may(t)) p.asked(t), on = true, off = t + 3, ++n;
    }
    CHECK(p.over() && n == oe::Puts::TRIES * oe::Puts::ROUNDS);
}
void decisions()
{
    using oe::Eyes;
    const auto d = [](int way, int wears, bool wanted, bool ready, double without) { return oe::decide({way, wears, wanted, ready, without}); };
    for (const int wears : {0, 1, 2})
        for (const bool ready : {false, true})
            for (const double t : {0., 99.}) {
                // the switch is off, or no colour is chosen: his own, and nothing at all is done to a body that has them
                CHECK(d(0, wears, true, ready, t) == (wears ? Eyes::own : Eyes::leave));
                for (const int way : {1, 2}) CHECK(d(way, wears, false, ready, t) == (wears ? Eyes::own : Eyes::leave));
            }
    for (const int way : {1, 2}) {
        for (const int wears : {0, 1, 2}) CHECK(d(way, wears, true, true, 99) == Eyes::colour);
        CHECK(d(way, 0, true, false, 99) == Eyes::leave);            // not ready, and nothing of ours on
        CHECK(d(way, way, true, false, 0) == Eyes::leave);           // on its way again: no flicker
        CHECK(d(way, way, true, false, oe::WITHOUT_MOST) == Eyes::own);
        CHECK(d(way, 3 - way, true, false, 0) == Eyes::own);         // the other way was tried before
    }
}
int main()
{
    ids(), lists(), copies(), parents(), when(), decisions();
    puts("own eyes, rules: ids, lists, copies, states of a parent, read back, when: PASS");
}
'''


def run(name, program, flags=()):
    with TemporaryDirectory(prefix='mm-own-eyes-') as d:
        cpp, exe = Path(d) / f'{name}.cpp', Path(d) / name
        cpp.write_text(program)
        subprocess.run([*FLAGS, *flags, str(cpp), '-o', str(exe)], check=True)
        done = subprocess.run([str(exe)], capture_output=True, text=True, cwd=d, env={**os.environ, 'UBSAN_OPTIONS': 'print_stacktrace=1'})
        sys.stdout.write(done.stdout[-6000:])
        sys.stderr.write(done.stderr[-6000:])
        if done.returncode:
            raise SystemExit(f'{name}: exit {done.returncode}')


# ---- 2: the real own_eyes.inc, with the real eye colours of iris_surface.inc under it, in the small game of eye_again.py
again = {'__file__': str(root / 'tests/eye_again.py')}
exec(compile((root / 'tests/eye_again.py').read_text().split('\ndef main():')[0], 'eye_again.py', 'exec'), again)
game = again['fixture']


def swap(a, b):
    global game
    assert game.count(a) == 1, (game.count(a), a)
    game = game.replace(a, b)


swap('constexpr uint32_t face = 0x77;', 'constexpr uint32_t face = 0xea24b45eu;')
swap('eye_facts = false; } g_cfg;', 'eye_facts = false, jason_eyes = false, eyes_in_save = true; int jason_eyes_way = 0; } g_cfg;')
swap('uint32_t place(uint32_t h) { return known.count(h) ? face : 0x10; }', 'std::set<uint32_t> placeless;            // pieces whose place nobody knows\n'
     'uint32_t place(uint32_t h) { return placeless.count(h) ? 0 : known.count(h) ? face : 0x10; }')
swap('const bool eye = pieces[i] == LUCIA_EYE || pieces[i] == JASON_EYE;', 'const bool eye = pieces[i] == LUCIA_EYE || own_eyes::plain(pieces[i]) == JASON_EYE;')
swap('if (eye) eye_of[p] = pieces[i];', 'if (eye) eye_of[p] = own_eyes::plain(pieces[i]);')
swap('if (at<uint32_t>(list + 272 * i + 16) == eye_of[p])', 'if (own_eyes::plain(at<uint32_t>(list + 272 * i + 16)) == eye_of[p])')
swap('int bind(uint64_t, uintptr_t& b) { b = 1; return 1; }', 'int stock_held;                          // his stock picture, held for him by own_eyes.inc\n'
     'int bind(uint64_t k, uintptr_t& b) { b = k == JASON_MAP ? 2 : 1; stock_held += b == 2; return 1; }')
swap('void unbind(uintptr_t) {}', 'void unbind(uintptr_t b) { stock_held -= b == 2; }')
swap('std::vector<uint32_t> v{0x101, 0x102, who == 1 ? LUCIA_EYE : JASON_EYE, 0x103};', 'std::vector<uint32_t> v{0x101, who == 1 ? 0x144e6ee3u : 0x1ffa54dcu, who == 1 ? LUCIA_EYE : JASON_EYE, 0x103, BEARD};')
swap('    iris_live::tick();\n}\nvoid seconds', '    iris_live::tick();\n    eye_piece::tick();\n    watch();\n}\nvoid seconds')
swap('put(bodies[i] + 40, room(0x200)); }', 'put(bodies[i] + 40, room(0x200)); put(bodies[i] + 0x20, room(0x280)); }')
i = game.index('int bad;\nvoid want(')
game = game[:i] + '@REAL@' + game[i:game.index("// A mask from the game's own wheel")]

world = r'''
// ---- the rest of the plugin and of the game, as far as own_eyes.inc sees them
struct Item {
    uint32_t h = 0, v = 0;
    bool operator==(const Item&) const = default;
};
using List = std::vector<Item>;
namespace rules = ::own_eyes;
constexpr uint32_t FIRST_EYES = 0x1ce34b65u, OTHER_EYES = 0x7e8e71e1u, LAST_EYES = 0x9ab7318cu, PARENT = 0x5001, GRAND = 0x5002, BEARD = 0x300;  // (a beard is on him, but the game's reader leaves it out)
namespace iris_live { namespace tex = surface::tex; }
bool no_row, left_out, refuse_piece, refuse_whole, refuse_outfit, takes_shoes, no_files, list_busy, saving_said;
int pieces_put, wholes_put, looked;      // what Modmee asked the game for
double late;                             // s until the materials of a new look are there
bool still_comes;                        // the one piece the game was asked for goes on over clothes that came in between, too
std::set<uint64_t> named;                // the pictures with a row in the game's table of names
int g_bs_sv, g_bs_sq, g_gt_pend = -1, g_gt_cur = -1;
bool g_game_cut, g_bs_on;
bool in_load() { return g_load_now || g_load_screen; }
vise::NativeHandle real_player_ped() { return {9, me}; }
uintptr_t ped_ptr_by_handle(vise::NativeHandle h) { return h.lo == 9 ? h.hi : h.lo == 7 ? doll : 0; }
vise::NativeHandle entity_guid(uintptr_t p) { return p == me ? real_player_ped() : p == doll ? g_doll.h : vise::NativeHandle{}; }
bool exists(vise::NativeHandle h) { return ped_ptr_by_handle(h) != 0; }
bool bs_same(vise::NativeHandle a, vise::NativeHandle b) { return same_h(a, b); }
bool bs_is_body(vise::NativeHandle) { return false; }
bool wheel_allowed(uint32_t) { return true; }
bool game_style_due(uint32_t) { return false; }
bool shower_active(uint32_t) { return false; }
uint32_t gt_who_of(uintptr_t p) { return p == me ? g_who_played : 0; }
struct Site {} ;
bool site_ok(const Site&) { return true; }
void ct_allow(uint32_t, uint32_t) {}
struct GtOwn { explicit GtOwn(uintptr_t) {} ~GtOwn() {} };
int wd_find(uint32_t) { return 0; }
uint32_t wd_slot(uint32_t) { return 0; }
int wd_kind_of(uint32_t h) { return h == BEARD ? 1 : h == 0x103 ? 0 : -1; }
namespace wd { struct { int group; } CATS[] = {{0}, {1}}; }
struct { uint32_t who = 0; List items; } g_wd_copy_settled;
struct GtOut { uint32_t who = 0; List want; };
std::vector<GtOut> g_gt_outs;
struct Game { uintptr_t actor = 0; List pieces; };
std::map<uint32_t, Game> g_gt_game;

// the game's item list: every entry has states of its own, an entry put in again counts one more
namespace ai {
std::map<uint32_t, uintptr_t> rows;
std::map<uint32_t, int> count;
struct Lock { bool held = !list_busy; };
struct Cat { uint32_t cnt = 0; };
bool cat_read(Cat& c) { c.cnt = uint32_t(rows.size()); return true; }
uintptr_t cat_find(const Cat&, uint32_t id, uint32_t* = nullptr, bool = false) { ++looked; auto i = rows.find(id); return i == rows.end() ? 0 : i->second; }
bool seh_insert(const void* rec) {
    uint8_t r[rules::ITEM]; memcpy(r, rec, sizeof r);
    const auto id = rules::field<uint32_t>(r, 0), n = rules::field<uint32_t>(r, 8);
    ++count[id];
    if (rows.count(id)) return true;
    const auto states = room(n * rules::STATE), at = room(sizeof r);
    memcpy(reinterpret_cast<void*>(states), reinterpret_cast<const void*>(rules::field<uint64_t>(r, 0x10)), n * rules::STATE);
    memcpy(r + 0x10, &states, 8); memcpy(reinterpret_cast<void*>(at), r, sizeof r);
    rows[id] = at;
    return true;
}
}
void item(uint32_t id, uint32_t parent, uint64_t model, uint64_t map) {  // an eye item of the game's: worn, left, right
    uint8_t r[rules::ITEM]{}, s[3 * rules::STATE]{};
    const auto w = [](uint8_t* p, size_t at, auto v) { memcpy(p + at, &v, sizeof v); };
    w(r, 0, id); w(r, 4, parent); w(r, 8, 3u); w(r, 12, 3u); w(r, 16, uint64_t(reinterpret_cast<uintptr_t>(s))); w(r, 24, rules::PLACE); w(r, 0x24, 0xc31870edu);
    const uint32_t name[] = {0x6fa34840u, rules::BASE, 0xb8ccc339u};
    for (size_t i = 0; i < 3; ++i) { w(s, i * rules::STATE, name[i]); w(s, i * rules::STATE + 8, model + (i != 1)); w(s, i * rules::STATE + 16, i == 1 ? map : uint64_t(0xbee1)); }
    ai::seh_insert(r); ai::count.erase(id);
}
void child(uint32_t id, uint32_t parent) {  // about half of the game's list is like this: a place, a parent, and no state of its own
    uint8_t r[rules::ITEM]{}; const uint32_t place = rules::PLACE, layer = 0xc31870edu; const auto to = room(sizeof r);
    memcpy(r, &id, 4); memcpy(r + 4, &parent, 4); memcpy(r + 24, &place, 4); memcpy(r + 0x24, &layer, 4);
    memcpy(reinterpret_cast<void*>(to), r, sizeof r); ai::rows[id] = to;
}
void rename_worn(uint32_t id) { const uint32_t other = 0x77; memcpy(reinterpret_cast<void*>(ptr(ai::rows.at(id) + 16) + rules::STATE), &other, 4); }
uint64_t named_by(uint32_t id, size_t state = 1) { const auto i = ai::rows.find(id); return i == ai::rows.end() ? 0 : at<uint64_t>(ptr(i->second + 16) + state * rules::STATE + 16); }
uint64_t model_of(uint32_t id, size_t state = 1) { const auto i = ai::rows.find(id); return i == ai::rows.end() ? 0 : at<uint64_t>(ptr(i->second + 16) + state * rules::STATE + 8); }

// what somebody wears, as the game keeps it, and what the game makes of an outfit
extern std::multimap<double, std::function<void()>> steps;
List worn(uintptr_t p) {
    List v; const auto data = ptr(ptr(p + 40) + 0x150);
    for (unsigned i = 0; i < at<uint32_t>(data + 28); ++i) v.push_back({at<uint32_t>(ptr(data + 32) + 272 * i + 16), rules::BASE});
    return v;
}
std::map<uintptr_t, int> times;          // how often each body was dressed
bool is_eye(uint32_t h) { return rules::plain(h) == JASON_EYE || h == LUCIA_EYE; }
void dress(uintptr_t p, const List& want) {
    std::vector<uint32_t> list; uintptr_t picture = 0; ++times[p];
    for (const auto& i : want) {
        if (rules::ours(i.h)) {
            const auto k = named_by(i.h, at<uint32_t>(ai::rows.at(i.h) + 12) == 3);  // (three states: the worn one is the second)
            if (!named.count(k) || left_out) continue;  // no row in the table of names: the game leaves the whole piece out
            picture = tex::read(k).entry;
        } else if (is_eye(i.h)) picture = i.h == LUCIA_EYE ? LUCIAS : JASONS;
        list.push_back(i.h);
    }
    build(p, list, picture);
    if (late > 0) {
        whole(p, false);
        steps.emplace(g_now + late, [p, was = times[p]] { if (times[p] == was) whole(p, true); });
    }
}
List capture(vise::NativeHandle h, bool* all = nullptr) {
    List v;
    for (const auto& i : worn(ped_ptr_by_handle(h))) if (i.h != BEARD) v.push_back(i);
    v.resize(rules::hide(v.data(), uint32_t(v.size())));
    if (all) *all = true;
    return v;
}
std::map<uint32_t, List> outfits;        // the game's outfits nobody wears
uint32_t next_outfit = 1;
bool coll_valid(uint32_t c) { return c != 0xffffffffu; }
uint32_t coll_new() { outfits[next_outfit]; return next_outfit++; }
void coll_release(uint32_t c) { outfits.erase(c); }
bool coll_insert(uint32_t c, uint32_t h, uint32_t v) { if (refuse_outfit || (rules::plain(h) == JASON_EYE && !ai::rows.count(h))) return false; outfits.at(c).push_back({h, v}); return true; }

// ---- what the game keeps of the two leads: a look and clothes each, never worn from here by itself in this small game
constexpr uint32_t ORIG_APPEARANCE = 0x3db5f65a, CLOTHES = 0x9d26590d;
std::map<uint32_t, std::map<uint32_t, List>> stored;                  // who, key: the pieces, as the game holds them
uint32_t active_key = CLOTHES;
int look_stores, backups;                                             // how often Modmee wrote one, and its backup files
bool no_backup, orig_due, story_dirty;
std::function<bool(uint32_t, List&)> on_store;                        // what goes wrong when the game copies an outfit into them
bool g_pool_ok = true, g_wd_slots_done = true;
std::atomic<uint32_t> g_story_dresses{0};
List coll_items_raw(uint32_t c, bool* whole = nullptr) {
    if (whole) *whole = true;
    return c >> 28 == 7 ? stored[c >> 1 & 7][c & 1 ? ORIG_APPEARANCE : CLOTHES] : outfits.at(c);
}
List coll_items(uint32_t c) { auto v = coll_items_raw(c); v.resize(rules::hide(v.data(), uint32_t(v.size()))); return v; }
List orig_sorted(List v) { std::sort(v.begin(), v.end(), [](const Item& a, const Item& b) { return std::pair{a.h, a.v} < std::pair{b.h, b.v}; }); return v; }
bool orig_busy() { return g_cc.open || g_load_screen || g_bs_sv > 0 || g_bs_sq > 0; }
bool orig_due_for(uint32_t) { return orig_due; }
uint32_t orig_active_key(uint32_t) { return active_key; }
List orig_stored(uint32_t who, uint32_t key) { auto v = stored[who][key]; v.resize(rules::hide(v.data(), uint32_t(v.size()))); return v; }
bool orig_store_copy(uint32_t who, uint32_t c) {
    assert(!orig_busy() && !g_load_now && outfits.count(c));
    List v = outfits.at(c); ++look_stores;
    if (on_store && !on_store(who, v)) return false;
    stored[who][ORIG_APPEARANCE] = v;
    return true;
}
bool orig_backup_slot(uint32_t who, uint32_t key, const List& old, const List& clothes) { assert(who == 2 && key == active_key && !old.empty() && clothes == stored[who][CLOTHES]); return !no_backup && ++backups; }
bool orig_store_repair(uint32_t who, const List& old, const List& want, uintptr_t actor, uint32_t load, uint32_t, uint32_t key, const List& clothes, bool unplayed) {
    assert(who == 2 && actor == me && load == g_load_over_gen && key == CLOTHES && !clothes.empty() && unplayed == (g_who_played != who) && old == orig_stored(who, ORIG_APPEARANCE));
    if (orig_busy() || !orig_backup_slot(who, key, old, clothes)) return false;
    const auto c = coll_new(); outfits.at(c) = want;
    const bool done = orig_store_copy(who, c); coll_release(c);
    return done && orig_sorted(stored[who][ORIG_APPEARANCE]) == orig_sorted(want);
}

namespace nat { constexpr uint64_t APPLY_INVENTORY_ITEM_TO_PED = 1; }
namespace vise {
struct NativeCall {
    NativeHandle h{}; std::vector<uint64_t> a; bool yes = false, r = false; uint64_t u = 0;
    void push_handle(NativeHandle x) { h = x; } void push_u64(uint64_t x) { a.push_back(x); } void push_u32(uint32_t x) { a.push_back(x); } void push_bool(bool x) { yes = x; }
    bool return_bool() const { return r; } uint64_t return_u64() const { return u; }
};
}
bool call(uint64_t id, vise::NativeCall& n) {
    if (id == 0x0E21C2761D0FB0EBull) {  // what the game keeps under a key: a list of its own, only to read
        assert(n.a.size() == 2 && (n.a[1] == ORIG_APPEARANCE || n.a[1] == CLOTHES));
        const auto who = uint32_t(n.a[0]);
        n.u = stored.count(who) ? 7u << 28 | who << 1 | (n.a[1] == ORIG_APPEARANCE) : 0xffffffffu;
        return true;
    }
    // one piece goes on over what is worn there, a moment later, unless he is dressed before that
    assert(id == nat::APPLY_INVENTORY_ITEM_TO_PED && n.a.size() == 2 && n.yes && n.a[0] >> 32 == rules::BASE);
    ++pieces_put;
    const auto h = uint32_t(n.a[0]); const auto p = ped_ptr_by_handle(n.h);
    n.r = ai::rows.count(h) && !(refuse_piece && rules::ours(h));
    if (n.r) steps.emplace(g_now + 0.1, [p, h, was = times[p]] {
        if (times[p] != was && !still_comes) return;
        List v; for (const auto& i : worn(p)) if (!is_eye(i.h) && !(takes_shoes && i.h == 0x103)) v.push_back(i);
        v.push_back({h, rules::BASE}); dress(p, v);
    });
    return true;
}
namespace layer1021 {
Site key_site, loaded_site, request_site; bool stopped = false;
struct Key { uint32_t item, variant, flags, pad; };
int prepare(Key* k, Item i, uint32_t, bool first) { *k = {i.h, i.v, 0xff0f0000u, 0}; return first || no_files ? 0 : 1; }  // (its files take a moment)
}
namespace eye_piece { List request(List, const void*); const void* wearer(const void*); }
struct WdPut {  // a whole outfit
    int st = 0; double at = 0; List sent;
    void drop() { st = 0; sent.clear(); }
    bool ask(const List& want, std::string* why) { drop(); ++wholes_put; if (refuse_whole) { *why = "1 of 5 refused"; return false; } sent = eye_piece::request(want, this); st = 1; at = g_now; return true; }
    int poll(vise::NativeHandle h) { if (st != 1) return -1; if (g_now - at < 0.3) return 0; dress(ped_ptr_by_handle(h), sent); drop(); return 1; }
} g_wd_copy, g_wd_keep;
namespace imp { bool build_ok(std::string&) { return true; } }
namespace garment_picture {
struct Mem { bool read(uint64_t at, void* out, size_t n) { if (at < uintptr_t(memory) || at + n > uintptr_t(memory) + sizeof memory) return false; memcpy(out, reinterpret_cast<const void*>(at), n); return true; } };
bool abi(std::string&) { return true; }
bool name_in(uint64_t k, uint64_t like, std::string& why) { assert(like == rules::OWN_MAP); if (no_row) { why = "no row for the picture"; return false; } named.insert(k); return true; }
}
// ---- the game's save: a function of the game fills a private copy of everybody's outfits, and that copy is written down
struct SaveCopy { alignas(8) uint8_t self[0x40]{}, rec[2 * 0x130]{}, of[4 * 0x30]{}; Item pairs[4][256]; } save_copy;
bool odd_copy;                           // the game lays it out in another way
uintptr_t save_writer(uintptr_t self, uintptr_t b, uintptr_t c, uintptr_t d) {
    assert(b == 2 && c == 3 && d == 4 && self == uintptr_t(&save_copy));
    auto& k = save_copy; k = {};
    const auto w = [](uint8_t* p, size_t at, auto v) { memcpy(p + at, &v, sizeof v); };
    w(k.self, 0x10, uintptr_t(k.rec)); w(k.self, 0x18, uint16_t(2));
    for (uint32_t who = 1, n = 0; who <= 2; ++who) {
        const auto r = k.rec + (who - 1) * 0x130;
        w(r, 0, who == 1 ? 0xd058819fu : 0x072b3ff4u); w(r, 0x10, uintptr_t(k.of + n * 0x30)); w(r, 0x18, uint16_t(2));
        for (const auto key : {ORIG_APPEARANCE, CLOTHES}) {
            const auto& v = stored[who][key]; const auto o = k.of + n * 0x30;
            assert(v.size() < 256); std::copy(v.begin(), v.end(), k.pairs[n]);
            w(o, 0, key); w(o, 8, 256u); w(o, 0x0c, uint32_t(v.size())); w(o, 0x10, uintptr_t(k.pairs[n]) + (odd_copy ? 2 : 0)); ++n;
        }
    }
    return 0x1234;
}
#include "vise_wardrobe.hpp"
void Sleep(unsigned) {}
namespace vw {
const uintptr_t RVA_SAVE_OUTFITS = uintptr_t(&save_writer) - g_base, RVA_SAVE_OUTFITS_SLOT = room(8) - g_base;
const Site SAVE_OUTFITS;
void save_patch(uintptr_t self, volatile bool& noting);
void save_patch_guarded(uintptr_t self) { volatile bool noting = false; save_patch(self, noting); }
bool entry_swap(uintptr_t at, uintptr_t was, uintptr_t now) { if (ptr(at) != was) return false; put(at, now); return true; }
@HOOK@}
const uintptr_t SAVE_ENTRY = g_base + vw::RVA_SAVE_OUTFITS_SLOT;
std::map<uint32_t, std::map<uint32_t, List>> written;                 // the last saved game
int saves;
void game_saves() {
    const auto r = reinterpret_cast<uintptr_t (*)(uintptr_t, uintptr_t, uintptr_t, uintptr_t)>(ptr(SAVE_ENTRY))(uintptr_t(&save_copy), 2, 3, 4);
    assert(r == 0x1234); written.clear(); ++saves;
    for (uint32_t n = 0; n < 4; ++n) {
        const auto o = save_copy.of + n * 0x30; uint32_t count = 0, key = 0; memcpy(&key, o, 4); memcpy(&count, o + 0x0c, 4); assert(count <= 256);
        written[1 + n / 2][key] = List(save_copy.pairs[n], save_copy.pairs[n] + count);
    }
}
// The real file
#if __has_include("core/own_eyes_save.hpp")
#include "core/own_eyes_save.hpp"
#endif
#include "own_eyes.inc"

double bare[2];                          // for how long the played one and the copy had no eyes at all
uint32_t eyes_on(uintptr_t p) { uint32_t h = 0; int n = 0; for (const auto& i : worn(p)) if (is_eye(i.h)) h = i.h, ++n; return n == 1 ? h : 0; }
void watch() {
    int k = 0;
    for (const auto p : {me, doll}) {
        if (p && !eyes_on(p)) bare[k] += 1 / 60.0;
        ++k;
        bool all = false;
        for (const auto& i : capture(entity_guid(p), &all)) assert(!rules::ours(i.h));  // nobody else in Modmee ever sees one of ours
    }
}
'''

hook = (src / 'vise_wardrobe.inc').read_text()
i = hook.index('// ---- the outfits in the save ---')
world = world.replace('@HOOK@', hook[i:hook.index('// what a saved outfit cannot be without', i)])  # the real way into the game's save

last = r'''
void choose(int rgb, int act) { material_rgb::irisColour.rgb = rgb; press(act); }
int way_on(uintptr_t p) { return rules::way_of(eyes_on(p)); }
bool same_clothes(uintptr_t p, std::vector<uint32_t> want) { std::vector<uint32_t> v; for (const auto& i : worn(p)) v.push_back(rules::plain(i.h)); std::sort(v.begin(), v.end()); std::sort(want.begin(), want.end()); return v == want; }
bool list_has(const List& v, const std::function<bool(uint32_t)>& what) { return std::any_of(v.begin(), v.end(), [&](const Item& i) { return what(i.h); }); }
void begin(int way, uint32_t who = 2, bool donor = true, const std::function<void()>& list = {}) {  // list: what else stands in the game's list before he is there
    ai::rows.clear(); ai::count.clear();
    if (!ptr(SAVE_ENTRY)) put(SAVE_ENTRY, uintptr_t(&save_writer));
    if (stored.empty()) for (const uint32_t l : {1u, 2u}) for (const auto h : clothes(l, false)) stored[l][h == 0x101 || h == 0x103 ? CLOTHES : ORIG_APPEARANCE].push_back({h, rules::BASE});
    item(rules::OWN, PARENT, 0x82d3, JASON_MAP); item(PARENT, GRAND, 1, 2); item(GRAND, 0, 3, 4);
    g_cfg.jason_eyes = way != 0; g_cfg.jason_eyes_way = way;
    if (way == 2 && donor) item(OTHER_EYES, 0, 0xe764, 0x794f);
    if (list) list();
    game_starts(who);
}
void end() {
    want(outfits.empty(), "no outfit of the game's is left behind");
    want(!list_has(stored[2][ORIG_APPEARANCE], [](uint32_t h) { return rules::ours(h); }), "what the game keeps of him holds none of ours");
    eye_piece::shutdown();
    want(tex::stock_held == 0 && !pool::g_fault, "his stock picture is given back at the end");
}

// The way it is meant: the colour on his material gets a piece of its own, F5 the same, and everything comes off again.
void colour(int way) {
    begin(way); seconds(3);
    const auto first = eyes_on(me);
    want(way_on(me) == way && shows(me, COLOUR[2]), "the played one has the piece, and the colour is on its materials");
    want(named_by(first) == key_for({2, JASON_EYE, BASE_EYE, JASON_MAP}, uint32_t(COLOUR[2])) && named_by(first, 0) == 0xbee1 && named_by(first, 2) == 0xbee1, "it names the coloured picture where it is worn, nothing else is changed");
    want(model_of(first) == (way == 1 ? 0x82d3u : 0xe764u) && named_by(rules::OWN) == JASON_MAP, "the model of its donor, and his own item is as it was");
    want(ai::count[PARENT] == (way == 1) && ai::count[GRAND] == (way == 1) && ai::count[first] == 1, "its parents are held once");
    want(pieces_put == 1 && !wholes_put && same_clothes(me, clothes(2, false)), "one put-on of one piece, his clothes are untouched");
    want(said("is on after") == 1 && said("its materials hold the chosen colour") == 1, "the log says so, with what is on the materials");
    seconds(30);
    want(pieces_put == 1 && way_on(me) == way && shows(me, COLOUR[2]), "half a minute later: nothing more was done, all of it is still on");

    build(doll, clothes(2, false), JASONS);
    f5(true); seconds(4);
    want(eyes_on(doll) == first && shows(doll, COLOUR[2]) && ai::count[first] == 1, "F5 opens: his copy gets the same piece, made only once");
    choose(0x202020, A_PREVIEW_RGB); seconds(4);
    const auto second = eyes_on(doll);
    want(way_on(doll) == way && second != first && shows(doll, 0x202020) && eyes_on(me) == first, "another colour on the preview: another piece, the played one keeps his");
    choose(0x202020, A_APPLY); seconds(4); f5(false); seconds(6);
    want(saved_rgb(2) == 0x202020 && eyes_on(me) == second && shows(me, 0x202020), "Apply: the played one has it after F5");

    build(doll, clothes(2, false), JASONS);
    f5(true); seconds(4); choose(0, A_RESET); seconds(4);
    want(eyes_on(doll) == JASON_EYE && wears(doll, JASONS), "Reset: the preview has his own eyes again");
    f5(false); seconds(6);
    want(eyes_on(me) == JASON_EYE && wears(me, JASONS) && saved_rgb(2) < 0, "and the played one too, with the game's picture");
    want(bare[0] == 0 && bare[1] == 0, "he had eyes the whole time");
    want(!said("stays off"), "nothing was given up");
    end();
}
// The switch off: not one question to the game, not one line.
void nothing(int) {
    begin(0); seconds(10); f5(true); seconds(4); choose(0x202020, A_APPLY); seconds(3); f5(false); seconds(6);
    want(shows(me, 0x202020) && eyes_on(me) == JASON_EYE, "a colour goes on as before");
    want(!looked && !pieces_put && !wholes_put && !said("OWN EYES") && tex::stock_held == 0, "and own_eyes.inc did nothing at all");
}
// The line in modmee.ini is read again while the game runs: one start tries all three.
void switched(int) {
    begin(1); seconds(3);
    want(way_on(me) == 1, "1: his own eyes");
    item(OTHER_EYES, 0, 0xe764, 0x794f); g_cfg.jason_eyes_way = 2; seconds(5);
    want(way_on(me) == 2 && shows(me, COLOUR[2]), "2: the other eyes, with the same colour");
    g_cfg.jason_eyes = false; g_cfg.jason_eyes_way = 0; seconds(5);
    want(eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]), "0: his own piece again, the colour on its materials");
    want(said("OWN EYES: jason_eyes=1") == 1 && said("OWN EYES: jason_eyes=2") == 1 && said("OWN EYES: jason_eyes=0") == 1, "the log says each change once");
    want(bare[0] == 0, "he had eyes the whole time");
    end();
}
void refused_piece(int way) {
    refuse_piece = true; begin(way); seconds(4);
    want(way_on(me) == way && shows(me, COLOUR[2]) && wholes_put == 1, "the game does not take the piece alone: the whole outfit goes on once with it");
    end();
}
void whole_outfit(int way) {
    refuse_piece = true;
    in(0.01, [] { g_gt_game[2] = {me, {{0x103, 5}, {BEARD, rules::BASE}}}; });  // the last whole outfit Modmee knows of
    begin(way);
    want(way_on(me) == way && same_clothes(me, clothes(2, false)), "a piece the game's reader does not tell (a beard) is still on afterwards, nothing is on twice");
    end();
}
void takes_off(int way) {
    takes_shoes = true; begin(way); seconds(4);
    want(said("other pieces are gone (00000103)") == 1 && wholes_put == 1, "the piece went on and another one came off: the whole outfit goes on once");
    want(way_on(me) == way && std::count_if(lines.begin(), lines.end(), [](const std::string& l) { return l.find("is on after") != std::string::npos; }) == 1, "and that is on now");
    want([] { for (const auto& i : worn(me)) if (i.h == 0x103) return true; return false; }(), "with the piece that had come off");
    end();
}
void no_files_come(int way) {
    no_files = true; begin(way); seconds(9);
    want(way_on(me) == way && wholes_put == 1 && said("its files did not come") == 1, "its files do not come within six seconds: the whole outfit");
    end();
}
// What happened on 15 December: the game leaves the piece out, and he stands there without eyes.
void left_out_by_the_game(int way) {
    left_out = true; begin(way); seconds(20);
    want(eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]), "no eye piece in his look: his own is back, with the colour on it as always");
    want(bare[0] > 0 && bare[0] < 3.5, "after three seconds at most");
    want(said("stays off until the game is started again: he had no eyes with it") == 1, "that way is off, the log says why");
    const int n = pieces_put; f5(true); seconds(4); choose(0x202020, A_APPLY); seconds(4); f5(false); seconds(10);
    want(pieces_put == n && bare[0] < 3.5, "and it is not tried again, whatever colour comes");
    end();
}
void no_name(int way) {
    no_row = true; begin(way); seconds(10);
    want(eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]) && !pieces_put && !wholes_put, "no row in the table of picture names: nothing is put on");
    want(said("stays off until the game is started again: no row for the picture") == 1 && ai::rows.size() == size_t(way == 2 ? 4 : 3), "and nothing went into the item list");
    end();
}
void not_in_an_outfit(int way) {
    refuse_outfit = true; begin(way); seconds(10);
    want(eyes_on(me) == JASON_EYE && !pieces_put && !wholes_put && said("does not take the new item into an outfit") == 1, "an empty outfit does not take it: nobody has to try it on");
    end();
}
void refused_all(int way) {
    refuse_piece = refuse_whole = true; begin(way); seconds(120);
    want(eyes_on(me) == JASON_EYE && shows(me, COLOUR[2]) && bare[0] == 0, "nothing goes on: he keeps his own eyes");
    want(pieces_put == 2 && wholes_put == 2 && said("it did not go on twice") == 1, "after two tries that way is off");
    end();
}
void no_donor(int) {
    begin(2, 2, false); seconds(25);
    want(eyes_on(me) == JASON_EYE && said("OWN EYES: not yet: no eye item to copy (1ce34b65: not in the game's list now, 7e8e71e1: not in the game's list now, 9ab7318c: not in the game's list now)") == 1 && !said("stays off") && !pieces_put, "no other eye item in the list: his own stay, and it is asked again later");
    item(OTHER_EYES, 0, 0xe764, 0x794f); seconds(14);
    want(way_on(me) == 2, "it is there now: on");
    end();
}
// About half of the game's list has a parent and no states: the game takes them from the parent. The eyes of the copied head on
// which a colour was seen were like that.
void from_the_parent(int way) {
    begin(way, 2, true, [way] { child(way == 1 ? rules::OWN : FIRST_EYES, 0x5003); item(0x5003, GRAND, 0xb43c, way == 1 ? JASON_MAP : 0x47a0); }); seconds(4);
    const auto id = eyes_on(me);
    want(way_on(me) == way && shows(me, COLOUR[2]) && !said("stays off"), "an eye item without states of its own: it is on");
    want(rules::ours(id) && model_of(id, 0) == 0xb43c && named_by(id, 0) == key_for({2, JASON_EYE, BASE_EYE, JASON_MAP}, uint32_t(COLOUR[2])) && named_by(0x5003) == (way == 1 ? JASON_MAP : 0x47a0), "with the model of its parent and our picture, and the parent is as it was");
    want(ai::count[0x5003] == 1 && ai::count[GRAND] == 1, "its parents are held once");
    end();
}
// The parent is not there: that can pass by itself, so it is no reason to give up.
void no_parent(int way) {
    begin(way, 2, false, [way] { child(way == 1 ? rules::OWN : FIRST_EYES, 0x5003); }); seconds(25);
    want(eyes_on(me) == JASON_EYE && !pieces_put && !said("stays off") && said("OWN EYES: not yet") == 1, "its parent is not in the list: his own stay, and it is asked again later");
    item(0x5003, 0, 0xb43c, way == 1 ? JASON_MAP : 0x47a0); seconds(14);
    want(way_on(me) == way, "it is there now: on");
    end();
}
// One that is laid out in another way is passed over, and only when none is left that way is off.
void odd_donors(int) {
    begin(2, 2, true, [] { item(FIRST_EYES, 0, 0xb43c, 0x47a0); rename_worn(FIRST_EYES); }); seconds(4);
    want(way_on(me) == 2 && model_of(eyes_on(me)) == 0xe764 && !said("stays off"), "the first one cannot be copied: the next one is");
    want(said("1ce34b65: ") == 1, "the log says why");
    end();
}
void no_good_donor(int) {
    begin(2, 2, false, [] { for (const auto id : {FIRST_EYES, OTHER_EYES, LAST_EYES}) item(id, 0, 0xb43c, 0x47a0), rename_worn(id); }); seconds(25);
    want(eyes_on(me) == JASON_EYE && !pieces_put && said("jason_eyes=2 stays off") == 1 && said("7e8e71e1: ") == 1, "none of the three can be copied: that way is off, his own eyes stay");
    end();
}
// The game dresses him: his own eyes are in every outfit it knows.
void dressed_again(int way) {
    begin(way); seconds(3);
    dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}, {0x200, rules::BASE}}); seconds(5);
    want(way_on(me) == way && shows(me, COLOUR[2]) && ai::rows.size() == size_t(way == 2 ? 5 : 4), "other clothes from the game: the piece is back on, no second one was made");
    const int n = pieces_put; const double t = g_now;
    while (g_now - t < 120) { dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}, {0x200, rules::BASE}}); seconds(2); }
    want(pieces_put - n <= 12, "a game that dresses him every two seconds: no circle");
    printf("    (%d put-ons in two minutes)\n", pieces_put - n);
    want(bare[0] == 0, "he had eyes the whole time");
    end();
}
// A whole outfit of Modmee's own: ours in it once it was seen on him, his own after Reset.
void own_outfits(int way) {
    std::string why;
    g_game_cut = true; begin(way);
    want(g_wd_keep.ask({{0x200, 1}, {JASON_EYE, rules::BASE}}, &why) && g_wd_keep.sent[1].h == JASON_EYE, "before the piece was seen on him an outfit is sent as it is");
    g_wd_keep.drop(); g_game_cut = false; seconds(3);
    const auto id = eyes_on(me);
    want(rules::ours(id) && g_wd_keep.ask({{0x200, 1}, {JASON_EYE, rules::BASE}}, &why) && g_wd_keep.sent[1].h == id && g_wd_keep.sent[0] == Item{0x200, 1}, "afterwards it has the piece in it");
    g_wd_keep.drop();
    want(g_wd_copy.ask({{JASON_EYE, rules::BASE}}, &why) && g_wd_copy.sent[0].h == JASON_EYE, "one for F5's copy, which does not wear it, does not");
    g_wd_copy.drop();
    want(g_wd_keep.ask({{LUCIA_EYE, rules::BASE}}, &why) && g_wd_keep.sent[0].h == LUCIA_EYE && g_wd_keep.ask({{JASON_EYE, 5}}, &why) && g_wd_keep.sent[0].h == JASON_EYE, "nor one with other eyes or another state");
    g_wd_keep.drop();
    want(eye_piece::wearer(&eye_piece::g_played.put) == &g_wd_keep && eye_piece::wearer(&eye_piece::g_copy.put) == &g_wd_copy && eye_piece::wearer(&why) == &why, "the combined tattoos know whose outfit it is");
    saved.erase(2); g_saved = {}; choose(0, A_RESET); f5(true); choose(0, A_RESET); seconds(2); f5(false); seconds(5);
    want(eyes_on(me) == JASON_EYE && g_wd_keep.ask({{JASON_EYE, rules::BASE}}, &why) && g_wd_keep.sent[0].h == JASON_EYE, "after Reset it goes out as it is");
    g_wd_keep.drop(); end();
}
void load(int way) {
    begin(way); seconds(3);
    const auto id = eyes_on(me);
    g_load_now = true; seconds(1); ++g_load_over_gen;
    want(tex::stock_held == 0, "a load: his stock picture is given back");
    ai::rows.erase(id); dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}}); seconds(1); g_load_now = false; seconds(8);
    want(eyes_on(me) == id && shows(me, COLOUR[2]), "the list was made anew by the load: the same item once more, and it is on");
    ++g_load_over_gen; dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}}); seconds(8);
    want(eyes_on(me) == id && ai::count[id] == 2, "still in the list after another load: used as it is");
    end();
}
// Modmee's other parts run before own_eyes.inc. In the first moment after a load, or with a new body, what was seen before says
// nothing: the game's list may not have the item any more, and with an item the game does not know the whole outfit stays off.
void before_its_turn(int way) {
    std::string why;
    const List set{{0x200, 1}, {JASON_EYE, rules::BASE}};
    begin(way); seconds(3);
    const auto id = eyes_on(me);
    want(rules::ours(id) && g_wd_keep.ask(set, &why) && g_wd_keep.sent[1].h == id, "he wears the piece: an outfit gets it");
    ai::rows.erase(id); ++g_load_over_gen;  // (nothing of Modmee runs while the game loads)
    want(g_wd_keep.ask(set, &why) && g_wd_keep.sent == set, "the first outfit after a load goes out as it is");
    g_wd_keep.drop(); dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}}); seconds(8);
    want(eyes_on(me) == id && g_wd_keep.ask(set, &why) && g_wd_keep.sent[1].h == id, "once the piece was seen on him again they get it again");
    g_wd_keep.drop();
    const auto old = me; me = bodies[4]; build(me, clothes(2, false), JASONS);
    want(g_wd_keep.ask(set, &why) && g_wd_keep.sent == set, "another body of his: as it is, before the piece was seen on that one");
    g_wd_keep.drop(); me = old;
    build(doll, clothes(2, false), JASONS); f5(true); seconds(4);
    want(rules::ours(eyes_on(doll)) && g_wd_copy.ask(set, &why) && rules::ours(g_wd_copy.sent[1].h), "F5's copy wears it too: its outfits get it");
    g_wd_copy.drop();
    const auto first = doll; doll = bodies[4];
    want(g_wd_copy.ask(set, &why) && g_wd_copy.sent == set, "a new copy: as it is");
    g_wd_copy.drop(); doll = first; end();
}
// The game's own save held an id of ours that this start does not know: he comes back without eyes.
void comes_back_bare(int way) {
    begin(way); eye_piece::shutdown(); saved.erase(2); pieces_put = 0;
    dress(me, {{0x1ffa54dc, rules::BASE}, {0x101, rules::BASE}}); seconds(2.5);
    want(!pieces_put, "his own head without eyes: a moment is waited");
    seconds(3);
    want(eyes_on(me) == JASON_EYE && wears(me, JASONS), "then his own ones go on");
    dress(me, {{0x51481f61, rules::BASE}, {0x101, rules::BASE}}); const int n = pieces_put; seconds(20);
    want(pieces_put == n, "another head without eyes is nobody's business here");
    end();
}
// Coloured, taken back, coloured, taken back: his own ones come back as fast the eleventh time as the first (they took 26 s from
// the fourth time on, and after nine times they did not come back at all).
double own_back(uintptr_t p, double most) { const double t = g_now; while (eyes_on(p) != JASON_EYE && g_now - t < most) one(); return g_now - t; }
void many_resets(int way) {
    begin(way); seconds(3); build(doll, clothes(2, false), JASONS); f5(true); seconds(4);
    double worst = 0;
    for (int i = 1; i <= 11; ++i) {
        choose(0x202020 + 0x10101 * i, A_PREVIEW_RGB); seconds(4); choose(0, A_RESET);
        worst = std::max(worst, own_back(doll, 60));
    }
    printf("    (his own eyes are back after %.1f s at most)\n", worst);
    want(worst < 2, "after every Reset the preview has his own eyes at once"); f5(false); seconds(3); end();
}
void bare_every_time(int way) {  // the game dresses him from something without eyes again and again
    begin(way); eye_piece::shutdown(); saved.erase(2); double worst = 0;
    for (int i = 1; i <= 12; ++i) { dress(me, {{0x1ffa54dc, rules::BASE}, {0x101, rules::BASE}}); worst = std::max(worst, own_back(me, 60)); seconds(20); }
    printf("    (his own eyes are back after %.1f s at most)\n", worst);
    want(worst < 5, "he gets his own ones back each time"); end();
}
void bare_for_good(int way) {  // something takes them off again at once: there is an end to it
    begin(way); eye_piece::shutdown(); saved.erase(2); pieces_put = wholes_put = 0; const double t = g_now;
    while (g_now - t < 600) { if (eyes_on(me)) dress(me, {{0x1ffa54dc, rules::BASE}, {0x101, rules::BASE}}); one(); }
    printf("    (%d times in ten minutes)\n", pieces_put); want(pieces_put && pieces_put <= rules::Puts::TRIES * rules::Puts::ROUNDS, "no circle");
}
void others(int way) {
    begin(way, 1); seconds(20);
    want(!pieces_put && !wholes_put && shows(me, COLOUR[1]) && eyes_on(me) == LUCIA_EYE && !said("OWN EYES: item"), "Lucia: nothing of this touches her");
    game_starts(2); dress(me, {{0x51481f61, rules::BASE}, {LUCIA_EYE, rules::BASE}}); const int n = pieces_put; seconds(20);
    want(pieces_put == n && eyes_on(me) == LUCIA_EYE && shows(me, COLOUR[2]), "Jason with a copied head and its eyes: the colour goes on as before, no piece");
    end();
}
// Another look comes while ours is on its way: what was read before must not go back on.
void other_look(int way) {
    const List copied{{0x51481f61, rules::BASE}, {LUCIA_EYE, rules::BASE}, {0x222, rules::BASE}};
    begin(way); seconds(2);
    want(way_on(me) == way, "ours is on");
    dress(me, copied); seconds(20);
    want(worn(me) == copied, "a copied head with its own eyes goes on: it stays as it is");
    const int n = pieces_put, w = wholes_put;
    for (const double after : {0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0}) for (const int slow : {0, 1, 2}) {
        no_files = slow == 1; refuse_piece = slow == 2;
        dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}, {0x200, rules::BASE}});
        const int p = pieces_put, q = wholes_put; const double t = g_now;
        eye_piece::g_played.puts = {};
        while (pieces_put == p && wholes_put == q && g_now - t < 12 && !(slow == 1 && eye_piece::g_played.step != eye_piece::Step::rest)) one();
        seconds(after); dress(me, copied); no_files = false; seconds(4);
        want(worn(me) == copied, "it comes while the put-on is under way: it stays as well");
    }
    want(pieces_put > n && wholes_put > w && bare[0] == 0, "(both kinds of put-on were under way)");
    end();
}
// Somebody takes a piece off him in the same moments: it does not come back with what was read before.
void taken_off(int way) {
    const List dressed_up{{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}, {0x200, rules::BASE}}, less{{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}};
    begin(way); seconds(2);
    for (const double after : {0.0, 0.02, 0.05, 0.09, 0.15, 0.2, 0.3, 0.5, 1.0}) for (const int slow : {0, 1, 2, 3}) {
        no_files = slow == 1; refuse_piece = slow == 2; still_comes = slow == 3;
        dress(me, dressed_up);
        const int p = pieces_put, q = wholes_put; const double t = g_now;
        eye_piece::g_played.puts = {};
        while (pieces_put == p && wholes_put == q && g_now - t < 12 && !(slow == 1 && eye_piece::g_played.step != eye_piece::Step::rest)) one();
        seconds(after); dress(me, less); no_files = false; seconds(8);
        bool again = false; for (const auto& i : worn(me)) again |= i.h == 0x200;
        want(!again && eyes_on(me), "what was taken off stays off, and he has eyes");
    }
    end();
}
// The same while the piece is on him and its materials are not there yet. What went with the piece itself does come back, also when
// the game's list of what he wears says so a moment later.
void out_of_the_list(uintptr_t p, uint32_t h) {  // in the same look
    const auto data = ptr(ptr(p + 40) + 0x150), list = ptr(data + 32), rows = ptr(data + 48); const auto n = at<uint32_t>(data + 28);
    for (uint32_t i = 0; i < n; ++i) if (at<uint32_t>(list + 272 * i + 16) == h) {
        for (const auto& [a, size] : {std::pair{list, 272}, {rows, 80}}) memmove(reinterpret_cast<void*>(a + size * i), reinterpret_cast<const void*>(a + size * (i + 1)), size * (n - i - 1));
        return put(data + 28, n - 1);
    }
    assert(false);
}
void taken_off_late(int way) {
    begin(way); seconds(2); late = 0.8;
    for (const int shoes : {0, 1, 2}) for (const double after : {0.05, 0.2, 0.5}) {
        takes_shoes = shoes == 1;
        dress(me, {{0x1ffa54dc, rules::BASE}, {JASON_EYE, rules::BASE}, {0x103, rules::BASE}, {0x200, rules::BASE}});
        eye_piece::g_played.puts = {};
        const double t = g_now;
        while (way_on(me) != way && g_now - t < 12) one();
        one(); if (shoes == 2) out_of_the_list(me, 0x103);
        seconds(after);
        List less = worn(me); std::erase_if(less, [](const Item& i) { return i.h == 0x200; });
        want(way_on(me) == way && eye_piece::g_played.step == eye_piece::Step::look, "(the piece is on, its materials are not there)");
        dress(me, less); seconds(8);
        const auto has = [](uint32_t h) { for (const auto& i : worn(me)) if (i.h == h) return true; return false; };
        want(!has(0x200), "what was taken off stays off");
        want(has(0x103), shoes ? "the shoes went with the piece: they are back" : "the shoes stay on");
        want(way_on(me) == way && shows(me, COLOUR[2]), "and he has the piece, with the colour");
    }
    end();
}
void busy(int way) {
    g_bs_sv = 1; begin(way); seconds(10);
    want(eyes_on(me) == JASON_EYE && !pieces_put && said("waits for") == 1 && said("the game is saving") == 1, "while the game saves nothing goes on, the log says once what it waits for");
    g_bs_sv = 0; seconds(3);
    want(way_on(me) == way, "then it goes on");
    end();
}

int main(int, char** v) {
    const std::string c = v[1]; const int way = atoi(v[2]);
    const std::map<std::string, void (*)(int)> all{{"colour", colour}, {"nothing", nothing}, {"switched", switched}, {"refused_piece", refused_piece}, {"whole_outfit", whole_outfit},
        {"takes_off", takes_off}, {"no_files", no_files_come}, {"left_out", left_out_by_the_game}, {"no_name", no_name}, {"not_in_an_outfit", not_in_an_outfit}, {"refused_all", refused_all},
        {"no_donor", no_donor}, {"from_the_parent", from_the_parent}, {"no_parent", no_parent}, {"odd_donors", odd_donors}, {"no_good_donor", no_good_donor}, {"dressed_again", dressed_again}, {"own_outfits", own_outfits}, {"load", load}, {"before_its_turn", before_its_turn}, {"comes_back_bare", comes_back_bare}, {"many_resets", many_resets}, {"bare_every_time", bare_every_time}, {"bare_for_good", bare_for_good}, {"others", others}, {"other_look", other_look}, {"taken_off", taken_off}, {"taken_off_late", taken_off_late}, {"busy", busy}};
    all.at(c)(way);
    if (bad || (v[3] && !strcmp(v[3], "log"))) for (const auto& l : lines) printf("      %s\n", l.c_str());
    return bad != 0;
}
'''
CASES = [(c, w) for c in ('colour', 'refused_piece', 'whole_outfit', 'takes_off', 'no_files', 'left_out', 'no_name', 'not_in_an_outfit', 'refused_all', 'dressed_again', 'own_outfits', 'load', 'before_its_turn',
                          'comes_back_bare', 'many_resets', 'bare_every_time', 'bare_for_good', 'others', 'other_look', 'taken_off', 'taken_off_late', 'busy', 'from_the_parent', 'no_parent') for w in (1, 2)] + [
             ('nothing', 0), ('switched', 1), ('no_donor', 2), ('odd_donors', 2), ('no_good_donor', 2)]


def main():
    run('rules', first)
    wanted = sys.argv[1:]
    with TemporaryDirectory(prefix='mm-own-eyes-') as d:
        cpp, exe = Path(d) / 'game.cpp', Path(d) / 'game'
        cpp.write_text(game.replace('@REAL@', world) + last)
        subprocess.run([*GAME_FLAGS, str(cpp), '-o', str(exe), '-lpthread'], check=True)

        def one(case):
            return case, subprocess.run([str(exe), case[0], str(case[1]), *(['log'] if wanted else [])], capture_output=True, text=True, timeout=100)
        with ThreadPoolExecutor(3) as jobs:
            done = list(jobs.map(one, [c for c in CASES if not wanted or c[0] in wanted]))
    red = 0
    for (name, way), r in done:
        print(f"{'ok' if not r.returncode else 'FAILED'} {name} {way}")
        print(r.stdout + r.stderr[-3000:], end='')
        red += r.returncode != 0
    if red:
        raise SystemExit(f'{red} of {len(done)} cases failed')
    print(f'own eyes: PASS, {len(done)} cases')


main()
