"""The game does not wait for a picture of F5 that is on its way to Windows (modmee.ini f5_no_wait=1).

While F5's thread hands a picture to Windows, Windows answers no question about keys and windows from another thread. Here the step's
own code asks them (the editor's key, the window in front, keys_kept.inc, the last input, cc_rows_down) on a clock on which a
question that meets a picture takes until the picture is there. Counted is how often and how long the step stands still.

With the switch at 0 the very same questions are asked in the same order, with the same answers, as with no step_asks.inc at all.
That no press is lost by the old answers is in tests/keys_kept.py and tests/editor_key_once.py.

    python3 tests/step_asks.py [another tree]        a tree from before it: how long the step waits there
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

here = Path(__file__).resolve().parents[1]
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here
src = root / "source/src"
creator, rest, shop = ((src / n).read_text() for n in ("creator.inc", "rows_rest.inc", "shopui.inc"))
there = (src / "step_asks.inc").exists()


def cut(text, start, stop, after=0):
    a = text.index(start, after)
    return text[a:text.index(stop, a + 1)]


tick = creator.index("void cc_tick()\n{")
pad = cut(creator, "struct CcPadHit {\n", '// "RB+RIGHT"')
keys = cut(creator, "struct CcKey {\n", "\n// During an unresolved story switch")
own = cut(creator, "bool cc_front()\n{", "CcPadHit cc_pad_tick(bool front")
poll = cut(creator, "void cc_input_poll()", '#include "viewcover.h"')
press = cut(creator, "    const bool queued = g_story_open.take();\n", "    CcPadHit ph = cc_pad_tick(front);", tick)
down = cut(rest, "bool cc_rows_down(const CcPadHit& ph)\n", "// something is under way")

program = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>
#include "core/steady.hpp"
#include "core/panel_seen.hpp"
using DWORD=uint32_t;using HWND=int;using ULONGLONG=uint64_t;using SHORT=short;using BOOL=int;
struct LASTINPUTINFO{unsigned cbSize;DWORD dwTime;};
constexpr int VK_UP=0x26,VK_DOWN=0x28,VK_LEFT=0x25,VK_RIGHT=0x27,VK_RETURN=0x0D,VK_ESCAPE=0x1B,VK_DELETE=0x2E,VK_PRIOR=0x21,VK_NEXT=0x22,VK_HOME=0x24,
    VK_TAB=9,VK_INSERT=0x2D,VK_APPS=0x5D,VK_F2=0x71,VK_F3=0x72,VK_F5=0x74,VK_F6=0x75,VK_MENU=0x12,VK_CONTROL=0x11,VK_SHIFT=0x10;
#define CHECK(ok) do{if(!(ok)){printf("FAIL line %d: %s\n",__LINE__,#ok);exit(1);}}while(0)
std::atomic<int> g_su_giving{0};
int64_t us=1000000,gives=0,given=0;                                      // the clock (us); from when to when the next picture is handed over
uint32_t dice=1;int roll(int n){dice=dice*1664525u+1013904223u;return int((dice>>8)%uint32_t(n));}
struct Event{int64_t at;int vk;bool down;};
std::vector<Event> events;size_t next_event=0;bool board[256]={},since[256]={};DWORD last_input=5;
bool pictures=true;int64_t every=20800,takes=5600;
void time_goes(int64_t by){
    us+=by;
    while(next_event<events.size()&&events[next_event].at<=us){const Event& e=events[next_event++];board[e.vk]=e.down;since[e.vk]|=e.down;last_input=DWORD(e.at/1000);}
    while(given<=us){gives=given+every-takes+roll(2000)-1000;given=gives+takes+roll(2000)-1000;}
    g_su_giving=pictures&&us>=gives;
}
int64_t waited=0,longest=0;long waits=0,asked=0;uint64_t what=0;int nth=0;
void question(int id){                                                   // any question to Windows
    if(pictures&&us>=gives&&us<given){const int64_t w=given-us;waited+=w,++waits,longest=std::max(longest,w);time_goes(w);}
    ++asked,what=what*1099511628211ull^uint64_t(id)^uint64_t(nth)<<16;
    time_goes(1);
}
short GetAsyncKeyState(int vk){question(vk);const bool s=std::exchange(since[vk],false);const short r=short((board[vk]?0x8000:0)|s);what^=uint64_t(uint16_t(r))<<40;return r;}
HWND GetForegroundWindow(){question(1000);return 1;}
DWORD GetWindowThreadProcessId(HWND,DWORD* pid){question(1001);return *pid=7;}
BOOL GetLastInputInfo(LASTINPUTINFO* l){question(1002);l->dwTime=last_input;return 1;}
DWORD GetCurrentProcessId(){return 7;}
ULONGLONG GetTickCount64(){return uint64_t(us/15625*15625/1000);}
double g_now=0;
struct{int editor_vk=VK_F5;bool keys_kept=true,f5_key_sure=true,f5_once=true,f5_no_wait=false;}g_cfg;
struct{bool open=true;}g_cc;struct{uint32_t was=0;}g_cpad;
struct{bool take(){return false;}}g_story_open;
std::atomic<uint64_t> g_panel_key{0};std::atomic<bool> g_panel_over{true};
int inputs=0;void cc_any_input(){++inputs;}
void logf(const char*,...){}
""" + ("#ifdef DIRECT\n#define STEP_ASKS_FRONT\n" + (here / "tests/step_asks.hpp").read_text() + "void turn(){}\n#else\n#include \"step_asks.inc\"\nusing step_asks::turn;\n#endif\n"
       if there else "void turn(){}\n") + pad + keys.replace("modmee::panel::KeyWaits g_key_waits;", "") + r"""
CcKey g_story_key;
""" + own + poll + '#include "keys_kept.inc"\n' + down + r"""
long opened=0,rows=0;
void cc_tick(){
    turn();
    g_now=us/1e6,++nth;
    time_goes(150);
""" + press + r"""
    opened+=f5&&front;
    time_goes(100);
    keys_kept::tell(front);
    cc_input_poll();
    const CcPadHit ph;
    rows+=cc_rows_down(ph);
    time_goes(1500);
}
struct Said{long ticks=0,stood=0;double all=0,most=0;long asked=0,presses=0;uint64_t what=0;};
Said minutes(double n,int64_t picture,bool typing){                      // F5 is open; the game asks once in 'picture' us
    waited=longest=0,waits=asked=0,what=0,nth=0,opened=rows=0,dice=7,us=1000000,gives=given=0,events.clear(),next_event=0,inputs=0;
    std::fill(std::begin(board),std::end(board),false),std::fill(std::begin(since),std::end(since),false);
    const int64_t end=us+int64_t(n*60e6);
    if(typing)for(int64_t at=us+500000;at<end;at+=700000+roll(400000)){const int64_t up=at+20000+roll(90000);events.push_back({at,VK_F5,true});events.push_back({up,VK_F5,false});}
    Said s;
    while(us<end){
        const int64_t begin=us,before=waited;
        cc_tick();
        ++s.ticks,s.stood+=waited-before>500;
        s.most=std::max(s.most,(waited-before)/1000.);
        time_goes(std::max<int64_t>(1,begin+picture+roll(3000)-1500-us));
    }
    s.all=waited/1000.,s.asked=asked,s.what=what,s.presses=opened;
    CHECK(!typing||opened==long(events.size()/2));                        // each press counted once
    return s;
}
int main(int argc,char** argv){
    const bool on=argc>1&&!strcmp(argv[1],"1");
    g_cfg.f5_no_wait=on;
    for(const int64_t picture:{16667,33333,7000})
        for(const bool typing:{false,true}){
            const Said s=minutes(10,picture,typing);
            printf("%s %5.1f ms from tick to tick%s: %ld ticks, %.0f questions in each; %.1f %% of them stood still, %.2f ms per tick, at most %.1f ms   #%016llx\n",on?"1":"0",picture/1000.,typing?", with key presses":"",
                   s.ticks,double(s.asked)/s.ticks,100.*s.stood/s.ticks,s.all/s.ticks,s.most,static_cast<unsigned long long>(s.what));
        }
#if defined(DIRECT) || !defined(THERE)
#else
    if(on){                                                              // nothing on its way: every question is asked
        CHECK(step_asks::g_asked.ticks>0);
        pictures=false;const uint32_t n=step_asks::g_asked.ticks;const Said quiet=minutes(1,16667,false);
        CHECK(step_asks::g_asked.ticks==n);printf("# no picture: %.0f questions in each tick\n",double(quiet.asked)/quiet.ticks);
        // pictures all the time: two ticks in a row at most, then one that asks; none while a key is held, none in a slow game
        pictures=true,every=100,takes=1000000000;
        auto row=[&](int64_t picture){std::string r;for(int i=0;i<9;++i){const int64_t begin=us;g_su_giving=1,gives=us,given=us+3000;cc_tick();r+=step_asks::g_asked.old?'o':'a';time_goes(std::max<int64_t>(1,begin+picture-us));}return r;};
        const std::string fast=row(16667);row(70000);const std::string slow=row(70000);
        CHECK(fast.find("ooo")==std::string::npos&&fast.find("oo")!=std::string::npos);
        CHECK(slow.find('o')==std::string::npos);
        board[VK_RIGHT]=true;row(16667);const std::string held=row(16667);board[VK_RIGHT]=false;
        CHECK(held.find('o')==std::string::npos);
        printf("# pictures without end: %s; in a slow game %s; with a key held %s (o: the answers of the tick before, a: asked)\n",fast.c_str(),slow.c_str(),held.c_str());
    }
#endif
}
"""

