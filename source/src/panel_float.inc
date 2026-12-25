// #74: F5's window on a Linux desktop (Wine, Proton), modmee.ini panel_float. On Windows nothing in here does anything.
// F5 is a window over the whole game. Desktops that place windows by themselves do not see it that way (sway 1.9, i3, openbox, Wine 9):
//   - it belongs to no other window, and it is as big as the screen, for which Wine asks the desktop for full screen. So it gets a
//     place beside the game, or the game is taken off the screen for it, or it lands behind the game
//   - its view is a hole: Wine cuts empty points out of the window's outline. A desktop on Wayland does not follow that cut and goes
//     on showing what was drawn there last, the loading cover for one
//   - the two windows under the view (the dots, the mouse) are windows of their own there as well
// panel_float=1: the window belongs to the game's and is one line less high than the screen, nothing is cut out of it (an empty point
// is black at 1 of 255), and the view's dots and mouse go through this one window (panel_float_view.inc).
constexpr uint32_t PF_EMPTY = 0x01000000;  // an empty point of the picture: there for Wine, nothing to see
constexpr uint32_t PF_NO_DOT = 0x010001;   // CG_KEY as a point: no dot here
constexpr uint32_t PF_DOT = 175;           // of 255: how solid the dots are, as in the window they have on Windows
struct PanelFloat {
    bool on = false;  // since F5 came up last: the switch counts from the next time it comes up
    HDC mem = nullptr;  // the picture as it goes to the screen: F5's, the dots under it, no empty point
    HBITMAP bmp = nullptr;
    HGDIOBJ was = nullptr;
    uint32_t* bits = nullptr;
    int W = 0, H = 0;
    std::vector<uint32_t> dots;  // DW x DH, from the window's top left
    int DW = 0, DH = 0;
    bool fresh = true;  // the dots or the picture's size are new: all of it is put together again
} g_pf;
// F5's point p (its colours are multiplied by their see-through-ness already) over a dot's
constexpr uint32_t pf_point(uint32_t p, uint32_t dot)
{
    const uint32_t a = p >> 24;
    if (a == 255 || dot == PF_NO_DOT)
        return a ? p : PF_EMPTY;
    const uint32_t left = 255 - a;
    uint32_t out = (a + (PF_DOT * left + 127) / 255) << 24;
    for (int s = 0; s < 24; s += 8)
        out |= std::min(255u, (p >> s & 255) + ((dot >> s & 255) * PF_DOT * left + 32512) / 65025) << s;
    return out;
}
void pf_free()
{
    if (g_pf.mem) {
        SelectObject(g_pf.mem, g_pf.was);
        DeleteDC(g_pf.mem);
    }
    if (g_pf.bmp)
        DeleteObject(g_pf.bmp);
    g_pf = PanelFloat{};
}
// 32 bits a point, the first line on top
HBITMAP pf_bitmap(int w, int h, uint32_t** bits)
{
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader;
    bi.bmiHeader.biWidth = w, bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1, bi.bmiHeader.biBitCount = 32, bi.bmiHeader.biCompression = BI_RGB;
    return CreateDIBSection(nullptr, &bi, DIB_RGB_COLORS, reinterpret_cast<void**>(bits), nullptr, 0);
}
bool pf_room(int W, int H)
{
    PanelFloat& F = g_pf;
    if (F.bits && F.W == W && F.H == H)
        return true;
    if (!F.mem)
        F.mem = CreateCompatibleDC(nullptr);
    uint32_t* bits = nullptr;
    const HBITMAP b = F.mem ? pf_bitmap(W, H, &bits) : nullptr;
    if (!b)
        return false;
    const HGDIOBJ before = SelectObject(F.mem, b);
    if (F.bmp)
        DeleteObject(F.bmp);
    else
        F.was = before;
    F.bmp = b, F.bits = bits, F.W = W, F.H = H, F.fresh = true;
    return true;
}
// F5 comes up, or the game's window moved. false: the window is put there as it always was (Windows, or panel_float=0)
bool pf_place(HWND wnd, HWND game, int x, int y, int W, int H)
{
    static const char* const wine = pp_wine();
    if (!wine || !g_cfg.panel_float) {
        if (g_pf.on) {  // (switched off since)
            SetWindowLongPtrW(wnd, GWLP_HWNDPARENT, 0);
            pf_free();
        }
        return false;
    }
    if (!g_pf.on || GetWindow(wnd, GW_OWNER) != game) {
        SetWindowLongPtrW(wnd, GWLP_HWNDPARENT, reinterpret_cast<LONG_PTR>(game));
        char desk[2][64]{};
        GetEnvironmentVariableA("XDG_CURRENT_DESKTOP", desk[0], sizeof desk[0]);
        GetEnvironmentVariableA("WAYLAND_DISPLAY", desk[1], sizeof desk[1]);
        logf("F5: its window belongs to the game's window (panel_float=1, #74, not tried in the game yet): %s, %d x %d, Wine %s, desktop \"%s\"%s",
             GetWindow(wnd, GW_OWNER) == game ? "taken" : "REFUSED", W, H, wine, desk[0], desk[1][0] ? ", Wayland" : "");
    }
    g_pf.on = true, g_pf.fresh = true;
    // One line less high: for a window as big as the screen Wine asks for full screen. And active at once: Wine hands a window without
    // a frame to the desktop only then, a passive one lies over everything and gets no keys.
    SetWindowPos(wnd, HWND_TOPMOST, x, y, W, H - 1, SWP_SHOWWINDOW);
    return true;
}
bool pf_empty(int x, int y)  // F5 has nothing at this point: the view
{
    const auto* now = static_cast<const uint32_t*>(g_su.bits);
    return now && x >= 0 && y >= 0 && x < g_su.W && y < g_su.H && now[static_cast<size_t>(y) * g_su.W + x] >> 24 == 0;
}
void pf_no_dots()
{
    g_pf.fresh |= !g_pf.dots.empty();
    g_pf.dots.clear(), g_pf.DW = g_pf.DH = 0;
}
void pf_take_dots(HDC from, int w, int h)  // as they were painted for their own window (cg_paint)
{
    uint32_t* bits = nullptr;
    const HDC dc = CreateCompatibleDC(nullptr);
    const HBITMAP b = dc && w > 0 && h > 0 ? pf_bitmap(w, h, &bits) : nullptr;
    if (b) {
        const HGDIOBJ was = SelectObject(dc, b);
        BitBlt(dc, 0, 0, w, h, from, 0, 0, SRCCOPY);
        GdiFlush();
        g_pf.dots.assign(bits, bits + static_cast<size_t>(w) * h);
        for (uint32_t& p : g_pf.dots)
            p &= 0xFFFFFF;
        g_pf.DW = w, g_pf.DH = h, g_pf.fresh = true;
        SelectObject(dc, was);
        DeleteObject(b);
    }
    if (dc)
        DeleteDC(dc);
}
// su_present() for it: only what changed, and once in 5 s all of it
bool pf_present(HWND wnd, int x, int y, int alpha, bool all, int cols)
{
    SuShown& S = g_sush;
    PanelFloat& F = g_pf;
    GdiFlush();
    const auto* now = static_cast<const uint32_t*>(g_su.bits);
    const int W = g_su.W, H = g_su.H;
    if (!now || W <= 0 || H <= 1 || !pf_room(W, H))
        return false;
    const int to = cols > 0 && !F.fresh ? std::min(cols, W) : W;
    for (int row = 0; row < H; ++row) {
        const uint32_t* p = now + static_cast<size_t>(row) * W;
        uint32_t* out = F.bits + static_cast<size_t>(row) * W;
        const int dw = row < F.DH ? std::min(to, F.DW) : 0;
        const uint32_t* dot = dw ? F.dots.data() + static_cast<size_t>(row) * F.DW : nullptr;
        for (int i = 0; i < dw; ++i)
            out[i] = pf_point(p[i], dot[i]);
        for (int i = dw; i < to; ++i)
            out[i] = p[i] >> 24 ? p[i] : PF_EMPTY;
    }
    F.fresh = false;
    const bool fits = !all && wnd == S.wnd && x == S.x && y == S.y && alpha == S.alpha && S.pic.fits(W, H);
    modmee::PicBox box = fits ? S.pic.changed(F.bits, W, H, to) : modmee::PicBox{0, 0, W, H};
    if (box.empty()) {
        ++g_suct.same;
        return true;
    }
    const bool part = fits && GetTickCount64() - S.whole_at <= 5000;
    if (!part)
        box = {0, 0, W, H};
    const HDC sdc = GetDC(nullptr);
    if (!sdc)
        return false;
    POINT dst{x, y}, src{0, 0};
    SIZE sz{W, H - 1};
    BLENDFUNCTION bf{AC_SRC_OVER, 0, static_cast<BYTE>(std::clamp(alpha, 0, 255)), AC_SRC_ALPHA};
    const RECT dirty{box.x0, std::min(box.y0, H - 2), box.x1, std::min(box.y1, H - 1)};
    UPDATELAYEREDWINDOWINFO u{};
    u.cbSize = sizeof u;
    u.hdcDst = sdc, u.pptDst = &dst, u.psize = &sz;
    u.hdcSrc = F.mem, u.pptSrc = &src;
    u.pblend = &bf, u.dwFlags = ULW_ALPHA, u.prcDirty = part ? &dirty : nullptr;
    const BOOL ok = UpdateLayeredWindowIndirect(wnd, &u);
    ReleaseDC(nullptr, sdc);
    if (!ok) {
        S.pic.forget();
        return false;
    }
    S.pic.keep(F.bits, W, H, box);
    S.wnd = wnd, S.x = x, S.y = y, S.alpha = alpha;
    if (part)
        ++g_suct.part;
    else
        ++g_suct.whole, S.whole_at = GetTickCount64();
    g_suct.points += static_cast<uint64_t>(box.points());
    return true;
}
