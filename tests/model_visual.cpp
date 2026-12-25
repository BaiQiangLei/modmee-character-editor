#include <cstdint>
#include <algorithm>
#include <array>
#include <cassert>
#include "core/wardrobe.hpp"
#include <cmath>
#include <vector>
#include <map>
#include <string>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <functional>
using namespace std;
struct H {int i=0;bool valid()const{return i>0;}};
struct Vec {float x=0,y=0,z=0;};
bool hold=false,linked=false,canAttach=true,childVis=true,mayHide=true,canQuery=true;
int releases=0,detaches=0,attachments=0;
bool borrowed=false;int alpha1=255,inventory=7,vehicle=0,driver=0,deleted=0,poses=0,storyMoves=0,reads=0;
bool alive=true,onscreen=true,world=true,own=true,dead=false,cut=false,swapNow=false,load=false,key=false,front=true,valid=true,ok=true,modelHere=true,visible=true;
struct Item {unsigned h,v;bool operator==(const Item&)const=default;};
unsigned importedKit=0xdf1798ee,WD_BASE=42;
std::vector<Item> current;
std::vector<Item> capture(H h){assert(h.i==2);if(current.size())return current;return {{ok?importedKit:1u,WD_BASE}};}
int g_story_key=0,CC_DOLL_MODEL=21,S_SKEL_UPDATE=1,S_BONE_ID_TO_IDX=2;
constexpr unsigned PERSCHAR_LUCIA=7,PERSCHAR_JASON=8;unsigned g_who_played=7;void reset_model_mesh(){}
struct {int editor_vk=116;bool imported_holds=false,imported_turns=false,imported_fingers=false;}g_cfg;
bool cc_key(int,int&){return key;}
bool cc_key(int,int&,bool){return key;}
bool g_load_black=false,g_load_screen=false;
double g_now=1;
unsigned g_load_over_gen=0;
enum class BodySwap{Off,On};
struct {BodySwap st=BodySwap::Off;double quiet_until=0;} g_bs;
struct {bool on=false;}g_subj;struct{bool open=false;}g_cc;
struct {double until=0;unsigned load=0,who=0;int vk=0;}g_story_open;
struct O{H a;uintptr_t p;double d;unsigned k;int i;bool b;};
std::vector<O>g_bs_orphans;
uintptr_t marked=0;
map<uintptr_t,int>g_editor_peds;
bool gameFront(){return front;}
bool in_load(){return load;}
unsigned long long ms=12000;
unsigned long long GetTickCount64(){return ms;}
bool bs_same(H a,H b){return a.i==b.i;}
bool propHeld=false,propSeen=true,propLinked=true,propStale=false;
int propCalls=0,propShows=0;
bool bs_armed(H h){assert(h.i==1);return propHeld;}
// How the game itself shows and hides things, as read from its code (0xB19CC0, 0x2083150, 0x1A33B30): one bit for each part of the game
// that may hide something, a thing is drawn only while all of them are set. SET_ENTITY_VISIBLE works on the bit of scripts, and goes on to
// what hangs on the thing at that moment, on a person as well (the log of two games of 25 December: "the hidden body lacks 00000004", and so
// did the pistol and the rifle the player had when the character was put on; what was made later did not). After a change of a body, and when a weapon comes into the hand, the game looks at what the person holds (0x19F1CD0): not drawn for a holder who
// is not drawn, else what the game wants to be seen of it. That is the bit HOLD. What is attached to a hidden body takes its bits over.
// A gun's class has a routine of its own for that (the game of 25 December: calling the one of persons for it was refused, "gave back
// 00000004 (0)"); SET_ENTITY_VISIBLE asks the class of the thing itself, so it works on both.
// Off for the older scenes below, which know one flag for the gun.
namespace game {
constexpr unsigned SCRIPT=2,HOLD=4,OTHER=14;
struct Mask{uintptr_t kind;uint32_t bits;};
struct Node{const Mask* note;const Node* next;};
struct Ent{alignas(8) uint8_t b[0xA0]{};Mask other{77,0},mask{0,~0u};Node nodes[2]{};vector<Ent*> children;Ent* parent=nullptr;unsigned shows=0;bool held=false,away=false;
 template<class T>T& at(unsigned o){return *reinterpret_cast<T*>(b+o);}
 bool drawn(){return at<uint32_t>(0x34)&1;}};
bool on=false,everyLook=false;int looked=0;uintptr_t cls[0x1E8/8]{},otherCls[0x1E8/8]{};
void show(uintptr_t,uint32_t,uint32_t,uint32_t);
void otherShow(uintptr_t,uint32_t,uint32_t,uint32_t){assert(false);}   // a gun's: nothing calls it by itself
Ent hero,doll,gun,magazine,phone,passenger;
}
uintptr_t g_base=0;
namespace game {
uintptr_t ptr(Ent& e){return &e==&hero?10:&e==&doll?20:reinterpret_cast<uintptr_t>(&e);}
void make(Ent& e,uint8_t kind,uint32_t id){
 e.children.clear();e.parent=nullptr;e.shows=0;e.held=e.away=false;e.mask={g_base+0x062E7A30,~0u};e.nodes[0]={&e.other,nullptr};e.nodes[1]={&e.mask,nullptr};
 e.at<uintptr_t>(0)=reinterpret_cast<uintptr_t>(kind==4?otherCls:cls);e.at<const Node*>(0x10)=e.nodes;e.at<uint8_t>(0x30)=kind;e.at<uint32_t>(0x34)=1;e.at<uint32_t>(0x9C)=id;}
void bit(Ent& e,uint32_t b,bool v,bool children){
 e.nodes[0].next=&e.nodes[1];  // the first time makes the mask
 if(v)e.mask.bits|=1u<<b;else e.mask.bits&=~(1u<<b);
 e.at<uint32_t>(0x34)=(e.at<uint32_t>(0x34)&~1u)|(e.mask.bits==~0u);
 if(children)for(auto* c:e.children)bit(*c,b,v,true);}
Ent* of(uintptr_t p){return p==10?&hero:p==20?&doll:reinterpret_cast<Ent*>(p);}
void show(uintptr_t p,uint32_t b,uint32_t v,uint32_t children){Ent* e=of(p);++e->shows;bit(*e,b,v,children);}
void look(Ent& who){++looked;for(auto* c:who.children)if(c->held){const bool want=who.drawn()&&!c->away;if(want!=c->drawn())bit(*c,HOLD,want,true);}}
Ent& thing(int h){return h==10?gun:h==11?phone:h==12?magazine:passenger;}
void person(Ent& who,bool v){bit(who,SCRIPT,v,true);look(who);}
void attach(Ent& c,Ent& to){
 c.parent=&to;to.children.push_back(&c);
 for(int b=0;b<32;++b)if(!(to.mask.bits>>b&1))bit(c,b,false,true);}
void hand(Ent& c,Ent& to){c.held=true;c.parent=&to;to.children.push_back(&c);look(to);}  // a weapon: it hangs there before the body is hidden
void drop(Ent& c){erase(c.parent->children,&c);c.parent=nullptr;}
void scene(){
 g_base=reinterpret_cast<uintptr_t>(&show)-0x00B19CC0;cls[0x1E0/8]=reinterpret_cast<uintptr_t>(&show);otherCls[0x1E0/8]=reinterpret_cast<uintptr_t>(&otherShow);
 make(hero,3,1);make(doll,3,2);make(gun,4,3);make(magazine,4,4);make(phone,4,5);make(passenger,3,6);attach(magazine,gun);on=true;everyLook=false;looked=0;}
}
// The game's record of what hangs on what, as read from its code (0x4FAA1E0): the thing it hangs on (+0x10), the offset (+0x50) and the
// turn (+0x60) it is placed with in every frame, and whether the link stands (+0x14C). SET / ATTACH writes them, tasks of a linked person
// change them (0x20AE5E0), nobody puts them back.
namespace linkage {
alignas(16) uint8_t record[0x240]{};
bool on=false,blocked=false,falls=true,hurt=true,stubborn=false;int cleared=0;
template<class T>T& at(unsigned o){return *reinterpret_cast<T*>(record+o);}
void set(float x,float y,float z,float degrees){
 float* p=&at<float>(0x50);float* q=&at<float>(0x60);p[0]=x;p[1]=y;p[2]=z;
 q[0]=q[1]=0;q[2]=std::sin(degrees*.00872664626f);q[3]=std::cos(degrees*.00872664626f);}
void made(){at<uintptr_t>(0x10)=10;at<uint8_t>(0x14C)=2;set(0,0,0,0);if(stubborn)set(0,0,0,90);}
void gone(){at<uint8_t>(0x14C)=0;}
// Somebody hits next to it: a person of the game's own answers with steps and a turn, unless it was told to answer to nothing.
void fight(){if(at<uint8_t>(0x14C)&&!blocked)set(-.085f,.035f,.02f,140.f);}
float angle(){return 114.59156f*std::acos(std::min(1.f,std::abs(at<float>(0x6C))));}
}
struct Site{uint32_t rva;vector<uint8_t> bytes;};
bool sites=true;
bool site_ok(const Site& s){assert(s.bytes.size()>=16);return sites&&s.bytes.size()<=32;}   // the real one (site_result) reads 32 bytes at most
template<class T>bool rd(uintptr_t a,T& v){
 for(unsigned o:{0u,0x10u,0x30u,0x34u,0x9Cu})for(auto* e:{&game::hero,&game::doll})if(a==game::ptr(*e)+o){memcpy(&v,e->b+o,sizeof v);return true;}
 if(a<0x10000)return false;
 memcpy(&v,reinterpret_cast<void*>(a),sizeof v);return true;}
