"""The glow behind F5's loading cover, on Windows and on Wine (#74, Linux).

Two covers of F5 (somebody is loaded, pictures are taken) have a faint glow: a gradient of one colour that is 10 of 100 solid in the
middle and nothing at its end. Direct2D wants its colour as it is and multiplies it by its see-through-ness itself. Wine's Direct2D
(seen with Wine 9) does not: the whole view behind the cover became a solid pink. The shipped colours go here through both ways of
mixing them, and what comes out has to be the same.
"""
import re

from _steady_fixture import cut, run, src

shop = (src / "shopui.inc").read_text()
stops = re.findall(r"const D2D1_GRADIENT_STOP \w+\[\d\] = (\{.+\});", shop)
assert len(stops) >= 2, "shopui.inc has gradients"
# what Wine draws too much of a see-through colour is the part of it that Direct2D takes away: more than one of 255 can be seen
faint = []
for s in stops:
    for r, g, b, a in re.findall(r"ColorF\(([\d.]+)f?, *([\d.]+)f?, *([\d.]+)f?, *([\d.]+)f?\)", s):
        if max(float(r), float(g), float(b)) * (1 - float(a)) > 1 / 255:
            faint.append(s)
    if re.search(r"ColorF\((\w+)\.r, *\1\.g, *\1\.b,(?! *1\))", s):
        faint.append(s)
glows = [s for s in stops if "0.10f" in s or "0.08f" in s]
assert len(glows) == 2, "the two covers with a glow"
have = "D2D1_COLOR_F su_glow(" in shop
col = cut(shop, "struct SuCol {", "};") + "};\n"
gold = re.search(r"SU_GOLD\{([^}]+)\}", shop)[1]
pink = re.search(r"SU_PINK\{([^}]+)\}", shop)[1]
glow = "inline D2D1_COLOR_F su_glow(" + cut(shop, "inline D2D1_COLOR_F su_glow(", "\n}\n")[len("inline D2D1_COLOR_F su_glow("):] + "\n}\n" if have else ""
program = r"""
#include <cmath>
#include <cstdio>
#include <cstring>
struct D2D1_COLOR_F { float r, g, b, a; };
struct D2D1_GRADIENT_STOP { float position; D2D1_COLOR_F color; };
namespace D2D1 { D2D1_COLOR_F ColorF(float r, float g, float b, float a = 1) { return {r, g, b, a}; } }
bool on_wine = false;
const char* pp_wine() { return on_wine ? "9.0" : nullptr; }
""" + col + f"constexpr SuCol SU_GOLD{{{gold}}}, SU_PINK{{{pink}}};\n" + glow + r"""
int wrong = 0;
int main(int argc, char** argv)
{
    on_wine = argc > 1;
    const SuCol gc = SU_PINK;
    const D2D1_GRADIENT_STOP all[2][2] = {
        """ + ",\n        ".join(glows) + r"""};
    const SuCol want[2] = {glow_of(0), glow_of(1)};
    for (int n = 0; n < 2; ++n)
        for (int k = 0; k <= 10; ++k) {  // from the middle to the end
            const float t = k / 10.f;
            const auto mix = [&](float D2D1_COLOR_F::*c) { return all[n][0].color.*c * (1 - t) + all[n][1].color.*c * t; };
            const float a = mix(&D2D1_COLOR_F::a), solid = (n ? .08f : .10f) * (1 - t), back = .03f;  // over the cover's near black
            const float out[3] = {mix(&D2D1_COLOR_F::r) * (on_wine ? 1 : a) + back * (1 - a), mix(&D2D1_COLOR_F::g) * (on_wine ? 1 : a) + back * (1 - a), mix(&D2D1_COLOR_F::b) * (on_wine ? 1 : a) + back * (1 - a)};
            const float right[3] = {want[n].r * solid + back * (1 - solid), want[n].g * solid + back * (1 - solid), want[n].b * solid + back * (1 - solid)};
            for (int i = 0; i < 3; ++i)
                if (std::fabs(out[i] - right[i]) > .004f && ++wrong < 6)
                    printf("FAILED: %s, %s, %d of 10 from its middle: colour %d is %.0f of 255, not %.0f\n", n ? "pictures are taken" : "somebody is loaded", on_wine ? "Wine" : "Windows", k, i, out[i] * 255, right[i] * 255);
            // on Windows: not a digit differs from what 0.42.7 hands over
            if (!on_wine && (all[n][0].color.r != want[n].r || all[n][0].color.g != want[n].g || all[n][0].color.b != want[n].b || all[n][0].color.a != (n ? .08f : .10f) || all[n][1].color.r != want[n].r || all[n][1].color.a != 0)) ++wrong, puts("FAILED: another colour on Windows");
        }
    if (!wrong) printf("PASS the glow of both covers comes out the same on %s\n", on_wine ? "Wine" : "Windows");
    return wrong != 0;
}
"""
program = program.replace("const SuCol want[2] = {glow_of(0), glow_of(1)};", "const SuCol want[2] = {" + ", ".join("SU_GOLD" if "SU_GOLD" in g else "gc" for g in glows) + "};")
run({"glow": (program, [(), ("wine",)])})
assert not faint, "a see-through colour in a gradient has to go through su_glow(), or Wine draws it solid: " + " | ".join(faint)
