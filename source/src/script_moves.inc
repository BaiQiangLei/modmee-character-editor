// script_moves.inc - which of the game's scripts F5's copy belongs to (0.42.7; what it is about: core/script_share.hpp).
namespace script_moves {
script_share::Turns g_turns;
script_share::Left g_left;
uintptr_t g_here = 0;  // the script this turn is in
// The number of the script's name in the game's files: the same on every computer and at every start, unlike its address, so
// two players' logs can be compared by it. 0: it cannot be read.
uint32_t number(uintptr_t prog)
{
    uint32_t n = 0;
    return rd(prog + 0x10, n) ? n : 0;
}
// How often F5 had a turn while its copy stood: one line in the log for each copy. F5 can be slow through a whole visit without
// one pause that is long enough for the line about a wait (plugin.cpp): 11 of 15 slow visits in ten of our own starts of the
// game. Nothing in the log said so, and the script was taken again: in eight of those starts one script was slow in nearly all
// of its visits (15 of 16), the others never (67). So a script that goes to sleep like that counts as one that left F5 waiting.
// And one that gave F5 ten good seconds counts double from then on (players' logs: script_share.hpp). Most of our slow visits came
// within 15 seconds after a change of character, and before the first one F5 had been quick on the other script in four of eight.
struct Stood {
    uintptr_t owner = 0;
    uint32_t number = 0;
    double from = 0, had = 0, still = 0, look = 0;  // since when, its last turn, the longest time without one, when to look again
    int all = 0, own = 0;
} g_stood;
void stood()
{
    Stood& s = g_stood;
    const bool on = g_cc.open && g_subj.on;
    if (s.owner && !(on && g_subj.owner == s.owner)) {
        const double whole = g_now - s.from;
        if (whole >= 2.0)
            logf("stand-in: the copy stood for %.0f s, its game script %p (number %08x) had %d of the mod's %d turns: %.1f a second, the longest pause %.2f s", whole,
                 reinterpret_cast<void*>(s.owner), s.number, s.own, s.all, s.own / whole, std::max(s.still, g_now - s.had));
        s = {};
    }
    if (!on)
        return;
    if (!s.owner)
        s.owner = g_subj.owner, s.number = number(s.owner), s.from = s.had = g_now;
    ++s.all;
    if (g_here == s.owner)
        ++s.own, s.still = std::max(s.still, g_now - s.had), s.had = g_now;
    if (g_now < s.look)
        return;
    s.look = g_now + 1.0;
    if (!g_left.times(s.owner) && script_share::asleep(g_turns.last(g_now, s.owner), g_now - s.from))
        g_left.note(s.owner);
    else if (g_now - s.from >= 10.0 && s.still < 0.5 && s.own * 2 >= s.all)
        g_left.quick(s.owner);
}
// Every turn of the mod, right after prog_note (plugin.cpp), which has just asked the game for the script.
void note()
{
    g_here = g_prog_here;
    g_turns.note(g_now, g_here, g_prog_can);
    stood();
}
// F5 waits for the script of its copy: called once for each wait (plugin.cpp).
void left_waiting(uintptr_t prog) { g_left.note(prog); }
// ---- F5 goes on with a new copy when the script of its copy has gone to sleep (f5_follows_script=1).
//
// GUESS, off by default: never seen in the game. The first draft is calm's. The copy is made again on the way F5 already goes
// when a look of the other sex comes on (relook in cc_doll_tick): in a turn of the copy's own script, so no other script ever
// touches it and there are never two; F5 stays open, and what was picked and changed still counts at the close. The model is
// out of the picture for that moment, so: not twice in ten seconds, and three times in ten minutes at most.
//
// A script that does not come back at all is not helped by this: its copy cannot be taken away. After ten seconds F5 goes on
// as ever (plugin.cpp, cc_doll_alone).
struct Move {
    double at = -1e9, first = -1e9;
    int n = 0;
    bool on = false;      // the old copy is gone, the new one does not stand yet
    double clothes = 0;   // since when clothes for the copy have been on their way while its script sleeps
} g_move;
bool import_on();  // creator.inc: a look is being put on from a file
bool wanted()
{
    if (!g_cfg.f5_follows_script || !script_share::asleep(g_turns.last(g_now, g_subj.owner), g_now - g_subj.since)) {
        g_move.clothes = 0;
        return false;
    }
    // a look is on its way onto the copy: that first. His own look asked back: the played one still wears the other, and a new
    // copy would come in that one
    if (ol_busy() || import_on() || g_ol_own_asked)
        return false;
    if (!wd_copy_asking())
        g_move.clothes = 0;
    else if (!g_move.clothes)
        g_move.clothes = g_now;
    if (g_move.clothes && g_now - g_move.clothes < 4.0)  // (later than that: the whole set goes onto the new copy anyway)
        return false;
    if (g_now - g_move.first > 600.0)
        g_move.first = g_now, g_move.n = 0;
    return g_move.n < 3 && g_now - g_move.at > 10.0;
}
void goes()
{
    const auto s = g_turns.last(g_now, g_subj.owner);
    logf("stand-in: its game script %p (number %08x) had only %d of the mod's last %d turns and slept for %.2f s, %p (number %08x) had %d - the copy is made again "
         "from a script that runs often (f5_follows_script, GUESS: not tried in the game yet)", reinterpret_cast<void*>(g_subj.owner), number(g_subj.owner), s.own, s.all, s.still,
         reinterpret_cast<void*>(s.other), number(s.other), s.had);
    if (!g_left.times(g_subj.owner))
        g_left.note(g_subj.owner);
    ++g_move.n;
    g_move.at = g_now, g_move.clothes = 0, g_move.on = true;
}
// Between the two copies (half a second or less, three at most) F5 works on the played one, who can be somebody else: what is
// clicked and pressed in that time is meant for the copy and waits until the new one stands (cc_tick).
bool between()
{
    g_move.on = g_move.on && !g_subj.on && g_cc.open && g_doll.want && g_now - g_move.at < 3.0;
    return g_move.on;
}
// Is the game's story script among those of the last two seconds? Looked for by its number, only when F5 is about to ask for its
// copy (nothing of the game is read for it while F5 is closed) and anew each time: with another save its place can be another
// script's. When F5 leaves a script that sleeps none is preferred: it can be this very one.
void look_for_story()
{
    uintptr_t story = 0, other = 0;
    if (!g_move.on)
        g_turns.each(g_now, [&](const auto& t) {
            if (!story && t.script != other)
                (number(t.script) == script_share::STORY ? story : other) = t.script;
        });
    g_left.story(story);
}
// May F5's copy be asked for in this turn? (After two seconds any script will do, as ever: creator.inc.)
bool may_ask()
{
    if (!(g_cfg.f5_best_script || g_move.on) || g_turns.last(g_now, g_here).all < script_share::Turns::FEW)
        return prog_frequent();
    look_for_story();
    if (g_cfg.f5_worst_script && !g_move.on)
        return script_share::worst(g_turns, g_now, g_here, g_prog_can);
    return script_share::best(g_turns, g_left, g_now, g_here, g_prog_can);
}
std::string asked_from()  // for the log
{
    const auto s = g_turns.last(g_now, g_here);
    char b[260];
    snprintf(b, sizeof b, "from game script %p (number %08x): it had %d of the mod's last %d turns, F5 has waited for it %d times since the game started%s",
             reinterpret_cast<void*>(g_here), number(g_here), s.own, s.all, g_left.times(g_here), g_left.is_story(g_here) ? ", it is the game's story script" : g_left.worth(g_here) > 3 ? " and was quick on it before" : "");
    return b;
}
}  // namespace script_moves
