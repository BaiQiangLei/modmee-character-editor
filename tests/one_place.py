"""Two pieces of an outfit that want one place of the body do not dress her again and again (one_place).

The game keeps the later one of two such pieces. Modmee asked for both, missed the one that is not shown, put the whole outfit
on three times in a row and wrote the piece down as one that does not show; once it was visible in between, all of that came
again. The real step that keeps Lucia in the look and the real notes run here with the game as players' logs show it. The two
first numbers are the pieces of such a log: a body chain of a look's person, and the necklace that was put on over it.
"""
import re

from _steady_fixture import cut, faults, run, src

plugin = (src / "plugin.cpp").read_text()
step = cut(plugin, "    static int head_rounds = 0;  // rounds of three tries", "    if (g_cfg.shape) {\n        do_shape(pptr);\n        g_shape_hold = pptr;")
converged = cut(plugin, "bool converged(const std::vector<Item>& now", "// Frame size. Every character model")
# the notes about pieces that never show, without their file
notes = (cut(plugin, "std::map<std::pair<uint64_t, int>, std::vector<uint32_t>> g_noshow;", "void noshow_load()")
         + "void noshow_load(){g_noshow_loaded=true;}\nvoid noshow_save(){}\n"
         + cut(plugin, "// Before her look is compared: the pieces known", "// Converged: every wanted look/extra item").replace('#include "one_place.inc"\n', ""))
file = src / "one_place.inc"
has = file.exists()          # on 0.42.6 there is no such file, and the runs show what went wrong
bodies = re.search(r"\bBODY_UPPER\[\d+\] = \{\s*0x([0-9A-Fa-f]+)u", (src / "zrox_tables.hpp").read_text())[1]
heads = re.search(r"\bHEADS\[\d+\] = \{\s*0x([0-9A-Fa-f]+)u", (src / "zrox_tables.hpp").read_text())[1]

