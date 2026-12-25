// save_worker: the character's own file is written beside the game (0.42.3). The lines are taken on the script thread, as
// the character is at that moment. The disk's part (a stage is written, read back and renamed once the disk has confirmed
// it) took 6 to 30 ms of a picture and runs on the file lane now (core/file_lane.hpp). One save is on its way at a time.
// Whoever reads or writes that file itself waits for it (cc_save_settle): another character, the last save of a session.
// saves_beside (0.42.5): nobody waits while you play. A save given while one is on its way lines up behind it (the lane
// writes them in the order they were given), and a character who comes back before their file is written is read from the
// lines on their way. 0: as 0.42.4, the game waits for the one before (13 ms at a closing in the runs of 23 December).
struct CcSaving {
    std::filesystem::path file;
    uint32_t who=0;
    std::string text;
    modmee::Document whole;  // the same lines: kept for the retry when the disk refuses them
    CcPlaced placed=CcPlaced::Unwritten;
    std::atomic<bool> done{false};  // set last
};
std::shared_ptr<CcSaving> g_cc_saving;                // the one that is written now
std::deque<std::shared_ptr<CcSaving>> g_cc_lined_up;  // given after it, oldest first
bool cc_saving_of(uint32_t who)
{
    const auto theirs=[&](const std::shared_ptr<CcSaving>& s) { return s && (s->who==PERSCHAR_JASON)==(who==PERSCHAR_JASON); };
    return theirs(g_cc_saving) || std::any_of(g_cc_lined_up.begin(),g_cc_lined_up.end(),theirs);
}
// The newest save on its way for that file.
std::shared_ptr<CcSaving> cc_saving_file(const std::filesystem::path& file)
{
    for (auto s=g_cc_lined_up.rbegin(); s!=g_cc_lined_up.rend(); ++s)
        if ((*s)->file==file) return *s;
    return g_cc_saving && g_cc_saving->file==file ? g_cc_saving : nullptr;
}
// The lines cc_save_to writes, as text. All the parts of a character print into a FILE*, and the C library here has none
// that writes to memory: they print into the null device through a buffer of ours that is larger than any character, so
// the text stays in it. Whether all of it is there is checked (first and last line). False: it goes the old way.
// slot: the lines of a saved character, which also names the person it sits on.
bool cc_save_lines(std::string& text, bool slot=false)
{
    static std::vector<char> room(1024*1024);
    FILE* f=_wfopen(std::filesystem::path(L"NUL").c_str(),L"wb");
    if (!f) return false;
    std::fill(room.begin(),room.end(),'\0');
    bool ok=setvbuf(f,room.data(),_IOFBF,room.size())==0;
    if (ok) {
        cc_save_text=f;
        ok=cc_save_to(cc_char_file(),slot);
        cc_save_text=nullptr;
    }
    if (ok && !ferror(f)) text.assign(room.data(),strnlen(room.data(),room.size()));
    fclose(f);
    return text.size()<room.size()/2 && text.starts_with(modmee::Document::header) &&
        text.ends_with(std::string("\n")+modmee::Document::trailer+"\n");
}
// The disk's part of a save, on the lane (save_worker=0: where it is asked for, with one try).
void cc_save_write(CcSaving& s, int tries)
{
    struct Done {
        CcSaving& s;
        ~Done() { s.done.store(true,std::memory_order_release); }
    } over{s};
    if (!s.whole.parse(s.text,WD_N)) return;
    auto tmp=s.file;
    tmp+=".pending";
    if (FILE* f=_wfopen(tmp.c_str(),L"wb")) {
        fwrite(s.text.data(),1,s.text.size(),f);
        modmee::Document staged;
        s.placed=cc_save_place(f,tmp,s.file,MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,staged,tries);
    }
}
bool cc_save_give(std::shared_ptr<CcSaving> s)
{
    if (!g_cfg.save_worker || !g_disk.give([s] { cc_save_write(*s,6); })) return false;
    if (g_cc_saving) g_cc_lined_up.push_back(std::move(s));
    else g_cc_saving=std::move(s);
    return true;
}
bool cc_save_beside()
{
    if (!g_cfg.save_worker) return false;
    auto s=std::make_shared<CcSaving>();
    if (!cc_save_lines(s->text)) return false;
    s->file=cc_char_file();
    s->who=g_cc_who;
    return cc_save_give(std::move(s));
}
// The disk refused the last lines of a character who is not played any more (0.42.7). Up to 0.42.6 they waited in memory until
// that character came back, and a game closed before that had lost them without a word: nothing of Modmee runs then as a
// rule, so nothing can wait for the end. Now it is said and cc_save_left gives them to the disk again.
std::filesystem::path g_cc_left_said;  // the file it was said of, until it is saved
double g_cc_left_at=0;                 // the next try
constexpr auto CC_LEFT_NOTE="The other character's last changes are not saved yet. Modmee keeps trying.";
void cc_left_refused(const std::filesystem::path& file)
{
    const bool first=g_cc_left_said!=file;
    g_cc_left_at=g_now+(first ? 1.0 : 5.0);  // (held for a moment as a rule: soon once, then as often as cc_save tries)
    if (first || g_cc_note.empty()) g_cc_note=CC_LEFT_NOTE;
    if (first) logf("creator: the last changes of a character who is not played now could not be saved (%ls) - tried again until it works",file.filename().c_str());
    g_cc_left_said=file;
}
// A save that is over: the file is new for everybody who reads it, or the lines wait and are tried again.
void cc_save_over(const std::shared_ptr<CcSaving>& s)
{
    if (s->placed==CcPlaced::Yes) {
        cc_pending_files.erase(s->file);
        ++g_character_revision[s->who==PERSCHAR_JASON ? 1 : 0];
        return;
    }
    if (cc_saving_file(s->file)) return;  // newer lines of the same character are on their way: they decide
    const bool kept=!s->whole.lines.empty();
    if (kept) cc_pending_files[s->file]=std::move(s->whole);
    if (s->file!=cc_char_file()) {  // another character came meanwhile: cc_load finds the lines too when this one is back
        if (kept) cc_left_refused(s->file);
        return;
    }
    g_cc_dirty=true;
    g_cc_save_at=g_now+5.0;
    g_cc_note="Character save failed. Retrying in five seconds.";
    logf("creator: %s",g_cc_note.c_str());
}
void cc_save_take()
{
    while (g_cc_saving && g_cc_saving->done.load(std::memory_order_acquire)) {
        const auto s=std::exchange(g_cc_saving,nullptr);
        if (!g_cc_lined_up.empty()) {
            g_cc_saving=std::move(g_cc_lined_up.front());
            g_cc_lined_up.pop_front();
        }
        cc_save_over(s);
    }
}
// In every tick, after cc_save: the one you play goes first and has g_cc_dirty for its own refused lines. The others' go in the
// line of all saves, so a character who comes back while theirs are on their way finds them there (cc_load).
void cc_save_left()
{
    if (!g_cc_left_said.empty() && !g_cc_saving && !cc_pending_files.count(g_cc_left_said)) {
        logf("creator: those last changes are saved now (%ls)",g_cc_left_said.filename().c_str());
        g_cc_left_said.clear();
        if (g_cc_note==CC_LEFT_NOTE) g_cc_note.clear();
    }
    if (cc_pending_files.empty() || g_cc_saving || g_now<g_cc_left_at) return;
    const auto left=std::find_if(cc_pending_files.begin(),cc_pending_files.end(),[](const auto& p) { return p.first!=cc_char_file(); });
    if (left==cc_pending_files.end()) return;
    auto s=std::make_shared<CcSaving>();
    s->file=left->first;
    s->who=g_cc_who==PERSCHAR_JASON ? PERSCHAR_LUCIA : PERSCHAR_JASON;  // (there are two, and this file is not of the one played)
    s->text=modmee::Document::header;
    for (const auto* rows:{&left->second.comments,&left->second.lines})
        for (const auto& row:*rows) (s->text+='\n')+=row;
    ((s->text+='\n')+=modmee::Document::trailer)+='\n';
    if (cc_save_give(s)) return;
    cc_save_write(*s,1);
    cc_save_over(s);
}
void cc_save_settle(const std::filesystem::path* file=nullptr)
{
    if (!g_cc_saving || (file && !cc_saving_file(*file))) return;
    g_disk.wait();
    cc_save_take();
}
// A character comes back while their file is still being written: the lines on their way are what the file will say.
// cc_load_from finds them in cc_pending_files. False: nothing is on its way, or it is waited for as before.
bool cc_save_lend(const std::filesystem::path& file)
{
    const auto s=g_cfg.saves_beside ? cc_saving_file(file) : nullptr;
    modmee::Document lines;
    if (!s || !lines.parse(s->text,WD_N)) return false;
    cc_pending_files[file]=std::move(lines);
    return true;
}
