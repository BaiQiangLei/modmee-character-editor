"""Settings chosen on F5 go into modmee.ini together, once, and beside the game.

"Become someone" sets four of them. Each read the whole modmee.ini and wrote it again inside the tick, 3 to 7 ms each on
the owner's PC (run of 23 December, 04:26:32.180 to .194), which was the 17.6 ms part "become". Counted here: how often
the file is written and how long the script thread waits for the disk. A setting still counts from the next tick on, also
while the file is not written yet, and nothing the player wrote into the file is lost. Another program that holds the file
for a moment does not cost the setting when the game is closed right after it was chosen (up to 0.42.6 it did)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
plugin = (src / "plugin.cpp").read_text()
new = "void ini_beside()" in plugin


def cut(a, b):
    i = plugin.index(a)
    return plugin[i:plugin.index(b, i)]


code = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
""" + ('#include "core/file_lane.hpp"\n' if new else "") + r"""
#define MM_BASE "modmee"
#define MM_NAME "modmee"
using DWORD=unsigned long;
struct FILETIME{long t=0;};
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ACCESS_DENIED=5,ERROR_SHARING_VIOLATION=32,ERROR_LOCK_VIOLATION=33;
constexpr int GetFileExInfoStandard=0,MOVEFILE_REPLACE_EXISTING=1;
struct WIN32_FILE_ATTRIBUTE_DATA{FILETIME ftLastWriteTime;};
std::filesystem::path g_dir;
double g_now=100,g_cfg_check=-10;
FILETIME g_cfg_time;
std::thread::id script=std::this_thread::get_id();
int waited_us=0;                       // what the script thread waited for the disk
std::atomic<int> replaced{0};          // how often modmee.ini was written
std::atomic<long> written{1};
std::atomic<bool> held{false},stopped{false};
std::atomic<int> at_open{0},at_move{0};  // held for a moment: so many tries of the job to read the file, to replace it, are refused
std::atomic<bool> edits{false};          // and the one who held it wrote a line of its own before it let go
bool refused(std::atomic<int>& tries);
thread_local DWORD last=0;
void disk(int us){
    if(std::this_thread::get_id()==script){waited_us+=us;return;}
    while(stopped)std::this_thread::sleep_for(std::chrono::milliseconds(1));
}
DWORD GetLastError(){return last;}
void Sleep(int){}
int GetFileAttributesExW(const char* p,int,WIN32_FILE_ATTRIBUTE_DATA* d){
    if(!std::filesystem::exists(p)){last=ERROR_FILE_NOT_FOUND;return 0;}
    d->ftLastWriteTime.t=written;return 1;
}
int CompareFileTime(const FILETIME* a,const FILETIME* b){return a->t<b->t?-1:a->t>b->t;}
FILE* _wfopen(const char* p,const wchar_t* m){
    disk(*m=='r'?200:1500);
    if(std::filesystem::path(p).extension()==".ini" && refused(at_open)){last=ERROR_SHARING_VIOLATION;return nullptr;}
    FILE* f=fopen(p,*m=='r'?"rb":"wb");
    if(!f)last=ERROR_FILE_NOT_FOUND;
    return f;
}
bool MoveFileExW(const char* a,const char* b,int){
    disk(2000);
    if(refused(at_move)){last=ERROR_ACCESS_DENIED;return false;}
    if(std::rename(a,b))return false;
    ++written;++replaced;return true;
}
bool refused(std::atomic<int>& tries){
    if(held)return true;
    if(tries<=0 || std::this_thread::get_id()==script)return false;  // (its own look at a file that is held: settings_lane.py)
    if(--tries==0 && edits){std::ofstream(g_dir/"modmee.ini",std::ios::binary|std::ios::app)<<"look_clothes=1\n";++written;}
    return true;
}
void logf(const char*,...){}
void group_switch(){}  // (#51: group_memory.py)
const char* DEFAULT_INI="enabled=0\n";
struct{bool ini_once=true,settings_beside=false;}g_cfg;  // (settings_beside=1: tests/settings_lane.py)
""" + ("modmee::FileLane g_disk;\n" if new else "") + cut("std::string trim(std::string s)", "// editor_key=") + r"""
std::string text;  // what the mod read last
int reads=0;
""" + ("bool ini_waits(size_t n, char* line, size_t room);\n" if new else "") + ('#include "settings_beside.inc"\n' if new else "") + cut("FILE* open_held(", "bool ini_waits(" if new else "void load_cfg(bool force)") + \
    cut("void load_cfg(bool force)\n{", "    Config c;\n") + r"""
    ++reads;::text.clear();
    char line[8192];
""" + (r"""
    size_t at=0,waiting=0;
    while(ini_line(text,at,line,sizeof line)||ini_waits(waiting++,line,sizeof line))::text+=line;
""" if new else r"""
    while(fgets(line,sizeof line,f))::text+=line;
    fclose(f);
""") + r"""
}
""" + cut("std::map<std::string, std::string> g_ini_wait;", "// ------------------------------------------------------------------------------------------------\n// \"Become someone\"") + r"""
void tick(double dt=.02){
    g_now+=dt;
""" + cut("    if (g_now - g_cfg_check >= 1.0) {", "    // A layout mismatch cannot be fixed") + r"""
}
void settle(){
    for(int i=0;i<60;++i){std::this_thread::sleep_for(std::chrono::milliseconds(1));tick(1);}
""" + ("    g_disk.wait();tick(1);\n" if new else "") + r"""}
std::string disk_text(){std::ifstream f(g_dir/"modmee.ini",std::ios::binary);std::stringstream s;s<<f.rdbuf();return s.str();}
const std::string mine="# my notes\r\nenabled=0\r\nsource_model=95460bfdb3907738\r\neditor_key=F7\r\nui3=0\r\n";
void fresh(){
    settle();
    std::ofstream(g_dir/"modmee.ini",std::ios::binary)<<mine;
    ++written;held=false;stopped=false;at_open=at_move=0;edits=false;g_cfg_time={};text.clear();load_cfg(true);reads=0;replaced=0;
}
int failed=0;
void check(bool ok,const char* what){printf("  %s: %s\n",ok?"ok":"FAILED",what);failed+=!ok;}
void become(){  // what a pick in "Become" sets in one tick
    ini_set("picked","1");ini_set("enabled","1");ini_set("source_kit","0");ini_set("source_model","63073d1ee4a0783a");
}
int main(int,char** v){
    g_dir=v[1];
    std::ofstream(g_dir/"modmee.ini",std::ios::binary)<<mine;
    fresh();waited_us=0;
    become();
    const int picked=waited_us;
    waited_us=0;tick();
    const int next=waited_us;
    const std::string now=text;
    settle();
    printf("  a pick in Become: the script thread waits %.1f ms for the disk in that tick, %.1f ms in the next; modmee.ini written %d time(s)\n",picked/1000.,next/1000.,replaced.load());
    check(picked==0 && next<=1000,"no picture waits for modmee.ini to be written (0.42.2: 14.8 ms on this disk)");
    check(replaced==1,"four settings, one write (0.42.2: four)");
    check(now.find("enabled=1")!=std::string::npos && now.find("source_model=63073d1ee4a0783a")!=std::string::npos,"they count from the next tick on");
    check(disk_text()=="# my notes\r\nenabled=1\r\nsource_model=63073d1ee4a0783a\r\neditor_key=F7\r\nui3=0\r\npicked=1\nsource_kit=0\n","they are in the file, the other lines stay as they were");
""" + (r"""
    const int seen=reads;
    for(int i=0;i<20;++i)tick(1);
    check(reads==seen && seen<=2,"and the file is not read again because of our own write");

    fresh();stopped=true;
    ini_set("enabled","1");tick();
    ini_set("enabled","0");ini_set("glasses","1");tick();
    check(text.ends_with("enabled=0\nglasses=1\n"),"chosen anew while the first is being written: the newer one counts");
    stopped=false;settle();
    check(disk_text().find("enabled=0")!=std::string::npos && disk_text().find("glasses=1")!=std::string::npos && g_ini_wait.empty(),"and stays in the file");

    fresh();held=true;
    ini_set("enabled","1");tick();
    for(int i=0;i<5;++i)tick(1);
    check(disk_text()==mine && g_ini_wait.size()==1,"held by another program: the file stays as it is, the setting waits");
    std::ofstream(g_dir/"modmee.ini",std::ios::binary)<<mine<<"look_clothes=1\n";++written;
    held=false;settle();
    check(disk_text()=="# my notes\r\nenabled=1\r\nsource_model=95460bfdb3907738\r\neditor_key=F7\r\nui3=0\r\nlook_clothes=1\n" && text.find("look_clothes=1")!=std::string::npos,
        "free again: both are in, and what was written by hand meanwhile is kept and read");
    held=true;ini_set("enabled","0");replaced=0;
    for(int i=0;i<600;++i){tick(1);if(i%20==0)std::this_thread::sleep_for(std::chrono::milliseconds(2));}
    held=false;settle();
    check(disk_text().find("enabled=0")!=std::string::npos,"a file that is held for ten minutes gets the setting in the end");

    // Another program has the file for a moment, and the player closes the game right after the choice: one tick, then nothing
    // of the mod runs any more but the job that was given to the lane.
    struct{std::atomic<int>& tries;const char* what;}moments[]={{at_open,"a virus scanner reads the file for a moment"},{at_move,"it can be read then, but not replaced"}};
    for(auto& m:moments){
        fresh();m.tries=3;waited_us=0;
        ini_set("ui3","1");tick();
        const int waited=waited_us;
        g_disk.wait();
        check(disk_text().find("ui3=1\r\n")!=std::string::npos,(std::string(m.what)+", and the game is closed right after the choice: the setting is in the file").c_str());
        check(waited<=1000 && replaced==1,"no picture waits for that, and the file is written once");
        settle();
        check(g_ini_wait.empty() && replaced==1,"if the game goes on, it is not written again");
    }
    fresh();at_open=2;edits=true;
    ini_set("ui3","1");tick();g_disk.wait();settle();
    check(disk_text().find("ui3=1\r\n")!=std::string::npos && disk_text().ends_with("look_clothes=1\n") && text.find("look_clothes=1")!=std::string::npos,
        "an editor held it and wrote a line of its own: the line is kept, and it counts");

    fresh();stopped=false;
    ini_set("game_dir","D:\\GTA");ini_settle();
    check(disk_text().ends_with("game_dir=D:\\GTA\n") && g_ini_wait.empty(),"asked for at once (game folder, end of the game): it is in the file");
    g_cfg.ini_once=false;replaced=0;become();
    check(replaced==4,"ini_once=0: every setting at once, as before");
    g_disk.stop();
""" if new else "") + r"""
    printf("%d failed\n",failed);
    return failed!=0;
}
"""
if new:
    assert "while (ini_line(text, at, line, sizeof line) || ini_waits(waiting++, line, sizeof line)) {" in plugin, "load_cfg does not read what waits"
    assert "ini_settle();" in cut("void core_shutdown()", 'logf("core unloaded");'), "settings that wait are lost at the end"
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "ini").mkdir()
    (t / "settings.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-Wno-format-security", "-pthread", "-I", str(src),
                    str(t / "settings.cpp"), "-o", str(t / "settings")], check=True)
    subprocess.run([str(t / "settings"), str(t / "ini")], check=True, timeout=100)
print("PASS the settings of a pick go into modmee.ini together, beside the game")
