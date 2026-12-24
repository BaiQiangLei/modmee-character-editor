"""Toenail polish is nails, not eyebrows (#134, #9): the catalogue, old saved rows, and the place of the eyebrows.

Up to 0.42.4 the five toenail polishes stood in the catalogue as eyebrows. One picked in F5 took the character's own
eyebrows off where the game's tables knew them (Jason's, a copied person's). The real catalogue, the real baked places of
the people's pieces and the production code for kinds, saved rows and the merge.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'source/src'
fixture = (root / 'tests/wardrobe_slices.py').read_text()
exec(fixture[:fixture.index('int main(int argc,char** argv){')] + "'''\n")  # its includes, its doubles and `code`
wear = (src / 'wear.inc').read_text()
game = (src / 'haircol_game.inc').read_text()
assert 'int appear_sub(uint32_t){return -1;}' in code
code = code.replace('int appear_sub(uint32_t){return -1;}', part('plugin.cpp', 'int appear_sub(uint32_t h)\n{', '// Sub-pages that belong'))
code = code.replace('#include "zrox_tables.hpp"', '#include <functional>\n#include <iterator>\n#include <cmath>\n#include "zrox_tables.hpp"\n#include "zrox_appear.hpp"\n#include "core/layer_repair.hpp"', 1)
if 'brow_place' not in code.partition('} g_cfg;')[0].rpartition('struct {')[2]:
    code = code.replace('one_budget=true;} g_cfg;', 'one_budget=true, brow_place=true;} g_cfg;', 1)
code += r'''
bool contains(const std::vector<Item>& v,uint32_t h){return std::any_of(v.begin(),v.end(),[h](auto x){return x.h==h;});}
std::vector<Item> wd_face_on(const std::vector<Item>& c,const facecopy::Face&){return c;}
std::vector<Item> wd_head_guard(const std::vector<Item>& c){return c;}
bool wd_face_place(uint32_t){return false;}
bool wd_look_piece(uint32_t){return false;}
double g_now=0;
struct WdOff{bool said=false,owner_in=false;double until=0;};
std::map<uint32_t,WdOff> g_wd_extra_off;
''' + part('wear.inc', 'bool wd_extra_usable(', '// a catalog piece the game takes') + part('wear.inc', '// fits the body: sex 1 a woman\'s body, 2 a man\'s (cc_sex)', 'struct WearSet {') + part('wear.inc', 'struct WearSet {', 'WearSet g_wear;') + part('haircol_game.inc', 'int hc_target_of(uint32_t place)', 'uintptr_t hc_inst(') + r'''
constexpr uint32_t TOES=0xC9469A2Bu, FINGERS=0xB7F3ECA1u, BROWS=0x7C50AD43u, BROW_COLOUR=0xBC5D1108u;
const uint32_t FIVE[]={0x87DC3486u,0xC5853363u,0x3FB391E1u,0xFE41A91Eu,0x299E5342u};
constexpr Item jasonBrows{0x025f155au,WD_BASE}, lovelyBrows{0x2665157eu,WD_BASE};
int bad=0;
void check(bool ok,const char* what){
    if(!ok)++bad;
    printf("%s %s\n",ok?"ok  ":"FAIL",what);
}
void read(WearSet& w,std::initializer_list<const char*> rows){for(auto r:rows)if(!wd_read_line(r,w))check(false,r);}
std::string written(const WearSet& w){
    char* text=nullptr;size_t n=0;
    FILE* f=open_memstream(&text,&n);
    wd_write(f,w);
    fclose(f);
    std::string s(text,n);
    free(text);
    return s;
}
std::vector<std::string> split(const std::string& s){
    std::vector<std::string> v;
    std::istringstream in(s);
    for(std::string l;std::getline(in,l);)v.push_back(l);
    return v;
}
bool has(const std::vector<Item>& v,uint32_t h){return contains(v,h);}
int main(int argc,char** argv){
    g_cfg.brow_place=argc<2;
    // the places as the game gives them: the people's pieces from the baked table, the five on the toenails
    for(const auto& p:ps::PIECES)g_wd_slot[p.h]=p.slot;
    for(auto h:FIVE)g_wd_slot[h]=TOES;
    uint32_t finger=0;
    for(const auto& p:wd::PIECES)if(p.cat==37 && !std::count(std::begin(FIVE),std::end(FIVE),p.h)){
        g_wd_slot[p.h]=FINGERS;
        if(!finger)finger=p.h;
    }
    g_wd_slots_done=true;
    g_wd_kits.assign(std::size(wd::PIECES),{});
    g_wd_read=std::size(wd::PIECES);
    wd_places_build();
    check(!g_wd_kind_slots.empty(),"the places are classified");

    // 1. the catalogue
    check(std::all_of(std::begin(FIVE),std::end(FIVE),[](auto h){return wd_find(h) && wd_kind_of(h)==37;}),"the five toenail polishes of the catalogue are nails");
    int pages=0,wrong=0;
    for(const auto& p:wd::PIECES)if(const int k=wd_kind_by_page(p.h);k>=0)++pages,wrong+=k!=p.cat;
    check(pages>50 && !wrong,"every catalogue piece on an appearance page has the kind of that page");
    if(g_cfg.brow_place){
        std::map<std::string,int> names;
        for(const auto& p:wd::PIECES)if(p.cat==37 && p.name)++names[wd_label(p)];
        for(auto h:FIVE)check(names[wd_label(*wd_find(h))]==1 && wd_label(*wd_find(h)).ends_with(" (toenails)"),wd_label(*wd_find(h)).c_str());
    }

    // 2. the places: people's own pieces
    int toes=0,brows=0,toesRight=0,browsRight=0;
    for(const auto& p:ps::PIECES){
        if(p.slot==TOES)++toes,toesRight+=wd_kind_of(p.h)==37;
        if(p.slot==BROWS)++brows,browsRight+=wd_kind_of(p.h)==35;
    }
    printf("     %d of %d people's pieces on the toenails are nails, %d of %d on the brows are eyebrows\n",toesRight,toes,browsRight,brows);
    check(toes>=8 && toesRight==toes,"people's toenails are nails");
    if(g_cfg.brow_place)check(brows>=20 && browsRight==brows,"people's eyebrows are eyebrows");
    else check(browsRight==3,"brow_place=0: only the three on the appearance page, as 0.42.4");

    // 3. Jason in F5: a polish leaves his eyebrows on, and stays beside the polish of the fingers
    const Item red{FIVE[3],WD_BASE},black{FIVE[0],WD_BASE},onFingers{finger,WD_BASE};
    const std::vector<Item> body={jasonBrows,onFingers};
    WearSet pick;
    pick.kinds[wd_kind_of(red.h)]={red};
    auto on=wd_merge(body,pick,false);
    check(has(on,jasonBrows.h),"his eyebrows stay on with a toenail polish");
    check(has(on,red.h) && has(on,onFingers.h),"the polishes of the toes and the fingers are both on");
    pick.kinds[wd_kind_of(black.h)]={black};
    on=wd_merge(wd_merge(body,pick,false),pick,false);
    check(has(on,black.h) && !has(on,red.h) && has(on,jasonBrows.h),"another toenail polish takes the place of the first");

    g_wd_slot[0x2e50b2e8u]=BROWS;  // Lucia's own eyebrows: on no page and in no table of the people
    check(has(wd_merge({{0x2e50b2e8u,WD_BASE},onFingers},pick,false),0x2e50b2e8u),"Lucia's eyebrows stay on too");

    // 4. a character saved with 0.42.4: his eyebrows are off, their row says what he wore before
    WearSet old;
    char line[160];
    snprintf(line,sizeof line,"wear 35 %08x:%08x",red.h,red.v);
    const std::string polish=line;
    snprintf(line,sizeof line,"wearwas 35 %08x:%08x",jasonBrows.h,jasonBrows.v);
    read(old,{polish.c_str(),line});
    on=wd_merge({onFingers,red},old,false);
    check(has(on,jasonBrows.h),"a saved polish gives his eyebrows back");
    check(has(on,red.h) && has(on,onFingers.h),"... and stays on, beside the one of the fingers");
    check(!old.has(35) && old.has(37),"the row of the polish is nails now");
    // the same with nails of that time beside it
    WearSet both;
    snprintf(line,sizeof line,"wear 37 %08x:%08x",onFingers.h,onFingers.v);
    read(both,{polish.c_str(),line,"wearwas 35 025f155a:44e21c90","wearwas 37"});
    check(both.has(37) && has(both.kinds.at(37),red.h) && has(both.kinds.at(37),onFingers.h),"both polishes are in the row of the nails");
    WearSet again;
    for(const auto& l:split(written(both)))read(again,{l.c_str()});
    check(written(again)==written(both),"written and read again: the same rows");
    // a pick of somebody's eyebrows stays what it is
    WearSet own;
    read(own,{"wear 35 2665157e:44e21c90","wearwas 35 025f155a:44e21c90"});
    check(own.has(35) && own.kinds.at(35).front()==lovelyBrows && own.was.at(35).front()==jasonBrows,"picked eyebrows are not touched");
    WearSet gone;  // "her own again" after somebody's eyebrows: the empty row is a fact, not a leftover
    read(gone,{"wearwas 35"});
    check(gone.was.count(35)==1,"an empty row of eyebrows without a polish is kept");
    WearSet hers;  // Lucia: nothing was known of her eyebrows
    read(hers,{polish.c_str(),"wearwas 35"});
    check(hers.has(37) && !hers.was.count(35),"a polish of hers leaves no empty row behind");
    // a full row of nails keeps its own (64 pieces, or no later save can be read)
    std::string full="wear 37";
    int n=0;
    for(const auto& p:wd::PIECES)if(p.cat==36 && n<64){
        snprintf(line,sizeof line," %08x:%08x",p.h,WD_BASE);
        full+=line,++n;
    }
    WearSet many;
    read(many,{polish.c_str()});
    check(wd_read_line(full.c_str(),many) && many.kinds.at(37).size()==64,"a full row stays readable");
    WearSet worn;
    read(worn,{polish.c_str(),"wearbase 35 87dc3486:44e21c90 025f155a:44e21c90"});
    check(worn.base.count(35) && worn.base.at(35)==std::vector<Item>{jasonBrows},"what the game showed keeps the eyebrows only");

    // 5. the colour wheel
    check(hc_target_of(0x864B03AEu)==0 && hc_target_of(0x44D2709Fu)==1 && hc_target_of(0x83A664E7u)==-1,"hair, beard and lashes as before");
    if(g_cfg.brow_place)check(hc_target_of(BROWS)==1 && hc_target_of(BROW_COLOUR)==1 && hc_target_of(TOES)==-1,"the wheel's eyebrows are the eyebrows, not the toenails");
    else check(hc_target_of(BROWS)==-1 && hc_target_of(TOES)==1,"brow_place=0: the wheel as 0.42.4");
    printf("%d wrong\n",bad);
    return bad!=0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'toe_polish'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-I', src, '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    failed = 0
    for mode in ([], ['old']) if 'brow_place' in wear else ([],):
        print('--', 'brow_place=0' if mode else 'brow_place=1')
        failed |= subprocess.run([exe, *mode]).returncode
    assert not failed
print('PASS toenail polish is nails, eyebrows stay on')
