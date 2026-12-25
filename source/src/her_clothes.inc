// 0.42.8: "Back to the original Lucia" and "Lucia's own look" give her own clothes back too (lucia_clothes_back; used by the
// look step in plugin.cpp and by orig.inc).
//
// A whole look brings its person's clothes. When it came off, her own head and body came back, but the clothes of that way
// back are read off the body it works on, and that body stood in the other person's: she went on in Vicki's jacket, in F5 and
// in the street. Jason gets his own back since 0.42.7 (undo_clothes.inc). For Lucia nothing noted what she wore before.
//
// Now the look step notes it when a whole look goes on: what she wears in the street while she is still herself, and which
// garments the look brings. On the way back those come off and hers go on. What she put on since (a hat out of the item wheel,
// clothes chosen in F5) stays. When the game gave her another outfit meanwhile, that one is hers. After a start with a look on
// her already, the game's own record of her outfit says it (g_gt_game, dressgate.inc). When nothing says what is hers, her
// clothes stay as they are, as before.
std::map<int, std::vector<Item>> wardrobe_clothes();  // creator.inc: the clothes chosen in F5
namespace her_clothes {
using Row = std::vector<Item>;
Row brought;                 // the garments of the whole looks she has had since she last wore none of them
Row before;                  // what she wore before the first of them reached her
Row game_then;               // the clothes on the game's record at that moment
uint32_t before_load = 0;    // ... in this load
bool before_played = false;  // ... on the played Lucia (false: on F5's stand-in while Jason is played)
uintptr_t seen_on = 0;       // the body and the load of the last look step
uint32_t seen_load = 0;
double put_at = -1e9;        // her own clothes went on here
bool has(const Row& l, const Item& i) { return std::find(l.begin(), l.end(), i) != l.end(); }
bool played() { return !g_subj.on || g_subj.real_who == PERSCHAR_LUCIA; }
// Her clothes as the game last asked for them. An answer to our own list does not count: that one has the look's head.
Row record()
{
    const auto it = g_gt_game.find(PERSCHAR_LUCIA);
    if (!g_gt_on || !played() || it == g_gt_game.end())
        return {};
    const GtGame& g = it->second;
    if (!g.current(real_player_ptr(), g_load_over_gen, g_load_since) ||
        !(g.stripped_on || story_body::own(PERSCHAR_LUCIA, story_body::inspect(g.pieces))))
        return {};
    return companion_clothes(g.pieces);
}
// Her own clothes: what she wore before the look, or what the game gave her since. Empty: nothing says it.
Row mine()
{
    const bool known = !before.empty() && before_load == g_load_over_gen && before_played == played();
    auto game = record();
    if (!game.empty() && (!known || game != game_then))
        return game;
    return known ? before : Row{};
}
// The look step, before it puts a look on: `now` is what the body at `actor` wears.
void note(const Row& now, uintptr_t actor)
{
    if (!g_cfg.lucia_clothes_back || !(full_pick(PERSCHAR_LUCIA, g_cfg.src_model) || (src_cross() && !src_default())))
        return;  // (another kind of pick leaves her clothes alone)
    const bool copy = g_subj.on && actor == g_subj.ptr;
    const bool fresh = actor != seen_on || seen_load != g_load_over_gen ||
                       std::any_of(g_src_items.begin(), g_src_items.end(), [](const Item& i) { return gt_preview_piece(i) && !contains(brought, i.h); });
    if (copy && !fresh)
        return;
    seen_on = actor, seen_load = g_load_over_gen;
    Row street = now;
    if (copy && played()) {  // F5's copy can wear clothes chosen just now, or the last look: she herself says what is hers
        const auto real = real_player_ped();
        street = real.valid() && exists(real) ? capture(real) : Row{};
    }
    const Row own_now = mine();
    const auto of_a_look = [&](const Row& l) {
        return std::any_of(l.begin(), l.end(), [&](const Item& i) { return gt_preview_piece(i) && contains(brought, i.h) && !has(own_now, i); });
    };
    if (story_body::own(PERSCHAR_LUCIA, story_body::inspect(street)) && !of_a_look(street)) {
        const Row clothes = companion_clothes(street);
        if (!clothes.empty()) {
            if (clothes != before || before_load != g_load_over_gen || before_played != played())
                logf("whole look: Lucia's own %zu garments are noted for the way back (lucia_clothes_back=1)", clothes.size());
            before = clothes, game_then = record(), before_load = g_load_over_gen, before_played = played();
            if (!of_a_look(now))
                brought.clear();
        }
    }
    for (const auto& i : g_src_items)
        if (gt_preview_piece(i) && !contains(brought, i.h))
            brought.push_back(i);
}
// `worn` with her own clothes in place of the ones a look brought. As it is when there is nothing to do. tell: say it in the log.
Row own(const Row& worn, bool tell = false)
{
    if (!g_cfg.lucia_clothes_back || worn.empty())
        return worn;
    const Row hers = mine();
    if (hers.empty())
        return worn;
    const auto picked = wardrobe_clothes();
    const auto chosen = [&](const Item& i) { return std::any_of(picked.begin(), picked.end(), [&](const auto& p) { return has(p.second, i); }); };
    Row out, since;
    size_t theirs = 0;
    bool own_on = false;
    for (const auto& i : worn) {
        if (!gt_preview_piece(i))
            out.push_back(i);
        else if (has(hers, i))
            own_on = true;
        else if (contains(brought, i.h) && !chosen(i))
            ++theirs;
        else
            since.push_back(i);
    }
    const auto taken = [&](const Item& i) {  // she put something else there on since, or took that kind off in F5
        const int kind = wd_kind_of(i.h);
        const auto off = picked.find(kind);
        return (off != picked.end() && off->second.empty()) || std::any_of(since.begin(), since.end(), [&](const Item& s) {
                   const int other = wd_kind_of(s.h);
                   return s.h == i.h || (kind >= 0 && other >= 0 && gt_related(kind, other));
               });
    };
    if (!theirs && (brought.empty() || own_on || std::any_of(hers.begin(), hers.end(), taken)))
        return worn;
    size_t back = 0;
    for (const auto& i : hers)
        if ((has(worn, i) || !taken(i)) && !in(zt::CHILD_ITEMS, i.h))
            out.push_back(i), ++back;
    out.insert(out.end(), since.begin(), since.end());
    static double said = -1e9;
    static size_t said_what = 0;
    const size_t what = theirs * 65536 + back * 256 + since.size() + (g_subj.on ? 1u << 30 : 0);
    if (tell && (what != said_what || g_now - said > 5.0)) {
        said = g_now, said_what = what;
        logf("whole look: Lucia's own look again - %zu garments of the look come off %s, %zu of her own go back on, %zu put on since stay "
             "(lucia_clothes_back=1, GUESS, not tried in the game yet)", theirs, g_subj.on ? "the editor's copy" : "her", back, since.size());
    }
    return out;
}
// Her own look is going back on the played Lucia. The wardrobe builds its list from what she wears: built now, it would hold
// the look's clothes and land over hers. Ten seconds at most.
bool on_its_way()
{
    static double since = -1e9;
    static bool was = false;
    const bool now = g_cfg.lucia_clothes_back && !g_subj.on && !g_cfg.enabled && !brought.empty() &&
                     (g_own_back_real || !g_pending_reset.empty() || g_now - put_at < 0.5);
    if (now && !was)
        since = g_now;
    was = now;
    return now && g_now - since < 10.0;
}
}  // namespace her_clothes
