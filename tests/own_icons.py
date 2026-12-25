"""F5's signs where Windows' fonts are missing (#74, Linux: Wine, Proton).

F5 takes its signs from two fonts of Windows, Segoe MDL2 Assets and Segoe UI Emoji. Without them every sign was an empty box: on
the rail, on the buttons, on the cards. Now Modmee has a drawing of its own for each. Here every sign that stands in shopui.inc is
looked up and really drawn, in the sizes F5 uses, and the shipped code around it runs on a small Direct2D: with the fonts there
(Windows) none of the drawings is used, without them all of them are.
"""
import re

from _steady_fixture import cut, run, src

shop = (src / "shopui.inc").read_text()
words = re.compile(r'(?<!\w)L"((?:[^"\\\n]|\\.)*)"')
code = re.sub(r"(?m)^\s*//.*$", "", shop)
used = {}
for m in words.finditer(code):
    text = re.sub(r"\\x([0-9A-Fa-f]{1,4})|\\u([0-9A-Fa-f]{4})|\\U([0-9A-Fa-f]{8})", lambda e: chr(int(e[1] or e[2] or e[3], 16)), m[1])
    text = text.encode("utf-16", "surrogatepass").decode("utf-16")
    for ch in text:
        if ord(ch) > 0x2000 and ord(ch) != 0xFE0F:
            used.setdefault(ord(ch), code.count("\n", 0, m.start()) + 1)
assert len(used) >= 60, f"only {len(used)} signs found in shopui.inc: this check does not see them any more"
own = src / "own_icons.inc"
assert own.is_file(), f"F5 has {len(used)} signs, and every one of them comes from a font of Windows: without the font it is an empty box"
table = own.read_text()
have = [int(c, 16) for c in re.findall(r"(?m)^    \{0x([0-9A-F]{4,5}), \"", table)]
assert len(have) == len(set(have)), "a sign has two drawings"
missing = [f"{c:X} (shopui.inc, about line {used[c]})" for c in sorted(used) if c not in have]
assert not missing, "no drawing of our own for: " + ", ".join(missing)
assert not [c for c in have if c not in used], "a drawing nobody uses: " + ", ".join(f"{c:X}" for c in have if c not in used)
assert not re.search(r"(?i)\.ttf|\.otf|AddFontResource|CreateCustomFontFileReference", table), "no font file"

drawn = r"""
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <vector>
#include "own_icons.inc"
int main() {
    int bad = 0, n = 0;
    std::vector<std::vector<unsigned char>> all;
    std::vector<unsigned char> m;
    for (const own_icons::Icon& i : own_icons::TABLE) {
        ++n;
        for (const int px : {12, 16, 21, 28, 36, 54, 72, 128}) {
            const auto say = [&](const char* what) { ++bad, printf("FAILED: %X at %d points: %s\n", static_cast<unsigned>(i.code), px, what); };
            if (!own_icons::points(i.draw, px, m) || m.size() != static_cast<size_t>(px) * px) { say("its drawing cannot be read"); continue; }
            double ink = 0, edge = 0;
            for (int y = 0; y < px; ++y)
                for (int x = 0; x < px; ++x) {
                    const double v = m[static_cast<size_t>(y) * px + x] / 255.;
                    ink += v;
                    if (!x || !y || x == px - 1 || y == px - 1) edge += v;
                }
            if (ink < 0.02 * px * px) say("next to nothing of it can be seen");
            if (ink > 0.85 * px * px) say("a filled square");
            if (px >= 28 && edge > 0.14 * 4 * px) say("cut off at the edge");
            if (px == 36) all.push_back(m);
        }
        if (own_icons::find(i.code) != &i) ++bad, printf("FAILED: %X is not found\n", static_cast<unsigned>(i.code));
    }
    for (size_t a = 0; a < all.size(); ++a)
        for (size_t b = a + 1; b < all.size(); ++b) {
            double off = 0;
            for (size_t k = 0; k < all[a].size(); ++k) off += std::abs(all[a][k] - all[b][k]) / 255.;
            if (off < 10) ++bad, printf("FAILED: %X and %X look the same (%.1f points of 1296 differ)\n", static_cast<unsigned>(own_icons::TABLE[a].code), static_cast<unsigned>(own_icons::TABLE[b].code), off);
        }
    for (const char* no : {"", "s1", "L 3 3 s1", "M 1", "Q 1 2 s1", "M 1 1 L 2 2 s"})  // a broken line of text is no picture, and no crash
        if (own_icons::points(no, 16, m) && std::any_of(m.begin(), m.end(), [](unsigned char v) { return v != 0; })) ++bad, printf("FAILED: \"%s\" was drawn\n", no);
    if (own_icons::find(U'A') || own_icons::find(0)) ++bad, puts("FAILED: a letter has a drawing");
    if (!bad) printf("PASS %d signs of F5 have a drawing of our own, in 8 sizes, no two alike\n", n);
    return bad != 0;
}
"""