code = faults + r"""
#include <iterator>
#include <unordered_map>
#include <unordered_set>
#include "zrox_tables.hpp"
#include "appearance_slots.hpp"
struct Item{uint32_t h=0,v=0;bool operator==(const Item& o)const{return h==o.h&&v==o.v;}};
using Items=std::vector<Item>;
template<size_t N>bool in(const uint32_t(&a)[N],uint32_t h){return std::binary_search(a,a+N,h);}
bool contains(const Items& v,uint32_t h){return std::any_of(v.begin(),v.end(),[&](const Item& i){return i.h==h;});}
constexpr uint32_t PERSCHAR_LUCIA=0xD058819Fu;
double g_now=100;
std::vector<std::string> lines;
void logf(const char* f,...){char b[1200];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))puts(b);}
int said(const char* s){return static_cast<int>(std::count_if(lines.begin(),lines.end(),[&](const std::string& l){return l.find(s)!=std::string::npos;}));}
struct Cfg{bool one_place=true,shape=false;uint64_t src_model=0x1111;std::set<uint32_t> remove;}g_cfg;
uint64_t g_src_active=0;
// ---- the pieces and their places
constexpr uint32_t CHAIN_PIECE=0xF6D0A7FDu,PEARLS=0xC3A087DCu,BAKED=0x05CAD5A3u,SECOND=0x7001,HEAD=0x5000,HEAD2=0x5001,KNOWN_HEAD=0x@HEAD@u,
    HAIR=0x5100,TOP=0x101,TOP2=0x102,SHOES=0x401,KIT=0x6001,UPPER=0x@UPPER@u,STRAY=0x9001,NOWHERE=0xA001;
bool places_read=true;
const std::map<uint32_t,uint32_t> slots={{CHAIN_PIECE,0x30A19102u},{PEARLS,0x284F1925u},{BAKED,0x284F1925u},{SECOND,0x284F1925u},{HEAD,1},{HEAD2,1},{KNOWN_HEAD,1},
    {HAIR,2},{TOP,3},{TOP2,3},{UPPER,3},{SHOES,4},{KIT,3},{STRAY,5}};
uint32_t wd_slot(uint32_t h){const auto it=slots.find(h);return places_read&&it!=slots.end()?it->second:0;}
std::vector<uint32_t> wd_places(uint32_t h){if(h==KIT&&places_read)return {3,4};const uint32_t p=wd_slot(h);return p?std::vector<uint32_t>{p}:std::vector<uint32_t>{};}
bool is_body_mesh(uint32_t h){return in(zt::BODY_UPPER,h)||in(zt::BODY_LOWER,h);}
// ---- the look machine around its compare
bool full_pending_now=false,differs=false;
bool src_clothes(){return true;}
bool src_default(){return false;}
bool is_wearable(uint32_t){return false;}
bool is_known_identity(uint32_t h){return in(zt::HEADS,h)||is_body_mesh(h);}
bool ol_clothing(uint32_t){return false;}
bool is_old(uint32_t){return false;}
bool wd_main_set_piece(uint32_t,uint32_t){return false;}
bool wd_main_set_kind(uint32_t,uint32_t){return false;}
bool full_pending(uint32_t){return full_pending_now;}
std::unordered_set<uint32_t> g_nostick,g_stuck;
uint32_t g_src_head=HEAD;
""" + notes + ('#include "one_place.inc"\n' if has else "") + converged + r"""
std::string dump(const Items& v){std::string s;char b[16];for(const auto& i:v)snprintf(b,sizeof b,"%08x ",i.h),s+=b;return s;}
struct{bool on=false,look_in=false;uintptr_t ptr=0;}g_subj;
bool full_reselect(uint32_t){return false;}
struct{uintptr_t submitted=0;}g_lc;
bool gt_same_clothes(const Items&,const Items&){return true;}
bool gt_handles(const Items&){return false;}
bool src_lost_fresh(){return false;}
namespace story_body{struct LookProof{static LookProof from(const Items&){return {};}bool mismatch(const Items&)const{return differs;}};}
std::string g_last_want_dump;std::vector<std::pair<std::string,double>> g_want_recent;
int g_fail_streak=0,g_dress_waited=0;uint32_t g_old_word=0,g_old_hold=0,g_load_over_gen=0;double g_next=0;bool g_applied_once=false;
bool coll_valid(uint32_t){return false;}
void old_release(){}
// ---- the game: of two pieces in one place it keeps the later one, some it never shows, one it never takes off
Items body,wanted,asked;
std::set<uint32_t> never,sticky;
int dressings=0;
uint32_t place_of(uint32_t h){
    const auto it=slots.find(h);
    const uint32_t p=it!=slots.end()?it->second:appearance_slots::baked_slot(h);
    return !p?h:p==0x30A19102u?0x284F1925u:p;
}
bool dress(int,const Items& w,const char*){
    ++dressings;asked=w;
    Items on;
    for(const auto& i:w){
        if(never.count(i.h))continue;
        std::erase_if(on,[&](const Item& o){return place_of(o.h)==place_of(i.h);});
        on.push_back(i);
    }
    for(const auto& i:body)if(sticky.count(i.h)&&!contains(on,i.h))on.push_back(i);
    body=on;
    return true;
}
void machine(){
    const int ped=1;const uintptr_t pptr=0x5000;
    if(g_now<g_next)return;
    g_next=g_now+0.5;
    const auto now=body;
    const auto want=wanted;
""" + step + r"""
}
void go(double s){for(const double end=g_now+s;g_now<end;g_now+=0.05)machine();}
int bad=0;
void expect(bool ok,const char* what){if(!ok){printf("  wrong: %s (dressed %d times)\n",what,dressings);++bad;}}
Items list(std::initializer_list<uint32_t> v){Items r;for(const uint32_t h:v)r.push_back({h,0});return r;}
int main(int c,char** a){
    const std::string name=a[1];
    const bool on=c<3;                       // "off": one_place=0
    g_cfg.one_place=on;
    const Items look=list({HEAD,HAIR,TOP,SHOES,CHAIN_PIECE});
    body=look;wanted=look;
    go(5);
    expect(!dressings,"a calm start");
    const auto plus=[&](uint32_t h){wanted=look;wanted.push_back({h,0});};
    const auto forget=[&]{g_nostick.clear();g_noshow.clear();};      // another look: nothing is given up on or written down
    // a list with one piece that does not show, for the cases in which nothing may change
    const auto three=[&](Items w,Items worn,const char* what){
        wanted=std::move(w);body=std::move(worn);dressings=0;
        go(30);
        expect(dressings==3,what);
    };
    if(name=="chain"){                       // a necklace chosen over the look's body chain
        plus(PEARLS);go(30);
        expect(contains(body,PEARLS)&&!contains(body,CHAIN_PIECE),"the later one is worn");
        expect(dressings==(on?1:3),on?"one change of clothes, one dressing":"one_place=0 is as in 0.42.6");
        expect(asked==wanted,"the game gets the whole list, the covered piece as well");
        ++g_load_over_gen;go(30);            // a loading screen
        expect(dressings==(on?1:3),"nothing to put on after a loading screen");
        if(on){
            expect(g_noshow.empty()&&g_nostick.empty(),"the covered piece is not given up on and not written down");
            expect(!said("3 tries did not stick"),"no line about a piece that did not stick");
            expect(said("covered by a later piece")==1&&said("f6d0a7fd by c3a087dc")==1,"one line in the log, with both pieces");
        }else{
            expect(g_noshow.size()==1&&said("3 tries did not stick")==1,"one_place=0: given up on and written down, as in 0.42.6");
            expect(!said("covered by a later piece"),"nothing said with one_place=0");
        }
    }
    else if(name=="again"){                  // the necklace goes with the next outfit and comes back: the chain was visible in between
        plus(PEARLS);go(30);
        wanted=look;dress(1,wanted,"wardrobe");dressings=0;go(30);
        expect(contains(body,CHAIN_PIECE)&&!dressings,"without the necklace the chain shows");
        plus(PEARLS);go(30);
        expect(contains(body,PEARLS)&&dressings==1,"the necklace once more");
        ++g_load_over_gen;dressings=0;go(30);
        expect(dressings==(on?0:3),on?"nothing to put on after a loading screen, although the chain was visible in between":"one_place=0 is as in 0.42.6: three times again");
        expect(said("no longer left out")==(on?0:1),"what the notes say about it");
    }
    else if(name=="taken_off"){              // the necklace alone goes, nobody dresses her (made up: no log shows it)
        plus(PEARLS);go(30);
        wanted=look;std::erase_if(body,[](const Item& i){return i.h==PEARLS;});
        dressings=0;go(30);
        expect(contains(body,CHAIN_PIECE)==on,on?"the chain is back once nothing covers it":"one_place=0 is as in 0.42.6: the chain stays away");
        expect(dressings==(on?1:0),"no more than one dressing for it");
    }
    else if(name=="early"){                  // the game's own places are not read yet: those known since long do
        places_read=false;
        plus(BAKED);go(30);
        expect(contains(body,BAKED)&&dressings==(on?1:3),"the places of the game's files are not read yet");
    }
    else if(name=="necklaces"){              // two of one kind
        wanted=list({HEAD,HAIR,TOP,SHOES,SECOND,PEARLS});body=look;go(30);
        expect(contains(body,PEARLS)&&dressings==(on?1:3),"two necklaces");
        wanted=list({HEAD,HAIR,TOP,SHOES,SECOND,PEARLS,SECOND});dressings=0;forget();go(30);
        expect(contains(body,SECOND)&&!contains(body,PEARLS)&&dressings==(on?1:3),"the first one named once more at the end: it is the later one now");
    }
    else if(name=="copy"){                   // F5's own copy of her counts as ready after the first time
        g_subj.on=true;g_subj.ptr=0x5000;
        plus(PEARLS);go(2.2);
        expect(g_subj.look_in==on,on?"F5's copy is ready":"one_place=0 is as in 0.42.6: F5's copy waits for the third time");
        go(10);
        expect(g_subj.look_in,"F5's copy is ready in the end");
    }
    else if(name=="as_before"){              // everything else is tried three times, as it was
        never={PEARLS};
        three(list({HEAD,HAIR,TOP,SHOES,SECOND,PEARLS}),list({HEAD,HAIR,TOP,SHOES,SECOND}),"its rival stands before it in the list");
        never={SECOND,PEARLS};forget();
        three(list({HEAD,HAIR,TOP,SHOES,SECOND,PEARLS}),list({HEAD,HAIR,TOP,SHOES}),"its rival is not worn either");
        never={TOP};forget();
        three(look,list({HEAD,HAIR,SHOES,CHAIN_PIECE}),"nothing else wants its place");
        never={NOWHERE};forget();
        three(list({HEAD,NOWHERE,HAIR,TOP,SHOES}),list({HEAD,HAIR,TOP,SHOES}),"nobody knows its place");
        never={UPPER};forget();
        three(list({HEAD,HAIR,UPPER,SHOES,TOP}),list({HEAD,HAIR,SHOES,TOP}),"a part of the body itself");
        never={KIT};forget();
        three(list({HEAD,HAIR,KIT,TOP}),list({HEAD,HAIR,TOP}),"a set that takes a second place too");
        never={CHAIN_PIECE,TOP2};forget();
        three(list({HEAD,HAIR,TOP2,SHOES,CHAIN_PIECE,PEARLS}),list({HEAD,HAIR,SHOES,PEARLS}),"one piece is covered, another one is really missing");
        never.clear();sticky={STRAY};forget();
        three(list({HEAD,HAIR,TOP,SHOES,CHAIN_PIECE,PEARLS}),list({HEAD,HAIR,TOP,SHOES,PEARLS,STRAY}),"something is on that should not be");
    }
    else if(name=="head"){                   // a head is never given up on, and never counts as covered
        for(const uint32_t h:{HEAD,KNOWN_HEAD}){
            never={h};g_src_head=h==HEAD?HEAD:0;forget();g_fail_streak=0;g_next=0;++g_load_over_gen;dressings=0;
            wanted=list({h,HEAD2,HAIR,TOP});body=list({HEAD2,HAIR,TOP});go(60);
            expect(dressings>4,"the head is asked for again and again");
        }
    }
    else if(name=="whole_pick"){             // a whole look was chosen and its colours are not on yet: that is still put on
        plus(PEARLS);go(30);dressings=0;
        full_pending_now=differs=true;go(0.6);
        expect(dressings==1,"a look chosen by hand goes on, covered piece or not");
        full_pending_now=differs=false;go(30);
        expect(dressings==1,"and once it is on it stays");
    }
    else return 2;
    if(bad)printf("one_place %s%s: %d wrong\n",name.c_str(),on?"":" (off)",bad);
    return bad!=0;
}
"""
code = code.replace("@HEAD@", heads).replace("@UPPER@", bodies)
runs = [(n,) for n in ("chain", "again", "taken_off", "early", "necklaces", "copy", "as_before", "head", "whole_pick")]
run({"one_place": (code, runs + ([(n, "off") for (n,) in runs] if has else []))})
print("PASS a piece whose place a later one took does not dress her again, and comes back when that one goes")
