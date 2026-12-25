// Jason's own eyes with a chosen colour: a private eye piece that names the coloured picture itself (modmee.ini jason_eyes, which
// was eye_jason in 0.42.6). Memory layout and rules only: no address of the game and no engine call in here, every read goes
// through the caller's Mem. tests/own_eyes.py runs it on a table of its own. The game side: own_eyes.inc.
//
// Why: Modmee puts a chosen colour on the material of the eyes that are drawn. On Lucia, and on Jason with a copied head,
// that shows. On Jason's own eyes it never did, in no picture, although the game notes that it draws with that material and
// our picture. What he is drawn from instead is not known. But the game builds every worn piece from its item, and the item
// names the picture. So the colour goes one step further back: a copy of his eye item, with an id of its own and our picture
// in the state that is worn. The game then builds eyes that never knew another picture.
//
// Two ways, because two causes are left, and one start of the game shows which one it is:
//   1  a copy of his own eye item, his own eye model. Right when the game takes the picture from the item.
//   2  a copy of another eye item, of the kind that did show a colour on him, with the coloured copy of HIS picture on it.
//      Right when it is his own eye model that shows nothing.
//
// Nobody else in Modmee ever sees the private ids: whatever reads a worn outfit gets his own eye item back (hide), so no
// saved outfit, look or character can hold one, and an older Modmee has nothing to read wrong.
#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>

