// #74, panel_float: the mouse over the view. On Windows it goes through F5's empty middle to the window below it (cg_catch). Here
// nothing is cut out of F5's window, so it hears that mouse itself and hands it on. false: it is F5's own.
bool pf_view(HWND h, UINT m, WPARAM wp, LPARAM lp, LRESULT& r)
{
    CgWin& g = g_cgw;
    if (!g_pf.on || !g.shown)
        return false;
    const bool held = g.drag >= 0 || g.orbit;
    POINT at{static_cast<short>(LOWORD(lp)), static_cast<short>(HIWORD(lp))};
    switch (m) {
    case WM_CAPTURECHANGED:
        if (held)
            cg_catch(h, m, wp, lp);
        return false;  // (F5's own part of it as well)
    case WM_SETCURSOR:
        if (!GetCursorPos(&at) || !ScreenToClient(h, &at))
            return false;
        break;
    case WM_LBUTTONDOWN:
    case WM_LBUTTONUP:
    case WM_RBUTTONDOWN:
    case WM_MBUTTONDOWN:
    case WM_MOUSEMOVE:
        break;
    default:
        return false;
    }
    if (!held && (GetCapture() == h || at.x >= g.W || !pf_empty(at.x, at.y)))
        return false;  // a slider that is held, F5's bars, its list
    r = cg_catch(h, m, wp, lp);
    return true;
}
