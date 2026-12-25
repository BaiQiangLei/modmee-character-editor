// outfit_watch.inc - reports #103 and #99: after glasses, a hat or a mask from the item wheel no other outfit can be chosen
// any more. No log so far tells which of two things happens then: the game asks for the new clothes and the mod does not put
// them on, or the game asks for nothing at all. This file only writes lines into modmee.log, so that the next log can tell. It
// changes nothing in the game.
// A moment after each outfit the game has asked for, the garments the played character wears are compared with the garments of
// that request: one line says "wears the N garments", or which are missing and which are on instead.
struct OutfitWatch {
    static constexpr double WAIT = 1.5;    // s after the request: an outfit of ours that has to load first is on by then
    static constexpr double LOAD = 12.0;   // s at most, while one is still on its way
    static constexpr double SETTLED = 10;  // s after F5 closed: a set chosen there is on by then, or something is wrong
    uint32_t who = 0, gen = 0;             // the outfit looked at or waited for (GtGame::gen)
    double at = -1;                        // when it was asked for; under 0: nothing to look at
    uint32_t tops = 0;                     // g_gt_tops at the last line about them
    double top_next = 0, since = -1;       // the next such line; since when a set from F5 waits to be seen on the body
    bool told = false;

    struct Answer {
        std::vector<Item> asked, worn, missing, instead;
        bool all() const { return missing.empty() && instead.empty(); }
    };
    // Garments only (companion_clothes): head, body, hair and make-up are the mod's to choose.
    static Answer compare(const std::vector<Item>& game, const std::vector<Item>& body)
    {
        Answer a{companion_clothes(game), companion_clothes(body), {}, {}};
        for (const auto& i : a.asked)
            if (!contains(a.worn, i.h))
                a.missing.push_back(i);
        for (const auto& i : a.worn)
            if (!contains(a.asked, i.h))
                a.instead.push_back(i);
        return a;
    }
    static std::string list(const std::vector<Item>& row)
    {
        std::vector<uint32_t> hs;
        for (size_t i = 0; i < row.size() && i < 6; ++i)
            hs.push_back(row[i].h);
        std::string s = hs.empty() ? "none" : wd_names(hs);
        if (row.size() > hs.size())
            s += " and " + std::to_string(row.size() - hs.size()) + " more";
        return s;
    }
    // The game puts single pieces on top of an outfit without a new one (gt_cb leaves them to it): which one came last
    void single_pieces()
    {
        const uint32_t n = g_gt_tops.load();
        if (n == tops || g_now < top_next)
            return;
        const uint64_t last = g_gt_top_last.load();
        gt_say("outfit check (#99): the game itself put %u single piece%s on top, the last one %s (%08x)", n - tops, n - tops == 1 ? "" : "s",
               wd_names({uint32_t(last)}).c_str(), uint32_t(last));
        tops = n;
        top_next = g_now + 2;
    }
    // While a set chosen in F5 is not confirmed on the body, the game's outfits without a head and a body do not bring
    // their clothes along (retain_layers). That should be over in a moment.
    void from_editor(uint32_t played)
    {
        if (!g_game_layers.same(played, real_player_ptr(), g_load_over_gen) || !g_game_layers.edited) {
            if (told)
                gt_say("outfit check (#103): the clothes chosen in F5 no longer wait to be seen on the body, after %.0f s", g_now - since);
            since = -1;
            told = false;
        } else if (since < 0) {
            since = g_now;
        } else if (!told && g_now - since > SETTLED) {
            told = true;
            gt_say("outfit check (#103): the clothes chosen in F5 still wait to be seen on the body, %.0f s after it closed", g_now - since);
        }
    }
    // From the gate's tick
    void tick()
    {
        const uint32_t played = g_who_played;
        if (g_cc.open || g_subj.on || g_bs_on || g_pe.on || g_gt_test || g_load_now || shower_active(played) || !who_fresh() ||
            gt_who_of(real_player_ptr()) != played) {
            at = since = -1;
            told = false;
            return;
        }
        single_pieces();
        from_editor(played);
        const auto it = g_gt_game.find(played);
        if (it == g_gt_game.end())
            return;
        const GtGame& g = it->second;
        if (who != played || gen != g.gen) {  // a newer outfit of the game's: the one before is not looked at any more
            who = played;
            gen = g.gen;
            at = g.from_game ? g.at : -1;
        }
        if (at < 0 || g_now - at < WAIT || (g_gt_pend >= 0 && g_now - at < LOAD))
            return;
        const bool waiting = g_gt_pend >= 0;
        at = -1;
        const auto me = real_player_ped();
        if (!me.valid() || !exists(me) || bs_is_body(me))
            return;
        const auto body = capture(me);
        if (body.empty())
            return;
        const auto a = compare(g.pieces, body);
        const char* name = played == PERSCHAR_JASON ? "Jason" : "Lucia";
        if (a.all()) {
            gt_say("outfit check (#103): %s wears the %zu garments the game asked for", name, a.asked.size());
            return;
        }
        gt_say("outfit check (#103): %s does NOT wear the outfit the game asked for (%zu garments, %zu are worn) - missing: %s - instead: %s - "
               "clothes chosen in F5 still count %d, a whole look %d, without a body %d, an outfit still loading %d, from the item wheel %d",
               name, a.asked.size(), a.worn.size(), list(a.missing).c_str(), list(a.instead).c_str(), g_game_layers.edited,
               full_pick(played, played == PERSCHAR_JASON ? g_ol.model : g_cfg.src_model), g.stripped_on != 0, waiting, g_wheel_picked);
    }
};
OutfitWatch g_outfit_watch;
