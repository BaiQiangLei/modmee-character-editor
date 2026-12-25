#pragma once
// As much of Direct2D and DirectWrite as the painter of F5 uses, in plain C++ (tests/panel_tape.py, tests/panel_way.py). Its points are
// not Windows' points, but its rules are: what a call does to a point depends on the call and on where the point lies, a clip and a
// layer end in the order they began in, a picture gets into the bitmap at EndDraw, and every thing lives until its last Release.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <string>
#include <typeinfo>
#include <unordered_map>
#include <utility>
#include <vector>
using HRESULT = int32_t;
using ULONG = uint32_t;
using UINT = uint32_t;
using UINT32 = uint32_t;
using LONG = int32_t;
using FLOAT = float;
using BOOL = int;
using WCHAR = wchar_t;
using ULONGLONG = uint64_t;
using REFIID = const std::type_info&;
#define __uuidof(x) typeid(x)
#define STDMETHODIMP HRESULT
#define STDMETHODIMP_(t) t
#define TRUE 1
#define FALSE 0
constexpr HRESULT S_OK = 0, E_FAIL = -1, E_NOINTERFACE = -2, E_NOTIMPL = -3, D2DERR_RECREATE_TARGET = -4;
constexpr bool FAILED(HRESULT h) { return h < 0; }
constexpr bool SUCCEEDED(HRESULT h) { return h >= 0; }
struct RECT { LONG left, top, right, bottom; };
struct POINT { LONG x, y; };
struct Dib { std::vector<uint32_t> px; int w = 0, h = 0; };
using HDC = Dib*;

struct D2D1_COLOR_F { float r, g, b, a; };
struct D2D1_POINT_2F { float x, y; };
struct D2D1_RECT_F { float left, top, right, bottom; };
struct D2D1_SIZE_F { float width, height; };
struct D2D1_SIZE_U { UINT32 width, height; };
struct D2D1_ROUNDED_RECT { D2D1_RECT_F rect; float radiusX, radiusY; };
struct D2D1_ELLIPSE { D2D1_POINT_2F point; float radiusX, radiusY; };
struct D2D1_MATRIX_3X2_F { float _11 = 1, _12 = 0, _21 = 0, _22 = 1, _31 = 0, _32 = 0; };
struct D2D1_BRUSH_PROPERTIES { float opacity; D2D1_MATRIX_3X2_F transform; };
struct D2D1_GRADIENT_STOP { float position; D2D1_COLOR_F color; };
struct D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES { D2D1_POINT_2F startPoint, endPoint; };
struct D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES { D2D1_POINT_2F center, gradientOriginOffset; float radiusX, radiusY; };
enum D2D1_GAMMA { D2D1_GAMMA_2_2 };
enum D2D1_EXTEND_MODE { D2D1_EXTEND_MODE_CLAMP };
enum D2D1_ANTIALIAS_MODE { D2D1_ANTIALIAS_MODE_PER_PRIMITIVE, D2D1_ANTIALIAS_MODE_ALIASED };
enum D2D1_TEXT_ANTIALIAS_MODE { D2D1_TEXT_ANTIALIAS_MODE_DEFAULT, D2D1_TEXT_ANTIALIAS_MODE_CLEARTYPE, D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE };
enum D2D1_DRAW_TEXT_OPTIONS { D2D1_DRAW_TEXT_OPTIONS_NONE = 0, D2D1_DRAW_TEXT_OPTIONS_CLIP = 2 };
enum D2D1_BITMAP_INTERPOLATION_MODE { D2D1_BITMAP_INTERPOLATION_MODE_NEAREST_NEIGHBOR, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR };
enum D2D1_OPACITY_MASK_CONTENT {};
enum D2D1_COMPATIBLE_RENDER_TARGET_OPTIONS {};
enum D2D1_ALPHA_MODE { D2D1_ALPHA_MODE_PREMULTIPLIED = 1 };
enum DXGI_FORMAT { DXGI_FORMAT_B8G8R8A8_UNORM = 87 };
enum DWRITE_MEASURING_MODE { DWRITE_MEASURING_MODE_NATURAL };
enum DWRITE_TEXT_ALIGNMENT { DWRITE_TEXT_ALIGNMENT_LEADING, DWRITE_TEXT_ALIGNMENT_TRAILING, DWRITE_TEXT_ALIGNMENT_CENTER };
struct DWRITE_OVERHANG_METRICS { float left, top, right, bottom; };
struct D2D1_PIXEL_FORMAT { DXGI_FORMAT format; D2D1_ALPHA_MODE alphaMode; };
struct D2D1_BITMAP_PROPERTIES { D2D1_PIXEL_FORMAT pixelFormat; float dpiX, dpiY; };
struct D2D1_RENDER_TARGET_PROPERTIES {};
struct DWRITE_GLYPH_RUN;
struct D2D1_BITMAP_BRUSH_PROPERTIES;
using D2D1_TAG = uint64_t;

