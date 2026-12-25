"""F5 says before the click that a piece of clothing may not show (modmee.ini may_not_show=1, 0.42.7).

The wardrobe also offers the clothes the game has no name for. Some of them never show: the game leaves the piece off again and
the outfit from before comes back. F5 offered them like any other, and after the next load it offered them again.

Runs the production code: the list with its rule (may_not_show.inc), the memory of the clicks (wear_ui.inc, WdFailedFits) and the
part of a page that writes the line on the cards. Nothing may be hidden or made unclickable by it, what a click showed counts
more than the list, and which pieces a page leaves out until the next load stays what it was in 0.42.6, in any order of clicks,
loads and persons. The list itself holds only clothes without a name: nothing from the game's catalog, no body part and nothing
from the table of pieces that no adult wears.
Run python3 tests/may_not_show.py [another tree]. On 0.42.6 it fails: the cards say nothing.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
src = root / 'source/src'
ui, wear, catalog, tables = ((src / n).read_text(encoding='utf-8') for n in ('wear_ui.inc', 'wear.inc', 'wardrobe.inc', 'zrox_tables.hpp'))
listed = src / 'may_not_show.inc'
red = []


def say(ok, what):
    print('PASS' if ok else 'FAIL', what)
    if not ok:
        red.append(what)


def cut(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]


def numbers(text):
    return {int(x, 16) for x in re.findall(r'\b0x[0-9A-Fa-f]{8}(?=[uU]?\b)', text)}


# ---- the list
ids = []
if listed.exists():
    ids = [int(x, 16) for x in re.findall(r'0x([0-9A-F]{8})u', cut(listed.read_text(encoding='utf-8'), 'ON_LUCIA[] = {', '};'))]
    named = numbers(cut(catalog, 'constexpr Piece PIECES[', '\n};'))
    say(len(ids) == 49 == len(set(ids)) and ids == sorted(ids), f'the list: {len(ids)} pieces, sorted, none twice')
    say(len(named) > 6000 and not named & set(ids), f'none of them has a name in the catalog ({len(named)} pieces)')
    for table in ('CHILD_ITEMS', 'HEADS', 'BODY_UPPER', 'BODY_LOWER', 'BARE_LAYERS', 'PUBIC'):
        theirs = numbers(cut(tables, f' {table}[', '};'))
        say(bool(theirs) and not theirs & set(ids), f'none of them is in the table {table} ({len(theirs)})')
one = ids[0] if ids else 0x0109F0EF
at = ui.find('        if (g_cfg.may_not_show && ')
block = ui[at:ui.index('        if (g_wd_own_cut && wd_fitted(k))', at)] if at >= 0 else ''

# ---- the cards and the clicks
code = r'''
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <iterator>
#include <random>
#include <string>
#include <vector>
#include "core/view.hpp"
enum{A_NONE=0,A_WD_PIECE=7};
struct{uintptr_t ptr=1;}g_subj;
struct{bool may_not_show=true;}g_cfg;
struct{bool on=false;}g_pe;
uint32_t g_cc_who=11,g_load_over_gen=1;
int body=1;
int wd_clothing_body(){return body;}
''' + cut(wear, 'bool wd_garment(int k)', '\n') + '\n' + ('#include "may_not_show.inc"\n' if listed.exists() else '') + cut(
    ui, 'struct WdFailedFits {', 'struct WdFitting {') + r'''
// as in 0.42.6, to compare with: which pieces a page leaves out until the next load
struct Old{uintptr_t actor=0;uint32_t who=0,load=0;std::vector<uint32_t> keys;
    void observe(uint32_t id,bool rejected){
        if(actor!=g_subj.ptr || who!=g_cc_who || load!=g_load_over_gen)*this={g_subj.ptr,g_cc_who,g_load_over_gen,{}};
        std::erase(keys,id);if(rejected)keys.push_back(id);}
    bool hidden(uint32_t key)const{return actor && actor==g_subj.ptr && who==g_cc_who && load==g_load_over_gen && std::find(keys.begin(),keys.end(),key)!=keys.end();}
}old;
void click(uint32_t id,bool left){g_failed_fits.observe(id,left);old.observe(id,left);}
int checks=0,wrong=0;
void check(bool ok,const char* what){++checks;if(!ok){++wrong;printf("FAIL %s\n",what);}}
constexpr uint32_t LISTED=ONE,OTHER=0x7B0E2420u,WORN=TWO;
struct{std::vector<CcRow> rows;}v;
void page(int k){  // a row above the cards, then: a listed piece, one more, a listed one that is on, one that cannot be clicked, a stock row
    v.rows.clear();
    for(uint32_t key:{LISTED,LISTED,OTHER,WORN,LISTED,0u}){CcRow r;r.kind=6;r.pic=50;r.act=A_WD_PIECE;r.arg=100+int(v.rows.size());r.key=key;r.sub="replaces Rose";v.rows.push_back(r);}
    v.rows[3].on=true;v.rows[3].sub="";
    v.rows[4].act=A_NONE;v.rows[4].sub="No matching fit";
    const size_t first=1;(void)first;(void)k;
''' + block + r'''
}
const std::string MAY="May not show",ROSE="replaces Rose";
bool same_otherwise(){  // nothing hidden, nothing unclickable, every other line as it was
    return v.rows.size()==6 && v.rows[0].sub==ROSE && v.rows[3].sub.empty() && v.rows[4].sub=="No matching fit" && v.rows[4].act==A_NONE && v.rows[5].sub==ROSE &&
        [&]{for(size_t i=0;i<6;++i)if(v.rows[i].arg!=100+int(i) || (i!=4 && v.rows[i].act!=A_WD_PIECE) || v.rows[i].on!=(i==3))return false;return true;}();
}
void notes(const char* what,bool listed,bool other,int k=6){
    page(k);
    check(v.rows[1].sub==(listed?MAY:ROSE) && v.rows[2].sub==(other?MAY:ROSE) && same_otherwise(),what);
    check(wd_hidden_fit(LISTED)==old.hidden(LISTED) && wd_hidden_fit(OTHER)==old.hidden(OTHER),what);
}
int main(){
    notes("Lucia, no click yet: the note on a piece of the list, not on another one",true,false);
    body=2;notes("a man's body: the list was never tried on one",false,false);body=1;
    g_pe.on=true;notes("somebody from the People page: no note",false,false);g_pe.on=false;
    notes("hairstyles: no note",false,false,31);
    click(OTHER,true);
    notes("a piece the game left off gets the note",true,true);
    check(wd_hidden_fit(OTHER),"and the page leaves it out until the next load, as before");
    ++g_load_over_gen;
    notes("after a load it is offered again, now with the note",true,true);
    check(!wd_hidden_fit(OTHER),"it is offered again after a load, as before");
    click(LISTED,false);
    notes("a piece of the list that stays on loses the note",false,true);
    ++g_load_over_gen;g_subj.ptr=2;
    notes("for good, not only until the next load or the next copy",false,true);
    click(OTHER,false);notes("so does one that was left off once and stays on now",false,false);
    click(LISTED,true);notes("the last click counts",true,false);
    g_cc_who=12;body=2;
    notes("what Lucia showed says nothing about Jason",false,false);
    click(OTHER,true);notes("Jason's own click does",false,true);
    g_cc_who=11;body=1;notes("and says nothing about Lucia",true,false);
    g_cfg.may_not_show=false;
    page(6);check(v.rows[1].sub==ROSE && v.rows[2].sub==ROSE && same_otherwise(),"may_not_show=0: the cards as in 0.42.6");
    g_cfg.may_not_show=true;
    // any order of clicks, loads, copies and persons: what a page leaves out is what it was
    std::mt19937 dice(7);bool same=true;
    for(int i=0;i<20000 && same;++i){
        const uint32_t n=dice(),id=1000+n%23;
        switch((n>>8)%8){case 0:++g_load_over_gen;break;case 1:g_subj.ptr=(n>>16)%3;break;case 2:g_cc_who=11+(n>>16)%2;break;default:click(id,(n>>16)%2);}
        for(uint32_t k=1000;k<1023;++k)same&=wd_hidden_fit(k)==old.hidden(k);
    }
    check(same,"what a page leaves out until the next load is the same as in 0.42.6");
KEPT
    printf("%s the note on the cards: %d checks, %d failed\n",wrong?"FAIL":"PASS",checks,wrong);
    return wrong!=0;
}
'''
for word, real in (('LISTED=ONE', f'LISTED=0x{one:08X}u'), ('WORN=TWO', f'WORN=0x{ids[1] if ids else 0x0182796C:08X}u'), ('KEPT\n', '''    check(g_failed_fits.answers.size()<=2*23+4,"one answer for a person and a piece, however often it is clicked");
''' if 'std::vector<Answer> answers' in ui else '')):
    assert code.count(word) == 1, word
    code = code.replace(word, real)
with TemporaryDirectory() as folder:
    exe = Path(folder) / 'cards'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', str(src),
                    '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    if subprocess.run([exe]).returncode:
        red.append('cards')

# ---- the words in both packs
for pack in ('zh-CN', 'ko-KR'):
    rows = [x.split('\t') for x in (root / f'plugins/modmee_language.{pack}.tsv').read_text(encoding='utf-8').splitlines() if x.startswith('May not show\t')]
    say(len(rows) == 1 and len(rows[0]) == 2 and rows[0][1].strip() not in ('', 'May not show'), f'{pack}: the line on the card is translated')
print('FAIL F5 says nothing about a piece that the game may leave off' if red else 'PASS F5 says before the click that a piece may not show')
sys.exit(1 if red else 0)
