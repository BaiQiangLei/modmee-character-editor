// The other people of one group, second part (0.42.6, #51, modmee.ini group_people): the rows under the list entry, "Put
// this one on", and who stands for a group when a look, a body or a head is put on, taken back, saved or loaded.
// One person of a group is in use at a time for the whole look, the body and the head: these are put on again from the
// person's record after a start of the game or a load (person_load). Clothes, hair, makeup and the walk are copied once:
// for them the record only counts while the press runs (g_group_once).
void cc_press(const CcRow& r, int chip);
bool g_group_put = false;           // "Put this one on" sends this press: who is meant is settled already
GroupPress* g_group_now = nullptr;  // the press that copies a body or a head (group_nearest)
struct GroupArm {
    GroupArm() { g_bp_read = [](uint64_t m) { return group_read_of(m); }; }
} g_group_arm;  // which person of a group a saved body is from (body_presets.inc)

// Somebody else stands for the model now. Refusals are looked at again; a head the check confirmed stays confirmed.
void group_forget(uint64_t model)
{
    std::erase_if(g_fc_verdicts, [&](const FcVerdict& v) { return v.model == model && !v.ok; });
    g_cpy_take.erase(model);
}
bool group_once(int mode) { return mode == CPY_CLOTHES || mode == CPY_HAIR || mode == CPY_MAKEUP || mode == CPY_WALK; }
size_t group_steps()  // a full list keeps its length with every new step: its oldest one goes first, then a new one shows
{
    if (g_cc_undo.size() >= 60)
        g_cc_undo.erase(g_cc_undo.begin());
    return g_cc_undo.size();
}

namespace group_pick {
constexpr int A_GROUP_NEXT = 14101, A_GROUP_PREV = 14102, A_GROUP_PUT = 14103, A_GROUP_STOP = 14104;
bool offered(uint64_t model)
{
    return g_cfg.group_people && model && variants::available() && variants::allowed(model) && people(model).size() > 1;
}
int entry()  // the rows stand under it (cc_look_now() walks the list of people)
{
    return !g_cfg.group_people ? -1 : g.step != Step::Off ? g.index : page.entry >= 0 ? page.entry : cc_look_now();
}
std::string number(int at, size_t n) { return std::to_string(at + 1) + " of " + std::to_string(n); }
std::string named(int index, int at)  // "Bartender woman 00 (3 of 40)"
{
    const size_t n = people(model_at(index)).size();
    return g_people[index].second + (at >= 0 && n > 1 ? " (" + number(at, n) + ")" : std::string());
}
void pressed(const CcRow& r)  // another row of the page puts somebody on
{
    stop("something else was put on");
    page = {};
    if (r.act == A_PERSON)
        page.entry = r.arg;
}
}  // namespace group_pick

// Is somebody else of that group in use for a part this press leaves alone? ("": no)
std::string group_clash(uint64_t model, uint32_t read, int mode)
{
    if ((mode != CPY_BODY && mode != CPY_HEAD) || group_read_of(model) == read)
        return {};
    const bool look = cc_look_now() != -1 && lc_model() == model;
    // ("Their body too" replaces the body with the head)
    const bool body = !cpy_both() && body_preset::saved.who == g_cc_who && body_preset::saved.body == model;
    const bool mixed = !cc_other() && head_on() && g_cfg.head_model == model;
    const bool face = g_wear.face.on() && g_wear.face.model == model;
    const std::string part = look                                                                     ? "whole look"
                             : mode == CPY_HEAD ? (body ? "body" : face && !g_cfg.head_copy_stays ? "head" : "")
                             : mixed || face                                                          ? "head"
                                                                                                      : "";
    if (part.empty())
        return {};
    logf("group: refused - the %s in use is from another person of model %016llx", part.c_str(), static_cast<unsigned long long>(model));
    return cpy_who() + " wears the " + part + " of another person of this group, and F5 keeps one person of a group at a time. Take that " + part +
           " off first, or choose Everything.";
}
// Did the press put a body or a head of that model on?
bool group_stuck(int mode, uint64_t model, size_t steps)
{
    if (mode == CPY_BODY)
        return body_preset::saved.who == g_cc_who && body_preset::saved.body == model && body_preset::saved.read == group_read_of(model);
    if (fc_pending())
        return g_wear.face.model == model;  // head_copy_stays=0: a preview, its Undo step comes with Keep
    return g_cc_undo.size() > steps && ((!cc_other() && g_cfg.head_model == model) || g_wear.face.model == model);
}
bool group_settle(int mode, uint64_t model, size_t steps)
{
    if (!group_stuck(mode, model, steps)) {
        group_back();
        return false;
    }
    g_group_was_on = false;
    if (mode == CPY_HEAD && !cc_other() && head_on() && g_cfg.head_model == model)
        g_src_force = true;  // the same model as before, but another person's head: it is read again
    return true;
}

