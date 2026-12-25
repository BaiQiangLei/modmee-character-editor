// Hair, beard, make-up, nails and tattoos chosen in F5 come back after a start, a load and a change of character too.
// modmee.ini load_picks=1; 0: as in 0.42.6. GUESS: built from players' logs and the code, not tried in the game yet.
//
// On Lucia's and Jason's own bodies the gate lays these choices over every outfit the game puts on. But at a start it is
// not in place yet, and what the game puts on during a loading screen or a save is left alone (gt_why_not). From then on
// the body wears the game's outfit and the wardrobe keeper rests, because it would have to guess about the clothes. The
// outfit with the choices was only kept ready for the game's NEXT dress. A player's log: the chosen make-up was missing
// after 21 starts, loads and changes of character, for 14 seconds up to 100 minutes, until they changed clothes.
// Jewellery and hair of other people have their own way back (garment.inc), whole looks have theirs.
//
// So after such a moment, once things are quiet, the body is looked at: what would the game's next dress with exactly
// these clothes get? If nothing but hair, beard, make-up, nails or marks differs, that outfit goes on now, through the
// gate's own queue, which drops it when the game dresses them meanwhile. Every garment stays, and so does what the
// barber or a shop did since the choice: it is the gate's own answer. Never in a cutscene, a load, a save, a shower or
// bed, or with the editor open. One put-on for such a moment, two at most, and a piece that does not show after one (some
// marks never read back off a body) is not tried again until the game is closed.
namespace load_picks {
struct Moment {
    uintptr_t actor = 0;
    uint32_t who = 0, load = 0;
    bool operator==(const Moment&) const = default;
};
struct State {
    Moment at;
    uint32_t dresses = 0;  // how often the game dressed the played one, at the last tick
    bool shut = false;     // at the last tick a save or a loading screen kept the gate from answering
    bool done = false;
    int looks = 0, puts = 0;
    double next = 0;
    std::vector<Item> asked;  // the outfit put on last
};
State g_state;
std::vector<std::pair<uint32_t, uint32_t>> g_hidden;  // who, piece: put on and not to be seen on the body
const char* who_name(uint32_t who) { return who == PERSCHAR_JASON ? "Jason" : "Lucia"; }
bool ours(int kind) { return kind > 30; }  // hair, beard, brows, make-up, nails, marks (wardrobe.inc); 0 to 30 are clothes
bool chosen(const WearSet& w)
{
    const auto any = [](const auto& rows) { return std::any_of(rows.begin(), rows.end(), [](const auto& r) { return ours(r.first); }); };
    return any(w.kinds) || any(w.was) || !w.tattoo_off.empty();
}
// The gate would put an outfit of ours on now, the clothes are the game's, and nothing else is on its way.
bool may(uint32_t who, uintptr_t actor)
{
    return actor && wheel_allowed(who) && gt_active(who) && game_layers(who) && !game_style_due(who) &&
           !g_wd_keep.st && !coll_valid(g_pending) && gt_who_of(actor) == who && who_fresh() &&
           !(who == PERSCHAR_JASON ? ol_on() || ol_busy() : g_cfg.enabled) &&  // a whole look brings them along itself
           wd_main_sex(who) == (who == PERSCHAR_JASON ? 2 : 1) &&
           g_wd_slots_done && wd_kits_ready() && !g_wd_kind_slots.empty();
}
// What the next dress would change on them. A choice can be on as several pieces of the game (outfit_parts.hpp).
// false: a garment, the head or the body would change too - then it is not for here.
bool differs(const std::vector<Item>& worn, const std::vector<Item>& want, std::vector<Item>& off)
{
    const bool dyed = std::any_of(want.begin(), want.end(), [](const Item& i) { return outfit_parts::kind(i.h) == 32; });
    const auto part = [&](uint32_t h) {
        return std::any_of(want.begin(), want.end(), [&](const Item& i) {
            const auto* p = wd_find(i.h);
            const auto n = p ? static_cast<size_t>(p - wd::PIECES) : g_wd_kits.size();
            return n < g_wd_kits.size() && std::find(g_wd_kits[n].items.begin(), g_wd_kits[n].items.end(), h) != g_wd_kits[n].items.end();
        });
    };
    off.clear();
    for (const auto& i : want) {
        const bool worn_so = std::find(worn.begin(), worn.end(), i) != worn.end();
        if (!(worn_so && !ours(outfit_parts::kind(i.h))) && !outfit_parts::present(i, worn, dyed)) off.push_back(i);
    }
    for (const auto& i : worn)
        if (!contains(want, i.h) && !part(i.h)) off.push_back(i);
    return std::all_of(off.begin(), off.end(), [](const Item& i) { return ours(outfit_parts::kind(i.h)); });
}
std::string names(const std::vector<Item>& v)
{
    std::string s;
    char b[12];
    for (size_t i = 0; i < v.size() && i < 6; ++i) snprintf(b, sizeof b, " %08x", v[i].h), s += b;
    return v.size() > 6 ? s + " ..." : s;
}
void tick()
{
    if (!g_cfg.load_picks) return;
    State& s = g_state;
    const uint32_t who = g_who_played, dresses = g_story_dresses.load();
    const bool shut = g_load_screen || story_saving();
    if (dresses != s.dresses && (shut || s.shut)) s.at = {};  // the gate had to leave that dress alone
    s.dresses = dresses, s.shut = shut;
    if (g_gt_pend >= 0) {  // an outfit of the gate waits for its files: looked at a while after it is on
        s.next = g_now + 1.5;
        return;
    }
    const auto actor = real_player_ptr();
    if (!may(who, actor)) return;
    if (const Moment now{actor, who, g_load_over_gen}; !(now == s.at)) {
        s.at = now;
        s.done = !chosen(g_wear);
        s.looks = s.puts = 0;
        s.next = g_now + 1.0;
        s.asked.clear();
    }
    if (s.done || g_now < s.next) return;
    s.next = g_now + 1.5;
    if (++s.looks > 8) {
        s.done = true;
        return;
    }
    if (!wd_hold_set(g_wear)) return;  // the owner of a chosen piece still comes into memory
    const auto me = real_player_ped();
    if (!me.valid() || !exists(me) || bs_is_body(me)) return;
    bool complete = false;
    const auto worn = capture(me, &complete);
    if (!complete || worn.empty()) return;
    // Asked as the game's own dress, also where the list was read off the body: a cut bought since the choice stays.
    auto& game = g_gt_game.at(who);
    const bool from_game = game.from_game;
    game.from_game = true;
    const auto want = gt_want(who, worn);
    game.from_game = from_game;
    std::vector<Item> off;
    if (want.empty() || want.size() > GT_MAX || !story_ok(who, want) || !differs(worn, want, off)) return;
    std::erase_if(off, [&](const Item& i) { return std::find(g_hidden.begin(), g_hidden.end(), std::pair{who, i.h}) != g_hidden.end(); });
    if (!s.asked.empty() && g_gt_cur >= 0 && g_gt_outs[static_cast<size_t>(g_gt_cur)].want == s.asked) {  // ours is what they wear
        if (off.empty())
            logf("load picks: they are on %s", who_name(who));
        else
            logf("load picks: put on %s and not to be seen there:%s - not tried again until the game is closed", who_name(who), names(off).c_str());
        for (const auto& i : off) g_hidden.emplace_back(who, i.h);
        off.clear();
    }
    s.asked.clear();
    if (off.empty() || s.puts >= 2) {
        s.done = true;
        return;
    }
    ++s.puts;
    std::string why;
    int i = gt_out_find(want);
    if (i < 0) i = gt_out_make(want, &why);
    // The game may have refused a piece: what is left has to change something, and no garment.
    std::vector<Item> change;
    if (i < 0 || !differs(worn, g_gt_outs[static_cast<size_t>(i)].want, change) || change.empty()) {
        logf("load picks: the game does not give%s for %s now%s%s", names(off).c_str(), who_name(who), why.empty() ? "" : " - ", why.c_str());
        return;
    }
    auto& out = g_gt_outs[static_cast<size_t>(i)];
    out.used = g_now;
    out.who = who;
    s.asked = out.want;
    gt_queue_story(i, actor, who);
    logf("load picks: %s was dressed without what F5 chose:%s - it goes on now, the %zu pieces worn stay (put-on %d of 2; load_picks, 0.42.7, "
         "not tried in the game yet)", who_name(who), names(off).c_str(), worn.size(), s.puts);
}
}  // namespace load_picks
