// What the step asks Windows about keys and windows goes through source/src/step_asks.inc (f5_no_wait). For a test about something else
// it asks at once here, as with the switch off; tests/step_asks.py, keys_kept.py and editor_key_once.py run the shipped file.
namespace step_asks {
bool later() { return false; }
short ask(int vk) { return static_cast<short>(GetAsyncKeyState(vk)); }
short key(int vk) { return ask(vk); }
#ifdef STEP_ASKS_FRONT
bool front()
{
    DWORD pid = 0;
    const HWND wnd = GetForegroundWindow();
    return wnd && GetWindowThreadProcessId(wnd, &pid) && pid == GetCurrentProcessId();
}
#endif
}  // namespace step_asks
