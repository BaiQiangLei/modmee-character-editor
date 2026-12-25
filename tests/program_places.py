"""The scripts Modmee runs in take turns; each keeps its own place in its list of types (modmee.ini script_places, #64).

Once per picture Modmee asks whether the script it runs in can make a person (prog_note): one type is looked up in the
table of that script. The place found last was kept for one script only, so every change of script searched the whole table
again. In a game test of 0.42.6 four scripts took turns (46.2, 5.5, 0.8 and 0.8 pictures a second), and this was the
dearest part of Modmee's step with F5 closed.

The production code (program_at to task_token, prog_note) runs here on tables of its own, every read of a type is counted.
The answer has to be the table's own in every picture: also after a load has put another table under the same address.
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


has = "g_prog_places" in plugin
stand_in = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>
constexpr uint64_t PED_TASK_TYPE_HASH=0x11223344;
constexpr int ROWS=40,TYPES=50;  // of one table: 2000 types
struct Row{uintptr_t mod;uint64_t rest;uint32_t begin,end;};
static_assert(sizeof(Row)==24);
struct Script{
    alignas(16) uint8_t prog[0x180]{};
    Row rows[ROWS]{};
    uint8_t mods[ROWS][0x40]{};
    std::vector<uint8_t> types=std::vector<uint8_t>(size_t(ROWS)*TYPES*136+16);
    uint32_t token=0;  // the truth: 0, this script cannot make a person
};
template<class T>void put(void* a,T x){memcpy(a,&x,sizeof x);}
int looked=0,fail=0;
const uint8_t *from=nullptr,*to=nullptr;  // the types of the script that runs
template<class T>bool rd(uintptr_t a,T& out){
    if(a<=0x10000)return false;
    const auto* p=reinterpret_cast<const uint8_t*>(a);
    if(p>=from&&p<to)++looked;
    memcpy(&out,p,sizeof out);return true;
}
uint8_t tls[0x1500]{},ctx[128]{},vt[64]{};
uintptr_t g_base=1;
Script* running=nullptr;
uintptr_t tls_block(int i){return i==24?uintptr_t(tls):0;}
bool in_image(uintptr_t p){return p==uintptr_t(vt)||p==uintptr_t(ctx);}
uintptr_t call_getter(uintptr_t,uintptr_t){return uintptr_t(running->prog);}
using SIZE_T=size_t;
int GetCurrentProcess(){return 0;}
bool ReadProcessMemory(int,const void* p,void* dest,size_t n,size_t* got){if(fail)return false;memcpy(dest,p,n);*got=n;return true;}
double g_now=0;
"""
plays = r"""
// the table of a script: the type of a person as number `at` of all of them (-1: not in it)
void table(Script& s,int at){
    std::fill(s.types.begin(),s.types.end(),uint8_t(0x55));
    for(int r=0;r<ROWS;++r){
        put(s.mods[r]+0x30,uintptr_t(s.types.data()+size_t(r)*TYPES*136));
        s.rows[r]={uintptr_t(s.mods[r]),0,uint32_t(100+r*TYPES),uint32_t(100+(r+1)*TYPES)};
    }
    put(s.prog+0x144,uint32_t(ROWS));put(s.prog+0x148,uintptr_t(s.rows));
    s.token=at<0?0:100+at;
    if(at>=0)put(s.types.data()+size_t(at)*136+16,PED_TASK_TYPE_HASH);
}
int searches=0,most=0;long long reads=0;
void picture(Script& s,double step=1/53.3){
    running=&s;from=s.types.data();to=from+s.types.size();looked=0;g_now+=step;
    prog_note();
    assert(g_prog_can==(s.token!=0));
    reads+=looked;most=std::max(most,looked);searches+=looked>1;
    int slot=-1;
    looked=0;assert(task_token(PED_TASK_TYPE_HASH,slot)==s.token&&slot==24);  // the same question when a person is made
}
void clear(){searches=most=0;reads=0;}
int main(int argc,char** argv){
    const std::string w=argc>1?argv[1]:"";
    put(tls+0x1478,uintptr_t(ctx));put(ctx+0x40,uintptr_t(vt));put(ctx+0x48,uintptr_t(vt));put(ctx,uintptr_t(vt));put(vt+32,uintptr_t(ctx));
    setvbuf(stdout,nullptr,_IONBF,0);  // (what was counted is said before an assertion ends the play)
    std::vector<std::unique_ptr<Script>> s;
    auto make=[&](int n){for(int i=0;i<n;++i){s.push_back(std::make_unique<Script>());table(*s.back(),1200+17*i);}};
    if(w=="turns"||w=="switched-off"){
        // a minute as in the log: 46.2, 5.5, 0.8 and 0.8 pictures a second
        make(4);
        if(w=="switched-off")g_prog_places=1;
        int changes=0,was=-1;
        for(int i=0;i<3198;++i){
            const int k=i%64==20?2:i%64==52?3:i%10==5?1:0;
            changes+=k!=was;was=k;
            picture(*s[k]);
        }
        printf("%s: 3198 pictures in a minute, %d changes of script: %d pictures searched a table, %lld types read, at most %d in one picture\n",w.c_str(),changes,searches,reads,most);
        if(w=="turns")assert(searches==4);  // each script once, when it is seen for the first time
        else assert(searches==changes);     // 0 = as 0.42.6
        assert(prog_frequent()==(was==0));
    }else if(w=="load"){
        // the same addresses, other tables behind them: the place kept is only a hint
        make(3);
        for(int i=0;i<30;++i)picture(*s[i%3]);
        table(*s[0],7);table(*s[1],-1);table(*s[2],1999);
        for(int i=0;i<30;++i)picture(*s[i%3]);
        table(*s[1],64);  // it can again
        clear();
        for(int i=0;i<30;++i)picture(*s[i%3]);
        printf("load: the right answer in every picture, %d searches after the third table\n",searches);
        put(s[0]->prog+0x144,uint32_t(10));s[0]->token=0;table(*s[2],1);  // a shorter table: the place kept lies behind its end
        table(*s[0],1999);put(s[0]->prog+0x144,uint32_t(10));s[0]->token=0;
        for(int i=0;i<30;++i)picture(*s[i%3]);
        fail=1;running=s[0].get();prog_note();assert(!g_prog_can);  // a table that cannot be read
        fail=0;for(int i=0;i<30;++i)picture(*s[i%3]);
    }else if(w=="many"){
        // more scripts than places: right all the same, and no more work than before
        make(40);
        for(int i=0;i<400;++i)picture(*s[i%40]);
        printf("many: 40 scripts in turn, 400 pictures, %d searches\n",searches);
        assert(searches==400);
        clear();
        for(int i=0;i<400;++i)picture(*s[i%5]);  // five of them stay
        printf("many: then five, 400 pictures, %d searches\n",searches);
        assert(searches==5);
    }else if(w=="switch"){
        // switched while the game runs (modmee.ini is read again): no place outside the ones in use
        make(20);
        for(int i=0;i<200;++i)picture(*s[i%20]);
        g_prog_places=1;
        for(int i=0;i<60;++i)picture(*s[i%3]);
        g_prog_places=16;
        clear();
        for(int i=0;i<300;++i)picture(*s[i%3]);
        printf("switch: 300 pictures after it was put on again, %d searches\n",searches);
        assert(searches<=3);
    }else return 2;
}
"""
code = (stand_in + ("" if has else "uint32_t g_prog_places=1;  // (up to 0.42.6 there is one place, always)\n") + part("bool script_table_readable(", "bool task_pin(") +
        part("struct ProgStat {", "std::string prog_text()") + part("bool prog_frequent()", "void delete_ped(") + plays)
wrong = []
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "places"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", str(exe)],
                   input=code, text=True, check=True)
    for play in ("turns", "switched-off", "load", "many", "switch"):
        r = subprocess.run([exe, play], text=True, capture_output=True, timeout=120)
        print(r.stdout, end="")
        if r.returncode:
            wrong.append(play)
            print(f"RED {play}: {r.stderr.strip().splitlines()[0][:300] if r.stderr.strip() else r.returncode}")
# In the step, before the first question of a picture. Not in load_cfg and not a line later: other tests cut those pieces out.
asks = 'g_prog_places = g_cfg.script_places ? PROG_PLACES : 1;'
if has and (plugin.count(asks) != 1 or asks + '  // program_token\n    tk_lap("tick setup");\n    STEADY("script program", prog_note(););'
            not in plugin[plugin.index("void tick_steps(double dt)\n{"):]):
    wrong.append("the switch is not asked for in the step")
if wrong:
    sys.exit("RED: " + ", ".join(wrong))
print("PASS each script keeps its own place: no table is searched again when they take turns, the answer is always the table's own")