struct IUnknown {
    virtual HRESULT QueryInterface(REFIID, void**) = 0;
    virtual ULONG AddRef() = 0;
    virtual ULONG Release() = 0;

protected:
    ~IUnknown() = default;
};
struct ID2D1Factory;
struct ID2D1Resource : IUnknown {
    virtual void GetFactory(ID2D1Factory**) const = 0;
};
struct ID2D1Brush : ID2D1Resource {
    virtual void SetOpacity(float) = 0;
    virtual float GetOpacity() const = 0;
};
struct ID2D1SolidColorBrush : ID2D1Brush {
    virtual void SetColor(const D2D1_COLOR_F*) = 0;
    virtual D2D1_COLOR_F GetColor() const = 0;
    void SetColor(const D2D1_COLOR_F& c) { SetColor(&c); }
};
struct ID2D1GradientStopCollection : ID2D1Resource {};
struct ID2D1LinearGradientBrush : ID2D1Brush {};
struct ID2D1RadialGradientBrush : ID2D1Brush {};
struct ID2D1BitmapBrush : ID2D1Brush {};
struct ID2D1Bitmap : ID2D1Resource {};
struct ID2D1Layer : ID2D1Resource {};
struct ID2D1Mesh : ID2D1Resource {};
struct ID2D1StrokeStyle : ID2D1Resource {};
struct ID2D1Geometry : ID2D1Resource {
    virtual HRESULT GetBounds(const D2D1_MATRIX_3X2_F*, D2D1_RECT_F*) const = 0;
};
struct ID2D1RoundedRectangleGeometry : ID2D1Geometry {
    virtual void GetRoundedRect(D2D1_ROUNDED_RECT*) const = 0;
};
struct ID2D1DrawingStateBlock;
struct ID2D1BitmapRenderTarget;
struct IWICBitmapSource;
struct IDWriteRenderingParams;
struct D2D1_LAYER_PARAMETERS {
    D2D1_RECT_F contentBounds;
    ID2D1Geometry* geometricMask;
    D2D1_ANTIALIAS_MODE maskAntialiasMode;
    D2D1_MATRIX_3X2_F maskTransform;
    float opacity;
    ID2D1Brush* opacityBrush;
};
struct IDWriteTextFormat : IUnknown {
    virtual HRESULT SetTextAlignment(DWRITE_TEXT_ALIGNMENT) = 0;
    virtual DWRITE_TEXT_ALIGNMENT GetTextAlignment() = 0;
    virtual float GetFontSize() = 0;
};
struct IDWriteTextLayout : IDWriteTextFormat {
    virtual float GetMaxWidth() = 0;
    virtual float GetMaxHeight() = 0;
    virtual HRESULT GetOverhangMetrics(DWRITE_OVERHANG_METRICS*) = 0;
};
struct IDWriteFactory : IUnknown {
    virtual HRESULT CreateTextLayout(const WCHAR*, UINT32, IDWriteTextFormat*, float, float, IDWriteTextLayout**) = 0;
};
namespace D2D1 {
struct ColorF : D2D1_COLOR_F { ColorF(float r_, float g_, float b_, float a_ = 1) : D2D1_COLOR_F{r_, g_, b_, a_} {} };
inline D2D1_POINT_2F Point2F(float x = 0, float y = 0) { return {x, y}; }
inline D2D1_RECT_F RectF(float l = 0, float t = 0, float r = 0, float b = 0) { return {l, t, r, b}; }
inline D2D1_SIZE_F SizeF(float w, float h) { return {w, h}; }
inline D2D1_SIZE_U SizeU(UINT32 w, UINT32 h) { return {w, h}; }
inline D2D1_ROUNDED_RECT RoundedRect(const D2D1_RECT_F& r, float x, float y) { return {r, x, y}; }
inline D2D1_ELLIPSE Ellipse(const D2D1_POINT_2F& p, float x, float y) { return {p, x, y}; }
inline D2D1_RECT_F InfiniteRect() { return {-1e30f, -1e30f, 1e30f, 1e30f}; }
inline D2D1_PIXEL_FORMAT PixelFormat(DXGI_FORMAT f, D2D1_ALPHA_MODE a) { return {f, a}; }
struct Matrix3x2F : D2D1_MATRIX_3X2_F {
    static D2D1_MATRIX_3X2_F Translation(float x, float y) { return {1, 0, 0, 1, x, y}; }
};
inline D2D1_MATRIX_3X2_F IdentityMatrix() { return {}; }
inline D2D1_LAYER_PARAMETERS LayerParameters(const D2D1_RECT_F& c = InfiniteRect(), ID2D1Geometry* g = nullptr, D2D1_ANTIALIAS_MODE a = D2D1_ANTIALIAS_MODE_PER_PRIMITIVE, D2D1_MATRIX_3X2_F m = {},
                                              float o = 1, ID2D1Brush* b = nullptr)
{
    return {c, g, a, m, o, b};
}
}  // namespace D2D1
struct ID2D1RenderTarget : ID2D1Resource {
    virtual HRESULT CreateBitmap(D2D1_SIZE_U, const void*, UINT32, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap**) = 0;
    virtual HRESULT CreateBitmapFromWicBitmap(IWICBitmapSource*, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap**) = 0;
    virtual HRESULT CreateSharedBitmap(REFIID, void*, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap**) = 0;
    virtual HRESULT CreateBitmapBrush(ID2D1Bitmap*, const D2D1_BITMAP_BRUSH_PROPERTIES*, const D2D1_BRUSH_PROPERTIES*, ID2D1BitmapBrush**) = 0;
    virtual HRESULT CreateSolidColorBrush(const D2D1_COLOR_F*, const D2D1_BRUSH_PROPERTIES*, ID2D1SolidColorBrush**) = 0;
    virtual HRESULT CreateGradientStopCollection(const D2D1_GRADIENT_STOP*, UINT32, D2D1_GAMMA, D2D1_EXTEND_MODE, ID2D1GradientStopCollection**) = 0;
    virtual HRESULT CreateLinearGradientBrush(const D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES*, const D2D1_BRUSH_PROPERTIES*, ID2D1GradientStopCollection*, ID2D1LinearGradientBrush**) = 0;
    virtual HRESULT CreateRadialGradientBrush(const D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES*, const D2D1_BRUSH_PROPERTIES*, ID2D1GradientStopCollection*, ID2D1RadialGradientBrush**) = 0;
    virtual HRESULT CreateCompatibleRenderTarget(const D2D1_SIZE_F*, const D2D1_SIZE_U*, const D2D1_PIXEL_FORMAT*, D2D1_COMPATIBLE_RENDER_TARGET_OPTIONS, ID2D1BitmapRenderTarget**) = 0;
    virtual HRESULT CreateLayer(const D2D1_SIZE_F*, ID2D1Layer**) = 0;
    virtual HRESULT CreateMesh(ID2D1Mesh**) = 0;
    virtual void DrawLine(D2D1_POINT_2F, D2D1_POINT_2F, ID2D1Brush*, FLOAT = 1, ID2D1StrokeStyle* = nullptr) = 0;
    virtual void DrawRectangle(const D2D1_RECT_F*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) = 0;
    virtual void FillRectangle(const D2D1_RECT_F*, ID2D1Brush*) = 0;
    virtual void DrawRoundedRectangle(const D2D1_ROUNDED_RECT*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) = 0;
    virtual void FillRoundedRectangle(const D2D1_ROUNDED_RECT*, ID2D1Brush*) = 0;
    virtual void DrawEllipse(const D2D1_ELLIPSE*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) = 0;
    virtual void FillEllipse(const D2D1_ELLIPSE*, ID2D1Brush*) = 0;
    virtual void DrawGeometry(ID2D1Geometry*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) = 0;
    virtual void FillGeometry(ID2D1Geometry*, ID2D1Brush*, ID2D1Brush* = nullptr) = 0;
    virtual void FillMesh(ID2D1Mesh*, ID2D1Brush*) = 0;
    virtual void FillOpacityMask(ID2D1Bitmap*, ID2D1Brush*, D2D1_OPACITY_MASK_CONTENT, const D2D1_RECT_F*, const D2D1_RECT_F*) = 0;
    virtual void DrawBitmap(ID2D1Bitmap*, const D2D1_RECT_F*, FLOAT, D2D1_BITMAP_INTERPOLATION_MODE, const D2D1_RECT_F*) = 0;
    virtual void DrawText(const WCHAR*, UINT32, IDWriteTextFormat*, const D2D1_RECT_F*, ID2D1Brush*, D2D1_DRAW_TEXT_OPTIONS, DWRITE_MEASURING_MODE) = 0;
    virtual void DrawTextLayout(D2D1_POINT_2F, IDWriteTextLayout*, ID2D1Brush*, D2D1_DRAW_TEXT_OPTIONS = D2D1_DRAW_TEXT_OPTIONS_NONE) = 0;
    virtual void DrawGlyphRun(D2D1_POINT_2F, const DWRITE_GLYPH_RUN*, ID2D1Brush*, DWRITE_MEASURING_MODE) = 0;
    virtual void SetTransform(const D2D1_MATRIX_3X2_F*) = 0;
    virtual void GetTransform(D2D1_MATRIX_3X2_F*) const = 0;
    virtual void SetAntialiasMode(D2D1_ANTIALIAS_MODE) = 0;
    virtual D2D1_ANTIALIAS_MODE GetAntialiasMode() const = 0;
    virtual void SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE) = 0;
    virtual D2D1_TEXT_ANTIALIAS_MODE GetTextAntialiasMode() const = 0;
    virtual void SetTextRenderingParams(IDWriteRenderingParams*) = 0;
    virtual void GetTextRenderingParams(IDWriteRenderingParams**) const = 0;
    virtual void SetTags(D2D1_TAG, D2D1_TAG) = 0;
    virtual void GetTags(D2D1_TAG*, D2D1_TAG*) const = 0;
    virtual void PushLayer(const D2D1_LAYER_PARAMETERS*, ID2D1Layer*) = 0;
    virtual void PopLayer() = 0;
    virtual HRESULT Flush(D2D1_TAG* = nullptr, D2D1_TAG* = nullptr) = 0;
    virtual void SaveDrawingState(ID2D1DrawingStateBlock*) const = 0;
    virtual void RestoreDrawingState(ID2D1DrawingStateBlock*) = 0;
    virtual void PushAxisAlignedClip(const D2D1_RECT_F*, D2D1_ANTIALIAS_MODE) = 0;
    virtual void PopAxisAlignedClip() = 0;
    virtual void Clear(const D2D1_COLOR_F* = nullptr) = 0;
    virtual void BeginDraw() = 0;
    virtual HRESULT EndDraw(D2D1_TAG* = nullptr, D2D1_TAG* = nullptr) = 0;
    virtual D2D1_PIXEL_FORMAT GetPixelFormat() const = 0;
    virtual void SetDpi(FLOAT, FLOAT) = 0;
    virtual void GetDpi(FLOAT*, FLOAT*) const = 0;
    virtual D2D1_SIZE_F GetSize() const = 0;
    virtual D2D1_SIZE_U GetPixelSize() const = 0;
    virtual UINT32 GetMaximumBitmapSize() const = 0;
    virtual BOOL IsSupported(const D2D1_RENDER_TARGET_PROPERTIES*) const = 0;
    // the header's own short ways
    HRESULT CreateBitmap(D2D1_SIZE_U s, const void* p, UINT32 n, const D2D1_BITMAP_PROPERTIES& b, ID2D1Bitmap** o) { return CreateBitmap(s, p, n, &b, o); }
    HRESULT CreateSolidColorBrush(const D2D1_COLOR_F& c, ID2D1SolidColorBrush** o) { return CreateSolidColorBrush(&c, nullptr, o); }
    HRESULT CreateGradientStopCollection(const D2D1_GRADIENT_STOP* g, UINT32 n, ID2D1GradientStopCollection** o) { return CreateGradientStopCollection(g, n, D2D1_GAMMA_2_2, D2D1_EXTEND_MODE_CLAMP, o); }
    HRESULT CreateLinearGradientBrush(const D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES& p, ID2D1GradientStopCollection* s, ID2D1LinearGradientBrush** o) { return CreateLinearGradientBrush(&p, nullptr, s, o); }
    HRESULT CreateRadialGradientBrush(const D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES& p, ID2D1GradientStopCollection* s, ID2D1RadialGradientBrush** o) { return CreateRadialGradientBrush(&p, nullptr, s, o); }
    HRESULT CreateLayer(ID2D1Layer** o) { return CreateLayer(nullptr, o); }
    void FillRectangle(const D2D1_RECT_F& r, ID2D1Brush* b) { FillRectangle(&r, b); }
    void DrawRoundedRectangle(const D2D1_ROUNDED_RECT& r, ID2D1Brush* b, FLOAT w = 1, ID2D1StrokeStyle* s = nullptr) { DrawRoundedRectangle(&r, b, w, s); }
    void FillRoundedRectangle(const D2D1_ROUNDED_RECT& r, ID2D1Brush* b) { FillRoundedRectangle(&r, b); }
    void DrawEllipse(const D2D1_ELLIPSE& e, ID2D1Brush* b, FLOAT w = 1, ID2D1StrokeStyle* s = nullptr) { DrawEllipse(&e, b, w, s); }
    void FillEllipse(const D2D1_ELLIPSE& e, ID2D1Brush* b) { FillEllipse(&e, b); }
    void DrawBitmap(ID2D1Bitmap* bm, const D2D1_RECT_F& r, FLOAT o = 1, D2D1_BITMAP_INTERPOLATION_MODE m = D2D1_BITMAP_INTERPOLATION_MODE_LINEAR, const D2D1_RECT_F* from = nullptr) { DrawBitmap(bm, &r, o, m, from); }
    void DrawBitmap(ID2D1Bitmap* bm, const D2D1_RECT_F* r) { DrawBitmap(bm, r, 1, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR, nullptr); }
    void DrawText(const WCHAR* s, UINT32 n, IDWriteTextFormat* f, const D2D1_RECT_F& r, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o = D2D1_DRAW_TEXT_OPTIONS_NONE, DWRITE_MEASURING_MODE m = DWRITE_MEASURING_MODE_NATURAL) { DrawText(s, n, f, &r, b, o, m); }
    void SetTransform(const D2D1_MATRIX_3X2_F& m) { SetTransform(&m); }
    void PushLayer(const D2D1_LAYER_PARAMETERS& p, ID2D1Layer* l) { PushLayer(&p, l); }
    void PushAxisAlignedClip(const D2D1_RECT_F& r, D2D1_ANTIALIAS_MODE m) { PushAxisAlignedClip(&r, m); }
    void Clear(const D2D1_COLOR_F& c) { Clear(&c); }
};
struct ID2D1DCRenderTarget : ID2D1RenderTarget {
    virtual HRESULT BindDC(HDC, const RECT*) = 0;
};
struct ID2D1DeviceContext : ID2D1RenderTarget {};

