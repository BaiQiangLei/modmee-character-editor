// one_place.inc: a piece the game does not show because a later one took its place on the body is no reason to dress her
// again (0.42.7; GUESS, one_place=1, not tried in the game yet; 0 = as 0.42.6). Included by plugin.cpp, asked by the step
// that keeps Lucia in the chosen look.
//
// Where two pieces of one outfit want the same place of the body, the game keeps the later one of the list. The logs players
// sent say so: none of the 3,179 different outfits read back there had two pieces in one place, and of 25 pieces that did not
// go on beside such a rival 23 stood before it in the list. Modmee asks for both, for example for a necklace chosen in F5
// after the body chain of the look's person. It then missed the chain and put the whole outfit on three times in a row:
// within half a second to two and a half seconds on F5's model, within four and a half seconds on Lucia herself (14 of the
// 18 times "3 tries did not stick" since 0.40.0 are of this kind). modmee_noshow.txt then kept the chain as a piece that does
// not show, but only until it was visible once, for example with the necklace taken off: after that it began again.
//
// Now the piece counts as covered while a later one in its place is worn. The list the game gets stays the same, only the
// second and third time fall away. When the later piece is taken off, the covered one is missed again and goes on. Left as
// it was: heads and the body's own parts, sets that take more than one place, a piece without a known place, a rival that
// stands before it in the list or is not worn, and any outfit with a piece on that should not be there.
namespace one_place {
// A body chain and a necklace have a place each, yet the game never showed both: 49 different outfits in those logs asked for
// the two together, and none of the outfits read back had them.
constexpr uint32_t CHAIN = 0x30A19102u, NECKLACE = 0x284F1925u;
uint32_t of(uint32_t h)
{
    uint32_t place = wd_slot(h);  // what the game's own files say, some seconds into the game; before that what is known since long
    if (!place)
        place = appearance_slots::baked_slot(h);
    return place == CHAIN ? NECKLACE : place;
}
// the piece that keeps m from showing (0: none is known)
uint32_t rival(const std::vector<Item>& now, const std::vector<Item>& want, const Item& m)
{
    if (in(zt::HEADS, m.h) || m.h == g_src_head || is_body_mesh(m.h) || wd_places(m.h).size() > 1)
        return 0;
    const uint32_t place = of(m.h);
    size_t last = want.size();
    for (size_t i = 0; i < want.size(); ++i)
        if (want[i].h == m.h)
            last = i;
    for (size_t i = last + 1; place && i < want.size(); ++i)
        if (of(want[i].h) == place && contains(now, want[i].h))
            return want[i].h;
    return 0;
}
// Nothing is on that should go, and every piece she lacks is covered.
bool covered(const std::vector<Item>& now, const std::vector<Item>& want, const std::vector<Item>& missing, const std::vector<Item>& extra)
{
    if (!g_cfg.one_place || missing.empty() || !extra.empty())
        return false;
    std::string pairs;
    for (const auto& m : missing) {
        const uint32_t by = rival(now, want, m);
        if (!by)
            return false;
        char b[32];
        snprintf(b, sizeof b, " %08x by %08x,", m.h, by);
        pairs += b;
    }
    static std::string said;
    if (pairs != said) {
        said = pairs;
        logf("look: covered by a later piece in the same place of the body:%s she is not dressed again for it (one_place=1, GUESS: not tried in the game yet)", pairs.c_str());
    }
    return true;
}
}  // namespace one_place
