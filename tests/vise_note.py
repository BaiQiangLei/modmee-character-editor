"""VISE is too old for Modmee, too new, or lacks something: Modmee then stays off, and up to 0.42.5 only modmee.log said why.

This runs the whole production loader (source/src/loader.cpp) with the production note window over a small Windows and a small
VISE of our own: a note over the game names the VISE that is installed and the one that is needed. It comes by itself, once per
start, when the game's window has been in front for a while, never over another program or the small window of a start program,
and goes by itself. The thread that shows it holds the loader's file, since VISE may let go of a plugin that did not start. With
vise_note=0 in modmee.ini, and with a VISE that is fine, nothing is shown. How it looks over the game is not tested here.
Run python3 tests/vise_note.py [another tree].
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

here = Path(__file__).resolve().parents[1]
src = (Path(sys.argv[1]) if len(sys.argv) > 1 else here) / 'source/src'

def cut(text, first, after):
    i = text.index(first)
    return text[i:text.index(after, i)]

def swap(text, *pairs):
    for a, b in pairs:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    return text

# the window and its drawing: the small Windows of tests/off_note.py
windows = swap(cut((here / 'tests/off_note.py').read_text(), '#include <algorithm>', '// ---- the mod around it'),
    ('DWORD (*started)(LPVOID)=nullptr;', 'DWORD (*started)(LPVOID)=nullptr;void* handed=nullptr;'),
    ('HMODULE GetModuleHandleW(const wchar_t*){return nullptr;}', 'HMODULE GetModuleHandleW(const wchar_t* n){return !wcscmp(n,L"vise_core.dll")?&game:nullptr;}'),
    ('int GetModuleHandleExW(DWORD,LPCWSTR,HINSTANCE*){return 1;}',
     'int held=0;int GetModuleHandleExW(DWORD how,LPCWSTR,HINSTANCE* m){*m=&held;held+=!(how&GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT);return 1;}'),
    ('HANDLE CreateThread(void*,int,DWORD(*f)(LPVOID),void*,int,void*){++threads;started=f;return &game;}',
     'HANDLE CreateThread(void*,int,DWORD(*f)(LPVOID),void* p,int,void*){check(held==1,"the thread holds the file its code is in");++threads;started=f;handed=p;return &game;}'),
    ('++over_other;clock_ms+=ms;', '++over_other;if(ours->shown)visible+=ms;clock_ms+=ms;'),
    ('int GetAsyncKeyState(int vk){return vk==key_vk?0x8000:0;}', 'int visible=0;using SHORT=short;SHORT GetAsyncKeyState(int){check(false,"no key is read for it");return 0;}'))
windows += r'''
#include <filesystem>
#include <strings.h>
#define __declspec(x)
#define WIN32_LEAN_AND_MEAN
constexpr int MAX_PATH=260,ERROR_SUCCESS=0,ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ALREADY_EXISTS=183,ERROR_SHARING_VIOLATION=32,ERROR_DLL_INIT_FAILED=1114,FILE_ATTRIBUTE_DIRECTORY=16,GENERIC_READ=1,FILE_SHARE_READ=1,
    OPEN_EXISTING=3,FILE_ATTRIBUTE_NORMAL=128,GetFileExInfoStandard=0,MOVEFILE_REPLACE_EXISTING=1;
struct Path:std::filesystem::path{   // as on Windows: wide letters come out of it
    using std::filesystem::path::path;
    mutable std::wstring wide;
    Path()=default;
    Path(const std::filesystem::path& p):std::filesystem::path(p){}
    const wchar_t* c_str()const{wide=wstring();return wide.c_str();}
    Path parent_path()const{return std::filesystem::path::parent_path();}
    Path filename()const{return std::filesystem::path::filename();}
    Path stem()const{return std::filesystem::path::stem();}
};
Path operator/(const Path& a,const std::wstring& b){std::filesystem::path p=a;p/=b;return p;}
extern Path place;
struct FILETIME{DWORD a=0,b=0;};
struct SYSTEMTIME{int wHour,wMinute,wSecond,wMilliseconds,wYear,wMonth,wDay;};
struct BY_HANDLE_FILE_INFORMATION{FILETIME ftLastWriteTime;DWORD nFileSizeHigh,nFileSizeLow;};
struct WIN32_FILE_ATTRIBUTE_DATA{DWORD dwFileAttributes;FILETIME ftLastWriteTime;DWORD nFileSizeHigh,nFileSizeLow;};
const HANDLE INVALID_HANDLE_VALUE=nullptr;
int last_error=0;std::vector<std::wstring> names;
int GetLastError(){return last_error;}
int CompareFileTime(const FILETIME*,const FILETIME*){return 0;}
wchar_t* _wgetenv(const wchar_t*){return nullptr;}
DWORD GetEnvironmentVariableW(const wchar_t* n,wchar_t* b,DWORD most){const wchar_t* v=_wgetenv(n);const size_t k=v?wcslen(v):0;if(k&&k<most)wcscpy(b,v);return DWORD(k<most?k:k+1);}
FILE* _wfopen(const wchar_t* p,const wchar_t* how){return fopen(std::filesystem::path(p).c_str(),std::filesystem::path(how).c_str());}
int _wcsicmp(const wchar_t* a,const wchar_t* b){return wcscasecmp(a,b);}
void GetLocalTime(SYSTEMTIME* t){*t={};}
// (last_start.inc: tests/last_start.py has the real answers)
constexpr int FILE_APPEND_DATA=4,FILE_SHARE_WRITE=2,FILE_SHARE_DELETE=4,DLL_PROCESS_DETACH=0;
int FileTimeToLocalFileTime(const FILETIME*,FILETIME*){return 0;}
int FileTimeToSystemTime(const FILETIME*,SYSTEMTIME*){return 0;}
void GetSystemTimeAsFileTime(FILETIME* t){*t={};}
int WriteFile(HANDLE,const void*,DWORD,DWORD*,void*){return 0;}
DWORD GetModuleFileNameW(HMODULE m,wchar_t* p,int n){return DWORD(swprintf(p,n,m==&game?L"%ls/vise_core.dll":L"%ls/plugins/modmee.asi",place.c_str()));}
HANDLE CreateFileW(const wchar_t*,int,int,void*,int,int,void*){return nullptr;}
int GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION*){return 0;}
int CopyFileW(const wchar_t*,const wchar_t*,int){return 0;}
HMODULE LoadLibraryW(const wchar_t*){return nullptr;}
void FreeLibrary(HMODULE){--held;}
void DeleteFileW(const wchar_t*){}
int MoveFileExW(const wchar_t*,const wchar_t*,int){return 0;}
int GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA*){return 0;}
HANDLE CreateMutexW(void*,int,const wchar_t* n){last_error=0;for(const auto& k:names)if(k==n)last_error=ERROR_ALREADY_EXISTS;names.push_back(n);return &game;}
void Sleep(DWORD ms){clock_ms+=ms;if(slice)slice();}
int left_file=0;void FreeLibraryAndExitThread(HMODULE m,DWORD){check(m==&held,"it gives back what it held");++left_file;--held;}
'''
vise = r'''
#pragma once
#include <cstddef>
#include <cstdint>
#include <string_view>
#define VISE_CALL
#define VISE_ABI_MAJOR 1
#define VISE_ABI_MINOR 1
#define VISE_NATIVE_MAX_ARGS 32u
#define VISE_PLUGIN_ENTRY extern "C" vise_status_t vise_plugin_init
#define VISE_PLUGIN_SHUTDOWN extern "C" void vise_plugin_shutdown
enum vise_status_t{VISE_OK,VISE_ERR_INVALID_ARG,VISE_ERR_ABI_MISMATCH,VISE_ERR_NOT_SUPPORTED,VISE_ERR_ALREADY_REGISTERED,VISE_ERR_OUT_OF_MEMORY,VISE_ERR_NOT_FOUND,VISE_ERR_UNAVAILABLE};
enum vise_log_level_t{VISE_LOG_INFO,VISE_LOG_WARN};
struct vise_str_view_t{const char* data;size_t len;};
struct vise_handle_t{uint64_t id,kind;};
using vise_tick_fn=void(*)(void*,double);
struct vise_native_ctx_v1{uint32_t size,arg_count,return_count,flags;uint64_t args[32],returns[4];};
struct vise_plugin_info_v1{uint16_t abi_major,abi_minor;};
struct vise_host_api_v1{   // what ABI 1.1 has: 88 bytes
    uint32_t size;uint16_t abi_major,abi_minor;void* ctx;
    void(*log)(void*,vise_log_level_t,vise_str_view_t);
    vise_status_t(*register_tick)(void*,vise_tick_fn,void*,vise_handle_t*);
    vise_status_t(*unregister_tick)(void*,vise_handle_t);
    vise_status_t(*query_capability)(void*,vise_str_view_t,int32_t*);
    void *register_ui,*unregister_ui;
    vise_status_t(*invoke_native)(void*,uint64_t,vise_native_ctx_v1*);
    void *invoke_interface,*resolve_native_name;
};
namespace vise{
struct Host{
    const vise_host_api_v1* api;
    explicit Host(const vise_host_api_v1* a):api(a){}
    bool has_capability(std::string_view n)const{int32_t v=0;return api->query_capability(api->ctx,{n.data(),n.size()},&v)==VISE_OK&&v;}
    bool has_natives()const{return has_capability("natives");}
    void log(vise_log_level_t l,std::string_view s)const{if(api->log)api->log(api->ctx,l,{s.data(),s.size()});}
    vise_status_t register_tick(vise_tick_fn f,void* u,vise_handle_t* h)const{return api->register_tick(api->ctx,f,u,h);}
    vise_status_t unregister_tick(vise_handle_t h)const{return api->unregister_tick(api->ctx,h);}
};
inline vise_status_t fill_info(vise_plugin_info_v1* i,std::string_view,std::string_view,std::string_view){return i?VISE_OK:VISE_ERR_INVALID_ARG;}
}
'''
main = r'''
#include "windows.h"
#include <fstream>
#include <sstream>
#include "loader.cpp"
Path place;
bool natives=true,script=true,books=true;
vise_host_api_v1 host(int major,int minor){
    vise_host_api_v1 a{};a.size=88;a.abi_major=uint16_t(major);a.abi_minor=uint16_t(minor);
    a.query_capability=[](void*,vise_str_view_t n,int32_t* v){const std::string_view s(n.data,n.len);*v=(s=="natives"&&natives)||(s=="script_tick"&&script);return VISE_OK;};
    a.register_tick=[](void*,vise_tick_fn,void*,vise_handle_t* h){*h={1,1};return books?VISE_OK:VISE_ERR_UNAVAILABLE;};
    a.unregister_tick=[](void*,vise_handle_t){return VISE_OK;};
    a.invoke_native=[](void*,uint64_t,vise_native_ctx_v1*){return VISE_OK;};
    return a;
}
std::string log_text(){std::stringstream s;s<<std::ifstream(static_cast<const std::filesystem::path&>(place)/"plugins/modmee.log").rdbuf();return s.str();}
bool says(const wchar_t* s){return drawn.find(s)!=std::wstring::npos;}
Wnd starter{0,7,{10,10,510,310},255,true,true,nullptr};
unsigned long long from,came=0;
int main(int argc,char** argv){
    const std::string test=argv[1];
    place=std::filesystem::path(argv[2]);
    std::filesystem::create_directories(place/L"plugins");
    if(test!="unknown")std::ofstream(static_cast<const std::filesystem::path&>(place)/"vise-bundle.json")<<"{\"schema\":\"x\",\"version\":\""<<(test=="old"?"0.2.1":"0.9.9")<<"\"}";
    const bool wide=test=="off16",off=wide||test=="off";   // wide: the settings saved as "Unicode", two bytes a letter
    if(off){
        std::string t="# vise_note=1\nenabled=0\n  vise_note = 0\n",two="\xFF\xFE";
        for(char c:t)two+=c,two+='\0';
        std::ofstream(static_cast<const std::filesystem::path&>(place)/"plugins/modmee.ini",std::ios::binary)<<(wide?two:t);
    }
    if(test=="on")std::ofstream(static_cast<const std::filesystem::path&>(place)/"plugins/modmee.ini")<<"# vise_note=0\nenabled=0\nvise_note=1\n";
    auto api=host(test=="newer"?2:1,test=="old"||off||test=="on"||test=="unknown"||test=="twice"?0:10);
    if(test=="natives")natives=false;
    if(test=="tick")script=false;
    if(test=="both")natives=script=false;
    if(test=="short")api.size=87;
    if(test=="slots")api.invoke_native=nullptr;
    if(test=="refused")books=false;
    vise_plugin_info_v1 info{};
    const auto got=vise_plugin_init(test=="null"?nullptr:&api,&info);
    const std::string log=log_text();
    if(test=="fine"){
        check(got==VISE_OK&&log.find("NOT STARTED")==std::string::npos,"a VISE that is fine: Modmee starts");
        vise_plugin_shutdown(&api);
        if(started)started(handed);   // (the thread of start_note.inc, 0.42.7: it ends with the loader, tests/start_note.py)
        check(windows.empty()&&!held,"and nothing is shown");
    }else{
        check(got!=VISE_OK,"Modmee stays off");
        check(log.find(test=="refused"?"register_tick failed":"NOT STARTED")!=std::string::npos,"modmee.log says so, as before");
        if(off)check(!threads&&!held&&log.find("note")==std::string::npos,"vise_note=0: only the log, as in 0.42.5");
        else{
            check(threads==1,"a note is on its way");
            check(log.find("vise_note=0")!=std::string::npos,"modmee.log says that a note comes, and how to be rid of it");
            if(test=="twice"){vise_plugin_init(&api,&info);check(threads<2,"VISE tries the file again: one note, not two");}
        }
        if(started){
            // the game starts: no window, the small one of a start program, then the game's; the player looks elsewhere twice
            from=clock_ms;front=nullptr;
            slice=[]{
                const auto t=clock_ms-from;
                front=t<4000?nullptr:t<12000?&starter:t<15000?&game:t<18000?&other:t<34000?&game:t<94000?&other:&game;
                if(!came&&ours&&ours->shown)came=t;
            };
            auto f=started;started=nullptr;f(handed);
            check(came>=22500&&came<=24500,"it comes when the game's window has been in front for five seconds");
            check(visible>=24500&&visible<=25500,"it can be read for 25 seconds, the time with another program in front does not count");
            check(!over_other,"never over another program");
            check(windows.size()==1&&!windows[0]->live&&!classes,"and its window is gone afterwards");
            check(left_file==1&&!held,"the thread lets go of the file as it ends");
            for(Obj* o:objects)check(!o->live,"every font and brush is given back");
            const Wnd& w=*windows[0];
            check((w.ex&(WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOPMOST))==(WS_EX_TRANSPARENT|WS_EX_NOACTIVATE|WS_EX_TOPMOST),"it takes no click and no key");
            check(w.r.left>=game.r.left&&w.r.right<=game.r.right&&w.r.top>=game.r.top&&w.r.bottom<=game.r.bottom&&lowest>0&&lowest<=w.r.bottom-w.r.top,"it stays inside the game's window and its words fit");
            check(says(L"Modmee did not start")&&says(L"its keys do nothing")&&says(L"goes away by itself"),"it says what is the matter");
            check(says(L"Installed: VISE")&&says(L"Needed: VISE 0.3.0 or newer"),"the VISE that is there and the one that is needed");
            check(says(L"too old")==(test=="old"||test=="on"||test=="twice"||test=="unknown"),"too old: the interface is older than 1.1");
            if(test=="old")check(says(L"Installed: VISE 0.2.1 (plugin interface 1.0)")&&says(L"github.com/letilav0/VISE"),"too old: which one it is, and where the newest is");
            if(test=="unknown")check(says(L"VISE, version unknown (plugin interface 1.0)"),"no list beside vise_core.dll: the version is not known");
            check(says(L"newer than this Modmee")==(test=="newer"),"a VISE with another interface: Modmee is what is old");
            if(test=="newer")check(says(L"(plugin interface 2.10)")&&says(L"newest Modmee"),"and that is what helps");
            const bool part=test=="natives"||test=="tick"||test=="both"||test=="short"||test=="slots"||test=="null"||test=="refused";
            check(says(L"Press F4")==part&&says(L"modmee.log")==part,"something is missing: how to see whose fault it is");
            if(part)check(says(test=="natives"?L"(missing: natives)":test=="both"?L"(missing: script_tick and natives)":test=="tick"||test=="refused"?L"(missing: script_tick)":L"(missing: some of its functions)"),"and what is missing");
        }
    }
    printf("%s %s, %d checks\n",wrong?"FAIL":"PASS",test.c_str(),checks);
    return wrong!=0;
}
'''
bad = 0
with TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / 'windows.h').write_text('#pragma once\n' + windows)
    (work / 'vise.hpp').write_text(vise)
    (work / 'loader.cpp').write_text((src / 'loader.cpp').read_text().replace('std::filesystem::path', 'Path'))
    (work / 'main.cpp').write_text(main)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused', '-Wno-macro-redefined', '-Wno-format', '-Wno-cast-function-type',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', work, '-I', src, work / 'main.cpp', '-o', work / 'note'], check=True)
    for case in ('old', 'unknown', 'newer', 'natives', 'tick', 'both', 'short', 'slots', 'null', 'refused', 'on', 'twice', 'off', 'off16', 'fine'):
        (work / case).mkdir()
        bad += subprocess.run([work / 'note', case, work / case], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode != 0
print('PASS a VISE that keeps Modmee off: the player sees why' if not bad else f'FAIL {bad} cases')
sys.exit(bad != 0)