with TemporaryDirectory() as folder:
    t = Path(folder)
    (t / "asks.cpp").write_text(program)

    def play(name, flags, *args):
        done = subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                               "-Wno-unused-parameter", "-Wno-missing-field-initializers", "-Wno-extra-semi", *flags, "-I", str(src), str(t / "asks.cpp"), "-o", str(t / name)], capture_output=True, text=True)
        assert not done.returncode, done.stderr[:4000]
        run = subprocess.run([str(t / name), *args], capture_output=True, text=True)
        print(run.stdout, end="")
        assert not run.returncode, run.stderr[-3000:]
        return run.stdout.splitlines()

    if not there:
        play("before", [])
        sys.exit("RED: the step waits for F5's picture, there is no switch against it")
    off, direct = play("asks", ["-DTHERE"], "0"), play("direct", ["-DTHERE", "-DDIRECT"], "0")
    assert off == direct, "f5_no_wait=0 does not ask what 0.42.7 asks"
    on = play("asks", ["-DTHERE"], "1")
number = lambda line: [float(x) for x in re.findall(r"([\d.]+) % of them stood still, ([\d.]+) ms per tick", line)[0]]
for a, b in zip(off[:2], on[:2]):  # at 60 pictures a second
    assert number(a)[0] > 20 and number(b)[0] < number(a)[0] / 8 and number(b)[1] < number(a)[1] / 8, (a, b)
