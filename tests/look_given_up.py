"""Nobody waits for a look that could not be read (modmee.ini look_given_up=1, 0.42.9).

At its first start Modmee reads one character of the game. When the game does not make that character, 0.42.7 lets F5 go on
(look_keeps_f5, tests/start_look.py). With that character chosen for Lucia, nine places still asked only "is her look ready?" and
waited for good: what was picked in F5 never reached the played Lucia, custom clothing said "her look is still being made ready",
the game's own clothes went on without what was picked, she stayed hidden for the whole hold when F5 closed, and her own sliders
were not put on. "The nearest person" said "Still loading the previous look" for everybody, for Jason too.

The production lines of the nine places and of the tick's step for her own look run here, in every state her look can be in. In all
other states nothing may differ from 0.42.7. That the state happens on a game nobody has changed is not known: five sessions in
players' logs, all before 0.42.0, all with a changed game.

Run: python3 tests/look_given_up.py [another tree]"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source" / "src"


def read(name):
    return (src / name).read_text(encoding="utf-8")


def cut(text, start, stop, after=0):
    a = text.index(start, after)
    return text[a:text.index(stop, a + 1) + len(stop)]


def around(text, inside, start, stop):
    """from the last `start` in front of `inside` to the first `stop` behind it"""
    assert text.count(inside) == 1, inside
    at = text.index(inside)
    a = text.rindex(start, 0, at)
    return text[a:text.index(stop, at) + len(stop)]


plugin, creator, orig = read("plugin.cpp"), read("creator.inc"), read("orig.inc")
new = (src / "look_given_up.inc").exists()
given = read("look_given_up.inc") if new else ""
rests = cut(plugin, "bool look_rests() {", "}\n") + cut(plugin, "void look_stops(const char* why)", "\n}\n")

keeper = around(read("wear_ui.inc"), 'held("the look is going on (the set goes with it)");', "\n    if (", "\n    }\n")
ways = cut(read("garment_studio.inc"), "const char* put_on_its_way(uint32_t who, bool& guess)", "\n}\n")
recovery = around(read("garment.inc"), "ol_busy() || story_saving() || ch_hold() || coll_valid(g_pending) ||", "\n    if(g_now<3", "\n    }\n")
paint = around(read("skin.inc"), "!eligible(g_src_active) ||", "\n    if (j ? (ol_busy()", "return local;\n")
gate = cut(read("dressgate.inc"), "const char* gt_why_not(uint32_t who, bool activity", "\n}\n")
hollow = cut(orig, "const char* orig_hold(uint32_t who)", "\n}\n")
follow = around(creator, "wait();  // a look is on its way on or off", "\n    const bool whole = ", "\n    }\n")
hold = around(creator, '"her look was still being made ready"', "\n    const char* busy = ", ";\n")
nearest = cut(read("exact_pick.inc"), "bool live_ready(uint32_t who)", "\n}\n")
own_way = around(plugin, "        // Load and subsequent re-dresses are checked on the played character in story_repair_tick.\n", "\n    if (!", "\n    g_was_enabled = true;\n")
no_look = around(plugin, "        return;  // her look is wanted, and there is none\n", "\n    if (rests && ", "there is none\n")
first = cut(plugin, "    const bool rests = ", ";\n")

program = r"""
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <utility>
#include <vector>
#define MODMEE_ANATOMY 1
constexpr uint32_t PERSCHAR_LUCIA=1,PERSCHAR_JASON=2,OL_JASON=2;
constexpr uint64_t DEFAULT_SOURCE_MODEL=77;
constexpr float CC_MIN_SIZE=.9f,CC_MAX_SIZE=1.1f;
struct Item{uint32_t h=0,v=0;bool operator==(const Item&)const=default;};
struct Ped{uint32_t lo=0,hi=0;bool valid()const{return lo!=0;}};
enum class Stage{Init,WaitModel,BuildSrc,Ready,Broken};
Stage g_stage=Stage::Init;
struct Config{bool enabled=true,look_keeps_f5=true,look_given_up=true,dress_gate=true,wear_waits=true,shape=true,frame=true;
    uint64_t src_model=DEFAULT_SOURCE_MODEL,head_model=0;float period=1;double close_hold=1.5;}g_cfg;
bool g_pool_ok=true;
bool src_default(){return g_cfg.src_model==DEFAULT_SOURCE_MODEL;}
std::vector<std::string> lines;
void logf(const char* f,...){char b[900];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))puts(b);}
std::string g_cc_later_note;

