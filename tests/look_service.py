"""Modmee for other mods (look_service.inc, modmee_service.h): the bytes of a look, and the service with a made-up game around it.

The service is included whole, as it is; everything of the core it calls is a stand-in here with the same shape. What only the game
can show (do the clothes load, does the body come) is not in here: look_service is a guess until a test in the game.
"""
from _steady_fixture import cut, run, src

plugin = (src / "plugin.cpp").read_text()
creator = (src / "creator.inc").read_text()
item = cut(plugin, "struct Item {", "bool g_pool_ok")
head = r"""
#include "core/npc_variant.hpp"
#include "core/person_look.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <map>
#include <memory>
#include <random>
#include <set>
#include <unordered_map>
#include <unordered_set>
void check(bool ok, int line, const char* what)
{
    if (!ok)
        printf("line %d: %s\n", line, what), fflush(stdout), abort();
}
#define CHECK(...) check(bool(__VA_ARGS__), __LINE__, #__VA_ARGS__)
""" + item

# ---- the bytes: they come out of clips, so from strangers -----------------------------------------------------------------------
letters = head + r"""
using Look = modmee::person::Look<Item>;
Look some(std::mt19937& r)
{
    Look l;
    l.model = r() | 1ull << 40, l.who = r() % 3, l.size = r() % 2 ? 0.f : 0.7f + 0.6f * float(r() % 1000) / 1000.f;
    for (int i = 0, n = 3 + int(r() % 40); i < n; ++i)
        l.pieces.push_back({uint32_t(r()) | 1, uint32_t(r())});
    for (uint32_t i = 0, n = r() % 200; i < n; ++i)
        l.controls.emplace_back(1 + i * 7, float(int(r() % 400) - 200) / 100.f);
    if (l.who)
        for (const char* f : {"head_w", "head_h", "jaw_s2"})
            l.face.emplace_back(f, float(int(r() % 40) - 20) / 100.f);
    return l;
}
int main()
{
    std::mt19937 r(5);
    for (int k = 0; k < 300; ++k) {
        const Look a = some(r);
        const std::string s = a.encode();
        Look b;
        CHECK(!s.empty() && s.size() < Look::limit && Look::decode(s, b) && a == b && b.encode() == s);
        for (int i = 0; i < 40; ++i) {
            std::string t = s;
            Look c;
            t[r() % t.size()] = char(r());
            CHECK(t == s || !Look::decode(t, c));
            CHECK(!Look::decode(std::string_view(s).substr(0, r() % s.size()), c) && c == Look{});  // cut off: nothing comes out, not even a half
            CHECK(!Look::decode(s + "x", c) && !Look::decode(s + s, c));
        }
    }
    const Look a = some(r);
    // the right sum under wrong numbers: somebody who can count wrote it
    const auto bad = [&](auto&& change) {
        Look b = a, c;
        change(b);
        if (!b.encode().empty())
            return false;
        // written by hand, with its sum: the reader has to find it by itself
        const auto bits = [](float v) { return modmee::npc::hex(std::bit_cast<uint32_t>(v)); };
        std::string s{Look::head};
        s += "model " + modmee::npc::hex(b.model) + "\nwho " + modmee::npc::hex(b.who) + "\nsize " + bits(b.size) + "\n";
        for (const Item& i : b.pieces)
            s += "p " + modmee::npc::hex(i.h) + " " + modmee::npc::hex(i.v) + "\n";
        for (const auto& [id, v] : b.controls)
            s += "c " + modmee::npc::hex(id) + " " + bits(v) + "\n";
        for (const auto& [name, v] : b.face)
            s += "f " + name + " " + bits(v) + "\n";
        s += "end " + modmee::npc::hex(modmee::npc::digest(s)) + "\n";
        return !Look::decode(s, c);
    };
    CHECK(bad([](Look& l) { l.model = 0; }));
    CHECK(bad([](Look& l) { l.size = 40.f; }));
    CHECK(bad([](Look& l) { l.size = std::nanf(""); }));
    CHECK(bad([](Look& l) { l.pieces.resize(2); }));
    CHECK(bad([](Look& l) { l.pieces.resize(256, {7, 7}); }));
    CHECK(bad([](Look& l) { l.pieces[1].h = 0; }));
    CHECK(bad([](Look& l) { l.controls.assign(1, {5, INFINITY}); }));
    CHECK(bad([](Look& l) { l.controls.assign(2, {5, 1.f}); }));
    CHECK(bad([](Look& l) { l.controls.assign(1, {5, 1e20f}); }));
    CHECK(bad([](Look& l) { l.face.assign(1, {"../../x", 1.f}); }));
    CHECK(bad([](Look& l) { l.face.assign(1, {"", 1.f}); }));
    CHECK(bad([](Look& l) { l.face.assign(1, {std::string(40, 'a'), 1.f}); }));
    CHECK(!bad([](Look&) {}));
    for (int k = 0; k < 60000; ++k) {  // anything at all
        std::string s{Look::head};
        for (int i = 0, n = int(r() % 60); i < n; ++i)
            s += "\n pcfend0123456789abcdef-+."[r() % 26];
        Look c;
        CHECK(!Look::decode(s, c));
    }
    std::string big(Look::limit + 1, 'a');
    Look c;
    CHECK(!Look::decode(big, c) && !Look::decode("", c) && !Look::decode(Look::head, c));
    puts("ok: the bytes of a look");
}
"""

