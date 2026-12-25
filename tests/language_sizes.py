#!/usr/bin/env python3
"""Text sizes after a language switch (F5 > Settings > Language, or "Look for language packs again").

The panel keeps measured sizes: the height of a help line, the width of an option's value box, the widest row name
(which decides whether a page shares one box) and where a long numbered name is cut. They are measured on the drawn
(translated) words but kept by the English ones, so a switch must measure them again. Otherwise the new words sit in
the old language's sizes until the menu's size changes: help lines over the next row, values cut off.
The places of the rows are kept as well, by the page's version. A page that says the same in English has the same version
in every language (a language= saved in modmee.ini, with F5 open on any page), so a switch must lay it out again too.

The real measuring functions from shopui.inc and the real hand-over of a new language to the panel thread from
creator.inc, over stand-ins for DirectWrite (Latin letters 10 wide, Chinese and Korean 20, lines 20 high) with words
from the packs that come with the mod. After each switch the panel must measure like one that started in that
language."""
import pathlib, subprocess, sys, tempfile

root = pathlib.Path(__file__).resolve().parents[1]
src = root / 'source' / 'src'
creator = (src / 'creator.inc').read_text()
shop = (src / 'shopui.inc').read_text()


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


def line(text, head):
    i = text.index(head)
    return text[text.rfind('\n', 0, i) + 1:text.index('\n', i) + 1]


press = creator[creator.index('su_setting_press(r.arg, chip);'):]
press = press[:press.index('break;')]
assert 'ui_lang_share(true);' in press or 'ui_pack_pending=' in press, 'a Settings press hands the words over'
assert 'return su_help_h(r.text);' in fn(shop, 'int cc_row_h(const CcRow& r)\n{'), "a help line's row is as high as its words"

HELP = ["A person's outfit puts on the clothes they wear that are their own (not in the shops). The rest stays as worn: "
        "None on the Clothes page takes a piece off.",
        "Pieces made for the other sex's body go on too. Some sit loosely or cut into the body, and a few do not show "
        "at all."]
WORDS = HELP + ['Clothing filter', 'FITS BODY', 'ALL CLOTHES', 'OFF', 'ON', 'Keep shop haircuts and tattoos',
                'CHARACTER 12']


def pack(code):
    rows = {}
    for raw in (root / 'plugins' / f'modmee_language.{code}.tsv').read_text(encoding='utf-8-sig').splitlines():
        cells = raw.split('\t')
        if len(cells) >= 2 and not raw.startswith('#'):
            rows[cells[0]] = cells[1]
    return {k: rows[k] for k in WORDS if k in rows}


packs = {'en': {}, 'zh-CN': pack('zh-CN'), 'ko-KR': pack('ko-KR')}
assert all(k in packs['zh-CN'] for k in HELP + ['ALL CLOTHES', 'Keep shop haircuts and tattoos'])
assert 'CHARACTER 12' in packs['ko-KR']
# the same pack, changed while the game runs and read again
packs['edited'] = dict(packs['zh-CN'], **{HELP[0]: '短', 'ALL CLOTHES': '全部衣服和全部配饰'})


def c_str(s):
    return '"' + ''.join(chr(b) if 32 <= b < 127 and chr(b) not in '"\\?' else '\\%03o' % b for b in s.encode()) + '"'


codes = {'en': '', 'zh-CN': 'zh-CN', 'ko-KR': 'ko-KR', 'edited': 'zh-CN'}
table = ',\n'.join('{' + c_str(name) + ', {' + c_str(codes[name]) + ', {' +
                   ', '.join('{' + c_str(k) + ', ' + c_str(v) + '}' for k, v in words.items()) + '}}}'
                   for name, words in packs.items())

code = r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#include "core/panel.hpp"