GroupPress::GroupPress(const CcRow& r)
{
    if (!g_cfg.group_people || g_group_put)
        return;
    group_pick::pressed(r);
    mode = cpy_mode();
    model = r.act == A_PERSON ? group_pick::model_at(r.arg) : 0;
    if (mode == CPY_ALL)
        return;  // (cc_pick_person, live_tick)
    if (mode == CPY_BODY || mode == CPY_HEAD)
        g_group_now = this;
    if (!model || !group_read_of(model))
        return;
    if (group_once(mode)) {
        g_group_once = {model, 0};
        once = true;
        return;
    }
    if (const std::string no = group_clash(model, 0, mode); !no.empty()) {
        g_cc_note = no;
        go = false;
        return;
    }
    own(model);
}
void GroupPress::own(uint64_t m)
{
    model = m;
    steps = group_steps();
    group_begin();
    g_group_press = true;
    group_set(m, 0, 0);
    changed = true;
}
GroupPress::~GroupPress()
{
    if (g_group_now == this)
        g_group_now = nullptr;
    if (once)
        g_group_once = {};
    if (!changed)
        return;
    g_group_press = false;
    group_settle(mode, model, steps);
}
std::string group_nearest(uint64_t model)
{
    if (!g_group_now || !group_read_of(model))
        return {};
    if (const std::string no = group_clash(model, 0, g_group_now->mode); !no.empty())
        return no;
    g_group_now->own(model);
    return {};
}

// ---- the whole look (cc_pick_person)
// The file Lucia's look is kept in from one start to the next (look_save) is of the model's own person. Once somebody of the
// group was chosen it goes, and the look is built from the records: they tell who is meant.
void group_look_drop(uint64_t model)
{
    wchar_t old[96];
    swprintf(old, 96, MM_SRC L"look_%016llx.txt", static_cast<unsigned long long>(model));
    DeleteFileW((g_dir / (model == DEFAULT_SOURCE_MODEL ? std::wstring(MM_SRC) + L"look.txt" : std::wstring(old))).c_str());  // (src_file)
}
// The entry k is asked for. true: it is on its way as the person chosen from its group. false: as ever.
bool group_person_put(int k)
{
    const uint64_t model = group_pick::model_at(k);
    if (!g_cfg.group_people || !model || !group_of(model))
        return false;  // nobody was ever chosen from this group: as 0.42.5
    if (!g_group_chosen && group_read_of(model)) {  // the entry itself means the model's own record
        group_begin();
        group_set(model, 0, 0);
    }
    if (!group_read_of(model)) {
        if (!cc_other())
            group_look_drop(model);
        return false;
    }
    const std::string name = group_pick::named(k, group_pick::place_of(model, group_kit_of(model)));
    g_cc_note = "Taking the look of " + name + "...";
    logf("group: %s is asked for (model %016llx, read %08x)", name.c_str(), static_cast<unsigned long long>(model), group_read_of(model));
    if (!cc_other()) {
        group_look_drop(model);
        g_bc_street = model;
        g_bc_want.store(BC_STREET);
        return true;
    }
    // The same name again would be "try this look again", which looks for the person in the world. Here it is read anew.
    const bool again = g_ol.model == model && g_ol.label == name;
    if (again)
        g_ol.label.clear();
    ol_ask(2, model, name);
    if (again) {
        if (g_ol.label.empty())
            g_ol.label = name;  // (refused: nothing changed)
        if (g_ol.prev_label.empty())
            g_ol.prev_label = name;
    }
    return true;
}

