// ------------------------------------------------------------------------------------------------
// own_eyes_save.inc - no saved game may hold a coloured eye piece of own_eyes.inc. Read in by that file, in its namespace.
//
// The danger: what the game keeps of Jason between two dresses (his stored look) it writes anew from what he wears, about three
// seconds after a purchase at a barber, and it saves by itself about once a minute. A piece of ours is known only while Modmee
// runs. A game started without Modmee passes over it: Jason has no eyes, and without Modmee there is no way to get them back.
//
//   1. The save itself. The game fills a copy of everybody's stored outfits and writes that copy down. save_part goes through it
//      first and puts his own eyes in the place of ours (core/own_eyes_save.hpp), so no order of purchase, stored look and save
//      gets past it. It is there before the first eye piece is made; where it cannot be, none is made (keeps_saves). A save that
//      went by without it, one that is not laid out as known, or a mod that took it away: the piece comes off him (save_notes).
//   2. The stored look, every two seconds with F5 closed: a piece of ours in it is his own one again. This alone would not do:
//      it waits while the game saves, and a save can come right after the purchase.
//   3. eyes_in_save=1, also with the colours off: a saved game that has no eyes for him, or a piece of ours from an earlier
//      start, gets his own ones back. Once for each load, with the same backup file as "Back to the original".
// Every list is made and read back before the game copies it, and what is stored then is read again.
// ------------------------------------------------------------------------------------------------

// ---- 1: the save
struct {
    std::atomic<uint32_t> looks{0}, outfits{0}, ours{0}, id{0}, bad{0};
} g_saved;               // from the thread that saves
bool g_guarded = false;  // every save goes through save_part
void save_look(uintptr_t self)
{
    const rules::Cleaned c = rules::clean(self);
    g_saved.outfits = c.outfits;
    if (c.ours)
        g_saved.id = c.id, g_saved.ours += c.ours;
    g_saved.bad += c.odd;
    ++g_saved.looks;  // (last: the main thread reads the others after it)
}
void save_part(uintptr_t self)
{
#ifdef _WIN32
    __try {
        save_look(self);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        ++g_saved.bad;
    }
#else
    save_look(self);
#endif
}
bool keeps_saves()
{
    vw::g_first = &save_part;
    if (!vw::guard_in())
        return false;
    if (!g_guarded)
        logf("OWN EYES: from now on every save of the game is looked through: no saved game gets the coloured eyes");
    return g_guarded = true;
}
bool g_calm = false, g_ran = false;  // no save was under way; one has run since then
void save_notes()
{
    static uint32_t looks = 0, ours = 0;
    static int clean = 0;
    if (!g_guarded)
        return;
    const uint32_t n = g_saved.looks, found = g_saved.ours;
    if (g_saved.bad)
        off(0, "a save of the game was not laid out as known, so it cannot be kept clean of them");
    if (!vw::guard_holds())
        off(0, "another mod has taken away what keeps the game's saves clean of them");
    if (found != ours)
        logf("OWN EYES: the game saved: %u eye piece(s) of ours (%08x) stood in what it writes down, the save has his own eyes instead (%u outfits looked at)",
             found - ours, g_saved.id.load(), g_saved.outfits.load());
    else if (n != looks && clean++ < 5)
        logf("OWN EYES: the game saved: %u outfits looked at, no eye piece of ours in them%s", g_saved.outfits.load(), clean == 5 ? " (the last time this is said)" : "");
    looks = n, ours = found;
    if (n)
        return;  // (the game's saves come through here)
    const bool saving = g_bs_sv > 0 || g_bs_sq > 0;
    if (g_calm && g_bs_sv > 0)
        g_ran = true;
    if (!saving && g_ran)
        off(0, "the game saved without coming through here, so its saves cannot be kept clean of them");
    if (!saving)
        g_calm = true, g_ran = false;
}

