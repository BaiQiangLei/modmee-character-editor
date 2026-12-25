// F5's picture as a list of steps (panel_tape, panel_direct; the list itself: core/panel_tape.hpp).
//
// The painter (su_paint_into) draws every picture from nothing: its words are laid out again, its gradients are made again, and
// the graphics card draws and copies back a menu in which a caret blinked. With a switch on, it draws onto SuPaper instead: the
// same calls, but they are written down. Then the list is compared with the last picture's. The same: nothing is drawn. Other steps: only the
// rectangle they can touch is drawn again, by the same calls in the same order.
// The painter does not know any of this, and without a switch it draws on Direct2D's own target, as in 0.42.7.
// A call SuPaper does not know (odd): the picture is drawn the old way and the switch is no longer asked in this run.
// Panel thread only.

// words, laid out once and kept while they are on the screen
struct SuWords {
    IDWriteTextLayout* tl = nullptr;
    D2D1_RECT_F ink{};      // what of the screen they can touch, from their upper left corner
    uint32_t used = 0;      // the picture that needed them last
};
#ifdef __clang__  // (our compile check: MinGW's headers promise more about exceptions than anybody says here)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wmicrosoft-exception-spec"
#endif
struct SuPaper final : ID2D1RenderTarget {
    using Op = modmee::tape::Op;
    using Step = modmee::tape::Step;
    ID2D1RenderTarget* to = nullptr;    // what the picture is drawn on in the end: brushes and pictures are made there
    modmee::tape::Tape now, was;        // the steps of this picture, and of the one the bitmap holds
    bool known = false;                 // `was` is what the bitmap (or the surface) holds
    bool odd = false;                   // a call this class does not know
    uint32_t pictures = 0;
    std::vector<IUnknown*> held, held_was;  // what the steps point to: kept, so that the same address is the same thing
    std::vector<ID2D1SolidColorBrush*> plain;  // brushes with one colour (the painter changes it from step to step)
    std::vector<ID2D1Geometry*> shapes;        // the diamonds and rounded clips of this picture (in `held`)
    std::unordered_map<std::wstring, SuWords> words;
    std::wstring key;
    struct Made {  // a gradient, its stops or a picture: known by what it was made from
        uint64_t a, b;
        uint32_t used, stay;  // the picture that needed it last; for how many more it is kept
        IUnknown* thing;
    };
    std::vector<Made> made;
    ID2D1SolidColorBrush* ink = nullptr;  // for the drawing at the end

