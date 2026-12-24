"""Import a garment file: a mesh as tall as its file is not always a body (cloth_or_body).

A body or shop dummy in the file starts unticked. Its sign is the name, or a closed shape as tall as the whole file beside
other meshes. A finely made pair of trousers beside a pair of shoes passed for one: it is as tall as the file, and only 76 of its
4,048 edges are open (under 2 % counted as closed). So did cloth with an inner and an outer side, and everything whose name only
holds a body word: "brown", "skinny", "bodysuit", "eyelet". With both ticked the type came out as Shoes, which squeezes the
trousers into the feet.

The production rules (pipe::mannequin_part, pipe::suggest, pipe::inspect) look at bodies and clothes made here from round shapes:
bodies stay bodies, also mirrored, cut open or inside out, and clothes are ticked. Last a whole file, read back from the disk.
Run python3 tests/cloth_or_body.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
code = r'''
#include "garment_studio/gs_pipeline.hpp"
#include <cassert>
using namespace mgs;
using Shape = std::function<double(const V3&)>;  // the distance to a surface, negative inside
int wrong = 0, count = 0;
void check(bool ok, const std::string& what) { ++count, printf("%s %s\n", ok ? "PASS" : "FAIL", what.c_str()), wrong += !ok; }

// ---------------------------------------------------------------- round shapes and their surface (metres, y up)
double bar(const V3& p, V3 a, V3 b, double r, double r2 = -1)  // a rounded bar from a to b, r wide at a and r2 at b
{
    const V3 d = sub(b, a), q = sub(p, a);
    const double t = std::clamp(double(dot(q, d)) / dot(d, d), 0.0, 1.0);
    return len(sub(q, mul(d, float(t)))) - (r2 < 0 ? r : r + (r2 - r) * t);
}
double soft(double a, double b, double k = 0.03) { const double h = std::max(k - std::abs(a - b), 0.0) / k; return std::min(a, b) - h * h * k / 4; }
double person(const V3& p)
{
    const V3 q{std::abs(p[0]), p[1], p[2]};
    const V3 flat{q[0] * 0.78f, q[1], q[2] * 1.15f};
    double d = bar(flat, {0, 0.98f, 0}, {0, 1.32f, 0}, 0.125, 0.135);           // trunk
    d = soft(d, bar(q, {0, 1.45f, 0}, {0, 1.55f, 0}, 0.055));                    // neck
    d = soft(d, bar(q, {0, 1.62f, 0.01f}, {0, 1.69f, 0.01f}, 0.082));             // head
    d = soft(d, bar(q, {0.10f, 0.92f, 0}, {0.10f, 0.07f, 0}, 0.08, 0.04));        // leg
    d = soft(d, bar(q, {0.10f, 0.045f, -0.03f}, {0.11f, 0.04f, 0.13f}, 0.04));    // foot
    return soft(d, bar(q, {0.17f, 1.41f, 0}, {0.72f, 1.41f, 0}, 0.048, 0.028));  // arm
}
double trousers(const V3& p, double wide = 0)
{
    const V3 q{std::abs(p[0]), p[1], p[2]}, flat{q[0] * 0.80f, q[1], q[2]};
    return soft(bar(flat, {0, 0.95f, 0}, {0, 1.20f, 0}, 0.13 + wide), bar(q, {0.10f, 0.90f, 0}, {0.10f, -0.2f, 0}, 0.095 + wide, 0.075 + wide));
}
double dress(const V3& p)
{
    const V3 q{std::abs(p[0]), p[1], p[2]}, flat{q[0] * 0.8f, q[1], q[2]};
    return soft(bar(flat, {0, 1.6f, 0}, {0, 0.0f, 0}, 0.10, 0.28), bar(q, {0.15f, 1.40f, 0}, {0.40f, 1.40f, 0}, 0.07));
}
struct Mesh { std::vector<V3> pos; std::vector<uint32_t> idx; };
// the surface of a shape: one point in every cell it goes through, one face for every edge of the grid it crosses
Mesh skin(const Shape& f, V3 lo, V3 hi, float step)
{
    const int n[3] = {int((hi[0] - lo[0]) / step) + 2, int((hi[1] - lo[1]) / step) + 2, int((hi[2] - lo[2]) / step) + 2};
    const auto at = [&](int x, int y, int z) { return size_t(z) * n[1] * n[0] + size_t(y) * n[0] + x; };
    const auto place = [&](int x, int y, int z) { return V3{lo[0] + x * step, lo[1] + y * step, lo[2] + z * step}; };
    std::vector<float> d(size_t(n[0]) * n[1] * n[2]);
    for (int z = 0; z < n[2]; ++z) for (int y = 0; y < n[1]; ++y) for (int x = 0; x < n[0]; ++x) d[at(x, y, z)] = float(f(place(x, y, z)));
    std::vector<uint32_t> of(d.size(), ~0u);
    Mesh m;
    for (int z = 0; z + 1 < n[2]; ++z) for (int y = 0; y + 1 < n[1]; ++y) for (int x = 0; x + 1 < n[0]; ++x) {
        V3 s{0, 0, 0};
        int hits = 0;
        for (int a = 0; a < 8; ++a) for (int k = 0; k < 3; ++k) {
            if (a >> k & 1) continue;
            const int b = a | 1 << k;
            const float u = d[at(x + (a & 1), y + (a >> 1 & 1), z + (a >> 2))], v = d[at(x + (b & 1), y + (b >> 1 & 1), z + (b >> 2))];
            if ((u < 0) == (v < 0)) continue;
            const V3 i = place(x + (a & 1), y + (a >> 1 & 1), z + (a >> 2)), j = place(x + (b & 1), y + (b >> 1 & 1), z + (b >> 2));
            s = add(s, add(i, mul(sub(j, i), u / (u - v)))), ++hits;
        }
        if (hits) of[at(x, y, z)] = uint32_t(m.pos.size()), m.pos.push_back(mul(s, 1.f / float(hits)));
    }
    for (int z = 1; z + 1 < n[2]; ++z) for (int y = 1; y + 1 < n[1]; ++y) for (int x = 1; x + 1 < n[0]; ++x) for (int k = 0; k < 3; ++k) {
        const int g[3] = {x, y, z};
        int e[3] = {x, y, z};
        ++e[k];
        const bool in = d[at(g[0], g[1], g[2])] < 0;
        if (in == (d[at(e[0], e[1], e[2])] < 0)) continue;
        int u[3] = {0, 0, 0}, v[3] = {0, 0, 0};
        u[(k + 1) % 3] = 1, v[(k + 2) % 3] = 1;
        const uint32_t q[4] = {of[at(x - u[0] - v[0], y - u[1] - v[1], z - u[2] - v[2])], of[at(x - v[0], y - v[1], z - v[2])], of[at(x, y, z)], of[at(x - u[0], y - u[1], z - u[2])]};
        if (in) m.idx.insert(m.idx.end(), {q[0], q[1], q[2], q[0], q[2], q[3]});
        else m.idx.insert(m.idx.end(), {q[0], q[2], q[1], q[0], q[3], q[2]});
    }
    return m;
}
double volume(const Mesh& m) { double v = 0; for (size_t t = 0; t < m.idx.size(); t += 3) v += double(dot(m.pos[m.idx[t]], cross(m.pos[m.idx[t + 1]], m.pos[m.idx[t + 2]]))) / 6; return v; }
// the open edges of a mesh, in the direction of their triangle
std::vector<std::pair<uint32_t, uint32_t>> rims(const Mesh& m)
{
    std::set<std::pair<uint32_t, uint32_t>> all;
    for (size_t t = 0; t < m.idx.size(); t += 3) for (int k = 0; k < 3; ++k) all.insert({m.idx[t + k], m.idx[t + (k + 1) % 3]});
    std::vector<std::pair<uint32_t, uint32_t>> r;
    for (const auto& e : all) if (!all.count({e.second, e.first})) r.push_back(e);
    return r;
}
// without the faces whose middle is cut away
Mesh cut(const Mesh& m, const std::function<bool(const V3&)>& gone)
{
    Mesh r;
    std::vector<uint32_t> to(m.pos.size(), ~0u);
    for (size_t t = 0; t < m.idx.size(); t += 3) {
        const uint32_t* v = &m.idx[t];
        if (gone(mul(add(add(m.pos[v[0]], m.pos[v[1]]), m.pos[v[2]]), 1.f / 3))) continue;
        for (int k = 0; k < 3; ++k) {
            if (to[v[k]] == ~0u) to[v[k]] = uint32_t(r.pos.size()), r.pos.push_back(m.pos[v[k]]);
            r.idx.push_back(to[v[k]]);
        }
    }
    return r;
}
// cloth with an inner side, joined at the rims
Mesh thick(const Mesh& m, float t)
{
    std::vector<V3> n(m.pos.size(), V3{0, 0, 0});
    for (size_t i = 0; i < m.idx.size(); i += 3) {
        const V3 f = cross(sub(m.pos[m.idx[i + 1]], m.pos[m.idx[i]]), sub(m.pos[m.idx[i + 2]], m.pos[m.idx[i]]));
        for (int k = 0; k < 3; ++k) n[m.idx[i + k]] = add(n[m.idx[i + k]], f);
    }
    Mesh r = m;
    const uint32_t by = uint32_t(m.pos.size());
    for (size_t i = 0; i < m.pos.size(); ++i) r.pos.push_back(sub(m.pos[i], mul(unit(n[i]), t)));
    for (size_t i = 0; i < m.idx.size(); i += 3) r.idx.insert(r.idx.end(), {m.idx[i] + by, m.idx[i + 2] + by, m.idx[i + 1] + by});
    for (const auto& [a, b] : rims(m)) r.idx.insert(r.idx.end(), {b, a, a + by, b, a + by, b + by});
    return r;
}
Mesh both(Mesh a, const Mesh& b) { const uint32_t n = uint32_t(a.pos.size()); a.pos.insert(a.pos.end(), b.pos.begin(), b.pos.end()); for (uint32_t i : b.idx) a.idx.push_back(i + n); return a; }
Mesh twice(const Mesh& m) { Mesh r = m; for (size_t t = 0; t < m.idx.size(); t += 3) r.idx.insert(r.idx.end(), {m.idx[t], m.idx[t + 2], m.idx[t + 1]}); return r; }
Mesh turned(Mesh m, const std::function<bool(const V3&)>& where)
{
    for (size_t t = 0; t < m.idx.size(); t += 3) if (where(m.pos[m.idx[t]])) std::swap(m.idx[t + 1], m.idx[t + 2]);
    return m;
}
Mesh moved(Mesh m, V3 by, float size = 1) { for (auto& p : m.pos) p = add(mul(p, size), by); return m; }
src::Part part(const Mesh& m, const std::string& name, const std::string& material = "")
{
    src::Part p;
    p.name = name, p.material = material, p.pos = m.pos, p.idx = m.idx, p.nrm.assign(m.pos.size(), V3{0, 1, 0});
    return p;
}
src::Source file(const std::vector<src::Part>& p) { src::Source s; s.format = "obj", s.parts = p; return s; }
Box whole(const src::Source& s) { Box b; for (const auto& p : s.parts) for (const auto& v : p.pos) b.add(v); return b; }
std::vector<char> bodies(const src::Source& s) { std::vector<char> m; for (const auto& p : s.parts) m.push_back(s.parts.size() > 1 && pipe::mannequin_part(p, whole(s))); return m; }
double open_part(const Mesh& m) { const auto r = rims(m); return double(r.size()) / (double(m.idx.size() + r.size()) / 2); }

int main(int, char** v)
{
    const float step = 0.012f;
    const V3 lo{-1.0f, -0.4f, -0.5f}, hi{1.0f, 1.95f, 0.5f};
    const Mesh man = skin(person, lo, hi, step);
    const Mesh jeans = cut(skin([](const V3& p) { return trousers(p); }, lo, hi, step), [](const V3& c) { return c[1] > 1.05f || c[1] < 0.05f; });
    const Mesh gown = cut(skin(dress, lo, hi, step), [](const V3& c) { return c[1] > 1.45f || c[1] < 0.12f || std::abs(c[0]) > 0.36f; });
    const Mesh shoe = cut(skin([](const V3& p) { return bar({std::abs(p[0]), p[1], p[2]}, {0.10f, 0.045f, -0.07f}, {0.11f, 0.04f, 0.15f}, 0.055); }, lo, hi, step), [](const V3& c) { return c[1] > 0.075f && c[2] < 0.03f; });
    // the made shapes are what they are called
    check(rims(man).empty() && volume(man) > 0.045 && volume(man) < 0.09, "(a body: closed, " + std::to_string(int(volume(man) * 1000)) + " litres)");
    check(open_part(jeans) > 0.001 && open_part(jeans) < 0.02 && open_part(gown) < 0.02 && !rims(gown).empty(), "(trousers and dress: open, with less than 2 % of their edges, as the file this was found with)");
    check(rims(thick(jeans, 0.004f)).empty(), "(cloth with an inner side: closed)");
    const auto beside = [&](const Mesh& tall, const std::string& name) { return bodies(file({part(tall, name), part(shoe, "Object_3")}))[0] != 0; };

    // ---------------------------------------------------------------- clothes: no body
    check(!beside(jeans, "Object_2"), "trousers beside shoes: ticked");
    {
        auto s = file({part(moved(jeans, {30, 70, -20}, 39.37f), "Object_2"), part(moved(shoe, {30, 70, -20}, 39.37f), "Object_3")});
        check(!bodies(s)[0], "... in inches, away from the middle");
        s = file({part(moved(man, {30, 70, -20}, 39.37f), "Object_2"), part(moved(shoe, {30, 70, -20}, 39.37f), "Object_3")});
        check(bodies(s)[0], "... and a body there is still one");
    }
    check(!beside(twice(jeans), "Object_2"), "... every face there twice, once for each side");
    check(!beside(turned(jeans, [](const V3&) { return true; }), "Object_2"), "... inside out");
    for (const float t : {0.002f, 0.004f, 0.008f, 0.012f})
        check(!beside(thick(jeans, t), "Object_2"), "... with an inner side, " + std::to_string(int(t * 1000 + 0.5f)) + " mm");
    check(!beside(turned(thick(jeans, 0.004f), [](const V3& p) { return p[0] > 0; }), "Object_2"), "... with an inner side, one leg inside out");
    check(!beside(gown, "Object_2") && !beside(thick(gown, 0.004f), "Object_2"), "a long dress beside shoes, with and without an inner side");
    {
        auto s = file({part(gown, "Object_2"), part(moved(shoe, {0, 0.9f, 0}, 0.5f), "Object_3")});
        check(!bodies(s)[0] && !bodies(s)[1], "a dress with a belt");
    }
    // ---------------------------------------------------------------- bodies: as before
    check(beside(man, "Object_2"), "a body beside shoes: not ticked");
    check(beside(turned(man, [](const V3&) { return true; }), "Object_2"), "... inside out");
    check(beside(turned(man, [](const V3& p) { return p[0] > 0; }), "Object_2"), "... mirrored, the other half inside out");
    {
        const Mesh l = cut(man, [](const V3& p) { return p[0] > 0; }), r = cut(man, [](const V3& p) { return p[0] <= 0; });
        const Mesh halves = both(l, turned(r, [](const V3&) { return true; }));
        check(!rims(halves).empty() && open_part(halves) < 0.02 && beside(halves, "Object_2"), "... in two halves that are not joined, one inside out");
    }
    check(beside(twice(man), "Object_2"), "... every face there twice");
    check(beside(cut(man, [](const V3& p) { return p[1] > 1.50f || std::abs(p[0]) > 0.68f; }), "Object_2"), "... cut at neck and wrists");
    check(beside(cut(man, [](const V3& p) { return p[1] > 1.50f || std::abs(p[0]) > 0.45f || p[1] < 0.10f; }), "Object_2") , "... cut at neck, arms and ankles");
    {
        const Mesh thin = skin([](const V3& p) { return person(p) + 0.02; }, lo, hi, step);
        check(beside(thin, "Object_2"), "a body two centimetres thinner everywhere");
    }
    check(beside(skin([](const V3& p) { return std::max({trousers(p), double(p[1]) - 1.05, 0.05 - double(p[1])}); }, lo, hi, step), "Object_2"),
          "trousers without any opening (a solid block): as before, their shape does not tell them from a body");
    // thin things that are no cloth
    check(beside(skin([](const V3& p) { return bar(p, {0, 0, 0}, {0, 1.5f, 0}, 0.016); }, lo, hi, 0.008f), "Object_2"), "a pole of a clothes stand: as before");
    check(beside(skin([](const V3& p) { return std::max({std::abs(double(p[0])) - 0.8, std::abs(double(p[1]) - 0.8) - 0.8, std::abs(double(p[2])) - 0.012}); }, lo, hi, 0.008f), "Object_2"), "a board behind the clothes: as before");
    // names decide first, as before
    check(bodies(file({part(jeans, "Body"), part(shoe, "Shoes")}))[0], "a mesh called Body: not ticked");

    // ---------------------------------------------------------------- names
    for (const char* n : {"Body", "FemaleBody", "body_brown", "Skin", "skin.001", "Brown_Hair", "Eyebrow", "EyebrowNormal", "BrowNormal", "eyelash", "EyeLeft", "head", "Head_low", "Skinny_Body", "mannequin", "SkinNylon", "fingernails", "Avatar", "Bodysuit_Body"})
        check(pipe::mannequin_name(n), std::string("a body word: ") + n);
    for (const char* n : {"Brown_Leather", "leather.brown.001", "LightBrown", "SkinnyJeans", "skinny_jeans_low", "Bodysuit", "BodySuit_01", "Body_Suit", "Body Suit", "bodycon dress", "Bodywarmer", "Eyelets", "boot_eyelet_12", "Mohair", "Sheepskin", "SNAKESKIN boots", "Pants", "Object_4", ""})
        check(!pipe::mannequin_name(n), std::string("no body word: ") + (*n ? n : "(no name)"));

    // ---------------------------------------------------------------- the type
    const auto type = [&](const std::vector<src::Part>& p) { const auto s = file(p); return std::string(kind_key(pipe::suggest(s, bodies(s)))); };
    const Mesh sock = moved(cut(jeans, [](const V3& p) { return p[1] > 0.45f; }), {0, 0, 0}), shorts = cut(jeans, [](const V3& p) { return p[1] < 0.62f; });
    const Mesh boots = cut(skin([](const V3& p) { return soft(bar({std::abs(p[0]), p[1], p[2]}, {0.10f, 0.045f, -0.07f}, {0.11f, 0.04f, 0.15f}, 0.055), bar({std::abs(p[0]), p[1], p[2]}, {0.10f, 0.045f, -0.05f}, {0.10f, 1.0f, -0.02f}, 0.06, 0.10)); }, lo, hi, step), [](const V3& p) { return p[1] > 0.80f; });
    check(type({part(jeans, "trousers", "cloth"), part(shoe, "shoes", "leather")}) == "bottom", "trousers and shoes: Bottoms");
    check(type({part(shoe, "shoes", "leather"), part(jeans, "trousers", "cloth")}) == "bottom", "shoes and trousers: Bottoms");
    check(type({part(jeans, "Object_2"), part(shoe, "Sneakers")}) == "bottom", "a mesh without a name beside sneakers: Bottoms, by its proportions");
    check(type({part(shorts, "Shorts"), part(shoe, "Boots")}) == "bottom", "shorts and boots, each at its place: Bottoms");
    check(type({part(gown, "Dress"), part(shoe, "Heels")}) == "full", "a dress and heels: Dress");
    check(type({part(shoe, "Shoe_L"), part(moved(shoe, {0, 0.05f, 0}, 0.4f), "Laces")}) == "shoes", "shoes with laces: Shoes");
    check(type({part(shoe, "Shoes"), part(sock, "Socks")}) == "shoes", "shoes with knee socks: Shoes");
    check(kind_key(pipe::suggest(file({part(boots, "Boots"), part(moved(cut(boots, [](const V3& p) { return p[2] < 0; }), {0, 0, 0.004f}), "Laces")}), {0, 0})) == std::string("shoes"),
          "boots up to the thigh with laces, both ticked: Shoes");
    check(type({part(shoe, "Shoes")}) == "shoes" && type({part(shoe, "ShoesAndPants_1"), part(jeans, "ShoesAndPants_2")}) == "shoes", "shoes alone, or every mesh called so: Shoes, as before");
    check(type({part(jeans, "Pants"), part(moved(shoe, {0, 0.9f, 0}, 0.3f), "Buckle")}) == "bottom", "trousers with a buckle: Bottoms, as before");

    // ---------------------------------------------------------------- a whole file from the disk
    const fs::path obj = fs::path(v[1]) / "outfit.obj";
    {
        std::ofstream f(obj);
        size_t by = 1;
        for (const auto& p : {part(jeans, "Trousers_low", "Brown_Cloth"), part(shoe, "Shoes_low", "Leather")}) {
            f << "o " << p.name << "\nusemtl " << p.material << "\n";
            for (const auto& q : p.pos) f << "v " << q[0] << " " << q[1] << " " << q[2] << "\n";
            for (size_t t = 0; t < p.idx.size(); t += 3) f << "f " << p.idx[t] + by << " " << p.idx[t + 1] + by << " " << p.idx[t + 2] + by << "\n";
            by += p.pos.size();
        }
    }
    const auto seen = pipe::parse_inspect(pipe::inspect(obj, Job{}));
    check(seen.parts.size() == 2 && !seen.parts[0].mannequin && !seen.parts[1].mannequin && seen.kind == Kind::Bottom, "a file with brown trousers and shoes: both ticked, type Bottoms");
    if (wrong) { printf("%d of %d checks wrong\n", wrong, count); return 1; }
    printf("PASS cloth_or_body: clothes are ticked, bodies are not (%d checks)\n", count);
}
'''
with TemporaryDirectory(prefix='modmee-cloth-') as folder:
    exe = Path(folder) / 'cloth_or_body'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-w', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', root / 'source/src', '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    raise SystemExit(subprocess.run([exe, folder], timeout=120).returncode)
