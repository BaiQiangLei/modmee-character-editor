#pragma once
// A made-up page of F5 with everything the painter uses, and what can happen to it (tests/panel_tape.py, tests/panel_way.py).
// Before it: soft_d2d.hpp and a g_su with `dw`.
#include "soft_d2d.hpp"
#include <random>
using namespace soft;
std::mt19937 rnd(4);  // (the same pages in every run)
int any(int n) { return static_cast<int>(rnd() % static_cast<unsigned>(n)); }
inline int W = 260, H = 190;  // the picture
constexpr int PW = 150;       // the panel in it
struct Row { int kind = 0; std::wstring name, value; float at = 0; bool sel = false; D2D1_COLOR_F dot{}; };
struct Page {
    std::vector<Row> rows;
    float slide = 0, hot = -1, card = 1, bright = .5f;
    int pic = 0, photo = 0;
    bool note = false, caret = false, veil = false, tail = false, own = false, strange = false;
    float tilt = 0;
};
std::vector<ID2D1Bitmap*> pics;
IDWriteTextLayout* note = nullptr;
Font *fonts[3];
std::vector<uint32_t> photo;
std::wstring word(int n) { std::wstring s; for (int i = 0; i < n; ++i) s += static_cast<wchar_t>(any(6) ? L'a' + any(26) : L' '); return s; }
// a page as F5 has them, by the painter's own kinds of calls
void draw(ID2D1RenderTarget* rt, const Page& p)
{
    rt->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE);
    rt->Clear(D2D1::ColorF(0, 0, 0, 0));
    ID2D1SolidColorBrush* b = nullptr;
    rt->CreateSolidColorBrush(D2D1::ColorF(1, 1, 1, 1), &b);
    const auto col = [&](float r, float g, float bl, float a = 1) { b->SetColor(D2D1::ColorF(r, g, bl, a)); return b; };
    rt->FillRectangle(D2D1::RectF(0, 0, PW, H), col(.05f, .05f, .07f, .93f));
    {
        ID2D1GradientStopCollection* st = nullptr;
        const D2D1_GRADIENT_STOP g[] = {{0, D2D1::ColorF(p.bright, .2f, .6f, .9f)}, {.6f, D2D1::ColorF(.3f, .1f, p.bright, .5f)}, {1, D2D1::ColorF(0, 0, 0, 0)}};
        rt->CreateGradientStopCollection(g, 3, &st);
        ID2D1LinearGradientBrush* l = nullptr;
        rt->CreateLinearGradientBrush({D2D1::Point2F(0, 0), D2D1::Point2F(PW, 30)}, st, &l);
        rt->FillRectangle(D2D1::RectF(0, 0, PW, 30), l);
        ID2D1RadialGradientBrush* r = nullptr;
        rt->CreateRadialGradientBrush({D2D1::Point2F(30, 15), D2D1::Point2F(0, 0), 25, 15}, st, &r);
        rt->FillEllipse(D2D1::Ellipse(D2D1::Point2F(30, 15), 20, 11), r);
        su_rel(l), su_rel(r), su_rel(st);
    }
    fonts[2]->SetTextAlignment(DWRITE_TEXT_ALIGNMENT_CENTER);
    rt->DrawText(L"CHARACTER", 9, fonts[2], D2D1::RectF(0, 2, PW, 28), col(1, 1, 1));
    rt->PushAxisAlignedClip(D2D1::RectF(0, 34, PW, H - 20), D2D1_ANTIALIAS_MODE_ALIASED);
    float y = 36 - p.slide;
    int i = 0;
    for (const Row& r : p.rows) {
        const auto box = D2D1::RoundedRect(D2D1::RectF(5, y, PW - 7.5f, y + 19), 4, 4);
        rt->FillRoundedRectangle(box, col(1, 1, 1, static_cast<float>(i) == p.hot ? .16f : .05f));
        if (r.sel)
            rt->DrawRoundedRectangle(box, col(.9f, .3f, .7f), 1.4f);
        fonts[0]->SetTextAlignment(DWRITE_TEXT_ALIGNMENT_LEADING);
        rt->DrawText(r.name.c_str(), static_cast<UINT32>(r.name.size()), fonts[0], D2D1::RectF(12, y, 80, y + 19), col(.9f, .9f, .95f), i % 2 ? D2D1_DRAW_TEXT_OPTIONS_CLIP : D2D1_DRAW_TEXT_OPTIONS_NONE);
        if (r.kind == 1) {  // a slider
            rt->DrawLine(D2D1::Point2F(84, y + 9.5f), D2D1::Point2F(134, y + 9.5f), col(.4f, .4f, .45f), 2);
            rt->DrawLine(D2D1::Point2F(84, y + 9.5f), D2D1::Point2F(84 + 50 * r.at, y + 9.5f), col(.9f, .3f, .7f), 2);
            rt->FillEllipse(D2D1::Ellipse(D2D1::Point2F(84 + 50 * r.at, y + 9.5f), 4, 4), b);
            rt->DrawEllipse(D2D1::Ellipse(D2D1::Point2F(84 + 50 * r.at, y + 9.5f), 5.5f, 5.5f), col(1, 1, 1, .5f), 1);
        } else if (r.kind == 2) {  // a colour
            rt->FillRoundedRectangle(D2D1::RoundedRect(D2D1::RectF(100, y + 4, 130, y + 15), 3, 3), col(r.dot.r, r.dot.g, r.dot.b, r.dot.a));
            Diamond* d = new Diamond;
            d->cx = 92, d->cy = y + 9.5f, d->rad = 4;
            rt->FillGeometry(d, col(1, .8f, .2f));
            d->Release();
        } else if (p.own) {  // words laid out by the painter itself, anew in every picture
            fonts[1]->SetTextAlignment(DWRITE_TEXT_ALIGNMENT_TRAILING);
            IDWriteTextLayout* tl = nullptr;
            g_su.dw->CreateTextLayout(r.value.c_str(), static_cast<UINT32>(r.value.size()), fonts[1], 50, 19, &tl);
            rt->DrawTextLayout(D2D1::Point2F(84, y), tl, col(.6f, .6f, .7f));
            su_rel(tl);
        } else {
            fonts[1]->SetTextAlignment(DWRITE_TEXT_ALIGNMENT_TRAILING);
            rt->DrawText(r.value.c_str(), static_cast<UINT32>(r.value.size()), fonts[1], D2D1::RectF(84, y, 134, y + 19), col(.6f, .6f, .7f));
        }
        if (r.kind == 0 && i % 3 == 0 && p.caret)
            rt->FillRectangle(D2D1::RectF(70, y + 4, 71.5f, y + 15), col(1, 1, 1));
        y += 21.5f, ++i;
    }
    rt->PopAxisAlignedClip();
    {  // the end of the list: a layer that fades out downwards, with a card in it whose picture has round corners
        ID2D1Layer* ly = nullptr;
        rt->CreateLayer(&ly);
        rt->PushLayer(D2D1::LayerParameters(D2D1::InfiniteRect(), nullptr, D2D1_ANTIALIAS_MODE_PER_PRIMITIVE, D2D1::IdentityMatrix(), p.card), ly);
        rt->FillRoundedRectangle(D2D1::RoundedRect(D2D1::RectF(160, 40, 250, 130), 8, 8), col(.1f, .1f, .16f, .9f));
        RoundShape* g = new RoundShape;
        g->r = D2D1::RoundedRect(D2D1::RectF(166, 46, 244, 104), 6, 6);
        ID2D1Layer* in = nullptr;
        rt->CreateLayer(&in);
        rt->PushLayer(D2D1::LayerParameters(D2D1::InfiniteRect(), g), in);
        const auto cut = D2D1::RectF(2, 3, 30, 28);
        const auto all = D2D1::RectF(166, 46, 244, 104);
        rt->DrawBitmap(pics[static_cast<size_t>(p.pic) % pics.size()], all, .9f, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR, p.pic % 2 ? &cut : nullptr);
        rt->PopLayer();
        g->Release();
        ID2D1Bitmap* ph = nullptr;  // a player's own picture: handed over anew in every picture
        D2D1_BITMAP_PROPERTIES bp{{DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED}, 96, 96};
        rt->CreateBitmap(D2D1::SizeU(16, 12), photo.data(), 64, bp, &ph);
        rt->DrawBitmap(ph, D2D1::RectF(170, 108, 190, 124));
        su_rel(ph);
        rt->PopLayer();
        su_rel(in), su_rel(ly);
    }
    if (p.note) {  // outside of the panel, over the game
        rt->FillRoundedRectangle(D2D1::RoundedRect(D2D1::RectF(158, 150, 256, 180), 6, 6), col(.02f, .02f, .03f, .8f));
        if (!note)  // laid out by the painter itself and kept (note2 in shopui.inc)
            g_su.dw->CreateTextLayout(L"The look is kept", 16, fonts[0], 86, 30, &note);
        rt->PushAxisAlignedClip(D2D1::RectF(164, 150, 250, 172), D2D1_ANTIALIAS_MODE_ALIASED);
        rt->DrawTextLayout(D2D1::Point2F(164, 150), note, col(1, 1, 1));
        rt->PopAxisAlignedClip();
    }
    if (p.tail)
        rt->DrawLine(D2D1::Point2F(-30, 175 + p.tilt), D2D1::Point2F(140, 181), col(.2f, .9f, .4f, .8f), .7f);
    if (p.veil)
        rt->FillRectangle(D2D1::RectF(0, 0, W, H), col(0, 0, 0, .35f));
    rt->FillRectangle(D2D1::RectF(0, 0, 0, 10), col(1, 0, 0, 0));  // nothing to see
    if (p.strange)
        rt->Flush();  // a call the list of steps does not know
    b->Release();
}
void fresh(Page& p)
{
    p = {};
    for (int i = 4 + any(6); i-- > 0;)
        p.rows.push_back({any(3), word(3 + any(14)), word(2 + any(5)), any(100) / 100.f, any(5) == 0, D2D1::ColorF(any(100) / 100.f, any(100) / 100.f, .4f)});
}
const char* change(Page& p)
{
    Row& r = p.rows[static_cast<size_t>(any(static_cast<int>(p.rows.size())))];
    switch (any(19)) {
    case 0: case 1: return p.hot = static_cast<float>(any(7)) - 1, "light";
    case 2: return r.name = word(3 + any(14)), "words";
    case 3: return r.value = word(2 + any(5)), "value";
    case 4: case 5: return r.at = any(100) / 100.f, "slider";
    case 6: return r.sel = !r.sel, "chosen";
    case 7: return p.slide = any(300) / 7.f, "the list moves";
    case 8: return p.card = any(4) ? any(100) / 100.f : 1.f, "a fade";
    case 9: return p.pic = any(4), "a picture";
    case 10: return p.note = !p.note, "a note";
    case 11: return p.caret = !p.caret, "the caret";
    case 12: return photo[static_cast<size_t>(any(192))] ^= 0x00102030, "a photo at the same place in memory";
    case 13: return p.bright = any(100) / 100.f, "a gradient";
    case 14: return p.veil = !p.veil, "a veil over all";
    case 15: return p.tail = !p.tail, p.tilt = static_cast<float>(any(5)), "a line that begins outside";
    case 16: return r.dot.g = any(100) / 100.f, "a colour";
    case 17: return p.own = !p.own, "words laid out by the painter";
    default: return any(3) ? "nothing" : (fresh(p), "a new page");
    }
}
