"""Body controls that stand in a file reach the game only when they can be a body.

A person's record, a shared character, a saved look and the files of the two main characters hold body controls as numbers,
and they went into the game as they stood there: 1e30 as well, from some files even what is no number. The game's own lie
between -1 and 2. Such a value is left out, everything else in the file counts, and one file never brings more than 2000.
The readers are the real ones (plugin.cpp, impex.inc, creator.inc, core/snapshot.hpp), the game is made up.
"""
from pathlib import Path
import subprocess, tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
plugin, creator, impex = ((src / n).read_text() for n in ("plugin.cpp", "creator.inc", "impex.inc"))


def part(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


code = r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>
#include "core/document.hpp"
#include "core/npc_variant.hpp"
#include "core/snapshot.hpp"
#include "impex_fmt.h"
namespace fs = std::filesystem;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
constexpr int WD_N = 43;
constexpr float CC_MIN_SIZE = 0.8f, CC_MAX_SIZE = 1.2f;
FILE* _wfopen(const char* p, const wchar_t* m) { return std::fopen(p, m[0] == L'r' ? "rb" : "wb"); }
int DeleteFileW(const char* p) { return std::remove(p) == 0; }
void logf(const char*, ...) {}
fs::path g_dir = "plugins";
struct { uint64_t src_model = 0; } g_cfg;
bool src_default() { return true; }
#define MM_SRC L"modmee_src_"
std::vector<std::pair<uint32_t, float>> g_lucia_dofs, g_src_dofs;
""" + part(plugin, "std::filesystem::path src_file(const wchar_t* kind)", "#ifdef MODMEE_LOCAL_GARMENTS\nnamespace inkpair") + r"""
bool src_adult(const std::vector<Item>&, uintptr_t, uint64_t, std::string&, float = -1.f) { return true; }  // (its own tests)
bool model_child(uint64_t) { return false; }
""" + part(plugin, "struct PersonRead {", "// One model can be many people") + r"""
uint32_t group_read_of(uint64_t) { return 0; }
fs::path group_file(uint64_t, uint32_t) { return {}; }
struct GroupOwn { explicit GroupOwn(uint64_t) {} ~GroupOwn() {} };
bool person_known(uint64_t m) { return fs::exists(person_file(m)); }
""" + fn(plugin, "bool person_load(uint64_t model, PersonRead& r") + fn(impex, "bool ix_rec_ensure(") + r"""
struct WearSet {};
bool wd_read_line(const char* l, WearSet&) { return !strncmp(l, "wear", 4); }
""" + part(creator, "struct NpcEdit {", "std::vector<NpcEdit> g_npc_edits;") + r"""
namespace variants {
using Look = modmee::npc::Look<Item>;
bool acceptable(const Look&) { return true; }
std::vector<std::pair<uint32_t, float>> supported_controls(const Look& x) { return {x.controls.begin(), x.controls.end()}; }
}
""" + fn(creator, "bool npc_read(const std::filesystem::path& f, NpcEdit& e)") + r"""
std::vector<std::pair<uint32_t, float>> other_story(uint32_t who) {  // the main character who is not Lucia, as start_tick reads him
    std::vector<std::pair<uint32_t, float>> other;
    wchar_t fn[48];
""" + part(plugin, '    swprintf(fn, 48, L"modmee_shape_%08x.txt", who);'.strip(), "if (who == PERSCHAR_JASON && !valid_story_controls(other)) other.clear();") + r"""
    return other;
}
std::vector<std::pair<uint32_t, float>> kept_base(uint32_t who) {  // what "edit a person of the world" was made against, as pe_tick reads it
    wchar_t fn[48];
    swprintf(fn, 48, L"modmee_shape_%08x.txt", who);
""" + part(creator, "            std::vector<std::pair<uint32_t, float>> filed;", "            if (filed.size() >= 20)") + r"""
    return filed;
}
int bad = 0, good = 0;
#define TELL(ok, what) ((ok) ? void(++good) : (++bad, void(printf("FAILED: %s\n", what))))
using List = std::vector<std::pair<uint32_t, float>>;
bool sound(const List& l) { return std::all_of(l.begin(), l.end(), [](auto& x) { return std::isfinite(x.second) && std::fabs(x.second) <= 100.f; }); }
bool has(const List& l, uint32_t id, float v) { return std::any_of(l.begin(), l.end(), [&](auto& x) { return x.first == id && std::fabs(x.second - v) < 1e-5f; }); }
void put(const fs::path& f, const std::string& t) { std::ofstream(f, std::ios::binary) << t; }
// what a file can say instead of a body: in the middle of rows that are right
const char* const MADE_UP[] = {"1e30", "-1e30", "1e999", "nan", "inf", "-inf", "100.5", "3.4e38"};
std::string rows(const char* key, int n = 24) {
    std::string t;
    char b[64];
    for (int i = 1; i <= n; ++i) {
        snprintf(b, sizeof b, "%s%08x %.6f\n", key, i, i % 3 ? i * 0.04 : -0.282767);
        t += b;
        if (i <= 8) t += std::string(key) + "000000" + (i < 8 ? "a" + std::to_string(i) : std::string("a8")) + " " + MADE_UP[i - 1] + "\n";
    }
    return t;
}
bool whole(const List& l, int n = 24) {
    int k = 0;
    for (int i = 1; i <= n; ++i) k += has(l, i, i % 3 ? i * 0.04f : -0.282767f);
    return k == n && int(l.size()) == n && sound(l);
}
int main() {
    fs::create_directories(g_dir / "modmee_people");
    const std::string plain = "person 00000000000000a1 1.700000 1.000000\nitem 00000001 00000001\nitem 00000002 00000001\nitem 00000003 00000001\n";

    // the look's own file, hers and the other main character's
    put(shape_file(), rows(""));
    load_shape();
    TELL(whole(g_src_dofs), "the look's body file: made-up values reach the game");
    put(lucia_shape_file(), rows(""));
    TELL(lucia_shape_load() && whole(g_lucia_dofs), "Lucia's own body file: made-up values reach the game, or the right ones are lost with them");
    put(g_dir / "modmee_shape_072b3ff4.txt", rows(""));
    TELL(whole(other_story(0x072B3FF4)), "Jason's own body file: made-up values reach the game");
    TELL(whole(kept_base(0x072B3FF4)), "the body a person's edit was made against: made-up values reach the game");
    {
        std::string t;
        for (int i = 0; i < 60000; ++i) t += "00000001 0.5\n";
        put(shape_file(), t);
        load_shape();
        TELL(g_src_dofs.size() <= 2000, "the look's body file: 60000 rows are written to her in every picture");
    }

    // the record of a person
    PersonRead r;
    put(person_file(0xa1), plain + rows("dof ") + "sure 1\n");
    TELL(person_load(0xa1, r) && r.sure && whole(r.dofs), "a person's record: made-up values reach the game");

    // a character somebody shares: the record of the one whose look they wear comes in with it, and stays
    ix::File f;
    std::string rec = plain;
    rec.replace(rec.find("a1"), 2, "b2");
    std::string text = "modmee character 1\nkind person\nsex female\nname Shared\nmodel 00000000000000c3\n---\nmodel 00000000000000c3\nlook 00000000000000b2\nctl 00000001 0.5\nrec ";
    for (const char c : rec + rows("dof ", 24)) text += c, text += c == '\n' ? "rec " : "";
    text.resize(text.size() - 4);
    const bool in = ix::parse(text, f, [](uint32_t) { return true; });
    std::string why;
    TELL(in, ("the shared character is not read: " + f.why).c_str());
    if (in) {
        TELL(ix_rec_ensure(f, 0xb2, why), "the shared character's record is refused as a whole");
        TELL(person_load(0xb2, r) && whole(r.dofs), "a shared character: made-up values of its record reach the game");
        std::ifstream kept(person_file(0xb2));
        std::string l;
        List on_disk;
        unsigned id;
        float v;
        while (std::getline(kept, l))
            if (sscanf(l.c_str(), "dof %x %f", &id, &v) == 2) on_disk.emplace_back(id, v);
        TELL(whole(on_disk), "a shared character: its made-up values are kept on this PC");
    }

    // what was saved for a person of the world
    NpcEdit e;
    put(g_dir / "modmee_npc.txt", "model 00000000000000a1\nsize 1.0\n" + rows("ctl "));
    TELL(npc_read(g_dir / "modmee_npc.txt", e) && e.model == 0xa1 && whole(e.ctl), "a person edited for the world: made-up values reach the game");

    // the look worn over a start and the main character standing in the world: what is no number refuses the file as before
    using S = modmee::Snapshot<Item>;
    S s;
    const std::string look = "model a1\nitem 1 1\nown 2 1\ndof 7 0.5\n", world = "size 1.02\nitem 3 1\nctl 7 0.5\n";
    TELL(S::parse(S::seal(S::Kind::Look, 5, look + "dof 8 1e30\ndof 9 -1e30\ndof a 100.5\ndof b 0.25\n"), S::Kind::Look, 5, s) && s.controls.size() == 2 && sound(s.controls),
         "the look worn over a start: made-up values reach the game");
    TELL(S::parse(S::seal(S::Kind::World, 5, world + "ctl 8 3.4e38\nctl b 0.25\n"), S::Kind::World, 5, s) && s.controls.size() == 2 && sound(s.controls),
         "the main character in the world: made-up values reach the game");
    TELL(!S::parse(look + "dof 8 inf\n", S::Kind::Look, 5, s) && !S::parse(look + "dof 8 nan\n", S::Kind::Look, 5, s), "what is no number is taken now");
    printf("%s: %d checks of body values in files are right, %d are not\n", bad ? "FAIL" : "PASS", good, bad);
    return bad != 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "body_values"
    (Path(tmp) / "body_values.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-I", src, "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    Path(tmp) / "body_values.cpp", "-o", exe], check=True)
    subprocess.run([exe], cwd=tmp, check=True)
