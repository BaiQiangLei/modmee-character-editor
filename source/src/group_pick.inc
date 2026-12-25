// The other people of one group (#51, modmee.ini group_rows; 0.42.6 had them as group_people, and off: the game made none of them).
// Seen right in the game on 24 December 2026, since they are asked for by the outfit's name (spawn_outfit.inc).
// A model of the People list is often many people. The game keeps a list of numbered outfits for it (model_outfits), and
// each number is a whole person: head, hair, body and clothes. The list entry stands for one of them, whoever was read
// last. Here the others are looked at one after another, without meeting them in the street: a copy is made in the outfit
// asked for (spawn_ped takes the number), in the place of F5's own copy and unseen. It is read twice and goes through the
// check every person goes through. Only then it is shown, and F5's own copy is out of sight meanwhile. "Put this one on"
// (group_pick_menu.inc) keeps that very read in a file of its own (plugin.cpp, GroupRead) and then goes the ways of the
// Copy row, as a press on the list entry does.
// GUESS: one number always gives the same person, and every number of the list can be made anywhere. If the first is
// wrong for somebody, the one put on is still the one who was looked at: their pieces are kept, not their number.
bool same_h(vise::NativeHandle a, vise::NativeHandle b);
bool su_look_busy(bool to_ask);
bool cc_people_edit();
extern bool g_cc_head_pick;
// ---- the choices (plugin.cpp: g_group_read), for the files around this one
const GroupRead* group_of(uint64_t model)
{
    const auto it = g_group_read.find(model);
    return it == g_group_read.end() ? nullptr : &it->second;
}
// Is a pick of a look on its way? (su_look_busy, and a pick of the same model again)
bool group_picking()
{
    return ol_busy() || (g_who_played != PERSCHAR_JASON &&
                         (g_bc_want.load() != -1 || (g_cfg.enabled && (g_src_force || g_stage == Stage::WaitModel || g_stage == Stage::BuildSrc))));
}
// Before a choice changes for a pick: the choices of now count again when that pick fails (group_back).
double g_group_was_at = 0;
void group_begin()
{
    if (!g_group_was_on || !group_picking())
        g_group_was = g_group_read;
    g_group_was_on = true;
    g_group_was_at = g_now;
}
void group_forget(uint64_t model);  // group_pick_menu.inc: what was remembered about the model's record is read again
// The person who stands for the model from now on. read 0: the model's own record. kit: their outfit, kept in memory with
// the model while their pieces are in use (hold_outfit).
void group_set(uint64_t model, uint32_t read, uint32_t kit)
{
    GroupRead& g = g_group_read[model];
    const GroupRead was = g;
    g.read = read;
    if (kit) {
        std::erase(g.kits, kit);
        g.kits.insert(g.kits.begin(), kit);
        if (g.kits.size() > GROUP_KITS)
            g.kits.resize(GROUP_KITS);
    }
    if (g == was)
        return;
    g_group_dirty = true;
    group_forget(model);
}
// The model's record is somebody else's now (the nearest person was read): it counts. true: somebody chosen had stood for the model.
bool group_own(uint64_t model)
{
    if (!group_read_of(model))
        return false;
    group_begin();
    group_set(model, 0, 0);
    logf("group: model %016llx stands for its own record again", static_cast<unsigned long long>(model));
    return true;
}
// One more outfit whose pieces are in use, behind the one of the person chosen (hold_outfit): a part copied once.
void group_kit_add(uint64_t model, uint32_t kit)
{
    if (!kit)
        return;
    GroupRead& g = g_group_read[model];
    if (std::find(g.kits.begin(), g.kits.end(), kit) != g.kits.end())
        return;
    g.kits.insert(g.kits.begin() + (g.read && !g.kits.empty() ? 1 : 0), kit);
    if (g.kits.size() > GROUP_KITS)
        g.kits.resize(GROUP_KITS);
    g_group_dirty = true;
}
// The choices are written a moment after they changed, whole or not at all, and beside the game as the other small files
// are (save_beside.inc: the disk's part of one took 6 to 30 ms of a picture). One is on its way at a time; a file that
// cannot be written is tried again.
struct GroupWrite {
    std::filesystem::path file;
    std::string text;
    bool ok = false;
    std::atomic<bool> done{false};  // set last
};
std::shared_ptr<GroupWrite> g_group_write;
void group_list_give()
{
    auto w = std::make_shared<GroupWrite>();
    w->file = group_list();
    size_t n = 0;
    char b[40];
    for (const auto& [m, x] : g_group_read) {
        if (++n > GROUP_MODELS)
            break;
        snprintf(b, sizeof b, "person %016llx %08x\n", static_cast<unsigned long long>(m), x.read);
        w->text += b;
        for (const uint32_t k : x.kits) {
            snprintf(b, sizeof b, "outfit %016llx %08x\n", static_cast<unsigned long long>(m), k);
            w->text += b;
        }
    }
    const auto work = [w] {
        struct Done {
            GroupWrite& w;
            ~Done() { w.done.store(true, std::memory_order_release); }
        } over{*w};
        std::error_code ec;
        std::filesystem::create_directories(w->file.parent_path(), ec);
        w->ok = publish_file(w->file, true, [&](FILE* f) { return std::fwrite(w->text.data(), 1, w->text.size(), f) == w->text.size(); },
                             [&](const std::filesystem::path& p) {
                                 std::error_code e;
                                 return std::filesystem::file_size(p, e) == w->text.size() && !e;
                             });
    };
    g_group_dirty = false;  // (a choice made from here on is written after this one)
    g_group_write = w;
    if (!g_disk.give(work))
        work();
}
void group_keep_tick()
{
    static double next = 0;
    static bool said = false;
    if (g_group_was_on && !group_picking() && g_now - g_group_was_at > 1.0)
        g_group_was_on = false;  // the pick came on, or it was one that is done at the press
    if (g_group_write) {
        if (!g_group_write->done.load(std::memory_order_acquire))
            return;
        if (std::exchange(g_group_write, nullptr)->ok)
            said = false;
        else {
            g_group_dirty = true, next = g_now + 10.0;
            if (!said)
                logf("group: %ls could not be written - it is tried again, the choices hold until the game closes", group_list().filename().c_str());
            said = true;
        }
    }
    if (!g_group_dirty || g_group_was_on || g_now < next || !g_cfg.group_rows)
        return;
    next = g_now + 1.0;
    group_list_give();
}
// One line of a saved character: "groupread <model> <read>", a person of a group it is made of
bool group_line(const std::string& l, uint64_t& model, uint32_t& read)
{
    unsigned long long m = 0;
    unsigned r = 0;
    int end = 0;
    if (sscanf(l.c_str(), "groupread %16llx %8x%n", &m, &r, &end) != 2 || end != 35 || l.size() != 35 || !m || !r)
        return false;
    model = m, read = r;
    return true;
}
// Only a part of a saved character is taken. Is its person of this group somebody else than the one who stands for it now?
bool group_saved_other(const std::vector<std::string>& lines, uint64_t model)
{
    if (!g_cfg.group_rows || !model)
        return false;
    uint32_t kept = 0;
    for (const std::string& l : lines) {
        uint64_t m = 0;
        uint32_t read = 0;
        if (group_line(l, m, read) && m == model)
            kept = read;
    }
    return kept != group_read_of(model);
}
// The nearest person gives a body or a head: from now on the model's own record is meant again ("": fine)
std::string group_nearest(uint64_t model);  // group_pick_menu.inc
// A press on a list entry or on The nearest person (cpy_press_person): the entry means the model's own record, as in
// 0.42.5, also after somebody else of that group was chosen. Whoever was chosen before counts again if nothing was put on.
struct GroupPress {
    bool go = true, changed = false, once = false;
    int mode = 0;
    uint64_t model = 0;
    size_t steps = 0;
    explicit GroupPress(const CcRow& r);
    ~GroupPress();
    GroupPress(const GroupPress&) = delete;
    GroupPress& operator=(const GroupPress&) = delete;
    void own(uint64_t m);
    bool ok() const { return go; }  // false: refused, and the note says why
};

