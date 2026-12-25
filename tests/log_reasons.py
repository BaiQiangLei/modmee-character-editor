"""modmee.log gives its reasons (0.42.7): why a copy did not get our outfit, which pieces are not on, what is worn instead.

76 lines of players' logs said "no verified replacement" and nothing more. It is the answer of nine different questions, and in
51 of them the game had very likely put one of our own outfits on: no fault at all. The lines about pieces that do not go on
gave a count.

Part one asks the production function of a copy (dressgate.inc, gt_copy_want) every one of its questions. Part two dresses copies
of Lucia and Jason the way the game does, through the whole of gt_copy_body on the outfits tests/salon_picks.py makes: the reason
stands in the line, an outfit of our own gives no line in any order, and what the copy gets is what it got before. Part three
runs what the wardrobe and the look write about pieces that are not on: numbers and kinds, never a name.
Run python3 tests/log_reasons.py [another tree]. On 0.42.6 it fails: the lines do not say why.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import _sleep_in

root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
world = {'__name__': 'salon', '__file__': str(root / 'tests/salon_picks.py')}
salon = (root / 'tests/salon_picks.py').read_text()
exec(salon[:salon.index('code += r"""\n// The four pieces of make-up in the log.')], world)
src, section = world['src'], world['section']
gate, plugin, ui = ((src / n).read_text() for n in ('dressgate.inc', 'plugin.cpp', 'wear_ui.inc'))
new = 'const char** why = nullptr' in gate and 'std::string wd_lacks(' in ui
flags = ['clang++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', str(src), '-x', 'c++', '-', '-o']
red = []


def run(name, text):
    with TemporaryDirectory() as folder:
        exe = Path(folder) / name
        subprocess.run([*flags, exe], input=text, text=True, check=True)
        if subprocess.run([exe]).returncode:
            red.append(name)


