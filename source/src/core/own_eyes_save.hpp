// No saved game may hold an eye piece of ours (own_eyes.hpp). It is known only while Modmee runs: a game started without Modmee
// passes over a piece it does not know, and Jason stands there without eyes.
//
// The game's save writes from a private copy of everybody's stored outfits (1.0.2.1, filled by 0x02882F40: records of 0x130
// bytes, outfits of 0x30, pieces of 8). clean() goes through all of that copy and puts his own eye piece in the place of ours.
// The thread that saves runs it: no lock, no list of Modmee's, no allocation. Nothing else in the copy changes, and the caller
// guards it against a fault. The way to it: own_eyes_save.inc. tests/own_eyes_save.py runs it on copies of its own.
#pragma once
#include "own_eyes.hpp"

namespace own_eyes {

constexpr uint32_t LUCIA = 0xd058819fu, HER_OWN = 0x9b098d4eu;  // (ours never go on her: only so that no way is left open)

struct Cleaned {
    uint32_t outfits = 0;  // read
    uint32_t ours = 0;     // pieces of ours that are out of them now
    uint32_t id = 0;       // one of these
    bool odd = false;      // a part that is not laid out as known: neither read nor written
};
inline Cleaned clean(uintptr_t self)
{
    constexpr uint32_t RECORDS = 4096, OUTFITS = 1024, PIECES = 256;
    struct Pair {
        uint32_t h, v;
    } p[PIECES];
    const auto get = [](uintptr_t at, auto v) { return memcpy(&v, reinterpret_cast<const void*>(at), sizeof v), v; };
    const auto sane = [](uintptr_t at, uintptr_t align) { return at >= 0x10000u && at < 0x7FFFFFFF0000ull && !(at & (align - 1)); };
    Cleaned out;
    const uint32_t records = get(self + 0x18, uint16_t{});
    const uintptr_t record0 = get(self + 0x10, uintptr_t{});
    if (records && (records > RECORDS || !sane(record0, 8)))
        return out.odd = true, out;
    for (uint32_t r = 0; r < records; ++r) {
        const uintptr_t record = record0 + uintptr_t(r) * 0x130, outfit0 = get(record + 0x10, uintptr_t{});
        const uint32_t who = get(record, uint32_t{}), outfits = get(record + 0x18, uint16_t{});
        if (outfits && (outfits > OUTFITS || !sane(outfit0, 8))) {
            out.odd = true;
            continue;
        }
        for (uint32_t k = 0; k < outfits; ++k) {
            const uintptr_t outfit = outfit0 + uintptr_t(k) * 0x30, pairs = get(outfit + 0x10, uintptr_t{});
            const uint32_t room = get(outfit + 0x08, uint32_t{}), count = get(outfit + 0x0C, uint32_t{});
            if (!count)
                continue;
            if (count > PIECES || room < count || !sane(pairs, 4)) {
                out.odd = true;
                continue;
            }
            ++out.outfits;
            memcpy(p, reinterpret_cast<const void*>(pairs), count * sizeof(Pair));
            uint32_t found = 0;
            for (uint32_t i = 0; i < count; ++i)
                if (ours(p[i].h))
                    ++found, out.id = p[i].h;
            if (!found)
                continue;
            const uint32_t n = hide(p, count, who == LUCIA ? HER_OWN : OWN);
            memcpy(reinterpret_cast<void*>(pairs), p, n * sizeof(Pair));
            memcpy(reinterpret_cast<void*>(outfit + 0x0C), &n, sizeof n);
            out.ours += found;
        }
    }
    return out;
}

}  // namespace own_eyes