namespace own_eyes {

constexpr uint32_t OWN = 0x90355d25u, BASE = 0x44e21c90u, PLACE = 0xea24b45eu;  // his eye item, the state it is worn in, the place of eyes
constexpr uint64_t OWN_MAP = 0x242b967b64e4e425ull;                              // its picture

// ---- the ids: one for each colour of a start of the game. The game's list takes them apart by the low bits (7 for the tag,
// the next ones for the group), so each step changes both.
constexpr uint32_t FIRST = 0x4d4a4501u, STEP = 0x81u, PER_WAY = 32, SLOTS = 2 * PER_WAY;
constexpr uint32_t id_of(int way, uint32_t slot) { return FIRST + ((way == 2 ? PER_WAY : 0u) + slot) * STEP; }
constexpr bool ours(uint32_t h) { return h - FIRST < SLOTS * STEP && (h - FIRST) % STEP == 0; }
constexpr int way_of(uint32_t h) { return !ours(h) ? 0 : (h - FIRST) / STEP < PER_WAY ? 1 : 2; }
constexpr uint32_t plain(uint32_t h) { return ours(h) ? OWN : h; }

// A list as the game holds it -> as Modmee knows it: his own eye item in the place of ours, once. Returns the new length.
template <class T>
uint32_t hide(T* list, uint32_t n, uint32_t eyes = OWN)
{
    bool own = false;
    for (uint32_t i = 0; i < n; ++i)
        own |= list[i].h == eyes;
    uint32_t w = 0;
    for (uint32_t i = 0; i < n; ++i) {
        T x = list[i];
        if (ours(x.h)) {
            if (own)
                continue;
            own = true;
            x.h = eyes, x.v = BASE;
        }
        list[w++] = x;
    }
    return w;
}
// The other way, for one request to the game: only a list with exactly his own eyes in it, as they are worn.
template <class List>
bool put_in(List& list, uint32_t id)
{
    size_t at = 0, n = 0;
    for (size_t i = 0; i < list.size(); ++i) {
        if (ours(list[i].h))
            return false;
        if (list[i].h == OWN)
            at = i, ++n;
    }
    if (n != 1 || list[at].v != BASE || !ours(id))
        return false;
    list[at].h = id;
    return true;
}

// ---- the item (88 bytes) and its states (184 bytes each), as core/garment_name.hpp
constexpr size_t ITEM = 0x58, STATE = 0xB8;
constexpr uint32_t MOST_STATES = 8;
template <class T>
T field(const uint8_t* p, size_t at)
{
    T v{};
    memcpy(&v, p + at, sizeof v);
    return v;
}
struct Kit {
    alignas(16) uint8_t rec[ITEM]{};
    alignas(16) std::array<uint8_t, STATE * MOST_STATES> states{};
    uint32_t n = 0, base = 0;  // how many states, and which one is worn
    uint32_t from = 0;         // the item that one comes from: the donor, or a parent of it
    uint64_t donor_states = 0, from_states = 0;
    uint64_t model() const { return field<uint64_t>(states.data(), base * STATE + 0x08); }
    uint64_t map() const { return field<uint64_t>(states.data(), base * STATE + 0x10); }
};
// The donor's record and states with our id and our picture in the state that is worn. A state it does not have comes from its
// parent, or from the parent's parent, as the game looks one up: about half of its list has a parent and no states at all.
// Everything else stays the donor's: its model, the other two pictures, its parent, its palette and tints, its other states.
// find(id): where that item stands in the game's list now, 0 for not there. "": out is filled, else the reason.
inline constexpr const char* NOT_THERE = "not in the game's list now";  // the one reason that can pass by itself
constexpr int DEEPEST = 8;
template <class Mem, class Find>
std::string copy_of(Mem& m, Find&& find, uint32_t donor, uint32_t id, uint64_t picture, Kit& out)
{
    if (!picture || !ours(id) || ours(donor))
        return "no picture or no id of our own";
    Kit k;
    uint8_t r[ITEM]{};                             // the donor, then its parent, ...
    std::array<uint8_t, STATE * MOST_STATES> s{};  // and the states of that one
    uint32_t found = 0, worn = 0;
    int depth = 0;
    for (uint32_t who = donor; !found; who = field<uint32_t>(r, 0x04), ++depth) {
        if (!who || depth == DEEPEST)
            return "neither it nor a parent of it has a state of the usual name";
        const uint64_t at = find(who);
        if (!at)
            return NOT_THERE;
        if (!m.read(at, r, sizeof r))
            return "it cannot be read";
        const uint32_t n = field<uint32_t>(r, 0x0c);
        const uint64_t states = field<uint64_t>(r, 0x10);
        if (field<uint32_t>(r, 0) != who || (!depth && field<uint32_t>(r, 0x18) != PLACE))
            return "it is not laid out as in 1.0.2.1";
        if (n > MOST_STATES || field<uint32_t>(r, 0x08) < n || (n && (!states || !m.read(states, s.data(), n * STATE))))
            return "its states cannot be read";
        if (!depth) {
            memcpy(k.rec, r, sizeof r);
            memcpy(k.states.data(), s.data(), n * STATE);
            k.n = n, k.donor_states = states;
        }
        for (uint32_t i = 0; i < n; ++i)
            if (field<uint32_t>(s.data(), i * STATE) == BASE)
                worn = i, ++found;
        k.from = who, k.from_states = states;
    }
    if (found != 1)
        return "it has the state that is worn twice";
    if (depth > 1) {  // a parent's: behind its own ones
        if (k.n == MOST_STATES)
            return "it has no room for the state of its parent";
        memcpy(k.states.data() + k.n * STATE, s.data() + worn * STATE, STATE);
        worn = k.n++;
    }
    k.base = worn;
    const uint64_t map = k.map();
    if (!k.model() || !map || map == picture || (donor == OWN && map != OWN_MAP))
        return "it names another model or picture than expected";
    memcpy(k.rec, &id, sizeof id);
    memcpy(k.rec + 0x08, &k.n, 4), memcpy(k.rec + 0x0c, &k.n, 4);
    memcpy(k.states.data() + k.base * STATE + 0x10, &picture, sizeof picture);
    out = k;
    return {};
}
// The record as the game's insert takes it, with the address of our states: right before the insert, on the kit that stays.
inline const void* arm(Kit& k)
{
    const uint64_t at = uint64_t(reinterpret_cast<uintptr_t>(k.states.data()));
    memcpy(k.rec + 0x10, &at, sizeof at);
    return k.rec;
}
// What the game made of it, read back. "": as asked for, with memory of its own
template <class Mem>
std::string check(Mem& m, uint64_t at, const Kit& k)
{
    uint8_t r[ITEM];
    if (!at || !m.read(at, r, sizeof r))
        return "the new item cannot be read";
    const uint64_t states = field<uint64_t>(r, 0x10);
    if (field<uint32_t>(r, 0) != field<uint32_t>(k.rec, 0) || field<uint32_t>(r, 0x04) != field<uint32_t>(k.rec, 0x04) || field<uint32_t>(r, 0x0c) != k.n ||
        field<uint32_t>(r, 0x08) < k.n || field<uint32_t>(r, 0x18) != PLACE || field<uint32_t>(r, 0x1c) != field<uint32_t>(k.rec, 0x1c) ||
        memcmp(r + 0x20, k.rec + 0x20, 3) || field<uint32_t>(r, 0x24) != field<uint32_t>(k.rec, 0x24))
        return "the new item does not hold what was asked for";
    if (!states || states == k.donor_states || states == k.from_states || states == uint64_t(reinterpret_cast<uintptr_t>(k.states.data())))
        return "the new item has no states of its own";
    for (uint32_t i = 0; i < k.n; ++i) {
        uint8_t s[0x28];
        if (!m.read(states + uint64_t(i) * STATE, s, sizeof s))
            return "a state of the new item cannot be read";
        const uint8_t* w = k.states.data() + size_t(i) * STATE;
        if (memcmp(s, w, 4) || memcmp(s + 8, w + 8, 0x20))  // its name, then model, picture, normal map and material
            return "a state of the new item names something else";
    }
    return {};
}

// ---- when to put it on
// Never in a circle with whatever takes it off again: a second between two put-ons, a rest after three that did not stay, and
// after three rests no more for this body. One that held for 5 s starts the count anew.
struct Puts {
    static constexpr int TRIES = 3, ROUNDS = 3;
    static constexpr double PAUSE = 1, REST = 30, HELD = 5;
    double next = 0, on = -1;
    int tries = 0, rounds = 0;
    bool over() const { return rounds >= ROUNDS; }
    bool may(double now) const { return !over() && now >= next; }
    void asked(double now)
    {
        on = -1;
        next = now + PAUSE;
        if (++tries >= TRIES)
            tries = 0, ++rounds, next = now + REST;
    }
    void is_on(double now)
    {
        if (on < 0)
            on = now;
        else if (now - on >= HELD)
            tries = rounds = 0;
    }
};
// Which eyes a body should get now.
enum class Eyes { leave, own, colour };
struct Now {
    int way = 0;           // the switch: 0 off
    int wears = 0;         // whose eye piece is on: 0 not ours, else the way it was made for
    bool wanted = false;   // a colour is chosen for his own eyes
    bool ready = false;    // that colour is loaded and on the material, and it has been the same one for a moment
    double without = 0;    // for how long one of ours has been on without such a colour behind it
};
constexpr double WITHOUT_MOST = 10;  // s; a colour that is only on its way again (another look, F5 was closed) is faster
inline Eyes decide(const Now& n)
{
    if (!n.way || !n.wanted)
        return n.wears ? Eyes::own : Eyes::leave;
    if (n.ready)
        return Eyes::colour;
    return n.wears && (n.wears != n.way || n.without >= WITHOUT_MOST) ? Eyes::own : Eyes::leave;
}

}  // namespace own_eyes
