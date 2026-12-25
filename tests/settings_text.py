"""modmee.ini saved in another way keeps every setting.

Windows PowerShell writes UTF-16 with > and Out-File, and with >> even behind the plain lines that are there already; the
old Notepad's "Unicode" is the same. Up to 0.42.6 Modmee found no setting in such a line: one that was added did nothing,
a file saved so meant default settings for everything, and the next change in F5 wrote a file with nothing else in it. One
zero byte in a line cost the line behind it. The real reader and writer of plugin.cpp run here over files of that kind."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
plugin = (src / "plugin.cpp").read_text()
new = (src / "core" / "settings_text.hpp").exists()


def cut(a, b):
    i = plugin.index(a)
    return plugin[i:plugin.index(b, i)]


code = r"""
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <memory>
#include <random>
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#include "garment_studio/gs_reference.hpp"
""" + ('#include "core/settings_text.hpp"\n' if new else "") + r"""
#define MM_BASE "modmee"
#define MM_NAME "modmee"
using DWORD = unsigned long;
using FILETIME = long;
constexpr DWORD ERROR_FILE_NOT_FOUND = 2, ERROR_PATH_NOT_FOUND = 3, ERROR_ACCESS_DENIED = 5, ERROR_SHARING_VIOLATION = 32, ERROR_LOCK_VIOLATION = 33;
constexpr int GetFileExInfoStandard = 0, MOVEFILE_REPLACE_EXISTING = 1;
struct WIN32_FILE_ATTRIBUTE_DATA { long ftLastWriteTime = 0; };
std::filesystem::path g_dir;
double g_now = 100, g_cfg_check = -10;
long g_cfg_time = 0, written = 1;
DWORD GetLastError() { return ERROR_FILE_NOT_FOUND; }
void Sleep(int) {}
int GetFileAttributesExW(const char* p, int, WIN32_FILE_ATTRIBUTE_DATA* d) { d->ftLastWriteTime = written; return std::filesystem::exists(p); }
int CompareFileTime(const long* a, const long* b) { return *a < *b ? -1 : *a > *b; }
FILE* _wfopen(const char* p, const wchar_t* m) { return fopen(p, *m == 'r' ? "rb" : "wb"); }
bool MoveFileExW(const char* a, const char* b, int) { ++written; return !std::rename(a, b); }
void logf(const char*, ...) {}
const char* DEFAULT_INI = "enabled=0\n";
struct { bool ini_once = false, settings_beside = false; } g_cfg;
void group_switch() {}
bool ini_waits(size_t, char*, size_t);
struct { bool give(auto) { return false; } } g_disk;
""" + cut("std::string trim(std::string s)", "// editor_key=") + r"""
std::map<std::string, std::string> found;  // what Modmee read last
#include "settings_beside.inc"
bool ini_writing() { return false; }
""" + cut("FILE* open_held(", "    Config c;\n") + r"""
    found.clear();
    char line[8192];
    size_t at = 0;
    while (ini_line(text, at, line, sizeof line)) {  // (as load_cfg goes through them)
        const std::string l = trim(line);
        const auto eq = l.find('=');
        if (!l.empty() && l[0] != '#' && l[0] != ';' && l[0] != '[' && eq != std::string::npos)
            found[trim(l.substr(0, eq))] = trim(l.substr(eq + 1));
    }
}
""" + cut("std::map<std::string, std::string> g_ini_wait;", "void lk_write(") + r"""
using Settings = std::map<std::string, std::string>;
void put(const std::string& bytes) { std::ofstream(g_dir / "modmee.ini", std::ios::binary) << bytes; ++written; g_cfg_time = 0; }
std::string disk() { std::ifstream f(g_dir / "modmee.ini", std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
std::string wide(const std::u16string& t, bool little = true, bool mark = true) {
    std::string out = mark ? little ? "\xFF\xFE" : "\xFE\xFF" : "";
    for (const char16_t c : t) out += char(little ? c & 255 : c >> 8), out += char(little ? c >> 8 : c & 255);
    return out;
}
int bad = 0, good = 0;
void check(bool ok, const char* what) { ok ? ++good : ++bad; if (!ok) printf("FAILED: %s\n", what); }
std::string show(const Settings& s) {  // every other byte as a number: the log of the suite is text
    std::string t;
    for (auto& [k, v] : s)
        for (const unsigned char c : k + "=" + v + " ") {
            char b[8];
            snprintf(b, sizeof b, c >= 32 && c < 127 ? "%c" : "\\x%02X", c);
            t += b;
        }
    return t;
}
void same(const Settings& have, const Settings& want, const std::string& what) {
    check(have == want, (what + "\n   wanted " + show(want) + "\n   got    " + show(have)).c_str());
}
const Settings mine = {{"enabled", "1"}, {"source_model", "95460bfdb3907738"}, {"game_dir", "D:\\Spiele\\Gr\u00F6\u00DFe\\\u4E2D"}, {"editor_key", "F7"}, {"ui3", "0"}};
// The file is read, then one setting is changed in F5 and one that is new comes: everything else is still there.
void file(const std::string& bytes, Settings want, const std::string& what) {
    put(bytes);
    load_cfg(true);
    same(found, want, what + ": read");
    ini_set("enabled", "0"), ini_set("glasses", "2");
    want["enabled"] = "0", want["glasses"] = "2";
    load_cfg(true);
    same(found, want, what + ": after a change in F5");
}
int main(int, char** v) {
    g_dir = v[1];
    const std::u16string all = u"# Modmee, my notes: \u00E4\u4E2D\U0001F600\r\nenabled=1\r\nsource_model=95460bfdb3907738\r\n\r\n; more\r\ngame_dir=D:\\Spiele\\Gr\u00F6\u00DFe\\\u4E2D\r\neditor_key=F7\r\nui3=0\r\n";
    std::string plain = "# my notes\r\nenabled=1\r\nsource_model=95460bfdb3907738\r\ngame_dir=D:\\Spiele\\Gr\u00F6\u00DFe\\\u4E2D\r\neditor_key=F7\r\nui3=0\r\n";
    file(plain, mine, "a plain file");
    file(wide(all), mine, "the whole file as UTF-16 (PowerShell's > and Out-File, \"Unicode\" of the old Notepad)");
    file(wide(all, false), mine, "the whole file as UTF-16, the other way round (\"Unicode big endian\")");
    file(wide(all, true, false), mine, "the whole file as UTF-16 without a mark");
    Settings more = mine;
    more["panel_plain"] = "1";
    file(plain + wide(u"panel_plain=1\r\n", true, false), more, "a line that PowerShell put behind the others with >>");
    file(plain + wide(u"# \u4E2D\r\npanel_plain=1", true, false), more, "two such lines without an end");
    file(wide(all) + "panel_plain=1\r\n", more, "a plain line behind a file in UTF-16");
    file("\xEF\xBB\xBF" "enabled=1\r\nsource_model=95460bfdb3907738\r\n", {{"enabled", "1"}, {"source_model", "95460bfdb3907738"}}, "a mark in front of the first setting (Notepad's UTF-8 with BOM)");
    using namespace std::string_literals;
    file("enabled=1\r\nsource_name=A\0B\r\neditor_key=F7\r\nui3=0\r\n"s, {{"enabled", "1"}, {"source_name", "AB"}, {"editor_key", "F7"}, {"ui3", "0"}}, "a zero byte in a line");
    file("\xFF\xFE#picked=1\nenabled=1\nsource_model=95460bfdb3907738\n", {{"enabled", "1"}, {"source_model", "95460bfdb3907738"}}, "what 0.42.6 made of such a file");
    file(std::string(5000, '\0'), {}, "a file of zero bytes (the PC lost its power)");
    file("", {}, "an empty file");

    // The converter (game_dir, garment_fit, character_limbs) and a few places in F5 ask the file for one setting.
    const auto one = [&](const std::string& bytes, const char* key, const char* want, const char* what) { check(mgs::ref::ini_value(bytes, key) == want, what); };
    one(plain, "editor_key", "F7", "one setting of a plain file");
    one(plain + wide(u"garment_fit=0\r\n", true, false), "garment_fit", "0", "one setting that PowerShell put behind the others");
    one(wide(all), "game_dir", "D:\\Spiele\\Gr\u00F6\u00DFe\\\u4E2D", "one setting of a file in UTF-16");

    // Nothing else changes: line ends, letters of an old code page, a line without an end, a very long one.
    const std::string odd = "# notes \xF6\xE4\r\nenabled=1\n\n  ui3 = 0 \r\nfoo\r\nlong=" + std::string(20000, 'x') + "\r\nlast=1";
    put(odd);
    load_cfg(true);
    ini_set("enabled", "0");
    check(disk() == std::string(odd).replace(odd.find("enabled=1"), 9, "enabled=0"), "a plain file: a byte that has nothing to do with the change is another one");
""" + (r"""
    std::mt19937 dice(26);
    const auto any = [&](unsigned n) { return static_cast<unsigned>(dice() % n); };
    const char16_t* const words[] = {u"enabled=1", u"# \u4E2D\u6587", u"game_dir=E:\\\u0416\u0416\\\U0001F600", u"", u"[x]", u"a = \u00E9 ", u"ui3=0"};
    int wrong = 0;
    for (int n = 0; n < 60000; ++n) {
        // plain lines and lines in UTF-16 behind each other as > and >> leave them, or a whole file the other way round
        const bool little = any(3);
        std::u16string one;
        std::string bytes = little ? "" : "\xFE\xFF", want;
        for (unsigned i = any(6); i-- > 0;) {
            one = std::u16string(words[any(7)]) + (any(2) ? u"\r\n" : u"\n");
            std::string text;  // the same in UTF-8
            for (size_t k = 0; k < one.size(); ++k) {
                char32_t c = one[k];
                if (c >= 0xD800 && c < 0xDC00) c = 0x10000 + ((c - 0xD800) << 10) + (one[++k] - 0xDC00);
                if (c < 0x80) text += char(c);
                else if (c < 0x800) text += char(0xC0 | c >> 6), text += char(0x80 | (c & 63));
                else if (c < 0x10000) text += char(0xE0 | c >> 12), text += char(0x80 | (c >> 6 & 63)), text += char(0x80 | (c & 63));
                else text += char(0xF0 | c >> 18), text += char(0x80 | (c >> 12 & 63)), text += char(0x80 | (c >> 6 & 63)), text += char(0x80 | (c & 63));
            }
            bytes += little && any(2) ? text : wide(one, little, false);
            want += text;
        }
        std::string got = bytes;
        modmee::settings_text(got);
        wrong += got != want;
        // and any bytes at all: it ends, and no zero is left
        std::string mess;
        for (unsigned i = any(40); i-- > 0;) mess += "\0\0\0\n\r=a\xFF\xFE\xD8\xDC\xEF\xBB\xBF"[any(14)];
        modmee::settings_text(mess);
        wrong += mess.find('\0') != std::string::npos;
    }
    check(!wrong, ("60000 made-up files: " + std::to_string(wrong) + " are read wrong").c_str());
""" if new else "") + r"""
    printf("%s: %d checks of a settings file saved in another way are right, %d are not\n", bad ? "FAIL" : "PASS", good, bad);
    return bad != 0;
}
"""
for name in ("ini", "ini.tmp"):
    code = code.replace('MM_BASE L".' + name + '"', 'MM_BASE ".' + name + '"')
beside = (src / "settings_beside.inc").read_text().replace('MM_BASE L".ini"', 'MM_BASE ".ini"')
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "game").mkdir()
    (t / "settings_beside.inc").write_text(beside)
    (t / "settings_text.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security", "-I", str(src),
                    str(t / "settings_text.cpp"), "-o", str(t / "settings_text")], check=True)
    subprocess.run([str(t / "settings_text"), str(t / "game")], check=True, timeout=60)
