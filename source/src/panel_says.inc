// panel_says.inc (0.42.7) - F5 is open and holds the game's controls, and the player sees nothing. Until 0.42.6 that could go on for
// as long as the player waited, and modmee.log did not say why: the window could not be made, another window of the game's program
// was in front, the game's window was too small, Windows did not take the picture. Now the log names the reason, a note over the
// game says it (offnote.inc: the plain kind of window that is seen on Linux, too), and F5 gives the controls back by itself. The
// clocks: core/panel_seen.hpp. GUESS: no player's log shows one of these cases; they are read from the code.
// modmee.ini panel_says=0: as in 0.42.6. plain_on_wine: at the end of this file.
namespace offnote {
bool say(const std::wstring& title, const std::wstring& text);  // offnote.inc
void gone();
}
void cc_force_close(const char* why);  // below in creator.inc
namespace panel_says {
using modmee::panel::SeenGuard;
using modmee::panel::Unseen;

constexpr uint32_t CLOSES = 0x100, STAYS = 0x200;
std::atomic<uint32_t> g_order{0};              // from the window's thread to the game's: Unseen, and with it whether F5 closes now or stays open
std::atomic<int> g_wide{0}, g_high{0};         // of the window that is too small

// The window's thread has nothing it could show anything in.
bool none(const char* what, unsigned long error)
{
    if (!g_cfg.panel_says)
        return false;
    logf("F5: Windows did not make %s (error %lu), so F5 cannot be seen", what, error);
    return true;
}

// Why nothing of F5 is over the game's window although it is open. fg: the window in front.
Unseen covered(bool hidden, HWND game, HWND fg)
{
    DWORD pid = 0;
    if (hidden || !fg || !GetWindowThreadProcessId(fg, &pid) || pid != GetCurrentProcessId())
        return Unseen::Away;
    return game ? Unseen::OtherWindow : Unseen::NoGame;
}

void put_down(Unseen why, HWND fg, bool closes)
{
    char more[160]{};
    if (why == Unseen::OtherWindow || why == Unseen::NoGame) {
        char name[64]{};
        RECT r{};
        if (fg) {
            GetClassNameA(fg, name, 63);
            GetClientRect(fg, &r);
        }
        snprintf(more, sizeof more, ": the one in front is \"%s\", %ld x %ld", name, static_cast<long>(r.right), static_cast<long>(r.bottom));
    } else if (why == Unseen::Small)
        snprintf(more, sizeof more, ": it is %d x %d, F5 needs 900 x 500", g_wide.load(), g_high.load());
    const char* const text = why == Unseen::NoGame ? "no window of the game was found"
        : why == Unseen::OtherWindow ? "another window of the game's program is in front of the game"
        : why == Unseen::Small ? "the game's window is too small"
        : why == Unseen::NotDrawn ? "its picture cannot be drawn on this PC"
                                  : "Windows does not take its picture";
    logf("F5 is open and cannot be seen: %s%s%s", text, more, closes ? ". It closes by itself, the game has its controls again" : "");
}

// One step of the window's thread. true: look for the game's window again.
bool step(SeenGuard& guard, bool open, Unseen why, HWND fg = nullptr)
{
    if (!g_cfg.panel_says)
        return false;
    if (open && why == Unseen::Seen)
        offnote::gone();  // F5 is there: what said why it was not would only lie over it now
    const auto what = guard.step(GetTickCount64(), open, why);
    if (what == SeenGuard::LookAgain)
        return true;
    if (what == SeenGuard::Plain && !g_cfg.panel_plain && !g_pp_auto.exchange(true))
        logf("F5: Windows does not take its picture (error %lu): from now on it goes to the screen the plain way (as with panel_plain=1)", GetLastError());
    if (what != SeenGuard::Say && what != SeenGuard::Close)
        return false;
    put_down(why, fg, what == SeenGuard::Close);
    g_order.store(static_cast<uint32_t>(why) | (what == SeenGuard::Close ? CLOSES : 0) | (guard.closes(why) ? 0 : STAYS));
    return false;
}

std::wstring words(Unseen why, bool stays)
{
    const std::wstring end = stays ? L"\n\nUntil then F5 stays open and holds the game's controls."
                                   : L"\n\nF5 closes by itself in a moment, so that the game has its controls again. modmee.log in the plugins folder says more.";
    const std::wstring then = stays ? L" and click on the game." : L", click on the game and press the key again.";
    if (why == Unseen::OtherWindow)
        return L"F5 shows only over the game itself, and another window of the game's program is in front of it now.\n\n"
               L"Close that window (it can belong to another mod or to the runner)" + then + end;
    if (why == Unseen::Small)
        return L"The game's window is " + std::to_wstring(g_wide.load()) + L" x " + std::to_wstring(g_high.load()) +
               L". F5 needs at least 900 x 500.\n\nMake the window larger or play in full screen" + then + end;
    return L"Windows cannot show F5's picture on this PC.\n\n"
           L"You can try this: update the driver of the graphics card and start the game again. If that does not help, please send us "
           L"modmee.log." + end;
}

void tick(bool open)  // the game's thread
{
    const uint32_t order = g_order.exchange(0);
    if (!order || !open)
        return;
    const auto why = static_cast<Unseen>(order & 0xFF);
    if (why != Unseen::NoGame)  // (a note needs the game's window, too)
        offnote::say(L"F5 is open and cannot be seen", words(why, order & STAYS));
    if (order & CLOSES) {
        cc_force_close("it could not be seen");
        if (why != Unseen::NoGame)
            g_cc_later_note.clear();  // (the note over the game has said it)
    }
}

void closed()  // F5 gave up on its window: the reason used to wait inside F5, where nobody could read it
{
    if (g_cfg.panel_says)
        offnote::say(L"F5 closed by itself", L"Its window could not be kept open. The game has its controls again.\n\nPress the key to try it once "
                                             L"more. If it keeps happening, please send us modmee.log from the plugins folder.");
}

// Every tick in which the game does not say who is played. The key opens nothing then, for as long as that lasts: up to five minutes
// in players' logs.
void nobody(bool pressed)
{
    static double since = 0, last = -10, again = -1000;
    if (g_now - last > 1.0)
        since = g_now;
    last = g_now;
    if (!pressed || !g_cfg.panel_says || g_now - since < 3 || g_now < again)
        return;
    again = g_now + 60;
    logf("F5 does not open: the game has not said for %.0f s that Lucia or Jason is played (a mission with somebody else, a cutscene, or a "
         "trainer changed the character)", g_now - since);
    offnote::say(L"F5 has to wait",
                 L"Modmee works on Lucia and Jason, and right now the game does not say that you are playing one of them. That can happen "
                 L"in a mission or a cutscene, or when a trainer has changed your character.\n\n"
                 L"Go back to Lucia or Jason and press the key again.");
}

// plain_on_wine (#30). On some Linux machines F5's picture is taken without an error and never seen, on others F5 is as it should
// be. The plain way of 0.25.4 (panel_plain=1) uses the kind of window that is seen on the first ones, too. Whoever opens F5, sees
// nothing, closes it and presses the key again gets the plain way then. The way F5 was really used stays: the plain one as
// panel_plain=1, the usual one as plain_on_wine=0. GUESS: nobody has tried it on Linux yet. Never on Windows. 0: only the line in
// modmee.log, as in 0.42.6.
modmee::panel::UnusedGuard g_unused;

// Only somebody who sees F5 clicks on its rows, pages, kinds and buttons, or moves through the rows: the arrows, PgUp, PgDn and Home, on
// a controller the D-pad, LB and RB. Nothing else counts. Who sees nothing wants to walk, to aim and to get out again: that is the
// letters (F5 hears each of them as typed, a held W 30 times a second), the sticks, A, Esc, B, and a mouse that is moved with its button
// held (dozens of events a second: the view turns, a slider goes along).
bool picks(int type)
{
    switch (type) {
    case editor_input::Press: case editor_input::Select: case editor_input::Tab: case editor_input::Category: case editor_input::Chip:
    case editor_input::Character: case editor_input::Camera: case editor_input::Favorite: return true;
    default: return false;
    }
}
int moves(bool here, uint32_t pad)  // here: F5 is open and the game is in front; pad: which of those buttons are down
{
    static constexpr int KEYS[] = {VK_UP, VK_DOWN, VK_LEFT, VK_RIGHT, VK_PRIOR, VK_NEXT, VK_HOME};
    static modmee::panel::NewPresses presses;
    uint32_t down = pad, bit = 1u << 16;  // (the controller's buttons are the lower half)
    for (const int vk : KEYS) {
        if (here && vk != g_cfg.editor_vk && GetAsyncKeyState(vk) < 0)
            down |= bit;
        bit <<= 1;
    }
    return presses.step(here, down);
}

void wine(bool open, bool front, int picked, uint32_t pad)
{
    using modmee::panel::UnusedGuard;
    static const bool there = pp_wine() != nullptr;
    if (!there || !g_cfg.plain_on_wine || g_cfg.panel_plain || g_cfg.panel_float)
        return;
    const auto what = g_unused.step(GetTickCount64(), open, picked + moves(open && front, pad));
    if (what == UnusedGuard::Plain && !g_pp_auto.exchange(true)) {
        logf("F5 was closed soon, hardly used, and opened again, on Linux: perhaps it cannot be seen. It is shown the plain way now (#30; "
             "modmee.ini plain_on_wine=0: never)");
        g_cc_note += g_cc_note.empty() ? "" : " ";
        g_cc_note += "F5 is drawn the plain way now, for Linux. Was it fine before? Set panel_plain=0 and plain_on_wine=0 in modmee.ini.";
    }
    if (what != UnusedGuard::Proven)
        return;
    if (g_pp_auto.load()) {
        logf("F5 is used the plain way: it stays like that (modmee.ini panel_plain=1)");
        ini_set("panel_plain", "1");
    } else {
        logf("F5 is used on Linux, so it can be seen: it never goes the plain way by itself from now on (modmee.ini plain_on_wine=0)");
        ini_set("plain_on_wine", "0");
    }
}
}  // namespace panel_says
