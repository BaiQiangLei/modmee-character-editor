"""Anatomy on every body (anatomy.inc bn_dress + bare.inc picks). Runs the shipped code against the real
layer tables (zrox_bare.hpp, female_colours.inc, male_colours.inc, zrox_tables.hpp) with synthetic bodies and lists:
women's looks get nipples + lower layer + pubic hair, men's looks the male piece nearest their tone (next tone when the
game refuses one), the per-character choice (as the body / penis / vulva), own bodies left alone by default, children
never touched, give-up after 20 s, Scenes' layers carried. Then checks the wiring (call sites, ini, F5 rows, CMake)."""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root/'source/src'
bare = (src/'bare.inc').read_text()
anat = (src/'anatomy.inc').read_text()
plugin = (src/'plugin.cpp').read_text()


def part(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def fn(text, start):
    return part(text, start, '\n}\n') + '\n}\n'


# ---- fixtures picked from the real tables ------------------------------------------------------------------------------
tables = (src/'zrox_tables.hpp').read_text()
zb = (src/'zrox_bare.hpp').read_text()
fem = (src/'female_colours.inc').read_text()
male = (src/'male_colours.inc').read_text()


def arr(name, text):
    body = text[text.index(name + '['):]
    body = body[body.index('{') + 1:body.index('};')]
    return [int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]+)u', body)]


upper_parts, lower_parts = set(arr('BODY_UPPER', tables)), set(arr('BODY_LOWER', tables))
child = arr('CHILD_ITEMS', tables)
match = [(int(a, 16), int(b, 16)) for a, b in re.findall(r'\{0x([0-9A-F]+)u,0x([0-9A-F]+)u\}', zb.split('BARE_MATCH')[1].split('};')[0])]
flayer = {int(h, 16): int(z) for h, z in re.findall(r'\{0x([0-9a-f]+)u, (\d),', fem)}
up_pair = next((a, b) for a, b in match if a in upper_parts and flayer.get(b) == 1)
low_pair = next((a, b) for a, b in match if a in lower_parts and flayer.get(b) == 0)
skin = [(int(h, 16), int(v, 16), int(p), int(r), int(g), int(b)) for h, v, p, r, g, b in
        re.findall(r'\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (-?\d+), (\d+), (\d+), (\d+)\}', male.split('BN_SKIN')[1])]
donors = [(int(h, 16), int(v, 16), int(r), int(g), int(b)) for h, v, p, r, g, b in
          re.findall(r'\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (-?\d+), (\d+), (\d+), (\d+)\}', male.split('BN_DONORS')[1].split('};')[0])]
# a dark lower-body tone with a single, unambiguous row: the nearest donor is not Jason's base
dark = None
for h, v, p, r, g, b in skin:
    rows = [s for s in skin if s[0] == h]
    if p == 0 and len(rows) == 1 and r + g + b < 260:
        dark = (h, v, r, g, b)
        break
assert dark, 'no dark lower-body row in BN_SKIN'
d2 = lambda d: (d[2] - dark[2])**2 + (d[3] - dark[3])**2 + (d[4] - dark[4])**2
best = min(donors, key=d2)
second = min((d for d in donors if d[0] != best[0]), key=d2)
plain_v = 0x44E21C90