bool wr_byte(uintptr_t a,uint8_t v){assert(a==10+0x34);game::hero.at<uint8_t>(0x34)=v;return true;}   // nothing but the player's own drawn flag is ever written
uintptr_t call_getter(uintptr_t fn,uintptr_t id){
 if(fn==g_base+0x050ED6C0)return linkage::on&&id==2?reinterpret_cast<uintptr_t>(linkage::record):0;
 if(fn==g_base+0x019F1CD0){assert(id==10);game::look(game::hero);return 0;}
 game::Ent* e=nullptr;for(auto* i:{&game::hero,&game::doll,&game::gun,&game::magazine,&game::phone,&game::passenger})if(i->at<uint32_t>(0x9C)==id)e=i;
 assert(e);
 if(fn==g_base+0x04F99DA0)return e->children.empty()?0:game::ptr(*e->children[0]);
 assert(fn==g_base+0x04F99DC0&&e->parent);auto& all=e->parent->children;auto i=find(all.begin(),all.end(),e)+1;return i==all.end()?0:game::ptr(**i);}
#undef __try
#undef __except
#define __try if(true)
#define __except(x) else if(false)
bool exists(H h){return h.i==1?alive:h.i==2?modelHere:h.i==9||h.i==10;}
uintptr_t ped_ptr_by_handle(H h){return 10*h.i;}
bool gt_ped_live(uintptr_t p){return (p==10&&alive)||(p==20&&modelHere);}
H entity_guid(uintptr_t p){for(int h=10;h<14;++h)if(p==game::ptr(game::thing(h)))return H{h};return H{int(p/10)};}
H real_player_ped(){return borrowed?H{2}:H{1};}
uintptr_t real_player_ptr(){return ped_ptr_by_handle(real_player_ped());}
int entity_model(H h){return h.i==2?CC_DOLL_MODEL:90;}
bool story_model(unsigned who,uintptr_t p){return who==g_who_played&&(who==7||who==8)&&p==10;}
int story_alpha(H h){assert(h.i==1);return alpha1;}
Vec coords_of(H){return Vec{1,2,3};}
bool site_ok(int){return true;}
bool bs_native_switching(){return swapNow;}
bool bs_ask(uint64_t){return cut;}
namespace bsn {enum{IS_PED_IN_ANY_VEHICLE=3,GET_VEHICLE_PED_IS_USING,GET_PED_IN_VEHICLE_SEAT,RESET_ENTITY_ALPHA,SET_ENTITY_COORDS_NO_OFFSET,IS_ENTITY_VISIBLE,IS_CUTSCENE_PLAYING,IS_ENTITY_DEAD,SET_ENTITY_VISIBLE,IS_PED_RAGDOLL};}
int bs_q(uint64_t what,H h){
 if(what==0x5C8A0210F5D85AB9ULL)return h.i==10;
 if(what==0xE152AEA6B1DF64D3ULL||what==bsn::IS_PED_RAGDOLL)return h.i==1;
 if(what==bsn::IS_ENTITY_VISIBLE&&game::on)return (h.i==1?game::hero:h.i==2?game::doll:game::gun).drawn();
 if(what==bsn::IS_ENTITY_VISIBLE&&h.i==10)return propSeen;
 if(what==bsn::IS_PED_IN_ANY_VEHICLE)return vehicle;
 if(what==bsn::IS_ENTITY_DEAD)return dead;
 if(what==bsn::IS_ENTITY_VISIBLE)return h.i==1?(visible&&!hold):childVis;
 assert(false);return -1;
}
namespace vise {using Vec3=Vec;
struct NativeCall{ H h{},first{};int v=0,res=0;vector<int> flags,ints;bool return_bool(){return res!=0;}
 void push_handle(H a){if(!h.i)first=a;h=a;}
 vector<uint64_t> args;
 void push_u64(uint64_t a){args.push_back(a);}
 void push_u32(uint32_t a){args.push_back(a);}
 void push_i32(int a){v=a;ints.push_back(a);}
 void push_vec3(Vec){}
 void push_bool(bool b){flags.push_back(b);}
 int return_i32(){return res;}
 H return_handle(){return H{res};}
 Vec return_vec3(){return Vec{};}
};}
namespace nat {enum {INSERT_OUTFIT_COLLECTION_ITEM=101,APPLY_INVENTORY_ITEM_TO_PED};}
vector<Item> queued;
bool refuse=false,stale=false,ready=true,full=true,applied=true;
int dresses=0,freed=0;
bool call(uint64_t op,vise::NativeCall& n){
 if(op==nat::INSERT_OUTFIT_COLLECTION_ITEM){
    assert(n.args[0]==333);
    if(unsigned(n.args[1])==118){queued.push_back({2001,7});queued.push_back({2002,8});}
    else queued.push_back({unsigned(n.args[1]),unsigned(n.args[1]>>32)});
    n.res=!refuse;return true;
 }
 if(op==nat::APPLY_INVENTORY_ITEM_TO_PED){
   assert(own&&n.h.i==2&&n.args[0]==111&&n.args[1]==222&&n.flags[0]==0&&!stale&&ready);
   ++dresses;if(applied)current=queued;n.res=applied;return true;
 }
 if(op==0x650F4A03C4C6F56CULL){assert(n.h.i==1&&!n.v);++propCalls;n.res=propStale&&propCalls%2==0?0:10;return true;}
 if(op==0x6B68FAC1EAB5C3ADULL&&n.first.i==10){assert(n.h.i==1);n.res=propLinked;return true;}
 if(op==bsn::SET_ENTITY_VISIBLE&&n.h.i>9&&game::on&&g_cfg.imported_holds){assert(hold&&n.flags[0]&&own);auto& e=game::thing(n.h.i);++e.shows;game::bit(e,game::SCRIPT,true,true);return true;}
 if(op==bsn::SET_ENTITY_VISIBLE&&n.h.i==10){assert(hold&&propLinked&&n.flags[0]&&own);++propShows;propSeen=true;if(game::on)game::bit(game::gun,game::SCRIPT,true,true);return true;}
 if(op==bsn::SET_ENTITY_VISIBLE){assert(own&&n.h.i==1&&n.flags.size()==1);if(!mayHide&&!n.flags[0])return false;hold=!n.flags[0];if(game::on)game::person(game::hero,!hold);}
 else if(op==0x54F86920946442C7ULL){assert(own&&n.h.i==1&&n.first.i==2&&n.flags==vector<int>({0,0,0,1})&&n.ints==vector<int>({-1,2}));linked=canAttach;++attachments;if(linked)linkage::made();}
 else if(op==0x6B68FAC1EAB5C3ADULL){assert(n.first.i==2&&n.h.i==1);n.res=linked;}
 else if(op==0x4071352C9B321629ULL){assert(own&&n.h.i==2);linked=false;++detaches;linkage::gone();}
 else if(op==0x5C09919CEC2DCB5DULL){assert(n.h.i==1);n.res=inventory;reads++;}
 else if(op==bsn::GET_VEHICLE_PED_IS_USING){assert(n.h.i==1);n.res=9;}
 else if(op==bsn::GET_PED_IN_VEHICLE_SEAT){assert(n.h.i==9&&n.v==-1);n.res=driver;}
 else if(op==bsn::RESET_ENTITY_ALPHA){assert(n.h.i==1);alpha1=255;}
 else if(op==0xE2618458F20896D4ULL){assert(n.h.i==1);alpha1=n.v;}
 else if(op==bsn::SET_ENTITY_COORDS_NO_OFFSET||op==0x0121BBE16337CEB2ULL){assert(n.h.i==2);poses++;}
 else assert(op==0x3CD34B701F635079ULL&&n.h.i==1);
 return true;
}
bool bs_in_maker(uintptr_t,unsigned){return own;}
int reveals=0,linkedReveals=0;
void bs_vis(H h,bool show){assert(h.i==2);if(show){if(linked)++linkedReveals;else ++reveals;}if(game::on)game::person(game::doll,show);}
void bs_col(H h,bool v){assert(h.i==2&&!v);}
void bs_maker_note(uintptr_t,unsigned){}
bool delete_ped_checked(H& h){assert(h.i==2&&!borrowed);deleted++;return true;}
vector<string> lines;
void logf(const char* f,...){char t[600];va_list a;va_start(a,f);vsnprintf(t,sizeof t,f,a);va_end(a);if(linkage::on)lines.push_back(t);}
int said(const char* what){int n=0;for(auto& l:lines)n+=l.find(what)!=string::npos;return n;}
std::string st_hook_install(){return "";}
void st_hook_attach(){}
namespace nat{enum{FREEZE_ENTITY_POSITION,SET_ENTITY_INVINCIBLE};}
void ent_call(uint64_t what,H h,int v){
 assert(own&&h.i==2);
 if(what==0x9268240B607556B2ULL)linkage::blocked=v;
 else if(what==0xA95AB1D54ED7C88FULL)linkage::falls=v;
 else if(what==nat::SET_ENTITY_INVINCIBLE)linkage::hurt=!v;
 else assert(what==nat::FREEZE_ENTITY_POSITION);}