# ---- the service ----------------------------------------------------------------------------------------------------------------
game = head + r"""
#define __cdecl
#include "modmee_service.h"
#include <cstdarg>
namespace vise {
struct NativeHandle { uint64_t lo = 0, hi = 0; bool valid() const { return lo != 0; } };
struct Vec3 { float x, y, z; };
}
using H = vise::NativeHandle;
using DWORD = uint32_t;
constexpr int MEM_COMMIT = 1, MEM_RESERVE = 2, PAGE_READWRITE = 4;
double g_now = 100;
struct { bool look_service = true, stand = true; } g_cfg;
std::vector<std::string> said;
__attribute__((format(printf, 1, 2))) void logf(const char* f, ...)
{
    char t[600];
    va_list a;
    va_start(a, f), vsnprintf(t, sizeof t, f, a), va_end(a);
    said.push_back(t);
}
bool logged(const char* what) { return std::any_of(said.begin(), said.end(), [&](const std::string& s) { return s.find(what) != s.npos; }); }

// Windows
std::map<std::string, std::string> env;
DWORD GetEnvironmentVariableA(const char* n, char* out, DWORD room)
{
    const auto i = env.find(n);
    if (i == env.end())
        return 0;
    if (i->second.size() + 1 > room)
        return DWORD(i->second.size() + 1);
    memcpy(out, i->second.c_str(), i->second.size() + 1);
    return DWORD(i->second.size());
}
void SetEnvironmentVariableA(const char* n, const char* v)
{
    if (v)
        env[n] = v;
    else
        env.erase(n);
}
std::vector<std::pair<uintptr_t, size_t>> memory;
void* VirtualAlloc(void*, size_t n, int, int)
{
    static std::vector<std::unique_ptr<uint64_t[]>> kept;
    kept.push_back(std::make_unique<uint64_t[]>(n / 8 + 1));
    memory.emplace_back(reinterpret_cast<uintptr_t>(kept.back().get()), n);
    return kept.back().get();
}
bool readable(uintptr_t a, size_t n)
{
    return std::any_of(memory.begin(), memory.end(), [&](const auto& m) { return a >= m.first && a + n <= m.first + m.second; });
}
bool safe_read(uintptr_t a, void* out, size_t n) { return readable(a, n) && (memcpy(out, reinterpret_cast<void*>(a), n), true); }
DWORD g_thread = 7;
DWORD GetCurrentThreadId() { return g_thread; }
struct SRWLOCK { int held = 0; } g_gt_mx;
std::atomic<DWORD> g_gt_mx_owner{0}, g_gt_inside_tid{0};
void AcquireSRWLockExclusive(SRWLOCK* l) { CHECK(!l->held), l->held = 1; }  // twice from one thread stands for ever
void ReleaseSRWLockExclusive(SRWLOCK* l) { CHECK(l->held), l->held = 0; }
struct SteadyNote { char text[220] = {}; };
struct Fault {};
template <class F> bool steady_try(F& f, SteadyNote& n)
{
    try {
        return f(), true;
    } catch (const Fault&) {
        return snprintf(n.text, sizeof n.text, "a fault"), false;
    }
}

// the game: people, whoever made them, what they wear
constexpr uint32_t PERSCHAR_JASON = 1, PERSCHAR_LUCIA = 2;
constexpr uint64_t CC_DOLL_JASON = 0x11, LUCIA_ = 0x6B13B6B43F959856ull, WOMAN = 0x31, MAN = 0x32, CHILD = 0x33, ODD = 0x34, UNKNOWN = 0x35, READABLE = 0x36;
struct Someone {
    H h;
    uint64_t model = 0;
    uint32_t who = 0, key = 0;
    uintptr_t prog = 0;
    std::vector<Item> worn;
    std::map<uint32_t, float> ctl;
    bool visible = true, there = true, small = false, unread = false;
    alignas(16) char mem[0x100] = {};
    uintptr_t ptr() const { return reinterpret_cast<uintptr_t>(mem); }
    float& scale() { return reinterpret_cast<float*>(mem + 0x40)[7]; }
};
std::vector<std::unique_ptr<Someone>> world;
uintptr_t g_script = 0x5000;  // the script our tick runs in now
uint32_t g_key = 50;
Someone* player = nullptr;
Someone* of(H h) { for (auto& s : world) if (s->there && s->h.lo == h.lo && s->h.hi == h.hi) return s.get(); return nullptr; }
Someone* of(uintptr_t p) { for (auto& s : world) if (s->there && s->ptr() == p) return s.get(); return nullptr; }
Someone& add(uint64_t model, uint32_t who = 0)
{
    static uint64_t next = 0x900;
    world.push_back(std::make_unique<Someone>());
    Someone& s = *world.back();
    s.h = {++next, 77}, s.model = model, s.who = who, s.prog = g_script, s.key = g_key;
    s.worn = {{0x100 + uint32_t(model), 1}, {0x200, 1}, {0x300, 1}, {0x400, 1}};
    memory.emplace_back(s.ptr(), sizeof s.mem);
    return s;
}
uintptr_t real_player_ptr() { return player ? player->ptr() : 0; }
uintptr_t ped_ptr_by_handle(H h) { return of(h) ? of(h)->ptr() : 0; }
H entity_guid(uintptr_t p) { return of(p) ? of(p)->h : H{}; }
uint64_t entity_model(H h) { return of(h) ? of(h)->model : 0; }
uint32_t gt_who_of(uintptr_t p) { return of(p) ? of(p)->who : 0; }
bool g_fault = false;
std::vector<Item> tw_read(H h, uint32_t)
{
    if (g_fault)
        throw Fault{};
    return of(h) && !of(h)->unread ? of(h)->worn : std::vector<Item>{};
}
bool tw_same(const std::vector<Item>& a, const std::vector<Item>& b, int* diff)
{
    *diff = 0;
    for (const Item& i : b)
        *diff += std::find(a.begin(), a.end(), i) == a.end();
    for (const Item& i : a)
        *diff += std::find(b.begin(), b.end(), i) == b.end();
    return !*diff;
}
uint64_t g_lucia_model = LUCIA_;
std::vector<uint64_t> g_copy_models{0x12};
std::unordered_map<uintptr_t, uint64_t> g_editor_peds;
namespace zt { const std::vector<uint32_t> CHILD_ITEMS{0xC11D}; }
bool in(const std::vector<uint32_t>& v, uint32_t h) { return std::find(v.begin(), v.end(), h) != v.end(); }
bool src_adult(const std::vector<Item>& worn, uintptr_t p, uint64_t, std::string& why)
{
    if (worn.empty() || !of(p) || of(p)->unread)
        return why = "not readable", false;
    if (of(p)->small)
        return why = "too small", false;
    return std::none_of(worn.begin(), worn.end(), [](const Item& i) { return in(zt::CHILD_ITEMS, i.h); }) || (why = "a child's clothes", false);
}
bool model_child(uint64_t m) { return m == CHILD; }
bool model_adult(uint64_t m) { return m == WOMAN || m == MAN; }
bool not_offered(uint64_t m) { return m == ODD; }
struct PersonRead {};
int loads = 0;
bool person_load(uint64_t m, PersonRead&, std::string*) { return ++loads, m == READABLE; }
struct NpcEdit { uint64_t model = 0; float size = 0; std::vector<std::pair<uint32_t, float>> ctl; std::vector<Item> look_items; std::vector<std::pair<uint32_t, float>> look_dofs; };
std::vector<NpcEdit> g_npc_edits;
bool g_shape_ok = true;
uintptr_t g_shape_base = 1;
std::vector<std::pair<uint32_t, float>> g_shape, g_cc_over;
namespace body_preset { const std::vector<std::pair<uint32_t, float>>* shape(uintptr_t, uint32_t) { return &g_shape; } }
bool full_pending(uint32_t) { return false; }
struct WSelf { std::vector<std::pair<uint32_t, float>> ctl; float size = 0; std::vector<Item> items; } g_self;
WSelf& wself_of(uint32_t) { return g_self; }
struct HeldSize { uintptr_t ped = 0; float want = 0; double at = -1; } g_held[8];
bool held_size(uintptr_t p, float& w, double age)
{
    for (const HeldSize& s : g_held)
        if (s.ped == p && g_now - s.at <= age)
            return w = s.want, true;
    return false;
}
void held_note(uintptr_t p, float w)
{
    HeldSize* slot = &g_held[0];
    for (HeldSize& s : g_held)
        if (s.ped == p || s.at < slot->at)
            if (slot = &s; s.ped == p)
                break;
    *slot = {p, w, g_now};
}
bool frame_set(uintptr_t p, float w) { return held_note(p, w), of(p)->scale() = w, true; }
float frame_of(uintptr_t p) { return of(p) ? 1.f + of(p)->scale() : 0.f; }
std::set<uintptr_t> lifted, faces;
void hl_want(uintptr_t p, float own, H) { CHECK(std::fabs(own - 1.f) < 1e-6f), lifted.insert(p); }
void hl_drop(uintptr_t p) { lifted.erase(p); }
struct FsCtl { const char* key; float lo, hi; int mesh = -1; bool toggle = false; };
const FsCtl FS_CTLS[] = {{"head_w", -0.15f, 0.15f}, {"jaw_f", -0.1f, 0.1f, 3}, {"nose_l", -0.1f, 0.1f}, {"teeth_fit", -1, 0, -1, true}};
constexpr int FS_N = 4;
float g_face[FS_N] = {};
const float* fs_vals_of(uint32_t, float*) { return g_face; }
int fs_find(const std::string& k) { for (int i = 0; i < FS_N; ++i) if (k == FS_CTLS[i].key) return i; return -1; }
float last_face[FS_N];
void fs_x_want(uintptr_t p, uint32_t, const float* v) { faces.insert(p), std::copy(v, v + FS_N, last_face); }
bool in_owner_script(uintptr_t o) { return o == g_script; }
uint32_t cur_script_key(uintptr_t*) { return g_key; }

// clothes: a list of pieces is asked for, loads for a while, goes on
struct Coll { std::vector<Item> items; double ready = 0; };
std::map<uint32_t, Coll> colls;
bool g_never_loads = false, g_drops_one = false;
int g_refuse = 0, g_waits_for = 0;
uint32_t coll_new() { static uint32_t n = 0; return colls[++n], n; }
bool coll_valid(uint32_t c) { return c && colls.contains(c); }
void coll_release(uint32_t c) { CHECK(colls.erase(c) == 1); }
int insert_items(uint32_t c, const std::vector<Item>& v, int* refused, std::string*) { return *refused = g_refuse, colls[c].items = v, int(v.size()); }
bool internal_request(uint32_t c) { return colls[c].ready = g_now + 0.4, true; }
std::pair<uint64_t, uint64_t> coll_request_id(uint32_t c) { return {c, 1}; }
bool request_loaded(std::pair<uint64_t, uint64_t> id) { return !g_never_loads && g_now >= colls.at(uint32_t(id.first)).ready; }
bool stream_apply(H h, uint32_t c, std::pair<uint64_t, uint64_t>)
{
    CHECK(of(h) && of(h) != player);
    of(h)->worn = colls.at(c).items;
    if (g_drops_one)
        of(h)->worn.pop_back();
    return true;
}
uint64_t outfit_owner(uint32_t h) { return h == 0x777 ? MAN : 0; }
int hold_outfit(uint64_t, int = 0) { return g_waits_for > 0 ? --g_waits_for, 0 : 1; }
uintptr_t store_of(uintptr_t p) { return of(p) ? p : 0; }
struct Dof { uint32_t id; float value; bool has; };
std::vector<Dof> dofs_of(uintptr_t p) { std::vector<Dof> v; for (const auto& [i, x] : of(p)->ctl) v.push_back({i, x, true}); return v; }
struct CtlHold { int n = 0; };
int ctl_put(CtlHold& c, uintptr_t st, uint32_t id, float v, bool, float, bool, int, double, const char*, uintptr_t) { return ++c.n, of(st)->ctl[id] = v, 1; }
struct { bool on = false; uintptr_t ptr = 0; } g_subj, g_doll;

// people made and taken away
struct SpawnTask { uintptr_t prog = 0; uint32_t key = 0; bool active = false; uint64_t model = 0; vise::Vec3 at{}; double ready = 0; };
std::vector<std::pair<SpawnTask, uint64_t>> g_tw_stray;
bool g_spawn_ok = true, g_frequent = true, g_small = false;
bool prog_frequent() { return g_frequent; }
std::string spawn_ped(uint64_t m, vise::Vec3 at, float yaw, SpawnTask& t) { CHECK(std::fabs(yaw) < 7), t = {g_script, g_key, true, m, at, g_now + 0.5}; return {}; }
int spawn_poll(SpawnTask& t, H& out, double)
{
    if (g_now < t.ready)
        return 0;
    Someone& s = add(t.model);
    s.prog = t.prog, s.key = t.key, s.visible = false, s.small = g_small, out = s.h;
    return 1;
}
constexpr uint64_t TW_VISIBLE = 5;
bool g_any_script = false;
void ent_call(uint64_t f, H h, int a, int = -1)
{
    Someone* s = of(h);
    CHECK(f == TW_VISIBLE && s && (g_any_script || (s->prog == g_script && s->key == g_key)));  // only the script that made them
    s->visible = a != 0;
}
void doll_forget(uintptr_t) {}
struct Orphan { H h; uint64_t model; bool check; };
std::vector<Orphan> orphans;
void cc_orphan_add(H h, uintptr_t, uint64_t m, double, bool check, uintptr_t = 0) { orphans.push_back({h, m, check}); }
std::vector<std::pair<std::string, std::string>> g_people{{"W_1", "Ann"}, {"M_1", "Bob"}, {"C_1", "Cleo"}, {"M_2", "Bob"}};
const std::vector<uint64_t>& cc_people_hashes() { static const std::vector<uint64_t> h{WOMAN, MAN, CHILD, READABLE}; return h; }

#include "look_service.inc"

using S = modmee_service_v1;
const S* table() { return env.contains("MODMEE_SERVICE") ? reinterpret_cast<const S*>(strtoull(env["MODMEE_SERVICE"].c_str(), nullptr, 16)) : nullptr; }
void tick(int n = 1)  // our own tick, with the lock, as in the game
{
    for (; n > 0; --n) {
        g_now += 0.05;
        AcquireSRWLockExclusive(&g_gt_mx), g_gt_mx_owner = g_thread;
        SteadyNote note;
        auto go = [] { look_service::tick(); };
        CHECK(steady_try(go, note));
        g_gt_mx_owner = 0, ReleaseSRWLockExclusive(&g_gt_mx);
    }
}
int32_t wait_look(uint32_t t, std::string* why = nullptr, int ticks = 400)
{
    char w[200];
    int32_t r = 0;
    for (int i = 0; i < ticks && !(r = table()->look_state(t, w, sizeof w)); ++i)
        tick();
    if (why)
        *why = w;
    return r;
}
int32_t wait_made(uint32_t t, uint64_t (&h)[2], std::string* why = nullptr)
{
    char w[200];
    int32_t r = 0;
    for (int i = 0; i < 400 && !(r = table()->person_made(t, h, w, sizeof w)); ++i)
        tick();
    if (why)
        *why = w;
    return r;
}
std::string read(H h)
{
    uint32_t need = 0;
    const int32_t r = table()->look_read(h.lo, h.hi, nullptr, 0, &need);
    if (r == MODMEE_NO_PERSON)
        return {};
    CHECK(r == MODMEE_ROOM && need > 20 && need < 200000);
    std::string s(need, 0);
    CHECK(table()->look_read(h.lo, h.hi, s.data(), need - 1, &need) == MODMEE_ROOM);
    CHECK(table()->look_read(h.lo, h.hi, s.data(), need, &need) == 1);
    return s;
}
"""

