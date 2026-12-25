"""Reports #127 and #129: another mod has changed a part of the game Modmee checks when the game starts. Modmee then stays off,
which is right, but the player only saw that the key does nothing. This drives the production branch of the tick and the
production note over a small Windows of our own: the first press of the key (or of the controller's buttons) with the game in
front says why on the screen and names what can help, once; no other press does anything; the note never takes the focus or a
click, stays inside the game's window, hides while another program is in front, goes by itself, and is gone at once when the
mod is unloaded. How it looks over the game is not tested here.
Run python3 tests/off_note.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
src = root / 'source/src'
plugin, creator = (src / 'plugin.cpp').read_text(), (src / 'creator.inc').read_text()
have = (src / 'offnote.inc').is_file()          # (0.42.4 has none: the branch alone, a press changes nothing)
note = (src / 'offnote.inc').read_text() if have else ''
if (src / 'note_window.inc').is_file():         # the window, shared with the loader's note (tests/vise_note.py)
    note = note.replace('#include "note_window.inc"\n', (src / 'note_window.inc').read_text())

def cut(text, first, after):
    i = text.index(first)
    return text[i:text.index(after, i)]

start = cut(plugin, 'const char* g_pool_note = "not checked";', 'void pool_found(const Site& s)')   # the words for modmee.log
if 'g_other_version' not in start:
    start += 'bool g_other_version=false;\n'       # (0.42.6 does not ask for another version of the game)
code = r'''
#include <algorithm>
#include <atomic>
#include <set>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>
#include <utility>
#include <vector>
#define WINAPI
#define CALLBACK
#define RGB(r,g,b) (unsigned(r)|unsigned(g)<<8|unsigned(b)<<16)
using DWORD=unsigned;using UINT=unsigned;using LONG=int;using ULONGLONG=unsigned long long;using LPVOID=void*;using BOOL=int;using HANDLE=void*;
using LRESULT=long long;using WPARAM=unsigned long long;using LPARAM=long long;using LPCWSTR=const wchar_t*;using COLORREF=unsigned;
struct Wnd;using HWND=Wnd*;struct Obj;using HGDIOBJ=Obj*;using HFONT=Obj*;using HBRUSH=Obj*;struct Dc;using HDC=Dc*;using HINSTANCE=void*;using HMODULE=void*;
using WNDPROC=LRESULT(*)(HWND,UINT,WPARAM,LPARAM);
struct RECT{int left,top,right,bottom;};struct MSG{int id;};
struct PAINTSTRUCT{int x;};
struct WNDCLASSW{WNDPROC lpfnWndProc;HINSTANCE hInstance;const wchar_t* lpszClassName;};
constexpr int TRANSPARENT=1,TRUE=1,FALSE=0,DT_WORDBREAK=0x10,DT_NOPREFIX=0x800,DT_CALCRECT=0x400,WM_PAINT=15,WS_POPUP=1,LWA_ALPHA=2,SW_HIDE=0,SW_SHOWNOACTIVATE=4,PM_REMOVE=1,
    QS_ALLINPUT=0x4ff,DEFAULT_CHARSET=1,OUT_DEFAULT_PRECIS=0,CLIP_DEFAULT_PRECIS=0,CLEARTYPE_QUALITY=5,DEFAULT_PITCH=0,FF_DONTCARE=0,FW_SEMIBOLD=600,FW_NORMAL=400;
constexpr DWORD WS_EX_LAYERED=0x80000,WS_EX_TRANSPARENT=0x20,WS_EX_TOPMOST=8,WS_EX_TOOLWINDOW=0x80,WS_EX_NOACTIVATE=0x8000000,INFINITE=0xffffffff,WAIT_TIMEOUT=258,
    GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2;
struct Obj{int px=0;bool live=true;};
struct Dc{Obj* font=nullptr;};
struct Wnd{DWORD ex=0,pid=0;RECT r{};int alpha=0;bool shown=false,live=true;WNDPROC proc=nullptr;};
int checks=0,wrong=0;
void check(bool ok,const char* what){++checks;if(!ok){++wrong;printf("FAIL %s\n",what);}}
// ---- our Windows
Wnd game{0,7,{100,50,100+2560,50+1440},255,true,true,nullptr},other{0,8,{0,0,800,600},255,true,true,nullptr},*front=&game,*ours=nullptr;
std::vector<Obj*> objects;std::vector<Wnd*> windows;
unsigned long long clock_ms=1000000;int classes=0,threads=0,joined=0,key_vk=0;bool refuse=false;
DWORD (*started)(LPVOID)=nullptr;
std::wstring drawn;int lowest=0,over_other=0,shows=0;
void (*slice)()=nullptr;
Obj* object(int px=0){objects.push_back(new Obj{px});return objects.back();}
int GetAsyncKeyState(int vk){return vk==key_vk?0x8000:0;}
HWND GetForegroundWindow(){return front;}
DWORD GetWindowThreadProcessId(HWND h,DWORD* pid){*pid=h->pid;return 1;}
DWORD GetCurrentProcessId(){return 7;}
unsigned long long GetTickCount64(){return clock_ms;}
DWORD GetTickCount(){return DWORD(clock_ms);}
int GetClientRect(HWND h,RECT* r){*r={0,0,h->r.right-h->r.left,h->r.bottom-h->r.top};return 1;}
int GetWindowRect(HWND h,RECT* r){*r=h->r;return 1;}
HDC BeginPaint(HWND,PAINTSTRUCT*){return new Dc;}
void EndPaint(HWND,PAINTSTRUCT*){}
HDC GetDC(HWND){return new Dc;}
void ReleaseDC(HWND,HDC d){delete d;}
void InflateRect(RECT* r,int x,int y){r->left-=x;r->right+=x;r->top-=y;r->bottom+=y;}
void SetBkMode(HDC,int){} void SetTextColor(HDC,COLORREF){}
HGDIOBJ SelectObject(HDC d,HGDIOBJ o){Obj* was=d->font;d->font=o;return was;}
HBRUSH CreateSolidBrush(COLORREF){return object();}
void DeleteObject(HGDIOBJ o){check(o&&o->live,"nothing is given back twice");if(o)o->live=false;}
void FillRect(HDC,const RECT*,HBRUSH){} void FrameRect(HDC,const RECT*,HBRUSH){}
HFONT CreateFontW(int h,int,int,int,int,int,int,int,int,int,int,int,int,const wchar_t*){return object(-h);}
int DrawTextW(HDC d,const wchar_t* s,int,RECT* r,UINT how){   // words wrapped at half a line's height per letter
    const int px=d->font->px,each=std::max(1,int(px*0.5)),room=r->right-r->left,high=px*4/3;
    int lines=1,at=0;
    for(const wchar_t* w=s;*w;){
        if(*w==L'\n'){++lines;at=0;++w;continue;}
        size_t n=wcscspn(w,L" \n");if(!n){at+=each;++w;continue;}
        if(at&&at+int(n)*each>room){++lines;at=0;}
        check(int(n)*each<=room,"every word fits into the note");
        at+=int(n)*each;w+=n;
    }
    if(how&DT_CALCRECT)r->bottom=r->top+lines*high;
    else{drawn+=s;drawn+=L"\n";lowest=std::max(lowest,r->top+lines*high);}
    return lines*high;
}
int EnumWindows(BOOL(*f)(HWND,LPARAM),LPARAM lp){for(Wnd* w:{&other,&game})if(!f(w,lp))break;return 1;}
BOOL cc_enum(HWND h,LPARAM lp){if(h->pid==7)*reinterpret_cast<std::pair<HWND,long>*>(lp)={h,1L};return 1;}   // creator.inc: the biggest one of the game
HMODULE GetModuleHandleW(const wchar_t*){return nullptr;}
void* GetProcAddress(HMODULE,const char*){return nullptr;}
int GetModuleHandleExW(DWORD,LPCWSTR,HINSTANCE*){return 1;}
int RegisterClassW(const WNDCLASSW* c){if(refuse)return 0;++classes;ours=new Wnd{};ours->proc=c->lpfnWndProc;return 1;}
void UnregisterClassW(const wchar_t*,HINSTANCE){if(!refuse)--classes;}
HWND CreateWindowExW(DWORD ex,const wchar_t*,const wchar_t*,int,int x,int y,int w,int h,HWND,void*,HINSTANCE,void*){
    ours->ex=ex;ours->pid=7;ours->r={x,y,x+w,y+h};windows.push_back(ours);return ours;}
void DestroyWindow(HWND h){h->live=h->shown=false;}
void SetLayeredWindowAttributes(HWND h,COLORREF,int a,int){h->alpha=a;}
void ShowWindow(HWND h,int how){check(how==SW_HIDE||how==SW_SHOWNOACTIVATE,"it never takes the focus");h->shown=how!=SW_HIDE;++shows;if(h->shown)h->proc(h,WM_PAINT,0,0);}
int PeekMessageW(MSG*,HWND,int,int,int){return 0;}
void DispatchMessageW(MSG*){}
LRESULT DefWindowProcW(HWND,UINT,WPARAM,LPARAM){return 0;}
void MsgWaitForMultipleObjects(int,void*,int,DWORD ms,int){if(ours->shown&&front&&front->pid!=7)++over_other;clock_ms+=ms;if(slice)slice();}
HANDLE CreateThread(void*,int,DWORD(*f)(LPVOID),void*,int,void*){++threads;started=f;return &game;}
int WaitForSingleObject(HANDLE,DWORD){++joined;if(started){auto f=started;started=nullptr;f(nullptr);}return 0;}
void CloseHandle(HANDLE){}
// ---- the mod around it
#define STEP_ASKS_FRONT
''' + (root / 'tests/step_asks.hpp').read_text() + r'''
std::string said;
void logf(const char* f,...){char b[1200];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said+=b;said+="\n";}
template<class F> bool steady_thread(const char*,F&& f){f();return true;}
struct {bool off_note=true;int editor_vk=0x74;uint64_t src_model=1;} g_cfg;
// the checks of the start (plugin.cpp, Stage::Init): which places of the game are as Modmee knows them
struct Site{unsigned rva;};
constexpr Site S_LOCK_ENTER{1},S_OUTFIT_REQUEST{2},S_ENTITY_FROM_ID{3},S_SET_FLOAT_PARAM{4},S_ARCHETYPE_FROM_HASH{5},S_MODEL_REQUEST{6},S_MODEL_REQUEST_LOADED{7},
    S_PED_OUTFIT_LIST{8},S_PED_OUTFIT_ID{9},S_PED_OUTFIT_LOADED{10},S_TASK_PIN{11},S_TASK_UNPIN{12},S_ENTITY_TO_GUID{13},S_HANDLE_TO_ENTITY{14};
bool image_there=true,all_changed=false;int reports=0;
bool find_image(){return image_there;}
bool editor_pool_ok(){return false;}
bool site_ok(const Site&){return !all_changed;}
const char* image_how(){return "the test";}
bool safe_read(uintptr_t,void*,size_t){return false;}
bool lock_jump(const uint8_t*,const Site&,uintptr_t,int){return false;}
namespace vise::game{uint64_t model_hash64(const char* n){return n[0];}}
namespace runs_on{void game(uintptr_t){}}   // the game's version in modmee.log: a line of its own, with a test of its own
uint64_t g_lucia_model=0;std::vector<uint64_t> g_copy_models;bool g_req_ok=false,g_shape_ok=false,g_wear_ok=false,g_spawn_ok=false;
void cc_local_report(){++reports;}
struct CcFake{int vk=0;uint32_t pad=0;double key_until=0,pad_until=0;} g_ccfake;
double g_now=0;bool still=false;    // still: the host says that no time goes by
bool g_leave_found=false,g_pool_ok=false;
int choices=0;bool combo=false;
enum class Stage{Init,WaitModel,Broken};Stage g_stage=Stage::Broken;
uintptr_t g_base=1;
void hh_clear_targets(){}
bool in_load(){return false;}
void choice_tick(){++choices;}
#define STEADY_VITAL(name,...) do{__VA_ARGS__}while(0)
struct CcPadHit{bool toggle=false;};
CcPadHit cc_pad_tick(bool front,bool=false){return {combo&&front};}
''' + cut(creator, 'struct CcKey {', '// as if pressed, and the game counted') + cut(creator, '// one press, then repeats while held\nbool cc_key(', '// During an unresolved story switch') + r'''
CcKey g_story_key;
''' + start + cut(creator, 'bool cc_front()\n{', "// The editor's key in this tick") + note + r'''
void tick(){
    if(!still)g_now+=.05;
    clock_ms+=50;
''' + cut(plugin, '    if (g_stage==Stage::Broken && !g_pool_ok)', '    tk_lap("hotkeys, commands");') + cut(plugin, '    if (g_stage == Stage::Init) {\n        if (!find_image()) {', '        load_shape();\n') + r'''
    }
}
void press(int ticks=2){key_vk=g_cfg.editor_vk;for(int i=0;i<ticks;++i)tick();key_vk=0;tick();}
bool says(const wchar_t* s){return drawn.find(s)!=std::wstring::npos;}
int main(int argc,char** argv){
    const std::string test=argv[1];
    if(test=="front"||test=="reload"||test=="refused"||test=="small"){g_leave_found=true;g_pool_note="leave mismatch";}
    else if(test=="unread")g_pool_note="lookup unreadable";
    else g_pool_note="enter mismatch";
    // 0.42.7: the start's own checks run here, the lines of the tick as they are
    const bool version=test=="version",no_game=test=="nogame"||test=="still";
    if(version||test=="one"){    // every place of the game is another one: another version of it. Or only the first
        g_stage=Stage::Init;all_changed=version;g_pool_note="lookup mismatch";tick();
        check(g_stage==Stage::Broken&&reports==1,"Modmee stays off");
        check(said.find("NOT STARTED: ")!=said.npos,"modmee.log says in one line that Modmee did not start");
        check((said.find("another version")!=said.npos)==version,"and names another version of the game only when nothing fits");
    }
    if(no_game){                 // the program Modmee is loaded into has no game it knows
        g_stage=Stage::Init;g_base=0;image_there=false;still=test=="still";
        press();check(!threads,"while the game starts a press means nothing yet");
        for(int i=0;i<620;++i)tick();
        check(said.find("NOT STARTED yet")!=said.npos,"modmee.log says after half a minute that the game is not found");
    }
    if(test=="fine"){   // it started: the key belongs to the editor, and no note comes
        g_pool_ok=true;g_stage=Stage::WaitModel;press();
        check(choices==3&&!threads,"when Modmee has started the note has nothing to say");
    }else if(test=="off"){
        g_cfg.off_note=false;press();press();
        check(!threads&&said.empty()&&!choices,"off_note=0: the press does nothing, as in 0.42.4");
    }else{
        for(int i=0;i<40;++i)tick();
        check(!threads,"without a press nothing comes");
        front=&other;press();
        check(!threads,"a press meant for another program is not for Modmee");
        front=nullptr;press();
        check(!threads,"nor one with no window in front");
        front=&game;
        if(test=="small")game.r={0,0,640,360};
        if(test=="pad"){combo=true;tick();combo=false;}else press();
        check(threads==1,"the first press says something on the screen");
        press();press();
        check(threads<2,"and only the first one");
        check(!choices,"Modmee itself stays off");
        check(said.find("off_note=0")!=std::string::npos,"modmee.log says that a note came");
#ifdef NOTE
        refuse=test=="refused";
        // the note's own thread: it runs until its time is over, or until the mod is unloaded
        static int slices;slices=0;
        slice=[]{++slices;if(slices==20)front=&other;if(slices==60)front=&game;};
        if(test=="reload")slice=nullptr;
        const auto from=clock_ms;
        if(test=="reload"){offnote::stop();check(clock_ms==from,"unloading does not wait for the note's time");}
        else if(started){auto f=started;started=nullptr;f(nullptr);}
        if(test!="refused"&&test!="reload"){
            check(clock_ms-from>=20000&&clock_ms-from<=30000,"the note goes away by itself");
            check(shows==3&&!over_other,"it hides while another program is in front");
        }
        if(test=="refused")check(!windows.size(),"without a window nothing is shown and nothing fails");
        else if(windows.size()!=1)check(false,"there is one window for the note");
        else{
            check(!windows[0]->live,"the window is gone afterwards");
            const Wnd& w=*windows[0];
            check((w.ex&(WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOPMOST|WS_EX_LAYERED|WS_EX_TOOLWINDOW))==(WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOPMOST|WS_EX_LAYERED|WS_EX_TOOLWINDOW),
                  "it takes no click and no key, and is not taken for a window of the game");
            check(w.r.left>=game.r.left&&w.r.right<=game.r.right&&w.r.top>=game.r.top&&w.r.bottom<=game.r.bottom,"it stays inside the game's window");
            if(test!="reload")check(lowest>0&&lowest<=w.r.bottom-w.r.top,"all of its words fit");
        }
        check(classes==0,"nothing stays registered");
        for(Obj* o:objects)check(!o->live,"every font and brush is given back");
        if(test!="refused"&&test!="reload"){
            check((no_game?says(L"has not found the game")&&says(L"keys do nothing"):says(L"Modmee did not start")&&says(L"stays off"))&&says(L"goes away by itself"),"it says what is the matter");
            check(says(L"1.0.2.1")==(version||no_game)&&says(L"newer Modmee")==(version||no_game),"another version of the game: only where nothing fits, and what helps then");
            check(says(L"lock_leave_front=1")==(test=="front"||test=="small"),"the setting is named only where it helps");
            check(says(L"modmee.ini")==(test=="front"||test=="small"),"and with it the file it belongs into");
            check(says(L"without other mods")==(test=="changed"||test=="pad"||test=="one"),"any other change: which mod it is");
            check(says(L"modmee.log")==(test=="unread"||version||no_game),"unreadable: the log is what we need");
        }
        offnote::stop();offnote::stop();
        check(joined==1,"the thread has ended before the mod goes");
#endif
    }
    printf("%s %s, %d checks\n",wrong?"FAIL":"PASS",test.c_str(),checks);
    return wrong!=0;
}
'''
bad = 0
with TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'note'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-cast-function-type',
                    '-fsanitize=address,undefined', '-fno-sanitize=leak', '-x', 'c++', '-', '-o', exe] + (['-DNOTE'] if have else []), input=code, text=True, check=True)
    for case in ('front', 'small', 'changed', 'unread', 'pad', 'reload', 'refused', 'off', 'fine', 'version', 'one', 'nogame', 'still'):
        bad += subprocess.run([exe, case], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode != 0

# It joins the mod in three places: behind the check that keeps Modmee off, at the unloading, and in the list of its parts.
def says(ok, what):
    global bad
    if not ok:
        bad += 1
        print('FAIL', what)
if have:
    body = '\n'.join(line.split('//')[0] for line in note.splitlines())
    says(plugin.count('offnote::tick();') == 1 and plugin.count('offnote::stop();\n    cc_shutdown();') == 1 and plugin.count('#include "offnote.inc"') == 1, 'called once, ended before the DLL goes')
    says(not any(w in body for w in ('safe_write', 'WriteProcessMemory', 'g_base', 'NativeCall', 'vise::')), 'nothing of the game is touched')
says('not tried in the game yet' not in cut(plugin, 'const char* pool_hint()', 'void pool_found('), 'the advice in modmee.log says what a player found out')
print('FAIL' if bad else 'PASS')
sys.exit(bad != 0)
