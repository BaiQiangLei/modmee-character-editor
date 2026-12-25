// change_cover.inc: the chosen look stays on while the next clothes load (0.42.7; calm_change=1, seen right in the game on
// 2026-12-24; 0 = as 0.42.6). Included by dressgate.inc, everything here runs under the gate's lock.
//
// Report #58: "skin tone, makeup and hair change after quick clothing changes". The game asks for other clothes (the next
// piece in a shop, a wardrobe, a script). Ours with these clothes has to load first, and until it is in the game's own
// outfit went on as it is: with the game's own head, hair, skin and body. In 13 logs of players that happened about 470
// times on the character and 1,800 times on the stand-in a shop shows, for 0.07 to 0.23 s as a rule, up to 0.44 s in the
// slowest tenth. One change is a flash, quick changes are the flicker of the report. Since 0.31.4 only an outfit with the
// very same clothes was allowed to stay on meanwhile, so the next piece in a shop was never covered.
//
// Now the outfit of ours that is on stays on for that moment, and the new clothes come with the look on. What 0.31.4
// wanted still holds, "a healthy request must never wait behind an unrelated set of clothes": COVER_MOST after the first
// change covered, the game's own goes on as before, and ours follows. The same when ours is given up before that, and at
// once when a cutscene begins, the screen starts to fade (clothes_arrive, below) or F5 opens (its model is copied from the
// character).
// As before: in a cutscene and during a load (a script's clothes must be there at once), right after F5 closed, for the
// second step of a dress during a load, for a body without a head and for a copy that is being repaired.
bool gt_copy_skip(uintptr_t ped);
struct GtCover {
    uintptr_t ped = 0;
    uint32_t who = 0, load = 0;
    uint32_t dresses = 0;   // g_story_dresses at the request (the played one)
    double since = 0;       // the first change covered since an outfit of ours went on
    uint8_t game[12] = {};  // what the game asked for
    uint8_t by[12] = {};    // the outfit of ours that stays on. Never its number: gt_out_drop moves those
    bool owed = false;      // the game's own is not on yet
    bool faded = false;     // the screen was black in between: since counts from the end of that
};
std::vector<GtCover> g_gt_covers;
constexpr double COVER_MOST = 0.6;   // 95 of 100 waits in the players' logs are shorter
constexpr double COVER_AGAIN = 3.0;  // ours never came: the next change may be covered again after this
constexpr double COVER_OWED = 5.0;   // as long as the gate itself waits for a moment to put an outfit on
uint32_t g_gt_cover_n = 0, g_gt_cover_late = 0;
GtCover* gt_cover_row(uintptr_t ped)
{
    for (auto& c : g_gt_covers)
        if (c.ped == ped)
            return &c;
    return nullptr;
}
// a newer request for this body: the older one is not owed any more (how long it has been covered counts on)
void gt_cover_drop(uintptr_t ped)
{
    if (GtCover* c = gt_cover_row(ped))
        c->owed = false;
}
// The game puts some outfits on with two calls, the second one marked as forced (core/redress.hpp Steps, #125): it takes the
// person off the list of the outfit the first call got. The first was left to the game, so the second is too.
redress::Echo g_gt_passed;
int gt_cover_by(GtRegs* r, const uint8_t* look, uint32_t who, std::initializer_list<int> on, int next, uint64_t token)
{
    if (!g_cfg.calm_change || g_game_cut || g_load_now || g_gt_test || (uint32_t(r->r9) == 1 && g_gt_passed.is(r->rcx, look, g_now)))
        return -1;
    GtCover* c = gt_cover_row(r->rcx);
    if (c && (c->who != who || c->load != g_load_over_gen || g_now < c->since || g_now - c->since > COVER_AGAIN)) {
        g_gt_covers.erase(g_gt_covers.begin() + (c - g_gt_covers.data()));
        c = nullptr;
    }
    if (c && g_now - c->since >= COVER_MOST)
        return -1;
    uint64_t rec = 0;
    if (gt_fits_raw(look, 0, &rec) != 1)
        return -1;  // the tick could not put the game's own on later: it goes on now
    for (const int i : on) {
        if (i < 0 || i == next || static_cast<size_t>(i) >= g_gt_outs.size())
            continue;
        GtOut& o = g_gt_outs[static_cast<size_t>(i)];
        if ((o.who && o.who != who) || !story_ok(who, o.want) || gt_fits_raw(o.look, token, &rec) != 1)
            continue;
        if (!c) {
            g_gt_covers.push_back(GtCover{});
            c = &g_gt_covers.back();
            c->ped = r->rcx, c->who = who, c->load = g_load_over_gen, c->since = g_now;
        }
        memcpy(c->game, look, 12);
        memcpy(c->by, o.look, 12);
        c->dresses = g_story_dresses.load();
        c->owed = true;
        gt_hand(r, o.look);
        o.used = g_now;
        ++g_gt_done;
        ++g_gt_cover_n;
        gt_say("change cover: %s %p keeps the look that is on while ours with the new clothes loads (%.2f s since the first change; calm_change=1)",
               r->rcx == real_player_ptr() ? "the character" : "a copy of the character", reinterpret_cast<void*>(r->rcx), g_now - c->since);
        return i;
    }
    return -1;
}
// The game dresses this body and ours (next) is still loading. on: the outfits of ours that may stay on, the best one first.
// Returns the one that was handed over, -1: nothing changed, the game's own goes on as before.
int gt_cover(GtRegs* r, const uint8_t* look, uint32_t who, std::initializer_list<int> on, int next, uint64_t token)
{
    gt_cover_drop(r->rcx);
    const int by = gt_cover_by(r, look, who, on, next, token);
    if (by < 0)
        g_gt_passed.put(r->rcx, look, g_now);
    return by;
}
// The mod's tick, after what waited for its files went on: what is still owed is paid, what is over is forgotten.
// clothes_arrive (0.42.8): the gate's tick does not run while the screen fades and is black (plugin.cpp, in_load()), and a
// fade counts as one load more. Up to 0.42.7 the clothes that were owed when it began were forgotten with it: the character
// kept the ones from before until the game dressed them again. Now they go on in the first moment of the fade, while the
// screen is not black yet (gt_cover_fade), which is where the game itself would have put them. When that was not possible
// they go on right after the fade. A real loading screen brings its own clothes, so nothing is owed after one.
bool gt_cover_same_load(const GtCover& c)
{
    return c.load == g_load_over_gen || (g_cfg.clothes_arrive && c.owed && c.load + 1 == g_load_over_gen && !g_load_had_screen);
}
// An accepted outfit shows on the body some ticks later. F5 copies what the body shows (creator.inc, cc_doll_tick), and what
// F5 shows goes back on the character when it closes: it waits for clothes that were paid a moment ago.
struct GtPaid {
    uintptr_t ped = 0;
    double at = -100;
    std::vector<Item> before;  // what the body showed until then
} g_gt_paid;
constexpr double COVER_SHOWS = 0.5;
bool gt_cover_settling()
{
    const uintptr_t me = real_player_ptr();
    if (!g_cfg.clothes_arrive || !me)
        return false;
    if (const GtCover* c = gt_cover_row(me); c && c->owed)
        return true;  // not paid yet (a save)
    return g_gt_paid.ped == me && g_now >= g_gt_paid.at && g_now - g_gt_paid.at < COVER_SHOWS && capture(real_player_ped()) == g_gt_paid.before;
}
void gt_cover_tick()
{
    const uintptr_t me = real_player_ptr();
    for (size_t i = 0; i < g_gt_covers.size();) {
        GtCover& c = g_gt_covers[i];
        const bool mine = c.ped == me;
        GtCopy* cp = mine ? nullptr : gt_copy_of(c.ped, false);
        const int on = mine ? g_gt_cur : cp ? cp->cur : -1, next = mine ? g_gt_pend : cp ? cp->pend : -1;
        // After a fade the gate does not know any more which outfit is on (g_gt_cur). Every dress of the character is
        // counted, so when none came since then, the one that was handed over is still on.
        const bool faded = mine && c.load != g_load_over_gen;
        if (faded && !c.faded)
            c.faded = true, c.since = g_now;
        const double since = g_now - c.since;
        bool keep = me && (mine || (cp && cp->who == c.who && gt_ped_live(c.ped))) && c.who == g_who_played && gt_cover_same_load(c) &&
                    gt_who_of(c.ped) == c.who && since >= 0;
        // something newer is on, or on its way: a request that came later, an outfit of ours, the look machines' own
        if (c.owed && (!keep || (!faded && (on < 0 || memcmp(g_gt_outs[static_cast<size_t>(on)].look, c.by, 12))) || (mine && g_story_dresses.load() != c.dresses)))
            c.owed = false;
        if (keep && !c.owed)
            keep = !(on >= 0 && next < 0) && since <= COVER_AGAIN;  // ours is on: the next change starts anew
        if (keep && c.owed && (next < 0 || since >= COVER_MOST || g_cc.open || g_game_cut || g_load_now)) {
            uint64_t tok = 0;
            const int f = gt_fits_raw(c.game, 0, &tok);
            if (cp && !cp->h.valid())  // dressed since the gate's last tick, and the screen fades already
                cp->h = entity_guid(cp->ptr);
            if (g_load_screen || story_saving() || un_manual_on() || shower_active(c.who) || g_subj.on || g_bs_on || g_pe.on || f == -1)
                keep = since <= COVER_OWED;  // not now
            else if (f != 1 || (cp && (!cp->h.valid() || gt_copy_skip(c.ped)))) {
                c.owed = false;
                gt_say("change cover: the game's own outfit is not there any more (%d) - the look stays on until ours with the new clothes is in", f);
            } else {
                std::pair<uint64_t, uint64_t> req{};
                memcpy(&req.first, c.game, 8);
                uint32_t k = 0;
                memcpy(&k, c.game + 8, 4);
                req.second = k;
                const uint32_t before = g_story_dresses.load();
                c.owed = false;
                const vise::NativeHandle h = mine ? vise::NativeHandle(real_player_ped()) : cp->h;
                gt_top_over(h, c.ped, c.game);  // piece_on_top.inc
                auto shown = mine && g_cfg.clothes_arrive ? capture(h) : std::vector<Item>{};
                const bool ok = apply_request(h, req);
                if (ok) {
                    ++g_gt_cover_late;
                    if (mine) {
                        g_gt_paid = {c.ped, g_now, std::move(shown)};
                        Item raw[GT_MAX];
                        uint32_t n = 0;
                        if (faded && gt_read_raw(c.game, raw, &n) && n)  // the note of it went with the fade, and the body shows the old ones for some ticks more
                            gt_note_game(c.who, {raw, raw + n}, true);
                        g_gt_cur = -1;
                        g_gt_echo.put(c.ped, c.game, g_now);  // the game's second call for it is no new wish
                        // our own call was counted as well: what waits for its files still belongs to the newest request
                        if (g_gt_pend >= 0 && g_story_pending.dresses == before && g_story_dresses.load() == before + 1)
                            g_story_pending.dresses = before + 1;
                    } else
                        cp->cur = -1;
                }
                gt_say("change cover: ours was not in after %.2f s%s - the game's own outfit on %s %p=%d%s (calm_change=1)", since,
                       faded ? " and a fade to black (clothes_arrive=1)" : g_load_now ? ", the screen fades (clothes_arrive=1)" : "",
                       mine ? "the character" : "a copy of the character", reinterpret_cast<void*>(c.ped), ok, next >= 0 ? ", ours follows" : "");
            }
        }
        if (keep)
            ++i;
        else
            g_gt_covers.erase(g_gt_covers.begin() + static_cast<long>(i));
    }
    static uint32_t next_say = 1;
    if (g_gt_cover_n >= next_say) {  // said at 1, 2, 4, 8 ...
        next_say = g_gt_cover_n * 2;
        logf("change cover: %u changes of clothes so far kept the look on while ours loaded, %u times the game's own went on in between after all "
             "(calm_change=0 = as 0.42.6)", g_gt_cover_n, g_gt_cover_late);
    }
}
// plugin.cpp, while the screen fades or is black: the gate's tick does not come. The first moments of a fade are the last
// ones in which the clothes that are owed can go on (as bodyswap.inc gives the controls back then).
void gt_cover_fade()
{
    if (g_cfg.clothes_arrive && g_gt_on && g_load_now && !g_load_black && !g_gt_covers.empty())
        gt_cover_tick();
}