table = game + r"""
int main()
{
    // the table stands where the variable says, says no when it is switched off, and comes back in the same place
    CHECK(!table());
    tick();
    const S* t = table();
    CHECK(t && t->magic == MODMEE_SERVICE_MAGIC && t->size == sizeof(S) && t->version == 1 && t->life == 1 && t->look_number && t->moved && logged("look service: other mods"));
    CHECK(t->look_number(1, 2) == 0 && t->look_put(1, 2, "x", 1) == 0);
    g_cfg.look_service = false, tick();
    CHECK(t->life == 0 && !t->look_number && !t->moved && !t->person_make);
    g_cfg.look_service = true, tick();
    CHECK(table() == t && t->life == 2 && t->look_number);

    // people Modmee did nothing to have no number; the played one, and people with a saved change, do
    player = &add(CC_DOLL_JASON, PERSCHAR_JASON);
    Someone& woman = add(WOMAN);
    g_now += 1;
    CHECK(t->look_number(woman.h.lo, woman.h.hi) == 0 && read(woman.h).empty());
    const uint32_t n = t->look_number(player->h.lo, player->h.hi);
    CHECK(n != 0 && n == t->look_number(player->h.lo, player->h.hi));
    g_cc_over = {{9, 0.5f}, {4, -0.25f}}, g_now += 1;
    const uint32_t n2 = t->look_number(player->h.lo, player->h.hi);
    CHECK(n2 != n);
    held_note(player->ptr(), 0.05f), g_face[0] = 0.1f, g_face[1] = 0.05f, g_face[3] = -1.f, g_now += 0.6;
    CHECK(t->look_number(player->h.lo, player->h.hi) != n2);
    look_service::Look l;
    CHECK(look_service::Look::decode(read(player->h), l));
    CHECK(l.model == CC_DOLL_JASON && l.who == PERSCHAR_JASON && l.pieces == player->worn && l.controls.size() == 2 && l.controls[0].first == 4 && std::fabs(l.size - 1.05f) < 1e-6f);
    CHECK(l.face.size() == 1 && l.face[0].first == "head_w");  // the skin of the face and the switches are not in it
    g_npc_edits.push_back({WOMAN, 0, {{3, 1.f}}}), g_now += 1;
    CHECK(t->look_number(woman.h.lo, woman.h.hi) != 0);

    // whom one may cast
    char why[200];
    CHECK(t->may_cast(CC_DOLL_JASON, why, 200) == 1 && t->may_cast(LUCIA_, why, 200) == 1 && t->may_cast(WOMAN, why, 200) == 1 && !why[0]);
    CHECK(t->may_cast(CHILD, why, 200) == 0 && strstr(why, "children") && t->may_cast(ODD, why, 200) == 0 && t->may_cast(0, why, 200) == 0);
    loads = 0;
    CHECK(t->may_cast(UNKNOWN, why, 200) == 0 && strstr(why, "F5 > Character") && t->may_cast(READABLE, nullptr, 0) == 1);
    for (int i = 0; i < 50; ++i)
        CHECK(t->may_cast(UNKNOWN, why, 9) == 0 && strlen(why) == 8);
    CHECK(loads == 2);  // no file is read for every question

    // their names: adults only, two of one name can be told apart, and each name gives its model
    std::vector<std::string> names;
    for (uint32_t i = 0; t->list(2, i, why, 200) == 1; ++i)
        names.push_back(why);
    CHECK(names == std::vector<std::string>{"Jason", "Lucia", "Ann", "Bob (M_1)"} && t->list(0, 0, why, 200) == 0 && t->list(1, 0, why, 200) == 0);
    uint64_t m = 0;
    uint32_t need = 9;
    CHECK(t->list_look(2, "Bob (M_1)", &m, nullptr, 0, &need) == 1 && m == MAN && need == 0 && t->list_look(2, "Cleo", &m, nullptr, 0, &need) == MODMEE_OTHER);

    // called from inside our own work, or from a script that already holds the lock
    g_gt_inside_tid = g_thread;
    CHECK(t->look_number(player->h.lo, player->h.hi) == 0 && t->look_read(player->h.lo, player->h.hi, nullptr, 0, &need) == MODMEE_NOT_NOW);
    g_gt_inside_tid = 0;
    AcquireSRWLockExclusive(&g_gt_mx), g_gt_mx_owner = g_thread;
    CHECK(t->look_number(player->h.lo, player->h.hi) != 0 && g_gt_mx.held && g_gt_mx_owner == g_thread);
    g_gt_mx_owner = 0, ReleaseSRWLockExclusive(&g_gt_mx);

    // a fault gives a no and leaves the lock open; the fourth is the end of the service
    g_fault = true;
    for (int i = 0; i < 4; ++i)
        g_now += 1, CHECK(t->look_read(player->h.lo, player->h.hi, nullptr, 0, &need) == MODMEE_NOT_NOW && !g_gt_mx.held);
    g_fault = false, g_now += 1;
    CHECK(t->life == 0 && logged("not offered any more"));
    CHECK(t->look_read(player->h.lo, player->h.hi, nullptr, 0, &need) == MODMEE_NOT_NOW);
    tick(200);
    CHECK(t->life == 0);
    puts("ok: the table");
}
"""

