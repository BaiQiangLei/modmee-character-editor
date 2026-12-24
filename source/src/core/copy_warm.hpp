#pragma once
// F5 opened again (copy_warm.inc): when the clothes its last copy had loaded are let go, and what the game's pictures were
// like at an opening. Rules and numbers only; nothing of the game is asked for in here.
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace modmee {
struct WarmWorld {  // the game, as a tick sees it
    uint32_t who = 0, loads = 0;  // who is played; how many loads there have been
    bool load = false, scene = false, dead = false, car = false;
};
// Why the clothes are kept no longer; null while they stay. then: the game when they were first held. open: F5 is open, or
// its copy still stands. since: seconds after the last closing. keep: for how many of them they stay.
inline const char* warm_over(const WarmWorld& then, const WarmWorld& now, double since, bool open, double keep)
{
    if (now.load || now.loads != then.loads) return "the game loaded";
    if (now.scene) return "a scene of the game";
    if (now.dead) return "the character died";
    if (now.who != then.who) return "another character is played";
    if (open) return nullptr;
    if (now.car) return "in a car";
    return since > keep ? "long enough" : nullptr;
}

// The game's pictures of one opening, taken from tick to tick.
class OpeningPictures {
    struct One { float ms, at; };
    std::array<One, 256> one{};
    size_t n = 0;
public:
    struct Said { size_t pictures = 0, longer = 0; float usual = 0; std::array<One, 3> top{}; };
    void add(double ms, double at) { if (n < one.size()) one[n++] = {float(ms), float(at)}; }
    Said said() const
    {
        Said s;
        s.pictures = n;
        if (!n) return s;
        std::vector<One> v(one.begin(), one.begin() + n);
        std::sort(v.begin(), v.end(), [](const One& a, const One& b) { return a.ms > b.ms; });
        s.usual = v[n / 2].ms;
        for (size_t i = 0; i < std::min(n, s.top.size()); ++i) s.top[i] = v[i];
        s.longer = size_t(std::count_if(v.begin(), v.end(), [&](const One& a) { return a.ms > s.usual * 1.5f; }));
        return s;
    }
};
}  // namespace modmee
