"""F5's picture drawn from its steps is the same picture, point for point (panel_tape, 0.42.8).

Until 0.42.7 every picture of F5 is drawn from nothing. With panel_tape=1 the painter's calls are written down (SuPaper), compared
with those of the last picture, and only the rectangle in which they differ is drawn again. Here made-up pages with everything the
painter uses - rows, sliders, words that reach out of their box, words that are cut off, pictures, cards that fade, rounded clips,
a list that moves by parts of a point - are drawn both ways after every change, by a Direct2D of our own (soft_d2d.hpp), and compared.
Then: nothing changed = not one call; what the window still has to get lies in the rectangle that is said; a new bitmap, new fonts,
a picture that failed; nothing is kept for good and nothing is let go of too early (address sanitizer).

Last: the painter in shopui.inc is read. It may only use calls that the list knows, or a picture would go the old way for good.
"""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
shop = (src / "shopui.inc").read_text()
tape = (src / "panel_tape.inc").read_text()

# ---- the painter's own calls ----
paint = shop[:shop.index('#include "panel_way.inc"')]
calls = set(re.findall(r"\brt->(\w+)\(", paint)) | set(re.findall(r"\bd\.rt->(\w+)\(", paint))
known = {"CreateSolidColorBrush", "CreateGradientStopCollection", "CreateLinearGradientBrush", "CreateRadialGradientBrush", "CreateBitmap",
         "CreateBitmapFromWicBitmap", "CreateLayer", "FillRectangle", "FillRoundedRectangle", "DrawRoundedRectangle", "FillEllipse", "DrawEllipse",
         "DrawLine", "FillGeometry", "DrawBitmap", "DrawText", "DrawTextLayout", "PushAxisAlignedClip", "PopAxisAlignedClip", "PushLayer", "PopLayer",
         "SetTextAntialiasMode", "Clear", "BeginDraw", "EndDraw", "GetDpi", "GetFactory"}
assert len(calls) > 15, calls
assert calls <= known, f"the painter uses a call panel_tape.inc does not know: {sorted(calls - known)}"
assert paint.count("->FillGeometry(") == 1 and paint.count("CreatePathGeometry(") == 1, "another shape than the diamond: its box does not say all of it (SuPaper::FillGeometry)"
assert paint.count("CreateRoundedRectangleGeometry(") >= 1
assert paint.count("CreateSolidColorBrush(") <= 3
# the words laid out with a font are kept: a font is changed where it is made, and later nothing of it but its alignment (that one is part of the key)
made = paint.index("bool su_fonts(")
changed = re.findall(r"(\S+)->Set(?:ParagraphAlignment|WordWrapping|Trimming|LineSpacing|FlowDirection|IncrementalTabStop|ReadingDirection)\(", paint[paint.index("\n}\n", made):])
assert all(x == "tl" for x in changed), f"a font is changed while F5 is drawn ({changed})"
print(f"the painter: {len(calls)} different calls, the list knows all of them")

