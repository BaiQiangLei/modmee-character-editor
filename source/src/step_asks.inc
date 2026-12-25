// f5_no_wait (0.43.0): the game does not wait for F5's picture.
//
// F5's own thread hands its pictures to Windows (UpdateLayeredWindow). As long as that takes, Windows answers no other thread's question
// about keys and windows. With F5 open the step asks some fifty of them in every tick, so now and then the first one stood there until
// the picture was handed over, and the game with it ("long ticks: ... F5: the key and the pad"). Asking less often does not help: the
// first question that meets a picture waits, whichever it is.
//
// Now a tick that meets a picture on its way goes on with the answers of the tick before: two ticks in a row at most, never while a key
// is held, and never with answers older than STILL_MS. The one after them asks and waits as before. No press gets lost by that: a key
// that stays down is seen a tick or two later, and one that was pressed and let go meanwhile is told by the mark Windows keeps for it
// ("was pressed since you asked last") and counts in the tick that asks.
// The editor's own key is not looked at in such a tick at all: the F5 window hears a press before Windows notes it (steady::EditorKey),
// so the two must be asked together.
//
// GUESS until it was seen in the game (0 = as in 0.42.9: every question is asked at once). Script thread only.
extern std::atomic<int> g_su_giving;  // shopui.inc: a picture is on its way to Windows right now
namespace step_asks {
constexpr int MOST = 2;             // ticks in a row that go on with old answers
constexpr ULONGLONG STILL_MS = 60;  // GUESS
struct Key {
    SHORT now = 0;        // what Windows said, without the mark
    bool owes = false;    // somebody got that instead of a new answer
    ULONGLONG at = 0;     // when it was said; 0: never
    uint32_t tapped = 0;  // the tick in which a press between two answers counts
};
struct Asked {
    uint32_t tick = 1, held = 0;  // held: the last one that saw a key down
    ULONGLONG at = 0, whole = 0;  // when this tick began, and the last one that asked everything itself
    bool old = false;             // this one goes on with the answers of the tick before
    int in_a_row = 0;
    Key key[256];
    bool front = false;
    ULONGLONG front_at = 0;
    uint32_t ticks = 0;  // that went on with old answers, for the log
} g_asked;
void turn()  // every tick begins with it (plugin.cpp)
{
    Asked& A = g_asked;
    if (!A.old)
        A.in_a_row = 0, A.whole = A.at;
    A.old = false, ++A.tick, A.at = GetTickCount64();
}
bool later()  // true: ask nothing now
{
    Asked& A = g_asked;
    if (!A.old && g_cfg.f5_no_wait && A.in_a_row < MOST && A.tick - A.held > 1 && A.at - A.whole < STILL_MS && g_su_giving.load() > 0)
        A.old = true, ++A.in_a_row, ++A.ticks;
    return A.old;
}
bool still(ULONGLONG at) { return at && GetTickCount64() - at < STILL_MS; }
SHORT ask(int vk)  // GetAsyncKeyState, in any case
{
    Asked& A = g_asked;
    Key& k = A.key[vk & 255];
    SHORT now = GetAsyncKeyState(vk);
    if (std::exchange(k.owes, false) && now == 1)
        k.tapped = A.tick;
    if (k.tapped == A.tick)
        now = static_cast<SHORT>(now | 0x8000);
    if (now < 0)
        A.held = A.tick;
    k.now = static_cast<SHORT>(now & ~1), k.at = GetTickCount64();
    return now;
}
SHORT key(int vk)  // GetAsyncKeyState, or what it said in the tick before
{
    Key& k = g_asked.key[vk & 255];
    if (!later() || !still(k.at))
        return ask(vk);
    k.owes = true;
    return k.now;
}
bool front()  // the window in front is one of the game's
{
    Asked& A = g_asked;
    if (later() && still(A.front_at))
        return A.front;
    DWORD pid = 0;
    const HWND wnd = GetForegroundWindow();
    A.front = wnd && GetWindowThreadProcessId(wnd, &pid) && pid == GetCurrentProcessId();
    A.front_at = GetTickCount64();
    return A.front;
}
}  // namespace step_asks
