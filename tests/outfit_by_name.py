"""#51, #113: a person wanted in a certain outfit is asked for by the outfit's name (outfit_by_name).

The call that makes a person takes the outfit as one record of twelve bytes: a name, the set of outfits the name is from, and
a word whose low four bits say how the name is meant. Read in the game, build 1.0.2.1: 4 = the outfit of that name; 2 and 3 =
any one out of the collection of that name; no name at all = the game picks an outfit for the model. Up to 0.42.6 the number
went out with set 0 and the word of a collection. No collection has an outfit's number for its name, so the game refused
everybody asked for in an outfit ("spawn refused: status 7", 15 of 15 in the game test of 24 December 2026): the other people
of a group, the outfits on the page NPC variants, and a saved person whose outfit the game lists.

The production code runs here over a game that keeps to that rule: the call itself and the answer to it (plugin.cpp), the rows
of the People page (group_pick.inc over the made-up people of group_pick.py), and the step of F5's copy that asks for a person
of the page NPC variants (creator.inc). It builds on a tree without the change too and tells there who is refused. That the
game then makes the person asked for can only be seen in the game."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from _street import creator, fn, line, maybe, part, plugin, src

# ---- the people and the player of group_pick.py; its game makes every copy it is asked for, this one reads the call
text = (Path(__file__).parent / "group_pick.py").read_text()
people = {}
exec(compile(text[:text.index("with TemporaryDirectory() as tmp:")], "group_pick.py", "exec"), people)
code = people["code"]
code = code[:code.index("int main(int, char** v) {")]
named = src / "spawn_outfit.inc"
old = part(code, "std::string spawn_ped(uint64_t m, vise::Vec3, float, SpawnTask& t, uint32_t kit = 0) {", "bool in_owner_script(uintptr_t owner)")
assert "game::asked.push_back" in old and code.count(old) == 1

outfit = part(plugin, "struct alignas(16) IdOut {", "struct alignas(16) Zero16 {") + r"""
struct Site { uintptr_t rva; };
extern const Site S_PED_OUTFIT_ID;
constexpr uintptr_t g_base = 0;
""" + fn(plugin, "bool model_outfit_id(uint32_t model_id, uint32_t outfit, IdOut& out)\n{")
game = r"""
// ---- the game's side of the call
namespace maker {
struct Task { uint64_t q[8] = {}; uint64_t model = 0; uint32_t kit = 0; uintptr_t prog = 0; uint32_t key = 0; double at = 0; };
std::vector<std::unique_ptr<Task>> tasks;
std::vector<std::vector<uint64_t>> calls;  // the cells of every call
bool script_known = true;                  // the running script is on the game's list of scripts
constexpr uint32_t NO_OUTFIT = 0xFF030025, BY_NAME = 0xFF030404, ANY_OF = 0xFF0F0403;
uint32_t set_of(uint64_t model) { return 0x5E700000u + static_cast<uint32_t>(model); }
const std::map<std::pair<uint32_t, uint32_t>, uint32_t> collections{{{0x0, 0xC0110001}, 0x11}};  // set, name: one of the outfits in it
bool listed(uint64_t model, uint32_t kit) {
    const auto it = game::lists.find(model);
    return it != game::lists.end() && std::any_of(it->second.begin(), it->second.end(), [&](const auto& o) { return o.first == kit; });
}
uintptr_t outfit_id(IdOut* out, uint32_t id, uint32_t kit) {  // "this outfit of this model", as a record
    *out = {{0, 0, NO_OUTFIT, 0}};
    for (const auto& [model, l] : game::lists)
        if (static_cast<uint32_t>(model) == id && listed(model, kit)) *out = {{kit, set_of(model), BY_NAME, 0}};
    return 0;
}
uint32_t chosen(uint64_t model, uint32_t name, uint32_t set, uint32_t word) {  // the outfit the record means (0: there is none)
    if (!name) return game::lists.at(model).front().first;
    if ((word & 15) == 4) return set == set_of(model) && listed(model, name) ? name : 0;
    if ((word & 14) != 2) return 0;
    const auto it = collections.find({set, name});
    return it == collections.end() ? 0 : it->second;
}
uint64_t make(const std::vector<uint64_t>& c) {
    calls.push_back(c);
    auto t = std::make_unique<Task>();
    t->model = c[0], t->prog = game::script, t->key = game::thread, t->at = g_now;
    t->kit = c.size() == 14 ? chosen(c[0], uint32_t(c[8]), uint32_t(c[8] >> 32), uint32_t(c[9])) : 0;
    t->q[2] = 1ull << 16;
    tasks.push_back(std::move(t));
    return reinterpret_cast<uint64_t>(tasks.back()->q);
}
void go_on(Task& t) {
    if ((t.q[2] >> 16 & 0xFF) >= 5) return;
    if (!t.kit) { t.q[2] = 7ull << 16; return; }  // refused at once
    if (g_now - t.at < game::arrives) return;
    game::peds[++game::serial] = {t.model, 1, t.kit, t.prog, t.key, g_now + game::dresses, true, {}};
    t.q[2] = 5ull << 16, t.q[5] = game::serial, t.q[6] = 1;
}
uintptr_t target(uint32_t strong) { auto& t = *tasks.at(strong - 1); go_on(t); return reinterpret_cast<uintptr_t>(t.q); }
}
const Site S_PED_OUTFIT_ID{reinterpret_cast<uintptr_t>(&maker::outfit_id)};
namespace vise {
struct NativeCall {  // one cell of eight bytes a value, two for a place
    std::vector<uint64_t> in;
    uint64_t out = 0;
    void push_u64(uint64_t v) { in.push_back(v); }
    void push_f32(float v) { uint32_t b; std::memcpy(&b, &v, 4); in.push_back(b); }
    void push_vec3(Vec3 v) { uint32_t b[3]; std::memcpy(b, &v, 12); in.push_back(b[0] | uint64_t(b[1]) << 32); in.push_back(b[2]); }
    uint64_t return_u64() const { return out; }
};
}
namespace nat { constexpr uint64_t CREATE_PED_OUTFIT_VARIANT = 9; }
bool call(uint64_t native, vise::NativeCall& c) {
    if (native != nat::CREATE_PED_OUTFIT_VARIANT || game::refuses) return false;
    if (!game::script) { game::never("a copy was asked for outside a script"); return false; }
    c.out = maker::make(c.in);
    if (!c.in[8]) return true;
    game::asked.push_back({c.in[0], uint32_t(c.in[8])});
    return true;
}
constexpr uint64_t PED_TASK_TYPE_HASH = 1;
uintptr_t g_last_prog = 0;
uint32_t task_token(uint64_t, int& slot) { slot = 0, g_last_prog = game::script; return maker::script_known ? 77 : 0; }
uint32_t cur_script_key(uintptr_t*);
bool readable(uintptr_t p, size_t) { return p != 0; }
bool task_pin(uint64_t holder[4], uintptr_t) { std::memset(holder, 0, 32); holder[0] = maker::tasks.size(); return true; }
void task_unpin(uint64_t holder[4]) { std::memset(holder, 0, 32); }
uintptr_t strong_handle_target(int, uint32_t strong) { return maker::target(strong); }
bool task_read(uintptr_t p, void* out, size_t n) { std::memcpy(out, reinterpret_cast<const void*>(p), n); return true; }
#define safe_read task_read
""" + maybe(plugin, "std::string outfit_cells(uint64_t model, uint32_t kit, uint64_t (&cell)[2]);", "\n") + "\n" + \
    fn(plugin, "std::string spawn_ped(uint64_t model, vise::Vec3 pos, float heading_rad, SpawnTask& t, uint32_t kit=0)\n{") + \
    fn(plugin, "int spawn_poll(SpawnTask& t, vise::NativeHandle& out, double timeout)\n{") + r"""