# ---- the shipped code between F5 and the drawings, on a small Direct2D
panel = (src / "own_icons_panel.inc").read_text()
wtext = cut(shop, "    void wtext(SuFont f, const wchar_t* s,", "        g_su.fmt[f]->SetTextAlignment(") + "        ++from_font;\n    }\n"
fams = re.findall(r'^        \{L"(Segoe[^"]*|Bahnschrift[^"]*)",', cut(shop, "bool su_fonts(float s)", "for (int i = 0; i < SF_N; ++i)"), re.M)
assert len(fams) >= 15 and "oi_family(d[i].fam)" in shop, "F5's words ask for the font that is there"
kinds = cut(shop, "enum SuFont", "};") + "};\n"
around = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>
#include <unordered_map>
#include <vector>
using UINT32 = uint32_t; using BOOL = int; using HRESULT = int; constexpr int TRUE = 1, FALSE = 0;
#define FAILED(x) ((x) < 0)
bool wine = false; const char* pp_wine() { return wine ? "11.0" : nullptr; }
std::vector<std::wstring> fonts; int asked = 0, from_font = 0, made = 0, gone = 0, given = 0; std::string said;
void logf(const char* f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); said += b; }
struct IDWriteFontCollection { HRESULT FindFamilyName(const wchar_t* n, UINT32*, BOOL* there) { ++asked; *there = std::find(fonts.begin(), fonts.end(), n) != fonts.end(); return 0; } } system_fonts;
struct Dw { bool works = true; HRESULT GetSystemFontCollection(IDWriteFontCollection** all, BOOL) { if (!works) return -1; ++given; *all = &system_fonts; return 0; } } dw;
struct Fmt { float px = 20; float GetFontSize() { return px; } } fmt;
struct D2D1_COLOR_F { float r, g, b, a; };
struct ID2D1Bitmap { int px = 0; std::vector<uint32_t> p; };
struct D2D1_BITMAP_PROPERTIES {}; struct Size { uint32_t w, h; }; struct Rect { float l, t, r, b; };
constexpr int DXGI_FORMAT_B8G8R8A8_UNORM = 87, D2D1_ALPHA_MODE_PREMULTIPLIED = 1, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR = 1;
namespace D2D1 { D2D1_COLOR_F ColorF(float r, float g, float b, float a = 1) { return {r, g, b, a}; } int PixelFormat(int, int how) { return how; }
    D2D1_BITMAP_PROPERTIES BitmapProperties(int how) { assert(how == D2D1_ALPHA_MODE_PREMULTIPLIED); return {}; } Size SizeU(uint32_t w, uint32_t h) { return {w, h}; } Rect RectF(float l, float t, float r, float b) { return {l, t, r, b}; } }
