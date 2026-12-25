// #30: on some Linux machines (Wine, Proton) F5 opens and takes keys, but cannot be seen, since 0.26.0. Until 0.25.4 the player saw
// it. Between the two the window itself, its place and how it comes to the front are the same; what changed is how its picture gets
// to the screen. Before: a solid picture in which one colour is not there (SetLayeredWindowAttributes), as the body dots are to this
// day, and those are seen on the same machine. Since then: every point with its own see-through-ness (UpdateLayeredWindow).
// panel_plain=1 shows today's picture the old way. Off by default: other players on Linux see F5, and on Windows it is only plainer.
// GUESS: nobody has tried it on Linux yet.
constexpr uint32_t PP_KEY = 0x010001;  // the colour that is not there, as in 0.25.4 (the same number as a point and as a COLORREF)
constexpr uint32_t PP_FAINT = 96;      // of 255: a point fainter than this is left out, the others stand solid, as they look on black
struct PlainPanel {
    HWND wnd = nullptr;
    bool plain = false;
    int alpha = -1;            // as last given to the window
    std::vector<uint32_t> px;  // the part on its way to the screen
} g_pp;
std::atomic<bool> g_pp_auto{false};  // this way without the switch, until the game ends: panel_says.inc
constexpr uint32_t pp_point(uint32_t p)  // (a point's colour is multiplied by its see-through-ness already)
{
    const uint32_t rgb = p & 0xFFFFFF;
    return p >> 24 < PP_FAINT ? PP_KEY : rgb == PP_KEY ? 0x010101u : rgb;
}
const char* pp_wine()  // the version of Wine (Proton has one, too) this runs on, nullptr: Windows
{
    const HMODULE nt = GetModuleHandleW(L"ntdll.dll");
    const auto ask = nt ? reinterpret_cast<const char* (*)()>(GetProcAddress(nt, "wine_get_version")) : nullptr;
    return ask ? ask() : nullptr;
}
// Which of the two ways this window goes. From one to the other its layered style has to go off and on again: Windows refuses
// UpdateLayeredWindow after the other call.
bool pp_way(HWND wnd)
{
    const bool plain = (g_cfg.panel_plain && !g_pf.on) || g_pp_auto.load();  // (panel_float needs every point's own see-through-ness)
    if (wnd == g_pp.wnd && plain == g_pp.plain)
        return plain;
    const bool changed = wnd == g_pp.wnd;  // the switch, while the game runs
    if (changed) {
        g_ccw.dirty = true;
        const auto ex = GetWindowLongPtrW(wnd, GWL_EXSTYLE);
        SetWindowLongPtrW(wnd, GWL_EXSTYLE, ex & ~static_cast<decltype(ex)>(WS_EX_LAYERED));
        SetWindowLongPtrW(wnd, GWL_EXSTYLE, ex | WS_EX_LAYERED);
    }
    const char* const wine = pp_wine();
    if (wine && !plain && !changed)
        logf("F5: this runs on Wine %s. If F5 opens and cannot be seen there, write panel_plain=1 into modmee.ini (#30)", wine);
    if (plain || changed)
        logf("F5: its picture goes to the screen %s", plain ? "the old way, solid with one see-through colour (panel_plain=1, #30)" : "the usual way again");
    g_pp.wnd = wnd, g_pp.plain = plain, g_pp.alpha = -1;
    g_sush.pic.forget();  // the window has nothing of the picture yet
    return plain;
}
bool pp_alpha(HWND wnd, int alpha)  // how see-through all of it is (it comes up in 180 ms)
{
    alpha = std::clamp(alpha, 0, 255);
    if (alpha != g_pp.alpha && !SetLayeredWindowAttributes(wnd, PP_KEY, static_cast<BYTE>(alpha), LWA_COLORKEY | LWA_ALPHA))
        return false;
    g_pp.alpha = alpha;
    return true;
}
// su_present() for it: only the part that changed, and once in 5 s all of it
bool pp_present(HWND wnd, int x, int y, int alpha, bool all, int cols)
{
    SuShown& S = g_sush;
    GdiFlush();
    const auto* now = static_cast<const uint32_t*>(g_su.bits);
    const int W = g_su.W, H = g_su.H;
    if (!now || W <= 0 || H <= 0)
        return false;
    bool part = !all && wnd == S.wnd && x == S.x && y == S.y && S.pic.fits(W, H);
    modmee::PicBox box = part ? S.pic.changed(now, W, H, cols > 0 ? cols : W) : modmee::PicBox{0, 0, W, H};
    if (box.empty()) {
        if (!pp_alpha(wnd, alpha))
            return false;
        S.alpha = alpha, ++g_suct.same;
        return true;
    }
    if (GetTickCount64() - S.whole_at > 5000)
        part = false, box = {0, 0, W, H};
    const int w = box.x1 - box.x0, h = box.y1 - box.y0;
    g_pp.px.resize(static_cast<size_t>(w) * h);
    for (int row = 0; row < h; ++row) {
        const uint32_t* from = now + static_cast<size_t>(box.y0 + row) * W + box.x0;
        std::transform(from, from + w, g_pp.px.begin() + static_cast<ptrdiff_t>(row) * w, pp_point);
    }
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader;
    bi.bmiHeader.biWidth = w, bi.bmiHeader.biHeight = -h;  // (the first line is the top one)
    bi.bmiHeader.biPlanes = 1, bi.bmiHeader.biBitCount = 32, bi.bmiHeader.biCompression = BI_RGB;
    const HDC dc = pp_alpha(wnd, alpha) ? GetDC(wnd) : nullptr;  // (the first time the window comes into being here: its picture at once)
    const int lines = dc ? SetDIBitsToDevice(dc, box.x0, box.y0, w, h, 0, 0, 0, h, g_pp.px.data(), &bi, DIB_RGB_COLORS) : 0;
    if (dc)
        ReleaseDC(wnd, dc);
    if (lines <= 0) {
        S.pic.forget();  // (nobody knows what the window has now: all of it next time)
        return false;
    }
    S.pic.keep(now, W, H, box);
    S.wnd = wnd, S.x = x, S.y = y, S.alpha = alpha;
    if (part)
        ++g_suct.part;
    else
        ++g_suct.whole, S.whole_at = GetTickCount64();
    g_suct.points += static_cast<uint64_t>(box.points());
    return true;
}
