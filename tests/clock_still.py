"""Time stands still while F5 is open, and it runs on however F5 ends (clock_still.inc, modmee.ini f5_stops_time=1; #144).

The game has one clock for everybody. If it stood for longer than F5 is open, no day would pass any more; if Modmee let a clock run
that a mission has stopped, the mission would be another one. So the whole way is run here: the production tick (on_tick and the
beginning of tick_steps), the production lines that close F5 (the key, the controller, its X, Esc, a window that fails, an error in
F5 or in the whole tick) and clock_still.inc, over a game that keeps its clock as the real one does: one flag, a note on the script
that stopped it, and a crash when the command comes from where no script runs. The faults are real ones (_steady_fixture.py).

    python3 tests/clock_still.py [another tree]        (0.42.7: the time goes on while F5 is open)
"""
from pathlib import Path
import re
import sys

import _steady_fixture as steady
from _steady_fixture import cut, faults

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else steady.root
src = root / "source/src"
plugin, creator, wear = ((src / n).read_text() for n in ("plugin.cpp", "creator.inc", "wear_ui.inc"))
new = (src / "clock_still.inc").exists()

# ---- the production lines
start = plugin.index("void VISE_CALL on_tick(void*, double dt)")
on_tick = plugin[plugin.rfind("void tick_steps(double dt);", 0, start):plugin.index("// hairhit.inc: without its tick", start)]
head = cut(plugin, "void tick_steps(double dt)\n{", '    STEADY("hooks", hooks_watch(););\n')
closes = creator[creator.index("void cc_ui_watch()\n"):]  # ... cc_force_close and cc_tick_part, to the end of the file
key_and_clicks = cut(creator, "    if (pad_toggle && g_cc.open) cc_pad_closing(g_cpad.combo);\n", '    tk_lap("F5: the menu\'s clicks");\n')
the_x = cut(creator, "        if (e.type == 5) {\n            if (g_cc.open", "        if (variants::ui.page==variants::Browser::Preview")
esc = cut(creator, "                if (ph.b) cc_pad_closing(cpad::B);\n", "            }\n        }\n    }\n    cc_publish_rows(")
clock = ""
if new:
    clock = (src / "clock_still.inc").read_text()
    asks_the_game = "reinterpret_cast<uintptr_t (*)()>(g_base + S_THIS_SCRIPT.rva)()"
    assert clock.count(asks_the_game) == 1
    clock = cut(creator, "struct SuSet {\n", '#include "body_swap_ui.inc"\n') + clock.replace(asks_the_game, "game.handler()")
    assert 'void core_shutdown()\n{\n    clock_still::rests("Modmee is unloaded");\n' in plugin, "the clock is let go first when Modmee is unloaded"