// The model of the look worn now, or of the one on its way in its place (0: the character's own look)
uint64_t group_look_model()
{
    if (cc_other())
        return g_ol.st == OlState::Off ? 0 : g_ol.model;
    const int w = g_bc_want.load();
    return w == BC_STREET ? g_bc_street : w >= 0 ? group_pick::model_at(w) : g_cfg.enabled ? g_cfg.src_model : 0;
}
// Jason's look cannot be asked for just now, and ol_ask will say why: 0, or the model of the look that stays.
uint64_t group_look_stays() { return cc_other() && ol_pick_blocked() ? group_look_model() : 0; }
// Does that step mean somebody else of the group the look worn now is from? (undo_waits: asked before anything changes)
bool group_undo_other(const GroupReads& map)
{
    const uint64_t m = g_cfg.group_people ? group_look_model() : 0;
    const auto it = map.find(m);
    return m && group_read_of(m) != (it == map.end() ? 0u : it->second.read);
}

// ---- Undo and Redo: who stood for a group at that step (cc_snap_put). true: somebody else of the same model is meant.
// look: the step brings a look. Without one the look of now stays, or comes on all the same when it is still on its way,
// and one that cannot change now stays as well. The person a look is of stays with it: the choice alone never changes, or
// the same step again would find nothing to do, and Save would write somebody else down.
bool group_undo(GroupReads map, bool look_too)
{
    if (!g_cfg.group_people)
        return false;
    if (const uint64_t m = look_too ? group_look_stays() : group_look_model()) {
        const auto it = g_group_read.find(m);
        if (it == g_group_read.end())
            map.erase(m);
        else
            map[m] = it->second;
    }
    if (map == g_group_read)
        return false;
    const uint64_t look = cc_look_now() == -1 ? 0 : lc_model();
    const uint64_t head = !cc_other() && head_on() ? g_cfg.head_model : 0;
    const uint32_t look_read = group_read_of(look), head_read = group_read_of(head);
    group_begin();
    const GroupReads was = std::exchange(g_group_read, map);
    g_group_dirty = true;
    const auto read_in = [](const GroupReads& x, uint64_t m) {
        const auto it = x.find(m);
        return it == x.end() ? 0u : it->second.read;
    };
    std::set<uint64_t> models;
    for (const auto& [m, x] : was)
        models.insert(m);
    for (const auto& [m, x] : map)
        models.insert(m);
    for (const uint64_t m : models)
        if (read_in(was, m) != read_in(map, m))
            group_forget(m);
    logf("group: undo/redo - the people chosen at that step count again");
    if (group_read_of(head) != head_read)
        g_src_force = true;
    if (group_read_of(look) == look_read)
        return false;
    if (!cc_other())
        group_look_drop(look);
    return true;
}

