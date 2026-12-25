// garment_over: does one imported garment come through another one worn over it? The garments and the poses are the ones of
// tests/garment_pose.cpp, the fits are the converter's. Nothing comes from game files. tests/garment_over.py builds and drives it:
//   garment_over through SEX UNDER.mgf OVER.mgf [PLUGINS]   one line per pose: the skin both cover, and where the lower one lies outside
//   garment_over height SEX FIT.mgf MM [PLUGINS]            where the outermost cloth lies less than MM over the skin; and on the back
//   garment_over hang SEX OUT.mgf [PLUGINS]                 a loose shirt as the game has them: it hangs straight from the chest to the seat
//   garment_over <any command of garment_pose or of the converter>
#define POSE_MAIN pose_main
#include "garment_pose.cpp"

namespace {
struct Cloth {
    Fitted g;
    std::vector<V3> at;
    std::vector<Rays::Tri> tri;
    std::vector<int> of;  // the limb a triangle moves with, -1 where it is shared (a shoulder, a seat)
    Rays rays;
    explicit Cloth(const fs::path& file) : g(mgf_read(read_file(file, 64 << 20, "fitted garment")))
    {
        std::vector<int> limb(g.pos.size(), -1);
        for (size_t v = 0; v < limb.size() && v < g.joint.size(); ++v) {
            float share[5] = {};
            for (size_t k = 0; k < g.joint[v].size(); ++k)
                if (g.weight[v][k] > 0)
                    share[body::limb_part(g.joint[v][k]).limb] += g.weight[v][k];
            for (int l = 0; l < 5; ++l)
                if (share[l] > 0.6f)
                    limb[v] = l;
        }
        for (size_t i = 0; i + 2 < g.idx.size(); i += 3) {
            const Rays::Tri t{g.idx[i], g.idx[i + 1], g.idx[i + 2]};
            tri.push_back(t), of.push_back(limb[t[0]] == limb[t[1]] && limb[t[1]] == limb[t[2]] ? limb[t[0]] : -1);
        }
    }
    void pose(const Rig& rig, const std::array<Move, 9>& m) { at = rig.pose(g.pos, g.joint, g.weight, m), rays.build(at, tri); }
    // the outermost cloth on the line from a place of the skin outwards (m; -1: none). A lowered arm brings the sleeve beside the trunk:
    // that one hangs there and does not come through what the trunk wears, so cloth of another limb does not count.
    float height(const body::Body& b, uint32_t skin, const V3& p, const V3& out, float reach)
    {
        constexpr float in = 0.03f;
        float high = -1;
        rays.through(sub(p, mul(out, in)), add(p, mul(out, reach)), [&](float t, uint32_t q) {
            if (cover::belongs(b, skin, of[q], true))
                high = std::max(high, t * (in + reach) - in);
        });
        return high;
    }
};
struct Spots {
    body::Body b;
    struct Spot {
        size_t tri;
        V3 w;
        float area, reach;
    };
    std::vector<Spot> all;
    Spots(int sex, const fs::path& plugins)
    {
        std::vector<std::string> notes;
        b = plugins.empty() ? body::mannequin(sex) : pipe::body_for(plugins, {}, sex, notes);
        std::vector<Rays::Tri> tri;
        for (const auto& t : b.tris)
            tri.push_back({t[0], t[1], t[2]});
        Rays still;
        still.build(b.pos, tri);
        for (size_t t = 0; t < b.tris.size(); ++t) {
            const auto& T = b.tris[t];
            const V3 n = cross(sub(b.pos[T[1]], b.pos[T[0]]), sub(b.pos[T[2]], b.pos[T[0]]));
            const float area = len(n) / 2, side = std::sqrt(std::max({dist2(b.pos[T[1]], b.pos[T[0]]), dist2(b.pos[T[2]], b.pos[T[0]]), dist2(b.pos[T[2]], b.pos[T[1]])}));
            const int cut = std::max(1, int(std::ceil(side / 0.02f)));
            if (area < 1e-9f || b.region[T[0]] == body::HeadRegion || std::fabs(b.nrm[T[0]][2]) > 0.8f)
                continue;
            for (int x = 0; x < cut; ++x)
                for (int y = 0; x + y < cut; ++y) {
                    const float u = (float(x) + 1.f / 3) / float(cut), v = (float(y) + 1.f / 3) / float(cut);
                    const V3 w{1 - u - v, u, v}, p = add(add(mul(b.pos[T[0]], w[0]), mul(b.pos[T[1]], w[1])), mul(b.pos[T[2]], w[2]));
                    // (between arm and trunk, and between the legs, a line soon meets the cloth of the other limb)
                    float free = 0.10f;
                    const V3 d = unit(b.nrm[T[0]]);
                    still.through(add(p, mul(d, 0.003f)), add(p, mul(d, 0.20f)), [&](float at, uint32_t) { free = std::min(free, at * 0.197f / 2); });
                    if (free > 0.05f)
                        all.push_back({t, w, area / float(cut * cut) * 2, free});
                }
        }
    }
    std::pair<V3, V3> at(const Spot& s, const std::vector<V3>& skin) const
    {
        const auto& T = b.tris[s.tri];
        V3 d = unit(cross(sub(skin[T[1]], skin[T[0]]), sub(skin[T[2]], skin[T[0]])));
        const V3 was = cross(sub(b.pos[T[1]], b.pos[T[0]]), sub(b.pos[T[2]], b.pos[T[0]]));
        if (dot(was, b.nrm[T[0]]) < 0)
            d = mul(d, -1);
        return {add(add(mul(skin[T[0]], s.w[0]), mul(skin[T[1]], s.w[1])), mul(skin[T[2]], s.w[2])), d};
    }
};
std::array<Move, 9> moves(const Rig& rig, const Pose& pose)
{
    std::array<Move, 9> m;
    for (int l = 0; l < 4; ++l) {
        V3 up = pose.to[size_t(l)][0], low = pose.to[size_t(l)][1];
        if (len(up) == 0)
            continue;
        if (l % 2)
            up[0] = -up[0], low[0] = -low[0];
        const auto q = rig.limb(l);
        Move &u = m[size_t(l * 2 + 1)], &d = m[size_t(l * 2 + 2)];
        u.r = aim(sub(q[1], q[0]), up);
        u.t = sub(q[0], u.turn(q[0]));
        d.r = times(aim(u.turn(sub(q[2], q[1])), low), u.r);
        d.t = sub(u(q[1]), d.turn(q[1]));
    }
    return m;
}

void through(int sex, const fs::path& under, const fs::path& over, const fs::path& plugins)
{
    const Spots s(sex, plugins);
    const Rig rig(s.b);
    Cloth low(under), top(over);
    for (const Pose& pose : poses) {
        const auto m = moves(rig, pose);
        const auto skin = rig.pose(s.b.pos, s.b.joint, s.b.weight, m);
        low.pose(rig, m), top.pose(rig, m);
        double both = 0, out = 0;
        std::vector<float> room;
        for (const auto& spot : s.all) {
            const auto [p, d] = s.at(spot, skin);
            const uint32_t v = s.b.tris[spot.tri][0];
            const float a = low.height(s.b, v, p, d, spot.reach), c = top.height(s.b, v, p, d, spot.reach);
            if (a < 0 || c < 0)
                continue;
            both += spot.area, out += a > c + 0.0003f ? spot.area : 0, room.push_back(c - a);
        }
        std::sort(room.begin(), room.end());
        const auto at = [&](double k) { return room.empty() ? 0. : double(room[size_t(double(room.size() - 1) * k)]) * 1000; };
        printf("%s both %.0f through %.2f middle %.1f worst %.1f\n", pose.name, both * 1e4, both > 0 ? 100 * out / both : 100., at(0.5), at(0.01));
    }
}

void height(int sex, const fs::path& file, float mm, const fs::path& plugins)
{
    const Spots s(sex, plugins);
    const Rig rig(s.b);
    Cloth c(file);
    c.pose(rig, moves(rig, poses[0]));
    double all = 0, low = 0;
    std::vector<float> back;
    const float chest = rig.at(body::Arm, 1)[2] - 0.10f;
    for (const auto& spot : s.all) {
        const auto [p, d] = s.at(spot, s.b.pos);
        const float h = c.height(s.b, s.b.tris[spot.tri][0], p, d, spot.reach);
        if (h < 0)
            continue;
        all += spot.area, low += h < mm / 1000 ? spot.area : 0;
        if (std::fabs(p[0]) < 0.06f && std::fabs(p[2] - chest) < 0.05f && d[1] > 0.7f)
            back.push_back(h);
    }
    std::sort(back.begin(), back.end());
    printf("covered %.0f low %.2f back %.1f\n", all * 1e4, all > 0 ? 100 * low / all : 100., back.empty() ? -1. : double(back[back.size() / 2]) * 1000);
}

// A tube around the trunk, 1 cm off the chest and off the seat, straight in between. The converter never hears of it, as it cannot see
// what the game puts on.
void hang(int sex, const fs::path& file, const fs::path& plugins)
{
    const Spots s(sex, plugins);
    const Rig rig(s.b);
    constexpr int ways = 48, rows = 40;
    const float top = rig.at(body::Arm, 1)[2] - 0.12f, low = rig.at(body::Thigh, 1)[2] - 0.02f;
    std::vector<std::pair<V3, uint32_t>> skin;
    Box box;
    for (const auto& spot : s.all) {
        const uint32_t v = s.b.tris[spot.tri][0];
        const V3 p = s.at(spot, s.b.pos).first;
        if (s.b.share[v][0] > 0.5f && p[2] > low - 0.01f && p[2] < top + 0.01f)
            skin.push_back({p, v}), box.add(p);
    }
    const float middle = (box.lo[1] + box.hi[1]) / 2;
    std::vector<std::array<float, rows + 1>> body_at(ways);
    std::vector<std::array<uint32_t, rows + 1>> of(ways);
    for (int a = 0; a < ways; ++a)
        for (int z = 0; z <= rows; ++z) {
            const V3 way{std::cos(6.2831853f * float(a) / ways), std::sin(6.2831853f * float(a) / ways), 0};
            const float at = low + (top - low) * float(z) / rows;
            // the skin nearest to this line from the middle
            float best = 1e9f;
            for (const auto& [p, v] : skin) {
                const V3 d{p[0], p[1] - middle, 0};
                const float along = dot(d, way), off = len(sub(d, mul(way, along))) + std::fabs(p[2] - at) + (along > 0 ? 0.f : 1.f);
                if (off < best)
                    best = off, body_at[size_t(a)][size_t(z)] = along, of[size_t(a)][size_t(z)] = v;
            }
        }
    Fitted f;
    f.sex = sex;
    for (int z = 0; z <= rows; ++z)
        for (int a = 0; a < ways; ++a) {
            const auto& r = body_at[size_t(a)];
            float out = r[size_t(z)];
            for (int i = 0; i < z; ++i)  // straight from any two places of the skin, one below and one above
                for (int k = z + 1; k <= rows; ++k)
                    out = std::max(out, r[size_t(i)] + (r[size_t(k)] - r[size_t(i)]) * float(z - i) / float(k - i));
            const V3 way{std::cos(6.2831853f * float(a) / ways), std::sin(6.2831853f * float(a) / ways), 0};
            f.pos.push_back({way[0] * (out + 0.01f), middle + way[1] * (out + 0.01f), low + (top - low) * float(z) / rows});
            f.nrm.push_back(way), f.uv.push_back({0, 0}), f.region.push_back(0), f.weld.push_back(uint32_t(f.weld.size()));
            f.joint.emplace_back(), f.weight.emplace_back();
            for (size_t k = 0; k < 4; ++k)
                f.joint.back()[k] = s.b.joint[of[size_t(a)][size_t(z)]][k], f.weight.back()[k] = s.b.weight[of[size_t(a)][size_t(z)]][k];
            if (z < rows) {
                const uint32_t i = uint32_t(z * ways + a), j = uint32_t(z * ways + (a + 1) % ways);
                f.idx.insert(f.idx.end(), {i, j, i + ways, j, j + ways, i + ways});
            }
        }
    f.colours.push_back({128, 128, 128}), f.auto_colours = f.colours, f.region_area.push_back(0);
    const auto d = mgf_write(f);
    std::ofstream(file, std::ios::binary).write(reinterpret_cast<const char*>(d.data()), std::streamsize(d.size()));
}
}  // namespace

int main(int argc, char** argv)
{
    const std::string what = argc > 1 ? argv[1] : "";
    try {
        if (what == "through" && argc >= 5)
            return through(atoi(argv[2]), argv[3], argv[4], argc > 5 ? argv[5] : ""), 0;
        if (what == "height" && argc >= 5)
            return height(atoi(argv[2]), argv[3], strtof(argv[4], nullptr), argc > 5 ? argv[5] : ""), 0;
        if (what == "hang" && argc >= 4)
            return hang(atoi(argv[2]), argv[3], argc > 4 ? argv[4] : ""), 0;
    } catch (const std::exception& e) {
        printf("FAIL %s\n", e.what());
        return 1;
    }
    return pose_main(argc, argv);
}