    // ---- what a picture is made from ----
    static uint64_t sum(uint64_t h, const void* p, size_t n)
    {
        const auto* b = static_cast<const unsigned char*>(p);
        for (; n >= 8; n -= 8, b += 8) {
            uint64_t v;
            std::memcpy(&v, b, 8);
            h = (h ^ v) * 0x9E3779B97F4A7C15ull;
            h ^= h >> 32;
        }
        for (; n; --n, ++b)
            h = (h ^ *b) * 0x100000001B3ull;
        return h ^ h >> 29;
    }
    // the thing made from this before, or the new one, which is kept (the caller gets a reference of its own)
    template <class T, class Make> HRESULT same_or_new(uint64_t a, uint64_t b, uint32_t stay, T** out, Make&& make)
    {
        for (Made& m : made)
            if (m.a == a && m.b == b) {
                m.used = pictures;
                m.thing->AddRef();
                *out = static_cast<T*>(m.thing);
                return S_OK;
            }
        const HRESULT hr = make(out);
        if (SUCCEEDED(hr) && *out) {
            (*out)->AddRef();
            made.push_back({a, b, pictures, stay, *out});
        }
        return hr;
    }
    const void* keep(IUnknown* p)
    {
        if (p) {
            p->AddRef();
            held.push_back(p);
        }
        return p;
    }
    static void let_go(std::vector<IUnknown*>& v)
    {
        for (IUnknown* p : v)
            p->Release();
        v.clear();
    }
    void begin(ID2D1RenderTarget* t, int W, int H)
    {
        to = t, odd = false, ++pictures;
        let_go(held);
        plain.clear(), shapes.clear();
        now.begin(W, H);
    }
    // this picture is the one that is shown now
    void done()
    {
        std::swap(now, was);
        std::swap(held, held_was);
        let_go(held);
        known = true;
        // what no picture needed for a while
        for (size_t i = made.size(); i-- > 0;)
            if (pictures - made[i].used > made[i].stay) {
                made[i].thing->Release();
                made.erase(made.begin() + static_cast<std::ptrdiff_t>(i));
            }
        if (words.size() > 1500)
            for (auto it = words.begin(); it != words.end();) {
                if (pictures - it->second.used > 2) {
                    it->second.tl->Release();
                    it = words.erase(it);
                } else
                    ++it;
            }
    }
    void forget_words()  // the fonts are made anew
    {
        for (auto& [k, x] : words)
            x.tl->Release();
        words.clear();
        known = false;
    }
    void free()  // the target goes
    {
        forget_words();
        let_go(held), let_go(held_was);
        for (Made& m : made)
            m.thing->Release();
        made.clear(), plain.clear(), shapes.clear();
        if (ink)
            ink->Release();
        ink = nullptr, to = nullptr;
    }
    // ---- the steps ----
    bool brush(Step& s, ID2D1Brush* b)
    {
        if (!b)
            return false;
        for (ID2D1SolidColorBrush* p : plain)
            if (p == b) {
                const D2D1_COLOR_F c = p->GetColor();
                s.c[0] = c.r, s.c[1] = c.g, s.c[2] = c.b, s.c[3] = c.a * p->GetOpacity();
                return s.c[3] > 0;  // (nothing to see: no step)
            }
        s.paint = keep(b);
        return true;
    }
    uint32_t shape(ID2D1Geometry* g)
    {
        keep(g);
        shapes.push_back(g);
        return static_cast<uint32_t>(shapes.size() - 1);
    }
    static Step step(Op op, float a = 0, float b = 0, float c = 0, float d = 0, float e = 0, float f = 0, float g = 0, float h = 0)
    {
        Step s;
        s.op = op;
        const float n[8] = {a, b, c, d, e, f, g, h};
        std::memcpy(s.n, n, sizeof n);
        return s;
    }
    SuWords* lay(const WCHAR* s, UINT32 n, IDWriteTextFormat* f, float w, float h)
    {
        struct {
            uint64_t font;
            uint32_t align;
            float w, h;
            uint32_t none;
        } head{reinterpret_cast<uintptr_t>(f), static_cast<uint32_t>(f->GetTextAlignment()), w, h, 0};
        wchar_t first[sizeof head / sizeof(wchar_t)];
        std::memcpy(first, &head, sizeof head);
        key.assign(first, std::size(first));
        key.append(s, n);
        auto [it, fresh] = words.try_emplace(key);
        SuWords& x = it->second;
        if (fresh) {
            DWRITE_OVERHANG_METRICS o{};
            if (FAILED(g_su.dw->CreateTextLayout(s, n, f, w, h, &x.tl)) || !x.tl) {
                words.erase(it);
                return nullptr;
            }
            if (SUCCEEDED(x.tl->GetOverhangMetrics(&o)))
                x.ink = {-o.left - 2, -o.top - 2, w + o.right + 2, h + o.bottom + 2};
            else
                x.ink = {-1e6f, -1e6f, 1e6f, 1e6f};
        }
        x.used = pictures;
        return &x;
    }
    void put_words(IDWriteTextLayout* tl, D2D1_POINT_2F at, D2D1_RECT_F ink_, float w, float h, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o)
    {
        Step s = step(Op::Words, at.x, at.y);
        if (!brush(s, b))
            return;
        s.opt = static_cast<uint8_t>(o);
        s.what = keep(tl);
        if (o & D2D1_DRAW_TEXT_OPTIONS_CLIP)
            ink_ = {std::max(ink_.left, 0.f), std::max(ink_.top, 0.f), std::min(ink_.right, w), std::min(ink_.bottom, h)};
        now.add(s, at.x + ink_.left, at.y + ink_.top, at.x + ink_.right, at.y + ink_.bottom);
    }

