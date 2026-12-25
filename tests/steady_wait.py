"""F5 says by itself that the game keeps it waiting (modmee.ini f5_says_wait=1).

F5's rows and clicks are worked on in the game's own scripts, and only in the one that made the person in it. When that one
sleeps, F5 stands still for half a second or longer at a time: 11 of 19 players' logs since 0.40.0 show it, and F5 said nothing.
The window has a thread of its own. Its production lines run here every 15 ms, with a tick that comes and goes as in those
logs, and so does the line that chooses the words at F5's bottom."""
import re

from _steady_fixture import cut, faults, run, src

creator, shop = (src / "creator.inc").read_text(), (src / "shopui.inc").read_text()
if "steady::WaitWords waits;" not in creator:
    print("FAIL F5 says nothing while the game keeps it waiting")
    raise SystemExit(1)
thread = creator.index("DWORD WINAPI cc_ui_thread(void*)")
before = cut(creator, "    steady::WaitWords waits;\n", "    while (!g_ccui.quit.load())", thread)
hidden = creator.index("        const bool want = v.open && game", thread)
says = cut(creator, "        {\n            const uint64_t ms = GetTickCount64(), beat = g_editor_beat.load();\n", "        RECT cr{};\n", hidden)
words = cut(shop, "        const std::string note = w.held ? ", "        // what the chosen row does")
sentence = re.search(r'w\.held \? std::string\("([^"]+)"\)', words)[1]
for pack in ("zh-CN", "ko-KR"):
    rows = (src.parents[1] / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8-sig").splitlines()
    mine = [r for r in rows if r.split("\t")[0] == sentence]
    assert len(mine) == 1 and mine[0].split("\t")[1].strip(), f"{pack}: no words for {sentence!r}"

program = faults + r"""
uint64_t clock_ms=5000000;
uint64_t GetTickCount64(){return clock_ms;}
std::atomic<uint64_t> g_editor_beat{0},g_panel_asked{0};
std::atomic<bool> g_panel_loading{false};
struct{bool f5_says_wait=true;}g_cfg;
std::vector<std::string> lines;
void logf(const char* f,...){char b[700];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))puts(b);}
#include "core/steady.hpp"
struct View{int import_id=0,busy=0;std::string note;};
struct{bool dirty=false,held=false;View v;}g_ccw;
std::string note(){
    const auto& w=g_ccw;const View& v=w.v;
""" + words + r"""
    return note;
}
int changes=0,shown=0,pictures=0;
struct Window{
    View v;
""" + before + r"""
    // ms: how long; every: the tick reads F5's input once in so many ms (0: never)
    void runs(int ms,int every){
        for(int t=0;t<ms;t+=15){
            clock_ms+=15;
            if(every&&clock_ms/every!=(clock_ms-15)/every)g_editor_beat=clock_ms;
            g_ccw.dirty=false;
            const bool was=g_ccw.held;
""" + says + r"""
            assert((was!=g_ccw.held)==g_ccw.dirty);  // drawn again when the words come or go, and only then
            changes+=g_ccw.dirty;shown+=g_ccw.held;++pictures;
        }
    }
};
int main(){
    const std::string wait="The game holds F5 up";
    auto fresh=[&]{clock_ms+=100000;g_editor_beat=clock_ms;g_ccw={};g_ccw.v.note="Saved.";changes=shown=pictures=0;lines.clear();};
    {   // F5 as it should be: nothing is said
        fresh();Window w;w.runs(60000,16);assert(!shown&&!changes&&lines.empty()&&note()=="Saved.");
        w.runs(10000,300);assert(!shown);  // a slow computer
    }
    {   // the wait begins: said half a second later, gone 1.5 s after it is over
        fresh();Window w;w.runs(3000,16);w.runs(480,0);assert(!g_ccw.held);
        w.runs(60,0);assert(g_ccw.held&&changes==1&&note().find(wait)==0&&lines.size()==1);
        g_ccw.v.busy=3,g_ccw.v.note.clear();assert(note().find(wait)==0);  // also instead of "Working on the look..."
        w.runs(2000,0);assert(g_ccw.held&&changes==1);
        w.runs(1200,16);assert(g_ccw.held);
        w.runs(400,16);assert(!g_ccw.held&&changes==2&&note()=="Working on the look...");
        g_ccw.v.busy=0,g_ccw.v.note="Saved.";assert(note()=="Saved.");
    }
    {   // as in the logs: one turn every 0.6 to 0.7 s for a minute and longer. The words stay, they do not flicker
        fresh();Window w;w.runs(3000,16);w.runs(90000,660);
        assert(g_ccw.held&&changes==1&&shown*15>=88000&&lines.size()==2);  // and the log has it once a minute
        w.runs(3000,16);assert(!g_ccw.held&&changes==2);
    }
    {   // a loading screen, a file being chosen: those say it themselves
        fresh();Window w;g_panel_loading=true;w.runs(5000,0);assert(!shown);g_panel_loading=false;
        fresh();w.v.import_id=7;w.runs(5000,0);assert(!shown);
    }
    {   // f5_says_wait=0: as in 0.42.6, also when it is switched off in the middle of it
        fresh();Window w;w.runs(2000,0);assert(g_ccw.held);g_cfg.f5_says_wait=false;w.runs(30,0);assert(!g_ccw.held&&note()=="Saved.");
        changes=shown=0;w.runs(5000,0);assert(!shown&&!changes);
    }
    puts("PASS F5 says that the game keeps it waiting: half a second after it began, without flickering, once a minute in the log");
}
"""
run({"wait": (program, [()])})
