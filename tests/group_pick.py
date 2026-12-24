"""#51: the other people of one group (group_people): looked at in F5 one after another, put on as they were seen, kept.

A model of the People list is often many people. "Next person of this group" and "Previous one" show them as a copy, each
one only after the adult check, and "Put this one on" puts on exactly the one in sight.

The production code runs here over a made-up game (tests/_street.py): group_pick.inc, group_pick_menu.inc, the read of a
copy (npc_variants.inc), the records with their adult check (plugin.cpp), the press on a person (copy_modes.inc), the saves,
the list and the loads of saved characters (creator.inc). The group has eight people: four adults, one with a head that is
on no list, one whose age cannot be read, one the check gets no answer about, one with a piece from a child's wardrobe.
The file builds on a tree without the change too and then tells what is missing there. That the game makes the person asked
for, and the same one again, can only be seen in the game."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from _street import base, creator, fn, group, line, maybe, plugin, src

# the file Lucia's look is kept in, from the mod (the made-up people have fewer pieces than anybody in the game)
load = fn(plugin, "bool look_load()\n{")
assert load.count("v.size() < 10") == 1
cut = "constexpr uint32_t SRC_HEAD_ITEM_DEFAULT = 1;\nuint32_t g_src_head = 0;\nfloat g_src_frame = 0;\n" + line(plugin, "bool src_default()") + \
    fn(plugin, "std::filesystem::path src_file(const wchar_t* kind)\n{") + fn(plugin, "void src_head_from(const std::vector<Item>& v)\n{") + \
    line(plugin, "std::filesystem::path look_file()") + fn(plugin, "void look_save()\n{") + load.replace("v.size() < 10", "v.size() < 3")
# the lines of the nearest person's path (live_tick) that decide whose look is kept, in their order
path = fn((src / "exact_pick.inc").read_text(), "void live_tick()\n{")
keeps = "".join(row + "\n" for row in path.split("\n") if any(w in row for w in ("look_save();", "group_own(", "person_save(read);")))
assert keeps.count("person_save(read);") == 1 and keeps.count("look_save();") in (1, 2), keeps
# the lines of an Undo step that say who is worn and who stands for the group (cc_snap_put)
who_at_step = line(creator, "    const bool another = save && s.group_ok") + \
    maybe(creator, "    if (s.look_ok && s.look >= -1 &&", "    } else if (marks_was") + "    }\n"
code = ("#define GROUP 1\n" if group else "") + base + r"""
// ---- the group and the made-up game
int failed = 0, passed = 0;
void check(bool ok, const std::string& what) {
    if (!ok) std::printf("  FAILED: %s\n", what.c_str());
    ok ? ++passed : ++failed;
}
constexpr uint64_t BAR = 0xA1;    // "Known A" on the list
constexpr uint64_t DINER = 0xB1;  // "Known B": twelve people, none of them can be confirmed
const H DOLL{2, 1};               // F5's own copy
constexpr uintptr_t EDITOR = 0x100, OTHER = 0x200;
std::vector<std::pair<uintptr_t, uint32_t>> threads;  // the script threads that run the mod, in the order of one frame
std::set<uint32_t> adults;
double dark = 0;  // how long nobody at all was in sight
void cast() {
    auto& c = game::cast;
    const auto one = [&](uint32_t kit, uint32_t head, std::vector<Item> more = {}) -> game::Person& {
        game::Person& p = c[{BAR, kit}];
        p.outfit = {{head, kit}, {0x20, kit}, {0x30, kit}, {0x40, kit}};
        p.looks = {{0x50, kit}};
        p.outfit.insert(p.outfit.end(), more.begin(), more.end());
        game::lists[BAR].emplace_back(kit, true);
        return p;
    };
    one(0x11, 1), one(0x12, 2);
    one(0x13, 9);                     // a head that is on no list
    one(0x14, 1).stature = 0;         // the age cannot be read
    one(0x15, 2).mute = true;         // the check gets no answer
    one(0x16, 3, {{0xf0, 1}});        // a piece from a child's wardrobe
    one(0x17, 3), one(0x18, 4);
    adults = {0x11, 0x12, 0x17, 0x18};
    for (uint32_t kit = 0x31; kit < 0x3D; ++kit) {
        c[{DINER, kit}].outfit = {{9, kit}, {0x20, kit}, {0x30, kit}};
        game::lists[DINER].emplace_back(kit, true);
    }
}
PersonRead as_read(uint64_t model, uint32_t kit) {  // the read of that person, as the mod makes it
    const game::Person& p = game::cast.at({model, kit});
    PersonRead r;
    r.model = model, r.stature = p.stature, r.frame = p.frame, r.kit = kit, r.sure = true;
    r.items = p.looks;
    r.items.insert(r.items.end(), p.outfit.begin(), p.outfit.end());
    for (int i = 1; i <= p.shape; ++i) r.dofs.emplace_back(i, .01f * float((kit + i) % 50));
    return r;
}
uint32_t kit_of(const List& items) { return items.empty() ? 0 : items.back().v == 1 ? 0x16 : items.back().v; }
const List& worn() { return cc_other() ? g_ol.items : g_src_items; }
""" + cut + r"""
// the look on its way: Lucia's from the file it is kept in or from the record (the steps of Stage::WaitModel), Jason's by
// his look machine
double due = 0;
uint32_t not_taken = 0;  // the game does not take the pieces of this one
struct { uint64_t model = 0; List items; std::string label; OlState st = OlState::Off; } he_wore;
void look_tick() {
    if (cc_other()) {
        if (asked.kind == 2) {
            he_wore = {g_ol.model, g_ol.items, g_ol.label, g_ol.st};
            g_ol.st = OlState::Find, g_ol.model = asked.model, g_ol.label = asked.label, due = g_now + .4;
            asked = {};
        } else if (ol_busy() && g_now >= due) {
            PersonRead r;
            std::string why;
            if (person_load(g_ol.model, r, &why)) g_ol.items = r.items, g_ol.st = OlState::On;
            else { group_back(); g_ol.model = he_wore.model, g_ol.items = he_wore.items, g_ol.label = he_wore.label, g_ol.st = he_wore.st; g_cc_note = "Not put on: " + why + "."; }
        }
        return;
    }
    if (g_who_played == PERSCHAR_JASON) return;
    lucia_request();
    if (!ini.empty()) {
        const bool was = g_cfg.enabled;
        const uint64_t before = g_cfg.src_model;
        const auto set = ini;
        ini.clear();
        for (const auto& [k, v] : set) {
            if (k == "enabled") g_cfg.enabled = v == "1";
            if (k == "source_model") g_cfg.src_model = strtoull(v.c_str(), nullptr, 16);
            if (!g_cfg.src_model) g_cfg.src_model = DEFAULT_SOURCE_MODEL;
            if (k == "source_kit") g_cfg.src_kit = strtoul(v.c_str(), nullptr, 16);
            if (k == "head_model") g_cfg.head_model = strtoull(v.c_str(), nullptr, 16);
        }
        if (!g_cfg.enabled) { g_src_items.clear(); g_src_active = 0; g_src_force = false; g_stage = Stage::Ready; return; }
        if (g_src_force || !was || before != g_cfg.src_model) {
            if (g_stage == Stage::Ready) g_src_back = was ? SrcBack{g_src_active, g_head_active, g_src_kit} : SrcBack{};
            g_stage = Stage::WaitModel, due = g_now + .4;
        }
    }
    if (g_stage != Stage::WaitModel || g_now < due) return;
    PersonRead r;
    std::string why;
    g_stage = Stage::Ready;
    g_src_force = false;
    bool have = look_load();
#ifdef GROUP
    const bool chosen = group_read_of(g_cfg.src_model) != 0;
#else
    const bool chosen = false;
#endif
    if (!have && (!src_default() || head_on() || chosen) && person_load(g_cfg.src_model, r, &why)) g_src_items = r.items, look_save(), have = true;
    if (!have && why.empty() && src_default() && game::cast.count({g_cfg.src_model, 0x11u}))  // the built-in person has no record: a copy of hers is read (Stage::BuildSrc)
        g_src_items = as_read(g_cfg.src_model, 0x11).items, look_save(), have = true;
    if (have && kit_of(g_src_items) == not_taken) have = false, g_src_items.clear(), why = "the game did not take every piece";
    if (have) g_src_active = g_cfg.src_model, g_src_kit = kit_of(g_src_items);
    else become_fail(why.empty() ? "no record" : why.c_str());
}
void watch() {
    int people = 0;
    for (const auto& [lo, p] : game::peds) {
        if (lo == DOLL.lo || lo == g_doll.h.lo || lo == beside.lo || !game::seen(p)) continue;
        ++people;
        if (p.model != BAR || !adults.count(p.kit)) game::never("somebody the check did not confirm was in sight");
        if (!game::person(p)) game::never("a copy was in sight before it was dressed");
    }
    const bool own = exists(g_doll.h) && cc_seen(g_doll.h);
    if (people > 1) game::never("two people of the group were in sight at once");
    if (people && own && g_cc.open) game::never("F5's own copy and somebody else were in sight at once");
    dark = people || own || !exists(g_doll.h) ? 0 : dark + 1 / 60.0;
    if (dark > .2 && g_cc.open) game::never("nobody was in sight");
}
void in_script(uintptr_t script, uint32_t thread, auto what) {
    game::script = script, game::thread = thread;
    what();
    game::script = 0, game::thread = 0;
}
void frame() {
    g_now += 1 / 60.0;
    game::come();
    for (const auto [script, thread] : threads)
        in_script(script, thread, [] { group_switch(); look_tick(); group_pick::tick(); orphan_tick(); });
    watch();
    g_disk.work();
}
void run(double seconds) { for (int i = 0; i < seconds * 60; ++i) frame(); }
bool until(auto what, double seconds) {
    for (int i = 0; i < seconds * 60; ++i) { if (what()) return true; frame(); }
    return what();
}
// ---- the player
bool row(const std::string& text, CcRow* out = nullptr) {
    for (const CcRow& r : people_page().rows) if (r.text == text) { if (out) *out = r; return true; }
    return false;
}
bool press(const std::string& text) {
    CcRow r;
    if (!row(text, &r)) return false;
    in_script(OTHER, 9, [&] { cc_press(r, -1); });
    return true;
}
std::string words() { std::string s; for (const CcRow& r : people_page().rows) if (r.kind == 4) s += r.text; return s; }  // the line under the rows
bool line_says(const char* what) { return words().find(what) != std::string::npos; }
bool says(const std::string& what) { return g_cc_note.find(what) != std::string::npos; }
uint32_t in_sight() {  // the outfit number of the person who stands there now (0: F5's own copy)
    for (const auto& [lo, p] : game::peds) if (lo != DOLL.lo && lo != beside.lo && game::seen(p)) return p.kit;
    return 0;
}
bool alone() {  // nothing of the group is left in the world, and F5's own copy is in sight
    for (const auto& [lo, p] : game::peds) if (lo != DOLL.lo && lo != beside.lo) return false;
    return !exists(DOLL) || cc_seen(DOLL);
}
const char* const NEXT = "Next person of this group";
const char* const BACK = "Previous one";
const char* const PUT = "Put this one on";
bool show(uint32_t kit, const char* way = NEXT) {  // pressed until that person stands there
    for (int i = 0; i < 9 && in_sight() != kit; ++i) {
        const uint32_t was = in_sight();
        if (!press(way) || !until([&] { return in_sight() && in_sight() != was; }, 60)) return false;
    }
    return in_sight() == kit;
}
void fresh(uint32_t who, uint32_t own_record = 0x11) {
#ifdef GROUP
    in_script(EDITOR, 7, [] { group_pick::stop("test"); });
    group_pick::g_refused.clear();
    group_pick::g_stray.clear();
    group_pick::g_hidden = {};
    group_pick::page = {};
    g_group_read.clear();
    g_group_was.clear();
    g_group_was_on = g_group_dirty = g_group_press = false;
    g_group_once = {};
    g_disk.slow = g_disk.gone = false;
    g_disk.work();
    g_group_write = {};
#endif
    for (const wchar_t* d : {L"modmee_saved", L"modmee_people"}) { fs::remove_all(g_dir / d); fs::create_directories(g_dir / d); }
    not_taken = 0, DEFAULT_SOURCE_MODEL = 0x77;
    for (const char* f : {"modmee_src_look.txt", "modmee_src_look_00000000000000a1.txt", "modmee_src_look_00000000000000b1.txt"}) fs::remove(g_dir / f);
    g_cc_who = g_who_played = who;
    g_cfg.enabled = false, g_cfg.src_model = g_cfg.head_model = 0, g_cfg.src_kit = 0, g_cfg.copy_mode = 0, g_cfg.group_people = true;
    g_src_items.clear(), g_ol = {}, g_src_active = 0, g_src_back = {}, g_src_force = false, g_stage = Stage::Ready;
    g_bc_want.store(-1), asked = {}, ini.clear(), g_full_model = 0, body_preset::saved = {}, g_wear.face = {};
    copied.clear(), g_cc_undo.clear(), g_cc_redo.clear(), g_cc_note.clear(), body_refused = false, face_preview = false;
    game::peds.clear(), game::late.clear(), orphans.clear(), holds.clear(), game::asked.clear(), beside = {};
    game::arrives = .4, game::dresses = .3, game::streaming = 0, game::refuses = false, game::instead = 0;
    game::peds[DOLL.lo] = {0x77, 1, 1, EDITOR, 7, 0, false, {}};
    g_doll = {CcDoll::On, DOLL, EDITOR, DOLL.lo * 0x1000, 0, 0, false, true, who, who};
    g_cc = {P_PEOPLE, 0, true, false};
    g_load_now = g_load_screen = false;
    threads = {{EDITOR, 7}, {OTHER, 9}, {EDITOR, 8}, {EDITOR, 7}};
    g_near_skip.clear();
    person_save(as_read(BAR, own_record));
    run(1.2);
}
std::string bytes(const fs::path& p) { return text(p); }
fs::path file_of(uint32_t kit) {  // the file a chosen person of the group gets
    char b[64];
    snprintf(b, sizeof b, "modmee_street_%016llx_%08x.txt", (unsigned long long)BAR, street_read(as_read(BAR, kit)));
    return g_dir / "modmee_people" / b;
}
void write_person(const fs::path& p, const PersonRead& r) {
    std::ofstream f(p);
    char b[80];
    snprintf(b, sizeof b, "person %016llx %.6f %.6f\nkit %08x\n", (unsigned long long)r.model, r.stature, r.frame, r.kit);
    f << b;
    for (const Item& i : r.items) { snprintf(b, sizeof b, "item %08x %08x\n", i.h, i.v); f << b; }
    f << "sure 1\n";
}
void place(int n, const std::string& rows) { std::ofstream(cc_slot_file(n)) << "# Modmee profile 2\n" << rows << "size 1.0000\n# End Modmee profile 2\n"; cc_slots_scan(); }
std::string line_for(uint32_t kit) {
    char b[64];
    snprintf(b, sizeof b, "groupread %016llx %08x\n", (unsigned long long)BAR, street_read(as_read(BAR, kit)));
    return b;
}
void load(int n) { in_script(OTHER, 9, [&] { cc_slot_load(n); }); run(1); }
#ifdef GROUP
void undo() {
    const Snap s = g_cc_undo.back();
    g_cc_undo.pop_back();
    const bool save = true;
""" + who_at_step + r"""
    body_preset::saved = s.body;
    run(1);
}
#endif
std::string name_of(uint32_t who) { return who == PERSCHAR_LUCIA ? "Lucia: " : "Jason: "; }