// ---- saved characters: "groupread <model> <read>", one line for each person of a group the character is made of
void group_write(FILE* f)  // street_write, into a saved place only
{
    if (!g_cfg.group_people)
        return;
    std::set<uint64_t> models;
    PersonRead r;
    if (cc_look_now() >= 0) {
        const uint64_t m = lc_model();
        // Is it still that person? (Lucia with somebody else's head cannot be asked: the head is what tells two apart.)
        if (group_read_of(m) && ((!cc_other() && head_on()) || !person_load(m, r) || street_worn(r)))
            models.insert(m);
    }
    if (body_preset::saved.who == g_cc_who && body_preset::saved.body)
        models.insert(body_preset::saved.body);
    if (!cc_other() && head_on())
        models.insert(g_cfg.head_model);
    if (g_wear.face.on())
        models.insert(g_wear.face.model);
    for (const uint64_t m : models) {
        const uint32_t read = group_read_of(m);
        if (!read)
            continue;
        std::string why;
        if (person_load(m, r, &why))
            fprintf(f, "groupread %016llx %08x\n", static_cast<unsigned long long>(m), read);
        else
            g_street_lost = why + ".";
        logf("group: the place keeps the person of model %016llx, read %08x%s%s", static_cast<unsigned long long>(m), read, why.empty() ? "" : " - not possible: ",
             why.c_str());
    }
}
// A saved character is loaded: from now on the people it names stand for their groups. The record of each goes through
// the check first. One that is missing, damaged or refused is not put on: the model's own record is taken and the note
// says so. A group the character uses without naming a person means the model's own record too (an older place).
struct GroupSlot {
    bool on = false;
    std::string lost;
    uint64_t later = 0;  // his look cannot change now and is of somebody else of this model: asked for, and ol_ask says why not
} g_group_slot;
void group_slot_begin(const std::vector<std::string>& lines)
{
    g_group_slot = {};
    if (!g_cfg.group_people)
        return;
    std::map<uint64_t, uint32_t> kept;
    std::set<uint64_t> named;
    for (const std::string& l : lines) {
        uint64_t m = 0;
        uint32_t read = 0;
        if (group_line(l, m, read) && kept.size() < 8)
            kept.emplace(m, read);
        const bool look = l.starts_with("look "), head = l.starts_with("headfrom ");
        if (!look && !head)
            continue;
        std::string name = trim(l.c_str() + (look ? 5 : 9));
        if (name == "*mandy")
            name = "cs_mandy";
        if (!name.empty() && name != "?")
            named.insert(vise::game::model_hash64(name.c_str()));
    }
    std::vector<std::tuple<uint64_t, uint32_t, uint32_t>> set;  // model, read, outfit
    for (const auto& [m, read] : kept) {
        PersonRead who;
        std::string why;
        if (person_load(m, who, &why, read)) {
            if (group_read_of(m) != read)
                set.emplace_back(m, read, who.kit);
            continue;
        }
        g_group_slot.lost = why.empty() ? "their record is not on this PC" : why;
        logf("group: the saved person of model %016llx, read %08x, is not put on - %s", static_cast<unsigned long long>(m), read, g_group_slot.lost.c_str());
        if (group_read_of(m))
            set.emplace_back(m, 0u, 0u);
    }
    for (const auto& [m, x] : g_group_read) {
        if (!x.read || kept.count(m))
            continue;
        char id[24];
        snprintf(id, sizeof id, "%016llx", static_cast<unsigned long long>(m));
        if (named.count(m) || std::any_of(lines.begin(), lines.end(), [&](const std::string& l) { return l.find(id) != std::string::npos; }))
            set.emplace_back(m, 0u, 0u);
    }
    if (const uint64_t m = group_look_stays(); m && std::erase_if(set, [&](const auto& x) { return std::get<0>(x) == m; }))
        g_group_slot.later = m;
    if (set.empty() && g_group_slot.lost.empty() && !g_group_slot.later)
        return;
    g_group_slot.on = true;
    if (set.empty())
        return;
    group_begin();
    g_group_press = true;  // (the Undo step of the load keeps the people of before)
    for (const auto& [m, read, kit] : set)
        group_set(m, read, kit);
}
void group_slot_refused()  // the character is not loaded after all
{
    if (g_group_slot.on) {
        g_group_press = false;
        group_back();
    }
    g_group_slot = {};
}
// The look worn is of the model the character asks for already. Is it another person of it?
bool group_slot_again(int want, uint64_t head)
{
    if (!g_group_slot.on || want < 0)
        return false;
    if (g_group_slot.later && g_group_slot.later == group_pick::model_at(want))
        return true;
    if (!g_group_was_on)
        return false;
    const auto changed = [](uint64_t m) {
        const auto it = g_group_was.find(m);
        return m && group_read_of(m) != (it == g_group_was.end() ? 0u : it->second.read);
    };
    return changed(group_pick::model_at(want)) || (!cc_other() && changed(head));
}
void group_slot_note()
{
    if (!g_group_slot.on)
        return;
    g_group_press = false;
    if (!g_group_slot.lost.empty())
        g_cc_note += (g_cc_note.empty() ? "" : " ") + std::string("Somebody else of that group: ") + g_group_slot.lost + ".";
    g_group_slot = {};
}

