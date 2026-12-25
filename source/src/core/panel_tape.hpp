#pragma once
// The steps F5's picture is drawn in, kept from one picture to the next (panel_tape). The same steps are the same picture: then
// nothing is drawn. Other steps differ inside one rectangle: only what touches it is drawn again there. What a step does to a
// point depends on the step and on the point alone, so a point that no differing step can touch stays as it is.
// Numbers only, no Windows and no Direct2D (tests/panel_tape.py).
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <vector>
#include "last_picture.hpp"
namespace modmee::tape {
enum class Op : uint8_t { Fill, FillRound, Frame, Oval, Ring, Line, Diamond, Words, Picture, Clip, Round, Fade, End };
constexpr bool opens(Op op) { return op == Op::Clip || op == Op::Round || op == Op::Fade; }
struct Step {
    Op op = Op::Fill;
    uint8_t opt = 0;              // Words: 1 = cut off at their box
    float n[8] = {};              // where, and how large
    float c[4] = {};              // its colour; how strong a picture or a fade is
    const void* what = nullptr;   // the words as they are laid out, the picture
    const void* paint = nullptr;  // a gradient instead of a colour
    uint64_t in = 0;              // the clips and fades around it
    uint32_t shape = 0;           // where its shape stands in the drawer's own list (`n` says all there is to compare)
    PicBox box;                   // the points it can touch (worked out from the rest; of an opening step and its end: all between them)
    uint64_t sum = 0;             // of everything above but the shape's place and the box
    bool same(const Step& o) const
    {
        return sum == o.sum && op == o.op && opt == o.opt && what == o.what && paint == o.paint && in == o.in && std::memcmp(n, o.n, sizeof n) == 0 &&
               std::memcmp(c, o.c, sizeof c) == 0;
    }
};
inline PicBox both(const PicBox& a, const PicBox& b)  // what lies in the one and in the other
{
    const PicBox r{std::max(a.x0, b.x0), std::max(a.y0, b.y0), std::min(a.x1, b.x1), std::min(a.y1, b.y1)};
    return r.empty() ? PicBox{} : r;
}
inline PicBox around(const PicBox& a, const PicBox& b)  // the smallest one around the two
{
    if (a.empty())
        return b.empty() ? PicBox{} : b;
    if (b.empty())
        return a;
    return {std::min(a.x0, b.x0), std::min(a.y0, b.y0), std::max(a.x1, b.x1), std::max(a.y1, b.y1)};
}
class Tape {
    struct Open {
        size_t at;      // the step that opened it
        PicBox cut;     // nothing outside of it is seen
        PicBox filled;  // what the steps in it can touch
        uint64_t in;
    };
    std::vector<Open> open_;
    int W = 0, H = 0;

