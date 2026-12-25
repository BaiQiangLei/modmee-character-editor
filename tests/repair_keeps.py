"""Repair body leaves Jason his beard, its colour and his tattoos, and Lucia her tattoos (repair_keeps_beard, 0.42.7).

The body repair's own tick (story_repair.inc) runs on the small game of story_visibility.cpp, once for each case below. What the game
has written down for the character stands in `stored`. The pieces are real ones: the beard and the tattoos that went in our game test
of 0.42.6, and the beard colour of a player's log of 0.31.5. For a piece whose place no table knows (046eb6da, b7b070c5, the colours),
the small game says one."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'source/src'
fixture = (root / 'tests/story_visibility.cpp').read_text().split('int main()')[0]


def swap(a, b):
    global fixture
    assert fixture.count(a) == 1, a
    fixture = fixture.replace(a, b)


swap('uint32_t wd_slot(uint32_t) { return 0; }', r'''
struct Known { uint32_t place; int kind; bool shop; };
std::map<uint32_t, Known> known = {
    // a full beard of the salon, in five places; the fresh game's stubble has pieces in three of them
    {0x046eb6da, {0x44d2709f, 33, false}}, {0x10db4714, {0x2b7f9bc8, 33, false}}, {0x73c1edb8, {0x83a664e7, 33, false}},
    {0xb7b070c5, {0x5e000001, 33, false}}, {0xe98904df, {0x1bf7abf8, 33, false}},
    {0x57a81e4c, {0x5e000002, 34, true}}, {0x922b201d, {0x5e000002, 34, false}},  // colours of a beard
    {0x4269fe3d, {0x5e000003, 38, false}}, {0x6797a21c, {0x5e000003, 38, false}},  // tattoos no shop lists, two in one place
    {0xb5bcdc10, {0x5e000004, 38, false}}, {0xd6747a85, {0x5e000005, 38, false}},
    {0x5e10000a, {0x5e000006, 38, true}},   // a tattoo of the game's shops
    {0x5e10000b, {0x44d2709f, 33, true}},   // another beard of the salon, one piece
    {0x5e10000c, {0x44d2709f, 33, false}}, {0x5e10000d, {0x5e000002, 34, false}}, {0x5e10000e, {0x5e000006, 38, false}},  // somebody else's
    {0x8580b9d6, {0x44d2709f, 33, false}}, {0x5d08bce5, {0x83a664e7, 33, false}}, {0x55a08b23, {0x2b7f9bc8, 33, false}},
};
uint32_t wd_slot(uint32_t h) { const auto i = known.find(h); return i == known.end() ? 0 : i->second.place; }''')
swap('int wd_kind_of(uint32_t) { return -1; }', 'int wd_kind_of(uint32_t h) { const auto i = known.find(h); return i == known.end() ? -1 : i->second.kind; }')
swap('bool wd_piece_of_item(uint32_t) { return false; }', 'bool wd_piece_of_item(uint32_t h) { const auto i = known.find(h); return i != known.end() && i->second.shop; }')
swap('bool enabled=false, body_meshes=true;', 'bool enabled=false, body_meshes=true, repair_keeps_beard=true;')
swap('void logf(const char*,...) {}', '''#include <cstdarg>
std::string log_text;
void logf(const char* f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); log_text += b; log_text += '\\n'; }''')
swap('#include "story_repair.inc"\n', '''constexpr uint32_t ORIG_APPEARANCE = 0x3db5f65a;
List stored;  // what the game has written down
List orig_stored(uint32_t who, uint32_t key) { assert(who == g_who_played && key == ORIG_APPEARANCE); return stored; }
#include "story_repair.inc"
#if __has_include("repair_keeps.inc")
#include "repair_keeps.inc"
#endif
''')

code = fixture + r'''
using namespace story_body;
const List SHIRT{{0x18cd978d, base}, {0xdc09f658, 0x1e2f0834}};
const List FULL{{0x046eb6da, base}, {0x10db4714, base}, {0x73c1edb8, base}, {0xb7b070c5, base}, {0xe98904df, base}};
const List COLOUR{{0x57a81e4c, base}}, INKS{{0x4269fe3d, base}, {0x6797a21c, base}, {0xb5bcdc10, base}, {0xd6747a85, base}};
const List CHINS{{0x8580b9d6, base}, {0x5d08bce5, base}, {0x55a08b23, base}};
int checks, bad;
void want(bool ok, const std::string& what) { ++checks; if (!ok) ++bad; printf("%s %s\n", ok ? "  ok  " : "FAILED", what.c_str()); }
List operator+(List a, const List& b) { a.insert(a.end(), b.begin(), b.end()); return a; }
List operator-(List a, const List& b) { std::erase_if(a, [&](Item i) { return contains(b, i.h); }); return a; }
bool all(const List& l, const List& of) { return std::all_of(of.begin(), of.end(), [&](Item i) { return std::count(l.begin(), l.end(), i) == 1; }); }
bool none(const List& l, const List& of) { return std::none_of(of.begin(), of.end(), [&](Item i) { return contains(l, i.h); }); }
// a body of the table: a fresh game's, without clothes
List body(uint32_t who) { List l; if (who == PERSCHAR_JASON) for (auto p : jason) l.push_back({p.h, p.variant}); else for (auto p : lucia) l.push_back({p.h, p.variant}); return l; }
List bare(List l) { std::erase_if(l, [](Item i) { return essential(place(i.h)); }); return l; }
// one repair of what he wears, by the button or by itself; gives what he wears after it
List repaired(uint32_t who, List on, List written, bool by_hand, bool look = false)
{
    g_story_fix = {}; g_gt_game.clear(); ++g_load_over_gen; g_story_manual = 0; log_text.clear();
    g_who_played = g_cc_who = who; model = who == PERSCHAR_LUCIA ? g_lucia_model : CC_DOLL_JASON;
    g_cfg.enabled = false; if (!look) g_ol = {}, g_src_items.clear();
    worn = on; app = on; stored = written; alpha = 255; visible = 1; cut = refused = lost = waiting = false;
    const int before = writes;
    if (by_hand) { gt_note_game(who, on, true); advance(60); story_request(who); }
    else { gt_note_game(who, on, true); ++g_story_dresses; }
    advance(80);
    const bool whole = own(who, inspect(worn));
    want(writes == before + 1 && whole, "    (one repair, a whole body of his or her own)");
    return worn;
}
int main()
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    constexpr auto J = PERSCHAR_JASON, L = PERSCHAR_LUCIA;
    const List smooth = body(J) - CHINS, his = smooth + FULL + COLOUR + INKS;  // Jason with a full beard: none of the stubble
    const List hers = body(L) + INKS;
    puts("Jason with a full beard, its colour and four tattoos that no shop lists; the game has all of it written down");
    for (bool by_hand : {true, false}) {
        const auto on = by_hand ? his : bare(his);  // by itself: the game's outfit has lost his eyes, head, torso and legs
        const auto r = repaired(J, SHIRT + on, his, by_hand);
        const std::string how = by_hand ? "Repair body: " : "the repair by itself: ";
        want(all(r, FULL), how + "the whole beard stays"); want(all(r, COLOUR), how + "its colour stays"); want(all(r, INKS), how + "all four tattoos stay");
        want(none(r, CHINS), how + "no stubble of a fresh game"); want(all(r, SHIRT), how + "his clothes stay");
        want(orig_sorted(r) == orig_sorted(SHIRT + his), how + "nothing else is new, nothing else is gone");
        want(log_text.find("repair_keeps_beard=1, GUESS, not tried in the game yet") != std::string::npos, how + "the log says so");
    }
    puts("the outfit the repair starts from has clothes only");
    { const auto r = repaired(J, SHIRT + bare(body(J)) - CHINS, his, false); want(all(r, FULL + COLOUR + INKS) && none(r, CHINS), "beard, colour and tattoos come from what the game has written down"); }
    puts("the colour of a player's beard (log of 0.31.5): it went with Repair body, the stubble came");
    { const List mine = body(J) - List{{0x8580b9d6, base}} + List{{0x922b201d, base}}; const auto r = repaired(J, SHIRT + mine, mine, true);
      want(all(r, {{0x922b201d, base}}), "the colour stays"); want(none(r, {{0x8580b9d6, base}}) && orig_sorted(r) == orig_sorted(SHIRT + mine), "he looks as before"); }
    puts("he wears the stubble that an earlier repair gave him");
    { const auto r = repaired(J, SHIRT + body(J), his, true); want(all(r, FULL + COLOUR + INKS) && none(r, CHINS), "his beard and his tattoos are back"); }
    puts("somebody else's beard, colour and tattoo were left on him; the game has his own look written down");
    { const List theirs{{0x5e10000c, base}, {0x5e10000d, base}, {0x5e10000e, base}};
      auto r = repaired(J, SHIRT + smooth + theirs, his, true); want(none(r, theirs), "they go"); want(all(r, FULL + COLOUR + INKS) && none(r, CHINS), "his own come back");
      r = repaired(J, SHIRT + smooth + theirs, body(J), true); want(none(r, theirs) && orig_sorted(r) == orig_sorted(SHIRT + body(J)), "a Jason of a fresh game: they go, and he has his stubble");
      r = repaired(J, SHIRT + smooth + theirs, {}, true); want(none(r, theirs) && orig_sorted(r) == orig_sorted(SHIRT + body(J)), "not known what the game has: they go too"); }
    puts("he has just bought another beard: the game has not written it down yet");
    { const List fresh{{0x5e10000b, base}}; const auto r = repaired(J, SHIRT + smooth + fresh + COLOUR + INKS, his, true);
      want(all(r, fresh + COLOUR + INKS), "the new one stays"); want(none(r, FULL + CHINS), "nothing of the old one comes on top of it");
      g_old.insert(0x5e10000b); const auto s = repaired(J, SHIRT + smooth + fresh + COLOUR + INKS, his, true); g_old.clear();
      want(none(s, fresh) && all(s, FULL), "but a beard that is known from another person's outfit is not taken for his"); }
    puts("a tattoo of a shop, just bought");
    { const List fresh{{0x5e10000a, base}}; const auto r = repaired(J, SHIRT + his + fresh, his, true); want(all(r, fresh + FULL + COLOUR + INKS), "it stays, with the others"); }
    puts("shaved at the barber's: the game has no beard and no stubble for him");
    { const auto r = repaired(J, SHIRT + smooth, smooth, true); want(orig_sorted(r) == orig_sorted(SHIRT + smooth), "he stays shaved"); }
    puts("what the game has written down is no body of his own, or cannot be read");
    for (const List& w : {List{}, bare(his), his - List{{0x1ffa54dc, base}} + List{{0xda41b1ae, base}}}) {
        const auto r = repaired(J, SHIRT + body(J) - COLOUR, w, true); want(orig_sorted(r) == orig_sorted(SHIRT + body(J)), "nothing is taken from it"); }
    puts("a whole look is on, and its body is lost");
    { g_ol.who = J; g_ol.st = OlState::On; g_ol.items = List{{0xda41b1ae, base}, {0x806b7d17, base}, {0x2d338191, base}} + FULL;
      const auto r = repaired(J, SHIRT + bare(his), his, false, true); want(all(r, FULL + COLOUR + INKS), "he gets his own body with his own beard, also when the look has the same one"); g_ol = {}; }
    puts("Lucia");
    { auto r = repaired(L, SHIRT + hers, hers, true); want(orig_sorted(r) == orig_sorted(SHIRT + hers), "her tattoos stay");
      r = repaired(L, SHIRT + body(L), hers + FULL, true); want(all(r, INKS) && none(r, FULL + CHINS), "a beard is no business of hers"); }
    puts("repair_keeps_beard=0");
    { g_cfg.repair_keeps_beard = false; const auto r = repaired(J, SHIRT + his, his, true); g_cfg.repair_keeps_beard = true;
      want(orig_sorted(r) == orig_sorted(SHIRT + body(J)) && log_text.find("repair_keeps_beard") == std::string::npos, "as 0.42.6: the body of a fresh game"); }
    printf("repair_keeps: %d of %d checks passed\n", checks - bad, checks);
    return bad != 0;
}
'''

plugin = (src / 'plugin.cpp').read_text()
wired = [('plugin.cpp reads the part in after the repair', '#include "repair_keeps.inc"' in plugin and
          plugin.index('#include "orig.inc"') < plugin.index('#include "story_repair.inc"') < plugin.index('#include "repair_keeps.inc"')),
         ('the repair asks it, once, for the outfit it puts on', (src / 'story_repair.inc').read_text().count('if (g_repair_keeps) g_repair_keeps(who, cur, want);') == 1)]
failed = 0
for what, ok in wired:
    print('  ok  ' if ok else 'FAILED', what)
    failed += not ok
with tempfile.TemporaryDirectory() as d:
    cpp = Path(d) / 'repair_keeps.cpp'
    exe = Path(d) / 'repair_keeps'
    cpp.write_text(code)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-unused-variable', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=undefined', '-I', str(src), str(cpp), '-o', str(exe)], check=True)
    failed += subprocess.run([str(exe)]).returncode != 0
sys.exit(failed != 0)
