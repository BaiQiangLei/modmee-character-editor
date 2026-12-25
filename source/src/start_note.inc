// start_note.inc - loader: nobody presses F5 and gets no answer (0.42.7). VISE has started the loader, and then the mod itself
// (modmee_core.dll) does not run: its file is not there, empty, blocked, damaged or of another version, the older version of the
// mod is running, or VISE gives Modmee no turn. The core cannot speak then, and up to 0.42.6 one short line in modmee.log was all.
// Now modmee.log says in plain words what is wrong and what helps, and a note over the game says the same: by itself once when it
// is one of Modmee's own files, and at the editor's key every time. The note is note_window.inc's: Windows draws it, it takes no
// click and no key, and nothing in the game is asked, called or changed. All of it is tested in tests/start_note.py.
// GUESS: that VISE has stopped Modmee is read off the time since its last call, and only the game can show when that is a pause.
// modmee.ini start_note=0: only modmee.log, as in 0.42.6.
namespace start_note {
enum Why : int { RUNS, MISSING, EMPTY, NO_FILE, UNREADABLE, NO_COPY, NO_LOAD, OTHER_VERSION, OLDER_RUNS, OLDER_STAYS, NOT_SAVING, NO_TURN_YET, NO_TURN };
constexpr int LOOKS = 3;                 // a file that is being replaced is away for a moment: only the third look in a row counts
constexpr ULONGLONG SETTLED_MS = 5000;   // the game's window has been in front for so long before a note comes by itself
constexpr ULONGLONG NO_TURN_MS = 10000;  // VISE calls many times a second while the game runs

std::atomic<int> g_why{RUNS};                    // what keeps the core from running (the script thread's word)
std::atomic<unsigned long> g_err{0};             // Windows' number for it
std::atomic<ULONGLONG> g_turn{0}, g_began{0};    // VISE's last call; the loader's start
std::atomic<bool> g_quit{false}, g_away{false};  // the loader goes; the note on the screen is no longer true
std::atomic<int> g_shown{RUNS};                  // what the note on the screen is about
int g_logged = RUNS, g_look_why = RUNS, g_looks = 0;  // modmee.log has it; the same finding so many times in a row
unsigned long g_logged_err = 0, g_look_err = 0;
bool g_script_hook = false;                      // ScriptHook VI calls, not VISE

struct Said {
    const wchar_t* title;
    std::wstring wrong, helps;
};

// Windows' number in plain words. `it` is the file, or what the sentence is about.
void because(unsigned long err, std::wstring& wrong, std::wstring& helps)
{
    const wchar_t* again = L"Close the game and run Modmee's setup again, or copy the whole plugins folder from the ZIP once more.";
    switch (err) {
    case 2: case 3: case 21: case 53: case 67:
        wrong = L"The file was there a moment ago and is gone now.";
        helps = L"Most often a virus scanner took it: look into its history. Then run Modmee's setup again. Please leave your scanner on, and tell us in "
                L"issue 116 what it calls the file.";
        break;
    case 5: case 19: case 65:
        wrong = L"Windows does not let the game use it.";
        helps = L"Look into the history of your virus scanner. If it names nothing, move the game's folder to a place that is yours, such as C:\\Games, "
                L"and not below Program Files, Documents or the Desktop.";
        break;
    case 32: case 33:
        wrong = L"Another program holds it just now.";
        helps = L"Modmee tries again every half minute. If it stays like this, close what copies or looks at the game's folder (a sync or backup "
                L"program, an open setup) and start the game again.";
        break;
    case 39: case 112:
        wrong = L"The drive is full.";
        helps = L"Make some room on the drive of the game (about 100 MB) and start the game again.";
        break;
    case 225: case 226:
        wrong = L"Your virus scanner blocks it.";
        helps = L"Please leave your scanner on. Write us in issue 116 what it calls the file: its history shows the name. A newer Modmee may "
                L"already be free of it.";
        break;
    case 577: case 1260: case 4551:
        wrong = L"A rule of Windows blocks programs that it does not know (Smart App Control, or a rule of the PC's owner).";
        helps = L"Modmee cannot change that. Windows Security shows under App and browser control whether Smart App Control is on.";
        break;
    case 126: case 127: case 182:
        wrong = L"A part of Windows that Modmee needs is not there.";
        helps = L"On Windows, install its updates. On Linux, use a newer Proton or Wine: it has to bring d2d1, dwrite, d3d11, dwmapi and winhttp.";
        break;
    case 11: case 13: case 23: case 193: case 1392: case 1393:
        wrong = L"The file is damaged or not whole.";
        helps = again;
        break;
    case 8: case 14: case 1455:
        wrong = L"The PC has no memory left for it.";
        helps = L"Close other programs. If it happens again, let Windows choose the size of its page file.";
        break;
    default:
        wrong = L"Windows refuses it.";
        helps = std::wstring(again) + L" If that does not help, please send us modmee.log.";
    }
    wrong += L" (Error " + std::to_wstring(err) + L")";
}

Said words(int why, unsigned long err)
{
    const std::wstring dll = g_core_src.filename().wstring(), dir = g_core_dir.filename().wstring() + L"\\" + dll, asi = g_base + L".asi";
    const std::wstring off = L" So Modmee is off and F5 does nothing.", caller = g_script_hook ? L"ScriptHook VI" : L"VISE";
    const wchar_t* copy = L"Close the game and run Modmee's setup again, or copy the whole plugins folder from the ZIP once more.";
    Said s{L"Modmee did not start", L"", L""};
    std::wstring wrong, helps;
    switch (why) {
    case MISSING:
        s.wrong = L"Its main file is missing: " + dir + L" in the plugins folder." + off;
        s.helps = std::wstring(L"Either not every file was copied, or a virus scanner took it. ") + copy + L" If the file is gone again after that, look into the history of your virus "
                  L"scanner, and please tell us in issue 116 what it calls the file.";
        break;
    case EMPTY:
        s.wrong = L"Its main file is empty: " + dir + L" in the plugins folder has 0 bytes." + off;
        s.helps = std::wstring(L"The drive was full, or the copying was cut short. Make room on the drive. ") + copy;
        break;
    case NO_FILE:
        s.wrong = dir + L" in the plugins folder is a folder and not a file." + off;
        s.helps = std::wstring(L"Delete that folder. ") + copy;
        break;
    case UNREADABLE:
        because(err, wrong, helps);
        s.wrong = L"Its main file " + dir + L" cannot be read. " + wrong + off;
        s.helps = helps;
        break;
    case NO_COPY:
        because(err, wrong, helps);
        s.wrong = L"It cannot make the working copy of " + dir + L" that it runs from. " + wrong + off;
        s.helps = helps;
        break;
    case NO_LOAD:
        because(err, wrong, helps);
        s.wrong = L"Windows did not load its main file " + dir + L". " + wrong + off;
        s.helps = helps;
        break;
    case OTHER_VERSION:
        s.wrong = asi + L" and " + dir + L" are not of the same version." + off;
        s.helps = copy;
        break;
    case OLDER_RUNS:
        s.wrong = L"The older version of this mod is running as well (lucia_mandy.asi), and two at once would do everything twice. So this one is off.";
        s.helps = L"The older one is switched off now. Close the game and start it once more.";
        break;
    case OLDER_STAYS:
        s.wrong = L"The older version of this mod is running as well (lucia_mandy.asi), and two at once would do everything twice. So this one is off.";
        s.helps = L"Close the game, delete lucia_mandy.asi in the plugins folder and start the game again.";
        break;
    case NOT_SAVING:
        because(err, wrong, helps);
        s.title = L"Modmee runs, but it cannot save anything";
        s.wrong = L"It cannot write into the plugins folder. " + wrong + L" F5 works. Characters, outfits and settings that you make now are gone when the "
                  L"game closes.";
        s.helps = err == 39 || err == 112 ? L"Make some room on the drive of the game (about 100 MB) and start the game again."
                                          : L"Close the game and move its folder to a place that is yours, such as C:\\Games, and not below Program Files, Documents or the Desktop. If "
                                            L"Windows' protection against ransomware is on, it keeps the game out of such folders.";
        break;
    case NO_TURN_YET:
        s.title = L"Modmee is waiting for its turn";
        s.wrong = caller + L" has loaded Modmee and has not called it yet.";
        s.helps = L"Is the game still loading? Then wait until you can walk, and press F5 again. If you can walk already, " + caller +
                  (g_script_hook ? L" does not work in this game: update it and the runner."
                                 : L" does not work in this game: press F4. If its menu does not open either, update VISE and the runner.");
        break;
    case NO_TURN:
        s.title = L"Modmee gets no turn any more";
        s.wrong = caller + L" has stopped calling Modmee, so F5 does nothing.";
        s.helps = L"Is the game paused, or does it load? Then go on playing and press F5 again. Else " + caller + L" has stopped Modmee after an error, for the "
                  L"rest of this session: start the game again. If it comes back, please send us modmee.log from the plugins folder" +
                  (g_script_hook ? L"." : L" and vise.log.");
        break;
    default:
        break;
    }
    if (g_log_elsewhere.load())
        s.helps += L" (modmee.log is in %TEMP% this time.)";
    return s;
}

std::string plain(const std::wstring& w)  // for modmee.log
{
    std::string s;
    for (const wchar_t c : w)
        s += c >= ' ' && c <= '~' ? static_cast<char>(c) : '?';
    return s;
}

// The script thread: the core does not run, and why. Each reason is one line in modmee.log, not one for every try.
void stop(int why, unsigned long err = 0)
{
    g_err.store(err);
    g_why.store(why);
    if (g_logged == why && g_logged_err == err)
        return;
    g_logged = why, g_logged_err = err;
    const Said s = words(why, err);
    logf("%s: %s %s", why == NOT_SAVING ? "NOTHING IS SAVED" : "NOT STARTED", plain(s.wrong).c_str(), plain(s.helps).c_str());
}
bool third(int why, unsigned long err) { return why == g_look_why && err == g_look_err && g_looks + 1 >= LOOKS; }  // is this one it
bool found(int why, unsigned long err = 0)  // one look, or one try to load it
{
    g_looks = why == g_look_why && err == g_look_err ? g_looks + 1 : 1;
    g_look_why = why, g_look_err = err;
    if (g_looks >= LOOKS && !g_core)
        stop(why, err);
    return false;
}
void runs()  // the core is there
{
    if (g_why.exchange(RUNS) != RUNS)
        g_away.store(true);
    g_logged = g_look_why = RUNS;
}
void turn(ULONGLONG now)  // every call of VISE
{
    g_turn.store(now);
    if (const int shown = g_shown.load(); shown == NO_TURN || shown == NO_TURN_YET)
        g_away.store(true);
}

// No working copy could be made: the drive is full, or the game may not write there. Then the core runs from its own file, which
// only means that it cannot be replaced while the game runs. Never when a scanner refused the copy (225, 226).
bool in_place(const char* key, unsigned long err)
{
    char v[24] = {};
    return !g_core && third(NO_COPY, err) && err != 225 && err != 226 && (!ini_line(key, v) || ini_on(v));
}
// editor_key= as the core reads it (plugin.cpp editor_key_parse; tests/start_note.py asks both the same). What is no key for the
// editor there is F5 here.
int editor_key()
{
    char v[24] = {};
    if (!ini_line(" editor_key = %23[^\r\n]", v))
        return 0x74;
    std::string u;
    for (const char c : std::string(v))
        if (c != ' ' && c != '\t' && c != '_' && c != '-')
            u += static_cast<char>(toupper(static_cast<unsigned char>(c)));
        else if (c == '-' && u.empty())
            return 0x74;
    static const struct {
        const char* word;
        int vk;
    } named[] = {{"INSERT", 0x2D}, {"INS", 0x2D}, {"HOME", 0x24}, {"END", 0x23}, {"PAUSE", 0x13}, {"SCROLLLOCK", 0x91}, {"SCROLL", 0x91}};
    for (const auto& n : named)
        if (u == n.word)
            return n.vk;
    const bool fn = u.rfind('F', 0) == 0, hex = u.rfind("0X", 0) == 0;
    const std::string number = u.substr(fn ? 1 : hex ? 2 : 0);
    if (number.empty() || number.size() > 4 || number.find_first_not_of(hex ? "0123456789ABCDEF" : "0123456789") != std::string::npos)
        return 0x74;
    const int n = static_cast<int>(strtol(number.c_str(), nullptr, hex ? 16 : 10)), k = !fn ? n : n >= 1 && n <= 24 ? 0x70 + n - 1 : 0;
    const bool taken = k < 0x07 || k > 0xFE || k == 0x08 || k == 0x09 || k == 0x0D || (k >= 0x10 && k <= 0x12) || k == 0x14 || k == 0x1B || (k >= 0x20 && k <= 0x22) ||
                       (k >= 0x25 && k <= 0x28) || k == 0x2E || (k >= 0x30 && k <= 0x39) || (k >= 0x41 && k <= 0x5C) || (k >= 0x60 && k <= 0x69) ||
                       (k >= 0xA0 && k <= 0xA5) || k == 0xBD || k == 0xBE || k == 0xDE || k == 0x73;
    return taken ? 0x74 : k;
}

int now_why(ULONGLONG now)  // what a press of the key would have to be answered with
{
    const ULONGLONG turned = g_turn.load(), last = std::max(turned, g_began.load());
    if (now > last && now - last >= NO_TURN_MS)  // (VISE may call in this very moment)
        return turned ? NO_TURN : NO_TURN_YET;
    return g_why.load();
}

void put_up(HWND game, int why)
{
    const Said s = words(why, g_err.load());
    const std::wstring text = s.wrong + L"\n\n" + s.helps + L"\n\nThis note goes away by itself.";
    g_away.store(false);
    g_shown.store(why);
    if (now_why(GetTickCount64()) == why)  // (it may have changed in this moment)
        note_window::show(game, {s.title, text.c_str()}, g_away, false);
    g_shown.store(RUNS);
}

DWORD WINAPI run(LPVOID self)
{
    const int key = editor_key();
    bool was = true, by_itself = true;
    HWND game = nullptr;
    ULONGLONG since = 0;
    while (!g_quit.load()) {
        Sleep(50);
        const ULONGLONG now = GetTickCount64();
        const HWND front = vise_note::game_window();
        if (!front || front != game)
            game = front, since = now;
        const int why = front ? now_why(now) : RUNS;
        bool press = false;
        if (why == RUNS || why == NOT_SAVING)
            was = true;  // the mod runs and reads its key itself. Asking here would take Windows' mark "it was pressed" from it (cc_editor_key)
        else {
            const SHORT state = GetAsyncKeyState(key);  // (the last bit: it went down and up again between two looks)
            const bool down = (state & 0x8000) != 0;
            press = !was && (down || (state & 1)), was = down;
        }
        if (why == RUNS || (why == NOT_SAVING && !by_itself))
            continue;
        const bool file = why != NO_TURN && why != NO_TURN_YET;
        if (press)
            logf("the editor's key was pressed while Modmee is off: %s A note on the screen says so (modmee.ini start_note=0: none)",
                 plain(words(why, g_err.load()).wrong).c_str());
        else if (by_itself && file && now - since >= SETTLED_MS)
            logf("a note on the screen says so (modmee.ini start_note=0: none)");
        else
            continue;
        by_itself = by_itself && !file;
        put_up(front, why);
        was = true;  // what was pressed while the note stood there does not call the next one
    }
    FreeLibraryAndExitThread(static_cast<HMODULE>(self), 0);  // the thread held the file its code is in
    return 0;
}

void watch(const char* key)  // once the loader runs
{
    g_quit.store(false);
    g_began.store(GetTickCount64());
    g_turn.store(0);
    if (char v[24] = {}; ini_line(key, v) && !ini_on(v))
        return;
    HMODULE self = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&run), &self))
        return;
    if (const HANDLE thread = CreateThread(nullptr, 0, &run, self, 0, nullptr))
        CloseHandle(thread);
    else
        FreeLibrary(self);
}
void leave()
{
    g_quit.store(true);
    g_away.store(true);
}
}  // namespace start_note
