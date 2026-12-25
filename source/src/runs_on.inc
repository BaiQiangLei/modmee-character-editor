// runs_on.inc - the first lines of modmee.log name what Modmee runs on (0.42.7): the program that runs the game, the game itself and
// the other mods in it, each with its version. Up to 0.42.6 they were in none of the 67 logs that players sent, so nobody could tell
// whether two of them had the same trouble with the same runner. A version is what the file says about itself (in Windows: Properties,
// Details), read from its image in memory. Many say nothing; the line then has the stamp the linker left in the file ("PE" and eight
// digits), which is another one for every build. Names of files only: no folder, so no name of a player.
// Once per start, before the first picture; not a word later. modmee.ini log_versions=0: none of it, as in 0.42.6. tests/runs_on.py.
namespace runs_on {
constexpr size_t MOST = 40;  // so many other mods are named, the rest is counted

// Windows is asked, so memory that is not there costs an answer, not a fault (some runners write a page about every fault).
template <class T>
bool get(uintptr_t at, T& to)
{
    SIZE_T got = 0;
    return at > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<const void*>(at), &to, sizeof to, &got) && got == sizeof to;
}
struct Image {
    uint32_t stamp = 0, size = 0;
    char version[48] = {};  // "": the file does not say
};
bool look(uintptr_t at, Image& to)  // the program or DLL that lies there; false: there is none
{
    uint16_t mz = 0, magic = 0;
    int32_t pe = 0;
    uint32_t sign = 0, folders = 0, res = 0;
    if (!get(at, mz) || mz != 0x5A4D || !get(at + 0x3C, pe) || pe <= 0 || pe >= 0x1000 || !get(at + pe, sign) || sign != 0x4550 || !get(at + pe + 24, magic) ||
        magic != 0x20B || !get(at + pe + 8, to.stamp) || !get(at + pe + 80, to.size))
        return false;
    if (!get(at + pe + 132, folders) || folders < 3 || !get(at + pe + 152, res) || !res || res >= to.size)
        return true;
    // its resources: the ones of type 16 (version), there the first name, there the first language
    const auto in = [&](uint32_t dir, int type) {
        uint16_t named = 0, numbered = 0;
        if (!get(at + res + dir + 12, named) || !get(at + res + dir + 14, numbered))
            return 0u;
        for (uint32_t i = 0; i < 64 && i < uint32_t(named) + numbered; ++i) {
            uint32_t id = 0, next = 0;
            if (!get(at + res + dir + 16 + i * 8, id) || !get(at + res + dir + 20 + i * 8, next))
                return 0u;
            if (type < 0 || id == uint32_t(type))
                return next;
        }
        return 0u;
    };
    uint32_t next = in(0, 16);
    for (int depth = 0; depth < 2 && (next & 0x80000000u); ++depth)
        next = in(next & 0x7FFFFFFFu, -1);
    uint32_t data = 0, known = 0, high = 0, low = 0;
    if (!next || (next & 0x80000000u) || !get(at + res + next, data) || data >= to.size || !get(at + data + 40, known) || known != 0xFEEF04BDu ||
        !get(at + data + 48, high) || !get(at + data + 52, low) || (!high && !low))
        return true;
    snprintf(to.version, sizeof to.version, "%u.%u.%u.%u", unsigned(high >> 16), unsigned(high & 0xFFFF), unsigned(low >> 16), unsigned(low & 0xFFFF));
    return true;
}
std::string words(uintptr_t at)
{
    Image i;
    if (!look(at, i))
        return "its version cannot be read";
    char b[96];
    if (i.version[0])
        snprintf(b, sizeof b, "%s, PE %08X", i.version, unsigned(i.stamp));
    else
        snprintf(b, sizeof b, "no version in the file, PE %08X", unsigned(i.stamp));
    return b;
}
// The name of a file and of the folder right above it, in small letters, out of a full path; only the first one ever gets into the log.
struct Name {
    std::string file;
    std::wstring lower, above;  // (`small` is a macro in Windows' rpcndr.h)
};
Name name_of(const wchar_t* path, size_t n)
{
    const std::wstring_view all(path, n);
    const auto slash = [&](size_t end) {  // the place behind the last one before `end`
        while (end > 0 && all[end - 1] != L'\\' && all[end - 1] != L'/')
            --end;
        return end;
    };
    const size_t file = slash(n), folder = file ? slash(file - 1) : 0;
    Name to;
    for (const wchar_t c : all.substr(file)) {
        to.lower += c >= L'A' && c <= L'Z' ? wchar_t(c + 32) : c;
        if (to.file.size() < 60)
            to.file += c >= 32 && c < 127 ? char(c) : '?';
    }
    if (file)
        for (const wchar_t c : all.substr(folder, file - 1 - folder))
            to.above += c >= L'A' && c <= L'Z' ? wchar_t(c + 32) : c;
    return to;
}
bool ends(const std::wstring& s, std::wstring_view with) { return s.size() > with.size() && s.compare(s.size() - with.size(), with.size(), with) == 0; }

