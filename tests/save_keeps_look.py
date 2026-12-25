"""A character saved while Jason's look is still going on keeps that look (0.42.7, save_keeps_look).

Another person's look goes on Jason again by itself after a loading screen and when F5 opens. In that moment it does not
count as worn (cc_look_now), the save is allowed, and the file said "look " with nothing behind it: his own look. The copy
that is made before another character is loaded said the same. Nothing told the player.

The production code runs here over small stand-ins: the save (cc_save_to), the list, the load and the record of a person.
The file builds on a tree without the repair too and then tells what is missing there. How long the moment lasts, and that
the game dresses him in what is asked for, can only be seen in the game."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from _street import base, src

code = base + r"""
// ---- the script
int failed = 0;
void check(bool ok, const std::string& what) { std::printf("  %s: %s\n", ok ? "ok" : "FAILED", what.c_str()); failed += !ok; }
constexpr uint64_t STREET = 0x51111;  // not on the list of people
const PersonRead ANNE{STREET, 1.43f, 1.f, {{1, 7}, {0x20, 1}, {0x30, 1}}, {{5, .25f}}, true, 0x11};
struct Step { OlState st; const char* name; } STEPS[] = {{OlState::Find, "is looked for"}, {OlState::Hold, "waits"}, {OlState::Apply, "is put on"}};
std::string look_of(const fs::path& p)  // what the file says after "look "
{
    std::istringstream in(text(p));
    for (std::string l; std::getline(in, l);)
        if (l.rfind("look ", 0) == 0) return l.substr(5);
    return "(no such line)";
}
std::string label(int n) { for (auto& s : g_cc_slots) if (s.n == n) return s.label; return "(none)"; }
void fresh(uint32_t who) {
    for (const wchar_t* d : {L"modmee_saved", L"modmee_people"}) { fs::remove_all(g_dir / d); fs::create_directories(g_dir / d); }
    g_cc_who = who;
    g_cfg.enabled = false;
    g_cfg.src_model = 0;
    g_src_items.clear();
    g_ol = {};
    g_cfg.save_keeps_look = true;
    asked = {};
    ini.clear();
    g_cc_note.clear();
}
void on_its_way(OlState st, uint64_t model, bool read_only = false) { g_ol = {st, model, {}, "", ""}; g_ol.read_only = read_only; }
int main(int, char** v) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    g_dir = v[1];
    const fs::path copy = g_dir / "stage.txt";
    for (const Step& s : STEPS) {
        const std::string when = std::string("while the look ") + s.name + ": ";
        fresh(PERSCHAR_JASON);
        on_its_way(s.st, 0xB1);
        cc_slot_new();
        check(look_of(cc_slot_file(1)) == "known_b", when + "the saved character names the person (\"" + look_of(cc_slot_file(1)) + "\")");
        check(label(1).find("Known B") != std::string::npos, when + "and the list calls it by that name (" + label(1) + ")");
        fs::remove(copy);
        cc_save_to(copy, true, false);
        check(look_of(copy) == "known_b", when + "so does the copy made before another character is loaded (\"" + look_of(copy) + "\")");
        g_ol = {};
        asked = {};
        cc_slot_load(1);
        check(asked.kind != -1 && asked.model == 0xB1, when + "chosen later, that person is asked for");

        fresh(PERSCHAR_JASON);
        person_save(ANNE);
        on_its_way(s.st, STREET);
        cc_slot_new();
        check(look_of(cc_slot_file(1)) == "?" && text(cc_slot_file(1)).find("lookmodel 0000000000051111 ") != std::string::npos,
              when + "somebody who is not on the list is kept by model (\"" + look_of(cc_slot_file(1)) + "\")");
        check(g_cc_note.find("could not be kept") == std::string::npos, when + "with their record, nothing to complain about (" + g_cc_note + ")");
        g_ol = {};
        asked = {};
        cc_slot_load(1);
        check(asked.kind == 2 && asked.model == STREET, when + "and asked for again");

        fresh(PERSCHAR_JASON);
        on_its_way(s.st, 0xB1, true);
        cc_slot_new();
        check(look_of(cc_slot_file(1)).empty(), when + "\"Read everyone\" goes the same way and puts nobody on him: his own look");

        fresh(PERSCHAR_LUCIA);
        on_its_way(s.st, 0xB1);
        cc_slot_new();
        check(look_of(cc_slot_file(1)).empty(), when + "Lucia, who wears her own, is not touched by it");
        g_cfg.enabled = true;
        g_cfg.src_model = 0xA1;
        cc_slot_new();
        check(look_of(cc_slot_file(2)) == "known_a", when + "nor in somebody's look");

        fresh(PERSCHAR_JASON);
        g_cfg.save_keeps_look = false;
        on_its_way(s.st, 0xB1);
        cc_slot_new();
        check(look_of(cc_slot_file(1)).empty(), when + "save_keeps_look=0: as in 0.42.6");
    }
    fresh(PERSCHAR_JASON);
    on_its_way(OlState::Back, 0xB1);
    cc_slot_new();
    check(look_of(cc_slot_file(1)).empty(), "his own look is coming back: that is what is saved");
    fresh(PERSCHAR_JASON);
    cc_slot_new();
    check(look_of(cc_slot_file(1)).empty(), "his own look worn: no name, as ever");
    g_ol = {OlState::On, 0xA1, {}, "Known A", ""};
    cc_slot_new();
    check(look_of(cc_slot_file(2)) == "known_a", "somebody's look worn: their name, as ever");
    std::printf("%s: %d failed\n", failed ? "FAIL" : "PASS", failed);
    return failed ? 1 : 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "data").mkdir()
    (t / "keeps.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security",
                    "-I", str(src), str(t / "keeps.cpp"), "-o", str(t / "keeps")], check=True)
    subprocess.run([str(t / "keeps"), str(t / "data")], check=True, timeout=60)
print("PASS a character saved while Jason's look is still going on keeps that look")