// ---- 2 and 3: the stored look
struct Kept {
    uint32_t load = ~0u;
    double next = 0;
    rules::Puts puts;     // never in a circle with whatever writes ours down
    List before;          // read twice alike before anything is added
    int tries = 0;        // of adding his eyes
    bool settled = false;
};
Kept g_kept;
List kept(bool& whole)  // as the game holds it: coll_items would show his own eyes in the place of ours
{
    whole = false;
    vise::NativeCall n{};
    n.push_u32(PERSCHAR_JASON);
    n.push_u32(ORIG_APPEARANCE);
    if (!call(0x0E21C2761D0FB0EBULL, n))
        return {};
    const auto c = static_cast<uint32_t>(n.return_u64());
    return coll_valid(c) ? coll_items_raw(c, &whole) : List{};
}
struct Staged {  // an outfit nobody wears that holds exactly these
    uint32_t id = coll_new();
    bool right = false;
    explicit Staged(const List& v)
    {
        bool whole = coll_valid(id) && !v.empty() && v.size() <= 255;
        for (size_t i = 0; whole && i < v.size(); ++i)
            whole = coll_insert(id, v[i].h, v[i].v);
        right = whole && orig_sorted(coll_items_raw(id, &whole)) == orig_sorted(v) && whole;
    }
    ~Staged()
    {
        if (coll_valid(id))
            coll_release(id);
    }
    Staged(const Staged&) = delete;
};
bool own_ones_back(const List& was)  // ours out of the stored look, his own ones in, everything else as it stands there
{
    List want = was;
    want.resize(rules::hide(want.data(), uint32_t(want.size())));
    const Staged fresh(want), undo(was);
    bool whole = false;
    if (!fresh.right || orig_busy() || kept(whole) != was || !whole)
        return false;
    const bool copied = orig_store_copy(PERSCHAR_JASON, fresh.id);
    const auto now = kept(whole);
    if (copied && whole && orig_sorted(now) == orig_sorted(want))
        return true;
    if (copied && !orig_busy())  // (an old one with a piece this start does not know cannot be made again: its backup file is there)
        logf("OWN EYES: the look the game keeps for Jason did not come out as asked for: the old one is back: %d", int(undo.right && orig_store_copy(PERSCHAR_JASON, undo.id)));
    return false;
}
// His own head, and nothing in the place of the eyes. A piece whose place is not known could be them.
bool eyeless(const List& look)
{
    bool head = false;
    for (const auto& i : look) {
        const uint32_t p = story_body::place(i.h);
        if (!p || p == rules::PLACE)
            return false;
        head |= i.h == OWN_HEAD;
    }
    return head;
}
void store_tick(bool colours)  // colours: the switch is on, or one of ours was made in this start
{
    auto& k = g_kept;
    if (k.load != g_load_over_gen)
        k = {}, k.load = g_load_over_gen;
    if ((!colours && (!g_cfg.eyes_in_save || k.settled)) || g_now < k.next)
        return;
    k.next = g_now + 2;
    if (g_load_now || g_load_screen || !g_pool_ok || !g_wd_slots_done || coll_valid(g_pending) || g_wd_keep.st || g_gt_pend >= 0 ||
        orig_due_for(PERSCHAR_JASON) || orig_busy())
        return k.before.clear();
    bool whole = false;
    const auto look = kept(whole);
    if (!whole || look.empty())
        return;
    const auto key = orig_active_key(PERSCHAR_JASON);
    const auto clothes = orig_stored(PERSCHAR_JASON, key);
    if (const auto at = std::find_if(look.begin(), look.end(), [](const Item& i) { return rules::ours(i.h); }); at != look.end()) {
        if (!k.puts.may(g_now))
            return;
        k.puts.asked(g_now);
        const bool made_now = std::any_of(g_made.begin(), g_made.end(), [&](const Made& m) { return m.id == at->h; });
        const uint32_t id = at->h;
        const bool done = (made_now || orig_backup_slot(PERSCHAR_JASON, key, look, clothes)) && own_ones_back(look);
        if (done)
            k.puts = {};  // (the next one in it comes with the next purchase, and that one is not to wait)
        return logf("OWN EYES: the look the game keeps for Jason held the coloured eye piece %08x (%s): his own eyes are in it again, verified=%d (%zu pieces)", id,
                    made_now ? "of this start" : "from an earlier start", done, look.size());
    }
    k.puts.is_on(g_now);
    if (!g_cfg.eyes_in_save || k.settled)
        return;
    if (look != k.before) {
        k.before = look;
        return;
    }
    if (!eyeless(look) || k.tries == 3) {
        k.settled = true;
        return;
    }
    if ((key != 0x9d26590d && key != 0xebb951c3) || clothes.empty())
        return;  // (an outfit of the story's is on: orig_store_repair would say no)
    ++k.tries;
    List want = look;
    want.push_back({rules::OWN, rules::BASE});
    const bool done = orig_store_repair(PERSCHAR_JASON, look, want, real_player_ptr(), g_load_over_gen, g_story_dresses.load(), key, clothes,
                                        g_who_played != PERSCHAR_JASON);
    logf("OWN EYES: the look the game keeps for Jason had no eyes: his own ones are in it again, verified=%d (%zu pieces, %d of 3)", done, look.size(), k.tries);
}
