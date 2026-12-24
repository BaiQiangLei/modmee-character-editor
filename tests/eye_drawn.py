"""Is an eye colour that is on also drawn? (0.42.5, #135: Jason; modmee.ini: eye_follow, eye_facts.)

"4/4 readback 1" and "verified apply" stood in the log of two runs in which no picture showed a colour on Jason's own eyes: the
texture was loaded and stood on the actor's three materials, but nothing looked at what the game draws. The game notes the number of
the running frame on every material it draws with; Modmee reads that now. Here the game of eye_again.py also draws: with the actor's
own copy of the material, or with the one that belongs to the model itself, which everybody who wears that model shares.
What this cannot say: which of the two the real game does with Jason. That is one line in the log of the next run.
0.42.6: that run said "our copy", and the picture showed no colour all the same. So the facts also have to name every other piece of
the actor that has an iris, whatever texture is on it (case second), and the numbers of the material (case numbers).
"""
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

here = Path(__file__).resolve().parent
again = {"__file__": str(here / "eye_again.py")}
exec(compile((here / "eye_again.py").read_text().split("\ndef main():")[0], "eye_again.py", "exec"), again)
src = again["src"]
new = (src / "iris_drawn.inc").exists()
game = again["fixture"]


def swap(a, b, need=True):
    global game
    assert game.count(a) == 1 or not need and not game.count(a), (game.count(a), a)
    game = game.replace(a, b)


swap("std::initializer_list<uint8_t>) { return false; }", "std::initializer_list<uint8_t>) { return notes; }", need=False)
swap("namespace iris_live {\nconstexpr int A_APPLY", "bool notes = true;  // this game's code is the one that notes the frame\nnamespace iris_live {\nconstexpr int A_APPLY")
# the number of the running frame stands in the game's own memory
swap("#define IRIS_AT(rva) uintptr_t(&game_sets)", """uint32_t* const frames = reinterpret_cast<uint32_t*>(memory + 0x180);
uintptr_t iris_at(uintptr_t rva) { return rva == 0xa9437ac ? uintptr_t(frames) : uintptr_t(&game_sets); }
#define IRIS_AT(rva) iris_at(rva)""")
# a material that was drawn gets new words, whose frame is 0
swap("    put(par + 32, tagged); put(words, next_id++);\n}\nvoid game_sets", """    put(par + 32, tagged);
    uint32_t drawn = 0; rd(desc + 8, drawn);
    if (drawn) { words = room(16); put(desc, words); put(desc + 8, 0u); }
    put(words, next_id++);
}
void game_sets""")
# the model has a whole material of its own, one for all who wear it
swap("// ---- the game draws somebody: a new list", """std::map<uint64_t, uintptr_t> models;    // eye piece and detail level -> the model's own group
uintptr_t new_group(uintptr_t texture) {
    const auto group = room(32), shp = room(16), sh = room(64), effp = room(16), eff = room(96), par = room(48), desc = room(32), words = room(16), map = room(16), defs = room(16);
    put(group + 24, uint16_t(1)); put(group + 16, shp); put(shp, sh);
    put(sh, effp); put(effp, eff); put(sh + 16, par); put(sh + 48, desc); put(desc, words);
    put(eff, uint8_t(0)); put(eff + 1, uint8_t(7)); put(eff + 4, uint8_t(1)); put(eff + 8, map); put(eff + 80, defs);
    put(defs, 0xc8e8c282u); put(defs + 8, uint16_t(4)); put(defs + 12, uint8_t(0)); put(map + 4, uint8_t(0));
    put(par + 32, TAG | texture); put(words, next_id++);
    return group;
}
// ---- the game draws somebody: a new list""")
swap("put(mesh + 16, room(16));", """if (eye) { auto& own = models[uint64_t(pieces[i]) << 8 | k]; if (!own) own = new_group(pieces[i] == LUCIA_EYE ? LUCIAS : JASONS); put(mesh + 16, own); }
            else put(mesh + 16, room(16));""")
