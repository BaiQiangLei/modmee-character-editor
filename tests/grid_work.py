# SPDX-License-Identifier: GPL-3.0-or-later
"""The import looks for cloth over the skin through a grid of cells, and each triangle stands in the list of every cell its box
touches. Triangles as large as the whole garment stand in all of them, a million and more: some 1,500 took gigabytes, and with
some 4,000 (a file of 50 KB) the count of entries passed 2^32 and began again at zero, so that the list was too short and the
converter wrote behind its end. Now such a garment gets larger cells. The answers stay the same, and for a garment as people
make them the cells do too."""
import pathlib, resource, signal, subprocess, sys, tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / 'source' / 'src'
CODE = r'''
#include "garment_studio/gs_util.hpp"
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <set>
#include <vector>
#define private public  // (to see the size of the cells and of the list)
#include "garment_studio/gs_rays.hpp"
#undef private
using namespace mgs;
static int bad = 0;
static void check(bool ok, const char* what) { printf("%s %s\n", ok ? "ok  " : "BAD ", what); bad += !ok; }
struct Model { std::vector<V3> pos; std::vector<Rays::Tri> tri; };
static std::mt19937 rng(7);
static float any(float lo, float hi) { return lo + (hi - lo) * float(rng() % 1000001u) / 1000000.f; }

// The rule in plain words: does the line pass the triangle clearly inside its borders (1), perhaps (0), or not at all (-1)?
static int plainly(const Model& m, size_t t, const V3& a, const V3& b)
{
    double p[3][3], d[3], s[3], e1[3], e2[3], h[3], q[3];
    for (size_t k = 0; k < 3; ++k) {
        for (size_t c = 0; c < 3; ++c)
            p[c][k] = m.pos[m.tri[t][c]][k];
        d[k] = double(b[k]) - a[k], s[k] = a[k] - p[0][k], e1[k] = p[1][k] - p[0][k], e2[k] = p[2][k] - p[0][k];
    }
    for (size_t k = 0; k < 3; ++k) {
        const size_t i = (k + 1) % 3, j = (k + 2) % 3;
        h[k] = d[i] * e2[j] - d[j] * e2[i], q[k] = s[i] * e1[j] - s[j] * e1[i];
    }
    const double det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2];
    if (std::fabs(det) < 1e-9)
        return 0;
    const double u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det, v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det,
                 w = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det, inside = std::min({u, v, 1 - u - v, w, 1 - w});
    return inside > 1e-3 ? 1 : inside > -1e-2 ? 0 : -1;
}
static void answers(const Model& m, const V3& lo, const V3& hi, int lines, const char* what)
{
    Rays r;
    r.build(m.pos, m.tri);
    size_t clear = 0, missed = 0, wrong = 0, twice = 0;
    for (int i = 0; i < lines; ++i) {
        V3 a, b;
        for (size_t k = 0; k < 3; ++k)
            a[k] = any(lo[k] - .1f, hi[k] + .1f), b[k] = any(lo[k] - .1f, hi[k] + .1f);
        std::set<uint32_t> got;
        r.through(a, b, [&](float, uint32_t t) { twice += !got.insert(t).second; });
        for (uint32_t t = 0; t < m.tri.size(); ++t) {
            const int is = plainly(m, t, a, b);
            clear += is > 0, missed += is > 0 && !got.count(t), wrong += is < 0 && got.count(t);
        }
    }
    printf("%s: %zu triangles in %d x %d x %d cells of %.3f m, a list of %zu; %d lines pass %zu of them clearly, %zu missed, %zu wrong, %zu twice\n",
           what, m.tri.size(), r.dim_[0], r.dim_[1], r.dim_[2], double(r.cell_), r.list_.size(), lines, clear, missed, wrong, twice);
    check(clear > 100 && !missed && !wrong && !twice, "the triangles a line passes are the ones of the plain rule");
}
// triangles whose box is the whole one: two corners of it, and a third point anywhere inside
static Model across(int n, const V3& size)
{
    Model m;
    m.pos = {V3{0, 0, 0}, size};
    for (int i = 0; i < n; ++i) {
        m.pos.push_back({any(0, size[0]), any(0, size[1]), any(0, size[2])});
        m.tri.push_back({0, 1, uint32_t(m.pos.size() - 1)});
    }
    return m;
}
int main(int, char** argv)
{
    const char* const part = argv[1];
    if (!std::strcmp(part, "usual")) {  // a tube of 40,000 triangles of about a centimetre, as wide as a body
        Model m;
        for (int y = 0; y <= 100; ++y)
            for (int x = 0; x < 200; ++x)
                m.pos.push_back({.2f * std::cos(float(x) * .0314159f), .15f * std::sin(float(x) * .0314159f), 1 + .006f * float(y)});
        for (uint32_t y = 0; y < 100; ++y)
            for (uint32_t x = 0; x < 200; ++x) {
                const uint32_t a = y * 200 + x, b = y * 200 + (x + 1) % 200;
                m.tri.push_back({a, b, a + 200}), m.tri.push_back({b, b + 200, a + 200});
            }
        Rays r;
        r.build(m.pos, m.tri);
        printf("a garment as people make them: %zu triangles, cells of %.3f m, a list of %zu\n", m.tri.size(), double(r.cell_), r.list_.size());
        check(r.cell_ == .02f && r.list_.size() < 1'000'000, "its cells are 2 cm as before");
        answers(m, {-.2f, -.15f, 1}, {.2f, .15f, 1.6f}, 300, "the same");
    } else if (!std::strcmp(part, "mixed")) {
        Model m;
        for (int i = 0; i < 3000; ++i) {
            const float size = i % 60 ? .03f : .8f;
            const V3 at{any(-.5f, .5f), any(-.5f, .5f), any(0, 1.5f)};
            for (int c = 0; c < 3; ++c)
                m.pos.push_back({at[0] + any(-size, size), at[1] + any(-size, size), at[2] + any(-size, size)});
            const uint32_t n = uint32_t(m.pos.size());
            m.tri.push_back({n - 3, n - 2, n - 1});
        }
        answers(m, {-.8f, -.8f, 0}, {.8f, .8f, 1.5f}, 400, "small and large ones");
    } else  // 128 x 128 x 64 cells of 2 cm are 2^20: 4,096 of these triangles made 2^32 entries, and the count was zero again
        answers(across(std::atoi(part), {2.53f, 2.53f, 1.25f}), {0, 0, 0}, {2.53f, 2.53f, 1.25f}, 200, "each as large as all of them");
    return bad != 0;
}
'''


def main():
    wrong = 0
    with tempfile.TemporaryDirectory(prefix='modmee-grid-work-') as folder:
        at = pathlib.Path(folder)
        (at / 't.cpp').write_text(CODE, encoding='utf-8')
        subprocess.run(['c++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-I', str(SRC), str(at / 't.cpp'), '-o', str(at / 't')], check=True)
        for part in ('usual', 'mixed', '1500', '4096'):  # (2 GB as the converter has them)
            got = subprocess.run([str(at / 't'), part], capture_output=True, text=True, timeout=600,
                                 preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30)))
            print(got.stdout, end='')
            if got.returncode < 0:
                print('BAD  %s: the program was ended by %s %s' % (part, signal.Signals(-got.returncode).name, ' '.join(got.stderr.split())[:200]))
            wrong += got.returncode != 0
    if wrong:
        sys.exit('grid work: %d of 4 parts FAILED' % wrong)
    print('grid work: ok')


if __name__ == '__main__':
    main()