dress = game + r"""
int main()
{
    tick();
    const S* t = table();
    player = &add(CC_DOLL_JASON, PERSCHAR_JASON);
    player->worn = {{0x111, 1}, {0x777, 2}, {0x300, 1}, {0x400, 5}}, g_cc_over = {{9, 0.5f}, {4, -0.25f}}, held_note(player->ptr(), 0.05f), g_face[0] = 0.1f;
    const std::string look = read(player->h);
    Someone& b = add(CC_DOLL_JASON);  // a body somebody else made
    std::string why;

    // the whole look goes on, stays on, and is let go of
    g_waits_for = 5;
    const uint32_t k = t->look_put(b.h.lo, b.h.hi, look.data(), uint32_t(look.size()));
    CHECK(k && t->look_state(k, nullptr, 0) == MODMEE_WAITING);
    CHECK(wait_look(k) == MODMEE_DONE && b.worn == player->worn && b.ctl[9] == 0.5f && b.ctl[4] == -0.25f && std::fabs(b.scale() - 0.05f) < 1e-6f && colls.empty());
    CHECK(faces.contains(b.ptr()) && std::fabs(last_face[0] - 0.1f) < 1e-6f && lifted.contains(b.ptr()));
    b.scale() = 0, b.ctl[9] = 0, tick(8);  // the game writes its own over it
    CHECK(std::fabs(b.scale() - 0.05f) < 1e-6f && b.ctl[9] == 0.5f);
    b.scale() = 0, t->moved(b.h.lo, b.h.hi);  // ... and at once, when the caller has just set their place
    CHECK(std::fabs(b.scale() - 0.05f) < 1e-6f);
    t->moved(1, 2), t->moved(player->h.lo, player->h.hi);
    t->let_go(b.h.lo, b.h.hi), b.scale() = 0, b.ctl[9] = 0, tick(20);
    CHECK(b.scale() == 0 && b.ctl[9] == 0 && !lifted.contains(b.ptr()) && t->look_state(k, nullptr, 0) == MODMEE_DONE && t->look_state(k + 40, nullptr, 0) == MODMEE_OTHER);

    // another look on the same person has its own face and nothing of the one before, nor of one refused: a look names only the
    // sliders it moves
    look_service::Look f;
    f.model = CC_DOLL_JASON, f.who = PERSCHAR_JASON, f.pieces = b.worn, f.face = {{"head_w", 0.1f}, {"nose_l", 0.08f}};
    const std::string fa = f.encode();
    f.face = {{"nose_l", -0.05f}};
    const std::string fb = f.encode();
    f.face = {{"head_w", 0.15f}}, f.pieces.push_back({0xC11D, 1});
    const std::string fr = f.encode();
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, fa.data(), uint32_t(fa.size()))) == MODMEE_DONE);
    tick(), CHECK(std::fabs(last_face[0] - 0.1f) < 1e-6f && std::fabs(last_face[2] - 0.08f) < 1e-6f);
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, fb.data(), uint32_t(fb.size()))) == MODMEE_DONE);
    tick(), CHECK(last_face[0] == 0 && std::fabs(last_face[2] + 0.05f) < 1e-6f);
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, fr.data(), uint32_t(fr.size()))) == MODMEE_REFUSED);
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, fb.data(), uint32_t(fb.size()))) == MODMEE_DONE);
    tick(), CHECK(last_face[0] == 0 && std::fabs(last_face[2] + 0.05f) < 1e-6f);
    t->let_go(b.h.lo, b.h.hi), tick(20);

    // no: the player, the editor's copy, nobody, damaged bytes, somebody else's look
    CHECK(!t->look_put(player->h.lo, player->h.hi, look.data(), uint32_t(look.size())) && !t->look_put(5, 5, look.data(), uint32_t(look.size())) && !t->look_put(b.h.lo, b.h.hi, nullptr, 9));
    g_doll.ptr = b.ptr();
    CHECK(!t->look_put(b.h.lo, b.h.hi, look.data(), uint32_t(look.size())));
    g_doll.ptr = 0;
    std::string bad = look;
    bad[bad.size() / 2] ^= 1;
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, bad.data(), uint32_t(bad.size())), &why) == MODMEE_BAD && !why.empty());
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, look.data(), 0xFFFFFFFF)) == MODMEE_BAD);
    Someone& woman = add(WOMAN);
    CHECK(wait_look(t->look_put(woman.h.lo, woman.h.hi, look.data(), uint32_t(look.size()))) == MODMEE_OTHER);

    // the adult check: the clothes of the look, and the body it shall go on
    const std::vector<Item> before = woman.worn;
    look_service::Look l;
    l.model = WOMAN, l.pieces = before, l.pieces.push_back({0xC11D, 1});
    std::string s = l.encode();
    CHECK(wait_look(t->look_put(woman.h.lo, woman.h.hi, s.data(), uint32_t(s.size())), &why) == MODMEE_REFUSED && woman.worn == before && why.find("adult check") != why.npos);
    l.pieces.back() = {0x555, 1}, l.controls = {{8, 1.f}}, s = l.encode(), woman.small = true;
    CHECK(wait_look(t->look_put(woman.h.lo, woman.h.hi, s.data(), uint32_t(s.size()))) == MODMEE_REFUSED && woman.worn == before && !woman.ctl.contains(8));
    tick(100);
    CHECK(woman.worn == before && !woman.ctl.contains(8));
    woman.small = false, woman.unread = true;  // cannot be measured for a moment: asked again, and it goes on
    const uint32_t k2 = t->look_put(woman.h.lo, woman.h.hi, s.data(), uint32_t(s.size()));
    tick(10), CHECK(!t->look_state(k2, nullptr, 0) && !woman.ctl.contains(8));
    woman.unread = false;
    CHECK(wait_look(k2) == MODMEE_DONE && woman.worn == l.pieces);
    l.model = CC_DOLL_JASON, l.who = PERSCHAR_JASON, l.pieces.back() = {0xC11D, 1}, s = l.encode();
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, s.data(), uint32_t(s.size()))) == MODMEE_REFUSED);

    // the game does not do as asked
    g_refuse = 1, b.worn.pop_back();
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, look.data(), uint32_t(look.size())), &why) == MODMEE_OTHER && why.find("refused 1") != why.npos && colls.empty());
    g_refuse = 0, g_never_loads = true;
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, look.data(), uint32_t(look.size())), &why) == MODMEE_OTHER && why.find("did not load") != why.npos && colls.empty());
    g_never_loads = false, g_drops_one = true;  // one piece of four is left off every time: dressed all the same, and said
    CHECK(wait_look(t->look_put(b.h.lo, b.h.hi, look.data(), uint32_t(look.size())), &why) == MODMEE_DONE && why.find("1 pieces") != why.npos);
    g_drops_one = false;

    // they go away in the middle of it
    const uint32_t k3 = t->look_put(b.h.lo, b.h.hi, s.data(), uint32_t(s.size()));
    tick(2), b.there = false;
    CHECK(wait_look(k3) == MODMEE_NO_PERSON && colls.empty());

    // unloaded in the middle of it: nothing of the core stays behind
    const uint32_t k4 = t->look_put(woman.h.lo, woman.h.hi, s.data(), uint32_t(s.size()));
    (void)k4, look_service::leave(true);
    CHECK(t->life == 0 && !t->look_put && colls.empty() && !env.contains("MODMEE_SERVICE_LIVE"));
    puts("ok: a look on somebody");
}
"""

