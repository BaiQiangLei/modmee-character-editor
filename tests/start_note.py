"""Nobody presses F5 and gets no answer: the loader runs, and the mod itself does not (0.42.7).

This runs the whole production loader (source/src/loader.cpp) over a small Windows, a small VISE and a small core of our own: the
core's file is missing, empty, a folder, blocked, damaged, of another version; the working copy cannot be made; the older version
runs; the game's folder cannot be written; VISE never calls, or stops calling. For each one: what modmee.log says, what the note
over the game says, when it comes and when it goes. A start that is fine shows nothing. How the note looks is not tested here.
Run python3 tests/start_note.py [another tree]. On 0.42.6 every case but the fine ones fails: one bare line in the log, no note.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

here = Path(__file__).resolve().parents[1]
src = (Path(sys.argv[1]) if len(sys.argv) > 1 else here) / 'source/src'
new = (src / 'start_note.inc').exists()

def cut(text, first, after):
    i = text.index(first)
    return text[i:text.index(after, i)]

def swap(text, *pairs):
    for a, b in pairs:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    return text

# the window, its drawing and VISE: the small ones of tests/off_note.py and tests/vise_note.py
note = (here / 'tests/vise_note.py').read_text()
windows = swap(cut((here / 'tests/off_note.py').read_text(), '#include <algorithm>', '// ---- the mod around it'),
    ('DWORD (*started)(LPVOID)=nullptr;', 'DWORD (*started)(LPVOID)=nullptr;void* handed=nullptr;'),
    ('HMODULE GetModuleHandleW(const wchar_t*){return nullptr;}', 'bool older=false;HMODULE GetModuleHandleW(const wchar_t* n){return !wcscmp(n,L"vise_core.dll")||(older&&!wcscmp(n,L"lucia_mandy.asi"))?&game:nullptr;}'),
    ('int GetModuleHandleExW(DWORD,LPCWSTR,HINSTANCE*){return 1;}',
     'int held=0;int GetModuleHandleExW(DWORD how,LPCWSTR,HINSTANCE* m){*m=&held;held+=!(how&GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT);return 1;}'),
    ('void* GetProcAddress(HMODULE,const char*){return nullptr;}', 'void* GetProcAddress(HMODULE m,const char* n);'),
    ('HANDLE CreateThread(void*,int,DWORD(*f)(LPVOID),void*,int,void*){++threads;started=f;return &game;}',
     'HANDLE CreateThread(void*,int,DWORD(*f)(LPVOID),void* p,int,void*){check(held==1,"the thread holds the file its code is in");++threads;started=f;handed=p;return &game;}'),
    ('++over_other;clock_ms+=ms;', '++over_other;if(ours->shown)visible+=ms;clock_ms+=ms;'),
    ('int GetAsyncKeyState(int vk){return vk==key_vk?0x8000:0;}',
     'using SHORT=short;int visible=0,asked_for=0,latch=0;unsigned long long asked_first=0,asked_last=0;SHORT GetAsyncKeyState(int vk){asked_for=vk;asked_last=clock_ms;if(!asked_first)asked_first=clock_ms;SHORT s=vk==key_vk?SHORT(0x8000):0;if(vk==latch){s=SHORT(s|1);latch=0;}return s;}'))
files = swap(cut(note, "windows += r'''", "'''\nvise = r'''")[len("windows += r'''"):],
    ('FILE* _wfopen(const wchar_t* p,const wchar_t* how){return',
     'bool locked=false;FILE* _wfopen(const wchar_t* p,const wchar_t* how){if(locked&&wcsstr(p,L"/plugins/")&&how[0]!=L\'r\')return nullptr;return'),
    ('int CompareFileTime(const FILETIME*,const FILETIME*){return 0;}', 'int CompareFileTime(const FILETIME* a,const FILETIME* b){return a->a==b->a?0:1;}'),
    ('wchar_t* _wgetenv(const wchar_t*){return nullptr;}', 'wchar_t* _wgetenv(const wchar_t* n);'),
    ('HANDLE CreateFileW(const wchar_t*,int,int,void*,int,int,void*){return nullptr;}\nint GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION*){return 0;}\n'
     'int CopyFileW(const wchar_t*,const wchar_t*,int){return 0;}\nHMODULE LoadLibraryW(const wchar_t*){return nullptr;}\nvoid FreeLibrary(HMODULE){--held;}\nvoid DeleteFileW(const wchar_t*){}\n'
     'int MoveFileExW(const wchar_t*,const wchar_t*,int){return 0;}\nint GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA*){return 0;}\n', r'''
// ---- the core's file: what Windows says about it, and what becomes of it
struct Core{int absent=0,opening=0,copying=0,loading=0;DWORD size=9000000,attributes=0;bool whole=true,two_dates=false;}disk;
int inside=0,loads=0,inits=0,ends=0,core_ticks=0,copies=0;std::wstring loaded_from;std::vector<std::wstring> deleted;Obj core_module;bool stays=false;
HANDLE CreateFileW(const wchar_t* p,int,int,void*,int,int,void*){if(int e=disk.absent?disk.absent:disk.opening){last_error=e;return nullptr;}return &disk;}
int GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION* i){*i={};i->nFileSizeLow=disk.size;i->ftLastWriteTime.a=disk.two_dates?6:5;return 1;}
int CopyFileW(const wchar_t*,const wchar_t* to,int){check(wcsstr(to,L"live_")!=nullptr,"the copy has a name of its own");if(disk.copying){last_error=disk.copying;return 0;}++copies;return 1;}
HMODULE LoadLibraryW(const wchar_t* p){loaded_from=p;++loads;if(disk.loading){last_error=disk.loading;return nullptr;}return &core_module;}
void FreeLibrary(HMODULE m){if(m!=&core_module)--held;}
void DeleteFileW(const wchar_t* p){deleted.push_back(p);}
int MoveFileExW(const wchar_t* a,const wchar_t* b,int){if(stays)return 0;std::error_code ec;std::filesystem::rename(std::filesystem::path(a),std::filesystem::path(b),ec);return !ec;}
int GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA* f){if(disk.absent){last_error=disk.absent;return 0;}*f={};f->dwFileAttributes=disk.attributes;f->nFileSizeLow=disk.size;f->ftLastWriteTime.a=5;return 1;}
'''))
vise = cut(note, "vise = r'''", "'''\nmain = r'''")[len("vise = r'''"):]
main = r'''
#include "windows.h"
#include <fstream>
#include <functional>
#include <sstream>
#include "loader.cpp"
#ifdef HAS_KEY
#include "key.inc"
FILE* g_log=nullptr;struct{std::filesystem::path at;void opened(const std::filesystem::path& p){at=p;}}g_log_limit;
void open_core_log(){
#include "core_log.inc"
}
#endif
Path place;
extern "C" int c_init(const vise_host_api_v1*,const wchar_t*){++inits;return 0;}
extern "C" void c_tick(double){++core_ticks;}
extern "C" void c_end(){++ends;}
void* GetProcAddress(HMODULE m,const char* n){
    if(m!=&core_module)return nullptr;
    const std::string_view s(n);
    return s=="core_init"?(void*)&c_init:s=="core_tick"&&disk.whole?(void*)&c_tick:s=="core_shutdown"?(void*)&c_end:nullptr;
}
wchar_t* _wgetenv(const wchar_t* n){static std::wstring at;std::filesystem::create_directories(static_cast<const std::filesystem::path&>(place)/"temp");at=std::wstring(place.c_str())+L"/temp";return wcscmp(n,L"TEMP")?nullptr:at.data();}
vise_tick_fn tick=nullptr;
vise_host_api_v1 host(){
    vise_host_api_v1 a{};a.size=88;a.abi_major=1;a.abi_minor=10;
    a.query_capability=[](void*,vise_str_view_t n,int32_t* v){const std::string_view s(n.data,n.len);*v=s=="natives"||s=="script_tick";return VISE_OK;};
    a.register_tick=[](void*,vise_tick_fn f,void*,vise_handle_t* h){tick=f;*h={1,1};return VISE_OK;};
    a.unregister_tick=[](void*,vise_handle_t){tick=nullptr;return VISE_OK;};
    a.invoke_native=[](void*,uint64_t,vise_native_ctx_v1*){return VISE_OK;};
    return a;
}
std::string read(const char* f){std::stringstream s;s<<std::ifstream(static_cast<const std::filesystem::path&>(place)/f).rdbuf();return s.str();}
std::string flat(std::string s){for(char& c:s)if(c=='\n')c=' ';return s;}
bool says(const wchar_t* s){return drawn.find(s)!=std::wstring::npos;}
int count(const std::string& t,const char* s){int n=0;for(size_t i=t.find(s);i!=std::string::npos;i=t.find(s,i+1))++n;return n;}
unsigned long long from=0;
std::vector<std::pair<int,int>> seen;   // the note stood there from, to
struct Run{int until=60000;bool calls=true;std::function<void(int)> at;std::vector<int> presses;int key=0x74;}run_;
vise_host_api_v1 api=host();
bool gone=false;
void step(){   // called whenever the note's thread waits: the game goes on meanwhile
    const int t=int(clock_ms-from);
    if(gone)return;
    front=&game;key_vk=0;
    for(const int p:run_.presses)if(t>=p&&t<p+100)key_vk=run_.key;
    if(run_.at)run_.at(t);
    if(run_.calls&&tick)tick(nullptr,0.05);
    const bool there=ours&&ours->live&&ours->shown;
    if(there&&(seen.empty()||seen.back().second))seen.push_back({t,0});
    if(!there&&!seen.empty()&&!seen.back().second)seen.back().second=t;
    if(t>=run_.until){gone=true;vise_plugin_shutdown(&api);}
}
bool shown_at(int a,int b){for(auto& s:seen)if(s.first>=a&&s.first<=b)return true;return false;}
std::string wide(const std::string& t,bool two){if(!two)return t;std::string w="\xFF\xFE";for(char c:t)w+=c,w+='\0';return w;}
int main(int argc,char** argv){
    const std::string test=argv[1];
    place=std::filesystem::path(argv[2]);
    const std::filesystem::path plugins=static_cast<const std::filesystem::path&>(place)/"plugins";
    std::filesystem::create_directories(plugins);
    std::ofstream(static_cast<const std::filesystem::path&>(place)/"vise-bundle.json")<<"{\"schema\":\"x\",\"version\":\"0.9.9\"}";
#ifdef HAS_KEY
    if(test=="keys"){
        for(const char* v:{"F5","f7","F1","F4","F24","F25","F0","F05","F007","F0007","F00007","F","Insert","ins","HOME","end","pause","Scroll Lock","scroll_lock","scroll-lock","SCROLL","-F7","- F7"," -122","122",
                           "0x7A","0X7a","0x7","0x","0x74","0x73","115","13","0x1B","27","0xFE","0xFF","255","254","6","7","0x007A","0x0007A","65","0x41","90","91","92","93","0xBD","192","+122","12a","F7 ; mine","F7#","#",
                           "none","off","Escape","96","105","106","160","165","166","","   ","F 7","F-7","one of the keys that I like best","122 "}){
          for(const bool two:{false,true}){   // two: saved as "Unicode", two bytes a letter
            {std::ofstream f(plugins/"modmee.ini",std::ios::binary);f<<wide(std::string("[keys]\r\n# editor_key=F9\r\neditor_key=")+v+"\r\n",two);}
            g_dir=std::filesystem::path(plugins);g_base=L"modmee";
            int want=0x74;std::string name;const std::string t=trim(v);
            if(t.empty()||!editor_key_parse(t,want,name))want=0x74;
            const int got=start_note::editor_key();
            char say[160];snprintf(say,sizeof say,"editor_key=%s%s: the core has %02x, the loader %02x",v,two?" (in a Unicode file)":"",want,got);
            check(want==got,say);
          }
        }
        printf("%s %s, %d checks\n",wrong?"FAIL":"PASS",test.c_str(),checks);
        return wrong!=0;
    }
#endif
    if(test.rfind("hook_",0)==0){   // ScriptHook VI starts it, not VISE
        static int off;off=test=="hook_off";
        modmee::scripts::Host h{};h.size=160;h.major=1;h.minor=test=="hook_old"||test=="hook_both"?4:5;
        h.blocked=[]{return off;};h.tick=[](void*,void(*)(void*),void*){return 0;};h.remove=[](void*){};h.init=[](uint64_t){};h.push=[](uint64_t){};h.call=[]()->uint64_t*{return nullptr;};h.exists=[](uint64_t){return 1;};
        const int got=shvi_plugin_load(&h);
        slice=[]{front=&game;};
        const auto f=started;void* const given=handed;started=nullptr;
        if(test=="hook_runs"){check(got==0&&f,"a ScriptHook VI that is fine starts it");shvi_plugin_unload();f(given);check(windows.empty()&&!held,"and nothing is shown");}
        else{
            check(got==-5&&f,"Modmee stays off, and a note is on its way");
            const std::string log=read("plugins/modmee.log");
            check(log.find("NOT STARTED: ScriptHook VI")!=std::string::npos&&log.find("needed: 1.5")!=std::string::npos,"modmee.log says why");
            vise_plugin_info_v1 info{};
            if(test=="hook_both"){held=0;check(vise_plugin_init(&api,&info)==VISE_OK,"VISE starts it after that");held=1;}
            if(f)f(given);
            check(says(L"so Modmee stays off and its keys do nothing")==(test!="hook_both"),"the note says it, but not when VISE has started Modmee meanwhile");
            if(test=="hook_old")check(says(L"Installed: plugin interface 1.4")&&says(L"Needed: plugin interface 1.5"),"what is installed and what is needed");
            if(test=="hook_off")check(says(L"scripts switched off")&&says(L"offline"),"what helps");
        }
        printf("%s %s, %d checks\n",wrong?"FAIL":"PASS",test.c_str(),checks);
        return wrong!=0;
    }
    std::string ini;
    bool file=true;                 // it is one of Modmee's own files: the note comes by itself
    std::vector<const wchar_t*> says_so;std::vector<const char*> log_so;
    const auto is=[&](const char* n){return test==n;};
    if(is("missing")||is("quiet")||is("away"))disk.absent=2,says_so={L"modmee_core\\modmee_core.dll",L"is missing",L"virus scanner",L"F5 does nothing"},log_so={"NOT STARTED: Its main file is missing: modmee_core\\modmee_core.dll","run Modmee's setup again"};
    if(is("empty"))disk.size=0,says_so={L"has 0 bytes",L"Make room"},log_so={"NOT STARTED: Its main file is empty"};
    if(is("folder"))disk.attributes=FILE_ATTRIBUTE_DIRECTORY,says_so={L"is a folder and not a file"},log_so={"NOT STARTED: modmee_core\\modmee_core.dll in the plugins folder is a folder"};
    if(is("no_right"))disk.opening=5,says_so={L"cannot be read",L"does not let the game use it",L"C:\\Games",L"(Error 5)"},log_so={"core not readable yet (error 5)","(Error 5)"};
    if(is("held"))disk.opening=32,says_so={L"Another program holds it",L"every half minute"},log_so={"(Error 32)"};
    if(is("full_off"))disk.copying=112,ini="start_in_place=0\n",says_so={L"working copy",L"The drive is full",L"Make some room"},log_so={"could not copy the core (error 112)","The drive is full"};
    if(is("scanner_copy"))disk.copying=225,says_so={L"Your virus scanner blocks it",L"leave your scanner on",L"issue 116"},log_so={"Your virus scanner blocks it"};
    if(is("damaged"))disk.loading=193,says_so={L"Windows did not load",L"damaged or not whole",L"setup again"},log_so={"could not load the core (error 193)","damaged or not whole"};
    if(is("part"))disk.loading=126,says_so={L"A part of Windows",L"On Linux, use a newer Proton or Wine"},log_so={"(Error 126)"};
    if(is("rule"))disk.loading=4551,says_so={L"Smart App Control"},log_so={"(Error 4551)"};
    if(is("strange"))disk.loading=998,says_so={L"Windows refuses it. (Error 998)",L"send us modmee.log"},log_so={"(Error 998)"};
    if(is("mixed"))disk.whole=false,says_so={L"modmee.asi and modmee_core\\modmee_core.dll are not of the same version"},log_so={"the core lacks its entry points","not of the same version"};
    if(is("older")||is("older_stays")){older=true;stays=is("older_stays");std::ofstream(plugins/"lucia_mandy.asi")<<"x";
        if(stays)says_so={L"older version of this mod is running",L"delete lucia_mandy.asi"};else says_so={L"older version of this mod is running",L"switched off now"};log_so={"NOT STARTED: The older version of this mod is running"};}
    if(is("in_place"))disk.copying=5,says_so={L"it cannot save anything",L"F5 works",L"are gone when the game closes"},log_so={"NOTHING IS SAVED: It cannot write into the plugins folder"};
    if(is("full"))disk.copying=112,says_so={L"it cannot save anything",L"The drive is full",L"Make some room"},log_so={"NOTHING IS SAVED"};
    if(is("quiet"))ini="start_note = 0\n",says_so={};
    if(is("locked"))locked=true,disk.copying=5,says_so={L"it cannot save anything",L"(modmee.log is in %TEMP% this time.)"};
    if(!ini.empty()||is("other_key"))std::ofstream(plugins/"modmee.ini")<<"# start_note=0\neditor_key = "<<(is("other_key")?"F7":"")<<"\n"<<ini;

    // ---- the ones that are not about a file
    if(is("never")){file=false;run_.calls=false;run_.presses={3000,15000,60000};run_.until=90000;says_so={L"is waiting for its turn",L"has not called it yet",L"still loading",L"press F4"};log_so={"the editor's key was pressed while Modmee is off: VISE has loaded Modmee and has not called it yet"};}
    if(is("stopped")||is("other_key")){file=false;run_.key=is("other_key")?0x76:0x74;run_.at=[](int t){run_.calls=t<20000;};run_.presses={5000,24000,33000,63000};run_.until=100000;
        says_so={L"gets no turn any more",L"VISE has stopped calling Modmee",L"Is the game paused",L"start the game again",L"vise.log"};log_so={"the editor's key was pressed while Modmee is off: VISE has stopped calling Modmee"};}
    if(is("pause")){file=false;run_.at=[](int t){run_.calls=t<20000||t>=40000;};run_.presses={35000,50000};says_so={L"Is the game paused"};}
    if(is("quick")){file=false;run_.at=[](int t){run_.calls=t<20000;if(t>=33000&&t<33050)latch=0x74;};says_so={L"gets no turn any more"};}   // down and up again between two looks
    if(is("wrong_key")){file=false;run_.key=0x76;run_.at=[](int t){run_.calls=t<20000;};run_.presses={33000};}
    if(is("elsewhere")){file=false;run_.at=[](int t){run_.calls=t<20000;if(t>25000)front=&other;};run_.presses={33000};}
    if(is("fine")){run_.presses={2000,8000,20000,40000};}
    if(is("two_dates")){disk.two_dates=true;}
    if(is("late")||is("away"))run_.at=[&](int t){if(t>=(is("late")?1500:15000))disk.absent=0;};
    if(is("late"))disk.absent=2;
    if(is("removed"))run_.at=[](int t){if(t==20000)disk.absent=3;},says_so={L"is missing"},log_so={"core file removed - unloading","NOT STARTED: Its main file is missing"};
    if(!says_so.empty()&&file&&!is("away")&&!is("removed"))run_.presses={52000},run_.until=100000;

    vise_plugin_info_v1 info{};
    const bool starts=vise_plugin_init(&api,&info)==VISE_OK;
    check(starts,"VISE starts the loader");
    slice=step;from=clock_ms;
    if(started){auto f=started;started=nullptr;f(handed);check(left_file==1&&!held,"the thread ends with the loader and lets go of the file");}
    else while(!gone){clock_ms+=50;step();}
    check(!over_other,"never over another program");
    const std::string log=read("plugins/modmee.log"),temp=read("temp/modmee.log");
    const bool runs=is("fine")||is("late")||is("away")||is("two_dates")||is("in_place")||is("full")||is("locked")||is("removed")||!file&&!is("never");
    check(runs?inits==1&&core_ticks>100&&ends==1:!inits,runs?"the core runs, once, and ends with the loader":"the core does not run");
    if(is("in_place")||is("full")||is("locked")){
        check(loaded_from.find(L"modmee_core/modmee_core.dll")!=std::wstring::npos||loaded_from.find(L"live_")==std::wstring::npos,"it runs from its own file");
        check(!copies&&deleted.empty()&&loads==1,"and that file is never deleted");
    }
    if(is("scanner_copy"))check(!loads,"a scanner that refuses the copy is not walked around");
    for(const wchar_t* s:says_so){std::string n;for(const wchar_t* c=s;*c;++c)n+=char(*c);check(says(s),("the note says: "+n).c_str());}
    for(const char* s:log_so)check(log.find(s)!=std::string::npos,(std::string("modmee.log says: ")+s).c_str());
    for(const char* s:{"NOT STARTED","NOTHING IS SAVED"})check(count(log,s)<=1,"the plain words are written once, not for every try");
    if(is("fine")||is("late")||is("two_dates")){
        check(drawn.empty()&&windows.empty(),"nothing is shown");
        check(log.find("NOT STARTED")==std::string::npos&&log.find("a note on the screen")==std::string::npos&&log.find("NOTHING")==std::string::npos,"and the log has no word about it");
    }
    if(is("two_dates"))check(log.find("another one when it is open")!=std::string::npos,"two answers about the date for ever: it starts all the same, and the log says so");
    if(is("quiet"))check(!threads&&drawn.empty()&&log.find("NOT STARTED: Its main file is missing")!=std::string::npos,"start_note=0: only the log, no thread, no key is read");
    if(file&&!says_so.empty()){
        check(seen.size()>=1&&(is("removed")||shown_at(5000,14000)),"the note comes by itself, once the game's window has been in front for five seconds");
        if(!is("away")&&!is("removed")&&!is("in_place")&&!is("full")&&!is("locked"))check(seen.size()==2&&shown_at(52000,52300),"and again whenever the key is pressed, at once");
        if(is("in_place")||is("full")||is("locked"))check(seen.size()==1,"F5 itself opens the editor then: no second note");
        if(is("away"))check(seen.size()==1&&seen[0].second>=15000&&seen[0].second<=20000&&says(L"is missing"),"it goes as soon as the core is there after all");
    }
    if(is("never"))check(seen.size()==2&&shown_at(15000,15300)&&shown_at(60000,60300),"nothing in the first ten seconds; then every press is answered");
    if(is("stopped")||is("other_key"))check(seen.size()==2&&shown_at(33000,33300)&&shown_at(63000,63300)&&asked_for==run_.key,"the key is the one in modmee.ini; while VISE calls it is left to the core, ten seconds later every press is answered");
    if(is("pause"))check(seen.size()==1&&shown_at(35000,35300)&&seen[0].second>=40000&&seen[0].second<=40300,"the game goes on: the note goes, and F5 is the editor's again");
    // the core sees by Windows' mark "it was pressed" that F5 went down and up in a slow picture, and whoever asks for the key takes that mark away
    if(is("fine")||is("late")||is("two_dates")||is("in_place")||is("full")||is("locked"))check(!asked_for,"the mod runs: the loader leaves its key alone");
    if(is("stopped")||is("other_key")||is("pause")||is("quick"))check(asked_first-from>=29900,"and as long as VISE calls it does too");
    if(is("pause"))check(asked_last-from<=40200,"and again once VISE calls again");
#ifdef HAS_KEY
    if(is("fine"))check(start_note::now_why(start_note::g_turn.load()-1)==start_note::RUNS&&start_note::now_why(start_note::g_turn.load()+start_note::NO_TURN_MS)==start_note::NO_TURN,"a call of VISE in the same moment is no standstill");
#endif
    if(is("quick"))check(seen.size()==1&&shown_at(33000,33300),"a press that is over between two looks counts too");
    if(is("wrong_key")||is("elsewhere"))check(seen.empty(),"another key, or another program in front: nothing");
    if(is("locked"))check(log.empty()&&temp.find("could not be written in")!=std::string::npos&&temp.find("---- loader")!=std::string::npos&&temp.find("NOTHING IS SAVED")!=std::string::npos,"modmee.log cannot be written: it stands in the folder for temporary files");
    else check(temp.empty(),"and otherwise nothing is written there");
#ifdef HAS_KEY
    if(is("locked")){
        open_core_log();
        check(g_log&&std::filesystem::equivalent(g_log_limit.at,static_cast<const std::filesystem::path&>(place)/"temp/modmee.log"),"the core writes its lines into the same file, and that file is what log_limit looks after");
        if(g_log)fclose(g_log);
        check(read("temp/modmee.log").find(temp)==0,"after the loader's lines");
    }
#endif
    printf("%s %s, %d checks\n",wrong?"FAIL":"PASS",test.c_str(),checks);
    return wrong!=0;
}
'''
cases = ('fine', 'late', 'two_dates', 'missing', 'away', 'removed', 'quiet', 'empty', 'folder', 'no_right', 'held', 'full_off', 'full', 'in_place', 'locked', 'scanner_copy', 'damaged', 'part', 'rule', 'strange',
         'mixed', 'older', 'older_stays', 'never', 'stopped', 'other_key', 'pause', 'quick', 'wrong_key', 'elsewhere', 'hook_old', 'hook_off', 'hook_both', 'hook_runs') + (('keys',) if new else ())
bad = 0
with TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / 'windows.h').write_text('#pragma once\n' + windows + files)
    (work / 'vise.hpp').write_text(vise)
    (work / 'loader.cpp').write_text((src / 'loader.cpp').read_text().replace('std::filesystem::path', 'Path'))
    if new:
        plugin = (src / 'plugin.cpp').read_text()
        (work / 'core_log.inc').write_text(cut(plugin, '    if (!g_log) {  // 0.42.7', '\n    }\n').replace('MM_NAME', '"modmee"').replace('MM_BASE', 'L"modmee"').replace('CORE_VERSION', '"x"') + '\n    }\n')
        (work / 'key.inc').write_text(cut(plugin, 'std::string trim(', '\n}\n') + '\n}\n' + cut(plugin, 'bool editor_key_parse(', 'const char* DEFAULT_INI'))
    (work / 'main.cpp').write_text(main)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused', '-Wno-macro-redefined', '-Wno-format', '-Wno-cast-function-type', '-Wno-logical-op-parentheses',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', *(['-DHAS_KEY'] if new else []), '-I', work, '-I', src, work / 'main.cpp', '-o', work / 'note'], check=True)
    for case in cases:
        (work / case).mkdir()
        bad += subprocess.run([work / 'note', case, work / case], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode != 0
# modmee.asi is made of loader.cpp and what it includes of ours. The C runtime's getenv would bring SetEnvironmentVariableW into the
# program (seen in the first build of 0.42.7), and virus scanners judge a small program by the functions it asks Windows for.
def parts(name, found):
    if name not in found and (src / name).is_file():
        found.add(name)
        for inner in re.findall(r'^#include "([^"]+)"', (src / name).read_text(), re.M):
            parts(inner, found)
    return found
runtime = sorted(f for f in parts('loader.cpp', set()) if re.search(r'\b\w*(getenv|putenv|dupenv)\w*\s*\(', (src / f).read_text()))
print(f"FAIL modmee.asi reads the environment through the C runtime: {', '.join(runtime)}" if runtime else 'PASS modmee.asi asks Windows itself for the environment')
bad += bool(runtime)
# The loader reads these two lines itself, and a modmee.ini of 0.42.6 has neither. No line is 1 there: the cases missing, other_key,
# in_place and full above have none. F5 and new files show the default of plugin.cpp, so one of the two never changes alone.
alone = [k for k in ('start_note', 'start_in_place') if new and not re.search(rf'^ +bool {k} = true;', plugin, re.M)]
print(f"FAIL {' and '.join(alone)}: off in plugin.cpp, and still on for every modmee.ini without the line. Change start_note.inc (watch, in_place), too"
      if alone else 'PASS without its line in modmee.ini a switch of the start is what plugin.cpp says')
bad += bool(alone)
print('PASS a start that stops: the player sees why' if not bad else f'FAIL {bad} of {len(cases) + 2} cases')
sys.exit(bad != 0)
