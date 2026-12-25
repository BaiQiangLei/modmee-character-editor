// anatomy.inc - the body's anatomy on every body the played character wears. Uses bare.inc's tables and
// picks (the game's own layers; the colours are our own scan; tables credit KLVS and Z-ROX, GPL-3.0).
//  1. People's looks ("copies"): "Modmee needs to make sure all character models the character selects no matter what
//     has detailed nipples and bush (and a penis)" - "the issue is NPC copies don't have them, so ensure they're always
//     placed. Jason and Lucia models have them already". A person's look on the played one (Lucia's "Become someone",
//     Jason's whole look, the body swap's body) brings that person's plain body parts (body_meshes=1, the default), and
//     the game's people wear no anatomy of their own. Every list Modmee builds for such a body gets that body's layers,
//     dressed or not: a woman's nipples (upper layer) and lower layer where a plain body part of hers for that zone is
//     in the list (same picks as Naked and Scenes: same skin texture, else the nearest measured tone) and the pubic hair
//     with the lower layer; a man's lower layer, nearest measured tone first (4 tones exist; the next one is tried when
//     the game refuses one), as Jason wears his own at all times.
//  2. The lower anatomy is a choice: F5 Extras >
//     Anatomy, modmee.ini anatomy_lucia / anatomy_jason = 0 as the body, 1 penis, 2 vulva. It goes for people's looks
//     and the character's own body alike; with "as the body" Lucia's and Jason's own bodies are left alone.
//     A man's piece on a woman's skeleton (and the other way round) is the game's piece on a body it was not made for:
//     GUESS until seen in the game.
// Layers on the body for the same look stay as they are when they agree with the choice (Scenes puts the same ones
// on: no tug of war). Only layers the game takes now (their models held in memory by bn_hold); a layer the body still
// does not show 20 s after it was first asked for is left off until the look or the choice changes (no endless put-ons).
// Anything from a child's wardrobe: no layers at all. bn_dress also runs inside the dress gate's callback: no natives
// and no model requests in it (the tick holds the models), one lock. modmee.ini bare_copies=0: people's looks get no
// layers by themselves (the choice still goes).
std::mutex g_bn_mx;
std::vector<std::pair<uint32_t, double>> g_bn_miss;  // our layers in a list that the body did not show yet: since when
std::vector<uint32_t> g_bn_gaveup;                   // ... given up on for this look and choice
std::vector<uint64_t> g_bn_never;                    // (who << 32 | piece): a piece of the other sex the body did not keep -
                                                     // not asked again this session (12-15: Lucia's body never kept 7d49e472, and
                                                     // each try held her whole outfit back for 20 s: "it didn't keep my character")
std::vector<uint64_t> g_bn_put_own;                  // (who << 32 | piece): put on a story character's OWN body by the
                                                     // choice here (not Scenes'): "as the body" takes these off again
