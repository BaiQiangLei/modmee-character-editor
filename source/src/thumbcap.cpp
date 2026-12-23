// ui2: takes the editor's card pictures - one frame of the game's own window, cropped to a square around the copy and
// written as a small PNG. Windows.Graphics.Capture on the game's HWND first: it sees the game's picture only, so
// Modmee's own windows (panel, body, dots) are never in it. If that cannot start (an old Windows, a refused capture), a
// grab of the screen with Modmee's windows hidden from capture (WDA_EXCLUDEFROMCAPTURE) for that one grab.
// Its own translation unit: the C++/WinRT headers stay out of plugin.cpp's unity build.
// All work runs on one worker thread; the game thread only asks (tc_ask) and looks at the answer (tc_poll). Nothing
// here touches the game: no natives, no game memory - pixels of a window only.
// ui2 B2: one ask can hold several squares (the bake's copies side by side: one frame, N cards), and the capture
// session stays open between asks (opened once for a whole bake, closed after TC_IDLE_MS without an ask) - a picture
// is the first frame composed after its ask, not a new session's second frame.
// VIEWCOVER (owner 12-11 14:32: "can we quickly stop \"taking pictures\" from blocking the viewport"): before the camera
// leaves the editor's own view for the rack, one frame of the game window is taken (the character as he sees it) and
// shown in a cover window over the game's picture until the camera is back on his view. The cover is a window of its own
// (layered, topmost, a tool window, never activated, click-through): the window capture sees the game window only, so the
// cover is never in a card picture. On the screen-grab way (no window capture here) there is no cover.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <dwmapi.h>
#include <wincodec.h>
#include <unknwn.h>
#include <winrt/base.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <filesystem>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "dwmapi.lib")
#pragma comment(lib, "windowscodecs.lib")
#pragma comment(lib, "windowsapp.lib")
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "gdi32.lib")
#pragma comment(lib, "ole32.lib")

#ifndef WDA_EXCLUDEFROMCAPTURE
#define WDA_EXCLUDEFROMCAPTURE 0x00000011
#endif

namespace {
namespace wgc = winrt::Windows::Graphics::Capture;
namespace wdx = winrt::Windows::Graphics::DirectX;
namespace wd3 = winrt::Windows::Graphics::DirectX::Direct3D11;

constexpr ULONGLONG TC_IDLE_MS = 4000;  // the open session is closed this long after the last ask
constexpr int TC_MAX_CROPS = 8;
struct Crop {
    float cx = 0.5f, cy = 0.5f, half = 0.25f;  // the square: centre in the client area (0..1 of its width / height), half side (of its height)
    std::wstring path;
    std::wstring path2;  // B2: also copied here once written (the body's folder: the newest picture of any look), empty: none
};
struct Ask {
    bool window_only = false;
    uint32_t id = 0;
    int kind = 0;  // 0 pictures; VIEWCOVER: 1 take the frame for the cover and show it, 2 take the cover away once the view is back
    uint32_t gen = 0;  // VIEWCOVER: which cover (kind 1)
    HWND below = nullptr;  // VIEWCOVER: the cover goes right under this window (Modmee's own over the game)
    std::wstring text;     // VIEWCOVER: the line in its corner (empty: none)
    HWND hwnd = nullptr;
    int out = 128;  // the PNGs' side in pixels
    std::vector<Crop> crops;
    int64_t qpc = 0;  // when it was asked (QPC, 100 ns): the frame must be composed after this
    ULONGLONG t0 = 0;
};
struct Answer {
    int st = 0;  // 0 waiting, 1 written (at least one square), -1 none
    bool grabbed = false;  // B2: the frame is in hand (the squares are being written): the camera may go elsewhere
    uint32_t mask = 0;  // the squares written
    float wait_ms = 0, total_ms = 0;  // ask -> frame, ask -> all written
    std::string why;
};
int64_t qpc_100ns()
{
    LARGE_INTEGER c{}, f{};
    QueryPerformanceCounter(&c);
    QueryPerformanceFrequency(&f);
    return static_cast<int64_t>(static_cast<double>(c.QuadPart) * 1e7 / static_cast<double>(f.QuadPart));
}
std::mutex g_mx;
std::condition_variable g_cv;
std::deque<Ask> g_q;
std::unordered_map<uint32_t, Answer> g_ans;
std::thread g_th;
bool g_quit = false;
bool g_block = true;  // FIX3 GUESS C, under g_mx. No new window or screen reads until explicitly unlocked.
uint32_t g_next = 0;
int g_way = 0;  // 0 not tried yet, 1 WGC works, 2 WGC refused: screen grab
// VIEWCOVER state (g_mx): the newest cover asked for, whether it is still wanted, how it went
uint32_t g_cov_ask = 0;     // the newest cover's number
bool g_cov_want = false;    // a cover is wanted now (the game thread: from the ask until the camera is back)
// TWITCH fix (0.31.1): the still used to go 2 composed frames after the camera was set back on the character (~20 ms
// with frame generation at ~90 fps), but the game shows a camera change 1-3 frames late, so the picture camera's view of
// a copy in other clothes came on the screen for one frame at the end of every picture moment (seen in a monitor capture:
// frames of the still, then one frame of a bare copy, then the character). Now the still stays until frames composed
// g_cov_tail_ms after the camera came back (0 = as before); a newer cover asked meanwhile ends the wait, it stays then.
std::atomic<int> g_cov_tail_ms{250};
int g_cov_st = 0;           // 0 none, 1 on its way, 2 on the screen, -1 none possible (g_cov_why)
std::string g_cov_why;
float g_cov_ms = 0;         // ask -> on the screen
int g_cov_w = 0, g_cov_h = 0;

// ---- the picture: a crop of BGRA rows, area-averaged to out x out, written through WIC (.tmp, then moved in place)
bool write_png(const std::wstring& path, const std::vector<uint8_t>& px, int side, std::string& why)
{
    std::error_code ec;
    std::filesystem::create_directories(std::filesystem::path(path).parent_path(), ec);
    const std::wstring tmp = path + L".tmp";
    IWICImagingFactory* f = nullptr;
    IWICStream* st = nullptr;
    IWICBitmapEncoder* enc = nullptr;
    IWICBitmapFrameEncode* fr = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&f));
    if (SUCCEEDED(hr))
        hr = f->CreateStream(&st);
    if (SUCCEEDED(hr))
        hr = st->InitializeFromFilename(tmp.c_str(), GENERIC_WRITE);
    if (SUCCEEDED(hr))
        hr = f->CreateEncoder(GUID_ContainerFormatPng, nullptr, &enc);
    if (SUCCEEDED(hr))
        hr = enc->Initialize(st, WICBitmapEncoderNoCache);
    if (SUCCEEDED(hr))
        hr = enc->CreateNewFrame(&fr, nullptr);
    if (SUCCEEDED(hr))
        hr = fr->Initialize(nullptr);
    if (SUCCEEDED(hr))
        hr = fr->SetSize(side, side);
    WICPixelFormatGUID fmt = GUID_WICPixelFormat32bppBGRA;
    if (SUCCEEDED(hr))
        hr = fr->SetPixelFormat(&fmt);
    if (SUCCEEDED(hr) && fmt != GUID_WICPixelFormat32bppBGRA)
        hr = E_FAIL;
    if (SUCCEEDED(hr))
        hr = fr->WritePixels(side, side * 4, static_cast<UINT>(px.size()), const_cast<BYTE*>(px.data()));
    if (SUCCEEDED(hr))
        hr = fr->Commit();
    if (SUCCEEDED(hr))
        hr = enc->Commit();
    if (fr)
        fr->Release();
    if (enc)
        enc->Release();
    if (st)
        st->Release();
    if (f)
        f->Release();
    if (FAILED(hr)) {
        DeleteFileW(tmp.c_str());
        char b[64];
        snprintf(b, sizeof b, "the PNG could not be written (0x%08lx)", static_cast<unsigned long>(hr));
        why = b;
        return false;
    }
    if (!MoveFileExW(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING)) {
        DeleteFileW(tmp.c_str());
        why = "the PNG could not be moved in place";
        return false;
    }
    return true;
}
// src: BGRA rows (pitch bytes apart) of the crop, w x h; out: side x side, opaque
bool shrink(const uint8_t* src, int pitch, int w, int h, int side, std::vector<uint8_t>& out, std::string& why)
{
    out.assign(static_cast<size_t>(side) * side * 4, 0);
    double sum = 0;
    for (int y = 0; y < side; ++y) {
        const int y0 = y * h / side, y1 = std::max(y0 + 1, (y + 1) * h / side);
        for (int x = 0; x < side; ++x) {
            const int x0 = x * w / side, x1 = std::max(x0 + 1, (x + 1) * w / side);
            uint32_t b = 0, g = 0, r = 0, n = 0;
            for (int yy = y0; yy < y1 && yy < h; ++yy) {
                const uint8_t* p = src + static_cast<size_t>(yy) * pitch + static_cast<size_t>(x0) * 4;
                for (int xx = x0; xx < x1 && xx < w; ++xx, p += 4)
                    b += p[0], g += p[1], r += p[2], ++n;
            }
            uint8_t* o = &out[(static_cast<size_t>(y) * side + x) * 4];
            if (n)
                o[0] = static_cast<uint8_t>(b / n), o[1] = static_cast<uint8_t>(g / n), o[2] = static_cast<uint8_t>(r / n);
            o[3] = 255;
            sum += o[0] + o[1] + o[2];
        }
    }
    if (sum / (3.0 * side * side) < 3.0) {  // a black frame (minimised, a loading screen, a refused grab): no picture is better
        why = "the frame was black";
        return false;
    }
    return true;
}
// the square in client pixels, kept inside the client area
bool crop_rect(const Crop& a, int cw, int ch, RECT& r)
{
    if (cw < 16 || ch < 16)
        return false;
    int half = static_cast<int>(a.half * ch);
    half = std::clamp(half, 8, std::min(cw, ch) / 2);
    int cx = static_cast<int>(a.cx * cw), cy = static_cast<int>(a.cy * ch);
    cx = std::clamp(cx, half, cw - half);
    cy = std::clamp(cy, half, ch - half);
    r = {cx - half, cy - half, cx + half, cy + half};
    return true;
}

