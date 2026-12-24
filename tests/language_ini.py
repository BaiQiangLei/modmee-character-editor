#!/usr/bin/env python3
"""A menu language written into modmee.ini while the game runs.

modmee.ini is "read again whenever you save it" (README), and the bundled Chinese pack says to pick it in F5 >
Settings > Language or to put language=zh-CN in modmee.ini. The reader takes a new language= within a second, but up
to 0.42.4 both threads kept the words they chose when they started: the menu stayed in the old language until the
game was started again, while the file already named the new one.

The real pack code and the real language= line of the reader, over a plugins folder with the bundled Chinese and
Korean packs. The panel thread starts as F5 opens, the game thread builds the rows, the player saves the file, the
rows are built again and the panel takes what it is handed. Both threads must then draw what a start with that file
draws. After Settings > Language, or a file saved with the same language, no pack is read again.
The panel draws a page again only when it has a new version or is asked to. Its rows are the same English words in every
language, so taking new words has to ask: otherwise F5 kept the old language on the screen until something else moved.

The game calls Modmee from several of its threads in turn: a start on 23 December 2026 had six of them within half a minute.
Each kept words of its own, so a language picked in F5 > Settings was known only to the thread that ran the press. Seen
in the game that day: the menu in Chinese, the Language row on ENGLISH, and the next press to the left went to Chinese once more. The
search (Ctrl+K) compares the language it was opened in with the one now and closed itself for the same reason, and a pack
found by "Look for language packs again" was in the list of one thread. So the rows are built by three threads in turn here:
all of them must show the same, a press goes on from what is shown, and one read of the folder does for all of them."""
import pathlib, shutil, subprocess, sys, tempfile

root = pathlib.Path(__file__).resolve().parents[1]
src = root / 'source' / 'src'
creator = (src / 'creator.inc').read_text(encoding='utf-8')
plugin = (src / 'plugin.cpp').read_text(encoding='utf-8')


def fn(text, head):
    i = text.index(head)
    j = text.index('{', i)
    d = 0
    for k in range(j, len(text)):
        d += text[k] == '{'
        d -= text[k] == '}'
        if d == 0:
            return text[i:k + 1]
    raise SystemExit('unbalanced ' + head)


def line(text, head, start=0):
    i = text.index(head, start)
    return text[text.rfind('\n', 0, i) + 1:text.index('\n', i) + 1]


# the reader's own rules for a line, which the stand-in below repeats; and it runs again every second
reader = fn(plugin, 'void load_cfg(bool force)\n{')
for part in ("if (l.empty() || l[0] == '#' || l[0] == ';' || l[0] == '[')",
             'const std::string k = trim(l.substr(0, eq)), v = trim(l.substr(eq + 1));'):
    assert part in reader, part
# a key of the search or a press of a row comes after the page is built, in the same tick: so on a thread that has the words
editor = fn(creator, 'void cc_tick()\n{')
assert editor.index('cc_build(now), ++g_rows.builds;') < editor.index('finder_ui::input(now') < editor.index('cc_press('), 'built first'
tick = plugin.index('if (g_now - g_cfg_check >= 1.0) {')
assert 'load_cfg(false);' in plugin[tick:tick + 200], 'modmee.ini is read again every second'