struct ID2D1RenderTarget {
    Rect at{}; float see = 0; ID2D1Bitmap* last = nullptr; int drawn = 0;
    HRESULT CreateBitmap(Size s, const void* p, uint32_t pitch, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap** out) {
        assert(s.w == s.h && pitch == s.w * 4); ++made; *out = new ID2D1Bitmap{int(s.w), {static_cast<const uint32_t*>(p), static_cast<const uint32_t*>(p) + s.w * s.h}}; return 0; }
    void DrawBitmap(ID2D1Bitmap* b, Rect r, float a, int) { ++drawn, last = b, at = r, see = a; }
} target, second;
void su_rel(IDWriteFontCollection*& p) { if (p) --given; p = nullptr; } void su_rel(ID2D1Bitmap*& p) { if (p) ++gone; delete p; p = nullptr; }
""" + kinds + r"""
struct { Dw* dw = &::dw; Fmt* fmt[SF_N]; } g_su;
""" + panel + r"""
struct SuCol { float r, g, b, a; };
struct SuDraw { ID2D1RenderTarget* rt; int b(SuCol) { return 0; }
""" + wtext + r"""
};
int wrong = 0; void check(bool ok, const char* what) { if (!ok) ++wrong, printf("FAILED: %s\n", what); }
int tried = 0;
void ask(char32_t c)
{
    wchar_t s[2]{static_cast<wchar_t>(c), 0};  // (a wchar_t is 32 bits wide here; the pair Windows has is tried below)
    SuDraw{&target}.wtext(c >= 0xE000 && c < 0xF900 ? SF_ICON : SF_EMOJI, s, 100, 50, 40, 40, {1, .5f, .25f, .5f});
    ++tried;
}
void every() { tried = 0;
""" + "\n".join(f"    ask({c}u);" for c in sorted(used)) + r"""
}
void fresh() { oi_free(); g_oi.have = -1; said.clear(); from_font = made = gone = target.drawn = asked = 0; }
int main()
{
    for (auto& f : g_su.fmt) f = &fmt;
    const std::vector<std::wstring> windows{L"Segoe MDL2 Assets", L"Segoe UI Emoji", L"Segoe UI", L"Segoe UI Semibold", L"Bahnschrift"};
    // Windows: the fonts are there
    fonts = windows; fresh(); every(); every();
    check(from_font == 2 * tried && !target.drawn && !made && said.empty(), "with Windows' fonts every sign comes from them, as in 0.42.7");
    check(asked == 2, "and they were asked for once");
    for (const wchar_t* f : {""" + ", ".join(f'L"{f}"' for f in sorted(set(fams))) + r"""}) check(oi_family(f) == f, "and every word has the font it had");
    // a Windows without one of them: only its signs are drawn, and the words are left alone
    fonts = {L"Segoe MDL2 Assets"}; fresh(); every();
    check(target.drawn > 0 && from_font > 0 && target.drawn + from_font == tried && said.find("Segoe UI Emoji not installed") != said.npos, "one font is missing: the signs of the other still come from it");
    check(!wcscmp(oi_family(L"Bahnschrift"), L"Bahnschrift"), "on Windows the font for words is never another one");
    // nobody can say which fonts there are: nothing changes
    dw.works = false; fonts.clear(); fresh(); every();
    check(from_font == tried && !target.drawn, "no answer about the fonts: as in 0.42.7"); dw.works = true;
    // Linux: none of them
    wine = true; fonts = {L"Liberation Sans", L"DejaVu Sans"}; fresh(); every();
    check(!from_font && target.drawn == tried, "without them every sign is drawn");
    check(said.find("Segoe MDL2 Assets and Segoe UI Emoji not installed here") != said.npos && said.find("Liberation Sans") != said.npos, "and modmee.log says so, once, with the font of the words");
    check(!wcscmp(oi_family(L"Segoe UI"), L"Liberation Sans") && !wcscmp(oi_family(L"Bahnschrift"), L"Liberation Sans"), "words: a font without serifs that is there");
    fonts.push_back(L"Bahnschrift"); check(!wcscmp(oi_family(L"Bahnschrift"), L"Bahnschrift"), "the right font is there after all: it is taken"); fonts.pop_back();
    fonts.push_back(L"Roboto Condensed"); check(!wcscmp(oi_family(L"Bahnschrift"), L"Roboto Condensed"), "a narrow one for narrow words"); fonts.pop_back();
    const int once = made; every();
    check(made == once, "a sign is turned into a picture once for its size and colour");
    // where it stands, how see-through it is, and its colour
    SuDraw d{&target};
    const wchar_t cross[2]{0xE711, 0};
    d.wtext(SF_ICON, cross, 100, 50, 40, 40, {1, .5f, .25f, .5f}, 1);
    check(target.at.l == 110 && target.at.t == 60 && target.at.r == 130 && target.at.b == 80 && target.see == .5f, "in the middle of its place, on whole points, half see-through");
    d.wtext(SF_ICON, cross, 100, 50, 40, 40, {1, .5f, .25f, 1}, 0); check(target.at.l == 100, "or at its left");
    d.wtext(SF_ICON, cross, 100, 50, 40, 40, {1, .5f, .25f, 1}, 2); check(target.at.l == 120, "or at its right");
    bool good = true, solid = false;
    for (const uint32_t p : target.last->p) {
        const uint32_t a = p >> 24, r = p >> 16 & 255, g = p >> 8 & 255, b = p & 255;
        good &= r == a && std::abs(int(g) - int((128 * a + 127) / 255)) == 0 && std::abs(int(b) - int((64 * a + 127) / 255)) == 0;
        solid |= a > 240;
    }
    check(good && solid, "its colour, multiplied by its see-through-ness, as Direct2D is told");
    const wchar_t pair[3]{0xD83D, 0xDC55, 0};  // as Windows writes a sign above FFFF
    check(own_icons::first(pair) == 0x1F455, "a sign made of two halves is one sign");
    const wchar_t letter[2]{L'A', 0};
    from_font = 0; d.wtext(SF_ICON, letter, 0, 0, 9, 9, {1, 1, 1, 1}); check(from_font == 1, "what has no drawing goes the old way");
    from_font = 0; const int before = target.drawn; d.wtext(SF_TITLE, cross, 0, 0, 9, 9, {1, 1, 1, 1}); check(from_font == 1 && target.drawn == before, "and so do words");
    // another drawing surface: its own pictures; nothing is left over
    SuDraw{&second}.wtext(SF_ICON, cross, 0, 0, 40, 40, {1, 1, 1, 1});
    check(second.drawn == 1 && gone == made - 1, "a new drawing surface: the old pictures are given back");
    oi_free(); check(gone == made && !given, "everything is given back");
    if (!wrong) puts("PASS with the fonts nothing changes, without them every sign is drawn and every word has a font");
    return wrong != 0;
}
"""
run({"drawn": drawn, "around": around})
