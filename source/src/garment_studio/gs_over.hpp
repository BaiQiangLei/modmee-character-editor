// SPDX-License-Identifier: GPL-3.0-or-later
// Modmee Garment Studio: a garment that goes over other clothes.
//
// Every garment is fitted alone, 6 mm off the bare skin. So which of two lies outside is chance: wide trousers came through the
// sweater over them. Here the clothes under it count as skin. The lines that ask whether the skin shows
// (gs_cover.hpp) first say how high those clothes lie over every place of the body, and the garment has to stay above that.
// The game's own clothes are not in Modmee's hands (it cannot read what is worn), so for them there is room: so many mm all over.
#pragma once
#include "gs_cover.hpp"
#include "gs_library.hpp"

namespace mgs::worn_over {
using namespace mgs::body;

// may this kind go over other clothes? (a hat, glasses and shoes sit on the body)
inline bool can(Kind k) { return !rigid(k) && k != Kind::Shoes; }
// Two imports of one donor lie in one place of the wardrobe (a top and a dress as well): the game shows only one of them.
inline bool together(Kind a, Kind b) { return &donor_of(a) != &donor_of(b); }
// what goes over what when the player says nothing else: a top over trousers, a vest over both, a bag over all of them
inline int layer_of(Kind k) { return k == Kind::Bottom ? 0 : k == Kind::Vest ? 2 : k == Kind::Bag ? 3 : 1; }
// the room F5 begins with where no import lies under it (mm): enough for a shirt, for most of a sweater; the slider gives more
constexpr int ROOM = 14;

struct Below {
    std::vector<Fitted> clothes;
    float room = 0;      // (m)
    bool hangs = false;  // it is a top: a loose shirt of the game may hang below it (hollows())
    bool any() const { return room > 0 || !clothes.empty(); }
};
// The saved garments the plan names. One that is not there any more is left out, and the note says so.
inline Below below(const Plan& plan, const fs::path& plugins, std::vector<std::string>& notes)
{
    Below r;
    if (plan.over < 0 || !can(plan.kind))
        return r;
    r.room = float(plan.over) / 1000;
    r.hangs = plan.kind == Kind::Top;
    std::string names;
    int gone = 0;
    for (const auto& id : plan.layers) {
        const auto e = lib::check(lib::lead_dir(plugins, plan.sex) / id);
        try {
            if (!e.ok)
                fail(e.problem);
            Fitted f = mgf_read(read_file(e.dir / "fit.mgf", 64 << 20, "fitted garment"));
            if (f.sex != plan.sex)
                fail("another body");
            r.clothes.push_back(std::move(f));
            names += (names.empty() ? "" : ", ") + e.label;
        } catch (const Error&) {
            ++gone;
        }
    }
    if (!names.empty())
        notes.push_back("fitted over " + names);
    if (gone)
        notes.push_back(std::to_string(gone) + (gone == 1 ? " garment it went over is" : " garments it went over are") + " not saved any more: fitted without");
    if (plan.over)
        notes.push_back("room for the game's clothes under it: " + std::to_string(plan.over) + " mm");
    return r;
}

// the limb each point of a garment moves with, -1 where it is shared (a shoulder, a seat)
inline std::vector<int> limbs_of(const Fitted& f)
{
    std::unordered_map<uint32_t, int> of;
    std::vector<int> out(f.pos.size(), -1);
    for (size_t v = 0; v < f.pos.size() && v < f.joint.size(); ++v) {
        float share[5] = {};
        for (size_t k = 0; k < f.joint[v].size(); ++k)
            if (f.weight[v][k] > 0) {
                const auto [it, fresh] = of.try_emplace(f.joint[v][k], 0);
                if (fresh)
                    it->second = limb_part(it->first).limb;
                share[it->second] += f.weight[v][k];
            }
        const auto most = std::max_element(share, share + 5);
        if (*most > 0.6f)
            out[v] = int(most - share);
    }
    return out;
}

// The lines that measure leave from the points of the skin. The body made from the game's files has one every centimetre, the built-in
// one has none between hip and knee; so an edge longer than 25 mm gets points in between. Only for these lines: a new point knows its
// place and its limb, its joints are those of one end.
inline Body with_points(const Body& b)
{
    constexpr float longest = 0.025f;
    constexpr uint32_t none = UINT32_MAX;
    Body f = b;
    f.every_joint.clear(), f.every_weight.clear();
    for (int round = 0; round < 6; ++round) {
        std::map<std::pair<uint32_t, uint32_t>, uint32_t> halves;
        const auto half = [&](uint32_t x, uint32_t y) -> uint32_t {
            if (dist2(f.pos[x], f.pos[y]) <= longest * longest)
                return none;
            const std::pair<uint32_t, uint32_t> edge{std::min(x, y), std::max(x, y)};
            if (const auto it = halves.find(edge); it != halves.end())
                return it->second;
            const uint32_t at = uint32_t(f.pos.size());
            halves[edge] = at;
            const V3 p = mul(add(f.pos[x], f.pos[y]), 0.5f), n = unit(add(f.nrm[x], f.nrm[y]));
            std::array<float, 5> share{};
            for (size_t l = 0; l < share.size(); ++l)
                share[l] = (f.share[x][l] + f.share[y][l]) / 2;
            const auto region = f.region[x];
            const auto joint = f.joint[x];
            const auto weight = f.weight[x];
            f.pos.push_back(p), f.nrm.push_back(n), f.share.push_back(share), f.region.push_back(region), f.joint.push_back(joint), f.weight.push_back(weight);
            return at;
        };
        std::vector<std::array<uint32_t, 3>> tris;
        for (const auto& t : f.tris) {
            const std::array<uint32_t, 3> m{half(t[0], t[1]), half(t[1], t[2]), half(t[2], t[0])};
            const int cuts = int(m[0] != none) + int(m[1] != none) + int(m[2] != none);
            if (cuts == 0) {
                tris.push_back(t);
                continue;
            }
            if (cuts == 3) {
                tris.push_back({t[0], m[0], m[2]}), tris.push_back({m[0], t[1], m[1]}), tris.push_back({m[2], m[1], t[2]}), tris.push_back({m[0], m[1], m[2]});
                continue;
            }
            size_t k = 0;  // (the edge that is cut while the one before it is not)
            while (m[k] == none || m[(k + 2) % 3] != none)
                ++k;
            const uint32_t A = t[k], B = t[(k + 1) % 3], C = t[(k + 2) % 3], p = m[k], q = m[(k + 1) % 3];
            tris.push_back({A, p, C});
            if (q == none)
                tris.push_back({p, B, C});
            else
                tris.push_back({p, B, q}), tris.push_back({p, q, C});
        }
        f.tris = std::move(tris);
        if (halves.empty())
            break;
    }
    return f;
}

// A loose shirt of the game does not follow the waist: it hangs nearly straight from the chest to the seat, in front, behind and at the
// sides. The skin alone cannot tell that. So on the trunk, from below the armpits down, the room reaches on over every hollow, out to the
// straight line from one high place to the next (the outline of the trunk in every direction, and the upper hull of it), but at most
// `most` farther. (m, for every place of the skin)
inline std::vector<float> hollows(const cover::Skin& s, const Body& b, float most)
{
    constexpr int around = 36;
    constexpr float step = 0.01f;
    std::vector<float> more(s.at.size(), 0.f);
    const float top = b.rest.at({Arm, 1})[2] - 0.10f;
    const auto trunk = [&](size_t i) { return s.deep[i] > 0 && s.at[i][2] < top && b.share[s.one[i]][0] > 0.5f; };
    Box box;
    for (size_t i = 0; i < s.at.size(); ++i)
        if (trunk(i))
            box.add(s.at[i]);
    if (box.empty())
        return more;
    const float middle = (box.lo[1] + box.hi[1]) / 2;
    const int rows = int((top - box.lo[2]) / step) + 1;
    const auto where = [&](const V3& p) { return std::pair<float, float>{(p[2] - box.lo[2]) / step, (std::atan2(p[1] - middle, p[0]) / (2 * 3.14159265f) + 1) * around}; };
    std::vector<float> outline(size_t(rows) * around, -1.f), gap(outline.size(), 0.f);  // (-1: no skin there)
    const auto cell = [&](int row, int way) { return size_t(row) * around + size_t(way % around); };
    for (size_t i = 0; i < s.at.size(); ++i)
        if (trunk(i)) {
            const auto [z, a] = where(s.at[i]);
            float& r = outline[cell(std::clamp(int(z), 0, rows - 1), int(a))];
            r = std::max(r, std::hypot(s.at[i][0], s.at[i][1] - middle));
        }
    for (int a = 0; a < around; ++a) {
        const auto r = [&](int z) { return outline[cell(z, a)]; };
        std::vector<int> skin, line;  // the rows with skin, and those of them the straight line touches
        for (int z = 0; z < rows; ++z) {
            if (r(z) < 0)
                continue;
            for (skin.push_back(z); line.size() > 1; line.pop_back()) {
                const int p = line[line.size() - 2], q = line.back();
                if ((r(q) - r(p)) * float(z - p) > (r(z) - r(p)) * float(q - p))
                    break;
            }
            line.push_back(z);
        }
        if (skin.size() < 2)
            continue;
        const auto on = [&](const std::vector<int>& k, int z) {
            const size_t j = size_t(std::upper_bound(k.begin() + 1, k.end() - 1, z) - k.begin());
            const float t = float(z - k[j - 1]) / float(k[j] - k[j - 1]);
            return r(k[j - 1]) * (1 - t) + r(k[j]) * t;
        };
        for (int z = skin.front(); z <= skin.back(); ++z)
            gap[cell(z, a)] = std::max(0.f, on(line, z) - on(skin, z));
    }
    // each place of the skin: between the four middles next to it
    for (size_t i = 0; i < s.at.size(); ++i)
        if (trunk(i)) {
            const auto [z, a] = where(s.at[i]);
            const float up = std::clamp(z - 0.5f, 0.f, float(rows - 1)), way = a - 0.5f;
            const int z0 = int(up), z1 = std::min(z0 + 1, rows - 1), a0 = int(way);
            const float tz = up - float(z0), ta = way - float(a0);
            more[i] = std::min(most, (gap[cell(z0, a0)] * (1 - ta) + gap[cell(z0, a0 + 1)] * ta) * (1 - tz) + (gap[cell(z1, a0)] * (1 - ta) + gap[cell(z1, a0 + 1)] * ta) * tz);
        }
    return more;
}

// How high the clothes under it lie over every place of the skin (m), 0 where there are none. A line leaves the skin and meets their
// cloth; what follows closely on it is the same garment (a pocket, the other side of the cloth), what stands off is not: a hood
// that lies on the back stays outside of the jacket, as it is worn. Where nothing lies near, the line looks farther, for wide cloth
// and for hems, but only half way to the next skin (the arm beside the trunk, the other leg) and not beside the neck (a hood).
inline std::vector<float> heights(const cover::Skin& s, const Body& b, const Below& under, const Job& job)
{
    constexpr float close = 0.015f, slope = 0.8f, wide = 0.09f, on_skin = 0.004f;
    const float neck = b.rest.at({Arm, 1})[2] + 0.045f;
    std::vector<std::array<float, 2>> look(s.at.size(), std::array<float, 2>{0.f, 0.f});  // how far a line looks: at first, and where nothing lies that near
    if (!under.clothes.empty()) {
        Rays skin;
        skin.build(s.at, s.tri, 0.03f);
        for (uint32_t i = 0; i < s.at.size(); ++i) {
            const auto& share = b.share[s.one[i]];
            const float usual = share[1] + share[2] > 0.5f ? 0.035f : 0.045f;
            float free = s.at[i][2] > neck ? usual : wide;
            if (s.deep[i] > 0 && free > usual)
                skin.through(add(s.at[i], mul(s.out[i], 0.003f)), add(s.at[i], mul(s.out[i], 0.2f)), [&](float t, uint32_t) { free = std::min(free, (0.003f + t * 0.197f) / 2); });
            look[i] = {usual, std::max(usual, free)};
        }
    }
    std::vector<float> high(s.at.size(), under.room);
    if (under.hangs && under.room > 0) {  // (little room is meant for a tight shirt: it gets little more over the waist as well)
        const auto more = hollows(s, b, 2 * under.room);
        for (size_t i = 0; i < high.size(); ++i)
            high[i] += more[i];
    }
    for (const Fitted& f : under.clothes) {
        job.check();
        const auto limb = limbs_of(f);
        std::vector<Rays::Tri> tri;
        std::vector<int> of;
        for (size_t t = 0; t + 2 < f.idx.size(); t += 3) {
            const Rays::Tri T{f.idx[t], f.idx[t + 1], f.idx[t + 2]};
            tri.push_back(T);
            of.push_back(limb[T[0]] == limb[T[1]] && limb[T[1]] == limb[T[2]] ? limb[T[0]] : -1);
        }
        Rays rays;
        rays.build(f.pos, tri);
        std::vector<float> met;
        for (uint32_t i = 0; i < s.at.size(); ++i) {
            if (s.deep[i] <= 0)
                continue;
            const float in = s.deep[i], out = look[i][1];
            met.clear();
            rays.through(sub(s.at[i], mul(s.out[i], in)), add(s.at[i], mul(s.out[i], out)), [&](float t, uint32_t q) {
                if (cover::belongs(b, s.one[i], of[q], true))
                    met.push_back(t * (in + out) - in);
            });
            if (met.empty())
                continue;
            std::sort(met.begin(), met.end());
            // (a lining that sank into the skin is not the cloth one sees: its own fit keeps that one off the skin)
            size_t k = 0;
            while (k + 1 < met.size() && met[k] < on_skin)
                ++k;
            const float most = std::max(look[i][0], met[k] + close);
            float top = met[k];
            for (; k < met.size() && met[k] <= most; ++k)
                if (met[k] - top < close)
                    top = met[k];
            high[i] = std::max(high[i], top);
        }
    }
    // no steps: beside a hem or a cuff the height falls off over the skin
    std::priority_queue<std::pair<float, uint32_t>> q;
    for (uint32_t i = 0; i < high.size(); ++i)
        if (high[i] > under.room)
            q.push({high[i], i});
    while (!q.empty()) {
        const auto [x, i] = q.top();
        q.pop();
        if (x < high[i])
            continue;
        for (uint32_t k = s.first[i]; k < s.first[i + 1]; ++k) {
            const auto [o, l] = s.link[k];
            if (const float y = x - slope * l; y > high[o] + 1e-6f)
                high[o] = y, q.push({y, o});
        }
    }
    return high;
}

}  // namespace mgs::worn_over
