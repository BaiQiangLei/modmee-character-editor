// ------------------------------------------------------------------------------------------------
// body_swap_ui.inc - F5 > Settings > Look > Body swap for the other sex (body_swap in modmee.ini). Asked for in issue #137.
// Included by creator.inc right after SuSet, a line of its Settings page.
// The setting is as old as bodyswap.inc (0.25.0) and stays off by default; until 0.42.6 it could only be changed in the file.
// bodyswap.inc asks for it in every tick, so a change needs no new start of the game: while F5 is open the character always has
// the own body ("the editor" in bs_unsafe), and the other one takes over, or stays away, once F5 is closed.
// ------------------------------------------------------------------------------------------------
constexpr int SU_BODY_SWAP = 10;
extern int g_bs_rt;  // bodyswap.inc: what this run of the game has decided over the file (-1: nothing)
SuSet su_body_swap()
{
    return {"Look", "Body swap for the other sex",
            "On: a whole look of the other sex plays on that person's own body; hair and clothes sit as made. "
            "Turn it off for missions: the story does not know that body. Takes effect when you close F5.",
            1, {SU_BODY_SWAP}, {"Off", "On"}};
}
// The row shows what counts now. When the game has taken the controls back by itself twice, there are no more swaps until
// its next start, whatever the file says: the row is on Off then, and On is a new try.
void su_body_swap_press(bool on)
{
    if (on == bs_enabled())
        return;
    const int before = g_bs_rt;
    g_bs_rt = -1;
    lk_write("body_swap", on);
    load_cfg(true);
    if (g_cfg.body_swap != on) {
        g_bs_rt = before;
        g_cc_note = "Could not save the body swap setting.";
        return;
    }
    g_cc_note = on ? "Body swap is on. It takes effect when you close F5." : "Body swap is off. Your character keeps their own body.";
    logf("creator: setting 'Body swap for the other sex' -> %s", on ? "On" : "Off");
}
