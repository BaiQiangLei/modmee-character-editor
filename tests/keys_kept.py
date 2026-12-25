"""A key pressed for a moment counts in F5, also while F5 waits for its game script (modmee.ini keys_kept=1).

In a test game of 24 December F5 took no search and no Enter for half a minute after a change of character: 0 of 5. F5 reads
the keys only in the game script its copy of the character was made from, and that one ran 3 to 7 times a second. The code that
reads the keys (creator.inc, finder.inc, rows_rest.inc) runs here on a simulated keyboard whose time also goes on inside a tick,
with every press begun at another moment between two turns of that script. With f5_no_wait=1 all of it must hold as well, with a
picture of F5 on its way to Windows at any question the step asks.

    python3 tests/keys_kept.py        on a tree without the switch: how many presses get lost
"""
from _steady_fixture import cut, faults, run, src

creator = (src / "creator.inc").read_text()
finder = (src / "finder.inc").read_text()
rest = (src / "rows_rest.inc").read_text()
plugin = (src / "plugin.cpp").read_text()
there = (src / "keys_kept.inc").exists()
no_wait = (src / "step_asks.inc").exists()
keys = cut(creator, "struct CcKey {\n", "\n// During an unresolved story switch")
pad = cut(creator, "struct CcPadHit {\n", '// "RB+RIGHT"')
down = cut(rest, "bool cc_rows_down(const CcPadHit& ph)\n", "// something is under way")
read = cut(creator, "    bool up = cc_key(VK_UP, kup, true)", "    if (up || dn || lf")
search = cut(finder, "    static CcKey findKey,numberKey,stepKey,pasteKey;\n", "    return route(now")
asked = finder[finder.index("struct Keys"):]
asked = asked[:asked.index("};") + 3]