    static uint64_t mix(uint64_t h, const void* p, size_t n)
    {
        const auto* b = static_cast<const unsigned char*>(p);
        for (; n >= 8; n -= 8, b += 8) {
            uint64_t v;
            std::memcpy(&v, b, 8);
            h = (h ^ v) * 0x9E3779B97F4A7C15ull;
            h ^= h >> 29;
        }
        for (; n; --n, ++b)
            h = (h ^ *b) * 0x100000001B3ull;
        return h;
    }
    static void sum(Step& s)
    {
        const uint64_t head[4] = {static_cast<uint64_t>(s.op) << 8 | s.opt, reinterpret_cast<uintptr_t>(s.what), reinterpret_cast<uintptr_t>(s.paint), s.in};
        s.sum = mix(mix(mix(14695981039346656037ull, head, sizeof head), s.n, sizeof s.n), s.c, sizeof s.c);
    }
    PicBox points(float x0, float y0, float x1, float y1) const  // whole points, one more on each side: a soft edge reaches into the next
    {
        const auto down = [](float v, int most) { return static_cast<int>(std::floor(std::clamp(v, -4.f, static_cast<float>(most) + 4.f))) - 1; };
        const auto up = [](float v, int most) { return static_cast<int>(std::ceil(std::clamp(v, -4.f, static_cast<float>(most) + 4.f))) + 1; };
        if (!(x0 <= x1) || !(y0 <= y1))  // (not a number either: all of it, never too little)
            return x0 > x1 || y0 > y1 ? PicBox{} : PicBox{0, 0, W, H};
        return both({down(x0, W), down(y0, H), up(x1, W), up(y1, H)}, {0, 0, W, H});
    }

public:
    std::vector<Step> steps;
    int wide() const { return W; }
    int high() const { return H; }
    PicBox all() const { return {0, 0, W, H}; }
    size_t depth() const { return open_.size(); }
    void begin(int w, int h)
    {
        steps.clear(), open_.clear();
        W = w, H = h;
    }
    // One step and the rectangle it can touch. false: nothing of it can be seen, it is left out.
    bool add(Step s, float x0, float y0, float x1, float y1)
    {
        s.box = open_.empty() ? points(x0, y0, x1, y1) : both(points(x0, y0, x1, y1), open_.back().cut);
        if (s.box.empty())
            return false;
        s.in = open_.empty() ? 0 : open_.back().in;
        sum(s);
        if (!open_.empty())
            open_.back().filled = around(open_.back().filled, s.box);
        steps.push_back(s);
        return true;
    }
    // A clip or a fade begins; everything up to its end() lies in it. The rectangle: nothing outside of it is seen.
    void open(Step s, float x0, float y0, float x1, float y1)
    {
        const PicBox cut = open_.empty() ? points(x0, y0, x1, y1) : both(points(x0, y0, x1, y1), open_.back().cut);
        s.in = open_.empty() ? 0 : open_.back().in;
        sum(s);
        open_.push_back({steps.size(), cut, {}, s.sum});
        steps.push_back(s);
    }
    void end()
    {
        if (open_.empty())
            return;
        const Open o = open_.back();
        open_.pop_back();
        if (o.at + 1 == steps.size()) {  // nothing in it
            steps.pop_back();
            return;
        }
        Step e;
        e.op = Op::End;
        e.in = o.in;
        e.box = steps[o.at].box = o.filled;
        sum(e);
        steps.push_back(e);
        if (!open_.empty())
            open_.back().filled = around(open_.back().filled, o.filled);
    }
};
// The rectangle outside of which the two pictures are the same; empty: they are the same everywhere. Steps that stand in both, in the
// same order, are left out of it; the others count with everything they can touch.
inline PicBox differs(const Tape& was, const Tape& now)
{
    if (was.wide() != now.wide() || was.high() != now.high() || was.depth() || now.depth())
        return now.all();
    const auto &a = was.steps, &b = now.steps;
    size_t p = 0, q = 0;
    while (p < a.size() && p < b.size() && a[p].same(b[p]))
        ++p;
    while (q < a.size() - p && q < b.size() - p && a[a.size() - 1 - q].same(b[b.size() - 1 - q]))
        ++q;
    const size_t m = a.size() - p - q, n = b.size() - p - q;
    PicBox r;
    if (!m && !n)
        return r;
    if (m * n > 400 * 400) {  // (a new page: no use in looking for what stayed)
        for (size_t i = 0; i < m; ++i)
            r = around(r, a[p + i].box);
        for (size_t i = 0; i < n; ++i)
            r = around(r, b[p + i].box);
        return r;
    }
    // the longest row of steps that stands in both
    std::vector<uint16_t> best((m + 1) * (n + 1), 0);
    const auto at = [&](size_t i, size_t j) -> uint16_t& { return best[i * (n + 1) + j]; };
    for (size_t i = m; i-- > 0;)
        for (size_t j = n; j-- > 0;)
            at(i, j) = a[p + i].sum == b[p + j].sum ? static_cast<uint16_t>(at(i + 1, j + 1) + 1) : std::max(at(i + 1, j), at(i, j + 1));
    size_t i = 0, j = 0;
    while (i < m && j < n) {
        if (a[p + i].sum == b[p + j].sum) {
            if (!a[p + i].same(b[p + j]))
                r = around(r, around(a[p + i].box, b[p + j].box));
            ++i, ++j;
        } else if (at(i + 1, j) >= at(i, j + 1))
            r = around(r, a[p + i++].box);
        else
            r = around(r, b[p + j++].box);
    }
    for (; i < m; ++i)
        r = around(r, a[p + i].box);
    for (; j < n; ++j)
        r = around(r, b[p + j].box);
    return r;
}
// The steps that touch this part, in their order. (An opening step and its end have the same box: both or none.)
template <class Do> void play(const Tape& t, const PicBox& part, Do&& what)
{
    for (const Step& s : t.steps)
        if (!both(s.box, part).empty())
            what(s);
}
// Where a step fills row y (the middle of it): from here to there. Frames, lines and words count for nothing: they stand on something.
constexpr bool fills(Op op) { return op == Op::Fill || op == Op::FillRound || op == Op::Oval || op == Op::Picture; }
inline bool row_of(const Step& s, int y, float& x0, float& x1)
{
    const float my = static_cast<float>(y) + .5f;
    const float* n = s.n;
    if (s.op == Op::Oval) {
        const float d = my - n[1];
        if (n[3] <= 0 || d <= -n[3] || d >= n[3])
            return false;
        const float w = n[2] * std::sqrt(1 - d * d / (n[3] * n[3]));
        x0 = n[0] - w, x1 = n[0] + w;
        return true;
    }
    if (!fills(s.op) || my < n[1] || my >= n[3])
        return false;
    const float rad = s.op == Op::FillRound ? std::min({n[4], (n[2] - n[0]) / 2, (n[3] - n[1]) / 2}) : 0;
    const float d = std::max({n[1] + rad - my, my - (n[3] - rad), 0.f});
    const float in = d > 0 && rad > 0 ? rad - std::sqrt(std::max(0.f, rad * rad - d * d)) : 0.f;
    x0 = n[0] + in, x1 = n[2] - in;
    return true;
}
// The places where the picture has something in it, as a picture of its own: MASK there, 0 elsewhere. It lies below the picture that is
// shown straight from the graphics card, cannot be seen (1 of 255) and takes the mouse. Only `part` is worked out again. `full`: the
// panel, filled from top to bottom left of it, as the last picture had it. true: the mask is another one now.
constexpr uint32_t MASK = 0x01000000u;
inline bool mask(const Tape& t, const PicBox& part, uint32_t* px, int& full)
{
    const int W = t.wide(), H = t.high(), before = full;
    full = 0;
    for (const Step& s : t.steps)
        if (s.op == Op::Fill && !s.in && s.n[0] <= static_cast<float>(full) + .5f && s.n[1] <= 0 && s.n[3] >= static_cast<float>(H))
            full = std::max(full, static_cast<int>(std::ceil(std::min(s.n[2], static_cast<float>(W)))));
    if (!px || part.empty() || (full == before && part.x1 <= full))
        return false;
    std::vector<const Step*> more;
    for (const Step& s : t.steps)
        if (fills(s.op) && s.box.x1 > full && !both(s.box, part).empty())
            more.push_back(&s);
    std::vector<uint32_t> row(static_cast<size_t>(part.x1 - part.x0));
    bool other = false;
    for (int y = part.y0; y < part.y1; ++y) {
        const auto put = [&](int a, int b) {
            a = std::max(a, part.x0), b = std::min(b, part.x1);
            if (a < b)
                std::fill(row.begin() + (a - part.x0), row.begin() + (b - part.x0), MASK);
        };
        std::fill(row.begin(), row.end(), 0u);
        put(0, full);
        for (const Step* s : more)
            if (float a = 0, b = 0; y >= s->box.y0 && y < s->box.y1 && row_of(*s, y, a, b))
                put(std::max(static_cast<int>(std::floor(std::max(a, -4.f))), s->box.x0), std::min(static_cast<int>(std::ceil(std::min(b, static_cast<float>(W) + 4.f))), s->box.x1));
        uint32_t* const to = px + static_cast<size_t>(y) * W + part.x0;
        if (std::memcmp(to, row.data(), row.size() * 4) != 0)
            other = true, std::memcpy(to, row.data(), row.size() * 4);
    }
    return other;
}
}  // namespace modmee::tape