// A saved character that was made of a person of the group, on any tree: its line is the only thing that tells which one.
void saved_places() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = name_of(who);
        fresh(who);
        write_person(file_of(0x17), as_read(BAR, 0x17));
        place(1, "look known_a\n" + line_for(0x17));
        load(1);
        check(kit_of(worn()) == 0x17, w + "a saved character brings back the person of the group it was made of, not the one the list entry stands for");
        place(2, "look known_a\n");
        load(2);
        check(kit_of(worn()) == 0x11, w + "a place without such a line means the entry's own person, as before");
    }
}
#ifdef GROUP
void looked_at_and_put_on() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = name_of(who);
        fresh(who);
        const std::string record = bytes(person_file(BAR));
        check(!row(NEXT), w + "nobody chosen yet: the page has no new row");
        check(press("Known A"), w + "the entry is pressed");
        run(1);
        check(kit_of(worn()) == 0x11 && game::asked.empty(), w + "and puts on the person it always stood for");
        CcRow next;
        check(row(NEXT, &next) && next.value == "1 of 8" && row(BACK) && !row(PUT), w + "Next and Previous stand under it (" + next.value + ")");
        const auto rows = people_page().rows;
        check(rows.size() == g_people.size() + 2 && rows[1].text == NEXT, w + "under that entry only, and the others are as they were");

        check(press(NEXT) && in_sight() == 0 && cc_seen(DOLL), w + "Next: F5's own copy stays until somebody is ready");
        check(line_says("Getting number 2 of 8 ready"), w + "F5 says who is on the way (" + words() + ")");
        check(until([] { return in_sight() == 0x12; }, 5), w + "the second person stands there");
        check(!cc_seen(DOLL) && line_says("Number 2 of 8 is shown. Nothing is put on yet."), w + "in the place of F5's own copy, and F5 says so (" + words() + ")");
        check(kit_of(worn()) == 0x11 && g_group_read.empty(), w + "nothing is put on by looking");
        CcRow put;
        check(row(PUT, &put) && !put.on && put.value == CPY_WHAT[CPY_ALL], w + "so Put this one on does not carry the mark of what is on now (" + put.value + ")");
        check(group_pick::shown_ptr() && g_editor_peds.count(group_pick::shown_ptr()), w + "the view goes around them, and they never count as a person of the world");

        // The next four are: a head on no list, an age that cannot be read, no answer, a child's piece.
        check(press(NEXT), w + "Next again");
        check(until([] { return in_sight() == 0x17; }, 40), w + "four people nobody can confirm are passed over");
        check(line_says("3 were left out: Modmee could not confirm them as adults."), w + "F5 says how many the check refused (" + words() + ")");
        check(line_says("Number 7 of 8 is shown."), w + "and who is there now");
        for (const uint32_t kit : {0x13u, 0x14u, 0x16u}) check(group_pick::g_refused.count({BAR, kit}), w + "refused for good until the game starts again");
        check(!group_pick::g_refused.count({BAR, 0x15}), w + "the one without an answer may be asked for again");
        game::asked.clear();
        check(show(0x12, BACK), w + "Previous goes back over them");
        check(std::none_of(game::asked.begin(), game::asked.end(), [](auto a) { return a.second == 0x13 || a.second == 0x14 || a.second == 0x16; }),
              w + "and does not ask for a refused one a second time");
        check(show(0x17), w + "and Next forward again");

        check(press(PUT), w + "Put this one on");
        run(1.5);
        check(kit_of(worn()) == 0x17, w + "exactly the person who stood there is put on");
        check(alone(), w + "the copy is gone and F5's own is in sight");
        check(worn() == as_read(BAR, 0x17).items, w + "with the pieces that were read from the copy, all of them");
        check(bytes(person_file(BAR)) == record, w + "the record the list entry stands for is as it was, byte for byte");
        check(fs::exists(file_of(0x17)) && fs::exists(group_list()), w + "the person has a file of their own, and the choice is kept");
        check(row(NEXT, &next) && next.value == "7 of 8", w + "the row counts on from them (" + next.value + ")");

        cc_slot_new();
        check(text(cc_slot_file(1)).find("look known_a\n") != std::string::npos && text(cc_slot_file(1)).find(line_for(0x17)) != std::string::npos,
              w + "Save here keeps the entry's name and which person of the group it is");
        press("Known A");
        run(1);
        check(kit_of(worn()) == 0x11 && !group_read_of(BAR), w + "the entry itself still means the person it always stood for");
        undo();
        check(kit_of(worn()) == 0x17 && group_read_of(BAR), w + "Undo brings the other one back");
        press("Known A");
        run(1);
        load(1);
        check(kit_of(worn()) == 0x17 && !says("unavailable") && !says("Somebody else"), w + "the saved character brings back exactly them (" + g_cc_note + ")");
        undo();
        check(kit_of(worn()) == 0x11, w + "and Undo the one of before the load");
        load(1);

        // The game is started again.
        run(2);
        const uint32_t read = group_read_of(BAR);
        g_group_read.clear();
        group_list_read();
        PersonRead r;
        check(read && group_read_of(BAR) == read && group_kit_of(BAR) == 0x17 && person_load(BAR, r) && r.kit == 0x17, w + "after a start of the game the same person stands for the look");
        const auto kits = group_kits_of(BAR);
        check(!kits.empty() && kits.front() == 0x17, w + "and their outfit is kept in memory with the model");
    }
}
// The other Copy choices: a part of the one in sight, and of nobody else.
void parts() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON})
        for (int mode = CPY_CLOTHES; mode < CPY_N; ++mode) {
            const std::string w = name_of(who) + CPY_WHAT[mode] + ": ";
            fresh(who);
            g_cfg.copy_mode = mode;
            press("Known A");
            check(copied[mode].kit == 0x11, w + "the entry gives the part of the person it always stood for");
            check(show(0x18, BACK), w + "somebody else is in sight");
            check(copied[mode].kit == 0x11, w + "looking copies nothing");
            const size_t steps = g_cc_undo.size();
            check(press(PUT), w + "put on");
            check(copied[mode].kit == 0x18 && copied[mode].items == as_read(BAR, 0x18).items, w + "the part is the one of the person in sight");
            check(g_cc_undo.size() == steps + 1, w + "one Undo step");
            run(1);
            check(alone(), w + "and the copy is gone");
            const bool stays = mode == CPY_BODY || mode == CPY_HEAD;
            check((group_read_of(BAR) != 0) == stays, w + (stays ? "the body and the head are put on again from the record, so the person stays chosen" : "copied once: nobody stays chosen"));
            if (mode == CPY_BODY) check(body_preset::saved.body == BAR && body_preset::saved.read == group_read_of(BAR), w + "the body knows whose it is");
            press("Known A");
            check(copied[mode].kit == 0x11 && !group_read_of(BAR), w + "the entry means its own person again");
        }
    // One person of a group at a time for the look, the body and the head: refused in words, nothing changes.
    fresh(PERSCHAR_JASON);
    check(show(0x12) || (press("Known A"), run(1), show(0x12)), "somebody of the group for a whole look");
    press(PUT);
    run(1.5);
    check(kit_of(g_ol.items) == 0x12, "is put on");
    g_cfg.copy_mode = CPY_BODY;
    check(show(0x17), "the body of another one");
    const auto before = g_group_read;
    press(PUT);
    check(says("wears the whole look of another person of this group") && copied.empty() && g_group_read == before, "is refused with the reason (" + g_cc_note + ")");
    check(in_sight() == 0x17, "and the one in sight stays there");
    body_refused = true;
    g_cfg.copy_mode = CPY_BODY;
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_BODY;
    press("Known A");
    show(0x12);
    body_refused = true;
    press(PUT);
    check(!group_read_of(BAR) && in_sight() == 0x12 && says("cannot be used"), "a body that is refused after all: nobody is chosen, the reason stands there");
}
// "Their body too" under Copy > Head: both parts are replaced, so one of a group goes on after another with nothing taken off before.
void head_and_body() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = name_of(who) + "head and body: ";
        fresh(who);
        g_cfg.copy_mode = CPY_HEAD, g_cfg.copy_head_body = true;
        press("Known A");
        check(copied[CPY_BODY].kit == 0x11 && copied[CPY_HEAD].kit == 0x11, w + "the entry gives both parts of its own person");
        for (const uint32_t kit : {0x12u, 0x17u}) {
            check(show(kit), w + "the next one of the group is in sight");
            const size_t steps = g_cc_undo.size();
            press(PUT);
            check(copied[CPY_BODY].kit == kit && copied[CPY_HEAD].kit == kit && g_cc_undo.size() == steps + 1, w + "both parts are theirs, one Undo step (" + g_cc_note + ")");
            check(group_kit_of(BAR) == kit && body_preset::saved.read == group_read_of(BAR), w + "and they stand for the group");
            run(1);
        }
        check(show(0x12), w + "another one again");
        const auto before = g_group_read;
        g_cfg.copy_head_body = false;
        press(PUT);
        check(says("wears the body of another person of this group") && copied[CPY_HEAD].kit == 0x17 && g_group_read == before, w + "the head alone is still refused: the body in use is somebody else's (" + g_cc_note + ")");
        g_cfg.copy_head_body = true, body_refused = true;
        press(PUT);
        check(says("cannot be used") && copied[CPY_HEAD].kit == 0x17 && group_kit_of(BAR) == 0x17, w + "a body that is refused: the person of before stays (" + g_cc_note + ")");
        g_cfg.copy_head_body = body_refused = false;
        press("Known A");
        check(says("wears the body of another person of this group"), w + "the entry's head alone is refused as well");
        g_cfg.copy_head_body = true;
        press("Known A");
        check(copied[CPY_BODY].kit == 0x11 && copied[CPY_HEAD].kit == 0x11 && !group_read_of(BAR), w + "with their body too the entry means its own person again");
        g_cfg.copy_head_body = false;
    }
}
// The nearest person is somebody of that model: from then on the model's record counts, as in 0.42.5.
void nearest() {
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_BODY;
    press("Known A");
    show(0x17);
    press(PUT);
    run(1);
    check(group_read_of(BAR) != 0, "a body of somebody of the group");
    game::peds[0x900] = {BAR, 1, 0x12, OTHER, 9, 0, false, {}};
    beside = {0x900, 1};
    CcRow r;
    r.act = A_NEAREST;
    in_script(OTHER, 9, [&] { cc_press(r, -1); });
    check(kit_of(copied[CPY_BODY].items) == 0x12 && !group_read_of(BAR), "The nearest person gives their own body, not the one chosen before");
    check(exists(beside) && cc_seen(beside), "and nothing happens to them");
}
// Whatever ends it, in the middle of whatever it does: the copies go, F5's own is in sight, nothing is held.
void endings() {
    const std::pair<const char*, void (*)()> ways[] = {
        {"Esc", [] { group_pick::esc(); }},
        {"F5 closed", [] { g_cc.open = false; g_doll.want = false; }},
        {"another page", [] { g_cc.page = P_SAVED; }},
        {"the character changed", [] { g_cc_who = PERSCHAR_JASON; }},
        {"the game loads", [] { g_load_now = true; }},
        {"the game loaded", [] { ++g_load_over_gen; }},
        {"F5's own copy left", [] { game::peds.erase(DOLL.lo); g_doll = {}; }},
        {"F5's own copy was made again", [] { game::peds.erase(DOLL.lo); game::peds[0x3] = {0x77, 1, 1, EDITOR, 7, 0, false, {}}; g_doll.h = {3, 1}; g_doll.ptr = 0x3000; }},
        {"the switch", [] { g_cfg.group_people = false; }},
        {"another person", [] { CcRow r; r.act = A_PERSON; r.arg = 1; cc_press(r, -1); }},
        {"Undo", [] { g_cc_undo.push_back({}); }},
        {"pictures are taken", [] { taking_pictures = true; }},
        {"a second group", [] { group_pick::look(1, 1); group_pick::esc(); }},
    };
    int runs = 0;
    for (const auto& [name, end] : ways)
        for (const double after : {.05, .3, .5, .75, 1.0, 2.0, 2.6}) {  // before the request, on its way, there and not dressed, read, in sight, the next one on its way
            fresh(PERSCHAR_LUCIA);
            press("Known A");
            run(1);
            press(NEXT);
            run(std::min(after, 2.0));
            if (after > 2) press(NEXT), run(after - 2);
            in_script(OTHER, 9, end);
            run(4);
            bool left = false;
            for (const auto& [lo, p] : game::peds) left = left || p.model == BAR;
            for (const auto& [k, at] : holds) left = left || k.second > 0x11;
            const bool visible = !g_doll.h.valid() || cc_seen(g_doll.h);
            check(!left && visible && group_pick::g.step == group_pick::Step::Off && !getenv("MODMEE_GROUP_LIVE"),
                  std::string(name) + " after " + std::to_string(after).substr(0, 4) + " s: the copies are gone, nothing is held in memory and F5's own copy is in sight");
            taking_pictures = false;
            game::peds.erase(3);
            ++runs;
        }
    // The script thread that made the copy does not run the mod any more: F5's own copy comes back all the same.
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    check(show(0x12), "somebody is in sight");
    const uint32_t key = group_pick::g_hidden.key;
    std::erase_if(threads, [&](auto t) { return t.second == key; });
    check(threads.size() > 1 && until([] { return cc_seen(DOLL); }, 6), "the script thread stops: F5's own copy is in sight again");
    run(2);
    check(alone(), "and the copy goes");
    // The mod is taken out of the game while somebody is in sight, or loaded anew after that failed.
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    show(0x12);
    check(getenv("MODMEE_GROUP_LIVE") != nullptr, "the copy is written down for the next load of the mod");
    in_script(EDITOR, group_pick::g.shown.key, [] { group_pick::shutdown(); });
    check(alone(), "the mod goes: so does the copy, and F5's own is in sight");
    std::printf("  %d endings\n", runs);
}
// The game does not do what is asked: every wait has an end, F5 stays as it is, and the reason stands on the page.
void limits() {
    const auto begin = [] { fresh(PERSCHAR_LUCIA); press("Known A"); run(1); };
    const auto gives_up = [](double most) {
        const double t = g_now;
        const bool off = until([] { return group_pick::g.step == group_pick::Step::Off; }, most);
        return off ? g_now - t : -1;
    };
    begin();
    game::refuses = true;
    press(NEXT);
    double t = gives_up(60);
    check(t > 0 && t < 25 && line_says("did not make the last 3 people"), "a request the game never takes: three tries, " + std::to_string(int(t)) + " s (" + words() + ")");
    begin();
    game::arrives = 1e9;
    press(NEXT);
    t = gives_up(90);
    check(t > 0 && t < 50 && alone(), "copies that never come: three tries, " + std::to_string(int(t)) + " s, and F5's own copy was in sight all the time");
    begin();
    game::arrives = 20;  // later than anybody waits for them
    press(NEXT);
    t = gives_up(90);
    run(30);
    check(t > 0 && t < 50 && !game::asked.empty() && alone(), "copies that come after the 15 s: not shown, and taken away again");
    begin();
    game::arrives = 20;
    press(NEXT);
    run(1);
    in_script(OTHER, 9, [] { group_pick::esc(); });
    run(25);
    check(!game::asked.empty() && alone(), "the same for one that was on its way when the player stopped");
    begin();
    game::dresses = 1e9;
    press(NEXT);
    t = gives_up(90);
    run(1);
    check(t > 0 && t < 50 && alone(), "copies that are never dressed: " + std::to_string(int(t)) + " s, and none is left");
    begin();
    game::streaming = 1e9;
    press(NEXT);
    check(until([] { return !game::asked.empty(); }, 12), "an outfit that does not load holds it for 8 s, then it is tried all the same");
    begin();
    game::instead = 0x18;
    press(NEXT);
    t = gives_up(30);
    check(t > 0 && !in_sight() && line_says("did not make"), "the game makes somebody else than asked for: not shown");
    begin();
    for (int i = 0; i < 3; ++i) press(NEXT), run(.1);
    run(3);
    check(!game::asked.empty() && game::asked.front().second == 0x14, "pressed three times in a row: nobody is made for the first two");
    begin();  // twelve people, and none can be confirmed
    CcRow diner;
    row("Known B", &diner);
    in_script(OTHER, 9, [] { group_pick::look(1, 1); });
    t = gives_up(90);
    check(t > 0 && says("could not confirm the last 10 of this group as adults") && !in_sight() && cc_seen(DOLL), "ten in a row refused: it stops and says so (" + g_cc_note + ")");
    in_script(OTHER, 9, [] { group_pick::look(1, 1); });
    t = gives_up(90);
    check(t > 0 && says("Nobody else of this group can be shown."), "the last two as well: nobody else (" + g_cc_note + ")");
    // Nothing is asked of the game for somebody who may not be offered at all.
    begin();
    game::asked.clear();
    banned = BAR;
    check(!row(NEXT), "a model that was refused when everyone was read has no such rows");
    banned = 0;
    begin();
    game::lists[BAR].resize(1);
    group_pick::g_groups.clear();
    check(!row(NEXT), "a model with one person only has none either");
    game::lists.clear(), game::cast.clear(), cast();
    group_pick::g_groups.clear();
}
// The game never waits for the disk: the list of choices is written beside it, and the page does not read the entry's
// record again and again.
void beside_the_game() {
    const auto listed = [](uint32_t kit) {
        char b[64];
        snprintf(b, sizeof b, "person %016llx %08x\n", (unsigned long long)BAR, street_read(as_read(BAR, kit)));
        return text(group_list()).find(b) != std::string::npos;
    };
    const auto begin = [] { fresh(PERSCHAR_LUCIA); press("Known A"); run(1); };
    begin();
    g_disk.slow = true;
    show(0x12);
    press(PUT);
    run(3);
    check(kit_of(worn()) == 0x12 && g_disk.jobs.size() == 1 && !fs::exists(group_list()), "a disk that takes its time: the look is on, and the list of choices is on its way");
    show(0x17);
    press(PUT);
    run(3);
    check(kit_of(worn()) == 0x17 && g_disk.jobs.size() == 1, "the next choice waits until that one is written");
    g_disk.slow = false;
    run(2);
    check(listed(0x17) && !g_group_dirty, "then the newest choice is in the list");
    g_disk.gone = true;
    show(0x12);
    press(PUT);
    run(3);
    check(listed(0x12), "without the thread for small files the list is written all the same");
    const auto goes = [] { in_script(EDITOR, group_pick::g.shown.key, [] { group_pick::shutdown(); }); g_disk.work(); };
    begin();
    show(0x17);
    press(PUT);
    until([] { return kit_of(worn()) == 0x17 && !group_picking(); }, 5);
    check(!fs::exists(group_list()), "the look has just come on: nothing is written yet");
    goes();
    check(listed(0x17), "and the mod goes: the choice of the last second is in the list");
    begin();
    show(0x17);
    press(PUT);
    check(group_picking(), "a look on its way");
    goes();
    check(!fs::exists(group_list()), "and the mod goes: a look that never came on is nobody's choice");
    begin();
    const auto page = [] { for (int i = 0; i < 40; ++i) run(1), people_page(); };
    people_page();
    opened.clear();
    page();
    const int read = opened[person_file(BAR).string()];
    check(read <= 1, "forty seconds on the page: the entry's record is read " + std::to_string(read) + " times");
    CcRow r;
    show(0x17);
    press(PUT);
    run(1.5);
    check(row(NEXT, &r) && r.value == group_pick::number(group_pick::place_of(BAR, 0x17), group_pick::people(BAR).size()), "and another choice is seen at once (" + r.value + ")");
}
// Files that are cut off, changed, missing or cannot be written: nobody else is put on in their place without a word.
void files() {
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = name_of(who);
        const auto chosen = [&] { fresh(who); press("Known A"); run(1); show(0x17); press(PUT); run(1.5); cc_slot_new(); press("Known A"); run(1); };
        const auto damage = [&](const std::string& what, auto how, const char* reason) {
            chosen();
            how(file_of(0x17));
            const std::string saved = text(cc_slot_file(1));
            load(1);
            check(kit_of(worn()) == 0x11 && says("Somebody else of that group") && says(reason), w + what + ": the entry's own person, and F5 says why (" + g_cc_note + ")");
            check(text(cc_slot_file(1)) == saved, w + what + ": the saved character is as it was");
            PersonRead r;
            std::string why;
            check(!person_load(BAR, r, &why, street_read(as_read(BAR, 0x17))) && !why.empty(), w + what + ": the file is nobody's (" + why + ")");
        };
        damage("the person's file is missing", [](const fs::path& p) { fs::remove(p); }, "missing");
        damage("it is cut off", [](const fs::path& p) { fs::resize_file(p, 120); }, "damaged");
        damage("it is empty", [](const fs::path& p) { std::ofstream{p}; }, "damaged");
        damage("one piece is another", [](const fs::path& p) { std::string t = text(p); t.replace(t.find("item 00000040"), 13, "item 00000041"); std::ofstream(p) << t; }, "damaged");
        damage("it belongs to somebody else", [](const fs::path& p) { write_person(p, as_read(BAR, 0x12)); }, "damaged");
        // Changed by hand so that it still fits its name: the adult check has the last word.
        chosen();
        PersonRead kid = as_read(BAR, 0x16);
        char b[64];
        snprintf(b, sizeof b, "modmee_street_%016llx_%08x.txt", (unsigned long long)BAR, street_read(kid));
        write_person(g_dir / "modmee_people" / b, kid);
        snprintf(b, sizeof b, "groupread %016llx %08x\n", (unsigned long long)BAR, street_read(kid));
        place(2, std::string("look known_a\n") + b);
        load(2);
        check(kit_of(worn()) == 0x11 && says("child"), w + "a file made by hand with a child's piece is refused at the load (" + g_cc_note + ")");
        std::ofstream(group_list()) << "person " << std::string(b).substr(10);
        g_group_read.clear();
        group_list_read();
        PersonRead r;
        std::string why;
        check(group_read_of(BAR) && !person_load(BAR, r, &why) && why.find("child") != std::string::npos, w + "and as the kept choice too");
    }
    // The person cannot be written: said, nothing put on, and they stay in sight.
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    show(0x17);
    fs::create_directories(file_of(0x17) / "in the way");
    press(PUT);
    check(says("could not be kept") && says("Nothing was put on") && in_sight() == 0x17 && !group_read_of(BAR), "their file cannot be written: nothing is put on (" + g_cc_note + ")");
    fs::remove_all(file_of(0x17));
    press(PUT);
    run(1.5);
    check(kit_of(worn()) == 0x17, "written the next time: put on");
    // The list of choices: only whole lines count, and one that cannot be written stops nothing.
    std::ofstream(group_list()) << "person 00000000000000a1 0000beef\noutfit 00000000000000a1 00000017\nperson 00000000000000b1 12\nhello\nperson 0000000000000000 00000001\n"
                                   "outfit 00000000000000a1 00000017\noutfit 00000000000000a1 00000012\noutfit 00000000000000a1 00000013\noutfit 00000000000000a1 00000014\nperson 00000000000000c1 000";
    group_list_read();
    check(g_group_read.size() == 1 && group_read_of(BAR) == 0xbeef && group_kits_of(BAR) == std::vector<uint32_t>({0x17, 0x12, 0x13}), "a half-written list of choices: only its whole lines count");
    std::ofstream(group_list()) << std::string(3000, 'x') << "\n" << std::string("person 00000000000000a1 0000beef\0\n", 34);
    group_list_read();
    check(g_group_read.empty(), "a list of rubbish: nobody is chosen");
    fresh(PERSCHAR_LUCIA);
    fs::create_directories(group_list() / "in the way");
    press("Known A");
    run(1);
    show(0x12);
    press(PUT);
    run(12);
    check(kit_of(worn()) == 0x12 && group_read_of(BAR), "a list that cannot be written: the choice holds until the game closes");
    fs::remove_all(group_list());
    run(12);
    check(fs::is_regular_file(group_list()), "and is written as soon as it can be");
    // A look that does not come on after all: whoever was chosen before counts again.
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    show(0x12);
    press(PUT);
    run(1.5);
    const uint32_t first = group_read_of(BAR);
    show(0x17);
    press(PUT);
    fs::remove(file_of(0x17));  // (gone between the press and the look)
    run(2);
    check(group_read_of(BAR) == first && kit_of(worn()) == 0x12 && says("Not put on"), "a look that fails gives the person chosen before back (" + g_cc_note + ")");
}
// "Share this character": the file names the person by model and number, and the other PC checks every such line. The
// person's own file does not come along (files(): without it the entry's own person comes, and F5 says so).
void shared() {
    ix::Head h;
    h.version = ix::VERSION, h.kind = "saved", h.who = "lucia", h.sex = "female", h.name = "Dancer";
    ix::File f;
    const auto takes = [&](const std::string& line) {
        f = {};
        return ix::parse(ix::write(h, {"look known_a", line, "size 1.0000"}), f, [](uint32_t) { return true; });
    };
    const std::string good = ix::trim(line_for(0x17));
    check(takes(good) && f.dropped == 0 && std::count(f.body.begin(), f.body.end(), good) == 1, "a shared file keeps which person of the group it is (" + f.why + ")");
    for (const char* bad : {"groupread 00000000000000a1", "groupread a1 0000beef", "groupread 00000000000000a1 beef", "groupread 0000000000000000 0000beef",
                            "groupread 00000000000000a1 00000000", "groupread 00000000000000a1 0000beef 1", "groupread 00000000000000a1 0000be/f", "groupread ../../../../../a1 0000beef"})
        check(!takes(bad), std::string("a shared file with a line that is not whole is refused (") + bad + ")");
}
// A look that cannot change just now, or that is still on its way and comes on all the same: whatever a step of Undo or a
// saved character says, the person it is of stays the one who stands for the group. (With the choice changed alone, the same
// character again found nothing to do, and Save wrote somebody else down than the one who was worn.)
void stays_with_the_look() {
    const auto is = [](uint32_t kit) { return kit_of(worn()) == kit && group_read_of(BAR) == street_read(as_read(BAR, kit)); };
    const auto put = [](uint32_t kit) { return show(kit) && press(PUT); };
    const auto saved = [](int n, uint32_t kit) { cc_slot_new(); return text(cc_slot_file(n)).find(line_for(kit)) != std::string::npos; };
    // Jason: the copy his last look was read from still stands for a moment, and he takes nothing new meanwhile.
    fresh(PERSCHAR_JASON);
    press("Known A");
    run(1);
    check(put(0x17), "number 7 is put on"), run(1.5);
    check(is(0x17) && saved(1, 0x17), "and saved");
    check(put(0x12), "number 2 as well"), run(3);
    his_copy_stands = true;
    load(1), run(2);
    check(is(0x12) && says("Still busy"), "a saved character he cannot take just now: who he wears still stands for the group (" + g_cc_note + ")");
    check(saved(2, 0x12), "and Save keeps exactly them");
    his_copy_stands = false;
    load(1), run(2);
    check(is(0x17), "the same character again a moment later brings the person it was made of");
    his_copy_stands = true;
    undo(), run(2);
    check(is(0x17), "an Undo he cannot take just now: who he wears still stands for the group");
    his_copy_stands = false;
    undo(), run(2);
    check(is(0x12), "and the next one brings the person of its step");
    // Undo of a slider while a look is on its way does not stop the look (that makes its own step once it is on, lc_tick).
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON})
        for (const bool at_once : {true, false}) {
            const std::string w = name_of(who) + (at_once ? "Undo of a slider right behind the press: " : "Undo of a slider while the look is on its way: ");
            fresh(who);
            press("Known A");
            run(1);
            g_cc_undo.clear();
            for (int i = 0; i < 2; ++i) cc_mark(0), g_cc_undo.back().look_ok = false;
            check(put(0x12), w + "number 2 is put on");
            g_cc_undo.pop_back();
            if (!at_once || who == PERSCHAR_JASON) frame();
            undo(), run(3);
            check(is(0x12), w + "the person who was in sight comes on, and stands for the group");
            check(saved(1, 0x12), w + "Save keeps exactly them");
            undo(), run(3);
            check(is(0x12), w + "and so it stays with the next Undo of a slider");
        }
}
// The people of the world (their entry on the list) and shared files mean the model's own record, whoever is chosen.
void own_record() {
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    show(0x17);
    press(PUT);
    run(1.5);
    const auto stands = [] { PersonRead r; return person_load(BAR, r) ? r.kit : 0u; };
    check(stands() == 0x17, "the person chosen stands for the group");
    {
        const GroupOwn own(BAR);
        check(stands() == 0x11 && person_path(BAR) == person_file(BAR), "for the people of the world the entry's own record counts");
        const std::string kept = text(file_of(0x17));
        person_save(as_read(BAR, 0x12));
        check(stands() == 0x12 && text(file_of(0x17)) == kept, "a record read meanwhile does not touch the file of the person chosen");
        PersonRead r;
        check(person_load(BAR, r, nullptr, street_read(as_read(BAR, 0x17))) && r.kit == 0x17, "one asked for by number is still the one meant");
    }
    check(stands() == 0x17, "and then the person chosen again");
}
// Lucia's look is kept in a file, one for each model, and comes from there the next time. It is the entry's own person's.
void kept_look() {
    for (const bool built_in : {false, true}) {  // (the file of the built-in person has another name)
        const std::string w = built_in ? "the built-in person's group: " : "Lucia's kept look: ";
        fresh(PERSCHAR_LUCIA);
        if (built_in) DEFAULT_SOURCE_MODEL = BAR;
        press("Known A");
        run(1);
        check(kit_of(worn()) == 0x11 && fs::exists(look_file()), w + "the entry's own person is on and kept");
        show(0x17);
        press(PUT);
        run(2.5);
        check(kit_of(worn()) == 0x17, w + "the one chosen is put on, not the one kept from before");
        g_group_read.clear(), g_src_items.clear(), g_src_back = {};
        group_list_read();
        g_stage = Stage::WaitModel, due = g_now;
        run(1);
        check(kit_of(worn()) == 0x17, w + "and again after a start of the game");
        show(0x12);
        not_taken = 0x12;
        press(PUT);
        run(3);
        check(kit_of(worn()) == 0x17 && says("The look worn before stays"), w + "the game does not take the next one: the one before is on again (" + g_cc_note + ")");
        press("Known A");
        run(1);
        check(kit_of(worn()) == 0x11, w + "the entry itself is its own person again");
        show(0x12);
        press(PUT);
        run(3);
        check(kit_of(worn()) == 0x11 && says("The look worn before stays"), w + "the same with the entry's own person on (" + g_cc_note + ")");
        not_taken = 0;
        show(0x18);
        press(PUT);
        run(1.5);
        const bool on = kit_of(worn()) == 0x18;
        g_cfg.group_people = false;
        run(1);
        press("Known A");
        run(1);
        check(on && kit_of(worn()) == 0x11, w + "group_people=0 after that: the entry is its own person, as in 0.42.5");
    }
    fresh(PERSCHAR_LUCIA);
}
void nearest_look(const PersonRead& read) {  // the nearest person was read and goes on Lucia (live_tick)
    [[maybe_unused]] const bool jason = false;
    g_cfg.enabled = true, g_cfg.src_model = read.model, g_cfg.src_kit = g_src_kit = read.kit, g_src_active = read.model, g_src_items = read.items;
""" + keeps + r"""}
void plays(uint32_t who) {  // the other character is played, with F5 open
    in_script(EDITOR, 7, [] { group_pick::stop("test"); });
    g_cc_who = g_who_played = who;
    g_doll = {CcDoll::On, DOLL, EDITOR, DOLL.lo * 0x1000, 0, 0, false, true, who, who};
}
// The nearest person is the entry's own person from then on, whoever was chosen from the group before: also after a start of the game.
void kept_nearest() {
    const auto people = game::cast;
    for (const bool built_in : {false, true}) {
        if (built_in) for (const uint32_t kit : {0x12, 0x17}) game::cast.at({BAR, kit}).outfit[0].h = SRC_HEAD_ITEM_DEFAULT;  // every look of the built-in person has her head (look_load takes no other)
        for (const bool by_him : {false, true}) {
            const std::string w = std::string(built_in ? "the built-in person's group, " : "Lucia's kept look, ") + (by_him ? "chosen by Jason: " : "chosen by a saved place: ");
            fresh(PERSCHAR_LUCIA);
            if (built_in) DEFAULT_SOURCE_MODEL = BAR;
            press("Known A");
            run(1);
            if (by_him) plays(PERSCHAR_JASON), press("Known A"), run(1);
            show(0x17);
            press(PUT);
            run(2.5);
            if (by_him) plays(PERSCHAR_LUCIA);
            else {
                cc_slot_new();
                press("Known A");
                run(1);
                load(1);
                run(1);
            }
            check(group_read_of(BAR) == street_read(as_read(BAR, 0x17)), w + "that one stands for the group");
            in_script(OTHER, 9, [] { nearest_look(as_read(BAR, 0x12)); });
            check(!group_read_of(BAR) && fs::exists(look_file()), w + "then the nearest person does, and is kept");
            run(1.5);
            g_group_read.clear(), g_src_items.clear(), g_src_back = {};
            group_list_read();
            g_stage = Stage::WaitModel, due = g_now;
            run(1);
            check(kit_of(worn()) == 0x12, w + "after a start of the game it is still the nearest person");
        }
    }
    game::cast = people;
    fresh(PERSCHAR_LUCIA);
}
// group_people=0: as 0.42.5
void old_way() {
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    show(0x17);
    press(PUT);
    run(1.5);
    cc_slot_new();
    g_cfg.group_people = false;
    run(1);
    check(!row(NEXT) && !row(PUT) && group_read_of(BAR) == 0, "group_people=0: no rows, and the entry's own person counts");
    load(1);
    press("Known A");
    run(1);
    check(kit_of(worn()) == 0x11 && g_group_read.empty(), "a saved character and the entry bring the person of 0.42.5");
    place(3, "look known_a\n");
    const std::string kept = text(group_list());
    cc_slot_new();
    check(text(cc_slot_file(2)).find("groupread") == std::string::npos && text(group_list()) == kept, "and nothing new is written");
    g_cfg.group_people = true;
    run(1);
    check(group_read_of(BAR) != 0, "back on: the choice is still there");
}
#endif
int main(int, char** v) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    g_dir = v[1];
    busy_at_once = true;
    cast();
