// ---- Sleeps in: what Lucia and Jason wear in bed (F5 > Clothes > Outfits; modmee.ini sleep_in) ----
// The game keeps an outfit of its own for the bed. activity_tick (dressgate.inc) puts the look's body and hair together with
// the clothes of that outfit, and nobody could choose those. Here one saved outfit can be chosen for each of the two. Its
// clothes take the place of the game's bed clothes, half by half: what the outfit has nothing for stays the game's own, so
// nobody is undressed by it. Shoes, hats, bags, armour and jewellery stay off in bed, and the shower stays as it is.
// Nothing chosen (n 0): nothing here has a say, and everything is as in 0.42.7. The choice is a line of the character's own
// profile, "sleepsin <outfit> <fingerprint>", which older versions leave alone. It is no part of a look: a saved look, Undo
// and Surprise me neither carry nor change it.
bool gt_preview_piece(const Item& i);  // dressgate.inc: is it clothing, and no part of the body or the hair
namespace sleep_in {
struct Pick {
    int n = 0;        // the saved outfit (0: the game's own bed clothes)
    uint32_t fp = 0;  // its file's fingerprint then: another file under the same number is not the outfit that was chosen
};
Pick g_pick;                 // of the character whose profile is loaded (g_cc_who)
const char* g_why = "";      // why the last bed was the game's own although an outfit is chosen ("" it was not), for g_why_who
uint32_t g_why_who = 0;
constexpr const char* GONE = "The outfit chosen for bed is gone or was changed. The game's own bed clothes stay on. Choose an outfit again.";
constexpr const char* BODY = "The outfit chosen for bed is for the other body. The game's own bed clothes stay on.";
constexpr const char* NONE = "The outfit chosen for bed has nothing that is worn in bed. The game's own bed clothes stay on.";
constexpr const char* KEPT = "The game did not take the outfit chosen for bed. The game's own bed clothes stay on.";

// What an activity plan (dressgate.inc) keeps of it.
struct Bed {
    std::vector<Item> game;  // the bed's outfit as 0.42.7 puts it together: what is compared, and what goes on instead
    WearSet set;             // what of the chosen outfit is worn in bed
    bool on = false;         // the chosen outfit is the plan's outfit now
    bool given_up = false;   // not again for this plan
    bool owners = false;     // people's own pieces of it are still on their way into memory
    double by = 0, held = -1e9;  // when the game has to know it, and when its owners were asked for last
};
bool lead(uint32_t who) { return who == PERSCHAR_LUCIA || who == PERSCHAR_JASON; }
bool chosen(uint32_t who) { return g_cfg.sleep_in && g_pick.n > 0 && who == g_cc_who && lead(who); }
void say(uint32_t who, const char* why)
{
    if (g_why_who != who || g_why != why)
        logf("sleeps in: %s keeps the game's own bed clothes (outfit %d chosen): %s", who == PERSCHAR_JASON ? "Jason" : "Lucia", g_pick.n, why);
    g_why = why, g_why_who = who;
}
// The kinds of a saved outfit that are worn in bed, the upper and the lower half of the body, and socks.
constexpr modmee::wardrobe::Mask UPPER = modmee::wardrobe::tops | modmee::wardrobe::suits;
constexpr modmee::wardrobe::Mask LOWER = modmee::wardrobe::bottoms | modmee::wardrobe::suits;
constexpr modmee::wardrobe::Mask SOCKS = modmee::wardrobe::bit(16);
modmee::wardrobe::Mask kinds_of(const std::vector<Item>& items)
{
    modmee::wardrobe::Mask m = 0;
    for (const auto& i : items)
        m |= modmee::wardrobe::bit(wd_kind_of(i.h));
    return m;
}
modmee::wardrobe::Mask kinds_of(const WearSet& set)
{
    modmee::wardrobe::Mask m = 0;
    for (const auto& [k, row] : set.kinds)
        if (!row.empty())
            m |= modmee::wardrobe::bit(k);
    return m;
}
WearSet for_bed(const WearSet& outfit)
{
    WearSet out;
    for (const auto& [k, row] : outfit.kinds)
        if (!row.empty() && ((UPPER | LOWER | SOCKS) & modmee::wardrobe::bit(k)))
            out.kinds[k] = row;
    return out;
}
// The game's bed list with the outfit laid over it. Empty: it cannot be done, and nothing changes. shirtless: a man's outfit
// that was saved without anything above the waist.
std::vector<Item> laid(uint32_t who, const std::vector<Item>& game, const WearSet& set, bool shirtless, size_t most)
{
    using modmee::wardrobe::bit;
    const auto has = kinds_of(set);
    const bool upper = has & UPPER, lower = has & LOWER, all = upper && lower;
    std::vector<Item> base;
    for (const auto& i : game) {
        const auto b = bit(wd_kind_of(i.h));
        const bool cloth = gt_preview_piece(i);
        if (cloth && !all && (b & modmee::wardrobe::suits))
            return {};  // a one-piece of the game's covers both halves: with one half in the outfit the other would be bare
        // The game's pieces of a half that the outfit dresses go. A piece that is on no list of the shops (no kind) can
        // only be told apart from the other half when both go.
        if (!cloth || !(all || ((upper || shirtless) && (b & modmee::wardrobe::tops)) || (lower && (b & modmee::wardrobe::bottoms)) || (b & SOCKS & has)))
            base.push_back(i);
    }
    // The clothes as the same outfit gives them on the street, over the very body and hair that 0.42.7 takes to bed.
    std::vector<Item> out;
    for (const auto& i : game)
        if (!gt_preview_piece(i))
            out.push_back(i);
    for (const auto& i : wd_merge(base, set, false))
        if (gt_preview_piece(i) && !contains(out, i.h))
            out.push_back(i);
    // No half of the body that the game covers is left bare.
    const auto before = kinds_of(game), after = kinds_of(out);
    if (((all || (before & LOWER)) && !(after & LOWER)) || (((all && who != PERSCHAR_JASON) || ((before & UPPER) && !shirtless)) && !(after & UPPER)))
        return {};
    if (out.empty() || out.size() > most || !story_ok(who, out))
        return {};
    for (const auto& i : out)
        if (!i.h || in(zt::CHILD_ITEMS, i.h))
            return {};
    return out;
}
// For a bed slot, when its outfit is put together: `want` comes in as the game's own and goes out as the chosen one. most: the
// longest list the game takes.
void lay(uint32_t who, Bed& bed, std::vector<Item>& want, size_t most)
{
    bed.game = want;
    bed.set = {};
    bed.on = bed.owners = false;
    bed.by = 0;
    if (!chosen(who) || bed.given_up)
        return;
    if (!g_cfg.sleep_look) {  // without it the game's outfit and this one would take turns for as long as the bed lasts
        logf("sleeps in: nothing changes while sleep_look=0");
        return;
    }
    WearSet outfit;
    int sex = 0;
    uint32_t fp = 0;
    std::string label;
    if (!su_outfit_read(g_pick.n, outfit, sex, label, &fp) || fp != g_pick.fp)
        return say(who, GONE);
    const int body = wd_main_sex(who);
    if (sex && body && sex != body)
        return say(who, BODY);
    bed.set = for_bed(outfit);
    if (g_cfg.saved_cut)
        wd_own_cuts(bed.set.kinds, body);
    const auto has = kinds_of(bed.set);
    if (!has)
        return say(who, NONE);
    if (wd_hold_set(bed.set) == 0) {  // the game knows a person's own piece only with that person in memory: the game's own meanwhile
        bed.owners = true;
        return;
    }
    const bool shirtless = who == PERSCHAR_JASON && body == 2 && (has & LOWER) && !(has & UPPER) &&
        std::any_of(outfit.kinds.begin(), outfit.kinds.end(), [](const auto& row) { return row.second.empty() && (modmee::wardrobe::tops & modmee::wardrobe::bit(row.first)); });
    auto out = laid(who, bed.game, bed.set, shirtless, most);
    if (out.empty())
        return say(who, KEPT);
    logf("sleeps in: %s in outfit %d, %zu pieces with the body (sleep_in=1, not tried in the game yet)", who == PERSCHAR_JASON ? "Jason" : "Lucia", g_pick.n, out.size());
    g_why = "", g_why_who = who;
    if (out == want)
        return;
    want = std::move(out);
    bed.on = true;
}
// Twice a second while there is one: the people whose own pieces it has stay in memory. True once, when the last of them came in.
bool owners_came(uint32_t who, Bed& bed)
{
    if ((!bed.on && !bed.owners) || !chosen(who) || (g_now >= bed.held && g_now - bed.held < 0.5))
        return false;
    bed.held = g_now;
    const bool in_memory = wd_hold_set(bed.set) != 0;
    if (!bed.owners || !in_memory)
        return false;
    bed.owners = false;
    return true;
}
// The game does not know the outfit yet: a second for it, not longer.
bool late(Bed& bed)
{
    if (!bed.on)
        return false;
    if (bed.by <= 0)
        bed.by = g_now + 1.0;
    return g_now > bed.by;
}
// The game did not take it: back to its own bed clothes, for this time in bed. True when there was something to take back.
bool give_up(uint32_t who, Bed& bed, std::vector<Item>& outfit)
{
    if (!bed.on)
        return false;
    bed.on = false;
    bed.given_up = true;
    outfit = bed.game;
    say(who, KEPT);
    return true;
}
// Does a copy of the character wear exactly the bed clothes of the game? Then it gets the chosen ones too.
bool same_bed(const Bed& bed, const std::vector<Item>& items)
{
    if (!bed.on)
        return false;
    std::vector<Item> a, b;
    for (const auto& i : bed.game)
        if (gt_preview_piece(i))
            a.push_back(i);
    for (const auto& i : items)
        if (gt_preview_piece(i))
            b.push_back(i);
    return !a.empty() && a.size() == b.size() && std::is_permutation(a.begin(), a.end(), b.begin());
}

// ---- up again ----
// Test game of 0.42.8: in bed in the chosen pajamas, and up again still in them. The game asks for the day's clothes first, 37
// to 136 ms before the bed's slot goes (27 mornings in players' logs). The outfit for bed went on over them once more, and the
// game's next request is made of what is worn at that moment: the night's clothes again. So ours stays off once the day's are
// asked for (rising). And when the bed is over and something is still on that only the chosen outfit brought, the day's go on
// (bed_up_tick, dressgate.inc). Without a chosen outfit that went on, `who` is 0 here and everything is as it was.
struct Up {
    uint32_t who = 0, load = 0;
    uintptr_t actor = 0;
    std::vector<Item> ours, bed;  // the night's clothes: the chosen outfit as it went on, and the game's own for this bed
    std::vector<Item> before;     // the game's outfit from before the bed
    std::vector<Item> asked;      // the last one it asked for since then that is for the day
    std::vector<Item> kept;       // what it keeps in its slot when the bed is over
    Item head;                    // of the outfit that went on
    double asked_at = -1e9, over = 0, next = 0, until = 0;  // over: since when the slot is no bed's any more (0: it is)
    int puts = 0;
};
Up g_up;
std::vector<Item> clothes(const std::vector<Item>& items)
{
    std::vector<Item> out;
    std::copy_if(items.begin(), items.end(), std::back_inserter(out), gt_preview_piece);
    return out;
}
// Is the piece in the list? The same piece in another colour is too, unless it has the very colour of the chosen outfit.
bool in_list(const Item& i, const std::vector<Item>& list)
{
    const auto exact = [&](const std::vector<Item>& l) { return std::find(l.begin(), l.end(), i) != l.end(); };
    return exact(list) || (contains(list, i.h) && !exact(g_up.ours));
}
bool brought(const Item& i) { return gt_preview_piece(i) && contains(g_up.ours, i.h) && !in_list(i, g_up.bed); }  // to bed, by the chosen outfit alone
// Nothing but what went on in bed, and some of it only the chosen outfit brought.
bool only_ours(const std::vector<Item>& items)
{
    return std::any_of(items.begin(), items.end(), brought) &&
        std::all_of(items.begin(), items.end(), [](const Item& i) { return !gt_preview_piece(i) || contains(g_up.ours, i.h); });
}
bool legs(const std::vector<Item>& items)  // something for the lower half (a story outfit's own piece is on no list of the shops)
{
    return std::any_of(items.begin(), items.end(), [](const Item& i) {
        const int k = wd_kind_of(i.h);
        return gt_preview_piece(i) && (k < 0 || (LOWER & modmee::wardrobe::bit(k)));
    });
}
// The plan's outfit is on. before: the game's from before the bed, if it is known.
void slept(uint32_t who, uintptr_t actor, const Bed& bed, const std::vector<Item>& outfit, const std::vector<Item>* before)
{
    if (!bed.on || g_up.who != who || g_up.actor != actor || g_up.over > 0)
        g_up = {};
    if (!bed.on)
        return;
    g_up.who = who, g_up.actor = actor, g_up.load = g_load_over_gen;
    g_up.ours = clothes(outfit), g_up.bed = clothes(bed.game), g_up.head = story_body::inspect(outfit).h;
    if (before && g_up.before.empty())  // (after a black screen in the same night it can be the bed's own by now)
        g_up.before = *before;
}
// The game asks for an outfit. It is one for the day when it covers the legs, has something that was not worn in bed, and
// nothing of the night that was not worn before it too.
void heard(uint32_t who, const std::vector<Item>& game)
{
    if (!g_up.who || who != g_up.who || story_body::inspect(game).mixed(who) || !legs(game))
        return;
    bool other = false;
    for (const auto& i : clothes(game)) {
        const bool night = contains(g_up.ours, i.h) || contains(g_up.bed, i.h);
        if (night && !in_list(i, g_up.before))
            return;
        other |= !night;
    }
    if (!other)
        return;
    if (g_now - g_up.asked_at > 1.0)
        logf("sleeps in: the game asks %s for the clothes of the day, %zu pieces", who == PERSCHAR_JASON ? "Jason" : "Lucia", game.size());
    g_up.asked = game, g_up.asked_at = g_now;
}
// The day's clothes were asked for a moment ago: the bed's slot goes any time now, and ours stays off. Not with a whole look
// on: the game's own face would be seen until the look is back.
bool rising()
{
    return g_up.who && g_now >= g_up.asked_at && g_now - g_up.asked_at < 0.6 && story_body::inspect(g_up.asked).h == g_up.head;
}
// What the game wants for the day: its last word on that, or what it keeps for it, or what was worn before the bed.
const std::vector<Item>& day()
{
    if (!g_up.asked.empty() && g_up.asked_at > g_up.over - 10.0)
        return g_up.asked;
    return g_up.kept.empty() ? g_up.before : g_up.kept;
}
// Are these the clothes of the night? One of them only the chosen outfit brought, and the day has it not. Or (whole) there is
// nothing but what went on in bed, and the day has more: the day's own shirt and trousers were chosen, and the shoes are off.
bool still(const std::vector<Item>& items, const std::vector<Item>& of_day, bool whole = true)
{
    return std::any_of(items.begin(), items.end(), [&](const Item& i) { return brought(i) && !in_list(i, of_day); }) ||
        (whole && only_ours(items) &&
         std::any_of(of_day.begin(), of_day.end(), [&](const Item& i) { return gt_preview_piece(i) && !contains(items, i.h); }));
}
// The bed is over, and the game asks for the night's clothes again, for the character or a copy: that is only what they
// still wear, no outfit for the day.
bool left_over(uint32_t who, const std::vector<Item>& items)
{
    return g_up.who && who == g_up.who && g_up.over > 0 && !day().empty() && still(items, day());
}

// ---- the character's own profile ----
void forget() { g_pick = {}; }
void write(FILE* f)
{
    if (g_pick.n > 0)
        fprintf(f, "sleepsin %d %08x\n", g_pick.n, g_pick.fp);  // (older versions leave the line alone)
}
bool read(const char* line)
{
    int n = 0;
    unsigned fp = 0;
    if (strncmp(line, "sleepsin ", 9))
        return false;
    if (sscanf(line + 9, "%d %x", &n, &fp) == 2 && n > 0 && n <= static_cast<int>(olib::kMax) && fp)
        g_pick = {n, fp};
    return true;
}

// ---- F5: the row on the Outfits page, and "Sleep in this outfit" in a saved outfit's MORE ----
void set(Pick p, const char* note)
{
    g_pick = p;
    g_why = "", g_why_who = 0;
    cc_touch();
    g_cc_note = note;
    if (p.n)
        logf("creator: %s sleeps in outfit %d (%08x)", g_cc_who == PERSCHAR_JASON ? "Jason" : "Lucia", p.n, p.fp);
    else
        logf("creator: %s sleeps in the game's own bed clothes", g_cc_who == PERSCHAR_JASON ? "Jason" : "Lucia");
}
bool here() { return g_cfg.sleep_in && !g_pe.on && !g_npc_browse && lead(g_cc_who); }
// 1 chosen, 0 it cannot be read, -1 it has nothing for the bed
int choose(int n)
{
    WearSet outfit;
    int sex = 0;
    uint32_t fp = 0;
    std::string label;
    if (!su_outfit_read(n, outfit, sex, label, &fp))
        return 0;
    if (for_bed(outfit).kinds.empty())
        return -1;
    set({n, fp}, "Chosen for bed. It goes on the next time you go to sleep, without shoes, hats and bags.");
    return 1;
}
void own()
{
    set({}, "The game's own bed clothes go on again the next time you go to sleep.");
}
void next()  // the row: the next saved outfit for this body, after the last one the game's own again
{
    if (!here())
        return;
    const int body = wd_clothing_body();
    int asked = 0;
    bool any = false;
    for (const auto& e : su_outfit_store().entries()) {
        if (!e.ok() || (e.sex && body && e.sex != body))
            continue;
        any = true;
        if (static_cast<int>(e.n) <= g_pick.n)
            continue;
        if (++asked > 40)
            break;
        if (choose(static_cast<int>(e.n)) == 1)
            return;
    }
    if (g_pick.n)
        return own();
    g_cc_note = any ? "None of the saved outfits for this body has something that is worn in bed. Save one with a top, a bottom or underwear first."
                    : "No outfit is saved for this body yet. Dress this character on the Clothes page and save it here first.";
}
void only(int n)  // MORE: this one, or the game's own again
{
    if (!here())
        return;
    if (g_pick.n == n && g_pick.fp == su_outfit_listed(n))
        return own();
    if (const int r = choose(n); r != 1)
        g_cc_note = r ? "This outfit has nothing that is worn in bed. Choose one with a top, a bottom or underwear." : "This outfit could not be read. Nothing changed.";
}
void replaced(int n)  // Replace wrote over outfit n: it is still the one that was chosen
{
    if (n == g_pick.n && su_outfit_listed(n))
        g_pick.fp = su_outfit_listed(n), cc_touch();
}
void removed(int n)
{
    if (n != g_pick.n)
        return;
    g_pick = {};
    cc_touch();
    logf("creator: outfit %d was the one for bed, the game's own bed clothes go on again", n);
}
std::string value()
{
    if (!g_pick.n)
        return "The game's own";
    std::string label;
    if (const auto* e = su_outfit_store().find(static_cast<uint32_t>(g_pick.n)); e && e->ok())
        label = e->label;
    if (label.size() > 30) {
        size_t cut = 27;
        while (cut && (static_cast<unsigned char>(label[cut]) & 0xC0) == 0x80)
            --cut;
        label = label.substr(0, cut) + "...";
    }
    return "Outfit " + std::to_string(g_pick.n) + (label.empty() ? "" : ": " + label);
}
void row(CcView& v)
{
    if (!here())
        return;
    cc_row(v, 0, g_cc_who == PERSCHAR_JASON ? "Jason sleeps in" : "Lucia sleeps in", A_SLEEP_IN, 0, value());
    v.rows.back().transaction = g_cc_who;
    if (g_pick.n && su_outfit_listed(g_pick.n) != g_pick.fp && !su_outfit_store().refreshing() && !page_reading(g_su_outfits_look))
        cc_row(v, 4, GONE);
    else if (g_pick.n && *g_why && g_why_who == g_cc_who)
        cc_row(v, 4, g_why);
}
void more(CcView& v, int n)
{
    if (!here())
        return;
    cc_row(v, 0, "Sleep in this outfit", A_UI3_OUTFIT, 6, g_pick.n == n && g_pick.fp == su_outfit_listed(n) ? "on" : "off");
    v.rows.back().transaction = g_cc_who;
}
}  // namespace sleep_in
