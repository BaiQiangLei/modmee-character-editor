// Modmee for other mods (modmee_service.h): how a person looks, as bytes; that look on somebody else; the adult check before anybody
// is cast; and people made our way (a second Jason or Lucia, whom the game's own way refuses). Made for mods such as a movie editor.
// As long as nobody asks, nothing here runs.
// look_service=1. Seen right in the game on 25 December 2026 with a test mod that asked: the same nose, body and clothes.
//
// Everything comes in on the game's script thread, inside another mod's tick. The gate's lock is taken as our own tick takes it, every
// call runs guarded, and the work itself waits for our next ticks. The adult check stands in front of everything and says no when in
// doubt: before a look goes on, and before somebody we made is handed over.
namespace look_service {
using Look = modmee::person::Look<Item>;
constexpr uint64_t LUCIA = 0x6B13B6B43F959856ull;  // (as creator.inc's copy of the one not played)
constexpr const char* LEFT = "MODMEE_SERVICE_LIVE";  // people we made who stood when the core was unloaded: the next one takes them away

struct Body {  // somebody with a look of ours on, or somebody we made
    vise::NativeHandle h{};
    uintptr_t ptr = 0, owner = 0;  // owner, key: the script and its thread that made them (ours only)
    uint32_t key = 0, who = 0;
    uint64_t model = 0;
    bool ours = false;
    double home_at = 0, seen_at = 0;
    int show_in = -1;  // ticks until they are shown (a body of ours arrives unseen)
    // the look
    uint32_t ticket = 0;  // not 0: the answer is still to come
    Look want;
    int step = 0, tries = 0;  // 0 nothing to do, 1 may they, 2 what do they wear, 3 the clothes are loading, 4 they were put on
    double at = 0, since = 0, hold_at = 0;
    uint32_t coll = 0;
    std::pair<uint64_t, uint64_t> req{};
    std::vector<uint64_t> owners;  // whose wardrobe the pieces are from: it has to be in memory
    CtlHold hold;
    float own = 1, face[FS_N] = {};
    bool face_on = false;
};
struct Make {
    uint32_t ticket = 0, who = 0;
    uint64_t model = 0;
    vise::Vec3 at{};
    float yaw = 0;
    int step = 0;  // 0 to be asked for, 1 on the way, 2 here, looked at, 3 answered
    SpawnTask task;
    vise::NativeHandle h{};
    double since = 0, here = 0, asked = 0;
    int32_t answer = MODMEE_WAITING;
    std::string why;
};
struct Answer {
    uint32_t ticket = 0;
    int32_t r = 0;
    std::string why;
};
struct Block {  // what the environment variable points to: never given back, so a mod that kept the address reads no freed memory
    modmee_service_v1 t;
    uint32_t lives;
};
std::vector<Body> g_bodies;
std::vector<Make> g_makes;
std::deque<Answer> g_answers;
std::vector<vise::NativeHandle> g_poses;  // these move by the caller's recording
Block* g_block = nullptr;
uint32_t g_ticket = 0;
int g_faults = 0;

uint32_t next_ticket() { return ++g_ticket ? g_ticket : ++g_ticket; }
bool same(vise::NativeHandle a, vise::NativeHandle b) { return a.lo == b.lo && a.hi == b.hi; }
vise::NativeHandle handle(uint64_t h0, uint64_t h1)
{
    vise::NativeHandle h{};
    h.lo = h0, h.hi = h1;
    return h;
}
Body* body_of(vise::NativeHandle h)
{
    for (Body& b : g_bodies)
        if (same(b.h, h))
            return &b;
    return nullptr;
}
bool main_model(uint64_t m)
{
    return m && (m == CC_DOLL_JASON || m == LUCIA || m == g_lucia_model || std::find(g_copy_models.begin(), g_copy_models.end(), m) != g_copy_models.end());
}
uint32_t who_of(uintptr_t p, uint64_t model)
{
    if (const uint32_t w = gt_who_of(p))
        return w;
    return model == CC_DOLL_JASON ? PERSCHAR_JASON : main_model(model) ? PERSCHAR_LUCIA : 0;
}
void tell(uint32_t ticket, int32_t r, std::string why = {})
{
    if (!ticket)
        return;
    g_answers.push_back({ticket, r, std::move(why)});
    if (g_answers.size() > 300)
        g_answers.pop_front();
}
void words(const std::string& s, char* out, uint32_t room)
{
    if (!out || !room)
        return;
    const size_t n = std::min<size_t>(s.size(), room - 1);
    memcpy(out, s.data(), n), out[n] = 0;
}

// ---- the adult check -------------------------------------------------------------------------------------------------------
// Jason and Lucia are not on the lists of the world's people: for them the clothes have to be right.
bool adult(const std::vector<Item>& worn, uintptr_t p, uint64_t model, uint32_t who, std::string& why)
{
    if (!who || !main_model(model))
        return src_adult(worn, p, model, why);
    if (worn.empty())
        return why = "what they wear could not be read", false;
    if (std::any_of(worn.begin(), worn.end(), [](const Item& i) { return in(zt::CHILD_ITEMS, i.h); }))
        return why = "wears something from a child's wardrobe", false;
    return true;
}
bool may_cast(uint64_t m, std::string& why)
{
    if (main_model(m))
        return true;
    if (!m || model_child(m))
        return why = "Modmee does not let children play.", false;
    if (not_offered(m))
        return why = "Modmee does not offer this person.", false;
    if (model_adult(m))
        return true;
    static std::unordered_map<uint64_t, std::pair<double, bool>> read;  // (a file is read for the answer)
    auto& r = read[m];
    if (!r.first || g_now - r.first > 5.0) {
        PersonRead was;
        std::string no;
        r = {std::max(g_now, 1e-3), person_load(m, was, &no)};
    }
    if (!r.second)
        why = "Modmee does not know yet that this person is an adult. Pick them once in F5 > Character.";
    return r.second;
}

// ---- how somebody looks -------------------------------------------------------------------------------------------------------
const NpcEdit* edit_of(uint64_t model)
{
    for (const NpcEdit& e : g_npc_edits)
        if (e.model == model)
            return &e;
    return nullptr;
}
// What Modmee holds on them (not what the game moves by itself): the same values the editor would put on.
bool look_of(vise::NativeHandle h, Look& out)
{
    const uintptr_t p = ped_ptr_by_handle(h);
    out = {};
    if (!p || !(out.model = entity_model(h)))
        return false;
    const uint32_t who = out.who = who_of(p, out.model);
    const NpcEdit* e = who ? nullptr : edit_of(out.model);
    if (!who && !e)
        return false;  // a person of the world nobody has changed: the game's own outfit tells everything
    out.pieces = tw_read(h, who);
    std::map<uint32_t, float> c;
    const auto put = [&](const auto& list) {
        for (const auto& [id, v] : list)
            if (id && std::isfinite(v))
                c[id] = std::clamp(v, -100.f, 100.f);
    };
    const bool played = p == real_player_ptr();
    if (played) {
        if (g_shape_ok && g_shape_base)
            put(*body_preset::shape(g_shape_base, who));
        if (!full_pending(who))
            put(g_cc_over);
    } else if (who)
        put(wself_of(who).ctl);
    else {
        if (!e->look_items.empty())
            put(e->look_dofs);
        put(e->ctl);
    }
    out.controls.assign(c.begin(), c.end());
    if (out.controls.size() > 2000)
        out.controls.resize(2000);
    if (float w = 0; held_size(p, w, 1.5))
        out.size = 1.f + w;
    if (!(out.size >= 0.7f && out.size <= 1.3f))
        out.size = 0;
    if (who)
        if (const float* v = fs_vals_of(who, nullptr))
            for (int k = 0; k < FS_N; ++k)
                if (FS_CTLS[k].mesh < 0 && !FS_CTLS[k].toggle && v[k] != 0 && std::isfinite(v[k]))
                    out.face.emplace_back(FS_CTLS[k].key, v[k]);
    return out.valid();
}
struct Seen {
    vise::NativeHandle h{};
    double at = -1e9;
    std::string bytes;  // empty: Modmee did nothing to them
};
// Asked often, read twice a second at most.
const std::string& seen(vise::NativeHandle h)
{
    static std::vector<Seen> all;
    std::erase_if(all, [](const Seen& s) { return g_now - s.at > 20 || g_now < s.at; });
    auto i = std::find_if(all.begin(), all.end(), [&](const Seen& s) { return same(s.h, h); });
    if (i == all.end())
        i = all.insert(all.end(), Seen{h});
    if (g_now - i->at >= 0.5) {
        Look l;
        i->at = g_now, i->bytes = look_of(h, l) ? l.encode() : std::string();
    }
    return i->bytes;
}

// ---- a look on somebody ----------------------------------------------------------------------------------------------------------
// Somebody we made is touched from the script that made them; only when that one has been silent for two seconds, from any.
bool home(Body& b)
{
    if (!b.ours)
        return true;
    if (in_owner_script(b.owner) && cur_script_key(nullptr) == b.key)
        return b.home_at = g_now, true;
    return g_now - b.home_at > 2.0;
}
bool still_there(Body& b)
{
    if (b.ptr && same(entity_guid(b.ptr), b.h))
        return b.seen_at = g_now, true;
    b.ptr = ped_ptr_by_handle(b.h);
    if (b.ptr) {
        b.seen_at = g_now, g_editor_peds[b.ptr] = 0;
        return true;
    }
    return false;
}
void drop_clothes(Body& b)
{
    if (coll_valid(b.coll))
        coll_release(b.coll);
    b.coll = 0, b.req = {};
}
void finish(Body& b, int32_t r, std::string why = {})
{
    if (r < 0)
        logf("look service: a look did not go on (%s)", why.c_str());
    drop_clothes(b);
    tell(b.ticket, r, std::move(why));
    b.ticket = 0, b.step = 0;
}
void undress(Body& b)  // the look is let go of, the person stays
{
    if (b.ticket)
        finish(b, MODMEE_NO_PERSON, "they were taken away");
    drop_clothes(b);
    if (b.ptr)
        hl_drop(b.ptr);
    b.want = {}, b.hold = {}, b.owners.clear(), b.face_on = false, b.step = 0;
    std::fill(std::begin(b.face), std::end(b.face), 0.f);  // a look names only the face sliders it moves: the next starts from none
}
void dress(Body& b)
{
    std::string why;
    switch (b.step) {
    case 1:  // a body just made cannot be measured yet: two seconds, then no
        if (!adult(b.want.pieces, b.ptr, b.model, b.who, why)) {
            if (g_now - b.since > 2.0)
                b.want = {}, finish(b, MODMEE_REFUSED, "Modmee's adult check says no: " + why + ".");
            return;
        }
        for (const Item& i : b.want.pieces)
            if (const uint64_t m = outfit_owner(i.h); m && m != b.model && std::find(b.owners.begin(), b.owners.end(), m) == b.owners.end() && b.owners.size() < 40)
                b.owners.push_back(m);
        b.step = 2, b.at = g_now;
        [[fallthrough]];
    case 2: {
        bool waits = false;
        for (const uint64_t m : b.owners)
            waits |= hold_outfit(m) == 0;
        if (waits && g_now - b.at < 8.0)
            return;
        const std::vector<Item> has = tw_read(b.h, b.who);
        int diff = 0;
        if (!has.empty() && tw_same(has, b.want.pieces, &diff))
            return finish(b, MODMEE_DONE);
        if (b.tries >= 3) {
            // A few pieces the game exchanges by itself (a hat for a hairstyle): they are dressed all the same, and it is said.
            why = std::to_string(diff) + " pieces of the look did not go on";
            return finish(b, !has.empty() && size_t(diff) * 4 <= b.want.pieces.size() ? int32_t(MODMEE_DONE) : int32_t(MODMEE_OTHER), why);
        }
        b.coll = coll_new();
        int refused = 0;
        std::string ref;
        if (coll_valid(b.coll))
            insert_items(b.coll, b.want.pieces, &refused, &ref);
        if (!coll_valid(b.coll) || refused > 0 || !internal_request(b.coll))
            return finish(b, MODMEE_OTHER, "the game refused " + std::to_string(refused) + " pieces of the look");
        b.req = coll_request_id(b.coll), b.step = 3, b.at = g_now;
        return;
    }
    case 3:
        if (request_loaded(b.req)) {
            const bool on = stream_apply(b.h, b.coll, b.req);
            drop_clothes(b);
            ++b.tries, b.step = on ? 4 : 2, b.at = g_now;
        } else if (g_now - b.at > 8.0)
            finish(b, MODMEE_OTHER, "the clothes of the look did not load");
        return;
    case 4:
        if (g_now - b.at >= 0.3)
            b.step = 2;  // read back: the same, or asked again
        return;
    }
}
// Sliders and size again and again: the game writes its own over them.
void keep_on(Body& b, int& sized)
{
    if (!b.want.model || b.step == 1)
        return;
    if (g_now >= b.hold_at) {
        b.hold_at = g_now + (g_now - b.since < 3.0 ? 0.1 : 0.3);
        if (const uintptr_t st = b.want.controls.empty() ? 0 : store_of(b.ptr)) {
            std::unordered_map<uint32_t, float> have;
            for (const Dof& d : dofs_of(st))
                if (d.has)
                    have[d.id] = d.value;
            for (const auto& [id, v] : b.want.controls) {
                const auto i = have.find(id);
                ctl_put(b.hold, st, id, v, i != have.end(), i != have.end() ? i->second : 0.f, false, 40, 30.0, "look service", b.ptr);
            }
        }
    }
    if (b.want.size > 0) {
        const float w = b.want.size - 1.f;
        float m[16];
        const bool off = safe_read(b.ptr + 0x40, m, sizeof m) && std::isfinite(m[7]) && std::fabs(m[7]) < 0.3f && std::fabs(m[7] - w) > 0.002f;
        if (sized++ < 3) {  // the list of held sizes has eight places, for everybody: the hip lift reads it
            held_note(b.ptr, w);
            if (off)
                frame_set(b.ptr, w);
            if (g_cfg.stand && 1.f + w > b.own + 0.002f)
                hl_want(b.ptr, b.own, b.h);
        } else if (off) {
            std::array<HeldSize, std::size(g_held)> had;
            std::copy(std::begin(g_held), std::end(g_held), had.begin());
            frame_set(b.ptr, w);
            std::copy(had.begin(), had.end(), std::begin(g_held));
        }
    }
    if (b.face_on)
        fs_x_want(b.ptr, b.who, b.face);
}
uint32_t put(vise::NativeHandle h, const void* bytes, uint32_t size)
{
    const uintptr_t p = ped_ptr_by_handle(h);
    if (!p || p == real_player_ptr() || (g_subj.on && p == g_subj.ptr) || p == g_doll.ptr || !bytes || !size)
        return 0;  // the player and the editor's copy are not for others
    const uint32_t ticket = next_ticket();
    Look l;
    const uint64_t model = entity_model(h);
    if (size > Look::limit || !Look::decode({static_cast<const char*>(bytes), size}, l))
        return tell(ticket, MODMEE_BAD, "this look is damaged"), ticket;
    if (l.model != model)
        return tell(ticket, MODMEE_OTHER, "this look belongs to another person"), ticket;
    Body* b = body_of(h);
    if (!b) {
        if (g_bodies.size() >= 80)
            return tell(ticket, MODMEE_NOT_NOW, "too many people at once"), ticket;
        b = &g_bodies.emplace_back();
        b->h = h, b->ptr = p, b->model = model, b->who = who_of(p, model);
        if (const float f = frame_of(p); f > 0.5f)
            b->own = f;
        g_editor_peds[p] = 0;
    } else
        undress(*b);
    b->want = std::move(l), b->ticket = ticket, b->step = 1, b->tries = 0, b->since = g_now, b->seen_at = g_now, b->hold_at = 0;
    if (b->who)
        for (const auto& [name, v] : b->want.face)
            if (const int c = fs_find(name); c >= 0 && FS_CTLS[c].mesh < 0 && !FS_CTLS[c].toggle)
                b->face[c] = std::clamp(v, FS_CTLS[c].lo, FS_CTLS[c].hi), b->face_on = true;
    return ticket;
}

// ---- people made our way ----------------------------------------------------------------------------------------------------------
void away(Body& b)
{
    undress(b);
    if (home(b))
        ent_call(TW_VISIBLE, b.h, 0);
    if (b.ptr)
        doll_forget(b.ptr);
    cc_orphan_add(b.h, b.owner, b.model, 0.0, true, b.ptr);  // deleted from its own script by the orphan loop
}
void make(Make& m)
{
    if (m.answer < 0)
        return;  // a no stands until the caller takes it: nobody is left to look at, and below they would be "gone again"
    const auto end = [&](int32_t r, std::string why) {
        logf("look service: person %016llx is not made (%s)", static_cast<unsigned long long>(m.model), why.c_str());
        m.answer = r, m.why = std::move(why), m.step = 3;
    };
    if (m.step == 0) {
        if (g_now - m.since > 6.0)
            return end(MODMEE_OTHER, "the game does not make this person now");
        if (!g_spawn_ok || !prog_frequent())
            return;  // a script that runs rarely would keep them waiting
        if (spawn_ped(m.model, m.at, m.yaw, m.task).empty())
            m.step = 1;
        return;
    }
    if (m.step == 1) {
        const int r = spawn_poll(m.task, m.h, 15.0);
        if (r < 0)
            return end(MODMEE_OTHER, "the game did not make this person");
        if (r > 0) {
            Body b;
            b.h = m.h, b.ptr = ped_ptr_by_handle(m.h), b.owner = m.task.prog, b.key = m.task.key, b.model = m.model, b.ours = true;
            b.who = who_of(b.ptr, m.model), b.home_at = b.since = b.seen_at = g_now;
            if (const float f = b.ptr ? frame_of(b.ptr) : 0.f; f > 0.5f)
                b.own = f;
            if (b.ptr)
                g_editor_peds[b.ptr] = 0;
            g_bodies.push_back(std::move(b));
            m.step = 2, m.here = g_now;
        }
        return;
    }
    Body* b = body_of(m.h);
    if (!b)
        return end(MODMEE_NO_PERSON, "they are gone again");
    std::string why;
    if (adult(tw_read(b->h, b->who), b->ptr, b->model, b->who, why)) {
        m.answer = MODMEE_DONE, m.step = 3;
        return;
    }
    if (g_now - m.here < 2.0)
        return;  // their clothes and their size come a moment later
    away(*b), std::erase_if(g_bodies, [&](const Body& x) { return same(x.h, m.h); });
    end(MODMEE_REFUSED, "Modmee's adult check says no: " + why + ".");
}

// ---- every tick of ours, after the editor's copy -------------------------------------------------------------------------------------
void give_up(Make& m)  // nobody waits for them any more
{
    if (m.step == 1)
        g_tw_stray.push_back({m.task, m.model});  // (the twin's list: waited for, then deleted from its own script)
    else if (Body* b = m.step >= 2 ? body_of(m.h) : nullptr)
        away(*b), std::erase_if(g_bodies, [&](const Body& x) { return same(x.h, m.h); });
}
void end_all()
{
    for (Make& m : g_makes)
        if (m.step == 1)
            give_up(m);
    for (Body& b : g_bodies)
        if (b.ours)
            away(b);
        else
            undress(b), g_editor_peds.erase(b.ptr);
    g_makes.clear(), g_bodies.clear(), g_poses.clear(), g_answers.clear();
}
void work()
{
    for (size_t i = 0; i < g_makes.size();) {
        Make& m = g_makes[i];
        if (g_now - m.asked > 20.0) {
            give_up(m);
            g_makes.erase(g_makes.begin() + ptrdiff_t(i));
            continue;
        }
        make(m), ++i;
    }
    int sized = 0;
    for (size_t i = 0; i < g_bodies.size();) {
        Body& b = g_bodies[i];
        if (!still_there(b)) {
            if (g_now - b.seen_at > 1.0) {  // the caller took them away, or the game did (a load)
                b.ptr = 0, undress(b);
                g_bodies.erase(g_bodies.begin() + ptrdiff_t(i));
                continue;
            }
        } else if (home(b)) {
            if (b.show_in > 0 && --b.show_in == 0)
                ent_call(TW_VISIBLE, b.h, 1), b.show_in = -1;
            if (b.step)
                dress(b);
            keep_on(b, sized);
        } else if (b.want.size > 0)
            keep_on(b, sized);  // the game's own size comes back in every script's turn (this writes memory only)
        ++i;
    }
}

// ---- the table --------------------------------------------------------------------------------------------------------------------------
void leave(bool unloaded);
template <class R, class F>
R ask(R bad, F&& f)
{
    const DWORD me = GetCurrentThreadId();
    if (!g_block || !g_block->t.life || g_gt_inside_tid.load() == me)
        return bad;
    const bool mine = g_gt_mx_owner.load() != me;  // not when the caller's tick runs inside ours
    if (mine) {
        AcquireSRWLockExclusive(&g_gt_mx);
        g_gt_mx_owner.store(me);
    }
    R r = bad;
    SteadyNote note;
    auto go = [&] { r = f(); };
    const bool ok = steady_try(go, note);
    if (!ok) {
        r = bad;
        logf("look service: stopped (%s)%s", note.text, ++g_faults > 3 ? ", and not offered any more until the game is started again" : "");
        if (g_faults > 3)
            g_block->t.life = 0;
    }
    if (mine) {
        g_gt_mx_owner.store(0);
        ReleaseSRWLockExclusive(&g_gt_mx);
    }
    return r;
}
uint32_t __cdecl look_number(uint64_t h0, uint64_t h1)
{
    return ask(0u, [&]() -> uint32_t {
        const std::string& s = seen(handle(h0, h1));
        if (s.empty())
            return 0;
        const uint64_t d = modmee::npc::digest(s);
        return std::max(1u, uint32_t(d ^ (d >> 32)));
    });
}
int32_t __cdecl look_read(uint64_t h0, uint64_t h1, void* out, uint32_t room, uint32_t* need)
{
    return ask(int32_t(MODMEE_NOT_NOW), [&]() -> int32_t {
        const std::string& s = seen(handle(h0, h1));
        if (need)
            *need = uint32_t(s.size());
        if (s.empty())
            return MODMEE_NO_PERSON;
        if (!out || room < s.size())
            return MODMEE_ROOM;
        return memcpy(out, s.data(), s.size()), 1;
    });
}
uint32_t __cdecl look_put(uint64_t h0, uint64_t h1, const void* look, uint32_t size)
{
    return ask(0u, [&] { return put(handle(h0, h1), look, size); });
}
int32_t __cdecl look_state(uint32_t ticket, char* why, uint32_t room)
{
    words({}, why, room);
    return ask(int32_t(MODMEE_WAITING), [&]() -> int32_t {
        for (const Body& b : g_bodies)
            if (ticket && b.ticket == ticket)
                return MODMEE_WAITING;
        for (const Answer& a : g_answers)
            if (ticket && a.ticket == ticket)
                return words(a.why, why, room), a.r;
        return MODMEE_OTHER;
    });
}
void __cdecl let_go(uint64_t h0, uint64_t h1)
{
    ask(0, [&] {
        const vise::NativeHandle h = handle(h0, h1);
        if (Body* b = body_of(h)) {
            undress(*b);
            if (!b->ours)
                g_editor_peds.erase(b->ptr), std::erase_if(g_bodies, [&](const Body& x) { return same(x.h, h); });
        }
        return 1;
    });
}
void __cdecl poses_are_mine(const uint64_t* handles, uint32_t count)
{
    ask(0, [&] {
        g_poses.clear();
        for (uint32_t i = 0; handles && i < count && i < 200; ++i)
            g_poses.push_back(handle(handles[2 * i], handles[2 * i + 1]));
        return 1;
    });
}
int32_t __cdecl cast_ok(uint64_t model, char* why, uint32_t room)
{
    words({}, why, room);
    return ask(0, [&] {
        std::string no;
        const bool ok = may_cast(model, no);
        return words(no, why, room), ok ? 1 : 0;
    });
}
struct Person {
    std::string name;
    uint64_t model = 0;
};
const std::vector<Person>& people()  // whom the game has and the adult check lets play, by name
{
    static std::vector<Person> all;
    static size_t of = 0;
    const auto& hashes = cc_people_hashes();
    if (all.empty() || of != hashes.size()) {
        all.clear(), of = hashes.size();
        std::unordered_map<std::string, int> times;
        for (size_t i = 0; i < hashes.size() && i < g_people.size(); ++i)
            ++times[g_people[i].second];
        for (size_t i = 0; i < hashes.size() && i < g_people.size(); ++i)
            if (model_adult(hashes[i]) && !model_child(hashes[i]) && !not_offered(hashes[i]) && !main_model(hashes[i]))
                all.push_back({times[g_people[i].second] > 1 ? g_people[i].second + " (" + g_people[i].first + ")" : g_people[i].second, hashes[i]});
        std::sort(all.begin(), all.end(), [](const Person& a, const Person& b) { return a.name < b.name; });
        all.insert(all.begin(), {{"Jason", CC_DOLL_JASON}, {"Lucia", LUCIA}});
    }
    return all;
}
int32_t __cdecl list(uint32_t kind, uint32_t index, char* name, uint32_t room)
{
    return ask(0, [&] {  // saved looks (0) and imported characters (1) are not offered yet: none
        if (kind != 2 || index >= people().size())
            return 0;
        return words(people()[index].name, name, room), 1;
    });
}
int32_t __cdecl list_look(uint32_t kind, const char* name, uint64_t* model, void*, uint32_t, uint32_t* need)
{
    return ask(int32_t(MODMEE_NOT_NOW), [&]() -> int32_t {
        if (need)
            *need = 0;
        if (kind == 2 && name && model)
            for (const Person& p : people())
                if (p.name == name)
                    return *model = p.model, 1;
        return MODMEE_OTHER;
    });
}
uint32_t __cdecl person_make(uint64_t model, float x, float y, float z, float yaw)
{
    return ask(0u, [&]() -> uint32_t {
        if (g_makes.size() >= 40 || !std::isfinite(x + y + z + yaw) || std::fabs(x) > 1e5f || std::fabs(y) > 1e5f || std::fabs(z) > 1e4f)
            return 0;
        Make m;
        m.ticket = next_ticket(), m.model = model, m.at = {x, y, z - 1.f}, m.yaw = yaw * 0.017453293f, m.since = m.asked = g_now;
        if (!may_cast(model, m.why))
            m.answer = MODMEE_REFUSED, m.step = 3;
        g_makes.push_back(m);
        return m.ticket;
    });
}
int32_t __cdecl person_made(uint32_t ticket, uint64_t* h, char* why, uint32_t room)
{
    words({}, why, room);
    return ask(int32_t(MODMEE_WAITING), [&]() -> int32_t {
        const auto i = std::find_if(g_makes.begin(), g_makes.end(), [&](const Make& m) { return ticket && m.ticket == ticket; });
        if (i == g_makes.end())
            return MODMEE_OTHER;
        i->asked = g_now;
        if (i->answer == MODMEE_WAITING)
            return MODMEE_WAITING;
        const int32_t r = i->answer;
        words(i->why, why, room);
        if (r == MODMEE_DONE) {
            if (h)
                h[0] = i->h.lo, h[1] = i->h.hi;
            if (Body* b = body_of(i->h))
                b->show_in = 4;  // our own hide is taken back when the caller's hide stands
        }
        return g_makes.erase(i), r;
    });
}
int32_t __cdecl person_unmake(uint64_t h0, uint64_t h1)
{
    return ask(0, [&] {
        const vise::NativeHandle h = handle(h0, h1);
        Body* b = body_of(h);
        if (!b || !b->ours)
            return 0;
        away(*b), std::erase_if(g_bodies, [&](const Body& x) { return same(x.h, h); });
        return 1;
    });
}
// The caller has just moved them: the game builds the place anew with the size it knows, so ours is back before the next picture.
void __cdecl moved(uint64_t h0, uint64_t h1)
{
    ask(0, [&] {
        Body* b = body_of(handle(h0, h1));
        int sized = 3;
        if (b && b->ptr && b->want.size > 0 && b->step != 1 && same(entity_guid(b->ptr), b->h)) {
            const double at = std::exchange(b->hold_at, g_now + 1e9);  // the size only
            const bool face = std::exchange(b->face_on, false);
            keep_on(*b, sized);
            b->hold_at = at, b->face_on = face;
        }
        return 1;
    });
}
bool begin()
{
    char v[40]{};
    const DWORD n = GetEnvironmentVariableA(MODMEE_SERVICE_ENV, v, sizeof v);
    char* end = nullptr;
    const uint64_t at = n && n < sizeof v ? strtoull(v, &end, 16) : 0;
    Block old{};
    if (at && end && !*end && readable(at, sizeof old) && safe_read(at, &old, sizeof old) && old.t.magic == MODMEE_SERVICE_MAGIC && old.t.size == sizeof old.t)
        g_block = reinterpret_cast<Block*>(at);  // of the core before this one
    else
        g_block = static_cast<Block*>(VirtualAlloc(nullptr, sizeof(Block), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
    if (!g_block)
        return false;
    const uint32_t lives = std::max(1u, g_block->lives + 1);
    g_block->t.life = 0;
    g_block->t = {MODMEE_SERVICE_MAGIC, sizeof(modmee_service_v1), MODMEE_SERVICE_VERSION, 0, 0, &look_number, &look_read, &look_put, &look_state, &let_go,
                  &poses_are_mine, &cast_ok, &list, &list_look, &person_make, &person_made, &person_unmake, &moved};
    g_block->lives = lives, g_faults = 0;
    g_block->t.life = lives;
    snprintf(v, sizeof v, "%llx", static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(g_block)));
    SetEnvironmentVariableA(MODMEE_SERVICE_ENV, v);
    std::string left(32000, 0);
    left.resize(std::min<size_t>(left.size(), GetEnvironmentVariableA(LEFT, left.data(), DWORD(left.size()))));
    for (const char* p = left.c_str(); *p; ++p) {
        unsigned long long lo = 0, hi = 0, owner = 0, model = 0;
        if (sscanf(p, "%llx %llx %llx %llx;", &lo, &hi, &owner, &model) == 4)
            cc_orphan_add(handle(lo, hi), static_cast<uintptr_t>(owner), model, 0.0, false);
        if (!(p = strchr(p, ';')))
            break;
    }
    SetEnvironmentVariableA(LEFT, nullptr);
    logf("look service: other mods can ask Modmee how people look (look_service=1, seen right in the game on 25 December 2026)");
    return true;
}
void leave(bool unloaded)
{
    if (!g_block)
        return;
    g_block->t.life = 0;
    const modmee_service_v1 none{MODMEE_SERVICE_MAGIC, sizeof(modmee_service_v1), MODMEE_SERVICE_VERSION};
    g_block->t = none, g_block = nullptr;
    if (!unloaded)
        return end_all();
    std::string left;
    for (const Body& b : g_bodies)
        if (b.ours) {
            char t[100];
            snprintf(t, sizeof t, "%llx %llx %llx %llx;", static_cast<unsigned long long>(b.h.lo), static_cast<unsigned long long>(b.h.hi),
                     static_cast<unsigned long long>(b.owner), static_cast<unsigned long long>(b.model));
            left += t;
        }
    SetEnvironmentVariableA(LEFT, left.empty() ? nullptr : left.c_str());
    for (Body& b : g_bodies)
        drop_clothes(b);
    g_bodies.clear(), g_makes.clear(), g_answers.clear(), g_poses.clear();
}
void tick()
{
    static double again = 0;
    if (!g_cfg.look_service)
        return leave(false);
    if (!g_block && (g_now < again || !begin())) {
        again = std::max(again, g_now + 5.0);
        return;
    }
    if (!g_bodies.empty() || !g_makes.empty())
        work();
}
}  // namespace look_service
