// A saved look of somebody who is not on the list of people (0.42.5, #51, street_looks). "The nearest person" puts on
// anybody the adult check allows, also people whose name Modmee does not know. A saved character kept only "look ?" of
// them: F5 called it "?", and choosing it never brought them back. Now the place also keeps their model and which read of
// that model it was, and a copy of the read stays in modmee_people, because the next person of the same model takes the
// place of the record there. Loading asks for them by model, the way the look comes back after a restart. The record
// passes the same adult check as every record (person_load), at the save and at the load.
struct StreetLook {
    uint64_t model = 0;
    uint32_t read = 0;  // street_read() of the record; 0: not told (a place of 0.42.4 or older)
};
uint64_t lc_model();          // (below) the model of the look worn now
std::string g_street_lost;    // why the last save could not keep the person ("" when it did); the note of the save says it
const char* const STREET_AGAIN = " Stand beside them, choose The nearest person and save again.";
std::filesystem::path street_file(const StreetLook& s)
{
    wchar_t b[64];
    swprintf(b, 64, L"modmee_street_%016llx_%08x.txt", (unsigned long long)s.model, s.read);
    return g_dir / L"modmee_people" / b;
}
// A record is copied to a stage and renamed: half a file never takes its place. Up to 0.42.6 a game that ended inside the copy
// left half a record under its name, and as there was a file, it was never copied again.
bool street_put(const std::filesystem::path& from, const std::filesystem::path& to, std::error_code& ec)
{
    auto stage = to;
    stage += L".pending";
    std::filesystem::copy_file(from, stage, std::filesystem::copy_options::overwrite_existing, ec);
    if (!ec)
        std::filesystem::rename(stage, to, ec);
    std::error_code gone;
    if (ec)
        std::filesystem::remove(stage, gone);
    return !ec;
}
// Nobody's name is known: the words of the row they were taken with, and four signs that tell two of them apart.
std::string street_name(const StreetLook& s)
{
    const uint32_t id = s.read ? s.read : static_cast<uint32_t>(s.model);
    char b[8];
    snprintf(b, sizeof b, " %04X", id & 0xFFFFu);
    return std::string("Nearest person") + (id ? b : "");
}
// One line of a saved place. "lookmodel <model> <read>" comes first since 0.42.5; an older place tells the model only when
// the person's clothes came along ("full_look <model>").
void street_line(const char* line, StreetLook& s)
{
    unsigned long long m = 0;
    unsigned read = 0;
    if (sscanf(line, "lookmodel %16llx %8x", &m, &read) == 2)
        s = {m, read};
    else if (!s.model && sscanf(line, "full_look %16llx", &m) == 1)
        s.model = m;
}
// Is this record the read the look worn now came from? Two people of one model differ in the head.
bool street_worn(const PersonRead& r)
{
    for (const auto& i : cc_other() ? g_ol.items : g_src_items)
        if (story_body::model_slot(i.h) == story_body::head)
            return std::find(r.items.begin(), r.items.end(), i) != r.items.end();
    return true;
}
void street_write(FILE* f)  // cc_save_to, into a saved place only
{
    g_street_lost.clear();
    group_write(f);  // the people chosen from groups (#51)
    if (!g_cfg.street_looks || cc_look_name() != "?")
        return;
    StreetLook s{cc_look_coming() ? cc_look_coming() : lc_model(), 0};
    PersonRead r;
    std::string why;
    if (!person_load(s.model, r, &why))
        g_street_lost = why.empty() ? std::string("Modmee has no record of them any more.") + STREET_AGAIN : why + ".";
    else if (!street_worn(r))
        g_street_lost = std::string("somebody else who looks alike was read since.") + STREET_AGAIN;
    else {
        s.read = street_read(r);
        std::error_code ec;
        PersonRead kept;
        if (!person_load(s.model, kept, nullptr, s.read))  // there is no copy yet, or half a one
            street_put(person_file(s.model), street_file(s), ec);
        if (ec)
            logf("street look: no copy of the record of model %016llx (%s) - it holds until somebody of that model is read again",
                 (unsigned long long)s.model, ec.message().c_str());
    }
    if (s.model)
        fprintf(f, "lookmodel %016llx %08x\n", (unsigned long long)s.model, s.read);
    logf("street look: the place keeps model %016llx, read %08x%s%s", (unsigned long long)s.model, s.read, g_street_lost.empty() ? "" : " - not the person: ",
         g_street_lost.c_str());
}
void street_note()  // after a save: what could not be kept
{
    if (!g_street_lost.empty())
        g_cc_note += " The person could not be kept: " + g_street_lost;
}
// They are asked for by model; the record that stands for that model now is theirs (the one who asks has seen to that).
void street_ask(const StreetLook& s, uint64_t head)  // head: the person their head comes from (Lucia only)
{
    const std::string name = street_name(s);
    cc_head_pick_end();
    cc_pick_hold();
    g_cc_note = "Taking the saved look of " + name + "...";
    if (cc_other()) {
        ol_ask(2, s.model, name);
        return;
    }
    cc_look_after_original();
    g_bc_head_next = head;
    g_bc_street = s.model;
    g_bc_want.store(BC_STREET);
}
// A place that says "look ?" is loaded. false: not such a place, or street_looks=0 (the words of 0.42.4)
bool street_load(const std::vector<std::string>& lines, const std::string& look)
{
    if (!g_cfg.street_looks || look != "?" || (cc_other() && g_cc_who != PERSCHAR_JASON))
        return false;
    StreetLook s;
    for (const auto& l : lines)
        street_line(l.c_str(), s);
    if (!s.model) {
        g_cc_note = std::string("Loaded without the person: this place does not say who it was.") + STREET_AGAIN;
        logf("street look: the place names no model");
        return true;
    }
    PersonRead r;
    const bool kept = person_load(s.model, r) && (!s.read || street_read(r) == s.read);
    if (kept && s.read && lc_model() == s.model && street_worn(r))
        return true;  // worn already (and not somebody else of that model)
    std::error_code ec;
    const bool put = !kept && s.read && std::filesystem::exists(street_file(s), ec) &&  // somebody else of that model was read since
                     street_put(street_file(s), person_file(s.model), ec);
    std::string why;
    if (!person_load(s.model, r, &why)) {
        if (put)
            DeleteFileW(person_file(s.model).c_str());  // (refused: it does not stay, as with a record that came with a file)
        g_cc_note = "Loaded without the person: " + (why.empty() ? std::string("this PC has no record of them.") + STREET_AGAIN : why + ".");
        logf("street look: model %016llx is not put on - %s", (unsigned long long)s.model, why.empty() ? "no record" : why.c_str());
        return true;
    }
    if (model_id_of(s.model) == INVALID_MODEL_ID) {
        g_cc_note = "Loaded without the person: this game does not know them.";
        logf("street look: model %016llx is not in this game", (unsigned long long)s.model);
        return true;
    }
    const std::string name = street_name(s);
    logf("street look: %s, model %016llx, read %08x (asked for %08x)", name.c_str(), (unsigned long long)s.model, street_read(r), s.read);
    street_ask(s, 0);
    return true;
}
