// Native calls in the F5 motion preview must always target the editor copy, and the legs decide whether it goes on (#87).
#include <algorithm>
#include <atomic>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <string>
#include <unordered_set>
#include <vector>
namespace vise {
using NativeHandle=uintptr_t;
struct Vec3{float x=0,y=0,z=0;};
struct NativeCall {
    uintptr_t handle=0;
    float speed=0;
    std::vector<uint64_t> more;  // what is handed over after the person, in the game's 8-byte places
    void push_u64(uint64_t x){more.push_back(x);}
    void push_u32(uint32_t x){more.push_back(x);}
    void push_i32(int32_t x){more.push_back(uint32_t(x));}
    void push_bool(bool x){more.push_back(x);}
    void push_vec3(Vec3 v){
        more.push_back(uint64_t(std::bit_cast<uint32_t>(v.y))<<32|std::bit_cast<uint32_t>(v.x));
        more.push_back(std::bit_cast<uint32_t>(v.z));
    }
    void push_handle(uintptr_t h){handle=h;}
    void push_f32(float x){speed=x;}
    float return_f32(){return speed;}
};
}
struct CcView{int kind=0;std::string text,value;};
struct {bool open=true,cmp=false;int page=1;} g_cc;
struct {bool walk_style=true,walk_motion=true,walk_preview=true,walk_task=false;} g_cfg;
struct {uintptr_t ptr=2,h=2;int mir=0;} g_doll;
struct {uintptr_t ptr=2;bool cross=false,tick=true;} g_subj;
std::unordered_set<uintptr_t> g_editor_peds{2};
std::string g_cc_note,g_walk_pick="style";
double g_now=1;
uint32_t g_load_over_gen=1, arch=47, style=91;
uintptr_t player=1;
bool g_npc_browse=false,g_game_cut=false,loading=false;
float ratio=0;
bool same_h(uintptr_t a,uintptr_t b){return a==b;}
bool in_load(){return loading;}
bool exists(uintptr_t h){return h!=0;}
uintptr_t real_player_ptr(){return player;}
uintptr_t real_player_ped(){return player;}
uintptr_t entity_guid(uintptr_t h){return h;}
uintptr_t ped_ptr_by_handle(uintptr_t h){return h;}
uintptr_t cc_pose_target(){return g_doll.ptr;}
std::string said;
void logf(const char* f,...){
    char b[512];va_list a;va_start(a,f);std::vsnprintf(b,sizeof b,f,a);va_end(a);
    said+=b;said+='\n';
}
// the model's feet: 0 cannot be read, 1 it stands (and is turned and carried about), 2 it walks on the spot, 3 it walks
// when what it was given to do moves its legs (moves_by), until it gives up
int feet=0;
enum {NOTHING,AHEAD,STATE};
int doing=NOTHING,moves_by=0,g_model_angle=0,walks=0,states=0,ends=0,set_back=0;
double given_at=0,gives_up=1e9;
float heading=.5f,farthest=0;
bool carried=false;  // the walk moves it although it is held in its place
const vise::Vec3 HOME{100.f,-40.f,7.f};
vise::Vec3 place=HOME;
vise::Vec3 coords_of(uintptr_t h){assert(h==2 && player!=2);return place;}
bool walking(){return feet==2 || (feet==3 && moves_by>>doing&1 && g_now-given_at<gives_up);}
int S_BONE_ID_TO_IDX=0,S_SKEL_WORLD_POS=1;
struct StSkel{uintptr_t obj=0;};
struct StV4{float x=0,y=0,z=0,w=0;};
bool site_ok(int){return true;}
bool st_open(uintptr_t h,StSkel& s){assert(h==2 && player!=2);s.obj=5;return feet!=0;}
uint32_t st_bone_id(const char* n){return n[5]=='l'?0u:1u;}
int un_bone_idx(uintptr_t o,uint32_t id){assert(o==5);return int(id);}
bool st_world_pos(uintptr_t o,int b,StV4& p){
    assert(o==5);
    const float side=b?.09f:-.09f,sway=.004f*std::sin(float(g_now)*3.f);
    const float step=walking()?(b?.32f:-.32f)*std::sin(float(g_now)*5.7f):0.f,turn=float(g_now)*.8f;
    p.x=100.f+float(g_now)*.2f+(side+sway)*std::cos(turn)-step*std::sin(turn);
    p.y=-40.f+(side+sway)*std::sin(turn)+step*std::cos(turn);p.z=7.f;
    return true;
}
int cc_q(uint64_t,uintptr_t h){assert(h==2);return 1;}
float told=-1;  // what the game reports; below 0: the pace that was asked for
void cc_row(CcView& v,int kind,const char* text,int,int,int){v.kind=kind;v.text=text;v.value.clear();}
void cc_row(CcView& v,int kind,const char* text,int,int,const char* value){v.kind=kind;v.text=text;v.value=value;}
int cc_flags(int,int){return 0;}
bool rd(uintptr_t addr,uint32_t& x){assert(addr==17);x=arch;return true;}
namespace editor_pose {std::atomic_uint active; void stop(){active=0;}}
namespace walk {
struct Pick {int kind=1;uint32_t loco=23,model=1,style=78;};
constexpr uint32_t UNREAD=~0u,LOCO_WANT=1,LOCO_REPICK=2;
bool here(){return true;}
Pick pick(){return {};}
uint32_t field_of(uintptr_t h){assert(h==2);return style;}
void set_style(uintptr_t h,uint32_t x){assert(h==2 && player!=2);style=x;}
void clear_style(uintptr_t h){set_style(h,0);}
bool in_table(uint32_t){return true;}
uintptr_t loco_part(uintptr_t h){assert(h==2);return 16;}
bool loco_by_hash(uint32_t x){return x==23;}
uint32_t loco_of_model(uint32_t){return 23;}
bool put_guarded(uintptr_t a,uint32_t x,int n){assert(a==17 && n==4 && player!=2);arch=x;return true;}
}
bool call(uint64_t,vise::NativeCall&);
#include "animation_preview.inc"
struct {float x=0,y=0,z=0,pace=0,near=0,look=0;uint32_t limit=0;bool rest=false;} goal;
uint32_t state=0;
float lo(uint64_t v){return std::bit_cast<float>(uint32_t(v));}
float hi(uint64_t v){return std::bit_cast<float>(uint32_t(v>>32));}
bool call(uint64_t hash,vise::NativeCall& n){
    assert(n.handle==2 && player!=2);
    const auto& a=n.more;
    if(hash==0xB0E190742894A84BULL){  // a walk to a point: ten places after the person
        assert(g_subj.tick && a.size()==10);
        goal={lo(a[0]),hi(a[0]),lo(a[1]),lo(a[2]),hi(a[3]),lo(a[4]),uint32_t(a[2]>>32),true};
        goal.rest=!uint32_t(a[3]) && !(a[4]>>32) && !(a[5]|a[6]|a[7]|a[8]|a[9]);
        doing=AHEAD;given_at=g_now;++walks;
    }else if(hash==0x0010E854B0FA91E5ULL){
        assert(g_subj.tick && a.size()==2);
        state=uint32_t(a[0]);doing=STATE;given_at=g_now;++states;
    }else if(hash==0xE9500D321E10C3EDULL){
        assert(g_subj.tick && a.size()==1 && !a[0]);
        doing=NOTHING;++ends;
    }else if(hash==0x91D0AAF83DCF226AULL)n.speed=heading;
    else if(hash==0x53E25C7ADC65CCAEULL){
        assert(a.size()==5 && !(a[2]|a[3]|a[4]));
        place={lo(a[0]),hi(a[0]),lo(a[1])};++set_back;
    }
    else if(hash==motion_preview::blend)ratio=n.speed;
    else if(hash==motion_preview::clearBlend)ratio=0;
    else {assert(hash==motion_preview::readBlend);n.speed=told<0?ratio:told;}
    return true;
}
// one press of Walk or Run: how long it went on
double press(int mode,bool by_legs,float says,int f){
    using namespace motion_preview;
    g_cfg.walk_preview=by_legs;told=says;feet=f;said.clear();
    g_cc.open=true;g_cc.cmp=false;g_game_cut=false;
    const double t0=g_now;
    start(mode);assert(live.mode==mode);
    for(int i=1;i<500 && live.mode;++i){
        g_now=t0+i*.02;
        if(carried && walking())place.x+=.03f;
        tick();
        farthest=std::max(farthest,std::fabs(place.x-HOME.x));
        assert(!live.mode || ratio==mode);
    }
    assert(!live.mode && !ratio && arch==47 && style==91);
    return g_now-t0;
}
bool near_to(double a,double b){return std::fabs(a-b)<.05;}
int wrong=0;
void check(bool ok,const char* what){
    if(!ok){++wrong;std::printf("  WRONG %s (note: %s)\n%s",what,g_cc_note.c_str(),said.c_str());}
}
void legs(){
    const std::string still="The preview model stayed still.";
    auto has=[](const char* t){return said.find(t)!=std::string::npos;};
    for(int m=1;m<3;++m){
        // the reported case: the game says 0.00 while the model is held in its place
        check(near_to(press(m,true,0.f,2),6.) && g_cc_note!=still,"the legs move: the preview goes on although the game reports 0");
        check(has("the legs move (") && has("held in place 1)\n") && !has("ended"),"the legs move: said so");
        check(near_to(press(m,true,0.f,1),2.) && g_cc_note==still,"the legs do not move: ended after two seconds");
        check(has("do not move (the feet's distance changed by 0.0") && has("game reported 0.00, held in place 1) - ended"),"the legs do not move: said so");
        check(near_to(press(m,true,1.f,1),2.) && g_cc_note==still,"turned and carried about is not walking, whatever the game reports");
        check(near_to(press(m,true,0.f,0),2.) && g_cc_note==still && has("could not be read"),"no feet to read and no speed: ended");
        check(near_to(press(m,true,1.f,0),6.) && g_cc_note!=still,"no feet to read: the reported speed decides");
        // walk_preview=0: as 0.42.1
        check(near_to(press(m,false,0.f,2),.36) && g_cc_note==still && !has("legs"),"switch off: ended at once when the game reports 0");
        check(near_to(press(m,false,1.f,1),6.) && g_cc_note!=still && !has("legs"),"switch off: goes on when the game reports a speed");
    }
    check(!walks && !states && !ends && !set_back,"walk_task=0: the pace alone, as in 0.42.4");
    g_cfg.walk_preview=true;told=-1;feet=0;
}
// #87, walk_task: the model is given something to do, and its legs decide which way stays
bool aimed(int mode){  // straight ahead of the model, at the asked pace, without a time limit
    const float x=place.x-std::sin(heading)*50.f,y=place.y+std::cos(heading)*50.f;
    return std::fabs(goal.x-x)<.01f && std::fabs(goal.y-y)<.01f && goal.z==place.z && goal.pace==float(mode) && goal.limit==~0u &&
           goal.near==.25f && goal.look==40000.f && goal.rest;
}
void fresh(){walks=states=ends=set_back=0;farthest=0;place=HOME;gives_up=1e9;carried=false;doing=NOTHING;}
double task(int mode,int by){moves_by=by;return press(mode,true,0.f,3);}
void ways(){
    // (a row gives its right-hand text about 29 letters at 1080p, so the sentence stands in both halves)
    const std::string says="The model stays still here",does="Close F5 to see the walk";
    auto has=[](const char* t){return said.find(t)!=std::string::npos;};
    auto chips=[&]{CcView v;motion_preview::rows(v);return v.kind==7 && v.text.find("Stop|Walk|Run")!=std::string::npos;};
    auto honest=[&]{CcView v;motion_preview::rows(v);return v.kind==0 && v.text==says && v.value==does && v.value.size()<30;};
    g_cfg.walk_task=true;
    check(chips(),"three buttons before the first press");
    for(int m=1;m<3;++m){
        fresh();
        check(near_to(task(m,0),4.) && walks==1 && states==1 && ends==1 && doing==NOTHING,"nothing moves the legs: both ways tried, then ended");
        check(has("a walk straight ahead: after 2 s the legs do not move") && has("the next way") && has("kept walking by its state: after 2 s the legs do not move") && has("ended"),"nothing moves the legs: said in the log");
        check(honest() && g_cc_note=="The model in F5 stays still. Close F5 to see the walk.","nothing moves the legs: the row says so");
    }
    g_cfg.walk_task=false;check(chips(),"walk_task=0: the buttons as in 0.42.4");g_cfg.walk_task=true;
    // a click on that row (no button of its own: -1) tries again; now the walk works
    fresh();moves_by=1<<AHEAD;feet=3;told=0;
    motion_preview::start(-1);check(motion_preview::live.mode==1 && chips(),"a click on the row tries again");motion_preview::stop();
    for(int m=1;m<3;++m){
        fresh();
        check(near_to(task(m,1<<AHEAD),6.) && walks==1 && !states && ends==1 && doing==NOTHING && aimed(m),"a walk straight ahead moves the legs: six seconds of it");
        check(has("a walk straight ahead: after 2 s the legs move (") && has("motion preview: over (a walk straight ahead); the feet's distance changed second by second by 0.") && has("given again 0 times") && !set_back,"a walk straight ahead: said in the log");
        check(chips(),"it walks: the buttons are back");
    }
    // only the state moves them: two seconds later, and at once at the next press
    fresh();
    check(near_to(task(1,1<<STATE),8.) && walks==1 && states==1 && state==0xD827C3DB && ends==1,"only the state moves the legs: the second way stays");
    fresh();
    check(near_to(task(2,1<<STATE),6.) && !walks && states==1 && state==0xFFF7E7A4 && ends==1,"the way that worked comes first at the next press");
    // it worked before and does not now: a note, but no row that says it never works
    fresh();
    check(near_to(task(1,0),4.) && walks==1 && states==1 && chips() && g_cc_note=="The preview model stayed still.","once without a step does not take the buttons away");
    // the game gives the walk up before the six seconds are over
    fresh();gives_up=2.5;
    check(near_to(task(1,1<<AHEAD|1<<STATE),6.) && states>1 && has(" 0.0") && !has("given again 0 times"),"a walk that stops is given once more");
    // the walk carries the model off although it is held
    fresh();carried=true;
    task(1,1<<AHEAD|1<<STATE);
    check(set_back>100 && farthest<.05f && std::fabs(place.x-HOME.x)<.001f && has("carried off by 0.03 m"),"the model stays where it stands");
    // "Turn model" while it walks
    task(1,1<<AHEAD);fresh();
    motion_preview::start(1);
    const double t0=g_now;
    for(int i=1;i<250 && motion_preview::live.mode;++i){
        g_now=t0+i*.02;
        if(i==150)heading=-2.f,++g_model_angle;
        motion_preview::tick();
        if(i==149)check(walks==1 && aimed(1),"before the turn");
    }
    check(walks==2 && aimed(1),"turned while it walks: the walk goes the new way");
    motion_preview::stop();
    // ended in the model's own script only, and never on another model
    for(const bool other:{false,true}){
        fresh();
        motion_preview::start(1);g_now+=.02;motion_preview::tick();
        assert(walks==1 && doing==AHEAD);
        g_subj.tick=false;motion_preview::stop();motion_preview::tick();
        check(!ends && !motion_preview::live.mode,"another script runs: nothing is asked of the model");
        if(other)++g_load_over_gen;
        g_subj.tick=true;motion_preview::tick();motion_preview::tick();
        check(ends==(other?0:1),other?"after a load the old model is left alone":"its own script runs: ended once");
    }
    g_cfg.walk_task=false;told=-1;feet=0;doing=NOTHING;
}
int main(){
    using namespace motion_preview;
    legs();
    ways();
    if(wrong){std::printf("FAIL %d wrong\n",wrong);return 1;}
    for(int i=0;i<120;i++){
        g_cfg.walk_task=i>=60;
        g_cc.open=true;g_cc.cmp=false;g_game_cut=false;editor_pose::active=1;
        int m=1+i%2;start(m);tick();
        assert(!editor_pose::active && ratio==m && arch==23 && style==78);
        g_now+=.4;tick();assert(live.checked);
        switch(i%6){
        case 0:start(0);break;
        case 1:g_cc.page++;break;
        case 2:g_game_cut=true;break;
        case 3:g_cc.open=false;break;
        case 4:g_cc.cmp=true;break;
        case 5:g_now+=6.;break;
        }
        tick();assert(!live.mode && !ratio && arch==47 && style==91);
    }
    player=2;start(2);assert(!live.mode);
    player=1;start(1);arch=111;style=222;stop();
    assert(arch==111 && style==222);
    g_editor_peds.clear();start(1);assert(!live.mode);
    puts("PASS walk and run, 120 starts and exits, player and ownership guards, external changes preserved");
    puts("PASS #87: the model's legs decide whether the preview goes on; walk_preview=0 as in 0.42.1");
    puts("PASS #87: the model gets a walk to carry out on the spot, then the state of walking; when neither moves its legs the row "
         "says so; walk_task=0 as in 0.42.4");
}
