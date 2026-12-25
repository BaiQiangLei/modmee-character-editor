"""A person's look goes on at the first press: bn_dress (anatomy.inc) with the check behind a look (story_body.inc).

Somebody who is not fully dressed gets the layers of a bare body added. The last of them, BN_HAIR, is a piece of Lucia's own
body. On Jason the check took it for a part of the other lead, so F5 said that it could not take the look ("the composed
outfit lost the selected body"). The second press worked, because then his own pieces were kept instead. His body does not
keep that piece either: 20 s later the log said so. Runs the shipped bn_dress and the shipped check on the real tables."""
from pathlib import Path
import subprocess
import tempfile

fixture = (Path(__file__).resolve().parent/'anatomy.py').read_text()
exec(fixture[:fixture.index("for k, v in {'UP_PART'")])  # the harness of tests/anatomy.py: tables, `code`, fn(), part()

# a man whose nearest tone is the piece of Jason's own body (for the question on Lucia below)
near = lambda s: min(donors, key=lambda d: (d[2] - s[3])**2 + (d[3] - s[4])**2 + (d[4] - s[5])**2)[0]
like = next(s for s in skin if s[2] == 0 and sum(x[0] == s[0] for x in skin) == 1 and near(s) == 0x7D49E472)

code = code[:code.index('int main()')] + r'''
uint32_t wd_slot(uint32_t) { return 0; }
bool is_wearable(uint32_t h) { return in(zt::WARDROBE, h) || in(zt::CLOTHING, h); }
#include "story_body.inc"
template<size_t N> L body(const story_body::Part (&parts)[N]) { L o; for (const auto& p : parts) o.push_back({p.h, p.variant}); return o; }
bool taken(const L& w, const L& look, uint32_t who) { return story_body::selected(story_body::inspect(w), w, look, true, who); }
bool said(const char* s) { return std::any_of(g_lines.begin(), g_lines.end(), [&](const std::string& l) { return l.find(s) != std::string::npos; }); }
int main()
{
    const uint32_t UP_PART = @UP_PART@, UP_LAYER = @UP_LAYER@, LOW_PART = @LOW_PART@, LOW_LAYER = @LOW_LAYER@;
    const uint32_t DARK = @DARK@, DARK_V = @DARK_V@, LIKE = @LIKE@, LIKE_V = @LIKE_V@, PV = zb::PLAIN_VARIANT;
    const uint64_t WOMAN = 0x1111, OTHER = 0x1112, MAN = 0x2222;
    g_sex[WOMAN] = g_sex[OTHER] = 1; g_sex[MAN] = 2;
    for (const auto& p : zb::BARE_OWNERS) { BnOwner o; o.name = p.b; o.word = 1; g_bn_owners.push_back(o); }
    g_bn_state = 1;
    int checks = 0, bad = 0;
#define CHECK(c) do { ++checks; if (!(c)) { ++bad; printf("FAIL line %d: %s\n", __LINE__, #c); for (auto& l : g_lines) printf("  log: %s\n", l.c_str()); } } while (0)
    const L his = body(story_body::jason), hers = body(story_body::lucia);
    CHECK(story_body::own(PERSCHAR_JASON, story_body::inspect(his)) && story_body::own(PERSCHAR_LUCIA, story_body::inspect(hers)));
    uint32_t head = 0;
    for (uint32_t h : zt::HEADS)
        if (!has(his, h) && !has(hers, h) && !in(zt::CHILD_ITEMS, h)) { head = h; break; }
    const L woman{{head, PV}, {UP_PART, PV}, {LOW_PART, PV}}, man{{head, PV}, {UP_PART, PV}, {DARK, DARK_V}};
    CHECK(head && taken(woman, woman, PERSCHAR_JASON));

    // 1. Jason in his own look, a woman's look is picked: the list is one that the check takes, with her layers in it
    reset();
    L w = woman;
    bn_dress(w, &his, PERSCHAR_JASON, 1, WOMAN, "Jason");
    CHECK(has(w, UP_LAYER) && has(w, LOW_LAYER));
    CHECK(!has(w, BN_HAIR));
    CHECK(taken(w, woman, PERSCHAR_JASON));
    // ... the same person once more: as before, his own piece stays
    w = woman;
    bn_dress(w, &his, PERSCHAR_JASON, 1, WOMAN, "Jason");
    CHECK(has(w, 0x76978833u) && !has(w, BN_HAIR) && taken(w, woman, PERSCHAR_JASON));
    // ... and the next woman, from the look that is on now
    const L on = w;
    w = woman;
    bn_dress(w, &on, PERSCHAR_JASON, 1, OTHER, "Jason");
    CHECK(has(w, LOW_LAYER) && taken(w, woman, PERSCHAR_JASON));

    // 2. the look is on: nothing is asked for that his body does not keep, so nothing is given up after 20 s
    reset();
    L worn = woman;
    for (int k = 0; k < 4; ++k) {
        w = woman;
        bn_dress(w, &worn, PERSCHAR_JASON, 1, WOMAN, "Jason");
        CHECK(taken(w, woman, PERSCHAR_JASON));
        worn = w;
        worn.erase(std::remove_if(worn.begin(), worn.end(), [](const Item& i) { return i.h == BN_HAIR; }), worn.end());
        g_now += 12;
    }
    CHECK(!said("does not keep"));

    // 3. a man's look with "Vulva": the same
    reset();
    g_cfg.anatomy[1] = 2;
    w = man;
    bn_dress(w, &his, PERSCHAR_JASON, 2, MAN, "Jason");
    CHECK(bn_lower_in(w) && males(w) == 0 && taken(w, man, PERSCHAR_JASON));

    // 4. as before: on Lucia the piece is hers, on Jason's own body it goes on with "Vulva", and so it does on a swapped body
    reset();
    w = woman;
    bn_dress(w, &hers, PERSCHAR_LUCIA, 1, WOMAN, "Lucia");
    CHECK(has(w, BN_HAIR) && taken(w, woman, PERSCHAR_LUCIA));
    reset();
    g_cfg.anatomy[1] = 2;
    w = his;
    bn_dress(w, &his, PERSCHAR_JASON, 2, 0, "Jason");
    CHECK(bn_lower_in(w) && males(w) == 0);
    reset();
    w = woman;
    bn_dress(w, nullptr, PERSCHAR_JASON, 1, WOMAN, "the swapped body");
    CHECK(has(w, BN_HAIR));
    g_bs_on = true;
    w = woman;
    bn_dress(w, &woman, PERSCHAR_JASON, 1, WOMAN, "Naked");
    CHECK(has(w, BN_HAIR));
    g_bs_on = false;

    // 5. the check itself is what it was: a list with Lucia's own piece is no look for Jason
    w = woman;
    w.push_back({BN_HAIR, PV});
    CHECK(!taken(w, woman, PERSCHAR_JASON));

    // the other way round, only looked at: a man's look on Lucia in the tone of Jason's own piece
    reset();
    const L tan{{head, PV}, {UP_PART, PV}, {LIKE, LIKE_V}};
    w = tan;
    bn_dress(w, &hers, PERSCHAR_LUCIA, 2, MAN, "Lucia");
    printf("a man's look on Lucia in Jason's tone: %s, the check %s it\n", g_lines.empty() ? "no line" : g_lines.back().c_str(),
           taken(w, tan, PERSCHAR_LUCIA) ? "takes" : "refuses");
    printf("first_press: %d of %d checks passed\n", checks - bad, checks);
    return bad != 0;
}
'''
for k, v in {'UP_PART': up_pair[0], 'UP_LAYER': up_pair[1], 'LOW_PART': low_pair[0], 'LOW_LAYER': low_pair[1],
             'DARK': dark[0], 'DARK_V': dark[1], 'LIKE': like[0], 'LIKE_V': like[1]}.items():
    code = code.replace('@' + k + '@', '0x%08Xu' % v)

with tempfile.TemporaryDirectory() as d:
    cpp, exe = Path(d)/'first_press.cpp', Path(d)/'first_press'
    cpp.write_text(code)
    cc = next(c for c in ('clang++', 'g++') if subprocess.run(['which', c], capture_output=True).returncode == 0)
    r = subprocess.run([cc, '-std=c++20', '-O1', '-Wall', '-Wno-unused-variable', '-Wno-unused-function', '-I', str(src), str(cpp),
                        '-o', str(exe)], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[:6000])
        raise SystemExit('first_press: does not compile')
    r = subprocess.run([str(exe)], capture_output=True, text=True)
    print(r.stdout.strip())
    assert r.returncode == 0, 'first_press: checks failed'
