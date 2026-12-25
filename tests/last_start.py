"""modmee.log says how the last start of the game ended (modmee.ini last_start=1, 0.42.7).

Up to 0.42.6 the log of a crash looked like the log of a normal close: it stopped. This runs the whole production loader
(source/src/loader.cpp, last_start.inc) over the small Windows of tests/vise_note.py, with real files: made-up logs of a start
that crashed with F5 open, in a loading screen, before the mod was called, that VISE ended, that closed by itself, of an older
version and of a VISE that is too old, a log that was cut, none at all. A start in which Modmee was off keeps its times and its end:
every reason that start_note.inc has is written by the production code and read by the next start. A start that cannot write into the
plugins folder has its log in %TEMP% and says nothing about another one. Then the program closes: by itself, which adds one line, or
just this file is let go, which adds none. Nothing in the lines is a name or a folder, and the log is read once per start.
Run python3 tests/last_start.py [another tree]. On 0.42.6 every case but last_start=0 fails: there is no such line.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

here = Path(__file__).resolve().parents[1]
src = (Path(sys.argv[1]) if len(sys.argv) > 1 else here) / 'source/src'

def swap(text, *pairs):
    for a, b in pairs:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    return text

# the small Windows and the small VISE of tests/vise_note.py, with real answers about files and times
note = (here / 'tests/vise_note.py').read_text()
made = {'__file__': str(here / 'tests/vise_note.py')}
exec(compile(note[:note.index("main = r'''")], 'vise_note.py', 'exec'), made)
windows = swap(made['windows'],
    ('void GetLocalTime(SYSTEMTIME* t){*t={};}', 'SYSTEMTIME now_{21,30,5,250,2026,12,24};void GetLocalTime(SYSTEMTIME* t){*t=now_;}'),
    ('int FileTimeToLocalFileTime(const FILETIME*,FILETIME*){return 0;}', '''// times as seconds of the day of 24 December; FILETIME: 100 ns
FILETIME ft(double s){const unsigned long long v=(unsigned long long)((s+1e9)*1e7);FILETIME f;memcpy(&f,&v,8);return f;}
double sec(const FILETIME& f){unsigned long long v;memcpy(&v,&f,8);return double(v)/1e7-1e9;}
double written=0,here_now=0;bool file_time=true;
int FileTimeToLocalFileTime(const FILETIME* a,FILETIME* b){*b=*a;return 1;}'''),
    ('int FileTimeToSystemTime(const FILETIME*,SYSTEMTIME*){return 0;}',
     'int FileTimeToSystemTime(const FILETIME* f,SYSTEMTIME* t){const long s=long(sec(*f)+86400);*t={int(s%86400/3600),int(s/60%60),int(s%60),0,2026,12,s<86400?23:24};return 1;}'),
    ('void GetSystemTimeAsFileTime(FILETIME* t){*t={};}', 'void GetSystemTimeAsFileTime(FILETIME* t){*t=ft(here_now);}'),
    ('int GetFileAttributesExW(const wchar_t*,int,WIN32_FILE_ATTRIBUTE_DATA*){return 0;}',
     'int GetFileAttributesExW(const wchar_t* p,int,WIN32_FILE_ATTRIBUTE_DATA* a){if(!file_time||!wcsstr(p,L"modmee.log"))return 0;*a={};a->ftLastWriteTime=ft(written);return 1;}'),
    ('FILE* _wfopen(const wchar_t* p,const wchar_t* how){return', 'bool locked=false;int reads=0;FILE* _wfopen(const wchar_t* p,const wchar_t* how){if(wcsstr(p,L"modmee.log")&&how[0]==L\'r\')++reads;'
     'if(locked&&wcsstr(p,L"/plugins/")&&how[0]!=L\'r\')return nullptr;return'),
    ('wchar_t* _wgetenv(const wchar_t*){return nullptr;}', 'std::wstring temp_;wchar_t* _wgetenv(const wchar_t*){return temp_.empty()?nullptr:temp_.data();}'),
    ('HANDLE CreateFileW(const wchar_t*,int,int,void*,int,int,void*){return nullptr;}', '''int appends=0,open_now=0;
HANDLE CreateFileW(const wchar_t* p,int access,int share,void*,int how,int,void*){
    if(!wcsstr(p,L"modmee.log"))return nullptr;
    check(access==FILE_APPEND_DATA&&how==OPEN_EXISTING,"the last line is added to the log that is there, nothing is made or emptied");
    check((share&(FILE_SHARE_READ|FILE_SHARE_WRITE))==(FILE_SHARE_READ|FILE_SHARE_WRITE),"the mod itself still has the log open then");
    ++appends;FILE* f=fopen(std::filesystem::path(p).c_str(),"r+b");if(f){fseek(f,0,SEEK_END);++open_now;}return f;}'''),
    ('int WriteFile(HANDLE,const void*,DWORD,DWORD*,void*){return 0;}', 'int WriteFile(HANDLE f,const void* p,DWORD n,DWORD* w,void*){*w=DWORD(fwrite(p,1,n,static_cast<FILE*>(f)));return 1;}'))
closes = re.findall(r'\b\w+ CloseHandle\(HANDLE\)\{[^}]*\}', windows)
assert len(closes) == 1, closes
windows = windows.replace(closes[0], 'int CloseHandle(HANDLE);')
windows += '\nint CloseHandle(HANDLE f){if(f&&f!=&game){fclose(static_cast<FILE*>(f));--open_now;}return 1;}\n'

main = r'''
#include "windows.h"
#include <chrono>
#include <fstream>
#include <sstream>
#include "loader.cpp"
Path place;
vise_host_api_v1 host(int minor){
    vise_host_api_v1 a{};a.size=88;a.abi_major=1;a.abi_minor=uint16_t(minor);
    a.query_capability=[](void*,vise_str_view_t,int32_t* v){*v=1;return VISE_OK;};
    a.register_tick=[](void*,vise_tick_fn,void*,vise_handle_t* h){*h={1,1};return VISE_OK;};
    a.unregister_tick=[](void*,vise_handle_t){return VISE_OK;};
    a.invoke_native=[](void*,uint64_t,vise_native_ctx_v1*){return VISE_OK;};
    return a;
}
const std::filesystem::path& at(){return place;}
std::string text(){std::stringstream s;s<<std::ifstream(at()/"plugins/modmee.log",std::ios::binary).rdbuf();return s.str();}
void put(const std::string& t){std::ofstream(at()/"plugins/modmee.log",std::ios::binary)<<t;}
void ini(const char* t){std::ofstream(at()/"plugins/modmee.ini",std::ios::binary)<<t;}
double took=0;
// one start of the game over the log that is there: what it adds
std::string start(double end,double begin,double up=1e6,int minor=10){
    written=end;here_now=begin;clock_ms=(unsigned long long)(up*1000);reads=0;
    const std::string before=text();
    const auto api=host(minor);vise_plugin_info_v1 info{};
    const auto t0=std::chrono::steady_clock::now();
    const auto got=vise_plugin_init(&api,&info);
    took=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count();
    check((got==VISE_OK)==(minor>=1),"the loader starts as before");
    check(reads<=1,"the log is read once per start");
    const std::string after=text();
    check(after.compare(0,before.size(),before)==0,"nothing of the old log is changed");
    if(got==VISE_OK){vise_plugin_shutdown(&api);if(started)started(handed);}   // (the thread of start_note.inc ends with the loader)
    started=nullptr,held=0;   // (the next start is another run of the program)
#ifdef HAS_REFUSED_HERE
    last_start::g_refused_here=false;
#endif
    check(text()==after,"and VISE's own end adds nothing by itself");
    return after.substr(before.size());
}
void ends(bool whole){
#ifdef HAS_END
    char token=0;DllMain(nullptr,DLL_PROCESS_DETACH,whole?&token:nullptr);
    check(!open_now,"and the file is closed again");
#endif
}
std::string line(const std::string& log,const char* with){   // the one line with these words, without its time
    std::string found;int n=0;std::stringstream s(log);
    for(std::string l;std::getline(s,l);)if(l.find(with)!=std::string::npos){found=l.substr(l.find("] ")+2);++n;}
    check(n<=1,"it is said once");
    return found;
}
std::string last(const std::string& added){
    const std::string l=line(added,"the last start");
    check(added.find("[loader] ---- loader ")<added.find("the last start"),"the log of this start begins with its own first line, as every reader of it expects");
    return l;
}
void is(const std::string& got,const char* want,const char* what){const bool ok=got==want;check(ok,what);if(!ok)printf("     is: %s\n   want: %s\n",got.c_str(),want);}
const char* AWAY="19:50:00.001 [loader] ---- loader 0.4.4 started; core at C:\\Users\\Somebody\\GTA\\plugins\\modmee_core\\modmee_core.dll\n19:50:00.002 [    0.00] ---- modmee core 0.42.6 loaded\n19:58:00.000 [  470.00] creator: opened (F5)\n";
std::string begin(const char* version="0.42.7",bool promise=true){   // a log with an older start in it, and the first lines of the last one
    std::string t=AWAY;t+="20:58:11.500 [loader] ---- loader 0.4.4 started; core at C:\\Users\\Somebody\\GTA\\plugins\\modmee_core\\modmee_core.dll\n";
    if(promise)t+="20:58:11.501 [loader] today is 2026-12-24; when the game's program closes by itself, the last line here says so (GUESS)\n20:58:11.502 [loader] the last start, 19:50:00 to 19:58:00, stopped without a word, while F5 was open (for 0 s)\n";
    if(version)t+=std::string("20:58:12.000 [    0.00] ---- modmee core ")+version+" loaded; settings in C:\\Users\\Somebody\\GTA\\plugins\\modmee.ini\n";
    return t;
}
constexpr double E=21*3600+13*60+5;   // 21:13:05, the last line of each log below
int main(int argc,char** argv){
    place=std::filesystem::path(argv[1]);
    std::filesystem::create_directories(at()/"plugins");
    std::ofstream(at()/"vise-bundle.json")<<"{\"schema\":\"x\",\"version\":\"0.9.9\"}";
    ini("last_start=1\n");   // on for all that follows, whatever the default is
    const char* MAYBE=": the game crashed, or it was ended from outside, or its runner always ends like that";
    // ---- how the start before ended
    put(begin()+"21:00:00.000 [  108.00] creator: opened (F5)\n21:01:00.000 [  168.00] creator: closed (2 changes)\n21:12:53.000 [  881.00] creator: opened (F5)\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    std::string got=start(E,E+1000);
    is(last(got),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s)")+MAYBE).c_str(),"a crash with F5 open");
    is(line(got,"today is"),"today is 2026-12-24; when the game's program closes by itself, the last line here says so (GUESS, not tried in the game; last_start=0 in modmee.ini: neither)","the day of this start, and what the last line will say");
    check(line(got,"the last start").find("Somebody")==std::string::npos&&line(got,"today is").find(':')!=0,"no name and no folder of the player");
    put(begin()+"21:00:00.000 [  108.00] creator: opened (F5)\n21:12:55.000 [  881.00] creator: closed (2 changes)\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, 10 s after F5 was closed")+MAYBE).c_str(),"just after F5");
    put(begin()+"21:00:00.000 [  108.00] creator: opened (F5)\n21:05:55.000 [  881.00] creator: closed (2 changes)\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was closed")+MAYBE).c_str(),"in the game");
    put(begin()+"21:12:35.000 [  861.00] load: the game is loading or the screen is black (loading screen 1, faded out 0, fading out 0) - the mod touches nothing\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, in a loading or black screen (for 30 s)")+MAYBE).c_str(),"in a loading screen");
    put(begin()+"21:12:35.000 [  861.00] load: the game is loading or the screen is black (loading screen 1, faded out 0, fading out 0) - the mod touches nothing\n21:12:55.000 [  881.00] load: over after 20.0 s - the mod works again\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E,E+1000)).find("while F5 was closed")!=std::string::npos,"a loading screen that was over is not named");
    put(begin()+"21:12:30.000 [  861.00] creator: opened (F5)\n21:12:35.000 [  861.00] load: the game is loading or the screen is black (loading screen 0, faded out 1, fading out 0) - the mod touches nothing\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E,E+1000)).find("in a loading or black screen (for 30 s) with F5 open")!=std::string::npos,"both at once");
    put(begin()+"21:13:05.118 [  893.12] core unloaded\n");
    is(last(start(E,E+1000)),"the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, was ended by VISE, as it is meant to be","VISE told the mod");
    put(begin()+"21:12:53.000 [  881.00] creator: opened (F5)\n21:13:05.118 [loader] the game's program closes by itself\n");
    is(last(start(E,E+1000)),"the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, ended because the game's program closed by itself, while F5 was open (for 12 s)","the program closed by itself");
    put(begin()+"21:12:53.000 [  881.00] core unloaded\n21:12:53.100 [    0.00] ---- modmee core 0.42.8 loaded; settings in x\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E,E+1000)).find("Modmee 0.42.8, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was closed")!=std::string::npos,"the core was exchanged while the game ran: the new one is what stopped");
    put(begin(nullptr)+"21:13:05.118 [loader] core not readable yet (error 32)\n");
    is(last(start(E,E+1000)),(std::string("the last start, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, before Modmee itself was called")+MAYBE).c_str(),"the mod itself never ran");
    // ---- logs of older versions, cut logs, no log
    put(begin("0.42.6",false)+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    is(last(start(E,E+1000)),"the last start, Modmee 0.42.6, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was closed. That start left no line for a normal close, so this can be a crash or a normal close","an older version never said when the program closed");
    put("(the older part of this log was taken away)\n21:12:53.000 [  881.00] creator: opened (F5)\n21:13:05.118 [  893.12] a line\nthat goes on in the next one\n");
    is(last(start(E,E+1000)),"the last start, until 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s). That start left no line for a normal close, so this can be a crash or a normal close","its beginning is not in the log any more");
    {
        std::string big=begin();const std::string row="21:10:00.000 [  700.00] a line that nobody needs, so long that a few of them fill the log\n";
        while(big.size()<3u<<20)big+=row;
        put(big+"21:12:53.000 [  881.00] creator: opened (F5)\n21:13:05.118 [  893.12] copy: hat 1 of 3\n");
        const std::string l=last(start(E,E+1000));
        check(l.find("the last start, until 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s)")==0,"a log of 3 MB: only its end is read");
        printf("the whole start of the loader over a log of 3 MB: %.1f ms (with every check of the compiler's)\n",took);
    }
    std::filesystem::remove(at()/"plugins/modmee.log");
    got=start(E,E+1000);
    check(last(got).empty()&&!line(got,"today is").empty(),"the first start of all: nothing is said about a start before it");
    put("");
    check(last(start(E,E+1000)).empty(),"an empty log: the same");
    put("no line of ours\n\n12:34\n99:99:99.999 [x] y\n");
    check(last(start(E,E+1000)).empty(),"a file with something else in it: the same");
    // ---- what the times say
    put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E+500,E+1000)).find("20:58:11 to 21:13:05, stopped")!=std::string::npos,"the file was touched later: no day is named");
    file_time=false;put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E,E+1000)).find("20:58:11 to 21:13:05, stopped")!=std::string::npos,"Windows does not tell the file's time: no day either");
    file_time=true;
    put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    is(last(start(E,E+300,255)),"the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was closed. The PC itself started 45 s after that","the whole PC went down");
    put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");
    check(last(start(E,E+4000,300)).find("The PC itself")==std::string::npos,"the PC started an hour later: that says nothing about the game");
    put(begin()+"21:13:05.118 [  893.12] core unloaded\n");
    check(last(start(E,E+300,255)).find("The PC itself")==std::string::npos,"a start that ended well needs no such words");
    {   // over midnight
        std::string t=begin();t+="23:59:50.000 [ 9000.00] creator: opened (F5)\n00:00:20.118 [ 9030.12] copy: hat 1 of 3\n";put(t);
        check(last(start(20-86400,1000)).find("20:58:11 to 00:00:20 on 2026-12-23, stopped without a word, while F5 was open (for 30 s)")!=std::string::npos,"over midnight");
    }
    // ---- a VISE that is too old: that start has no first line of its own
    put(begin()+"21:11:00.000 [  881.00] creator: opened (F5)\n");
    got=start(E,E+1000,1e6,0);
    check(got.find("NOT STARTED: ")!=std::string::npos&&got.find("the last start")==std::string::npos,"it says what it said before");
    is(last(start(21*3600+30*60+5,E+2000)),"the last start, at 21:30:05 on 2026-12-24, was one without Modmee: the NOT STARTED line above says why","and the next one knows it");
    for(const char* why:HOST_TEXTS){
        put(begin()+"21:11:00.000 [  881.00] creator: opened (F5)\n21:13:05.118 [loader] NOT STARTED: "+why+"\n");
        is(last(start(E,E+1000)),"the last start, at 21:13:05 on 2026-12-24, was one without Modmee: the NOT STARTED line above says why","each refusal of the host is a start of its own");
    }
    // ---- Modmee was off in a start that has its first line: start_note.inc and the mod itself say NOT STARTED behind that line
    const std::string GONE=" [loader] NOT STARTED: Its main file is missing: modmee_core\\modmee_core.dll in the plugins folder. So Modmee is off and F5 does nothing.\n",
        CLOSED="21:13:05.118 [loader] the game's program closes by itself\n",OPEN="21:12:53.000 [  881.00] creator: opened (F5)\n21:13:05.118 [  893.12] copy: hat 1 of 3\n";
    put(begin(nullptr)+"20:58:13.000"+GONE+CLOSED);
    is(last(start(E,E+1000)),"the last start, 20:58:11 to 21:13:05 on 2026-12-24, ended because the game's program closed by itself, with Modmee off (the NOT STARTED line above says why)","a start without Modmee's main file keeps its times and its end");
    put(begin(nullptr)+"20:58:13.000"+GONE+"21:13:05.118 [loader] core file unavailable (error 2) at x\n");
    is(last(start(E,E+1000)),(std::string("the last start, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, with Modmee off (the NOT STARTED line above says why)")+MAYBE).c_str(),"and so does one that stopped");
    put(begin(nullptr)+"20:58:13.000"+GONE+"21:00:00.000 [    0.00] ---- modmee core 0.42.7 loaded; settings in x\n"+OPEN);
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s)")+MAYBE).c_str(),"the file came back in the same start: then Modmee ran");
    put(begin()+"21:00:00.000 [loader] core file removed - unloading\n21:00:00.001 [  108.00] core unloaded\n21:00:03.000"+GONE+"21:13:05.118 [loader] core file unavailable (error 2) at x\n");
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, with Modmee off (the NOT STARTED line above says why)")+MAYBE).c_str(),"the file went away while the game ran");
    put(begin()+"20:58:30.000 [   18.00] NOT STARTED: Modmee stays off and its keys do nothing. Why and what helps:\n20:58:30.001 [   18.00] the reason\n"+CLOSED);
    is(last(start(E,E+1000)),"the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, ended because the game's program closed by itself, with Modmee off (the NOT STARTED line above says why)","the mod itself found that it cannot work here");
    put(begin()+"20:58:12.100 [loader] NOTHING IS SAVED: It cannot write into the plugins folder. F5 works.\n"+OPEN);
    is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s)")+MAYBE).c_str(),"a start that cannot save anything is one that runs");
#ifdef HAS_OLD_HOOK   // an old ScriptHook VI asks first, then VISE starts Modmee in the same run: its NOT STARTED line is not the last start
    put(begin()+OPEN);
    check(shvi_plugin_load(nullptr)!=0&&text().find("[loader] NOT STARTED: ScriptHook VI ")!=std::string::npos,"an old ScriptHook VI is refused, and the log says so");
    started=nullptr,held=0;
    is(last(start(E+4000,E+4001)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05, stopped without a word, while F5 was open (for 12 s)")+MAYBE).c_str(),"and VISE's start tells of the start before that");
#endif
#ifdef HAS_START_NOTE   // every reason the loader has, in its own words
    for(int why=start_note::MISSING;why<=start_note::OLDER_STAYS;++why)for(unsigned long err:{0ul,5ul,32ul,112ul,225ul,1392ul}){
        put("");start(E,E+1000);
        const std::string mine=text();
        start_note::g_logged=start_note::RUNS;start_note::stop(why,err);
        check(text().substr(mine.size()).find("[loader] NOT STARTED: ")!=std::string::npos,"the loader says why Modmee is off");
        ends(true);
        check(last(start(E,E+1000)).find("ended because the game's program closed by itself, with Modmee off (the NOT STARTED line above says why)")!=std::string::npos,"and the next start takes it for a part of that start");
    }
    appends=0;
#endif
    // ---- this start ends
    put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");start(E,E+1000);
    std::string before=text();now_.wHour=22,now_.wMinute=4,now_.wSecond=9,now_.wMilliseconds=37;
    ends(false);
    check(text()==before&&!appends,"only this file is let go: no line, the game goes on");
    ends(true);
    is(text().substr(std::min(before.size(),text().size())),"22:04:09.037 [loader] the game's program closes by itself\n","the program closes by itself: one line, in the form of all others");
    now_={22,30,0,0,2026,12,24};
    check(last(start(22*3600+4*60+9,22*3600+30*60)).find("21:30:05 to 22:04:09 on 2026-12-24, ended because the game's program closed by itself")!=std::string::npos,"and the next start reads it");
#ifdef HAS_ELSEWHERE   // ---- a start that cannot write into the plugins folder has its log in %TEMP% (log_place.hpp)
    {
        put(begin()+OPEN);appends=0;
        std::filesystem::create_directories(at()/"temp");temp_=(at()/"temp").wstring();locked=true;
        const std::string old=text();
        check(start(E,E+1000).empty(),"nothing gets into the log that cannot be written");
        ends(true);
        std::stringstream s;s<<std::ifstream(at()/"temp/modmee.log",std::ios::binary).rdbuf();
        const std::string there=s.str();
        check(there.find("---- loader ")!=std::string::npos,"that start is in the log in %TEMP%");
        check(there.find("the last start")==std::string::npos&&there.find("today is")==std::string::npos,"without a word about the old log, and without a promise that nobody can keep");
        check(text()==old&&!appends&&there.find("closes by itself")==std::string::npos,"and its end is written nowhere");
        locked=false,g_log_elsewhere=false;
        is(last(start(E,E+1000)),(std::string("the last start, Modmee 0.42.7, 20:58:11 to 21:13:05 on 2026-12-24, stopped without a word, while F5 was open (for 12 s)")+MAYBE).c_str(),"when the folder can be written again, all is as before");
    }
#endif
    // ---- switched off
    ini("# last_start=1\nenabled=1\n  last_start = 0\n");
    put(begin()+"21:13:05.118 [  893.12] copy: hat 1 of 3\n");appends=0;
    got=start(E,E+1000);before=text();ends(true);
    const bool off=got.find("the last start")==std::string::npos&&got.find("today is")==std::string::npos&&text()==before&&!appends&&!reads;
    check(off,"last_start=0: as in 0.42.6, not one line and the old log is not even read");
    std::string two="\xFF\xFE";   // the same, saved as "Unicode": two bytes a letter
    for(char c:std::string("# last_start=1\r\nlast_start=0\r\n"))two+=c,two+='\0';
    std::ofstream(at()/"plugins/modmee.ini",std::ios::binary)<<two;
    got=start(E,E+1000);
    check(got.find("the last start")==std::string::npos&&got.find("today is")==std::string::npos,"last_start=0 counts in a file saved as Unicode, too");
    ini("# last_start=0\nlast_start=on\n");
    check(!last(start(E,E+1000)).empty(),"a word for 1 is 1");
    // ---- a settings file of 0.42.6 has no such line: the loader has to do what the core shows as the default
    const char* SAME="without a line in modmee.ini it is as Config::last_start in plugin.cpp says (whoever changes that also changes last_start::wanted)";
    ini("enabled=1\n");check(last(start(E,E+1000)).empty()!=ON_BY_DEFAULT,SAME);
    std::filesystem::remove(at()/"plugins/modmee.ini");check(last(start(E,E+1000)).empty()!=ON_BY_DEFAULT,SAME);
    if(off)puts("PASS last_start=0 is as in 0.42.6");
    printf("%s %d checks\n",wrong?"FAIL":"PASS",checks);
    return wrong!=0;
}
'''
loader = (src / 'loader.cpp').read_text()
with TemporaryDirectory() as tmp:
    work = Path(tmp)
    (work / 'windows.h').write_text('#pragma once\n#include <cstring>\n' + windows)
    (work / 'vise.hpp').write_text(made['vise'])
    (work / 'loader.cpp').write_text(loader.replace('std::filesystem::path', 'Path'))
    texts = re.findall(r'logf\("NOT STARTED: ([^"%]*)', loader)   # the host is refused: these come before the loader's first line
    assert len(texts) >= 3, texts
    main = main.replace('for(const char* why:HOST_TEXTS)', 'for(const char* why:{' + ','.join(f'"{x}"' for x in texts) + '})')
    has = {'HAS_END': 'WINAPI DllMain(', 'HAS_START_NOTE': '#include "start_note.inc"', 'HAS_ELSEWHERE': 'g_log_elsewhere',
           'HAS_OLD_HOOK': 'NOT STARTED: ScriptHook VI ', 'HAS_REFUSED_HERE': 'last_start::g_refused_here'}
    default = re.search(r'^ +bool last_start = (true|false);', (src / 'plugin.cpp').read_text(), re.M)
    main = f'constexpr bool ON_BY_DEFAULT={default[1] if default else "true"};\n' + main
    (work / 'main.cpp').write_text(''.join(f'#define {k}\n' for k, v in has.items() if v in loader) + main)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused', '-Wno-macro-redefined', '-Wno-format', '-Wno-cast-function-type',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', work, '-I', src, work / 'main.cpp', '-o', work / 'last'], check=True)
    bad = subprocess.run([work / 'last', work], env={'ASAN_OPTIONS': 'detect_leaks=0'}).returncode
print('PASS modmee.log says how the last start ended' if not bad else 'FAIL modmee.log does not say how the last start ended')
sys.exit(bad != 0)