    // ---- ID2D1RenderTarget: the calls the painter uses ----
    STDMETHODIMP CreateSolidColorBrush(const D2D1_COLOR_F* c, const D2D1_BRUSH_PROPERTIES* p, ID2D1SolidColorBrush** out) override
    {
        const HRESULT hr = to->CreateSolidColorBrush(c, p, out);
        if (SUCCEEDED(hr) && *out)
            plain.push_back(*out);  // (it lives as long as the painter paints)
        return hr;
    }
    STDMETHODIMP CreateGradientStopCollection(const D2D1_GRADIENT_STOP* g, UINT32 n, D2D1_GAMMA gamma, D2D1_EXTEND_MODE more, ID2D1GradientStopCollection** out) override
    {
        const uint32_t kind[4] = {1, n, static_cast<uint32_t>(gamma), static_cast<uint32_t>(more)};
        return same_or_new(sum(sum(1, kind, sizeof kind), g, n * sizeof *g), sum(sum(7, kind, sizeof kind), g, n * sizeof *g), 60, out,
                           [&](ID2D1GradientStopCollection** o) { return to->CreateGradientStopCollection(g, n, gamma, more, o); });
    }
    template <class P> static std::pair<uint64_t, uint64_t> gradient(uint32_t kind, const P* p, const D2D1_BRUSH_PROPERTIES* b, const ID2D1GradientStopCollection* st)
    {
        const auto at = reinterpret_cast<uintptr_t>(st);  // (kept in `made` at least as long as the brush: the same address is the same stops)
        const auto one = [&](uint64_t h) {
            h = sum(sum(sum(h, &kind, sizeof kind), p, sizeof *p), &at, sizeof at);
            return b ? sum(h, b, sizeof *b) : h;
        };
        return {one(3), one(11)};
    }
    void stops_needed(const ID2D1GradientStopCollection* st)
    {
        for (Made& m : made)
            if (m.thing == st)
                m.used = pictures;
    }
    STDMETHODIMP CreateLinearGradientBrush(const D2D1_LINEAR_GRADIENT_BRUSH_PROPERTIES* p, const D2D1_BRUSH_PROPERTIES* b, ID2D1GradientStopCollection* st, ID2D1LinearGradientBrush** out) override
    {
        stops_needed(st);
        const auto [x, y] = gradient(2, p, b, st);
        return same_or_new(x, y, 30, out, [&](ID2D1LinearGradientBrush** o) { return to->CreateLinearGradientBrush(p, b, st, o); });
    }
    STDMETHODIMP CreateRadialGradientBrush(const D2D1_RADIAL_GRADIENT_BRUSH_PROPERTIES* p, const D2D1_BRUSH_PROPERTIES* b, ID2D1GradientStopCollection* st, ID2D1RadialGradientBrush** out) override
    {
        stops_needed(st);
        const auto [x, y] = gradient(3, p, b, st);
        return same_or_new(x, y, 30, out, [&](ID2D1RadialGradientBrush** o) { return to->CreateRadialGradientBrush(p, b, st, o); });
    }
    // a picture of a player's own garment: handed over in every picture of F5, though it stays the same
    STDMETHODIMP CreateBitmap(D2D1_SIZE_U sz, const void* px, UINT32 pitch, const D2D1_BITMAP_PROPERTIES* p, ID2D1Bitmap** out) override
    {
        if (!px || pitch != sz.width * 4 || !p)
            return to->CreateBitmap(sz, px, pitch, p, out);
        const uint32_t kind[6] = {4, sz.width, sz.height, static_cast<uint32_t>(p->pixelFormat.format), static_cast<uint32_t>(p->pixelFormat.alphaMode), 0};
        const size_t n = static_cast<size_t>(pitch) * sz.height;
        return same_or_new(sum(sum(5, kind, sizeof kind), px, n), sum(sum(13, kind, sizeof kind), px, n), 2, out, [&](ID2D1Bitmap** o) { return to->CreateBitmap(sz, px, pitch, p, o); });
    }
    STDMETHODIMP CreateBitmapFromWicBitmap(IWICBitmapSource* s, const D2D1_BITMAP_PROPERTIES* p, ID2D1Bitmap** out) override { return to->CreateBitmapFromWicBitmap(s, p, out); }
    STDMETHODIMP CreateLayer(const D2D1_SIZE_F* s, ID2D1Layer** out) override { return to->CreateLayer(s, out); }
    STDMETHODIMP_(void) GetFactory(ID2D1Factory** f) const override { to->GetFactory(f); }

