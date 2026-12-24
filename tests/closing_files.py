"""Closing F5 and changing the character never wait for the disk (modmee.ini saves_beside=1).

Every closing writes what the character wears for the one standing in the world, and saves what was just changed: a stage,
read back, renamed with the disk's own word for it. The game waited for all of it: 7 to 8 ms at every closing in the runs of
23 December, 13 ms when the save before was still on its way, and as long as a scanner or a sleeping drive takes. Here every
answer of the disk takes 250 ms. The production saves run over it; counted is the longest tick of the script thread, and that
every file ends up with the newest lines."""
import re

import save_beside as base

creator = base.creator
later = '#include "record_beside.inc"' in creator
record = (base.src / "record_beside.inc").read_text() if later else ""
code = base.stand_in.replace("template <class... T> void logf(const char*, T...) {}", """std::vector<std::string> said;
template <class... T> void logf(const char* f, T... a) { char b[400]; std::snprintf(b, sizeof b, f, a...); said.push_back(b); }""") \
    .replace('#include "core/document.hpp"', '#include "core/document.hpp"\n#include "core/snapshot.hpp"\nstruct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };') + r"""
bool DeleteFileW(const char* p) { disk(0); return !std::remove(p); }
#include "snapshot_files.inc"
#include "spent.h"
""" + base.cut("struct WorldSelf {", "} g_wself[2];\n", end=True) + record + base.cut("bool wself_save(const WorldSelf& w)\n{", "// The editor's copy may be read") + \
    ("" if later else "void records_take() {}\n") + r"""
double longest = 0;
template <class F> double took(F f) {
    const Spent t;
    f();
    const double ms = t.ms();
    longest = std::max(longest, ms);
    return ms;
}
void tick(double dt = 0.02) { g_now += dt; took([] {
""" + base.loop + r"""
}); }
void ticks(double seconds) { for (double t = 0; t < seconds; t += 0.02) tick(); }
void edit(int skin) { g_cc_skin = skin; g_cc_dirty = true; g_cc_save_at = g_now + 1; }
std::string text(const fs::path& p) { std::ifstream f(p, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
bool has(const fs::path& p, const char* what) { return text(p).find(what) != std::string::npos; }
size_t worn(uint32_t who, uint32_t h) {  // is that piece in the record on the disk (0: no, else how many are)
    SavedSnapshot s;
    char fn[48];
    std::snprintf(fn, sizeof fn, "modmee_world_%08x.txt", who);
    if (!SavedSnapshot::read(std::fopen((g_dir / fn).c_str(), "rb"), SnapshotKind::World, who, s)) return 0;
    for (auto& i : s.items) if (i.h == h) return s.items.size();
    return 0;
}
void rest() {  // everything given so far is on the disk, and the ticks after it have seen that
    slow_ms = 0;
    g_disk.wait();
    ticks(0.1);
}
int failed = 0;
void check(bool ok, const char* what) { std::printf("  %s: %s\n", ok ? "ok" : "FAILED", what); failed += !ok; }
// what the leaving branch of cc_doll_tick does with files, in its order
void close_f5(WorldSelf& w) { if (g_cc_dirty) cc_save(); wself_save(w); }
int main(int, char** v) {
    g_dir = v[1];
    const auto lucia = g_dir / "lucia.txt", jason = g_dir / "jason.txt";
    std::ofstream(jason) << modmee::Document::header << "\nsize 1.0000\nskin 7\n" << modmee::Document::trailer << "\n";
    WorldSelf her;
    her.who = PERSCHAR_LUCIA, her.size = 1.02f, her.loaded = true;
    for (uint32_t i = 1; i <= 12; ++i) her.items.push_back({0x100 + i, i}), her.ctl.emplace_back(0x900 + i, 0.5f);

    slow_ms = 250;
    const double plain = took([&] { close_f5(her); });
    std::printf("  F5 is closed, nothing was changed: %.1f ms\n", plain);
    edit(50);
    ticks(1.1);  // the save a second after an edit is on its way
    her.items[0].h = 0x777;
    edit(51);
    const double changed = took([&] { close_f5(her); });
    std::printf("  F5 is closed with changes while a save is on its way: %.1f ms\n", changed);
    ticks(0.2);
    rest();
    check(has(lucia, "skin 51") && !g_cc_dirty, "the last change is in the character's file");
    check(worn(PERSCHAR_LUCIA, 0x777) == 12, "the record of the one in the world has what was worn last");

    slow_ms = 250;
    for (uint32_t i = 1; i <= 3; ++i) {
        her.items[0].h = 0x7000 + i;
        edit(60 + int(i));
        took([&] { close_f5(her); });
        ticks(0.1);
    }
    rest();
    check(has(lucia, "skin 63") && worn(PERSCHAR_LUCIA, 0x7003) == 12, "opened and closed three times in a row: the third one stays");

    slow_ms = 250;
    edit(52);
    g_who_played = PERSCHAR_JASON;
    const double away = took([] { cc_who_sync(); });
    check(g_cc_skin == 7 && g_cc_who == PERSCHAR_JASON, "another character: Jason's own settings are there");
    g_who_played = PERSCHAR_LUCIA;
    const double back = took([] { cc_who_sync(); });
    check(g_cc_skin == 52 && !g_cc_dirty, "back before her file is written: her change is there");
    std::printf("  a change of the character: %.1f ms, back again: %.1f ms\n", away, back);
    ticks(0.2);
    rest();
    check(has(lucia, "skin 52") && has(jason, "skin 7") && cc_pending_files.empty(), "both files are right");
""" + (r"""
    std::printf("  longest tick, 250 ms for every answer of the disk: %.1f ms\n", longest);
    // reading another character's file is the one question left on the script thread: one file, once, when the character changes
    Spent::limit(plain < 8 && changed < 8 && back < 8, "the script thread never waits for a save");
    Spent::limit(away < 2 * 250 + 8, "a change of character waits for no save, only for the other one's own file");

    // the disk refuses: said once, kept, tried again; an older refusal does not speak for a newer save
    said.clear();
    refused = true;
    her.items[0].h = 0x8001;
    edit(70);
    close_f5(her);
    rest();
    ticks(12);
    int lines = 0;
    for (auto& s : said) lines += s.find("could not save") != std::string::npos;
    check(lines == 1 && worn(PERSCHAR_LUCIA, 0x7003) == 12 && (g_cc_dirty || g_cc_saving) && has(lucia, "skin 52"), "refused: said once, the files before stay whole");
    refused = false;
    for (int i = 0; i < 40; ++i) { ticks(0.2); g_disk.wait(); }
    check(worn(PERSCHAR_LUCIA, 0x8001) == 12 && has(lucia, "skin 70") && !g_cc_dirty && !g_records[0].newest, "and both are written once the disk takes them");
    slow_ms = 100;
    refused = true;
    g_cc_note.clear();
    edit(71);
    cc_save();
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    edit(72);
    cc_save();
    check(!!g_cc_saving && g_cc_lined_up.size() == 1, "two saves on their way, one behind the other");
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
    while (!g_cc_saving->done) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    refused = false;
    rest();
    check(has(lucia, "skin 72") && !g_cc_dirty && g_cc_note.empty() && cc_pending_files.empty(), "the first is refused, the newer one arrives: nothing is said, nothing is lost");

    // the end of a session: everything given is written before the code goes
    slow_ms = 50;
    her.items[0].h = 0x8002;
    edit(73);
    cc_save();
    edit(74);
    close_f5(her);
    cc_save_settle();
    g_disk.stop();
    check(has(lucia, "skin 74") && worn(PERSCHAR_LUCIA, 0x8002) == 12 && !g_cc_saving && g_cc_lined_up.empty(), "the last closing of a session is complete");
    her.items[0].h = 0x8003;
    slow_ms = 0;
    check(wself_save(her) && worn(PERSCHAR_LUCIA, 0x8003) == 12, "without the lane it is written at once");
""" if later else r"""
    std::printf("  longest tick, 250 ms for every answer of the disk: %.1f ms\n", longest);
    Spent::limit(longest < 8, "the script thread never waits for a save");
    g_disk.stop();
""") + r"""
    std::printf("%d failed\n", failed);
    return Spent::end(failed);
}
"""
if later:
    code = code.replace("saves_beside = false", "saves_beside = true")
base.run(code, "closing")
if later:  # the switch brings the old way back
    old = code.replace("saves_beside = true", "saves_beside = false")
    old = old[:old.index("    ticks(0.2);\n    rest();\n    check(has(lucia, \"skin 51\")")] + """    rest();
    std::printf("  saves_beside=0: %.0f ms\\n", changed);
    check(plain >= 250 && changed >= 250 && has(lucia, "skin 51") && worn(PERSCHAR_LUCIA, 0x777) == 12, "saves_beside=0 waits for the disk, as before");
    g_disk.stop();
    return failed != 0;
}
"""
    base.run(old, "closing_old")
leaving = base.cut("wself_snapshot(g_subj.who, d.ptr", "delete_ped(d.h)")
assert "cc_save()" not in leaving and re.search(r"if \(g_cc_dirty\)\s*cc_save\(\);[^\n]*\n[\s\S]{0,1500}wself_snapshot\(g_subj\.who, d\.ptr", creator), "the closing saves in another order than this test"
print("PASS closing F5 and changing the character never wait for a save")