std::string runner()
{
    static wchar_t path[4096];
    const DWORD n = GetModuleFileNameW(nullptr, path, DWORD(std::size(path)));
    if (!n || n >= std::size(path))
        return "not known, Windows does not name the program";
    const Name it = name_of(path, n);
    const char* kind = "a program Modmee does not know by its name";
    if (it.lower.find(L"vodka") != std::wstring::npos)
        kind = "Vodka";
    else if (it.lower.find(L"larp") != std::wstring::npos) {
        // LMB has the same names for its programs; its lmb.toml lies beside them or one folder above
        const std::filesystem::path dir = std::filesystem::path(std::wstring(path, n)).parent_path();
        std::error_code ec;
        kind = std::filesystem::exists(dir / L"lmb.toml", ec) || std::filesystem::exists(dir.parent_path() / L"lmb.toml", ec) ? "LMB" : "CNF-Larp";
    }
    return it.file + " = " + kind + ", " + words(reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr)));
}

std::string mods()  // the other mods' files that are in the program now: every .asi, and the DLLs right in a folder for mods
{
    static HMODULE all[2048];
    DWORD need = 0;
    if (!EnumProcessModules(GetCurrentProcess(), all, DWORD(sizeof all), &need))
        return "not known, Windows does not list them";
    static wchar_t path[4096];
    std::string named;
    size_t found = 0;
    for (size_t i = 0; i < std::min<size_t>(need / sizeof(HMODULE), std::size(all)); ++i) {
        const DWORD n = GetModuleFileNameW(all[i], path, DWORD(std::size(path)));
        if (!n || n >= std::size(path))
            continue;
        const Name it = name_of(path, n);
        const bool asi = ends(it.lower, L".asi"), dll = ends(it.lower, L".dll") && (it.above == L"mods" || it.above == L"plugins" || it.above == L"scripts");
        if ((!asi && !dll) || it.lower == MM_BASE L".asi")
            continue;
        if (++found <= MOST)
            named += (found > 1 ? "; " : "") + it.file + " (" + words(reinterpret_cast<uintptr_t>(all[i])) + ")";
    }
    if (!found)
        return "none";
    return std::to_string(found) + ": " + named + (found > MOST ? "; and " + std::to_string(found - MOST) + " more" : "");
}

std::string game_build()  // as VISE names it (since its interface 1.2); "": it does not
{
    std::string to;
#if VISE_ABI_MINOR >= 2
    vise_target_image_info_v1 image{};
    image.size = sizeof image;
    if (g_host && g_host.get()->abi_major == 1 && g_host.get()->abi_minor >= 2 && g_host.target_image(&image) == VISE_OK && image.size >= sizeof image && image.build.data)
        for (size_t i = 0; i < image.build.len && i < 40; ++i)
            to += image.build.data[i] >= 32 && image.build.data[i] < 127 ? image.build.data[i] : '?';
#endif
    return to;
}
bool g_game_said = false;
void game(uintptr_t at)  // the line about the game, once: at the start when VISE names it, else when Modmee has found it
{
    if (!g_cfg.log_versions || g_game_said || !at)
        return;
    g_game_said = true;
    const std::string build = game_build();
    Image i;
    const bool read = look(at, i);
    char b[160] = "its file cannot be read in memory";
    if (read)
        snprintf(b, sizeof b, "its file says %s, PE %08X, %u bytes%s", i.version[0] ? i.version : "nothing about it", unsigned(i.stamp), unsigned(i.size),
                 i.size == IMAGE_SIZE_1021 ? " as version 1.0.2.1 has" : ", version 1.0.2.1 has another size");
    logf("the game: version %s; %s", !build.empty() ? (build + " (VISE says so)").c_str() : i.version[0] ? i.version : "not known, VISE does not name it", b);
}
void say()  // right after the settings are read
{
    if (!g_cfg.log_versions)
        return;
    logf("runs in: %s", runner().c_str());
    if (const uintptr_t at = vise_image_base())
        game(at);
    else if (!g_game_said)
        logf("the game: its version is not known yet, VISE does not name it; a line follows when Modmee has found the game");
    logf("other mods in the game now: %s", mods().c_str());
}
}  // namespace runs_on