    STDMETHODIMP_(void) FillRectangle(const D2D1_RECT_F* r, ID2D1Brush* b) override
    {
        Step s = step(Op::Fill, r->left, r->top, r->right, r->bottom);
        if (brush(s, b))
            now.add(s, std::min(r->left, r->right), std::min(r->top, r->bottom), std::max(r->left, r->right), std::max(r->top, r->bottom));
    }
    STDMETHODIMP_(void) FillRoundedRectangle(const D2D1_ROUNDED_RECT* r, ID2D1Brush* b) override
    {
        Step s = step(Op::FillRound, r->rect.left, r->rect.top, r->rect.right, r->rect.bottom, r->radiusX, r->radiusY);
        if (brush(s, b))
            now.add(s, std::min(r->rect.left, r->rect.right), std::min(r->rect.top, r->rect.bottom), std::max(r->rect.left, r->rect.right), std::max(r->rect.top, r->rect.bottom));
    }
    STDMETHODIMP_(void) DrawRoundedRectangle(const D2D1_ROUNDED_RECT* r, ID2D1Brush* b, FLOAT th, ID2D1StrokeStyle* st) override
    {
        Step s = step(Op::Frame, r->rect.left, r->rect.top, r->rect.right, r->rect.bottom, r->radiusX, r->radiusY, th);
        odd |= st != nullptr;
        if (brush(s, b))
            now.add(s, std::min(r->rect.left, r->rect.right) - th, std::min(r->rect.top, r->rect.bottom) - th, std::max(r->rect.left, r->rect.right) + th, std::max(r->rect.top, r->rect.bottom) + th);
    }
    STDMETHODIMP_(void) FillEllipse(const D2D1_ELLIPSE* e, ID2D1Brush* b) override
    {
        Step s = step(Op::Oval, e->point.x, e->point.y, e->radiusX, e->radiusY);
        if (brush(s, b))
            now.add(s, e->point.x - std::abs(e->radiusX), e->point.y - std::abs(e->radiusY), e->point.x + std::abs(e->radiusX), e->point.y + std::abs(e->radiusY));
    }
    STDMETHODIMP_(void) DrawEllipse(const D2D1_ELLIPSE* e, ID2D1Brush* b, FLOAT th, ID2D1StrokeStyle* st) override
    {
        Step s = step(Op::Ring, e->point.x, e->point.y, e->radiusX, e->radiusY, th);
        odd |= st != nullptr;
        const float x = std::abs(e->radiusX) + std::abs(th), y = std::abs(e->radiusY) + std::abs(th);
        if (brush(s, b))
            now.add(s, e->point.x - x, e->point.y - y, e->point.x + x, e->point.y + y);
    }
    STDMETHODIMP_(void) DrawLine(D2D1_POINT_2F p, D2D1_POINT_2F q, ID2D1Brush* b, FLOAT th, ID2D1StrokeStyle* st) override
    {
        Step s = step(Op::Line, p.x, p.y, q.x, q.y, th);
        odd |= st != nullptr;
        if (brush(s, b))
            now.add(s, std::min(p.x, q.x) - th, std::min(p.y, q.y) - th, std::max(p.x, q.x) + th, std::max(p.y, q.y) + th);
    }
    // The only shape of its own F5 draws is a diamond (SuDraw::diamond; tests/panel_tape.py watches that): its box says all of it.
    STDMETHODIMP_(void) FillGeometry(ID2D1Geometry* g, ID2D1Brush* b, ID2D1Brush* mask) override
    {
        D2D1_RECT_F r{};
        if (mask || !g || FAILED(g->GetBounds(nullptr, &r))) {
            odd = true;
            return;
        }
        Step s = step(Op::Diamond, r.left, r.top, r.right, r.bottom);
        if (!brush(s, b))
            return;
        s.shape = shape(g);
        now.add(s, r.left, r.top, r.right, r.bottom);
    }
    STDMETHODIMP_(void) DrawBitmap(ID2D1Bitmap* bm, const D2D1_RECT_F* r, FLOAT o, D2D1_BITMAP_INTERPOLATION_MODE m, const D2D1_RECT_F* from) override
    {
        if (!bm || !r || m != D2D1_BITMAP_INTERPOLATION_MODE_LINEAR) {
            odd = true;
            return;
        }
        Step s = step(Op::Picture, r->left, r->top, r->right, r->bottom, from ? from->left : 0, from ? from->top : 0, from ? from->right : 0, from ? from->bottom : 0);
        s.opt = from ? 1 : 0, s.c[0] = o, s.what = keep(bm);
        now.add(s, std::min(r->left, r->right), std::min(r->top, r->bottom), std::max(r->left, r->right), std::max(r->top, r->bottom));
    }
    STDMETHODIMP_(void) DrawText(const WCHAR* s, UINT32 n, IDWriteTextFormat* f, const D2D1_RECT_F* r, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o, DWRITE_MEASURING_MODE m) override
    {
        SuWords* x = f && m == DWRITE_MEASURING_MODE_NATURAL ? lay(s, n, f, r->right - r->left, r->bottom - r->top) : nullptr;
        if (!x) {  // (what Direct2D would refuse too: it says so at the end of the picture)
            odd = true;
            return;
        }
        put_words(x->tl, D2D1::Point2F(r->left, r->top), x->ink, r->right - r->left, r->bottom - r->top, b, o);
    }
    STDMETHODIMP_(void) DrawTextLayout(D2D1_POINT_2F at, IDWriteTextLayout* tl, ID2D1Brush* b, D2D1_DRAW_TEXT_OPTIONS o) override
    {
        DWRITE_OVERHANG_METRICS m{};
        const float w = tl->GetMaxWidth(), h = tl->GetMaxHeight();
        const D2D1_RECT_F in = SUCCEEDED(tl->GetOverhangMetrics(&m)) ? D2D1_RECT_F{-m.left - 2, -m.top - 2, w + m.right + 2, h + m.bottom + 2} : D2D1_RECT_F{-1e6f, -1e6f, 1e6f, 1e6f};
        put_words(tl, at, in, w, h, b, o);
    }
    STDMETHODIMP_(void) PushAxisAlignedClip(const D2D1_RECT_F* r, D2D1_ANTIALIAS_MODE m) override
    {
        odd |= m != D2D1_ANTIALIAS_MODE_ALIASED;
        now.open(step(Op::Clip, r->left, r->top, r->right, r->bottom), r->left, r->top, r->right, r->bottom);
    }
    STDMETHODIMP_(void) PopAxisAlignedClip() override { now.end(); }
    STDMETHODIMP_(void) PushLayer(const D2D1_LAYER_PARAMETERS* p, ID2D1Layer*) override
    {
        const float W = static_cast<float>(now.wide()), H = static_cast<float>(now.high());
        if (!p->geometricMask) {
            Step s = step(Op::Fade);
            s.c[0] = p->opacity;
            if (p->opacityBrush)
                s.paint = keep(p->opacityBrush);
            now.open(s, 0, 0, W, H);
            return;
        }
        ID2D1RoundedRectangleGeometry* g = nullptr;
        D2D1_ROUNDED_RECT r{};
        if (p->opacityBrush || p->opacity != 1.f || FAILED(p->geometricMask->QueryInterface(__uuidof(ID2D1RoundedRectangleGeometry), reinterpret_cast<void**>(&g))) || !g) {
            odd = true;
            now.open(step(Op::Fade), 0, 0, W, H);  // (so that its end finds a beginning)
            return;
        }
        g->GetRoundedRect(&r);
        g->Release();
        Step s = step(Op::Round, r.rect.left, r.rect.top, r.rect.right, r.rect.bottom, r.radiusX, r.radiusY);
        s.shape = shape(p->geometricMask);
        now.open(s, r.rect.left, r.rect.top, r.rect.right, r.rect.bottom);
    }
    STDMETHODIMP_(void) PopLayer() override { now.end(); }
    STDMETHODIMP_(void) SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE m) override { odd |= m != D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE; }  // (every picture's first call; made again in play)
    STDMETHODIMP_(void) Clear(const D2D1_COLOR_F* c) override { odd |= !now.steps.empty() || (c && (c->r != 0 || c->g != 0 || c->b != 0 || c->a != 0)); }  // (a picture begins empty)
    STDMETHODIMP_(void) BeginDraw() override {}
    STDMETHODIMP EndDraw(D2D1_TAG*, D2D1_TAG*) override { return S_OK; }

    // ---- the calls it does not use ----
    STDMETHODIMP QueryInterface(REFIID, void** p) override
    {
        if (p)
            *p = nullptr;
        return E_NOINTERFACE;
    }
    STDMETHODIMP_(ULONG) AddRef() override { return 1; }
    STDMETHODIMP_(ULONG) Release() override { return 1; }
    STDMETHODIMP CreateSharedBitmap(REFIID, void*, const D2D1_BITMAP_PROPERTIES*, ID2D1Bitmap**) override { return unknown(); }
    STDMETHODIMP CreateBitmapBrush(ID2D1Bitmap*, const D2D1_BITMAP_BRUSH_PROPERTIES*, const D2D1_BRUSH_PROPERTIES*, ID2D1BitmapBrush**) override { return unknown(); }
    STDMETHODIMP CreateCompatibleRenderTarget(const D2D1_SIZE_F*, const D2D1_SIZE_U*, const D2D1_PIXEL_FORMAT*, D2D1_COMPATIBLE_RENDER_TARGET_OPTIONS, ID2D1BitmapRenderTarget**) override { return unknown(); }
    STDMETHODIMP CreateMesh(ID2D1Mesh**) override { return unknown(); }
    STDMETHODIMP_(void) DrawRectangle(const D2D1_RECT_F*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) override { odd = true; }
    STDMETHODIMP_(void) DrawGeometry(ID2D1Geometry*, ID2D1Brush*, FLOAT, ID2D1StrokeStyle*) override { odd = true; }
    STDMETHODIMP_(void) FillMesh(ID2D1Mesh*, ID2D1Brush*) override { odd = true; }
    STDMETHODIMP_(void) FillOpacityMask(ID2D1Bitmap*, ID2D1Brush*, D2D1_OPACITY_MASK_CONTENT, const D2D1_RECT_F*, const D2D1_RECT_F*) override { odd = true; }
    STDMETHODIMP_(void) DrawGlyphRun(D2D1_POINT_2F, const DWRITE_GLYPH_RUN*, ID2D1Brush*, DWRITE_MEASURING_MODE) override { odd = true; }
    STDMETHODIMP_(void) SetTransform(const D2D1_MATRIX_3X2_F*) override { odd = true; }
    STDMETHODIMP_(void) GetTransform(D2D1_MATRIX_3X2_F* m) const override { *m = D2D1::IdentityMatrix(); }
    STDMETHODIMP_(void) SetAntialiasMode(D2D1_ANTIALIAS_MODE) override { odd = true; }
    STDMETHODIMP_(D2D1_ANTIALIAS_MODE) GetAntialiasMode() const override { return D2D1_ANTIALIAS_MODE_PER_PRIMITIVE; }
    STDMETHODIMP_(D2D1_TEXT_ANTIALIAS_MODE) GetTextAntialiasMode() const override { return D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE; }
    STDMETHODIMP_(void) SetTextRenderingParams(IDWriteRenderingParams*) override { odd = true; }
    STDMETHODIMP_(void) GetTextRenderingParams(IDWriteRenderingParams** p) const override { *p = nullptr; }
    STDMETHODIMP_(void) SetTags(D2D1_TAG, D2D1_TAG) override {}
    STDMETHODIMP_(void) GetTags(D2D1_TAG*, D2D1_TAG*) const override {}
    STDMETHODIMP Flush(D2D1_TAG*, D2D1_TAG*) override { return unknown(); }
    STDMETHODIMP_(void) SaveDrawingState(ID2D1DrawingStateBlock*) const override { const_cast<SuPaper*>(this)->odd = true; }
    STDMETHODIMP_(void) RestoreDrawingState(ID2D1DrawingStateBlock*) override { odd = true; }
    STDMETHODIMP_(void) SetDpi(FLOAT, FLOAT) override { odd = true; }
    STDMETHODIMP_(void) GetDpi(FLOAT* x, FLOAT* y) const override { *x = *y = 96; }