WORD = 'Clothing filter'  # in both bundled packs
AFTER = creator.index('su_setting_press(r.arg, chip);\n') + len('su_setting_press(r.arg, chip);\n')  # what a press does with the words
code = r'''
#include <algorithm>
#include <cctype>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <strings.h>
#include <thread>
#include <unordered_map>
#include <vector>

// ---- stand-ins for Windows, over the test's plugins folder
using DWORD = unsigned long;
using HANDLE = void*;
#define INVALID_HANDLE_VALUE (reinterpret_cast<HANDLE>(static_cast<intptr_t>(-1)))
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY = 0x10, MB_ERR_INVALID_CHARS = 8;
constexpr unsigned CP_UTF8 = 65001;
struct WIN32_FIND_DATAW { DWORD dwFileAttributes = 0; wchar_t cFileName[260] = {}; };
std::filesystem::path g_dir;
int g_scans = 0, g_reads = 0;  // listings of the folder, pack files opened
struct Listing { std::vector<std::filesystem::path> names; size_t at = 0; };
bool next_of(Listing* l, WIN32_FIND_DATAW* fd)
{
    while (l->at < l->names.size()) {
        const std::string n = l->names[l->at++].filename().string();
        if (n.size() < 16 || strncasecmp(n.c_str(), "modmee_language.", 16) != 0) continue;
        *fd = {};
        fd->dwFileAttributes = std::filesystem::is_directory(g_dir / n) ? FILE_ATTRIBUTE_DIRECTORY : 0;
        for (size_t i = 0; i < n.size() && i < 259; ++i) fd->cFileName[i] = static_cast<unsigned char>(n[i]);
        return true;
    }
    return false;
}
HANDLE FindFirstFileW(const char* pattern, WIN32_FIND_DATAW* fd)
{
    ++g_scans;
    auto* l = new Listing;
    for (const auto& e : std::filesystem::directory_iterator(std::filesystem::path(pattern).parent_path()))
        l->names.push_back(e.path());
    std::sort(l->names.begin(), l->names.end());
    if (next_of(l, fd)) return l;
    delete l;
    return INVALID_HANDLE_VALUE;
}
int FindNextFileW(HANDLE h, WIN32_FIND_DATAW* fd) { return next_of(static_cast<Listing*>(h), fd); }
int FindClose(HANDLE h) { delete static_cast<Listing*>(h); return 1; }
int _wcsnicmp(const wchar_t* a, const wchar_t* b, size_t n) { return wcsncasecmp(a, b, n); }
int _wcsicmp(const wchar_t* a, const wchar_t* b) { return wcscasecmp(a, b); }
FILE* _wfopen(const char* p, const wchar_t*)
{
    g_reads += std::filesystem::path(p).filename().string().rfind("modmee_language", 0) == 0;
    return fopen(p, "rb");
}
// only asked whether a line is UTF-8
int MultiByteToWideChar(unsigned, DWORD, const char* s, int, wchar_t*, int)
{
    const unsigned char* p = reinterpret_cast<const unsigned char*>(s);
    int n = 1;
    while (*p) {
        const int more = *p < 0x80 ? 0 : (*p & 0xE0) == 0xC0 ? 1 : (*p & 0xF0) == 0xE0 ? 2 : (*p & 0xF8) == 0xF0 ? 3 : -1;
        if (more < 0) return 0;
        ++p;
        for (int i = 0; i < more; ++i, ++p)
            if ((*p & 0xC0) != 0x80) return 0;
        ++n;
    }
    return n;
}
void logf(const char*, ...) {}
''' + fn(plugin, 'std::string trim(std::string s)\n{') + r'''
struct Config { std::string language; bool language_seen = false; } g_cfg;
// modmee.ini read by the reader's rules, with its own line for language=
void load_cfg(bool = false)
{
    Config c;
    std::ifstream in(g_dir / "modmee.ini", std::ios::binary);
    for (std::string raw; std::getline(in, raw);) {
        std::string l = trim(raw);
        if (l.empty() || l[0] == '#' || l[0] == ';' || l[0] == '[')
            continue;
        const auto eq = l.find('=');
        if (eq == std::string::npos)
            continue;
        const std::string k = trim(l.substr(0, eq)), v = trim(l.substr(eq + 1));
        if (false) {}
''' + line(reader, 'else if (k == "language")') + r'''
    }
    g_cfg = c;
}
void write_ini(const std::string& text) { std::ofstream(g_dir / "modmee.ini", std::ios::binary) << text; }
// F5's writer as far as this test needs it: the key's line replaced, or added
void ini_set(const char* key, const std::string& value)
{
    std::string out, l;
    bool put = false;
    {
        std::ifstream in(g_dir / "modmee.ini", std::ios::binary);
        while (std::getline(in, l)) {
            if (trim(l.substr(0, l.find('='))) == key) l = std::string(key) + "=" + value, put = true;
            out += l + "\n";
        }
    }
    write_ini(put ? out : out + key + "=" + value + "\n");
}
std::string g_cc_note;
struct CcView {};
struct { bool dirty = false; } g_ccw;  // the panel's: draw again, also when the page has no new version
''' + creator[creator.index('constexpr size_t UI_LANG_MAX_PACKS'):creator.index('std::wstring cc_w(const std::string& original, bool translate=true)')] + r'''
// the first lines of the rows' build on the game thread
''' + creator[creator.index('void cc_build(CcView& v)\n{'):creator.index('    if (variants::ui.page==variants::Browser::Preview)')] + r'''}
// Settings > Language on the game thread, and what every press of a Settings row hands to the panel
void press_language(int pick)
{
    const int i = 4;
''' + fn(creator, "if (i == 4) {  // the editor's own text") + r'''
}
void settings_press_hands_over()
{
''' + creator[AFTER:creator.index('        break;', AFTER)] + r'''}
// "Look for language packs again"
void press_again()
{
    const int i = 5;
''' + fn(creator, 'if (i == 5) {  // a pack added or edited') + r'''
}
// the panel thread's loop, where it takes the words it is handed
void panel_takes_pack()
{
    std::lock_guard<std::mutex> lock(ui_pack_lock);
''' + line(creator, 'if(ui_pack_pending){g_ui_language=*ui_pack_pending;ui_pack_pending.reset();') + r'''}

// a thread that waits for its turn. The panel's starts when F5 opens for the first time and runs until the game ends
struct Worker {
    std::mutex m;
    std::condition_variable cv;
    std::function<void()> job;
    bool quit = false;
    std::thread t{[this] {
        std::unique_lock<std::mutex> l(m);
        while (true) {
            cv.wait(l, [&] { return job || quit; });
            if (!job) return;
            job();
            job = nullptr;
            cv.notify_all();
        }
    }};
    void run(std::function<void()> f)
    {
        std::unique_lock<std::mutex> l(m);
        job = std::move(f);
        cv.notify_all();
        cv.wait(l, [&] { return !job; });
    }
    ~Worker()
    {
        {
            std::lock_guard<std::mutex> l(m);
            quit = true;
        }
        cv.notify_all();
        t.join();
    }
};
// what a thread draws with: the language, a word of the Clothes page, the choice the Language row shows, how many there are
std::string state()
{
    const int at = g_ui_language.index_of(g_ui_language.code);
    return (g_ui_language.code.empty() ? std::string("en") : g_ui_language.code) + " / " +
           g_ui_language.display(''' + '"' + WORD + '"' + r''') + " / " +
           (at >= 0 ? g_ui_language.packs[at].name : std::string("?")) + " of " + std::to_string(g_ui_language.packs.size());
}

// the panel takes what it is handed; 1: it draws again
int taken(Worker& panel)
{
    g_ccw.dirty = false;
    panel.run(panel_takes_pack);
    return g_ccw.dirty;
}

// argv: the plugins folder, modmee.ini at the start, then steps - "file:<text>" the player saves modmee.ini,
// "pack:<code>" a copy of the Chinese pack is put in the folder as that code, "press:<code>" Settings > Language,
// "left:" / "right:" the arrow keys on that row, "again:" Settings > Look for language packs again
int main(int argc, char** argv)
{
    g_dir = argv[1];
    write_ini(argv[2]);
    load_cfg();
    Worker panel, game[3];  // the game calls Modmee from its threads in turn, never two at a time
    int turn = 0;
    const auto tick = [&](const std::function<void()>& f) { game[turn++ % 3].run(f); };
    panel.run([] { ui_lang_init(); });  // as cc_ui_thread starts
    CcView v;
    const int before = g_scans;
    for (int k = 0; k < 3; ++k)
        tick([&] { cc_build(v); });
    const int opening = g_scans - before;
    panel.run(panel_takes_pack);
    std::string start, path;
    panel.run([&] { start = state(); });
    int scans = 0, reads = 0, draws = 0;
    for (int a = 3; a < argc; ++a) {
        const std::string step = argv[a], what = step.substr(0, step.find(':')), arg = step.substr(step.find(':') + 1);
        if (what == "file") {
            write_ini(arg);
            load_cfg(false);  // the game's tick, within a second
        } else if (what == "pack") {
            std::filesystem::copy_file(g_dir / "modmee_language.zh-CN.tsv", g_dir / ("modmee_language." + arg + ".tsv"));
        } else {
            tick([&] {  // the page is built, then the press goes on from the value it shows
                cc_build(v);
                const int n = static_cast<int>(g_ui_language.packs.size()), now = g_ui_language.index_of(g_ui_language.code);
                if (what == "again") press_again();
                else press_language(what == "press" ? g_ui_language.index_of(arg) : (std::max(now, 0) + (what == "left" ? n - 1 : 1)) % n);
                settings_press_hands_over();
                path += (path.empty() ? "" : " ") + g_cfg.language;
            });
            draws += taken(panel);
        }
        const int s0 = g_scans, r0 = g_reads;
        for (int k = 0; k < 3; ++k) {  // the rows are built again, on each of the game's threads, the panel draws
            tick([&] { cc_build(v); });
            draws += taken(panel);
        }
        scans += g_scans - s0, reads += g_reads - r0;
    }
    std::string drawn, rows, fresh;
    for (Worker& g : game)
        g.run([&] {
            const std::string s = state();
            if (rows.find(s) == std::string::npos) rows += (rows.empty() ? "" : " | ") + s;
        });
    panel.run([&] { drawn = state(); });
    std::thread([&] { ui_lang_init(); fresh = state(); }).join();  // a start with this file
    printf("%s\n%s\n%s\n%s\n%d %d\n%d\n%d\n%s\n", start.c_str(), drawn.c_str(), rows.c_str(), fresh.c_str(), scans, reads, draws,
           opening, path.c_str());
}
'''