bool bn_put_own(uint32_t who, uint32_t h) { return std::find(g_bn_put_own.begin(), g_bn_put_own.end(), (uint64_t(who) << 32) | h) != g_bn_put_own.end(); }
void bn_note_own(uint32_t who, uint32_t h) { if (!bn_put_own(who, h)) g_bn_put_own.push_back((uint64_t(who) << 32) | h); }
bool bn_never(uint32_t who, uint32_t h) { return std::find(g_bn_never.begin(), g_bn_never.end(), (uint64_t(who) << 32) | h) != g_bn_never.end(); }
std::vector<std::pair<uint64_t, double>> g_bn_no;    // man's tones (item << 32 | variant) the game refused: not asked again until
uint64_t g_bn_key = ~0ull;                           // what the two lists are for (character, model, body, choice)
std::atomic<bool> g_bn_copy_low{false};              // a list asked for a women's lower layer: its tag is held (bn_tick)
std::atomic<double> g_bn_copy_want{-1e9};            // when a list last asked for it
double g_bn_copy_seen = -1e9, g_bn_copy_check = 0;   // when the played one was last seen wearing it / last looked at
bool bn_ours(uint32_t h) { return bn_female_layer(h) || bn_pubic(h) || bn_male_layer(h); }
// The male lower layers for a body wearing `items`, nearest measured tone first (both variants of each, table order on
// ties); Jason's base first when nothing of the body is measured.
// The body's skin colour for its lower anatomy: its measured
// lower or upper body part (bn_tone), else a women's layer it wears or would get (those are picked by the same skin
// texture, Z-ROX's tables, so they carry the body's tone), else its measured head. false: nothing known.
bool bn_body_rgb(const std::vector<Item>& items, int& r, int& g, int& b, std::string& why)
{
    int from = -1;
    const BnColour* t = bn_tone(items, 0, from);
    if (t && from != 2) {
        r = t->r, g = t->g, b = t->b;
        why = from == 1 ? "upper body" : "lower body";
        return true;
    }
    for (int zone : {0, 1}) {
        uint32_t layer = 0;
        for (const auto& i : items)
            if (bn_female_layer(i.h, zone)) {
                layer = i.h;
                break;
            }
        if (!layer) {
            std::string w;
            layer = bn_pick(items, zone, w);
        }
        for (const auto& l : BN_FLAYER)
            if (layer && l.item == layer) {
                r = l.r, g = l.g, b = l.b;
                why = zone ? "her upper layer" : "her lower layer";
                return true;
            }
    }
    if (t) {
        r = t->r, g = t->g, b = t->b;
        why = "head";
        return true;
    }
    return false;
}
std::vector<Item> bn_male_order(const std::vector<Item>& items, std::string* tone = nullptr)
{
    int r = 0, g = 0, b = 0;
    std::string why;
    const bool known = bn_body_rgb(items, r, g, b, why);
    if (tone) {
        char s[96];
        if (known)
            snprintf(s, sizeof s, "skin %d/%d/%d from the %s", r, g, b, why.c_str());
        else
            snprintf(s, sizeof s, "skin not measured: Jason's tone first");
        *tone = s;
    }
    std::vector<std::pair<int, Item>> c;
    for (const auto& d : BN_DONORS)
        c.push_back({known ? bn_d2(r, g, b, d.r, d.g, d.b) : (d.item == 0x7D49E472u ? 0 : 1), Item{d.item, d.variant}});
    std::stable_sort(c.begin(), c.end(), [](const auto& x, const auto& y) { return x.first < y.first; });
    std::vector<Item> v;
    for (const auto& p : c)
        v.push_back(p.second);
    return v;
}
// The lower anatomy chosen for a character: 0 as the body, 1 penis, 2 vulva.
int bn_choice(uint32_t who) { return who == PERSCHAR_JASON ? g_cfg.anatomy[1] : who == PERSCHAR_LUCIA ? g_cfg.anatomy[0] : 0; }
// The sex of Lucia's body with a person's look on: the person's when their body parts go on (body_meshes=1 or a full
// pick), else 0 (her own body).
int bn_lucia_sex()
{
    if (!g_cfg.enabled)
        return 0;
    const uint64_t m = g_cfg.src_model ? g_cfg.src_model : DEFAULT_SOURCE_MODEL;
    if (!g_cfg.body_meshes && !full_pick(PERSCHAR_LUCIA, m))
        return 0;
    return wd_sex_of_model(m);
}
// The body the played character `who` shows now: sex (1 woman, 2 man, 0 not known) and whose look (0: their own).
void bn_body_now(uint32_t who, int& sex, uint64_t& model)
{
    sex = who == PERSCHAR_JASON ? 2 : who == PERSCHAR_LUCIA ? 1 : 0;
    model = 0;
    if (g_bs_on && g_bs.model && g_bs.who == who) {
        model = g_bs.model, sex = wd_sex_of_model(g_bs.model);
        return;
    }
    if (who == PERSCHAR_JASON && ol_on() && g_ol.who == who && g_ol.model) {
        model = g_ol.model, sex = wd_sex_of_model(g_ol.model);
        return;
    }
    if (who == PERSCHAR_LUCIA)
        if (const int s = bn_lucia_sex())
            model = g_cfg.src_model ? g_cfg.src_model : DEFAULT_SOURCE_MODEL, sex = s;
    body_preset::body_of(who, sex, model);  // bodysteal (body_align): a stolen body of the other sex is that body's
}
// A list with a top and trousers or a skirt, or with one piece over both.
bool bn_covered(const std::vector<Item>& w)
{
    bool top = false, bottom = false;
    for (const auto& i : w) {
        const int k = wd_kind_of(i.h);
        if (wd_full_body(k))
            return true;
        top = top || (k >= 0 && k <= 6);
        bottom = bottom || (k >= 10 && k <= 14);
    }
    return top && bottom;
}
// still_layers: all that keeps Lucia from `want` are body layers of her look from before, under the clothes of `want`. A
// dressed body asks for none of them (bn_dress), and taking them off alone was a second dressing one to five seconds after F5
// had closed, for nothing anybody can see: 9 of the 14 late ones in the logs we have. They go with the next real change.
bool bn_lies_covered(const std::vector<Item>& want, const std::vector<Item>& missing, const std::vector<Item>& extra)
{
    const int sex = bn_lucia_sex();
    if (!g_cfg.still_layers || !sex || bn_choice(PERSCHAR_LUCIA) != 0 || !missing.empty() || extra.empty() || !bn_covered(want))
        return false;
    return std::all_of(extra.begin(), extra.end(), [&](const Item& i) { return sex == 2 ? bn_male_layer(i.h) : bn_female_layer(i.h) || bn_pubic(i.h); });
}
// Adds the body's anatomy to `w` (what the body is to wear) and takes off what disagrees with the choice. `cur`: what
// the body wears now (null: a first dress, nothing to compare with). who: the story character; sex: the body's (1 a
// woman's, 2 a man's); model: whose look (0: the character's own body); label: for the log.
void bn_dress(std::vector<Item>& w, const std::vector<Item>* cur, uint32_t who, int sex, uint64_t model, const char* label)
{
    const int choice = bn_choice(who);
    const bool own = model == 0;
    if (!g_bn_on || (sex != 1 && sex != 2) || w.empty() || w.size() + 3 > OUTFIT_MAX_ITEMS)
        return;
    if (own && (choice == 0 || (sex == 1 && choice == 2) || (sex == 2 && choice == 1))) {
        // Their own body has that already. 12-15: what was put on for
        // the other choice comes off here too - before, this returned first and the man's piece stayed on Lucia after
        // "as the body" / "vulva" (and a women's lower layer on Jason). Lucia's own lower layer and pubic hair are hers.
        // "vulva" on Lucia (penis on Jason) takes off any piece of the other kind; "as the body" only what the choice here
        // put on (a man's piece Scenes put on Lucia stays).
        std::string off;
        for (auto it = w.begin(); it != w.end();) {
            const bool other = (sex == 1 && bn_male_layer(it->h)) || (sex == 2 && bn_female_layer(it->h, 0));
            if (!other || (choice == 0 && !bn_put_own(who, it->h))) {
                ++it;
                continue;
            }
            char b[24];
            snprintf(b, sizeof b, "-%08x ", it->h);
            off += b;
            it = w.erase(it);
        }
        if (!off.empty())
            logf("anatomy: %s (own body, %s body, lower: %s): %s", label, sex == 2 ? "a man's" : "a woman's",
                 choice == 1 ? "penis" : choice == 2 ? "vulva" : "as the body", off.c_str());
        return;
    }
    if (!own && choice == 0 && !g_cfg.bare_copies)
        return;
    // A fully dressed copy needs no automatic extra body layers. Do not
    // turn on the game's lower-layer tag merely to cover it with clothes.
    // Preserve native pieces, explicit choices and incomplete outfits.
    if (!own && choice == 0 && bn_covered(w))
        return;
    for (const auto& i : w)
        if (in(zt::CHILD_ITEMS, i.h))
            return;
    if (cur)
        for (const auto& i : *cur)
            if (in(zt::CHILD_ITEMS, i.h))
                return;
    if (g_bn_state != 1)
        return;  // the layer models are not held yet (the tick asks for them after 8 s)
    std::lock_guard<std::mutex> lk(g_bn_mx);
    const uint64_t key = (model * 0x9E3779B97F4A7C15ull) ^ (uint64_t(who) << 8) ^ uint64_t(sex * 4 + choice);
    const bool same = key == g_bn_key;
    if (!same) {
        g_bn_key = key;
        g_bn_miss.clear();
        g_bn_gaveup.clear();
        g_bn_no.clear();
    }
    const bool penis = choice == 1 || (choice == 0 && sex == 2);
    const bool vulva = choice == 2 || (choice == 0 && sex == 1);
    const bool upper = !own && sex == 1 && g_cfg.bare_copies;  // a woman's look: her nipples
    std::string said, refused, tone;
    bool busy = false;  // the game could not be asked (bn_ask -1): asked again at the next dress, nothing counted as refused
    auto put = [&](const Item& i) {
        if (contains(w, i.h) || std::find(g_bn_gaveup.begin(), g_bn_gaveup.end(), i.h) != g_bn_gaveup.end() || bn_never(who, i.h))
            return false;
        const int a = bn_ask(i);
        if (a < 0) {
            busy = true;
            return false;
        }
        if (a == 0) {
            char b[24];
            snprintf(b, sizeof b, "%08x:%08x ", i.h, i.v);
            refused += b;
            return false;
        }
        w.push_back(i);
        if (own)
            bn_note_own(who, i.h);
        char b[24];
        snprintf(b, sizeof b, "+%08x ", i.h);
        said += b;
        return true;
    };
    // What disagrees with the choice comes off: a man's piece without "penis", a look's lower layer and pubic hair without
    // "vulva" (Lucia's own pubic hair is hers: it stays).
    for (auto it = w.begin(); it != w.end();) {
        const bool off = (!penis && bn_male_layer(it->h)) || (!vulva && !own && (bn_female_layer(it->h, 0) || bn_pubic(it->h)));
        if (!off) {
            ++it;
            continue;
        }
        char b[24];
        snprintf(b, sizeof b, "-%08x ", it->h);
        said += b;
        it = w.erase(it);
    }
    // The layers on the body for this same look and choice stay as they are (Scenes' picks, or ours from before).
    if (cur && same)
        for (const auto& i : *cur)
            if ((upper && bn_female_layer(i.h, 1)) || (vulva && (bn_female_layer(i.h, 0) || bn_pubic(i.h))))
                put(i);  // (a man's piece: below, it stays only while no nearer tone is taken)
    if (upper) {
        std::string wu;
        if (const uint32_t up = bn_pick(w, 1, wu))
            put({up, zb::PLAIN_VARIANT});
    }
    if (vulva && !(own && sex == 1)) {
        if (!bn_lower_in(w)) {
            std::string wl;
            uint32_t low = sex == 1 ? bn_pick(w, 0, wl) : 0;
            if (!low && sex == 2) {  // a man's body: the women's lower layer nearest his skin (Jason's tone when not measured)
                int r = 165, g = 125, bl = 112, d2 = 0;
                std::string why;
                bn_body_rgb(w, r, g, bl, why);
                low = bn_nearest(0, r, g, bl, d2);
            }
            if (low)
                put({low, zb::PLAIN_VARIANT});
        }
        // 0.42.7: with somebody's look on Jason never BN_HAIR. It is a piece of Lucia's own body: his body does not keep it, and
        // the check behind a look in F5 took it for the other lead's body, so the first press on a woman's look was refused
        // ("the composed outfit lost the selected body"). A second press worked. (A swapped body is really hers: as before.)
        const bool his_look = who == PERSCHAR_JASON && !own && cur && !g_bs_on;
        if (!his_look && bn_lower_in(w) && !std::any_of(w.begin(), w.end(), [](const Item& i) { return bn_pubic(i.h); }))
            put({BN_HAIR, zb::PLAIN_VARIANT});
    }
    // The man's piece: the nearest tone the game takes now. One
    // in the list already (kept from the body: Scenes', or ours from before its tone was taken) gives way to a nearer
    // one the game takes. A tone refused is not asked about again for 2 s (this runs on every outfit the gate sees).
    if (penis && !(own && sex == 2)) {
        auto& no = g_bn_no;
        for (const auto& f : bn_male_order(w, &tone)) {
            if (contains(w, f.h))
                break;
            if (std::find(g_bn_gaveup.begin(), g_bn_gaveup.end(), f.h) != g_bn_gaveup.end() || bn_never(who, f.h))
                continue;
            const uint64_t k = (uint64_t(f.h) << 32) | f.v;
            auto n = std::find_if(no.begin(), no.end(), [&](const auto& p) { return p.first == k; });
            bool ok = false;
            if (n == no.end() || g_now >= n->second) {
                const int a = bn_ask(f);
                if (a < 0) {
                    busy = true;  // no answer now: nothing cached, nothing called refused; the next dress asks again
                    break;
                }
                ok = a == 1;
                if (n != no.end())
                    no.erase(n);
                if (!ok)
                    no.push_back({k, g_now + 2.0});
            }
            if (!ok) {
                char b[24];
                snprintf(b, sizeof b, "%08x:%08x ", f.h, f.v);
                refused += b;
                continue;
            }
            for (auto it = w.begin(); it != w.end();) {
                if (!bn_male_layer(it->h)) {
                    ++it;
                    continue;
                }
                char b[24];
                snprintf(b, sizeof b, "-%08x ", it->h);
                said += b;
                it = w.erase(it);
            }
            w.push_back(f);
            if (own)
                bn_note_own(who, f.h);
            char b[24];
            snprintf(b, sizeof b, "+%08x ", f.h);
            said += b;
            break;
        }
    }
    if (bn_tagged_in(w)) {
        g_bn_low_on = true;  // the tag stays on (bn_tick) while the body wears it
        g_bn_copy_low = true;
        g_bn_copy_want = g_now;
    }
    std::string gone;
    if (cur)
        for (auto it = w.begin(); it != w.end();) {
            if (!bn_ours(it->h)) {
                ++it;
                continue;
            }
            auto m = std::find_if(g_bn_miss.begin(), g_bn_miss.end(), [&](const auto& p) { return p.first == it->h; });
            if (contains(*cur, it->h)) {
                if (m != g_bn_miss.end())
                    g_bn_miss.erase(m);
            } else if (m == g_bn_miss.end())
                g_bn_miss.push_back({it->h, g_now});
            else if (g_now - m->second > 20.0) {
                char b[16];
                snprintf(b, sizeof b, "%08x ", it->h);
                gone += b;
                g_bn_gaveup.push_back(it->h);
                if ((sex == 1 && bn_male_layer(it->h)) || (sex == 2 && (bn_female_layer(it->h) || bn_pubic(it->h))))
                    if (!bn_never(who, it->h)) {
                        g_bn_never.push_back((uint64_t(who) << 32) | it->h);
                        logf("anatomy: %s - %08x is of the other sex and this body did not keep it: not asked again this session", label, it->h);
                    }
                g_bn_miss.erase(m);
                it = w.erase(it);
                continue;
            }
            ++it;
        }
    if (!gone.empty())
        logf("anatomy: %s - the body does not keep %s(asked for 20 s): left off until the look or the choice changes", label, gone.c_str());
    static std::string said_last;
    if (said.empty() && refused.empty() && !busy)
        return;
    char b[160];
    snprintf(b, sizeof b, "anatomy: %s (%s, %s body, lower: %s): ", label, own ? "own body" : "a person's look", sex == 2 ? "a man's" : "a woman's",
             choice == 1 ? "penis" : choice == 2 ? "vulva" : "as the body");
    std::string line = b + said;
    if (!tone.empty())
        line += "(man's piece: " + tone + ")";
    if (!refused.empty())
        line += " the game did not take: " + refused;
    if (busy)
        line += " (the game's outfit lists were busy: asked again at the next dress)";
    if (line != said_last) {
        said_last = line;
        logf("%s", line.c_str());
    }
}
// bn_tick: while a list asks for a women's lower layer, or the played one still wears it, the tag stays on (the game's
// outfit read leaves the layer out while it is off, and the keepers would take it off). Looked at once a second.
bool bn_copy_hold()
{
    if (!g_bn_copy_low)
        return false;
    if (g_now - g_bn_copy_check >= 1.0) {
        g_bn_copy_check = g_now;
        const auto me = player_ped();
        if (me.valid() && exists(me) && bn_tagged_in(capture(me)))
            g_bn_copy_seen = g_now;
    }
    if (g_now - g_bn_copy_seen < 10.0 || g_now - g_bn_copy_want.load() < 10.0)
        return true;
    g_bn_copy_low = false;
    logf("anatomy: nothing wears a women's lower layer any more - its tag is let go");
    return false;
}
// ---- a new choice goes on at once (with the editor closed): what the played one wears, with the anatomy now chosen ----
struct BnRedress {
    bool on = false;
    uint32_t coll = 0xFFFFFFFF;
    std::pair<uint64_t, uint64_t> id{};
    vise::NativeHandle ped{};
    double at = 0;
} g_bn_rd;
std::atomic<bool> g_bn_redress{false};
double g_bn_redress_at = 0;
void bn_rd_drop()
{
    if (coll_valid(g_bn_rd.coll))
        coll_release(g_bn_rd.coll);
    g_bn_rd = BnRedress{};
}
void bn_redress_tick()
{
    if (g_bn_rd.on) {
        if (!exists(g_bn_rd.ped)) {
            bn_rd_drop();
            return;
        }
        if (!request_loaded(g_bn_rd.id)) {
            if (g_now - g_bn_rd.at > 8.0) {
                logf("anatomy: the new choice did not load in 8 s - it goes on with the next change of clothes");
                bn_rd_drop();
            }
            return;
        }
        const bool ok = story_collection_ok(g_bn_rd.ped, g_bn_rd.coll) && stream_apply(g_bn_rd.ped,g_bn_rd.coll,g_bn_rd.id);
        logf("anatomy: the new choice is on=%d after %.2f s", ok, g_now - g_bn_rd.at);
        bn_rd_drop();
        return;
    }
    if (!g_bn_redress || g_now < g_bn_redress_at)
        return;
    // 12-15: with Naked on (F5's "Naked (to adjust the body)" or
    // the world's) the new choice goes on the naked body at once - its list dressed again with the choice. Otherwise as
    // before: after the editor (its close puts the look on through the gate), a load, a cut.
    const bool naked = g_nk.st == NkState::Off && exists(g_nk.ped) && !g_ol_bare;
    if (g_load_now || g_game_cut || (!naked && (g_cc.open || g_subj.on || un_manual_on())))
        return;
    g_bn_redress = false;
    const uint32_t who = naked && g_cc.open && g_cc_who ? g_cc_who : g_who_played;
    const auto me = naked ? g_nk.ped : player_ped();
    if (!who || !me.valid() || !exists(me))
        return;
    const auto cur = capture(me);
    if (cur.empty() || cur.size() >= OUTFIT_MAX_ITEMS)
        return;
    int sex = 0;
    uint64_t model = 0;
    bn_body_now(who, sex, model);
    auto want = cur;
    bn_dress(want, &cur, who, sex, model, who == PERSCHAR_JASON ? "Jason" : "Lucia");
    if (want == cur)
        return;
    const uint32_t c = coll_new();
    if (!coll_valid(c))
        return;
    int refused = 0;
    insert_items(c, want, &refused, nullptr);
    if (refused || !internal_request(c)) {
        coll_release(c);
        logf("anatomy: the game refused the new choice now - it goes on with the next change of clothes");
        return;
    }
    g_bn_rd.on = true, g_bn_rd.coll = c, g_bn_rd.id = coll_request_id(c), g_bn_rd.ped = me, g_bn_rd.at = g_now;
}
// F5 Extras > Anatomy. row 0: the lower anatomy (chip 0 as the body, 1 penis, 2 vulva; -1 the next one); row 1: people's
// looks wear their anatomy (chip 0 off, 1 on; -1 the other one).
std::string bn_anatomy_set(int row, int chip)
{
    const uint32_t who = g_cc_who ? g_cc_who : g_who_played;
    if (who != PERSCHAR_LUCIA && who != PERSCHAR_JASON)
        return "Anatomy is for Lucia and Jason.";
    const char* name = who == PERSCHAR_JASON ? "Jason" : "Lucia";
    if (row == 0) {
        int& a = g_cfg.anatomy[who == PERSCHAR_JASON];
        const int to = chip >= 0 && chip <= 2 ? chip : (a + 1) % 3;
        if (to == a)
            return {};
        a = to;
        ini_set(who == PERSCHAR_JASON ? "anatomy_jason" : "anatomy_lucia", std::to_string(to));
        g_bn_redress = true, g_bn_redress_at = g_now + 0.3;
        logf("anatomy: %s's lower anatomy is now %s", name, to == 1 ? "a penis" : to == 2 ? "a vulva" : "as the body");
        return std::string(name) + (to == 1 ? ": a penis." : to == 2 ? ": a vulva." : ": as the body.") +
               (g_nk.st == NkState::Off ? std::string(" Shows now (Naked is on).")
                : g_cc.open ? " Turn Naked on to see it now; it is on " + std::string(name) + " once the editor is closed." : "");
    }
    const bool to = chip >= 0 ? chip == 1 : !g_cfg.bare_copies;
    if (to == g_cfg.bare_copies)
        return {};
    g_cfg.bare_copies = to;
    ini_set("bare_copies", to ? "1" : "0");
    g_bn_redress = true, g_bn_redress_at = g_now + 0.3;
    logf("anatomy: people's looks wear their anatomy: %s", to ? "on" : "off");
    return to ? "People's looks wear their anatomy." : "People's looks wear no anatomy of their own.";
}
void bn_anatomy_shutdown()
{
    bn_rd_drop();
    g_bn_copy_low = false;
}
// Has the played body `who` a penis now (the genital sliders are shown then)?
bool bn_penis(uint32_t who)
{
    int sex = 0;
    uint64_t model = 0;
    bn_body_now(who, sex, model);
    const int c = bn_choice(who);
    return c == 1 || (c == 0 && sex == 2);
}
