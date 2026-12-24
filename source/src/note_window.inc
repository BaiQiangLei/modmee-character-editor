// note_window.inc - the note over the game for the times when Modmee stays off: another mod is in the way (offnote.inc) or VISE
// itself is (loader.cpp). Windows draws it, in a window of its own on the caller's thread. Nothing in the game is asked, called or
// changed, and the note takes no click and no key. Tests: tests/off_note.py and tests/vise_note.py.
namespace note_window {
struct Words {
    const wchar_t* title;
    const wchar_t* text;
};
constexpr ULONGLONG SHOWN_MS = 25000;
const Words* g_words = nullptr;  // of the note that is shown now

struct Look {
    HFONT title, text;
    int edge;
} g_look{};

int draw(HDC dc, RECT in, bool measure)  // the note inside `in`; gives back the bottom of the last line
{
    InflateRect(&in, -g_look.edge, -g_look.edge);
    SetBkMode(dc, TRANSPARENT);
    const HGDIOBJ was = SelectObject(dc, g_look.title);
    const UINT how = DT_WORDBREAK | DT_NOPREFIX | (measure ? DT_CALCRECT : 0);
    RECT r = in;
    SetTextColor(dc, RGB(255, 255, 255));
    in.top += DrawTextW(dc, g_words->title, -1, &r, how) + g_look.edge / 2;
    SelectObject(dc, g_look.text);
    r = in;
    SetTextColor(dc, RGB(214, 218, 226));
    in.top += DrawTextW(dc, g_words->text, -1, &r, how);
    SelectObject(dc, was);
    return in.top + g_look.edge;
}

LRESULT CALLBACK proc(HWND h, UINT m, WPARAM wp, LPARAM lp)
{
    if (m != WM_PAINT)
        return DefWindowProcW(h, m, wp, lp);
    PAINTSTRUCT ps{};
    RECT r{};
    GetClientRect(h, &r);
    const HDC dc = BeginPaint(h, &ps);
    const HBRUSH back = CreateSolidBrush(RGB(20, 22, 28)), line = CreateSolidBrush(RGB(92, 100, 118));
    FillRect(dc, &r, back);
    FrameRect(dc, &r, line);
    draw(dc, r, false);
    DeleteObject(back);
    DeleteObject(line);
    EndPaint(h, &ps);
    return 0;
}

bool game_in_front()
{
    DWORD pid = 0;
    const HWND wnd = GetForegroundWindow();
    return wnd && GetWindowThreadProcessId(wnd, &pid) && pid == GetCurrentProcessId();
}

// Puts the note over the game's window until its time is over or `quit` is set. away_counts: the time in which another program is
// in front counts too (the note is hidden then).
void show(HWND game, const Words& words, const std::atomic<bool>& quit, bool away_counts)
{
    using DpiCtx = HANDLE(WINAPI*)(HANDLE);  // real pixels, as the editor's own window (cc_ui_thread)
    if (const auto set_dpi = reinterpret_cast<DpiCtx>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "SetThreadDpiAwarenessContext")))
        set_dpi(reinterpret_cast<HANDLE>(static_cast<intptr_t>(-4)));
    RECT g{};
    if (!game || !GetWindowRect(game, &g))
        return;
    g_words = &words;
    const int wide = g.right - g.left, high = g.bottom - g.top, size = std::clamp(high / 48, 15, 44);
    const auto font = [](int px, int weight) {
        return CreateFontW(-px, 0, 0, 0, weight, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                           DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    };
    g_look = {font(size * 5 / 4, FW_SEMIBOLD), font(size, FW_NORMAL), size};
    wchar_t cls[64];
    swprintf(cls, 64, L"ModmeeNote_%lu_%lu", GetCurrentProcessId(), GetTickCount());
    HINSTANCE hi = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCWSTR>(&proc), &hi);
    WNDCLASSW wc{};
    wc.lpfnWndProc = &proc;  // ours: the window is gone before the file with this code is
    wc.hInstance = hi;
    wc.lpszClassName = cls;
    HWND wnd = nullptr;
    if (RegisterClassW(&wc)) {
        RECT box{0, 0, std::min(wide * 9 / 10, size * 36), high};
        if (const HDC dc = GetDC(nullptr)) {
            box.bottom = draw(dc, box, true);
            ReleaseDC(nullptr, dc);
        }
        wnd = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, cls, L"Modmee", WS_POPUP,
                              g.left + (wide - box.right) / 2, g.top + high / 10, box.right, box.bottom, nullptr, nullptr, hi, nullptr);
    }
    if (wnd) {
        SetLayeredWindowAttributes(wnd, 0, 242, LWA_ALPHA);
        bool seen = false;
        ULONGLONG rest = SHOWN_MS, last = GetTickCount64();
        while (!quit.load() && rest) {
            if (const bool front = game_in_front(); front != seen)  // never over another program
                ShowWindow(wnd, (seen = front) ? SW_SHOWNOACTIVATE : SW_HIDE);
            MSG msg;
            while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE))
                DispatchMessageW(&msg);
            MsgWaitForMultipleObjects(0, nullptr, FALSE, 100, QS_ALLINPUT);
            const ULONGLONG now = GetTickCount64();
            if (seen || away_counts)
                rest -= std::min(rest, now - last);
            last = now;
        }
        DestroyWindow(wnd);
    }
    UnregisterClassW(cls, hi);
    DeleteObject(g_look.title);
    DeleteObject(g_look.text);
}
}  // namespace note_window