CASES = [
    # modmee.ini at the start, what happens, the language a start with the file at the end shows, how often F5 draws for it
    ('language=en\n', ['file:language=ko-KR\n'], 'ko-KR', 1),
    ('language=ko-KR\n', ['file:language=zh-CN\n'], 'zh-CN', 1),
    ('language=zh-CN\n', ['file:language=en\n'], 'en', 1),
    ('language=ko-KR\nui_scale=1.0\n', ['file:ui_scale=1.0\n'], 'en', 1),  # the line taken out
    ('language=en\n', ['pack:zz-ZZ', 'file:language=zz-ZZ\n'], 'zz-ZZ', 1),  # a new pack and its code
    ('language=en\n', ['file:language=ko-KR\n', 'file:language=zh-CN\n'], 'zh-CN', 2),
]
# the languages a row of presses goes through
PRESSES = [
    ('language=en\n', ['right:', 'right:', 'left:', 'left:'], 'en', 4, 'ko-KR zh-CN ko-KR en'),  # as on 23 December
    ('language=en\n', ['pack:zz-ZZ', 'again:', 'left:'], 'zz-ZZ', 2, 'en zz-ZZ'),  # the new pack is the last in the list
]
# nothing to read again: Settings > Language loaded its pack already, or the file names the same language
QUIET = [
    ('language=en\n', ['press:ko-KR'], 'ko-KR', 1),
    ('language=ko-KR\n', ['file:language=ko-KR\nui_scale=0.8\n'], 'ko-KR', 0),
]

