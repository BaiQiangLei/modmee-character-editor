#!/usr/bin/env python3
"""Teeth that came with another person's head (#137, look_teeth).

A whole look of the other sex brings its own teeth along with its head. Those teeth are made for that head and sit in it. Up
to 0.42.6 Modmee compared every head with the wearer's own one, as if the wearer's own teeth were behind it: with a woman's
look on Jason her teeth were moved by as much as a woman's mouth differs from his. The log of a player says so: the women's
teeth were worn, and they were moved.

The real teeth_fit_game.inc, with the stand-ins of tests/headsteal.py. look_teeth=0 has to do exactly what 0.42.6 did.
Given a second tree as its argument, the test reads the sources there (the red run on the tree before).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "src"
steal = (Path(__file__).resolve().parent / "headsteal.py").read_text(encoding="utf-8")


def text_of(name):
    return re.search(rf"\n{name} = r'''(.*?)\n'''\n", steal, re.S)[1]


game = (SRC / "teeth_fit_game.inc").read_text(encoding="utf-8")
harness = text_of("GAME")
harness = harness[:harness.index("int main()\n{")]
if "look_teeth" not in harness:  # a tree from before the switch
    harness = harness.replace("int head_mesh = 1, teeth_tuck = 0; } g_cfg;", "int head_mesh = 1, teeth_tuck = 0; bool look_teeth = false; } g_cfg;")
assert "bool look_teeth = false; } g_cfg;" in harness, "headsteal.py's settings changed"
if "g_tf_worn_teeth" not in game:  # before 0.42.7 nobody asked whose teeth are worn
    game += "\nint (*g_tf_worn_teeth)() = nullptr;\nconstexpr int TF_TEETH_NONE = -1, TF_TEETH_LUCIA = 0, TF_TEETH_JASON = 1, TF_TEETH_OTHER = 2;\n" \
            "int tf_teeth_piece(uint32_t, uint32_t) { return TF_TEETH_NONE; }\n"
code = harness.replace("@@HEADS@@", text_of("HEADS")).replace("@@HEAD3D@@", text_of("HEAD3D")).replace("@@GAME@@", game) + r'''
int g_teeth = TF_TEETH_NONE, g_asked = 0;
bool still(uint32_t who) { return !tf_fit_for(who); }
// Jason in a woman's whole look: her head on his body, read off the body (it is not of the finder's kind)
void her_look(const std::vector<double>& head, bool lucia_known, bool jason_known, const FmBlob& lucia, const FmBlob& jason)
{
    g_tf = TfState{};
    g_log.clear();
    g_who_played = g_cc_who = PERSCHAR_JASON, g_look = -1, g_wear.face = {}, g_look_sex = 1;
    g_fm_blobs.clear();
    if (lucia_known) g_fm_blobs.push_back(lucia);
    if (jason_known) g_fm_blobs.push_back(jason);
    g_fmh[0] = g_fmh[1] = {};
    if (jason_known) { FmHead h; fm_take(h, jason); g_fmh[1] = h; }
    g_foreign = false;
    tick();
    g_worn = head, g_worn_calls = 0, g_foreign = true;
    g_look = 1;  // Mia
    g_fs_dirty = false, g_asked = 0;
    for (int i = 0; i < 6; ++i) { g_now += 1; tick(); }
}
int main()
{
    // Lucia's own head, Jason's own (his mouth sits elsewhere against the eyes), and Mia's, which is shaped as Lucia's
    const FmBlob lucia = blob(0x10000, head(), 1), jason = blob(0x40000, head(0.047f, 0.002f), 2);
    const std::vector<double> mia = head3d(0.040f, 0.f, 0.f, 0.f, 0.02f), eva = head3d(0.043f, 0.001f);
    g_tf_worn_foreign = [](int) { return g_foreign; };
    g_tf_worn_teeth = [] { ++g_asked; return g_teeth; };
    // whose teeth a piece is: the two leads' own by their number, any other by its place
    CHECK(tf_teeth_piece(0x9a20772d, 0) == TF_TEETH_LUCIA && tf_teeth_piece(0x9bb292b4, 0) == TF_TEETH_JASON);
    CHECK(tf_teeth_piece(0x1234, facecopy::P_TEETH) == TF_TEETH_OTHER && tf_teeth_piece(0x1234, facecopy::P_HEAD) == TF_TEETH_NONE && tf_teeth_piece(0, facecopy::P_TEETH) == TF_TEETH_NONE);

    // look_teeth=0: as in 0.42.6, her own teeth are moved, and nobody asks whose they are
    g_teeth = TF_TEETH_LUCIA;
    her_look(mia, true, true, lucia, jason);
    const teethfit::Fit* f = tf_fit_for(PERSCHAR_JASON);
    CHECK(f && f->top_up > 0.004f && g_asked == 0 && logged("Mia's mouth is") && logged("than Jason's own") && !logged("T-HB7"));
    const teethfit::Fit before = f ? *f : teethfit::Fit{};

    // look_teeth=1: her teeth came with her head and sit in it: nothing moves
    g_cfg.look_teeth = true;
    her_look(mia, true, true, lucia, jason);
    if (!still(PERSCHAR_JASON)) {
        printf("FAIL: with a woman's look on Jason her own teeth are moved %.1f mm, as if they were his\n", tf_fit_for(PERSCHAR_JASON)->top_up * 1000.f);
        return 1;
    }
    CHECK(g_tf.on && !g_tf.proxy && g_tf.mesh && g_asked >= 1 && g_asked <= 7);
    CHECK(logged("Mia's mouth is where Lucia's own is") && logged("GUESS T-HB7: the teeth came with the head, so Lucia's head is the measure and not Jason's"));
    CHECK(g_tf.note.find("Mia's mouth is where Lucia's is - nothing to move") != std::string::npos);
    // the same once more: nothing is bound again
    g_fs_dirty = false;
    for (int i = 0; i < 20; ++i) { g_now += 1; tick(); }
    CHECK(!g_fs_dirty && g_worn_calls == 1);
    // a woman's head that is shaped a little differently: only that much, not the way from Jason
    her_look(eva, true, true, lucia, jason);
    f = tf_fit_for(PERSCHAR_JASON);
    CHECK(f && std::fabs(f->top_up + 0.003f) < 0.0012f && logged("than Lucia's own"));

    // Lucia's head has not been in memory: there is nothing to compare with, and nothing moves (0.42.6 moved them)
    her_look(mia, false, true, lucia, jason);
    CHECK(still(PERSCHAR_JASON) && !g_tf.on && logged("made for a woman's head; Lucia's own has not been in memory") && g_tf.note.find("came with the head") != std::string::npos);
    // it comes into memory later: measured then, still nothing to move
    g_fm_blobs.push_back(lucia);
    for (int i = 0; i < 8; ++i) { g_now += 1; tick(); }
    CHECK(still(PERSCHAR_JASON) && g_tf.on && g_tf.own[0].ok);

    // teeth of neither lead: a woman's look means teeth made for a woman
    g_teeth = TF_TEETH_OTHER;
    her_look(mia, true, true, lucia, jason);
    CHECK(still(PERSCHAR_JASON) && logged("Mia's mouth is where Lucia's own is"));
    // nobody can say whose teeth they are, or he has his own: as before, to the last digit
    for (const int t : {TF_TEETH_NONE, TF_TEETH_JASON}) {
        g_teeth = t;
        her_look(mia, true, true, lucia, jason);
        f = tf_fit_for(PERSCHAR_JASON);
        CHECK(f && *f == before && logged("than Jason's own") && !logged("T-HB7"));
    }
    // the look goes on before its teeth do: his own ones are fitted until hers are there, then nothing moves any more
    g_teeth = TF_TEETH_JASON;
    her_look(mia, true, true, lucia, jason);
    CHECK(!still(PERSCHAR_JASON));
    g_teeth = TF_TEETH_LUCIA, g_fs_dirty = false;
    for (int i = 0; i < 3; ++i) { g_now += 1; tick(); }
    CHECK(still(PERSCHAR_JASON) && g_fs_dirty);
    // the head cannot be read off the body: the stand-in for a woman's head is the head her teeth are made for
    her_look({}, true, true, lucia, jason);
    CHECK(still(PERSCHAR_JASON) && g_tf.on && g_tf.proxy && logged("Lucia's head stands in for a woman's head"));

    // the other direction: a man's whole look on Lucia, with his teeth
    const auto his_look = [&](int teeth) {
        g_tf = TfState{};
        g_log.clear();
        g_who_played = g_cc_who = PERSCHAR_LUCIA, g_look = -1, g_look_sex = 2;
        g_fm_blobs = {lucia, jason};
        wear_head(lucia);
        g_foreign = false;
        tick();
        g_worn = head3d(0.047f, 0.002f, 0.f, 0.f, -0.02f), g_worn_calls = 0, g_foreign = true, g_look = 0, g_teeth = teeth;
        for (int i = 0; i < 6; ++i) { g_now += 1; tick(); }
    };
    his_look(TF_TEETH_JASON);
    CHECK(still(PERSCHAR_LUCIA) && logged("Andy's mouth is where Jason's own is"));
    his_look(TF_TEETH_LUCIA);  // Copy -> Head of a man: her own teeth stay in, and they do have to move
    CHECK(tf_fit_for(PERSCHAR_LUCIA) && tf_fit_for(PERSCHAR_LUCIA)->top_up < -0.004f && logged("than Lucia's own"));

    // his own head again: whose teeth were worn is forgotten with it
    g_teeth = TF_TEETH_LUCIA;
    her_look(mia, true, true, lucia, jason);
    g_look = -1, g_foreign = false;
    tick();
    CHECK(still(PERSCHAR_JASON) && g_tf.teeth == TF_TEETH_NONE && logged("Jason's own head again"));
    printf("%s: %d checks passed, %d failed\n", fail_n ? "FAIL" : "PASS", pass_n, fail_n);
    return fail_n ? 1 : 0;
}
'''
if "int teeth = -1;" not in game:  # (the tree before: no such field)
    code = code.replace(" && g_tf.teeth == TF_TEETH_NONE", "")
# the played body's pieces are what is asked, once a second at most, and the switch is off in a new settings file
plugin = (SRC / "plugin.cpp").read_text(encoding="utf-8")
compiler = shutil.which("clang++") or shutil.which("g++")
with tempfile.TemporaryDirectory() as tmp:
    cpp, exe = Path(tmp) / "t.cpp", Path(tmp) / "t"
    cpp.write_text(code, encoding="utf-8")
    made = subprocess.run([compiler, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Wno-unused-function", "-Wno-unused-const-variable", "-Wno-missing-field-initializers",
                           "-fsanitize=address,undefined", f"-I{SRC}", str(cpp), "-o", str(exe)], capture_output=True, text=True)
    if made.returncode:
        sys.exit("FAIL look_teeth does not build\n" + made.stderr[-4000:])
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    print(ran.stdout.strip())
    if ran.returncode:
        sys.exit(ran.stderr[-2000:] or 1)
assert "bool look_teeth = false;" in plugin and "g_tf_worn_teeth = []() -> int {" in plugin and "capture(ped)" in plugin[plugin.index("g_tf_worn_teeth = []() -> int {"):][:400]
