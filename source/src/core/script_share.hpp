// Which of the game's scripts gives Modmee its turns (0.42.7: F5 stood still for 0.5 to 10 seconds at a time).
//
// Modmee gets one turn per picture, inside whichever of the game's scripts comes first, and a person it made can only be
// touched from the script that made them (0.4.0 crashed from any other). The model in F5 is such a person. A few seconds after
// F5 opened, its script often goes to sleep: it wakes for one picture about every 0.6 s, another script has all the others,
// and F5 works in one picture out of twenty until it is closed (players' logs: 11 of 19 players since 0.40.0).
//
// Here is only the counting, nothing of the game: tests/script_share.py runs it as it stands.
#pragma once
#include <algorithm>
#include <array>
#include <cstdint>

namespace script_share {

// The last turns: when, in which script, and whether the game lets that script make a person.
class Turns {
public:
    static constexpr double SPAN = 2.0;  // seconds that are looked at
    static constexpr int FEW = 8;        // fewer turns in them say nothing yet
    struct Share {
        int all = 0, own = 0;   // turns in that time, and those of the script asked about
        double still = 0;       // the longest time without one of its own
        uintptr_t other = 0;    // of all others that can make a person, the one with the most turns
        int had = 0;            // ... how many
    };
    void note(double now, uintptr_t script, bool can)
    {
        ring_[next_] = {now, script, can};
        next_ = (next_ + 1) % KEEP;
        n_ = std::min(n_ + 1, KEEP);
    }
    Share last(double now, uintptr_t own) const
    {
        Share s;
        struct Had { uintptr_t script; int n; };
        std::array<Had, 24> seen{};
        int scripts = 0;
        double before = now;
        each(now, [&](const One& t) {
            ++s.all;
            if (t.script == own) {
                ++s.own;
                s.still = std::max(s.still, before - t.at);
                before = t.at;
                return;
            }
            if (!t.can)
                return;
            int k = 0;
            while (k < scripts && seen[k].script != t.script)
                ++k;
            if (k == int(seen.size()))
                return;
            if (k == scripts)
                seen[scripts++] = {t.script, 0};
            if (++seen[k].n > s.had)
                s.had = seen[k].n, s.other = t.script;
        });
        s.still = std::max(s.still, before - (now - SPAN));
        return s;
    }
    // Calls f for each turn of the last SPAN seconds, the newest first.
    template <class F>
    void each(double now, F&& f) const
    {
        for (int i = 1; i <= n_; ++i) {
            const One& t = ring_[(next_ + KEEP - i) % KEEP];
            if (t.at < now - SPAN || t.at > now)
                break;
            f(t);
        }
    }

private:
    static constexpr int KEEP = 512;  // more than two seconds of them, at one per picture
    struct One {
        double at = 0;
        uintptr_t script = 0;
        bool can = false;
    };
    std::array<One, KEEP> ring_{};
    int n_ = 0, next_ = 0;
};

// The game's story runs in the program `scriptbase`. This is the number of that name in the game's files, the same on every
// computer and at every start, unlike the program's address. It is the one F5 wants: in eleven of our own starts of the game F5
// was slow in none of 77 visits on it, and in 17 of 18 on the other one (`shared`, 08d17348), once also when that one had had 98
// of the last 106 turns: it goes to sleep in the seconds after F5 opened, and then this one has them. Players' logs name
// addresses only; taken by the lowest one of a start, which it always was in ours, F5 waited for it 2 % of the time and 10 % for
// others, and that did not get worse after it had left F5 waiting. So one turn of it in the last two seconds is enough, from the
// first visit on, and no wait changes that.
constexpr uint32_t STORY = 0xE435BF6C;

// What is known of the scripts since the game started: how often one has left F5 waiting (one that was only slow counts once),
// and whether F5 was quick on it for a whole visit. In the players' logs since 0.40.0 a script that had left F5 waiting did it
// again with 43 of 100 models, one with a good visit before with 15 of 100, one of which nothing was known with 35 of 100.
class Left {
public:
    void note(uintptr_t script)
    {
        if (script)
            ++of(script).times;
    }
    void quick(uintptr_t script)
    {
        if (script)
            of(script).quick = true;
    }
    void story(uintptr_t script) { story_ = script; }
    bool is_story(uintptr_t script) const { return script && script == story_; }
    int times(uintptr_t script) const
    {
        const int i = at(script);
        return i < 0 ? 0 : of_[i].times;
    }
    // What one turn of it counts when the script of the next model is chosen: nothing known 3, quick before twice that, left F5
    // waiting before a third of it (whatever else it did); the game's story script more than all turns of all others together.
    int worth(uintptr_t script) const
    {
        if (is_story(script))
            return 10000;
        const int i = at(script);
        return i < 0 ? 3 : of_[i].times ? 1 : of_[i].quick ? 6 : 3;
    }

private:
    struct One {
        uintptr_t script = 0;
        int times = 0;
        bool quick = false;
    };
    int at(uintptr_t script) const
    {
        for (int i = 0; i < int(of_.size()); ++i)
            if (script && of_[i].script == script)
                return i;
        return -1;
    }
    One& of(uintptr_t script)
    {
        int i = at(script);
        if (i < 0) {   // the oldest one makes room
            i = next_;
            next_ = (next_ + 1) % int(of_.size());
            of_[i] = {script, 0, false};
        }
        return of_[i];
    }
    std::array<One, 16> of_{};
    int next_ = 0;
    uintptr_t story_ = 0;
};

// F5 wants its model: should it be made in this turn? In one of the game's story script if it had any in the last two seconds,
// else in one of the script that had most of them; one that has left F5 waiting before counts a third, one that F5 was quick on
// before counts double. (No script runs in every picture while F5 is closed: the busiest has about half of them, so the best one
// is asked for, not a share.) can: the game lets this script make a person.
inline bool best(const Turns& turns, const Left& left, double now, uintptr_t here, bool can)
{
    if (!here || !can)
        return false;
    const auto worth = [&](uintptr_t script) { return left.worth(script) * turns.last(now, script).own; };
    const int mine = worth(here);
    bool best = true;
    turns.each(now, [&](const auto& t) { best = best && (!t.can || t.script == here || worth(t.script) <= mine); });
    return best;
}

// The other end, for a test in the game only (modmee.ini f5_best_script=2): the script that runs least, so that F5 stands
// still at once and not only with every fourth model. One with a single turn may be over by now: not that one.
inline bool worst(const Turns& turns, double now, uintptr_t here, bool can)
{
    const int mine = here && can ? turns.last(now, here).own : 0;
    bool worst = mine > 1;
    turns.each(now, [&](const auto& t) {
        if (!worst || !t.can || t.script == here)
            return;
        const int its = turns.last(now, t.script).own;
        worst = its >= mine || its < 2;
    });
    return worst;
}

// Has the script of F5's model gone to sleep while another one has the turns? own: that script, stands: how long the model has
// been standing. At least ten pictures a second (a game that stands still leaves nobody out), a quarter of the turns at most, and
// one other script that can make a person with most of them. And a pause long enough to be felt, or fewer than eight turns a
// second: in our own starts of the game F5 had three to seven through whole visits, without one long pause, and a key that was
// pressed for a moment was often missed.
inline bool asleep(const Turns::Share& s, double stands)
{
    return stands >= Turns::SPAN && s.all >= 20 && s.own * 4 <= s.all && (s.still >= 0.4 || s.own < 8 * Turns::SPAN) && s.other && s.had * 2 > s.all;
}

}  // namespace script_share
