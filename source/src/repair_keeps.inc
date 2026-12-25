// repair_keeps_beard (0.42.7): "Repair body" and the automatic body repair leave Jason his beard, its colour and his tattoos, and
// Lucia her tattoos. Read in after story_repair.inc, whose tick asks once per repair.
//
// The repair builds the body anew from the table of a fresh game (story_body.inc). story_restore() takes over what the game's shops
// and salons list: hair and its colour, eyebrows, make-up, nails, tattoos, piercings. A beard and its colour were not in it at all,
// and neither was a tattoo that no shop lists. They went, and Jason got the stubble of a fresh game. Issue #29, a player's log of
// 0.31.5: 44 pieces before "Repair body", 39 after, the colour of his beard gone until the next start of the game.
//
// What the repair is there for must still go: a beard or a tattoo that another person's look left on him. The game itself tells the
// two apart: it writes a character's look down (the stored appearance). What stands in there, beside a body of his own, is his, and
// it is what he gets at the game's next dress anyway. So that is what the repair puts on; a piece of a shop that he wears and the
// game has not written down yet stays too. F5's own choices go over it at the dress gate, as over every outfit.
// GUESS: not tried in the game yet.
namespace repair_keeps {
using Row = std::vector<Item>;
constexpr int BEARD = 33, BEARD_DYE = 34, INK = 38;  // wardrobe kinds
// Jason in a fresh game wears these three where a beard of the salon has its parts. The first one sits in the beard's own place.
constexpr uint32_t CHIN = 0x8580b9d6, STUBBLE[] = {CHIN, 0x5d08bce5, 0x55a08b23};

bool stubble(uint32_t h) { return std::find(std::begin(STUBBLE), std::end(STUBBLE), h) != std::end(STUBBLE); }
bool stubble_place(uint32_t h)
{
    const uint32_t at = story_body::place(h);
    return at && std::any_of(std::begin(STUBBLE), std::end(STUBBLE), [&](uint32_t s) { return story_body::place(s) == at; });
}
// the pieces this is about; the rest of the body is the table's, as before
bool asked_for(uint32_t who, uint32_t h)
{
    if (!h || in(zt::CHILD_ITEMS, h) || story_body::essential(story_body::place(h))) return false;
    const int k = wd_kind_of(h);
    return k == INK || (who == PERSCHAR_JASON && (k == BEARD || k == BEARD_DYE || stubble_place(h)));
}
// one place, one piece; tattoos may lie over each other
bool same_place(uint32_t a, uint32_t b)
{
    if (a == b) return true;
    const uint32_t at = story_body::place(a);
    return at && at == story_body::place(b) && wd_kind_of(a) != INK && wd_kind_of(b) != INK;
}
struct Kept {
    Row row;
    int worn = 0, saved = 0;  // how many of his own pieces stay as he wears them, how many come from what the game has written down
};
// worn: what he wears now. saved: the look the game keeps for him, empty when it is not known or not a body of his own.
// want: the repair's outfit.
Kept with_his_own(uint32_t who, const Row& worn, const Row& saved, const Row& want)
{
    Kept out;
    out.row = want;
    Row his;
    const auto taken = [&](uint32_t h) { return std::any_of(his.begin(), his.end(), [&](const Item& i) { return same_place(i.h, h); }); };
    bool newer[INK + 1] = {};  // kinds with a piece that the game has not written down yet: it replaces the one it has
    for (auto i = worn.rbegin(); i != worn.rend(); ++i) {  // from the end: the last piece wins a place
        if (!asked_for(who, i->h) || taken(i->h)) continue;
        if (!contains(saved, i->h)) {
            const int k = wd_kind_of(i->h);
            if (stubble(i->h) || !wd_piece_of_item(i->h) || g_old.count(i->h) || contains(g_src_items, i->h) || contains(g_ol.items, i->h))
                continue;
            if (k == BEARD || k == BEARD_DYE) newer[k] = true;
        }
        his.push_back(*i), ++out.worn;
    }
    std::reverse(his.begin(), his.end());
    for (const Item& i : saved) {
        const int k = wd_kind_of(i.h);
        if (!asked_for(who, i.h) || taken(i.h) || ((k == BEARD || k == BEARD_DYE) && newer[k]) || (stubble(i.h) && newer[BEARD])) continue;
        his.push_back(i), ++out.saved;
    }
    for (const Item& i : his) {
        std::erase_if(out.row, [&](const Item& o) { return same_place(o.h, i.h); });
        out.row.push_back(i);
    }
    // The fresh game's stubble only where he has it: by what he wears when that is newer, else by what the game has written down.
    if (who == PERSCHAR_JASON && (newer[BEARD] || !saved.empty()))
        std::erase_if(out.row, [&](const Item& o) {
            return stubble(o.h) && !contains(saved, o.h) && (o.h == CHIN || !contains(worn, o.h));
        });
    if (want.empty() || out.row.size() > 255 || !story_body::own(who, story_body::inspect(out.row))) return {want};
    return out;
}
// story_repair_tick's question: a script tick, the game's functions may be called
void ask(uint32_t who, const Row& worn, Row& want)
{
    if (!g_cfg.repair_keeps_beard || want.empty()) return;
    Row saved = orig_stored(who, ORIG_APPEARANCE);
    if (!story_body::own(who, story_body::inspect(saved))) saved.clear();
    auto kept = with_his_own(who, worn, saved, want);
    if (kept.row == want) return;
    logf("body repair: %s's beard, its colour and tattoos stay as the game has them written down: %d pieces as worn, %d put back, "
         "%zu -> %zu pieces in all (repair_keeps_beard=1, GUESS, not tried in the game yet)", orig_name(who), kept.worn, kept.saved,
         want.size(), kept.row.size());
    want = std::move(kept.row);
}
struct Arm {
    Arm() { g_repair_keeps = ask; }
} arm;
}  // namespace repair_keeps
