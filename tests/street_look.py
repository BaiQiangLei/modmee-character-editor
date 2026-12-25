"""#51: a saved look of somebody who is not on the list of people comes back when it is chosen.

"The nearest person" puts on anybody the adult check allows, also people whose name Modmee does not know. A saved character
kept only "look ?" of them: F5 called it "?", and choosing it said "Base look unavailable" and never asked for the person.

The production code runs here over small stand-ins: the save (cc_save_to), the list (cc_slots_take), the load (cc_slot_load),
the record of a person with its adult check (person_save, person_load, src_adult) and the request for Lucia (become_tick).
The file builds on a tree without the repair too and then tells what is missing there. That the game dresses the character
in what is asked for here can only be seen in the game.

A game that ends inside the copy of a record leaves no half record under its name: a second process makes the save and is
ended by its file-size limit in the middle of the copy. (0.42.5 and 0.42.6 left one, and never copied it again.)"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from _street import base, src

code = "#include <sys/resource.h>\n#include <sys/wait.h>\n#include <unistd.h>\n" + base + r"""
// ---- the script
int failed = 0;
void check(bool ok, const std::string& what) { std::printf("  %s: %s\n", ok ? "ok" : "FAILED", what.c_str()); failed += !ok; }
constexpr uint64_t STREET = 0x51111;  // not on the list
const PersonRead ANNE{STREET, 1.43f, 1.f, {{1, 7}, {0x20, 1}, {0x30, 1}}, {{5, .25f}}, true, 0x11};
const PersonRead BELL{STREET, 1.39f, 1.f, {{2, 7}, {0x21, 4}, {0x31, 2}}, {{5, .5f}}, true, 0x22};  // another one of the same model
void take(const PersonRead& r) {  // "The nearest person" (exact_pick.inc): the look goes on, the record is written
    if (cc_other()) g_ol = {OlState::On, r.model, r.items, "the person next to him"};
    else g_cfg.enabled = true, g_cfg.src_model = r.model, g_cfg.src_kit = r.kit, g_src_items = r.items;
    person_save(r);
}
void own() { g_cfg.enabled = false; g_cfg.src_model = 0; g_src_items.clear(); g_ol = {}; }
bool nobody() { return asked.kind == -1 && g_bc_want.load() == -1 && ini.empty(); }
// Chosen in Saved characters, and what the mod then does with the request: the look comes from the person's record.
void choose(int n) {
    asked = {};
    ini.clear();
    g_cc_note.clear();
    g_src_force = false;
    cc_slot_load(n);
    if (cc_other()) {
        PersonRead r;
        if (asked.kind == 2 && person_load(asked.model, r)) g_ol = {OlState::On, asked.model, r.items, asked.label};
        return;
    }
    if (g_bc_want.load() == -1) return;
    lucia_request();
    if (ini.count("enabled")) g_cfg.enabled = ini["enabled"] == "1";
    if (!ini.count("source_model")) return;
    const uint64_t m = strtoull(ini["source_model"].c_str(), nullptr, 16);
    PersonRead r;
    if (g_src_force && person_load(m ? m : DEFAULT_SOURCE_MODEL, r)) g_cfg.src_model = m, g_cfg.src_kit = r.kit, g_src_items = r.items;
}
const List& worn() { return cc_other() ? g_ol.items : g_src_items; }
std::string label(int n) { for (auto& s : g_cc_slots) if (s.n == n) return s.label; return "(none)"; }
bool says(const char* what) { return g_cc_note.find(what) != std::string::npos; }
void fresh(uint32_t who) {
    for (const wchar_t* d : {L"modmee_saved", L"modmee_people"}) { fs::remove_all(g_dir / d); fs::create_directories(g_dir / d); }
    g_cc_who = who;
    own();
    asked = {};
    ini.clear();
    g_full_model = 0;
    g_cfg.street_looks = true;
    unknown_model = 0;
    g_cc_note.clear();
}
void place(int n, const std::string& rows) { std::ofstream(cc_slot_file(n)) << "# Modmee profile 2\n" << rows << "size 1.0000\n# End Modmee profile 2\n"; cc_slots_scan(); }
fs::path kept_copy() {  // the copy of a record that belongs to a saved place, under its final name
    for (auto& e : fs::directory_iterator(g_dir / "modmee_people"))
        if (e.path().extension() == ".txt" && e.path().filename().string().starts_with("modmee_street_")) return e.path();
    return {};
}
bool ended_inside(uintmax_t bytes, void (*save)()) {  // the game ends while the first file that gets longer is written
    const pid_t p = fork();
    if (!p) {
        rlimit none{0, 0}, cut{bytes, bytes};
        setrlimit(RLIMIT_CORE, &none);
        setrlimit(RLIMIT_FSIZE, &cut);
        save();
        _exit(0);
    }
    int end = 0;
    return p > 0 && waitpid(p, &end, 0) == p && WIFSIGNALED(end);
}
int main(int, char** v) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    g_dir = v[1];
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = who == PERSCHAR_LUCIA ? "Lucia: " : "Jason: ";
        fresh(who);
        take(ANNE);
        cc_slot_new();
        check(text(cc_slot_file(1)).find("look ?") != std::string::npos, w + "the nearest person is saved, nobody on the list has that model");
        check(label(1).find('?') == std::string::npos && !label(1).empty(), w + "the place has a name that is not \"?\" (" + label(1) + ")");
        check(!says("could not be kept"), w + "nothing to complain about at the save");
        own();
        choose(1);
        check(worn() == ANNE.items, w + "chosen again, the person is asked for and comes back");
        check(!says("unavailable"), w + "and F5 does not call the look unavailable (" + g_cc_note + ")");
        if (who == PERSCHAR_LUCIA) check(ini["source_kit"] == "00000011" && ini["enabled"] == "1", w + "with the outfit the pieces are from, as after a restart");

        take(BELL);
        cc_slot_new();
        check(label(2) != label(1) && label(2).find('?') == std::string::npos, w + "somebody else of the same model: a second place with a name of its own (" + label(2) + ")");
        choose(1);
        check(worn() == ANNE.items, w + "the first place brings the first person, although the second was read since");
        choose(2);
        check(worn() == BELL.items, w + "and the second place the second");
        choose(2);
        check(worn() == BELL.items && !says("unavailable") && !says("without"), w + "chosen while it is worn: it stays");
        person_save(ANNE);  // the first person was asked for, but the game did not put them on: their record is there, the second is still worn
        choose(1);
        check(worn() == ANNE.items, w + "asked for again while somebody else of that model is worn: the first person comes");

        fresh(who);
        person_save(ANNE);
        place(1, "look ?\nfull_look 0000000000051111\n");
        check(label(1).find('?') == std::string::npos, w + "a place of 0.42.4 that tells the model gets a name too (" + label(1) + ")");
        choose(1);
        check(worn() == ANNE.items, w + "and comes back from the record of that model");

        fresh(who);
        place(1, "look ?\n");
        choose(1);
        check(nobody() && says("without the person") && says("save again"), w + "a place of 0.42.4 that does not tell: nobody is asked for, and F5 says what to do (" + g_cc_note + ")");

        fresh(who);
        place(1, "look ?\nlookmodel 0000000000051111 0000abcd\n");
        choose(1);
        check(nobody() && says("no record of them") && says("save again"), w + "a place from another PC: said in words, nobody asked for (" + g_cc_note + ")");

        fresh(who);
        take(ANNE);
        fs::remove(person_file(STREET));
        cc_slot_new();
        check(says("could not be kept") && says("save again") && fs::exists(cc_slot_file(1)), w + "saved without a record: the place is made, F5 says at once what is missing (" + g_cc_note + ")");
        check(label(1).find('?') == std::string::npos, w + "and it still has a name (" + label(1) + ")");

        fresh(who);
        take(ANNE);
        cc_slot_new();
        own();
        unknown_model = STREET;
        choose(1);
        check(nobody() && says("does not know them"), w + "a model this game does not have: nobody asked for (" + g_cc_note + ")");

        // Half a copy.
        fresh(who);
        take(ANNE);
        const auto whole = fs::file_size(person_file(STREET));
        check(ended_inside(whole / 2, [] { cc_slot_new(); }), w + "(the test itself: the second process was ended inside the copy)");
        check(kept_copy().empty(), w + "the game ends inside the copy of the record: no half record under its name");
        cc_slot_new();
        check(!kept_copy().empty() && fs::file_size(kept_copy()) == whole, w + "saved again at the next start: the copy is whole");
        person_save(BELL);  // somebody else of that model is read since
        own();
        choose(1);
        check(worn() == ANNE.items, w + "and the person comes back (" + g_cc_note + ")");
        fresh(who);
        take(ANNE);
        cc_slot_new();
        fs::resize_file(kept_copy(), whole / 2);  // as 0.42.5 and 0.42.6 could leave it
        cc_slot_new();
        check(fs::file_size(kept_copy()) == whole, w + "half a copy from before: the next save makes it whole");
        person_save(BELL);
        own();
        choose(1);
        check(worn() == ANNE.items, w + "and the place saved before brings the person back as well (" + g_cc_note + ")");

        // Adults only: the record is checked at the save and at the load, a kept copy like any other.
        fresh(who);
        PersonRead kid{KID, 1.43f, 1.f, {{1, 7}, {0x20, 1}, {0x30, 1}}, {}, true, 0x11};
        take(kid);
        cc_slot_new();
        check(says("could not be kept") && says("child") && !says("save again"), w + "a child is never kept (" + g_cc_note + ")");
        own();
        choose(1);
        check(nobody() && worn().empty() && says("child"), w + "nor asked for (" + g_cc_note + ")");
        fresh(who);
        take(ANNE);
        cc_slot_new();
        own();
        fs::remove(person_file(STREET));
        for (auto& e : fs::directory_iterator(g_dir / "modmee_people")) {  // the kept copy, changed by hand: a child's piece, too small
            std::string t = text(e.path());
            const auto at = t.find("item 00000020");
            if (at != std::string::npos) t.replace(at, 13, "item 000000f0");
            std::ofstream(e.path()) << t;
        }
        choose(1);
        check(nobody() && worn().empty() && says("child"), w + "a kept copy with a child's piece is refused (" + g_cc_note + ")");
        check(!fs::exists(person_file(STREET)), w + "and does not stay as the record of that model");

        // Somebody on the list, and the old way.
        fresh(who);
        take({0xB1, 1.43f, 1.f, {{3, 1}, {0x20, 1}, {0x30, 1}}, {}, true, 0x33});
        cc_slot_new();
        check(label(1) == "Known B" && text(cc_slot_file(1)).find("lookmodel") == std::string::npos, w + "somebody on the list is saved as before");
        own();
        choose(1);
        check(cc_other() ? asked.model == 0xB1 : ini["source_model"] == "00000000000000b1", w + "and asked for as before");
        fresh(who);
        g_cfg.street_looks = false;
        take(ANNE);
        cc_slot_new();
        check(label(1) == "?" && text(cc_slot_file(1)).find("lookmodel") == std::string::npos, w + "street_looks=0: the file and the list of 0.42.4");
        own();
        choose(1);
        check(nobody() && says("Base look unavailable"), w + "and its words");
    }
    std::printf("%d failed\n", failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "data").mkdir()
    (t / "street.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security",
                    "-I", str(src), str(t / "street.cpp"), "-o", str(t / "street")], check=True)
    subprocess.run([str(t / "street"), str(t / "data")], check=True, timeout=60)
print("PASS a saved look of somebody who is not on the list has a name and comes back, or F5 says why not")
