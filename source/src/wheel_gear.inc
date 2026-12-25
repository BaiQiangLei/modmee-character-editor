// wheel_gear.inc - a hat, glasses, a mask, headphones, gloves or a bag from the item wheel stay on with a look of the other
// sex (a woman's on Jason, a man's on Lucia). Found while looking for #103 and #99, seen in the game on 24 December 2026.
//
// Such a look wears its own person's clothes, so whatever else the character has on counts as "his own clothes" and comes
// off. That is right for the jacket a shop or a scene puts back on him, and for what a try-on in F5 left behind. It was done
// to the hat and the glasses as well that had just been put on with the wheel: F5 was opened, and they were gone, from him
// and from F5's copy of him.
//
// What stays is what the wheel put on this look (g_wheel_put, g_wheel_picks), and only as long as the game's own list still
// has it and F5's clothes say nothing about its kind. Without a pick on the wheel nothing here changes anything.
std::vector<Item> wheel_gear_stays(uint32_t who, std::vector<Item> look, const std::vector<Item>& worn)
{
    const auto& put = g_wheel_put;
    if (!g_cfg.wheel_gear_stays || look.empty() || put.who != who || put.load != g_load_over_gen || !put.head ||
        put.head != story_body::inspect(look).h.h || un_manual_on() || wd_main_sex(who) == (who == PERSCHAR_JASON ? 2 : 1) ||
        story_body::stripped(who, worn))
        return look;
    const auto game = g_gt_game.find(who);
    const bool newer = game != g_gt_game.end() && game->second.at > put.at;  // the game has dressed him since
    const auto same_place = [](uint32_t a, uint32_t b) { return wd_kind_of(a) == wd_kind_of(b) || wd_share_place(wd_places(a), wd_places(b)); };
    const auto open = [&](uint32_t h) { return !contains(look, h) && !wd_main_set_piece(h, who) && !wd_main_set_kind(h, who); };
    std::vector<Item> gear;
    for (const auto& p : g_wheel_picks) {
        if (in(zt::CHILD_ITEMS, p.h) || !open(p.h) || (newer && !contains(game->second.pieces, p.h)))
            continue;
        // It is on him, or a try-on in F5 has just ended and left another one in its place.
        if (contains(worn, p.h) || std::any_of(worn.begin(), worn.end(), [&](const Item& i) {
                return wheel::accessory(i) && open(i.h) && same_place(i.h, p.h);
            }))
            gear.push_back(p);
    }
    if (gear.empty())
        return look;
    // The person's own hat gives its place to the one from the wheel.
    std::erase_if(look, [&](const Item& own) {
        return wheel::accessory(own) && std::any_of(gear.begin(), gear.end(), [&](const Item& i) { return same_place(i.h, own.h); });
    });
    uint64_t sum = who;
    std::string which;
    for (const auto& i : gear) {
        look.push_back(i);
        sum = (sum ^ i.h) * 0x100000001b3ull;
        char b[16];
        snprintf(b, sizeof b, " %08x", i.h);
        if (which.size() < 60)
            which += b;
    }
    static std::atomic<uint64_t> said{0};  // (asked for on every pass, and in the game's own dress call: a line per change)
    if (said.exchange(sum) != sum)
        gt_say("wheel: stays on %s with a look of the other sex:%s", who == PERSCHAR_JASON ? "Jason" : "Lucia", which.c_str());
    return look;
}
const bool g_wheel_gear_set = (g_wheel_gear = wheel_gear_stays, true);
