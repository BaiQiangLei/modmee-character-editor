"""Hair rests on the body that is drawn (#137, modmee.ini hair_other_body): hairshape.inc, its place in hairhit.inc and the step
that says whose shapes move, run as they are.

The game asks one small routine, for each invisible shape hair rests on, whether the person has a copy of their own; just before
it has read how far the joint is shifted. Modmee's stub at that routine answers for one person. Here the routine and its callers
are imitations with the same first bytes, the same return addresses and the same place for the shift; the stub, the callback and
the tables are the production ones. What the game does with the shift afterwards is not part of this test: only the game shows it.
Run python3 tests/hair_shapes.py [another tree].
"""
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

if platform.machine() not in ("x86_64", "AMD64"):
    raise SystemExit("needs an x86-64 machine: the stub is x86-64 code")
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source/src"
hair, pose = (src / "hairhit.inc").read_text(), (src / "posehook.inc").read_text()
if not (src / "hairshape.inc").exists():
    raise SystemExit("FAIL: with a whole look of the other sex and body_swap=0 the shapes hair rests on stay on the wearer's own joints")


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


program = r"""
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <map>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
#include <sys/mman.h>
#include <sys/uio.h>
#include <unistd.h>
#define WIN __attribute__((ms_abi))
#define ALL (PROT_READ|PROT_WRITE|PROT_EXEC)
using DWORD=unsigned;using LONG=int;
struct RUNTIME_FUNCTION{DWORD BeginAddress,EndAddress,UnwindData;};
struct Site{uint32_t rva;std::vector<uint8_t> bytes;};
uintptr_t g_base=0,played=0;
double g_now=100;
// a read of an address that is not there fails, as in the game
bool safe_read(uintptr_t a,void* out,size_t n){iovec to{out,n},from{(void*)a,n};return a>=0x10000&&process_vm_readv(getpid(),&to,1,&from,1,0)==ssize_t(n);}
template<class T> bool rd(uintptr_t a,T& v){return safe_read(a,&v,sizeof v);}
uintptr_t real_player_ptr(){return played;}
std::vector<std::string> said;
void logf(const char* f,...){char b[600];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said.push_back(b);}
bool told(const char* what){for(const auto& s:said)if(s.find(what)!=std::string::npos)return true;return false;}
void st_emit(uint8_t*& p,std::initializer_list<uint8_t> b){for(uint8_t x:b)*p++=x;}
""" + cut(pose, "void st_rel(", "\n}\n") + "\n}\n" + cut(pose, "inline void st_qrot(", "\n}\n") + "\n}\n"
program += cut(hair, "const Site S_HAIR_CAP", "HhHook* hh_hook_find(")
# (the callback is called with the game's convention)
program += cut(hair, '#include "hairshape.inc"', "void hh_hook_attach()").replace("void hs_cb(HhRegs* r)", "WIN void hs_cb(HhRegs* r)")
program += r"""
// ---- the step that says whose shapes move ----
struct EntryLater{double at=0;void failed(const std::string&){at=g_now+5;}bool due(){if(at<=0||g_now<at)return false;at=0;return true;}};
struct Entry{enum Kind{Front,Other};};
struct EntrySeen{Entry::Kind what;};
struct{bool hair_other_body=true,hook_chain=true;}g_cfg;
bool g_bs_on=false,g_load_now=false,known=true,front=false,override_=false;
struct{bool loaded=true,open=false;}g_cc;
struct{bool on=false;}g_subj;
uintptr_t doll=0;float size_now=1;
uintptr_t cc_doll_ptr(){return doll;}
bool player_height_override(){return override_;}
float cc_size_now(){return size_now;}
const Site S_BONE_ID_TO_IDX{0x10,{}};
bool site_ok(const Site&){return known;}
template<class H> EntrySeen entry_look(const Site&,const H*){return{front?Entry::Front:Entry::Other};}
int asked_in=0;std::string refuse;
HhHook* placed=nullptr;
HhHook* hh_hook_find(const char*,const Site&){return nullptr;}
std::string hh_hook_install(HhHook*& hk,const Site&,size_t len,const char* env){
    ++asked_in;
    if(len!=14||std::string(env)!="MODMEE_HAIR_HOOK3")return"wrong place";
    if(!refuse.empty())return refuse;
    hk=placed;hk->installed=1;return"";
}
void hh_hook_attach(){if(g_hh_hook3&&g_hh_hook3->installed)g_hh_hook3->cb=reinterpret_cast<void*>(&hs_cb);}
namespace rig{std::atomic<uintptr_t> active{0};struct{uintptr_t actor=0;int direction=0;}bound;}
struct StSkel{uintptr_t obj=0;uint32_t count=0;};
std::map<uintptr_t,StSkel> skeletons;
bool st_open(uintptr_t who,StSkel& s){const auto i=skeletons.find(who);if(i==skeletons.end())return false;s=i->second;return true;}
std::string asked_name;
uint32_t st_bone_id(const char* n){asked_name=n;return 1;}
int bone_of(const std::string& n){for(int i=0;i<hairshape::count;++i)if(n==hairshape::joints[i].name)return i*3+5;return-1;}  // the numbers of this test's skeleton
bool no_head=false,few=false;int lookups=0;
int un_bone_idx(uintptr_t,uint32_t){++lookups;const int b=bone_of(asked_name);return no_head&&b==5?-1:few&&b>40?-1:b;}
""" + (src / "hairshape_game.inc").read_text().replace("static double due = 0, said = -1e9;", "static double due = 0, said = -1e9; (void)said;") + r"""
int bad=0,checks=0;
void check(bool ok,const char* what){++checks;if(!ok){++bad;printf("FAIL %s\n",what);}}
using Vec=std::vector<float>;
bool near(float a,float b,float by=2e-6f){return std::fabs(a-b)<=by;}

// ---- imitations: the routine with the game's first bytes and an own rest, three callers, a list of shapes ----
void put(uintptr_t at,std::initializer_list<uint8_t> b){uint8_t* p=(uint8_t*)at;for(uint8_t x:b)*p++=x;}
// rcx the list, edx the child, r8 the person's object, r9 four floats in and out; the shift lies at [rsp+40h] of the call
using Caller=WIN int(*)(uintptr_t list,unsigned child,uintptr_t person,float* shift);
Caller caller(uint32_t returns_to){
    uint8_t* const call=(uint8_t*)(g_base+returns_to-5);
    uint8_t* p=call-29;
    const uintptr_t start=(uintptr_t)p;
    st_emit(p,{0x53,0x56,0x48,0x81,0xEC,0x88,0,0,0});            // push rbx; push rsi; sub rsp,88h
    st_emit(p,{0x4C,0x89,0xC3,0x4C,0x89,0xCE,0x41,0x0F,0x10,0x01,0x0F,0x11,0x44,0x24,0x40});  // mov rbx,r8; mov rsi,r9; movups xmm0,[r9]; movups [rsp+40h],xmm0
    st_emit(p,{0x0F,0x1F,0x44,0x00,0x00});                       // nop
    if(p!=call)abort();
    const int32_t to=int32_t(int64_t(g_base+S_HAIR_OWN.rva)-int64_t((uintptr_t)call+5));
    *p++=0xE8;memcpy(p,&to,4);p+=4;
    st_emit(p,{0x0F,0x10,0x44,0x24,0x40,0x0F,0x11,0x06});        // movups xmm0,[rsp+40h]; movups [rsi],xmm0
    st_emit(p,{0x48,0x81,0xC4,0x88,0,0,0,0x5E,0x5B,0xC3});       // add rsp,88h; pop rsi; pop rbx; ret
    return reinterpret_cast<Caller>(start);
}
struct Entry50{float turn[4],at[4];uint64_t pad;uint64_t shape;uint64_t more[2];int16_t bone;int16_t two;uint16_t child;uint16_t pad2;uint64_t end;};
static_assert(sizeof(Entry50)==0x50);
struct Kind{uint8_t head[0x20];uint64_t all;uint8_t mid[0x6c-0x28];uint32_t plain;uint8_t end[0x20];};
struct List{uint8_t head[0x10];uint64_t kind;uint8_t mid[8];uint16_t from,to;uint8_t last;uint8_t end[0x1b];};
struct Person{uint8_t head[0x48];uint64_t ped;uint8_t end[0x40];};
struct Ped{uint8_t head[0x28];uint64_t draw;uint8_t end[0x40];};

float turn_of(int i,int k){  // a different turn for every shape
    float q[4]={std::sin(i*1.7f+.3f),std::cos(i*2.3f),std::sin(i*.9f-1),std::cos(i*.4f+2)};
    const float n=std::sqrt(q[0]*q[0]+q[1]*q[1]+q[2]*q[2]+q[3]*q[3]);
    return q[k]/n;
}
int main(){
    const size_t space=0x5000000;
    void* m=mmap(nullptr,space,ALL,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);
    if(m==MAP_FAILED){puts("no memory");return 2;}
    g_base=(uintptr_t)m;
    // the routine: its first 14 bytes, then "return list->last + child"
    memcpy((void*)(g_base+S_HAIR_OWN.rva),S_HAIR_OWN.bytes.data(),S_HAIR_OWN.bytes.size());
    check(S_HAIR_OWN.bytes.size()==HH_PATCH_LEN3,"the bytes that are looked at are the ones the jump replaces");
    put(g_base+S_HAIR_OWN.rva+14,{0x0F,0xB6,0x41,0x24,0x01,0xD0,0xC3});  // movzx eax,byte [rcx+24h]; add eax,edx; ret
    const Caller one=caller(HH_RET3A),two=caller(HH_RET3B),other=caller(0x0003EE9C);

    constexpr int n=hairshape::count;
    std::vector<Entry50> shapes(n+12);
    Kind kind{};List list{};Person person{};Ped ped{},stranger{};
    kind.all=(uint64_t)shapes.data();list.kind=(uint64_t)&kind;list.from=7;list.to=uint16_t(7+n+3);list.last=40;
    for(int i=0;i<n+3;++i){Entry50& e=shapes[7+i];e.child=uint16_t(i);e.bone=int16_t(i<n?i*3+5:i==n?-1:i==n+1?6:5);for(int k=0;k<4;++k)e.turn[k]=turn_of(i,k);}
    person.ped=(uint64_t)&ped;ped.draw=0x7000000;stranger.draw=0x7000000;played=(uintptr_t)&ped;
    const uintptr_t L=(uintptr_t)&list,P=(uintptr_t)&person;
    const Vec before={.25f,-.5f,.125f,9};
    auto ask=[&](Caller c,int child,uintptr_t who,Vec& shift,uintptr_t what=0){shift=before;return c(what?what:L,child,who,shift.data());};
    Vec v;

    // the routine without and with the stub, both of its ways
    const int plain=ask(one,3,P,v);
    check(plain==43&&v==before,"the imitation works");
    kind.plain=1;check((ask(one,3,P,v)&255)==1&&v==before,"the imitation's short way");kind.plain=0;
    auto* const hk=reinterpret_cast<HhHook*>((uint8_t*)m+0x2000000);
    const uintptr_t target=g_base+S_HAIR_OWN.rva;
    hh_hook_build(hk,target,HH_PATCH_LEN3);
    placed=hk;
    {uint8_t j[14]={0xFF,0x25,0,0,0,0};const uint64_t to=(uint64_t)hk->stub;memcpy(j+6,&to,8);memcpy((void*)target,j,14);}
    check(ask(one,3,P,v)==plain&&v==before,"a stub nobody listens at changes nothing");
    kind.plain=1;check((ask(one,3,P,v)&255)==1&&v==before,"nor on the routine's short way");kind.plain=0;
    hk->installed=1;hk->cb=reinterpret_cast<void*>(&hs_cb);
    check(ask(one,3,P,v)==plain&&v==before,"nobody wears the other body: nothing changes");

    // a woman's look on Jason, and a man's on Lucia
    auto fit=[&](int way,float size){hairshape::Fit f;f.ped=(uintptr_t)&ped;f.draw=ped.draw;f.way=way;f.size=size;for(int i=0;i<n;++i)f.bone[i]=int16_t(i*3+5);return f;};
    // back in the joint's own directions the shift is the way from the one joint to the other
    auto lands=[&](int i,const Vec& got,const float* way,float size){
        const float d[3]={got[0]-before[0],got[1]-before[1],got[2]-before[2]};
        float out[3];st_qrot(shapes[7+i].turn,d,out);
        return near(out[0],way[0]*size)&&near(out[1],way[1]*size)&&near(out[2],way[2]*size)&&got[3]==before[3];
    };
    for(const Caller c:{one,two})for(const float size:{.95f,1.f,1.25f})for(const int way:{1,-1}){
        g_hs_player.set(fit(way,size));
        bool all=true,same=true;
        for(int i=0;i<n;++i){
            same&=ask(c,i,P,v)==40+i;
            all&=lands(i,v,way>0?hairshape::joints[i].woman:hairshape::joints[i].man,size);
        }
        check(all,"every joint's shape goes to the other body's joint, whatever its turn");
        check(same,"the game's own answer stays what it was");
    }
    check(g_hs_moved.load()==12u*n&&g_hs_asked.load()==12u*n,"each one counted once");
    g_hs_player.set(fit(1,1));
    // F5's copy instead of the played person
    ask(one,0,P,v);check(v!=before,"the played person");
    g_hs_player.set({});g_hs_copy.set(fit(1,1));ask(one,0,P,v);check(lands(0,v,hairshape::joints[0].woman,1),"F5's copy");
    played=0;ask(one,0,P,v);check(lands(0,v,hairshape::joints[0].woman,1),"F5's copy is not the played person");
    g_hs_copy.set({});g_hs_player.set(fit(1,1));
    ask(one,0,P,v);check(v==before,"somebody else is played now: nothing until the step says so again");
    played=(uintptr_t)&ped;

    // everybody else, and everything that is not as expected: not touched
    ask(other,0,P,v);check(v==before,"the third place that asks has no shift there: left alone");
    person.ped=(uint64_t)&stranger;ask(one,0,P,v);ask(two,0,P,v);check(v==before,"a person in the street");
    person.ped=0;ask(one,0,P,v);check(v==before,"nobody");
    person.ped=0x12345678;ask(one,0,P,v);check(v==before,"a person who is not there");
    person.ped=(uint64_t)&ped;
    for(const uintptr_t who:{uintptr_t(0),uintptr_t(0x4000),uintptr_t(0x123456789000),~uintptr_t(0)-0x100}){ask(one,0,who,v);check(v==before,"a broken person's object");}
    ped.draw=0x7000100;ask(one,0,P,v);check(v==before,"the same person with another model");ped.draw=0x7000000;
    ask(one,n,P,v);check(v==before,"a shape on no joint");
    ask(one,n+1,P,v);check(v==before,"a shape on a joint that is not in the table");
    ask(one,n+3,P,v);check(v==before,"a shape behind the end of the list");
    ask(one,0xFFFF,P,v);check(v==before,"no shape at all");
    ask(one,n+2,P,v);check(v!=before,"a second shape on the head goes along");
    kind.plain=1;ask(one,0,P,v);check(v==before,"a list of the other kind");kind.plain=0;
    kind.all=0;ask(one,0,P,v);check(v==before,"no shapes");
    kind.all=0x223344556000;ask(one,0,P,v);check(v==before,"shapes that are not there");kind.all=(uint64_t)shapes.data();
    list.to=list.from;ask(one,0,P,v);check(v==before,"an empty list");
    list.to=3;ask(one,0,P,v);check(v==before,"a list that ends before it starts");list.to=uint16_t(7+n+3);
    const Entry50 good=shapes[7];
    for(const float x:{0.f,NAN,INFINITY,3.f,-1e30f}){for(float& t:shapes[7].turn)t=x;ask(one,0,P,v);check(v==before,"a turn that is none");}
    shapes[7]=good;
    ask(one,0,P,v);check(lands(0,v,hairshape::joints[0].woman,1),"and after all that the played person's still go along");
    for(const float size:{0.f,-1.f,NAN,.3f,2.5f,INFINITY}){g_hs_player.set(fit(1,size));ask(one,0,P,v);check(v==before,"a size nobody has");}
    for(const int way:{0,2,-7}){g_hs_player.set(fit(way,1));ask(one,0,P,v);check(v==before,"no direction");}

    // while the step writes, a job never reads half of the old and half of the new
    {
        std::atomic<bool> stop{false};
        std::atomic<int> wrong{0},read{0};
        const hairshape::Fit a=fit(1,1),b=fit(-1,1.25f);
        std::thread writer([&]{for(int i=0;i<200000;++i)g_hs_player.set(i&1?a:b);stop=true;});
        std::vector<std::thread> readers;
        for(int t=0;t<2;++t)readers.emplace_back([&]{
            float w[3];
            while(!stop){
                if(!g_hs_player.way((uintptr_t)&ped,ped.draw,5,w))continue;
                ++read;
                const auto& j=hairshape::joints[0];
                wrong+=!(near(w[0],j.woman[0])&&near(w[1],j.woman[1]))&&!(near(w[0],j.man[0]*1.25f)&&near(w[1],j.man[1]*1.25f));
            }
        });
        writer.join();for(auto& t:readers)t.join();
        check(read>0&&wrong==0,"written and read at the same time");
        g_hs_player.set({});
    }

    // ---- hs_tick ----
    hk->installed=0;hk->cb=nullptr;
    const uintptr_t me=(uintptr_t)&ped,twin=(uintptr_t)&stranger;
    skeletons[me]={0x5550000,200};skeletons[twin]={0x5560000,200};
    auto moves=[&](uintptr_t who){person.ped=who;ask(one,0,P,v);person.ped=me;return v!=before;};
    auto step=[&](double by){g_now+=by;hs_tick();};
    g_cfg.hair_other_body=false;rig::active=0x5550000;rig::bound={me,1};
    step(1);step(1);
    check(asked_in==0&&!hk->installed&&!moves(me),"hair_other_body=0: not one byte of the game's code is written");
    g_cfg.hair_other_body=true;rig::active=0;
    step(1);check(asked_in==0,"1, and nobody wears the other body: still nothing is written");
    rig::active=0x5550000;refuse="busy";
    step(1);check(asked_in==1&&told("not in place - busy")&&!moves(me),"a place that cannot be written now");
    step(1);check(asked_in==1,"not asked for in every tick");
    refuse.clear();step(5);check(asked_in==2&&moves(me)&&told("hair shapes: on"),"but once more later, and then it works");
    check(lookups==n,"the joints are looked up once");
    step(1);check(asked_in==2&&lookups==n&&moves(me)&&!moves(twin),"it stays, for this one person");
    override_=true;size_now=1.25f;step(1);ask(one,0,P,v);check(lands(0,v,hairshape::joints[0].woman,1.25f),"with the body height that is set");
    override_=false;size_now=1.1f;step(1);ask(one,0,P,v);check(lands(0,v,hairshape::joints[0].woman,1),"and without one");
    rig::active=0;step(.3);check(moves(me),"while rig_actor.inc looks again the last answer counts");
    step(.8);check(!moves(me),"but not for ever: the look came off");
    rig::active=0x5550000;step(.2);check(moves(me),"on again");
    ped.draw=0x7000100;rig::active=0;step(.2);check(!moves(me),"another model at once ends it");ped.draw=0x7000000;
    rig::active=0x5550000;step(.2);
    // F5: the copy is looked at, the person behind it keeps theirs
    g_subj.on=g_cc.open=true;doll=twin;stranger.draw=0x7100000;rig::active=0x5560000;rig::bound={twin,1};
    for(int i=0;i<40;++i)step(.2);
    check(moves(me)&&moves(twin),"F5 is open: both of them");
    rig::active=0;step(1.2);check(moves(me)&&!moves(twin),"the look came off in F5 only");
    g_subj.on=g_cc.open=false;doll=0;step(.3);check(moves(me),"F5 closes: the played person's look is looked at again");
    step(1);check(!moves(me),"and it is the character's own");
    rig::active=0x5560000;step(.2);check(!moves(me)&&!moves(twin),"an answer about somebody who is not played");
    rig::bound={me,1};step(.2);check(!moves(me),"an answer about another skeleton");
    rig::active=0x5550000;step(.2);check(moves(me),"the right one");
    g_bs_on=true;step(.05);check(!moves(me),"body_swap=1 has the right skeleton: nothing");g_bs_on=false;
    step(.2);check(moves(me),"off again");
    g_load_now=true;step(.05);check(!moves(me),"the game loads");g_load_now=false;step(.2);
    g_cc.loaded=false;step(.05);check(!moves(me),"nothing is known of the character");g_cc.loaded=true;step(.2);check(moves(me),"known again");
    hs_clear();check(!moves(me),"hs_clear");step(.05);check(!moves(me),"which also forgets the last answer");step(.1);
    g_cfg.hair_other_body=false;step(.05);check(!moves(me),"switched off while the game runs: at once");g_cfg.hair_other_body=true;step(.2);check(moves(me),"and on");
    skeletons[me].count=201;no_head=true;step(1.2);check(!moves(me),"a skeleton without a head joint is none we know");
    skeletons[me].count=202;no_head=false;few=true;step(.2);check(moves(me),"one that lacks other joints is fine");
    ask(one,n-1,P,v);check(v==before,"and those shapes stay");
    g_hh_hook3=nullptr;g_hs_tried=false;known=false;said.clear();asked_in=0;hs_clear();
    step(1);step(6);step(6);check(asked_in==0&&told("hair shapes: off")&&said.size()==1&&!moves(me),"another version of the game: nothing is written, said once");
    g_hs_tried=false;front=true;step(1);check(asked_in==1,"another mod's jump in front of the known code");
    for(const auto& s:said)if(s.find('%')!=std::string::npos)check(false,"a line of the log with a hole");
    printf("%d checks, %d wrong\n",checks,bad);
    return bad!=0;
}
"""
rows = [(m[1], [float(x) for x in re.findall(r"-?\d+\.\d+", m[2])]) for m in re.finditer(r'\{"(\w+)", (.+)\},', (src / "rig_shapes.inc").read_text())]
table = dict(rows)
assert len(table) == len(rows) > 20 and rows[0][0] == "skel_head" and all(len(v) == 6 for v in table.values()), "one row per joint, the head first"
for name, v in table.items():
    assert 0.0005 < max(map(abs, v)) < 0.2, f"{name}: no way between two adults' joints"
    if name.startswith("skel_l_"):  # both skeletons are the same on the left and on the right
        r = table[name.replace("_l_", "_r_", 1)]
        assert all(abs(abs(a) - abs(b)) < 0.0006 for a, b in zip(v, r)), f"{name} and its other side differ"
assert table["skel_head"][0] < -0.08 < 0.08 < table["skel_head"][3], "the woman's head joint lies under the man's"

with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "hair_shapes.cpp"
    path.write_text(program)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Wno-unused", "-pthread", "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
    subprocess.run([str(path.with_suffix(""))], check=True, timeout=60)
print(f"PASS hair shapes: {len(rows)} joints, the production stub and callback, and whose shapes move")