void bs_clear_tasks(H h){assert(own&&h.i==2&&!linked);++linkage::cleared;}
// The finished bodies: the hips of the player at 0, those of the model where the link's numbers put them.
struct StSkel{uintptr_t obj=0;};struct StV4{float x=0,y=0,z=0,w=0;};
int S_SKEL_WORLD_POS=3,S_SKEL_WORLD_ROT=4;
bool st_open(uintptr_t e,StSkel& s){s.obj=e;return linkage::on;}
unsigned st_bone_id(const char* n){assert(!strcmp(n,"skel_pelvis"));return 7;}
int un_bone_idx(uintptr_t,unsigned id){return id==7?3:-1;}
bool st_world_pos(uintptr_t e,int,StV4& v){v={};if(e==20&&linked){const float* p=&linkage::at<float>(0x50);v={p[0],p[1],p[2],0};}return true;}
bool st_world_rot(uintptr_t e,int,StV4& v){v={0,0,0,1};if(e==20&&linked){const float* q=&linkage::at<float>(0x60);v={q[0],q[1],q[2],q[3]};}return true;}
unsigned bs_lists_of(H h,unsigned k){assert(k==3&&h.i==1);return hold?15:7;}
int bs_untake(H h,unsigned k,uint8_t keep){assert(h.i==1&&k==3&&keep==247);hold=false;++releases;if(game::on)game::person(game::hero,true);return 1;}
uintptr_t vis_part(uintptr_t s){return s==10&&canQuery?1:0;}
namespace model_pose{ struct Counter {unsigned x=0;unsigned load(){return x;}void operator=(unsigned a){x=a;}}count,faults,captures,repeats,fallbacks,interpolated;
 void stop(){}bool sample(uintptr_t a,uintptr_t b){assert(a==10&&b==20);return valid;} }