// ---- everything else that can hold them up: nothing of it is going on here
double g_now=100,g_next=0;
uint32_t g_who_played=PERSCHAR_LUCIA;
uint64_t g_src_active=DEFAULT_SOURCE_MODEL,g_head_active=0;
std::vector<Item> g_src_items;
bool g_src_force=false,g_load_screen=false,g_game_cut=false,g_load_now=false;
std::atomic<int> g_bc_want{-1};
enum class OlState{Off,Find,Hold,Apply,On,Back};
struct Src{bool valid()const{return false;}};
struct{OlState st=OlState::Off;uint32_t who=PERSCHAR_JASON;bool loaded=true,kill=false,read_only=false,ours=false;uint64_t model=5;Src src;std::vector<Item> items{{9,9}};}g_ol;
bool ol_busy(){return false;}bool ol_on(){return g_ol.st==OlState::On;}
bool story_saving(){return false;}bool un_manual_on(){return false;}bool shower_active(uint32_t){return false;}
bool who_fresh(){return true;}bool hv_on(){return false;}bool ch_hold(){return false;}bool bs_game_switching(){return false;}
bool head_on(){return g_cfg.head_model!=0;}
bool orig_due_for(uint32_t){return false;}
uint32_t g_pending=0;bool g_pending_soft=false;std::vector<Item> g_pending_reset;
bool coll_valid(uint32_t c){return c!=0;}
struct{bool open=false;}g_cc;
struct{bool on=false,cross=false,look_in=false;uintptr_t ptr=0;double since=0;std::vector<std::pair<uint32_t,float>> preview_defaults;}g_subj;
struct{bool on=false;}g_pe;
struct{int st=0;}g_wd_keep;
double g_wd_keep_kick=0,g_wd_keep_done_at=1e9;
bool g_ol_kick_real=false,g_ol_kick_force=false,g_ol_back_real=false,g_ol_backing_real=false,g_own_back_real=false;
struct ApplyNote{double at=0;Ped h;};std::vector<ApplyNote> g_apply_notes;
constexpr double CH_SETTLE=.6;
namespace story_body{int g_hollow_fix=2;}
Ped player_ped(){return{1,1};}Ped real_player_ped(){return{1,1};}
uintptr_t player_ptr(){return g_subj.on?g_subj.ptr:0x1000;}uintptr_t real_player_ptr(){return 0x1000;}

