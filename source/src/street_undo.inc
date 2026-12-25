// Undo, Redo and Esc / B also bring back somebody who is not on the list of people (0.42.8, look_click). A step of the undo list
// kept the place of the person on that list. Of "The nearest person" it only knew that there was somebody, so the look stayed as
// it was ("Only the look stays: ..."), and a saved look that was tried on over such a person could not be taken off again. Now
// the step keeps the record of the person, and they are asked for the way a saved look asks for them (street_ask). The record
// passes the same adult check as every record: here, when it is read (person_load), and again when it is put on.
void street_keep(CcSnap& s)
{
    if (!g_cfg.look_click || s.look != -3 || s.street)
        return;
    auto r = std::make_shared<PersonRead>();
    if (person_load(lc_model(), *r) && street_worn(*r))
        s.street = std::move(r);  // (somebody else of that model was read since: the step only knows that there was somebody)
}
bool street_step(const CcSnap& s) { return g_cfg.look_click && s.look_ok && s.look == -3 && s.street; }
bool street_on(const CcSnap& s) { return lc_model() == s.street->model && street_worn(*s.street); }
bool street_undo(const CcSnap& s)
{
    if (!street_step(s))
        return false;
    if (street_on(s))
        return true;
    const StreetLook who{s.street->model, street_read(*s.street)};
    PersonRead r;
    if (!person_load(who.model, r) || street_read(r) != who.read)
        person_save(*s.street);  // somebody else of that model was read since, or nobody: their record stands for the model again
    if (!person_load(who.model, r) || street_read(r) != who.read || model_id_of(who.model) == INVALID_MODEL_ID) {
        logf("creator: undo/redo - %s cannot be asked for, model %016llx", street_name(who).c_str(), (unsigned long long)who.model);
        return false;
    }
    logf("creator: undo/redo - the look goes back to %s, model %016llx, read %08x", street_name(who).c_str(), (unsigned long long)who.model, who.read);
    street_ask(who, s.head_keep);
    return true;
}