// ---- the rows under the list entry, and "Put this one on"
namespace group_pick {
void rows(CcView& v, int i, uint64_t model)
{
    if (i < 0 || i != entry() || !offered(model))
        return;
    const size_t n = people(model).size();
    const int at = g.step == Step::Off ? place_now(model) : g.shown_at;
    const std::string where = at >= 0 ? number(at, n) : std::to_string(n) + " people";
    cc_row(v, 6, "Next person of this group", A_GROUP_NEXT, i, where);
    cc_row(v, 6, "Previous one", A_GROUP_PREV, i, where);
    if (!page.open)
        return;
    // (never marked as chosen: the mark means "on now", and with it the bar below says that a press does nothing more)
    cc_row(v, 6, "Put this one on", A_GROUP_PUT, i, g.shown.h.valid() ? CPY_WHAT[cpy_mode()] : "choose with Next or Previous first");
    if (g.step != Step::Off)
        cc_row(v, 6, "Stop looking", A_GROUP_STOP, i, "back to " + cpy_who());
    std::string line = g.step == Step::Off     ? page.said
                       : g.step == Step::Shown ? "Number " + number(g.shown_at, n) + " is shown. Nothing is put on yet."
                                               : "Getting number " + number(g.at, n) + " ready ...";
    if (g.step != Step::Off && g.left_out)
        line += " " + std::to_string(g.left_out) + (g.left_out == 1 ? " was" : " were") + " left out: Modmee could not confirm them as adults.";
    if (!line.empty())
        cc_row(v, 4, line);
}
int looking() { return g.step != Step::Off ? g.index : -1; }  // the entry whose group is looked at just now
// The rows above come and go under one entry. The cursor stays on the row it was on, wherever that is now.
void cursor(const CcView& v)
{
    static int sel = -1, act = 0, arg = 0;
    static std::string last;
    std::string now;
    for (const CcRow& r : v.rows)
        if (r.act >= A_GROUP_NEXT && r.act <= A_GROUP_STOP)
            now += std::to_string(r.act) + ' ' + std::to_string(r.arg) + ' ';
    const int n = static_cast<int>(v.rows.size());
    if (now != last && sel == g_cc.sel && sel >= 0) {
        const auto row = [&](int a) {
            for (int i = 0; i < n; ++i)
                if (v.rows[i].act == a && v.rows[i].arg == arg)
                    return i;
            return -1;
        };
        int at = row(act);
        if (at < 0 && act >= A_GROUP_NEXT && act <= A_GROUP_STOP)  // the row itself is gone: Next, or the entry
            at = row(A_GROUP_NEXT) >= 0 ? row(A_GROUP_NEXT) : row(A_PERSON);
        if (at >= 0)
            g_cc.sel = at;
    }
    last = std::move(now);
    sel = g_cc.sel;
    act = sel >= 0 && sel < n ? v.rows[sel].act : 0;
    arg = sel >= 0 && sel < n ? v.rows[sel].arg : 0;
}
bool esc()  // Esc, B, or the row
{
    if (g.step == Step::Off)
        return false;
    stop("stopped by the player", "Nothing was put on.");
    g_cc_note = "Nothing was put on.";
    return true;
}
std::string sign()  // cc_rows_sign: what the rows say
{
    if (!g_cfg.group_people)
        return {};
    std::ostringstream s;
    s << '|' << int(g.step) << ',' << g.index << ',' << g.at << ',' << g.shown_at << ',' << g.left_out << ',' << page.entry << ',' << page.open
      << ',' << page.said << ',' << g_group_read.size();
    if (const int i = entry(); i >= 0)
        s << ',' << i << ',' << group_read_of(model_at(i));
    return s.str();
}
// The person in sight gets a file of their own, the kind a saved nearest person has as well (street_look.inc). It counts
// once it was read back whole and through the check.
bool keep(uint64_t model, const PersonRead& who, uint32_t read, std::string& why)
{
    PersonRead back;
    const auto there = [&] {
        why.clear();
        return person_load(model, back, &why, read) && back.sure && street_read(back) == read;
    };
    if (there())
        return true;
    const std::filesystem::path file = group_file(model, read);
    std::error_code ec;
    std::filesystem::create_directories(file.parent_path(), ec);
    // (As person_save writes: the game does not wait until the disk has it. A file that was cut off is nobody's, person_load.)
    FILE* f = _wfopen(file.c_str(), L"wb");
    if (!f) {
        why = "their file could not be written";
        return false;
    }
    person_write(f, who);
    const bool whole = !std::ferror(f), closed = !std::fclose(f);
    const bool written = whole && closed;
    if (written && there())
        return true;
    std::filesystem::remove(file, ec);
    if (!written || why.empty())
        why = "their file could not be written";
    return false;
}
void put_on()
{
    if (!g.shown.h.valid()) {
        g_cc_note = "Choose somebody with Next or Previous first.";
        return;
    }
    const int index = g.index, mode = cpy_mode();
    const uint64_t model = g.model;
    const PersonRead who = g.who;  // as read from the copy in sight
    const uint32_t read = street_read(who);
    const std::string name = named(index, g.shown_at);
    std::string why;
    if (!keep(model, who, read, why)) {
        g_cc_note = name + " could not be kept: " + why + ". Nothing was put on.";
        logf("group: %s", g_cc_note.c_str());
        return;
    }
    if (const std::string no = group_clash(model, read, mode); !no.empty()) {
        g_cc_note = no;
        return;
    }
    const size_t steps = group_steps();
    if (group_once(mode))
        g_group_once = {model, read};
    else {
        group_begin();
        g_group_press = true;
        group_set(model, read, who.kit);
    }
    logf("group: %s is put on (%s), model %016llx, outfit %08x, read %08x", name.c_str(), CPY_WHAT[mode], static_cast<unsigned long long>(model), who.kit, read);
    CcRow row;
    row.kind = 6, row.act = A_PERSON, row.arg = index, row.text = name;
    {
        const GroupChosen chosen;
        g_group_put = true;
        cc_press(row, -1);
        g_group_put = false;
    }
    g_group_press = false;
    g_group_once = {};
    bool on = false;
    if (group_once(mode)) {
        on = g_cc_undo.size() > steps;
        if (on)
            group_kit_add(model, who.kit);
    } else if (mode == CPY_ALL) {
        on = group_picking();
        if (!on)
            group_back();
    } else
        on = group_settle(mode, model, steps);
    if (!on) {  // refused, and the note says why. Whoever is in sight stays there.
        g.undo = g_cc_undo.size(), g.redo = g_cc_redo.size();
        return;
    }
    g.shown.ours = false;  // their pieces are in use from now on: the outfit is not let go of with the copy
    stop("put on", name + " is put on (" + CPY_WHAT[mode] + ").");
}
bool press(const CcRow& r)
{
    switch (r.act) {
    case A_GROUP_NEXT:
        look(r.arg, 1);
        return true;
    case A_GROUP_PREV:
        look(r.arg, -1);
        return true;
    case A_GROUP_PUT:
        put_on();
        return true;
    case A_GROUP_STOP:
        esc();
        return true;
    default:
        return false;
    }
}
}  // namespace group_pick
