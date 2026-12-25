"""Clothes that the game gives right before a fade to black, or right before F5 opens, arrive (modmee.ini clothes_arrive).

calm_change keeps the look on while the next clothes load. The game's own outfit is owed meanwhile. In 0.42.7 the debt was
forgotten when the screen began to fade in that tenth of a second: the program returns before the gate's tick while the
screen fades and is black, and a fade counts as one load more. The character kept the old clothes until the game dressed
them again. This test runs the program's own order: in_load() and the block after it are cut out of plugin.cpp, the notes
that go with a load out of dressgate.inc, the moment F5 reads the clothes out of creator.inc. Run python3 tests/cover_fade.py.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
bench = (root/'tests/change_cover.py').read_text()
end = bench.rindex('\nint main(int argc,char**){') + 1
tail = bench[bench.index("code = code.replace('#include <cstring>\\n', '#include <cstring>\\n#include <cstdarg>"):].replace('change_cover', 'cover_fade')
exec(bench[:end] + '"""')

if 'clothes_arrive=true' not in code:  # 0.42.7
    swap('calm_change=true,', 'calm_change=true,clothes_arrive=true,')
# an accepted outfit shows on the body some ticks later
swap('void puts_on(uint64_t id){on=id;on_body=collections.at(id);}',
     'Row body_before;double accepted=-100,shows=0;  // shows: how long after the acceptance the body shows it\n'
     'void puts_on(uint64_t id){body_before=on_body;accepted=g_now;on=id;on_body=collections.at(id);}')
swap('Row capture(vise::NativeHandle h){return h.lo==player?on_body:on_copy[h.lo];}',
     'Row capture(vise::NativeHandle h){return h.lo==player?(g_now<accepted+shows-1e-9?body_before:on_body):on_copy[h.lo];}')
if 'bool g_load_black=false;' not in code:  # 0.42.7
    swap('Row body_before;', 'bool g_load_black=false;\nRow body_before;')
swap('Row body_before;', 'double g_load_asked=-1,g_load_since=0;\nRow body_before;')
swap('enum class Stage {Ready};', 'enum class Stage {Ready,WaitModel};')

creator = (src/'creator.inc').read_text()
first = creator.index('        const uintptr_t me = real_player_ptr();\n        if (!me)\n            return;\n', creator.index('    if (d.st == CcDoll::Ask) {'))
last = creator.index('            if (story_body::foreign_anatomy(d.who, d.mirror)) {', first)
place, mirror = creator.index('        vise::Vec3 pos = coords_of(entity_guid(me));', first), creator.index('        d.mirror.clear();\n', first)
assert first < place < mirror < last