program = faults + r"""
constexpr int VK_UP=0x26,VK_DOWN=0x28,VK_LEFT=0x25,VK_RIGHT=0x27,VK_RETURN=0x0D,VK_ESCAPE=0x1B,VK_DELETE=0x2E,VK_PRIOR=0x21,VK_NEXT=0x22,VK_HOME=0x24,
    VK_TAB=9,VK_INSERT=0x2D,VK_APPS=0x5D,VK_F2=0x71,VK_F3=0x72,VK_F5=0x74,VK_F6=0x75,VK_MENU=0x12,VK_CONTROL=0x11,VK_SHIFT=0x10;
struct Event{int64_t at;int vk;bool down;};
std::vector<Event> events;size_t next_event=0;                          // the keyboard, in microseconds
bool board[256]={},since[256]={};int64_t us=0;                         // held; pressed since it was asked last
void time_goes(int64_t by){us+=by;while(next_event<events.size()&&events[next_event].at<=us){const Event& e=events[next_event++];board[e.vk]=e.down;since[e.vk]|=e.down;}}
std::atomic<int> g_su_giving{0};
bool pictures=false;uint32_t dice=1;                                    // f5_no_wait: is one on its way right now?
void maybe_one(){if(pictures)dice=dice*1664525u+1013904223u,g_su_giving=(dice>>16)%5<3;}
int asked_f5=0;
short GetAsyncKeyState(int vk){maybe_one();time_goes(3);if(vk==VK_F5)++asked_f5;const bool s=std::exchange(since[vk],false);return short((board[vk]?0x8000:0)|s);}   // asking takes time too
double g_now=0;
struct{int editor_vk=VK_F5;bool keys_kept=true,f5_no_wait=false;}g_cfg;
struct{bool open=true;}g_cc;
bool game_in_front=true;
struct{uint32_t was=0;}g_cpad;
int lines=0;void logf(const char*,...){++lines;}
using DWORD=uint32_t;using HWND=int;using ULONGLONG=uint64_t;using SHORT=short;
ULONGLONG GetTickCount64(){return static_cast<uint64_t>(us/15625*15625/1000);}
HWND GetForegroundWindow(){return game_in_front;}
DWORD GetCurrentProcessId(){return 7;}
DWORD GetWindowThreadProcessId(HWND,DWORD* pid){return *pid=7;}
""" + ('#include "step_asks.inc"\n' if no_wait else "namespace step_asks{void turn(){}}\n") + r"""
""" + pad + keys + r"""
bool cc_front(){return g_now<g_ccfake.key_until||game_in_front;}
""" + ('#include "keys_kept.inc"\n' if there else """
namespace keys_kept{void note(){} void tell(bool){}}
""") + down + r"""
namespace editor_input{enum{Close=1};}
struct CcEv{int type=0;};
struct{bool active=false;}box;
""" + asked + r"""
Keys find_keys(const std::vector<CcEv>& events,const CcPadHit& pad,CcKey& enter,CcKey& escape,CcKey& up,CcKey& down){
""" + search + r"""
    return keys;
}
std::string got;                                                         // what the editor was told, one letter each
CcKey kup,kdn,kl,kr,kent,kdel,kesc,kpu,kpd,khome,ktab;
bool held=false;                                                         // rows_rest.inc g_rows.held
void editor_tick(){
    const CcPadHit ph;const std::vector<CcEv> evs;
    const bool front=cc_front();
    keys_kept::tell(front);
    if(!g_cc.open){for(CcKey* k:{&kup,&kdn,&kl,&kr,&kent,&kdel,&kesc,&kpu,&kpd,&khome,&ktab})k->was=true,k->next=1e18;held=true;return;}
    const bool any=cc_rows_down(ph),asked=any||held;                     // rows_once: a tick without a key, and none in the one before, reads nothing
    held=any;
    if(!asked)return;
    time_goes(900);                                                      // the rows are built
    const Keys f=find_keys(evs,ph,kent,kesc,kup,kdn);
    time_goes(400);
""" + read + r"""
    if(!front)return;
    got+=f.find?"S":"";got+=f.number?"3":"";got+=f.step?"6":"";
    got+=up?"u":"";got+=dn?"d":"";got+=lf?"l":"";got+=rt?"r":"";got+=en?"E":"";got+=bk?"X":"";got+=del?"D":"";got+=pu?"p":"";got+=pd?"n":"";
    got+=home?"h":"";got+=tab?"t":"";got+=star?"*":"";got+=f2?"2":"";got+=copyFace?"F":"";got+=copy?"C":"";got+=paste?"V":"";
}
struct Tap{double at,ms;int vk;bool ctrl=false;};
// every: the editor's script has the tick once in so many. phase: where the first press stands between two of its turns (us)
std::string play(const std::vector<Tap>& taps,int every,int64_t phase,double picture=17.4,double sleeps_from=-1,double sleeps=0){
    std::vector<Event> e;const int64_t begin=us+3000000;
    for(const Tap& t:taps){
        const int64_t a=begin+phase+int64_t(t.at*1000),b=a+int64_t(t.ms*1000);
        if(t.ctrl)e.push_back({a-30000,VK_CONTROL,true}),e.push_back({b+5000,VK_CONTROL,false});
        e.push_back({a,t.vk,true});e.push_back({b,t.vk,false});
    }
    std::stable_sort(e.begin(),e.end(),[](const Event& x,const Event& y){return x.at<y.at;});
    events=e;next_event=0;got.clear();
    const int64_t last=begin+phase+int64_t((taps.back().at+taps.back().ms+sleeps)*1000)+4000000;
    int64_t tick=us;
    for(int n=0;us<last;++n){
        if(us<tick)time_goes(tick-us);
        g_now=us/1e6;
        step_asks::turn();maybe_one();
        const double ms=(us-begin)/1000.;
        if(n%every==0 && !(ms>=sleeps_from && ms<sleeps_from+sleeps))editor_tick();
        else keys_kept::note();
        tick+=int64_t(picture*1000);
    }
    return got;
}
int bad=0;
void say(bool ok,const char* what,const std::string& more=""){printf("%s %s%s%s\n",ok?"  ok  ":"  RED ",what,more.empty()?"":" - ",more.c_str());bad+=!ok;}
int main(int argc,char**){
    pictures=g_cfg.f5_no_wait=argc>1;
    std::string s;
    // the press begins at 'steps' moments between two turns of the script, some of them inside F5's own tick
    auto test=[&](const char* what,const std::vector<Tap>& t,int every,const std::string& want,int steps){
        int less=0,other=0;const int64_t turn=int64_t(17400)*every;s.clear();
        for(int i=0;i<steps;++i){const std::string g=play(t,every,turn*i/steps);if(g==want)continue;(g.size()<want.size()?less:other)++;if(s.empty())s=(g.empty()?"nothing":g)+", begun "+std::to_string(turn*i/steps)+" us after a turn";}
        say(!other && !less,what,"of "+std::to_string(steps)+": "+std::to_string(less)+" too few, "+std::to_string(other)+" too many"+(s.empty()?"":" (for example "+s+")"));
    };
    test("Enter for 60 ms, F5 has 3.4 turns a second",{{0,60,VK_RETURN}},17,"E",300);
    test("Ctrl+K for 140 ms, 3.4 turns a second",{{0,140,'K',true}},17,"S",300);
    test("Ctrl+K, then Enter two seconds later",{{0,90,'K',true},{2000,90,VK_RETURN}},17,"SE",150);
    test("Esc for 90 ms, 7 turns a second",{{0,90,VK_ESCAPE}},8,"X",300);
    test("Down, Down, Enter within half a second, in their order",{{0,60,VK_DOWN},{160,60,VK_DOWN},{330,60,VK_RETURN}},17,"ddE",300);
    test("Right for 60 ms: one step",{{0,60,VK_RIGHT}},17,"r",300);
    test("Down, Down, Enter: 2 turns a second",{{0,60,VK_DOWN},{160,60,VK_DOWN},{330,60,VK_RETURN}},28,"ddE",300);
    test("Enter, let go, Enter held: both, when F5 had a turn in between",{{0,60,VK_RETURN},{400,400,VK_RETURN}},17,"EE",300);
    test("Tab for 60 ms",{{0,60,VK_TAB}},17,"t",300);
    test("Ctrl+C and Ctrl+V",{{0,80,'C',true},{700,80,'V',true}},17,"CV",150);
    {   // (both within one wait: F5 has one turn a second here)
        int n=0;for(int i=1;i<=70;++i)n+=play({{0,50,VK_RETURN},{110,50,VK_RETURN}},57,9918*i)!="E";
        say(!n,"Enter twice because nothing had happened: once",std::to_string(n)+" of 70 wrong");
    }
    test("K typed as a letter opens nothing",{{0,80,'K'}},17,"",150);
    // F5 has every tick, or every second one: as ever, and never twice
    test("every tick is F5's: Enter for 60 ms",{{0,60,VK_RETURN}},1,"E",1740);
    test("every tick is F5's: Enter held for 700 ms",{{0,700,VK_RETURN}},1,"E",300);
    test("every second tick: Enter for 60 ms",{{0,60,VK_RETURN}},2,"E",3480);
    test("every tick is F5's: Down, Down, Enter",{{0,40,VK_DOWN},{70,40,VK_DOWN},{140,40,VK_RETURN}},1,"ddE",1000);
    test("every tick is F5's: Shift+Tab goes back, held together",{{0,300,VK_SHIFT},{50,60,VK_TAB}},1,"t",300);
    test("3.4 turns a second: Enter held for 700 ms",{{0,700,VK_RETURN}},17,"E",2000);
    test("3.4 turns a second: Enter for 300 ms, begun at any moment of a tick",{{0,300,VK_RETURN}},17,"E",3000);
    {   // (an arrow held for a second repeats; how often is the old way's business, but letting go adds nothing)
        int after=0;for(int i=0;i<100;++i){const std::string g=play({{0,1000,VK_DOWN}},17,2958*i);after+=g.size()<2||g.size()>5||g.find_first_not_of('d')!=std::string::npos;}
        say(!after,"3.4 turns a second: Down held for a second",std::to_string(after)+" of 100 wrong");
    }
    say(play({{0,60,VK_RETURN}},17,1000,17.4,-200,5000)=="","F5's script sleeps for five seconds: the old press does nothing any more");
    game_in_front=false;s=play({{0,60,VK_RETURN}},17,1000);game_in_front=true;
    say(s.empty(),"another program is in front: nothing",s);
    g_cc.open=false;play({{0,60,VK_RETURN}},17,1000);g_cc.open=true;
    say(play({{0,60,VK_LEFT}},17,1000)=="l","a press with F5 closed is not kept for the next opening",got);
    {   // Enter is held while F5 opens and let go afterwards
        g_cc.open=false;editor_tick();board[VK_RETURN]=true;editor_tick();g_cc.open=true;editor_tick();
        const std::string g=play({{0,60,VK_UP}},17,1000);
        say(got=="u"||got=="Eu","the key held while F5 opened",got);
    }
#ifdef KEPT
    say(lines>0,"the log says so");
    asked_f5=0;play({{0,60,VK_F5}},17,1000);say(!asked_f5,"the editor's own key is not asked for here (f5_once)");
    g_cfg.editor_vk=VK_INSERT;say(play({{0,60,VK_INSERT}},17,120000).empty(),"nor when another key opens F5",got);g_cfg.editor_vk=VK_F5;
    g_cfg.keys_kept=false;int lost=0;for(int i=0;i<100;++i)lost+=play({{0,60,VK_RETURN}},17,2958*i)!="E";
    say(lost>60,"keys_kept=0 is the old way",std::to_string(lost)+" of 100 lost");
#endif
    if(bad)printf("RED: %d\n",bad);
    return bad!=0;
}
"""
run({"keys_kept": (("#define KEPT 1\n" if there else "") + program, [()] + [("no_wait",)] * no_wait)})
if there:
    # the two places: the ticks of other scripts, and the editor's tick before anything reads a key
    branch = cut(plugin, "            ++waited;\n", "            return;\n")
    assert "keys_kept::note();" in branch, "the ticks of the other scripts do not look at the keys"
    tick = creator[creator.index("void cc_tick()\n{"):]
    at = tick.index("keys_kept::tell(front);")
    again = tick[tick.index("    if (script_moves::between()) {"):at]   # F5's copy is made again: the clicks wait, and so do the keys
    assert "keys_kept::note();" in again[:again.index("return;")], "a key pressed while the copy is made again is lost"
    assert tick.index("cc_editor_key()") < at < tick.index("cc_input_poll();") < tick.index("cc_rows_rest(evs, ph, front)")
    line = cut(rest, "KEYS[] = {", "};").split("{")[1]
    mine = cut((src / "keys_kept.inc").read_text(), "KEYS[] = {", "};").split("{")[1]
    assert "".join(line.split()) == "".join(mine.split()), "the two lists of F5's keys differ"
    print("PASS the places, and one list of keys")
