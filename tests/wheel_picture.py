"""The small portrait of the character switch is renewed after a long cutscene too (modmee.ini wheel_waits=1), and it is asked for
again when the game sends none (wheel_again=1).

Modmee asks the game for a new portrait after a load, a switch and each time F5 closes, and gives up after 32 s. Up to 0.42.6 a
cutscene counted: in players' logs 59 of 109 portraits given up that way ran out of time while a cutscene played, and the old
portrait stayed. Requests right after a cutscene are fine: of 55 that came within 3 s after a long one, 53 brought a new portrait.
In the same logs the game took 53 of 1724 requests and sent nothing within 8 s; good ones took 2 s, the slowest 7. Of the next
requests of the same character that came a minute later or more, 20 of 23 brought the portrait.

The code under test is cut out of orig.inc (namespace hud_portrait) and runs against a made-up game, second by second, so the
same test runs on another tree:

    python3 tests/wheel_picture.py [a tree] [trace]     trace: only what 400 random stories do with both switches at 0, to compare trees
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
orig = (root / "source/src/orig.inc").read_text()
part = orig[orig.index("namespace hud_portrait {"):orig.index("void orig_tick()")]

program = r"""
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <map>
#include <random>
#include <string>
#include <utility>
#include <vector>
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0x072b3ff4;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item& o) const { return h == o.h && v == o.v; } };
namespace vise {
struct NativeHandle { uint64_t v = 0; bool valid() const { return v != 0; } };
struct NativeCall {
    std::vector<uint64_t> a; uint64_t r = 0;
    void push_u32(uint32_t x) { a.push_back(x); }
    void push_handle(NativeHandle x) { a.push_back(x.v); }
    uint64_t return_u64() const { return r; }
    bool return_bool() const { return r != 0; }
};
}
// ---- what the rest of Modmee says -------------------------------------------------------------------------------------
double g_now = 100;
struct { bool open = false; } g_cc;
struct { bool on = false; } g_subj, g_pe;
bool g_bs_on = false, g_load_screen = false;
uint32_t g_who_played = 0, g_cc_who = 0, g_load_over_gen = 1;
bool g_game_cut = false, g_story_manual = false, g_story_editor_hide = false;
bool g_own_back_real = false, g_ol_back_real = false, g_ol_kick_real = false, g_ol_backing_real = false;
int g_gt_pend = -1;
struct { int st = 0; } g_wd_keep;
uint32_t g_pending = 0xffffffff;
struct { bool wheel_waits = true, wheel_again = true; } g_cfg;
// ---- the made-up game ----------------------------------------------------------------------------------------------------
struct {
    bool played = true, saving = false, switching = false, actor_other = false, allowed = true, studio = true, answers = true, takes = true;
    uintptr_t actor = 0x1000;
    std::vector<Item> worn{{1, 1}, {2, 0}};
    uint64_t texture = 0x70000;
    double arrives = 0, takes_long = 0.6;
    int natives = 0, asked = 0, shots = 0, silent = 0;   // silent: so many requests get no answer
} game;
double began = 100;
void say(const char* what, const char* text) { printf("%.2f %s %s\n", g_now - began, what, text); }
void logf(const char* f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); say("log", b); }
bool coll_valid(uint32_t c) { return (c & 0xFFFF) != 0xFFFF; }
bool who_fresh() { ++game.asked; return game.played; }
uint32_t gt_who_of(uintptr_t) { return game.actor_other ? 0 : g_who_played; }
bool story_saving() { return game.saving; }
bool bs_game_switching() { return game.switching; }
uintptr_t real_player_ptr() { return game.actor; }
vise::NativeHandle real_player_ped() { return {game.actor}; }
bool exists(vise::NativeHandle h) { return h.valid(); }
std::vector<Item> capture(vise::NativeHandle) { return game.worn; }
struct CopyAppearance { static bool legal(const std::vector<Item>& v) { return !v.empty(); } };
bool story_ok(uint32_t, const std::vector<Item>&) { return true; }
bool held_now()
{
    return g_game_cut || g_story_manual || g_story_editor_hide || g_gt_pend >= 0 || g_wd_keep.st == 1 || g_own_back_real || g_ol_back_real ||
           g_ol_kick_real || g_ol_backing_real || coll_valid(g_pending) || !game.played || game.actor_other || game.saving || game.switching;
}
bool call(uint64_t f, vise::NativeCall& n)
{
    ++game.natives;
    if (f == 0x85F32F00ECA27047ULL) { n.r = game.texture; return true; }
    if (f == 0xE77C20FCE7C8AA9FULL) { n.r = !game.allowed; return true; }
    if (f == 0xECEBA71714785DB6ULL) { n.r = 1; return true; }
    if (f == 0x45651669594B90BAULL) { n.r = 0xabc; return true; }
    if (f == 0xD63B41849A1396D8ULL) { n.r = game.studio; return true; }
    if (f == 0x07F7AC553636FE1FULL) {
        ++game.shots;
        say("asked", held_now() ? "WHILE HELD BACK" : "for a portrait");
        if (game.answers && game.shots > game.silent) game.arrives = g_now + game.takes_long;
        n.r = game.takes;
        return true;
    }
    say("log", "UNKNOWN NATIVE");
    return false;
}
""" + part + r"""
void run(double seconds, const std::function<void(double)>& story)
{
    for (const double end = g_now + seconds; g_now < end; g_now += 1 / 32.) {
        story(g_now - began);
        if (game.arrives && g_now >= game.arrives) { game.texture += 0x100; game.arrives = 0; }
        hud_portrait::tick();
    }
}
const std::map<std::string, std::function<void(bool)>> HOLDS = {
    {"cutscene", [](bool on) { g_game_cut = on; }},
    {"story_outfit", [](bool on) { g_story_manual = on; }},
    {"story_editor", [](bool on) { g_story_editor_hide = on; }},
    {"game_outfit", [](bool on) { g_gt_pend = on ? 3 : -1; }},
    {"kept_outfit", [](bool on) { g_wd_keep.st = on; }},
    {"own_back", [](bool on) { g_own_back_real = on; }},
    {"look_back", [](bool on) { g_ol_back_real = on; }},
    {"look_kick", [](bool on) { g_ol_kick_real = on; }},
    {"look_backing", [](bool on) { g_ol_backing_real = on; }},
    {"pieces", [](bool on) { g_pending = on ? 0x20001 : 0xffffffff; }},
    {"not_played", [](bool on) { game.played = !on; }},
    {"actor", [](bool on) { game.actor_other = on; }},
    {"save", [](bool on) { game.saving = on; }},
    {"switch", [](bool on) { game.switching = on; }},
};
int main(int, char** v)
{
    const std::string what = v[1], who = v[2];
    g_cfg.wheel_waits = v[3][0] == '1';
    const double length = atof(v[4]);
    g_cfg.wheel_again = v[5][0] == '1';
    g_who_played = g_cc_who = who == "jason" ? PERSCHAR_JASON : PERSCHAR_LUCIA;
    if (HOLDS.count(what)) {                                   // held back for so long, then nothing any more
        run(length + 60, [&](double t) { HOLDS.at(what)(t < length); });
    } else if (what == "quiet") {
        run(60, [](double) {});
    } else if (what == "no_studio") {                          // held back for so long, and then the studio never loads
        game.studio = false;
        run(length + 40, [&](double t) { g_game_cut = t < length; });
        const int before = game.natives, asked = game.asked;
        run(100, [](double) {});
        say("after", std::to_string(game.natives - before + game.asked - asked).c_str());
    } else if (what == "not_allowed") {
        game.allowed = false;
        run(60, [](double) {});
    } else if (what == "changing") {                           // the pieces change all the time
        run(60, [](double t) { game.worn[0].v = static_cast<uint32_t>(t * 3); });
    } else if (what == "refused") {
        game.takes = false; game.answers = false;
        run(60, [](double) {});
    } else if (what == "for_ever") {
        run(3600, [](double) { game.played = false; });
        say("after", std::to_string(game.natives + game.asked).c_str());
    } else if (what == "cut_while_drawn") {                    // the cutscene begins when the portrait was already asked for
        game.answers = length > 0;
        run(120, [](double) { g_game_cut = game.shots > 0; });
    } else if (what == "silent") {                             // the first requests get no answer
        game.silent = static_cast<int>(length);
        run(420, [](double) {});
        const int before = game.natives + game.asked;
        run(100, [](double) {});
        say("after", std::to_string(game.natives + game.asked - before).c_str());
    } else if (what == "slow") {                               // an answer after so many seconds
        game.takes_long = length;
        run(420, [](double) {});
    } else if (what == "silent_f5" || what == "silent_load" || what == "silent_cut" || what == "silent_switch") {
        game.silent = 1;                                       // no answer, and something happens in the minute after it
        run(300, [&](double t) {
            if (what == "silent_f5") g_cc.open = t > 30 && t < 40;
            if (what == "silent_load") { g_load_screen = t > 30 && t < 40; g_load_over_gen = t < 40 ? 1 : 2; }
            if (what == "silent_cut") g_game_cut = t > 60 && t < 60 + length;
            if (what == "silent_switch") g_who_played = g_cc_who = t < 30 ? PERSCHAR_LUCIA : PERSCHAR_JASON;
        });
    } else if (what == "again") {                              // a load, a switch of actor and F5 while a cutscene plays
        run(200, [](double t) {
            g_game_cut = t < 150;
            g_load_over_gen = t < 40 ? 1 : 2;
            game.actor = t < 80 ? 0x1000 : 0x2000;
            g_cc.open = t > 100 && t < 104;
        });
    } else if (what == "random") {                             // hold-ups of all kinds, some seconds each, and a studio that comes and goes
        std::mt19937 dice(static_cast<unsigned>(length));
        auto some = [&](double a, double b) { return a + (b - a) * (dice() % 10000) / 10000.; };
        std::map<std::string, std::pair<double, double>> plan;
        for (const auto& [name, set] : HOLDS)
            if (dice() % 4 == 0) { const double at = some(0, 40); plan[name] = {at, at + some(0.2, dice() % 3 ? 12 : 70)}; }
        const double studio = dice() % 3 ? 0 : some(0, 50), late = dice() % 5 ? 0 : some(5, 60);
        const bool answers = dice() % 6 != 0;
        run(130, [&](double t) {
            for (const auto& [name, when] : plan) HOLDS.at(name)(t >= when.first && t < when.second);
            game.studio = t >= studio;
            game.worn[0].v = late && t > late ? 7 : 1;
            game.answers = answers;
        });
    }
    say("end", std::to_string(game.shots).c_str());
}
"""

red = []


def check(good, *what):
    if not good:
        red.append(" ".join(str(w) for w in what))


with tempfile.TemporaryDirectory() as d:
    source, exe = Path(d) / "wheel_picture.cpp", Path(d) / "wheel_picture"
    source.write_text(program)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-w", str(source), "-o", str(exe)], check=True)

    def play(what, who="lucia", waits=1, length=0, again=1):
        """[(second, kind, text)] of one story"""
        said = subprocess.run([str(exe), what, who, str(waits), str(length), str(again)], check=True, capture_output=True, text=True).stdout
        return [(float(t), kind, text) for t, kind, text in (x.split(" ", 2) for x in said.splitlines())]

    if "trace" in sys.argv[2:]:
        for seed in range(400):
            for t, kind, text in play("random", "jason" if seed % 2 else "lucia", 0, seed, 0):
                print(seed, t, kind, text.split(", last:")[0])
        sys.exit()

    of = lambda story, words: [t for t, kind, text in story if words in text]
    asks = lambda story: [t for t, kind, text in story if kind == "asked"]
    for who in ("lucia", "jason"):
        story = play("quiet", who)
        check(asks(story) and asks(story)[0] < 3 and len(asks(story)) == len(of(story, "fresh texture")) == 1, who, "quiet: one portrait, soon", story)
        for hold in ("cutscene", "story_outfit", "story_editor", "game_outfit", "kept_outfit", "own_back", "look_back", "look_kick", "look_backing",
                     "pieces", "not_played", "actor", "save", "switch"):
            for length in (10, 40, 400) if hold == "cutscene" else (40,):
                story = play(hold, who, 1, length)
                asked = asks(story)
                check(len(asked) == 1 and length < asked[0] < length + 3 and len(of(story, "fresh texture")) == 1, who, f"{hold}, {length} s: one portrait right after it", story)
                check(not of(story, "WHILE HELD BACK") and not of(story, "no ready portrait"), who, f"{hold}, {length} s: not asked for and not given up meanwhile", story)
                check(len(of(story, "held back by")) == (length > 32), who, f"{hold}, {length} s: the log says once that it waits", story)
        # The studio never loads: given up 32 s after the last hold-up, once, with its reason, and then nothing is asked any more
        for length in (0, 100):
            story = play("no_studio", who, 1, length)
            end = of(story, "no ready portrait or settled player, last: the picture or its studio is not loaded")
            check(len(end) == 1 and length + 31.9 < end[0] < length + 33.5 and not asks(story), who, "no studio: given up once, 32 s after the cutscene", story)
            check([text for _, kind, text in story if kind == "after"] == ["0"], who, "no studio: nothing is asked after that", story)
        check(of(play("not_allowed", who), "last: the game does not allow a picture now"), who, "not allowed: the log says so")
        check(of(play("changing", who), "last: pieces that keep changing"), who, "changing pieces: the log says so")
        story = play("refused", who)
        check(len(asks(story)) == 3 and len(of(story, "request declined")) == 1, who, "refused: three tries as before", story)
        # Held back for a whole hour: no portrait, one line, and not more than four looks a second
        story = play("for_ever", who)
        looks = int([text for _, kind, text in story if kind == "after"][0])
        check(not asks(story) and sum(kind == "log" for _, kind, _ in story) == 1 and looks <= 4 * 3600 + 8, who, "an hour: one line, few looks", looks, story)
        # A cutscene that begins when the portrait is on its way changes nothing
        story = play("cut_while_drawn", who, 1, 1)
        check(len(of(story, "fresh texture")) == 1 and len(asks(story)) == 1, who, "cutscene while it is drawn", story)
        # The game sends nothing: said after 8 s, asked again a minute later, three times at most
        for silent in (0, 1, 2, 3, 4, 9):
            story = play("silent", who, 1, silent)
            asked, end = asks(story), of(story, "no new texture returned")
            check(len(asked) == min(silent + 1, 4) and len(end) == min(silent, 4), who, f"{silent} without an answer: so many requests", story)
            check(len(of(story, "fresh texture")) == (silent < 4) and len(of(story, "is asked for again")) == min(silent, 3), who, f"{silent} without an answer: the portrait comes", story)
            check(all(7.9 < e - a < 9 for a, e in zip(asked, end)) and all(60 < b - e < 63 for b, e in zip(asked[1:], end)), who, f"{silent} without an answer: 8 s and a minute", story)
            check([text for _, kind, text in story if kind == "after"] == ["0"], who, f"{silent} without an answer: then nothing more", story)
        # An answer in the minute after it still counts, and nothing is asked again
        for late in (7, 9, 30, 60):
            story = play("slow", who, 1, late)
            check(len(asks(story)) == 1 and len(of(story, "fresh texture")) == 1 and len(of(story, "no new texture")) == (late > 8), who, f"an answer after {late} s", story)
        # F5, a load or a switch in that minute: the new request takes the place of the repeated one
        for what in ("silent_f5", "silent_load", "silent_switch"):
            story = play(what, who)
            asked = asks(story)
            check(len(asked) == 2 and 30 < asked[1] < 43 and len(of(story, "fresh texture")) == 1 and not of(story, "is asked for again"), who, what, story)
        # A cutscene when the minute is over: it waits for its end like the first one
        for length in (20, 100):
            story = play("silent_cut", who, 1, length)
            asked = asks(story)
            check(len(asked) == 2 and 60 + length < asked[1] < 63 + length and len(of(story, "fresh texture")) == 1 and not of(story, "WHILE HELD BACK"), who, f"silent, then {length} s of a cutscene", story)
        # 0 = as in 0.42.6
        story = play("silent", who, 1, 9, 0)
        check(len(asks(story)) == len(of(story, "no new texture returned")) == 1 and not of(story, "asked for again"), who, "wheel_again=0: asked once as before", story)
        story = play("cut_while_drawn", who, 1, 0, 0)
        end = of(story, "no new texture returned")
        check(len(end) == 1 and 7.9 < end[0] - asks(story)[0] < 9, who, "wheel_again=0: given up after 8 s as before", story)
        story = play("again", who)
        check(len(asks(story)) == 1 and 150 < asks(story)[0] < 153, who, "load, new actor and F5 during a cutscene: one portrait after it", story)
        # 0 = as in 0.42.6
        story = play("cutscene", who, 0, 40)
        end = of(story, "no ready portrait or settled player")
        check(not asks(story) and len(end) == 1 and 32 < end[0] < 33 and not of(story, "held back by"), who, "wheel_waits=0: given up during the cutscene as before", story)
    # Random stories: never asked for while something holds it back; what the old way brings, the new one brings too, at the same moment
    more = same = 0
    for seed in range(400):
        who = "jason" if seed % 2 else "lucia"
        old, new = play("random", who, 0, seed, 0), play("random", who, 1, seed)
        check(not of(new, "WHILE HELD BACK"), seed, "asked for while held back", new)
        if asks(old):
            same += 1
            check(asks(old) == asks(new)[:len(asks(old))] and of(old, "fresh texture") == of(new, "fresh texture"), seed, "another moment than before", old, new)
        elif asks(new):
            more += 1
        check(len(new) <= 14 and len(asks(new)) <= 4, seed, "too many lines or requests", new)
    check(same > 100 and more > 20, "the random stories say too little:", same, more)

for r in red[:12]:
    print("RED", r[:700])
if red:
    sys.exit(f"{len(red)} red")
print(f"PASS the small portrait waits for the end of a cutscene and 13 other hold-ups and is asked for again when none comes; {same} random stories as before, {more} more portraits")
