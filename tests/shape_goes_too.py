"""A copied body comes off with its shape, wherever something else takes its place (modmee.ini shape_goes_too=1; #140).

Copy: Body writes the person's shape among the sliders. A whole look, another head, Surprise me and Repair body took the body
off and left the shape on the body that came back. The program runs the mod's own code for each of these places. Sliders the
player moved stay, and a whole look that is refused puts body, shape and height back as they were.

    python3 tests/shape_goes_too.py [another tree]
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
src = root / "source/src"
bodies, creator, modes, exact = ((src / f).read_text() for f in ("body_presets.inc", "creator.inc", "copy_modes.inc", "exact_pick.inc"))
later = "g_cfg.shape_goes_too" in bodies


def cut(text, first, after, most=1):
    assert 1 <= text.count(first) <= most, first
    i = text.index(first)
    return text[i:text.index(after, i)]


def fn(text, head):
    return cut(text, head, "\n}\n") + "\n}\n"


def line(text, first):
    return cut(text, first, "\n") + "\n"


code = r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>
#include "core/whole.hpp"
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819fu, PERSCHAR_JASON = 0x072b3ff4u;
struct Config { bool look_waits = true; bool enabled = true, look_clothes = true, copy_height = true, body_keeps_face = true, shape_goes_too = true; int body_align = 1; uint64_t head_model = 0, src_model = 0x10; } g_cfg;
uint32_t g_cc_who = PERSCHAR_LUCIA, g_story_manual = 0, g_load_over_gen = 1;
double g_now = 100;
std::string g_cc_note, g_walk_pick = "walkstyle 0";
std::unordered_map<uint32_t, float> g_cc_over;
float g_cc_size = 0;
int g_cc_zone[3] = {}, touched = 0, asked_person = -9;
bool other_rig = false, refuse_look = false;
constexpr float CC_MIN_CTL = -0.5f, CC_MAX_CTL = 1.5f, CC_MIN_SIZE = .942f, CC_MAX_SIZE = 1.25f;
void logf(const char*, ...) {}
void cc_touch() { ++touched; }
bool cc_other() { return g_cc_who != PERSCHAR_LUCIA; }
struct Item { uint32_t h = 0, v = 0; };
struct PersonRead { uint64_t model = 0; float stature = 0, frame = 0; std::vector<Item> items; std::vector<std::pair<uint32_t, float>> dofs; bool sure = false; uint32_t kit = 0; };
constexpr uint32_t BELLY = 0x722b3991u, WAIST = 0x334633c1u, HEAD_SIZE = 0x5ebebbe8u, MINE = 0x5ebebbe7u;
constexpr uint64_t LOOK = 0x10, A = 0x20, B = 0x30;  // the whole look worn, the person whose body was copied, somebody else
bool person_load(uint64_t m, PersonRead& r, std::string* = nullptr)
{
    r = {}, r.model = m;
    if (m == A) r.dofs = {{BELLY, .65f}, {WAIST, .4f}, {HEAD_SIZE, .31f}}, r.frame = 1.1f;
    return true;
}
std::vector<std::pair<std::string, std::string>> g_people{{"look", "Look"}, {"a", "Alicia"}, {"b", "Bea"}};
namespace vise::game { uint64_t model_hash64(const char* n) { return *n == 'l' ? LOOK : *n == 'a' ? A : B; } }
int wd_sex_of_model(uint64_t) { return g_cc_who == PERSCHAR_JASON ? 2 : 1; }
struct PTag { int skin = 0; };
const PTag* cc_tag(const std::string&) { return nullptr; }
const char* const CC_SKIN[4] = {};
void cc_body_tags(int& sex, int&) { sex = 1; }
int cc_look_now() { return 0; }
void cc_head_pick_end() {}
void ini_set(const char* k, const char* v) { if (!strcmp(k, "head_model")) g_cfg.head_model = strtoull(v, nullptr, 16); }
namespace body_preset {
struct Choice { uint32_t who = 0; uint64_t look = 0, head = 0, body = 0; bool operator==(const Choice&) const = default; };
Choice saved, was_saved;
bool person_of(const Choice& c, PersonRead& r) { return person_load(c.body, r); }  // (nobody of a group here: tests/copy_person.py)
constexpr uint64_t original = ~uint64_t(0);
struct {} transfer;
struct {} gave;
int tries = 0;
bool rewatch = false;
void cancel() {}
int storySex(uint64_t) { return 0; }
bool cross_of(uint64_t) { return false; }
std::string name(uint64_t) { return "Alicia"; }
bool goes_with_body(uint32_t id) { return id != HEAD_SIZE; }
std::vector<std::pair<uint32_t, float>> shape_for(uint64_t, const std::vector<std::pair<uint32_t, float>>& d) { return d; }
""" + fn(bodies, "void select(Choice choice)\n") + cut(bodies, "float size_read(const PersonRead& r)\n", '// "Their height too" switched') + \
    cut(bodies, "int shape_values(uint64_t m, const PersonRead& r, bool head_only, bool off)\n", "// bodysteal: the body controls a Copy -> Body wrote come off") + \
    fn(bodies, "void own_shape(uint64_t m)\n") + (fn(bodies, "void drop()\n") if later else "") + r"""
}
// ---- a whole look on its way (creator.inc), its refusal and the Undo step it leaves
struct CcSnap { body_preset::Choice preset; float size = 0; int zone[3] = {}; std::unordered_map<uint32_t, float> over; std::string walk; uint64_t full = 0; };
CcSnap cc_snap_take() { CcSnap s; s.preset = body_preset::saved, s.size = g_cc_size, s.over = g_cc_over, s.walk = g_walk_pick; std::copy(g_cc_zone, g_cc_zone + 3, s.zone); return s; }
void full_snapshot(CcSnap&) {}
struct { bool on = false; } g_pe;
struct { uint64_t model = 0; } g_ol;
uint64_t g_full_model = 0;
bool ol_on() { return false; }
void live_cancel() {}
void su_prev_back(const char*) {}
void su_surprise_cancel() {}
void ol_stop_replay() {}
struct { struct { void reset() {} } delivery; } g_look_backend;
const std::vector<uint64_t>& cc_people_hashes() { static const std::vector<uint64_t> v{LOOK, A, B}; return v; }
""" + cut(creator, "struct LookClothes {\n", "int dv2_extra_add(") + r"""
void cc_pick_person(int k) { asked_person = k; if (refuse_look) lc_cancel(); }
enum { A_NONE, A_PERSON, A_NEAREST };
struct CcRow { int act = A_NONE, arg = 0; std::string text; };
void live_begin(bool, bool) {}
""" + fn(modes, "void cpy_everything(const CcRow& r)\n") + fn(creator, "void cc_pick_head(int k)\n") + fn(creator, "void cc_head_off()\n") + r"""
void story_request(uint32_t who) { g_story_manual = who; }
void repair() { switch (0) { default:
""" + cut(creator, "    case A_REPAIR_BODY:\n", "    case A_ORIGINAL:").split("\n", 1)[1] + r"""
} }
struct { bool body = false; bool locked(int k) const { return k == 1 && body; } } options;
void surprise() {
""" + line(creator, "    if (!options.locked(1)) body_preset::") + r"""
}
void nearest_put(bool editor) {
""" + line(exact, "    if (editor" + (") body_preset" if later else " && body_preset")) + r"""
}
int failed = 0;
void want(bool right, const char* what) { if (!right) ++failed; printf("%s %s\n", right ? "PASS" : "FAIL", what); }
using Sliders = std::unordered_map<uint32_t, float>;
const Sliders MINE_ONLY{{MINE, .25f}, {HEAD_SIZE, .5f}}, COPIED{{BELLY, .65f}, {WAIST, .4f}, {MINE, .25f}, {HEAD_SIZE, .5f}};
void wears()  // Alicia's body as Copy: Body put it on, and two sliders the player moved (one of them on the head)
{
    lc_cancel(), g_lc = {};
    g_cfg = {}, g_cc_who = PERSCHAR_LUCIA, body_preset::saved = {PERSCHAR_LUCIA, LOOK, 0, A};
    g_cc_over = COPIED, g_cc_size = 1.1f, g_story_manual = 0, options = {}, touched = 0, refuse_look = false, g_walk_pick = "walkstyle 0";
}
void clean(const char* what)
{
    want(!body_preset::saved.body && g_cc_over == MINE_ONLY && g_cc_size == 0 && touched > 0, what);
}
template <class Do> void place(const char* what, Do go)
{
    wears(), go();
    clean((std::string(what) + ": her body goes, and her shape and height with it; the player's own sliders stay").c_str());
""" + (r"""
    wears(), g_cfg.shape_goes_too = false, go();
    want(!body_preset::saved.body && g_cc_over == COPIED && g_cc_size == 1.1f, (std::string(what) + ", shape_goes_too=0: the shape stays, as in 0.42.5").c_str());
""" if later else "") + r"""
    wears(), g_cc_over[BELLY] = .7f, g_cc_size = 1.2f, go();
    want(g_cc_over.size() == 3 && g_cc_over.count(BELLY) && g_cc_over[BELLY] == .7f && g_cc_size == 1.2f, (std::string(what) + ": what the player changed after the copy stays theirs").c_str());
    wears(), body_preset::saved = {}, g_cc_over = MINE_ONLY, g_cc_size = 1.1f, go();
    want(g_cc_over == MINE_ONLY && g_cc_size == 1.1f, (std::string(what) + ": no body copied, nothing goes").c_str());
}
int main()
{
    const CcRow bea{A_PERSON, 2, "Bea"};
    place("Everything", [&] { cpy_everything(bea); });
    want(asked_person == 2, "Everything: the look is asked for");
    place("The nearest person", [] { nearest_put(true); });
    place("Another head on a whole look", [] { cc_pick_head(2); });
    want(g_cfg.head_model == B, "Another head: it is asked for");
    place("That head off again", [] { g_cfg.head_model = B, cc_head_off(); });
    place("Surprise me", [] { surprise(); });
    place("Repair body", [] { repair(); });

    // a whole look that is refused at once, or later, puts everything back; what the player changed meanwhile stays
    wears(), refuse_look = true, cpy_everything(bea);
    want(body_preset::saved.body == A && g_cc_over == COPIED && g_cc_size == 1.1f, "a whole look refused at once: body, shape and height are as before");
    wears(), cpy_everything(bea), lc_cancel();
    want(body_preset::saved.body == A && g_cc_over == COPIED && g_cc_size == 1.1f, "a whole look refused later: body, shape and height are as before");
    wears(), cpy_everything(bea), g_cc_over[WAIST] = -.2f, g_cc_size = 1.f, lc_cancel();
    want(g_cc_over.at(WAIST) == -.2f && g_cc_over.at(BELLY) == .65f && g_cc_size == 1.f, "... but a slider moved meanwhile keeps the new value");
    wears(), cpy_everything(bea), body_preset::saved = {PERSCHAR_LUCIA, LOOK, 0, B}, lc_cancel();
    want(body_preset::saved.body == B && g_cc_over == MINE_ONLY && g_cc_size == 0, "... and with another body on, the old shape does not come back");
    // the nearest person (exact_pick.inc, live_tick: the step, their look, the copied body off): the same as somebody from the list
    const auto nearest = [] { lc_arm(-2), nearest_put(true); };
    wears(), nearest();
    clean("The nearest person, on its way: her body and its shape are off");
    want(g_lc.prior && g_lc.prior->over == COPIED && g_lc.prior->size == 1.1f && g_lc.prior->preset.body == A, "... and the Undo step holds them");
    lc_cancel();
    want(body_preset::saved.body == A && g_cc_over == COPIED && g_cc_size == 1.1f, "The nearest person, not confirmed by the game: body, shape and height are as before");
    wears(), nearest(), nearest();
    want(g_lc.prior && g_lc.prior->over == COPIED && g_lc.prior->size == 1.1f && g_lc.prior->preset.body == A, "The nearest person, pressed twice: the Undo step still holds body, shape and height");
    wears(), nearest(), g_walk_pick = "walkstyle 7", nearest();
    want(g_walk_pick == "walkstyle 7", "... and the walk of the second one stays on");
    wears(), nearest(), g_cc_over[WAIST] = -.2f, lc_cancel();
    want(g_cc_over.at(WAIST) == -.2f && g_cc_over.count(BELLY) && g_cc_over[BELLY] == .65f, "... and a slider moved meanwhile keeps the new value");
    // the look is on: nothing is put back any more, and the step for Undo holds the shape
    wears(), cpy_everything(bea);
    want(g_lc.prior && g_lc.prior->over == COPIED && g_lc.prior->size == 1.1f && g_lc.prior->preset.body == A, "the Undo step holds body, shape and height");
    g_lc = {}, lc_cancel();
    clean("once the look is on, the shape stays off");
    // not for the body: a surprise with the body kept, a repair that was refused
    wears(), options.body = true, surprise();
    want(body_preset::saved.body == A && g_cc_over == COPIED, "Surprise me with the body kept: nothing of it goes");
    return failed != 0;
}
"""
with tempfile.TemporaryDirectory(prefix="modmee-shape-goes-too-") as tmp:
    file = Path(tmp) / "test.cpp"
    file.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-w", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(src), str(file), "-o", tmp + "/test"], check=True)
    subprocess.run([tmp + "/test"], check=True, timeout=60)
print("PASS a copied body comes off with its shape everywhere")
