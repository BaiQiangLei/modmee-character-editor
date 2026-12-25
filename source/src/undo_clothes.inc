// 0.42.7: Undo of a person's whole look gives F5's copy of Jason his own clothes back too (undo_clothes; part of the look
// machine, before ol_tick).
//
// A whole look brings its person's clothes. Undone in F5, his own head and body came back, but the clothes of that way back
// are read off the body it works on, and that was the copy in the other man's shirt. So F5 showed Jason in that shirt until it
// closed, "Save current character" wrote the shirt down, and the next look took it for his own. Jason himself never wore it.
//
// Now the copy takes off what the look brought and puts on what it wore before (own_cloth, noted when the look went on). Only
// when all of that is certain: the look never reached Jason, he wears none of its clothes, and nothing was chosen on the
// Clothes page since. Otherwise it is as before.
//
// The other half (own_clothes_back): the look did reach Jason, and "Back to the original Jason" or "Jason's own look" takes it
// off. He got his own body back, but the clothes on it stayed the other person's, on him and on F5's copy, while F5 said
// "clothes: his own". And when the person of that look had left the game's memory meanwhile (a few more looks tried on in F5),
// the game put none of their clothes on him: he stood in the street with nothing on. Now what the look brought comes off, and
// what he wore before it goes back on. What he put on since (a hat out of the item wheel, another outfit) stays.
std::map<int, std::vector<Item>> wardrobe_clothes();  // creator.inc: the clothes chosen in F5
bool gt_preview_piece(const Item& i);                 // dressgate.inc: a garment
namespace undo_clothes {
// The look was on him. `worn` as it is when nothing of it is left on this body and it has clothes of its own.
std::vector<Item> before_look(const std::vector<Item>& worn)
{
    const OlState& o = g_ol;
    if (!g_cfg.own_clothes_back || g_subj.cross || !o.cloth_model || o.own_cloth.empty())
        return worn;
    const auto brought = [&](const Item& i) {  // by the look on this body, or by the one on Jason himself
        const auto by = [&](uint64_t model) { return model && contains(person_cloth(model), i.h); };
        return by(o.cloth_model) || by(o.model) || by(g_ol_real_model) || contains(o.brought, i.h);
    };
    std::vector<Item> out, since;
    size_t theirs = 0;
    bool own_on = false;
    for (const auto& i : worn) {
        if (!gt_preview_piece(i))
            out.push_back(i);
        else if (std::find(o.own_cloth.begin(), o.own_cloth.end(), i) != o.own_cloth.end())
            own_on = true;
        else if (brought(i))
            ++theirs;
        else
            since.push_back(i);
    }
    const auto taken = [&](const Item& i) {  // he put something else of that kind on since
        const int kind = wd_kind_of(i.h);
        return kind >= 0 && std::any_of(since.begin(), since.end(), [&](const Item& s) { return wd_kind_of(s.h) == kind; });
    };
    if (!theirs && (own_on || std::any_of(o.own_cloth.begin(), o.own_cloth.end(), taken)))
        return worn;
    size_t back = 0;
    for (const auto& i : o.own_cloth)
        if (!taken(i))
            out.push_back(i), ++back;
    out.insert(out.end(), since.begin(), since.end());
    if (o.reset_clothes.empty())
        logf("whole look: his own look again - %zu garments of the look come off %s, %zu he wore before it go back on, %zu put on since stay "
             "(own_clothes_back=1, GUESS, not tried in the game yet)", theirs, g_subj.on ? "the editor's copy" : "him", back, since.size());
    return out;
}
// What the copy wears, with his own clothes in place of the ones the look brought. `worn` as it is when there is nothing to do.
std::vector<Item> own(const std::vector<Item>& worn)
{
    const OlState& o = g_ol;
    if (g_ol_real_model)
        return before_look(worn);
    if (!g_cfg.undo_clothes || !g_subj.on || g_subj.cross || g_ol_backing_real || !o.cloth_model || o.own_cloth.empty())
        return worn;
    const auto real = real_player_ped();
    const auto street = real.valid() && exists(real) ? capture(real) : std::vector<Item>{};
    const auto has = [](const std::vector<Item>& l, const Item& i) { return std::find(l.begin(), l.end(), i) != l.end(); };
    if (street.empty())
        return worn;
    for (const auto& [kind, row] : wardrobe_clothes()) {  // (an empty row: that kind was taken off)
        const int k = kind;
        const auto& before = o.own_cloth;
        if (row.empty() ? std::any_of(before.begin(), before.end(), [&](const Item& i) { return wd_kind_of(i.h) == k; })
                        : !std::all_of(row.begin(), row.end(), [&](const Item& i) { return has(before, i); }))
            return worn;  // chosen since the look went on
    }
    auto mine = o.own_cloth;
    for (const auto& i : street)  // a garment the look machine does not take for clothing: he still wears it
        if (gt_preview_piece(i) && !ol_clothing(i.h) && !contains(mine, i.h))
            mine.push_back(i);
    std::vector<Item> out;
    size_t brought = 0;
    for (const auto& i : worn) {
        if (!gt_preview_piece(i)) {
            out.push_back(i);
        } else if (!has(mine, i)) {
            if (has(street, i))
                return worn;  // he wears it himself: not the look's, or the look did reach him
            ++brought;
        }
    }
    if (!brought)
        return worn;
    out.insert(out.end(), mine.begin(), mine.end());
    if (o.reset_clothes.empty())
        logf("whole look: undone in F5 - %zu garments of %s come off the copy, his own %zu go back on "
             "(undo_clothes=1, GUESS, not tried in the game yet)", brought, o.label.c_str(), mine.size());
    return out;
}
}  // namespace undo_clothes
