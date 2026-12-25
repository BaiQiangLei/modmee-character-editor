# SPDX-License-Identifier: GPL-3.0-or-later
r"""The name of an item in a kit's list (`additem.txt`, `item NAME`) never leads out of Modmee's own folder.

The name becomes a part of the folder that the garment's three model files are copied to (`live/a001-kit-NAME`). A kit is a folder
that players pass on, and up to 0.42.6 `item ..\..\x` in it made a new folder somewhere else, with files of a stranger in it.
This runs the real reader of the list and the real maker of the folder, over a disk that takes both slashes and goes up for `..`
as Windows does: those of the clothes (local_garment.inc) and those of the optional characters (characters/trial_add.inc)."""
import pathlib
import subprocess
import sys
import tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / 'source' / 'src'


def cut(text, start, end='\n}\n'):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


clothes = (SRC / 'local_garment.inc').read_text(encoding='utf-8')
people = (SRC / 'characters/trial_add.inc').read_text(encoding='utf-8')
stream = (SRC / 'characters/trial_stream.inc').read_text(encoding='utf-8')
core = (SRC / 'plugin.cpp').read_text(encoding='utf-8')
CODE = r'''
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <set>
#include <sstream>
#include <string>
#include <vector>
// Windows' way with a path: both slashes part it, and `..` goes up before anybody looks whether the folder ahead of it is there
namespace windows {
using std::filesystem::path;
path as_there(const path& p)
{
    std::string s = p.string();
    for (char& c : s)
        if (c == '\\')
            c = '/';
    return path(s).lexically_normal();
}
bool exists(const path& p, std::error_code& ec) { return std::filesystem::exists(as_there(p), ec); }
bool create_directory(const path& p, std::error_code& ec) { return std::filesystem::create_directory(as_there(p), ec); }
bool create_directories(const path& p, std::error_code& ec) { return std::filesystem::create_directories(as_there(p), ec); }
}
namespace fs = std::filesystem;
fs::path g_dir;
FILE* _wfopen(const char* p, const wchar_t* mode) { return fopen(p, std::string(mode, mode + wcslen(mode)).c_str()); }
/*TRIM*/
/*STREAM*/
namespace imp {
/*LOWER*/
fs::path kit_dir() { return g_dir / "modmee_conv" / "kit"; }
}
namespace garment_name { struct Look {}; }
int g_gen = 0;
/*KIT*/
int main(int, char** argv)
{
    int bad = 0;
    g_dir = fs::path(argv[1]) / "game" / "plugins";
    const fs::path kits = imp::kit_dir(), mine = kits / "additem-shirt";
    fs::create_directories(mine);
    const auto all = [&] {
        std::set<std::string> s;
        for (const auto& e : fs::recursive_directory_iterator(argv[1]))
            s.insert(e.path().lexically_relative(argv[1]).string());
        return s;
    };
    fs::create_directories(kits / "live");
    const auto one = [&](const std::string& name, bool fine) {
        char kit[64];
        snprintf(kit, sizeof kit, "%08x", joaat("modmee_imp_shirt_f"));
        std::ofstream(mine / "additem.txt", std::ios::binary) << "item " << name << "\nlabel Shirt\nkit " << kit
            << " modmee_imp_shirt_f\ndonor 0000002a\nsex 2\nfile modmee_imp_shirt_f_a.zdd 16\nmap 1 a 2\nend\n";
        std::vector<PItem> items;
        std::string why;
        const auto before = all();
        const bool taken = plan_read(mine, items, why);
        std::string made, out;
        if (taken)
            live_folder(mine, "shirt", items.at(0).tag);
        for (const auto& s : all())
            if (!before.count(s)) {
                made += (made.empty() ? "" : ", ") + s;
                const fs::path p = s;
                if (p.parent_path() != fs::path("game/plugins/modmee_conv/kit/live"))
                    out = s;
            }
        const bool ok = out.empty() && taken == fine && (fine ? !made.empty() : made.empty() && why.find("folder") != std::string::npos);
        printf("%s item %s: %s\n", ok ? "ok  " : "BAD ", name.c_str(),
               !out.empty() ? ("a folder outside of its place: " + out).c_str() : !taken ? ("refused, " + why).c_str() : made.empty() ? "taken, no folder" : ("taken, " + made).c_str());
        bad += !ok;
    };
    // as our own two makers of kits write them, and as somebody may have named one by hand: nothing changes for them
    for (const char* n : {"a", "f", "m", "jacket 2", "v1.2", "..", "x..y", "Shirt_3 (blue)"})
        one(n, true);
    // out of the folder, or into one that is not there
    for (const char* n : {"..\\x1", "..\\..\\x2", "../../x3", "a\\..\\..\\..\\..\\x4", "..\\../..\\..\\../x5", "\\x6", "a/b", "a\\b", "..\\", "/"})
        one(n, false);
    return bad ? 1 : 0;
}
'''


def reader(text):
    return (cut(text, 'uint32_t joaat(const char* s)\n') + cut(text, 'struct PFile {', '\n};\n') + cut(text, 'struct PMap {', '\n};\n')
            + cut(text, 'struct PItem {', '\n};\n') + cut(text, 'bool plan_read('))


# (there the folder is made in the middle of a longer function)
MAKER = '''
fs::path live_folder(const fs::path&, const std::string& name, const std::string& tag)
{
    struct { std::string tag; } it{tag};
    struct { fs::path dir; } stagedRaw;
    struct { fs::path live; } a;
    const bool cached = false;
    std::error_code ec;
    std::string why;
    return [&]() -> bool {
''' + cut(people, '    const auto live_root = imp::kit_dir() / L"live";\n', '    a.live = live;\n') + '''
        return true;
    }() ? a.live : fs::path();
}
'''
for mark, text in {'/*TRIM*/': cut(core, 'std::string trim(std::string s)\n'),
                   '/*STREAM*/': cut(stream, 'std::vector<std::string> sc_split(') + cut(stream, 'std::string sc_read_file('),
                   '/*LOWER*/': cut(stream, 'std::string lower(std::string s)')}.items():
    CODE = CODE.replace(mark, text)
wrong = []
for name, kit in (('clothes', reader(clothes) + cut(clothes, 'std::filesystem::path live_folder(')), ('people', reader(people) + MAKER)):
    kit = kit.replace('std::filesystem::exists', 'windows::exists').replace('std::filesystem::create_director', 'windows::create_director')
    with tempfile.TemporaryDirectory(prefix='kit-folder-') as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / 'kit.cpp').write_text(CODE.replace('/*KIT*/', kit), encoding='utf-8')
        (tmp / 'world').mkdir()
        subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(SRC), str(tmp / 'kit.cpp'), '-o', str(tmp / 'kit')], check=True)
        r = subprocess.run([str(tmp / 'kit'), str(tmp / 'world')], capture_output=True, text=True, timeout=120)
        print(name + '\n' + (r.stdout + r.stderr[-3000:]).rstrip())
        if r.returncode:
            wrong.append(name)
if wrong:
    sys.exit('FAIL ' + ', '.join(wrong) + ': a name in a kit leads out of its folder, or a good one is refused')
print('PASS a name in a kit never leads out of its folder')