// ---- what her own look needs in the tick: her pieces, her sliders, her size
bool g_was_enabled=false;struct SrcBack{uint64_t model=0;}g_src_back;
std::vector<std::pair<uint32_t,float>> g_lucia_dofs{{1,.5f}},g_src_dofs;
std::vector<std::pair<uint32_t,float>>* g_shape_base=&g_src_dofs;
uintptr_t g_shape_hold=0,g_frame_ped=0;float g_cc_size=0,g_lucia_w1=0,g_lucia_w2=0;
std::vector<Item> on_her{{9,9}},her_own{{1,1}};
int sliders=0,dressed=0;uintptr_t shaped=0;
std::vector<Item> capture(Ped){return on_her;}
std::vector<Item> reset_body(uint32_t,const std::vector<Item>&,bool){return her_own;}
namespace her_clothes{std::vector<Item> own(const std::vector<Item>& worn,bool=false){return worn;}void note(const std::vector<Item>&,uintptr_t){}double put_at=0;}  // tests/her_clothes.py
std::vector<Item> orig_sorted(std::vector<Item> v){return v;}
bool dress(Ped,const std::vector<Item>& v,const char*){++dressed;on_her=v;return true;}
bool lucia_defaults(uintptr_t){return true;}void restore_shape(uintptr_t){}void frame_restore(){g_frame_ped=0;}
bool frame_set(uintptr_t,float,float* a=nullptr,float* b=nullptr){if(a)*a=.1f;if(b)*b=.1f;return true;}
uint32_t gt_who_of(uintptr_t){return g_who_played;}
void do_shape(uintptr_t p){shaped=p;if(g_shape_base==&g_lucia_dofs)++sliders;}
""" + given + rests + r"""
// ---- the nine places, as they stand in the source
""" + gate + hollow + nearest + ways + r"""
bool the_set_goes_on(){  // wear_ui.inc: the set picked in F5, on the one who is played
    bool stopped=false;const auto held=[&](const char*){stopped=true;};
    const auto step=[&]{""" + keeper + r"""        stopped=false;};
    step();return !stopped;
}
bool repairs_garments(){  // garment.inc
    struct{bool settled=false;}r;const uint32_t who=g_who_played;bool through=false;const auto cancel=[]{};
    const auto step=[&]{""" + recovery + r"""        through=true;};
    step();return through;
}
bool matches_the_skin(){  // skin.inc
    const uint32_t who=g_who_played;const bool j=who==PERSCHAR_JASON;const int local=0;
    const auto eligible=[](uint64_t m){return m!=0;};
    const auto step=[&]()->int{""" + paint + r"""        return 1;};
    return step()==1;
}
bool follows_the_body(){  // creator.inc: the pieces kept for the one standing in the world
    const uint32_t who=g_who_played;bool waited=false;const auto wait=[&]{waited=true;};
    const auto step=[&]{""" + follow + r"""        (void)whole;};
    step();return !waited;
}
const char* close_waits(){  // creator.inc: how long F5's close hides them
    struct{uint32_t who;double left_at=0;}g{g_who_played};int puts=0;double last=-1e9;""" + hold + r"""
    return busy;
}
bool the_round_goes_on=false;
void round(){  // plugin.cpp, from "Ready" on: what is done for her own look
    const uint32_t who=PERSCHAR_LUCIA;(void)who;const Ped ped=player_ped();const uintptr_t pptr=player_ptr();
    g_now+=.05;the_round_goes_on=false;
""" + first + no_look + own_way + r"""
    the_round_goes_on=true;  // (behind this her look is put on)
}
// ---- the states
int bad=0,checks=0;std::string now_case;
void want(bool ok,const char* what){++checks;if(!ok){++bad;printf("WRONG %s: %s\n",now_case.c_str(),what);}}
bool guess=false;
// what each place does: 1 it goes on, 0 it waits
struct All{int gate,hollow,set,wear,garments,skin,follow,hold,nearest;bool operator==(const All&)const=default;};
All ask(){
    All a;
    a.gate=!*gt_why_not(g_who_played);
    g_cfg.dress_gate=false;a.hollow=!*orig_hold(g_who_played);g_cfg.dress_gate=true;
    a.set=the_set_goes_on();
    const char* w=put_on_its_way(g_who_played,guess);a.wear=!w;
    a.garments=repairs_garments();a.skin=matches_the_skin();a.follow=follows_the_body();
    a.hold=!close_waits();a.nearest=live_ready(g_who_played);
    return a;
}
void say(const char* what,const All& got,const All& right){
    ++checks;if(got==right)return;++bad;
    printf("WRONG %s: %s\n",now_case.c_str(),what);
    const char* name[]={"the game's own clothes with what was picked (dressgate.inc)","the repair of a hollow body (orig.inc)","the set picked in F5 (wear_ui.inc)",
        "Wear in custom clothing (garment_studio.inc)","the check of the garments (garment.inc)","the match of the skin (skin.inc)",
        "the pieces kept for the world (creator.inc)","the end of F5's hold (creator.inc)","the nearest person (exact_pick.inc)"};
    const int* g=&got.gate;const int* r=&right.gate;
    for(int i=0;i<9;++i)if(g[i]!=r[i])printf("      %s: it %s, right is: it %s\n",name[i],g[i]?"goes on":"waits",r[i]?"goes on":"waits");
}
constexpr All GO{1,1,1,1,1,1,1,1,1},WAIT{0,0,0,0,0,0,0,0,0};
void fresh(){
    g_cfg=Config{};g_pool_ok=true;g_stage=Stage::BuildSrc;g_src_active=g_cfg.src_model;g_src_items.clear();g_who_played=PERSCHAR_LUCIA;
    g_subj.on=false;g_cc.open=false;g_was_enabled=false;g_own_back_real=false;g_src_back={};sliders=dressed=0;shaped=0;on_her={{9,9}};g_shape_base=&g_src_dofs;
    g_ol.st=OlState::Off;lines.clear();g_cc_later_note.clear();
}
int main(){
    // the built-in character is chosen for her and cannot be read
    fresh();now_case="chosen for her, could not be read";
    say("on its way, everybody waits",ask(),WAIT);
    look_stops("the game does not make it");
    want(g_stage==Stage::Broken && !g_cc_later_note.empty(),"the state is not the one of look_keeps_f5");
    say("nothing comes any more, so nobody waits",ask(),GO);
    round();want(sliders==1 && shaped==0x1000,"her own sliders are not put on her");want(!the_round_goes_on,"her look is put on, and there is none");
    want(!dressed,"she is dressed anew, and wears nobody's look");
    g_cc_size=1.05f;round();want(g_frame_ped==0x1000,"her own size is not put on her");g_cc_size=0;round();want(!g_frame_ped,"her size stays after it was taken back");
    now_case="chosen for her, could not be read, F5 is open";
    g_subj.on=g_cc.open=true;g_subj.ptr=0x2000;g_subj.look_in=false;sliders=0;
    round();want(sliders==1 && shaped==0x2000,"her sliders do nothing on the copy in F5");want(g_subj.look_in,"F5's copy waits for a look that never comes");
    want(live_ready(PERSCHAR_LUCIA),"the nearest person cannot be taken");
    g_subj.on=g_cc.open=false;
    say("F5 closed again",ask(),GO);
    now_case="somebody else is chosen after that";
    g_cfg.src_model=5;g_src_active=5;g_stage=Stage::WaitModel;say("that look is on its way",ask(),WAIT);
    g_stage=Stage::BuildSrc;say("that look is being read",ask(),WAIT);
    g_stage=Stage::Ready;g_src_items={{9,9}};say("that look is there",ask(),GO);
    round();want(the_round_goes_on && g_was_enabled,"the look that was chosen is not put on");
    now_case="the built-in character again, over somebody's look";
    g_cfg.src_model=DEFAULT_SOURCE_MODEL;g_src_active=DEFAULT_SOURCE_MODEL;g_src_items.clear();g_stage=Stage::BuildSrc;say("on its way",ask(),WAIT);
    look_stops("the game does not make it");
    round();want(dressed==1 && on_her==her_own && !g_was_enabled,"somebody's look stays on her, and nobody looks after it");
    round();want(dressed==1,"her own look goes on again and again");
    say("nothing comes any more",ask(),GO);

    // nobody is chosen for her
    fresh();now_case="her own look, the built-in character could not be read";g_cfg.enabled=false;
    say("while it is read: only the nearest person waits",ask(),All{1,1,1,1,1,1,1,1,0});
    look_stops("the game does not make it");
    say("nobody waits",ask(),GO);
    round();want(sliders==1,"her own sliders are not put on her");
    // Jason
    for(const bool wanted:{true,false}){
        fresh();now_case=wanted?"Jason is played, her look could not be read":"Jason is played, nobody is chosen for her";g_cfg.enabled=wanted;g_who_played=PERSCHAR_JASON;
        say("while it is read: only the nearest person waits",ask(),All{1,1,1,1,1,1,1,1,0});
        look_stops("the game does not make it");say("nobody waits",ask(),GO);
    }
    // everything else is as it was
    fresh();now_case="her look is there";g_stage=Stage::Ready;g_src_items={{9,9}};say("nobody waits",ask(),GO);
    g_src_items.clear();{const auto a=ask();want(!a.gate && !a.hollow,"her look has no pieces: the game's clothes wait for it");}
    fresh();now_case="somebody else, not read (they go back to the look before in the next tick)";g_cfg.src_model=g_src_active=5;g_stage=Stage::Broken;say("it waits, as in 0.42.7",ask(),WAIT);
    fresh();now_case="look_keeps_f5=0";g_cfg.look_keeps_f5=false;look_stops("the game does not make it");say("as in 0.42.7",ask(),WAIT);
    fresh();now_case="the game is another version";g_pool_ok=false;look_stops("the game does not make it");say("as in 0.42.7",ask(),WAIT);
#if NEW
    fresh();now_case="look_given_up=0";g_cfg.look_given_up=false;look_stops("the game does not make it");say("as in 0.42.7",ask(),WAIT);
    round();want(!sliders && !the_round_goes_on,"as in 0.42.7: the round ends there");
#endif
    printf(bad?"%d of %d checks wrong\n":"PASS %d checks\n",bad?bad:checks,checks);
    return bad!=0;
}
"""

with TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "t.cpp"
    cpp.write_text(program, encoding="utf-8")
    exe = Path(tmp) / "t"
    subprocess.run(["clang++", "-std=c++20", "-O0", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", f"-DNEW={int(new)}", "-Wall", "-Wno-unused", "-Wno-format-security",
                    str(cpp), "-o", str(exe)], check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