# ---- the program ------------------------------------------------------------------------------------------------------
code = r'''
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>
#include <iterator>
#include <mutex>
#include <atomic>
#include <set>
#include <map>
#include <cassert>
#include "zrox_tables.hpp"
#include "zrox_bare.hpp"
#include "male_colours.inc"
#include "female_colours.inc"
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item& o) const { return h == o.h && v == o.v; } };
template <size_t N> bool in(const uint32_t (&a)[N], uint32_t h) { return std::binary_search(a, a + N, h); }
bool contains(const std::vector<Item>& v, uint32_t h) { return std::any_of(v.begin(), v.end(), [&](const Item& i) { return i.h == h; }); }
constexpr uint32_t PERSCHAR_LUCIA = 0xD058819Fu, PERSCHAR_JASON = 0x072B3FF4u, OUTFIT_MAX_ITEMS = 255, INVALID_MODEL_ID = 0x3FFFFF;
constexpr uint64_t DEFAULT_SOURCE_MODEL = 0x95460BFDB3907738ull;
double g_now = 0.0;
int wd_kind_of(uint32_t h){return h==0xace01?1:h==0xace02?10:h==0xace03?8:-1;}
bool wd_full_body(int k){return k==8;}
std::vector<std::string> g_lines;
void logf(const char* f, ...) { char b[1024]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_lines.push_back(b); }
struct Cfg { bool enabled = false, body_meshes = true, bare_copies = true, still_layers = true; uint64_t src_model = 0; int anatomy[2] = {0, 0}; } g_cfg;
std::map<uint64_t, int> g_sex;
int wd_sex_of_model(uint64_t m) { auto i = g_sex.find(m); return i == g_sex.end() ? 0 : i->second; }
bool full_pick(uint32_t, uint64_t) { return false; }
bool g_bs_on = false; struct { uint64_t model = 0; uint32_t who = 0; } g_bs;
bool g_ol_on = false; struct { uint32_t who = 0; uint64_t model = 0; } g_ol;
bool ol_on() { return g_ol_on; }
struct IdOut { uint32_t v[2]{1, 1}; };
bool model_outfit_loaded(uint32_t, const IdOut&) { return true; }
std::set<uint32_t> g_refuse;  // items the game will not take
bool g_busy = false;  // no outfit list free (bn_ask -1)
uint32_t coll_new() { return g_busy ? 0xFFFFFFFFu : 7; }
bool coll_valid(uint32_t c) { return c == 7; }
bool coll_insert(uint32_t, uint32_t h, uint32_t) { return !g_refuse.count(h); }
void coll_release(uint32_t) {}
int g_tag = 0;
int bn_tag_on(uint64_t) { return g_tag; }
void bn_tag_set(uint64_t, bool on) { g_tag = on; }
struct Site { uint32_t rva; std::vector<uint8_t> bytes; };
namespace body_preset { bool body_of(uint32_t, int&, uint64_t&) { return false; } }  // bodysteal (body_presets.inc): no stolen body here
''' + part(bare, 'bool bn_sorted(', 'constexpr uint32_t RVA_BN_TAG_SET') \
    + part(bare, 'bool g_bn_tag_pending', 'void bn_tick()') \
    + fn(bare, 'int bn_ask(') + fn(bare, 'bool bn_insertable(') \
    + part(bare, 'constexpr uint64_t BN_STORY_LUCIA', '// ---- Naked puts') \
    + part(bare, 'bool bn_owner_loaded(', 'bool bn_story_owner(') \
    + part(bare, 'bool bn_layer_ready(', "// Adds the body's layers") \
    + part(anat, 'std::mutex g_bn_mx;', '// bn_tick: while a list') + r'''
using L = std::vector<Item>;
bool has(const L& w, uint32_t h) { return contains(w, h); }
int count_of(const L& w, uint32_t h) { return int(std::count_if(w.begin(), w.end(), [&](const Item& i) { return i.h == h; })); }
int males(const L& w) { return int(std::count_if(w.begin(), w.end(), [](const Item& i) { return bn_male_layer(i.h); })); }
int ours(const L& w) { return int(std::count_if(w.begin(), w.end(), [](const Item& i) { return bn_ours(i.h); })); }
void reset() { g_cfg = Cfg{}; g_bn_key = ~0ull; g_bn_miss.clear(); g_bn_gaveup.clear(); g_bn_no.clear(); g_bn_never.clear(); g_bn_put_own.clear(); g_refuse.clear(); g_busy = false; g_lines.clear(); g_now = 100; g_bn_copy_low = false; g_bn_low_on = false; g_bs_on = false; g_ol_on = false; }
int main()
{
    const uint32_t UP_PART = @UP_PART@, UP_LAYER = @UP_LAYER@, LOW_PART = @LOW_PART@, LOW_LAYER = @LOW_LAYER@;
    const uint32_t DARK = @DARK@, DARK_V = @DARK_V@, BEST = @BEST@, SECOND = @SECOND@, SHIRT = 0x12345678u, PV = zb::PLAIN_VARIANT;
    const uint64_t WOMAN = 0x1111, MAN = 0x2222;
    g_sex[WOMAN] = 1; g_sex[MAN] = 2;
    // every layer owner held (the tick asked for them)
    for (const auto& p : zb::BARE_OWNERS) { BnOwner o; o.name = p.b; o.word = 1; g_bn_owners.push_back(o); }
    g_bn_state = 1;
    int checks = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); for (auto& l : g_lines) printf("  log: %s\n", l.c_str()); return 1; } ++checks; } while (0)

    for(auto clothes:{L{{UP_PART,PV},{LOW_PART,PV},{0xace01,PV},{0xace02,PV}},
                      L{{UP_PART,PV},{LOW_PART,PV},{0xace03,PV}}}){
        reset();
        const auto prior=clothes.size();
        bn_dress(clothes,nullptr,PERSCHAR_LUCIA,1,WOMAN,"clothed");
        CHECK(clothes.size()==prior && !g_bn_copy_low && !g_bn_low_on);
    }
    // 1. a woman's look on Lucia, naked parts in the list: nipples (same skin texture), lower layer, pubic hair; no male piece
    reset();
    L w{{UP_PART, PV}, {LOW_PART, PV}, {SHIRT, 0}};
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(has(w, UP_LAYER) && has(w, LOW_LAYER) && has(w, BN_HAIR) && males(w) == 0);
    CHECK(g_bn_copy_low && g_bn_low_on);
    CHECK(!g_lines.empty() && g_lines.back().find("anatomy: Become (a person's look, a woman's body, lower: as the body)") == 0);
    // ... run again with the same list: nothing added twice
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(count_of(w, UP_LAYER) == 1 && count_of(w, LOW_LAYER) == 1 && count_of(w, BN_HAIR) == 1);

    // 2. a man's look (dark skin) on Jason: the male piece nearest his tone, nothing female
    reset();
    w = {{DARK, DARK_V}, {SHIRT, 0}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(has(w, BEST) && males(w) == 1 && !has(w, BN_HAIR) && !bn_lower_in(w));
    // 3. the game refuses that tone: the next nearest goes on
    reset();
    g_refuse.insert(BEST);
    w = {{DARK, DARK_V}, {SHIRT, 0}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(!has(w, BEST) && has(w, SECOND) && males(w) == 1);
    // ... every tone refused: nothing, and no crash
    reset();
    for (const auto& d : BN_DONORS) g_refuse.insert(d.item);
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(males(w) == 0 && w.size() == 1);

    // 4. own bodies with "as the body": untouched (Lucia's and Jason's already have theirs)
    reset();
    w = {{UP_PART, PV}, {LOW_PART, PV}, {0x7D49E472u, PV}};
    L before = w;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, 0, "own");
    CHECK(w == before);
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, 0, "own");
    CHECK(w == before);

    // 5. Lucia's own body, choice penis: a male piece goes on; her own pubic hair stays (it is hers)
    reset();
    g_cfg.anatomy[0] = 1;
    w = {{LOW_PART, PV}, {BN_HAIR, PV}};
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, 0, "own");
    CHECK(males(w) == 1 && has(w, BN_HAIR));
    // ... choice vulva on her own body = her body already: untouched
    reset();
    g_cfg.anatomy[0] = 2;
    w = {{LOW_PART, PV}};
    before = w;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, 0, "own");
    CHECK(w == before);
    // ... 12-15: penis on, then back to vulva / as the body - the
    //     man's piece comes off; her own lower layer and pubic hair stay
    for (int back : {2, 0}) {
        reset();
        g_cfg.anatomy[0] = 1;
        w = {{LOW_PART, PV}, {BN_HAIR, PV}};
        bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, 0, "slider back");
        CHECK(males(w) == 1);
        g_cfg.anatomy[0] = back;
        const L cur = w;
        bn_dress(w, &cur, PERSCHAR_LUCIA, 1, 0, "slider back");
        CHECK(males(w) == 0 && has(w, LOW_PART) && has(w, BN_HAIR) && !g_lines.empty() && g_lines.back().find("-") != std::string::npos);
    }
    // ... Jason's own body: vulva on, then back to as the body - the women's lower layer comes off
    reset();
    g_cfg.anatomy[1] = 2;
    w = {{DARK, DARK_V}, {0x7D49E472u, PV}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, 0, "slider back");
    CHECK(bn_lower_in(w));
    g_cfg.anatomy[1] = 0;
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, 0, "slider back");
    CHECK(!bn_lower_in(w));

    // 6. Jason's own body, choice vulva: his male piece comes off, a women's lower layer + pubic hair go on
    reset();
    g_cfg.anatomy[1] = 2;
    w = {{DARK, DARK_V}, {0x7D49E472u, PV}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, 0, "own");
    CHECK(males(w) == 0 && bn_lower_in(w) && has(w, BN_HAIR) && g_bn_low_on);
    CHECK(g_lines.back().find("-7d49e472") != std::string::npos);

    // 7. a woman's look with choice penis: her lower layer and pubic hair come off, nipples stay, a male piece goes on
    reset();
    g_cfg.anatomy[0] = 1;
    w = {{UP_PART, PV}, {LOW_PART, PV}, {LOW_LAYER, PV}, {BN_HAIR, PV}};
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(!bn_lower_in(w) && !has(w, BN_HAIR) && has(w, UP_LAYER) && males(w) == 1);
    // 8. a man's look with choice vulva: no male piece, the women's lower layer nearest his tone + pubic hair
    reset();
    g_cfg.anatomy[1] = 2;
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(males(w) == 0 && bn_lower_in(w) && has(w, BN_HAIR));
    CHECK(!std::any_of(w.begin(), w.end(), [](const Item& i) { return bn_female_layer(i.h, 1); }));  // no nipples on a man

    // 9. anything from a child's wardrobe: nothing at all, also when only the worn list has it
    reset();
    w = {{@CHILD@u, 0}, {UP_PART, PV}, {LOW_PART, PV}};
    before = w;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(w == before);
    w = {{UP_PART, PV}, {LOW_PART, PV}};
    before = w;
    L kid{{@CHILD@u, 0}};
    bn_dress(w, &kid, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(w == before);

    // 10. bare_copies=0: people's looks get nothing by themselves; the choice still goes
    reset();
    g_cfg.bare_copies = false;
    w = {{UP_PART, PV}, {LOW_PART, PV}};
    before = w;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(w == before);
    g_cfg.anatomy[0] = 1;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(males(w) == 1 && !has(w, UP_LAYER));

    // 11. layer models not held yet / switched off / unknown sex / empty list / full list: nothing
    reset();
    g_bn_state = 0;
    w = {{UP_PART, PV}, {LOW_PART, PV}};
    before = w;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(w == before);
    g_bn_state = 1;
    g_bn_on = 0;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(w == before);
    g_bn_on = 1;
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 0, WOMAN, "Become");
    CHECK(w == before);
    L empty;
    bn_dress(empty, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(empty.empty());
    L full(OUTFIT_MAX_ITEMS - 2, Item{SHIRT, 0});
    full[0] = {UP_PART, PV};
    const size_t n = full.size();
    bn_dress(full, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(full.size() == n);

    // 12. give-up: a layer the body does not show 20 s after it was asked for is left off; a new look tries again
    reset();
    L worn{{DARK, DARK_V}};
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(has(w, BEST));
    g_now += 10;
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(has(w, BEST));
    g_now += 15;  // 25 s since first asked, still not on the body
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(!has(w, BEST));
    CHECK(std::any_of(g_lines.begin(), g_lines.end(), [](const std::string& l) { return l.find("does not keep") != std::string::npos; }));
    // ... given up for this look: the next tone is tried, the given-up one stays off
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(!has(w, BEST) && has(w, SECOND));
    // ... another look: tried again
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN + 1, "whole look");
    g_sex[MAN + 1] = 2;
    w = worn;
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN + 1, "whole look");
    CHECK(has(w, BEST));
    // ... a layer the body shows is never given up
    reset();
    worn = {{DARK, DARK_V}, {BEST, PV}};
    for (int k = 0; k < 5; ++k) {
        w = {{DARK, DARK_V}};
        bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
        CHECK(has(w, BEST));
        g_now += 30;
    }

    // 13. the same look: layers already on the body (Scenes' picks) are carried as they are, no second one added
    reset();
    worn = {{UP_PART, PV}, {LOW_PART, PV}};
    w = worn;
    bn_dress(w, &worn, PERSCHAR_LUCIA, 1, WOMAN, "Become");  // first call sets the look
    uint32_t other_low = 0;
    for (const auto& l : BN_FLAYER) if (l.zone == 0 && l.item != LOW_LAYER) { other_low = l.item; break; }
    worn = {{UP_PART, PV}, {LOW_PART, PV}, {other_low, PV}, {BN_HAIR, PV}, {UP_LAYER, PV}};
    w = {{UP_PART, PV}, {LOW_PART, PV}};  // the keepers' list without the layers
    bn_dress(w, &worn, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(has(w, other_low) && !has(w, LOW_LAYER) && count_of(w, BN_HAIR) == 1 && count_of(w, UP_LAYER) == 1);
    // ... a man's piece in a farther tone on the body (Scenes', or ours before the nearer tone was taken) gives way to
    //     the nearest tone the game takes now (12-15: skin match); while the nearer one is refused, the worn one stays
    reset();
    worn = {{DARK, DARK_V}, {SECOND, PV}};
    w = {{DARK, DARK_V}, {SECOND, PV}};
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(males(w) == 1 && has(w, BEST) && g_lines.back().find("-") != std::string::npos);
    reset();
    g_refuse.insert(BEST);
    w = {{DARK, DARK_V}, {SECOND, PV}};
    bn_dress(w, &worn, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(males(w) == 1 && has(w, SECOND));
    // ... the man's measured tones are tagged content: the tag goes on at their insert; Jason's base is not
    reset();
    g_tag = 0; g_bn_tag_pending = false;
    CHECK(bn_tagged(BEST) && !bn_tagged(0x7D49E472u) && bn_tagged(LOW_LAYER) && !bn_tagged(UP_LAYER));
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(has(w, BEST) && g_tag == 1 && g_bn_low_on && g_bn_copy_low);

    // 14. the women's lower layer asks for its content tag at insertion (bn_insert_guard)
    reset();
    g_tag = 0;
    g_bn_tag_pending = false;
    w = {{UP_PART, PV}, {LOW_PART, PV}};
    bn_dress(w, nullptr, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(g_tag == 1 && g_bn_tag_pending);

    // 15. the body of the moment: Lucia with Become someone on (body_meshes) is the person's; the body swap wins
    reset();
    int sex = 0; uint64_t model = 0;
    bn_body_now(PERSCHAR_LUCIA, sex, model);
    CHECK(sex == 1 && model == 0);
    g_cfg.enabled = true; g_cfg.src_model = MAN;
    bn_body_now(PERSCHAR_LUCIA, sex, model);
    CHECK(sex == 2 && model == MAN);
    g_cfg.body_meshes = false;
    bn_body_now(PERSCHAR_LUCIA, sex, model);
    CHECK(sex == 1 && model == 0);
    g_ol_on = true; g_ol.who = PERSCHAR_JASON; g_ol.model = WOMAN;
    bn_body_now(PERSCHAR_JASON, sex, model);
    CHECK(sex == 1 && model == WOMAN);
    g_bs_on = true; g_bs.who = PERSCHAR_JASON; g_bs.model = MAN;
    bn_body_now(PERSCHAR_JASON, sex, model);
    CHECK(sex == 2 && model == MAN);
    // ... the choice is per character
    g_cfg.anatomy[0] = 1; g_cfg.anatomy[1] = 2;
    CHECK(bn_choice(PERSCHAR_LUCIA) == 1 && bn_choice(PERSCHAR_JASON) == 2 && bn_choice(0x1234) == 0);

    // 16. skin match: no measured part, a dark women's layer
    //     worn -> the man's piece is ordered by that layer's colour, not Jason's mid tone; the log says the tone
    reset();
    uint32_t darkest = 0; int dsum = 1 << 30;
    for (const auto& l : BN_FLAYER) if (l.zone == 0 && l.r + l.g + l.b < dsum) { dsum = l.r + l.g + l.b; darkest = l.item; }
    {
        int r = 0, g = 0, bl = 0; std::string why;
        L lw{{darkest, PV}};
        CHECK(bn_body_rgb(lw, r, g, bl, why) && why == "her lower layer" && r + g + bl == dsum);
        const L order = bn_male_order(lw);
        CHECK(!order.empty() && order.front().h == 0x557EEA34u);  // the darkest of the four tones
        L none{{SHIRT, 0}};
        std::string tone;
        CHECK(!bn_body_rgb(none, r, g, bl, why) && bn_male_order(none, &tone).front().h == 0x7D49E472u && tone.find("not measured") != std::string::npos);
    }
    // ... a refused tone is named in the log line, with the tone used
    reset();
    g_refuse.insert(BEST);
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(!g_lines.empty() && g_lines.back().find("the game did not take:") != std::string::npos && g_lines.back().find("skin ") != std::string::npos);
    // ... every tone refused: still a log line (nothing went on)
    reset();
    for (const auto& d : BN_DONORS) g_refuse.insert(d.item);
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(!g_lines.empty() && g_lines.back().find("the game did not take:") != std::string::npos && males(w) == 0);
    // ... the game cannot be asked (no outfit list free, 12-15 F5 close): nothing called refused or cached, asked again next dress
    reset();
    g_busy = true;
    w = {{DARK, DARK_V}};
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(males(w) == 0 && g_bn_no.empty() && !g_lines.empty() && g_lines.back().find("busy") != std::string::npos &&
          g_lines.back().find("did not take") == std::string::npos);
    g_busy = false;
    bn_dress(w, nullptr, PERSCHAR_JASON, 2, MAN, "whole look");
    CHECK(has(w, BEST) && males(w) == 1);

    // 17. a piece of the other sex the body did not keep is not asked again this session, also for a new look
    reset();
    g_cfg.anatomy[0] = 1;
    L lw0{{UP_PART, PV}, {LOW_PART, PV}};
    L lworn = lw0;
    w = lw0;
    bn_dress(w, &lworn, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    const int m0 = males(w);
    CHECK(m0 == 1);
    g_now += 25;
    w = lw0;
    bn_dress(w, &lworn, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    w = lw0;
    bn_dress(w, &lworn, PERSCHAR_LUCIA, 1, WOMAN, "Become");
    CHECK(!g_bn_never.empty() && std::any_of(g_lines.begin(), g_lines.end(), [](const std::string& l) { return l.find("not asked again this session") != std::string::npos; }));
    g_sex[WOMAN + 7] = 1;
    const auto never = g_bn_never;
    w = lw0;
    bn_dress(w, &lworn, PERSCHAR_LUCIA, 1, WOMAN + 7, "Become");
    for (const auto& i : w) CHECK(!bn_never(PERSCHAR_LUCIA, i.h));
    // ... a man's own body is never barred from his own piece by that
    CHECK(!bn_never(PERSCHAR_JASON, never.front() & 0xffffffffu));

    printf("anatomy: %d checks passed\n", checks);
    return 0;
}
'''
for k, v in {'UP_PART': up_pair[0], 'UP_LAYER': up_pair[1], 'LOW_PART': low_pair[0], 'LOW_LAYER': low_pair[1],
             'DARK': dark[0], 'DARK_V': dark[1], 'BEST': best[0], 'SECOND': second[0], 'CHILD': child[0]}.items():
    code = code.replace('@' + k + '@', '0x%08X' % v + ('' if k == 'CHILD' else 'u'))
