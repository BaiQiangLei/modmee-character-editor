"""A save that is refused just as you go to the other character is tried again, whoever is played (0.42.7).

Lucia is edited, Jason is played a moment later, and right then another program holds her file. Up to 0.42.6 her last changes
waited in memory until she came back: a game closed before that had lost them, and no line on F5 or in modmee.log said so.
Nothing of Modmee runs as a rule when a player closes the game, so nothing here calls the end of a session: what counts is what
her file says while Jason is played. The production save, change of character and tick run over the disk of save_beside.py.
Run python3 tests/save_left.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

import save_beside as base

NOTE = "The other character's last changes are not saved yet. Modmee keeps trying."


def swap(text, old, new):
    assert text.count(old) == 1, "save_beside.py looks different now: " + old
    return text.replace(old, new)


code = swap(base.stand_in, "template <class... T> void logf(const char*, T...) {}", """std::vector<std::string> said;
template <class... T> void logf(const char* f, T... a) {
    std::string form = f;  // (names are narrow here)
    for (size_t at; (at = form.find("%ls")) != form.npos;) form.erase(at + 1, 1);
    char b[600] = {};
    std::snprintf(b, sizeof b, form.c_str(), a...);
    said.push_back(b);
}""")
# another program holds her file, and only hers: a rename over it is refused
code = swap(code, "    if (refused) { last = ERROR_ACCESS_DENIED; return false; }", """    if (std::strstr(b, "lucia.txt")) ++tries;
    if (refused || (held && std::strstr(b, "lucia.txt"))) { last = ERROR_ACCESS_DENIED; return false; }""")
code = swap(code, "std::atomic<int> writes{0}, slow_ms{0};", "std::atomic<bool> held{false};\nstd::atomic<int> tries{0};\nstd::atomic<int> writes{0}, slow_ms{0};")
code += r"""
void records_take() {}  // the record of the one in the world: tests/closing_files.py
constexpr uint32_t HER = PERSCHAR_LUCIA, HIM = PERSCHAR_JASON;
int worst = 0, failed = 0;
void tick(double dt = 0.02) {
    g_now += dt;
    waited_us = 0;
""" + base.loop + r"""
    worst = std::max(worst, waited_us.load());
}
void over() { for (int i = 0; i < 3; ++i) g_disk.wait(), tick(0); }  // what is on its way is done, and the ticks have seen it
void pass(double seconds) { for (int i = 1; i <= int(seconds * 50 + 0.5); ++i) { tick(); if (i % 25 == 0) over(); } over(); }
void edit(int skin) { g_cc_skin = skin; g_cc_dirty = true; g_cc_save_at = g_now + 1; }
std::string text(const fs::path& p) { std::ifstream f(p, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
int skin_of(uint32_t who) { const auto t = text(cc_char_file_of(who)); const auto at = t.find("\nskin "); return at == t.npos ? -1 : std::atoi(t.c_str() + at + 6); }
void play(uint32_t who) { g_who_played = who; cc_who_sync(); }
int lines(const char* what) { int n = 0; for (const auto& s : said) n += s.find(what) != s.npos; return n; }
void check(bool ok, const char* what) { std::printf("    %s %s\n", ok ? "ok   " : "WRONG", what); failed += !ok; }
const char* const NOTE = "The other character's last changes are not saved yet. Modmee keeps trying.";
int main(int, char** v) {
    g_dir = v[1];
    const std::string way = v[2];
    g_cfg.saves_beside = std::string(v[3]) == "1";
    g_cfg.save_worker = way != "worker off";
    const bool quick = g_cfg.saves_beside && g_cfg.save_worker;  // the script thread never waits for the disk
    for (uint32_t who : {HER, HIM})
        std::ofstream(cc_char_file_of(who)) << modmee::Document::header << "\nsize 1.0000\nskin " << (who == HER ? 10 : 11) << "\n" << modmee::Document::trailer << "\n";
    cc_load();
    // her file as it is when nothing is refused: what every other way has to leave there, byte for byte
    edit(12);
    pass(1.2);
    const std::string whole = text(cc_char_file_of(HER));
    edit(10);
    pass(1.2);
    check(skin_of(HER) == 10 && !whole.empty() && !g_cc_dirty, "before: she has 10 in her file");
    const uint32_t revision = g_character_revision[0];
    said.clear();

    edit(12);
    (way == "full disk" ? full : held) = true;
    worst = 0, tries = 0;
    play(HIM);
    over();
    check(g_cc_skin == 11 && skin_of(HER) == 10, "she gets 12 and is left; the disk refuses it, and Jason has his own settings");

    if (way == "for a moment" || way == "full disk" || way == "worker off") {
        const std::string note = g_cc_note;
        held = full = false;
        pass(2);
        check(skin_of(HER) == 12, "two seconds later 12 is in her file, and nobody went back to her");
        check(text(cc_char_file_of(HER)) == whole, "byte for byte what a save writes that is not refused");
        check(skin_of(HIM) == 11 && g_cc_skin == 11 && !g_cc_dirty, "nothing of it is on Jason or in his file");
        check(cc_pending_files.empty() && !g_cc_saving && !fs::exists(fs::path(cc_char_file_of(HER)) += ".pending"), "nothing is left to do, and no stage lies there");
        check(g_character_revision[0] == revision + 1, "who reads her file is told once that it is new");
        check(note == NOTE, "F5 says that her changes are not saved yet");
        check(lines("could not be saved") == 1 && lines("saved now") == 1, "modmee.log says both, once each");
        check(g_cc_note != NOTE, "F5 does not say it any more");
        pass(60);
        check(g_character_revision[0] == revision + 1 && skin_of(HER) == 12, "and a minute later nothing was written again");
    }
    if (way == "for minutes") {
        g_cc_note.clear();  // F5 is opened: the notes from before are gone
        pass(6);
        check(g_cc_note == NOTE, "F5 says it to somebody who opens it later, too");
        g_cc_note = "Something else.";
        tries = 0;
        pass(120);
        std::printf("    %d refusals in two minutes\n", tries.load());
        check(tries >= 6 * 20 && tries <= 6 * 25, "it is tried every five seconds, six times in a row beside the game");
        check(lines("could not be saved") == 1 && said.size() <= 2, "the log says it once, not at every try");
        check(g_cc_note == "Something else." && skin_of(HER) == 10, "what F5 says of something else stays; her file is whole");
        held = false;
        pass(5.5);
        check(skin_of(HER) == 12 && cc_pending_files.empty(), "and once the file is free, 12 is in it");
    }
    if (way == "Jason is edited") {
        edit(21);
        pass(1.5);
        check(skin_of(HIM) == 21 && skin_of(HER) == 10 && !g_cc_dirty, "his own change is saved while hers waits");
        refused = true;  // now everything is refused
        edit(22);
        pass(1.5);
        check(skin_of(HIM) == 21 && g_cc_dirty, "his next one is refused too");
        refused = false, held = false;
        pass(6);
        check(skin_of(HIM) == 22 && skin_of(HER) == 12 && cc_pending_files.empty(), "each file gets its own last change");
        check(!g_cc_dirty && g_cc_skin == 22, "and he keeps what he has");
    }
    if (way == "she comes back") {  // the lines wait: as before
        play(HER);
        check(g_cc_skin == 12 && g_cc_dirty, "her 12 is there, and still to be saved");
        held = false;
        pass(6);
        check(skin_of(HER) == 12 && !g_cc_dirty && cc_pending_files.empty(), "and it is saved");
        pass(10);
        check(skin_of(HER) == 12 && lines("could not be saved") <= 1, "nothing goes on after that");
    }
    if (way == "she comes back in a try") {
        held = false;
        stopped = true;  // the disk takes its time over the new try
        for (int i = 0; i < 60; ++i) tick();
        const bool given = cc_saving_of(HER);
        std::thread later([] { std::this_thread::sleep_for(std::chrono::milliseconds(60)); stopped = false; });
        play(HER);
        const int seen = g_cc_skin;
        edit(13);
        later.join();
        over();
        check(given && seen == 12, "she comes back while her lines are on their way: her 12 is there");
        pass(6);
        check(skin_of(HER) == 13 && !g_cc_dirty && cc_pending_files.empty(), "and what she gets after that is the last word in her file");
        play(HIM);
        pass(6);
        check(skin_of(HER) == 13 && skin_of(HIM) == 11, "also after she is left again");
    }
    if (way == "left twice") {
        play(HER);
        edit(13);
        pass(0.4);
        play(HIM);
        over();
        check(skin_of(HER) == 10 && g_cc_skin == 11, "she comes back, gets 13 and is left again, all of it refused");
        held = false;
        bool older = false;
        for (int i = 0; i < 24; ++i) pass(0.25), older = older || skin_of(HER) == 12;
        check(skin_of(HER) == 13 && !older && cc_pending_files.empty(), "13 is saved, and never the 12 from before it");
        check(lines("could not be saved") == 1 && lines("saved now") == 1, "modmee.log says both, once each");
    }
    std::printf("    the longest wait of the game for the disk: %.1f ms\n", worst / 1000.);
    // reading the other character's own file (1.5 ms on this disk) is all that a change of character waits for
    if (quick) check(worst < 1000, "no tick waits for any of it");
    g_disk.stop();
    return failed;
}
"""
WAYS = ("for a moment", "for minutes", "full disk", "Jason is edited", "she comes back", "she comes back in a try", "left twice", "worker off")

if __name__ == "__main__":
    wrong = []
    with TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "left.cpp").write_text(code)
        subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security", "-pthread",
                        "-I", str(base.src), "-I", str(Path(__file__).resolve().parent), str(t / "left.cpp"), "-o", str(t / "left")], check=True)
        for beside in "10":
            for way in WAYS:
                home = t / f"{way}-{beside}"
                home.mkdir()
                print(f"  {way}, saves_beside={beside}", flush=True)
                code_of = subprocess.run([str(t / "left"), str(home), way, beside], timeout=100).returncode
                if code_of:
                    wrong.append(f"{way}, saves_beside={beside}")
    # the sentence on F5 has a line in both packs, and it is the one the code says
    here = base.src / "save_beside.inc"
    if NOTE not in here.read_text():
        wrong.append("the sentence on F5")
    for pack in ("ko-KR", "zh-CN"):
        if not re.search("^" + re.escape(NOTE) + r"\t\S", (base.root / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8"), re.M):
            wrong.append(f"the sentence on F5 in {pack}")
    for w in wrong:
        print("WRONG", w)
    if wrong:
        sys.exit(f"FAILED {len(wrong)} of {2 * len(WAYS) + 3}")
    print("PASS a refused save of a character who was left is tried again, and said")
