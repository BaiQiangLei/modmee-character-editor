// offnote.inc - reports #127 and #129 (0.42.5): something, most often another mod, has changed a part of the game that Modmee
// checks when the game starts. Modmee then stays off and only modmee.log said so: the player presses the key and nothing
// happens. Now the first press in such a session (the editor's key, or the buttons that open it on a controller) puts a note
// over the game: why, and what to try. Once per start of the game, since the key may belong to the other mod.
// Windows draws the note, on a thread of its own. Nothing in the game is asked, called or changed, and the note takes no click
// and no key. GUESS: how it looks over the game. The words and when it comes: tests/off_note.py.
// modmee.ini off_note=0: as in 0.42.4, the press does nothing.
namespace offnote {
struct Words {
    const wchar_t* title;
    const wchar_t* text;
};
// what is in the way decides what can help (pool_hint says the same in modmee.log)
const Words& words()
{
    static const Words front{
        L"Modmee did not start",
        L"Another mod has changed a part of the game that Modmee needs, so Modmee stays off and its keys do nothing.\n\n"
        L"You can try this: close the game and open modmee.ini in the plugins folder. Set lock_leave_front=1 there (add the line if "
        L"it is missing), save the file and start the game again. One player has both mods running this way.\n\n"
        L"This note goes away by itself and does not come again until the next start."};
    static const Words changed{
        L"Modmee did not start",
        L"A part of the game that Modmee needs is not the way Modmee knows it, so Modmee stays off and its keys do nothing. The "
        L"runner or another mod has changed it.\n\n"
        L"Update the runner, VISE and Modmee. If that does not help, start the game once without other mods: that shows which one "
        L"it is.\n\n"
        L"This note goes away by itself and does not come again until the next start."};
    static const Words unread{
        L"Modmee did not start",
        L"Modmee cannot read a part of the game that it needs, so it stays off and its keys do nothing.\n\n"
        L"Update the runner, VISE and Modmee. If that does not help, please send us modmee.log from the plugins folder.\n\n"
        L"This note goes away by itself and does not come again until the next start."};
    return g_leave_found ? front : strstr(pool_note(), "mismatch") ? changed : unread;
}

constexpr ULONGLONG SHOWN_MS = 25000;
const Words* g_words = nullptr;  // set before the thread starts, not changed while it runs
HANDLE g_thread = nullptr;
std::atomic<bool> g_quit{false};
bool g_said = false;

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

void show()
{
    using DpiCtx = HANDLE(WINAPI*)(HANDLE);  // real pixels, as the editor's own window (cc_ui_thread)
    if (const auto set_dpi = reinterpret_cast<DpiCtx>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "SetThreadDpiAwarenessContext")))
        set_dpi(reinterpret_cast<HANDLE>(static_cast<intptr_t>(-4)));
    std::pair<HWND, long> game{nullptr, 0};
    EnumWindows(&cc_enum, reinterpret_cast<LPARAM>(&game));
    RECT g{};
    if (!game.first || !GetWindowRect(game.first, &g))
        return;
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
    wc.lpfnWndProc = &proc;  // ours: the window is gone before this DLL is swapped (stop)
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
        for (const ULONGLONG from = GetTickCount64(); !g_quit.load() && GetTickCount64() - from < SHOWN_MS;) {
            if (const bool front = game_in_front(); front != seen)  // never over another program
                ShowWindow(wnd, (seen = front) ? SW_SHOWNOACTIVATE : SW_HIDE);
            MSG msg;
            while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE))
                DispatchMessageW(&msg);
            MsgWaitForMultipleObjects(0, nullptr, FALSE, 100, QS_ALLINPUT);
        }
        DestroyWindow(wnd);
    }
    UnregisterClassW(cls, hi);
    DeleteObject(g_look.title);
    DeleteObject(g_look.text);
}

DWORD WINAPI run(LPVOID)
{
    steady_thread("the note why Modmee is off", [] { show(); });
    return 0;
}

// Every tick of a session in which Modmee stays off because of the check at the start.
void tick()
{
    if (g_said || !g_cfg.off_note)
        return;
    const bool front = cc_front(), key = cc_key(g_cfg.editor_vk, g_story_key, false), pad = cc_pad_tick(front).toggle;
    if (!front || !(key || pad))
        return;
    g_said = true;
    g_words = &words();
    g_quit.store(false);
    g_thread = CreateThread(nullptr, 0, &run, nullptr, 0, nullptr);
    logf("the editor's key was pressed while Modmee is off (%s): a note on the screen says why (modmee.ini off_note=0: none)", pool_note());
}

void stop()  // before this DLL goes: the thread runs code of it
{
    if (!g_thread)
        return;
    g_quit.store(true);
    WaitForSingleObject(g_thread, INFINITE);
    CloseHandle(g_thread);
    g_thread = nullptr;
}
}  // namespace offnote
