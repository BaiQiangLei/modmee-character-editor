"""One press of F5 is one change, and no press gets lost (modmee.ini f5_once=1).

On 24 December F5 closed and opened again 19 ms later, once in 35 closings, while the key was held for 140 ms. Windows calls
the keyboard hook of the F5 window BEFORE it notes that the key is down: a tick in between closed F5 on the window's word, and
the next tick saw the same press go down. The production key code runs here on a keyboard with that order. Every line of the
table is one real sequence; it is played with the ticks shifted through a whole picture, a tenth of a millisecond at a time,
and with Windows noting the press sooner or later after the hook.
With f5_no_wait=1 the whole table must hold as well, with a picture of F5 on its way to Windows at any question the step asks."""
from _steady_fixture import cut, faults, run, src

creator = (src / "creator.inc").read_text()
keys = cut(creator, "struct CcKey {\n", "\n// ---- the pad (owner 12-09")
front = cut(creator, "bool cc_front()\n", "CcPadHit cc_pad_tick(bool front")
hook = cut(creator, "HHOOK g_ty_hook = nullptr;\n", "// #111: a mod that turns the mouse")
listen = cut(creator, "            if (!g_ty_hook) {\n                g_ty_shift", "            {\n                std::lock_guard<std::mutex> lock(ui_pack_lock);")
tick = creator.index("void cc_tick()\n{")
press = cut(creator, "    const bool queued = g_story_open.take();\n", "    CcPadHit ph = cc_pad_tick(front);", tick)
no_wait = (src / "step_asks.inc").exists()

