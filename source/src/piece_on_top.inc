// piece_on_top.inc: a piece the game puts on top of what is worn stays on when an outfit of ours comes in late (0.42.7;
// GUESS, piece_on_top=1, not tried in the game yet; 0 = as 0.42.6). Included by dressgate.inc.
//
// Reports #128 and #42: a watch Jason puts on cannot be seen. The game can add one piece to a body without a whole new
// outfit (a bag, armour, a parachute). The gate leaves that call to the game, rightly. But an outfit of ours that was still
// loading for the clothes of before went on a moment later, without that piece: it was gone again. 0.31.18 ended that for a
// Jason with nothing changed (gt_keep_native_jason: there is no outfit of ours then). With a look, a body or a piece of
// one's own it was still so, for Lucia and on the stand-in a shop shows as well.
// Certain is only that: the outfit that comes late takes the piece off (tests/piece_on_top.py). Whether the shops and the
// wardrobe add a watch in this way is not known; "single pieces on top" in modmee.log counts them, now on stand-ins too.
//
// Now the gate notes these pieces, with the game's own request for each. When an outfit that waited for its files goes on,
// the noted pieces the body wears right then are put on again right after it with that same request, and once more if the
// game's second call for that outfit takes them off. Three tries at most, within a second. A piece the game took off itself,
// before or after, stays off; at the game's next whole outfit all of them are forgotten.
bool gt_copy_skip(uintptr_t ped);
struct GtTop {
    uintptr_t ped = 0;
    uint32_t load = 0;
    double at = 0;          // when the game added it
    double back = 0;        // an outfit of ours went on over it then (0: none)
    double due = 0;         // an outfit just took it off: it may be put on again until then (0: nothing to do)
    double next = 0;        // not before this (after a try the game refused)
    int tries = 0;
    bool second = false;    // due for the game's second call for ours, noted while the piece is still on
    uint8_t look[12] = {};  // the game's request for it
    uint8_t by[12] = {};    // the outfit that went on over it
};
class GtTops {  // noted by the gate on the game's threads, read by the mod's tick. Never waited for (as redress::Echo)
public:
    static constexpr int N = 12;
    template <class F>
    void each(F f)
    {
        for (int i = 0; i < 256; ++i) {
            if (busy_.test_and_set(std::memory_order_acquire))
                continue;
            for (GtTop& r : rows_)
                f(r);
            busy_.clear(std::memory_order_release);
            return;
        }
    }

private:
    std::atomic_flag busy_ = ATOMIC_FLAG_INIT;
    GtTop rows_[N];
};
GtTops g_gt_on_top;
constexpr double TOP_BACK = 1.0;    // as long is it looked after once ours went on over it
constexpr double TOP_SECOND = 0.3;  // ... and after the game's second call for ours
constexpr double TOP_GAP = 0.25;    // between two tries
constexpr int TOP_TRIES = 3;
uint32_t g_gt_top_n = 0;            // pieces put on again
// The game adds one piece to this body (gt_cb). Whatever was still due there is not any more: the new piece may be in the
// same place. ours: our own put-on of a noted one comes by here too.
void gt_top_note(uintptr_t ped, const uint8_t* look, bool ours)
{
    if (!g_cfg.piece_on_top || ours)
        return;
    bool known = false;
    double oldest = 1e300;
    g_gt_on_top.each([&](GtTop& r) {
        if (r.ped == ped) {
            r.due = 0;
            if (!memcmp(r.look, look, 12))
                known = true, r.at = g_now, r.load = g_load_over_gen;
        }
        oldest = std::min(oldest, r.ped ? r.at : -1e300);
    });
    g_gt_on_top.each([&](GtTop& r) {
        if (known || (r.ped ? r.at : -1e300) != oldest)
            return;
        known = true;
        r = GtTop{};
        r.ped = ped, r.load = g_load_over_gen, r.at = g_now;
        memcpy(r.look, look, 12);
    });
}
// A whole outfit goes on this body: what was on top is gone with the one before. Except under the outfit of ours that just
// went on over it: there the game's second call for the same outfit takes it off once more.
void gt_top_whole(uintptr_t ped, const uint8_t* look, bool ours)
{
    g_gt_on_top.each([&](GtTop& r) {
        if (r.ped != ped)
            return;
        if (!(r.back > 0 && g_now - r.back < TOP_BACK && !memcmp(r.by, look, 12)))
            r = GtTop{};
        else if (!ours)
            r.due = std::max(r.due, g_now + TOP_SECOND), r.second = true;
    });
}
void gt_top_over(vise::NativeHandle h, uintptr_t ped, const uint8_t* look);
// The mod's tick from here on.
bool gt_top_on(const std::vector<Item>& shown, const uint8_t* look)  // is the piece this request names on the body?
{
    Item raw[GT_MAX];
    uint32_t n = 0;
    if (!gt_read_raw(look, raw, &n) || !n)
        return false;
    return std::all_of(raw, raw + n, [&](const Item& i) { return contains(shown, i.h); });
}
// An outfit that waited for its files goes on now, over the noted pieces: the ones the body wears come back after it.
void gt_top_over(vise::NativeHandle h, uintptr_t ped, const uint8_t* look)
{
    std::vector<GtTop> mine;
    g_gt_on_top.each([&](GtTop& r) {
        if (ped && r.ped == ped)
            mine.push_back(r);
    });
    if (mine.empty())
        return;
    const auto shown = capture(h);
    for (const GtTop& m : mine) {
        const bool on = g_cfg.piece_on_top && m.load == g_load_over_gen && gt_top_on(shown, m.look);
        g_gt_on_top.each([&](GtTop& r) {
            if (r.ped != ped || memcmp(r.look, m.look, 12))
                return;
            if (!on) {
                r = GtTop{};  // the game took it off again
                return;
            }
            r.back = g_now, r.due = g_now + TOP_BACK, r.next = 0, r.tries = 0, r.second = false;
            memcpy(r.by, look, 12);
        });
    }
}
void gt_top_tick()
{
    std::vector<GtTop> rows;
    const uintptr_t me = real_player_ptr();
    g_gt_on_top.each([&](GtTop& r) {
        if (!r.ped)
            return;
        if (r.load != g_load_over_gen || g_now < r.at) {
            r = GtTop{};
            return;
        }
        if (r.due > 0 && g_now >= r.due)
            r.due = 0;  // left alone from here on
        if (r.due > 0 && r.tries < TOP_TRIES && g_now >= r.next)
            rows.push_back(r);
    });
    const auto row = [](const GtTop& m, auto f) {
        g_gt_on_top.each([&](GtTop& r) {
            if (r.ped == m.ped && !memcmp(r.look, m.look, 12))
                f(r);
        });
    };
    for (const GtTop& r : rows) {
        const bool mine = r.ped == me;
        GtCopy* cp = mine ? nullptr : gt_copy_of(r.ped, false);
        if (!me || (!mine && (!cp || !cp->h.valid() || !gt_ped_live(r.ped) || gt_copy_skip(r.ped))) || g_load_screen || story_saving() ||
            un_manual_on() || shower_active(g_who_played) || g_subj.on || g_bs_on || g_pe.on)
            continue;
        const vise::NativeHandle h = mine ? vise::NativeHandle(real_player_ped()) : cp->h;
        const auto shown = capture(h);
        if (!h.valid() || shown.empty())
            continue;
        if (gt_top_on(shown, r.look)) {
            if (!r.second)
                row(r, [](GtTop& t) { t.due = 0; });  // ours has it too
            continue;
        }
        std::pair<uint64_t, uint64_t> req{};
        memcpy(&req.first, r.look, 8);
        uint32_t k = 0;
        memcpy(&k, r.look + 8, 4);
        req.second = k;
        row(r, [](GtTop& t) { t.due = 0, t.second = false, ++t.tries; });  // (before the call: the game may ask in between)
        const bool ok = apply_request(h, req) && gt_top_on(capture(h), r.look);
        if (!ok)  // refused, or not to be seen yet: looked at once more
            row(r, [&](GtTop& t) { t.due = std::max(t.due, r.due), t.next = g_now + TOP_GAP; });
        g_gt_top_n += ok;
        gt_say("piece on top: %08x, which the game had put on %s %p, went off with our outfit - on again=%d (try %d, %.2f s after it; GUESS, piece_on_top=1)",
               *reinterpret_cast<const uint32_t*>(r.look), mine ? "the character" : "a copy of the character", reinterpret_cast<void*>(r.ped), ok, r.tries + 1, g_now - r.back);
    }
    static uint32_t next_say = 1;
    if (g_gt_top_n >= next_say) {  // said at 1, 2, 4, 8 ...
        next_say = g_gt_top_n * 2;
        logf("piece on top: %u times so far a piece the game had added went on again after an outfit of ours (0.42.7, GUESS, not tried in the game yet; piece_on_top=0 = as 0.42.6)",
             g_gt_top_n);
    }
}