#ifdef WIDL_EXPLICIT_AGGREGATE_RETURNS  // MinGW's headers (our compile check) say it this way
    D2D1_PIXEL_FORMAT* STDMETHODCALLTYPE GetPixelFormat(D2D1_PIXEL_FORMAT* r) const override { return *r = format(), r; }
    D2D1_SIZE_F* STDMETHODCALLTYPE GetSize(D2D1_SIZE_F* r) const override { return *r = D2D1::SizeF(static_cast<float>(now.wide()), static_cast<float>(now.high())), r; }
    D2D1_SIZE_U* STDMETHODCALLTYPE GetPixelSize(D2D1_SIZE_U* r) const override { return *r = D2D1::SizeU(static_cast<UINT32>(now.wide()), static_cast<UINT32>(now.high())), r; }
#else
    STDMETHODIMP_(D2D1_PIXEL_FORMAT) GetPixelFormat() const override { return format(); }
    STDMETHODIMP_(D2D1_SIZE_F) GetSize() const override { return D2D1::SizeF(static_cast<float>(now.wide()), static_cast<float>(now.high())); }
    STDMETHODIMP_(D2D1_SIZE_U) GetPixelSize() const override { return D2D1::SizeU(static_cast<UINT32>(now.wide()), static_cast<UINT32>(now.high())); }
