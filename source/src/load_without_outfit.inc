// A saved person whose outfit the game does not give (0.42.9, switch load_without_outfit).
//
// NPC variants saves a person with their own pieces and with the number of the outfit these were in, and F5's copy of them is
// asked for in that outfit (creator.inc, spawn_outfit.inc). Two answers have nothing to do with the place: the game's list names
// the outfit, but the game has no record of that name for this person, or the game refuses the copy in it. Up to 0.42.8 the load
// was over then, with "Try again in free roam". Their own pieces go on over whatever the copy comes in (prepare), so the person is
// asked for once more without an outfit, and the game picks one. The outfit of the file stays theirs: it is still asked for,
// because their pieces come from it, and it is what a save writes. The copy stays unseen until it has gone through the same check
// for adults as ever.
//
// A number the list does not name was never a fault: start() asks without an outfit then (tests/load_without_outfit.py). And
// somebody from the page's list of outfits has no pieces of their own: nobody in other clothes in their place, only words that help.
// load_without_outfit=0: as in 0.42.8.
namespace variants {
// Is it the outfit that the game does not know for this person?
bool outfit_unknown(uint64_t model,uint32_t kit)
{
    uint64_t cell[2];
    return kit && !outfit_cells(model,kit,cell).empty();
}
// True: the copy is to be asked for again, without an outfit. Once for a person (start() sets ui.bare back).
bool ask_without(CcDoll& d,const std::string& why)
{
    if (!g_cfg.load_without_outfit || ui.bare || !g_npc.worn_kit || ui.target.outfit.empty()) return false;
    logf("stand-in: no copy of model %016llx in outfit %08x (%s) - asked for once more without an outfit, the %zu saved pieces go on it (load_without_outfit=1, not tried in the game yet)",
         static_cast<unsigned long long>(ui.target.model),g_npc.worn_kit,why.c_str(),ui.target.pieces().size());
    ui.bare=true;
    d.at=g_now;
    d.st=CcDoll::Ask;
    return true;
}
} // namespace variants