program = faults + r"""
using HWND=int;using DWORD=uint32_t;using HHOOK=int*;using ULONGLONG=uint64_t;using WPARAM=uintptr_t;using LPARAM=intptr_t;using LRESULT=intptr_t;
#define CALLBACK
constexpr int VK_ESCAPE=27,VK_F5=116,VK_SHIFT=16,VK_LSHIFT=160,VK_RSHIFT=161,VK_CONTROL=17,VK_LCONTROL=162,VK_RCONTROL=163,HC_ACTION=0,WH_KEYBOARD_LL=13;
constexpr unsigned WM_KEYDOWN=0x100,WM_KEYUP=0x101,WM_SYSKEYDOWN=0x104;
struct KBDLLHOOKSTRUCT{DWORD vkCode,scanCode,flags,time;uintptr_t extra;};
LRESULT CallNextHookEx(void*,int,WPARAM,LPARAM){return 0;}
int* GetModuleHandleW(const wchar_t*){return nullptr;}
int hook_there=0;bool hook_dead=false;
template<class F>HHOOK SetWindowsHookExW(int,F,int*,int){return &hook_there;}
double g_now=100;
int64_t us=1000000000;                                                  // the time, in microseconds
uint64_t ticks_at(int64_t t){return static_cast<uint64_t>(t/15625*15625/1000);}   // Windows counts it in steps of 15.6 ms
uint64_t GetTickCount64(){return ticks_at(us);}
DWORD GetTickCount(){return static_cast<DWORD>(GetTickCount64());}
HWND front_window=1;                                                    // 1 the game, 2 the F5 window, 3 another program, 0 none
void picture();
HWND GetForegroundWindow(){picture();return front_window;}
DWORD GetCurrentProcessId(){return 7;}
DWORD GetWindowThreadProcessId(HWND w,DWORD* pid){*pid=w==3?8:7;return w!=0;}
struct{bool down=false,since=false;}board;                              // Windows' own memory: held now, pressed since it was asked last
short GetAsyncKeyState(int vk){picture();if(vk!=VK_F5)return 0;const short s=static_cast<short>((board.down?0x8000:0)|(board.since?1:0));board.since=false;return s;}
int waited_lines=0;
void logf(const char* f,...){char b[700];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);waited_lines+=strstr(b,"(f5_once)")!=nullptr;}
struct{int editor_vk=VK_F5;bool f5_key_sure=true,f5_once=true,f5_no_wait=false;}g_cfg;
std::atomic<int> g_su_giving{0};
bool pictures=false;uint32_t dice=1;                                    // f5_no_wait: is one on its way right now?
void picture(){if(pictures)dice=dice*1664525u+1013904223u,g_su_giving=(dice>>16)%5<3;}
struct{bool open=false;}g_cc;
struct{bool on=false;}g_subj;
bool g_bs_on=false;uint32_t g_load_over_gen=0,g_cc_who=1,g_who_played=1;bool who_fresh(){return true;}
struct{struct{int import_id=0;}v;}g_ccw;
std::atomic<uint64_t> g_panel_key{0},g_panel_asked{0};
std::atomic<bool> g_panel_over{true};
int cc_type_char(int,bool,bool){return 0;}
void cc_ev(int,int){}
#include "core/steady.hpp"
using SHORT=short;
""" + ('#include "step_asks.inc"\n' if no_wait else "namespace step_asks{void turn(){}}\n") + ('#include "core/panel_seen.hpp"\nnamespace panel_says{void nobody(bool){}}\nbool cc_release_pending(){return false;}\n'
       if (src / "core/panel_seen.hpp").is_file() else "") + keys + front + hook + r"""
std::vector<int64_t> changes;                                           // when F5 opened or closed
void cc_tick(){
    step_asks::turn();picture();
""" + press + r"""
    if(f5 && front){g_cc.open=!g_cc.open;changes.push_back(us);front_window=g_cc.open?2:1;}
}
void panel(){                                                           // the F5 window's thread, about every 15 ms
    const HWND fg=GetForegroundWindow();
    const bool want=g_cc.open && (fg==1||fg==2);
    if(!want){g_ty_hook=nullptr;g_ty_active=false;return;}
    const bool front=true;
""" + listen + r"""
    g_ty_active = g_ty_hook && front;
}
struct Key{double ms;bool down;};
struct Front{double ms;int window;};
struct Row{
    const char* what;
    bool open;                                                          // F5 at the beginning
    double picture;                                                     // ms from tick to tick
    double stop_at,stop_for;                                            // the game stands still (ms, for 0: never)
    std::vector<Key> keys;
    int wanted;                                                         // how many changes
    std::vector<Front> fronts={};
    enum{Usual=0,Deaf=1,Eaten=2,Taken=4};
    int how=Usual;                                                      // Deaf: the window hears nothing. Eaten: Windows never notes the key. Taken: another program takes the low bit
};
void hear(bool down,int64_t pressed){
    if(!g_ty_hook||hook_dead)return;
    KBDLLHOOKSTRUCT k{VK_F5,0,0,static_cast<DWORD>(ticks_at(pressed)),0};
    cc_ty_ll(HC_ACTION,down?WM_KEYDOWN:WM_KEYUP,reinterpret_cast<LPARAM>(&k));
}
// One sequence: phase = where the ticks stand, note = how long after the hook Windows notes the key (both in microseconds).
std::vector<double> play(const Row& r,int64_t phase,int64_t note){
    const int64_t t0=us+3000000,picture=static_cast<int64_t>(r.picture*1000);   // three quiet seconds before it
    g_cc.open=r.open;front_window=r.open?2:1;hook_dead=(r.how&Row::Deaf)!=0;
    g_ty_hook=nullptr;g_ty_active=false;                                 // the window begins to listen anew
    int64_t next=us+phase,loop=us+phase*7%15000;
    size_t at=0,fr=0;int64_t busy=0;                                     // the keyboard's queue is one after the other
    enum{Idle,Heard}state=Idle;
    const int64_t stop=t0+static_cast<int64_t>(r.stop_at*1000),go=stop+static_cast<int64_t>(r.stop_for*1000);
    const int64_t last=t0+static_cast<int64_t>(std::max(r.keys.empty()?0:r.keys.back().ms,r.stop_at+r.stop_for)*1000)+1500000;
    changes.clear();
    while(us<last){
        int64_t key=INT64_MAX;
        if(at<r.keys.size()){key=std::max(t0+static_cast<int64_t>(r.keys[at].ms*1000),busy);if(state==Heard)key=busy;}
        const int64_t win=fr<r.fronts.size()?t0+static_cast<int64_t>(r.fronts[fr].ms*1000):INT64_MAX;
        if(r.stop_for>0 && next>stop && next<go)next=go;                 // no tick while it stands still
        us=std::min({next,loop,key,win});
        if(us==win)front_window=r.fronts[fr++].window;
        else if(us==key){
            const Key& k=r.keys[at];
            if(state==Idle){hear(k.down,t0+static_cast<int64_t>(k.ms*1000));busy=us+note;state=Heard;}
            else{                                                       // now Windows notes it
                if(!(r.how&Row::Eaten)){if(k.down)board.since=true;board.down=k.down;}
                if(r.how&Row::Taken)board.since=false;
                busy=us;state=Idle;++at;
            }
        }
        else if(us==loop){panel();loop+=15000;}
        else{g_now=us/1e6;cc_tick();next+=picture;}
    }
    std::vector<double> out;for(const int64_t c:changes)out.push_back((c-t0)/1000.);
    return out;
}
std::vector<Key> held(double from,double ms){                           // with Windows' repeats: after half a second, thirty a second
    std::vector<Key> k{{from,true}};
    for(double t=from+500;t<from+ms;t+=33)k.push_back({t,true});
    k.push_back({from+ms,false});return k;
}
const std::vector<Row> table={
    // The two rows of 24 December: the test kit holds F5 for 140 ms, the game ran 18.1 ms from tick to tick
    {"recorded: F5 closes (11:20:43.866)",true,18.1,0,0,{{0,true},{140,false}},1},
    {"recorded: F5 opens (11:20:58.190)",false,18.1,0,0,{{0,true},{140,false}},1},
    {"recorded: closed, opened 3.2 s later, closed again",true,18.6,0,0,{{0,true},{140,false},{3200,true},{3340,false},{6400,true},{6540,false}},3},
    {"a finger, F5 closes",true,16.7,0,0,{{0,true},{82,false}},1},
    {"a finger, F5 closes at 30 pictures a second",true,33.3,0,0,{{0,true},{82,false}},1},
    {"a finger, F5 closes at five pictures a second",true,200,0,0,{{0,true},{140,false}},1},
    {"a finger, F5 opens at five pictures a second",false,200,0,0,{{0,true},{140,false}},1},
    {"a tap of three milliseconds, F5 closes",true,18.1,0,0,{{0,true},{3,false}},1},
    {"a tap of three milliseconds, F5 opens",false,18.1,0,0,{{0,true},{3,false}},1},
    {"two quick presses: closed and open again",true,18.1,0,0,{{0,true},{60,false},{120,true},{180,false}},2},
    {"two quick presses: open and closed again",false,18.1,0,0,{{0,true},{60,false},{120,true},{180,false}},2},
    {"the quickest two presses of a finger",true,16.7,0,0,{{0,true},{35,false},{70,true},{105,false}},2},
    {"two quick presses at 30 pictures a second",true,33.3,0,0,{{0,true},{70,false},{140,true},{210,false}},2},
    {"four in a row",true,18.1,0,0,{{0,true},{70,false},{160,true},{230,false},{320,true},{390,false},{480,true},{550,false}},4},
    {"held for three seconds, F5 closes",true,18.1,0,0,held(0,3000),1},
    {"held for three seconds, F5 opens",false,18.1,0,0,held(0,3000),1},
    {"a stop of 400 ms, pressed and let go in it",true,18.1,0,400,{{100,true},{190,false}},1},
    {"a stop of 400 ms, pressed in it and still held after it",true,18.1,0,400,{{330,true},{450,false}},1},
    {"a stop of 400 ms, pressed as it ends",true,18.1,0,400,{{399.9,true},{500,false}},1},
    {"a stop of 400 ms with F5 closed",false,18.1,0,400,{{100,true},{190,false}},1},
    {"a stop of 400 ms, a press in it and one after it",true,18.1,0,400,{{100,true},{190,false},{520,true},{600,false}},2},
    {"a stop of 400 ms, two presses in it: both were meant to close F5",true,18.1,0,400,{{60,true},{130,false},{220,true},{290,false}},1},
    {"another program is in front",false,18.1,0,0,{{0,true},{90,false},{300,true},{390,false}},0,{{-500,3},{900,1}}},
    {"another program is in front, F5 stays open behind it",true,18.1,0,0,{{0,true},{90,false}},0,{{-500,3},{900,2}}},
    {"back from another program, then a press",true,18.1,0,0,{{0,true},{90,false},{1200,true},{1290,false}},1,{{-500,3},{900,2}}},
    {"the window hears nothing (its hook is gone), F5 closes",true,18.1,0,0,{{0,true},{90,false}},1,{},Row::Deaf},
    {"the window hears nothing, two quick presses",true,18.1,0,0,{{0,true},{60,false},{120,true},{180,false}},2,{},Row::Deaf},
    {"another program keeps the key, F5 closes on the window's word",true,18.1,0,0,{{0,true},{90,false}},1,{},Row::Eaten},
    {"another program keeps the key, held for two seconds",true,18.1,0,0,held(0,2000),1,{},Row::Eaten},
    {"another program asks for the key all the time",true,18.1,0,0,{{0,true},{90,false}},1,{},Row::Taken},
    {"... and the press falls into a stop of 400 ms",true,18.1,0,400,{{100,true},{190,false}},1,{},Row::Taken},
};
int main(int argc,char** v){
    const bool old=argc>1 && !strcmp(v[1],"old");
    pictures=g_cfg.f5_no_wait=argc>1 && !strcmp(v[1],"no_wait");
    g_cfg.f5_once=!old;
    int bad=0,twice=0;long played=0;double slowest=0;
    for(const Row& r:table){
        const int64_t period=static_cast<int64_t>(r.picture*1000);
        int wrong=0,n=0,more=0;std::string first;
        for(const int64_t note:{60,500,4000,25000})                     // other programs' hooks take their time
            for(int64_t phase=0;phase<period;phase+=period>50000?700:100){
                const auto got=play(r,phase,note);++n;
                if(note<=500 && r.wanted==1 && got.size()==1 && !r.how && !r.stop_for && r.fronts.empty())slowest=std::max(slowest,(got[0]-r.keys[0].ms)/r.picture);
                if(static_cast<int>(got.size())==r.wanted)continue;
                ++wrong;more+=static_cast<int>(got.size())>r.wanted;
                if(first.empty()){char b[200];snprintf(b,sizeof b,"ticks at +%.1f ms, noted %.2f ms after the hook:",phase/1000.,note/1000.);first=b;for(const double c:got){snprintf(b,sizeof b," %.1f",c);first+=b;}if(got.empty())first+=" nothing";}
            }
        played+=n;twice+=more;bad+=wrong!=0;
        if(!old)printf("%s %-68s %d of %d wrong%s%s\n",wrong?"FAIL":"PASS",r.what,wrong,n,wrong?" - ":"",first.c_str());
    }
    if(old){                                                            // f5_once=0: the fault is still there to be seen
        if(!twice){puts("FAIL f5_once=0 is not as in 0.42.5");return 1;}
        printf("PASS f5_once=0 is as in 0.42.5: %d of %ld sequences count one press twice\n",twice,played);return 0;
    }
    if(!bad && slowest>(pictures?4.01:2.01)){printf("FAIL a press takes up to %.2f pictures\n",slowest);return 1;}
    if(!bad && !waited_lines){puts("FAIL nothing in the log about a press the window heard first");return 1;}
    printf("%s %ld sequences, %d of %zu lines of the table wrong; a press is answered after %.2f pictures at most\n",bad?"FAIL":"PASS",played,bad,table.size(),slowest);
    return bad!=0;
}
"""
run({"once": (program, [(), ("old",)] + [("no_wait",)] * no_wait)})
