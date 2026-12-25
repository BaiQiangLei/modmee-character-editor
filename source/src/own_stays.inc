// 0.42.7: Jason keeps his beard and his tattoos after Undo of a person's look (own_stays; part of the look machine, before
// ol_tick).
//
// A look chosen in F5 goes onto F5's copy, and the played Jason gets it at the close. Undone before that, it never reached him:
// he still stands there in his own look. The close dresses him anew all the same, and that way back had no list of his own
// pieces, so his body came from the mod's own table: no beard, not its colour, and not every tattoo. (The copy got all of them
// back: his pieces were read off him when the look went onto the copy.) They were gone until the game dressed him again.
//
// Now the way back takes the pieces he wears at that moment. "Jason's own look" pressed with no look on the copy is as before:
// that press is there to take what another person's look left on him, and only the table can do that.
namespace own_stays {
bool undone = false;  // F5's copy got his own look back from a person's, and the played one was never given a look

// His way back is through. On the copy: the pieces put aside for it are proof that a look was on it.
void came_back(const std::vector<Item>& own)
{
    undone = g_subj.on && !g_ol_real_model && !own.empty();
}
// The outfit for his own way back at the close: all that he wears now. Empty when the look did reach him, or when what he wears
// is no whole body of his own; then it is put together as before.
std::vector<Item> outfit(const std::vector<Item>& worn)
{
    if (!g_cfg.own_stays || !undone || !g_ol_backing_real)
        return {};
    auto want = reset_outfit(OL_JASON, body_preset::before_look(OL_JASON, worn), worn);
    if (!want.empty() && g_ol.reset_clothes.empty())
        logf("whole look: the look never reached him - the %zu pieces he wears stay, his beard and tattoos too "
             "(own_stays=1, GUESS, not tried in the game yet)", want.size());
    return want;
}
}  // namespace own_stays
