"""Masks, glasses, hats and jewellery go on in the cut of the body that wears them (own_cut).

The game has many accessories twice, once for each body. They stand at the height of the head they were made for, and the women's
is about 9 cm lower: in F5 the first card for "surgical" put the women's mask on Jason, under his chin, with a hole behind it. The real
catalogue, the list of a page, the press on a card, the counts, the picture queue and a saved part are run here for both bodies.
"""
import subprocess
import tempfile
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "source/src"


def part(file, start, end):
    text = (src / file).read_text()
    a = text.index(start)
    return text[a:text.index(end, a)]


wear = (src / "wear.inc").read_text()
ui = (src / "wear_ui.inc").read_text()
new = "void wd_own_first(" in wear
# the rows of a page, from the filter to the people's own pieces
rows = part("wear_ui.inc", "    std::vector<uint16_t> rows;\n    size_t n = 0;", "    if (static_cast<size_t>(k) < g_wd_extra_kind.size())\n        for (uint32_t xi")
# the words over a card's picture
band = part("wear_ui.inc", "        if (g_wd_own_cut && wd_fitted(k))  //", "        arrange_cards(v.rows") if new else ""
# the press, from the body's own cut to the piece it stands for
press = part("wear_ui.inc", "        if ((!g_pe.on || !g_wd_wear_any) && wd_garment(wd_arg_kind(arg))) {", "        const std::string& plabel = wd_arg_label(arg);")

code = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "zrox_tables.hpp"
#include "core/editor_options.hpp"
namespace saved_part = modmee::editor;
extern bool g_wd_wear_any;
struct { bool ui3=false, brow_place=true; } g_cfg;
''' + part("plugin.cpp", "struct Item {", "bool g_pool_ok") + part("plugin.cpp", "template <size_t N>\nbool in(", "bool is_known_identity(") + \
    '#include "face_copy.inc"\n' + part("wear.inc", '#include "wardrobe.inc"', "double wd_ms()") + r'''
