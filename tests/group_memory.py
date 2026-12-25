"""#51: what a person chosen from a group needs of the game (group_rows).

The game takes a person's pieces only while the outfit they come from is in memory (#113). hold_outfit (creator.inc) keeps a
model with its first outfit there; with somebody chosen from the group it has to keep theirs too and wait for it. And the
clothes a look brings along (person_cloth, other_look.inc) are the ones of the person chosen. Both run here as they are,
over a game that only counts what it is asked for. On a tree without the change the choice is a stand-in, and both fail."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from _street import creator, fn, maybe, part, plugin, src

other = (src / "other_look.inc").read_text()
choice = maybe(plugin, "struct GroupRead {", "std::filesystem::path group_file(")
code = r"""
#include <algorithm>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <map>
#include <set>
#include <string>
#include <tuple>
#include <utility>
#include <vector>
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
struct IdOut { uint32_t kit = 0; };
constexpr uint32_t INVALID_MODEL_ID = 0xFFFFFFFF;
constexpr uint16_t MODEL_REQUEST_INDEX_MASK = 0x3FFF;
double g_now = 100;
bool g_wear_ok = true, g_wd_extra_done = true;
struct { bool hold_again = true; } g_cfg;
uint32_t g_load_over_gen = 0;
void logf(const char*, ...) {}
""" + (choice or r"""
struct GroupRead { uint32_t read = 0; std::vector<uint32_t> kits; };
std::map<uint64_t, GroupRead> g_group_read;
uint32_t group_read_of(uint64_t m) { return g_group_read.count(m) ? g_group_read[m].read : 0; }
""") + r"""
// ---- the game: what it was asked for, and what has come
std::vector<uint32_t> asked;
std::set<uint32_t> here;
uint32_t model_id_of(uint64_t) { return 7; }
std::vector<std::pair<uint32_t, bool>> model_outfits(uint64_t) { return {{0x11, true}, {0x12, true}, {0x17, false}, {0x18, true}}; }
bool model_outfit_id(uint32_t, uint32_t kit, IdOut& o) { o.kit = kit; return true; }
bool model_outfit_loaded(uint32_t, const IdOut& o) { return here.count(o.kit); }
uint16_t request_model_wearing(uint32_t, const IdOut& o) { asked.push_back(o.kit); return uint16_t(o.kit); }
void ol_word_drop(uint16_t& w) { w = 0; }
""" + part(creator, "struct OutfitHold {", "// An outfit asked for only to try it") + r"""
struct { bool exact = false, read_only = false; uint64_t model = 0; std::vector<Item> exact_clothes; } g_ol;
struct PersonRead { std::vector<Item> items; };
int reads = 0;
bool person_load(uint64_t m, PersonRead& r) {  // the record that stands for the model: one garment, named after its person
    ++reads;
    const uint32_t who = group_read_of(m);
    r.items = {{who ? who : 0x1111u, 1}, {0x5, 1}};
    return true;
}
bool ol_clothing(uint32_t h) { return h > 0x10; }
namespace zt { constexpr uint32_t CHILD_ITEMS[] = {0x99}; }
""" + fn(other, "const std::vector<Item>& person_cloth(uint64_t model)\n{") + r"""
int failed = 0;
void check(bool ok, const char* what) { if (!ok) { std::printf("  FAILED: %s\n", what); ++failed; } }
constexpr uint64_t BAR = 0xA1, DINER = 0xB1;
bool was_asked(uint32_t kit) { return std::find(asked.begin(), asked.end(), kit) != asked.end(); }
void fresh() { g_holds.clear(), asked.clear(), here.clear(), g_group_read.clear(); g_now += 100; }
int main() {
    // Nobody chosen: the model with its first outfit and nothing else, as before.
    fresh();
    check(hold_outfit(BAR) == 0 && asked == std::vector<uint32_t>{0x11}, "nobody chosen: only the first outfit is asked for");
    here = {0x11};
    check(hold_outfit(BAR) == 2, "and it is enough");
    // Somebody chosen, and a part copied from another one before.
    fresh();
    g_group_read[BAR] = {0xbeef, {0x17, 0x12}};
    check(hold_outfit(BAR) == 0 && was_asked(0x17), "the outfit of the person chosen is asked for");
    check(was_asked(0x12) && was_asked(0x11), "with the one a part comes from and the first one");
    here = {0x11, 0x12};
    g_now += 1;
    check(hold_outfit(BAR) == 0, "without the outfit of the person chosen their pieces are not asked for yet");
    here = {0x17};
    g_now += 1;
    check(hold_outfit(BAR) == 0, "the first one has to be there too, as before");
    here = {0x11, 0x17};
    check(hold_outfit(BAR) == 2, "with both there it goes on, and the other part does not hold it up");
    const size_t all = asked.size();
    for (int i = 0; i < 600; ++i) g_now += .016, hold_outfit(BAR);
    check(asked.size() == all, "what is there is not asked for again");
    check(hold_outfit(BAR, 0x18) == 0 && asked.back() == 0x18, "an outfit named by the caller is the only one asked for");
    // It never comes: after eight seconds it goes on all the same, as before.
    fresh();
    g_group_read[BAR] = {0xbeef, {0x17}};
    here = {0x11};
    check(hold_outfit(BAR) == 0, "it is waited for");
    g_now += 7;
    check(hold_outfit(BAR) == 0, "still");
    g_now += 2;
    check(hold_outfit(BAR) == 1, "eight seconds at most");
    // Another group is not touched by the choice.
    fresh();
    g_group_read[BAR] = {0xbeef, {0x17}};
    hold_outfit(DINER);
    check(asked == std::vector<uint32_t>{0x11}, "another group: as before");
    // The clothes that come with a look.
    fresh();
    const auto cloth = [](uint64_t m) { const auto& c = person_cloth(m); return c.size() == 1 ? c[0].h : 0; };
    check(cloth(BAR) == 0x1111, "nobody chosen: the clothes of the entry's own person");
    g_group_read[BAR] = {0xbeef, {0x17}};
    check(cloth(BAR) == 0xbeef, "the clothes are the ones of the person chosen");
    g_group_read[BAR] = {0xcafe, {0x12}};
    check(cloth(BAR) == 0xcafe, "and of the next one");
    g_group_read.clear();
    const int before = reads;
    check(cloth(BAR) == 0x1111 && reads == before, "the entry again: its own person, without a new read");
    std::printf("%d failed\n", failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    exe = Path(tmp) / "memory"
    exe.with_suffix(".cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", str(exe) + ".cpp", "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=20)
print("PASS the outfits of the people chosen from a group stay in memory, and their clothes are theirs")