// ---- stand-ins for Windows and DirectWrite
using UINT = unsigned;
using UINT32 = unsigned;
using HRESULT = long;
constexpr UINT CP_UTF8 = 65001;
#define SUCCEEDED(hr) ((hr) >= 0)
int MultiByteToWideChar(UINT, unsigned long, const char* s, int, wchar_t* w, int cap) {
    int n = 0;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(s);; ++n) {
        const int more = *p < 0x80 ? 0 : *p < 0xE0 ? 1 : *p < 0xF0 ? 2 : 3;
        uint32_t c = more ? *p & (0x3F >> more) : *p;
        ++p;
        for (int i = 0; i < more; ++i) c = c << 6 | (*p++ & 0x3F);
        if (n < cap) w[n] = static_cast<wchar_t>(c);
        if (!c) return n + 1;
    }
}
struct DWRITE_TEXT_METRICS { float widthIncludingTrailingWhitespace = 0, width = 0, height = 0; };
struct IDWriteTextFormat { bool wraps = false; };
struct IDWriteTextLayout {
    DWRITE_TEXT_METRICS m;
    HRESULT GetMetrics(DWRITE_TEXT_METRICS* out) const { *out = m; return 0; }
    void Release() { delete this; }
};
struct IDWriteFactory {
    HRESULT CreateTextLayout(const wchar_t* s, UINT32 n, IDWriteTextFormat* f, float room, float, IDWriteTextLayout** out) {
        float total = 0;
        for (UINT32 i = 0; i < n; ++i) total += s[i] >= 0x1100 ? 20.f : 10.f;
        *out = new IDWriteTextLayout;
        const float lines = f->wraps ? std::max(1.f, std::ceil(total / room)) : 1.f;
        (*out)->m = {total, f->wraps ? std::min(total, room) : total, lines * 20.f};
        return 0;
    }
};

struct CcRow { int kind = 0; std::string text; int pic = 0; };
struct CcView { std::vector<CcRow> rows; std::vector<std::string> tabs, kinds, worn; int tab = 0; bool ui3 = false; uint32_t ver = 1; int card_style = 0; bool open = true; };
struct { float s = 1; int W = 1280, H = 720; CcView v; bool dirty = false; } g_ccw;
''' + line(creator, 'int cc_px(float v)') + fn(creator, 'std::vector<std::string> cc_chips(const std::string& t)\n{') + r'''
struct UiLanguage {
    std::string code;
    std::unordered_map<std::string, std::string> labels;
    ''' + fn(creator, 'const std::string& display(const std::string& original) const') + r'''
};
thread_local UiLanguage g_ui_language;
''' + creator[creator.index('std::mutex ui_pack_lock;'):creator.index('// The language the ini asks for.')] + \
    fn(creator, 'std::wstring cc_w(const std::string& original, bool translate=true)\n{') + r'''
// the panel thread's loop, where it takes over the words of a new language
void panel_takes_pack()
{
    std::lock_guard<std::mutex> lock(ui_pack_lock);
''' + line(creator, 'if(ui_pack_pending){g_ui_language=*ui_pack_pending;ui_pack_pending.reset();') + r'''}
''' + line(shop, 'enum SuFont {') + r'''
struct { IDWriteFactory* dw = nullptr; IDWriteTextFormat* fmt[SF_N] = {}; float fmt_s = 1; } g_su;
''' + fn(shop, 'template <class T> void su_rel(T*& p)') + '\n' + \
    fn(shop, 'struct CcLay {') + ';\n' + line(shop, 'inline bool su_is_sub(') + \
    fn(shop, 'int su_group_of(const CcView& v, int tab)') + '\n' + \
    fn(shop, 'bool su_group_has_subs(const CcView& v, int g)') + '\n' + line(shop, 'int su_rail_w()') + \
    fn(shop, 'CcLay su_lay_of(bool subs, bool chips = false, bool both = false)\n{') + '\n' + \
    line(shop, 'CcLay cc_lay()') + fn(shop, 'CcLay su_lay()  // panel thread only\n{') + '\n' + \
    fn(shop, 'float su_width(SuFont f, const std::string& s, bool translate=true)\n{') + '\n' + \
    fn(shop, 'std::string su_upper(std::string s)\n{') + '\n' + \
    fn(shop, 'std::string su_keep_tail(SuFont f, const std::string& t, float room)\n{') + '\n' + \
    fn(shop, 'std::string su_help_text(const std::string& t)\n{') + '\n' + \
    fn(shop, 'int su_help_h(const std::string& t)\n{') + '\n' + \
    fn(shop, 'float su_opt_vw(const CcRow& r)\n{') + '\n' + \
    fn(shop, 'float su_opt_vw_page(const CcView& v)\n{') + '\n' + line(shop, 'bool su_help_ready() {') + r'''
