// The outfit a person is asked for in (0.42.7, #51 and #113, switch outfit_by_name).
//
// The call that makes a person takes the outfit as one record: a name, the set of outfits that name is from, and a word that
// says how the name is meant. Read in the game, build 1.0.2.1: by the last four bits of the word it is the outfit of that name
// (4), or any one out of the collection of that name (2 and 3). Without a name the game picks an outfit for the model. Up to
// 0.42.6 the number of an outfit went out without a set and as the name of a collection. There is no such collection, so the
// game refused everybody who was asked for in an outfit ("spawn refused: status 7"): the other people of a group on the People
// page (group_pick.inc), the outfits of the page NPC variants, and a saved person whose outfit the game lists (creator.inc).
//
// The game itself gives the record for "this outfit of this model": model_outfit_id, which hold_outfit loads the outfit with.
// Seen right in the game on 24 December 2026 for the other people of a group. The page NPC variants and a saved person go the
// same way and were not tried yet. outfit_by_name=0: the call of 0.42.6.
//
// "": the cells hold the record, or 0 and 0 with the switch off. Anything else says why there is none, and nothing is asked.
std::string outfit_cells(uint64_t model, uint32_t kit, uint64_t (&cell)[2])
{
    cell[0] = cell[1] = 0;
    if (!g_cfg.outfit_by_name)
        return {};
    if (!g_wear_ok)
        return "this version of the game cannot be asked for an outfit";
    const uint32_t mid = model_id_of(model);
    IdOut id{};
    if (mid == INVALID_MODEL_ID || !model_outfit_id(mid, kit, id) || id.v[0] != kit || (id.v[2] & 15) != 4)
        return "the game does not list that outfit for this model";
    cell[0] = id.v[0] | static_cast<uint64_t>(id.v[1]) << 32;
    cell[1] = id.v[2];
    return {};
}