code = faults + r"""
#include <cinttypes>
#include <sys/mman.h>
#include "core/menu.hpp"
#define VISE_CALL
using HMODULE=void*;using LPCSTR=const char*;
constexpr int MAX_PATH=260;
constexpr unsigned GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2;
bool GetModuleHandleExA(unsigned,LPCSTR,HMODULE* m){*m=reinterpret_cast<void*>(0x10000);return true;}
unsigned GetModuleFileNameA(HMODULE,char* p,unsigned n){return static_cast<unsigned>(snprintf(p,n,"C:\\GTA\\mods\\modmee_core.dll"));}
double g_now=100;
uint64_t clock_ms=1000000;
uint64_t GetTickCount64(){return clock_ms;}
uintptr_t g_base=0;constexpr uintptr_t IMAGE_SIZE_1021=0xB000000;
std::vector<std::string> lines;
void logf(const char* f,...){char b[900];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))printf("      | %s\n",b);}
struct Config{bool fault_guard=true,f5_stops_time=true,close_clicks=true,panel_handover=true,f5_close_sure=true,f5_close_kept=true,pad=true,pad_lock=true;}g_cfg;
int failed=0;const char* doing="";
void bad(const char* what){if(failed++<12)printf("FAIL %s: %s\n",doing,what);}
void want(bool right,const char* what){if(!right)bad(what);}

// ---- the game: its clock, its scripts, its commands
namespace vise{
struct NativeHandle{uint64_t lo=0,hi=0;bool valid()const{return lo!=0;}};
struct NativeCall{
    std::vector<uint64_t> a;uint64_t r=0;
    void push_bool(bool b){a.push_back(b);}void push_handle(NativeHandle h){a.push_back(h.lo);}
    bool return_bool()const{return r!=0;}int return_i32()const{return static_cast<int>(r);}NativeHandle return_handle()const{return{r,0};}
};}
struct{bool open=false,cmp=false;}g_cc;
namespace step_asks{void turn(){}}                             // (f5_no_wait: tests/step_asks.py)
uint32_t g_who_played=1;
enum Who{Nobody,F5,Other};
struct Script{uint32_t key;bool runs=true,note=false;};   // note: "this script has stopped the clock"
struct Game{
    bool stands=false;Who by=Nobody;long seconds=14*3600+37*60;   // the clock
    std::vector<Script> scripts{{101},{102},{103}};size_t at=0;    // Modmee's tick runs in one of them, in turn
    bool loading=false,black=false,fading=false,cutscene=false,saving=false,save_waits=false,dead=false,nobody=false;
    uint32_t f5_who=0;                                             // who was played when the clock was stopped
    int asked=0,pauses=0;uint64_t broken=0;                        // commands asked; the one that reads memory that is not there
    uint8_t& mission(){return *reinterpret_cast<uint8_t*>(g_base+0x09E40E38);}
    uintptr_t handler(){return scripts[at].runs?0x7000+at:0;}
    // what the player was promised: only while F5 is open and nothing of this goes on
    const char* against(){
        return !g_cfg.f5_stops_time?"the switch is off":!g_cc.open?"F5 is closed":loading||black||fading?"the game loads":cutscene?"a cutscene plays":mission()?"a mission runs":
               saving||save_waits?"the game saves":dead||nobody?"the character is dead":stands&&by==F5&&f5_who!=g_who_played?"another character is played":nullptr;
    }
    void somebody(bool on){stands=on;by=on?Other:Nobody;}          // a mission, or another mod
    void ends(size_t i){if(scripts[i].note)stands=false,by=Nobody;scripts[i].note=false;}
    void frame(){if(!stands)++seconds;at=(at+1)%scripts.size();}
}game;
uint32_t cur_script_key(){return game.scripts[game.at].runs?game.scripts[game.at].key:0;}
bool call(uint64_t what,vise::NativeCall& nc){
    ++game.asked;
    if(game.broken==what)bad_read(0x88);
    switch(what){
    case 0x6D40C881B2E5A6F3ULL:{                                   // PAUSE_CLOCK(b)
        const bool on=nc.a.at(0)!=0;++game.pauses;
        Script& s=game.scripts[game.at];
        if(!s.runs)bad("the clock's command came from where no script runs: the real game closes on that");
        if(on&&game.stands)bad("a clock that stood already was stopped once more");
        if(on&&game.against())bad(game.against());
        if(!on&&game.stands&&game.by!=F5)bad("a clock runs again that somebody else has stopped");
        s.note=game.stands=on;game.by=on?F5:Nobody;game.f5_who=g_who_played;
        return true;}
    case 0xE140157F368C1995ULL:nc.r=game.stands;return true;       // _IS_CLOCK_PAUSED
    case 0x3D4E6E6637D30DF7ULL:nc.r=game.seconds/3600%24;return true;
    case 0x47DC2440B1E9DDCEULL:nc.r=game.seconds/60%60;return true;
    case 0x6F9A64F38E2B40A7ULL:nc.r=game.loading;return true;      // GET_IS_LOADING_SCREEN_ACTIVE
    case 0x20D007B80AB8D37FULL:nc.r=game.black;return true;        // IS_SCREEN_FADED_OUT
    case 0x184772FFFD0C6410ULL:nc.r=game.fading;return true;       // IS_SCREEN_FADING_OUT
    case 0x5729033625EDA6F2ULL:nc.r=game.cutscene;return true;     // _IS_CUTSCENE_PLAYING
    case 0xF5B05E48C919637EULL:nc.r=game.saving;return true;
    case 0x0F62045B14D3B3B1ULL:nc.r=game.save_waits;return true;
    case 0x18AFB44582A4E077ULL:nc.r=game.dead;return true;         // IS_ENTITY_DEAD
    }
    bad("a command of the game nobody expected here");return false;
}
vise::NativeHandle real_player_ped(){return{game.nobody?0ull:77ull,0};}
int cc_q(uint64_t hash,vise::NativeHandle h){vise::NativeCall nc{};nc.push_handle(h);return call(hash,nc)?nc.return_bool():-1;}
struct Site{uint32_t rva;std::vector<uint8_t> bytes;};
bool site_ok(const Site& s){return g_base&&!memcmp(reinterpret_cast<void*>(g_base+s.rva),s.bytes.data(),s.bytes.size());}
bool safe_read(uintptr_t a,void* out,size_t n){memcpy(out,reinterpret_cast<void*>(a),n);return true;}
std::string g_cc_note;
std::map<std::string,std::string> ini;bool ini_locked=false;
void lk_write(const char* key,bool on){if(!ini_locked)ini[key]=on?"1":"0";}
void load_cfg(bool){g_cfg.f5_stops_time=ini["f5_stops_time"]=="1";}

// ---- the rest of Modmee, as far as the production lines ask for it
struct{const char* last="start";int64_t t_prev_start=0,since=-1;}g_tkp;struct{bool open=false;}g_tkl;
int64_t tk_qpc(){return 0;}void tk_begin(int64_t){}void tk_end(){}void tk_long_say(){}void tk_reset(){}void tk_game_sample(){}
void tk_lap(const char* n){g_tkp.last=n;}
struct{bool running(){return false;}}importSwitch;
bool ch_hold(){return false;}
bool g_load_now=false,g_load_screen=false;
int locks=0;
bool gt_tick_enter(){assert(!locks);++locks;return true;}
void gt_tick_leave(){--locks;}
void hh_clear_targets(){}
namespace rig{void stop(){}}
#include "core/fault.hpp"
#include "core/steady.hpp"
#include "steady.inc"
using CcEv=editor_input::Event;
namespace script_moves{bool between(){return false;}}
namespace cpad{constexpr uint32_t RIGHT=8,RB=0x200,B=0x2000;}
struct{uint32_t combo=cpad::RB|cpad::RIGHT,was=0,closing=0;uint64_t closing_until=0;}g_cpad;
struct Hit{bool toggle=false,b=false;}ph;
struct{bool on=false,tick=false;uintptr_t ptr=7;uint32_t who=1;int h=1;}g_subj;struct{bool on=false;}g_pe;
uint32_t g_cc_who=1,g_load_over_gen=0,g_wd_gen=5,g_wd_cancel_gen=0;
using Outfit=std::vector<int>;
bool su_tryon_on(){return false;}bool wd_additive(int){return true;}bool exists(int){return true;}Outfit capture(int){return{};}
struct Set{std::map<int,Outfit> kinds;bool has(int k)const{return kinds.count(k)!=0;}};
struct{bool on=false;uintptr_t actor=7;uint32_t who=1,gen=5,load=0;Set selected;struct{Set set;}before;bool current()const{return on;}bool missing(const Outfit&)const{return on;}}g_wd_fitting;
struct{double until=0;}g_wd_outer;
""" + cut(wear, "struct WdCloseWhenFitted {\n", "// Retry a hidden pick or a saved pick") + cut(creator, "void cc_pad_closing(uint32_t buttons)\n", "bool g_import_panel=false;") + r"""
struct{std::mutex mx,vx;std::vector<CcEv> ev;struct{bool open=false;}view;bool owed=false;bool th=true;}g_ccui;
""" + cut(creator, "bool cc_panel_lock(", "// made: rows built earlier in this tick") + cut((src / "rows_rest.inc").read_text(), "bool cc_rows_camera(", "// The tick of an open menu that was asked for nothing") + r"""
void cc_publish(){g_ccui.owed=false;}void cc_remember_entry(){}void cc_pad_toggle(){}void cc_guard(bool){}void cc_menu_controls(){}
namespace panel_says{void closed(){}}
std::atomic<bool> g_ui_gone{false};
void cc_ui_stop(){}void cc_ui_start(){}
enum{InF5=1,InTick=2,Closing=4};
int wrong=0;                        // where memory is read that is not there
void cc_force_close(const char* why);
void cc_toggle(){if(g_cc.open&&(wrong&Closing))bad_read(0x99);g_cc.open=!g_cc.open;}
void cc_failed_look(){if(g_cc.open)cc_toggle();}
""" + cut(creator, "struct CloseAfterClicks {\n", "void cc_tick()\n{\n") + clock + r"""
bool f5=false,front=true,key_esc=false;
void press(const std::vector<CcEv>& evs){
    for(const CcEv& e:evs){
""" + the_x + r"""
    }
    if(key_esc||ph.b){
""" + esc + r"""
    }
}
void cc_tick(){
    if(wrong&InF5&&g_cc.open)bad_read(0x40);
    bool pad_toggle=ph.toggle;
""" + key_and_clicks + r"""
    if(!g_cc.open)return;
    press(evs);
}
""" + closes + on_tick + head + r"""
    STEADY("F5 window",cc_ui_watch(););
    if(wrong&InTick)bad_read(0x2468);
    if(game.loading||game.black||game.fading)return;     // the tick ends here while the game loads
    cc_tick_part();
}

// ---- one frame, and what must be so after every one
int late=0,good=0;uint32_t good_who=1;bool disturbed=false;      // disturbed: somebody else had a hand on the clock, or F5's own part failed: left alone until F5 closes
void frame(){
    clock_ms+=17;game.frame();
    const long before=game.seconds;
    on_tick(nullptr,1/60.);
    if(locks)bad("the tick's lock was not given back"),locks=0;
    want(game.seconds==before,"the clock was set to another time");
    f5=ph.toggle=key_esc=ph.b=false;
    if(!g_cc.open)disturbed=false;
    // ours stands although something speaks against it: at most until the next tick of a script
    const bool still=game.stands&&game.by==F5&&!game.broken&&game.against();
    if(!still)late=0;else if(game.scripts[game.at].runs&&++late>1)bad(game.against()),late=0;
    // and it does stand when nothing speaks against it
    good=!game.against()&&!wrong&&good_who==g_who_played?good+1:0;good_who=g_who_played;
    if(good>40&&!disturbed&&!game.stands){bad("nothing speaks against it and the clock runs"),good=0;for(size_t i=lines.size()>12?lines.size()-12:0;i<lines.size();++i)printf("      | %s\n",lines[i].c_str());}
}
void frames(int n){while(n--)frame();}
void key(){f5=true;frame();}
bool stood(){return game.stands&&game.by==F5;}
bool said(const char* a){for(auto& l:lines)if(l.find(a)!=std::string::npos)return true;return false;}
void fresh(const char* what){          // F5 is open, the clock stands
    wrong=0;game.loading=game.black=game.fading=game.cutscene=game.saving=game.save_waits=game.dead=game.nobody=false;game.mission()=0;game.broken=0;
    if(g_cc.open)g_cc.open=false;
    clock_ms+=600000,g_now+=600;       // (every part that rested is back)
    g_cfg.f5_stops_time=true;
    frames(8);
    doing=what;lines.clear();
    want(!game.stands&&!g_cc.open,"it does not start with F5 closed and a clock that runs");
    key();
    frames(20);
    want(g_cc.open&&!game.stands,"the clock was stopped in the first moment, before anything can be known");
    frames(20);
    want(stood(),"time goes on while F5 is open");
    frames(300);
    want(stood()&&said("time: stands still at "),"time does not stay");
}
// F5 is closed by `how`: the clock runs in the next tick, from where it stood
template<class F>void closes_by(const char* what,F&& how,int most=1){
    fresh(what);
    const long at=game.seconds;
    how();
    int n=0;while(g_cc.open&&n<most)frame(),++n;
    want(!g_cc.open,"F5 is still open");
    frame();
    want(!game.stands,"F5 is closed and time stands still");
    want(game.seconds-at<=1,"time did not go on from where it stood");
    frames(200);
    want(!game.stands&&game.seconds-at>=200,"time does not run after F5");
    want(said("time: runs on from "),"the log does not say that time runs on");
}
// something begins with F5 open: the clock runs in the same tick, and stands again when it is over
template<class A,class B>void while_open(const char* what,A&& begins,B&& ends){
    fresh(what);
    begins();frame();
    want(!game.stands,"time stands still");
    frames(100);
    want(!game.stands,"time stands still a moment later");
    const long at=game.seconds;frames(50);
    want(game.seconds-at==50,"time does not run");
    ends();frames(60);
    want(!g_cc.open||stood(),"it is over, F5 is still open, and time goes on");
    closes_by(what,[]{key();});
}
int ways(){
    closes_by("F5 again",[]{key();});
    closes_by("the controller's buttons",[]{ph.toggle=true;frame();});
    closes_by("Esc",[]{key_esc=true;frame();});
    closes_by("B on the controller",[]{ph.b=true;frame();});
    closes_by("a click on its X",[]{g_ccui.ev.push_back(CcEv{5,0});frame();});
    closes_by("the window of F5 fails four times",[]{for(int i=0;i<4;++i)g_ui_gone=true,frame();});
    closes_by("a look that failed closes it",[]{cc_failed_look();});
    while_open("death",[]{game.dead=true;},[]{game.dead=false;});
    while_open("nobody there to play",[]{game.nobody=true;},[]{game.nobody=false;});
    while_open("a mission",[]{game.mission()=1;},[]{game.mission()=0;});
    while_open("a cutscene",[]{game.cutscene=true;},[]{game.cutscene=false;});
    while_open("a loading screen",[]{game.loading=true;},[]{game.loading=false;});
    while_open("a black screen",[]{game.black=true;},[]{game.black=false;});
    while_open("a screen that goes black",[]{game.fading=true;},[]{game.fading=false;});
    while_open("a save",[]{game.saving=true;},[]{game.saving=false;});
    while_open("a save that waits",[]{game.save_waits=true;},[]{game.save_waits=false;});
    fresh("the other character");g_who_played=2;frame();
    want(!game.stands,"time stands still");frames(60);want(stood(),"time goes on with the other one, and F5 is open");key();frame();want(!game.stands,"time stands still after F5");
    fresh("the switch, in the middle");g_cfg.f5_stops_time=false;frame();want(!game.stands,"switched off and time stands still");
    frames(100);want(!game.stands,"switched off and time stands still");g_cfg.f5_stops_time=true;frames(60);want(stood(),"switched on again and time goes on");
    closes_by("Modmee is unloaded",[]{g_cc.open=false;""" + ('clock_still::rests("Modmee is unloaded");' if new else "") + r"""});
    puts(failed?"FAIL every way F5 ends":"PASS F5 again, the controller, Esc, B, its X, a window that fails, a failed look, death, a mission, a cutscene, a loading screen, a save, the other character, the switch, an unload: the time runs on from where it stood");
    return failed;
}
int errors(){
    fresh("an error in F5 itself");wrong=InF5;frames(4);
    want(!g_cc.open&&!game.stands,"F5 failed and time stands still");wrong=0;
    fresh("an error in F5, and another one in closing it");wrong=InF5|Closing;frames(5);
    want(!g_cc.open&&!game.stands,"F5 failed and time stands still");wrong=0;
    fresh("an error in the whole tick");wrong=InTick;frames(3);
    want(!g_cc.open&&!game.stands,"Modmee rests and time stands still");
    const int asked=game.asked;frames(20);want(!game.stands&&game.asked==asked,"something is asked of the game while Modmee rests");wrong=0;
    fresh("... just then the tick is not in a script");for(auto& s:game.scripts)s.runs=false;wrong=InTick;frames(6);
    want(game.stands,"the command came from outside a script");for(auto& s:game.scripts)s.runs=true;frames(2);
    want(!g_cc.open&&!game.stands,"Modmee rests, a script runs its tick again, and time stands still");wrong=0;
    for(uint64_t broken:{0x5729033625EDA6F2ull,0x6F9A64F38E2B40A7ull,0x18AFB44582A4E077ull,0xE140157F368C1995ull}){
        fresh("an error in the clock's own part");game.broken=broken;disturbed=true;frame();
        want(!game.stands,"it failed and time stands still");frames(200);want(!game.stands&&g_cc.open,"it failed, and time stands still or F5 is closed");
        want(lines.size()<12,"it fills the log");game.broken=0;
    }
    fresh("an error in letting it run");game.broken=0x6D40C881B2E5A6F3ull;g_cc.open=false;frames(3);want(game.stands,"(the command fails)");
    game.broken=0;frames(2);want(!game.stands,"the command works again and time stands still");
    puts(failed?"FAIL errors":"PASS an error in F5, in closing it, in the whole tick, in the clock's own part and in letting it run: the time runs on");
    return failed;
}
int others(){
    fresh("the clock stood before F5");key();frames(3);
    game.somebody(true);const int n=game.pauses;f5=true;frame();disturbed=true;frames(400);
    want(game.stands&&game.by==Other&&game.pauses==n,"F5 has a hand on somebody else's clock");key();frames(60);
    want(game.stands&&game.by==Other&&game.pauses==n,"F5 closed and let somebody else's clock run");
    want(said("it stands still already"),"the log does not say why");game.somebody(false);
    fresh("somebody else lets it run in the middle");game.scripts[0].note=game.scripts[1].note=game.scripts[2].note=false;game.somebody(false);disturbed=true;
    {const int p=game.pauses;frames(300);want(!game.stands&&game.pauses==p,"F5 stops it again and again");key();frames(5);want(!game.stands&&game.pauses==p,"a hand on the clock after F5");}
    fresh("... and the next visit is a new one");key();frames(3);
    fresh("the script that stopped it ends");for(size_t i=0;i<3;++i)game.ends(i);disturbed=true;
    want(!game.stands,"(the game lets it run then)");frames(100);key();frames(5);want(!game.stands,"time stands still after F5");
    // A mission begins with F5 open and stops the clock itself: that one stays, also when the scripts F5 had stopped it from end
    fresh("a mission stops the clock itself");game.mission()=1;frame();want(!game.stands,"time stands still for F5");frames(3);   // (first the flag, then the mission's script)
    game.somebody(true);disturbed=true;frames(200);want(game.stands&&game.by==Other,"the mission's clock runs");
    key();frames(100);want(game.stands,"the mission's clock runs");for(size_t i=0;i<3;++i)game.ends(i);
    want(game.stands,"a script F5 was in ended, and with it the mission's clock runs");game.mission()=0;game.somebody(false);
    // ... and one that stops it in the very next moment, before the note is off the script F5 had stopped it from: it is not let run for that
    fresh("a mission stops the clock in the next moment");game.mission()=1;frame();want(!game.stands,"time stands still for F5");
    game.somebody(true);disturbed=true;frames(100);want(game.stands&&game.by==Other,"the mission's clock runs");game.mission()=0;game.somebody(false);frames(10);
    for(auto& s:game.scripts)want(!s.note,"the note stays on the script");
    fresh("nobody runs it from where no script runs");key();frames(3);
    for(auto& s:game.scripts)s.runs=false;{const int p=game.pauses;f5=true;frame();disturbed=true;frames(900);want(!game.stands&&game.pauses==p,"the command came from outside a script");}
    want(said("could not be stopped"),"the log does not say why");for(auto& s:game.scripts)s.runs=true;key();frames(3);
    puts(failed?"FAIL others":"PASS a clock that stood before, one that somebody lets run, a script that ends, a mission with a clock of its own, no script at all: left alone");
    return failed;
}
int off(){
    doing="f5_stops_time=0";g_cfg.f5_stops_time=false;
    frames(100);key();frames(400);key();frames(100);
    want(game.asked==0,"something is asked of the game although the switch is off");
    g_cfg.f5_stops_time=true;doing="F5 closed";
    frames(400);want(game.asked==0,"something is asked of the game although F5 is closed");
    puts(failed?"FAIL off":"PASS with the switch off, and while F5 is closed, nothing is asked of the game at all");
    return failed;
}
""" + (r"""
int row(){
    doing="the row";load_cfg(true);const SuSet s=su_time();
    want(s.kind==1&&s.head=="Menu"&&s.label=="Stop time while editing"&&s.chips.size()==2,"the row is another one");
    want(!g_cfg.f5_stops_time,"it is on before anybody turned it on");
    key();frames(60);su_time_press(true);want(g_cfg.f5_stops_time&&g_cc_note=="Time stands still while the editor is open.","On does not hold, or does not say so");
    frames(60);want(stood(),"On, and time goes on");
    su_time_press(false);want(!g_cfg.f5_stops_time&&g_cc_note=="Time goes on while the editor is open.","Off does not hold, or does not say so");frame();want(!game.stands,"Off, and time stands still");
    game.mission()=1;su_time_press(true);want(g_cc_note=="On. During a mission time goes on.","On during a mission says nothing");frames(100);want(!game.stands,"time stands still in a mission");game.mission()=0;
    su_time_press(false);ini_locked=true;su_time_press(true);want(!g_cfg.f5_stops_time&&g_cc_note=="Could not save the time setting.","a file that cannot be written says nothing");
    puts(failed?"FAIL the row":"PASS the row turns it on and off, keeps it in modmee.ini and says what it does");
    return failed;
}
int other_game(){     // another version of the game: the two places are something else
    for(uint32_t rva:{clock_still::S_THIS_SCRIPT.rva,clock_still::S_MISSION_SET.rva})*reinterpret_cast<uint8_t*>(g_base+rva)^=0x40;
    doing="another version of the game";key();disturbed=true;frames(900);
    want(!game.pauses&&!game.stands,"it stops a clock it does not know");
    want(!said("goes on: a mission runs")&&said("goes on: another version of the game"),"the log blames a mission");
    load_cfg(true);su_time_press(true);want(!g_cfg.f5_stops_time&&g_cc_note=="Time cannot be stopped in this version of the game."&&ini["f5_stops_time"].empty(),"the row promises what cannot be");
    puts(failed?"FAIL another version of the game":"PASS in another version of the game nothing is stopped, and the row says so");
    return failed;
}
""" if new else "int row(){return 0;}int other_game(){return 0;}\n") + r"""
int storm(unsigned seed){      // everything at once, in any order
    doing="anything in any order";
    auto roll=[&](unsigned n){seed=seed*1103515245u+12345u;return (seed>>16)%n==0;};
    long stands=0;const int ticks=60000;int visits=0;
    for(int i=0;i<ticks&&!failed;++i){
        if(roll(g_cc.open?700:60)){visits+=!g_cc.open;f5=true;}
        if(roll(900))key_esc=g_cc.open;
        if(roll(900)&&g_cc.open)g_ccui.ev.push_back(CcEv{5,0});
        if(roll(20000))wrong=InTick;else if(wrong&&roll(6))wrong=0;
        if(game.loading?roll(60):roll(1500))game.loading=!game.loading;
        if(game.cutscene?roll(90):roll(1500))game.cutscene=!game.cutscene;
        if(game.dead?roll(90):roll(2000))game.dead=!game.dead;
        if(game.saving?roll(30):roll(800))game.saving=!game.saving;
        if(roll(2500))g_who_played=3-g_who_played;
        if(roll(3000))g_cfg.f5_stops_time=!g_cfg.f5_stops_time;
        for(auto& s:game.scripts)if(s.runs?roll(4000):roll(200))s.runs=!s.runs;   // (a tick that comes from no script)
        // a mission: first the flag, some ticks later its own hand on the clock, and the clock back before the flag
        if(!game.mission()&&roll(1800))game.mission()=1;
        else if(game.mission()&&!game.stands&&!wrong&&roll(80))game.somebody(true),disturbed=true;
        else if(game.mission()&&roll(300)){if(game.by==Other)game.somebody(false);game.mission()=0;}
        if(game.by==Other)disturbed=true;
        if(roll(5000)){const size_t k=seed%3;if(game.scripts[k].note&&game.by==F5)disturbed=true;if(game.by==Other&&game.scripts[k].note)game.scripts[k].note=false;else game.ends(k);}
        for(auto& s:game.scripts)if(!s.runs)good=0;
        frame();
        if(stood())++stands;
    }
    if(getenv("SHOW"))printf("      %ld of %d frames, %d visits\n",stands,ticks,visits);
    if(!failed)want(stands>ticks/8&&visits>40,"it hardly ever stood: this run shows nothing");
    return failed;
}
int main(int n,char** a){
    seh_on();
    g_base=reinterpret_cast<uintptr_t>(mmap(nullptr,IMAGE_SIZE_1021,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0));
""" + (r"""
    for(const Site* s:{&clock_still::S_THIS_SCRIPT,&clock_still::S_MISSION_SET})memcpy(reinterpret_cast<void*>(g_base+s->rva),s->bytes.data(),s->bytes.size());
""" if new else "") + r"""
    const std::string what=n>1?a[1]:"";
    if(what=="off")return off();
    if(what=="row")return row();
    if(what=="another")return other_game();
    if(what=="errors")return errors();
    if(what=="others")return others();
    if(what=="unguarded")g_cfg.fault_guard=false;              // (modmee.ini fault_guard=0: every usual way as well)
    if(what=="storm"){for(unsigned s=1;s<=12&&!failed;++s)storm(s*7919);puts(failed?"FAIL storm":"PASS 720000 frames with everything in any order: never without F5, never against a mission, a cutscene, a load, a save");return failed;}
    return ways();
}
"""
if new:
    # the words of the row and of its notes, in both packs
    inc = (src / "clock_still.inc").read_text()
    words = re.findall(r'"((?:[^"\\]|\\.)+)"', inc[inc.index("SuSet su_time()"):])
    words = [w for w in words if re.match(r"[A-Z]", w) and ("." in w or w in ("Menu", "Stop time while editing", "Off", "On"))]
    assert len(set(words)) == 10 and "Could not save the time setting." in words, words
    for pack in ("ko-KR", "zh-CN"):
        have = dict(l.split("\t") for l in (root / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8").split("\n") if l.count("\t") == 1)
        for w in words:
            assert have.get(w, w) != w, f"{pack} has no line for: {w}"
    assert "    out.push_back(su_time());\n" in cut(creator, "std::vector<SuSet> su_settings()\n", "\n}\n"), "the row is not on the Settings page"
steady.run({"clock": (code, [(a,) for a in (("ways", "unguarded", "errors", "others", "off", "row", "another", "storm") if new else ("ways",))])}, flags=("-I", str(src), "-Wno-unused-value"))
if new:
    print("PASS the row and its notes have their line in both packs")
