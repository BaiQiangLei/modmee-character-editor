#pragma once
#include <algorithm>
#include <cstdint>
#include <utility>

namespace modmee {
// How many lines the dress gate writes into modmee.log (0.42.7). Up to 0.42.6 it was 400 in a session and one in 50 from
// then on. The menus and the item wheel dress copies of the played character all the time, and those used the 400 up: in
// the logs players sent for #103 and #99 the lines about the played one are missing just where they were needed.
// Now 400 may come at once and the stock grows again with the time, one line every 3 seconds. Its last 60 are kept for the
// played character: a line about a copy does not take them.
class SayBudget {
public:
    static constexpr double FULL = 400, KEPT = 60, SECONDS = 3;
    // May this line be written at `now` (seconds, any clock that does not run backwards)?
    bool take(double now, bool copy)
    {
        if (at >= 0 && now > at)
            stock = std::min(FULL, stock + (now - at) / SECONDS);
        at = now;
        if (stock < (copy ? KEPT + 1 : 1)) {
            ++missing;
            return false;
        }
        stock -= 1;
        return true;
    }
    // How many lines were left out since this was asked last
    uint32_t left_out() { return std::exchange(missing, 0u); }

private:
    double stock = FULL, at = -1;
    uint32_t missing = 0;
};
}  // namespace modmee
