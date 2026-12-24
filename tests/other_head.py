"""The main character you do not play wears the head copied onto them (#80, ini other_head=1) - no game needed.

A player's log (0.41.1): the save is loaded with Jason played, and Lucia stands in the world with her own head although her
saved character has a copied one, twice in one evening. companion_tick gives the one not played their hair, beard, make-up,
nails, tattoos and body sliders back, but never the copied head: story_style.inc read only the cosmetics of the saved set,
and CompanionChoice::valid took nothing but the stock head for a body of their own.

This builds the real code (CompanionChoice, CompanionActor and the whole of companion_tick, the check of a copied face, the
face overlay and the story bodies) with stand-ins for the game and replays a load, a dress by the game, a cutscene, a head
that comes late, is refused or never shown, a game that puts their own back, and every state in which nothing may be put on.
On 0.42.4 the head never goes on. What the game itself does with the head is a GUESS until it is played."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source/src"
read = lambda n: (SRC / n).read_text(encoding="utf-8", errors="replace")
gate, creator, wear_ui, style, plugin = (read(n) for n in ("dressgate.inc", "creator.inc", "wear_ui.inc", "story_style.inc", "plugin.cpp"))


def section(text, first, after):
    start = text.index(first)
    return text[start:text.index(after, start)]


has = lambda text, what: what in text
new = has(wear_ui, "bool fc_checked_on(")
actor = "struct CompanionHead {" if has(gate, "struct CompanionHead {") else "struct CompanionActor {"
owner = section(gate, "bool companion_head_owner(", "\n}\n") + "\n}\n" if has(gate, "bool companion_head_owner(") else ""

head = (Path(__file__).parent / "story_visibility.cpp").read_text().split("namespace vise")[0]
code = head + r"""
#include <cmath>
#include <cstdarg>
#include <cstring>
#include <functional>
#include <map>
#include <unordered_map>
#include "core/equipment.hpp"
#include "core/redress.hpp"
#include "core/delivery.hpp"
#include "core/settle.hpp"
#include "face_copy.inc"
constexpr uint64_t CHILD=666, HIM=2002, HER=1001, OTHERS=3003;   // models: a child, a man, two women
bool model_child(uint64_t m){return m==CHILD;}
#include "face_pick.inc"
int fails=0;
void check(const char* name,bool ok){ if(!ok)++fails; printf("%s %s\n",ok?"PASS":"FAIL",name); }
bool loud=false;
int head_lines=0;
void logf(const char* f,...){ char b[600]; va_list a; va_start(a,f); vsnprintf(b,sizeof b,f,a); va_end(a); head_lines+=strstr(b,"copied head")!=nullptr; if(loud)puts(b); }
#define gt_say logf
namespace vise { struct NativeHandle { uint32_t lo=0,hi=0; bool valid() const { return lo; } }; }
constexpr size_t GT_MAX=128;
enum class Stage { Off, Ready } g_stage=Stage::Ready;
struct { bool enabled=false,custom_looks=true,body_meshes=true,companion_hair=true,shape=true,other_head=true,fc_drop_part=false; uint64_t src_model=0; } g_cfg;
struct { bool on=false,open=false; } g_subj,g_pe,g_cc;
bool g_bs_on,g_load_screen,g_load_now,g_hl_transition,g_gt_on=true,g_shape_ok=true,saving,fresh=true;
uint32_t g_who_played=PERSCHAR_JASON,g_load_over_gen=1,g_ol_file_generation=0,g_character_revision[2]{};
uint64_t g_src_active=0;
List g_src_items;
std::vector<int> g_wd_kind_slots{1};
std::atomic<bool> g_gt_own_target{true};
double g_now=100;
bool story_saving(){return saving;}
bool who_fresh(){return fresh;}
uint32_t other=PERSCHAR_LUCIA;               // the one not played
constexpr uintptr_t ME=1,THEM=2;
uintptr_t real_player_ptr(){return ME;}
uint32_t gt_who_of(uintptr_t p){return p==ME?g_who_played:other;}
bool gt_ped_live(uintptr_t){return true;}
int wd_sex_of_model(uint64_t m){return m==HIM?2:1;}
int wd_body_sex(){return 0;}                 // the edited body: nobody is edited here
int hold_outfit(uint64_t){return 2;}
int wd_kind_of(uint32_t h){return h>=0x31000000&&h<0x32000000?31:h>=0x02010101&&h<=0x020101ff?1:-1;}   // hair, clothes
bool wd_face_drop_part(){return g_cfg.fc_drop_part;}
bool wd_exact_same(const List& a,const List& b){return a.size()==b.size() && std::is_permutation(a.begin(),a.end(),b.begin(),b.end());}
struct WearSet { facecopy::Face face; };
struct WdOwner { double since=-100,last=-100; bool in=false; };
std::map<uint64_t,WdOwner> g_wd_owner;
double comes_in=1.6;                         // a person is in memory this long after they are asked for
int holds=0;
int wd_hold_set(const WearSet& w){
    if(!w.face.on()) return 2;
    ++holds;
    auto& o=g_wd_owner[w.face.model];
    if(g_now-o.last>30) o.since=g_now,o.in=false;
    o.last=g_now; o.in=g_now-o.since>=comes_in;
    return 2;
}
// ---- the people on this PC, as the adults-only reader has them
struct PersonRead { List items; };
Item head1,head2,head3;                      // three heads that are nobody's of the story
bool person_load(uint64_t m,PersonRead& r,std::string*){
    if(m==HER) r.items={head1}; else if(m==OTHERS) r.items={head2}; else if(m==HIM) r.items={head3}; else return false;
    return true;
}
""" + section(wear_ui, "struct FcVerdict {", "void fc_checked_forget(") + (
    "" if new else "bool fc_checked_on(const facecopy::Face&,int,std::string* =nullptr){return false;}\n") + section(
    creator, "struct CompanionChoice {", "CompanionChoice read_companion(uint32_t who)") + r"""
