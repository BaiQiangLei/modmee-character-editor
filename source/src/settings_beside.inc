// settings_beside (0.42.5): modmee.ini is looked at and read by the file lane. The game's thread works with the text it got
// last and with what was chosen since (ini_waits), so neither a slow disk nor a program that holds the file stops the game.
// Up to 0.42.4 the game's thread asked for the file once a second, and a setting switched in F5 read it on the spot: 25 ms
// for every try while somebody held it, up to seven of them (open_held).
#include "core/settings_text.hpp"
struct IniLook {
    FILETIME had{}, time{};         // the time of the text the game has; the one of this text
    std::string text;
    uint64_t nr = 0;                // the lane works in the order the jobs were given: the text of the later one counts
    bool newer = false;
    std::atomic<bool> done{false};  // set last
};
std::shared_ptr<IniLook> g_ini_look;    // on its way
std::string g_ini_text;                 // modmee.ini as it was read last, or written by Modmee
FILETIME g_ini_time{};                  // its time then (g_cfg_time: the one of the text the settings were made from)
uint64_t g_ini_nr = 0, g_ini_jobs = 0;
bool g_ini_known = false;
double g_ini_looked = -10;
FILE* open_held(const std::filesystem::path& path);
bool ini_writing();  // a write of ours is on its way
// One line of it, as fgets gives it.
bool ini_line(const std::string& text, size_t& at, char* line, size_t room)
{
    if (at >= text.size())
        return false;
    const size_t n = std::min(std::min(text.find('\n', at), text.size() - 1) - at + 1, room - 1);
    memcpy(line, text.data() + at, n);
    line[n] = 0;
    at += n;
    return true;
}
bool ini_all(FILE* f, std::string& text)  // closes it
{
    char b[8192];
    text.clear();
    for (size_t n; (n = fread(b, 1, sizeof b, f)) > 0;)
        text.append(b, n);
    const bool all = !ferror(f);
    fclose(f);
    modmee::settings_text(text);
    return all;
}
// Its time. A file that is not there is written with the defaults. False: it cannot be asked now, and it may well be there.
bool ini_when(const std::filesystem::path& path, FILETIME& time)
{
    WIN32_FILE_ATTRIBUTE_DATA fa{};
    if (!GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &fa)) {
        const DWORD e = GetLastError();
        if (e != ERROR_FILE_NOT_FOUND && e != ERROR_PATH_NOT_FOUND)
            return false;  // it is there and only not readable now: never the defaults over the player's settings
        if (FILE* f = _wfopen(path.c_str(), L"wb")) {
            fputs(DEFAULT_INI, f);
            fclose(f);
        }
        if (!GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &fa))
            return false;
    }
    time = fa.ftLastWriteTime;
    return true;
}
void ini_look()  // once a second
{
    g_ini_looked = g_now;
    auto look = std::make_shared<IniLook>();
    look->had = g_ini_time;
    look->nr = ++g_ini_jobs;
    const auto work = [look, path = g_dir / MM_BASE L".ini"] {
        struct Done {
            IniLook& l;
            ~Done() { l.done.store(true, std::memory_order_release); }
        } over{*look};
        if (!ini_when(path, look->time) || CompareFileTime(&look->time, &look->had) == 0)
            return;
        if (FILE* f = _wfopen(path.c_str(), L"rb"))  // (held by another program: again in a second)
            look->newer = ini_all(f, look->text);
    };
    g_ini_look = look;
    if (!g_disk.give(work))
        work();
}
bool ini_look_back() { return g_ini_look && g_ini_look->done.load(std::memory_order_acquire); }
// What the settings are made from now. force: also when it is the same as last time. False: nothing new, or not readable now.
bool ini_text(bool force, std::string& text)
{
    const auto look = ini_look_back() ? std::exchange(g_ini_look, nullptr) : nullptr;  // (taken with the switch off as well)
    if (g_cfg.settings_beside && g_cfg.ini_once && g_ini_known) {
        if (look && look->newer && look->nr > g_ini_nr)
            g_ini_text = std::move(look->text), g_ini_time = look->time, g_ini_nr = look->nr;
        if (!force && !g_ini_look && !ini_writing() && !(g_now - g_ini_looked < 1.0))
            ini_look();
        if (!force && CompareFileTime(&g_ini_time, &g_cfg_time) == 0)
            return false;
        g_cfg_time = g_ini_time;
        text = g_ini_text;
        return true;
    }
    const auto path = g_dir / MM_BASE L".ini";
    FILETIME time{};
    if (!ini_when(path, time) || (!force && CompareFileTime(&time, &g_cfg_time) == 0))
        return false;
    FILE* f = force ? open_held(path) : _wfopen(path.c_str(), L"rb");
    if (!f)
        return false;  // held by another program: read in the next second (its time is noted only once it was read)
    g_cfg_time = time;
    g_ini_known = ini_all(f, text);
    g_ini_text = text, g_ini_time = time, g_ini_nr = ++g_ini_jobs;
    return true;
}