for a, b in zip(off[2:], on[2:]):
    assert number(b)[1] < number(a)[1] * .6, (a, b)

# Every question the editor's part of a tick asks goes through it. (Left as they are: cc_input_poll looks at later() first, StoryOpen asks
# with F5 closed, cc_editor_key_unused after a press only.)
step = "".join(cut(creator, a, b) for a, b in (("void cc_tick()\n{", "// Called only after the owning script check"), ("struct CcKey {\n", "struct StoryOpen {"), ("bool cc_front()\n{", "void cc_editor_key_unused()")))
for name in ("keys_kept.inc", "rows_rest.inc", "finder.inc"):
    step += (src / name).read_text()
assert not re.findall(r"\b(?:GetAsyncKeyState|GetForegroundWindow|GetLastInputInfo|GetCursorPos)\(", re.sub(r"//.*", "", step)), "a question of the step's that does not go through step_asks.inc"
gives = re.findall(r"(\S*)\s*(UpdateLayeredWindow(?:Indirect)?)\(", re.sub(r"//.*", "", shop))
assert len(gives) == 3 and all(a.endswith("(SuGiving{},") for a, _ in gives), f"a picture is handed over without a word to the step: {gives}"
plugin = (src / "plugin.cpp").read_text()
begin = plugin[plugin.index("void tick_steps(double dt)\n{"):]
assert begin.index("step_asks::turn();") < begin.index("STEADY("), "a tick does not begin with step_asks::turn()"
print("PASS step_asks")