namespace outfits{bool tick(uint64_t);bool matches(const vector<Item>&);void clear();}
#include "characters/model_view.inc"
#include "model_outfit_fixture.hpp"
#include "characters/model_outfit.inc"

int main(){
 using namespace visual;
 auto start=[](){marked=20;g_editor_peds[20]=0;
    assert(begin({1},{2},20,8,3));assert(live());
    uintptr_t actor=0; // delivery clears the module's transient pointer
    if(marked&&!actor){g_editor_peds.erase(marked);marked=0;}
    assert(g_editor_peds.count(20)==1&&marked==0);assert(alpha1==255);model_pose::count=4;ms+=12;assert(tick());assert(hold&&alpha1==255);};
 auto end=[](){assert(!live()&&!hold&&alpha1==255&&real_player_ptr()==10&&inventory==7&&!g_editor_peds.count(20));};
 assert(!begin({1},{1},10,8,3));
 assert(!begin({1},{2},10,8,3));
 valid=false;assert(begin({1},{2},20,8,3));assert(alpha1==255);ms+=2100;tick();end();assert(deleted==1);valid=true;
 start();
 auto sample=[](){ms+=130;model_pose::count=model_pose::count.load()+1;assert(tick()&&live()&&hold);};
 propHeld=true;sample();assert(propShows==0);
 propSeen=false;propLinked=false;sample();assert(propShows==0);
 propLinked=true;vehicle=1;sample();assert(propShows==0);vehicle=0;
 propCalls=0;propStale=true;sample();assert(!propShows);propStale=false;
 sample();assert(propShows==1&&propSeen);sample();assert(propShows==1);
 propSeen=false;sample();propSeen=false;sample();assert(propShows==2);
 propHeld=false;
 int before=poses;assert(linked);for(int i=0;i<18000;i++){
   ms+=20;model_pose::count=5+i;vehicle=(i/80)%2;driver=vehicle?1:0;
   assert(tick()&&live()&&hold&&alpha1==255&&seat({1})==vehicle&&inventory==7);
 }
 assert(poses==before);driver=3;vehicle=1;assert(seat({1})==2);vehicle=0;
 key=true;ms+=30;tick();key=false;end();assert(deleted==2&&g_story_open.who==PERSCHAR_LUCIA);
 g_who_played=PERSCHAR_JASON;start();key=true;ms+=30;tick();key=false;end();assert(g_story_open.who==PERSCHAR_JASON);
 g_who_played=9;assert(!begin({1},{2},20,8,3));g_who_played=7;
 start();dead=true;tick();dead=false;end();
 start();swapNow=true;tick();swapNow=false;end();
 start();cut=true;tick();cut=false;end();
 start();g_load_black=true;ms+=500;tick();g_load_black=false;g_load_over_gen++;tick();end();
 start();ok=false;ms+=900;tick();ok=true;end();
 start();own=false;ms+=3200;tick();own=true;end();assert(g_bs_orphans.size()==1);
 start();ms+=2100;tick();end();
 start();alpha1=120;leave("external visibility");assert(alpha1==120);alpha1=255;end();
 start();front=false;ms+=2700;assert(tick()&&live());front=true;ms+=5000;assert(tick()&&live());leave("shutdown");end();assert(deleted==11);
 start();g_editor_peds.erase(20);ms+=800;tick();end();assert(deleted==12);
 assert(releases==1);
 start();linked=false;ms+=800;tick();assert(live()&&!view.linked);leave("detach");end();
 canAttach=false;start();assert(!linked&&live());ms+=100;before=poses;tick();assert(poses>before);leave("no attach");end();canAttach=true;
 start();own=false;key=true;tick();key=false;own=true;end();assert(releases==2);
 start();key=true;ms+=16;tick(true);key=false;assert(live()&&hold);leave("studio test");end();
 start();childVis=false;ms+=800;tick();assert(live()&&linked&&linkedReveals==1);
 childVis=true;before=poses;ms+=52;tick();assert(live()&&linked&&poses==before);leave("kept link");end();
 start();childVis=false;ms+=800;tick();assert(linked&&linkedReveals==2);
 ms+=52;tick();assert(live()&&!linked&&reveals==1);
 ms+=32;childVis=true;tick();assert(live()&&hold&&reveals==1);leave("resumed");end();
 start();childVis=false;ms+=800;tick();ms+=52;tick();assert(live()&&reveals==2);
 ms+=350;tick();childVis=true;end();
 start();childVis=false;ok=false;ms+=800;tick();ok=childVis=true;end();assert(reveals==2);
 start();hold=false;ms+=800;tick();end();
 mayHide=false;assert(begin({1},{2},20,8,3));model_pose::count=3;ms+=100;tick();end();mayHide=true;
 canQuery=false;assert(begin({1},{2},20,8,3));model_pose::count=3;ms+=100;tick();end();canQuery=true;
 assert(begin({1},{2},20,8,3));hold=true;model_pose::count=3;ms+=100;tick();assert(!live()&&hold);hold=false;end();
 propHeld=true;propSeen=false;start();sample();assert(propShows==2);leave("pre-existing hide");end();
 propHeld=false;start();
 {
    using namespace outfits;
    string msg;int sel=0;
    auto press=[&](int action,int arg=0){assert(act(action,arg,msg,sel));};
    auto wear=[&](int k,int arg){press(Browse,k);press(Try,arg);assert(busy());sample();sample();sample();};
    CcView viewBefore;rows(viewBefore);assert(viewBefore.n>0);
    press(Browse,0);assert(camera==1&&state.catalog.size()==19);press(More,16);assert(state.offset==16);
    press(Source,2);assert(state.catalog.size()==1&&state.catalog[0].item.h==201);
    press(Source,1);assert(state.catalog.size()==18);
    press(Variants,5);assert(state.catalog.size()==2&&label(state.catalog[0],true)=="Jacket");
    assert(label(state.catalog[1],false)=="Green"&&family(105)!=family(107));press(Back);press(Variants,0);
    assert(state.catalog.size()==2&&state.catalog[1].item.v==88);
    press(Back);assert(state.catalog.size()==18);
    press(Browse,17);assert(camera==0);remember(2);press(Browse,0);assert(camera==1);
    press(Browse,17);assert(camera==2);press(Browse,0);press(More,16);
    CcView viewAfter;rows(viewAfter);assert(viewAfter.n>3);
    press(Browse,31);assert(state.catalog.empty());
    wear(0,0);assert(dresses==1&&matches(current)&&state.current.size()==1);
    wear(1,20);assert(state.current.size()==2&&current.back().h==120);
    wear(17,21);assert(state.current.size()==3&&dresses==3);
    std::reverse(current.begin(),current.end());sample();assert(matches(current));
    wear(1,20);assert(state.current.size()==2&&current.back().h==121);
    auto before=current;
    refuse=true;wear(1,20);refuse=false;
    full=false;wear(0,1);full=true;
    stale=true;wear(0,2);stale=false;
    assert(current==before&&dresses==4&&!busy());
    press(Browse,0);press(Try,1);sample();g_bs_sv=true;sample();g_bs_sv=false;
    assert(current==before&&!busy()&&dresses==4);
    ready=false;press(Try,1);sample();sample();assert(busy());
    state.expires=ms;sample();ready=true;assert(!busy()&&current==before);
    applied=false;wear(0,0);applied=true;assert(!busy()&&current==before);
    press(RemoveAll);sample();sample();sample();assert(current.size()==1&&matches(current));
    press(Try,0);sample();int releasesBefore=freed;leave("switch");end();
    assert(!busy()&&state.current.empty()&&freed==releasesBefore+1);
    current.clear();start();press(Browse,0);press(Variants,0);press(Try,WD_XARG);
    sample();sample();sample();assert(!busy()&&current.back().v==88);
    press(RemoveAll);sample();sample();sample();assert(current.size()==1);
    assert(!state.stack);
    press(Stack);
    for(bool reverse:{false,true}){
        wear(reverse?4:1,reverse?22:20);wear(reverse?1:4,reverse?20:22);
        assert(state.current.size()==2&&current.size()==3&&matches(current));
        wear(4,22);assert(state.current.size()==1&&current.size()==2&&current.back().h==120);
        wear(1,20);assert(state.current.empty()&&current.size()==1);
    }
    assert(state.stack);
    for(bool layered:{true,false}){
        assert(state.stack==layered);
        wear(0,0);wear(0,1);assert(state.current.size()==1&&current.back().h==101);
        wear(1,20);wear(0,0);assert(state.current.size()==2&&current.back().h==100);
        wear(0,0);assert(state.current.size()==1&&current.back().h==120);
        wear(1,20);assert(state.current.empty());press(Stack);
    }
    puts("PASS imported outfit shares a slot across shirt and jacket, either order, independent removal");
    g_wd_kits[18].items={2001,2002};wear(0,18);assert(current.size()==3&&matches(current));
    auto good=current;current.back().v++;assert(!matches(current));current=good;
    press(RemoveAll);sample();sample();sample();
    g_wd_kits[18].items={2001};wear(0,18);assert(current.size()==1&&!busy());
    press(Browse,0);model_mesh::tex=0;
    auto prior=dresses;wear(0,0);assert(prior==dresses&&!busy());
    model_mesh::tex=5;press(Try,0);sample();sample();
    assert(state.phase==Confirm);model_mesh::tex=8;sample();assert(busy());
    state.expires=ms;ms+=130;tick();end();assert(!busy());current.clear();
    printf("PASS wardrobe preview, accessory stacking, category conflicts, stale, save, timeout, decline, removal and switch.\n");
 }
 printf("PASS held object visibility, stale handles, detached, pre-hidden and vehicle exclusions.\n");
 {
    using namespace game;
    function<void()> before;
    auto put=[&](bool way){   // the character goes on with the gun in the hand
        scene();linkage::on=true;lines.clear();g_cfg.imported_holds=way;propHeld=true;propLinked=true;propCalls=propShows=0;
        attach(doll,hero);hand(gun,hero);attach(passenger,hero);if(before)before();
        start();assert(!hero.drawn());sample();
        ms+=800;sample();sample();assert(doll.drawn()&&!hero.drawn());
    };
    auto off=[&](){leave("held");end();assert(hero.drawn());linkage::on=false;};
    auto hides=[&](){return said("the game hides it again and again");};
    // as in 0.42.7: a gun that is in the hand by then is shown once, with the bit of scripts; at its next look at the hands the game takes the
    // other bit away, and asking for the first one again does not help: "reveal=1 visible=0"
    put(false);assert(propShows==1&&gun.drawn());look(hero);for(int i=0;i<9;++i)sample();
    assert(propShows==2&&!gun.drawn()&&!magazine.drawn()&&gun.mask.bits==~(1u<<HOLD)&&!said("MODEL holds"));off();assert(gun.drawn()&&magazine.drawn());
    // imported_holds=1: the gun was there when the body was hidden, so it lacks the bit of the body
    put(true);assert(hero.mask.bits==~(1u<<SCRIPT)&&!propShows&&gun.drawn()&&magazine.drawn()&&gun.shows==1);
    assert(!passenger.drawn()&&!passenger.shows&&!doll.shows);                                         // no person is ever touched, as in 0.42.7
    int asked=looked;for(int i=0;i<50;++i)sample();assert(looked==asked&&gun.drawn()&&!hero.drawn()&&!hides());   // once is enough
    look(hero);assert(!gun.drawn());sample();assert(gun.drawn()&&looked==asked+2);                     // the game looked again, for another reason
    gun.away=true;look(hero);assert(!gun.drawn());sample();assert(!gun.drawn());                       // put away: the game's own decision counts
    for(int i=0;i<8;++i)sample();gun.away=false;sample();assert(gun.drawn()&&magazine.drawn());        // the arm comes up: seen as soon as the game means it
    gun.away=true;propHeld=false;look(hero);for(int i=0;i<40;++i)sample();assert(!gun.drawn());
    asked=looked;for(int i=0;i<200;++i)sample();assert(looked==asked);                                 // on the back, for good: nothing is asked any more
    gun.away=false;propHeld=true;sample();sample();assert(gun.drawn());
    // a game that takes it away at every look of its own: asked once a second from the twelfth time on, and the log says so
    for(int i=0;i<40;++i)sample();asked=looked;for(int i=0;i<100;++i){look(hero);sample();}assert(hides()==1&&looked-asked<100+12+14&&live()&&hold);
    for(int i=0;i<40;++i)sample();assert(gun.drawn());
    // a gun that is made while the character is on lacks the second bit only
    drop(gun);sample();make(gun,4,3);make(magazine,4,4);attach(magazine,gun);hand(gun,hero);assert(gun.mask.bits==~(1u<<HOLD));sample();sample();assert(gun.drawn()&&magazine.drawn()&&!gun.shows);
    // what is attached to a body that is hidden already takes the body's bits over: these the thing gets back by itself
    attach(phone,hero);assert(!phone.drawn());sample();assert(phone.drawn()&&phone.shows==1);         // what comes into the hand later
    bit(phone,OTHER,false,true);sample();assert(!phone.drawn()&&phone.shows==1);                       // what the game hides for another reason stays hidden
    bit(phone,OTHER,true,true);assert(phone.drawn());drop(phone);
    make(phone,4,7);bit(hero,OTHER,false,false);attach(phone,hero);sample();sample();                  // another bit, on a class with a routine of its own: not called
    assert(!phone.drawn()&&phone.shows==1&&phone.mask.bits==~(1u<<OTHER));bit(hero,OTHER,true,false);drop(phone);sample();
    bit(gun,SCRIPT,false,true);sample();assert(gun.drawn()&&magazine.drawn()&&gun.shows==1);            // hidden again: back again
    for(int i=0;i<40;++i){bit(gun,SCRIPT,false,true);sample();}assert(gun.shows==12&&!gun.drawn());     // ... not for ever
    bit(gun,SCRIPT,true,true);drop(gun);sample();attach(gun,hero);sample();assert(gun.drawn()&&gun.shows==13); // taken into the hand once more
    doll.at<uint32_t>(0x34)&=~1u;drop(gun);attach(gun,hero);gun.shows=0;held::forget();ms+=20;showHeld(view,ms);assert(!gun.shows&&!gun.drawn());
    doll.at<uint32_t>(0x34)|=1;sample();assert(gun.drawn()&&magazine.drawn());                         // not before the character itself is drawn
    off();assert(gun.drawn()&&magazine.drawn());
    // a thing that a script had hidden before the character was put on stays hidden, whatever hangs on it; the gun beside it does not
    before=[&]{attach(phone,hero);bit(phone,SCRIPT,false,true);};put(true);assert(gun.drawn()&&!phone.drawn()&&!phone.shows);
    for(int i=0;i<40;++i)sample();assert(!phone.drawn()&&!phone.shows&&gun.shows==1);
    drop(phone);sample();make(phone,4,5);attach(phone,hero);sample();assert(phone.drawn());drop(phone);before=nullptr;off();   // another one of its place is not meant
    // two characters one after the other, the guns in between with the player: the second one shows them as the first one did
    put(true);assert(gun.drawn());off();assert(gun.drawn()&&magazine.drawn());put(true);assert(gun.drawn()&&magazine.drawn());off();
    scene();g_cfg.imported_holds=false;on=false;propHeld=false;
 }
 printf("PASS what hangs on the hidden body is drawn with imported_holds=1, and is not with 0, as in 0.42.7.\n");
 {
    using namespace linkage;
    auto put=[&](bool way){
        game::scene();linkage::on=true;stubborn=false;blocked=false;falls=hurt=true;cleared=0;lines.clear();g_cfg.imported_turns=way;
        start();sample();ms+=800;sample();sample();attachments=0;
        assert(said("MODEL link: at the start 0 mm and 0 degrees off")==1&&said("MODEL link: ")==1&&angle()<1.f);
    };
    auto off=[&](){leave("turned");end();linkage::on=false;game::on=false;};
    auto wait=[&](int looks){for(int i=0;i<looks;++i)sample();};   // 0.13 seconds each
    // as in 0.42.7: what the fight left stays for as long as the character is on, the log now says so
    put(false);assert(!blocked&&falls&&hurt);fight();wait(300);
    assert(angle()>139.f&&!attachments&&!cleared&&said("MODEL link: the game moved it, now 94 mm and 140 degrees off (player in a fight 1, model falls 0)")==1);
    assert(said("MODEL link: the game")==1&&said("MODEL body: stands apart from the player's own, 94 mm and 140 degrees")==1&&!said("made anew"));
    set(0,0,0,0);wait(20);assert(said("MODEL link: the game put it back")==1&&said("MODEL body: is on the player's own")==1);off();
    // imported_turns=1: it does not answer to the fight at all
    put(true);assert(blocked&&!falls&&!hurt);fight();wait(300);assert(angle()<1.f&&!attachments&&said("MODEL link: ")==1&&!said("MODEL body"));
    // ... and when the game moves it all the same, it is linked anew, once, and is still told to answer to nothing
    blocked=false;fight();assert(angle()>139.f);wait(1);
    assert(angle()<1.f&&attachments==1&&cleared==1&&blocked&&linked&&said("MODEL link made anew, try 1, linked=1")==1);
    wait(300);assert(attachments==1&&cleared==1&&said("MODEL link: ")==3&&!said("MODEL body"));   // moved, put back, nothing more
    set(.004f,0,0,1.f);wait(100);assert(attachments==1);                                              // what cannot be seen is left alone
    for(int i=0;i<9;++i){blocked=false;fight();wait(100);}assert(attachments==10&&live()&&linked);    // now and then: every time
    off();
    // a game that never lets it be right again: six tries, then the model is placed without the link, as when the game refuses the link
    put(true);stubborn=true;blocked=false;fight();const int placed=poses;wait(300);
    assert(attachments==6&&!linked&&live()&&hold&&poses>placed+500&&said("made anew")==7&&said("made anew, try 7, linked=0")==1);off();
    // numbers that were never right are no reason for anything: this build of the game may mean something else with them
    game::scene();linkage::on=true;stubborn=true;blocked=false;lines.clear();start();attachments=0;wait(100);assert(!attachments&&said("MODEL link: ")==1);off();
    // the record of something that hangs on another thing, or a game that is not the one the numbers were read from: nothing
    put(true);blocked=false;fight();at<uintptr_t>(0x10)=30;wait(20);assert(!attachments);off();
    g_cfg.imported_turns=false;stubborn=false;
 }
 printf("PASS a model that a fight turned around on the player is put right with imported_turns=1, and stays so with 0, as in 0.42.7.\n");
 printf("PASS 18000 simulated ticks, signed driver seat -1, passenger, original inventory, F5, loss of model or pose, shutdown and ownership changes. %d inventory reads, %d model transform operations.\n",reads,poses);
}
