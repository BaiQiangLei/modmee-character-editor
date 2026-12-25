// ------------------------------------------------------------------------------------------------
// own_eyes.inc - Jason's own eyes in a chosen colour: the game's part (modmee.ini jason_eyes, eye_jason in 0.42.6). The rules,
// the memory layout and why there are two ways: core/own_eyes.hpp. Read in by plugin.cpp after ink_pair.inc.
//
// Known: a colour goes on the material of his eyes and the game draws with that material, and still no picture shows it.
// With a copied head, whose eyes are another piece, the same colour shows. Not known: what his own eyes are drawn from.
// Seen in our game test of 0.42.6 (24 December 2026): with 2 the colour shows on both eyes, near and far, and Reset gives him his own
// back. 1 could not be judged there. GUESS, not tried in the game yet: that no saved game gets the piece (own_eyes_save.inc).
//
// So, once the colour is on the material as always (iris_surface.inc: nothing of that is given up):
//   1. its picture gets a row in the game's table of picture names (garment_picture.inc). Without one the game leaves the
//      whole piece out: that is why the same idea failed on 15 December;
//   2. the game's item list gets a copy of an eye item, with an id of ours, that names this picture (as ink_pair.inc does);
//   3. that one piece goes on, over what he wears. If the game does not take it like that, his whole outfit goes on once
//      with it in it.
// Reset, another look, jason_eyes=0, or a colour that is gone for ten seconds: his own piece goes back on in the same way.
//
// The rest of Modmee keeps reading his own eye item (hide, in coll_items and in the dress gate), so no saved outfit, look or
// character holds an id of ours. What Modmee asks the game for as a whole gets ours only after it was seen on him (request).
// The game's own saves never hold one either: own_eyes_save.inc.
//
// He is never left without eyes: his look is read after every put-on. If no eye piece stands in it, his own goes back on at
// once, and that way stays off until the game is started again. Items, rows and pictures stay until the game ends, like an
// imported garment's. Only Jason is touched, and only while he is the one played: himself, or his copy in F5.
// ------------------------------------------------------------------------------------------------
namespace eye_piece {
namespace rules = ::own_eyes;
namespace surface = iris_live::surface;
static_assert(rules::OWN == surface::JASON_EYE && rules::BASE == surface::BASE_EYE && rules::OWN_MAP == surface::JASON_MAP &&
              rules::PLACE == story_body::face);

// Way 2 copies the first of these that the game's list has: the eyes a colour was seen on him with (only there while a copied
// head brings them), the ones that stand in his own wardrobe with another head, and some that name his own picture and are worn
// by others. All three are the same kind of model.
constexpr uint32_t OTHERS[] = {0x1ce34b65u, 0x7e8e71e1u, 0x9ab7318cu};
constexpr uint32_t OWN_HEAD = 0x1ffa54dcu;
constexpr double LOADS_MOST = 6, SEEN_MOST = 2.5, STEADY_FOR = 0.6, BARE_FOR = 3;  // s

// Not in this start of the game any more: [0] both ways, [1] and [2] that one. Said once.
std::string g_off[3];
int g_failed[3] = {};
void off(int way, const std::string& why)
{
    if (!g_off[way].empty())
        return;
    g_off[way] = why;
    logf("OWN EYES: jason_eyes%s stays off until the game is started again: %s", way == 1 ? "=1" : way == 2 ? "=2" : "", why.c_str());
}
bool is_off(int way) { return !g_off[0].empty() || !g_off[way].empty(); }

// ---- the items
struct Made {
    uint32_t id = 0, donor = 0;
    int way = 0;
    uint64_t key = 0;   // the picture it names
    uint32_t load = 0;  // the load it was last found in the list in: a load can start the list anew
    std::unique_ptr<rules::Kit> kit;
};
std::vector<Made> g_made;
using List = std::vector<Item>;
#include "own_eyes_save.inc"  // the game's saves, and the look it keeps for him
std::vector<uint32_t> g_parents;  // entries given one more reference, as for an imported garment (cat_in)
uintptr_t g_stock = 0;            // his stock picture stays loaded while no eyes of his use it: it has to go back on
double g_ask_next = 0;
std::string g_waits;

uint32_t later(const std::string& why)  // what passes by itself: asked again after ten seconds, said once
{
    g_ask_next = g_now + 10;
    if (g_waits != why)
        logf("OWN EYES: not yet: %s", (g_waits = why).c_str());
    return 0;
}
// Does the game take it into an outfit? Asked of an empty one that nobody wears.
bool fits(uint32_t id)
{
    const uint32_t c = coll_new();
    if (!coll_valid(c))
        return false;
    const bool in = coll_insert(c, id, rules::BASE);
    const auto back = coll_items(c);  // (it reads back as his own one)
    coll_release(c);
    return in && back.size() == 1 && back[0] == Item{rules::OWN, rules::BASE};
}
// The item of this picture, made once for each way. 0: not now, or not any more (is_off).
uint32_t item_for(int way, uint64_t key)
{
    if (is_off(way))
        return 0;
    Made* made = nullptr;
    for (auto& x : g_made)
        if (x.way == way && x.key == key)
            made = &x;
    if (made && made->load == g_load_over_gen)
        return made->id;
    if (g_now < g_ask_next)
        return 0;
    if (!keeps_saves())  // (before there is anything that could get into one)
        return off(0, "the game's saves cannot be kept clean of them here: another version of the game, or another mod in that place"), 0;
    std::string why;
    garment_picture::Mem mem;
    if (!imp::build_ok(why) || !garment_picture::abi(why) || !iris_live::pool::resolves(key) || iris_live::pool::g_fault ||
        !garment_picture::name_in(key, rules::OWN_MAP, why))
        return off(0, why.empty() ? "the game does not find the picture" : why), 0;
    uint32_t id = made ? made->id : 0;
    {
        ai::Lock lock;
        ai::Cat c;
        if (!lock.held || !ai::cat_read(c))
            return later("the game's item list cannot be read now");
        if (made) {
            if (const auto at = ai::cat_find(c, id)) {
                why = rules::check(mem, at, *made->kit);
                if (!why.empty())
                    return off(0, why), 0;
                return made->load = g_load_over_gen, id;
            }
            g_parents.clear();  // (the list is a new one: the same id is made once more)
        }
        for (uint32_t slot = 0; !id && slot < rules::PER_WAY; ++slot) {
            const uint32_t t = rules::id_of(way, slot);
            if (std::none_of(g_made.begin(), g_made.end(), [t](const Made& x) { return x.id == t; }) && !wd_find(t) && !wd_slot(t) &&
                !ai::cat_find(c, t, nullptr, true))
                id = t;
        }
        if (!id)
            return off(way, "there is no room for one more colour"), 0;
        // The first one that can be copied. The others are named: "1ce34b65 is not in the game's list now", ...
        auto kit = std::make_unique<rules::Kit>();
        const auto find = [&](uint32_t h) { return uint64_t(ai::cat_find(c, h)); };
        uint32_t donor = 0;
        bool passes = false;
        std::string others;
        for (const uint32_t h : way == 1 ? std::vector<uint32_t>{rules::OWN} : std::vector<uint32_t>(std::begin(OTHERS), std::end(OTHERS))) {
            why = rules::copy_of(mem, find, h, id, key, *kit);
            if (why.empty()) {
                donor = h;
                break;
            }
            passes |= why == rules::NOT_THERE;
            char name[16];
            snprintf(name, sizeof name, "%08x: ", h);
            others += (others.empty() ? "" : ", ") + (name + why);
        }
        if (!donor)
            return passes ? later("no eye item to copy (" + others + ")") : (off(way, "no eye item to copy (" + others + ")"), 0);
        const bool in = ai::seh_insert(rules::arm(*kit));
        ai::Cat after;
        const uintptr_t at = in && ai::cat_read(after) ? ai::cat_find(after, id) : 0;
        why = !in ? "the game's insert failed" : !at || after.cnt != c.cnt + 1 ? "the game's item list does not hold the new item" : rules::check(mem, at, *kit);
        if (!why.empty()) {
            kit.release();  // (not known who still reads this memory: it stays, and so does whatever the list has now)
            return off(0, why), 0;
        }
        if (kit->from != donor)
            others += (others.empty() ? "" : ", ") + std::string("its worn state is its parent's");
        logf("OWN EYES: item %08x made from %08x (jason_eyes=%d): model %016llx, picture %016llx in its worn state, %u states, list %u -> %u%s", id, donor, way,
             (unsigned long long)kit->model(), (unsigned long long)key, kit->n, c.cnt, after.cnt, others.empty() ? "" : (" (" + others + ")").c_str());
        // its parents stay as long as it does (an insert of an entry that is there = one more reference)
        uint32_t up = rules::field<uint32_t>(kit->rec, 0x04);
        for (int depth = 0; depth < 4 && up && up != id && std::find(g_parents.begin(), g_parents.end(), up) == g_parents.end(); ++depth) {
            ai::Cat now;
            const uintptr_t p = ai::cat_read(now) ? ai::cat_find(now, up) : 0;
            if (!p || !ai::seh_insert(reinterpret_cast<const void*>(p)))
                break;
            g_parents.push_back(up);
            const uintptr_t again = ai::cat_read(now) ? ai::cat_find(now, up) : 0;  // (the list may have moved)
            if (!again || !rd(again + 4, up))
                break;
        }
        if (!made)
            g_made.emplace_back(), made = &g_made.back();
        made->id = id, made->donor = donor, made->way = way, made->key = key, made->load = g_load_over_gen, made->kit = std::move(kit);
    }
    if (!fits(id))
        return off(way, "the game does not take the new item into an outfit"), 0;
    g_waits.clear();
    return id;
}

// ---- what he wears, from the list the game builds his body from
struct Seen {
    uintptr_t look = 0;           // the game makes a new one every time he is dressed
    bool own_head = false;
    uint32_t eyes = 0, item = 0;  // how many eye pieces, and the last of them
    bool his() const { return eyes == 1 && rules::plain(item) == rules::OWN; }  // (his own ones or ours: no copied head)
};
Seen seen_on(uintptr_t actor)
{
    Seen s;
    const auto data = surface::ptr(surface::ptr(actor + 40) + 0x150), list = surface::ptr(data + 32);
    const auto n = surface::at<uint32_t>(data + 28);
    if (!data || !list || !n || n > 128 || n > surface::at<uint32_t>(data + 24))
        return s;
    s.look = data;
    for (uint32_t i = 0; i < n; ++i) {
        const auto item = surface::at<uint32_t>(list + 272 * i + 16);
        s.own_head |= item == OWN_HEAD;
        if (surface::at<uint32_t>(list + 272 * i + 28) == rules::PLACE)
            ++s.eyes, s.item = item;
    }
    return s;
}

// ---- one body: himself, or his copy in F5
enum class Step { rest, piece, whole, look };
struct Body {
    const char* name = "";
    bool preview = false;
    uintptr_t actor = 0;
    vise::NativeHandle h{};
    uint32_t load = 0;
    uint64_t key = 0, was = 0;    // the picture on his eyes that counts now, and the last one there was
    double since = 0;             // since when it is the same one
    double alone = 0, bare = 0;   // since when he wears one of ours without a colour behind it, or no eyes at all
    double look_at = 0;
    uint32_t on = 0;              // the piece of ours he was seen with: a whole outfit of Modmee's gets it too
    rules::Puts puts, backs;      // how often ours may go on, and how often his own
    iris_live::Held held;         // what it waits for
    // the put-on that is under way
    Step step = Step::rest;
    uint32_t want = 0;
    double began = 0, at = 0;
    bool whole = false;           // his whole outfit was already tried for it
    std::vector<Item> before;     // what he wore, as the game's reader tells it
    uintptr_t with = 0;           // the first look of his with the piece in it
    std::vector<Item> lost;       // what he wore before and not in that one: it went with the piece
    std::vector<Item> wears;      // what he wears until something of this is on
    uintptr_t seen = 0;           // the look that was read from
    WdPut put;
};
Body make_body(const char* name, bool preview)
{
    Body b;
    b.name = name, b.preview = preview;
    return b;
}
Body g_copy = make_body("F5", true), g_played = make_body("player", false);

void rest(Body& b)
{
    b.put.drop();
    b.before.clear(), b.wears.clear(), b.lost.clear();
    b.with = 0;
    b.step = Step::rest;
}
void fresh(Body& b, uintptr_t actor, vise::NativeHandle h)
{
    if (!actor && !b.actor && b.step == Step::rest)
        return;
    rest(b);
    b = make_body(b.name, b.preview);
    b.actor = actor, b.h = h, b.load = g_load_over_gen;
}
bool gone(const Body& b) { return !exists(b.h) || ped_ptr_by_handle(b.h) != b.actor || !bs_same(entity_guid(b.actor), b.h); }
// Why nothing may go on him now. nullptr: it may.
const char* busy(const Body& b)
{
    if (in_load())
        return "the game is loading";
    if (g_bs_sv || g_bs_sq)
        return "the game is saving";
    if (g_game_cut || g_bs_on)
        return "a cutscene, or he is on someone else's body";
    if (coll_valid(g_pending))
        return "clothes are still on their way";
    if (b.preview) {
        if (g_cc.cmp)
            return "the comparison with before is on";
        if (!surface::editor_ready() || clothing_rgb::busy() || g_wd_copy.st)
            return "F5 is still dressing the preview";
        return cc_pose_target() == b.actor ? nullptr : "the preview is not ready yet";
    }
    if (const char* why = iris_live::world_wait(PERSCHAR_JASON))
        return why;
    if (g_wd_keep.st || g_gt_pend >= 0)
        return "clothes are still on their way";
    if (!wheel_allowed(PERSCHAR_JASON) || gt_who_of(b.actor) != PERSCHAR_JASON || game_style_due(PERSCHAR_JASON) || shower_active(PERSCHAR_JASON) || bs_is_body(b.h))
        return "the game or another part of Modmee is dressing him";
    return nullptr;
}

// One piece over what he wears: layer1021::equip without its checks for clothes. 1 taken, 0 its files are on their way, -1 not
int one_piece(Body& b, bool first)
{
    uintptr_t model = 0;
    uint32_t type = 0;
    if (layer1021::stopped || !site_ok(layer1021::key_site) || !site_ok(layer1021::loaded_site) || !site_ok(layer1021::request_site) ||
        !rd(b.actor + 0x20, model) || !model || !rd(model + 0x264, type))
        return -1;
    if (first)
        ct_allow(b.want, rules::BASE);
    layer1021::Key key{};
    if (const int ready = layer1021::prepare(&key, Item{b.want, rules::BASE}, type && type != 0xf6a70676u, first); ready != 1)
        return ready;
    if (gone(b))
        return -1;
    vise::NativeCall n{};
    n.push_handle(b.h);
    n.push_u64(uint64_t(key.item) | (uint64_t(key.variant) << 32));
    n.push_u64(key.flags);
    n.push_bool(true);
    GtOwn own(b.actor);
    return call(nat::APPLY_INVENTORY_ITEM_TO_PED, n) && n.return_bool() ? 1 : -1;
}
void to(Body& b, Step s) { b.step = s, b.at = g_now; }
// A beard, a tint of the hair, nails: the game's reader leaves them out of its list at times.
bool on_his_face(uint32_t item)
{
    const int kind = wd_kind_of(item);
    return kind >= 0 && size_t(kind) < std::size(wd::CATS) && wd::CATS[kind].group == 1;
}
// The game or another part of Modmee is at it, or has dressed him since the start: then nothing read before that goes back on.
bool put_off(Body& b)
{
    const char* why = b.step == Step::look ? nullptr : busy(b);
    if (const auto look = why ? 0 : seen_on(b.actor).look; look && look != b.seen) {
        b.seen = look;
        bool all = false;
        const auto now = capture(b.h, &all);
        const bool other = b.step != Step::look ? !all || now != b.wears : std::any_of(now.begin(), now.end(), [&](const Item& i) {
            return i.h != rules::OWN && !on_his_face(i.h) && std::find(b.before.begin(), b.before.end(), i) == b.before.end();
        });
        if (other)
            why = "he was given other clothes in the meantime";
    }
    if (!why)
        return false;
    logf("OWN EYES: %s: item %08x put off: %s", b.name, b.want, why);
    rest(b);
    b.look_at = g_now + 0.5;
    return true;
}
void start(Body& b, uint32_t want);
// It did not go on. After one of ours he gets his own eyes back, unless he has them or eyes of another look.
void gave_up(Body& b, const char* why)
{
    const int way = rules::way_of(b.want);
    const Seen s = seen_on(b.actor);
    logf("OWN EYES: %s: item %08x did not go on after %.0f ms (%s), eye pieces on him %u, item %08x", b.name, b.want, (g_now - b.began) * 1000, why, s.eyes, s.item);
    rest(b);
    if (!way)
        return;
    if (s.look && !s.eyes)
        off(way, "he had no eyes with it");
    else if (++g_failed[way] >= 2)
        off(way, "it did not go on twice");
    if (s.look && (s.eyes > 1 || rules::ours(s.item) || (!s.eyes && s.own_head)))
        start(b, rules::OWN);
}
// The way every imported garment goes on: what he wears, as a whole, with his eye item in it (request() makes it ours).
void as_a_whole(Body& b, const char* why)
{
    if (b.step != Step::rest && put_off(b))
        return;
    b.put.drop();
    if (b.whole)
        return gave_up(b, why);
    b.whole = true;
    // What he wears now counts: something may have been taken off him since the start. Only what went with the piece comes back.
    if (const Seen s = seen_on(b.actor); s.eyes < 2) {
        bool all = false;
        auto now = capture(b.h, &all);
        if (!all || now.empty())
            return gave_up(b, "what he wears cannot be read");
        for (const auto& i : b.lost)
            if (s.item == b.want && std::find(now.begin(), now.end(), i) == now.end())
                now.push_back(i);
        b.before = now;
    }
    b.lost.clear(), b.with = 0;
    const auto has = [](const std::vector<Item>& row, auto&& f) { return std::any_of(row.begin(), row.end(), f); };
    auto want = b.before;
    if (!has(want, [](const Item& i) { return i.h == rules::OWN; }))
        want.push_back({rules::OWN, rules::BASE});
    // The game's reader leaves a beard, a hair tint or nails out of its list at times: those come from the last whole outfit.
    static const std::vector<Item> none;
    const auto game = g_gt_game.find(PERSCHAR_JASON);
    const auto& last = b.preview ? (g_wd_copy_settled.who == PERSCHAR_JASON ? g_wd_copy_settled.items : none) :
                       g_gt_cur >= 0 && size_t(g_gt_cur) < g_gt_outs.size() && g_gt_outs[size_t(g_gt_cur)].who == PERSCHAR_JASON ? g_gt_outs[size_t(g_gt_cur)].want :
                       game != g_gt_game.end() && game->second.actor == b.actor ? game->second.pieces : none;
    for (const auto& i : last) {
        if (on_his_face(i.h) && !has(want, [&](const Item& x) { return x.h == i.h || wd_kind_of(x.h) == wd_kind_of(i.h); }))
            want.push_back(i);
    }
    logf("OWN EYES: %s: item %08x as one piece: %s. Now with the whole outfit, %zu pieces (%zu read off him)", b.name, b.want, why, want.size(), b.before.size());
    b.wears = capture(b.h), b.seen = seen_on(b.actor).look;
    to(b, Step::whole);
    std::string refused;
    if (!b.put.ask(want, &refused))
        gave_up(b, refused.empty() ? "the game takes no outfit now" : refused.c_str());
}
void start(Body& b, uint32_t want)
{
    bool all = false;
    b.before = gone(b) ? std::vector<Item>{} : capture(b.h, &all);
    if (!all || b.before.empty()) {
        rest(b);
        b.look_at = g_now + 0.5;
        return;
    }
    b.wears = b.before, b.seen = seen_on(b.actor).look;
    if (!g_stock)
        iris_live::tex::bind(rules::OWN_MAP, g_stock);
    b.want = want, b.whole = false, b.on = 0;
    b.began = g_now;
    (rules::ours(want) ? b.puts : b.backs).asked(g_now);
    const int r = one_piece(b, true);
    if (r < 0)
        return as_a_whole(b, "refused");
    to(b, r ? Step::look : Step::piece);
}
// It is on. What its three materials hold tells the two ways apart later, together with the picture on the screen.
void done(Body& b, const surface::Eye& e, const surface::Lease& lease)
{
    const size_t lost = b.lost.size();
    if (lost && !b.whole) {
        char why[80];
        snprintf(why, sizeof why, "it is on, but %zu other pieces are gone (%08x)", lost, b.lost[0].h);
        return as_a_whole(b, why);
    }
    const auto entry = e.m[0].entry;
    const int way = rules::way_of(b.want);
    logf("OWN EYES: %s: item %08x is on after %.0f ms (%s, %s), its materials hold %s, look %016llx%s", b.name, b.want, (g_now - b.began) * 1000,
         way == 1 ? "jason_eyes=1, his own eyes with the coloured picture" : way == 2 ? "jason_eyes=2, other eyes with the coloured picture" : "his own again",
         b.whole ? "whole outfit" : "one piece",
         !surface::all(e, entry) ? "different pictures" : entry == lease.entry ? "the chosen colour" : entry == iris_live::tex::read(rules::OWN_MAP).entry ? "his stock picture" : "another picture",
         (unsigned long long)e.appearance, lost ? (", other pieces gone: " + std::to_string(lost)).c_str() : "");
    b.on = way ? b.want : 0;
    if (way)
        g_failed[way] = 0, b.backs = {};  // (every colour that went on can be taken back at once, however many there were)
    rest(b);
}
void look(Body& b, const surface::Lease& lease)
{
    const Seen s = seen_on(b.actor);
    surface::Eye e{};
    const bool right = s.look && s.eyes == 1 && s.item == b.want;
    // What is missing in the first look with the piece in it went with the piece. What is missing before that, or only in a later
    // look (its materials can take a moment), somebody took off him.
    if (right ? !b.with || b.with == s.look : s.look && s.look != b.seen && s.eyes < 2 && s.item != b.want) {
        bool all = false;
        const auto now = capture(b.h, &all);
        const auto missing = [&](const Item& i) { return i.h != rules::OWN && !surface::eye_slot(i.h) && std::find(now.begin(), now.end(), i) == now.end(); };
        if (all && right) {
            b.with = s.look, b.lost.clear();
            std::copy_if(b.before.begin(), b.before.end(), std::back_inserter(b.lost), missing);
        } else if (all)
            std::erase_if(b.before, missing);
    }
    if (right && surface::scan(b.actor, rules::OWN, e))
        return done(b, e, lease);
    if (g_now - b.at < SEEN_MOST)
        return;
    if (rules::ours(b.want) && s.look && (!s.eyes || right))  // no eyes, or eyes nobody can say anything about: his own, now
        return gave_up(b, right ? "its materials cannot be read" : "no eye piece stands in his look");
    as_a_whole(b, !s.look ? "his look cannot be read" : !s.eyes ? "no eye piece stands in his look" : right ? "its materials cannot be read" :
                  s.eyes > 1 ? "it is on next to the other eyes" : "the other eyes are still on");
}
void go_on(Body& b, const surface::Lease& lease)
{
    if (b.step == Step::look)
        return look(b, lease);
    if (put_off(b))
        return;
    if (b.step == Step::piece) {
        const int r = one_piece(b, false);
        if (r == 1)
            to(b, Step::look);
        else if (r < 0 || g_now - b.at > LOADS_MOST)
            as_a_whole(b, r < 0 ? "refused" : "its files did not come");
        return;
    }
    const int r = b.put.poll(b.h);
    if (r == 1)
        to(b, Step::look);
    else if (r < 0)
        gave_up(b, "the whole outfit did not go on");
}
constexpr int UNKNOWN = -2;  // F5 has not said yet which colour it shows
void run(Body& b, int way, uintptr_t actor, vise::NativeHandle h, const surface::Lease& lease, int rgb)
{
    if (b.actor != actor || b.load != g_load_over_gen || !bs_same(b.h, h))
        fresh(b, actor, h);
    if (b.step != Step::rest)
        return go_on(b, lease);
    if (g_now < b.look_at || rgb == UNKNOWN)
        return;
    b.look_at = g_now + 0.1;
    const Seen s = seen_on(actor);
    if (!s.look)
        return;
    if (s.eyes && !s.his())
        b.on = 0;  // another look, with eyes of its own: nothing of this is for it
    if (s.eyes == 1 && s.item == rules::OWN)
        b.backs.is_on(g_now);  // (they stayed on: the count of tries starts anew)
    const bool counts = s.his() && rgb >= 0 && lease.set && lease.rgb == rgb && lease.eye.ped == actor && lease.gen == g_load_over_gen &&
                        lease.src == surface::Source{PERSCHAR_JASON, rules::OWN, rules::BASE, rules::OWN_MAP};
    const uint64_t key = counts ? lease.key : 0;
    if (key != b.key)
        b.key = key, b.since = g_now;
    if (key && key != b.was)
        b.was = key, b.puts = {};
    const int wears = s.eyes == 1 ? rules::way_of(s.item) : 0;
    b.alone = !wears || key ? 0 : b.alone ? b.alone : g_now;
    b.bare = s.eyes || !s.own_head ? 0 : b.bare ? b.bare : g_now;
    const rules::Now now{way, wears, rgb >= 0 && s.his(), key && g_now - b.since >= STEADY_FOR, b.alone ? g_now - b.alone : 0};
    auto eyes = rules::decide(now);
    uint32_t id = 0;
    if (eyes == rules::Eyes::colour) {
        id = b.puts.over() ? 0 : item_for(way, key);
        if (!id && wears && (is_off(way) || wears != way))
            eyes = rules::Eyes::own;
    }
    if (id && s.eyes == 1 && s.item == id) {
        b.on = id, b.puts.is_on(g_now), b.held = {};
        return;
    }
    if (eyes == rules::Eyes::own)
        b.on = 0;
    // Never without eyes: the game's own save can hold an id of ours that this start does not know.
    const bool none = b.bare && g_now - b.bare >= BARE_FOR;
    const uint32_t want = none || eyes == rules::Eyes::own ? rules::OWN : id;
    if (!want || !(want == rules::OWN ? b.backs : b.puts).may(g_now))
        return;
    if (const char* why = busy(b)) {
        if (b.held.tell(why))
            logf("OWN EYES: %s: item %08x waits for %.0f s: %s", b.name, want, g_now - b.held.since, why);
        return;
    }
    b.held = {};
    if (none) {
        logf("OWN EYES: %s: his own head has no eyes, his own ones go on", b.name);
        b.bare = 0;
    }
    start(b, want);
}

// ---- what a whole outfit of Modmee's is sent to the game with (wardrobe_backend_1021.inc)
std::vector<Item> request(std::vector<Item> want, const void* owner)
{
    if (g_made.empty())
        return want;
    // The piece he was seen with: for that body only, and not after a load. The parts that ask run before tick(), the game's list
    // may be a new one without the item, and with an item it does not know the game takes nothing of the outfit.
    const auto seen_with = [](const Body& b, uintptr_t now) { return b.actor == now && b.load == g_load_over_gen ? b.on : 0; };
    const uint32_t id = owner == &g_copy.put ? g_copy.want : owner == &g_played.put ? g_played.want :
                        owner == &g_wd_copy ? seen_with(g_copy, cc_doll_ptr()) : owner == &g_wd_keep ? seen_with(g_played, real_player_ptr()) : 0;
    if (rules::ours(id))
        rules::put_in(want, id);
    return want;
}
const void* wearer(const void* owner)  // whose outfit it is, for the combined tattoos
{
    return owner == &g_copy.put ? &g_wd_copy : owner == &g_played.put ? &g_wd_keep : owner;
}

int g_way = 0;
uint32_t g_load = 0;
void let_go()
{
    fresh(g_copy, 0, {}), fresh(g_played, 0, {});
    if (g_stock)
        iris_live::tex::unbind(g_stock);
    g_stock = 0;
}
void tick()
{
    const int way = g_cfg.jason_eyes ? std::clamp(g_cfg.jason_eyes_way, 1, 2) : 0;
    if (way != g_way) {
        logf("OWN EYES: jason_eyes=%d: %s", way,
             way == 1 ? "a colour on Jason's own eyes also gets a copy of his eye piece that names the coloured picture" :
             way == 2 ? "a colour on Jason's own eyes also gets a copy of another eye piece that names the coloured picture" :
                        "a colour on Jason's own eyes is on their material only, as in 0.42.6");
        g_way = way;
    }
    if (g_load_now || g_load_screen)
        g_calm = g_ran = false;
    else
        save_notes();
    store_tick(way || !g_made.empty());
    if (!way && g_made.empty())
        return;
    if (g_load_now || g_load_screen || g_load != g_load_over_gen) {
        let_go();
        g_load = g_load_over_gen;
        return;
    }
    const auto me = real_player_ptr();
    if (g_who_played != PERSCHAR_JASON || !me) {
        fresh(g_copy, 0, {}), fresh(g_played, 0, {});
        return;
    }
    if (g_cc.open) {
        fresh(g_played, 0, {});
        const auto p = cc_doll_ptr();
        if (!p || p == me || g_cc_who != PERSCHAR_JASON || g_doll.who != PERSCHAR_JASON || g_pe.on || g_npc_browse)
            return fresh(g_copy, 0, {});
        const bool known = surface::visit.ped == p && !iris_live::g_preview.on;
        return run(g_copy, way, p, g_doll.h, surface::copy, known ? surface::visit.rgb : UNKNOWN);
    }
    fresh(g_copy, 0, {});
    run(g_played, way, me, real_player_ped(), surface::player, iris_live::saved_rgb(PERSCHAR_JASON));
}
void shutdown()
{
    let_go();
    if (g_guarded)
        logf("OWN EYES: this part of Modmee stays in memory: he can still wear the coloured eyes, and no save may hold them");
}
}  // namespace eye_piece