people = game + r"""
int main()
{
    tick();
    const S* t = table();
    uint64_t h[2] = {};
    std::string why;

    // made, hidden until the caller has had the answer for a moment, shown from the script that made them
    const uint32_t k = t->person_make(WOMAN, 1, 2, 30, 90);
    CHECK(k && wait_made(k, h, &why) == MODMEE_DONE);
    Someone& w = *of(H{h[0], h[1]});
    CHECK(w.model == WOMAN && !w.visible && g_editor_peds.contains(w.ptr()) && t->person_made(k, h, nullptr, 0) == MODMEE_OTHER);
    g_script = 0x6000, g_key = 60, tick(20);  // our tick runs in other scripts: nothing is asked of the game about her there
    CHECK(!w.visible);
    g_script = 0x5000, g_key = 51, tick(3);  // the same program, another thread of it
    CHECK(!w.visible);
    g_key = 50, tick(3), CHECK(!w.visible), tick(3), CHECK(w.visible);

    // her look, and she is taken away: by the core, in her own script
    look_service::Look l;
    l.model = WOMAN, l.pieces = {{1, 1}, {2, 1}, {3, 1}}, l.size = 1.1f;
    const std::string s = l.encode();
    CHECK(wait_look(t->look_put(h[0], h[1], s.data(), uint32_t(s.size()))) == MODMEE_DONE && w.worn == l.pieces && std::fabs(w.scale() - 0.1f) < 1e-6f);
    CHECK(t->person_unmake(5, 5) == 0 && t->person_unmake(h[0], h[1]) == 1 && !w.visible && orphans.size() == 1 && orphans[0].h.lo == h[0] && orphans[0].check && t->person_unmake(h[0], h[1]) == 0);

    // no: children, people Modmee does not know, and a body that turns out too small
    uint64_t none[2] = {};
    CHECK(wait_made(t->person_make(CHILD, 1, 2, 3, 0), none, &why) == MODMEE_REFUSED && why.find("children") != why.npos && wait_made(t->person_make(UNKNOWN, 1, 2, 3, 0), none) == MODMEE_REFUSED);
    CHECK(world.size() == 1 && !t->person_make(WOMAN, NAN, 2, 3, 0) && !t->person_make(WOMAN, 1, 2, 1e20f, 0));
    g_small = true;
    CHECK(wait_made(t->person_make(MAN, 1, 2, 3, 0), none, &why) == MODMEE_REFUSED && why.find("too small") != why.npos && !none[0] && orphans.size() == 2);
    g_small = false;

    // a no is still the answer when ticks of ours came before the caller asked, as in the game
    const auto late = [&](uint64_t model, int ticks) {
        const uint32_t n = t->person_make(model, 1, 2, 3, 0);
        tick(ticks);
        char w[200] = "";
        const int32_t r = t->person_made(n, none, w, sizeof w);
        why = w;
        return r;
    };
    CHECK(late(CHILD, 1) == MODMEE_REFUSED && why.find("children") != why.npos);
    CHECK(late(UNKNOWN, 3) == MODMEE_REFUSED && why.find("F5 > Character") != why.npos);
    g_frequent = false;
    CHECK(late(MAN, 200) == MODMEE_OTHER && why.find("does not make") != why.npos);
    g_frequent = true;
    CHECK(!logged("they are gone again"));

    // a script that rarely runs makes nobody; six seconds, then no
    g_frequent = false;
    CHECK(wait_made(t->person_make(MAN, 1, 2, 3, 0), none) == MODMEE_OTHER);
    g_frequent = true;

    // nobody asks for them any more: they do not stay
    CHECK(t->person_make(MAN, 1, 2, 3, 0));
    tick(500);
    CHECK(orphans.size() == 3 && look_service::g_makes.empty() && look_service::g_bodies.empty());

    // the core is loaded again: who stood is taken away by the next one, which says so with a new number in the same place
    CHECK(wait_made(t->person_make(MAN, 1, 2, 3, 0), h) == MODMEE_DONE);
    const uint32_t life = t->life;
    look_service::leave(true);
    CHECK(t->life == 0 && env.contains("MODMEE_SERVICE_LIVE") && orphans.size() == 3);
    look_service::g_block = nullptr, tick();
    CHECK(table() == t && t->life > life && orphans.size() == 4 && orphans[3].h.lo == h[0] && orphans[3].h.hi == h[1] && orphans[3].model == MAN && !env.contains("MODMEE_SERVICE_LIVE"));

    // switched off while somebody stands: they go
    CHECK(wait_made(t->person_make(MAN, 1, 2, 3, 0), h) == MODMEE_DONE);
    g_cfg.look_service = false, tick();
    CHECK(orphans.size() == 5 && look_service::g_bodies.empty() && t->life == 0);
    puts("ok: people made for others");
}
"""
run({"letters": letters, "table": table, "dress": dress, "people": people})

# its places: after the editor's copy in every tick, first on the way out, and it never opens the wardrobe of the player
assert creator.index("    tw_tick();") < creator.index('    STEADY("look service", look_service::tick(););') < creator.index("    cc_orphan_tick();")
leave = plugin[plugin.index("core_shutdown"):]
assert "look_service::leave(true);" in plugin and plugin.index('clock_still::rests("Modmee is unloaded");') < plugin.index("look_service::leave(true);")
print("PASS look_service")