# ---- one and three: the questions one by one, and the words about the pieces
small = r'''
#include <algorithm>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <map>
#include <string>
#include <vector>
#include "core/wardrobe.hpp"
struct Item{uint32_t h=0,v=0;bool operator==(const Item&)const=default;};
using Row=std::vector<Item>;
bool contains(const Row& r,uint32_t h){return std::any_of(r.begin(),r.end(),[&](Item i){return i.h==h;});}
int checks=0,wrong=0;
void check(bool ok,const std::string& what){++checks;if(!ok){++wrong;printf("FAIL %s\n",what.c_str());}}
std::string said;
void logf(const char* f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said+=b;said+='\n';}
''' + section('wardrobe.inc', 'namespace wd {\nstruct Cat {', 'constexpr const char* STR[') + r'''}
constexpr int WD_N=static_cast<int>(std::size(wd::CATS));
bool wd_stack(int k){return modmee::wardrobe::stack(k);}
std::map<uint32_t,int> kinds;std::map<uint32_t,std::vector<uint32_t>> places;
int wd_kind_of(uint32_t h){return kinds.count(h)?kinds[h]:-1;}
std::vector<uint32_t> wd_places(uint32_t h){return places[h];}
''' + section('wear.inc', 'bool wd_share_place(', '// Slots with no loaded shop piece') + r'''
bool g_noshow_loaded=true;int saved=0;
std::map<std::pair<uint64_t,int>,std::vector<uint32_t>> g_noshow;
void noshow_load(){}
void noshow_save(){++saved;}
bool noshow_ok(uint32_t h){return h && h!=0xbad;}
''' + section('plugin.cpp', 'void noshow_note(', '\n}\n') + r'''
}
void remembered(){
    noshow_note(5,0,{{0x1a2b3c4d,1},{0xbad,1},{0x5e6f7a8b,1}});
    check(said.find("look: 2 pieces of this look do not show on her")!=said.npos && saved==1,"what is kept for the look gets its line");
    check(said.find(" 1a2b3c4d")!=said.npos && said.find(" 5e6f7a8b")!=said.npos,"which pieces do not show on this body");
    check(said.find("bad")==said.npos,"one that is not kept is not named");
    said.clear();noshow_note(5,0,{{0x5e6f7a8b,1},{0x1a2b3c4d,1}});
    check(said.empty() && saved==1,"and nothing is said twice");
}
'''
asked = lambda: r'''
constexpr uint32_t PERSCHAR_LUCIA=1,PERSCHAR_JASON=2,GT_MAX=255;
namespace zt{constexpr uint32_t CHILD_ITEMS[]={0xc1};}
template<size_t N> bool in(const uint32_t(&a)[N],uint32_t h){return std::find(a,a+N,h)!=a+N;}
namespace story_body{
constexpr uint32_t lucia[]={0xa1},jason[]={0xb1};
uint32_t place(uint32_t h){return h>>4;}
bool essential(uint32_t p){return p==0xa||p==0xb;}
template<size_t N> bool identity_piece(const uint32_t(&a)[N],uint32_t h){return in(a,h);}
bool naked=false;bool stripped(uint32_t,const Row&){return naked;}
}
bool shower=false,ready=false,dressed=true,native=false;
bool shower_active(uint32_t){return shower;}
bool gt_copy_activity(uint32_t){return ready;}
bool gt_active(uint32_t){return dressed;}
''' + _sleep_in.gate + r'''struct{Row outfit;sleep_in::Bed bed;}g_activity;
Row ours,both;uint32_t spoils=0;int body=0;
Row gt_want(uint32_t,const Row&){return ours;}
bool story_ok(uint32_t,const Row& r){return !spoils || !contains(r,spoils);}
int wd_main_sex(uint32_t who){return body?body:int(who);}
bool gt_preview_piece(const Item& i){return i.h>=0x100;}
bool gt_keep_native_jason(uint32_t,const Row&,const Row&){return native;}
struct ShowerOutfit{static Row combine(const Row& s,const Row&,bool(*)(const Item&)){Row r=s;r.insert(r.end(),both.begin(),both.end());return r;}};
''' + section('dressgate.inc', 'std::vector<Item> gt_copy_want(', 'bool activity_answer(') + section(
    'wear_ui.inc', 'std::string wd_gone_words(', '// Share the existing cancel/restore path') + r'''
void questions(){
    int seen=0;
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        const uint32_t mine=who==PERSCHAR_LUCIA?0xa1:0xb1,other=who==PERSCHAR_LUCIA?0xb1:0xa1;
        const Row list{{mine,1},{0x101,1}};
        auto fresh=[&]{shower=ready=native=story_body::naked=false;dressed=true;ours={{mine,1},{0x201,1}};both={{0x101,1}};spoils=0;body=0;g_activity.outfit={{mine,1},{0x301,1}};};
        auto ask=[&](const char* want,const Row& game){
            const char* why="";
            const Row got=gt_copy_want(who,game,&why);
            check(std::string(why)==want,std::string("the reason \"")+want+"\", said was \""+why+"\"");
            check(got.empty()==(*why!=0),std::string("a reason exactly when there is no outfit: ")+want);
            check(got==gt_copy_want(who,game),std::string("the answer is the same without asking why: ")+want);
            seen+=*why!=0;
        };
        fresh();ask("",list);
        ask("the game's own list is empty or too long",{});
        ask("the game's own list is empty or too long",Row(256,Item{0x101,1}));
        ask("a body part of the other lead is in the game's own list",{{mine,1},{other,1}});
        shower=true;ask("a bed or shower scene is on, and no outfit of ours is ready for it",list);
        ready=true;ask("",list);
        g_activity.outfit={};ask("our outfit cannot be put together over the game's own list",list);
        fresh();dressed=false;ask("the game has not dressed this character itself since the last load",list);
        fresh();ours={};ask("our outfit cannot be put together over the game's own list",list);
        fresh();spoils=0x201;ask("our outfit lacks a head and body that belong together",list);
        fresh();spoils=0x101;ask("our outfit with the game's clothes in it lacks a head and body that belong together",list);
        body=3;ask("",list);                             // the whole look of the other body is not joined with the game's clothes
        body=0;story_body::naked=true;ask("",{{mine,1}});  // nor is a body without clothes
        fresh();both=Row(254,Item{0x101,1});ask("our outfit with the game's clothes in it is empty or too long",list);
        fresh();both={{0xc1,1}};ask("a piece is in it that no adult wears, or one without a number",list);
        both=Row(1);ask("a piece is in it that no adult wears, or one without a number",list);
        fresh();native=true;ours={{mine,1},{0xc1,1}};ask("a piece is in it that no adult wears, or one without a number",list);
    }
    check(seen==26,"every question was asked for both");
}
void pieces(){
    const int bras=6,rings=25,shirts=0;
    kinds={{0x1a2b3c4d,bras},{0x5e6f7a8b,bras},{0x111,rings},{0x222,rings},{0x333,shirts},{0x444,shirts},{0x555,shirts},{0x666,shirts},{0x777,shirts}};
    places={{0x1a2b3c4d,{7}},{0x5e6f7a8b,{7}},{0x111,{20}},{0x222,{21}},{0x999,{40}},{0x998,{40}}};
    check(wd_gone_words(0x1a2b3c4d,{{0x5e6f7a8b,1},{0x111,1}})=="1a2b3c4d (Bras & Bikini Tops), worn in its place: 5e6f7a8b","what is worn in its place");
    check(wd_gone_words(0x1a2b3c4d,{{0x111,1}})=="1a2b3c4d (Bras & Bikini Tops), nothing worn in its place","or that nothing is");
    check(wd_gone_words(0x111,{{0x222,1}})=="00000111 (Rings), nothing worn in its place","a ring on another finger is not in its place");
    check(wd_gone_words(0x999,{{0x998,1}})=="00000999 (no known kind), worn in its place: 00000998","a piece without a kind, by its place");
    check(wd_gone_words(0x997,{{0x996,1}})=="00000997 (no known kind), nothing worn in its place","or without either");
    check(wd_gone_words(0x333,{{0x444,1},{0x555,1},{0x666,1},{0x777,1}})=="00000333 (T-Shirts & Tops), worn in its place: 00000444 00000555 00000666","three at most");
    check(wd_lacks({{0x111,1},{0x333,1}},{{0x333,1},{0x111,2}}).empty(),"all of it on: nothing");
    check(wd_lacks({{0x111,1},{0x333,1}},{{0x222,1}})=="00000111 (Rings), nothing worn in its place; 00000333 (T-Shirts & Tops), nothing worn in its place","each one that is not");
    Row many;for(uint32_t i=0;i<9;++i)many.push_back({0x5000+i,1});
    const std::string all=wd_lacks(many,{});
    check(all.find("00005005")!=all.npos && all.find("00005006")==all.npos && all.ends_with("; and 3 more"),"six at most, and how many more");
    Row whole;for(uint32_t i=0;i<255;++i)whole.push_back({0x5000+i,1});
    check(wd_lacks(whole,{}).size()<600,"the line stays short");
}
'''
end = r'''
int main(){
    remembered();
#ifdef REASONS
    questions();
    pieces();
#endif
    printf("%s the questions and the words: %d checks, %d failed\n",wrong?"FAIL":"PASS",checks,wrong);
    return wrong!=0;
}
'''
run('words', ('#define REASONS 1\n' + small + asked() if new else small) + end)

