// "The nearest person" in F5 (Someone's look, every Copy, NPC variants, the walk, Any person): a bird or a dog is nobody.
//
// The game keeps its animals in one list with its people, and whoever of that list stood nearest was taken. An animal that
// stood closer than the person meant was "the nearest person" then. It wears nothing that can be read, so F5 answered that
// this person could not be checked as an adult, with the person meant right beside it.
// Seen in a log: the one taken was of a model the game itself does not count as human. In the same logs the game counts 113
// models as human and 29 as not, no model as both, and none of the 29 is on the list of people.
//
// So the game is asked. Only a clear "no" counts, and only while it says "yes" about the player: an answer that cannot be had
// changes nothing. The adult check comes after this and stays what it was: whoever is taken goes through it, and when the
// nearest person is refused, nobody else is taken instead.
//
// GUESS: nobody has pressed it in the game with an animal closer than a person. modmee.ini near_human=0: as 0.42.6.
int is_human(vise::NativeHandle h)  // 1 yes, 0 no, -1 the game did not answer
{
    vise::NativeCall nc{};
    nc.push_handle(h);
    return h.valid() && call(0x566D8862467FF9E2ULL, nc) ? (nc.return_bool() ? 1 : 0) : -1;  // IS_PED_HUMAN
}
bool near_animal(vise::NativeHandle player, vise::NativeHandle g, uint64_t model, float distance)
{
    if (!g_cfg.near_human || is_human(g) != 0 || is_human(player) != 1)
        return false;
    static std::map<uint64_t, double> said;  // one line in five seconds for each kind of animal: a press can walk the list a dozen times
    double& at = said[model];
    if (at <= 0 || g_now < at || g_now - at > 5) {
        at = g_now;
        logf("nearest person: model %016llx, %.1f m away, is an animal for the game - passed over", static_cast<unsigned long long>(model), distance);
    }
    return true;
}