code = r'''
#include "soft_d2d.hpp"
#include "core/last_picture.hpp"
#include "core/panel_tape.hpp"
template <class T> void su_rel(T*& p) { if (p) p->Release(); p = nullptr; }
struct { IDWriteFactory* dw = nullptr; ID2D1DCRenderTarget* rt = nullptr; HDC mem = nullptr; void* bits = nullptr; int W = 0, H = 0; } g_su;
struct CcWin { bool dirty = false; };
modmee::PicBox owed; bool owes = false;
void su_owed(const modmee::PicBox* p) { if (!p) owes = false; else owes = true, owed = *p; }
#define private public
//TAPE
#undef private
#include "soft_page.hpp"
int main()
{
    Letters* dw = new Letters;
    g_su.dw = dw;
    for (int i = 0; i < 3; ++i) fonts[i] = new Font, fonts[i]->size = 9.5f + 2 * i;
    photo.assign(192, 0xFF405060);
    for (int i = 0; i < 192; ++i) photo[static_cast<size_t>(i)] += static_cast<uint32_t>(i * 257);
    DcTarget *whole = new DcTarget, *part = new DcTarget;
    whole->with(part);  // (the same graphics card)
    for (int k = 0; k < 4; ++k) {
        std::vector<uint32_t> px(32 * 32);
        for (size_t i = 0; i < px.size(); ++i) px[i] = 0xFF000000 | static_cast<uint32_t>(i * 7919 * static_cast<size_t>(k + 3)) % 0xFFFFFF;
        ID2D1Bitmap* b = nullptr;
        part->CreateBitmap({32, 32}, px.data(), 128, nullptr, &b);
        pics.push_back(b);
    }
    Dib want{std::vector<uint32_t>(W * H), W, H}, got{std::vector<uint32_t>(W * H, 0x12345678u), W, H};
    g_su.rt = part, g_su.mem = &got, g_su.bits = got.px.data(), g_su.W = W, g_su.H = H;
    const int things = alive;
    Page p;
    fresh(p);
    int drawn = 0, none = 0;
    std::map<std::string, std::pair<int, uint64_t>> spent;
    std::vector<uint32_t> before = got.px;
    const auto steps = [&]() -> HRESULT {
        g_su_paper.begin(part, W, H);
        draw(&g_su_paper, p);
        assert(!g_su_paper.odd && !g_su_paper.now.depth());
        return su_paper_draw(part, W, H);
    };
    const auto one = [&](const char* what, bool forgot = false) {
        const RECT all{0, 0, W, H};
        whole->BindDC(&want, &all);
        whole->BeginDraw();
        draw(whole, p);
        const HRESULT hr = whole->EndDraw(nullptr, nullptr);
        assert(hr == S_OK);
        const uint64_t points = part->given, calls = part->card.calls;
        const int ends = part->ends;
        const HRESULT h2 = steps();
        assert(h2 == S_OK && g_su_paper.known);
        for (int i = 0; i < W * H; ++i)
            if (want.px[static_cast<size_t>(i)] != got.px[static_cast<size_t>(i)]) {
                std::printf("WRONG after %s: point %d,%d is %08x, drawn at once it is %08x\n", what, i % W, i / W, got.px[static_cast<size_t>(i)], want.px[static_cast<size_t>(i)]);
                std::exit(1);
            }
        // what changed in the bitmap lies in the rectangle that is said
        assert(owes || forgot);
        for (int i = 0; i < W * H; ++i)
            if (before[static_cast<size_t>(i)] != got.px[static_cast<size_t>(i)] && !(i % W >= owed.x0 && i % W < owed.x1 && i / W >= owed.y0 && i / W < owed.y1)) {
                std::printf("WRONG after %s: %d,%d changed outside of what the window is told\n", what, i % W, i / W);
                std::exit(1);
            }
        const bool changed = std::memcmp(before.data(), got.px.data(), before.size() * 4) != 0;
        if (part->ends == ends)
            assert(!changed && part->card.calls == calls), ++none;
        ++drawn;
        auto& s = spent[what];
        ++s.first, s.second += part->given - points;
        before = got.px;
        return changed;
    };
    one("the first picture");
    assert(part->given == W * H);
    for (int k = 0; k < 900; ++k) {
        const char* what = change(p);
        const bool changed = one(what);
        if (!std::strcmp(what, "nothing"))
            assert(!changed);
    }
    {  // nothing changed: not one call, nothing laid out, nothing made
        p.own = false, p.note = true;
        one("the note");
        const uint64_t calls = part->card.calls;
        const int l = layouts, m = part->made;
        for (int k = 0; k < 5; ++k) steps();
        assert(part->card.calls == calls && part->made == m && layouts == l);
    }
    std::printf("%d pictures the same in every point; %d of them without a single call; points drawn per picture (all are %d):\n", drawn, none, W * H);
    for (const auto& [k, v] : spent) std::printf("  %-38s %3d times  %6llu\n", k.c_str(), v.first, static_cast<unsigned long long>(v.second / static_cast<uint64_t>(v.first)));
    assert(spent["the caret"].second / static_cast<uint64_t>(spent["the caret"].first) < W * H / 10);
    // a new bitmap, a picture somebody else drew: everything is drawn again
    std::fill(got.px.begin(), got.px.end(), 0x55555555u);
    before = got.px;
    su_paper_forget();
    assert(!owes);
    one("a new bitmap");
    // the fonts are made anew
    su_paper_words();
    su_rel(note);
    for (Font*& f : fonts) f->Release(), f = new Font, f->size = 11;
    one("new fonts");
    // the graphics card fails: said, and the next picture is right again
    for (int k = 0; k < 20; ++k) {
        fresh(p);
        part->fail = D2DERR_RECREATE_TARGET;
        const HRESULT hr = steps();
        assert(hr == D2DERR_RECREATE_TARGET);
        g_su_paper.free();  // su_free()
        su_paper_forget();
        std::fill(got.px.begin(), got.px.end(), 0x77777777u);
        before = got.px;
        one("a lost device");
    }
    // another picture where the old one lay in memory: the paper holds the old one, so it cannot be taken for it
    for (int k = 0; k < 30; ++k) {
        p.pic = 1, p.card = 1;
        one("the picture before");
        assert(static_cast<Bitmap*>(pics[1])->refs == 2);
        pics[1]->Release();
        std::vector<uint32_t> px(32 * 32, 0xFF000000u | static_cast<uint32_t>(k * 123457));
        part->CreateBitmap({32, 32}, px.data(), 128, nullptr, &pics[1]);
        assert(one("another picture of the same place"));
    }
    // many different words: not kept for good
    for (int k = 0; k < 400; ++k) {
        for (Row& r : p.rows) r.name = word(12), r.value = word(5);
        one("all words new");
    }
    assert(g_su_paper.words.size() < 1700 && g_su_paper.made.size() < 80);
    // a call the list does not know is noticed
    const auto odd = [&](auto&& f) {
        g_su_paper.begin(part, W, H);
        f(&g_su_paper);
        return g_su_paper.odd || g_su_paper.now.depth() != 0;
    };
    ID2D1SolidColorBrush* b = nullptr;
    part->CreateSolidColorBrush(D2D1::ColorF(1, 1, 1), &b);
    const D2D1_RECT_F r{1, 2, 30, 40};
    const D2D1_MATRIX_3X2_F turn{0, 1, -1, 0, 0, 0};
    assert(odd([&](ID2D1RenderTarget* t) { t->DrawRectangle(&r, b, 1, nullptr); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->SetTransform(turn); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->SetAntialiasMode(D2D1_ANTIALIAS_MODE_ALIASED); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_CLEARTYPE); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->FillRectangle(r, b), t->Clear(D2D1::ColorF(0, 0, 0, 0)); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->DrawBitmap(pics[0], r, 1, D2D1_BITMAP_INTERPOLATION_MODE_NEAREST_NEIGHBOR); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->PushAxisAlignedClip(r, D2D1_ANTIALIAS_MODE_PER_PRIMITIVE), t->FillRectangle(r, b), t->PopAxisAlignedClip(); }));
    assert(odd([&](ID2D1RenderTarget* t) { t->PushAxisAlignedClip(r, D2D1_ANTIALIAS_MODE_ALIASED), t->FillRectangle(r, b); }));  // one that never ends
    assert(odd([&](ID2D1RenderTarget* t) { t->Flush(); }));
    assert(!odd([&](ID2D1RenderTarget* t) { t->FillRectangle(r, b); }));
    b->Release();
    // the end: everything is let go of
    su_rel(note);
    g_su_paper.free();
    std::printf("things alive after it: %d of %d\n", alive, things);
    assert(alive == things);
    for (ID2D1Bitmap* x : pics) x->Release();
    for (Font* f : fonts) f->Release();
    whole->Release(), part->Release(), dw->Release();
    assert(alive == 0);
    std::puts("PASS panel_tape");
}
'''
piece = tape[tape.index("struct SuWords {"):tape.index("ID2D1RenderTarget* su_paper_begin(CcWin& w, int W, int H);")].replace("void su_owed(const modmee::PicBox* part);", "")
code = code.replace("//TAPE", piece)
with tempfile.TemporaryDirectory(prefix="modmee-panel-tape-") as d:
    cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
    cpp.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-function", "-Wno-unknown-pragmas", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    f"-I{src}", f"-I{root / 'tests'}", str(cpp), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
