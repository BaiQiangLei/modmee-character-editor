// slots_beside (0.42.7): a saved character is written beside the game. "Save current character", Replace and Rename wrote on
// the game's own thread until 0.42.6: a file is written, read back and moved onto its place, then its recovery copy the same
// way (four to eight answers of the disk). A disk that had to wake up held the game that long, and a disk that refused lost
// the save. Now the lines are taken at the press and the file lane (core/file_lane.hpp) does the rest, in the order of the
// presses. The place in modmee_saved holds either the old file or the new one, whole: the new one is written beside it, on
// the disk and read back before it takes the place, and the old one is in modmee_saved\recovery before that. What the disk
// refuses is kept and tried again until the game ends. The files say the same as before, byte for byte.
// 0: as 0.42.6 (cc_slot_new, cc_slot_replace and ix_rename go on by themselves). tests/slots_beside.py
namespace slotsave {
using Path = std::filesystem::path;
enum class What { New, Replace, Rename };
enum class Got {
    Disk,     // the disk refused: kept, and tried again
    Saved,
    NoCopy,   // saved, but its recovery copy is missing
    Full,     // all 40 places are taken
    Damaged,  // the file in the place is not whole: it is not touched
    Gone,     // there is no such place any more
    First,    // the save it belongs to is not on the disk
    NotWhole, // nobody could load what would stand in the file, so it is not written
};
struct Job {
    What what = What::New;
    uint32_t who = 0;
    int want = 0;  // the place asked for (New: 0 = the first free one)
    Path home;
    std::string text, name;      // the lines of the character at the press; the name it gets
    std::shared_ptr<Job> first;  // it means the place this one gets, which was still on its way at the press
    // the script thread's:
    double from = 0;
    int shown = 0;     // the place F5 shows it in meanwhile, 0 none
    size_t undo = 0;   // so many steps of Undo at the press
    std::string lost;  // what could not be kept of somebody who is not on the list of people
    bool again = false;  // tried again: the player was told
    // the lane's answer (done is set last):
    Got got = Got::Disk;
    int at = 0;
    std::string bytes;  // what the file says now
    const char* step = "";
    std::string bad;    // NotWhole: the line of it that nobody can read
    DWORD error = 0;
    bool aside = false;  // Replace: the one before is in modmee_saved\removed
    int ms = 0;
    std::atomic<bool> done{false};
};
using JobPtr = std::shared_ptr<Job>;

// ---- on the lane: files and the job, nothing of the mod
constexpr int TRIES = 50;  // 20 ms each: so long another program may hold a file before the save is put off
void pause() { std::this_thread::sleep_for(std::chrono::milliseconds(20)); }
Path place(const Job& j, int n) { return j.home / sharing::slot(j.who, n).filename(); }
// A saved character's lines with a name, as Rename has written them since 0.27. "": the lines are not whole.
std::string named(const std::string& text, const std::string& name)
{
    modmee::Document d;
    if (!d.parse(text, WD_N))
        return {};
    for (const auto& note : d.comments)
        if (ix::saved_name(note).empty())
            d.lines.push_back(note);
    auto bytes = ix_file_bytes("name " + name, d.lines);
    return d.parse(bytes, WD_N) ? bytes : std::string();
}
// What goes into a place is read as a saved character first, as until 0.42.6 (0.42.7 did not: "Saved as Look 3" stood in F5, and the
// next load would have said that the character is incomplete). Nothing on the disk is touched before this. No way to such a line is known.
bool whole(Job& j)
{
    modmee::Document d;
    if (d.parse(j.bytes, WD_N))
        return true;
    j.got = Got::NotWhole;
    j.step = "";
    j.bad = "it is not complete";
    const auto& all = j.bytes.empty() ? j.text : j.bytes;
    int n = 1;
    for (size_t at = 0; at < all.size(); ++n) {
        const auto row = all.substr(at, all.find('\n', at) - at);
        if (row.size() > 2397 || !modmee::Document::wardrobe(row, WD_N)) {
            j.bad = "line " + std::to_string(n) + ", \"" + row.substr(0, std::min<size_t>(row.find(' '), 16)) + "\", " + std::to_string(row.size()) + " letters";
            break;
        }
        at += row.size() + 1;
    }
    return false;
}
std::string name_in(const modmee::Document& d)
{
    for (const auto& note : d.comments)
        if (auto name = ix::saved_name(ix::trim(note)); !name.empty())
            return name;
    return {};
}
bool there(const Path& file)
{
    std::error_code ec;
    return std::filesystem::exists(file, ec) || ec;  // (what cannot be asked about is no free place)
}
bool held(DWORD e) { return e == ERROR_SHARING_VIOLATION || e == ERROR_LOCK_VIOLATION || e == ERROR_ACCESS_DENIED; }
bool read_whole(const Path& file, std::string& bytes)
{
    for (int left = TRIES; !sharing::read(file, bytes, modmee::Document::max_bytes); --left) {
        std::error_code ec;
        const bool empty = std::filesystem::file_size(file, ec) == 0;
        if (empty || ec || left <= 0)
            return empty && !ec;
        pause();  // another program holds it
    }
    return true;
}
// The bytes in a file of their own beside the place: on the disk, and read back from there. "": the disk did not take them.
Path stage(const Path& to, const std::string& bytes)
{
    for (int round = 0; round < 2; ++round) {
        for (int i = 0; i < 16; ++i) {
            auto tmp = to;
            tmp += "." + std::to_string(i) + ".pending";
            FILE* f = _wfopen(tmp.c_str(), L"wbx");
            if (!f) {
                if (errno == EEXIST)
                    continue;  // another save's, or one that never finished
                return {};
            }
            // _commit: without it a power cut after the move can leave a file of the right length full of zeros
            const bool ok = fwrite(bytes.data(), 1, bytes.size(), f) == bytes.size() && !fflush(f) && !ferror(f) && !_commit(_fileno(f));
            const DWORD why = GetLastError();
            if (!fclose(f) && ok && sharing::identical(tmp, bytes))
                return tmp;
            DeleteFileW(tmp.c_str());
            SetLastError(why);
            return {};
        }
        const auto now = std::filesystem::file_time_type::clock::now();  // (as in cc_save_to: those nobody wrote for two minutes go)
        for (int i = 0; i < 16; ++i) {
            auto old = to;
            old += "." + std::to_string(i) + ".pending";
            std::error_code ec;
            const auto at = std::filesystem::last_write_time(old, ec);
            if (!ec && (now - at > std::chrono::minutes(2) || at - now > std::chrono::minutes(2)))
                std::filesystem::remove(old, ec);
        }
    }
    return {};
}
enum class Put { Done, Taken, Refused, Broken };
// over: the file in the place gives way. It does so in one step of the disk, so the place is never empty or half written.
Put put(const Path& to, const std::string& bytes, bool over)
{
    const auto tmp = stage(to, bytes);
    if (tmp.empty())
        return Put::Refused;
    for (int left = TRIES; !MoveFileExW(tmp.c_str(), to.c_str(), (over ? MOVEFILE_REPLACE_EXISTING : 0) | MOVEFILE_WRITE_THROUGH); --left) {
        const DWORD why = GetLastError();
        const bool taken = !over && there(to);
        if (!taken && left > 0 && held(why)) {
            pause();
            continue;
        }
        DeleteFileW(tmp.c_str());
        SetLastError(why);
        return taken ? Put::Taken : Put::Refused;
    }
    std::string got;
    return !read_whole(to, got) || got == bytes ? Put::Done : Put::Broken;  // (held by another program: it was read back before the move)
}
// The recovery copy of a file, under a name made of its bytes (sharing::keep on the script thread does the same).
bool recovery(const Job& j, const std::string& bytes)
{
    if (j.who != PERSCHAR_LUCIA && j.who != PERSCHAR_JASON)
        return false;
    const auto file = j.home / L"recovery" / (sharing::target(j.who) + "-" + sharing::hex(sharing::digest(bytes)) + ".slot");
    std::error_code ec;
    std::filesystem::create_directories(file.parent_path(), ec);
    return sharing::identical(file, bytes) || put(file, bytes, false) == Put::Done;
}
// Replace: the look that gives way goes to modmee_saved\removed, as Remove does it.
bool aside(const Job& j, const std::string& old, const Path& file)
{
    std::error_code ec;
    std::filesystem::create_directories(j.home / L"removed", ec);
    SYSTEMTIME t{};
    GetLocalTime(&t);
    char stamp[48];
    snprintf(stamp, sizeof stamp, "%04u%02u%02u-%02u%02u%02u-replaced-", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    for (int i = 1; i < 10; ++i) {  // (two in one second: neither is written over)
        const auto to = j.home / L"removed" / (stamp + (i > 1 ? std::to_string(i) + "-" : std::string()) + file.filename().string());
        if (const auto r = put(to, old, false); r != Put::Taken)
            return r == Put::Done;
    }
    return false;
}
void refused(Job& j, const char* step)
{
    j.error = GetLastError();
    j.step = step;
}
void write_new(Job& j)
{
    j.bytes = j.name.empty() ? j.text : named(j.text, j.name);
    if (!whole(j))
        return;
    std::error_code ec;
    std::filesystem::create_directories(j.home, ec);
    for (int i = 0; i <= 40; ++i) {
        const int n = i ? i : j.want;  // the place F5 shows already, then the first free one
        if (n < 1 || n > 40)
            continue;
        const bool used = std::filesystem::exists(place(j, n), ec);
        if (ec)
            return refused(j, "looking for a free place");
        if (used)
            continue;
        switch (put(place(j, n), j.bytes, false)) {
        case Put::Taken:
            continue;
        case Put::Refused:
            return refused(j, "the new file");
        case Put::Broken:
            refused(j, "the new file read back");
            DeleteFileW(place(j, n).c_str());
            return;
        case Put::Done:
            j.at = n;
            j.got = recovery(j, j.bytes) ? Got::Saved : Got::NoCopy;
            return;
        }
    }
    j.got = Got::Full;
}
void write_over(Job& j)
{
    j.at = j.want;
    const auto file = place(j, j.want);
    if (!there(file)) {
        if (j.what == What::Replace)
            return write_new(j);
        j.got = Got::Gone;
        return;
    }
    std::string old;
    modmee::Document before;
    if (!read_whole(file, old))
        return refused(j, "reading the one there");
    if (!before.parse(old, WD_N)) {
        j.got = Got::Damaged;
        return;
    }
    const auto name = j.name.empty() ? name_in(before) : j.name;  // Replace: the place keeps its name
    const auto& text = j.what == What::Replace ? j.text : old;
    j.bytes = name.empty() ? text : named(text, name);
    if (!whole(j))
        return;
    if (!recovery(j, old))
        return refused(j, "the recovery copy of the one there");
    if (j.what == What::Replace && !j.aside && !(j.aside = aside(j, old, file)))
        return refused(j, "the copy in modmee_saved\\removed");
    switch (put(file, j.bytes, true)) {
    case Put::Done:
        j.got = recovery(j, j.bytes) ? Got::Saved : Got::NoCopy;
        return;
    case Put::Broken:
        refused(j, "the new file read back");
        put(file, old, true);
        return;
    default:
        return refused(j, "the new file in its place");
    }
}
void work(Job& j)
{
    j.got = Got::Disk;
    j.error = 0;
    if (j.first) {  // (it ran before this one: one lane, in the order of the presses)
        if (j.first->got != Got::Saved && j.first->got != Got::NoCopy) {
            j.got = Got::First;
            return;
        }
        j.want = j.first->at;
    }
    if (j.what == What::New)
        write_new(j);
    else
        write_over(j);
}

// ---- on the script thread
std::deque<JobPtr> going;   // on their way, in the order of the presses
std::vector<JobPtr> kept;   // refused by the disk
double kept_at = 0;         // when they are tried again
constexpr double KEPT_EVERY = 5.0;
bool ending = false;        // the mod goes: nothing starts any more
struct { int n = 0; uint32_t who = 0; double until = 0; } to_name;  // its naming box opens as soon as its row is there
const char* const ALL_TAKEN = "All 40 places are taken: remove one first (select it, press Delete).";
const char* const NOT_WHOLE = "Save failed. This look could not be read back, so nothing was written. Please send us modmee.log.";
const char* const TRIED = " Modmee keeps it and tries again every 5 seconds until the game ends.";
uint32_t who() { return g_cc_who ? g_cc_who : PERSCHAR_LUCIA; }
bool known() { return g_cfg.pages_beside && !g_cc_slots_look.reading(g_cc_who); }  // the list in F5 is this character's
bool over(const Job& j) { return j.got == Got::Saved || j.got == Got::NoCopy; }
std::string called(int n) { return (cc_ui3_on() && g_cc.page == P_WHO ? "Look " : "Character ") + std::to_string(n); }
std::vector<CcSlot>::iterator row(std::vector<CcSlot>& list, int n)
{
    return std::find_if(list.begin(), list.end(), [n](const CcSlot& s) { return s.n == n; });
}
void show(std::vector<CcSlot>& list, const Job& j)
{
    auto at = row(list, j.shown);
    if (j.what == What::Rename) {
        if (at != list.end())
            at->custom = j.name;
        return;
    }
    CcSlot s = cc_slot_of({j.shown, j.text});
    if (at != list.end()) {
        if (j.what == What::Replace)
            s.custom = at->custom;
        *at = std::move(s);
    } else
        list.insert(std::find_if(list.begin(), list.end(), [&](const CcSlot& x) { return x.n > j.shown; }), std::move(s));
}
// What is on its way, on top of what the files say (cc_slots_take).
void lay(std::vector<CcSlot>& list)
{
    for (const auto& j : going)
        if (j->shown && !j->again && j->who == who())
            show(list, *j);
}
bool busy(int n)
{
    return std::any_of(going.begin(), going.end(), [n](const JobPtr& j) { return j->who == who() && j->shown == n; });
}
// For everything that reads or moves the file of a place itself. True: it is on its way, and F5 says so.
bool wait_for(int n)
{
    if (!busy(n))
        return false;
    g_cc_note = called(n) + " is still being saved. Try again in a moment.";
    return true;
}
bool lane(const JobPtr& j)
{
    return g_disk.give([j] {
        struct Done {
            Job& j;
            std::chrono::steady_clock::time_point from = std::chrono::steady_clock::now();
            ~Done()
            {
                j.ms = static_cast<int>(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - from).count());
                j.done.store(true, std::memory_order_release);
            }
        } last{*j};
        work(*j);
    });
}
JobPtr job(What what, int want)
{
    if (!g_cfg.slots_beside)
        return nullptr;
    auto j = std::make_shared<Job>();
    j->what = what;
    j->who = who();
    j->want = want;
    j->home = sharing::home();
    j->from = g_now;
    j->undo = g_cc_undo.size();
    if (what != What::New && j->who != PERSCHAR_LUCIA && j->who != PERSCHAR_JASON)
        return nullptr;  // (nobody else has recovery copies: refused by the old way)
    if (what != What::Rename) {
        if (!cc_save_lines(j->text, true))
            return nullptr;
        j->lost = g_street_lost;
    }
    if (what != What::New)
        for (const auto& g : going)  // a place F5 shows before its file is there
            if (g->who == j->who && g->shown == want && g->what == What::New)
                j->first = g;
    return j;
}
bool send(const JobPtr& j)
{
    // the same once more, or something newer for that place: the one that is kept is not written any more
    const auto old = [&](const JobPtr& k) {
        return k->who == j->who && k->what == j->what && (j->what == What::New ? k->text == j->text : k->want == j->want);
    };
    if (j->what == What::New)
        for (const auto& k : kept)
            if (old(k))
                j->name = k->name;
    if (!lane(j))
        return false;  // no thread: the old way does it
    std::erase_if(kept, old);
    going.push_back(j);
    if (j->shown && known()) {
        show(g_cc_slots, *j);
        ++g_cc_slots_news;
    }
    return true;
}
bool make(int want)
{
    auto j = job(What::New, want);
    if (!j)
        return false;
    if (known()) {
        int n = want >= 1 && want <= 40 && row(g_cc_slots, want) == g_cc_slots.end() ? want : 1;
        while (n <= 40 && row(g_cc_slots, n) != g_cc_slots.end())
            ++n;
        if (n <= 40)
            j->shown = j->want = n;
    }
    if (!send(j))
        return false;
    g_cc_note = "Saving the character...";
    if (j->shown)
        tb_set_have(SU_TB_PORTRAIT, tb_slot_key(j->who == PERSCHAR_JASON, j->shown), 2);  // (a place used again: the old face goes)
    if (g_cc.page == P_SAVED && j->shown) {
        cc_start_name(j->shown);
        g_cc_note = "Saving. " + g_cc_note;
    }
    return true;
}
bool replace(int n)
{
    auto j = job(What::Replace, n);
    if (!j)
        return false;
    j->shown = n;
    if (!send(j))
        return false;
    g_cc_note = "Saving this look into " + called(n) + "...";
    return true;
}
bool rename(int n, const std::string& name)
{
    auto j = job(What::Rename, n);
    if (!j)
        return false;
    j->shown = n;
    j->name = name;
    if (!send(j))
        return false;
    g_focus_slot = n;
    g_cc_note = "Saving the name...";
    return true;
}
// Remove: nothing that is kept for that place comes back after it.
void removed(int n)
{
    std::erase_if(kept, [n](const JobPtr& k) { return k->what != What::New && k->who == who() && k->want == n; });
}
void say_saved(const Job& j)
{
    if (j.what == What::Rename)
        g_cc_note = "Saved as " + j.name + ". Choose Share to copy the file.";
    else if (j.what == What::Replace)
        g_cc_note = su_look_title(cc_slot_of({j.at, j.bytes}).custom, j.at) + " now holds this look" +
                    (j.aside ? " (the one before is in modmee_saved\\removed)." : ".");
    else if (g_slot_edit.n == j.at && g_slot_edit.who == g_cc_who)
        g_cc_note = "Saved. Type a name or paste with Ctrl+V. Enter saves. Esc cancels.";
    else if (cc_ui3_on())
        g_cc_note = "Saved as Look " + std::to_string(j.at) +
                    (j.at <= SU_STRIP_N ? " in Saved looks. Its MORE renames it." : ", past the 8 of Saved looks (All saved looks).");
    else
        g_cc_note = "Saved as character " + std::to_string(j.at) + ". Use Rename in Saved characters to name it.";
    if (j.got == Got::NoCopy)
        g_cc_note = j.what == What::Rename ? "Name saved. New backup failed. Previous copy kept."
                                           : called(j.at) + " saved locally. Backup failed. Check modmee_saved/recovery.";
    if (!j.lost.empty())
        g_cc_note += " The person could not be kept: " + j.lost;
}
void saved(const JobPtr& j)
{
    logf("creator: %s character %d (%ls, %zu bytes) in %d ms beside the game%s%s", j->what == What::New ? "saved as" : j->what == What::Replace ? "replaced" : "renamed",
         j->at, place(*j, j->at).filename().c_str(), j->bytes.size(), j->ms, j->got == Got::NoCopy ? ", its recovery copy failed" : "",
         j->again ? ", after the disk had refused it" : "");
    if (j->what != What::Rename)
        tb_set_have(SU_TB_PORTRAIT, tb_slot_key(j->who == PERSCHAR_JASON, j->at), 2);
    if (j->who != who())
        return;  // another character came meanwhile: their list is read when they are back
    if (j->what == What::New && j->shown && j->shown != j->at) {  // somebody else took that place meanwhile
        if (auto at = row(g_cc_slots, j->shown); at != g_cc_slots.end() && !busy(j->shown))
            g_cc_slots.erase(at);
        if (g_slot_edit.n == j->shown && g_slot_edit.who == g_cc_who)
            g_slot_edit.n = j->at;
        if (g_focus_slot == j->shown)
            g_focus_slot = j->at;
    }
    if (known() && !busy(j->at)) {
        CcSlot s = cc_slot_of({j->at, j->bytes});
        if (auto at = row(g_cc_slots, j->at); at != g_cc_slots.end())
            *at = std::move(s);
        else
            g_cc_slots.insert(std::find_if(g_cc_slots.begin(), g_cc_slots.end(), [&](const CcSlot& x) { return x.n > j->at; }), std::move(s));
    }
    if (!busy(j->at) || j->got == Got::NoCopy || !j->lost.empty())  // (else the next one for this place says it)
        say_saved(*j);
    const bool now = g_cc.open && !ending && !j->again && g_now - j->from < 1.5;
    if (j->what == What::New && now && !j->shown && g_cc.page == P_SAVED && !g_slot_edit.n)
        to_name = {j->at, j->who, g_now + 2};
    if (j->what != What::Rename && now && g_cc_undo.size() == j->undo)  // its portrait, while it is still the look that was saved
        tb_after_slot_save(j->at);
}
void failed(const JobPtr& j)
{
    const bool put_off = j->got == Got::Disk || (j->again && j->got == Got::Full);
    if (put_off && j->again)
        return;  // still not: the player knows it, and the page says it
    std::string note;
    switch (j->got) {
    case Got::Full:
        note = ALL_TAKEN;
        break;
    case Got::Damaged:
        note = j->what == What::Rename ? "Cannot rename an incomplete character." : "Replace stopped: the file of " + called(j->at) + " is incomplete. Nothing changed.";
        break;
    case Got::Gone:
        note = called(j->at) + " is gone. Its new name was not saved.";
        break;
    case Got::NotWhole:
        note = NOT_WHOLE;
        break;
    case Got::First:
        if (std::find(kept.begin(), kept.end(), j->first) == kept.end()) {  // it is never written (0.42.7 said nothing of this one then)
            note = j->first->got == Got::NotWhole ? NOT_WHOLE : ALL_TAKEN;
            break;
        }
        if (!j->text.empty())  // the save it belongs to is kept: it takes what this one brought
            j->first->text = j->text, j->first->lost = j->lost;
        if (!j->name.empty())
            j->first->name = j->name;
        return;
    default:
        note = j->what == What::New       ? "Save failed. Check modmee_saved write access and disk space."
               : j->what == What::Replace ? "Replace failed. " + called(j->at) + " is unchanged."
                                          : "Could not rename. The original file is unchanged.";
        note += TRIED;
        if (kept.empty())
            kept_at = g_now + KEPT_EVERY;
        kept.push_back(j);
    }
    if (!put_off)
        std::erase(kept, j);
    logf("creator: %s %s failed in %d ms%s%s%s%s (error %lu): %s", j->what == What::New ? "saving" : j->what == What::Replace ? "replacing" : "renaming",
         j->at ? ("character " + std::to_string(j->at)).c_str() : "a character", j->ms, *j->step ? ", the disk refused " : "", j->step,
         j->bad.empty() ? "" : ", nobody could load it: ", j->bad.c_str(), static_cast<unsigned long>(j->error), note.c_str());
    if (j->who != who())
        return;
    g_cc_note = note;
    if (j->what != What::New || !j->shown)
        return;
    if (auto at = row(g_cc_slots, j->shown); at != g_cc_slots.end())  // a failed save must not appear on the Saved page
        g_cc_slots.erase(at);
    if (g_slot_edit.n == j->shown && g_slot_edit.who == g_cc_who) {
        if (!g_slot_edit.replace)
            j->name = ix::display_name(g_slot_edit.name);  // (typed so far: it goes with the lines)
        g_slot_edit = {};
    }
}
void take()
{
    bool news = false;
    while (!going.empty() && going.front()->done.load(std::memory_order_acquire)) {
        const auto j = std::move(going.front());
        going.pop_front();
        if (over(*j)) {
            std::erase(kept, j);
            saved(j);
        } else
            failed(j);
        j->again |= j->got == Got::Disk;
        if (j->again && j->what == What::New)
            j->shown = 0;  // F5 shows it nowhere any more: by the time it is saved that place can be another look's
        j->first = nullptr;
        news = true;
    }
    if (!news)
        return;
    ++g_cc_slots_news;
    // The lists show what was laid on them. They are read again beside the game, and no tick waits for that; a look that is
    // on its way may have missed the change.
    if (known())
        g_cc_slots_look.own(g_cc_who);
    else
        g_cc_slots_look.again();
    g_pe_slots_look.again();
    sharing::seen.again();
    g_cc_slots_at = g_pe_slots_at = sharing::scanned = g_now - 10;
}
void retry()
{
    for (const auto& j : kept) {
        j->done.store(false, std::memory_order_relaxed);
        if (lane(j))
            going.push_back(j);
    }
}
void tick()
{
    take();
    if (!kept.empty() && going.empty() && g_now >= kept_at) {
        kept_at = g_now + KEPT_EVERY;
        retry();
    }
    if (to_name.n && (g_now > to_name.until || to_name.who != who() || g_cc.page != P_SAVED || g_slot_edit.n))
        to_name = {};
    if (to_name.n && row(g_cc_slots, to_name.n) != g_cc_slots.end()) {
        cc_start_name(to_name.n);
        to_name = {};
    }
}
void rows(CcView& v)
{
    for (const auto& j : kept)
        if (j->who == who())
            cc_row(v, 4, "Not saved yet: " + (!j->name.empty() ? j->name : j->what == What::New ? std::string("a character") : called(j->at)) +
                             (j->got == Got::Full ? ". All 40 places are taken: remove one, then it is saved." :
                                                    ". The disk refused it. Modmee tries again every 5 seconds."));
}
// The mod goes: what is on its way is finished, and what was refused gets one more chance.
void end()
{
    if (going.empty() && kept.empty())
        return;
    ending = true;
    g_disk.wait();
    take();
    if (kept.empty())
        return;
    retry();
    g_disk.wait();
    take();
    for (const auto& j : kept)
        logf("creator: not saved when the game ended: %s%s (the disk refused %s, error %lu)", j->at ? ("character " + std::to_string(j->at)).c_str() : "a new character",
             j->name.empty() ? "" : (" '" + j->name + "'").c_str(), j->step, static_cast<unsigned long>(j->error));
}
}  // namespace slotsave