# ---- two: the game dresses a copy, the whole way
whole = world['code'].replace('#include <cstring>\n', '#include <cstring>\n#include <cstdarg>\n', 1)
if (src / 'salon.inc').exists():
    whole = whole.replace('#include <cstring>\n', '#include <cstring>\n#define SALON 1\n', 1)
mute = 'void gt_say(const char* f,...){if(!talk)return;va_list a;va_start(a,f);vprintf(f,a);va_end(a);puts("");}'
assert whole.count(mute) == 1
whole = whole.replace(mute, 'std::string said;\nvoid gt_say(const char* f,...){char b[1024];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said+=b;said+="\\n";}')
whole += r'''
int lines(const std::string& what){int n=0;for(size_t i=0;(i=said.find(what,i))!=said.npos;i+=what.size())++n;return n;}
int main(){
    g_wd_kind_slots.resize(WD_N);
    const uintptr_t copy=0x990000;
    const std::string head="no verified replacement";
    for(bool v2:{false,true})for(auto person:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        const World w=begin(person,v2);
        stage=std::string(lucia()?"Lucia":"Jason")+(v2?", dress_v2=1":", dress_v2=0");
        auto ask=[&](const Row& row){said.clear();return preview(copy,row);};
        auto left=[&](const char* what,const Row& row,const char* why){  // the game's list stays, one line says why
            const auto before=g_gt_left;
            const Row got=ask(row);
            check((std::string(what)+": the game's outfit stays").c_str(),got==row && g_gt_left==before+1);
            check((std::string(what)+": the reason stands in the line").c_str(),lines(head)==1 && lines(head+": "+why+"\n")==1);
        };
        check("our outfit goes on",holds(ask(w.worn),w.look));
        check("and nothing is missing",lines(head)==0);
        activity=true;
        left("a scene",w.worn,"a bed or shower scene is on, and no outfit of ours is ready for it");
        GtOut own;own.want=Row(w.worn.rbegin(),w.worn.rend());g_gt_outs.push_back(own);
        const auto before=g_gt_left;
        check("an outfit of ours, the pieces in another order: no fault, no line",ask(w.worn)==w.worn && said.empty() && g_gt_left==before+1);
        Row dyed=w.worn;dyed.back().v^=1;
        left("the same pieces, one in another colour",dyed,"a bed or shower scene is on, and no outfit of ours is ready for it");
        Row twice=w.worn;twice.back()=twice.front();
        left("as many pieces, one of them twice",twice,"a bed or shower scene is on, and no outfit of ours is ready for it");
        activity=false;g_gt_outs.clear();g_gt_cur=g_gt_pend=-1;
        g_gt_on=false;
        left("before the game dressed them",w.worn,"the game has not dressed this character itself since the last load");
        g_gt_on=true;
        Row mixed=w.worn;
        auto add=[&](const auto& theirs,const auto& mine){for(const auto& p:theirs)if(mixed.size()==w.worn.size() &&
            story_body::essential(story_body::place(p.h)) && !story_body::identity_piece(mine,p.h))mixed.push_back({p.h,p.variant});};
        if(lucia())add(story_body::jason,story_body::lucia);else add(story_body::lucia,story_body::jason);
        check("a part of the other lead",mixed.size()==w.worn.size()+1);
        left("a part of the other lead",mixed,"a body part of the other lead is in the game's own list");
        const Row bare=ask(w.clothes);
        check("a list without a body still gets one: no fault, no line",bare!=w.clothes && story_ok(person,bare) && lines(head)==0);
        check("ours goes on again",holds(ask(w.worn),w.look) && lines(head)==0);
    }
    printf("%s the game dresses a copy: %d checks, %d failed\n",fails?"FAIL":"PASS",checks,fails);
    return fails!=0;
}
'''
run('copy', whole)

# ---- the three lines of the wardrobe hand the words over, with the outfit asked for and the one worn
for text, args in (('returning to the previous outfit (planned=%d expected=%zu live=%zu); not on: %s', 'wd_gone_words(absent,live)'),
                   ('does not take all of the set after three tries - left as it is until the next change; not on: %s', 'wd_lacks(want, cur)'),
                   ('or the set, the look or the character changes; not on: %s', 'wd_lacks(want, cur)')):
    at = ui.find(text)
    ok = at >= 0 and args in ui[at - 400:at + 400]
    print('PASS' if ok else 'FAIL', 'the log names the pieces:', text[:60])
    if not ok:
        red.append(text[:20])
print('FAIL modmee.log does not give its reasons' if red else 'PASS modmee.log gives its reasons')
sys.exit(1 if red else 0)
