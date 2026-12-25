// A click, Enter or A on a saved look of the Character page (0.42.8, look_click; place_loads in 0.42.7).
// The first press tries the look on, the second one (or KEEP) keeps it, Esc / B or Undo goes back to what was worn before. What
// kept this off in 0.42.7: with a second look tried on over the first one, Esc / B only went back to the first. Now the second
// one takes the first one's place: its step of the undo list is the state from before both. Every press says in modmee.log what
// it did, a refused one with the reason, and what the load had to say stays on the screen behind "Trying on ...".
namespace look_click {
bool trying() { return g_ui3_try.n && g_ui3_try.page == P_WHO && su_ui3_try_live(); }
std::string title(int n)
{
    for (const CcSlot& s : g_cc_slots)
        if (s.n == n)
            return su_look_title(s.custom, n);
    return su_look_title({}, n);
}
// Does the place ask for somebody else than the one worn now? (as cc_slot_load finds it out after its first changes)
bool another(const modmee::Document& document)
{
    std::string look;
    StreetLook street;
    for (const std::string& l : document.lines) {
        if (l.starts_with("look "))
            look = trim(l.c_str() + 5);
        street_line(l.c_str(), street);
    }
    if (look == "*mandy")
        look = "cs_mandy";
    if (look != cc_look_name())
        return true;
    if (look != "?")
        return group_slot_again(cc_look_now(), 0);  // the same entry of the list, but somebody else of that group
    PersonRead r;
    return lc_model() != street.model || !street.read || !person_load(street.model, r) || street_read(r) != street.read || !street_worn(r);
}
// Jason takes one look at a time and refuses the next until that one is on him (ol_pick_blocked). A press on a person says so and
// changes nothing. A saved character put its sliders and its clothes on all the same and lost its person ("Still busy with the
// last choice"). It is asked before the first change now, on both pages. Lucia takes the next look at any time, but not two in
// one tick.
bool waits(const modmee::Document& document)
{
    if (!g_cfg.look_click)
        return false;
    if (g_cc_who == PERSCHAR_JASON) {
        ol_stop_replay();  // his look going on again by itself gives way, as for a pick
        const auto me = player_ped();
        if (!ol_pick_blocked() && me.valid() && exists(me))
            return false;
        // a look on its way (or a character just changed to): whose look he wears cannot be said yet
        const bool unsure = g_who_played != PERSCHAR_JASON || g_ol.who != PERSCHAR_JASON || (ol_busy() && !g_ol.read_only);
        if (!unsure && !another(document))
            return false;  // nothing of him is asked for
    } else if (g_bc_want.load() == -1)
        return false;
    g_cc_note = hv_on() ? "Still reading everyone (" + hv_status() + "): wait for it, or stop it on Saved characters."
                        : "Still loading the previous look. Try again in a moment.";
    logf("creator: a saved character is not put on yet (%s), nothing was changed",
         g_cc_who == PERSCHAR_JASON ? "Jason cannot change his look now" : "Lucia's look was asked for a moment ago");
    return true;
}
// What the load had to say besides the usual: a person who is gone, a part that is missing.
std::string worth_saying(const std::string& note)
{
    for (const char* usual : {"Loaded character ", "Taking the ", "Lucia's own look", "His own look comes back", "He already wears his own look"})
        if (note.starts_with(usual)) {
            const auto at = note.find("Somebody else of that group: ");
            return at == std::string::npos ? "" : " " + note.substr(at);
        }
    return note.empty() ? "" : " " + note;
}
void press(int n)
{
    const std::string name = title(n);
    g_ui3_slot_more = 0;
    if (trying() && g_ui3_try.n == n) {  // again, or KEEP
        g_ui3_try = {};
        g_cc_note = "Kept: " + name + ".";
        logf("ui3: saved character %d kept", n);
        return;
    }
    cc_options().part = saved_part::All;
    bool on = false;
    int first = 0;  // the one that is tried on now
    if (cc_saved_ready() && sharing::beforeLoad()) {
        CcSnap before;
        if (trying()) {
            first = g_ui3_try.n;
            before = std::move(g_cc_undo.back());
            g_cc_undo.pop_back();
        }
        g_cc_undo_key = 0;  // (cc_slot_load makes its step with key -1 at this g_now: that tells a load from a refusal)
        cc_load_part(n);
        on = g_cc_undo_key == -1 && g_cc_undo_at == g_now && !g_cc_undo.empty();
        if (on) {
            if (first)
                g_cc_undo.back() = std::move(before);  // one step back is before both
            g_cc_undo.back().what = name;
            g_ui3_try = {n, g_cc_who, g_cc_undo.size(), name, P_WHO};
            g_cc_note = "Trying on " + name + ". KEEP (or Enter / A again) keeps it, Esc / B goes back." + worth_saying(g_cc_note);
        } else if (first)
            g_cc_undo.push_back(std::move(before));  // that one stays tried on
    }
    if (on)
        logf("ui3: saved character %d tried on%s", n, first ? (" in place of " + std::to_string(first) + ", one step back is before both").c_str() : "");
    else {
        g_cc_slots_at = -1e9;  // its file can be gone: the places are read again at once
        logf("ui3: saved character %d not put on, nothing was changed - %s", n, g_cc_note.c_str());
    }
}
// F5 opens. What was tried on when it closed is the look by now: Esc / B would take it off instead of closing F5.
void new_visit()
{
    if (g_cfg.look_click && trying()) {
        logf("ui3: saved character %d stays on - F5 was closed while it was tried on", g_ui3_try.n);
        g_ui3_try = {};
    }
}
}
