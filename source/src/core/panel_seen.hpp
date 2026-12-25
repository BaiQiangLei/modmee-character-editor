#pragma once
// panel_seen.hpp (0.42.7) - F5 was asked for: does the player see it? Three small clocks without a call to Windows or the game, so
// that tests/panel_seen.py can drive every one of them. What they are asked and what follows: panel_says.inc.
#include <bit>
#include <cstdint>

namespace modmee::panel {

// Why there is no picture of F5 on the screen, although it is open.
enum class Unseen : uint8_t {
    Seen,         // there is one, as far as Windows says
    Away,         // nothing is wrong: another program is in front, or the game loads
    NoGame,       // the game has no window F5 could lie over
    OtherWindow,  // another window of the game's own program is in front
    Small,        // the game's window is too small for F5
    NotDrawn,     // the picture could not be drawn
    NotGiven,     // Windows did not take the picture
};

// One opening of F5, asked by the window's own thread at every step. F5 holds the game's controls while it is open: with nothing to
// see the player gets to read why after three seconds, and after eight it closes. An opening that was seen already stays when only
// another window lies in the way or the game's window became too small: that is the player's doing and goes away again.
class SeenGuard {
public:
    enum Do : uint8_t { Nothing, LookAgain, Plain, Say, Close };
    static constexpr uint64_t AGAIN_MS = 1000, PLAIN_MS = 1500, SAY_MS = 3000, CLOSE_MS = 8000;

    Do step(uint64_t ms, bool open, Unseen why)
    {
        if (!open) {
            *this = SeenGuard{};
            return Nothing;
        }
        if (why == Unseen::Seen || why == Unseen::Away) {
            seen_ |= why == Unseen::Seen;
            running_ = again_ = plain_ = false;
            return Nothing;
        }
        if (!running_)
            running_ = true, since_ = ms;
        const uint64_t for_ms = ms - since_;
        if (why == Unseen::OtherWindow && for_ms >= AGAIN_MS && !again_)
            return again_ = true, LookAgain;  // is the window found first still the game's?
        if (why == Unseen::NotGiven && for_ms >= PLAIN_MS && !plain_)
            return plain_ = true, Plain;
        if (for_ms >= SAY_MS && !said_)
            return said_ = true, Say;
        if (for_ms >= CLOSE_MS && closes(why) && !closed_)
            return closed_ = true, Close;
        return Nothing;
    }
    bool closes(Unseen why) const { return !seen_ || why == Unseen::NotDrawn || why == Unseen::NotGiven; }

private:
    uint64_t since_ = 0;
    bool running_ = false, seen_ = false, again_ = false, plain_ = false, said_ = false, closed_ = false;
};

// Linux (Wine, Proton), #30: there Windows' answer to the picture is "done", and some players see nothing all the same, while others see
// F5 as it should be. What can be noticed is what somebody does who sees nothing: F5 is opened, closed soon with hardly anything
// done in it, and opened again at once, or that twice. Whoever has really used F5 sees it. What counts as use: panel_says.inc.
class UnusedGuard {
public:
    enum Do : uint8_t { Nothing, Plain, Proven };
    static constexpr uint64_t SOON_MS = 30000, BACK_MS = 20000;
    static constexpr int FEW = 3, REAL = 25;  // of what only somebody does who sees F5

    // Every tick of the game. Plain: this opening goes to the screen the other way. Proven, once: F5 was really used the way it is drawn.
    Do step(uint64_t ms, bool open, int took)
    {
        if (open && !open_) {
            open_ = true, since_ = ms, took_ = 0;
            if (!proven_ && (row_ >= 2 || (row_ == 1 && ms - ended_ < BACK_MS)))
                return Plain;
        }
        if (open) {
            took_ += took;
            if (proven_ || took_ < REAL)
                return Nothing;
            proven_ = true;
            return Proven;
        }
        if (open_) {
            row_ = took_ < FEW && ms - since_ < SOON_MS ? row_ + 1 : 0;
            open_ = false, ended_ = ms;
        }
        return Nothing;
    }

private:
    uint64_t since_ = 0, ended_ = 0;
    int took_ = 0, row_ = 0;  // row_: unused openings in a row
    bool open_ = false, proven_ = false;
};

// How much of what is down now was not down in the tick before. What is down when F5 comes up, or when the player comes back to the
// game, is no press.
class NewPresses {
public:
    int step(bool here, uint32_t down)
    {
        const int n = here ? std::popcount(down & ~before_) : 0;
        before_ = here ? down : ~0u;
        return n;
    }

private:
    uint32_t before_ = ~0u;
};

// The key was pressed while the game is still getting its controls back from the last visit: F5 opens when that is done, within
// three seconds. Later than that the press is old and nobody expects it any more.
class KeyWaits {
public:
    static constexpr double WAIT_S = 3.0;
    void ask(double now) { until_ = now + WAIT_S; }
    bool asked() const { return until_ > 0; }
    // every tick in which F5 reads its key; true once: open it now
    bool take(double now, bool busy, bool open, bool front)
    {
        if (until_ <= 0)
            return false;
        if (open || !front || now > until_)
            return until_ = 0, false;
        if (busy)
            return false;
        until_ = 0;
        return true;
    }

private:
    double until_ = 0;
};

}  // namespace modmee::panel
