"""Reports #103 and #99: after glasses, a hat or a mask from the item wheel no other outfit can be chosen any more. In the
players' logs the dress gate stops writing after 400 lines, which the copies in the menus use up, and nothing says whether an
outfit the game asked for is on afterwards. This runs the production code: the stock of lines (core/say_budget.hpp, gt_say)
and the look at the body after each outfit of the game's (outfit_watch.inc).
Run python3 tests/gate_lines.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
gate = (src / "dressgate.inc").read_text()
body = (src / "story_body.inc").read_text()
watch_file = src / "outfit_watch.inc"
watch = watch_file.read_text() if watch_file.exists() else ""


def section(text, first, after):
    start = text.index(first)
    return text[start:text.index(after, start)]


say = section(gate, re.search(r"void gt_say\(const char\* fmt, \.\.\.\)[^;\n]*\n\{", gate).group(), "int gt_out_find(")
fails = []


def check(name, ok):
    print("PASS" if ok else "FAIL", name)
    if not ok:
        fails.append(name)


# ---- 1. the text: every way an outfit of the game's can end says so, and the watch changes nothing
gt_body = section(gate, "void gt_body(GtRegs* r", "void gt_body_safe(")
mixed = section(gt_body, "if (story_body::inspect(game).mixed(who)) {", "// Jason's first shower dress preceded")
check("an outfit with pieces of the other lead that is left alone gets a line", mixed.count("gt_say(") == 2)
missed = section(gate, "void gt_missed_me()", "bool gt_handles(")
check("... also when it came while the mod's tick ran",
      "gt_say(" in section(missed, "g_wheel_picked=false;", "g_gt_cur = -1;"))
tick = section(gate, "void gt_tick()\n{", "    // copies of the played character: gone")
drops = [tick[max(0, m.start() - 420):m.start()] for m in re.finditer(r"discard_pending\(\);", tick)]
check("an outfit dropped on its way gets a line", len(drops) == 2 and all("gt_say(" in d for d in drops))
wheel_drop = section(tick, "if (g_gt_pend>=0 && g_story_pending.wheel", "// A missed callback advances")
check("a pick from the item wheel that is dropped gets a line", "gt_say(" in wheel_drop)
check("the watch runs in the gate's tick, once, after the missed dresses",
      tick.count("g_outfit_watch.tick();") == 1 and tick.index("gt_missed_me();") < tick.index("g_outfit_watch.tick();")
      if "g_outfit_watch.tick();" in tick else False)
plain = "\n".join(line.split("//")[0] for line in watch.splitlines())
check("the watch only reads", bool(plain) and not re.search(
    r"apply|gt_hand|gt_queue|put_on|call\(|wr\(|safe_write|memcpy|g_gt_cur\s*=[^=]|g_gt_pend\s*=[^=]|edited\s*=[^=]", plain))
if fails or not watch:
    raise SystemExit(f"{len(fails)} FAILED")

# ---- 2. what it says
code = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <utility>
#include <vector>
#include "core/say_budget.hpp"
struct Item{uint32_t h=0,v=0;bool operator==(const Item&)const=default;};
bool contains(const std::vector<Item>& row,uint32_t h){for(auto& i:row)if(i.h==h)return true;return false;}
constexpr uint32_t PERSCHAR_LUCIA=0xd058819f,PERSCHAR_JASON=0x072b3ff4;
double g_now=0;
std::vector<std::string> log_;
void logf(const char* f,...){char b[2048];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);log_.push_back(b);}
modmee::SayBudget g_gt_lines;
""" + say + r"""
// Garments are 0x100 and up here, head and body are below; the mod chooses those.
std::vector<Item> companion_clothes(const std::vector<Item>& row){
    std::vector<Item> c;for(auto& i:row)if(i.h>=0x100)c.push_back(i);
    std::sort(c.begin(),c.end(),[](Item a,Item b){return a.h<b.h;});return c;
}
std::string wd_names(const std::vector<uint32_t>& hs){std::string s;for(auto h:hs){char b[16];snprintf(b,sizeof b,"%s%x",s.empty()?"":", ",h);s+=b;}return s;}
struct GtGame{std::vector<Item> pieces;uintptr_t stripped_on=0;bool from_game=true;double at=0;uint32_t gen=0;};
std::map<uint32_t,GtGame> g_gt_game;
struct {bool on=false,open=false;} g_cc,g_subj,g_pe;
struct {uint64_t src_model=7;} g_cfg;
struct {uint64_t model=0;} g_ol;
struct Layers{bool edited=false,here=true;bool same(uint32_t,uintptr_t,uint32_t)const{return here;}} g_game_layers;
bool g_bs_on=false,g_gt_test=false,g_load_now=false,g_wheel_picked=false,shower=false,fresh=true,alive=true;
uint32_t g_who_played=PERSCHAR_LUCIA,g_load_over_gen=1;
std::atomic<uint32_t> g_gt_tops{0};
std::atomic<uint64_t> g_gt_top_last{0};
int g_gt_pend=-1,reads=0;
bool shower_active(uint32_t){return shower;}
bool who_fresh(){return fresh;}
uintptr_t real_player_ptr(){return 11;}
uint32_t gt_who_of(uintptr_t){return g_who_played;}
struct Ped{bool valid()const{return alive;}};
Ped real_player_ped(){return {};}
bool exists(Ped){return true;}
bool bs_is_body(Ped){return false;}
std::vector<Item> on;
std::vector<Item> capture(Ped){++reads;return on;}
bool full_pick(uint32_t,uint64_t m){return m==7;}
""" + watch + r"""
int fails=0;
void check(const char* name,bool ok){printf("%s %s\n",ok?"PASS":"FAIL",name);fails+=!ok;}
bool last(const char* words){return !log_.empty()&&log_.back().find(words)!=std::string::npos;}
void run(double s){for(double end=g_now+s;g_now<end;){g_now+=0.05;g_outfit_watch.tick();}}
void ask(std::vector<Item> row,bool from_game=true){auto& g=g_gt_game[g_who_played];g.pieces=std::move(row);g.at=g_now;g.from_game=from_game;++g.gen;}
int main(){
    // the stock of lines
    {
        modmee::SayBudget b;int copies=0,own=0;
        for(int i=0;i<5000;++i)copies+=b.take(1,true);
        check("the copies in the menus cannot use up all lines",copies==340);
        for(int i=0;i<5000;++i)own+=b.take(1,false);
        check("60 are left for the played character then",own==60 && b.left_out()==4660+4940 && b.left_out()==0);
        check("a line comes back every 3 seconds",!b.take(3.9,false) && b.take(4.1,false) && !b.take(4.2,false));
        check("... for the copies only above the 60",!b.take(4+3*59,true) && b.take(4+3*62.5,true));
        own=0;for(int i=0;i<5000;++i)own+=b.take(1e6,false);
        check("the stock never grows past 400",own==400);
        modmee::SayBudget back;back.take(100,false);
        check("a clock that runs back gives nothing and breaks nothing",back.take(50,false) && back.take(50,true));
    }
    g_now=10;
    for(int i=0;i<1000;++i)gt_say("the game dresses a copy of %s (%d)","Lucia",i);
    const size_t before=log_.size();
    gt_say("the game dresses %s in its outfit","Lucia");
    check("after a thousand lines about copies the one about the played character is written",before==340 && last("the game dresses Lucia in its outfit"));
    check("... and a line says how many are missing",log_.size()==before+2 && log_[before].find("660 lines left out")!=std::string::npos);
    log_.clear();g_now=1e5;

    // the outfit is on
    on={{1},{2},{0x100},{0x101}};ask({{9},{0x101},{0x100}});
    run(1.4);check("nothing is looked at in the first moment",log_.empty() && reads==0);
    run(0.3);check("the garments the game asked for are on: one line",log_.size()==1 && last("Lucia wears the 2 garments the game asked for"));
    run(60);check("... and only one, the body is read once",log_.size()==1 && reads==1);
    // it is not
    ask({{9},{0x101},{0x102}});run(2);
    check("another garment is on instead: the line names both",log_.size()==2 && last("does NOT wear") && last("missing: 102") && last("instead: 100") && last("a whole look 1"));
    g_game_layers.edited=true;g_gt_game[g_who_played].stripped_on=11;ask({{0x102}});run(2);
    check("... and what decides it in the gate",log_.size()==3 && last("still count 1") && last("without a body 1"));
    g_game_layers.edited=false;g_gt_game[g_who_played].stripped_on=0;
    // a newer one replaces the one before
    log_.clear();on={{0x103}};ask({{0x101}});run(1);ask({{0x103}});run(1);
    check("a newer outfit of the game's is waited for anew",log_.empty());
    run(1);check("... and looked at alone",log_.size()==1 && last("wears the 1 garments"));
    // ours still loads
    log_.clear();ask({{0x104}});g_gt_pend=3;run(8);
    check("an outfit still loading is given time",log_.empty());
    g_gt_pend=-1;on={{0x104}};run(0.1);
    check("... and is looked at when it is in",log_.size()==1 && last("wears the 1 garments"));
    log_.clear();ask({{0x105}});g_gt_pend=3;run(13);
    check("... but not for ever",log_.size()==1 && last("does NOT wear") && last("still loading 1"));
    g_gt_pend=-1;
    // read off the body, not asked for: nothing to compare
    log_.clear();ask({{0x106}},false);run(5);check("what was only read off the body is no outfit of the game's",log_.empty());
    // F5, a load, another character
    for(int k=0;k<5;++k){
        ask({{0x107}});run(0.5);
        bool* flag=k==0?&g_cc.open:k==1?&g_subj.on:k==2?&g_bs_on:k==3?&g_load_now:&shower;
        *flag=true;run(0.1);*flag=false;
    }
    run(5);check("F5, a copy, a changed body, a load or a shower in between: not looked at",log_.empty());
    // the set from F5
    g_game_layers.edited=true;run(9);check("a set from F5 has ten seconds to go on",log_.empty());
    run(2);check("... then a line says it still waits",log_.size()==1 && last("still wait to be seen on the body"));
    run(30);check("... once",log_.size()==1);
    g_game_layers.edited=false;run(0.1);check("... and one says when that ends",log_.size()==2 && last("no longer wait"));
    g_game_layers.edited=true;run(5);g_game_layers.edited=false;run(1);check("a set that goes on in time says nothing",log_.size()==2);
    // single pieces
    log_.clear();g_gt_top_last=0x88390d3d;g_gt_tops+=2;run(0.1);
    check("single pieces the game puts on top are named",log_.size()==1 && last("2 single pieces on top") && last("88390d3d"));
    for(int i=0;i<20;++i){++g_gt_tops;run(0.05);}
    check("... at most every 2 seconds",log_.size()==1);
    run(2);check("... and none is lost",log_.size()==2 && last("20 single pieces"));
    alive=false;ask({{0x108}});run(3);check("no body to read: no line",log_.size()==2);
    return fails!=0;
}
"""
with TemporaryDirectory() as tmp:
    exe = Path(tmp) / "gate_lines"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wall", "-Wextra",
                    "-Wno-unused-parameter", "-I", str(src), "-x", "c++", "-", "-o", str(exe)], input=code, text=True, check=True, timeout=300)
    subprocess.run([str(exe)], check=True, timeout=60)
print("gate lines: ok")
