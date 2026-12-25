// ------------------------------------------------------------------------------------------------
// hairshape_game.inc - whose shapes hairshape.inc moves (#137, modmee.ini hair_other_body: a guess, off)
//
// rig_actor.inc finds out four times a second whether the played person, or F5's copy of them, wears a whole look of the other
// sex on their own skeleton. Exactly then, and for nobody else, the shapes hair rests on go along with the body that is drawn.
// With body_swap=1 the person has the look's own skeleton and everything fits already; an imported character, the people editor
// and a copy that is a body of the look's own person have no such answer there, so nothing happens here.
// ------------------------------------------------------------------------------------------------
EntryLater g_hs_later;
bool g_hs_tried = false;
bool hs_hook()
{
    const bool first = !g_hs_tried;
    g_hs_tried = true;
    if (first && !site_ok(S_HAIR_OWN) && !hh_hook_find("MODMEE_HAIR_HOOK3", S_HAIR_OWN) &&
        !(g_cfg.hook_chain && entry_look<HhHook>(S_HAIR_OWN, nullptr).what == Entry::Front)) {
        logf("hair shapes: off - the game's code for them is not what this version of the mod knows (another game version, or "
             "another mod changed it); hair rests on the wearer's own body, as before");
        return false;
    }
    if (first || g_hs_later.due()) {
        if (const std::string why = hh_hook_install(g_hh_hook3, S_HAIR_OWN, HH_PATCH_LEN3, "MODMEE_HAIR_HOOK3"); !why.empty()) {
            logf("hair shapes: not in place - %s", why.c_str());
            g_hs_later.failed(why);
        }
        hh_hook_attach();
        if (g_hh_hook3 && g_hh_hook3->installed)
            logf("hair shapes: on - the shapes hair rests on go along with the other body that is worn (GUESS)");
    }
    return g_hh_hook3 && g_hh_hook3->installed;
}
bool hs_fit(hairshape::Fit& f, const StSkel& s)
{
    static uintptr_t skel = 0;
    static uint32_t bones = 0;
    static int16_t at[hairshape::count];
    if (skel != s.obj || bones != s.count) {
        for (int i = 0; i < hairshape::count; ++i) {
            const int b = un_bone_idx(s.obj, st_bone_id(hairshape::joints[i].name));
            at[i] = static_cast<int16_t>(b >= 0 && b < int(s.count) ? b : -1);
        }
        skel = s.obj, bones = s.count;
    }
    std::copy(std::begin(at), std::end(at), f.bone);
    return f.good() && at[0] >= 0;  // without the head joint this is no skeleton we know
}
void hs_tick()
{
    static double due = 0, said = -1e9;
    if (!g_cfg.hair_other_body || g_bs_on || !g_cc.loaded || g_load_now) {
        hs_clear();
        return;
    }
    if (g_now < due)
        return;
    due = g_now + .1;
    const bool f5 = g_subj.on && g_cc.open;
    const uintptr_t player = real_player_ptr(), copy = f5 ? cc_doll_ptr() : 0;
    if (const uintptr_t sk = rig::active.load()) {
        const uintptr_t who = rig::bound.actor;
        StSkel s;
        hairshape::Fit f;
        f.ped = who, f.way = rig::bound.direction, f.size = player_height_override() ? cc_size_now() : 1.f;
        if (who && who == (g_subj.on ? copy : player) && hs_hook() && rd(who + 0x28, f.draw) && st_open(who, s) && s.obj == sk &&
            site_ok(S_BONE_ID_TO_IDX) && hs_fit(f, s))
            g_hs_keep[g_subj.on].now(f, g_now);
    }
    uintptr_t h[2] = {};
    if (player) rd(player + 0x28, h[0]);
    if (copy) rd(copy + 0x28, h[1]);
    const hairshape::Fit &a = g_hs_keep[0].get(player, h[0], f5, g_now), &b = g_hs_keep[1].get(copy, h[1], false, g_now);
    g_hs_player.set(a);
    g_hs_copy.set(b);
    if ((a.way || b.way) && g_now - said > 30) {
        said = g_now;
        const hairshape::Fit& f = b.way ? b : a;
        logf("hair shapes: %s wears a %s body on a %s skeleton, size %.3f, %d of %d joints - asked %u moved %u", b.way ? "F5's copy" : "the player",
             f.way > 0 ? "woman's" : "man's", f.way > 0 ? "man's" : "woman's", f.size,
             int(std::count_if(std::begin(f.bone), std::end(f.bone), [](int16_t i) { return i >= 0; })), hairshape::count,
             g_hs_asked.load(), g_hs_moved.load());
    }
}
