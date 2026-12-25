// ------------------------------------------------------------------------------------------------
// clock_still.inc - time stands still while F5 is open (0.42.8; modmee.ini f5_stops_time, F5 > Settings > Menu). Asked for in
// issue #144. Included by creator.inc right after SuSet, a line of its Settings page. Not tried in the game yet.
//
// The game has a command that stops its clock and one that says whether it stands. The light goes with it: in every frame the game
// works the sun out from the clock's hours, minutes and seconds. Read in the game's code, not seen in the game:
//   - what passes while the clock stands is not caught up on: it runs on from where it stood
//   - whether it stands is in no saved game
//   - the game notes which of its scripts stopped the clock, and lets it run when that script ends: a clock that Modmee has stopped
//     does not stand for good, not even when Modmee is never called again
//   - the command writes that note without asking whether a script runs at all, and another mod's game closed on that. Asked first here
// So the clock stands because of what is so now, not because of how F5 was opened, and it runs as soon as one of those things is no
// longer so. How F5 was closed plays no part in it: a key, a click, a loading screen, a death or an error all come out the same.
// There is one clock for everybody: one that stood before is left alone, and so is one that somebody else lets run while F5 is open.
// Not to be told apart: somebody else who stops it while it stands for F5 already. It runs again then when F5 closes.
// ------------------------------------------------------------------------------------------------
constexpr int SU_TIME = 11;
namespace clock_still {
constexpr uint64_t PAUSE_CLOCK = 0x6D40C881B2E5A6F3ULL;      // CLOCK::PAUSE_CLOCK (b)
constexpr uint64_t IS_CLOCK_PAUSED = 0xE140157F368C1995ULL;  // CLOCK::_IS_CLOCK_PAUSED () -> b
constexpr uint64_t CLOCK_HOURS = 0x3D4E6E6637D30DF7ULL, CLOCK_MINUTES = 0x47DC2440B1E9DDCEULL;  // () -> i, for the log
constexpr uint64_t LOADING_SCREEN = 0x6F9A64F38E2B40A7ULL, FADED_OUT = 0x20D007B80AB8D37FULL, FADING_OUT = 0x184772FFFD0C6410ULL;  // as in_load
constexpr uint64_t CUTSCENE = 0x5729033625EDA6F2ULL;         // CUTSCENE::_IS_CUTSCENE_PLAYING () -> b
constexpr uint64_t SAVING = 0xF5B05E48C919637EULL, SAVE_WAITS = 0x0F62045B14D3B3B1ULL;  // as bodyswap.inc
constexpr uint64_t DEAD = 0x18AFB44582A4E077ULL;             // ENTITY::IS_ENTITY_DEAD (Ent) -> b
const Site S_THIS_SCRIPT{0x00A54D90, {0x56, 0x48, 0x83, 0xec, 0x30, 0x48, 0x8d, 0x74, 0x24, 0x2c, 0x48, 0x89, 0xf1, 0xe8, 0xde, 0xd0}};  // what the game keeps for the script that runs now
const Site S_MISSION_SET{0x03E95DE0, {0x38, 0x0d, 0x52, 0xb0, 0xfa, 0x05, 0x74, 0x06, 0x88, 0x0d, 0x4a, 0xb0, 0xfa, 0x05, 0xc3}};  // behind MISC::SET_MISSION_FLAG ...
constexpr uintptr_t MISSION = 0x09E40E38;                    // ... and what it writes. No command asks for it
constexpr double STEADY_FOR = 0.5;                           // so long nothing may speak against it before the clock stops

struct Hold {
    std::atomic<bool> on{false};  // the clock stands, and F5 has stopped it (read without the tick's lock by a tick that rests)
    bool hands_off = false;  // somebody else is at the clock, or it does not work: nothing more until F5 is opened again
    bool told = false;       // the log says once per visit why the time goes on
    uint32_t key = 0;        // the script it was stopped from
    uint32_t who = 0;        // the character played then
    double right = -1, open = -1;  // since when nothing speaks against it; since when F5 is open
    int tries = 0;
    std::vector<uint32_t> marks;  // scripts that still have the game's note "stopped the clock", although it runs again
} g;

int ask(uint64_t question)  // 1, 0, or -1 when the game gives no answer
{
    vise::NativeCall nc{};
    return call(question, nc) ? (nc.return_bool() ? 1 : 0) : -1;
}
int mission()  // a mission runs: 1, 0, or -1 in a build of the game where that place is not known
{
    if (!g_base)
        return -1;
    static const bool known = site_ok(S_MISSION_SET);
    uint8_t on = 0;
    return known && safe_read(g_base + MISSION, &on, 1) ? on != 0 : -1;
}
uintptr_t this_script_game()
{
    __try {
        return reinterpret_cast<uintptr_t (*)()>(g_base + S_THIS_SCRIPT.rva)();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}
bool script_known()
{
    if (!g_base)
        return false;
    static const bool known = site_ok(S_THIS_SCRIPT);
    return known;
}
bool pause(bool on)  // false: nothing was asked of the game, or it does not know the command
{
    if (!script_known() || !this_script_game())
        return false;
    vise::NativeCall nc{};
    nc.push_bool(on);
    return call(PAUSE_CLOCK, nc);
}
bool possible() { return script_known() && mission() >= 0 && ask(IS_CLOCK_PAUSED) >= 0; }
std::string now()
{
    vise::NativeCall h{}, m{};
    char b[16];
    snprintf(b, sizeof b, "%02d:%02d", call(CLOCK_HOURS, h) ? h.return_i32() : -1, call(CLOCK_MINUTES, m) ? m.return_i32() : -1);
    return b;
}
// What speaks against a clock that stands (nullptr: nothing). Asked only with the switch on and F5 open, or while the clock stands.
// No answer counts as a yes.
const char* against()
{
    if (!g_cfg.f5_stops_time)
        return "it was switched off";
    if (!g_cc.open)
        return "F5 is closed";
    if (ask(LOADING_SCREEN) || ask(FADED_OUT) || ask(FADING_OUT))
        return "the game loads, or the screen goes black";
    if (ask(CUTSCENE))
        return "a cutscene plays";
    if (const int runs = mission())
        return runs > 0 ? "a mission runs" : "another version of the game, where nobody knows whether a mission runs";
    if (ask(SAVING) || ask(SAVE_WAITS))
        return "the game saves";
    const auto me = real_player_ped();
    if (!me.valid() || cc_q(DEAD, me))
        return "the character is dead or not there";
    if (g.on && g_who_played != g.who)
        return "another character is played";
    return nullptr;
}
void stop()
{
    const int stands = ask(IS_CLOCK_PAUSED);
    if (stands) {
        g.hands_off = true;
        logf("time: %s, so F5 leaves the clock alone", stands > 0 ? "it stands still already, and not because of F5" : "the game does not say whether it stands still");
        return;
    }
    if (!pause(true)) {
        if (++g.tries < 300)
            return;  // (a tick outside every script; the next one comes from one)
        g.hands_off = true;
        logf("time: the clock could not be stopped (%s)", script_known() ? "no script of the game runs here" : "another version of the game");
        return;
    }
    g.key = cur_script_key();
    g.who = g_who_played;
    std::erase(g.marks, g.key);
    if (ask(IS_CLOCK_PAUSED) != 1) {
        pause(false);
        g.hands_off = true;
        logf("time: the game was asked to stop its clock and did not (%s)", now().c_str());
        return;
    }
    g.on = true, g.tries = 0;
    logf("time: stands still at %s while F5 is open (f5_stops_time=1, not tried in the game yet; script %u)", now().c_str(), g.key);
}
void let_go(const char* why)
{
    if (!pause(false)) {
        if (g.tries++ == 300)
            logf("time: it should run again (%s) and no script of the game runs here - tried again in every tick", why);
        return;
    }
    if (const uint32_t here = cur_script_key(); here != g.key) {
        if (g.marks.size() >= 16)
            g.marks.erase(g.marks.begin());
        g.marks.push_back(g.key);
    }
    g.on = false, g.right = -1, g.tries = 0;
    logf("time: runs on from %s (%s%s)", now().c_str(), why, ask(IS_CLOCK_PAUSED) == 1 ? "; the game still says that it stands" : "");
}
// The note on the script that stopped the clock comes off when that script has the tick again, and only while the clock runs: the
// game would let the clock run at the end of that script, also one that a mission has stopped by then.
void unmark()
{
    const auto it = std::find(g.marks.begin(), g.marks.end(), cur_script_key());
    if (it != g.marks.end() && ask(IS_CLOCK_PAUSED) == 0 && pause(false))
        g.marks.erase(it);
}
void tick()
{
    if (!g_cc.open)
        g.hands_off = g.told = false, g.right = g.open = -1;  // every visit by itself
    else if (g.open < 0)
        g.open = g_now;
    if (!g.on) {
        if (!g.marks.empty())
            unmark();
        if (!g_cfg.f5_stops_time || !g_cc.open || g.hands_off) {
            g.right = -1;
            return;
        }
    }
    const char* const why = against();
    if (g.on) {
        if (why)
            let_go(why);
        else if (ask(IS_CLOCK_PAUSED) == 0) {
            g.on = false, g.hands_off = true;
            logf("time: somebody else lets the clock run again at %s, so F5 leaves it alone", now().c_str());
        }
        return;
    }
    if (why) {
        g.right = -1;
        if (!g.told && g_now - g.open > 1.5) {
            g.told = true;
            logf("time: F5 is open and the time goes on: %s", why);
        }
        return;
    }
    if (g.right < 0)
        g.right = g_now, g.tries = 0;
    if (g_now - g.right >= STEADY_FOR)
        stop();
}
// What is above failed itself, or nothing else of Modmee runs now: the clock runs again, and that is all.
void rests(const char* why = "a part of Modmee rests after an error")
{
    if (!g.on)
        return;
    SteadyNote note;
    const auto free = [&] { let_go(why); };
    if (!steady_try(free, note))
        logf("time: letting the clock run was cut off: %s", note.text);
}
void part()
{
    static steady::Part own{"the time while F5 is open", true};
    if (!steady_part(own, [] { tick(); }))
        rests();
}
}  // namespace clock_still

SuSet su_time()
{
    return {"Menu", "Stop time while editing",
            "On: the time of day and its light stand still while the editor is open. Not in missions and cutscenes. The weather goes on.",
            1, {SU_TIME}, {"Off", "On"}};
}
void su_time_press(bool on)
{
    if (on && !clock_still::possible()) {
        g_cc_note = "Time cannot be stopped in this version of the game.";
        logf("creator: setting 'Stop time while editing' stays Off: script %d, mission flag %d, clock %d (-1 or 0: not as in the game version Modmee knows)",
             int(clock_still::script_known()), clock_still::mission(), clock_still::ask(clock_still::IS_CLOCK_PAUSED));
        return;
    }
    lk_write("f5_stops_time", on);
    load_cfg(true);
    if (g_cfg.f5_stops_time != on) {
        g_cc_note = "Could not save the time setting.";
        return;
    }
    if (!on)
        g_cc_note = "Time goes on while the editor is open.";
    else if (clock_still::mission() == 1)
        g_cc_note = "On. During a mission time goes on.";
    else
        g_cc_note = "Time stands still while the editor is open.";
    logf("creator: setting 'Stop time while editing' -> %s", on ? "On" : "Off");
}