code += r"""
// ---- the program's own order ----
struct{bool loading=false,out=false,fading=false;} screen;
namespace nativecall{
struct Call{bool answer=false;bool return_bool()const{return answer;}};
bool call(uint64_t h,Call& c){
    c.answer=h==0x6F9A64F38E2B40A7ULL?screen.loading:h==0x20D007B80AB8D37FULL?screen.out:h==0x184772FFFD0C6410ULL?screen.fading:false;
    return true;
}
}
namespace the_load{
using nativecall::call;
namespace vise{using NativeCall=nativecall::Call;}
void logf(const char* f,...){if(!talk)return;va_list a;va_start(a,f);vprintf(f,a);va_end(a);puts("");}
""" + section('plugin.cpp', 'bool in_load()\n{', "// The editor's stand-in as the subject: while it is on") + r"""
}
using the_load::in_load;
std::atomic<bool> g_panel_loading{false};
struct{double until=0;} g_story_open;
namespace surface{void pause(){}}
namespace rig{void stop(){}}
void hh_clear_targets(){}
void wait_model_step(bool){}
#undef STEADY
#define STEADY(what,...) do{__VA_ARGS__}while(0)
void rows(){
""" + section('dressgate.inc', '    if (!g_subj.on && !g_bs_on && !g_pe.on && who_fresh()) {\n        const auto actor=real_player_ptr();', '    // the game dressed the played one while an earlier tick ran') + r"""
}
void gate(){rows();tick();copies();gt_cover_tick();gt_top_tick();}
void on_tick(){
""" + section('plugin.cpp', '    if (in_load()) {\n        ', '    if (!bs_hold && !g_bs_on && !g_subj.on && !sync_story_actor()) {') + r"""
    gate();
}
void plays(double seconds){for(double t=0;t<seconds-1e-9;t+=.05){g_now+=.05;on_tick();}}
// a fade: so long until it is black, so long black. screens: a loading screen comes up in it
void fades(double out,double black,bool screens=false){
    screen.fading=true;if(out>0)plays(out);
    screen.fading=false;screen.out=true;plays(black/2);
    screen.loading=screens;plays(black/2);
    screen={};
}
// F5 opens: from the moment its copy may be made, what it takes from the character
struct{uint32_t who=0;uint64_t look=0;double at=0;bool mir_ok=false,crossed=false;Row mirror,worn;} d;
bool mirrored=false;
struct{uint32_t who=0;Row worn;} g_npc;
Ped player_ped(){return {player};}
void takes(){
""" + creator[first:place] + creator[mirror:last] + r"""        }
    mirrored=true;
}
const char* wears(uintptr_t ped){return holds(body(ped),hat)?(games(ped)?"the new clothes, the game's own head":"the new clothes with the look"):(games(ped)?"the old clothes, the game's own head":"the old clothes with the look");}
int main(int argc,char**){
    talk=argc>1;g_wd_kind_slots.resize(WD_N);
    const auto fresh=[](uint32_t person,const char* what){screen={};shows=0;world(person,what);slow=true;g_cfg.clothes_arrive=true;};
    for(uint32_t person:{PERSCHAR_JASON,PERSCHAR_LUCIA}){
        const auto named=[&](const char* what,double before){static std::string s;char t[40];snprintf(t,sizeof t,", %.2f s after the dress",before);s=std::string(what)+t;fresh(person,s.c_str());};
        for(const double before:{.0,.1,.3}){
            named("a fade to black",before);
            asks(player,other);if(before>0)plays(before);
            expect("(the look is on while the new clothes load)",ours(player,clothes) && !games(player));
            screen.fading=true;plays(.05);
            expect("the new clothes go on while the screen is not black yet",holds(body(player),hat) && put_ons==1);
            plays(.5);screen.fading=false;screen.out=true;plays(3);
            expect("nothing is touched in the black",put_ons==1);
            screen={};plays(.05);
            expect("they are on when the screen comes back",holds(body(player),hat));
            plays(10);
            expect("... and stay",holds(body(player),hat));
            printf("   %s: %s\n",stage.c_str(),wears(player));
        }
        {   // the files of the new clothes come in while the screen fades
            named("ours comes in during the fade",.1);
            asks(player,other);plays(.1);screen.fading=true;plays(.1);late.clear();plays(.4);screen.fading=false;screen.out=true;plays(2);screen={};plays(5);
            expect("the new clothes are on",holds(body(player),hat));
        }
        for(const double black:{.5,3.,12.}){   // black at once: there is no moment before
            named("black at once",.05);
            asks(player,other);plays(.05);fades(0,black);
            expect("nothing is touched in the black",!put_ons);
            plays(.05);
            expect("the new clothes go on right after it",holds(body(player),hat) && put_ons==1);
            const auto it=g_gt_game.find(person);
            expect("... and are what the gate knows as the game's outfit",it!=g_gt_game.end() && holds(it->second.pieces,hat) && it->second.from_game);
            plays(10);
            expect("... and stay",holds(body(player),hat));
        }
        {   // the game dresses them in the black: that is what counts
            named("dressed again in the black",.05);
            asks(player,other);plays(.05);screen.out=true;plays(1);
            asks(player,third);const int puts=put_ons;plays(1);screen={};plays(5);
            expect("the last clothes are on, the ones in between do not come back",holds(body(player),cap) && !holds(body(player),hat) && put_ons==puts);
        }
        {   // a real loading screen brings its own clothes: as before, nothing is owed after it
            named("a loading screen",.05);
            asks(player,other);plays(.05);fades(0,4,true);plays(5);
            expect("nothing is put on after a loading screen",!put_ons);
        }
        {   // the game saves when the fade begins and is done before it is black
            named("a save when the fade begins",.05);
            asks(player,other);plays(.05);saving=true;screen.fading=true;plays(.1);
            expect("nothing is put on into the save",!put_ons);
            saving=false;plays(.05);
            expect("then the new clothes go on",holds(body(player),hat) && put_ons==1);
        }
        {   // the stand-in a shop shows, when the player leaves with a fade
            named("a stand-in",.05);
            asks(stand_in,other);plays(.05);screen.fading=true;plays(.05);
            expect("the stand-in has them before it is dark",holds(body(stand_in),hat));
        }
        {   // the switch: as in 0.42.7
            named("clothes_arrive=0",.05);g_cfg.clothes_arrive=false;
            asks(player,other);plays(.05);fades(.5,3);plays(10);
            expect("the old clothes stay on, as in 0.42.7",!holds(body(player),hat) && !put_ons);
            g_cfg.clothes_arrive=true;
        }
        {   // calm_change=0: nothing is owed, the game's clothes went on at once
            named("calm_change=0",.05);g_cfg.calm_change=false;
            asks(player,other);plays(.05);fades(.5,3);plays(10);
            expect("the new clothes are on, as in 0.42.6",holds(body(player),hat));
        }
        for(const double late_by:{0.,.15,.4}){   // F5 in the same tenth of a second
            named("F5 opens",.05);shows=late_by;
            asks(player,other);accepted=-100;plays(.05);
            g_cc.open=true;d={};d.who=person;g_cc_who=person;mirrored=false;d.at=g_now;const double from=g_now;
            while(!mirrored && g_now-from<3){g_now+=.05;on_tick();takes();}
            expect("F5's copy takes the new clothes",holds(d.mirror,hat));
            expect("... and waits half a second at most",g_now-from<.7);
            g_cc.open=false;
        }
        {   // F5 at any other time: nothing waits
            named("F5 opens later",.05);shows=.15;
            asks(player,other);accepted=-100;plays(.05);late.clear();plays(5);
            g_cc.open=true;d={};d.who=person;mirrored=false;d.at=g_now;g_now+=.05;on_tick();takes();
            expect("F5's copy is made at once",mirrored && holds(d.mirror,hat));
            g_cc.open=false;
        }
        shows=0;
    }
    printf("%s clothes before a fade: %d checks, %d failed\n",fails?"FAIL":"PASS",done,fails);
    return fails!=0;
}
"""
exec(tail)
