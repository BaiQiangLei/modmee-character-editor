// How each picture of F5 is drawn (panel_tape, panel_direct): asked at its beginning (core/panel_way.hpp decides), done at its end.
// Panel thread only.
#include "panel_direct.inc"
struct SuWayNow {
    modmee::way::Drawn way = modmee::way::Drawn::AsBefore;
    const char* why = nullptr;     // said in the log already
    bool strange = false;          // a call SuPaper does not know: not asked again in this run
    ULONGLONG asked = 0;           // when the screen was asked last
    bool shared = false, here = false;
} g_su_way;
modmee::way::Choice su_way_choose()
{
    modmee::way::Facts f;
    f.steps_on = g_cfg.panel_tape, f.direct_on = g_cfg.panel_direct;
    if (!f.steps_on && !f.direct_on)
        return {};
    static const bool windows = !pp_wine();
    float x = 0, y = 0;
    if (g_su.rt)
        g_su.rt->GetDpi(&x, &y);
    f.calls_known = !g_su_way.strange;
    f.points = x == 96 && y == 96;
    f.windows = windows;
    f.own_points = !g_cfg.panel_plain && !g_pp_auto.load();
    if (f.direct_on && windows) {
        f.card = !g_cfg.panel_software;
        f.functions = su_direct_calls().all();
        f.healthy = !g_su_glass.refused_now && g_su_glass.refused < 3;
        if (const ULONGLONG ms = GetTickCount64(); f.functions && (!g_su_way.asked || ms - g_su_way.asked > 2000)) {
            int state = 0;  // QUERY_USER_NOTIFICATION_STATE; 3: something has the screen for itself
            g_su_way.asked = ms;
            g_su_way.shared = SUCCEEDED(su_direct_calls().state(&state)) && state != 3;
            g_su_way.here = !GetSystemMetrics(SM_REMOTESESSION);
        }
        f.shared = g_su_way.shared, f.here = g_su_way.here;
    }
    return modmee::way::choose(f);
}
// Where this picture is drawn. null: at once, on Direct2D's own target, as in 0.42.7
ID2D1RenderTarget* su_paper_begin(CcWin& w, int W, int H)
{
    using modmee::way::Drawn;
    auto c = su_way_choose();
    if (c.way == Drawn::Direct && !su_glass_make(g_cc_wnd.load()))
        ++g_su_glass.refused, g_su_glass.refused_now = true, c = su_way_choose();
    if (c.way != g_su_way.way || c.why != g_su_way.why) {
        static const char* const WAY[] = {"as before", "from its steps, only what differs (panel_tape)", "from its steps, straight to the screen (panel_direct)"};
        logf("F5: its picture is drawn %s%s%s", WAY[static_cast<int>(c.way)], c.why ? "; a switch asks for more, but " : "", c.why ? c.why : "");
        // Pictures and brushes belong to the device they were made with: from and to the direct way everything is made anew.
        if ((c.way == Drawn::Direct) != (g_su_way.way == Drawn::Direct)) {
            if (c.way != Drawn::Direct)
                su_glass_free();
            su_thumbs_free(), su_studio_free();
            g_su_paper.free();
        }
        g_su_way.way = c.way, g_su_way.why = c.why;
        su_paper_forget();
        g_sush.pic.forget();  // (F5's own window has the mask, or not yet)
        w.dirty = true;       // and the next picture is whole as well
    }
    g_su_direct = c.way == Drawn::Direct ? &su_glass_present : nullptr;
    if (c.way == Drawn::AsBefore) {
        if (g_su_paper.to)
            g_su_paper.free();
        su_paper_forget();
        return nullptr;
    }
    g_su_paper.begin(c.way == Drawn::Direct ? static_cast<ID2D1RenderTarget*>(g_su_glass.make) : g_su.rt, W, H);
    return &g_su_paper;
}
// The end of a picture. Failed: everything is made anew, and it is drawn again.
HRESULT su_paper_end(ID2D1RenderTarget* rt, int W, int H)
{
    if (rt != &g_su_paper)
        return rt->EndDraw();
    if (g_su_paper.odd || g_su_paper.now.depth()) {
        g_su_way.strange = true;
        return E_FAIL;
    }
    if (g_su_way.way != modmee::way::Drawn::Direct)
        return su_paper_draw(g_su.rt, W, H);
    const HRESULT hr = su_glass_draw(W, H);
    if (FAILED(hr))
        su_glass_refused("the graphics card did not draw it", hr);
    return hr;
}
void su_ways_free()
{
    su_glass_free();
    g_su_paper.free();
    su_paper_forget();
    g_su_way.way = modmee::way::Drawn::AsBefore;
}
