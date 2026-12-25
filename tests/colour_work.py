# SPDX-License-Identifier: GPL-3.0-or-later
"""The import gives a triangle that stands alone among others of one colour their colour. For that every triangle went through
all the others at its three sides. A model can press tens of thousands of triangles into one point (hidden parts, or one stray
point kilometres away that makes all the rest tiny): then they all lie at the same side, and the import went on for minutes to
hours. Now the sides are counted. The colours stay the same to the last triangle."""
import pathlib, subprocess, sys, tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / 'source' / 'src'
CODE = r'''
#include "garment_studio/gs_colour.hpp"
#include <cstdio>
#include <ctime>
using namespace mgs;
static int bad = 0;
static void check(bool ok, const char* what) { printf("%s %s\n", ok ? "ok  " : "BAD ", what); bad += !ok; }
static const std::array<uint8_t, 3> COLOUR[4] = {{200, 30, 30}, {30, 160, 30}, {30, 30, 200}, {230, 230, 230}};
static void point(Work& w, const V3& p) { w.pos.push_back(p), w.nrm.push_back({0, 1, 0}), w.part.push_back(0); }

// The rule in plain words: twice over, whoever has at least two triangles at its sides, all of one colour, takes that colour.
static std::vector<int> plainly(const Work& w, std::vector<int> of, size_t& changed)
{
    auto place = [&](uint32_t v) {
        std::array<long long, 3> k;
        for (size_t i = 0; i < 3; ++i)
            k[i] = std::llround(double(w.pos[v][i]) * 5000.0);
        return k;
    };
    auto side = [&](size_t t, size_t e) {
        const auto a = place(w.idx[t * 3 + e]), b = place(w.idx[t * 3 + (e + 1) % 3]);
        return std::make_pair(std::min(a, b), std::max(a, b));
    };
    for (int pass = 0; pass < 2; ++pass) {
        const auto before = of;
        for (size_t t = 0; t < before.size(); ++t) {
            std::vector<int> around;
            for (size_t e = 0; e < 3; ++e)
                for (size_t x = 0; x < before.size(); ++x)
                    for (size_t o = 0; o < 3; ++o)
                        if (x != t && side(t, e) == side(x, o))
                            around.push_back(before[x]);
            if (around.size() >= 2 && size_t(std::count(around.begin(), around.end(), around[0])) == around.size())
                changed += of[t] != around[0], of[t] = around[0];
        }
    }
    return of;
}
static double seconds(Work w)
{
    const std::clock_t t = std::clock();  // (the processor's time: other work on the machine does not count)
    colour::paint(w, 4, Job{});
    return double(std::clock() - t) / CLOCKS_PER_SEC;
}
int main()
{
    std::mt19937 rng(7);
    auto any = [&](int n) { return int(rng() % uint32_t(n)); };
    size_t changed = 0, wrong = 0, triangles = 0;
    for (int round = 0; round < 1500; ++round) {
        Work w;
        const int places = 1 + any(8), n = 1 + any(30);
        for (int i = 0; i < places; ++i)  // some of them so near to another that both are one place
            point(w, i && !any(4) ? add(w.pos[size_t(any(i))], V3{.00002f, 0, 0}) : V3{.01f * float(any(6)), .01f * float(any(6)), 1 + .01f * float(any(6))});
        std::vector<int> of;
        for (int t = 0; t < n; ++t) {
            for (int c = 0; c < 3; ++c)
                w.idx.push_back(uint32_t(any(places)));
            of.push_back(any(4) ? 0 : any(4));
            w.tri_colour.push_back(COLOUR[of.back()]);
        }
        for (int c = 0; c < 4; ++c) {  // a large one of each colour far from the others, so that every colour becomes a region
            for (const V3& at : {V3{5.f + float(c), 0, 1}, V3{5.9f + float(c), 0, 1}, V3{5.f + float(c), 0, 1.9f}})
                w.idx.push_back(uint32_t(w.pos.size())), point(w, at);
            of.push_back(c), w.tri_colour.push_back(COLOUR[c]);
        }
        const auto want = plainly(w, of, changed);
        colour::paint(w, 8, Job{});
        std::map<int, int> there, back;
        for (size_t t = 0; t < want.size(); ++t) {
            const int region = w.region[w.idx[t * 3]];
            wrong += there.emplace(want[t], region).first->second != region || back.emplace(region, want[t]).first->second != want[t];
        }
        triangles += size_t(n);
    }
    printf("%zu triangles in 1500 small meshes, %zu took their neighbours' colour, %zu other than the plain rule says\n", triangles, changed, wrong);
    check(!wrong && changed > 500, "the colours are the ones of the plain rule");  // (enough of them changed to say so)

    constexpr int N = 16000;
    Work sheet, pressed, edge, one;
    for (int t = 0; t < N; ++t) {
        const float x = .004f * float(t % 126), z = 1 + .004f * float(t / 126);
        for (Work* w : {&sheet, &pressed, &edge, &one}) {
            for (int c = 0; c < 3; ++c)
                w->idx.push_back(uint32_t(w->pos.size()) + uint32_t(c));
            w->tri_colour.push_back(COLOUR[t % 4]);
        }
        point(sheet, {x, 0, z}), point(sheet, {x + .004f, 0, z}), point(sheet, {x, 0, z + .004f});
        for (int c = 0; c < 3; ++c)
            point(pressed, {0, 0, 1.3f}), point(one, {c == 0 ? .1f : 0.f, 0, c == 1 ? 1.3f : 1.2f});
        point(edge, {0, 0, 1}), point(edge, {0, 0, 1.5f}), point(edge, {x + .01f, 0, z});
    }
    const double usual = seconds(sheet);
    printf("%d triangles: a sheet of them %.2f s\n", N, usual);
    const std::pair<const Work*, const char*> all[] = {
        {&pressed, "pressed into one point"}, {&edge, "at one edge"}, {&one, "one over the other"}};
    for (const auto& [w, what] : all) {
        const double s = seconds(*w);
        printf("%s: %.2f s\n", what, s);
        check(s < 5 * usual + .1, "as many triangles in one place take about as long as a sheet of them");
    }
    return bad != 0;
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix='modmee-colour-work-') as folder:
        at = pathlib.Path(folder)
        (at / 't.cpp').write_text(CODE, encoding='utf-8')
        subprocess.run(['c++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-I', str(SRC), str(at / 't.cpp'), '-o', str(at / 't')], check=True)
        got = subprocess.run([str(at / 't')], capture_output=True, text=True, timeout=600)
        print(got.stdout + got.stderr, end='')
        if got.returncode:
            sys.exit('colour work: FAILED')
    print('colour work: ok')


if __name__ == '__main__':
    main()