CompanionChoice g_companion;
uint32_t g_companion_revision=0;
uint64_t g_companion_serial=0;
List look;                                   // a whole look chosen for them
CompanionChoice read_companion(uint32_t who){
    CompanionChoice p; p.who=who; p.load=g_load_over_gen; p.file=g_ol_file_generation;
    if(!look.empty()) p.model=who==PERSCHAR_JASON?HIM:HER,p.source=look;
    return p;
}
// ---- their saved file: sliders, a hairstyle and the copied head (what story_style reads of it is checked below)
struct Doc { std::vector<Item> hair; facecopy::Face face; };
struct Mirror { uint64_t serial=1; Doc document; std::unordered_map<uint32_t,float> values; } mirror;
const Mirror& cc_mirror(uint32_t){return mirror;}
namespace story_style { constexpr int cut=31; }
struct Style {
    struct { std::map<int,List> kinds; bool has(int k) const {return kinds.count(k)!=0;} } picks;
    facecopy::Face face; int body=0;
    void read(const Doc& d){ picks.kinds.clear(); if(!d.hair.empty()) picks.kinds[31]=d.hair; face=d.face; }
    bool resident() const {return true;}
    bool removals_hold(const List&) const {return true;}
    List companion(List row,const List&,bool=true) const {
        if(!picks.has(31)) return row;
        std::erase_if(row,[](Item i){return wd_kind_of(i.h)==31;});
        for(auto i:picks.kinds.at(31)) row.push_back(i);
        return row;
    }
} g_companion_style;
bool gt_preview_piece(const Item& i){return wd_kind_of(i.h)==1;}
""" + section(gate, "std::vector<Item> companion_clothes(", "// A temporary body may stand in") + r"""
struct CopyAppearance { static bool keeps(const List&,const List&){return true;} static bool legal(const List&){return true;} };
struct Entry { List bad,visible,selected; bool from_switch=false,body_meshes=false; uint64_t model=0;
    bool same_source(uint64_t,const List&,bool) const {return false;} bool matches(const List&) const {return false;}
    List garments(const List&) const {return {};} List restore(const List&,const List&) const {return {};} };