with tempfile.TemporaryDirectory() as d:
    file = pathlib.Path(d) / 'language_ini.cpp'
    file.write_text(code, encoding='utf-8')
    exe = d + '/language_ini'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-pthread', str(file), '-o', exe], check=True)
    bad, words = [], {}
    for n, (start, steps, want, draw, *path) in enumerate(CASES + PRESSES + QUIET):
        folder = pathlib.Path(d) / f'plugins{n}'
        folder.mkdir()
        for c in ('zh-CN', 'ko-KR'):
            shutil.copy(root / 'plugins' / f'modmee_language.{c}.tsv', folder)
        out = subprocess.run([exe, str(folder), start, *steps], check=True, capture_output=True,
                             text=True).stdout.splitlines()
        first, drawn, game, fresh, again, draws, opening, went = out
        words[fresh.split(' / ')[0]] = fresh.split(' / ')[1]
        story = f'{start.strip()!r} then {", ".join(repr(s) for s in steps)}'
        if fresh.split(' / ')[0] != want:
            bad.append(f'{story}: a start with that file shows {fresh}, not {want}')
        elif drawn != fresh or game != fresh:
            bad.append(f'{story}: F5 draws {drawn}, its rows {game}; a start with that file: {fresh} (at the start: {first})')
        elif path and went != path[0]:
            bad.append(f'{story}: the presses went to {went}, not {path[0]}')
        elif n >= len(CASES) and again != '0 0':
            bad.append(f'{story}: the folder listed and packs opened again: {again}')
        elif n < len(CASES) and again.split()[0] != str(draw):
            bad.append(f'{story}: the folder listed {again.split()[0]} times on the game\'s own time for {draw} new language(s)')
        elif opening != '1':
            bad.append(f'{story}: the folder listed {opening} times on the game\'s own time when F5 opens')
        elif int(draws) != draw:
            bad.append(f'{story}: the panel was asked to draw {draws} times, not {draw}')
    # the word differs in each language, so words kept from the language before would show
    assert len(set(words[c] for c in ('en', 'zh-CN', 'ko-KR'))) == 3, words
    for b in bad:
        print('FAIL ' + b)
    if bad:
        sys.exit(f'{len(bad)} of {len(CASES) + len(PRESSES) + len(QUIET)}: the menu does not follow the language chosen or saved')
    print(f'PASS language_ini: {len(CASES)} saves of modmee.ini while the game runs draw what a start with that file '
          f'draws; {len(QUIET)} without a new language read no pack again; presses go on from the row on every thread of the game')
