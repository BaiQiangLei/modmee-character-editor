// copy_warm.inc - F5 opened again: the clothes its last copy had loaded stay loaded for a while (copy_warm=1).
//
// GUESS, off by itself. What the recordings of 23 December show (18 openings): at almost every one the game has pictures of
// 29 to 55 ms while it makes the new copy and loads its clothes behind the curtain, 0.02 to 0.7 s after the key; Modmee's
// own work is under 10 ms there. The one opening right after a closing (0.2 s) had none: everything was still in memory.
// That it is the loading, and that holding the clothes takes those pictures away, is not proven: the line "F5 opening" in
// the log tells it, with the switch on and off.
//
// Held: the clothes the game puts on a fresh copy, the clothes the copy wore at the close, and the people those belong to.
// The way is the one the look machine has always used for a person's pieces: a collection that stays requested. The copy
// itself is deleted at every close, as before: one that stood on while F5 is closed would keep the played character out of
// the picture, and it can only be touched from the game script that made it (#133).
namespace copy_warm {
constexpr double KEEP = 180.0;  // seconds after the close
#ifdef MODMEE_LOCAL_GARMENTS
bool import_piece(uint32_t h);  // local_garment.inc
#else
bool import_piece(uint32_t) { return false; }
#endif
struct Held {  // clothes that stay in memory
    uint32_t coll = 0xFFFFFFFF;
    StreamId id{};
    size_t pieces = 0;
    bool on() const { return coll_valid(coll); }
    bool loaded() const { return on() && request_loaded(id); }
    void drop() { ol_drop(coll), id = {}, pieces = 0; }
    bool take(size_t n)  // the collection is filled: the game is asked to keep it
    {
        pieces = n;
        if (n && stream_start(coll, id)) return true;
        drop();
        return false;
    }
};
struct Kept {
    Held came, wore;                // what a fresh copy comes in; what the copy wore at the last close
    uint64_t came_of = 0;           // the model it came as
    std::vector<uint64_t> owners;   // the people the clothes belong to
    modmee::WarmWorld then;
    double closed = -1, look = 0, again = 0;  // closed: when F5 was open last (-1: never)
    bool on() const { return came.on() || wore.on(); }
} g_kept;
modmee::WarmWorld world()
{
    modmee::WarmWorld w;
    w.who = g_subj.on ? g_subj.real_who : g_who_played;
    w.loads = g_load_over_gen;
    w.load = g_load_now || g_load_screen;
    w.scene = g_game_cut;
    const auto me = real_player_ped();
    w.dead = cc_q(0x18AFB44582A4E077ULL, me) == 1;  // IS_ENTITY_DEAD
    w.car = cc_q(0xE2DA35F466854298ULL, me) == 1;   // IS_PED_IN_ANY_VEHICLE
    return w;
}
void drop(const char* why)
{
    if (!g_kept.on()) return;
    char when[48] = "F5 is open";
    if (!g_cc.open) snprintf(when, sizeof when, "%.0f s after the last close", g_now - g_kept.closed);
    logf("F5 copy: its clothes are let go (%s): %zu it came in, %zu it wore; %s", why, g_kept.came.pieces, g_kept.wore.pieces, when);
    g_kept.came.drop(), g_kept.wore.drop();
    g_kept.owners.clear();  // (their models go 30 s after their last use, as ever: hold_outfit)
}
// A new copy stands in what the game gave it, and nothing else is on it yet.
void came(const CcDoll& d)
{
    if (!g_cfg.copy_warm || d.model) return;
    if (!g_kept.on()) g_kept.then = world();
    if (g_kept.came_of == d.made_of() && g_kept.came.loaded()) return;
    Held h;
    h.coll = coll_new();
    if (!h.on()) return;
    if (!coll_capture(h.coll, d.h) || !h.take(coll_items(h.coll).size())) return h.drop();
    g_kept.came.drop();  // (after the new one is asked for: no moment without)
    g_kept.came = h, g_kept.came_of = d.made_of();
}
// The copy is about to be deleted. (relook: only made again for another look, F5 stays open.)
void leaves(const CcDoll& d, bool gone, bool relook)
{
    if (relook || g_cc.open) return;
    if (!g_cfg.copy_warm) return drop("switched off");
    const auto now = world();
    if (gone || !d.ptr || d.model || d.who != now.who) return drop("not the copy of the one you play");
    if (!g_kept.on()) g_kept.then = now;
    if (const char* why = modmee::warm_over(g_kept.then, now, 0, false, KEEP)) return drop(why);
    const int64_t t0 = tk_qpc();
    const auto worn = capture(d.h);
    if (g_kept.wore.on() && g_kept.came.on() && wd_exact_same(worn, coll_items(g_kept.came.coll)))  // closed before it was dressed: the next one needs what is held
        return logf("F5 copy: closed in what it came in, the %zu pieces held before stay loaded", g_kept.wore.pieces);
    Held h;
    h.coll = coll_new();
    size_t in = 0;
    if (h.on())
        for (const auto& i : worn)
            if (!import_piece(i.h) && coll_insert(h.coll, i.h, i.v)) ++in;  // (your own garment: its piece may have to leave the game's list)
    if (!h.on() || !h.take(in)) return h.drop(), drop("the game keeps nothing for us");
    g_kept.wore.drop();
    g_kept.wore = h, g_kept.owners = d.mirror_owners, g_kept.again = 0;
    logf("F5 copy: its clothes stay loaded for up to %.0f s: %zu it came in, %zu it wore, %zu people they belong to (%.1f ms)", KEEP, g_kept.came.pieces, in, g_kept.owners.size(),
         tk_ms(tk_qpc() - t0));
}

// What an opening was like, one line for each, also with copy_warm=0: the two are compared in one short visit.
struct Watch {
    int64_t key = 0, last = 0;
    double after = -1, own = 0;  // seconds since the close before it; Modmee's own longest tick
    const char* held = "";
    modmee::OpeningPictures pictures;
} g_watch;
void opened()  // the key, F5 is open from this tick on
{
    g_watch = Watch{};
    g_watch.key = g_watch.last = g_tkp.t_start;
    if (g_kept.closed > 0) g_watch.after = g_now - g_kept.closed;
    g_watch.held = !g_cfg.copy_warm ? "copy_warm=0" : !g_kept.wore.on() ? "copy_warm=1, nothing was held"
        : g_kept.wore.loaded() && (!g_kept.came.on() || g_kept.came.loaded()) ? "copy_warm=1, its clothes were held and in memory" : "copy_warm=1, its clothes were held but no longer in memory";
}
void watch_say()
{
    const auto s = g_watch.pictures.said();
    char after[48] = "the first since the game started";
    if (g_watch.after >= 0) snprintf(after, sizeof after, "%.1f s after the last close", g_watch.after);
    logf("F5 opening: %zu pictures of the game in %.1f s, usually %.1f ms; the longest %.1f at %.2f s, %.1f at %.2f, %.1f at %.2f; %zu longer than one and a half of the usual; "
         "Modmee's own longest tick %.1f ms; %s; %s", s.pictures, tk_ms(g_watch.last - g_watch.key) / 1000, s.usual, s.top[0].ms, s.top[0].at, s.top[1].ms, s.top[1].at,
         s.top[2].ms, s.top[2].at, s.longer, g_watch.own, after, g_watch.held);
    g_watch.key = 0;
}
void watch()
{
    Watch& w = g_watch;
    if (!w.key || g_tkp.t_start == w.last) return;
    const double at = tk_ms(g_tkp.t_start - w.key) / 1000;
    w.pictures.add(tk_ms(g_tkp.t_start - w.last), at);
    w.own = std::max(w.own, g_tkp.last_ms);  // (the tick before this one)
    w.last = g_tkp.t_start;
    if (at >= 1.5 || !g_cc.open) watch_say();
}
void tick()
{
    watch();
    if (g_cc.open) g_kept.closed = g_now;  // (so it is the last tick with F5 open, whatever became of its copy)
    if (!g_kept.on() || g_now < g_kept.look) return;
    g_kept.look = g_now + 0.25;
    if (!g_cfg.copy_warm) return drop("switched off");
    const bool open = g_cc.open || g_doll.st != CcDoll::Off;
    if (const char* why = modmee::warm_over(g_kept.then, world(), g_now - g_kept.closed, open, KEEP)) return drop(why);
    if (g_now >= g_kept.again) {
        g_kept.again = g_now + 5;
        for (const uint64_t m : g_kept.owners) hold_outfit(m);
    }
}
}  // namespace copy_warm
