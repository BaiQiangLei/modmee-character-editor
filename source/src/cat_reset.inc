// ------------------------------------------------------------------------------------------------
// cat_reset.inc - ui2 (12-11): a category's Default card. Lucia and Jason: the pieces of that kind in the game's default
// outfit of a fresh body of theirs (orig.inc's "default" list, read only - orig_fresh took it); hair, beard and brows
// with none of that kind in it: their own again. A person of the world: their own (the pick of the kind comes off).
// The other categories stay as they are. No default outfit known yet: their own again, and the note says so.
// ------------------------------------------------------------------------------------------------
// the default outfit's pieces of kind k (false: no default outfit known for the one in the editor)
bool cr_default_list(int k, std::vector<Item>& out)
{
    out.clear();
    if (g_pe.on || (g_cc_who != PERSCHAR_LUCIA && g_cc_who != PERSCHAR_JASON) || k < 0 || k >= WD_N)
        return false;
    const OrigKeep& o = orig_read(g_cc_who);
    if (o.deflt.empty())
        return false;
    for (const Item& x : o.deflt)
        if (wd_kind_of(x.h) == k)
            out.push_back(x);
    return true;
}
inline bool cr_hairy(int k) { return k >= 31 && k <= 35; }
bool cr_same(std::vector<Item> a, std::vector<Item> b)
{
    auto lt = [](const Item& x, const Item& y) { return x.h != y.h ? x.h < y.h : x.v < y.v; };
    std::sort(a.begin(), a.end(), lt);
    std::sort(b.begin(), b.end(), lt);
    return a == b;
}
// #100 (game_jewels): over another person's look nothing led back to the jewellery Lucia or Jason have on in the game. With
// nothing picked the look's own shows (a nose ring), None is nothing, and Default is what a fresh Lucia wears: always the gold
// earrings. The card "In the game" behind Default is what the game itself puts on them now, from the list dressgate.inc keeps
// of its last outfit. Not there when that is the same as Default, or nothing.
bool cr_game_list(int k, std::vector<Item>& out)
{
    out.clear();
    if (!g_cfg.game_jewels || (k != 39 && k != 40) || g_pe.on || g_cc_who != g_who_played)
        return false;
    const auto* look = salon_look(g_cc_who);
    const auto game = g_gt_game.find(g_cc_who);
    if (!look || game == g_gt_game.end())
        return false;
    for (const Item& x : game->second.pieces)
        if (wd_kind_of(x.h) == k && !contains(*look, x.h))
            out.push_back(x);
    std::vector<Item> d;
    return !out.empty() && !(cr_default_list(k, d) && cr_same(out, d));
}
void cr_game_put(int k)
{
    std::vector<Item> d;
    if (!cr_game_list(k, d))
        return;
    WearSet& w = wd_cur();
    wd_note_was(w, k);
    gt_note_pick(w, k, g_cc_who);
    w.kinds[k] = d;
    wd_kind_changed(k, std::string(WD_SHORT[k]) + ": what " + wd_who() + " has on in the game", true);
    logf("wardrobe: %s - %zu piece(s) %s has on in the game go on over the look (game_jewels=1)", WD_SHORT[k], d.size(), wd_who().c_str());
}
// the kind is at its default now (the card's ON NOW)
bool cr_default_on(const WearSet& w, int k)
{
    std::vector<Item> d;
    if (k >= CR_GAME)
        return cr_game_list(k - CR_GAME, d) && w.has(k - CR_GAME) && cr_same(w.kinds.at(k - CR_GAME), d);
    if (!cr_default_list(k, d) || (cr_hairy(k) && d.empty()))
        return !w.has(k);
    return w.has(k) && !w.partial(k) && cr_same(w.kinds.at(k), d);
}
// the card's second line
std::string cr_default_word()
{
    std::vector<Item> d;
    if (g_pe.on)
        return g_pe.label + "'s own";
    return std::string(g_cc_who == PERSCHAR_JASON ? "Jason" : "Lucia") + (cr_default_list(0, d) ? "'s original" : "'s own");
}
void cr_default(int k)
{
    if (k >= CR_GAME)
        return cr_game_put(k - CR_GAME);
    if (k < 0 || k >= WD_N)
        return;
    WearSet& w = wd_cur();
    const std::string who = wd_who();
    std::vector<Item> d;
    const bool known = cr_default_list(k, d);
    if (!known || (cr_hairy(k) && d.empty())) {  // their own again (a person; hair with none in the outfit; no outfit known)
        if (!w.has(k)) {
            g_cc_note = std::string(WD_SHORT[k]) + ": " + who + "'s own already.";
            return;
        }
        w.forget(k);
        wd_kind_changed(k, std::string(WD_SHORT[k]) + ": " + who + "'s own again" +
                           (!known && !g_pe.on ? " (their default outfit is not known yet: it is taken the first time the editor makes their copy)" : ""), true);
        logf("ui2: Default for %s - %s's own (%s)", WD_SHORT[k], who.c_str(), known ? "none of the kind in the default outfit" : g_pe.on ? "a person" : "no default outfit known");
        return;
    }
    if (w.has(k) && !w.partial(k) && cr_same(w.kinds.at(k), d)) {
        if (wd_retry_wrist_default(k))
            return;
        g_cc_note = std::string(WD_SHORT[k]) + ": " + who + "'s original already.";
        return;
    }
    wd_note_was(w, k);
    gt_note_pick(w, k, g_cc_who);
    if (k == 38) w.tattoo_off.clear();
    w.kinds[k] = d;
    wd_kind_changed(k, std::string(WD_SHORT[k]) + ": " + who + "'s original" + (d.empty() ? " (nothing of it)" : ""), true);
    logf("ui2: Default for %s - %zu piece(s) from %s's default outfit", WD_SHORT[k], d.size(), who.c_str());
}
// The kind goes to its default without a note: the shared "Return to Defaults" row (creator.inc) calls it for the kind in
// view, or for every kind of an outfit, and says wd_changed once. 0: there already, 1: their own again, 2: the default
// outfit's pieces of the kind (none of the kind in it: the kind is empty).
int cr_apply(int k)
{
    if (k < 0 || k >= WD_N)
        return 0;
    WearSet& w = wd_cur();
    std::vector<Item> d;
    const bool known = cr_default_list(k, d);
    if (!known || (cr_hairy(k) && d.empty())) {
        if (!w.has(k))
            return 0;
        w.forget(k);
        return 1;
    }
    if (w.has(k) && !w.partial(k) && cr_same(w.kinds.at(k), d))
        return 0;
    wd_note_was(w, k);
    gt_note_pick(w, k, g_cc_who);
    if (k == 38) w.tattoo_off.clear();
    w.kinds[k] = d;
    return 2;
}