#ifdef GROUP
    // An earlier load of the mod was stopped in the middle: what it made still stands.
    game::peds[0x700] = {BAR, 1, 0x12, EDITOR, 7, 0, false, {}};
    game::peds[DOLL.lo] = {0x77, 1, 1, EDITOR, 7, 0, false, {}};
    SetEnvironmentVariableA("MODMEE_GROUP_LIVE", "700 1 100 a1;");
    threads = {{EDITOR, 7}, {OTHER, 9}};
    g_cc.open = false;
    run(.2);
    check(!game::peds.count(0x700) && !getenv("MODMEE_GROUP_LIVE"), "a copy an earlier load of the mod left behind is deleted");
#endif
    saved_places();
#ifdef GROUP
    looked_at_and_put_on();
    parts(); head_and_body();
    nearest();
    endings();
    limits();
    files();
    beside_the_game();
    shared();
    own_record();
    stays_with_the_look();
    kept_look();
    kept_nearest();
    old_way();
#else
    fresh(PERSCHAR_LUCIA);
    press("Known A");
    run(1);
    check(press(NEXT), "F5 has a row that shows the next person of a group");
#endif
    for (const std::string& s : game::wrong) check(false, "never: " + s);
    std::printf("%d checks passed, %d failed\n", passed, failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "data").mkdir()
    (t / "group.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security",
                    "-I", str(src), str(t / "group.cpp"), "-o", str(t / "group")], check=True)
    subprocess.run([str(t / "group"), str(t / "data")], check=True, timeout=90)
print("PASS the other people of a group: looked at after the adult check, put on as seen, saved, loaded, taken back, cleaned up")
