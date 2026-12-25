"""Replay the production timer and opt-in rig measurements with a deterministic clock."""
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / 'source/src/plugin.cpp').read_text()
assert 'bool rig_check = false;' in source
assert 'else if (k == "rig_check") c.rig_check = on;' in source
start = source.index('    hair_hit_part();  // after the editor')
stop = source.index('    if (!activity_holds_target', start)
early = source[source.index('    tk_lap("tick setup");'):source.index('    tk_lap("ViceNet");')+len('    tk_lap("ViceNet");')]
# The end of the step: what is held in every picture, and the copies of the leads (0.42.7).
held = source.index("    // Hold the person's body every frame")
held = source[held:source.index('    if (activity_holds_target(g_who_played))', held)]
copies = source.index('    if (g_cfg.enabled && g_stage == Stage::Ready && g_now < g_next')
copies = source[copies:source.index('    if (g_now < g_next && !coll_valid(g_pending))\n        return;', copies)]
code = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
struct LARGE_INTEGER {int64_t QuadPart;};
int64_t clock_us=100;
void QueryPerformanceCounter(LARGE_INTEGER* out){out->QuadPart=clock_us;}
void QueryPerformanceFrequency(LARGE_INTEGER* out){out->QuadPart=1000000;}
struct {bool rig_check=false, shape=true, frame=true, enabled=true;} g_cfg;
int checks=0, fits=0, hair=0;
// the parts of steady.inc: only run here (what they do with an error: tests/steady_tick.py)
namespace steady {struct Part {const char* name;};}
template<class F> bool steady_part(steady::Part&, F f){f();return true;}
#define STEADY(name,...) do{__VA_ARGS__}while(0)
#define STEADY_VITAL STEADY
namespace rigcheck {void tick(){++checks; clock_us+=1200;}}
namespace rig {void tick(){++fits; clock_us+=300;} void stop(){}}
void hh_tick(){++hair; clock_us+=100;}
void hair_hit_part(){hh_tick();}
int shapes=0;
void hs_tick(){++shapes; clock_us+=40;}
void hs_clear(){}
#define MODMEE_ANATOMY
bool g_bn_state=true,g_wear_ok=true,g_base=true;
double g_now=1;
void prog_note(){clock_us+=1750;}
namespace script_moves {void note(){}}
void bn_tick(){clock_us+=15;}
void bn_hold(){}
void bn_redress_tick(){clock_us+=5;}
void cc_release_tick(){clock_us+=30;}
void cc_menu_controls(){clock_us+=20;}
namespace vn {void tick(){clock_us+=2;}}
enum class Stage {Init, Ready};
Stage g_stage=Stage::Ready;
struct Ped {bool valid() const {return true;}};
double g_next=1000;
int g_pending=0;
bool g_shape_ok=true;
float g_other_size=0, g_cc_size=0, g_other_want=0;
uintptr_t g_shape_hold=7, g_frame_ped=7, g_other_frame_ped=0;
uintptr_t player_ptr(){return 7;}
Ped player_ped(){return {};}
bool who_fresh(){return true;}
bool coll_valid(int){return false;}
float cc_other_frame(float size){return size;}
void do_shape(uintptr_t){clock_us+=40;}
bool frame_set(uintptr_t,float){clock_us+=3000;return false;}
void frame_apply(uintptr_t ped){frame_set(ped,0);}
void dress_copies(Ped){clock_us+=800;}
''' + source[source.index('struct TkPart {'):source.index('// nopoll counters')] + r'''
void step(){
    tk_begin(clock_us);
    clock_us+=450;
    tk_lap("wardrobe slots");
''' + source[start:stop] + r'''
    tk_end();
    tk_game_sample();
}
void end_of_step(){
    tk_begin(clock_us);
    clock_us+=450;
    tk_lap("original");
''' + held + copies + r'''
    clock_us+=60;
    tk_end();
}
int main(){
    g_tkp.lead.sample(.002,true);
    g_tkp.lead.sample(.004,false);
    g_tkp.pad_source="none";
    g_pad_searches+=3;
    step();
    assert(tk_game_summary.find("lead table 2 reads (1 failed), avg 0.003 max 0.004")!=std::string::npos);
    assert(tk_game_summary.find("controller last source none, 3 Windows device searches")!=std::string::npos);
    assert(hair==1 && fits==1 && !checks);
    assert(tk_game_summary.find("peak wardrobe slots 0.45")!=std::string::npos);
    assert(tk_game_summary.find("hair hit avg 0.100")!=std::string::npos);
    assert(tk_game_summary.find("rig check avg 0.000")!=std::string::npos);
    assert(tk_game_summary.find("rig fit avg 0.300")!=std::string::npos);
    const TkPart* own=std::find_if(g_tkp.part,g_tkp.part+g_tkp.n,[](const TkPart& p){return !strcmp(p.name,"hair shapes");});
    assert(shapes==1 && own!=g_tkp.part+g_tkp.n && own->sum>.0399 && own->sum<.0401);  // a part of its own, not in the hook's or the rig's
    g_cfg.rig_check=true;
    step();
    assert(hair==2 && fits==2 && checks==1);
    assert(tk_game_summary.find("rig check avg 0.600 max 1.20")!=std::string::npos);
    tk_reset();
    g_cfg.rig_check=false;
    step();
    assert(g_tkp.ticks==1 && hair==3 && fits==3 && checks==1);
    assert(tk_game_summary.find("lead table 0 reads (0 failed), avg 0.000")!=std::string::npos);
    assert(tk_game_summary.find("0 Windows device searches")!=std::string::npos);
    assert(tk_game_summary.find("rig check avg 0.000 max 0.00")!=std::string::npos);
    tk_reset();
    tk_begin(clock_us);
''' + early + r'''
    tk_end();
    tk_game_sample();
    assert(tk_game_summary.find("peak script program 1.75")!=std::string::npos);
    assert(tk_game_summary.find("body layers avg 0.020")!=std::string::npos);
    assert(tk_game_summary.find("menu controls avg 0.050")!=std::string::npos);
    assert(tk_game_summary.find("ViceNet avg 0.002")!=std::string::npos);
    // How even the steps are, and the parts that cost something without being on the list (0.42.7, #64).
    tk_reset();
    g_tkp.t_prev_start=0;
    for(int i=0;i<4;++i){  // steps of 1, 4, 1 and 4 ms in pictures that are 16, 21 and 16 ms apart
        const int64_t picture=clock_us;
        tk_begin(clock_us);
        clock_us+=i%2?3995:995;
        tk_lap("dress gate");
        clock_us+=5;
        tk_lap("skin");
        tk_end();
        clock_us=picture+(i%2?21000:16000);
    }
    tk_game_sample();
    const auto said=[](const char* s){const bool there=tk_game_summary.find(s)!=std::string::npos;if(!there)printf("not said: %s\nbut:\n%s\n",s,tk_game_summary.c_str());return there;};
    assert(said("4 script ticks avg 2.500 ms max 4.00 ms over 8 ms 0"));
    assert(said("from one step to the next 3.000 ms on average, at most 3.00 ms, 3 times over 2 ms"));
    assert(said("at most 21.0 ms, 1 over 20 ms; from one to the next 5.000 ms on average, at most 5.00 ms, 2 times over 2 ms"));
    assert(said("\n  dress gate avg 2.495 max 4.00 ms") && tk_game_summary.find("\n  skin avg")==std::string::npos);
    tk_reset();
    step();
    assert(said("from one step to the next 0.000 ms on average, at most 0.00 ms, 0 times over 2 ms"));
    // A held size that costs 3 ms has its name, and so have the copies, looked at four times a second: here in one step of two.
    tk_reset();
    end_of_step();
    g_now+=.1;
    end_of_step();
    tk_game_sample();
    assert(said("highest total body and size held 3.040 ms/tick"));
    assert(said("\n  body and size held avg 3.040 max 3.04 ms") && said("\n  copies of the leads avg 0.400 max 0.80 ms"));
    assert(said("\n  rest of the tick avg 0.060 max 0.06 ms"));
    puts("PASS separated script, input, ViceNet, hair and rig timings, reset and active correction");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'timing'
    subprocess.run(['clang++','-std=c++20','-O2','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