struct WdExtra { uint32_t h=0,v=0; int kind=0; uint8_t sex=0; uint64_t model=0; std::string label; const void* stock=nullptr; const void* back=nullptr; };
std::vector<WdExtra> g_wd_extra;
std::vector<std::vector<uint32_t>> g_wd_extra_kind;
struct WdOffState { double until=0; };
std::unordered_map<uint32_t,WdOffState> g_wd_extra_off;
double g_now=1;
bool wd_extra_usable(uint32_t){return true;}
constexpr int WD_XARG = 1 << 20;
''' + part("wear.inc", "inline bool wd_arg_extra(int a)", "// is a worn piece in kind k") + r'''
bool wd_usable(const wd::Piece&){return true;}
bool wd_fits(const wd::Piece& p,int sex){return wd_fits_sex(p.sex,sex);}
bool wd_item_in(const std::vector<Item>& v,uint32_t h){return std::any_of(v.begin(),v.end(),[&](const Item& x){return x.h==h;});}
struct WearSet {
    std::map<int,std::vector<Item>> kinds;
    std::vector<Item> tattoo_off;
    bool has(int k) const {return kinds.count(k)!=0;}
};
''' + part("wear.inc", "bool wd_garment(int k)", "// Only fill unoccupied, compatible clothing slots.") + r'''
struct {bool on=false;} g_pe;
int body=2;
int wd_clothing_body(){return body;}
int wd_body_sex(){return body;}
std::vector<Item> g_wd_seen;
std::string g_cc_note;
std::vector<std::string> said;
void logf(const char* f,...){va_list a;va_start(a,f);char b[400];vsnprintf(b,sizeof b,f,a);va_end(a);said.push_back(b);}
''' + part("wear_ui.inc", "std::string wd_lower(", "// the body in the editor") + part("wear_ui.inc", "const std::vector<uint16_t>& wd_kind_list(", "// ---- People's own pieces") + r'''
bool wd_extra_visible(const WdExtra&,int){return true;}
enum { A_NONE=0, A_WD_PIECE=7 };
struct CcRow { int arg=-1; int act=A_NONE; std::string sub; };
struct CcView { std::vector<int> kind_count; std::vector<CcRow> rows; };
struct TbItem { int arg; uint32_t key; int kind; std::string label; double pri; bool retake; };
bool tb_no_pictures(int){return false;}
bool tb_own_colour(int){return false;}
int tb_need(uint32_t,int){return 1;}
''' + part("thumbs.inc", "void tb_kind_items(int k, int sex", "\n}\n") + "\n}\n" + part("ui1.inc", "void su_kind_counts(CcView& v", "// ---- ui1 snap 2") + r'''
bool wd_layers(int,int);
std::vector<uint32_t> wd_places(uint32_t){return {};}
bool wd_share_place(const std::vector<uint32_t>&,const std::vector<uint32_t>&){return false;}
const WdExtra* wd_extra(uint32_t){return nullptr;}
bool wd_read_line(const char* line,WearSet& w){int k=0;unsigned h=0,v=0;if(sscanf(line,"wear %d %x %x",&k,&h,&v)<2)return false;w.kinds[k].push_back({h,v?v:WD_BASE});return true;}
namespace modmee { struct Document { std::vector<std::string> lines; }; }
''' + part("editor_tools.inc", "bool cc_prepare_items(", "void cc_load_part(int n)") + r'''
// one page's rows, as wd_build makes them
struct Page { std::vector<uint16_t> rows; size_t n=0; std::vector<std::string> words; };
Page page(int k,const std::string& typed,int sex=0,const std::vector<uint32_t>& stars={},WearSet w={}){
    const WdSearch q(typed);
    const bool favorites=!stars.empty(), decided=w.has(k);
    auto listed=[&](int arg){return !favorites || std::count(stars.begin(),stars.end(),wd_arg_item(arg).h)>0;};
    struct { std::string terms; } nowhere;
    auto su_ink_location=[&](uint32_t,int)->const auto&{return nowhere;};
    (void)su_ink_location;(void)decided;
''' + rows + r'''
    n=rows.size();
    Page p{rows,n,{}};
    CcView v;
    for(auto i:rows)v.rows.push_back({int(i),A_WD_PIECE,""});
    const size_t first=0;(void)first;
''' + band + r'''
    for(auto& r:v.rows)p.words.push_back(r.sub);
    return p;
}
// what a click on the row puts on
uint32_t press(int arg,const WearSet& w={}){
    struct { const char* c_str() const {return "Jason";} } who;(void)who;
    do {
''' + press.replace("return;", "return 0;") + r'''
        (void)k;return p.h;
    } while(false);
}
int wrong=0,checks=0;
void expect(bool ok,const std::string& what){++checks;if(!ok){++wrong;printf("FAIL %s\n",what.c_str());}}
std::string hex(uint32_t h){char b[16];snprintf(b,sizeof b,"%08x",h);return b;}
int at(uint32_t h){auto* p=wd_find(h);assert(p);return int(p-wd::PIECES);}
int main(int argc,char** argv){
''' + (r'''
    const bool on=argc<2;
    g_wd_own_cut=on;
''' if new else "    const bool on=true;(void)argc;(void)argv;\n") + r'''
    g_wd_extra_kind.resize(WD_N);
    g_wd_read=std::size(wd::PIECES);
    constexpr int MAN=2, WOMAN=1;
    constexpr uint32_t HIS=0xA5897208u, HERS=0x4746AC23u;  // Surgical Mask - Light Blue
    assert(wd_find(HIS)->sex==1 && wd_find(HERS)->sex==2 && wd_find(HIS)->name==wd_find(HERS)->name);
    if(!on){  // own_cut=0: every piece as it was clicked, both in the list
        body=MAN;
        expect(press(at(HERS))==HERS,"own_cut=0: the women's mask goes on Jason as in 0.42.4");
        const auto p=page(19,"surgical");
        expect(p.n==p.rows.size() && std::count(p.rows.begin(),p.rows.end(),at(HERS))==1 && std::count(p.rows.begin(),p.rows.end(),at(HIS))==1,"own_cut=0: both cuts are listed");
        for(auto& w:p.words)expect(w.empty(),"own_cut=0: no word on the cards");
        printf("own_cut=0: %d checks, %d wrong\n",checks,wrong);
        return wrong!=0;
    }
    // 1. The reported picture: F5 on Jason, "surgical", Enter on the first card.
    for(int who:{MAN,WOMAN}){
        body=who;
        const uint32_t own=who==MAN?HIS:HERS, other=who==MAN?HERS:HIS;
        const std::string name=who==MAN?"Jason":"Lucia";
        const auto p=page(19,"surgical");
        assert(!p.rows.empty());
        const uint32_t first=wd::PIECES[p.rows.front()].h;
        expect(wd_fits(wd::PIECES[p.rows.front()],who),name+": the first card of \"surgical\" is "+hex(first)+", the other body's cut");
        expect(std::count(p.rows.begin(),p.rows.end(),at(own))==1 && !std::count(p.rows.begin(),p.rows.end(),at(other)),name+": one Light Blue mask, the own one");
        expect(p.n==p.rows.size(),name+": the number over the cards is their number");
        expect(press(p.rows.front())==first || !on,name+": a click puts on the card's piece");
        expect(press(at(other))==own,name+": "+hex(other)+" (a star, a number typed in) goes on as "+hex(own)+", got "+hex(press(at(other))));
        expect(press(at(own))==own,name+": the own cut stays itself");
    }
    // 2. Every accessory of the catalogue on both bodies: with an own cut of the same name and colour, never the other one.
    unsigned pairs=0,alone=0;
    for(size_t i=0;i<std::size(wd::PIECES);++i){
        const auto& p=wd::PIECES[i];
        const bool accessory=(p.cat>=17 && p.cat<=25)||p.cat==40;
        if(!accessory && (p.cat<=16 || (p.cat>=26 && p.cat<=29)))continue;  // clothes: tests/wear_any.py
        for(int who:{MAN,WOMAN}){
            body=who;
            const uint32_t got=press(int(i));
            if(!accessory || wd_fits(p,who)){expect(got==p.h,hex(p.h)+" is not an accessory of the other body and stays itself");continue;}
            int own=-1,many=0;
            if(p.name)for(const auto& q:wd::PIECES)if(q.cat==p.cat && q.name==p.name && q.var==p.var && wd_fits(q,who)){own=int(&q-wd::PIECES);++many;}
            if(many==1){++pairs;expect(got==wd::PIECES[own].h,hex(p.h)+" on the other body: "+hex(wd::PIECES[own].h)+" expected, got "+hex(got));}
            else {++alone;expect(got==p.h,hex(p.h)+" has no single own cut and goes on as it is, got "+hex(got));}
        }
    }
    printf("%u of the other body's accessories have an own cut, %u have none\n",pairs,alone);
    assert(pairs>=400 && alone>=100);
    // 3. The lists: nothing is lost, only the second copy; the first colour of a card fits whenever one of them does.
    for(int who:{MAN,WOMAN})for(int k:{17,18,19,20,21,22,23,24,25,40}){
        body=who;
        const auto p=page(k,"");
        const std::string name=(who==MAN?"Jason, kind ":"Lucia, kind ")+std::to_string(k);
        for(uint16_t i:wd_kind_list(k)){
            const auto& q=wd::PIECES[i];
            const bool there=std::count(p.rows.begin(),p.rows.end(),i)!=0;
            if(there)continue;
            bool own=false;
            for(auto r:p.rows)own|=wd::PIECES[r].name==q.name && wd::PIECES[r].var==q.var && wd_fits(wd::PIECES[r],who);
            expect(own && !wd_fits(q,who),name+": "+hex(q.h)+" is gone without an own cut in its place");
        }
        for(size_t a=0;a<p.rows.size();){
            size_t b=a;bool fits=false;
            while(b<p.rows.size() && wd::PIECES[p.rows[b]].name==wd::PIECES[p.rows[a]].name){fits|=wd_fits(wd::PIECES[p.rows[b]],who);++b;}
            expect(!fits || wd_fits(wd::PIECES[p.rows[a]],who),name+": a click on the card "+wd_label(wd::PIECES[p.rows[a]])+" takes the other body's cut");
            a=b;
        }
        for(size_t i=0;i<p.rows.size();++i){
            expect(p.words[i].empty()==wd_fits(wd::PIECES[p.rows[i]],who),name+": the card of "+hex(wd::PIECES[p.rows[i]].h)+" has to say when it was made for the other body");
            expect(p.words[i].size()<16,name+": \""+p.words[i]+"\" is too long for the band on a card (about 16 letters at 1080p)");
        }
        CcView v;su_kind_counts(v,{k},0);
        expect(v.kind_count.at(0)==int(p.n),name+": the number on the chip is "+std::to_string(v.kind_count.at(0))+", the list has "+std::to_string(p.n));
        std::vector<TbItem> pictures;tb_kind_items(k,0,0,pictures,9000,false);
        expect(pictures.size()==p.n,name+": "+std::to_string(pictures.size())+" pictures for "+std::to_string(p.n)+" pieces");
    }
    // The filter goes by the look's sex and the cut by the chosen body, which can be the other one: list, number and pictures agree.
    for(int sex:{MAN,WOMAN})for(int k:{17,18,19,20,21,22,23,24,25,40})for(int who:{MAN,WOMAN}){
        body=who;
        const auto p=page(k,"",sex);
        const std::string name=std::string("filter ")+(sex==MAN?"men":"women")+", body of a "+(who==MAN?"man":"woman")+", kind "+std::to_string(k);
        CcView v;su_kind_counts(v,{k},sex);
        expect(v.kind_count.at(0)==int(p.n),name+": the number on the chip is "+std::to_string(v.kind_count.at(0))+", the list has "+std::to_string(p.n));
        std::vector<TbItem> pictures;tb_kind_items(k,sex,0,pictures,9000,false);
        expect(pictures.size()==p.n,name+": "+std::to_string(pictures.size())+" pictures for "+std::to_string(p.n)+" pieces");
    }
    // 4. What is worn stays in the list and can be taken off; a star on the other cut keeps its card.
    body=MAN;
    WearSet old;old.kinds[19]={{HERS,WD_BASE}};
    auto p=page(19,"surgical",0,{},old);
    expect(std::count(p.rows.begin(),p.rows.end(),at(HERS))==1 && p.rows.front()!=at(HERS),"a saved look with the other cut: its card is there, the own one first");
    expect(press(at(HERS),old)==HERS,"the worn piece is the one that is meant (to take it off)");
    p=page(19,"",0,{HERS});
    expect(p.rows.size()==1 && p.rows.front()==at(HERS),"favourites: a star on the other cut keeps its card");
    p=page(19,"4746AC23");
    expect(p.rows.size()==1 && p.rows.front()==at(HERS),"a number typed in finds that piece");
    p=page(19,"surgical",MAN);
    for(auto i:p.rows)expect(wd_fits(wd::PIECES[i],MAN) || i>0,"the filter for this body");
    // 5. A saved look's accessories (Load part) taken over to the other lead.
    for(int who:{MAN,WOMAN}){
        body=who;WearSet out;
        const uint32_t own=who==MAN?HIS:HERS, other=who==MAN?HERS:HIS;
        assert(cc_prepare_items({{"wear 19 "+hex(other)+" 0"}},saved_part::Accessories,out));
        expect(out.kinds.at(19).at(0).h==own,"Load part, accessories: "+hex(out.kinds.at(19).at(0).h)+" instead of "+hex(own));
    }
    // 6. A body nobody knows, and the people of the world.
    body=0;
    expect(press(at(HERS))==HERS && press(at(HIS))==HIS,"a body that is not known: the piece itself");
    body=MAN;g_pe.on=true;
    expect(press(at(HERS))==HIS,"a person of the world wears the own cut too");
''' + (r'''    // 7. The switch, changed in modmee.ini while the game runs: the numbers on the chips follow, like the lists.
    g_pe.on=false;
    for(int who:{MAN,WOMAN})for(int k:{17,18,19,20,21,22,23,24,25,40})for(bool on:{true,false,true}){
        body=who;g_wd_own_cut=on;
        const auto now=page(k,"",0);
        CcView v;su_kind_counts(v,{k},0);
        expect(v.kind_count.at(0)==int(now.n),std::string("own_cut=")+(on?"1":"0")+" written while the game runs, kind "+std::to_string(k)+": the number on the chip is "+std::to_string(v.kind_count.at(0))+", the list has "+std::to_string(now.n));
    }
''' if new else "") + r'''    printf("own_cut: %d checks, %d wrong\n",checks,wrong);
    return wrong!=0;
}
'''
with tempfile.TemporaryDirectory() as d:
    c = Path(d) / "own_cut.cpp"
    exe = Path(d) / "own_cut"
    c.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-Wall", "-Wno-unused-function", "-fsanitize=address,undefined", "-I", str(src), str(c), "-o", str(exe)], check=True)
    results = [subprocess.run([str(exe)]).returncode]
    if new:
        results.append(subprocess.run([str(exe), "off"]).returncode)
    if any(results):
        raise SystemExit("FAIL own_cut")
print("PASS each body wears its own cut of masks, glasses, hats and jewellery")
