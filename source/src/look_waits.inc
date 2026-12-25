// 0.42.7: a press that cannot be done while a look is on its way (look_waits; part of the editor, after lc_cancel).
//
// Jason takes one look at a time and refuses the next until that one is on him (ol_pick_blocked, ol_ask). "Back to the original"
// took everything else off all the same, said that it was done, and the look on its way came on after it, or the one he wears
// stayed. And nobody's look counts as worn while one is on its way or goes on again by itself (cc_look_now is -1), so the steps
// of "Surprise me" and of a whole look held his own look: Undo took off the look he had worn before the press.

// "Back to the original" cannot be done just now: nothing was changed, and the note says so. Asked before anything changes.
bool original_waits()
{
    if (!g_cfg.look_waits || g_pe.on || g_cc_who != PERSCHAR_JASON)
        return false;  // (Lucia takes the next look at any time)
    ol_stop_replay();  // his look going on again by itself gives way, as for a pick
    const auto me = player_ped();
    if (!ol_pick_blocked() && me.valid() && exists(me))
        return false;
    const bool coming = ol_busy() && !g_ol.read_only && g_ol.st != OlState::Back;  // it would come on all the same
    if (!coming && cc_look_now() == -1)
        return false;  // his own look: nothing of him is asked for, the rest is done at once
    g_cc_note = hv_on() ? "Still reading everyone (" + hv_status() + "): wait for it, or stop it on Saved characters."
                        : "Still loading the previous look. Try again in a moment.";
    logf("creator: back to the original - not yet (%s), nothing was changed",
         coming ? "another look is on its way" : "Jason cannot change his look now");
    return true;
}
// Whose look Undo of a "Surprise me" brings back, as in CcSnap::look (-1 their own, -3 somebody who is not on the list). Asked
// before lc_cancel: a whole look on its way has no step of its own yet, so this step goes back to before it.
int look_before_press()
{
    if (lc_unconfirmed())
        return g_lc.prior->look;
    if (g_cc_who == PERSCHAR_JASON && g_ol.who == PERSCHAR_JASON && ol_busy() && !g_ol.read_only && g_ol.st != OlState::Back) {
        const auto& people = cc_people_hashes();
        const auto at = std::find(people.begin(), people.end(), g_ol.model);
        return at == people.end() ? -3 : static_cast<int>(at - people.begin());
    }
    return cc_look_now();
}