struct { Entry e; Entry& slot(uint32_t){return e;} bool allowed() const {return false;} bool current() const {return true;} } g_copy_recovery;
struct ShowerOutfit { template<class F> static List combine(const List& a,const List& now,F keep){ List r; for(auto i:a) if(!keep(i)) r.push_back(i); for(auto i:now) if(keep(i)) r.push_back(i); return r; } };
void prime_portrait(const List&){}
int nk_def_type(uint32_t){return 1;}
namespace outfit_parts { bool complete(const List& want,const List& shown,bool){ return std::all_of(want.begin(),want.end(),[&](Item i){return std::find(shown.begin(),shown.end(),i)!=shown.end();}); } }
struct { uint64_t seq=0; uint64_t last(uintptr_t){return seq;} } g_other_dresses;
int store_of(uintptr_t){return 1;}
std::unordered_map<uint32_t,float> sliders;     // the body as it stands in the world
std::unordered_map<uint32_t,float> read_body(uintptr_t){return sliders;}
void set_param(int,uint32_t id,float v){sliders[id]=v;}
// ---- the game: what they wear, what it takes, when an outfit's files are in
List worn;
bool takes_head=true,refuses_head=false,takes_all=true;
double file_wait=0.2;
int put_ons=0,head_puts=0,made=0,reads=0;
bool any_head_of_ours(const List& v){return std::any_of(v.begin(),v.end(),[](Item i){return i==head1||i==head2||i==head3;});}
List capture(vise::NativeHandle){++reads;return worn;}
struct Out { uint8_t look[24]{}; List want; double at=0; };
std::vector<Out> g_gt_outs;
int gt_out_find(const List& w){ for(size_t i=0;i<g_gt_outs.size();++i) if(g_gt_outs[i].want==w) return int(i); return -1; }
int gt_out_make(const List& w,std::string* why,uint32_t* item){
    ++made;
    if(refuses_head) for(auto i:w) if(any_head_of_ours({i})){ *why="a piece the game refuses now"; *item=i.h; return -1; }
    Out o; o.want=w; o.look[0]=uint8_t(g_gt_outs.size()); o.at=g_now; g_gt_outs.push_back(o); return int(g_gt_outs.size())-1;
}
int gt_fits_raw(const uint8_t* l,uint64_t,uint64_t*){return g_now-g_gt_outs[l[0]].at>=file_wait?1:-1;}
bool apply_request(vise::NativeHandle,std::pair<uint64_t,uint64_t> id){
    List w=g_gt_outs[size_t(id.first&0xff)].want;
    ++put_ons; head_puts+=any_head_of_ours(w);
    if(!takes_all && any_head_of_ours(w)) return true;       // the game drops the whole outfit without a word
    if(!takes_head){ List r; for(auto i:w) if(!any_head_of_ours({i})) r.push_back(i); if(std::none_of(r.begin(),r.end(),[](Item i){return story_body::place(i.h)==story_body::head;})) for(auto i:worn) if(story_body::place(i.h)==story_body::head) r.push_back(i); w=r; }
    worn=w; return true;
}
""" + section(gate, "struct RefusedPiece {", "bool companion_available(") + section(
    gate, "bool companion_available(uint32_t h, int resident)\n{", "struct CompanionHead {" if actor.startswith("struct CompanionHead") else "struct CompanionActor {") + section(
    gate, actor, "std::unordered_map<uintptr_t,CompanionActor>") + r"""
