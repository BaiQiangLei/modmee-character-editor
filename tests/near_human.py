"""An animal is never "the nearest person" (near_human), and Any person says when somebody closer was refused (#49, #7).

The game keeps its animals in one list with its people. Up to 0.42.6 whoever of that list stood nearest was taken, and F5 then
said of a bird that this person could not be checked as an adult, with the person meant right beside it. The page Any person
passes a refused one over and brings the next one into the editor: up to 0.42.6 without a word. Real here: nearest_person,
near_people.inc, npc_pick and the words after it. Made up: the game's list, where everybody stands, who is human and who
passes the check for adults.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
plugin, creator = ((src / f).read_text() for f in ("plugin.cpp", "creator.inc"))


def fn(text, start):
    i = text.index(start)
    return text[i:text.index("\n}\n", i)] + "\n}\n"


def words():  # what the press on "The nearest person to you" says when somebody was found
    i = creator.index("if (who == 4 ? !npc_pick()", creator.index("void cc_who_ask(int who)"))
    i = creator.index("g_cc_note = ", i)
    return creator[i:creator.index(";\n", i) + 2]


own = src / "near_people.inc"
code = r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>
int checks = 0, failed = 0;
void check(bool ok, const std::string& what) { ++checks; if (!ok) { ++failed; printf("FAILED: %s\n", what.c_str()); } }
namespace vise {
struct NativeHandle { uint64_t lo = 0, hi = 0; bool valid() const { return lo != 0; } };
struct Vec3 { float x = 0, y = 0, z = 0; };
struct NativeCall {
    NativeHandle h{};
    bool answer = false;
    void push_handle(NativeHandle v) { h = v; }
    bool return_bool() const { return answer; }
};
}
using H = vise::NativeHandle;
struct Config { bool group_rows = true, near_human = true; } g_cfg;
void old_way(bool on) { [&](auto& c) { if constexpr (requires { c.near_human; }) c.near_human = !on; }(g_cfg); }
double g_now = 100;
std::vector<std::string> told;
void logf(const char* f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); told.push_back(b); }
// ---- the game: one list for people and animals
constexpr uint64_t WOMAN = 0x51, MAN = 0x52, KID = 0x53, LUCIA = 0x54, BIRD = 0x984a14c449f3cdb2ULL, DOG = 0xc70d3751adb2f360ULL;
struct Ped { uint64_t model; float x; bool there = true; };
std::vector<Ped> peds;  // the first one is the player
enum Answer { RIGHT, NONE, ALWAYS_NO } answer = RIGHT;
int asked = 0;
constexpr uintptr_t POOL = 0x500000, STORAGE = 0x10000000, SLOTS = 0x600000, ARCH = 0x20000000;
constexpr uint32_t STRIDE = 0x100;
uintptr_t g_base = 0;
constexpr uintptr_t RVA_PED_POOL = 0x400000;
""" + (lambda i: plugin[i:plugin.index("};", i) + 3])(plugin.index("struct RawPool {")) + r"""
bool rd(uintptr_t a, uintptr_t& v) {
    if (a == RVA_PED_POOL) return v = POOL, true;
    const size_t i = (a - STORAGE) / STRIDE;
    if (a >= STORAGE && i < peds.size() && (a - STORAGE) % STRIDE == 0x20) return v = ARCH + i * 0x100, true;
    if (a >= ARCH && (a - ARCH) / 0x100 < peds.size() && (a - ARCH) % 0x100 == 0x60) return v = peds[(a - ARCH) / 0x100].model, true;
    return false;
}
bool rd(uintptr_t a, RawPool& raw) {
    if (a != POOL) return false;
    raw = {};
    raw.storage = STORAGE, raw.slots = SLOTS, raw.stride = STRIDE, raw.capacity = static_cast<decltype(raw.capacity)>(peds.size()), raw.mask = 1;
    return true;
}
bool read_pool_states(const RawPool&, size_t, uint32_t* out, size_t n) { for (size_t i = 0; i < n; ++i) out[i] = peds[i].there; return true; }
size_t slot(H h) { return static_cast<size_t>(h.lo - 1); }
H entity_guid(uintptr_t p) { return {(p - STORAGE) / STRIDE + 1, 7}; }
bool exists(H h) { return h.valid() && slot(h) < peds.size() && peds[slot(h)].there; }
vise::Vec3 coords_of(H h) { return {100 + peds[slot(h)].x, 50, 10}; }
bool call(uint64_t hash, vise::NativeCall& nc) {
    check(hash == 0x566D8862467FF9E2ULL, "only one question is asked: is this somebody human");
    check(exists(nc.h), "and only about somebody who is there");
    ++asked;
    const uint64_t m = peds[slot(nc.h)].model;
    nc.answer = answer == RIGHT && m != BIRD && m != DOG;
    return answer != NONE;
}
// ---- the mod
std::vector<uint64_t> g_copy_models{LUCIA};
std::vector<uintptr_t> g_near_skip;
uint64_t g_near_skip_model = 0;
std::unordered_map<uintptr_t, double> g_editor_peds;
""" + (own.read_text() if own.exists() else "") + fn(plugin, "bool nearest_person(vise::NativeHandle player") + r"""
uint64_t taken() {  // the model of the one who is taken, 0: nobody
    uintptr_t p = 0; H g{}; uint64_t m = 0; float d = 0;
    if (!nearest_person({1, 7}, p, g, m, d)) return 0;
    check(p == STORAGE + slot(g) * STRIDE && m == peds[slot(g)].model && std::fabs(d - std::fabs(peds[slot(g)].x)) < 0.01f, "the place, the model and the distance are those of the one who is taken");
    return m;
}
// ---- the page Any person
struct Item { uint32_t h = 0, v = 0; };
""" + (lambda i: creator[i:creator.index("} g_npc;", i)] + "} g_npc;\n")(creator.index("struct CcNpc {")) + r"""
constexpr uint64_t DEFAULT_SOURCE_MODEL = 0x60, CC_DOLL_JASON = 0x61, DANCER = 0x62, UNREAD = 0x63;
std::string g_cc_note;
float g_npc_reach = 12.f;
std::vector<std::pair<std::string, std::string>> g_people{{"woman", "Woman 00"}, {"man", "Man 00"}};
namespace vise::game { uint64_t model_hash64(const char* n) { return *n == 'w' ? WOMAN : MAN; } }
H real_player_ped() { return {1, 7}; }
uintptr_t cc_doll_ptr() { return 0; }
bool model_child(uint64_t m) { return m == KID; }
uint32_t npc_who(uint64_t m) { return static_cast<uint32_t>(m); }
uint32_t equipped_outfit(H) { return 5; }
std::vector<Item> capture(H g) { return peds[slot(g)].model == UNREAD ? std::vector<Item>{} : std::vector<Item>(4); }
bool src_adult(const std::vector<Item>&, uintptr_t, uint64_t m, std::string& why) { return m != DANCER || (why = "no adult head", false); }
""" + fn(creator, "bool npc_pick()\n") + r"""
uint64_t press() {  // The nearest person to you
    g_npc = {}, g_cc_note.clear(), told.clear();
    if (!npc_pick()) return 0;
    """ + words() + r"""
    check(g_npc.checked && g_near_skip.empty() && !g_near_skip_model, "whoever is brought in passed the check, and nobody stays marked as passed over");
    return g_npc.model;
}
bool logged(const char* s) { return std::any_of(told.begin(), told.end(), [&](auto& t) { return t.find(s) != std::string::npos; }); }
void any_person(const Ped& player) {
    const std::string ADULT = "This person could not be checked as an adult. Nothing changed.", PLAIN = ": preview only. Confirm Apply to all to update matching NPCs.";
    const auto says = [](const std::string& want, const char* what) { check(g_cc_note == want, std::string(what) + ": F5 says \"" + g_cc_note + "\""); };
    peds = {player, {WOMAN, 1}, {MAN, 2}};
    check(press() == WOMAN, "Any person: the nearest one");
    says("Woman 00" + PLAIN, "the nearest one is an adult");
    peds = {player, {DANCER, 1}, {MAN, 2}};
    check(press() == MAN, "Any person: the check for adults refuses the nearest one, the next one comes in");
    says("The closest person could not be checked as an adult. This is somebody else: Man 00. Preview only.", "somebody closer was refused");
    check(logged("model 0000000000000062") && logged("no adult head"), "the log names who was passed over, and why");
    peds = {player, {KID, 1}, {DANCER, 1.5f}, {WOMAN, 9}};
    check(press() == WOMAN, "Any person: two refused, the third comes in");
    says("The closest person could not be checked as an adult. This is somebody else: Woman 00. Preview only.", "two closer ones were refused");
    check(logged("a child's model"), "a child's model: the log says so");
    peds = {player, {DANCER, 1}};
    check(press() == 0 && !g_npc.model, "Any person: nobody but the refused one");
    says(ADULT, "nobody but a refused one");
    peds = {player, {UNREAD, 9}};
    check(press() == 0, "Any person: nobody but one who cannot be read");
    says("Nobody near you can be edited (adults only). Stand next to the person, then press this again.", "somebody whose pieces are not there yet: closer may help");
    peds = {player};
    check(press() == 0, "Any person: nobody");
    says("Nobody close to you: stand near the person first, then press this again.", "nobody");
    peds = {player, {BIRD, 1}, {WOMAN, 2}};
    check(press() == WOMAN, "Any person: a bird closer than a person");
    says("Woman 00" + PLAIN, "a bird was closer: it is nobody, so nothing is said of it");
}
int main() {
    const Ped player{LUCIA, 0};
    any_person(player);
    peds = {player, {BIRD, 0.6f}, {WOMAN, 1.5f}};
    check(taken() == WOMAN, "a bird closer than the person: the person is taken");
    peds = {player, {WOMAN, 1.5f}, {DOG, 0.7f}, {BIRD, 0.9f}, {MAN, 2.5f}};
    check(taken() == WOMAN, "a dog and a bird closer than two people: the nearer one of the two");
    peds = {player, {BIRD, 1}, {DOG, 2}};
    check(taken() == 0, "animals only: nobody (F5 then says to stand near a person)");
    // it never skips a person: whoever is nearest is taken and goes through the adult check, refused or not
    peds = {player, {KID, 0.8f}, {WOMAN, 1.5f}};
    check(taken() == KID, "somebody the adult check will refuse stays the nearest person: nobody else is taken instead");
    peds = {player, {MAN, 0.8f}, {BIRD, 0.9f}, {DOG, 3}};
    asked = 0;
    check(taken() == MAN && asked == 1, "a person nearer than every animal: one question, nothing else is asked");
    // only a clear "no" counts
    peds = {player, {BIRD, 0.6f}, {WOMAN, 1.5f}};
    answer = NONE;
    check(taken() == BIRD, "the game does not answer: as in 0.42.6");
    answer = ALWAYS_NO;
    check(taken() == BIRD, "the game says no about the player as well, so its answer is worth nothing: as in 0.42.6");
    answer = RIGHT;
    old_way(true), asked = 0;
    check(taken() == BIRD && asked == 0, "near_human=0: as in 0.42.6, nothing is asked");
    old_way(false);
    // the rest of the choice stays what it was
    peds = {player, {WOMAN, 4.2f}, {MAN, 3.9f}};
    check(taken() == MAN, "four metres are the limit");
    peds = {player, {LUCIA, 0.5f}, {WOMAN, 1}, {MAN, 2}};
    check(taken() == WOMAN, "a copy of Lucia is nobody");
    g_near_skip = {STORAGE + 2 * STRIDE};
    check(taken() == MAN, "whoever was passed over before stays passed over");
    g_near_skip.clear(), g_near_skip_model = WOMAN;
    check(taken() == MAN, "Jason's copy in F5 is nobody");
    g_near_skip_model = 0, g_editor_peds[STORAGE + 2 * STRIDE] = 0;
    check(taken() == MAN, "a copy F5 made is nobody");
    g_editor_peds.clear(), peds[2].there = false;
    check(taken() == MAN, "somebody who is gone is nobody");
    // the log: a line for each kind of animal, not one for every press
    peds = {player, {BIRD, 0.6f}, {DOG, 0.7f}, {WOMAN, 1.5f}};
    g_now += 60, told.clear();
    for (int i = 0; i < 40; ++i, g_now += 0.05) taken();
    check(told.size() == 2, "two kinds of animals, forty looks in two seconds: two lines in the log, not " + std::to_string(told.size()));
    check(!told.empty() && told[0].find("984a14c449f3cdb2") != std::string::npos && told[0].find("0.6 m") != std::string::npos, "the line names the model and the distance");
    g_now += 6;
    taken();
    check(told.size() == 4, "later once more");
    printf("%d checks passed, %d failed\n", checks - failed, failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    exe = Path(tmp) / "near_human"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wall", "-Wno-unused-function",
                    "-I", src, "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
readme = (root / "README.md").read_text()
assert "| `near_human` | 1 (the default; new in 0.42.7): " in readme, "README: no row for near_human"
print("near_human: PASS")