#undef safe_read
""" + (named.read_text() if named.exists() else "") + "\n"
# (a tree that has the switch: it is on, as in the settings file)
code = code.replace(old, outfit + game).replace("bool group_rows = true,", "bool group_rows = true, outfit_by_name = true, load_without_outfit = true,", 1)
assert "outfit_by_name = true" in code

# ---- the step of F5's copy that asks for a person, as cc_doll_tick has it
ask = part(creator, "        const uint64_t model = d.made_of();\n        const bool variant=", "    if (d.st == CcDoll::Wait) {")
assert "spawn_ped(model,pos,0.f,d.task,kit)" in ask and ask.rstrip().endswith("}")
code += r"""
#define SWITCH(x) set_switch(g_cfg, x)
auto set_switch(auto& c, bool on) -> bool {  // false: a tree without the switch
    if constexpr (requires { c.outfit_by_name; }) { c.outfit_by_name = on; return true; } else return false;
}
namespace second {  // F5's copy for the page NPC variants
struct Doll {
    enum St { Off, Ask, Wait } st = Ask;
    uint64_t model = 0;
    bool want = true;
    double at = 0;
    SpawnTask task;
    uint64_t made_of() const { return model; }
};
using CcDoll = Doll;
struct { bool variant = true; uint64_t model = 0; uint32_t worn_kit = 0; } g_npc;
namespace variants {
struct { std::string why; bool bare = false; bool loading() const { return true; } } ui;
bool available() { return true; }
bool outfit_ready(uint64_t, uint32_t) { return true; }
void fail(std::string why) { ui.why = std::move(why); }
bool outfit_unknown(uint64_t, uint32_t) { return false; }  // nobody saved is asked for here a second time: load_without_outfit.py
bool ask_without(Doll&, const std::string&) { return false; }
}
bool prog_frequent() { return true; }
namespace script_moves {  // which of the game's scripts asks for the copy: script_moves.py
bool may_ask() { return prog_frequent(); }
std::string asked_from() { return {}; }
}
void step(Doll& d) {
    const vise::Vec3 pos{1, 2, 3};
    {
""" + ask + r"""
}
}
const std::vector<uint64_t>& last() { return maker::calls.back(); }
std::string ask_for(uint64_t model, uint32_t kit, SpawnTask& t) {
    std::string why;
    in_script(EDITOR, 7, [&] { why = spawn_ped(model, {1, 2, 3}, .5f, t, kit); });
    return why;
}
H answer(SpawnTask& t) {  // until the game has answered: the person made, or nobody
    H h{};
    int r = 0;
    for (int i = 0; i < 120 && !r; ++i) { g_now += 1 / 60.0; in_script(EDITOR, 7, [&] { r = spawn_poll(t, h, 15.0); }); }
    return r > 0 ? h : H{};
}
std::string hex(uint64_t v) { char b[24]; snprintf(b, sizeof b, "%llx", (unsigned long long)v); return b; }

void the_call() {
    fresh(PERSCHAR_LUCIA);
    SpawnTask t;
    check(ask_for(BAR, 0, t).empty(), "a person in any outfit is asked for");
    const auto plain = last();
    check(plain.size() == 14 && plain[8] == 0 && plain[9] == 0xFF0F0403, "as ever: no name, so the game picks the outfit (" + hex(plain[8]) + " " + hex(plain[9]) + ")");
    H h = answer(t);
    check(exists(h) && equipped_outfit(h) == 0x11, "and that person is made");

    for (const uint32_t kit : {0x11u, 0x12u, 0x17u, 0x18u}) {
        const std::string w = "outfit " + hex(kit) + ": ";
        check(ask_for(BAR, kit, t).empty(), w + "the person is asked for");
        const auto c = last();
        check(uint32_t(c[8]) == kit && c[8] >> 32 == maker::set_of(BAR) && c[9] == maker::BY_NAME,
              w + "the call names the outfit: its number, the model's own set, and that it is meant by name (" + hex(c[8]) + " " + hex(c[9]) + ")");
        bool rest = c.size() == plain.size();
        for (size_t i = 0; rest && i < c.size(); ++i) rest = i == 8 || i == 9 || c[i] == plain[i];
        check(rest, w + "nothing else of the call is different");
        h = answer(t);
        check(exists(h) && entity_model(h) == BAR && equipped_outfit(h) == kit, w + "the game makes that person");
    }
}
#ifdef NAMED
void what_is_not_asked() {
    fresh(PERSCHAR_LUCIA);
    SpawnTask t;
    const auto none = [&](uint64_t model, uint32_t kit, const std::string& w) {
        const size_t calls = maker::calls.size();
        const std::string why = ask_for(model, kit, t);
        check(!why.empty() && !why.starts_with("no ped task token") && maker::calls.size() == calls && !t.active, w + ": nothing is asked of the game, and there is a reason (" + why + ")");
    };
    none(BAR, 0x99, "an outfit the model does not have");
    none(DINER, 0x11, "an outfit of another model");
    unknown_model = BAR;
    none(BAR, 0x12, "a model this game does not know");
    unknown_model = 0;
    g_wear_ok = false;
    none(BAR, 0x12, "the game's code is not the one that was read");
    g_wear_ok = true;
    maker::script_known = false;
    check(ask_for(BAR, 0x12, t).starts_with("no ped task token"), "outside a known script it is asked again later, as before");
    maker::script_known = true;
    check(ask_for(BAR, 0x12, t).empty(), "and all of it back: the person is asked for");
    answer(t);
    log_text.clear();
    ask_for(BAR, 0x17, t);
    answer(t);
    check(log_text.find("outfit 00000017 of set 5e7000a1") != std::string::npos, "the log says which outfit of which set was asked for (" + log_text + ")");
}
void the_old_way() {
    fresh(PERSCHAR_LUCIA);
    SWITCH(false);
    SpawnTask t;
    check(ask_for(BAR, 0x12, t).empty() && last()[8] == 0x12 && last()[9] == 0xFF0F0403, "outfit_by_name=0: the call is the one of 0.42.6 (" + hex(last()[8]) + " " + hex(last()[9]) + ")");
    check(!exists(answer(t)), "and the game refuses it");
    SWITCH(true);
}
#endif
void the_group() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = name_of(who);
        fresh(who);
        press("Known A");
        run(1);
        log_text.clear();
        check(press(NEXT) && until([] { return in_sight() == 0x12; }, 5), w + "Next: the second person of the group stands there (F5 says: " + words() + ")");
        check(log_text.find("spawn refused") == std::string::npos, w + "the game refuses nobody");
        check(show(0x17) && show(0x18), w + "and the next ones, the check left the others out (F5 says: " + words() + ")");
        check(press(BACK) && until([] { return in_sight() == 0x17; }, 5), w + "Previous: back to the one before");
        check(press(PUT), w + "Put this one on");
        run(1.5);
        check(kit_of(worn()) == 0x17, w + "puts on the one in sight");
        check(until([] { return alone(); }, 5), w + "and nothing of the group is left in the world");
    }
}
void the_second_place() {
    fresh(PERSCHAR_LUCIA);
    for (const uint32_t kit : {0x12u, 0x18u}) {
        const std::string w = "NPC variants, outfit " + hex(kit) + ": ";
        second::Doll d;
        d.model = second::g_npc.model = BAR, second::g_npc.worn_kit = kit, d.at = g_now;
        second::variants::ui.why.clear();
        in_script(EDITOR, 7, [&] { second::step(d); });
        check(d.st == second::Doll::Wait, w + "F5's copy is asked for (" + second::variants::ui.why + ")");
        const H h = answer(d.task);
        check(exists(h) && equipped_outfit(h) == kit, w + "the game makes this person");
    }
#ifdef NAMED
    second::Doll d;
    d.model = second::g_npc.model = BAR, second::g_npc.worn_kit = 0x99, d.at = g_now;
    in_script(EDITOR, 7, [&] { second::step(d); });
    check(d.st == second::Doll::Off && !d.want && !second::variants::ui.why.empty(), "an outfit the game does not list ends with words, not with a wait (" + second::variants::ui.why + ")");
    second::Doll any;  // no outfit named: the way of 0.42.6
    any.model = second::g_npc.model = BAR, second::g_npc.worn_kit = 0, any.at = g_now;
    in_script(EDITOR, 7, [&] { second::step(any); });
    check(any.st == second::Doll::Wait && last()[8] == 0 && last()[9] == 0xFF0F0403 && exists(answer(any.task)), "a person without an outfit number is asked for as before");
#endif
}
int main(int, char** v) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    g_dir = v[1];
    busy_at_once = true;
    cast();
    the_call();
#ifdef NAMED
    what_is_not_asked();
    the_old_way();
#endif
    the_second_place();
#ifdef GROUP
    the_group();
#endif
    for (const std::string& s : game::wrong) check(false, "never: " + s);
    std::printf("%d checks passed, %d failed\n", passed, failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "data").mkdir()
    (t / "outfit.cpp").write_text(("#define NAMED 1\n" if named.exists() else "") + code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security",
                    "-I", str(src), str(t / "outfit.cpp"), "-o", str(t / "outfit")], check=True)
    subprocess.run([str(t / "outfit"), str(t / "data")], check=True, timeout=60)
print("PASS a person in a certain outfit: asked for by the outfit's name, for the people of a group and on the page NPC variants")