# only eyes have an iris; SECOND is another pair of eyes, a piece Modmee knows nothing about, with a texture it does not know
swap("std::map<uintptr_t, uint32_t> eye_of;", "constexpr uint32_t SECOND = 0x55;\nstd::map<uintptr_t, uint32_t> eye_of;")
swap("            put(par + 32, TAG | (eye ? texture : 0x7000)); put(words, next_id++);\n", """            put(par + 32, TAG | (eye ? texture : pieces[i] == SECOND ? OTHER : 0x7000)); put(words, next_id++);
            if (!eye && pieces[i] != SECOND) put(defs, 0x11111111u);
""")
swap("std::vector<uint32_t> clothes(uint32_t who, bool mask) {", "bool second;\nstd::vector<uint32_t> clothes(uint32_t who, bool mask) {")
swap("if (mask) v.push_back(0x777); return v; }", "if (mask) v.push_back(0x777); if (second) v.push_back(SECOND); return v; }")
game = game[:game.index("// A mask from the game's own wheel")]
game = game.replace("void one() {                             // one picture of the game, 60 in a second\n", """// What the game draws the eyes of the played character and of F5's copy with, nearest detail level only
enum With { COPY, MODEL, BOTH, NOTHING } with = COPY;
uintptr_t own_shader(uint32_t who, unsigned k) { return ptr(ptr(models[uint64_t(who == 1 ? LUCIA_EYE : JASON_EYE) << 8 | k] + 16)); }
void draw(uintptr_t sh) { put(ptr(sh + 48) + 8, *frames); }
void game_draws() {
    *frames += 1;
    for (const auto p : {me, g_cc.open ? doll : uintptr_t(0)}) {
        if (!p || with == NOTHING) continue;
        unsigned k = 0;
        each_eye(p, [&](uintptr_t sh) { if (k++ == 2 && with != MODEL) draw(sh); });
        const auto data = ptr(ptr(p + 40) + 0x150);
        for (unsigned i = 0; i < at<uint32_t>(data + 28); ++i)
            if (at<uint32_t>(ptr(data + 32) + 272 * i + 16) == SECOND) draw(ptr(ptr(ptr(ptr(data + 48) + 80 * i + 48 + 8) + 16)));
        if (with != COPY) draw(own_shader(eye_of[p] == LUCIA_EYE ? 1 : 2, 2));
    }
}
void one() {                             // one picture of the game, 60 in a second
    game_draws();
""") + r"""
bool on_model(uint32_t who, int rgb) { return (ptr(ptr(own_shader(who, 2) + 16) + 32) & ~TAG) == (rgb < 0 ? own(who) : uintptr_t(0x9000000 + rgb)); }
void choose(int rgb, int act) { material_rgb::irisColour.rgb = rgb; press(act); }
const char* VERIFIED = "verified apply";

// The usual one (Lucia in the test runs): the game draws with the actor's copy.
void drawn(uint32_t who) {
    game_starts(who);
    want(said("is drawn (frame") == 1 && !said("IRIS facts"), "the log says once that the colour is drawn");
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3);
    want(said(VERIFIED) == 1 && saved_rgb(who) == 0x202020, "Apply: saved, and verified because it is drawn");
    f5(false); seconds(5);
    want(shows(me, 0x202020) && on_model(who, -1) && !said("NOT drawn"), "the character has it, the model's own material was never touched");
}
// Jason, if the suspicion is right: the game draws with the model's own material.
void silent(uint32_t who) {
    with = MODEL; game_starts(who);
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3);
    want(saved_rgb(who) == 0x202020, "Apply is saved");
    want(!said(VERIFIED), "the log does not call it verified when the game draws these eyes with something else");
#ifdef NEW
    want(said("bound but NOT drawn") >= 1 && said("does NOT draw the preview's eyes") == 1, "it says that the colour is not drawn");
    want(g_note.find("does not draw these eyes") != std::string::npos, "F5 says so too");
    want(said("model's own") >= 1 && said("IRIS facts 1:") >= 5 && !said("IRIS facts 3:"), "the facts stand in the log, for two colours at most");
    want(on_model(who, -1), "eye_follow=0: the model's own material is not touched");
#endif
}
#ifdef NEW
void follow(uint32_t who) {
    g_cfg.eye_follow = true; with = MODEL; game_starts(who);
    want(on_model(who, COLOUR[who]) && said("the colour goes there too") == 1, "eye_follow=1: the colour goes on the material the game draws with");
    want(said("is drawn (frame") == 1 && said("with the model's own material") >= 1, "and the log says that it is drawn now");
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3);
    want(on_model(who, 0x202020) && said(VERIFIED) == 1, "another colour in F5 goes there at once, Apply is verified");
    f5(false); seconds(5);
    want(on_model(who, 0x202020) && shows(me, 0x202020), "it stays there after F5 closed");
    choose(0, A_RESET); f5(true); choose(0, A_RESET); seconds(2); f5(false); seconds(5);
    want(saved_rgb(who) < 0 && on_model(who, -1) && g_taken.empty(), "the game's colour in F5: the model's own material has the game's texture again");
}
// Not the texture of these eyes (another mod, another look): left alone.
void foreign(uint32_t who) {
    g_cfg.eye_follow = true; with = MODEL; in(0.05, [who] { on_material(own_shader(who, 2), TAG | OTHER); });
    game_starts(who);
    want((ptr(ptr(own_shader(who, 2) + 16) + 32) & ~TAG) == OTHER, "a texture on the model's own material that is not the game's one for these eyes is not replaced");
    want(!said("the colour goes there too") && said("bound but NOT drawn") == 1, "and the log does not say that the colour is seen");
    want(g_taken.empty(), "nor are the model's other detail levels, which nobody sees");
}
void both(uint32_t who) {
    with = BOTH; game_starts(who);
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3);
    want(!said(VERIFIED) && !said("NOT drawn") && said("whether it shows is not known") >= 1, "drawn with both: neither verified nor called missing");
    want(g_note.find("does not draw") == std::string::npos, "F5 does not say that it is missing");
}
void nothing(uint32_t who) {
    with = NOTHING; game_starts(who);
    want(said("nothing of these eyes was drawn for 3 s") == 1 && !said("NOT drawn"), "nobody sees the eyes: said once, no claim");
    with = COPY; seconds(3);
    want(said("is drawn (frame") == 1, "and answered as soon as they are drawn");
}
void unknown(uint32_t who) {
    notes = false; with = MODEL; game_starts(who);
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3); f5(false); seconds(5);
    want(shows(me, 0x202020) && saved_rgb(who) == 0x202020, "a game that does not say what it draws: colours work as before");
    want(!said(VERIFIED) && !said("NOT drawn") && !said("is drawn") && said("is not known") == 1, "and the log claims nothing");
}
void asked(uint32_t who) {
    g_cfg.eye_facts = true; game_starts(who);
    f5(true); for (int i = 1; i < 14; ++i) { choose(0x010101 * (1 + i % 5), A_PREVIEW_RGB); seconds(2.5); }  // (five colours again and again: only six new ones may be tried)
    want(said("it is drawn. Frame") == 8 && !said("IRIS facts 9:"), "eye_facts=1: facts for a colour that works too, eight at most");
}
// Two pairs of eyes in one place, and the game shows the other one: every line about the known pair is right, and no colour is seen.
void another(uint32_t who) {
    g_cfg.eye_facts = second = true; game_starts(who);
    want(said("is drawn (frame") == 1, "the known eyes are drawn with the colour");
    want(said("also on piece 4 item 00000055 C own copy shader 0 slot 4: another, AN IRIS OF ITS OWN, drawn in frame ") == 1, "the piece with another iris is named");
    want(said("AN IRIS OF ITS OWN, drawn in frame ") == 3 && said("AN IRIS OF ITS OWN, drawn in frame 0") == 2, "and the detail level of it that the game draws has a frame");
    want(!said("no other piece of this actor has an iris"), "and the log does not say that there is none");
}
void alone(uint32_t who) {
    g_cfg.eye_facts = true; game_starts(who);
    want(said("no other piece of this actor has an iris (") == 1 && !said("AN IRIS OF ITS OWN"), "no second pair of eyes: the log says so");
    want(said("IRIS facts 1: built from item") == 1, "and what the piece was built from");
}
// The numbers of the material, read the way the game reads one.
void numbers(uint32_t who) {
    g_cfg.eye_facts = true; game_starts(who);
    int k = 0;
    each_eye(me, [&](uintptr_t sh) {
        const auto old = ptr(sh), eff = ptr(old), object = room(0xc90), table = room(256), defs = room(48), blocks = room(64), block = room(256);
        for (int i = 0; i < 16; i += 8) put(defs + i, at<uint64_t>(ptr(eff + 80) + i));
        put(defs + 16, 0xabcd1234u); put(defs + 24, uint16_t(5)); put(defs + 26, uint16_t(1)); put(defs + 28, uint8_t(3));
        put(defs + 32, 0x77777777u); put(defs + 40, uint16_t(0)); put(defs + 42, uint16_t(0)); put(defs + 44, uint8_t(2));   // (something else than a number)
        put(table, uint16_t(3)); put(table + 24 * 3 + 24 * 1 + 12, uint16_t(0x44));
        put(blocks + 8 * 5, block); put(block + 0x44, 0.625f + float(k++));
        put(sh + 8, blocks); put(object + 0xc88, table); put(eff + 80, defs); put(eff + 4, uint8_t(3)); put(object, eff); put(sh, object);
    });
    f5(true); seconds(3); choose(0x202020, A_APPLY); seconds(3); f5(false); seconds(5);
    want(shows(me, 0x202020), "the colour is on");
    want(said(": numbers abcd1234=2.625") == 1 && !said("77777777"), "the numbers of the nearest detail level stand in the log, and nothing else");
}
#endif

int main(int, char** v) {
    const std::string c = v[1]; const uint32_t who = uint32_t(atoi(v[2]));
    if (c == "drawn") drawn(who);
    else if (c == "silent") silent(who);
#ifdef NEW
    else if (c == "follow") follow(who);
    else if (c == "foreign") foreign(who);
    else if (c == "both") both(who);
    else if (c == "nothing") nothing(who);
    else if (c == "unknown") unknown(who);
    else if (c == "asked") asked(who);
    else if (c == "second") another(who);
    else if (c == "alone") alone(who);
    else if (c == "numbers") numbers(who);
#endif
    else return 9;
    if (bad || (v[3] && !strcmp(v[3], "log"))) for (const auto& l : lines) printf("      %s\n", l.c_str());
    return bad != 0;
}
"""


