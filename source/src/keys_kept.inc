// 0.42.7: a short press of a key counts in F5 also while F5 has to wait for its turn (keys_kept).
//
// F5's copy of the character can only be touched from the game script that made it, so the editor's part of a tick runs only
// when the game lets that script run. For a while after a change of character or after the start that can be 2 to 7 times a
// second (test game of 24 December, with 0.42.6 as well: 57 ticks a second, the open search box was looked after 11 to 44 times
// in 5 s). A key pressed and let go in between was never seen: Ctrl+K, Enter, Esc and the arrows did nothing. The clicks were
// never lost, they wait in a list.
//
// Now the keys wait in a list as well. Every tick looks which ones went down, also the ticks of the other scripts (they touch
// nothing else), and each tick of the editor is told the oldest press it does not know yet: one after the other, in their order.
namespace keys_kept {
constexpr int KEYS[] = {VK_UP, VK_DOWN, VK_LEFT, VK_RIGHT, VK_RETURN, VK_ESCAPE, VK_DELETE, VK_PRIOR, VK_NEXT, VK_HOME,
                        VK_TAB, VK_INSERT, VK_APPS, VK_F2, VK_F3, VK_F6, 'C', 'F', 'K', 'V'};  // as cc_rows_down
constexpr size_t N = std::size(KEYS), MOST = 6;
constexpr double KEEP = 2.0;  // seconds: an older press was meant for something that is long gone from the screen
struct Press {
    size_t key = 0;
    double at = 0;
    bool shift = false;
};
Press g_line[MOST];
size_t g_waiting = 0;
bool g_down[N] = {};   // held when it was looked at last
bool g_shown[N] = {};  // held, as the editor was told in its last tick
bool g_gave = false;
uint32_t g_count = 0;  // presses that would have been lost, for the log
bool letter(int vk) { return vk >= 'A' && vk <= 'Z'; }
bool moves(int vk) { return vk == VK_UP || vk == VK_DOWN || vk == VK_LEFT || vk == VK_RIGHT || vk == VK_PRIOR || vk == VK_NEXT || vk == VK_TAB; }
bool waits(size_t key) { return std::any_of(g_line, g_line + g_waiting, [&](const Press& p) { return p.key == key; }); }
void drop_first() { std::copy(g_line + 1, g_line + g_waiting, g_line), --g_waiting; }
void forget()  // a key held while F5 opens, or while its window comes back to the front, does nothing until it is let go
{
    g_waiting = 0;
    std::fill(std::begin(g_down), std::end(g_down), true);
    std::fill(std::begin(g_shown), std::end(g_shown), true);
}
void look()
{
    const bool ctrl = GetAsyncKeyState(VK_CONTROL) < 0, alt = GetAsyncKeyState(VK_MENU) < 0, shift = GetAsyncKeyState(VK_SHIFT) < 0;
    for (size_t i = 0; i < N; ++i) {
        const int vk = KEYS[i];
        if (vk == g_cfg.editor_vk)  // f5_key_sure and f5_once look after that one, and asking here would take their mark away
            continue;
        const bool down = GetAsyncKeyState(vk) < 0, now = down && !g_down[i];
        g_down[i] = down;
        // a letter alone is typed into a field and comes as text; Alt+Tab is Windows'
        if (!now || (letter(vk) ? !ctrl || alt : vk == VK_TAB && alt))
            continue;
        // twice in one wait: an arrow goes two rows on, but Enter, Esc or Delete pressed again because nothing had happened is one press
        if (g_waiting < MOST && (moves(vk) || !waits(i)))
            g_line[g_waiting++] = {i, g_now, shift};
    }
}
// A tick in which the editor waits for its script.
void note()
{
    if (g_cfg.keys_kept && g_cc.open && cc_front())
        look();
    else
        forget();
}
// The editor's tick, before anything reads a key: what cc_key is told in this tick.
void tell(bool front)
{
    if (std::exchange(g_gave, false))
        g_ccfake.key_until = 0;
    g_cctold.at = -1;
    if (!g_cfg.keys_kept || !g_cc.open || !front) {
        forget();
        return;
    }
    look();
    const bool shift = GetAsyncKeyState(VK_SHIFT) < 0;
    while (g_waiting && ((g_now - g_line[0].at > KEEP && !g_down[g_line[0].key]) || (KEYS[g_line[0].key] == VK_TAB && g_line[0].shift != shift)))
        drop_first();  // (Shift+Tab goes back, Tab goes on: with the other one held by now it would go the wrong way)
    const size_t next = g_waiting ? g_line[0].key : N;
    const bool known = next < N && g_shown[next];  // pressed again: the editor has to see it let go in between
    for (size_t i = 0; i < N; ++i)
        g_shown[i] = g_shown[i] && g_down[i] && !waits(i);
    if (next < N && !known) {
        g_shown[next] = true;
        if (!g_down[next] && (++g_count <= 5 || g_count % 50 == 0))
            logf("creator: key 0x%02x was pressed %.2f s ago while F5 waited for its script - it counts now, %u so far (keys_kept=1, GUESS, not tried in the game yet)",
                 static_cast<unsigned>(KEYS[next]), g_now - g_line[0].at, g_count);
        drop_first();
    }
    for (size_t i = 0; i < N; ++i)
        g_cctold.key[KEYS[i]] = KEYS[i] == g_cfg.editor_vk ? CcTold::Ask : g_shown[i] ? CcTold::Down : CcTold::Up;
    g_cctold.at = g_now;
    // rows_rest.inc looks at the keyboard by itself, a moment later: what counts there is what was told
    if (g_gave = std::any_of(std::begin(g_shown), std::end(g_shown), [](bool b) { return b; }); g_gave)
        g_ccfake.vk = 0, g_ccfake.key_until = g_now + 0.0001;
}
}  // namespace keys_kept
// Ctrl is held with that letter (keys_kept tells of a letter only when it was)
bool cc_ctrl(int vk) { return GetAsyncKeyState(VK_CONTROL) < 0 || (g_cctold.at == g_now && g_cctold.key[vk & 255] == CcTold::Down); }
