// pages_beside (0.42.5): F5's pages read the player's own files again and again while they are open (saved looks and
// outfits, shared characters, files to import). It was the game's own thread that did it: a disk that had to wake up or a
// virus scanner held the game that long, every few seconds. The files are read beside the game now
// (core/last_answer.hpp) and the page shows its last list until the new one is there.
double g_page_patience = 4.0;  // ms of a tick a page may wait for a list it does not have yet: a disk that is awake answers
                               // within them, and the page opens with its list as before (the Windows checks wait longer)
std::chrono::microseconds page_patience()  // less when the tick has worked already; for all lists of a tick together
{
    return std::chrono::microseconds(static_cast<int64_t>(std::clamp(g_page_patience - tick_spent(), 0.0, g_page_patience) * 1000));
}
// look(): beside the game, reads and touches nothing else. take(answer): on the script thread, puts it on the page.
// at: when the files were asked for last; whoever changes them sets it to -1e9 (the list is wanted anew now).
// wait: a list that is not there yet may take a few milliseconds of this tick (page_patience).
template <class T, class Look, class Take>
void page_look(modmee::LastAnswer<T>& list, uint64_t about, double& at, double every, Look look, Take take, bool wait = true)
{
    const bool changed = at < -1e8;
    if (!g_cfg.pages_beside) {
        if (g_now - at > every) {
            at = g_now;
            take(look());
        }
        return;
    }
    if (changed)
        list.again();
    auto got = list.take(about);
    if (!got && !list.on_its_way() && (changed || g_now - at > every || g_now < at || list.asked_about() != about)) {
        const bool wanted = changed || list.reading(about);
        at = g_now;
        if (!list.ask(about, [](auto job) { return g_folders.give(std::move(job)); }, look)) {
            got.emplace(look());  // (no thread at all: as before)
            list.own(about);
        } else if (wanted && wait)
            got = list.take(about, page_patience());
    }
    if (got)
        take(std::move(*got));
}
template <class T>
bool page_reading(const modmee::LastAnswer<T>& list, uint64_t about = 0)
{
    return g_cfg.pages_beside && list.reading(about);
}
// A small text file whole, for the lists. False: it cannot be opened.
bool page_text(const std::filesystem::path& file, std::string& text)
{
    text.clear();
    FILE* f = _wfopen(file.c_str(), L"rb");
    if (!f)
        return false;
    char part[16384];
    for (size_t n; text.size() < 4u * 1024 * 1024 && (n = fread(part, 1, sizeof part, f)) > 0;)
        text.append(part, n);
    fclose(f);
    return true;
}
// Its lines as fgets gives them (the readers of the lists were written for a FILE*).
struct PageLines {
    const std::string& text;
    size_t at = 0;
    bool next(char* line, int room)
    {
        if (at >= text.size() || room < 2)
            return false;
        const size_t most = std::min(text.size() - at, static_cast<size_t>(room - 1));
        const size_t end = text.find('\n', at);
        const size_t n = end == std::string::npos || end - at + 1 > most ? most : end - at + 1;
        memcpy(line, text.data() + at, n);
        line[n] = 0;
        at += n;
        return true;
    }
};
#ifdef MODMEE_LOCAL_GARMENTS
// FurrVI Studio's files, for the rows that depend on them (furrvi_files.hpp).
double g_furrvi_at = -1e9;
const furrvi::Files& furrvi_seen()
{
    if (!g_cfg.pages_beside)
        return furrvi::files(g_dir);
    static furrvi::Files seen;
    static modmee::LastAnswer<furrvi::Files> look;
    page_look(look, 0, g_furrvi_at, 5.0, [mod = g_dir] { return furrvi::look(mod); }, [](furrvi::Files got) { seen = std::move(got); });
    return seen;
}
#endif
