"""The first lines of modmee.log name the runner, the game's version and the other mods (modmee.ini log_versions=1, 0.42.7).

Up to 0.42.6 none of the 67 logs that players sent said any of it. This runs the production file (source/src/runs_on.inc) over a
small Windows of our own: programs and DLLs made here, with and without a version in them, damaged ones, one that is not there
at all, folders with a player's name in them. No folder and no name of a player gets into the lines, memory is only read where
Windows says it can be, and it is done once per start. That it stands right behind the settings is read from plugin.cpp.
Run python3 tests/runs_on.py [another tree]. On 0.42.6 it fails: there are no such lines.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

here = Path(__file__).resolve().parents[1]
src = (Path(sys.argv[1]) if len(sys.argv) > 1 else here) / 'source/src'
if not (src / 'runs_on.inc').exists():
    print('FAIL modmee.log names neither the runner nor the version of the game nor the other mods')
    sys.exit(1)
plugin = (src / 'plugin.cpp').read_text()
assert '    load_cfg(true);\n    runs_on::say();\n' in plugin, 'right after the settings, at the start'
assert plugin.index('logf("game image at %p') < plugin.index('runs_on::game(g_base);') < plugin.index('load_shape();\n        old_load();'), 'and when Modmee has found the game'
assert plugin.count('runs_on::') == 2, 'nowhere else'

code = r'''
#include <algorithm>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <iterator>
#include <map>
#include <string>
#include <string_view>
#include <vector>
using DWORD=unsigned;using SIZE_T=size_t;using HANDLE=void*;using HMODULE=void*;using BOOL=int;
#define MM_BASE L"modmee"
constexpr uint32_t IMAGE_SIZE_1021=184995840u;
int checks=0,wrong=0;
void check(bool ok,const char* what){++checks;if(!ok){++wrong;printf("FAIL %s\n",what);}}
std::vector<std::string> lines;
void logf(const char* f,...){char b[4096];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);}
// ---- the memory of the program: only what is in here can be read
struct Block{const uint8_t* at;size_t size;};
std::vector<Block> memory;int asked=0,refused=0;
HANDLE GetCurrentProcess(){return nullptr;}
BOOL ReadProcessMemory(HANDLE,const void* p,void* to,SIZE_T n,SIZE_T* got){
    ++asked;*got=0;const auto a=reinterpret_cast<uintptr_t>(p);
    for(const auto& b:memory)if(const auto from=reinterpret_cast<uintptr_t>(b.at);a>=from&&a+n<=from+b.size){memcpy(to,p,n);*got=n;return 1;}
    ++refused;return 0;
}
// ---- a program of 64 bits as Windows maps it
struct Made{uint32_t stamp=0x66F0A1B2,size=0x3000;unsigned v[4]={0,0,0,0};bool res=true,wide=true,cut=false,loop=false,far=false,names=false;};
std::vector<std::vector<uint8_t>*> kept;
HMODULE make(const Made& m){
    auto* b=new std::vector<uint8_t>(m.cut?0x1010:0x3000);kept.push_back(b);uint8_t* p=b->data();
    const auto w2=[&](size_t at,uint16_t x){if(at+2<=b->size())memcpy(p+at,&x,2);};
    const auto w4=[&](size_t at,uint32_t x){if(at+4<=b->size())memcpy(p+at,&x,4);};
    w2(0,0x5A4D);w4(0x3C,0x80);w4(0x80,0x4550);w4(0x88,m.stamp);w2(0x98,m.wide?0x20B:0x10B);w4(0x80+80,m.size);w4(0x80+132,16);
    if(m.res){
        w4(0x80+152,m.far?0x7FFFFFFF:0x1000);
        const size_t r=0x1000;
        // icons first, then the version; with `names` a named kind stands before the numbered ones
        size_t e=r+16;w2(r+12,m.names);w2(r+14,2);
        if(m.names){w4(e,0x80000400);w4(e+4,0x80000300);e+=8;}
        w4(e,3);w4(e+4,m.loop?0x80000000:0x80000300);w4(e+8,16);w4(e+12,m.loop?0x80000000:0x80000040);
        w2(r+0x40+14,1);w4(r+0x40+16,1);w4(r+0x40+20,0x80000080);
        w2(r+0x80+14,1);w4(r+0x80+16,1033);w4(r+0x80+20,0xC0);
        w4(r+0xC0,0x2000);w4(r+0xC4,92);
        if(m.v[0]|m.v[1]|m.v[2]|m.v[3]){w4(0x2000+40,0xFEEF04BD);w4(0x2000+48,m.v[0]<<16|m.v[1]);w4(0x2000+52,m.v[2]<<16|m.v[3]);}
    }
    memory.push_back({p,b->size()});return p;
}
// ---- what Windows says about the files in the program
struct File{HMODULE at;std::wstring path;};
std::vector<File> files;HMODULE exe=nullptr;std::wstring exe_path;bool lists=true;int listed=0;
DWORD GetModuleFileNameW(HMODULE m,wchar_t* p,DWORD n){
    std::wstring s;if(!m)s=exe_path;else for(const auto& f:files)if(f.at==m)s=f.path;
    if(s.empty())return 0;
    if(s.size()>=n){wmemcpy(p,s.c_str(),n-1);p[n-1]=0;return n;}
    wmemcpy(p,s.c_str(),s.size()+1);return DWORD(s.size());
}
HMODULE GetModuleHandleW(const wchar_t*){return exe;}
BOOL EnumProcessModules(HANDLE,HMODULE* to,DWORD room,DWORD* need){
    ++listed;if(!lists)return 0;
    *need=DWORD(files.size()*sizeof(HMODULE));
    for(size_t i=0;i<files.size()&&(i+1)*sizeof(HMODULE)<=room;++i)to[i]=files[i].at;
    return 1;
}
// ---- VISE
#define VISE_ABI_MINOR 10
enum{VISE_OK,VISE_ERR_UNAVAILABLE};
struct vise_str_view_t{const char* data;size_t len;};
struct vise_target_image_info_v1{uint32_t size,coff_timestamp;uint64_t base_address,image_size;vise_str_view_t build;};
struct Table{uint16_t abi_major=1,abi_minor=10;};
struct{Table t;const char* build="1.0.2.1";uint64_t base=0;explicit operator bool()const{return true;}const Table* get()const{return &t;}
    int target_image(vise_target_image_info_v1* i)const{if(!base)return VISE_ERR_UNAVAILABLE;i->base_address=base;i->build={build,build?strlen(build):0};return VISE_OK;}}g_host;
uintptr_t vise_image_base(){vise_target_image_info_v1 i{};i.size=sizeof i;return g_host.get()->abi_minor>=2&&g_host.target_image(&i)==VISE_OK?i.base_address:0;}
struct{bool log_versions=true;}g_cfg;
// ---- words that Windows' own headers (rpcndr.h, minwindef.h, windows.h) make into something else: a name like that compiles here and
// not in the build for Windows
#define small char
#define hyper long long
#define interface struct
#define near
#define far
#define pascal
#define cdecl
#define IN
#define OUT
#define OPTIONAL
#include "runs_on.inc"
#undef small
#undef hyper
#undef interface
#undef near
#undef far
#undef pascal
#undef cdecl
#undef IN
#undef OUT
#undef OPTIONAL
void fresh(){lines.clear();files.clear();runs_on::g_game_said=false;exe_path=L"D:\\Somebody Private\\Vodka\\vodka.exe";lists=true;asked=refused=listed=0;}
std::string all(){std::string s;for(const auto& l:lines)s+=l+"\n";return s;}
bool has(const char* w){return all().find(w)!=std::string::npos;}
void is(size_t n,const char* want,const char* what){const bool ok=n<lines.size()&&lines[n]==want;check(ok,what);if(!ok)printf("     is: %s\n   want: %s\n",n<lines.size()?lines[n].c_str():"(no such line)",want);}
int main(int,char** argv){
    const std::filesystem::path here=argv[1];
    // ---- a usual start: Vodka without a version in its file, a VISE that names the game, three mods
    fresh();
    Made m;m.stamp=0x6B261629;exe=make(m);
    Made g;g.stamp=0x0BADF00D;g.size=IMAGE_SIZE_1021;g.res=false;g_host.base=reinterpret_cast<uintptr_t>(make(g));
    Made a;a.v[0]=1;a.v[1]=2;a.v[2]=0;a.v[3]=7;Made b;b.names=true;b.v[1]=9;Made none;none.res=false;
    files={{exe,exe_path},{make(none),L"C:\\Windows\\System32\\kernel32.dll"},{make(a),L"D:\\Somebody Private\\Vodka\\plugins\\ExtendedShops.asi"},{make(b),L"D:\\Somebody Private\\Vodka\\plugins\\vise-menu.ASI"},
        {make(none),L"D:/Somebody Private/Vodka/mods/helper.dll"},{make(none),L"D:\\Somebody Private\\Vodka\\plugins\\modmee.asi"},{make(none),L"D:\\Somebody Private\\Vodka\\plugins\\modmee_core\\live_1.dll"},
        {make(none),L"D:\\Somebody Private\\Vodka\\vise_core.dll"}};
    runs_on::say();
    is(0,"runs in: vodka.exe = Vodka, no version in the file, PE 6B261629","the runner");
    is(1,"the game: version 1.0.2.1 (VISE says so); its file says nothing about it, PE 0BADF00D, 184995840 bytes as version 1.0.2.1 has","the game");
    is(2,"other mods in the game now: 3: ExtendedShops.asi (1.2.0.7, PE 66F0A1B2); vise-menu.ASI (0.9.0.0, PE 66F0A1B2); helper.dll (no version in the file, PE 66F0A1B2)","the other mods, not ours and not Windows' own");
    check(lines.size()==3,"three lines");
    check(!has("Somebody")&&!has("\\")&&!has("/"),"no folder and no name of the player");
    check(!refused,"nothing is asked for that is not there");
    runs_on::game(g_host.base);
    check(lines.size()==3,"found again later: the game is named once");
    printf("the whole of it asks Windows %d times\n",asked);
    // ---- VISE does not name the game: a line now, and one when Modmee has found it
    fresh();files={{exe,exe_path}};const uint64_t base=g_host.base;g_host.base=0;
    runs_on::say();
    is(1,"the game: its version is not known yet, VISE does not name it; a line follows when Modmee has found the game","not known yet: the line says so");
    is(2,"other mods in the game now: none","no other mod");
    runs_on::game(0);check(lines.size()==3,"not found: nothing more");
    runs_on::game(base);
    is(3,"the game: version not known, VISE does not name it; its file says nothing about it, PE 0BADF00D, 184995840 bytes as version 1.0.2.1 has","found: what can be said");
    runs_on::game(base);check(lines.size()==4,"once");
    Made other;other.size=184000000;other.v[0]=1;other.v[2]=3;
    fresh();runs_on::game(reinterpret_cast<uintptr_t>(make(other)));
    is(0,"the game: version 1.0.3.0; its file says 1.0.3.0, PE 66F0A1B2, 184000000 bytes, version 1.0.2.1 has another size","another version, named by its own file");
    fresh();runs_on::game(0x7FFF00000000ull);
    is(0,"the game: version not known, VISE does not name it; its file cannot be read in memory","a place where nothing is");
    fresh();g_host.base=base;g_host.t.abi_minor=1;runs_on::say();check(has("VISE does not name it; a line follows"),"a VISE without that question");g_host.t.abi_minor=10;
    g_host.build="1.0\n<x>\x01 a very long name that nobody would give to a version";fresh();runs_on::say();check(has("the game: version 1.0?<x>? a very long name that nobody wo (VISE"),"what comes from outside stays one short line");
    g_host.build=nullptr;fresh();runs_on::say();check(has("the game: version not known"),"VISE has the game and no name for it");g_host.build="1.0.2.1";
    // ---- the runners by their names
    const auto runner=[&](const std::wstring& path){fresh();exe_path=path;runs_on::say();return lines.empty()?std::string():lines[0];};
    std::filesystem::create_directories(here/"lmb/bin");std::filesystem::create_directories(here/"cnf/bin");
    fclose(fopen((here/"lmb/lmb.toml").c_str(),"w"));
    check(runner((here/"cnf/bin/larp.exe").wstring()).find("runs in: larp.exe = CNF-Larp, ")==0,"CNF-Larp");
    check(runner((here/"lmb/bin/larp-znver5.exe").wstring()).find("runs in: larp-znver5.exe = LMB, ")==0,"LMB has the same names, and its own file one folder above");
    check(runner((here/"lmb/Larp.exe").wstring()).find("runs in: Larp.exe = LMB, ")==0,"or beside it");
    check(runner(L"E:\\x\\vodka-ab.exe").find("runs in: vodka-ab.exe = Vodka, ")==0,"another build of Vodka");
    check(runner(L"E:\\x\\GameLauncher.exe").find("runs in: GameLauncher.exe = a program Modmee does not know by its name, ")==0,"one we do not know");
    check(runner(L"spiel\x00e4\x4e2d.exe").find("runs in: spiel??.exe = ")==0,"letters the log cannot take");
    check(runner(L"").find("runs in: not known")==0&&runner(std::wstring(5000,L'x')).find("runs in: not known")==0,"Windows does not name it");
    // ---- files that are damaged, or no programs at all
    const auto version=[&](const Made& how){runs_on::Image i;const bool ok=runs_on::look(reinterpret_cast<uintptr_t>(make(how)),i);return ok?std::string(i.version[0]?i.version:"none"):"unreadable";};
    check(version(a)=="1.2.0.7"&&version(b)=="0.9.0.0","a version is read, also behind a kind with a name");
    Made x=a;x.cut=true;check(version(x)=="none","its resources are not in memory");
    x=a;x.far=true;check(version(x)=="none","or are said to be far outside");
    x=a;x.loop=true;check(version(x)=="none","or go round in a circle");
    x=a;x.wide=false;check(version(x)=="unreadable","a program of 32 bits");
    x=a;x.v[0]=x.v[1]=x.v[3]=0;check(version(x)=="none","a version of nothing but zeros is none");
    runs_on::Image i;check(!runs_on::look(0,i)&&!runs_on::look(0x20000,i),"nothing there");
    // ---- very many, and none that can be listed
    fresh();for(int n=0;n<60;++n)files.push_back({make(none),L"D:\\Somebody Private\\plugins\\"+std::wstring(n==3?90:1,L'a')+std::to_wstring(n)+L".asi"});
    runs_on::say();
    check(has("other mods in the game now: 60: a0.asi (")&&has("; and 20 more")&&!has("a40.asi")&&lines.back().size()<4000,"60 mods: 40 names and a number, in one line");
    check(has((std::string(60,'a')+" (").c_str()),"a very long name is cut");
    fresh();lists=false;runs_on::say();check(has("other mods in the game now: not known"),"Windows does not list them: the line says so");
    // ---- switched off
    fresh();g_cfg.log_versions=false;runs_on::say();runs_on::game(base);
    check(lines.empty()&&!asked&&!listed,"log_versions=0: not a line and not a question");
    puts(wrong?"FAIL":"PASS");printf("%d checks\n",checks);
    for(auto* v:kept)delete v;
    return wrong!=0;
}
'''
with TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / 'main.cpp').write_text(code)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                    '-I', src, work / 'main.cpp', '-o', work / 'runs'], check=True)
    bad = subprocess.run([work / 'runs', work]).returncode
print('PASS modmee.log names what Modmee runs on' if not bad else 'FAIL modmee.log does not name what Modmee runs on')
sys.exit(bad != 0)