// ---- Windows.Graphics.Capture: one session kept open while pictures are asked for (ui2 B2), closed after TC_IDLE_MS
struct Wgc {
    winrt::com_ptr<ID3D11Device> dev;
    winrt::com_ptr<ID3D11DeviceContext> ctx;
    wd3::IDirect3DDevice rtdev{nullptr};
    HWND hwnd = nullptr;
    wgc::GraphicsCaptureItem item{nullptr};
    wgc::Direct3D11CaptureFramePool pool{nullptr};
    wgc::GraphicsCaptureSession session{nullptr};
    winrt::Windows::Graphics::SizeInt32 size{};
    ULONGLONG used = 0;
    bool init(std::string& why)
    {
        if (dev)
            return true;
        D3D_FEATURE_LEVEL fl{};
        HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, dev.put(), &fl, ctx.put());
        if (FAILED(hr)) {
            char b[64];
            snprintf(b, sizeof b, "no D3D11 device (0x%08lx)", static_cast<unsigned long>(hr));
            why = b;
            dev = nullptr, ctx = nullptr;
            return false;
        }
        winrt::com_ptr<IDXGIDevice> dx = dev.as<IDXGIDevice>();
        winrt::com_ptr<IInspectable> insp;
        hr = CreateDirect3D11DeviceFromDXGIDevice(dx.get(), insp.put());
        if (FAILED(hr)) {
            why = "no WinRT device";
            dev = nullptr, ctx = nullptr;
            return false;
        }
        rtdev = insp.as<wd3::IDirect3DDevice>();
        return true;
    }
    void close()
    {
        if (session) {
            try {
                session.Close();
            } catch (...) {
            }
        }
        if (pool) {
            try {
                pool.Close();
            } catch (...) {
            }
        }
        session = nullptr, pool = nullptr, item = nullptr, hwnd = nullptr;
    }
    bool open(HWND h, std::string& why)
    {
        if (session && hwnd == h)
            return true;
        close();
        if (!wgc::GraphicsCaptureSession::IsSupported()) {
            why = "Windows.Graphics.Capture is not supported here";
            return false;
        }
        if (!init(why))
            return false;
        auto interop = winrt::get_activation_factory<wgc::GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
        HRESULT hr = interop->CreateForWindow(h, winrt::guid_of<wgc::GraphicsCaptureItem>(), winrt::put_abi(item));
        if (FAILED(hr) || !item) {
            char b[64];
            snprintf(b, sizeof b, "the game window could not be captured (0x%08lx)", static_cast<unsigned long>(hr));
            why = b;
            item = nullptr;
            return false;
        }
        size = item.Size();
        pool = wgc::Direct3D11CaptureFramePool::CreateFreeThreaded(rtdev, wdx::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
        session = pool.CreateCaptureSession(item);
        try {
            session.IsCursorCaptureEnabled(false);
        } catch (...) {
        }
        try {
            session.IsBorderRequired(false);  // Windows 11: no yellow frame round the game while the session is open
        } catch (...) {
        }
        session.StartCapture();
        hwnd = h;
        return true;
    }
    // the first frame composed after the ask; the squares cut from it, each shrunk to out x out
    bool grab(const Ask& a, std::vector<std::vector<uint8_t>>& px, uint32_t& mask, float& wait_ms, std::string& why)
    {
        mask = 0;
        if (!open(a.hwnd, why))
            return false;
        used = GetTickCount64();
        wgc::Direct3D11CaptureFrame frame{nullptr};
        bool resized = false;
        while (GetTickCount64() - a.t0 < 1500) {
            if (auto f = pool.TryGetNextFrame()) {
                const auto cs = f.ContentSize();
                if (cs.Width != size.Width || cs.Height != size.Height) {  // the window changed size: the pool follows
                    size = cs;
                    pool.Recreate(rtdev, wdx::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
                    resized = true;
                    continue;
                }
                if (f.SystemRelativeTime().count() >= a.qpc) {
                    frame = f;
                    break;
                }
                continue;  // (composed before the ask: the next)
            }
            Sleep(1);
        }
        wait_ms = static_cast<float>(GetTickCount64() - a.t0);
        if (!frame) {
            why = resized ? "the game window changed size - no frame after it within 1.5 s" : "no frame came within 1.5 s";
            close();  // (opened anew at the next ask)
            return false;
        }
        auto access = frame.Surface().as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
        winrt::com_ptr<ID3D11Texture2D> tex;
        access->GetInterface(__uuidof(ID3D11Texture2D), tex.put_void());
        D3D11_TEXTURE2D_DESC td{};
        if (tex)
            tex->GetDesc(&td);
        if (!tex) {
            why = "the frame had no texture";
            return false;
        }
        // the frame is the window's whole frame (DWM bounds); the client area sits inside it
        RECT wr{}, cr{};
        POINT org{0, 0};
        const bool geo = SUCCEEDED(DwmGetWindowAttribute(a.hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, &wr, sizeof wr)) && GetClientRect(a.hwnd, &cr) && ClientToScreen(a.hwnd, &org);
        const int offx = geo ? org.x - wr.left : 0, offy = geo ? org.y - wr.top : 0;
        const int cw = geo ? cr.right : static_cast<int>(td.Width), ch = geo ? cr.bottom : static_cast<int>(td.Height);
        px.assign(a.crops.size(), {});
        std::string why1;
        for (size_t i = 0; i < a.crops.size(); ++i) {
            RECT c{};
            if (!crop_rect(a.crops[i], cw, ch, c)) {
                why1 = "the game window is too small";
                continue;
            }
            D3D11_BOX box{static_cast<UINT>(std::max(0L, c.left + offx)), static_cast<UINT>(std::max(0L, c.top + offy)), 0,
                          static_cast<UINT>(std::max(0L, c.right + offx)), static_cast<UINT>(std::max(0L, c.bottom + offy)), 1};
            box.right = std::min<UINT>(box.right, td.Width), box.bottom = std::min<UINT>(box.bottom, td.Height);
            if (box.right <= box.left + 8 || box.bottom <= box.top + 8) {
                why1 = "the crop fell outside the frame";
                continue;
            }
            D3D11_TEXTURE2D_DESC sd{};
            sd.Width = box.right - box.left, sd.Height = box.bottom - box.top, sd.MipLevels = 1, sd.ArraySize = 1;
            sd.Format = td.Format, sd.SampleDesc.Count = 1, sd.Usage = D3D11_USAGE_STAGING, sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
            winrt::com_ptr<ID3D11Texture2D> stg;
            if (FAILED(dev->CreateTexture2D(&sd, nullptr, stg.put()))) {
                why1 = "no staging texture";
                continue;
            }
            ctx->CopySubresourceRegion(stg.get(), 0, 0, 0, 0, tex.get(), 0, &box);
            D3D11_MAPPED_SUBRESOURCE m{};
            if (FAILED(ctx->Map(stg.get(), 0, D3D11_MAP_READ, 0, &m))) {
                why1 = "the frame could not be read";
                continue;
            }
            if (shrink(static_cast<const uint8_t*>(m.pData), static_cast<int>(m.RowPitch), static_cast<int>(sd.Width), static_cast<int>(sd.Height), a.out, px[i], why1))
                mask |= 1u << i;
            ctx->Unmap(stg.get(), 0);
        }
        frame = nullptr;
        if (!mask)
            why = why1.empty() ? "nothing could be cut from the frame" : why1;
        return mask != 0;
    }
    // VIEWCOVER: the first frame composed after the ask, its whole client area as BGRA rows (opaque), top-down. Its own
    // copy of the wait above (the card pictures' grab is left as it is).
    bool grab_full(const Ask& a, std::vector<uint8_t>& out, int& w, int& h, std::string& why)
    {
        if (!open(a.hwnd, why))
            return false;
        used = GetTickCount64();
        wgc::Direct3D11CaptureFrame frame{nullptr};
        while (GetTickCount64() - a.t0 < 500) {
            if (auto f = pool.TryGetNextFrame()) {
                const auto cs = f.ContentSize();
                if (cs.Width != size.Width || cs.Height != size.Height) {
                    size = cs;
                    pool.Recreate(rtdev, wdx::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
                    continue;
                }
                if (f.SystemRelativeTime().count() >= a.qpc) {
                    frame = f;
                    break;
                }
                continue;
            }
            Sleep(1);
        }
        if (!frame) {
            why = "no frame came within 0.5 s";
            close();
            return false;
        }
        auto access = frame.Surface().as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
        winrt::com_ptr<ID3D11Texture2D> tex;
        access->GetInterface(__uuidof(ID3D11Texture2D), tex.put_void());
        if (!tex) {
            why = "the frame had no texture";
            return false;
        }
        D3D11_TEXTURE2D_DESC td{};
        tex->GetDesc(&td);
        RECT wr{}, cr{};
        POINT org{0, 0};
        const bool geo = SUCCEEDED(DwmGetWindowAttribute(a.hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, &wr, sizeof wr)) && GetClientRect(a.hwnd, &cr) && ClientToScreen(a.hwnd, &org);
        const int offx = geo ? std::max(0L, org.x - wr.left) : 0, offy = geo ? std::max(0L, org.y - wr.top) : 0;
        const int cw = geo ? cr.right : static_cast<int>(td.Width), ch = geo ? cr.bottom : static_cast<int>(td.Height);
        D3D11_BOX box{static_cast<UINT>(offx), static_cast<UINT>(offy), 0, static_cast<UINT>(std::min<long>(offx + cw, td.Width)),
                      static_cast<UINT>(std::min<long>(offy + ch, td.Height)), 1};
        if (box.right <= box.left + 64 || box.bottom <= box.top + 64) {
            why = "the game window is too small";
            return false;
        }
        D3D11_TEXTURE2D_DESC sd{};
        sd.Width = box.right - box.left, sd.Height = box.bottom - box.top, sd.MipLevels = 1, sd.ArraySize = 1;
        sd.Format = td.Format, sd.SampleDesc.Count = 1, sd.Usage = D3D11_USAGE_STAGING, sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        winrt::com_ptr<ID3D11Texture2D> stg;
        if (FAILED(dev->CreateTexture2D(&sd, nullptr, stg.put()))) {
            why = "no staging texture";
            return false;
        }
        ctx->CopySubresourceRegion(stg.get(), 0, 0, 0, 0, tex.get(), 0, &box);
        D3D11_MAPPED_SUBRESOURCE m{};
        if (FAILED(ctx->Map(stg.get(), 0, D3D11_MAP_READ, 0, &m))) {
            why = "the frame could not be read";
            return false;
        }
        w = static_cast<int>(sd.Width), h = static_cast<int>(sd.Height);
        out.resize(static_cast<size_t>(w) * h * 4);
        double sum = 0;
        for (int y = 0; y < h; ++y) {
            const uint8_t* src = static_cast<const uint8_t*>(m.pData) + static_cast<size_t>(y) * m.RowPitch;
            uint8_t* dst = &out[static_cast<size_t>(y) * w * 4];
            memcpy(dst, src, static_cast<size_t>(w) * 4);
            for (int x = 0; x < w; ++x)
                dst[x * 4 + 3] = 255;
            if ((y & 15) == 0)
                for (int x = 0; x < w; x += 16)
                    sum += dst[x * 4] + dst[x * 4 + 1] + dst[x * 4 + 2];
        }
        ctx->Unmap(stg.get(), 0);
        frame = nullptr;
        const double n = std::max(1.0, std::ceil(h / 16.0) * std::ceil(w / 16.0));
        if (sum / (3.0 * n) < 3.0) {
            why = "the frame was black";
            return false;
        }
        return true;
    }
    // VIEWCOVER: wait until n frames composed after qpc have come (the camera is back on his view in them), at most cap ms
    int frames_after(int64_t qpc, int n, ULONGLONG cap)
    {
        if (!session)
            return 0;
        const ULONGLONG t0 = GetTickCount64();
        int got = 0;
        while (got < n && GetTickCount64() - t0 < cap) {
            if (auto f = pool.TryGetNextFrame()) {
                const auto cs = f.ContentSize();
                if (cs.Width != size.Width || cs.Height != size.Height) {
                    size = cs;
                    pool.Recreate(rtdev, wdx::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
                    continue;
                }
                if (f.SystemRelativeTime().count() >= qpc)
                    ++got;
                continue;
            }
            Sleep(1);
        }
        used = GetTickCount64();
        return got;
    }
} g_wgc;

// ---- fallback: the screen under the game's client area, Modmee's own windows hidden from capture for the grab
struct Hidden {
    std::vector<HWND> w;
};
BOOL CALLBACK hide_ours(HWND h, LPARAM lp)
{
    auto* hd = reinterpret_cast<std::pair<Hidden*, HWND>*>(lp);
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (pid != GetCurrentProcessId() || h == hd->second || !IsWindowVisible(h))
        return TRUE;
    wchar_t t[64] = {};
    GetWindowTextW(h, t, 64);
    wchar_t c[64] = {};
    GetClassNameW(h, c, 64);
    if (wcsncmp(t, L"Modmee", 6) != 0 && wcsncmp(c, L"Modmee", 6) != 0 && !(GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW))
        return TRUE;
    DWORD was = 0;
    if (GetWindowDisplayAffinity(h, &was) && was == WDA_NONE && SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE))
        hd->first->w.push_back(h);
    return TRUE;
}
bool screen_grab1(HWND hwnd, const Crop& a, int out, std::vector<uint8_t>& px, std::string& why)
{
    RECT cr{};
    POINT org{0, 0};
    if (!GetClientRect(hwnd, &cr) || !ClientToScreen(hwnd, &org)) {
        why = "the game window is gone";
        return false;
    }
    RECT c{};
    if (!crop_rect(a, cr.right, cr.bottom, c)) {
        why = "the game window is too small";
        return false;
    }
    const int w = c.right - c.left, h = c.bottom - c.top;
    HDC scr = GetDC(nullptr), mem = CreateCompatibleDC(scr);
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader, bi.bmiHeader.biWidth = w, bi.bmiHeader.biHeight = -h, bi.bmiHeader.biPlanes = 1, bi.bmiHeader.biBitCount = 32;
    void* bits = nullptr;
    HBITMAP bm = CreateDIBSection(scr, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    bool ok = false;
    if (bm && bits) {
        HGDIOBJ old = SelectObject(mem, bm);
        ok = BitBlt(mem, 0, 0, w, h, scr, org.x + c.left, org.y + c.top, SRCCOPY | CAPTUREBLT) != FALSE;
        SelectObject(mem, old);
        if (!ok)
            why = "the screen could not be read";
        else
            ok = shrink(static_cast<const uint8_t*>(bits), w * 4, w, h, out, px, why);
    } else
        why = "no bitmap";
    if (bm)
        DeleteObject(bm);
    DeleteDC(mem);
    ReleaseDC(nullptr, scr);
    return ok;
}

// every square of the ask, Modmee's windows hidden from capture once for all of them (always given back)
bool screen_grab(const Ask& a, std::vector<std::vector<uint8_t>>& px, uint32_t& mask, std::string& why)
{
    Hidden hd;
    std::pair<Hidden*, HWND> arg{&hd, a.hwnd};
    EnumWindows(hide_ours, reinterpret_cast<LPARAM>(&arg));
    if (!hd.w.empty())
        Sleep(50);  // a composed frame without them
    mask = 0;
    px.assign(a.crops.size(), {});
    for (size_t i = 0; i < a.crops.size(); ++i)
        if (screen_grab1(a.hwnd, a.crops[i], a.out, px[i], why))
            mask |= 1u << i;
    for (HWND x : hd.w)
        SetWindowDisplayAffinity(x, WDA_NONE);  // always back, whatever happened
    return mask != 0;
}

// ---- VIEWCOVER: the cover window, on a thread of its own (a window must answer its messages; the worker waits on asks)
constexpr UINT WM_COV_SHOW = WM_APP + 41, WM_COV_HIDE = WM_APP + 42;
struct Cover {
    std::thread th;
    std::atomic<HWND> w{nullptr};
    HANDLE ready = nullptr, shown = nullptr;  // events: the window exists; a show is done
    std::atomic<bool> vis{false};
    std::mutex mx;  // what to show next (worker -> cover thread)
    std::vector<uint8_t> px;
    int pw = 0, ph = 0, x = 0, y = 0;
    HWND below = nullptr;
    std::wstring text;
    float scale = 1.f;
    bool ok = false;  // the last show is on the screen
    // rel31 (16:1x UTC, g5f: the cover stayed drawn over Discord while the game was behind it): the cover is TOPMOST, so
    // while another program is in front it is hidden (as the panel hides itself) and comes back when the game is in
    // front again. vis stays true meanwhile (the cover is held; the bake goes on): nobody is looking at the game.
    bool away = false;  // held but hidden: another program is in front (cover thread only)
    int sx = 0, sy = 0, sw = 0, sh = 0;  // where the last show stands (cover thread only)
    HWND sbelow = nullptr;
} g_cov;
bool cov_game_front()  // the window in front belongs to the game (its own windows: the panel, the dots, the mouse window)
{
    DWORD pid = 0;
    if (HWND f = GetForegroundWindow())
        GetWindowThreadProcessId(f, &pid);
    return pid == GetCurrentProcessId();
}
void cov_place(HWND hw, bool show)
{
    Cover& c = g_cov;
    if (show)
        SetWindowPos(hw, c.sbelow && IsWindow(c.sbelow) ? c.sbelow : HWND_TOPMOST, c.sx, c.sy, c.sw, c.sh, SWP_NOACTIVATE | SWP_SHOWWINDOW | SWP_NOREDRAW);
    else
        ShowWindow(hw, SW_HIDE);
    c.away = !show;
}
void cov_show(HWND hw)
{
    Cover& c = g_cov;
    std::vector<uint8_t> px;
    int w = 0, h = 0, x = 0, y = 0;
    HWND below = nullptr;
    std::wstring text;
    float sc = 1.f;
    {
        std::lock_guard<std::mutex> lk(c.mx);
        px.swap(c.px);
        w = c.pw, h = c.ph, x = c.x, y = c.y, below = c.below, text = c.text, sc = c.scale;
    }
    c.ok = false;
    if (px.size() != static_cast<size_t>(w) * h * 4 || w < 64 || h < 64) {
        SetEvent(c.shown);
        return;
    }
    HDC scr = GetDC(nullptr), mem = CreateCompatibleDC(scr);
    BITMAPINFO bi{};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader, bi.bmiHeader.biWidth = w, bi.bmiHeader.biHeight = -h, bi.bmiHeader.biPlanes = 1, bi.bmiHeader.biBitCount = 32;
    void* bits = nullptr;
    HBITMAP bm = CreateDIBSection(scr, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (bm && bits) {
        uint8_t* B = static_cast<uint8_t*>(bits);
        memcpy(B, px.data(), px.size());
        HGDIOBJ ob = SelectObject(mem, bm);
        // the line in a corner (bottom left: the panel stands on the right): a dark rounded card, light text, as the panel's
        if (!text.empty()) {
            const int fs = std::max(11, static_cast<int>(15.f * sc + 0.5f)), padx = static_cast<int>(12.f * sc), pady = static_cast<int>(7.f * sc),
                      mar = static_cast<int>(20.f * sc), rad = std::max(3, static_cast<int>(8.f * sc));
            HFONT f = CreateFontW(-fs, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
            HGDIOBJ of = SelectObject(mem, f);
            RECT tr{0, 0, 0, 0};
            DrawTextW(mem, text.c_str(), -1, &tr, DT_CALCRECT | DT_SINGLELINE | DT_NOPREFIX);
            RECT bx{mar, h - mar - (tr.bottom + 2 * pady), mar + tr.right + 2 * padx, h - mar};
            bx.left = std::max(0L, bx.left), bx.top = std::max(0L, bx.top), bx.right = std::min<long>(w, bx.right), bx.bottom = std::min<long>(h, bx.bottom);
            for (int yy = bx.top; yy < bx.bottom; ++yy)
                for (int xx = bx.left; xx < bx.right; ++xx) {
                    // rounded corners: distance into the corner circle
                    const int cx = xx < bx.left + rad ? bx.left + rad : xx >= bx.right - rad ? bx.right - rad - 1 : xx;
                    const int cy = yy < bx.top + rad ? bx.top + rad : yy >= bx.bottom - rad ? bx.bottom - rad - 1 : yy;
                    const float d = std::sqrt(static_cast<float>((xx - cx) * (xx - cx) + (yy - cy) * (yy - cy)));
                    const float k = 0.78f * std::clamp(rad + 0.5f - d, 0.f, 1.f);
                    uint8_t* p = B + (static_cast<size_t>(yy) * w + xx) * 4;
                    p[0] = static_cast<uint8_t>(p[0] * (1.f - k) + 22.f * k);
                    p[1] = static_cast<uint8_t>(p[1] * (1.f - k) + 20.f * k);
                    p[2] = static_cast<uint8_t>(p[2] * (1.f - k) + 18.f * k);
                }
            SetBkMode(mem, TRANSPARENT);
            SetTextColor(mem, RGB(242, 240, 236));
            RECT tx{bx.left + padx, bx.top + pady, bx.right - padx, bx.bottom - pady};
            DrawTextW(mem, text.c_str(), -1, &tx, DT_SINGLELINE | DT_NOPREFIX | DT_LEFT | DT_VCENTER);
            GdiFlush();
            for (int yy = bx.top; yy < bx.bottom; ++yy)  // GDI's text leaves alpha 0: the cover is opaque everywhere
                for (int xx = bx.left; xx < bx.right; ++xx)
                    B[(static_cast<size_t>(yy) * w + xx) * 4 + 3] = 255;
            SelectObject(mem, of);
            DeleteObject(f);
        }
        POINT pt{x, y}, z{0, 0};
        SIZE sz{w, h};
        BLENDFUNCTION bf{AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
        c.ok = UpdateLayeredWindow(hw, scr, &pt, &sz, mem, &z, 0, &bf, ULW_ALPHA) != FALSE;
        SelectObject(mem, ob);
        if (c.ok) {
            // under Modmee's own windows (the panel, the dots, the window that takes the mouse), over the game
            c.sx = x, c.sy = y, c.sw = w, c.sh = h, c.sbelow = below;
            const bool front = cov_game_front();
            cov_place(hw, front);  // another program in front: held, but not drawn over that program
            c.vis = true;
            if (front)
                DwmFlush();  // composed once with the cover: on the screen
        }
    }
    if (bm)
        DeleteObject(bm);
    DeleteDC(mem);
    ReleaseDC(nullptr, scr);
    SetEvent(c.shown);
}
LRESULT CALLBACK cov_proc(HWND h, UINT m, WPARAM wp, LPARAM lp)
{
    switch (m) {
    case WM_MOUSEACTIVATE:
        return MA_NOACTIVATE;
    case WM_NCHITTEST:
        return HTTRANSPARENT;
    case WM_COV_SHOW:
        try {
            cov_show(h);
        } catch (...) {  // no memory for the picture, or its driver: no cover, and nobody waits for it
            ShowWindow(h, SW_HIDE);
            g_cov.vis = false, g_cov.ok = false;
            SetEvent(g_cov.shown);
        }
        return 0;
    case WM_COV_HIDE:
        ShowWindow(h, SW_HIDE);
        g_cov.vis = false;
        g_cov.away = false;
        return 0;
    case WM_TIMER:  // rel31: the cover follows whether the game is in front (hidden behind other programs' windows)
        if (g_cov.vis.load()) {
            const bool front = cov_game_front();
            if (front == g_cov.away)
                cov_place(h, front);
        }
        return 0;
    case WM_CLOSE:
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}
void cov_thread()
{
    SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);  // the game's client area in real pixels
    wchar_t cls[64];
    swprintf(cls, 64, L"ModmeeCover_%lu_%llu", GetCurrentProcessId(), static_cast<unsigned long long>(GetTickCount64()));
    HINSTANCE hi = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCWSTR>(&cov_proc), &hi);
    WNDCLASSW wc{};
    wc.lpfnWndProc = &cov_proc;
    wc.hInstance = hi;
    wc.lpszClassName = cls;
    HWND w = nullptr;
    if (RegisterClassW(&wc))
        w = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, cls, L"Modmee cover", WS_POPUP, 0, 0, 10, 10, nullptr, nullptr, hi,
                            nullptr);
    g_cov.w = w;
    if (w)
        SetTimer(w, 1, 100, nullptr);  // rel31: 10 times a second, is the game still in front (only acts while held)
    SetEvent(g_cov.ready);
    if (w) {
        MSG msg;
        while (GetMessageW(&msg, nullptr, 0, 0) > 0)
            DispatchMessageW(&msg);
    }
    g_cov.w = nullptr;
    g_cov.vis = false;
    UnregisterClassW(cls, hi);
}
HWND cov_window()  // the worker: the cover thread started on first use
{
    if (HWND w = g_cov.w.load())
        return w;
    if (g_cov.th.joinable())
        return nullptr;  // (it could not make its window)
    if (!g_cov.ready)
        g_cov.ready = CreateEventW(nullptr, TRUE, FALSE, nullptr), g_cov.shown = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    ResetEvent(g_cov.ready);
    g_cov.th = std::thread(cov_thread);
    WaitForSingleObject(g_cov.ready, 2000);
    return g_cov.w.load();
}
void cov_stop()  // the mod unloads: the window goes before the code of its procedure
{
    if (HWND w = g_cov.w.load())
        PostMessageW(w, WM_CLOSE, 0, 0);
    if (g_cov.th.joinable())
        g_cov.th.join();
    g_cov.th = std::thread();
    std::lock_guard<std::mutex> lk(g_cov.mx);
    g_cov.px.clear();
    g_cov.px.shrink_to_fit();
}
// the worker, kind 1: the frame, then the cover with it (false: none - why says why)
bool cov_up(const Ask& a, std::string& why)
{
    if (g_way == 2) {
        why = "the window capture does not work here (screen grab): no cover";
        return false;
    }
    std::vector<uint8_t> px;
    int w = 0, h = 0;
    bool ok = false;
    try {
        ok = g_wgc.grab_full(a, px, w, h, why);
    } catch (const winrt::hresult_error& e) {
        char b[64];
        snprintf(b, sizeof b, "capture error 0x%08lx", static_cast<unsigned long>(e.code()));
        why = b;
        g_wgc.close();
    } catch (...) {
        why = "capture error";
        g_wgc.close();
    }
    if (!ok)
        return false;
    {
        std::lock_guard<std::mutex> lk(g_mx);
        if (!g_cov_want || g_cov_ask != a.gen) {
            why = "not wanted any more";
            return false;
        }
        g_cov_w = w, g_cov_h = h;
    }
    POINT org{0, 0};
    if (!ClientToScreen(a.hwnd, &org)) {
        why = "the game window is gone";
        return false;
    }
    const HWND cw = cov_window();
    if (!cw) {
        why = "the cover window could not be made";
        return false;
    }
    {
        std::lock_guard<std::mutex> lk(g_cov.mx);
        g_cov.px.swap(px);
        g_cov.pw = w, g_cov.ph = h, g_cov.x = org.x, g_cov.y = org.y;
        g_cov.below = a.below, g_cov.text = a.text;
        g_cov.scale = std::max(1.f, static_cast<float>(GetDpiForWindow(a.hwnd)) / 96.f);
    }
    return true;
}
// B2: a written picture copied to its second place too (.tmp, then moved in place)
void copy_to(const std::wstring& from, const std::wstring& to)
{
    if (to.empty())
        return;
    std::error_code ec;
    std::filesystem::create_directories(std::filesystem::path(to).parent_path(), ec);
    const std::wstring tmp = to + L".tmp";
    if (CopyFileW(from.c_str(), tmp.c_str(), FALSE) && !MoveFileExW(tmp.c_str(), to.c_str(), MOVEFILE_REPLACE_EXISTING))
        DeleteFileW(tmp.c_str());
}
uint32_t g_at_id = 0;   // the ask in work (this thread's), for the answer after an error
uint32_t g_at_gen = 0;  // the cover in work
void work_loop()
{
    SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);  // client sizes in real pixels, as the frame
    winrt::init_apartment(winrt::apartment_type::multi_threaded);
    for (;;) {
        Ask a;
        {
            std::unique_lock<std::mutex> lk(g_mx);
            // the open session is closed after TC_IDLE_MS without an ask (no capture runs between bakes)
            while (!g_quit && g_q.empty()) {
                if (g_wgc.session && (g_block || GetTickCount64() - g_wgc.used >= TC_IDLE_MS)) {
                    lk.unlock();
                    g_wgc.close();
                    lk.lock();
                    continue;
                }
                g_cv.wait_for(lk, std::chrono::milliseconds(g_wgc.session ? 250 : 60000));
            }
            if (g_quit)
                break;
            a = std::move(g_q.front());
            g_q.pop_front();
            if (g_block && a.kind != 2) {  // clean turned on while the work was queued. Cover removal still runs.
                if (a.kind == 0)
                    g_ans.erase(a.id);  // poll returns -1
                else if (a.gen == g_cov_ask)
                    g_cov_st = -1, g_cov_want = false, g_cov_why = "FIX3 clean";
                continue;
            }
        }
        g_at_id = a.kind == 0 ? a.id : 0, g_at_gen = a.kind == 1 ? a.gen : 0;
        if (a.kind == 1) {  // VIEWCOVER: the frame, then the cover with it
            std::string why;
            bool up = false;
            if (!IsWindow(a.hwnd))
                why = "the game window is gone";
            else if (IsIconic(a.hwnd))
                why = "the game is minimised";
            else if (cov_up(a, why)) {
                if (const HWND cw = g_cov.w.load()) {
                    ResetEvent(g_cov.shown);
                    PostMessageW(cw, WM_COV_SHOW, 0, 0);
                    up = WaitForSingleObject(g_cov.shown, 500) == WAIT_OBJECT_0 && g_cov.ok;
                }
                if (!up)
                    why = "the cover did not come on the screen";
            }
            std::lock_guard<std::mutex> lk(g_mx);
            if (g_cov_ask == a.gen) {
                if (up && g_cov_want)
                    g_cov_st = 2, g_cov_ms = static_cast<float>(GetTickCount64() - a.t0);
                else
                    g_cov_st = -1, g_cov_why = up ? "not wanted any more" : why;
            }
            if (up && !(g_cov_want && g_cov_ask == a.gen))
                if (const HWND cw = g_cov.w.load())
                    PostMessageW(cw, WM_COV_HIDE, 0, 0);
            continue;
        }
        if (a.kind == 2) {  // VIEWCOVER: away once frames with the editor's view are composed (no newer cover wanted)
            bool again = false;  // a newer cover is already wanted (the pictures went on): it stays, no wait
            {
                std::lock_guard<std::mutex> lk(g_mx);
                again = g_cov_want;
            }
            if (g_cov.vis.load() && !again) {
                try {
                    const int tail = g_cov_tail_ms.load(std::memory_order_relaxed);
                    if (g_wgc.session) {
                        g_wgc.frames_after(a.qpc, 2, 300);  // rel31 (slices): 2 frames with his view, then the still goes
                        if (tail > 0) {  // TWITCH fix: and frames composed tail ms after the camera came back
                            const int64_t until = a.qpc + static_cast<int64_t>(tail) * 10000;
                            const ULONGLONG t0 = GetTickCount64();
                            while (GetTickCount64() - t0 < static_cast<ULONGLONG>(tail) + 300) {
                                {
                                    std::lock_guard<std::mutex> lk(g_mx);
                                    if (g_cov_want)
                                        break;  // a newer cover is wanted: it stays anyway
                                }
                                if (g_wgc.frames_after(until, 1, 20) >= 1)
                                    break;
                            }
                        }
                    } else
                        Sleep(60 + tail);
                } catch (...) {
                    g_wgc.close();
                }
                std::lock_guard<std::mutex> lk(g_mx);
                if (!g_cov_want)
                    if (const HWND cw = g_cov.w.load())
                        PostMessageW(cw, WM_COV_HIDE, 0, 0);
            }
            continue;
        }
        std::vector<std::vector<uint8_t>> px;
        std::string why, why1;
        uint32_t mask = 0;
        float wait_ms = 0;
        bool ok = false;
        const char* way = "";
        if (!IsWindow(a.hwnd))
            why = "the game window is gone";
        else if (IsIconic(a.hwnd))
            why = "the game is minimised";
        else {
            if (g_way != 2) {
                try {
                    ok = g_wgc.grab(a, px, mask, wait_ms, why1);
                } catch (const winrt::hresult_error& e) {
                    char b[64];
                    snprintf(b, sizeof b, "capture error 0x%08lx", static_cast<unsigned long>(e.code()));
                    why1 = b;
                    g_wgc.close();
                } catch (...) {
                    why1 = "capture error";
                    g_wgc.close();
                }
                way = "window capture";
                if (ok)
                    g_way = 1;
                else if (g_way == 0 && why1 != "the frame was black")
                    g_way = 2;  // refused at the first try: the screen grab from now on (said in this answer)
            }
            if (!ok && g_way == 2 && a.window_only)
                why = "game window capture unavailable";
            else if (!ok && g_way == 2) {
                ok = screen_grab(a, px, mask, why);
                wait_ms = static_cast<float>(GetTickCount64() - a.t0);
                way = why1.empty() ? "screen grab" : nullptr;
                if (!why1.empty())
                    why1 = "screen grab (the window capture does not work here: " + why1 + "; Modmee's windows hidden from the grab)";
            } else if (!ok)
                why = why1;
            if (ok) {
                {
                    std::lock_guard<std::mutex> lk(g_mx);
                    g_ans[a.id].grabbed = true;  // (the game may move its camera on now)
                }
                std::string wwhy;
                for (size_t i = 0; i < a.crops.size(); ++i) {
                    if ((mask >> i & 1u) && !write_png(a.crops[i].path, px[i], a.out, wwhy))
                        mask &= ~(1u << i);
                    else if (mask >> i & 1u)
                        copy_to(a.crops[i].path, a.crops[i].path2);
                }
                ok = mask != 0;
                if (!ok)
                    why = wwhy;
            }
        }
        std::lock_guard<std::mutex> lk(g_mx);
        Answer& an = g_ans[a.id];
        an.st = ok ? 1 : -1;
        an.mask = ok ? mask : 0;
        an.wait_ms = wait_ms;
        an.total_ms = static_cast<float>(GetTickCount64() - a.t0);
        an.why = ok ? (way ? std::string(way) : why1) : why;
    }
    g_wgc.close();
    g_wgc = Wgc{};
    winrt::uninit_apartment();
}
// An error nobody catches in a thread ends the game. This one works with the screen's driver and with files: what goes wrong
// outside the places that expect it costs the picture in work, and with the fifth all pictures until the game is started again
// (the cards keep the pictures they have, or none).
void work()
{
    for (int errors = 0;;) {
        try {
            work_loop();
            return;
        } catch (...) {
        }
        try {
            g_wgc.close();
        } catch (...) {
        }
        std::lock_guard<std::mutex> lk(g_mx);
        if (g_at_id) {
            Answer& an = g_ans[g_at_id];
            an.st = -1, an.mask = 0, an.why = "an error while the picture was taken";
        }
        if (g_at_gen && g_at_gen == g_cov_ask)
            g_cov_st = -1, g_cov_want = false, g_cov_why = "an error while the cover was made";
        g_at_id = g_at_gen = 0;
        if (g_quit)
            return;
        if (++errors >= 5) {
            g_quit = true;  // every later ask is answered "not taken"
            for (const Ask& a : g_q)
                if (a.kind == 0)
                    g_ans.erase(a.id);
            g_q.clear();
            return;
        }
    }
}
}  // namespace

// The game thread: ask for pictures - n squares cut from one frame (0: not asked - the queue is full or stopping). C
// names: plugin.cpp's code sits in an unnamed namespace, these are found from there by their C names.
extern "C" uint32_t mm_tc_ask_n(HWND hwnd, int n, const float* cx, const float* cy, const float* half, int out, const wchar_t* const* paths,
                                const wchar_t* const* paths2, bool window_only)
{
    std::lock_guard<std::mutex> lk(g_mx);
    if (g_block || g_quit || g_q.size() >= 8 || !hwnd || n < 1 || n > TC_MAX_CROPS)
        return 0;
    if (!g_th.joinable())
        g_th = std::thread(work);
    Ask a;
    a.id = ++g_next ? g_next : ++g_next;
    a.window_only = window_only;
    a.hwnd = hwnd, a.out = std::clamp(out, 32, 512);
    for (int i = 0; i < n; ++i)
        a.crops.push_back({cx[i], cy[i], half[i], paths[i] ? paths[i] : L"", paths2 && paths2[i] ? paths2[i] : L""});
    a.qpc = qpc_100ns(), a.t0 = GetTickCount64();
    g_ans[a.id] = Answer{};
    g_q.push_back(std::move(a));
    g_cv.notify_one();
    return g_next;
}
extern "C" uint32_t mm_tc_ask(HWND hwnd, float cx, float cy, float half, int out, const wchar_t* path)
{
    return mm_tc_ask_n(hwnd, 1, &cx, &cy, &half, out, &path, nullptr, false);
}
// 0 still being taken, 2 the frame is in hand and its squares are being written, 1 written (mask: which squares), -1 none
// (why says why); the answer is forgotten once read (1 or -1)
extern "C" int mm_tc_poll_n(uint32_t id, char* why, int n, uint32_t* mask, float* wait_ms, float* total_ms)
{
    std::lock_guard<std::mutex> lk(g_mx);
    const auto it = g_ans.find(id);
    if (it == g_ans.end())
        return -1;
    const int st = it->second.st;
    if (!st && it->second.grabbed)
        return 2;
    if (st) {
        if (why && n > 0)
            snprintf(why, static_cast<size_t>(n), "%s", it->second.why.c_str());
        if (mask)
            *mask = it->second.mask;
        if (wait_ms)
            *wait_ms = it->second.wait_ms;
        if (total_ms)
            *total_ms = it->second.total_ms;
        g_ans.erase(it);
    }
    return st;
}
extern "C" int mm_tc_poll(uint32_t id, char* why, int n)
{
    const int st = mm_tc_poll_n(id, why, n, nullptr, nullptr, nullptr);
    return st == 2 ? 0 : st;  // (the one-picture callers wait for the file itself)
}
// VIEWCOVER, the game thread: a cover over the game's picture (the frame taken now) until mm_tc_cover_end. below: the
// window it goes right under. flags 1 (a hold, viewcover.h): a frame from up to 0.1 s before the ask is good too (the
// view as it was before the caller's change shows). 0 not asked (the queue is full, the screen-grab way, stopping), else
// its number.
extern "C" uint32_t mm_tc_cover_begin(HWND hwnd, HWND below, const wchar_t* text, int flags)
{
    std::lock_guard<std::mutex> lk(g_mx);
    if (g_block || g_quit || g_q.size() >= 8 || !hwnd)
        return 0;
    if (g_way == 2) {
        g_cov_st = -1, g_cov_why = "the window capture does not work here (screen grab): no cover";
        return 0;
    }
    if (!g_th.joinable())
        g_th = std::thread(work);
    Ask a;
    a.id = 0, a.kind = 1, a.gen = ++g_cov_ask ? g_cov_ask : ++g_cov_ask;
    a.hwnd = hwnd, a.below = below, a.text = text ? text : L"";
    a.qpc = qpc_100ns() - ((flags & 1) ? 1000000 : 0), a.t0 = GetTickCount64();
    g_cov_want = true, g_cov_st = 1, g_cov_why.clear(), g_cov_ms = 0;
    g_q.push_back(std::move(a));
    g_cv.notify_one();
    return g_cov_ask;
}
// TWITCH fix: ms the still stays after the camera is back (0..2000; 0 = 2 frames as before)
extern "C" void mm_tc_cover_tail(int ms)
{
    g_cov_tail_ms.store(std::clamp(ms, 0, 2000), std::memory_order_relaxed);
}
extern "C" int mm_tc_cover_tail_get() { return g_cov_tail_ms.load(std::memory_order_relaxed); }
// the camera is back on the editor's view: the cover goes once frames with it are composed
extern "C" void mm_tc_cover_end()
{
    std::lock_guard<std::mutex> lk(g_mx);
    if (!g_cov_want && g_cov_st == 0)
        return;
    g_cov_want = false, g_cov_st = 0;
    if (g_quit || !g_th.joinable())
        return;
    Ask a;
    a.kind = 2, a.qpc = qpc_100ns(), a.t0 = GetTickCount64();
    g_q.push_back(std::move(a));
    g_cv.notify_one();
}
// 0 none, 1 on its way, 2 on the screen, -1 none possible (why); ms: ask -> on the screen; w, h: its size
extern "C" int mm_tc_cover_state(char* why, int n, float* ms, int* w, int* h)
{
    std::lock_guard<std::mutex> lk(g_mx);
    if (why && n > 0)
        snprintf(why, static_cast<size_t>(n), "%s", g_cov_why.c_str());
    if (ms)
        *ms = g_cov_ms;
    if (w)
        *w = g_cov_w;
    if (h)
        *h = g_cov_h;
    return g_cov_st;
}
// the mod unloads: the worker ends (a picture being taken finishes first, at most ~1.5 s), then the cover window goes
extern "C" void mm_tc_block(bool block)
{
    std::lock_guard<std::mutex> lk(g_mx);
    g_block = block;
    g_cv.notify_one();
}
extern "C" void mm_tc_stop()
{
    {
        std::lock_guard<std::mutex> lk(g_mx);
        g_quit = true;
        g_q.clear();
        g_cv.notify_all();
    }
    if (g_th.joinable())
        g_th.join();
    cov_stop();
    std::lock_guard<std::mutex> lk(g_mx);
    g_quit = false;
    g_ans.clear();
    g_cov_want = false, g_cov_st = 0, g_cov_why.clear();
}