def main():
    cases = [(c, w) for c in ("silent",) for w in (1, 2)]
    if new:
        cases += [(c, w) for c in ("drawn", "follow", "foreign", "both", "nothing", "unknown", "asked", "second", "alone", "numbers") for w in (1, 2)]
    wanted = sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="modmee-eye-drawn-") as tmp:
        t = Path(tmp)
        (t / "t.cpp").write_text(game)
        subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-Wno-unused-function", "-Wno-unused-parameter", "-Wno-unused-variable", "-Wno-unused-but-set-variable",
                        "-Wno-missing-field-initializers", "-Wno-ignored-attributes", "-Wno-return-type", "-Wno-dangling-else", "-I", str(src),
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", *(["-DNEW"] if new else []), str(t / "t.cpp"), "-o", str(t / "eye"), "-lpthread"], check=True)

        def run(case):
            return case, subprocess.run([str(t / "eye"), case[0], str(case[1]), *(["log"] if wanted else [])], capture_output=True, text=True, timeout=100)
        with ThreadPoolExecutor(4) as jobs:
            done = list(jobs.map(run, [c for c in cases if not wanted or c[0] in wanted]))
    red = 0
    for (name, who), r in done:
        print(f"{'ok' if not r.returncode else 'FAILED'} {name} {who}")
        print(r.stdout + r.stderr, end="")
        red += r.returncode != 0
    if red:
        raise SystemExit(f"{red} of {len(done)} cases failed" + ("" if new else " (0.42.4 and earlier: nothing looks at what the game draws)"))
    print(f"eye drawn: PASS, {len(done)} cases")


main()
