"""What F5 does once instead of in every picture (0.42.8), with no switch, because its picture stays the same point for point.

- su_width: how wide a piece of text is. A page asks for the same few hundred widths in every picture, and each time DirectWrite laid the words out
  anew. Now it is asked once per text, font and size of the menu.
- the note at the foot of F5: laid out once for as long as it says the same in the same room.
- the caret of the search box: F5 was drawn anew twice a second when the page had a search box at all, also when it had been scrolled out of sight.
  Now only when the last picture had it in it.
The shipped code runs here; the counts in the second and third part are the ones that are red on 0.42.7.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
shop = (src / "shopui.inc").read_text()
creator = (src / "creator.inc").read_text()


def between(t, a, b, last=False):
    i = t.index(a)
    j = t.index(b, i + len(a))
    return t[i:j + (len(b) if last else 0)]


kept = between(shop, "struct SuNote {", "} g_su_note;", True) if "struct SuNote {" in shop else ""
fonts = between(shop, "void su_free_fmt()", "\n}\n", True)
width = between(shop, "float su_width(SuFont f, const std::string& s, bool translate=true)", "\n}\n", True)
note = between(shop, "        auto note2 = [&](UINT32 lines) -> float {", "\n        };\n", True)
beat = between(creator, "        {  // the search box's caret blinks", "\n        }\n", True)

# where the painter says that the search box is in the picture: nowhere else, and only for a row that is not out of sight
paint = between(shop, "bool su_paint_into(const CcView& v, CcWin& w, int W, int H, int cols)", "\nbool su_render(")
if "g_sua.caret" in paint:
    assert paint.count("g_sua.caret = false;") == paint.count("g_sua.caret = true;") == 1
    rows = paint.index("for (int i=window.first; i<window.end; ++i) {")
    skipped = paint.index("if (y + rh < L.top || y > L.bot)\n            continue;", rows)
    box = paint.index("} else if (r.kind == 3) {", skipped)
    assert paint.index("g_sua.caret = false;") < rows < skipped < box < paint.index("g_sua.caret = true;") < paint.index("if (caret)")
    assert paint.count("if (caret)") == 2 and paint.rindex("if (caret)") < paint.index("} else if (r.kind == 5) {", box)

code = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <random>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
using ULONGLONG = uint64_t;
using UINT32 = uint32_t;
using HRESULT = long;
#define SUCCEEDED(hr) ((hr) >= 0)
constexpr HRESULT S_OK = 0, E_FAIL = -1;
double now_ms = 0;
ULONGLONG GetTickCount64() { return static_cast<ULONGLONG>(now_ms); }
struct DWRITE_TEXT_METRICS { float widthIncludingTrailingWhitespace, height; UINT32 lineCount; };
struct DWRITE_LINE_METRICS { float height; };
struct DWRITE_TRIMMING { int granularity; UINT32 a, b; };
constexpr int DWRITE_TRIMMING_GRANULARITY_WORD = 1, DWRITE_TEXT_ALIGNMENT_LEADING = 0, D2D1_ANTIALIAS_MODE_ALIASED = 1;
int alive = 0, laid_out = 0;
bool refuse = false;
struct Thing { int refs = 1; Thing() { ++alive; } virtual ~Thing() { --alive; } void Release() { if (!--refs) delete this; } };
struct IDWriteTextFormat : Thing { float size = 10; };
struct IDWriteInlineObject : Thing {};
struct IDWriteTextLayout : Thing {
    std::wstring s;
    float size, w;
    int per_line, cut = 0;
    float high = 0;
    IDWriteTextLayout(const wchar_t* t, UINT32 n, float z, float room) : s(t, n), size(z), w(room), per_line(std::max(1, static_cast<int>(room / (z * .5f)))) {}
    UINT32 lines() const { return static_cast<UINT32>((s.size() + per_line - 1) / per_line); }
    HRESULT GetMetrics(DWRITE_TEXT_METRICS* m) { return *m = {static_cast<float>(s.size()) * size * .5f, static_cast<float>(lines()) * size * 1.2f, lines()}, S_OK; }
    HRESULT GetLineMetrics(DWRITE_LINE_METRICS* m, UINT32 max, UINT32* got)
    {
        if ((*got = lines()) > max) return E_FAIL;
        for (UINT32 i = 0; i < *got; ++i) m[i].height = size * (i == 1 ? 1.5f : 1.2f);
        return S_OK;
    }
    void SetTextAlignment(int) {}
    void SetTrimming(const DWRITE_TRIMMING*, IDWriteInlineObject*) { cut = 1; }
    void SetMaxHeight(float h) { high = h; }
};
struct Letters {
    HRESULT CreateTextLayout(const wchar_t* t, UINT32 n, IDWriteTextFormat* f, float w, float, IDWriteTextLayout** o)
    {
        ++laid_out;
        if (refuse) return *o = nullptr, E_FAIL;
        return *o = new IDWriteTextLayout(t, n, f->size, w), S_OK;
    }
    HRESULT CreateEllipsisTrimmingSign(IDWriteTextLayout*, IDWriteInlineObject** o) { return *o = new IDWriteInlineObject, S_OK; }
} letters;
enum SuFont { SF_ROW, SF_NOTEW, SF_N };
struct { IDWriteTextFormat *fmt[SF_N]{}, *ell[SF_N]{}; Letters* dw = &letters; float fmt_s = 0; } g_su;
template <class T> void su_rel(T*& p) { if (p) p->Release(); p = nullptr; }
bool german = false;
std::wstring cc_w(const std::string& s, bool translate = true) { std::wstring w(s.begin(), s.end()); if (german && translate) w += L"en"; return w; }
void su_paper_words() {}
''' + kept + "\n" + fonts + width + r'''
void su_fonts(float s)
{
    if (g_su.fmt_s == s && g_su.fmt[0]) return;
    su_free_fmt();
    for (int i = 0; i < SF_N; ++i) (g_su.fmt[i] = new IDWriteTextFormat)->size = (9.5f + 2 * i) * s;
    g_su.fmt_s = s;
}
// ---- the note ----
struct Col { int c; };
constexpr int SU_WHITE = 1;
Col su_a(int c, float a) { return {c * 1000 + static_cast<int>(a * 100)}; }
namespace D2D1 {
struct Point { float x, y; };
struct Rect { float l, t, r, b; };
Point Point2F(float x, float y) { return {x, y}; }
Rect RectF(float l, float t, float r, float b) { return {l, t, r, b}; }
}
struct Target {
    std::string seen;
    void put(const char* f, float a, float b, float c, float d) { char x[160]; snprintf(x, sizeof x, f, a, b, c, d); seen += x; }
    void PushAxisAlignedClip(D2D1::Rect r, int) { put("clip %.3f %.3f %.3f %.3f;", r.l, r.t, r.r, r.b); }
    void DrawTextLayout(D2D1::Point p, IDWriteTextLayout* t, int c)
    {
        put("words %.3f %.3f %.3f %.3f;", p.x, p.y, t->size, t->w);
        put("%.0f %.3f %.0f %.0f ", static_cast<float>(t->cut), t->high, static_cast<float>(c), 0);
        seen += std::string(t->s.begin(), t->s.end());
    }
    void PopAxisAlignedClip() { seen += "end;"; }
} target;
struct Draw { int b(Col c) { return c.c; } } d;
struct { int note_y = 700; } L;
float foot(const std::string& note, UINT32 lines, float nx, float LX1, float s)
{
    Target* rt = &target;
''' + note + r'''
    return note2(lines);
}
// ---- the caret ----
struct Row { int kind; };
struct { std::vector<Row> rows; } v;
struct { bool dirty = false; } g_ccw;
struct { bool caret = false; } g_sua;
void turn()
{
''' + beat + r'''
}
int main(int argc, char** argv)
{
    std::mt19937 rnd(3);
    const auto word = [&] { std::string s; for (int i = 1 + static_cast<int>(rnd() % 12); i-- > 0;) s += static_cast<char>('a' + rnd() % 26); return s; };
    // widths: what is asked again and again, over sizes of the menu and languages, is what a new layout says
    std::vector<std::string> texts;
    for (int i = 0; i < 60; ++i) texts.push_back(word());
    long asked = 0, direct = 0;
    laid_out = 0;
    for (int round = 0; round < 400; ++round) {
        su_fonts(1.f + static_cast<float>(round / 40 % 3) * .25f);
        german = round / 7 % 2;
        for (int k = 0; k < 50; ++k) {
            const std::string& t = texts[rnd() % texts.size()];
            const auto f = static_cast<SuFont>(rnd() % SF_N);
            const bool tr = rnd() % 4;
            const auto ws = cc_w(t, tr);
            const float is = su_width(f, t, tr), should = static_cast<float>(ws.size()) * g_su.fmt[f]->size * .5f;
            assert(is == should);
            ++asked;
        }
    }
    direct = laid_out;
    printf("widths: asked %ld times, %ld times laid out\n", asked, direct);
    const bool once = direct < asked / 5;
    assert(su_width(SF_ROW, "") == 0);
    refuse = true;  // a refused layout is not kept as a width
    assert(su_width(SF_ROW, "never seen") == 0);
    refuse = false;
    assert(su_width(SF_ROW, "never seen") > 0);
    for (int i = 0; i < 9000; ++i) { const std::string t = word() + word(); assert(su_width(SF_ROW, t, false) == static_cast<float>(t.size()) * g_su.fmt[SF_ROW]->size * .5f); }  // (it does not grow without end)
    // the note: the same calls with the same words, however often
    german = false;
    laid_out = 0;
    std::map<std::string, std::string> first;
    long shown = 0;
    std::vector<std::string> notes;
    for (int i = 0; i < 6; ++i) { std::string s; for (int k = 0; k < 2 + 7 * i; ++k) s += word() + " "; notes.push_back(s); }
    int changes = 0;
    std::string last;
    for (int round = 0; round < 3000; ++round) {
        const int hold = round / 25;
        const float s = 1.f + static_cast<float>(hold / 20 % 3) * .25f, nx = hold % 3 ? 20.f : 50.f;
        su_fonts(s);
        const std::string& n = notes[static_cast<size_t>(hold * 7 % 6)];
        const UINT32 lines = hold / 2 % 2 ? 2 : 3;
        const std::string key = std::to_string(s) + "|" + std::to_string(nx) + "|" + std::to_string(lines) + "|" + n;
        target.seen.clear();
        const float h = foot(n, lines, nx, 420.f, s);
        const std::string is = target.seen + std::to_string(h);
        changes += key != last, last = key;
        assert(!target.seen.empty() && h > 0);
        const auto at = first.emplace(key, is);
        assert(at.first->second == is);
        ++shown;
    }
    assert(foot("", 3, 20, 420, 1) == 0);
    printf("the note: %ld pictures, %d changes of it, %d times laid out\n", shown, changes, laid_out);
    const bool note_once = laid_out == changes;
    // the caret: a page with a search box that is out of sight, then one that can be seen, then a page without one
    int drawn[3] = {};
    v.rows = {{2}, {3}, {6}, {6}};
    for (int part = 0; part < 3; ++part) {
        g_sua.caret = part == 1;
        if (part == 2) v.rows = {{2}, {6}};
        for (int i = 0; i < 600; ++i) now_ms += 1000 / 60., g_ccw.dirty = false, turn(), drawn[part] += g_ccw.dirty;
    }
    printf("ten seconds of a quiet page: %d pictures with the search box out of sight, %d with it in sight, %d without one\n", drawn[0], drawn[1], drawn[2]);
    assert(drawn[1] >= 18 && drawn[1] <= 19 && !drawn[2]);
    su_free_fmt();
    if (alive) printf("still there: %d things\n", alive);
    assert(!alive);
    if (!once || !note_once || drawn[0]) return puts("FAILED: F5 does again what it has done"), 1;
    puts("PASS panel_quiet");
}
'''
with tempfile.TemporaryDirectory(prefix="modmee-panel-quiet-") as d:
    cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
    cpp.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-function", "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
