// #74: what F5 does where Windows' own fonts are missing (Linux: Wine, Proton). Signs: our drawings (own_icons.inc) for the font that
// is not there, each made into a small picture once. Words, only under Wine: the first font without serifs that is there, or
// DirectWrite takes any. A font that is installed always comes first: on Windows nothing of this is used.
#include "own_icons.inc"
const char* pp_wine();  // panel_plain.inc
struct OwnIcons {
    ID2D1RenderTarget* of = nullptr;                   // whose pictures these are
    std::unordered_map<uint64_t, ID2D1Bitmap*> pics;  // a sign in one size and colour
    int have = -1;                                     // 1 Segoe MDL2 Assets, 2 Segoe UI Emoji; -1: not asked yet
} g_oi;
bool g_oi_none = false;  // the test program: as if neither were there
void oi_free()
{
    for (auto& [k, bm] : g_oi.pics)
        su_rel(bm);
    g_oi.pics.clear();
    g_oi.of = nullptr;
}
bool oi_font(const wchar_t* family)  // is it installed? No answer counts as yes: then all is as it ever was
{
    IDWriteFontCollection* all = nullptr;
    UINT32 at = 0;
    BOOL there = TRUE;
    if (!g_su.dw || FAILED(g_su.dw->GetSystemFontCollection(&all, FALSE)) || !all || FAILED(all->FindFamilyName(family, &at, &there)))
        there = TRUE;
    su_rel(all);
    return there != FALSE;
}
const wchar_t* oi_family(const wchar_t* want)  // the font for words
{
    if (!pp_wine() || oi_font(want))
        return want;
    static const wchar_t* const NARROW[] = {L"Roboto Condensed", L"Liberation Sans Narrow", L"Arial Narrow"};  // (Bahnschrift's words are narrow)
    static const wchar_t* const ANY[] = {L"Selawik", L"Liberation Sans", L"Arial", L"Noto Sans", L"Open Sans", L"Tahoma", L"DejaVu Sans"};
    if (!wcscmp(want, L"Bahnschrift"))
        for (const wchar_t* n : NARROW)
            if (oi_font(n))
                return n;
    for (const wchar_t* n : ANY)
        if (oi_font(n))
            return n;
    return want;
}
void oi_ask()
{
    g_oi.have = (oi_font(L"Segoe MDL2 Assets") ? 1 : 0) | (oi_font(L"Segoe UI Emoji") ? 2 : 0);
    if (g_oi.have != 3)
        logf("F5: %s%s%s not installed here: Modmee draws those signs itself (#74). Its words are in %ls and %ls", g_oi.have & 1 ? "" : "Segoe MDL2 Assets",
             g_oi.have ? "" : " and ", g_oi.have & 2 ? "" : "Segoe UI Emoji", oi_family(L"Bahnschrift"), oi_family(L"Segoe UI"));
}
// true: drawn here. false: its font is there (or there is no drawing of it), and it goes on as ever
bool oi_draw(ID2D1RenderTarget* rt, SuFont f, const wchar_t* s, float x, float y, float w, float h, const D2D1_COLOR_F& c, int align)
{
    const bool emoji = f == SF_EMOJI || f == SF_RAIL;
    if (!rt || !g_su.fmt[f] || (!emoji && f != SF_ICON && f != SF_BIGICON))
        return false;
    if (g_oi.have < 0)
        oi_ask();
    if (!g_oi_none && g_oi.have & (emoji ? 2 : 1))
        return false;
    const own_icons::Icon* const i = own_icons::find(own_icons::first(s));
    if (!i)
        return false;
    const int px = std::clamp(static_cast<int>(std::lround(g_su.fmt[f]->GetFontSize() * (emoji ? 1.2f : 1.f))), 8, 256);  // (that font's signs are wider than its size)
    const auto part = [](float v) { return static_cast<uint32_t>(std::lround(std::clamp(v, 0.f, 1.f) * 255)); };
    const uint32_t r = part(c.r), g = part(c.g), b = part(c.b);
    if (g_oi.of != rt || g_oi.pics.size() > 400)
        oi_free(), g_oi.of = rt;
    ID2D1Bitmap*& bm = g_oi.pics[static_cast<uint64_t>(i->code) << 33 | static_cast<uint64_t>(px) << 24 | r << 16 | g << 8 | b];
    if (!bm) {
        static std::vector<unsigned char> m;
        static std::vector<uint32_t> p;
        if (!own_icons::points(i->draw, px, m))
            return false;
        p.resize(m.size());
        for (size_t k = 0; k < m.size(); ++k) {
            const uint32_t a = m[k];
            p[k] = a << 24 | (r * a + 127) / 255 << 16 | (g * a + 127) / 255 << 8 | (b * a + 127) / 255;
        }
        const D2D1_BITMAP_PROPERTIES how = D2D1::BitmapProperties(D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED));
        if (FAILED(rt->CreateBitmap(D2D1::SizeU(px, px), p.data(), px * 4, &how, &bm)) || !bm)
            return false;
    }
    const float left = std::floor((align == 0 ? x : align == 2 ? x + w - px : x + (w - px) / 2) + 0.5f), top = std::floor(y + (h - px) / 2 + 0.5f);
    rt->DrawBitmap(bm, D2D1::RectF(left, top, left + px, top + px), std::clamp(c.a, 0.f, 1.f), D2D1_BITMAP_INTERPOLATION_MODE_LINEAR);
    return true;
}
