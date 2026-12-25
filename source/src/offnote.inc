// offnote.inc - reports #127 and #129 (0.42.5): something, most often another mod, has changed a part of the game that Modmee
// checks when the game starts. Modmee then stays off and only modmee.log said so: the player presses the key and nothing
// happens. Now the first press in such a session (the editor's key, or the buttons that open it on a controller) puts a note
// over the game: why, and what to try. Once per start of the game, since the key may belong to the other mod.
// Windows draws the note, on a thread of its own. Nothing in the game is asked, called or changed, and the note takes no click
// and no key. GUESS: how it looks over the game. The words and when it comes: tests/off_note.py.
// modmee.ini off_note=0: as in 0.42.4, the press does nothing.
#include "note_window.inc"
namespace offnote {
using note_window::Words;
// what is in the way decides what can help (pool_hint says the same in modmee.log); found = false: the game itself is not there
const Words& words(bool found)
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
    static const Words version{
        L"Modmee did not start",
        L"Nothing Modmee checks in the game is the way it knows it. Most likely this is another version of the game: this Modmee is made "
        L"for version 1.0.2.1. It stays off and its keys do nothing.\n\n"
        L"If your game has another version, look for a newer Modmee. If it is 1.0.2.1, update the runner and VISE, and send us "
        L"modmee.log from the plugins folder if that does not help.\n\n"
        L"This note goes away by itself and does not come again until the next start."};
    static const Words no_game{
        L"Modmee has not found the game",
        L"Modmee is loaded, but it does not find the game it is made for (version 1.0.2.1) in this program. It goes on looking; until "
        L"then its keys do nothing.\n\n"
        L"If your game has another version, look for a newer Modmee. If it is 1.0.2.1, update the runner and VISE, and send us "
        L"modmee.log from the plugins folder if that does not help.\n\n"
        L"This note goes away by itself and does not come again until the next start."};
    return !found ? no_game : g_other_version ? version : g_leave_found ? front : strstr(pool_note(), "mismatch") ? changed : unread;
}

const Words* g_words = nullptr;  // set before the thread starts, not changed while it runs
std::wstring g_title, g_text;    // of say(): the same
HANDLE g_thread = nullptr;
std::atomic<bool> g_quit{false};
bool g_said = false;

void show()
{
    std::pair<HWND, long> game{nullptr, 0};
    EnumWindows(&cc_enum, reinterpret_cast<LPARAM>(&game));
    note_window::show(game.first, *g_words, g_quit, true);
}

DWORD WINAPI run(LPVOID)
{
    steady_thread("the note why Modmee is off", [] { show(); });
    return 0;
}

// Another reason to tell the player something outside of F5 (panel_says.inc). One note at a time; false: one is on the screen.
bool say(const std::wstring& title, const std::wstring& text)
{
    if (g_thread) {
        if (WaitForSingleObject(g_thread, 0) == WAIT_TIMEOUT)
            return false;
        CloseHandle(g_thread);
    }
    g_title = title, g_text = text;
    static Words own;
    own = {g_title.c_str(), g_text.c_str()};
    g_words = &own;
    g_quit.store(false);
    g_thread = CreateThread(nullptr, 0, &run, nullptr, 0, nullptr);
    return g_thread != nullptr;
}
// What the note said is over: it goes now and not after its 25 seconds. From any thread.
void gone() { g_quit.store(true); }

// Every tick of a session in which Modmee stays off because of the check at the start.
void tick(bool found = true)
{
    if (g_said || !g_cfg.off_note)
        return;
    const bool front = cc_front(), key = cc_key(g_cfg.editor_vk, g_story_key, false), pad = cc_pad_tick(front).toggle;
    if (!front || !(key || pad))
        return;
    g_said = true;
    g_words = &words(found);
    g_quit.store(false);
    g_thread = CreateThread(nullptr, 0, &run, nullptr, 0, nullptr);
    logf("the editor's key was pressed while Modmee is off (%s): a note on the screen says why (modmee.ini off_note=0: none)", pool_note());
}

// Every tick in which the game itself is not found (0.42.7). By the clock of Windows: the mod's own stands still when the host
// says that no time went by.
void no_game()
{
    static const ULONGLONG from = GetTickCount64();
    const ULONGLONG ms = GetTickCount64() - from;
    if (static bool said = false; ms > 30000 && !said) {
        said = true;
        logf("NOT STARTED yet: the game is not found in this program. This Modmee is made for version 1.0.2.1 of the game. Another version "
             "needs a newer Modmee; with 1.0.2.1, update the runner and VISE. It goes on looking");
    }
    if (ms > 25000)
        tick(false);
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