std::unordered_map<uintptr_t,CompanionActor> g_companion_actors;
""" + owner + section(gate, "bool companion_tick(uint32_t who", "void companion_answer(") + r"""
// ---- the replay
Item shirt{0x02010101,1},trousers{0x02010102,2},stock_hair{0x31000001,3},cut{0x31000002,4};
List stock(uint32_t who){
    List v;
    if(who==PERSCHAR_LUCIA) { for(const auto& p:story_body::lucia) v.push_back({p.h,p.variant}); }
    else for(const auto& p:story_body::jason) v.push_back({p.h,p.variant});
    v.push_back(shirt); v.push_back(trousers); v.push_back(stock_hair); return v;
}
facecopy::Face face_of(uint64_t m,Item h){ facecopy::Face f; f.model=m; f.pieces={h}; f.places={facecopy::P_HEAD}; f.name="Test"; return f; }
Item head_of(const List& v){ Item h{}; for(auto i:v) if(story_body::place(i.h)==story_body::head) h=i; return h; }
bool wears(Item h){ return head_of(worn)==h && std::count_if(worn.begin(),worn.end(),[](Item i){return story_body::place(i.h)==story_body::head;})==1; }
bool rest_is(const List& before){ auto s=[](List v){std::erase_if(v,[](Item i){return story_body::place(i.h)==story_body::head||wd_kind_of(i.h)==31;});return v;}; return wd_exact_same(s(before),s(worn)); }
bool cutscene=false;
void run(double seconds,const std::function<void()>& each={}){
    for(const double end=g_now+seconds;g_now<end;){
        g_now+=0.033;
        if(each) each();
        const uint64_t before=g_other_dresses.seq;
        companion_tick(other,THEM,{7,1},cutscene,1);
        (void)before;
    }
}
void dress(const List& v){ worn=v; sliders={{0x100,0.f}}; ++g_other_dresses.seq; }   // the game dresses them
void world(uint32_t who){                                       // a save is loaded; the other one is played
    g_now+=1000; other=who; g_who_played=who==PERSCHAR_LUCIA?PERSCHAR_JASON:PERSCHAR_LUCIA; ++g_load_over_gen; ++mirror.serial;
    mirror.document.hair={cut}; mirror.document.face=who==PERSCHAR_LUCIA?face_of(HER,head1):face_of(HIM,head3); mirror.values={{0x100,0.5f}};
    look.clear(); g_companion_actors.clear(); g_gt_outs.clear(); g_wd_owner.clear(); g_fc_verdicts.clear();
    takes_head=takes_all=fresh=true; refuses_head=saving=cutscene=g_cc.open=g_subj.on=g_pe.on=g_bs_on=g_load_screen=false;
    g_cfg.other_head=g_cfg.custom_looks=true; g_cfg.fc_drop_part=false; comes_in=1.6; file_wait=0.2;
    dress(stock(who)); put_ons=head_puts=made=reads=holds=0;
}
Item copied(){ return other==PERSCHAR_LUCIA?head1:head3; }
Item own(){ return other==PERSCHAR_LUCIA?Item{0x144e6ee3u,story_body::base}:Item{0x1ffa54dcu,story_body::base}; }
int main(int argc,char**){
    loud=argc>1;
    std::vector<Item> free;
    for(auto h:zt::HEADS) if(story_body::place(h)==story_body::head && h!=0x144e6ee3u && h!=0x1ffa54dcu && !in(zt::CHILD_ITEMS,h) && free.size()<3) free.push_back({h,story_body::base});
    check("(the test has three heads that are nobody's of the story)",free.size()==3);
    if(free.size()<3) return 1;
    head1=free[0]; head2=free[1]; head3=free[2];
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        const std::string n=who==PERSCHAR_LUCIA?"Lucia":"Jason";
        auto say=[&](std::string s,bool ok){ check((n+", not played: "+s).c_str(),ok); };
        world(who); const auto before=worn; run(1.0);
        say("a second after the load the saved hair is on, and nothing waits for the head",std::count(worn.begin(),worn.end(),cut)==1 && wears(own()) && put_ons==1);
        run(3.0);
        say("#80: the copied head is on within 4 s of the load",wears(copied()));
        say("the hair stays on and everything else is as the game dressed them",std::count(worn.begin(),worn.end(),cut)==1 && rest_is(before));
        say("two outfits were enough",put_ons==2 && head_puts==1);
        const int r=reads; run(300);
        say("then nothing more is read or put on for five minutes",put_ons==2 && reads-r<=2);
        say("the saved sliders are on under the copied head",sliders[0x100]==0.5f);
        List mission=stock(who); mission.push_back({0x02010109,9}); dress(mission); run(2);
        say("dressed by the game for a mission: the head comes back, the clothes are the mission's",wears(copied()) && rest_is(mission) && put_ons==3 && sliders[0x100]==0.5f);
    }
    // the last one who was played: they wear it already
    world(PERSCHAR_LUCIA); { auto v=stock(other); std::erase_if(v,[](Item i){return i==own()||i==stock_hair;}); v.push_back(cut); v.push_back(head1); dress(v); } run(60);
    check("handed over with the head on: nothing is put on",wears(head1) && !put_ons);
    { auto v=worn; std::erase(v,cut); v.push_back(stock_hair); dress(v); } run(3);
    check("their stock hair under the copied head: the saved cut goes on, the head stays",wears(head1) && std::count(worn.begin(),worn.end(),cut)==1 && put_ons==1);
    // only the head was changed on them
    world(PERSCHAR_LUCIA); mirror.document.hair.clear(); ++mirror.serial; run(4);
    check("someone with nothing but a copied head gets it too",wears(head1) && put_ons==1);
    // the owner never comes in
    world(PERSCHAR_LUCIA); comes_in=1e9; run(120);
    check("the head's owner never comes into memory: her own head and the saved hair, one outfit",wears(own()) && put_ons==1 && std::count(worn.begin(),worn.end(),cut)==1);
    // refused, not shown, dropped with the whole outfit, put back: never an endless fight, and never less than 0.42.4
    world(PERSCHAR_LUCIA); refuses_head=true; run(1200);
    check("a head the game refuses: three requests, the hair stays on",head_puts==0 && made<=5 && wears(own()) && std::count(worn.begin(),worn.end(),cut)==1);
    world(PERSCHAR_LUCIA); takes_head=false; run(1200);
    printf("a game that never shows the head: %d outfits, %d with it, in 20 minutes\n",put_ons,head_puts);
    check("a game that never shows the head: three tries, the hair stays on",head_puts==3 && put_ons<=7 && wears(own()) && std::count(worn.begin(),worn.end(),cut)==1);
    world(PERSCHAR_LUCIA); takes_all=false; comes_in=0; run(1200);
    printf("a game that drops an outfit with the head: %d outfits, %d with it, in 20 minutes\n",put_ons,head_puts);
    check("a game that drops the whole outfit because of the head: the hair goes on without it",head_puts==3 && std::count(worn.begin(),worn.end(),cut)==1 && wears(own()));
    world(PERSCHAR_LUCIA); { double next=g_now; run(600,[&]{ if(g_now>=next){ next=g_now+2.5; dress(stock(other)); } }); }
    printf("a game that dresses her anew every 2.5 s: %d outfits with the head in 10 minutes\n",head_puts);
    check("a game that dresses her anew every 2.5 s: the head is given up after four",head_puts<=4);
    world(PERSCHAR_LUCIA); { double next=g_now; run(1800,[&]{ if(g_now>=next){ next=g_now+45; dress(stock(other)); } }); }
    check("a head lost now and then (every 45 s) comes back each time",head_puts>=38 && head_puts<=41);
    // the set changes while they stand there
    world(PERSCHAR_LUCIA); run(4); mirror.document.face=face_of(OTHERS,head2); ++mirror.serial; run(4);
    check("another head copied onto her: that one goes on",wears(head2));
    mirror.document.face={}; ++mirror.serial; run(4);
    check("the copied head taken off in the set: her own head comes back, with the eyes that belong to it",wears(own()) && story_body::own(other,story_body::inspect(worn)));
    // the switch, changed in modmee.ini while they stand there: it counts at once, like a changed set
    world(PERSCHAR_LUCIA); { const auto before=worn; run(4); g_cfg.other_head=false; run(4);
    check("other_head=0 written while the game runs: her own head comes back, with the eyes that belong to it",wears(own()) && story_body::own(other,story_body::inspect(worn)));
    check("and her saved hair and her clothes stay",std::count(worn.begin(),worn.end(),cut)==1 && rest_is(before)); }
    g_cfg.other_head=true; run(4);
    check("other_head=1 written again: the copied head goes on",wears(head1));
    { const int p=put_ons; run(300); check("then nothing more is put on for five minutes",put_ons==p); }
    world(PERSCHAR_LUCIA); g_cfg.other_head=false; run(20); { const int p=put_ons; g_cfg.other_head=true; run(4);
    check("other_head=1 written while the game runs, never on before: one outfit, and the head is on",wears(head1) && put_ons==p+1); }
    // every state in which nothing may be put on
    struct Case { const char* name; std::function<void()> set; bool hair; };
    const std::vector<Case> cases={
        {"in a cutscene",[]{cutscene=true;},false},{"with F5 open",[]{g_cc.open=true;},false},{"with F5's copy up",[]{g_subj.on=true;},false},
        {"while the game saves",[]{saving=true;},false},{"under a load screen",[]{g_load_screen=true;},false},
        {"while the played one is not known for sure",[]{fresh=false;},false},{"in the people editor",[]{g_pe.on=true;},false},
        {"while a whole look is chosen for them",[]{look=stock(PERSCHAR_LUCIA);},true},
        {"when the owner is a child",[]{mirror.document.face=face_of(CHILD,head1);},true},
        {"when the owner's body is the other sex's",[]{mirror.document.face=face_of(HIM,head3);},true},
        {"when the head is not that person's",[]{mirror.document.face=face_of(HER,head2);},true},
        {"when it is the other lead's own head",[]{mirror.document.face=face_of(HER,{0x1ffa54dcu,story_body::base});},true},
        {"when nobody on this PC has that record",[]{mirror.document.face=face_of(4004,head1);},true},
        {"with other_head=0",[]{g_cfg.other_head=false;},true},
    };
    for(const auto& c:cases){
        world(PERSCHAR_LUCIA); c.set(); ++mirror.serial; run(60);
        check((std::string("no copied head goes on ")+c.name).c_str(),!head_puts && wears(own()));
        if(!c.hair) check((std::string("and nothing else ")+c.name).c_str(),!put_ons);
    }
    world(PERSCHAR_LUCIA); cutscene=true; run(20); cutscene=false; run(4);
    check("the head goes on once the cutscene is over",wears(head1));
    world(PERSCHAR_LUCIA); g_cfg.other_head=false; run(60);
    check("other_head=0 is 0.42.4: the hair goes on, nobody's model is asked for",std::count(worn.begin(),worn.end(),cut)==1 && put_ons==1 && !holds);
    world(PERSCHAR_LUCIA); look=stock(PERSCHAR_LUCIA); run(30);
    check("a whole look keeps its own head and asks for nobody else",!holds && !head_puts);
    printf("%d failed\n",fails);
    return fails?1:0;
}
"""
bad = 0


def ok(name, good):
    global bad
    print(("PASS " if good else "FAIL ") + name)
    bad += not good


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "other_head.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-everything",
                    "-I", str(SRC), str(tmp / "other_head.cpp"), "-o", str(tmp / "other_head")], check=True)
    r = subprocess.run([str(tmp / "other_head")] + sys.argv[1:], text=True, capture_output=True, timeout=300)
    print(r.stdout[-(14000 if len(sys.argv) < 2 else 400000):], r.stderr[-3000:], sep="")
    bad += r.returncode != 0

# the saved set's copied head reaches the companion, through the reader every other user of the file goes through
reader = section(style, "    void read(const modmee::Document& document) {", "    Row companion(Row selected")
ok("the companion reads the copied head of the saved set", "facecopy::read_line(row.c_str(),face)" in reader)
if "facecopy::read_line(row.c_str(),face)" in reader:
    text = (ROOT / "tests/lucia_style.py").read_text()
    scope = {"__file__": str(ROOT / "tests/lucia_style.py"), "__name__": "harness"}
    exec(text[:text.index("with TemporaryDirectory() as directory:")], scope)
    small = scope["code"]
    small = small[:small.index("int main(){")] + r"""