// ---- the things themselves ----
namespace soft {
inline int alive = 0;  // things nobody let go of yet
template <class I> struct Thing : I {
    ULONG refs = 1;
    Thing() { ++alive; }
    virtual ~Thing() { --alive; }
    HRESULT QueryInterface(REFIID, void** p) override { return *p = nullptr, E_NOINTERFACE; }
    ULONG AddRef() override { return ++refs; }
    ULONG Release() override
    {
        assert(refs);
        const ULONG n = --refs;
        if (!n)
            delete this;
        return n;
    }
};
struct Born { const void* dev = nullptr; };  // the graphics card a brush or a picture was made with: another one cannot draw with it
template <class I> struct Part : Thing<I>, Born {
    void GetFactory(ID2D1Factory** f) const override { *f = nullptr; }
};
struct Paint {  // the colour of a point, not yet multiplied
    virtual D2D1_COLOR_F at(float x, float y) const = 0;
    virtual ~Paint() = default;
};
struct Solid final : Part<ID2D1SolidColorBrush>, Paint {
    D2D1_COLOR_F c{};
    float o = 1;
    void SetOpacity(float v) override { o = v; }
    float GetOpacity() const override { return o; }
    void SetColor(const D2D1_COLOR_F* v) override { c = *v; }
    D2D1_COLOR_F GetColor() const override { return c; }
    D2D1_COLOR_F at(float, float) const override { return {c.r, c.g, c.b, c.a * o}; }
};
struct Stops final : Part<ID2D1GradientStopCollection> {
    std::vector<D2D1_GRADIENT_STOP> g;
    D2D1_COLOR_F at(float t) const
    {
        if (t <= g.front().position)
            return g.front().color;
        for (size_t i = 1; i < g.size(); ++i)
            if (t <= g[i].position) {
                const float k = (t - g[i - 1].position) / std::max(1e-6f, g[i].position - g[i - 1].position);
                const auto &a = g[i - 1].color, &b = g[i].color;
                return {a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.a + (b.a - a.a) * k};
            }
        return g.back().color;
    }
};
template <class I> struct Gradient : Part<I>, Paint {
    Stops* s = nullptr;
    float o = 1;
    ~Gradient() override { s->Release(); }
    void SetOpacity(float v) override { o = v; }
    float GetOpacity() const override { return o; }
    D2D1_COLOR_F with(float t) const
    {
        D2D1_COLOR_F c = s->at(t);
        c.a *= o;
        return c;
    }
};
struct Linear final : Gradient<ID2D1LinearGradientBrush> {
    D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES p{};
    D2D1_COLOR_F at(float x, float y) const override
    {
        const float dx = p.endPoint.x - p.startPoint.x, dy = p.endPoint.y - p.startPoint.y;
        return with(((x - p.startPoint.x) * dx + (y - p.startPoint.y) * dy) / std::max(1e-6f, dx * dx + dy * dy));
    }
};
struct Radial final : Gradient<ID2D1RadialGradientBrush> {
    D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES p{};
    D2D1_COLOR_F at(float x, float y) const override { return with(std::hypot((x - p.center.x) / p.radiusX, (y - p.center.y) / p.radiusY)); }
};
struct Bitmap final : Part<ID2D1Bitmap> {
    int w = 0, h = 0;
    std::vector<uint32_t> px;
};
struct Layer final : Part<ID2D1Layer> {};
struct Shape {
    virtual float cover(float x, float y) const = 0;  // how much of the point (its middle) lies in it
    virtual ~Shape() = default;
};
inline float edge(float d) { return std::clamp(.5f - d, 0.f, 1.f); }  // d: how far outside of the edge
inline float round_far(const D2D1_ROUNDED_RECT& r, float x, float y)
{
    const float hw = (r.rect.right - r.rect.left) / 2, hh = (r.rect.bottom - r.rect.top) / 2, cx = r.rect.left + hw, cy = r.rect.top + hh;
    const float rad = std::min({std::max(r.radiusX, 0.f), hw, hh}), qx = std::abs(x - cx) - hw + rad, qy = std::abs(y - cy) - hh + rad;
    return std::hypot(std::max(qx, 0.f), std::max(qy, 0.f)) + std::min(std::max(qx, qy), 0.f) - rad;
}
struct RoundShape final : Part<ID2D1RoundedRectangleGeometry>, Shape {
    D2D1_ROUNDED_RECT r{};
    HRESULT QueryInterface(REFIID id, void** p) override
    {
        if (id != typeid(ID2D1RoundedRectangleGeometry))
            return *p = nullptr, E_NOINTERFACE;
        AddRef();
        return *p = static_cast<ID2D1RoundedRectangleGeometry*>(this), S_OK;
    }
    HRESULT GetBounds(const D2D1_MATRIX_3X2_F*, D2D1_RECT_F* o) const override { return *o = r.rect, S_OK; }
    void GetRoundedRect(D2D1_ROUNDED_RECT* o) const override { *o = r; }
    float cover(float x, float y) const override { return edge(round_far(r, x, y)); }
};
struct Diamond final : Part<ID2D1Geometry>, Shape {
    float cx = 0, cy = 0, rad = 0;
    HRESULT GetBounds(const D2D1_MATRIX_3X2_F*, D2D1_RECT_F* o) const override { return *o = {cx - rad, cy - rad, cx + rad, cy + rad}, S_OK; }
    float cover(float x, float y) const override { return edge((std::abs(x - cx) + std::abs(y - cy) - rad) * .70710678f); }
};
struct Font final : Thing<IDWriteTextFormat> {
    float size = 12;
    DWRITE_TEXT_ALIGNMENT al = DWRITE_TEXT_ALIGNMENT_LEADING;
    HRESULT SetTextAlignment(DWRITE_TEXT_ALIGNMENT a) override { return al = a, S_OK; }
    DWRITE_TEXT_ALIGNMENT GetTextAlignment() override { return al; }
    float GetFontSize() override { return size; }
};
inline int layouts = 0;  // how often words were laid out
struct Words final : Thing<IDWriteTextLayout> {
    std::wstring s;
    float size, w, h, x0, wide, step, y0;
    DWRITE_TEXT_ALIGNMENT al;
    Words(const WCHAR* t, UINT32 n, IDWriteTextFormat* f, float w_, float h_) : s(t, n), size(f->GetFontSize()), w(w_), h(h_), al(f->GetTextAlignment())
    {
        ++layouts;
        step = size * .47f, wide = step * static_cast<float>(s.size());
        x0 = al == DWRITE_TEXT_ALIGNMENT_LEADING ? 0 : al == DWRITE_TEXT_ALIGNMENT_TRAILING ? w - wide : (w - wide) / 2;
        y0 = (h - size) / 2;
    }
    HRESULT SetTextAlignment(DWRITE_TEXT_ALIGNMENT a) override { return al = a, S_OK; }
    DWRITE_TEXT_ALIGNMENT GetTextAlignment() override { return al; }
    float GetFontSize() override { return size; }
    float GetMaxWidth() override { return w; }
    float GetMaxHeight() override { return h; }
    // its letters lean: they reach a third of their size to the left and right of their own place
    HRESULT GetOverhangMetrics(DWRITE_OVERHANG_METRICS* m) override
    {
        if (s.empty())
            return *m = {-w, -h, 0, 0}, S_OK;
        return *m = {size / 3 - x0, -y0, x0 + wide + size / 3 - w, y0 + size - h}, S_OK;
    }
    float cover(float x, float y) const
    {
        if (y < y0 || y >= y0 + size)
            return 0;
        const float lean = (y0 + size / 2 - y) / size * (size * 2 / 3), at = (x - x0 - lean) / step;
        if (at < 0 || at >= static_cast<float>(s.size()))
            return 0;
        const auto i = static_cast<size_t>(at);
        if (s[i] == L' ')
            return 0;
        const uint32_t k = static_cast<uint32_t>(s[i]) * 2654435761u ^ static_cast<uint32_t>((y - y0) / size * 5) * 40503u;
        const float in = at - static_cast<float>(i);
        return in < .15f ? .3f : (k >> (static_cast<int>(in * 4) + 7) & 1) ? 1 : (k >> 3 & 3) * .1f;
    }
};
struct Letters final : Thing<IDWriteFactory> {
    HRESULT CreateTextLayout(const WCHAR* s, UINT32 n, IDWriteTextFormat* f, float w, float h, IDWriteTextLayout** o) override { return *o = new Words(s, n, f, w, h), S_OK; }
};
// what the graphics card does: draws into its own memory, and at the end into the bitmap behind the DC (or a surface)
struct Card {
    int w = 0, h = 0;
    float tx = 0, ty = 0;
    struct Open {
        bool layer;
        D2D1_RECT_F clip{};
        std::vector<uint32_t> below;
        const Shape* shape = nullptr;
        const Paint* paint = nullptr;
        float opacity = 1;
        IUnknown* keep[2] = {};
    };
    std::vector<Open> open;
    std::vector<uint32_t> px;
    uint64_t calls = 0, points = 0;
    const void* dev = nullptr;
    void mine(const void* made_with) const { assert(made_with == dev); }
    void begin(int w_, int h_)
    {
        assert(open.empty());
        w = w_, h = h_;
        px.assign(static_cast<size_t>(w) * h, 0xDEADBEEF);  // (nothing may count on what was there)
    }
    static uint32_t over(uint32_t d, const D2D1_COLOR_F& c, float k)
    {
        const float a = std::clamp(c.a, 0.f, 1.f) * k;
        const auto v = [&](float x) { return static_cast<uint32_t>(std::lround(std::clamp(x, 0.f, 1.f) * a * 255)); };
        const uint32_t s[4] = {v(c.b), v(c.g), v(c.r), static_cast<uint32_t>(std::lround(a * 255))};
        uint32_t o = 0;
        for (int i = 0; i < 4; ++i)
            o |= std::min(255u, s[i] + ((d >> i * 8 & 255) * (255 - s[3]) + 127) / 255) << i * 8;
        return o;
    }
    static uint32_t over(uint32_t d, uint32_t s, float k)  // s: multiplied already
    {
        uint32_t o = 0;
        const auto at = [&](int i) { return static_cast<uint32_t>(std::lround(static_cast<float>(s >> i * 8 & 255) * k)); };
        for (int i = 0; i < 4; ++i)
            o |= std::min(255u, at(i) + ((d >> i * 8 & 255) * (255 - at(3)) + 127) / 255) << i * 8;
        return o;
    }
    template <class F> void each(float l, float t, float r, float b, F&& f)  // every point the box can touch, in the picture's own numbers
    {
        ++calls;
        int x0 = std::max(0, static_cast<int>(std::floor(std::clamp(l + tx, -1e6f, 1e6f)))), y0 = std::max(0, static_cast<int>(std::floor(std::clamp(t + ty, -1e6f, 1e6f))));
        int x1 = std::min(w, static_cast<int>(std::ceil(std::clamp(r + tx, -1e6f, 1e6f)))), y1 = std::min(h, static_cast<int>(std::ceil(std::clamp(b + ty, -1e6f, 1e6f))));
        for (const Open& o : open)
            if (!o.layer) {
                x0 = std::max(x0, static_cast<int>(std::ceil(o.clip.left + tx - .5f))), y0 = std::max(y0, static_cast<int>(std::ceil(o.clip.top + ty - .5f)));
                x1 = std::min(x1, static_cast<int>(std::ceil(o.clip.right + tx - .5f))), y1 = std::min(y1, static_cast<int>(std::ceil(o.clip.bottom + ty - .5f)));
            }
        for (int y = y0; y < y1; ++y)
            for (int x = x0; x < x1; ++x)
                f(px[static_cast<size_t>(y) * w + x], static_cast<float>(x) + .5f - tx, static_cast<float>(y) + .5f - ty);
        points += x1 > x0 && y1 > y0 ? static_cast<uint64_t>(x1 - x0) * (y1 - y0) : 0;
    }
    template <class C> void fill(float l, float t, float r, float b, ID2D1Brush* br, C&& cover)
    {
        const auto* paint = dynamic_cast<const Paint*>(br);
        assert(paint);
        mine(dynamic_cast<const Born*>(br)->dev);
        each(l, t, r, b, [&](uint32_t& d, float x, float y) {
            if (const float k = cover(x, y); k > 0)
                d = over(d, paint->at(x, y), k);
        });
    }
    void push(Open o)
    {
        ++calls;
        for (IUnknown* p : o.keep)
            if (p)
                p->AddRef();
        if (o.layer)
            o.below = std::exchange(px, std::vector<uint32_t>(px.size(), 0u));
        open.push_back(std::move(o));
    }
    void pop(bool layer)
    {
        assert(!open.empty() && open.back().layer == layer);  // they end in the order they began in
        ++calls;
        Open o = std::move(open.back());
        open.pop_back();
        if (layer) {
            const std::vector<uint32_t> in = std::exchange(px, std::move(o.below));
            for (int y = 0; y < h; ++y)
                for (int x = 0; x < w; ++x) {
                    const size_t i = static_cast<size_t>(y) * w + x;
                    if (!in[i])
                        continue;
                    const float X = static_cast<float>(x) + .5f - tx, Y = static_cast<float>(y) + .5f - ty;
                    const float k = o.opacity * (o.shape ? o.shape->cover(X, Y) : 1) * (o.paint ? o.paint->at(X, Y).a : 1);
                    if (k > 0)
                        px[i] = over(px[i], in[i], k);
                }
        }
        for (IUnknown* p : o.keep)
            if (p)
                p->Release();
    }
};
template <class I> struct Target : Part<I> {
    using ID2D1RenderTarget::CreateSolidColorBrush, ID2D1RenderTarget::FillRectangle, ID2D1RenderTarget::DrawBitmap, ID2D1RenderTarget::CreateBitmap;
    using ID2D1RenderTarget::SetTransform, ID2D1RenderTarget::Clear;
    Card card;
    HRESULT fail = S_OK;  // what the next end of a picture says
    bool drawing = false;
    int made = 0;         // brushes and pictures made here
    Target() { this->dev = card.dev = this; }
    void with(const void* d) { this->dev = card.dev = d; }

    HRESULT CreateBitmap(D2D1_SIZE_U s, const void* p, UINT32 pitch, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap** o) override
    {
        auto* b = new Bitmap;
        b->dev = this->dev;
        ++made;
        b->w = static_cast<int>(s.width), b->h = static_cast<int>(s.height), b->px.resize(static_cast<size_t>(s.width) * s.height);
        for (UINT32 y = 0; p && y < s.height; ++y)
            std::memcpy(b->px.data() + static_cast<size_t>(y) * s.width, static_cast<const char*>(p) + static_cast<size_t>(y) * pitch, s.width * 4);
        return *o = b, S_OK;
    }
    HRESULT CreateBitmapFromWicBitmap(IWICBitmapSource*, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap** o) override { return *o = nullptr, E_NOTIMPL; }
    HRESULT CreateSharedBitmap(REFIID, void*, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap**) override { return E_NOTIMPL; }
    HRESULT CreateBitmapBrush(ID2D1Bitmap*, const D2D1_BITMAP_BRUSH_PROPERTIES*, const D2D1_BRUSH_PROPERTIES*, ID2D1BitmapBrush**) override { return E_NOTIMPL; }
    HRESULT CreateSolidColorBrush(const D2D1_COLOR_F* c, const D2D1_BRUSH_PROPERTIES* p, ID2D1SolidColorBrush** o) override
    {
        auto* b = new Solid;
        b->dev = this->dev;
        b->c = *c, b->o = p ? p->opacity : 1;
        return *o = b, S_OK;
    }
    HRESULT CreateGradientStopCollection(const D2D1_GRADIENT_STOP* g, UINT32 n, D2D1_GAMMA, D2D1_EXTEND_MODE, ID2D1GradientStopCollection** o) override
    {
        auto* b = new Stops;
        b->dev = this->dev;
        ++made;
        b->g.assign(g, g + n);
        return *o = b, S_OK;
    }
    template <class G, class P, class O> HRESULT gradient(const P* p, const D2D1_BRUSH_PROPERTIES* q, ID2D1GradientStopCollection* s, O** o)
    {
        auto* b = new G;
        card.mine(static_cast<Stops*>(s)->dev);
        b->dev = this->dev;
        ++made;
        b->p = *p, b->o = q ? q->opacity : 1, b->s = static_cast<Stops*>(s);
        s->AddRef();
        return *o = b, S_OK;
    }
    HRESULT CreateLinearGradientBrush(const D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES* p, const D2D1_BRUSH_PROPERTIES* q, ID2D1GradientStopCollection* s, ID2D1LinearGradientBrush** o) override { return gradient<Linear>(p, q, s, o); }
    HRESULT CreateRadialGradientBrush(const D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES* p, const D2D1_BRUSH_PROPERTIES* q, ID2D1GradientStopCollection* s, ID2D1RadialGradientBrush** o) override { return gradient<Radial>(p, q, s, o); }
    HRESULT CreateCompatibleRenderTarget(const D2D1_SIZE_F*, const D2D1_SIZE_U*, const D2D1_PIXEL_FORMAT*, D2D1_COMPATIBLE_RENDER_TARGET_OPTIONS, ID2D1BitmapRenderTarget**) override { return E_NOTIMPL; }
    HRESULT CreateLayer(const D2D1_SIZE_F*, ID2D1Layer** o) override
    {
        auto* b = new Layer;
        b->dev = this->dev;
        return *o = b, S_OK;
    }
    HRESULT CreateMesh(ID2D1Mesh**) override { return E_NOTIMPL; }

    void FillRectangle(const D2D1_RECT_F* r, ID2D1Brush* b) override
    {
        const D2D1_RECT_F q = *r;
        card.fill(q.left, q.top, q.right, q.bottom, b, [q](float x, float y) {
            const float w = std::min(x + .5f, q.right) - std::max(x - .5f, q.left), h = std::min(y + .5f, q.bottom) - std::max(y - .5f, q.top);
            return w > 0 && h > 0 ? w * h : 0.f;
        });
    }
    void FillRoundedRectangle(const D2D1_ROUNDED_RECT* r, ID2D1Brush* b) override
    {
        const D2D1_ROUNDED_RECT q = *r;
        card.fill(q.rect.left - .5f, q.rect.top - .5f, q.rect.right + .5f, q.rect.bottom + .5f, b, [q](float x, float y) { return edge(round_far(q, x, y)); });
    }
    void DrawRoundedRectangle(const D2D1_ROUNDED_RECT* r, ID2D1Brush* b, FLOAT w, ID2D1StrokeStyle*) override
    {
        const D2D1_ROUNDED_RECT q = *r;
        const float m = w / 2 + .5f;
        card.fill(q.rect.left - m, q.rect.top - m, q.rect.right + m, q.rect.bottom + m, b, [q, w](float x, float y) { return edge(std::abs(round_far(q, x, y)) - w / 2) * std::min(1.f, w); });
    }
    static float oval_far(const D2D1_ELLIPSE& e, float x, float y)
    {
        const float a = std::max(std::abs(e.radiusX), 1e-3f), b = std::max(std::abs(e.radiusY), 1e-3f);
        return (std::hypot((x - e.point.x) / a, (y - e.point.y) / b) - 1) * std::min(a, b);
    }
    void FillEllipse(const D2D1_ELLIPSE* p, ID2D1Brush* b) override
    {
        const D2D1_ELLIPSE e = *p;
        card.fill(e.point.x - e.radiusX - .5f, e.point.y - e.radiusY - .5f, e.point.x + e.radiusX + .5f, e.point.y + e.radiusY + .5f, b, [e](float x, float y) { return edge(oval_far(e, x, y)); });
    }
    void DrawEllipse(const D2D1_ELLIPSE* p, ID2D1Brush* b, FLOAT w, ID2D1StrokeStyle*) override
    {
        const D2D1_ELLIPSE e = *p;
        const float m = w / 2 + .5f;
        card.fill(e.point.x - e.radiusX - m, e.point.y - e.radiusY - m, e.point.x + e.radiusX + m, e.point.y + e.radiusY + m, b, [e, w](float x, float y) { return edge(std::abs(oval_far(e, x, y)) - w / 2) * std::min(1.f, w); });
    }
    void DrawLine(D2D1_POINT_2F p, D2D1_POINT_2F q, ID2D1Brush* b, FLOAT w, ID2D1StrokeStyle*) override
    {
        const float m = w / 2 + .5f, dx = q.x - p.x, dy = q.y - p.y, n = std::max(1e-6f, dx * dx + dy * dy);
        card.fill(std::min(p.x, q.x) - m, std::min(p.y, q.y) - m, std::max(p.x, q.x) + m, std::max(p.y, q.y) + m, b, [=](float x, float y) {
            const float t = std::clamp(((x - p.x) * dx + (y - p.y) * dy) / n, 0.f, 1.f);
            return edge(std::hypot(x - p.x - t * dx, y - p.y - t * dy) - w / 2) * std::min(1.f, w);
        });
    }
    void FillGeometry(ID2D1Geometry* g, ID2D1Brush* b, ID2D1Brush*) override
    {
        const auto* s = dynamic_cast<const Shape*>(g);
        assert(s);
        D2D1_RECT_F r{};
        g->GetBounds(nullptr, &r);
        card.fill(r.left - .5f, r.top - .5f, r.right + .5f, r.bottom + .5f, b, [s](float x, float y) { return s->cover(x, y); });
    }
    void DrawBitmap(ID2D1Bitmap* p, const D2D1_RECT_F* r, FLOAT o, D2D1_BITMAP_INTERPOLATION_MODE, const D2D1_RECT_F* f) override
    {
        const auto* bm = dynamic_cast<const Bitmap*>(p);
        assert(bm);
        card.mine(bm->dev);
        const D2D1_RECT_F q = *r, from = f ? *f : D2D1_RECT_F{0, 0, static_cast<float>(bm->w), static_cast<float>(bm->h)};
        card.each(q.left, q.top, q.right, q.bottom, [&](uint32_t& d, float x, float y) {
            const float w = std::min(x + .5f, q.right) - std::max(x - .5f, q.left), h = std::min(y + .5f, q.bottom) - std::max(y - .5f, q.top);
            if (w <= 0 || h <= 0)
                return;
            const float u = from.left + (x - q.left) / (q.right - q.left) * (from.right - from.left), v = from.top + (y - q.top) / (q.bottom - q.top) * (from.bottom - from.top);
            const int i = std::clamp(static_cast<int>(u), 0, bm->w - 1), j = std::clamp(static_cast<int>(v), 0, bm->h - 1);
            d = Card::over(d, bm->px[static_cast<size_t>(j) * bm->w + i], w * h * o);
        });
    }
    void DrawTextLayout(D2D1_POINT_2F at, IDWriteTextLayout* tl, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o) override
    {
        auto* t = static_cast<Words*>(tl);
        DWRITE_OVERHANG_METRICS m{};
        t->GetOverhangMetrics(&m);
        D2D1_RECT_F r{at.x - m.left, at.y - m.top, at.x + t->w + m.right, at.y + t->h + m.bottom};
        const bool cut = o & D2D1_DRAW_TEXT_OPTIONS_CLIP;
        if (cut)
            r = {std::max(r.left, at.x), std::max(r.top, at.y), std::min(r.right, at.x + t->w), std::min(r.bottom, at.y + t->h)};
        card.fill(r.left, r.top, r.right, r.bottom, b, [&](float x, float y) { return cut && (x < at.x || y < at.y || x >= at.x + t->w || y >= at.y + t->h) ? 0.f : t->cover(x - at.x, y - at.y); });
    }
    void DrawText(const WCHAR* s, UINT32 n, IDWriteTextFormat* f, const D2D1_RECT_F* r, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o, DWRITE_MEASURING_MODE) override
    {
        Words* t = new Words(s, n, f, r->right - r->left, r->bottom - r->top);
        DrawTextLayout({r->left, r->top}, t, b, o);
        t->Release();
    }
    void DrawRectangle(const D2D1_RECT_F*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) override { std::abort(); }
    void DrawGeometry(ID2D1Geometry*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) override { std::abort(); }
    void FillMesh(ID2D1Mesh*, ID2D1Brush*) override { std::abort(); }
    void FillOpacityMask(ID2D1Bitmap*, ID2D1Brush*, D2D1_OPACITY_MASK_CONTENT, const D2D1_RECT_F*, const D2D1_RECT_F*) override { std::abort(); }
    void DrawGlyphRun(D2D1_POINT_2F, const DWRITE_GLYPH_RUN*, ID2D1Brush*, DWRITE_MEASURING_MODE) override { std::abort(); }
    void SetTransform(const D2D1_MATRIX_3X2_F* m) override
    {
        assert(m->_11 == 1 && m->_22 == 1 && !m->_12 && !m->_21);
        card.tx = m->_31, card.ty = m->_32;
    }
    void GetTransform(D2D1_MATRIX_3X2_F* m) const override { *m = {1, 0, 0, 1, card.tx, card.ty}; }
    void SetAntialiasMode(D2D1_ANTIALIAS_MODE) override {}
    D2D1_ANTIALIAS_MODE GetAntialiasMode() const override { return D2D1_ANTIALIAS_MODE_PER_PRIMITIVE; }
    D2D1_TEXT_ANTIALIAS_MODE mode = D2D1_TEXT_ANTIALIAS_MODE_DEFAULT;
    void SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE m) override { mode = m; }
    D2D1_TEXT_ANTIALIAS_MODE GetTextAntialiasMode() const override { return mode; }
    void SetTextRenderingParams(IDWriteRenderingParams*) override {}
    void GetTextRenderingParams(IDWriteRenderingParams** p) const override { *p = nullptr; }
    void SetTags(D2D1_TAG, D2D1_TAG) override {}
    void GetTags(D2D1_TAG*, D2D1_TAG*) const override {}
    void PushLayer(const D2D1_LAYER_PARAMETERS* p, ID2D1Layer* l) override
    {
        assert(l);
        card.mine(static_cast<Layer*>(l)->dev);
        typename Card::Open o{.layer = true};
        o.shape = p->geometricMask ? dynamic_cast<const Shape*>(p->geometricMask) : nullptr;
        o.paint = p->opacityBrush ? dynamic_cast<const Paint*>(p->opacityBrush) : nullptr;
        o.opacity = p->opacity, o.keep[0] = p->geometricMask, o.keep[1] = p->opacityBrush;
        card.push(std::move(o));
    }
    void PopLayer() override { card.pop(true); }
    HRESULT Flush(D2D1_TAG*, D2D1_TAG*) override { return S_OK; }
    void SaveDrawingState(ID2D1DrawingStateBlock*) const override {}
    void RestoreDrawingState(ID2D1DrawingStateBlock*) override {}
    void PushAxisAlignedClip(const D2D1_RECT_F* r, D2D1_ANTIALIAS_MODE m) override
    {
        assert(m == D2D1_ANTIALIAS_MODE_ALIASED);
        card.push({.layer = false, .clip = *r});
    }
    void PopAxisAlignedClip() override { card.pop(false); }
    void Clear(const D2D1_COLOR_F* c) override
    {
        const uint32_t v = c ? Card::over(0u, *c, 1) : 0;
        card.each(-1e6f, -1e6f, 1e6f, 1e6f, [v](uint32_t& d, float, float) { d = v; });
    }
    D2D1_PIXEL_FORMAT GetPixelFormat() const override { return {DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED}; }
    float dpi = 96;
    void SetDpi(FLOAT x, FLOAT) override { dpi = x; }
    void GetDpi(FLOAT* x, FLOAT* y) const override { *x = *y = dpi; }
    D2D1_SIZE_F GetSize() const override { return {static_cast<float>(card.w), static_cast<float>(card.h)}; }
    D2D1_SIZE_U GetPixelSize() const override { return {static_cast<UINT32>(card.w), static_cast<UINT32>(card.h)}; }
    UINT32 GetMaximumBitmapSize() const override { return 16384; }
    BOOL IsSupported(const D2D1_RENDER_TARGET_PROPERTIES*) const override { return FALSE; }
};
struct DcTarget final : Target<ID2D1DCRenderTarget> {
    Dib* to = nullptr;
    RECT at{};
    int binds = 0, ends = 0;
    uint64_t given = 0;  // points copied into the bitmap
    HRESULT BindDC(HDC d, const RECT* r) override
    {
        assert(!drawing && r->left >= 0 && r->top >= 0 && r->right <= d->w && r->bottom <= d->h && r->left < r->right && r->top < r->bottom);
        to = d, at = *r, ++binds;
        return S_OK;
    }
    void BeginDraw() override
    {
        assert(!drawing);
        drawing = true;
        card.begin(at.right - at.left, at.bottom - at.top);
    }
    HRESULT EndDraw(D2D1_TAG*, D2D1_TAG*) override
    {
        assert(drawing && card.open.empty());
        drawing = false, ++ends;
        if (fail != S_OK)
            return std::exchange(fail, S_OK);
        for (int y = 0; y < card.h; ++y)
            std::memcpy(to->px.data() + static_cast<size_t>(y + at.top) * to->w + at.left, card.px.data() + static_cast<size_t>(y) * card.w, static_cast<size_t>(card.w) * 4);
        given += card.px.size();
        return S_OK;
    }
};
}  // namespace soft
