# SPDX-License-Identifier: GPL-3.0-or-later
"""F5 draws the fitted garment on the game's own thread. A model of tens of thousands of triangles, each as large as the
garment itself, held the game up for many seconds with every picture. The work of one picture has an end now, and a garment
as people make them looks as before."""
import pathlib, subprocess, sys, tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / 'source' / 'src'
CODE = r'''
#include "garment_studio/gs_preview.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
using namespace mgs;
static int bad = 0;
static void check(bool ok, const char* what) { printf("%s %s\n", ok ? "ok  " : "BAD ", what); bad += !ok; }
static double ms(const Fitted& f, preview::Image& im, int times)
{
    double best = 1e9;
    for (int i = 0; i < times; ++i) {
        const auto t = std::chrono::steady_clock::now();
        preview::render(f, f.pos, preview::View{}, im, 300, 360);
        best = std::min(best, std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count());
    }
    return best;
}
static Fitted one_colour()
{
    Fitted f;
    f.sex = 1, f.colours = {{200, 40, 40}}, f.auto_colours = f.colours, f.region_area = {1.f};
    return f;
}
// n triangles, each from the left hip over the right hip to the neck
static Fitted large(uint32_t n)
{
    Fitted f = one_colour();
    const V3 at[3] = {{-.3f, 0, .9f}, {.3f, 0, .9f}, {0, 0, 1.6f}};
    for (int c = 0; c < 3; ++c)
        for (int i = 0; i < 1000; ++i)
            f.pos.push_back({at[c][0] + .00001f * float(i % 37), -.1f + .0002f * float((i * 7) % 1000), at[c][2] + .00001f * float(i % 41)});
    f.region.assign(f.pos.size(), 0);
    for (uint32_t i = 0; i < n; ++i)
        f.idx.insert(f.idx.end(), {i % 1000, 1000 + (i * 7) % 1000, 2000 + (i * 13) % 1000});
    return f;
}
// a closed tube around the trunk, and one a little smaller as the body
static void tube(std::vector<V3>& pos, std::vector<uint32_t>& idx, uint32_t round, uint32_t high, float r)
{
    const uint32_t first = uint32_t(pos.size());
    for (uint32_t h = 0; h <= high; ++h)
        for (uint32_t a = 0; a < round; ++a) {
            const float t = 6.2831853f * float(a) / float(round);
            pos.push_back({r * std::cos(t), .7f * r * std::sin(t), 1.f + .6f * float(h) / float(high)});
        }
    for (uint32_t h = 0; h < high; ++h)
        for (uint32_t a = 0; a < round; ++a) {
            const uint32_t p = first + h * round + a, q = first + h * round + (a + 1) % round;
            idx.insert(idx.end(), {p, q, p + round, q, q + round, p + round});
        }
}
int main()
{
    preview::Image im;
    const double few = ms(large(650), im, 3), many = ms(large(65000), im, 1);
    const size_t drawn = size_t(std::count_if(im.bgra.begin(), im.bgra.end(), [](uint32_t p) { return p >> 24; }));
    printf("650 large triangles %.0f ms, 65000 of them %.0f ms (%.1f times)\n", few, many, many / few);
    check(many < 12 * few, "a hundred times the large triangles do not take a hundred times as long");
    check(drawn > 10000, "the garment is still in the picture");

    Fitted f = one_colour();
    tube(f.pos, f.idx, 250, 120, .2f);  // 60,000 triangles of cloth
    f.region.assign(f.pos.size(), 0);
    tube(f.body_pos, f.body_idx, 400, 240, .18f);  // 192,000 of the body
    const double real = ms(f, im, 1);
    size_t cloth = 0, body = 0, hole = 0, widest = 0;
    for (int y = 0; y < im.h; ++y) {
        int first = -1, last = -1;
        for (int x = 0; x < im.w; ++x)
            if (im.bgra[size_t(y) * im.w + x] >> 24)
                first = first < 0 ? x : first, last = x;
        for (int x = first; first >= 0 && x <= last; ++x) {
            const uint32_t p = im.bgra[size_t(y) * im.w + x];
            const int r = (p >> 16) & 255, g = (p >> 8) & 255;
            hole += !(p >> 24), cloth += (p >> 24) && r > 2 * g, body += (p >> 24) && r <= 2 * g;
        }
        widest = std::max(widest, first < 0 ? 0 : size_t(last - first + 1));
    }
    printf("a dense garment on a dense body: %.0f ms, cloth %zu px, body %zu px, holes %zu, %zu px wide\n", real, cloth, body, hole, widest);
    check(cloth > 25000 && !hole && widest > 100, "a dense garment has every triangle of it: no hole");
    check(body * 10 < cloth, "the body stands behind the cloth, not in front of it");
    return bad != 0;
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix='modmee-preview-work-') as folder:
        at = pathlib.Path(folder)
        (at / 't.cpp').write_text(CODE, encoding='utf-8')
        subprocess.run(['c++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-I', str(SRC), str(at / 't.cpp'), '-o', str(at / 't')], check=True)
        got = subprocess.run([str(at / 't')], capture_output=True, text=True, timeout=300)
        print(got.stdout + got.stderr, end='')
        if got.returncode:
            sys.exit('preview work: FAILED')
    print('preview work: ok')


if __name__ == '__main__':
    main()
