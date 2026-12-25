// last_start.inc - loader: modmee.log says how the last start of the game ended (0.42.7). Up to 0.42.6 the log of a crash looked
// like the log of a normal close: it just stopped. Nothing of the mod hears of either one: in about 590 starts of players' logs its
// own ending ran three times. So the next start says it, once and before anything else, from what the log itself holds: until when
// that start wrote, and whether F5 was open, the game was loading or the mod had not even been called yet.
// A crash and a close are told apart by one more line. When a program closes by itself, Windows tells every library in it, and
// DllMain below then writes that line. After a crash, or when the program is ended from outside, nobody is told and it is missing.
// GUESS: that the game's runner closes that way; one that always ends the hard way looks like a crash here, and the words say so.
// No thread, nothing while the game runs, no names and no folders in the lines. tests/last_start.py.
// modmee.ini last_start=0: none of it, as in 0.42.6.
namespace last_start {
constexpr long LOOK = 1024 * 1024;  // so much of the end of modmee.log is read
constexpr char BEGIN[] = "[loader] ---- loader ";
constexpr char PROMISE[] = "when the game's program closes by itself, the last line here says so";
constexpr char GOODBYE[] = "the game's program closes by itself";

// What the log tells of the start before this one. Times are seconds of the day; -1: not so, or not known.
struct Seen {
    int first = -1, last = -1;           // its first and its last line
    int f5 = -1, shut = -1, load = -1;   // F5 is open since, F5 was closed at, a loading screen is up since
    bool any = false, whole = false;     // there was one; its beginning is still in the log
    bool core = false, ended = false;    // the mod itself ran; VISE ended it the way it is meant to be
    bool refused = false;                // Modmee was off when it ended: the last word about that is a NOT STARTED line
    bool promised = false, goodbye = false;
    char version[16] = {};
};
int clock_at(const std::string& t, size_t at)  // "21:13:05.118 ..."
{
    const auto two = [&](size_t i, int most) {
        const int a = t[i] - '0', b = t[i + 1] - '0';
        return a >= 0 && a <= 9 && b >= 0 && b <= 9 && a * 10 + b < most ? a * 10 + b : -1;
    };
    if (at + 12 > t.size() || t[at + 2] != ':' || t[at + 5] != ':' || t[at + 8] != '.')
        return -1;
    const int h = two(at, 24), m = two(at + 3, 60), s = two(at + 6, 60);
    return h < 0 || m < 0 || s < 0 ? -1 : h * 3600 + m * 60 + s;
}
Seen look(const std::string& log)
{
    Seen s;
    const size_t mark = log.rfind(BEGIN), line = mark == std::string::npos ? mark : log.rfind('\n', mark);
    s.whole = mark != std::string::npos;
    size_t at = s.whole && line != std::string::npos ? line + 1 : 0;
    for (size_t end; at < log.size(); at = end + 1) {
        end = std::min(log.find('\n', at), log.size());
        const int clock = clock_at(log, at);
        const size_t text = log.find("] ", at);
        if (clock < 0 || text == std::string::npos || text + 2 > end)
            continue;  // (a line of the log can run over several)
        const std::string_view says(log.data() + text + 2, end - text - 2);
        const auto starts = [&](std::string_view w) { return says.substr(0, w.size()) == w; };
        if (starts("NOT STARTED: ")) {
            // The loader's own first questions refuse the host before its first line: a start of its own. Every other reason comes
            // behind that line (start_note.inc, the core) and belongs to that start, and the mod may still come up later in it.
            const std::string_view why = says.substr(13);
            const auto host = [&](std::string_view w) { return why.substr(0, w.size()) == w; };
            if (!s.any || host("incompatible or incomplete VISE") || host("this VISE has no ") || host("VISE refused ") || host("ScriptHook VI "))
                s = Seen{};
            s.refused = true, s.ended = false;
            s.f5 = s.shut = s.load = -1;
        }
        s.any = true;
        s.first = s.first < 0 ? clock : s.first;
        s.last = clock;
        if (starts("---- modmee core ")) {
            s.core = true, s.ended = s.refused = false;
            s.f5 = s.shut = s.load = -1;
            size_t n = 0;
            for (const char c : says.substr(17))
                if (n + 1 < sizeof s.version && ((c >= '0' && c <= '9') || c == '.'))
                    s.version[n++] = c;
                else
                    break;
            s.version[n] = 0;
        } else if (starts("core unloaded"))
            s.ended = true, s.f5 = s.load = -1;
        else if (starts("creator: opened"))
            s.f5 = clock, s.shut = -1;
        else if (starts("creator: closed"))
            s.f5 = -1, s.shut = clock;
        else if (starts("load: the game is loading"))
            s.load = clock;
        else if (starts("load: over after"))
            s.load = -1;
        else if (says.find(PROMISE) != says.npos)
            s.promised = true;
        else if (starts(GOODBYE))
            s.goodbye = true;
    }
    return s;
}

// `day`: the date of its last line ("" when not known). `restarted`: so many seconds later the PC itself started (-1: it did not).
std::string words(const Seen& s, const char* day, int restarted)
{
    const auto since = [&](int then) { return (s.last - then + 86400) % 86400; };
    char b[400];
    std::string out = "the last start";
    if (s.refused && !s.whole) {
        snprintf(b, sizeof b, ", at %02d:%02d:%02d%s%s, was one without Modmee: the NOT STARTED line above says why", s.last / 3600, s.last / 60 % 60, s.last % 60, day[0] ? " on " : "", day);
        return out + b;
    }
    snprintf(b, sizeof b, s.whole ? "%s%s, %02d:%02d:%02d to " : "%s%s, until ", s.version[0] ? ", Modmee " : "", s.version, s.first / 3600, s.first / 60 % 60,
             s.first % 60);
    out += b;
    snprintf(b, sizeof b, "%02d:%02d:%02d%s%s, ", s.last / 3600, s.last / 60 % 60, s.last % 60, day[0] ? " on " : "", day);
    out += b;
    out += s.goodbye ? "ended because the game's program closed by itself" : s.ended ? "was ended by VISE, as it is meant to be" : "stopped without a word";
    if (s.refused)
        out += ", with Modmee off (the NOT STARTED line above says why)";
    else if (!s.core && s.whole)
        out += ", before Modmee itself was called";
    else if (s.ended)
        ;
    else if (s.load >= 0) {
        snprintf(b, sizeof b, ", in a loading or black screen (for %d s)%s", since(s.load), s.f5 >= 0 ? " with F5 open" : "");
        out += b;
    } else if (s.f5 >= 0) {
        snprintf(b, sizeof b, ", while F5 was open (for %d s)", since(s.f5));
        out += b;
    } else if (s.shut >= 0 && since(s.shut) <= 60) {
        snprintf(b, sizeof b, ", %d s after F5 was closed", since(s.shut));
        out += b;
    } else if (s.whole || s.shut >= 0)
        out += ", while F5 was closed";
    if (restarted >= 0) {
        snprintf(b, sizeof b, ". The PC itself started %d s after that", restarted);
        out += b;
    } else if (!s.goodbye && !s.ended)
        out += s.promised ? ": the game crashed, or it was ended from outside, or its runner always ends like that"
                          : ". That start left no line for a normal close, so this can be a crash or a normal close";
    return out;
}

bool g_mark = false;  // set at the start, before anything can end
wchar_t g_file[1024] = {};
bool g_refused_here = false;  // ScriptHook VI asked before VISE did and was refused: that NOT STARTED line is of this start (loader.cpp)

// From DllMain, when the program closes. Only Windows' own calls: at that point the C library's may wait for threads that are gone.
void goodbye()
{
    if (!g_mark)
        return;
    const HANDLE f = CreateFileW(g_file, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE)
        return;
    SYSTEMTIME t{};
    GetLocalTime(&t);
    char line[96] = "00:00:00.000 [loader] ";
    const auto put = [&](int at, int n) { line[at] = static_cast<char>('0' + n / 10 % 10), line[at + 1] = static_cast<char>('0' + n % 10); };
    put(0, t.wHour), put(3, t.wMinute), put(6, t.wSecond), put(9, t.wMilliseconds / 10);
    line[11] = static_cast<char>('0' + t.wMilliseconds % 10);
    DWORD n = 22;
    for (const char* c = GOODBYE; *c; ++c)
        line[n++] = *c;
    line[n++] = '\n';
    DWORD wrote = 0;
    WriteFile(f, line, n, &wrote, nullptr);
    CloseHandle(f);
}

// The loader starts before the core reads the settings. On when modmee.ini does not say, as Config::last_start in plugin.cpp
// (tests/last_start.py compares the two).
bool wanted(const char* form)
{
    char v[24] = {};
    return ini_line(form, v) && ini_on(v);
}

// Before the loader's first line of this start: what the log says of the last one ("" when there is none).
std::string read(const std::wstring& log, const char* form)
{
    g_mark = false;
    if (!wanted(form))
        return {};
    std::string text;
    if (FILE* f = _wfopen(log.c_str(), L"rb")) {
        if (fseek(f, 0, SEEK_END) == 0) {
            const long size = ftell(f), from = size > LOOK ? size - LOOK : 0;
            if (size > 0 && fseek(f, from, SEEK_SET) == 0) {
                text.resize(static_cast<size_t>(size - from));
                text.resize(fread(text.data(), 1, text.size(), f));
            }
        }
        fclose(f);
    }
    if (g_refused_here)  // (so the last start ends before it)
        text.resize(text.rfind('\n', text.rfind("[loader] NOT STARTED: ")) + 1);
    if (log.size() < std::size(g_file)) {
        wmemcpy(g_file, log.c_str(), log.size() + 1);
        g_mark = true;
    }
    const Seen s = look(text);
    if (!s.any)
        return {};
    // The date is the file's, when its time is the one on the last line (nobody has written into the log since).
    char day[24] = {};
    int restarted = -1;
    WIN32_FILE_ATTRIBUTE_DATA a{};
    FILETIME local{};
    SYSTEMTIME t{};
    if (GetFileAttributesExW(log.c_str(), GetFileExInfoStandard, &a) && FileTimeToLocalFileTime(&a.ftLastWriteTime, &local) && FileTimeToSystemTime(&local, &t) &&
        std::abs(t.wHour * 3600 + t.wMinute * 60 + t.wSecond - s.last) <= 2) {
        snprintf(day, sizeof day, "%04d-%02d-%02d", t.wYear, t.wMonth, t.wDay);
        FILETIME now{};
        GetSystemTimeAsFileTime(&now);
        unsigned long long end = 0, here = 0;
        static_assert(sizeof end == sizeof now);
        memcpy(&end, &a.ftLastWriteTime, sizeof end), memcpy(&here, &now, sizeof here);
        const long long up = static_cast<long long>(GetTickCount64() / 1000), ago = here > end ? static_cast<long long>((here - end) / 10000000) : 0;
        if (ago > up && ago - up <= 300 && !s.goodbye && !s.ended)
            restarted = static_cast<int>(ago - up);
    }
    return words(s, day, restarted);
}

// After it: the date of this start (the lines of the log have only a time), and how the last one ended.
void say(const std::string& last)
{
    if (g_log_elsewhere.load())  // this start could not write here and has its log in %TEMP% (log_place.hpp): the old one is not its past
        g_mark = false;
    if (!g_mark)
        return;
    SYSTEMTIME t{};
    GetLocalTime(&t);
    logf("today is %04d-%02d-%02d; %s (GUESS, not tried in the game; last_start=0 in modmee.ini: neither)", t.wYear, t.wMonth, t.wDay, PROMISE);
    if (!last.empty())
        logf("%s", last.c_str());
}
}  // namespace last_start
