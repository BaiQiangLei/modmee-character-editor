"""F5 is open and holds the game's controls, and the player sees nothing of it (0.42.7).

Read from the code, not from a player's log: the window could not be made, another window of the game's program is in front, the
game's window is too small, Windows does not take the picture, or the game does not say who is played. Until 0.42.6 F5 then
stood open for as long as the player waited, without a word on the screen or in modmee.log. The production lines of the window's
thread, the watch over it and panel_says.inc run here on a small Windows. How the note looks over the game: only the game shows it.
Linux (#30): that a player sees nothing cannot be asked there, only noticed by what the player does. Nobody has tried it there."""
from _steady_fixture import cut, faults, run, src

creator, plugin = (src / "creator.inc").read_text(), (src / "plugin.cpp").read_text()
plain = (src / "panel_plain.inc").read_text()
have = (src / "panel_says.inc").is_file()
says = (src / "panel_says.inc").read_text() if have else ""
thread = creator.index("DWORD WINAPI cc_ui_thread(void*)")
make = cut(creator, "    if (!RegisterClassW(&wc))", "    g_cc_wnd.store(wnd);\n", thread)
clocks = cut(creator, "    modmee::panel::SeenGuard seen;\n" if have else "    steady::PanelGuard guard;\n", "    while (!g_ccui.quit.load())", thread)
place = cut(creator, "        if (!v.open) seen = {};\n" if have else "        if (!v.open && !shown && !g_ty_hook", "        if (cr.bottom > 0)\n", thread)
draw = cut(creator, "            const bool ready=su_render(", "            g_ccui.panel_ratio.store(modmee::panel::camera_ratio", thread)
drawn = cut(creator, "        if (!frame.ready) continue;\n", "        // Under the panel's see-through middle", thread)
runs = cut(creator, "DWORD WINAPI cc_ui_run(void*)", "void cc_ui_start()")
watch = cut(creator, "void cc_ui_watch()\n{", "\n}\n") + "\n}\n"
ways = cut(plain, "constexpr uint32_t PP_KEY", "bool pp_alpha(")
story = cut(creator, "struct StoryOpen {\n", "\n// ---- the pad (owner 12-09")
part = cut(plugin, '    STEADY("F5 window"', "    });\n") + "    });\n" if have else cut(plugin, '    STEADY("F5 window"', "\n")
used = cut(creator, "    panel_says::wine(", ";\n", creator.index("void cc_tick()\n{")) + ";\n" if have else ""
buttons = cut(creator, "constexpr uint32_t START = ", "constexpr uintptr_t PAGE", creator.index("namespace cpad {\n"))

