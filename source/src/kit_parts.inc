// kit_parts.inc: what a choice in F5 looks like on Jason is no piece of his own that came back (0.42.7; GUESS, kit_parts=1, not
// tried in the game yet; 0 = as 0.42.6). Included by wear_ui.inc, asked by the step that keeps Jason in somebody's look.
//
// Some choices show on the body as other pieces than the one asked for: the makeup "Fuchsia Glow" as four (seen in two logs that
// players sent). If Jason had such a makeup before the look went on, its parts are on the list of his own pieces too. That step
// then took them for his own look coming back and put the whole look on again, found the same four, left them alone for 20
// seconds and began anew: 25 times in one player's log, 22 to 23 seconds apart, with F5 open and closed. Nothing ended it: the
// rule for pieces that the game puts back by itself stops at three.
//
// Now such a piece does not count while F5 has something chosen in its category. The wardrobe's own step looks after those, and
// for the clothes and the changed pieces this step has left them to it all along. His face, head, torso and legs count as before,
// whatever is chosen, and so does every category where nothing is chosen or where "None" is.
namespace kit_parts {
bool of_a_pick(uint32_t h, uint32_t who)
{
    const uint32_t mine = g_cc_who ? g_cc_who : PERSCHAR_LUCIA;  // whose set F5 has at hand, as in wd_main_set_kind
    if (!g_cfg.kit_parts || !who || who != mine || story_body::essential(story_body::model_slot(h)))
        return false;
    for (const auto& [k, v] : g_wear.kinds) {
        if (v.empty() || !wd_in_kind(k, h))
            continue;
        static std::vector<uint32_t> said;  // once for each piece
        if (said.size() < 12 && std::find(said.begin(), said.end(), h) == said.end()) {
            said.push_back(h);
            logf("whole look: %08x on him belongs to what F5 has chosen (category %d), it is not his own look coming back - the look is not put on again for it (kit_parts=1, GUESS: not tried in the game yet)", h, k);
        }
        return true;
    }
    return false;
}
}  // namespace kit_parts