namespace group_pick {
constexpr uint64_t VISIBLE = 0x37B27ED0E86B4B03ull;     // SET_ENTITY_VISIBLE
constexpr uint64_t OUR_SCRIPTS = 0x341ECCCD9DD4E67Full;  // DOES_ENTITY_BELONG_TO_THIS_SCRIPT
constexpr double CALM = 0.25;    // after the last press, before anything is asked of the game
constexpr double ASKED = 6.0;    // for the game to take the request for a copy
constexpr double MADE = 15.0;    // for a copy to stand there, and again for it to be dressed
constexpr double LATE = 120.0;   // a copy that comes after MADE is not used any more, but it is still taken away (strays)
constexpr double FIRST = 0.6, AGAIN = 0.15;  // the first look at a fresh copy, and every one after it
constexpr double SHAPE = 4.0;    // for the body's shape to come after the pieces
constexpr double REFUSED = 1.5;  // the same pieces, refused by the check for so long: that is an answer
constexpr size_t SHAPED = 20;    // so many body values: the shape is there
constexpr int REFUSED_MAX = 10, FAILED_MAX = 3;  // in a row: then it stops and says so
using Kits = variants::Kits;
using Kit = std::pair<uint64_t, uint32_t>;

// A body made here. Only the script it was made in may touch it, and what one script thread hid only that one shows.
struct Body {
    vise::NativeHandle h{};
    uintptr_t owner = 0, ptr = 0;
    uint32_t key = 0;  // the script thread (0: the game does not tell)
    uint64_t model = 0;
    uint32_t kit = 0;
    bool ours = false;  // its outfit was asked for here and by nobody else
};
enum class Step { Off, Rest, Outfit, Ask, Wait, Read, Shown };
struct State {
    Step step = Step::Off;
    int index = -1;    // the list entry (g_people)
    uint64_t model = 0;
    int at = -1, dir = 1;  // the place in the group's list that is asked for, and which way the last press went
    double began = 0, pressed = 0, since = 0, next = 0, odd = 0, hide = 0, beat = 0;
    int walked = 0, refused = 0, failed = 0;  // since the last press
    int left_out = 0;                         // people the check refused, since it began
    SpawnTask task;
    std::string no;  // why the last request could not be made, for the log
    Body made, shown;      // the one on its way, the one in sight
    int shown_at = -1;
    PersonRead who;        // the one in sight, as read: this is who is put on
    bool settled = false;  // made is frozen in place
    variants::Look seen;   // the read of made before this one
    std::vector<Item> worn;  // what made wears while the check refuses it
    // where it began: when one of these changes, it ends
    vise::NativeHandle of{};
    uint32_t who_on = 0, load = 0;
    int look = 0;
    size_t undo = 0, redo = 0;
} g;
// F5's own copy while somebody is shown in its place. It comes back the way it went: in the same script thread.
struct Hidden {
    vise::NativeHandle h{};
    uintptr_t owner = 0, ptr = 0;
    uint32_t key = 0;
    double due = 0;  // since when it should be in sight again
} g_hidden;
// The page: under which list entry the rows stand, and whether they were used on this visit
struct Page {
    int entry = -1;
    bool open = false;
    std::string said;  // why nobody is shown any more
} page;
struct Group {
    Kits kits;
    double next = 0;
};
std::map<uint64_t, Group> g_groups;
std::set<Kit> g_refused;  // refused by the check: not asked for again until the game is started again
std::vector<std::pair<SpawnTask, uint64_t>> g_stray;  // let go of while the game was still making them
struct Threads {  // the threads of the copy's game script that run the mod: the one that does it most makes the copies
    uint32_t key[4] = {};
    int n[4] = {};
} g_threads;
uint32_t g_key = 0;
bool g_key_ok = false;

// The people of a group, in the game's order. Empty: one person only, or not known (asked again after 5 s).
const Kits& people(uint64_t model)
{
    Group& x = g_groups[model];
    if (x.kits.empty() && g_now >= x.next) {
        x.next = g_now + 5.0;
        x.kits = variants::catalogue(model);
        if (x.kits.size() > 1)
            logf("group: model %016llx has %zu people", static_cast<unsigned long long>(model), x.kits.size());
    }
    return x.kits;
}
int place_of(uint64_t model, uint32_t kit)
{
    const Kits& k = people(model);
    for (size_t i = 0; kit && i < k.size(); ++i)
        if (k[i].first == kit)
            return static_cast<int>(i);
    return -1;
}
// Whose record stands for the model now: their place in the list (-1: not known). Read from the disk when it can have
// changed: another choice, another look worn, a pick that began or ended. again: at a press.
int place_now(uint64_t model, bool again = false)
{
    struct Seen {
        uint64_t model = 0;
        uint32_t read = 0;
        int look = 0, at = -1;
        bool picking = false;
        double until = 0;
    };
    static Seen s;
    const uint32_t read = group_read_of(model);
    const int look = cc_look_now();
    const bool picking = group_picking();
    if (again || s.model != model || s.read != read || s.look != look || s.picking != picking || g_now >= s.until) {
        PersonRead r;
        const int at = person_load(model, r) ? place_of(model, r.kit) : -1;
        s = {model, read, look, at, picking, g_now + (at < 0 ? 5.0 : 60.0)};
    }
    return s.at;
}
uint64_t model_at(int index)
{
    const auto& all = cc_people_hashes();
    return index >= 0 && static_cast<size_t>(index) < all.size() ? all[index] : 0;
}
bool thread_here(uintptr_t owner, uint32_t key) { return owner && in_owner_script(owner) && (!key || cur_script_key(nullptr) == key); }
bool here(const Body& b) { return b.h.valid() && thread_here(b.owner, b.key); }
bool ours(vise::NativeHandle h) { return same_h(g.made.h, h) || same_h(g.shown.h, h); }  // a body of this file (cc_orphan_tick)
// What the editor's view circles (cc_cam_tick; 0: F5's own copy, as ever)
uintptr_t shown_ptr() { return g.shown.ptr && g.shown.h.valid() && exists(g.shown.h) ? g.shown.ptr : 0; }

// The bodies made here, in the game's process environment: after a reload of the mod in the middle they are deleted.
void env()
{
    static std::string last;
    std::string v;
    char b[96];
    for (const Body* x : {&g.made, &g.shown}) {
        if (!x->h.valid())
            continue;
        snprintf(b, sizeof b, "%llx %llx %llx %llx;", static_cast<unsigned long long>(x->h.lo), static_cast<unsigned long long>(x->h.hi),
                 static_cast<unsigned long long>(x->owner), static_cast<unsigned long long>(x->model));
        v += b;
    }
    if (v == last)
        return;
    last = v;
    SetEnvironmentVariableA("MODMEE_GROUP_LIVE", v.empty() ? nullptr : v.c_str());
}
void left_behind()  // once, at the start of the mod
{
    static bool done = false;
    if (done)
        return;
    done = true;
    char v[256] = {};
    const DWORD n = GetEnvironmentVariableA("MODMEE_GROUP_LIVE", v, sizeof v);
    const char* s = v;
    unsigned long long lo = 0, hi = 0, ow = 0, mo = 0;
    int used = 0;
    while (n > 0 && n < sizeof v && sscanf(s, "%llx %llx %llx %llx;%n", &lo, &hi, &ow, &mo, &used) == 4 && used > 0) {
        vise::NativeHandle h{};
        h.lo = lo, h.hi = hi;
        cc_orphan_add(h, static_cast<uintptr_t>(ow), mo, 0.0, false);
        logf("group: a copy an earlier load of the mod made may still stand - it is deleted from inside its own game script");
        s += used;
        used = 0;
    }
    SetEnvironmentVariableA("MODMEE_GROUP_LIVE", nullptr);
}
void let_go(Body& b)
{
    if (b.h.valid()) {
        if (here(b) && exists(b.h) && cc_seen(b.h))
            ent_call(VISIBLE, b.h, 0);
        cc_orphan_add(b.h, b.owner, b.model, 0.0, true, b.ptr);
        if (b.ptr) {
            hl_drop(b.ptr);
            doll_forget(b.ptr);
        }
    }
    if (b.ours)
        hold_drop(b.model, b.kit);
    b = Body{};
}
void strays()
{
    for (size_t i = 0; i < g_stray.size();) {
        vise::NativeHandle h{};
        const int r = spawn_poll(g_stray[i].first, h, LATE);
        if (r == 0) {
            ++i;
            continue;
        }
        if (r > 0 && exists(h)) {
            const uintptr_t p = ped_ptr_by_handle(h);
            if (p)
                doll_forget(p), g_editor_peds[p] = g_now + 3.0;
            cc_orphan_add(h, g_stray[i].first.prog, g_stray[i].second, 0.0, true, p);
        }
        g_stray.erase(g_stray.begin() + static_cast<std::ptrdiff_t>(i));
    }
}
// Two copies let go of may still come in time: the next one is not asked for before that. Late ones do not count.
bool crowded()
{
    return std::count_if(g_stray.begin(), g_stray.end(), [](const auto& s) { return g_now - s.first.started <= MADE; }) >= 2;
}
// F5's own copy in sight again, as soon as its script thread runs. Should that thread not run the mod any more, the hide
// is taken off the game's own list for that body (as cc_vis_untangle does for the played one).
void unhide()
{
    if (!g_hidden.h.valid() || g.shown.h.valid())
        return;
    if (!exists(g_hidden.h)) {
        g_hidden = {};
        return;
    }
    if (g_doll.veiled && same_h(g_doll.h, g_hidden.h))
        return;  // it is being dressed: it stays unseen until then (cc_doll_tick), and is shown after that
    if (!g_hidden.due)
        g_hidden.due = g_now;
    if (thread_here(g_hidden.owner, g_hidden.key)) {
        ent_call(VISIBLE, g_hidden.h, 1);
        g_hidden = {};
        return;
    }
    if (g_now - g_hidden.due < 1.0)
        return;
    const uintptr_t part = g_hidden.key && ped_ptr_by_handle(g_hidden.h) == g_hidden.ptr ? vis_part(g_hidden.ptr) : 0;
    if (part && vis_take(part, 3, g_hidden.key, VIS_REASON_SCRIPT)) {
        logf("group: F5's own copy is in sight again - its script thread stopped, the hide was taken back from outside");
        g_hidden = {};
    } else if (g_now - g_hidden.due >= 3.0 && in_owner_script(g_hidden.owner)) {
        ent_call(VISIBLE, g_hidden.h, 1);  // the last resort: another thread of the same script
        g_hidden = {};
    }
}
// Is F5's own copy one to stand in for? The character is in the editor, dressed, at rest and nobody else's.
bool usable()
{
    const CcDoll& d = g_doll;
    return g_cc.open && g_subj.on && !g_pe.on && d.st == CcDoll::On && d.h.valid() && d.ptr && d.up == 0 && !d.model && !d.veiled && d.want &&
           d.want_who == d.who && (d.who == PERSCHAR_JASON || d.who == PERSCHAR_LUCIA) && d.who == g_cc_who;
}
bool on_page() { return g_cc.page == P_PEOPLE && !cc_people_edit() && !body_preset::browsing && !g_cc_head_pick && !g_npc_browse; }
// Why nobody can be shown right now ("": somebody can)
std::string cannot()
{
    if (g_load_now || g_load_screen)
        return "The game is loading. Try again when it is done.";
    if (hv_on())
        return "Still reading everyone. Wait for it, or stop it on this page.";
    if (group_picking() || su_look_busy(true) || lc_unconfirmed())
        return "Still loading the look. Try again in a moment.";
    if (!usable() || g_cc.cmp || tb_busy())
        return "F5 is still getting the character ready. Try again in a moment.";
    if (!variants::available())
        return "This version of the game cannot be asked for other people of a group.";
    return {};
}
// Something it stood on is gone: it ends (null: it goes on)
const char* over()
{
    if (!g_cfg.group_rows)
        return "group_rows is 0";
    if (!g_cc.open)
        return "F5 closed";
    if (g_load_now || g_load_screen || g.load != g_load_over_gen)
        return "the game loads";
    if (g_cc_who != g.who_on)
        return "the character changed";
    if (!same_h(g.of, g_doll.h) || !usable())
        return "F5's own copy left or was made again";
    if (!on_page())
        return "the page was left";
    if (group_picking() || lc_unconfirmed() || cc_look_now() != g.look)
        return "a look goes on";
    if (g_cc_undo.size() != g.undo || g_cc_redo.size() != g.redo)
        return "something was put on or taken back";
    if (fc_pending() || g_cc.cmp || tb_busy() || hv_on())
        return "F5's own copy is needed";
    if (g_now - g.beat > 2.0)
        return "its script thread stopped running the mod";
    return nullptr;
}
void stop(const char* why, const std::string& said = {})
{
    if (g.step == Step::Off)
        return;
    logf("group: nobody is shown any more (%s) - model %016llx, %d of %zu looked at last, %d left out", why, static_cast<unsigned long long>(g.model),
         g.shown_at + 1, people(g.model).size(), g.left_out);
    if (g.step == Step::Wait && g.task.active)
        g_stray.emplace_back(g.task, g.model);
    let_go(g.made);
    let_go(g.shown);
    if (g_now - g.beat > 1.0)
        g_hidden.due = g.beat;  // that thread has not run for a while: the hide is not left to it any longer (unhide)
    g = State{};
    g_threads = {};
    g_key_ok = false;
    page.said = said;
    env();
    unhide();
}
// The next place in the direction of the last press that the check has not refused. false: once around the whole list.
bool advance()
{
    const Kits& k = people(g.model);
    const int n = static_cast<int>(k.size());
    while (g.walked < n) {
        ++g.walked;
        g.at = ((g.at + g.dir) % n + n) % n;
        if (g.at != g.shown_at && !g_refused.count({g.model, k[g.at].first}))
            return true;
    }
    return false;
}
void nobody_else(const char* why, const std::string& said)
{
    if (!g.shown.h.valid()) {
        g_cc_note = said;
        stop(why, said);
        return;
    }
    logf("group: %s - the one in sight stays", why);
    g_cc_note = said;
    g.step = Step::Shown, g.at = g.shown_at;
}
void on_to_the_next()  // the one on its way will not be shown
{
    let_go(g.made);
    env();
    if (g.refused >= REFUSED_MAX)
        return nobody_else("ten in a row are refused", "Modmee could not confirm the last " + std::to_string(g.refused) + " of this group as adults and left them out.");
    if (g.failed >= FAILED_MAX)
        return nobody_else("three in a row could not be made", "The game did not make the last " + std::to_string(g.failed) + " people asked for. Try again in a moment.");
    if (!advance())
        return nobody_else("once around the list", "Nobody else of this group can be shown.");
    g.step = Step::Outfit, g.since = g_now;
}
void refuse(const std::string& why)
{
    logf("group: %d of %zu of model %016llx (outfit %08x) is left out and never shown - %s", g.at + 1, people(g.model).size(),
         static_cast<unsigned long long>(g.model), g.made.kit, why.c_str());
    g_refused.insert({g.model, g.made.kit});
    ++g.refused, ++g.left_out;
    on_to_the_next();
}
void fail(const char* why)
{
    logf("group: %d of %zu of model %016llx (outfit %08x) is not shown - %s", g.at + 1, people(g.model).size(),
         static_cast<unsigned long long>(g.model), g.made.kit, why);
    ++g.failed;
    on_to_the_next();
}
// "Next person of this group" (1), "Previous one" (-1), under the list entry index
void look(int index, int dir)
{
    const uint64_t model = model_at(index);
    if (!g_cfg.group_rows || !model)
        return;
    if (g.step != Step::Off && (g.index != index || g.model != model))
        stop("another group was chosen");
    if (fc_pending())
        fc_cancel("the other people of a group are looked at");
    if (g.step == Step::Off) {
        if (const std::string no = cannot(); !no.empty()) {
            g_cc_note = no;
            return;
        }
        const Kits& k = people(model);
        if (k.size() < 2) {
            g_cc_note = "The game has no other people for this entry.";
            return;
        }
        g = State{};
        g.index = index, g.model = model, g.began = g.beat = g_now;
        g.of = g_doll.h, g.who_on = g_cc_who, g.load = g_load_over_gen;
        g.look = cc_look_now(), g.undo = g_cc_undo.size(), g.redo = g_cc_redo.size();
        g.at = place_now(model, true);
        if (g.at < 0)
            g.at = dir > 0 ? -1 : 0;
        g_threads = {};
        g_key_ok = false;
    } else {  // pressed again: whoever is on their way is not waited for
        if (g.step == Step::Wait && g.task.active)
            g_stray.emplace_back(g.task, g.model);
        g.task = {};
        let_go(g.made);
        env();
    }
    page.entry = index, page.open = true;
    page.said.clear();
    g.dir = dir;
    g.walked = g.refused = g.failed = 0;
    g.pressed = g_now;
    if (!advance())
        return nobody_else("once around the list", "Nobody else of this group can be shown.");
    g.step = Step::Rest;
}
// The copy on its way is dressed, read twice the same and through the check: it is shown, and whoever was in sight goes.
void show(const variants::Look& x)
{
    PersonRead r{x.model, src_stature(g.made.ptr), x.frame, x.pieces(), x.controls, true, x.kit};
    std::string why;
    if (r.items.size() < 3 || !src_adult(r.items, g.made.ptr, r.model, why, r.stature))
        return refuse(why.empty() ? "too few pieces" : why);  // (looked at once more, now that it would be seen)
    ent_call(VISIBLE, g.made.h, 1);
    if (g.shown.h.valid())
        let_go(g.shown);
    else {
        ent_call(VISIBLE, g_doll.h, 0);
        g_hidden = {g_doll.h, g_doll.owner, g_doll.ptr, g.made.key, 0};
    }
    g.shown = std::exchange(g.made, Body{});
    g.shown_at = g.at;
    g.who = std::move(r);
    g.step = Step::Shown;
    g.hide = g_now + 0.1;
    g.refused = g.failed = 0;
    env();
    logf("group: %d of %zu of model %016llx is shown (outfit %08x, read %08x, %zu pieces, %zu body values) %.2f s after the press", g.at + 1,
         people(g.model).size(), static_cast<unsigned long long>(g.model), g.shown.kit, street_read(g.who), g.who.items.size(), g.who.dofs.size(),
         g_now - g.pressed);
}
void read_made()
{
    Body& b = g.made;
    if (!exists(b.h)) {
        b.h = {};
        return fail("the game took the copy away");
    }
    if (g_now - g.since > MADE)
        return fail("it was not dressed in time");
    if (!b.ptr) {
        b.ptr = ped_ptr_by_handle(b.h);
        if (!b.ptr)
            return;
        g_editor_peds[b.ptr] = 0;  // the editor's own: never a person of the world
    }
    if (!g.settled) {
        if (cc_seen(b.h))
            ent_call(VISIBLE, b.h, 0);  // (it arrives unseen; should it not, nobody sees who was not checked yet)
        ent_call(nat::FREEZE_ENTITY_POSITION, b.h, 1);
        ent_call(nat::SET_ENTITY_INVINCIBLE, b.h, 1);
        ent_call(nat::SET_ENTITY_COMPLETELY_DISABLE_COL, b.h, 0, 1);
        g.settled = true;
    }
    if (g_now < g.next)
        return;
    g.next = g_now + AGAIN;
    variants::Look x;
    if (variants::read(b.h, b.ptr, b.model, x)) {
        g.odd = 0;
        const bool same = g.seen.model == x.model && g.seen.kit == x.kit && variants::Look::same_items(g.seen.outfit, x.outfit) &&
                          variants::Look::same_items(g.seen.appearance, x.appearance) && g.seen.controls.size() == x.controls.size();
        g.seen = x;
        if (!same)
            return;
        if (x.kit != b.kit)
            return fail("the game made somebody else than the one asked for");
        if (x.controls.size() < SHAPED && g_now - g.since < SHAPE)
            return;
        return show(x);
    }
    // Not dressed yet, or refused. Only the same pieces, refused again and again, are an answer.
    g.seen = {};
    std::string why;
    std::vector<Item> worn = capture(b.h);
    if (worn.size() < 3 || src_adult(worn, b.ptr, b.model, why)) {
        g.odd = 0;
        return;
    }
    if (!g.odd || worn != g.worn) {
        g.odd = g_now;
        g.worn = std::move(worn);
    } else if (g_now - g.odd >= REFUSED)
        refuse(why);
}
void count_threads(uint32_t key)
{
    for (int i = 0; i < 4; ++i)
        if (g_threads.key[i] == key || !g_threads.n[i]) {
            g_threads.key[i] = key, ++g_threads.n[i];
            return;
        }
}
void step()
{
    const CcDoll& d = g_doll;
    const bool script = in_owner_script(d.owner);
    const uint32_t key = script ? cur_script_key(nullptr) : 0;
    if (script && !g_key_ok)
        count_threads(key);
    if (script && (!g_key_ok || !g_key || key == g_key))
        g.beat = g_now;
    if (g.shown.h.valid()) {
        hold_outfit(g.shown.model, g.shown.kit);
        if (here(g.shown) && g_now >= g.hide) {
            g.hide = g_now + 0.1;
            if (!exists(g.shown.h)) {
                g.shown.h = {};
                return stop("the game took the copy away", "The game took this person away. Choose Next or Previous again.");
            }
            if (cc_seen(d.h))
                ent_call(VISIBLE, d.h, 0);
        }
    }
    const Kits& k = people(g.model);
    if (g.at < 0 || static_cast<size_t>(g.at) >= k.size())
        return g.step == Step::Shown ? void() : stop("the list changed");
    const uint32_t kit = k[g.at].first;
    switch (g.step) {
    case Step::Off:
    case Step::Shown:
        return;
    case Step::Rest:
        if (g_now - g.pressed < CALM)
            return;
        g.step = Step::Outfit, g.since = g_now;
        [[fallthrough]];
    case Step::Outfit:
        if (!g.made.kit)
            g.made.model = g.model, g.made.kit = kit, g.made.ours = !hold_known(g.model, kit);
        if (!hold_outfit(g.model, kit))  // (8 s at most, then it is tried all the same)
            return;
        g.step = Step::Ask, g.since = g_now, g.no.clear();
        [[fallthrough]];
    case Step::Ask: {
        hold_outfit(g.model, kit);
        if (g_now - g.since > ASKED)
            return fail(g.no.empty() ? "the game did not take the request" : g.no.c_str());
        if (!script || crowded())
            return;
        if (!g_key_ok) {
            int best = 0;
            for (int i = 1; i < 4; ++i)
                if (g_threads.n[i] > g_threads.n[best])
                    best = i;
            g_key = g_threads.key[best], g_key_ok = true;
        }
        if (g_key && key != g_key)
            return;
        vise::Vec3 pos = coords_of(d.h);
        if (pos.x == 0 && pos.y == 0 && pos.z == 0)
            return;
        pos.z -= 1.f;  // a copy is set down a metre above the place asked for
        if (g.no = spawn_ped(g.model, pos, 0.f, g.task, kit); !g.no.empty())
            return;  // (asked again in the next tick)
        g.step = Step::Wait, g.since = g_now;
        return;
    }
    case Step::Wait: {
        hold_outfit(g.model, kit);
        vise::NativeHandle h{};
        const int r = spawn_poll(g.task, h, LATE);
        if (r == 0) {
            if (g_now - g.since <= MADE)
                return;
            g_stray.emplace_back(g.task, g.model);
            g.task = {};
            return fail("it took too long");
        }
        if (r < 0 || !exists(h))
            return fail(r < 0 ? "the game refused it" : "the copy was gone at once");
        Body& b = g.made;
        b.h = h, b.owner = g.task.prog, b.key = g.task.key, b.ptr = ped_ptr_by_handle(h);
        if (b.ptr)
            g_editor_peds[b.ptr] = 0;
        g.step = Step::Read, g.since = g_now, g.next = g_now + FIRST, g.odd = 0, g.settled = false;
        g.seen = {}, g.worn.clear();
        env();
        if (here(b))
            read_made();
        return;
    }
    case Step::Read:
        hold_outfit(g.model, kit);
        if (here(g.made))
            read_made();
        return;
    }
}
void tick()  // cc_tick, F5 open or closed
{
    left_behind();
    strays();
    group_keep_tick();
    if (g.step != Step::Off) {
        if (const char* why = over())
            stop(why);
        else
            step();
    }
    if (!g_cc.open || !on_page() || !g_cfg.group_rows)
        page = {};
    unhide();
}
void shutdown()  // the mod goes: nothing of it stays (MODMEE_GROUP_LIVE tells the next load what still stands)
{
    if (g_group_dirty && !(g_group_was_on && group_picking()) && g_cfg.group_rows)
        group_list_give();  // a choice of the last second (g_disk ends after this and does what it was given)
    for (Body* b : {&g.made, &g.shown})
        if (here(*b) && exists(b->h)) {
            vise::NativeHandle h = b->h;
            delete_ped(h);
            if (!exists(b->h))
                b->h = {};
        }
    env();
    if (g_hidden.h.valid() && thread_here(g_hidden.owner, g_hidden.key) && exists(g_hidden.h)) {
        ent_call(VISIBLE, g_hidden.h, 1);
        g_hidden = {};
    }
}
}  // namespace group_pick
