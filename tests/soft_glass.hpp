#pragma once
// As much of Windows as F5's picture needs on its way to the screen, in plain C++ (tests/panel_way.py): windows that show a bitmap, and
// a second one that shows what the graphics card drew (Direct3D, DirectComposition). What a screen would show can be asked for, point by
// point. Every call of the new way can be refused: the n-th one, or for good.
#include "soft_d2d.hpp"
#include <atomic>
#include <cstdarg>
#include <set>
#include <type_traits>
#define WINAPI
#define CALLBACK
using DWORD = unsigned long;
using WPARAM = uintptr_t;
using LPARAM = intptr_t;
using LRESULT = intptr_t;
using BYTE = uint8_t;
using LPCWSTR = const wchar_t*;
struct Wnd;
using HWND = Wnd*;
using HMODULE = const void*;
using HINSTANCE = const void*;
using WNDPROC = LRESULT (*)(HWND, UINT, WPARAM, LPARAM);
struct WNDCLASSW { UINT style; WNDPROC lpfnWndProc; HINSTANCE hInstance; LPCWSTR lpszClassName; };
struct SIZE { LONG cx, cy; };
struct BLENDFUNCTION { BYTE op, flags, SourceConstantAlpha, format; };
struct UPDATELAYEREDWINDOWINFO { DWORD cbSize; HDC hdcDst; const POINT* pptDst; const SIZE* psize; HDC hdcSrc; const POINT* pptSrc; uint32_t crKey; const BLENDFUNCTION* pblend; DWORD dwFlags; const RECT* prcDirty; };
struct BITMAPINFO { struct { uint32_t biSize; int biWidth, biHeight; uint16_t biPlanes, biBitCount; uint32_t biCompression; } bmiHeader; };
enum { AC_SRC_OVER = 0, AC_SRC_ALPHA = 1, ULW_ALPHA = 2, LWA_COLORKEY = 1, LWA_ALPHA = 2, BI_RGB = 0, DIB_RGB_COLORS = 0, GWL_EXSTYLE = -20, SM_REMOTESESSION = 0x1000, SW_HIDE = 0 };
enum : DWORD { WS_EX_TOPMOST = 8, WS_EX_TRANSPARENT = 0x20, WS_EX_TOOLWINDOW = 0x80, WS_EX_LAYERED = 0x80000, WS_EX_NOREDIRECTIONBITMAP = 0x200000, WS_EX_NOACTIVATE = 0x8000000, WS_POPUP = 0x80000000 };
enum { SWP_NOACTIVATE = 0x10, SWP_SHOWWINDOW = 0x40, WM_NCHITTEST = 0x84, WM_MOUSEACTIVATE = 0x21, HTTRANSPARENT = -1, MA_NOACTIVATE = 3 };
enum { GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4, GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT = 2, LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800 };
#define HWND_TOPMOST nullptr
enum D3D_DRIVER_TYPE { D3D_DRIVER_TYPE_HARDWARE = 1 };
enum D3D_FEATURE_LEVEL {};
enum { D3D11_CREATE_DEVICE_BGRA_SUPPORT = 0x20, D3D11_SDK_VERSION = 7 };
enum D2D1_DEVICE_CONTEXT_OPTIONS { D2D1_DEVICE_CONTEXT_OPTIONS_NONE };
enum DXGI_ALPHA_MODE { DXGI_ALPHA_MODE_PREMULTIPLIED = 1 };
constexpr HRESULT DXGI_ERROR_DEVICE_REMOVED = -5;
struct IDXGIAdapter;
struct ID3D11DeviceContext;
struct IDXGIDevice : IUnknown {};
struct ID3D11Device : IUnknown { virtual HRESULT GetDeviceRemovedReason() = 0; };
struct ID2D1Device : IUnknown { virtual HRESULT CreateDeviceContext(D2D1_DEVICE_CONTEXT_OPTIONS, ID2D1DeviceContext**) = 0; };
struct ID2D1Factory : IUnknown {};
struct ID2D1Factory1 : ID2D1Factory { virtual HRESULT CreateDevice(IDXGIDevice*, ID2D1Device**) = 0; };
struct IDCompositionSurface : IUnknown {
    virtual HRESULT BeginDraw(const RECT*, REFIID, void**, POINT*) = 0;
    virtual HRESULT EndDraw() = 0;
};
struct IDCompositionEffectGroup : IUnknown { virtual HRESULT SetOpacity(float) = 0; };
struct IDCompositionVisual2 : IUnknown {
    virtual HRESULT SetContent(IUnknown*) = 0;
    virtual HRESULT SetEffect(IUnknown*) = 0;
};
struct IDCompositionTarget : IUnknown { virtual HRESULT SetRoot(IUnknown*) = 0; };
struct IDCompositionDesktopDevice : IUnknown {
    virtual HRESULT Commit() = 0;
    virtual HRESULT CreateTargetForHwnd(HWND, BOOL, IDCompositionTarget**) = 0;
    virtual HRESULT CreateVisual(IDCompositionVisual2**) = 0;
    virtual HRESULT CreateEffectGroup(IDCompositionEffectGroup**) = 0;
    virtual HRESULT CreateSurface(UINT, UINT, DXGI_FORMAT, DXGI_ALPHA_MODE, IDCompositionSurface**) = 0;
};
struct Wnd {
    DWORD ex = 0;
    HWND owner = nullptr;
    int x = 0, y = 0, w = 0, h = 0;
    bool shown = false;
    Dib px;           // F5's own window: what it was given
    int alpha = 255;  // ... and how see-through all of it is
    int way = 0;      // 1: every point its own (UpdateLayeredWindow), 2: SetLayeredWindowAttributes. Windows refuses the one after the other
    struct IDCompositionTarget* target = nullptr;
};
namespace soft {
// ---- what is refused ----
inline int asked = 0, refuse_at = 0;     // the n-th call from now on
inline std::string refused, always;      // the one that was; one that is refused every time
inline std::vector<std::string> names;   // every call so far
inline bool no(const char* what)
{
    names.push_back(what);
    if (++asked == refuse_at || always == what)
        return refused = what, true;
    return false;
}
inline int count(const char* what) { return static_cast<int>(std::count(names.begin(), names.end(), what)); }
// ---- the graphics card and DirectComposition: nothing is seen before Commit ----
inline HRESULT removed = S_OK;  // the graphics card went away
struct Context final : Target<ID2D1DeviceContext> {
    void BeginDraw() override { assert(!"a surface begins and ends its own pictures"); }
    HRESULT EndDraw(D2D1_TAG*, D2D1_TAG*) override { return assert(!"a surface begins and ends its own pictures"), E_FAIL; }
};
struct Surface final : Thing<IDCompositionSurface> {
    Dib px;  // everything drawn; seen from the next Commit on
    RECT at{};
    Context* dc = nullptr;
    const void* made_with;
    static constexpr int DX = 7, DY = 5;  // (a surface lies anywhere in a larger one)
    Surface(int w, int h, const void* d) : made_with(d) { px.w = w, px.h = h, px.px.assign(static_cast<size_t>(w) * h, 0xBAD0BAD0u); }
    ~Surface() override { assert(!dc); }
    HRESULT BeginDraw(const RECT* r, REFIID want, void** out, POINT* p) override
    {
        if (no("the surface: BeginDraw"))
            return E_FAIL;
        assert(want == typeid(ID2D1DeviceContext) && !dc && r && r->left >= 0 && r->top >= 0 && r->right <= px.w && r->bottom <= px.h && r->left < r->right && r->top < r->bottom);
        at = *r, dc = new Context, dc->with(made_with), dc->card.begin(r->right - r->left + DX + 3, r->bottom - r->top + DY + 2);
        dc->AddRef();
        *out = static_cast<ID2D1DeviceContext*>(dc), *p = {DX, DY};
        return S_OK;
    }
    HRESULT EndDraw() override
    {
        assert(dc && dc->refs == 1 && dc->card.open.empty());  // (nobody may hold it any more)
        const bool bad = no("the surface: EndDraw");
        for (int y = 0; !bad && y < at.bottom - at.top; ++y)
            std::memcpy(px.px.data() + static_cast<size_t>(y + at.top) * px.w + at.left, dc->card.px.data() + static_cast<size_t>(y + DY) * dc->card.w + DX, static_cast<size_t>(at.right - at.left) * 4);
        for (int y = 0; y < dc->card.h; ++y)  // nothing may be drawn beside its place: another surface may lie there
            for (int x = 0; x < dc->card.w; ++x)
                if (x < DX || y < DY || x >= DX + at.right - at.left || y >= DY + at.bottom - at.top)
                    assert(dc->card.px[static_cast<size_t>(y) * dc->card.w + x] == 0xDEADBEEF);
        dc->Release(), dc = nullptr;
        return bad ? E_FAIL : S_OK;
    }
};
struct Effect final : Thing<IDCompositionEffectGroup> {
    float opacity = 1;
    HRESULT SetOpacity(float o) override { return no("the effect: SetOpacity") ? E_FAIL : (opacity = o, S_OK); }
};
template <class T> void hold(T*& where, T* what)
{
    if (what)
        what->AddRef();
    if (where)
        where->Release();
    where = what;
}
struct Visual final : Thing<IDCompositionVisual2> {
    Surface* content = nullptr;
    Effect* effect = nullptr;
    ~Visual() override { hold<Surface>(content, nullptr), hold<Effect>(effect, nullptr); }
    HRESULT SetContent(IUnknown* s) override { return no("the visual: SetContent") ? E_FAIL : (hold(content, static_cast<Surface*>(static_cast<IDCompositionSurface*>(s))), S_OK); }
    HRESULT SetEffect(IUnknown* e) override { return no("the visual: SetEffect") ? E_FAIL : (hold(effect, static_cast<Effect*>(static_cast<IDCompositionEffectGroup*>(e))), S_OK); }
};
struct Goal final : Thing<IDCompositionTarget> {
    Visual* root = nullptr;
    Dib seen;  // since the last Commit
    float opacity = 1;
    ~Goal() override;
    HWND of = nullptr;
    HRESULT SetRoot(IUnknown* v) override { return no("the target: SetRoot") ? E_FAIL : (hold(root, static_cast<Visual*>(static_cast<IDCompositionVisual2*>(v))), S_OK); }
    void commit()
    {
        if (root && root->content)
            assert(!root->content->dc), seen = root->content->px, opacity = root->effect ? root->effect->opacity : 1;
        else
            seen = {};
    }
};
inline std::set<Goal*> goals;
inline Goal::~Goal() { hold<Visual>(root, nullptr), goals.erase(this); if (of) of->target = nullptr; }
struct Composer final : Thing<IDCompositionDesktopDevice> {
    const void* made_with;
    explicit Composer(const void* d) : made_with(d) {}
    HRESULT Commit() override
    {
        if (no("Commit"))
            return E_FAIL;
        for (Goal* g : goals)
            g->commit();
        return S_OK;
    }
    HRESULT CreateTargetForHwnd(HWND w, BOOL top, IDCompositionTarget** o) override
    {
        if (no("CreateTargetForHwnd"))
            return *o = nullptr, E_FAIL;
        assert(w && top && w->ex & WS_EX_NOREDIRECTIONBITMAP && !w->target);
        auto* g = new Goal;
        g->of = w, w->target = g, goals.insert(g);
        return *o = g, S_OK;
    }
    HRESULT CreateVisual(IDCompositionVisual2** o) override { return no("CreateVisual") ? (*o = nullptr, E_FAIL) : (*o = new Visual, S_OK); }
    HRESULT CreateEffectGroup(IDCompositionEffectGroup** o) override { return no("CreateEffectGroup") ? (*o = nullptr, E_FAIL) : (*o = new Effect, S_OK); }
    HRESULT CreateSurface(UINT w, UINT h, DXGI_FORMAT f, DXGI_ALPHA_MODE a, IDCompositionSurface** o) override
    {
        assert(w && h && f == DXGI_FORMAT_B8G8R8A8_UNORM && a == DXGI_ALPHA_MODE_PREMULTIPLIED);
        return no("CreateSurface") ? (*o = nullptr, E_FAIL) : (*o = new Surface(static_cast<int>(w), static_cast<int>(h), made_with), S_OK);
    }
};
struct Dx final : Thing<IDXGIDevice> {};
struct Graphics final : Thing<ID3D11Device> {
    HRESULT QueryInterface(REFIID what, void** o) override
    {
        assert(what == typeid(IDXGIDevice));
        return no("the graphics card as IDXGIDevice") ? (*o = nullptr, E_NOINTERFACE) : (*o = static_cast<IDXGIDevice*>(new Dx), S_OK);
    }
    HRESULT GetDeviceRemovedReason() override { return removed; }
};
struct Device final : Thing<ID2D1Device> {
    HRESULT CreateDeviceContext(D2D1_DEVICE_CONTEXT_OPTIONS, ID2D1DeviceContext** o) override
    {
        if (no("CreateDeviceContext"))
            return *o = nullptr, E_FAIL;
        auto* c = new Context;
        c->with(static_cast<const ID2D1Device*>(this));
        return *o = c, S_OK;
    }
};
struct Factory final : Thing<ID2D1Factory1> {
    HRESULT QueryInterface(REFIID what, void** o) override
    {
        assert(what == typeid(ID2D1Factory1));
        if (no("Direct2D as ID2D1Factory1"))
            return *o = nullptr, E_NOINTERFACE;
        AddRef();
        return *o = static_cast<ID2D1Factory1*>(this), S_OK;
    }
    HRESULT CreateDevice(IDXGIDevice* d, ID2D1Device** o) override { return assert(d), no("Direct2D: CreateDevice") ? (*o = nullptr, E_FAIL) : (*o = new Device, S_OK); }
};
inline HRESULT make_card(IDXGIAdapter*, D3D_DRIVER_TYPE t, HMODULE, UINT flags, const D3D_FEATURE_LEVEL*, UINT, UINT, ID3D11Device** o, D3D_FEATURE_LEVEL*, ID3D11DeviceContext**)
{
    assert(t == D3D_DRIVER_TYPE_HARDWARE && flags == D3D11_CREATE_DEVICE_BGRA_SUPPORT);
    return no("D3D11CreateDevice") ? (*o = nullptr, E_FAIL) : (*o = new Graphics, S_OK);
}
inline HRESULT make_composer(IUnknown* d, REFIID what, void** o)
{
    const auto* d2d = dynamic_cast<const ID2D1Device*>(d);
    assert(d2d && what == typeid(IDCompositionDesktopDevice));
    return no("DCompositionCreateDevice2") ? (*o = nullptr, E_FAIL) : (*o = static_cast<IDCompositionDesktopDevice*>(new Composer(d2d)), S_OK);
}
inline int busy = 5;  // QUERY_USER_NOTIFICATION_STATE; 3: something has the screen for itself
inline HRESULT ask_state(int* s) { return no("SHQueryUserNotificationState") ? E_FAIL : (*s = busy, S_OK); }
// ---- windows ----
inline std::set<HWND> windows;
inline std::set<std::wstring> classes;
inline std::string missing;  // a file or a function this Windows does not have
inline const char* wine = nullptr;
inline const char* wine_version() { return wine; }
inline bool remote = false;
inline double now_ms = 100000;
inline int loaded = 0;       // files asked for
inline uint64_t handed = 0;  // points given to F5's own window
inline Dib a_dc;
}  // namespace soft
inline uint64_t GetTickCount64() { return static_cast<uint64_t>(soft::now_ms); }
inline DWORD GetTickCount() { return static_cast<DWORD>(soft::now_ms); }
inline DWORD GetCurrentProcessId() { return 4711; }
inline int GetSystemMetrics(int what) { return assert(what == SM_REMOTESESSION), soft::remote; }
inline HMODULE GetModuleHandleW(const wchar_t* n) { return n; }
inline BOOL GetModuleHandleExW(DWORD, LPCWSTR, HINSTANCE* o) { return *o = &soft::loaded, 1; }
inline HMODULE LoadLibraryExW(const wchar_t* file, void*, DWORD flags)
{
    assert(flags == LOAD_LIBRARY_SEARCH_SYSTEM32);
    ++soft::loaded;
    std::string n;
    for (const wchar_t* c = file; *c; ++c)
        n += static_cast<char>(*c);
    return n == soft::missing ? nullptr : file;
}
inline void* GetProcAddress(HMODULE, const char* n)
{
    const std::string name = n;
    if (name == soft::missing)
        return nullptr;
    if (name == "wine_get_version")
        return soft::wine ? reinterpret_cast<void*>(&soft::wine_version) : nullptr;
    if (name == "D3D11CreateDevice")
        return reinterpret_cast<void*>(&soft::make_card);
    if (name == "DCompositionCreateDevice2")
        return reinterpret_cast<void*>(&soft::make_composer);
    if (name == "SHQueryUserNotificationState")
        return reinterpret_cast<void*>(&soft::ask_state);
    assert(!"a function nobody knows");
    return nullptr;
}
inline LRESULT DefWindowProcW(HWND, UINT, WPARAM, LPARAM) { return 0; }
inline int RegisterClassW(const WNDCLASSW* c) { return soft::no("RegisterClassW") ? 0 : (soft::classes.insert(c->lpszClassName), 1); }
inline BOOL UnregisterClassW(LPCWSTR n, HINSTANCE) { return static_cast<BOOL>(soft::classes.erase(n)); }
inline HWND CreateWindowExW(DWORD ex, LPCWSTR cls, LPCWSTR, DWORD, int x, int y, int w, int h, HWND owner, void*, HINSTANCE, void*)
{
    assert(soft::classes.count(cls));
    if (soft::no("CreateWindowExW"))
        return nullptr;
    auto* n = new Wnd{ex, owner, x, y, w, h};
    return soft::windows.insert(n), n;
}
inline BOOL DestroyWindow(HWND w)
{
    assert(soft::windows.count(w));
    if (w->target)
        static_cast<soft::Goal*>(w->target)->of = nullptr;
    soft::windows.erase(w);
    delete w;
    return 1;
}
inline BOOL ShowWindow(HWND w, int how) { return assert(soft::windows.count(w) && how == SW_HIDE), w->shown = false, 1; }
inline BOOL SetWindowPos(HWND w, HWND, int x, int y, int cx, int cy, UINT flags)
{
    assert(soft::windows.count(w) && flags == (SWP_NOACTIVATE | SWP_SHOWWINDOW));
    w->x = x, w->y = y, w->w = cx, w->h = cy, w->shown = true;
    return 1;
}
inline BOOL SetLayeredWindowAttributes(HWND w, uint32_t key, BYTE alpha, DWORD what)
{
    if (what == LWA_ALPHA && soft::no("SetLayeredWindowAttributes"))
        return 0;
    if (w->way == 1 || !(w->ex & WS_EX_LAYERED))
        return 0;
    assert(what == LWA_ALPHA || key == 0x010001);
    w->way = 2, w->alpha = alpha;
    return 1;
}
inline intptr_t GetWindowLongPtrW(HWND w, int at) { return assert(at == GWL_EXSTYLE), static_cast<intptr_t>(w->ex); }
inline void SetWindowLongPtrW(HWND w, int, intptr_t to)
{
    if (!(static_cast<DWORD>(to) & WS_EX_LAYERED))
        w->way = 0, w->px = {};  // (what it had to show is gone)
    w->ex = static_cast<DWORD>(to);
}
inline HDC GetDC(HWND) { return &soft::a_dc; }
inline int ReleaseDC(HWND, HDC) { return 1; }
inline void GdiFlush() {}
inline int SetDIBitsToDevice(HDC, int px, int py, DWORD w, DWORD h, int, int, UINT, UINT, const void* bits, const BITMAPINFO*, UINT)  // (panel_plain: into the one window there is)
{
    for (HWND n : soft::windows)
        if (!n->owner) {
            assert(n->way == 2);
            if (n->px.w != n->w || n->px.h != n->h)
                n->px = {std::vector<uint32_t>(static_cast<size_t>(n->w) * n->h, 0x010001u), n->w, n->h};
            for (DWORD row = 0; row < h; ++row)
                std::memcpy(n->px.px.data() + static_cast<size_t>(py + static_cast<int>(row)) * n->w + px, static_cast<const uint32_t*>(bits) + static_cast<size_t>(row) * w, w * 4);
        }
    return static_cast<int>(h);
}
extern std::atomic<int> g_su_giving;  // shopui.inc: the step is told that a picture is on its way (f5_no_wait)
inline BOOL UpdateLayeredWindow(HWND w, HDC, const POINT* at, const SIZE* size, HDC from, const POINT*, uint32_t, const BLENDFUNCTION* bf, DWORD)
{
    assert(g_su_giving.load() == 1);
    if (soft::no("UpdateLayeredWindow") || w->way == 2 || !(w->ex & WS_EX_LAYERED))
        return 0;
    if (from) {
        assert(size->cx == from->w && size->cy == from->h);
        w->way = 1, w->px = *from, w->x = at->x, w->y = at->y, w->w = from->w, w->h = from->h;
        soft::handed += from->px.size();
    }
    w->alpha = bf->SourceConstantAlpha;
    return 1;
}
inline BOOL UpdateLayeredWindowIndirect(HWND w, const UPDATELAYEREDWINDOWINFO* u)
{
    assert(g_su_giving.load() == 1);
    if (soft::no("UpdateLayeredWindowIndirect") || w->way == 2)
        return 0;
    const RECT r = *u->prcDirty;
    assert(u->cbSize == sizeof *u && w->px.w == u->hdcSrc->w && w->px.h == u->hdcSrc->h && r.left >= 0 && r.top >= 0 && r.right <= w->px.w && r.bottom <= w->px.h && r.left < r.right && r.top < r.bottom);
    for (int y = r.top; y < r.bottom; ++y)
        std::memcpy(w->px.px.data() + static_cast<size_t>(y) * w->px.w + r.left, u->hdcSrc->px.data() + static_cast<size_t>(y) * w->px.w + r.left, static_cast<size_t>(r.right - r.left) * 4);
    w->alpha = u->pblend->SourceConstantAlpha, w->x = u->pptDst->x, w->y = u->pptDst->y;
    soft::handed += static_cast<uint64_t>(r.right - r.left) * (r.bottom - r.top);
    return 1;
}
namespace soft {
constexpr uint32_t GAME = 0xFF7A4C21;  // what the game shows behind F5
// what a screen shows at this place: the game, F5's own window over it, the glass over that
inline uint32_t screen(int x, int y)
{
    uint32_t c = GAME;
    for (const bool glass : {false, true})
        for (HWND w : windows) {
            if (!w->shown || (w->owner != nullptr) != glass || x < w->x || y < w->y || x >= w->x + w->w || y >= w->y + w->h)
                continue;
            const auto* g = static_cast<const Goal*>(w->target);
            const Dib* d = glass ? (g ? &g->seen : nullptr) : &w->px;
            if (!d || x - w->x >= d->w || y - w->y >= d->h)
                continue;
            const uint32_t p = d->px[static_cast<size_t>(y - w->y) * d->w + (x - w->x)];
            if (!glass && w->way == 2)
                c = p == 0x010001u ? c : Card::over(c, p | 0xFF000000u, static_cast<float>(w->alpha) / 255.f);
            else
                c = Card::over(c, p, glass ? g->opacity * static_cast<float>(w->alpha) / 255.f : static_cast<float>(w->alpha) / 255.f);
        }
    return c;
}
// does F5 take the mouse there? (Windows: a layered window with a see-through-ness of its own for every point takes it where that is not 0)
inline bool takes_mouse(int x, int y)
{
    for (HWND w : windows)
        if (w->shown && !(w->ex & WS_EX_TRANSPARENT) && x >= w->x && y >= w->y && x < w->x + w->px.w && y < w->y + w->px.h &&
            (w->way == 2 ? w->px.px[static_cast<size_t>(y - w->y) * w->px.w + (x - w->x)] != 0x010001u : w->px.px[static_cast<size_t>(y - w->y) * w->px.w + (x - w->x)] >> 24 != 0))
            return true;
    return false;
}
}  // namespace soft