#endif
    static D2D1_PIXEL_FORMAT format() { return D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED); }
    STDMETHODIMP_(UINT32) GetMaximumBitmapSize() const override { return 16384; }
    STDMETHODIMP_(BOOL) IsSupported(const D2D1_RENDER_TARGET_PROPERTIES*) const override { return FALSE; }
    HRESULT unknown()
    {
        odd = true;
        return E_NOTIMPL;
    }

    // ---- the steps that touch this part, drawn on a real target ----
    void play(ID2D1RenderTarget* rt, const modmee::PicBox& part)
    {
        std::vector<bool> layer;
        if (!ink && FAILED(rt->CreateSolidColorBrush(D2D1::ColorF(1, 1, 1, 1), &ink)))
            return;  // (the target is lost: its EndDraw says so)
        modmee::tape::play(now, part, [&](const Step& s) {
            const float* n = s.n;
            const auto rect = D2D1::RectF(n[0], n[1], n[2], n[3]);
            ID2D1Brush* b = const_cast<ID2D1Brush*>(static_cast<const ID2D1Brush*>(s.paint));
            if (!b) {
                ink->SetColor(D2D1::ColorF(s.c[0], s.c[1], s.c[2], s.c[3]));
                b = ink;
            }
            switch (s.op) {
            case Op::Fill: rt->FillRectangle(rect, b); break;
            case Op::FillRound: rt->FillRoundedRectangle(D2D1::RoundedRect(rect, n[4], n[5]), b); break;
            case Op::Frame: rt->DrawRoundedRectangle(D2D1::RoundedRect(rect, n[4], n[5]), b, n[6]); break;
            case Op::Oval: rt->FillEllipse(D2D1::Ellipse(D2D1::Point2F(n[0], n[1]), n[2], n[3]), b); break;
            case Op::Ring: rt->DrawEllipse(D2D1::Ellipse(D2D1::Point2F(n[0], n[1]), n[2], n[3]), b, n[4]); break;
            case Op::Line: rt->DrawLine(D2D1::Point2F(n[0], n[1]), D2D1::Point2F(n[2], n[3]), b, n[4]); break;
            case Op::Diamond: rt->FillGeometry(shapes[s.shape], b); break;
            case Op::Words:
                rt->DrawTextLayout(D2D1::Point2F(n[0], n[1]), const_cast<IDWriteTextLayout*>(static_cast<const IDWriteTextLayout*>(s.what)), b, static_cast<D2D1_DRAW_TEXT_OPTIONS>(s.opt));
                break;
            case Op::Picture: {
                const auto from = D2D1::RectF(n[4], n[5], n[6], n[7]);
                rt->DrawBitmap(const_cast<ID2D1Bitmap*>(static_cast<const ID2D1Bitmap*>(s.what)), &rect, s.c[0], D2D1_BITMAP_INTERPOLATION_MODE_LINEAR, s.opt ? &from : nullptr);
                break;
            }
            case Op::Clip:
                rt->PushAxisAlignedClip(rect, D2D1_ANTIALIAS_MODE_ALIASED);
                layer.push_back(false);
                break;
            case Op::Round: {
                ID2D1Layer* ly = nullptr;
                rt->CreateLayer(&ly);
                rt->PushLayer(D2D1::LayerParameters(D2D1::InfiniteRect(), shapes[s.shape]), ly);
                su_rel(ly);
                layer.push_back(true);
                break;
            }
            case Op::Fade: {
                ID2D1Layer* ly = nullptr;
                rt->CreateLayer(&ly);
                rt->PushLayer(D2D1::LayerParameters(D2D1::InfiniteRect(), nullptr, D2D1_ANTIALIAS_MODE_PER_PRIMITIVE, D2D1::IdentityMatrix(), s.c[0], s.paint ? b : nullptr), ly);
                su_rel(ly);
                layer.push_back(true);
                break;
            }
            case Op::End:
                if (layer.empty())
                    break;
                if (layer.back())
                    rt->PopLayer();
                else
                    rt->PopAxisAlignedClip();
                layer.pop_back();
                break;
            }
        });
    }
} g_su_paper;
#ifdef __clang__
#pragma clang diagnostic pop
#endif
// ---- today's way, from the steps (panel_tape) ----
void su_owed(const modmee::PicBox* part);  // shopui.inc: what the window still has to get; null: nobody knows
void su_paper_words() { g_su_paper.forget_words(); }
void su_paper_forget()
{
    g_su_paper.known = false;
    su_owed(nullptr);
}
// The picture on the paper goes into the bitmap: what differs from the last one, drawn by the same steps. Failed: the target is lost.
HRESULT su_paper_draw(ID2D1DCRenderTarget* rt, int W, int H)
{
    SuPaper& P = g_su_paper;
    const modmee::PicBox part = P.known ? modmee::tape::differs(P.was, P.now) : modmee::PicBox{0, 0, W, H};
    if (!part.empty()) {
        const RECT rc{part.x0, part.y0, part.x1, part.y1};
        HRESULT hr = rt->BindDC(g_su.mem, &rc);
        if (FAILED(hr))
            return hr;
        rt->BeginDraw();
        rt->SetTransform(D2D1::Matrix3x2F::Translation(static_cast<float>(-part.x0), static_cast<float>(-part.y0)));
        rt->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE);
        rt->Clear(D2D1::ColorF(0, 0, 0, 0));
        P.play(rt, part);
        rt->SetTransform(D2D1::IdentityMatrix());
        hr = rt->EndDraw();
        if (FAILED(hr))
            return hr;
    }
    P.done();
    su_owed(&part);
    return S_OK;
}
ID2D1RenderTarget* su_paper_begin(CcWin& w, int W, int H);     // panel_way.inc: where this picture is drawn
HRESULT su_paper_end(ID2D1RenderTarget* rt, int W, int H);