int su_measure_line(const std::vector<CcRow>&, size_t) { return 0; }  // (cards only)
int cc_row_h(const CcRow& r) { return r.kind == 4 ? su_help_h(r.text) : cc_px(50); }
''' + fn(shop, 'const modmee::panel::Layout& su_layout()\n{') + r'''

const std::map<std::string, UiLanguage> PACKS = {
''' + table + r'''
};

// what the panel draws with: two help lines, three Settings rows' value boxes, the page's shared box, a numbered title, and
// where the rows of the page stand (it is the same page every time: its version stays)
std::string measure()
{
    CcView v;
    v.rows = {{7, "Clothing filter\x1f" "Fits body|All clothes"},
              {7, "Keep shop haircuts and tattoos\x1f" "Off|On"},
              {7, "Open with a controller\x1f" "RB + Right|LB + Right|L3 + R3|Off"},
              {4, ''' + c_str(HELP[0]) + r'''}, {4, ''' + c_str(HELP[1]) + r'''}, {0, "Back"}};
    g_ccw.v = v;
    char out[256];
    snprintf(out, sizeof out, "help %d %d | boxes %.0f %.0f %.0f | shared %.0f | title %s | rows at %d %d %d",
             su_help_h(''' + c_str(HELP[0]) + r'''), su_help_h(''' + c_str(HELP[1]) + r'''),
             su_opt_vw(v.rows[0]), su_opt_vw(v.rows[1]), su_opt_vw(v.rows[2]), su_opt_vw_page(v),
             su_keep_tail(SF_TITLE, "CHARACTER 12", 100.f).c_str(), su_layout().top(3), su_layout().top(4), su_layout().top(5));
    return out;
}

int main(int argc, char** argv)
{
    static IDWriteFactory factory;
    static IDWriteTextFormat plain{false}, wrapped{true};
    g_su.dw = &factory;
    for (auto& f : g_su.fmt) f = &plain;
    g_su.fmt[SF_HELPW] = &wrapped;
    g_ui_language = PACKS.at(argv[1]);  // as ui_lang_init does when the panel thread starts
    puts(measure().c_str());
    for (int i = 2; i < argc; ++i) {
        {  // the game thread's Settings press: it has read the pack and hands a copy over
            std::lock_guard<std::mutex> lock(ui_pack_lock);
            ui_pack_pending = std::make_shared<UiLanguage>(PACKS.at(argv[i]));
        }
        panel_takes_pack();
        puts(measure().c_str());
    }
}
'''

with tempfile.TemporaryDirectory() as d:
    file = pathlib.Path(d) / 'language_sizes.cpp'
    file.write_text(code)
    exe = d + '/language_sizes'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    f'-I{src}', str(file), '-o', exe], check=True)

    def run(*names):
        return subprocess.run([exe, *names], check=True, capture_output=True, text=True).stdout.splitlines()

    fresh = {name: run(name)[0] for name in packs}
    fields = {name: row.split(' | ') for name, row in fresh.items()}
    # every kind of size differs between these languages, so a kept one would show
    for a, b, which in (('en', 'zh-CN', (0, 1, 2, 4)), ('en', 'ko-KR', (3,)), ('zh-CN', 'edited', (0, 1, 4))):
        for k in which:
            assert fields[a][k] != fields[b][k], (a, b, fields[a][k])

    order = ['zh-CN', 'en', 'zh-CN', 'ko-KR', 'en', 'zh-CN', 'edited', 'ko-KR']
    got = run(*order)
    bad = 0
    for i, (name, row) in enumerate(zip(order, got)):
        if row != fresh[name]:
            bad += 1
            print(f'FAIL after {order[i - 1]} -> {name}:\n  measured {row}\n  a start in {name}: {fresh[name]}')
    if bad:
        sys.exit(f'{bad} of {len(order) - 1} language switches kept sizes of the language before')
    print(f'PASS language_sizes: {len(order) - 1} switches (English, Chinese, Korean, a pack read again) measure as a '
          'fresh start does')
