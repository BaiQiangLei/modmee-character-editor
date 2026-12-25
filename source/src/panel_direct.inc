// F5 straight from the graphics card to the screen (panel_direct). NOT TRIED IN THE GAME YET.
//
// The usual way draws a picture of F5 with the graphics card, copies it back into our memory (that waits for a card the game keeps
// busy), compares it, and hands it to Windows, which sends it to the graphics card again: more than half of the time of a picture.
// Here the steps that differ (panel_tape.inc) are drawn into a surface that Windows itself puts on the screen (DirectComposition).
// Nothing comes back and nothing is copied.
//
// Two windows, one above the other:
//  - F5's own window stays what it is: it has the focus, takes keys and mouse, and lets the mouse through where nothing is drawn. Its
//    picture is now only a mask: black with the faintest see-through-ness there is (1 of 255) wherever F5 has something.
//  - the glass above it shows the picture and takes nothing: no mouse, no focus. It belongs to F5's window: it stays above it and goes with it.
// Not a swap chain: programs that show figures over a game look for those in its process and would draw into ours.
//
// Which way a picture goes: core/panel_way.hpp. Whatever Windows refuses here, F5 goes on the usual way, at once.
// Panel thread only.
struct SuGlass {
    HWND wnd = nullptr, below = nullptr;
    wchar_t cls[64] = {};
    HINSTANCE inst = nullptr;
    ID3D11Device* d3d = nullptr;
    ID2D1Device* dev = nullptr;
    ID2D1DeviceContext* make = nullptr;  // its brushes and pictures are made with this one
    IDCompositionDesktopDevice* comp = nullptr;
    IDCompositionTarget* target = nullptr;
    IDCompositionVisual2* visual = nullptr;
    IDCompositionEffectGroup* effect = nullptr;  // how see-through all of it is, while F5 comes up
    IDCompositionSurface* surface = nullptr;
    int W = 0, H = 0;      // the surface
    int x = 0, y = 0, alpha = -1;
    bool shown = false;
    bool mask_new = false;  // the mask changed since F5's window last got it
    int full = -1;          // the panel's width in it (core/panel_tape.hpp)
    bool drew = false;      // the last picture changed something
    int refused = 0;        // in this run
    bool refused_now = false;  // since F5 opened
} g_su_glass;
struct SuDirectCalls {
    HRESULT(WINAPI* d3d)(IDXGIAdapter*, D3D_DRIVER_TYPE, HMODULE, UINT, const D3D_FEATURE_LEVEL*, UINT, UINT, ID3D11Device**, D3D_FEATURE_LEVEL*, ID3D11DeviceContext**) = nullptr;
    HRESULT(WINAPI* comp)(IUnknown*, REFIID, void**) = nullptr;
    HRESULT(WINAPI* state)(int*) = nullptr;  // SHQueryUserNotificationState
    bool all() const { return d3d && comp && state; }
};
const SuDirectCalls& su_direct_calls()
{
    static const SuDirectCalls calls = [] {
        const auto find = [](const wchar_t* file, const char* name) -> void* {  // Windows' own file, never one beside the game
            const HMODULE m = LoadLibraryExW(file, nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
            return m ? reinterpret_cast<void*>(GetProcAddress(m, name)) : nullptr;
        };
        SuDirectCalls c;
        c.d3d = reinterpret_cast<decltype(c.d3d)>(find(L"d3d11.dll", "D3D11CreateDevice"));
        c.comp = reinterpret_cast<decltype(c.comp)>(find(L"dcomp.dll", "DCompositionCreateDevice2"));
        c.state = reinterpret_cast<decltype(c.state)>(find(L"shell32.dll", "SHQueryUserNotificationState"));
        return c;
    }();
    return calls;
}
LRESULT CALLBACK su_glass_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    return m == WM_NCHITTEST ? HTTRANSPARENT : m == WM_MOUSEACTIVATE ? MA_NOACTIVATE : DefWindowProcW(h, m, w, l);
}
void su_glass_hide()  // F5 is put away
{
    SuGlass& G = g_su_glass;
    if (G.wnd && G.shown)
        ShowWindow(G.wnd, SW_HIDE);
    G.shown = false, G.alpha = -1;
    G.refused_now = false;  // the next time it is tried again (three times in a run)
}
void su_glass_free()
{
    SuGlass& G = g_su_glass;
    g_su_direct = nullptr;
    if (G.wnd)
        DestroyWindow(G.wnd);
    if (G.cls[0])
        UnregisterClassW(G.cls, G.inst);
    su_rel(G.surface), su_rel(G.effect), su_rel(G.visual), su_rel(G.target), su_rel(G.comp);
    su_rel(G.make), su_rel(G.dev), su_rel(G.d3d);
    const int refused = G.refused;
    const bool now = G.refused_now;
    G = SuGlass{};
    G.refused = refused, G.refused_now = now;
}
// what the way needs, made once; false: Windows refused something (said in the log), and nothing of it is kept
bool su_glass_make(HWND below)
{
    SuGlass& G = g_su_glass;
    if (G.wnd && G.below == below)
        return true;
    su_glass_free();
    const SuDirectCalls& call = su_direct_calls();
    IDXGIDevice* dx = nullptr;
    ID2D1Factory1* f = nullptr;
    const char* step = "the graphics card";
    HRESULT hr = call.d3d(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, &G.d3d, nullptr, nullptr);
    if (SUCCEEDED(hr))
        hr = G.d3d->QueryInterface(__uuidof(IDXGIDevice), reinterpret_cast<void**>(&dx));
    if (SUCCEEDED(hr))
        step = "Direct2D", hr = g_su.f->QueryInterface(__uuidof(ID2D1Factory1), reinterpret_cast<void**>(&f));
    if (SUCCEEDED(hr))
        hr = f->CreateDevice(dx, &G.dev);
    if (SUCCEEDED(hr))
        hr = G.dev->CreateDeviceContext(D2D1_DEVICE_CONTEXT_OPTIONS_NONE, &G.make);
    if (SUCCEEDED(hr))
        G.make->SetDpi(96, 96), step = "DirectComposition", hr = call.comp(G.dev, __uuidof(IDCompositionDesktopDevice), reinterpret_cast<void**>(&G.comp));
    su_rel(dx), su_rel(f);
    if (SUCCEEDED(hr)) {
        step = "the window";
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCWSTR>(&su_glass_proc), &G.inst);
        swprintf(G.cls, 64, L"ModmeeGlass_%lu_%lu", GetCurrentProcessId(), GetTickCount());
        WNDCLASSW wc{};
        wc.lpfnWndProc = &su_glass_proc;
        wc.hInstance = G.inst;
        wc.lpszClassName = G.cls;
        if (!RegisterClassW(&wc))
            G.cls[0] = 0, hr = E_FAIL;
        else {
            // (NOREDIRECTIONBITMAP: Windows keeps no picture of its own for it. LAYERED + TRANSPARENT: the mouse goes on to what is below.)
            G.wnd = CreateWindowExW(WS_EX_NOREDIRECTIONBITMAP | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, G.cls, L"Modmee picture", WS_POPUP, 0, 0, 10, 10,
                                    below, nullptr, G.inst, nullptr);
            hr = G.wnd && SetLayeredWindowAttributes(G.wnd, 0, 255, LWA_ALPHA) ? S_OK : E_FAIL;
        }
    }
    if (SUCCEEDED(hr))
        step = "the picture's place", hr = G.comp->CreateTargetForHwnd(G.wnd, TRUE, &G.target);
    if (SUCCEEDED(hr))
        hr = G.comp->CreateVisual(&G.visual);
    if (SUCCEEDED(hr))
        hr = G.comp->CreateEffectGroup(&G.effect);
    if (SUCCEEDED(hr))
        hr = G.target->SetRoot(G.visual);
    if (FAILED(hr)) {
        logf("F5: not straight to the screen on this PC: %s refused (0x%08lX); it goes the usual way (panel_direct)", step, static_cast<unsigned long>(hr));
        su_glass_free();
        return false;
    }
    G.below = below;
    return true;
}
bool su_glass_refused(const char* step, HRESULT hr)  // F5 goes on the usual way, with this very picture
{
    SuGlass& G = g_su_glass;
    ++G.refused, G.refused_now = true;
    if (G.wnd && G.shown)
        ShowWindow(G.wnd, SW_HIDE);  // (what it shows is old)
    G.shown = false;
    g_su_direct = nullptr;
    logf("F5: straight to the screen no more: %s (0x%08lX); it goes the usual way, %s", step, static_cast<unsigned long>(hr), G.refused < 3 ? "until F5 is opened again" : "in this run");
    return false;
}
// The picture on the paper goes onto the glass: what differs from the last one, drawn by the same steps
HRESULT su_glass_draw(int W, int H)
{
    SuGlass& G = g_su_glass;
    SuPaper& P = g_su_paper;
    if (!G.surface || G.W != W || G.H != H) {
        su_rel(G.surface);
        P.known = false;
        const HRESULT hr = G.comp->CreateSurface(static_cast<UINT>(W), static_cast<UINT>(H), DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_ALPHA_MODE_PREMULTIPLIED, &G.surface);
        if (FAILED(hr))
            return hr;
        G.W = W, G.H = H;
        const HRESULT put = G.visual->SetContent(G.surface);
        if (FAILED(put))
            return put;
    }
    if (const HRESULT lost = G.d3d->GetDeviceRemovedReason(); FAILED(lost))
        return lost;
    const modmee::PicBox part = P.known ? modmee::tape::differs(P.was, P.now) : modmee::PicBox{0, 0, W, H};
    G.drew = !part.empty();
    if (G.drew) {
        const RECT r{part.x0, part.y0, part.x1, part.y1};
        POINT at{};
        ID2D1DeviceContext* dc = nullptr;
        HRESULT hr = G.surface->BeginDraw(&r, __uuidof(ID2D1DeviceContext), reinterpret_cast<void**>(&dc), &at);  // (a surface keeps what lies outside of it)
        if (FAILED(hr))
            return hr;
        dc->SetDpi(96, 96);
        dc->SetTransform(D2D1::Matrix3x2F::Translation(static_cast<float>(at.x - part.x0), static_cast<float>(at.y - part.y0)));
        dc->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE);
        dc->PushAxisAlignedClip(D2D1::RectF(static_cast<float>(part.x0), static_cast<float>(part.y0), static_cast<float>(part.x1), static_cast<float>(part.y1)), D2D1_ANTIALIAS_MODE_ALIASED);
        dc->Clear(D2D1::ColorF(0, 0, 0, 0));
        P.play(dc, part);
        dc->PopAxisAlignedClip();
        dc->SetTransform(D2D1::IdentityMatrix());
        dc->Release();
        hr = G.surface->EndDraw();
        if (FAILED(hr))
            return hr;
        // where F5 has something, its own window below takes the mouse
        GdiFlush();
        if (!P.known)
            G.full = -1;
        if (modmee::tape::mask(P.now, part, static_cast<uint32_t*>(g_su.bits), G.full))
            G.mask_new = true;
        su_owed(&part);
    }
    P.done();
    return S_OK;
}
// su_present() for this way (g_su_direct)
bool su_glass_present(HWND wnd, int x, int y, int alpha, bool all)
{
    SuGlass& G = g_su_glass;
    if (all || !G.shown || G.mask_new) {  // the mask, the usual way
        const auto self = std::exchange(g_su_direct, nullptr);
        const bool given = su_present(wnd, x, y, 255, all || !G.shown);
        g_su_direct = self;
        if (!given)
            return su_glass_refused("F5's window did not take its mask", E_FAIL);
        G.mask_new = false;
    }
    HRESULT hr = S_OK;
    const bool faded = alpha != G.alpha;
    if (faded) {
        if (alpha < 255)
            hr = G.effect->SetOpacity(static_cast<float>(std::clamp(alpha, 0, 255)) / 255.f);
        if (SUCCEEDED(hr))
            hr = G.visual->SetEffect(alpha < 255 ? G.effect : nullptr);
    }
    if (SUCCEEDED(hr) && (G.drew || faded || !G.shown))
        hr = G.comp->Commit();
    if (FAILED(hr))
        return su_glass_refused("Windows did not take the picture", hr);
    G.alpha = alpha, g_sush.alpha = alpha;
    if (all || !G.shown || x != G.x || y != G.y) {
        SetWindowPos(G.wnd, HWND_TOPMOST, x, y, G.W, G.H, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        G.x = x, G.y = y, G.shown = true;
    }
    if (G.drew)
        ++g_suct.direct;
    else if (!all && !faded)
        ++g_suct.same;
    G.drew = false;
    return true;
}