int main(){
    modmee::Document d;
    for(const char* l:{"# Modmee profile 2","size 1.0","wear 31 1d013211","copyface 95460bfdb3907738 da41b1ae:00000007:378ad10c",
                       "copyfacename Test","copyfacebefore jaw_w 0.5","xcopyface 00000000000003e9 11111111:00000001:378ad10c"}) d.lines.push_back(l);
    story_style::Profile p; p.read(d);
    printf("model %016llx, %zu pieces, hair %d\n",(unsigned long long)p.face.model,p.face.pieces.size(),int(p.picks.has(31)));
    if(!(p.face.on() && p.face.model==0x95460bfdb3907738ull && p.face.pieces.size()==1 && p.face.pieces[0].h==0xda41b1aeu && p.picks.has(31))) return 1;
    if(p.picks.face.on()) return 2;   // never among the picks: those hold the hair back until every owner is in
    modmee::Document without; without.lines={"# Modmee profile 2","size 1.0","wear 31 1d013211","xcopyface 00000000000003e9 11111111:00000001:378ad10c"};
    p.read(without);
    return p.face.on() ? 3 : 0;       // the set of the other sex's body is not theirs, and an old head does not stay behind
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "read"
        subprocess.run(["clang++", "-std=c++20", "-O0", "-Wno-everything", "-I", str(SRC), "-x", "c++", "-", "-o", str(exe)], cwd=tmp, input=small, text=True, check=True)
        r = subprocess.run([str(exe)], text=True, capture_output=True, timeout=60)
        print(r.stdout, end="")
        ok(f"read from a file: the own body's row, not among the picks, not the other body's (exit {r.returncode})", r.returncode == 0)
ok("the switch other_head is in the settings", '{"other_head", &Config::other_head' in plugin and bool(re.search(r'"other_head=[01]\\n"', plugin)))
if bad:
    raise SystemExit("other head: FAILED")
print("PASS: the one you do not play wears the head copied onto them")
