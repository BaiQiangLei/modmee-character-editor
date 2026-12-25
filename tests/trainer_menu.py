"""Without a trainer menu Modmee asks for it by name only (modmee.ini menu_look, #64: what runs with F5 closed).

Modmee puts entries of its own into the trainer menu (vise-menu.asi). Its two places that do so (choice_tick, become_menu)
ask lk_find once in three seconds each, as long as there is none. Up to 0.42.6 every one of these questions went through
the file names of everything that is loaded into the game, on the game's thread, all session long.

The production code (LkFan to lk_find) runs here on a list of modules of its own, every question to Windows is counted. What
it finds has to be the same as before: a menu that comes later, two copies of it, one without the entry, other names.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()


def part(left, right):
    i = plugin.index(left)
    return plugin[i:plugin.index(right, i)]


stand_in = r"""
#include <algorithm>
#include <cassert>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <mutex>
#include <string>
#include <vector>
#define VISE_CALL
enum vise_status_t : int { VISE_OK=0 };
struct lk_ext_v1;
using HMODULE=void*;using DWORD=uint32_t;
constexpr int MAX_PATH=260;
struct Module{std::wstring path;const lk_ext_v1* entry=nullptr;};  // entry: what its vise_menu_get_ext_v1 gives (nullptr: it has none)
std::vector<Module> modules;
long names=0,lists=0,asked=0;
int _wcsicmp(const wchar_t* a,const wchar_t* b){return wcscasecmp(a,b);}
int GetCurrentProcess(){return 0;}
HMODULE handle(size_t i){return reinterpret_cast<HMODULE>(i+1);}
Module& of(HMODULE m){return modules.at(reinterpret_cast<size_t>(m)-1);}
bool EnumProcessModules(int,HMODULE* out,DWORD room,DWORD* need){
    ++lists;*need=DWORD(modules.size()*sizeof(HMODULE));
    for(size_t i=0;i<modules.size()&&i<room/sizeof(HMODULE);++i)out[i]=handle(i);
    return true;
}
DWORD GetModuleFileNameW(HMODULE m,wchar_t* out,DWORD room){
    ++names;const auto& p=of(m).path;assert(p.size()<room);wcscpy(out,p.c_str());return DWORD(p.size());
}
HMODULE GetModuleHandleW(const wchar_t* name){  // by the file's own name, large and small letters are the same
    ++asked;
    for(size_t i=0;i<modules.size();++i){
        const wchar_t* b=wcsrchr(modules[i].path.c_str(),L'\\');
        if(wcscasecmp(b?b+1:modules[i].path.c_str(),name)==0)return handle(i);
    }
    return nullptr;
}
const lk_ext_v1* got=nullptr;
const lk_ext_v1* entry_now(){return got;}
auto GetProcAddress(HMODULE m,const char* name){
    assert(!strcmp(name,"vise_menu_get_ext_v1"));got=of(m).entry;return got?&entry_now:nullptr;
}
int said=0;
void logf(const char*,...){++said;}
struct{bool menu_look=true;}g_cfg;
"""
plays = r"""
int registered[3]={};
template<int N>vise_status_t sub(const char*,const char*,const char*,lk_handle_t* out){*out=lk_handle_t(10*N+(++registered[N]));return VISE_OK;}
vise_status_t gone(lk_handle_t){return VISE_OK;}
vise_status_t act(const char*,const char*,const char*,lk_action_fn,void*,lk_handle_t* out){*out=1;return VISE_OK;}
vise_status_t tog(const char*,const char*,const char*,int32_t,lk_toggle_fn,void*,lk_handle_t* out){*out=1;return VISE_OK;}
vise_status_t set(lk_handle_t,int32_t){return VISE_OK;}
lk_ext_v1 menu(int n){
    lk_ext_v1 e{};
    e.size=sizeof e;e.abi_major=1;e.register_submenu=n==1?&sub<1>:&sub<2>;
    e.unregister_submenu=&gone;
    e.register_action=&act;e.register_toggle=&tog;
    e.unregister_item=&gone;e.set_toggle_state=&set;
    return e;
}
void game(int n){for(int i=0;i<n;++i)modules.push_back({L"C:\\Game\\part"+std::to_wstring(i)+L".dll"});}
int find_for_a_minute(){int found=0;for(int i=0;i<40;++i)found+=lk_find()!=nullptr;return found;}  // choice_tick and become_menu, once in 3 s each
int main(int argc,char** argv){
    const std::string w=argc>1?argv[1]:"";
    setvbuf(stdout,nullptr,_IONBF,0);
    const auto a=menu(1),b=menu(2);
    auto old=menu(1);old.abi_major=2;
    if(w=="none"||w=="switched-off"){
        game(250);
        g_cfg.menu_look=w=="none";
        const int found=find_for_a_minute();
        printf("%s: a minute without a trainer menu, 250 modules: %ld lists, %ld names read, %ld questions by name\n",w.c_str(),lists,names,asked);
        assert(!found&&!said);
        if(w=="none")assert(names==0&&lists==0&&asked==40);
        else assert(names==10000&&lists==40&&asked==0);  // 0 = as 0.42.6
    }else if(w=="later"){
        game(250);
        assert(!find_for_a_minute());
        modules.insert(modules.begin()+100,{L"D:\\mods\\VISE-Menu.ASI",&a});
        names=0;
        const auto* e=lk_find();  // the very next question
        assert(e&&said==1&&names==251);
        lk_handle_t h=0;
        assert(e->register_submenu("page","title","text",&h)==VISE_OK&&h&&registered[1]==1);
        names=lists=asked=0;
        assert(find_for_a_minute()==40);
        printf("later: found at the next question; from then on %ld lists, %ld names, %ld questions\n",lists,names,asked);
        assert(!names&&!lists&&!asked);
    }else if(w=="two"){
        game(30);
        modules.push_back({L"C:\\Game\\mods\\vise-menu.asi",&a});
        modules.push_back({L"C:\\Game\\mods\\plugins\\vise-menu.asi",&b});
        const auto* e=lk_find();
        assert(e&&said==2);
        lk_handle_t h=0;
        assert(e->register_submenu("page","title","text",&h)==VISE_OK&&registered[1]==1&&registered[2]==1);
        puts("two: both copies get the entries");
    }else if(w=="unfit"){
        // one without the entry, one of another kind: looked at again every time, as before, until a right one is there
        game(30);
        modules.push_back({L"C:\\Game\\mods\\vise-menu.asi",nullptr});
        assert(!find_for_a_minute()&&lists==40);
        modules.back().entry=&old;
        assert(!find_for_a_minute()&&lists==80);
        modules.back().entry=&a;
        assert(lk_find()&&said==1);
        puts("unfit: a menu without the right entry is asked again, and used when it has one");
    }else if(w=="names"){
        game(30);
        for(const auto* n:{L"C:\\vise-menu.asi\\other.dll",L"C:\\mods\\my-vise-menu.asi",L"C:\\mods\\vise-menu.asi.old",L"C:\\mods\\vise-menu.dll"})
            modules.push_back({n,&a});
        assert(!find_for_a_minute()&&!said);
        modules.push_back({L"vise-menu.asi",&a});  // without a folder
        assert(lk_find()&&said==1);
        puts("names: only the file's own name counts");
    }else return 2;
}
"""
code = stand_in + part('extern "C" {\ntypedef uint64_t lk_handle_t;', "// Sets key=value in the ini, keeping every other line") + plays
wrong = []
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "menu"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", str(exe)], input=code, text=True, check=True)
    for play in ("none", "switched-off", "later", "two", "unfit", "names"):
        r = subprocess.run([exe, play], text=True, capture_output=True, timeout=120)
        print(r.stdout, end="")
        if r.returncode:
            wrong.append(play)
            print(f"RED {play}: {r.stderr.strip().splitlines()[0][:300] if r.stderr.strip() else r.returncode}")
if wrong:
    sys.exit("RED: " + ", ".join(wrong))
print("PASS no trainer menu: it is asked for by name only; one that comes later, two copies and other names are found as before")