program = faults + '#include <set>\n#include "core/menu.hpp"\n#include "core/panel.hpp"\n#include "core/steady.hpp"\n' + ('#include "core/panel_seen.hpp"\n' if have else "") + r"""
#define WINAPI
#define GWL_EXSTYLE (-20)
using DWORD=uint32_t;using ULONGLONG=uint64_t;using LONG=int;using HMODULE=int*;using LPARAM=intptr_t;using LONG_PTR=intptr_t;using HANDLE=int*;using HINSTANCE=int*;
constexpr long WS_EX_LAYERED=0x80000,WS_EX_TOPMOST=8,WS_EX_TOOLWINDOW=0x80;constexpr int WS_POPUP=1,SW_HIDE=0;
struct RECT{int left,top,right,bottom;};struct POINT{int x,y;};
struct Wnd{const char* name;DWORD pid=7;int w=2560,h=1440;bool live=true;};using HWND=Wnd*;
struct WNDCLASSW{int x;};
Wnd story{"sgaWindow"},splash{"Splash",7,640,360},mod{"OtherModWindow",7,900,700},browser{"Browser",8},panel_window{"Panel"};
HWND front=&story,biggest=&story;
uint64_t clock_ms=5000000;double g_now=100;
uint64_t GetTickCount64(){return clock_ms;}
DWORD GetLastError(){return 1400;}
DWORD GetCurrentProcessId(){return 7;}
DWORD GetWindowThreadProcessId(HWND h,DWORD* pid){if(pid)*pid=h->pid;return 1;}
int GetClassNameA(HWND h,char* out,int n){return snprintf(out,static_cast<size_t>(n),"%s",h->name);}
bool GetClientRect(HWND h,RECT* r){*r={0,0,h->w,h->h};return true;}
bool ClientToScreen(HWND,POINT*){return true;}
bool IsWindow(HWND h){return h->live;}
HWND GetForegroundWindow(){return front;}
bool SetForegroundWindow(HWND h){front=h;return true;}
bool ShowWindow(HWND,int){return true;}
HWND GetCapture(){return nullptr;}
void ReleaseCapture(){}
void UnhookWindowsHookEx(int*){}
int cc_enum=0;
template<class F>void EnumWindows(F,LPARAM lp){*reinterpret_cast<std::pair<HWND,long>*>(lp)={biggest,1};}
long exstyle=WS_EX_LAYERED;
long GetWindowLongPtrW(HWND,int){return exstyle;}
void SetWindowLongPtrW(HWND,int,long v){exstyle=v;}
bool on_wine=false;const char* wine_version(){return "9.0";}
int nt;
HMODULE GetModuleHandleW(const wchar_t*){return &nt;}
void* GetProcAddress(HMODULE,const char*){return on_wine?reinterpret_cast<void*>(&wine_version):nullptr;}
int no_class=0,no_window=0,windows_made=0;       // how often Windows refuses
bool RegisterClassW(const WNDCLASSW*){return no_class?--no_class,false:true;}
void UnregisterClassW(const wchar_t*,HINSTANCE){}
HWND CreateWindowExW(long,const wchar_t*,const wchar_t*,int,int,int,int,int,void*,void*,HINSTANCE,void*){if(no_window)return --no_window,nullptr;++windows_made;return &panel_window;}
void DestroyWindow(HWND){}
// ---- the mod around it
std::vector<std::string> lines;
void logf(const char* f,...){char b[900];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))puts(b);}
bool log_has(const char* a,const char* b=""){return std::any_of(lines.begin(),lines.end(),[&](auto& l){return l.find(a)!=l.npos && l.find(b)!=l.npos;});}
struct{bool panel_guard=true,smooth_motion=true,panel_says=true,plain_on_wine=true,panel_plain=false,panel_float=false,f5_says_wait=true;int editor_vk=0x74;float ui_scale=1;}g_cfg;
struct CcView{bool open=false;uint32_t ver=1;int import_id=0;};
constexpr int VK_PRIOR=0x21,VK_NEXT=0x22,VK_HOME=0x24,VK_LEFT=0x25,VK_UP=0x26,VK_RIGHT=0x27,VK_DOWN=0x28;
std::set<int> keys_down;int asked=0;bool asked_editor=false;
short GetAsyncKeyState(int vk){++asked;asked_editor|=vk==g_cfg.editor_vk;return keys_down.count(vk)?-32768:0;}
struct{uint32_t was=0,mute=0;}g_cpad;                 // the controller's buttons that are down
struct{CcView v;bool dirty=true,interactive=false,held=false;float s=1;int reset_arm=0;}g_ccw;
struct{bool shown=false,dirty=false;}g_cgw;
struct Pic{void forget(){}};struct{Pic pic;}g_sush;
struct{bool on=false;}g_pf;struct{bool busy=false;}g_sua;struct{std::vector<int> boxes;}g_suh;struct{int drag=0;bool mine=false;}g_suwh;
struct{std::atomic<float> panel_ratio{0};}g_ccui;
std::atomic<uint64_t> g_tick_beat{0},g_editor_beat{0},g_panel_asked{0};std::atomic<bool> g_panel_loading{false},g_ty_active{false};
int* g_ty_hook=nullptr;std::atomic<HWND> g_cc_wnd{nullptr};HWND g_cc_behind=nullptr;
std::atomic<bool> g_ui_broken{false},g_ui_gone{false};
std::string g_cc_later_note,g_cc_note;
struct Closed{bool open=false;}g_cc;
bool controls=false;                                  // F5 holds the game's controls
std::vector<std::string> closed_for;
void cc_force_close(const char* why){if(!g_cc.open)return;closed_for.push_back(why);g_cc.open=controls=false;g_cc_later_note="F5 closed by itself: a part of it kept failing. modmee.log says which one.";}
std::vector<std::pair<std::string,std::string>> settings;
void ini_set(const char* k,const std::string& v){settings.push_back({k,v});}
struct Note{std::wstring title,text;};std::vector<Note> notes;
// one note at a time, for 25 seconds (offnote.inc, note_window.inc)
uint64_t note_until=0;bool note_there(){return clock_ms<note_until;}
namespace offnote{bool say(const std::wstring& t,const std::wstring& x){if(note_there())return false;note_until=clock_ms+25000;notes.push_back({t,x});return true;}void gone(){note_until=0;}}
bool note_has(const wchar_t* s){return !notes.empty() && (notes.back().title.find(s)!=std::wstring::npos || notes.back().text.find(s)!=std::wstring::npos);}
template<class F>bool steady_thread(const char*,F&& f){f();return true;}
#define STEADY(name,...) do{__VA_ARGS__}while(0)
bool layered_works=true,plain_works=true,drawing_works=true,layered_seen=true;   // what this Windows does with the picture, and whether anybody sees it
""" + ways + says + r"""
bool visible=false;                                   // the player sees F5
bool su_render(const CcView&,decltype(g_ccw)&,int,int,int){return drawing_works;}
bool su_present(HWND w,int,int,int,bool,int){const bool p=pp_way(w),ok=p?plain_works:layered_works;visible=ok && (p || layered_seen);return ok;}
double su_motion_ms(){return static_cast<double>(clock_ms);}double su_step_ms(double){return 15;}double g_su_end_ms=0;
void su_count(double,double,double){}void su_free(){}
// ---- the window's thread: its beginning, then one turn every 15 ms
struct Thread{
    HWND wnd=nullptr;bool alive=false;
    DWORD begin(){
        WNDCLASSW wc{};const wchar_t* cls=L"";HINSTANCE hi=nullptr;(void)cls;(void)hi;
""" + make + r"""
        this->wnd=wnd;alive=true;g_cc_wnd.store(wnd);
        return 0;
    }
    HWND game=nullptr;modmee::panel::Presentation frame;bool shown=false;
""" + clocks.replace("uint64_t asked = g_panel_asked.load();", "uint64_t asked = 0;") + r"""
    bool moving=false;double painted=0,pause=0;
    void turn(){
        visible=false;
        if(!alive)return;
        const HWND wnd=this->wnd;
        const auto cg_hide=[]{};const auto su_glass_hide=[]{};
        do{
            const CcView& v=g_ccw.v;
""" + place + r"""
            shown=true;const int alpha=255,cols=W;const bool moved=false;
            if(frame.due(v.ver,g_ccw.dirty,clock_ms)){
""" + draw + r"""
            }else visible=frame.ready && (g_pp.plain || layered_seen);
""" + drawn + r"""
        }while(false);
    }
}window;
DWORD cc_ui_thread(void*){return window.begin();}
""" + runs + r"""
struct{int* th=nullptr;}ui_thread;
void cc_ui_start(){if(ui_thread.th)return;static int t;g_ui_broken=false;g_ui_gone=false;window=Thread{};ui_thread.th=&t;cc_ui_run(nullptr);}
void cc_ui_stop(){ui_thread.th=nullptr;window.alive=false;}
""" + watch.replace("g_ccui.th", "ui_thread.th") + r"""
// ---- the key while the game does not say who is played
struct{bool on=false;}g_subj;bool g_bs_on=false;uint32_t g_load_over_gen=0,g_cc_who=0,g_who_played=0;bool who_fresh(){return false;}
int g_story_key=0;bool key_down=false;bool cc_key(int,int,bool){return std::exchange(key_down,false);}
struct{bool asked(){return false;}bool take(double,bool,bool,bool){return false;}}g_key_waits;bool cc_release_pending(){return false;}bool cc_front(){return true;}
""" + story + r"""
// ---- one tick of the game (15 ms, the window's thread beside it)
namespace cpad{
""" + buttons + r"""
}
struct CcEv{int type;};
int evs_n=0,evs_type=editor_input::Press;bool played=true,loading=false;
void tick(){
    clock_ms+=15;g_now+=.015;
    g_tick_beat=clock_ms;
    if(!loading){g_editor_beat=clock_ms;g_panel_loading=false;}else g_panel_loading=true;
""" + part + r"""
    if(!played)g_story_open.wait(0);
    else{
        const std::vector<CcEv> evs(static_cast<size_t>(std::exchange(evs_n,0)),CcEv{evs_type});
        const bool front=::front==&story || ::front==&panel_window;(void)front;
""" + used + r"""
    }
    g_ccw.v.open=g_cc.open;
    window.turn();
}
void go(double s){for(const uint64_t end=clock_ms+static_cast<uint64_t>(s*1000);clock_ms<end;)tick();}
void open(){g_cc.open=controls=true;g_ccw.v.open=true;++g_ccw.v.ver;cc_ui_start();}
void close(){g_cc.open=controls=false;}
#define SAY(ok,text) do{if(!(ok)){printf("FAIL %s\n",text);return 1;}}while(0)
#define SILENT "F5 holds the game's controls, nothing of it is on the screen, and nobody says why"
int fine(){
    open();go(60);SAY(visible && g_cc.open && notes.empty() && lines.empty(),"an F5 that is seen needs no word");
    close();go(1);open();go(1);SAY(visible && notes.empty() && !g_pp_auto.load(),"opened again");
    loading=true;go(30);SAY(!visible && notes.empty() && g_cc.open,"while the game loads nothing is wrong");loading=false;go(1);SAY(visible,"it is back after the load");
    puts("PASS an F5 that is seen, and a loading screen: no word, nothing closes");return 0;
}
int other(){         // another mod's window has the front from the start
    front=&mod;open();go(2.9);SAY(notes.empty(),"three seconds first: the player may just be changing windows");
    go(.3);SAY(!notes.empty(),SILENT);
    SAY(note_has(L"another window of the game's program is in front") && note_has(L"closes by itself in a moment"),"the note does not say what is in the way");
    SAY(log_has("cannot be seen","\"OtherModWindow\", 900 x 700"),"modmee.log does not name the window");
    SAY(g_cc.open,"it closes too early");
    go(5);SAY(!g_cc.open && !controls,"F5 goes on holding the controls");
    SAY(notes.size()==1 && g_cc_later_note.empty(),"it is said twice");
    go(60);SAY(notes.size()==1 && closed_for.size()==1,"it goes on talking");
    front=&story;open();go(1);SAY(visible,"the next press does not open it");
    puts("PASS another window of the game's program in front: said after three seconds, closed after eight, the next press works");return 0;
}
int found_first(){   // the first window found was not the game's: a small start window that is hidden now, not destroyed
    biggest=&splash;front=&splash;splash.w=1280;splash.h=720;open();go(.5);SAY(visible,"over the first one");close();go(1);
    biggest=front=&story;open();go(2);
    SAY(visible,"F5 stays with a window that is not the game's any more");
    SAY(notes.empty(),"that needs no word");
    puts("PASS the game's window changed: found again after a second");return 0;
}
int meanwhile(){     // F5 was seen, then the player opens another mod's window
    open();go(10);SAY(visible,"it is not there");front=&mod;go(60);
    SAY(notes.size()==1 && note_has(L"Until then F5 stays open"),SILENT);
    SAY(g_cc.open && closed_for.empty(),"it closes although the player only looks at another window");
    front=&story;go(1);SAY(visible,"it does not come back");
    front=&mod;go(60);SAY(notes.size()==1,"the same opening says it twice");
    puts("PASS an F5 that was seen stays open under another window, and says so once");return 0;
}
int program(){       // another program: the player is not in the game at all
    front=&browser;open();go(600);SAY(notes.empty() && g_cc.open && lines.empty(),"a word although the player is somewhere else");
    front=&story;go(1);SAY(visible,"back in the game it is not there");
    front=nullptr;go(60);SAY(notes.empty(),"no window in front at all");
    puts("PASS another program in front: nothing is said, F5 waits");return 0;
}
int no_game(){       // no window of the game at all: a note over it cannot be shown
    biggest=nullptr;front=&mod;open();go(9);SAY(!g_cc.open && !controls && notes.empty(),"F5 goes on holding the controls");
    SAY(log_has("no window of the game was found","\"OtherModWindow\""),"modmee.log does not say it");
    SAY(!g_cc_later_note.empty(),"nobody says it: not over the game, and not the next time F5 is open");
    puts("PASS no window of the game: closed, and the next opening says so");return 0;
}
int small(){
    story.w=800;story.h=600;open();go(3.2);
    SAY(!notes.empty(),SILENT);
    SAY(note_has(L"800 x 600") && note_has(L"900 x 500"),"the note does not say how large it is and has to be");
    SAY(log_has("too small","800 x 600"),"modmee.log does not say it");
    go(6);SAY(!g_cc.open && !controls,"F5 goes on holding the controls");
    story.w=1280;story.h=720;open();go(1);SAY(visible && notes.size()==1,"a larger window does not show it");
    puts("PASS a window below 900 x 500: said, closed, and there when it is large enough");return 0;
}
int note_goes(){     // the note stays for 25 seconds. What it says may be over long before that
    open();go(5);story.w=800;story.h=600;go(4);SAY(notes.size()==1 && note_there(),SILENT);
    story.w=2560;story.h=1440;go(.2);SAY(visible && !note_there(),"F5 is there again, and the note why it was not lies over it");
    front=&mod;go(60);front=&story;go(1);close();go(1);                    // (said once for one opening)
    front=&mod;open();go(9);SAY(!g_cc.open && notes.size()==2 && note_there(),"the note of the next opening goes too early");
    front=&story;go(1);SAY(note_there(),"F5 is closed: the note has to stay, it says why");
    open();go(.2);SAY(visible && !note_there(),"the next press shows F5, and the old note lies over it");
    close();go(1);played=false;go(5);key_down=true;go(1);SAY(notes.size()==3 && note_there(),"?");
    played=true;open();go(.2);SAY(visible && !note_there(),"F5 is open, and the note says that it has to wait");
    puts("PASS a note goes away as soon as F5 is there, and stays while it is not");return 0;
}
int not_taken(){     // Windows refuses the picture the usual way
    layered_works=false;open();go(1.4);SAY(!visible,"?");go(1.3);
    SAY(visible,"the plain way is not tried although Windows does not take the picture");
    SAY(notes.empty() && log_has("the plain way"),"modmee.log does not say that it is shown the plain way");
    close();go(1);open();go(1);SAY(visible && settings.empty(),"it is not kept for this session, or saved for good on Windows");
    puts("PASS a picture Windows does not take goes to the screen the plain way");return 0;
}
int neither(){
    layered_works=plain_works=false;open();go(3.8);SAY(!notes.empty(),SILENT);
    SAY(note_has(L"cannot show F5's picture") && note_has(L"driver") && note_has(L"modmee.log"),"the note does not say what helps");
    go(6);SAY(!g_cc.open && !controls,"F5 goes on holding the controls");
    puts("PASS a picture Windows takes in neither way: said, closed");return 0;
}
int not_drawn(){     // the graphics card's driver went away while F5 was open: also an opening that was seen closes
    open();go(10);SAY(visible,"?");drawing_works=false;++g_ccw.v.ver;go(3.8);SAY(!notes.empty(),SILENT);
    SAY(log_has("cannot be drawn"),"modmee.log does not say it");
    go(6);SAY(!g_cc.open && !controls,"F5 goes on holding the controls");
    drawing_works=true;open();go(1);SAY(visible,"it does not come back");
    puts("PASS a picture that cannot be drawn: said, closed, and back at the next press");return 0;
}
int no_wnd(){        // the window cannot be made
    no_window=100;open();go(1);SAY(!g_cc.open && !controls,"there is no window, and F5 stays open and holds the game's controls for good");
    SAY(log_has("did not make the F5 window","error 1400"),"modmee.log does not say what failed");
    SAY(notes.size()==1 && note_has(L"F5 closed by itself"),"nothing on the screen says so");
    no_window=0;open();go(1);SAY(visible,"the next press does not work");
    no_class=1;cc_ui_stop();close();go(1);open();go(1);SAY(visible && notes.size()==1,"one refusal is nothing: it is tried again");
    puts("PASS no window: tried four times, then closed with a word; one refusal alone costs nothing");return 0;
}
int nobody(){        // a cutscene, a mission with somebody else, a trainer's character
    played=false;key_down=true;go(1);SAY(notes.empty(),"a change of the character takes a moment, that needs no word");
    go(10);key_down=true;go(1);
    SAY(notes.size()==1 && note_has(L"Lucia or Jason"),"the key does nothing and nobody says why");
    SAY(log_has("F5 does not open"),"modmee.log does not say it");
    for(int i=0;i<20;++i){key_down=true;go(1);}SAY(notes.size()==1,"every press says it again");
    go(60);key_down=true;go(1);SAY(notes.size()==2,"a minute later it is not said again");
    played=true;go(5);played=false;key_down=true;go(1);SAY(notes.size()==2,"the next change of the character begins with a word");
    puts("PASS a press while nobody is played: said after three seconds of it, at most once a minute");return 0;
}
int wine_unseen(){   // #30: Windows says yes to every picture and the player sees nothing
    on_wine=true;layered_seen=false;open();go(5);SAY(!visible && g_cc.open,"?");close();go(1);
    open();go(1);SAY(visible,"the next press shows nothing again");
    SAY(g_cc_note.find("plain_on_wine=0")!=std::string::npos && log_has("#30"),"the player does not learn how to get the usual way back");
    evs_n=9;go(1);SAY(settings.empty(),"saved before F5 was really used");evs_n=16;go(1);evs_n=40;go(1);
    SAY(settings.size()==1 && settings[0]==std::make_pair(std::string("panel_plain"),std::string("1")),"it is not kept for the next start, or more than once");
    puts("PASS Linux: closed soon, unused and opened again, it comes the plain way; really used then, that stays");return 0;
}
int wine_twice(){    // the same, but the player thinks about it for a while
    on_wine=true;layered_seen=false;for(int i=0;i<2;++i){open();go(4);close();go(90);}
    SAY(!g_pp_auto.load(),"?");open();go(1);SAY(visible,"after two looks at nothing the third one shows nothing again");
    puts("PASS Linux: two unused looks in a row, the third comes the plain way");return 0;
}
int wine_seen(){     // Linux, and the player sees F5: nothing may change for them
    on_wine=true;open();evs_n=5;go(4);close();go(1);open();go(1);SAY(!g_pp_auto.load(),"an F5 that was used becomes plain");
    go(40);close();go(1);open();go(1);SAY(!g_pp_auto.load(),"open for long and only looked at: becomes plain");
    close();go(60);open();go(1);SAY(!g_pp_auto.load(),"one short look, and a minute later the next one: becomes plain");
    evs_n=30;go(1);SAY(settings.size()==1 && settings[0]==std::make_pair(std::string("plain_on_wine"),std::string("0")),"an F5 that was really used is not taken out of it for good");
    for(int i=0;i<6;++i){close();go(1);open();go(1);}SAY(!g_pp_auto.load() && visible,"six short looks after F5 was really used: becomes plain");
    evs_n=30;go(1);SAY(settings.size()==1 && g_cc_note.empty(),"it is saved again, or F5 talks about it");
    puts("PASS Linux: an F5 that is seen and used stays as it is, for good");return 0;
}
void pad(uint32_t b){g_cpad.was|=b;go(.05);g_cpad.was&=~b;go(.05);}     // a button of the controller, pressed and let go
void key(int vk){keys_down.insert(vk);go(.05);keys_down.erase(vk);go(.05);}
int wine_hands(){    // Linux, F5 is there, and only a controller or the arrow keys work it (a small PC without a mouse)
    on_wine=true;
    for(int keys=0;keys<2;++keys){
        open();go(1);for(int i=0;i<4;++i)keys?key(VK_DOWN):pad(cpad::DOWN);close();go(1);open();go(1);
        SAY(!g_pp_auto.load(),"an F5 that is worked with a controller or the arrow keys becomes plain, although it is seen");
        close();go(60);
    }
    open();go(1);for(int i=0;i<30;++i)i%2?pad(cpad::DOWN):key(VK_RIGHT);
    SAY(settings.size()==1 && settings[0]==std::make_pair(std::string("plain_on_wine"),std::string("0")),"30 moves through the rows do not take it out of it for good");
    puts("PASS Linux: an F5 that a controller or the arrow keys work stays as it is");return 0;
}
int wine_lost(){     // #30: F5 is not seen, and this is what hands do then
    on_wine=true;layered_seen=false;g_cfg.editor_vk=VK_HOME;keys_down={VK_LEFT};
    open();go(.5);keys_down={VK_HOME};go(.5);                              // held since before, and the editor's own key
    evs_type=editor_input::Text;evs_n=60;go(1);                            // to walk: W held
    evs_type=editor_input::Rotate;evs_n=60;go(1);evs_type=editor_input::Slider;evs_n=60;go(1);   // to aim: the mouse with its button held
    for(int i=0;i<9;++i){pad(cpad::A);pad(cpad::X);}                       // to run, to jump
    keys_down={VK_UP};go(3);keys_down.clear();                             // an arrow key held is one press
    front=&browser;for(int i=0;i<30;++i)key(VK_NEXT);front=&story;go(.5);  // looks for help in another program
    pad(cpad::RB);close();go(1);                                           // the combination that closes F5 begins with RB
    SAY(settings.empty(),"what somebody does who sees nothing proves that F5 is seen, for good");
    open();go(1);SAY(visible && g_pp_auto.load(),"the next press shows nothing again");
    SAY(!asked_editor,"the editor's own key is asked for");
    puts("PASS Linux: letters, a mouse dragged, A, a held key and other programs do not count as use");return 0;
}
int windows(){
    for(int i=0;i<5;++i){open();go(2);close();go(1);}
    SAY(!g_pp_auto.load() && settings.empty() && g_cc_note.empty(),"on Windows a short look into F5 changes something");
    SAY(!asked,"on Windows the keys are asked for although nobody needs that");
    puts("PASS on Windows nothing of it");return 0;
}
int off(){           // both switches 0: as in 0.42.6
    g_cfg.panel_says=g_cfg.plain_on_wine=false;on_wine=true;
    front=&mod;open();go(60);SAY(notes.empty() && g_cc.open && closed_for.empty(),"another window: not as in 0.42.6");
    close();go(1);front=&story;story.w=800;open();go(60);SAY(notes.empty() && g_cc.open,"too small: not as in 0.42.6");
    close();go(1);story.w=2560;layered_works=false;++g_ccw.v.ver;g_ccw.dirty=true;open();go(60);SAY(notes.empty() && !g_pp_auto.load(),"not taken: not as in 0.42.6");
    layered_works=true;close();go(1);cc_ui_stop();no_window=1;open();go(10);SAY(g_cc.open && notes.empty(),"no window: not as in 0.42.6");
    close();go(1);played=false;go(10);key_down=true;go(1);SAY(notes.empty() && !log_has("F5 does not open"),"nobody: not as in 0.42.6");
    played=true;go(1);for(int i=0;i<4;++i){open();go(2);close();go(1);}SAY(!g_pp_auto.load() && settings.empty(),"Linux: not as in 0.42.6");
    puts("PASS panel_says=0 and plain_on_wine=0 are the way of 0.42.6");return 0;
}
int main(int,char** v){
    const std::map<std::string,int(*)()> t={{"fine",fine},{"other",other},{"found_first",found_first},{"meanwhile",meanwhile},{"program",program},{"no_game",no_game},{"small",small},{"note_goes",note_goes},
        {"not_taken",not_taken},{"neither",neither},{"not_drawn",not_drawn},{"no_wnd",no_wnd},{"nobody",nobody},{"wine_unseen",wine_unseen},{"wine_twice",wine_twice},{"wine_seen",wine_seen},{"wine_hands",wine_hands},{"wine_lost",wine_lost},{"windows",windows},{"off",off}};
    return t.at(v[1])();
}
"""
if not have:
    program = program.replace(ways, "std::atomic<bool> g_pp_auto{false};\n" + ways)
run({"seen": (program, [(n,) for n in ("fine", "other", "found_first", "meanwhile", "program", "no_game", "small", "note_goes", "not_taken", "neither", "not_drawn", "no_wnd", "nobody", "wine_unseen", "wine_twice", "wine_seen",
                                       "wine_hands", "wine_lost", "windows", "off")])})
