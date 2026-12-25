// GUESS bed_look (0.42.7, modmee.ini bed_look=0: as 0.42.6): read from players' logs and from the code, not tried in the
// game yet. A game saved in bed loads straight into bed. No street outfit goes on there (activity_holds_target), and the
// whole round of the look rests as well. After a load that was too much, because the look still needed that round:
//   - It was on its way into memory. The bed waited for the look, and the look for the end of the bed: Lucia had her own
//     body until she got up, 38.6 s and 31.9 s in two players' logs.
//   - Its person left memory with the load. Nobody asked for them again before the end of the bed, and the one try of the
//     bed was refused (9.9 s and 7.7 s in a third log; 2 s after the bed they were back).
//   - A copied head whose person came in a moment too late was left out until the end of the bed (#80). With a copied body,
//     or a hairstyle of somebody else, whose person was late, the game refused the whole outfit, by the same code.
//   - The look's own body and face values and the size are started by that round and held every frame after it.
// Now the look goes on coming in while they sleep. Those steps ask the game for memory and read files, they dress nobody. When
// something the bed's outfit had to do without is there, activity_tick puts that outfit - the game's sleepwear over the
// chosen body - together and on once more: once for each such moment, never on a timer.
namespace body_preset { bool resident(uint64_t m); }
namespace bed_look {
struct Have {  // what of the chosen look can go on now
    bool look = false, person = false, face = false, body = false;
    int back = 0;    // how often the person of Lucia's look came back into memory
    int owners = 0;  // how many of the people whose pieces are worn are in memory
    bool operator==(const Have&) const = default;
    const char* news(const Have& before) const  // "": nothing that was not there before
    {
        if (look && !before.look) return "her look is ready";
        if (look && back != before.back) return "the person of her look is back in memory";
        if (person && !before.person) return "the person of his look is in memory";
        if (face && !before.face) return "the person of the copied head is in memory";
        if (body && !before.body) return "the person of the copied body is in memory";
        if (owners > before.owners) return "one more person whose pieces are worn is in memory";
        return "";
    }
};
Have have(uint32_t who)
{
    Have h;
    if (!g_cfg.bed_look)
        return h;
    if (who == PERSCHAR_LUCIA && g_cfg.enabled && g_stage == Stage::Ready && !g_src_items.empty())
        h.look = true, h.back = g_back_gen;
    if (who == PERSCHAR_JASON && ol_on() && g_ol.who == who)
        h.person = wd_hold_look(who) == 2;
    if (!g_wear.empty()) {
        wd_hold_set(g_wear);  // as gt_tick does a moment later: asks for them, and notes who is there
        for (const auto& [model, owner] : g_wd_owner)
            h.owners += owner.in && owner.last == g_now;
    }
    h.face = g_wear.face.on() && wd_face_ready(g_wear.face);
    h.body = body_preset::active.id.body && body_preset::resident(body_preset::active.id.body);
    return h;
}
// Her look went on in bed: its own body and face values too, as activity_tick does it for Jason's.
void shape(uint32_t who, uintptr_t actor)
{
    if (!g_cfg.bed_look || who != PERSCHAR_LUCIA || !g_cfg.enabled || g_stage != Stage::Ready || g_src_dofs.empty() ||
        g_shape_hold || !g_cfg.shape || !g_shape_ok)
        return;
    g_shape_base = &g_src_dofs;
    g_shape_hold = actor;
}
// The size: set once on a new body, held every frame from then on, in bed too.
void size(uint32_t who, uintptr_t p)
{
    if (!g_cfg.frame || !p || p != player_ptr() || g_cc_who != who)
        return;
    if (who == PERSCHAR_LUCIA) {
        float own = 0;
        if (g_cfg.enabled) {
            if (g_stage == Stage::Ready && g_frame_ped != p)
                frame_apply(p);
        } else if (g_cc_size > 0 && frame_set(p, std::clamp(g_cc_size, CC_MIN_SIZE, CC_MAX_SIZE) - 1.f, &own) && g_frame_ped != p) {
            g_frame_ped = p;
            g_lucia_w1 = g_lucia_w2 = own != 0 ? own : -0.058f;  // what frame_restore gives back, as in the round
        }
    } else if (g_cc_size > 0 && g_other_size > 0 && g_other_frame_ped != p) {
        g_other_want = cc_other_frame(g_other_size) - 1.f;
        frame_set(p, g_other_want);
        g_other_frame_ped = p;
    }
}
// From tick(), in place of the whole round, while the played one sleeps or has a shower. true: her look is still on its way,
// and the step that waits for it may go on. That step gives a look up after 25 s; in bed the look keeps waiting, as before.
bool step()
{
    if (!g_cfg.bed_look || g_subj.on || !who_fresh())
        return false;
    size(g_who_played, real_player_ptr());
    if (g_who_played != PERSCHAR_LUCIA || !g_cfg.enabled || coll_valid(g_pending))
        return false;
    if (g_stage == Stage::Ready)
        keep_src();
    return g_stage == Stage::WaitModel && (src_default() || g_now - g_src_since <= 25 || src_resident());
}
}  // namespace bed_look
