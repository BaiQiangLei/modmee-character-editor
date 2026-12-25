"""Actual pose writer and binder on synthetic held and freshly animated skeletons.

The game does not keep the pose of a skeleton at one address: the next pass finds it somewhere else, with what it held. So
everything runs twice, once with every pose at its place and once with one that moves at each pass (fit_holds)."""
import sys, tempfile, subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
src=(Path(sys.argv[1]) if len(sys.argv)>1 else here.parent)/'source/src'
def part(file,begin,end):
    data=(src/file).read_text()
    i=data.index(begin)
    return data[i:data.index(end,i)]
new='struct CfIdentity' in (src/'fit.inc').read_text()
host=r'''
#include <cstdio>
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <atomic>
#include <string>
#include <thread>
#include <immintrin.h>
#include "core/body_finish.hpp"
double g_now=10;
bool g_bs_on=false,g_load_now=false;
struct {bool on=false,cross=false,tick=false;uintptr_t ptr=0;} g_subj;
struct {bool shape=true, saves_beside=false, mirror_beside=false, fit_holds=true;} g_cfg;  // (tests/mirror_beside.py has it on)
int played=0;
uintptr_t player_ptr(){return played+1;}
void logf(const char*,...){}
template<class T>bool rd(uintptr_t p,T& x){memcpy(&x,(void*)p,sizeof x);return true;}
bool safe_read(uintptr_t p,void* x,size_t n){memcpy(x,(void*)p,n);return true;}
''' + part('sculpt.inc','bool pose_base(','void fs_adjust(') + r'''
struct Buffer {float local[256][12]{},world[257][12]{};int16_t map[256]{};} place[3][3];
struct Skel {uintptr_t ptr; char pad[0x1d4-sizeof(uintptr_t)]{};int count=256,n=256;} sk[3]{{uintptr_t(&place[0][0])},{uintptr_t(&place[1][0])},{uintptr_t(&place[2][0])}};
struct {Buffer& operator[](int i){return *reinterpret_cast<Buffer*>(sk[i].ptr);}} buf;  // where the pose of this one is now
bool moves=false;
void move(int i){  // the next pass finds it at another address, with what it held; where it was, something else is now
    if(!moves)return;
    Buffer& was=buf[i];
    int k=int(&was-place[i]);k=(k+1)%3;
    place[i][k]=was;sk[i].ptr=uintptr_t(&place[i][k]);
    memset(&was,0x7f,sizeof was);
}
struct StSkel {uintptr_t obj=0,buf=0;unsigned count=256;int n=256;
 uintptr_t slot_tab(){return buf+513*48;}};
bool st_open(uintptr_t p,StSkel& s){
    if(!p||p>3)return false;
    s.obj=uintptr_t(&sk[p-1]);s.buf=sk[p-1].ptr;return true;
}
'''
fixture=(here/'appearance.cpp').read_text()
i=fixture.index('void update(uintptr_t){}')
host+=fixture[i:fixture.index('return -1;\n}',i)+len('return -1;\n}')]
host+=r'''
finish::Settings settings[2];
int epoch[3]={1,1,1},load=1;
bool safe=true;
int other=1;
#ifdef NEW
bool current(const CfIdentity& id){return id.lo==uint64_t(epoch[id.actor-1]);}
CfIdentity key(int i){
    if(i<0)return {};
    CfIdentity k;k.owner=i;k.actor=i+1;k.lo=epoch[i];k.hi=91+i;k.load=load;k.current=current;return k;
}
#endif
void tick(){
    g_now+=.05;
    g_finish=settings[played];g_finish_allowed=true;
#ifdef NEW
    cf_frame(key(played),key(other),settings[1-played],!safe);
#else
    g_cf_dirty=true;cf_tick();
#endif
}
void pose(int i){move(i);cf_pose(uintptr_t(&sk[i]));}
void fresh(int i){
    auto& b=buf[i];b={};
    for(int j=0;j<256;++j){
        b.map[j]=j;b.local[j][4]=.12f;b.local[j][5]=.16f;
        for(int a=8;a<=10;++a)b.local[j][a]=1;
    }
}
bool near(float x,float y){return fabs(x-y)<1e-5;}
int check(int i){
    int misses=0;
    for(int j=0;j<int(std::size(CF_BONES));++j){
        auto b=CF_BONES[j];const auto& s=settings[i];auto v=buf[i].local[j];
        float want=b.field>=0?s.v[b.field]*.01f:1;
        if(!near(v[9],want)||!near(v[10],want))++misses;
        assert(v[8]==1);
    }
    if(!misses)for(int j=0;j<int(std::size(CF_BONES));++j){
        auto b=CF_BONES[j];
        if(b.grp>=0)assert(near(buf[i].local[j][5],.16f+settings[i].offset(b.name,b.grp)));
    }
    for(int j=std::size(CF_BONES);j<256;++j)assert(buf[i].local[j][9]==1&&buf[i].local[j][5]==.16f);
    return misses;
}
#ifdef NEW
#include "companion_world.inc"
#endif
// The way while F5 is open: the copy in front of the camera stands still, so what the last pass wrote is there in the next one.
void editor(){
    const auto kept=settings[0];
    const int was=played;
    int seen=0,all=0;
    played=0;settings[0]={};g_finish_allowed=true;
    auto tick=[&](int n){  // three passes to a tick
        for(int t=0;t<n;++t){
            g_now+=.03;g_finish=settings[0];cf_tick();
            for(int k=0;k<3;++k){pose(0);++all;seen+=!check(0);}
        }
    };
    auto slide=[&](finish::Field f,int to){  // a slider is drawn there, step by step
        int& v=settings[0].v[f];
        while(v!=to){v+=v<to?1:-1;g_cf_dirty=true;tick(1);}
    };
    cf_fault();fresh(0);tick(3);
    slide(finish::CalfL,135);slide(finish::Waist,135);
    tick(40);  // more than a second in which nobody touches it
    slide(finish::HipL,75);slide(finish::ThighR,130);tick(40);
    printf("F5: %d of %d poses show the sliders\n",seen,all);
    if(seen!=all)exit(20);
    const auto set=settings[0];
    for(int f=0;f<int(std::size(set.v));++f)if(finish::Field(f)!=finish::Fit)slide(finish::Field(f),finish::Settings{}.v[f]);
    tick(40);
    for(int j=0;j<256;++j)for(int a=4;a<11;++a){  // everything back at 100 %: the game's own values, to the last bit
        const float own=a==4?.12f:a==5?.16f:a>=8?1.f:0.f;
        assert(buf[0].local[j][a]==own);
    }
    // another body comes into the same skeleton: other bones have the places
    settings[0]=set;g_cf_dirty=true;tick(1);
    fresh(0);
    const int b=st_bone_id("bm_l_calf");
    std::swap(buf[0].map[b],buf[0].map[255]);
    for(int k=0;k<4;++k)pose(0);
    for(int j=0;j<256;++j)assert(buf[0].local[j][9]==1&&buf[0].local[j][5]==.16f);
    cf_fault();settings[0]=kept;played=was;
    for(int i=0;i<3;++i)fresh(i);
    puts("PASS F5's way: 135 %, kept, 75 %, back to the game's own values, another body");
}
// The body is posed on one thread, other people on others, and the script binds on a third: nobody takes the sliders off for a picture.
void crowd(){
    const auto kept=settings[0];
    const int was=played;
    finish::Settings bound;
    auto start=[&]{cf_fault();played=0;settings[0]={};settings[0].v[finish::CalfL]=135;g_finish_allowed=true;bound=g_finish=settings[0];
                   fresh(0);g_now+=2;g_cf_dirty=true;cf_tick();pose(0);assert(!check(0));};
    auto script=[&]{if(g_finish!=bound||!g_cf_tracks[0].enabled.load())g_cf_dirty=true;bound=g_finish;cf_tick();};  // as cf_world_tick
    int alone=0,met=0,after=0;
    start();
    {
        std::atomic<bool> stop{false},on{false};
        std::thread passer([&]{while(!stop.load()){cf_pose(uintptr_t(&sk[2]));on.store(true);}});
        while(!on.load())std::this_thread::yield();
        for(int n=0;n<4000;++n){fresh(0);pose(0);alone+=check(0)!=0;}
        stop.store(true);passer.join();
    }
    for(int way=0;way<2;++way){  // the script comes in the middle of a pass of this very body: in F5, and in the world
        start();
        if(way){g_now+=.02;cf_sync(g_cf_tracks[0],{player_ptr()},g_finish,true,false);}
        auto& t=g_cf_tracks[0];
        assert(!t.busy.test_and_set());
        settings[0].v[finish::Waist]=120;g_finish=settings[0];g_now+=.02;
        if(way)cf_sync(t,{player_ptr()},g_finish,true,false);
        else script();
        t.busy.clear();
        fresh(0);pose(0);
        met+=buf[0].local[st_bone_id("bm_l_calf")][9]!=1.35f;  // what was bound before goes on ...
        g_now+=.02;
        if(way)cf_sync(t,{player_ptr()},g_finish,true,false);
        else script();
        fresh(0);pose(0);
        after+=check(0)!=0;  // ... and the step of the slider arrives with the next tick, also when nobody touches it again
    }
    int gaps[2]{},passes[2]{};
    for(int way=0;way<2;++way){  // the body is posed again and again while the script asks (1: the world, every tick) or a slider is drawn (0: F5)
        start();
        if(way)cf_sync(g_cf_tracks[0],{player_ptr()},g_finish,true,false);
        std::atomic<bool> stop{false},on{false};
        std::thread body([&]{
            const int calf=st_bone_id("bm_l_calf");
            while(!stop.load()){
                float* scale=buf[0].local[calf]+8;
                scale[1]=scale[2]=1;  // the game's own pose
                cf_pose(uintptr_t(&sk[0]));
                gaps[way]+=!(scale[1]>1.2f);++passes[way];
                on.store(true);
            }
        });
        while(!on.load())std::this_thread::yield();
        for(int n=0;n<4000;++n){
            g_now+=.0001;
            if(way)cf_sync(g_cf_tracks[0],{player_ptr()},g_finish,true,false);
            else {g_finish.v[finish::CalfL]=125+n%11;script();}
            for(volatile int k=0;k<300;k=k+1){}
        }
        stop.store(true);body.join();
    }
    printf("crowd: %d of %d passes without the sliders while one is drawn, %d of %d while the world only asks\n",gaps[0],passes[0],gaps[1],passes[1]);
    cf_fault();settings[0]=kept;played=was;
    for(int i=0;i<3;++i)fresh(i);
    printf("crowd: %d of 4000 poses without the sliders beside another person's, %d of 2 when the script came in the middle, %d of 2 steps lost\n",alone,met,after);
    if(alone||met||after)exit(21);
}
int main(int argc,char** argv){
    for(int i=1;i<argc;++i){
        if(!strcmp(argv[i],"moves"))moves=true;
        if(!strcmp(argv[i],"off"))g_cfg.fit_holds=false;
    }
    for(int i=0;i<3;++i)fresh(i);
    editor();
    crowd();
    assert(settings[0].parse("121 128 82 114 91 88 117 105 99 83 2 0 0 0 0",false));
    assert(settings[1].parse("85 89 119 103 112 97 128 84 116 52 4 0 0 0 0",true));
    tick();pose(0);assert(!check(0));
    // A new animation after switching erases held scale but not ordinary c controls.
    played=1;other=0;fresh(0);tick();pose(1);pose(0);
    int missed=check(0);printf("Lucia companion missing %d/11 body helpers after switch\n",missed);
    if(missed)return 19;
    for(int n=0;n<200;++n){
        played=1-played;other=1-played;
        if(n%3==0)fresh(played);
        if(n%4==0)fresh(other);
        tick();for(int k=0;k<25;++k){pose(0);pose(1);}
        assert(!check(0)&&!check(1));
    }
    auto before=settings[other];
    settings[other]={};tick();pose(other);assert(!check(other));
    settings[other]=before;tick();pose(other);assert(!check(other));
    safe=false;tick();fresh(0);fresh(1);pose(0);pose(1);
    assert(check(0)==11&&check(1)==11);
    safe=true;tick();pose(0);pose(1);assert(!check(0)&&!check(1));
    ++epoch[other];fresh(other);pose(other);assert(check(other)==11);
    other=-1;tick();pose(0);pose(2);assert(check(0)==11);
    other=0;tick();pose(0);assert(!check(0));
    ++load;fresh(0);fresh(1);tick();pose(0);pose(1);assert(!check(0)&&!check(1));
    const int b=st_bone_id("bm_l_butt");
    std::swap(buf[0].map[b],buf[0].map[255]);buf[0].local[b][9]=1;pose(0);
    assert(buf[0].local[b][9]==1&&buf[0].local[255][9]==1);
    fresh(0);tick();pose(0);assert(!check(0));
    settings[0].v[finish::Fit]=0;tick();pose(0);assert(!check(0));
#ifdef NEW
    settings[0].v[finish::Fit]=83;
    world();
#endif
    printf("PASS 200 switches, 10000 held poses, independent scales, release, undo, guard, reuse, reload and remap%s\n",moves?", every pose at another address than the last":"");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'companion'
    subprocess.run(['clang++','-std=c++20','-fsanitize=address,undefined','-fno-sanitize-recover=all',
        '-pthread','-I',str(src),'-I',str(here),'-DNEW' if new else '-DOLD','-x','c++','-','-o',exe],input=host,text=True,check=True)
    for args in ([],['moves']):
        code=subprocess.run([exe,*args],cwd=tmp).returncode
        if code: sys.exit(code)
    # The switch at 0 is 0.42.7: red as soon as the pose moves (374 of 624), and beside other people
    for args,code in ((['moves','off'],20),(['off'],21)):
        run=subprocess.run([exe,*args],cwd=tmp,text=True,capture_output=True)
        assert run.returncode==code,(args,run.returncode,run.stdout,run.stderr)
        if code==20: assert 'F5: 374 of 624 poses' in run.stdout,run.stdout
        print('PASS fit_holds=0 is 0.42.7:',run.stdout.strip().splitlines()[-1])
