#pragma once
// When the controller's thread looks for a controller. A look is not free: each of the four slots is asked, and an empty one can
// be slow to answer; then Windows' list of all input devices is fetched, and each that is neither a mouse nor a keyboard is asked
// what it is. Up to 0.42.6 a player without a controller paid for one look a second for the whole session, F5 open or not. Now
// (modmee.ini pad_rest=1), while F5 is closed, only the number of input devices is asked once a second. Another number: a look at
// once. The same number: the next look comes after 1, 2, 4 ... 30 seconds. With F5 open, with pad_rest=0 and when Windows does not
// tell the number it is one look a second as before, and never more often than that. No Windows call in here: tests/pad_rest.py.
#include <algorithm>
#include <cstdint>

struct PadRest {
    static constexpr uint64_t SECOND = 1000, LONGEST = 30 * SECOND;
    uint64_t last = 0;    // the end of the last look
    uint64_t asked = 0;   // the last question for the number of devices
    uint64_t pause = 0;   // between two looks; 0 = something may have changed, start again with one second
    unsigned devices = 0;
    bool looked = false;

    // Is it time for a look? resting: F5 is closed and pad_rest is on. number(): how many input devices there are, ~0u = not known.
    template <class Number>
    bool due(uint64_t now, bool resting, Number number)
    {
        if (!resting)
            pause = 0;
        else if (now - asked >= SECOND) {
            asked = now;
            const unsigned n = number();
            if (n != devices || n == ~0u)
                pause = 0;
            devices = n;
        }
        return !looked || now - last >= std::max(pause, SECOND);
    }
    void done(uint64_t now)  // that look is over, whatever it found
    {
        looked = true;
        last = now;
        pause = pause ? std::min(pause * 2, LONGEST) : SECOND;
    }
    void again() { pause = 0; }  // the controller that was there has gone: it may be back in a moment
};