code = code.replace('0x%08Xu' % child[0], '0x%08Xu' % child[0])

with tempfile.TemporaryDirectory() as d:
    cpp = Path(d)/'anatomy.cpp'
    cpp.write_text(code)
    exe = Path(d)/'anatomy'
    cc = next(c for c in ('clang++', 'g++') if subprocess.run(['which', c], capture_output=True).returncode == 0)
    r = subprocess.run([cc, '-std=c++20', '-O1', '-Wall', '-Wno-unused-variable', '-Wno-unused-function', '-I', str(src), str(cpp), '-o', str(exe)],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[:6000])
        raise SystemExit('anatomy: does not compile')
    r = subprocess.run([str(exe)], capture_output=True, text=True)
    print(r.stdout.strip())
    assert r.returncode == 0, 'anatomy: behaviour checks failed'

# ---- wiring -----------------------------------------------------------------------------------------------------------
def must(text, needle, what):
    assert needle in text, what


cmake = (root/'source/CMakeLists.txt').read_text()
must(cmake, 'MODMEE_ANATOMY', 'CMake defines MODMEE_ANATOMY for modmee_core')
want = part(plugin, 'want_from(', '\n}\n')
must(want, 'bn_dress(', "Lucia's Become someone list goes through bn_dress")
must((src/'other_look.inc').read_text(), 'bn_dress(', "Jason's whole look goes through bn_dress")
must((src/'bodyswap.inc').read_text(), 'bn_dress(', 'the body swap dress goes through bn_dress')
must((src/'naked.inc').read_text(), 'bn_dress(', 'Naked goes through bn_dress')
must((src/'dressgate.inc').read_text(), 'bn_dress(', 'the dress gate goes through bn_dress')
must(plugin, '#include "anatomy.inc"', 'anatomy.inc is built')
must(plugin, 'bn_redress_tick()', 'the redress tick runs')
must(plugin, 'bn_anatomy_shutdown()', 'shutdown releases the anatomy state')
for k in ('anatomy_lucia', 'anatomy_jason', 'bare_copies'):
    must(plugin, '"%s"' % k, 'modmee.ini key ' + k)
creator = (src/'creator.inc').read_text()
for row in ('"Lower body\\x1f" "As the body|Penis|Vulva', "People's looks wear their anatomy", 'Penis: size'):
    must(creator, row, 'F5 row ' + row)
must(creator, 'A_ANATOMY', 'F5 anatomy action')
must(creator, 'A_GN', 'F5 penis slider action')
assert (src/'haircol.inc').read_text().count('HC_N = 3') or 'HC_N=3' in (src/'haircol.inc').read_text(), 'lower hair colour track'
print('anatomy: wiring OK (5 call sites, ini keys, F5 rows, CMake switch)')
