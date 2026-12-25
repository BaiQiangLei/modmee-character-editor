"""A game saved in bed starts in bed: the look, the copied head and the size go on there too (#80, bed_look.inc), and a
person whose request went with a load is asked for again at once (creator.inc hold_outfit).

Players' logs: a look still on its way when the bed began came 38.6 s and 31.9 s later, after getting up; a person who
left memory with the load was not asked for again as long as Lucia lay in bed (9.9 s and 7.7 s). Compiled from the source:
the bed's slot and its outfit (dressgate.inc), the place in the tick where everything stops in bed, the step that waits
for the person, Lucia's request after a load, and the request for a copied head or Jason's look. The game is a stand-in: a
load drops every request, a person comes in a while after one, and a piece goes on only while its person is in memory.
Run python3 tests/bed_look.py.
"""
import _sleep_in
import wheel
from _group import stand_in

src, gate, section = wheel.src, wheel.gate, wheel.section
plugin, editor, wear, bodies = [(src / n).read_text() for n in ("plugin.cpp", "creator.inc", "wear_ui.inc", "body_presets.inc")]
new = (src / "bed_look.inc").exists()


def fn(text, start):
    return section(text, start, "\n}\n") + "\n}\n"


code = wheel.head + r"""
#include <cstdarg>
#include <cstring>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include "core/redress.hpp"
constexpr size_t GT_MAX=255;
constexpr uint32_t SLEEPWEAR=0x5a5a0001,COAT=0x5a5a0002,CHOSEN=0xc3705dc9,STOCK=0x02b84ee7;
constexpr uint32_t LOOK_HEAD=0x7283cce7,COPY_HEAD=0xda41b1ae,HIS_HEAD=0x71DD78B8,HIS_COPY=0x728FEDF0;
constexpr uint32_t COPY_TORSO=0x4a597a36,COPY_LEGS=0x00028212,HAIR_OF=0x5a5a0003;
constexpr uint64_t ANDY=0xA11,NICOLE=0xB22,BRIAN=0xC33,DARREN=0xD44,EVE=0xE55,FAY=0xF66,DEFAULT_SOURCE_MODEL=1;
constexpr uint32_t KIT=0x77,STREET=0x1234,INVALID_MODEL_ID=0x3FFFFF;
constexpr uint16_t MODEL_REQUEST_INDEX_MASK=0x3FFF;
constexpr float SRC_MIN_STATURE=1.3f,CC_MIN_SIZE=.8f,CC_MAX_SIZE=1.25f;
double g_now=10;
bool telling=false;
int lines_again=0;
void logf(const char* f,...){
    char b[700];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);
    if(strstr(b,"put together once more"))++lines_again;
    if(telling)printf("       [%.2f] %s\n",g_now,b);
}
void gt_say(const char*,...){}
uint32_t wd_slot(uint32_t){return 0;}
int wd_kind_of(uint32_t h){return h==SLEEPWEAR?11:h==COAT?10:h==CHOSEN||h==STOCK||h==HAIR_OF?31:-1;}
bool wd_full_body(int){return false;}
bool ol_clothing(uint32_t h){return is_wearable(h);}
struct Config{bool sleep_look=true,shape=true,enabled=false,frame=true,capture_shape=true,dress_gate=true,bed_look=true,hold_again=true,rest_sliders=true;
              uint64_t src_model=ANDY,head_model=0;uint32_t src_kit=KIT,source_kit=0;}g_cfg;
bool look_wanted(){return g_cfg.enabled;}  // look_given_up.inc: tests/look_given_up.py
struct{bool on=false,open=false;}g_cc,g_pe,g_subj;
bool g_bs_on,g_game_cut,g_load_screen,g_load_now,g_gt_on=true,g_shape_ok=true,g_wear_ok=true,g_wd_extra_done=true;
uint32_t g_who_played,g_cc_who,g_load_over_gen=3,g_wd_gen=4;
uintptr_t played=11;
uintptr_t real_player_ptr(){return played;}
uintptr_t player_ptr(){return played;}
uint32_t gt_who_of(uintptr_t){return g_who_played;}
bool story_model(uint32_t,uintptr_t p){return p!=0;}
bool who_fresh(){return true;}
bool story_saving(){return false;}
bool un_manual_on(){return false;}
void rest_played(){}

// ---- the game's memory: what was asked for, and who has come
struct IdOut{uint32_t v[4]{};};
std::map<uint64_t,double> requests;  // person -> when the request that still counts was made
std::set<uint64_t> never;
double person_needs=1;
int asks=0;
bool here(uint64_t m){const auto i=requests.find(m);return i!=requests.end()&&!never.count(m)&&g_now-i->second>=person_needs;}
void ask(uint64_t m){++asks;requests.try_emplace(m,g_now);}
uint32_t model_id_of(uint64_t m){return uint32_t(m);}
std::vector<std::pair<uint32_t,bool>> model_outfits(uint64_t){return {{KIT,true}};}
bool model_outfit_id(uint32_t id,uint32_t kit,IdOut& o){o.v[0]=id,o.v[1]=kit;return true;}
uint16_t request_model_wearing(uint32_t id,const IdOut&){static uint16_t n=0;ask(id);return ++n;}
bool model_outfit_loaded(uint32_t id,const IdOut&){return here(id);}
void request_model(uint64_t m){ask(m);}
bool model_loaded(uint64_t m){return here(m);}
void ol_word_drop(uint16_t& w){w=0;}
uint64_t owner_of(uint32_t h){return h==LOOK_HEAD?ANDY:h==COPY_HEAD?NICOLE:h==HIS_HEAD?BRIAN:h==HIS_COPY?DARREN:h==COPY_TORSO||h==COPY_LEGS?EVE:h==HAIR_OF?FAY:0;}
bool lent(const List& l){return std::all_of(l.begin(),l.end(),[](auto& i){return !owner_of(i.h)||here(owner_of(i.h));});}

// ---- collections and outfits
std::map<uint32_t,List> colls;uint32_t coll_next=1;
uint32_t coll_new(){colls[++coll_next]={};return coll_next;}
bool coll_valid(uint32_t c){return c!=0xFFFFFFFF&&colls.count(c);}
bool coll_insert(uint32_t c,uint32_t h,uint32_t v){if(owner_of(h)&&!here(owner_of(h)))return false;colls[c].push_back({h,v});return true;}
void coll_release(uint32_t c){colls.erase(c);}
bool internal_request(uint32_t){return true;}
uint32_t g_pending=0xFFFFFFFF;
struct Regs{uintptr_t rcx=11;const uint8_t* given=nullptr;};
using GtRegs=Regs;
struct GtOut{uint8_t look[12]={};List want;double used=0,at=0;uint32_t who=0;};
std::vector<GtOut> g_gt_outs;
int g_gt_cur=-1,g_gt_pend=-1;
uint32_t g_gt_done=0,g_gt_left=0;
std::atomic<uint32_t> g_gt_seen_seq{0},g_story_dresses{1};
struct GtCopy{int cur=-1;int done=0;}a_copy;
GtCopy* gt_copy_of(uintptr_t,bool){return &a_copy;}
int gt_out_find(const List& w){for(size_t i=0;i<g_gt_outs.size();++i)if(g_gt_outs[i].want==w)return int(i);return -1;}
int gt_out_make(const List& w,void*){
    if(!lent(w))return -1;  // a piece the game refuses now
    GtOut o;o.want=w;o.at=g_now;const uint32_t id=uint32_t(1000+g_gt_outs.size());memcpy(o.look,&id,4);g_gt_outs.push_back(o);return int(g_gt_outs.size())-1;
}
const GtOut* ours(const uint8_t* look){for(auto& o:g_gt_outs)if(!memcmp(o.look,look,12))return &o;return nullptr;}
int gt_fits_raw(const uint8_t* look,uint64_t,uint64_t*){auto* o=ours(look);return o&&lent(o->want)&&g_now-o->at>=.1?1:0;}
bool gt_read_raw(const uint8_t* look,Item* raw,uint32_t* n){auto* o=ours(look);if(!o)return false;std::copy(o->want.begin(),o->want.end(),raw);*n=uint32_t(o->want.size());return true;}
redress::Echo g_gt_echo;
void gt_hand(GtRegs* r,const uint8_t* look){r->given=look;}
struct Ped{bool valid()const{return true;}};
Ped real_player_ped(){return {};}
Ped player_ped(){return {};}
bool exists(Ped){return true;}
List worn;
List capture(Ped){return worn;}
int applied=0;
bool apply_request(Ped,std::pair<uint64_t,uint64_t> req){
    uint8_t look[12];memcpy(look,&req.first,8);memcpy(look+8,&req.second,4);
    const auto* o=ours(look);assert(o&&lent(o->want));
    ++applied;worn=o->want;return true;
}
struct Street{List pieces;};
std::map<uint32_t,Street> g_gt_game;
List slot_items{{SLEEPWEAR,7},{STOCK,story_body::base}};
std::vector<Item> orig_stored(uint32_t,uint32_t){return slot_items;}

// ---- what the player chose: a whole look, a copied head, a size, a hair
using Dofs=std::vector<std::pair<uint32_t,float>>;
struct Face{uint64_t model=0;uint32_t head=0;bool on()const{return model!=0;}};
struct WearSet{
    std::map<int,List> kinds,was;Face face;
    bool has(int k)const{return kinds.count(k)!=0;}
    bool empty()const{return kinds.empty()&&was.empty()&&!face.on();}
}g_wear;
struct WdExtra{uint64_t model=0;};
const WdExtra* wd_extra(uint32_t h){static const WdExtra x{FAY};return h==HAIR_OF?&x:nullptr;}  // a hairstyle that is somebody's own
const void* wd_find(uint32_t){return nullptr;}
""" + section((src / "wear.inc").read_text(), "struct WdOwner {", "std::map<uint64_t, WdOwner> g_wd_owner;") + r"""
std::map<uint64_t,WdOwner> g_wd_owner;
void wd_owner_in(uint64_t){}
bool fc_checked(const Face&){return true;}
bool look_shown(){return g_who_played==PERSCHAR_LUCIA&&g_cfg.enabled;}
int cc_look_now(){return look_shown()?0:-1;}
bool fc_on_looks(){return false;}
struct{bool loaded=true,on=false,kill=false;uint32_t who=PERSCHAR_JASON,kit=KIT;uint64_t model=0;List items;Dofs dofs;}g_ol;
bool ol_on(){return g_ol.on;}
bool ol_busy(){return false;}
bool ol_copy_delete(const char*){return true;}
void ol_load(uint32_t){}
""" + stand_in("group_kits_of", "group_kit_of", "group_read_of") + section(
    editor, "struct OutfitHold {", "// An outfit asked for only to try it") + fn(
    wear, "int wd_hold_set(const WearSet& w)\n") + fn(wear, "int wd_hold_look(uint32_t who)\n") + fn(
    wear, "bool wd_face_ready(const facecopy::Face& f)\n").replace("facecopy::", "") + "namespace body_preset {\n" + section(
    bodies, "bool resident(uint64_t m)", "\n") + "\n}\n" + r"""
// ---- the look machine's own state, and its steps
struct SpawnTask{};
namespace vise{struct NativeHandle{uint64_t lo=0,hi=0;};}
""" + section(plugin, "enum class Stage {", "bool g_applied_once = false") + r"""
uint16_t g_head_word=0;uint32_t g_head_id=0;IdOut g_head_outfit{};
bool head_on(){return false;} bool head_step(){return true;} bool head_resident(){return true;}
bool src_default(){return g_cfg.src_model==DEFAULT_SOURCE_MODEL;}
double g_keep_next=0,g_lost_at=-1,g_src_since=0;int g_back_gen=0,g_fail_streak=0;
std::set<uint32_t> g_nostick,g_stuck;std::string g_last_want_dump;std::vector<int> g_want_recent;
bool g_shape_tried=false,g_capture_done=false;float g_src_frame=0;
Dofs* g_shape_base=nullptr;
struct PersonRead{uint64_t model=0;float stature=0,frame=0;List items;Dofs dofs;bool sure=false;};
bool person_load(uint64_t,PersonRead&,std::string* =nullptr){return false;}
bool src_adult(const List&,uintptr_t,uint64_t,std::string&,float){return true;}
bool body_side(uint32_t){return true;}
void complete_look_legs(uint64_t,List&){} void save_shape(){} void look_save(){} void src_head_from(const List&){} void ini_set(const char*,const char*){}
std::string look_path;const std::string& look_file(){return look_path;} void DeleteFileW(const char*){}
int fails=0,rounds=0,copies=0;
void become_fail(const char*){++fails;g_cfg.enabled=false;}
bool look_kept=true;  // the look file of an earlier start
List body(uint32_t who,uint32_t head,uint32_t hair){
    List l;
    const auto put=[&](const auto& parts){for(auto& p:parts)if(p.place!=story_body::hair)l.push_back({p.place==story_body::head?head:p.h,p.variant});};
    if(who==PERSCHAR_LUCIA)put(story_body::lucia);else put(story_body::jason);
    if(hair)l.push_back({hair,story_body::base});
    return l;
}
bool look_load(){if(!look_kept)return false;g_src_items=body(PERSCHAR_LUCIA,LOOK_HEAD,CHOSEN);g_src_dofs={{7,.5f}};g_src_frame=1.04f;return true;}
""" + section(plugin, "bool src_resident()\n", "// Puts the items in; returns how many") + fn(plugin, "bool wait_model_step(bool early = false)\n") + r"""
// ---- sizes and body values
std::map<uintptr_t,float> size_of;std::map<uintptr_t,const Dofs*> values_of;
float g_cc_size=0,g_other_size=0,g_other_want=0,g_lucia_w1=0,g_lucia_w2=0;
uintptr_t g_frame_ped=0,g_other_frame_ped=0;int g_frame_rewrites=0;double g_frame_check_at=0;
float cc_frame(float f){return g_cc_size>0?g_cc_size:f;}
float cc_other_frame(float base){return g_cc_size>0?g_cc_size:base;}
bool frame_set(uintptr_t p,float want,float* a=nullptr,float* b=nullptr){if(a)*a=size_of[p]-1;if(b)*b=size_of[p]-1;size_of[p]=1+want;return true;}
void do_shape(uintptr_t p){values_of[p]=g_shape_base;}
""" + fn(plugin, "void frame_apply(uintptr_t ped)\n") + r"""
// ---- the gate
uint32_t own_head(uint32_t who){return who==PERSCHAR_LUCIA?0x144e6ee3:0x1ffa54dc;}
List gt_compose(uint32_t who,const List&){  // as the source: the whole look, else the own body with the copied head once it is there
    if(who==PERSCHAR_JASON&&ol_on()&&!g_ol.items.empty()){auto l=g_ol.items;l.push_back({COAT,1});return l;}
    if(who==PERSCHAR_LUCIA&&g_cfg.enabled&&g_stage==Stage::Ready&&!g_src_items.empty()){auto l=g_src_items;l.push_back({COAT,1});return l;}
    const auto hair=g_wear.kinds.find(31);
    auto l=body(who,g_wear.face.on()&&wd_face_ready(g_wear.face)?g_wear.face.head:own_head(who),hair==g_wear.kinds.end()?CHOSEN:hair->second.front().h);
    if(body_preset::active.id.body)for(auto& i:l){  // Copy -> Body, once it was on
        const auto at=story_body::place(i.h);
        if(at==story_body::upper)i.h=COPY_TORSO;else if(at==story_body::lower)i.h=COPY_LEGS;
    }
    l.push_back({COAT,1});return l;
}
bool story_ok(uint32_t who,const List& l){  // whole, with a head this character may show now
    const auto s=story_body::inspect(l);
    const uint32_t h=s.h.h;
    const bool may=who==PERSCHAR_JASON&&ol_on()?h==HIS_HEAD:who==PERSCHAR_LUCIA&&g_cfg.enabled&&g_stage==Stage::Ready?h==LOOK_HEAD:
                   h==own_head(who)||(g_wear.face.on()&&h==g_wear.face.head);
    return !s.mixed(who)&&s.f.h&&may&&s.u.h&&s.l.h;
}
""" + _sleep_in.gate + section(gate, "struct ShowerOutfit {", "// May the gate change what the game puts on the played one now?") + section(
    gate, "const char* gt_why_not(", "bool ol_recovery_wait(") + ('#include "bed_look.inc"\n' if new else "") + section(
    gate, "struct ActivityPlan {", "bool gt_copy_activity(") + r"""
std::vector<Item> orig_stored(uint32_t who, uint32_t key);
""" + section(gate, "void activity_tick(uint32_t who, uintptr_t actor, uint32_t id)", "void choose_after_sleep(") + r"""
bool activity_holds_target(uint32_t who){return shower_active(who);}
void tk_lap(const char*){}
void dress_copies(Ped){}
// ---- the tick: what the mod does in the order of the source
void owners(){
    if(body_preset::active.id.body)body_preset::resident(body_preset::active.id.body);  // body_preset::tick
""" + section(gate, "    if (g_who_played == PERSCHAR_JASON && ol_on() && g_ol.who == g_who_played)\n        wd_hold_look(g_who_played);",
              "    // the game's outfit read off the body: at the start") + r"""
}
void rest_of_tick(){
""" + section(plugin, "    // Hold the person's body every frame: the game writes its own values back", "    // (12-10) Copies of Lucia") + r"""
    if(g_now<g_next&&!coll_valid(g_pending))return;
    g_shape_hold=0;
""" + section(plugin, "    if (g_stage == Stage::WaitModel) {\n        g_next = g_now + 0.05;", "    if (g_stage == Stage::BuildSrc) {") + r"""
    if(g_stage==Stage::BuildSrc){++copies;return;}
    ++rounds;  // the whole round: the look, the set and the size on the street
}
uint32_t slot=STREET;
void frame(){
    g_now+=1/60.;
    if(g_load_now){  // in a load the mod asks for the person and touches nobody
        static double next=0;
        if(g_stage==Stage::WaitModel&&g_now>=next){next=g_now+.5;wait_model_step(true);}
        return;
    }
    g_shower.observe(g_who_played,played,g_load_over_gen,g_now,slot);
    activity_tick(g_who_played,played,slot);
    owners();
    rest_of_tick();
}
void run(double s){for(int n=int(s*60+.5);n>0;--n)frame();}
void load(double s,uint32_t into){  // the game's scripts start over: what they asked for is gone
    requests.clear();
    g_load_now=g_load_screen=true;run(s);g_load_now=g_load_screen=false;++g_load_over_gen;
    ++played;size_of[played]=1;slot=into;
    g_shape_hold=g_frame_ped=g_other_frame_ped=0;g_next=g_now;  // sync_story_actor
    worn=body(g_who_played,own_head(g_who_played),STOCK);worn.push_back({SLEEPWEAR,7});
    ++g_story_dresses;applied=rounds=copies=lines_again=asks=0;
}
uint32_t bed(){return g_who_played==PERSCHAR_LUCIA?ShowerOutfit::lucia_bed:ShowerOutfit::jason_bed;}
// Seconds after the load until this head is on, looked for in bed for so long. -1: not in all that time.
double until(uint32_t head,double s){
    const double t=g_now;
    for(double end=g_now+s;g_now<end;){frame();if(contains(worn,head))return g_now-t;}
    return -1;
}
void fresh(uint32_t who){
    const bool a=g_cfg.bed_look,b=g_cfg.hold_again;
    g_cfg=Config{};g_cfg.bed_look=a,g_cfg.hold_again=b;
    g_who_played=g_cc_who=who;g_wear={};g_ol.on=false;g_ol.items.clear();g_ol.dofs.clear();g_ol.model=0;
    g_stage=Stage::Init;g_src_items.clear();g_src_dofs.clear();g_src_frame=0;g_hold=0xFFFFFFFF;g_wear_word=0;g_wear_tried=false;g_model_req_at=0;
    g_lost_at=-1;g_keep_next=0;g_holds.clear();g_wd_owner.clear();requests.clear();never.clear();colls.clear();g_gt_outs.clear();
    g_activity={};g_shower={};body_preset::active={};g_cc_size=g_other_size=0;person_needs=1;look_kept=true;fails=0;slot=STREET;g_gt_game.clear();
    size_of.clear();values_of.clear();g_shape_hold=g_frame_ped=g_other_frame_ped=0;g_shape_base=nullptr;g_now+=1000;
    g_gt_game[who].pieces=body(who,own_head(who),STOCK);
}
void want_look(){g_cfg.enabled=true;g_stage=Stage::WaitModel;g_src_since=g_now;}  // Lucia as Andy, at the start of the game
void want_his_look(){g_ol.on=true;g_ol.model=BRIAN;g_ol.items=body(PERSCHAR_JASON,HIS_HEAD,CHOSEN);g_ol.dofs={{9,.3f}};}
void want_body(){body_preset::active.id.body=EVE;}
void want_hair(){g_wear.kinds[31]={{HAIR_OF,1}};}
void want_head(){g_wear.face=g_who_played==PERSCHAR_LUCIA?Face{NICOLE,COPY_HEAD}:Face{DARREN,HIS_COPY};}

int checks=0,failed=0;
void check(bool ok,const char* what){++checks;if(!ok){++failed;printf("  not so: %s\n",what);}}
bool in_bed_clothes(){return contains(worn,SLEEPWEAR)&&!contains(worn,COAT);}
// One case: the load is over, they lie in bed. When does the chosen head come, and what else happens for a minute after it?
void night(const char* name,uint32_t head,double latest){
    const double at=until(head,40);
    printf("  %-66s %s\n",name,at<0?"not in 40 s in bed":(std::to_string(at).substr(0,4)+" s").c_str());
    check(at>=0&&at<=latest,"it is on in bed, as soon as the person is in memory");
    check(in_bed_clothes(),"in the game's sleepwear, no street clothes");
    const int once=applied,turns=lines_again;
    run(60);
    check(contains(worn,head)&&applied==once&&lines_again==turns,"and nothing more is put on for a minute");
    check(once<=2&&turns<=1,"one put-on for it");
    check(!rounds&&!copies&&!fails,"the round of the street, a hidden copy and the way back to the own look rest in bed");
}
bool new_way(){  // the switches as they are in modmee.ini
    fresh(PERSCHAR_LUCIA);want_look();load(8,bed());
    night("her look, read while the game loads",LOOK_HEAD,1);
    check(g_shape_hold==played&&values_of[played]==&g_src_dofs,"the look's own body and face values are on");
    check(size_of[played]>1.03f&&size_of[played]<1.05f,"and its size");
    size_of[played]=1;run(.1);check(size_of[played]>1.03f,"held when the game writes its own");

    fresh(PERSCHAR_LUCIA);person_needs=6;want_look();load(3,bed());
    night("her look, the person needs six seconds",LOOK_HEAD,4);

    for(double needs:{.4,2.}){  // the look was on, then a save made in bed is loaded: the request goes with the load
        fresh(PERSCHAR_LUCIA);want_look();load(8,STREET);run(5);person_needs=needs;load(3,bed());
        night(needs<1?"her look was on before the load, back after 0.4 s":"her look was on before the load, back after 2 s",LOOK_HEAD,needs+1);
        // Gone once more in the same night: asked for again, and what is on stays on.
        requests.clear();const int once=applied;run(8);
        check(here(ANDY)&&applied==once&&contains(worn,LOOK_HEAD),"gone in the night: asked for again, nothing is put on twice");
    }
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        fresh(who);want_head();load(3,STREET);run(5);load(3,bed());
        night(who==PERSCHAR_LUCIA?"a copied head on Lucia":"a copied head on Jason",g_wear.face.head,2.5);
        check(contains(worn,CHOSEN),"with the chosen hair");
        fresh(who);want_head();person_needs=2.5;load(3,bed());
        night("  the first load of the day, the person needs 2.5 s",g_wear.face.head,4);
    }
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(double needs:{.4,2.5}){
        fresh(who);want_body();load(3,STREET);run(5);person_needs=needs;load(3,bed());
        night(who==PERSCHAR_LUCIA?"a copied body on Lucia":"a copied body on Jason",COPY_TORSO,needs+1.5);
        fresh(who);want_hair();load(3,STREET);run(5);person_needs=needs;load(3,bed());
        night("  somebody else's hairstyle",HAIR_OF,needs+1.5);
    }
    fresh(PERSCHAR_JASON);want_his_look();load(3,STREET);run(5);person_needs=1.5;load(3,bed());
    night("Jason's look",HIS_HEAD,3.5);
    check(g_shape_hold==played&&values_of[played]==&g_ol.dofs,"with its own body and face values");

    // The size on the own body: hers, and his.
    fresh(PERSCHAR_LUCIA);g_cc_size=1.1f;load(3,bed());run(2);
    check(size_of[played]>1.09f&&size_of[played]<1.11f,"her own body has the chosen height in bed");
    fresh(PERSCHAR_JASON);g_cc_size=.9f;g_other_size=1.02f;load(3,bed());run(2);
    check(size_of[played]>.89f&&size_of[played]<.91f,"his too");
    size_of[played]=1.02f;run(.1);check(size_of[played]<.91f,"held when the game writes its own");
    fresh(PERSCHAR_LUCIA);load(3,bed());run(2);check(size_of[played]==1,"no height chosen: the game's");

    // A person who never comes: no fight, and the look is not given up in bed.
    fresh(PERSCHAR_LUCIA);never={ANDY};want_look();load(3,bed());run(40);
    check(!applied&&!fails&&g_cfg.enabled&&g_stage==Stage::WaitModel,"a person who does not come: nothing is put on, the look stays chosen");
    check(contains(worn,own_head(PERSCHAR_LUCIA))&&contains(worn,SLEEPWEAR),"the game's own night outfit is left whole");
    fresh(PERSCHAR_LUCIA);want_head();never={NICOLE};load(3,bed());run(60);
    check(applied<=1&&asks<=6,"a copied head whose person does not come: few requests, no fight");

    // No look read yet: that needs a hidden copy, and none is made in bed.
    fresh(PERSCHAR_LUCIA);look_kept=false;want_look();load(3,bed());run(20);
    check(!copies&&!applied&&!fails,"a look never read before waits for the end of the bed");
    slot=STREET;run(2);check(copies>0,"and is read then");

    // Up again: the bed's outfit is left alone, the street's round goes on as always.
    fresh(PERSCHAR_LUCIA);person_needs=5;want_look();load(3,bed());run(1);slot=STREET;run(20);
    check(!applied&&rounds>0&&g_stage==Stage::Ready,"up before the person is there: the round of the street does it");
    return !failed;
}
bool old_way(){  // bed_look=0, hold_again=0: as 0.42.6
    g_cfg.bed_look=g_cfg.hold_again=false;
    fresh(PERSCHAR_LUCIA);want_look();load(8,bed());check(until(LOOK_HEAD,30)<0&&!applied,"her look on its way: not in bed");
    slot=STREET;run(2);check(g_stage==Stage::Ready,"but after getting up");
    fresh(PERSCHAR_LUCIA);want_look();load(8,STREET);run(5);load(3,bed());check(until(LOOK_HEAD,30)<0,"her look, the person gone with the load: not in bed");
    fresh(PERSCHAR_LUCIA);want_head();load(3,STREET);run(5);load(3,bed());check(until(COPY_HEAD,60)<0,"a copied head: not in bed");
    fresh(PERSCHAR_LUCIA);want_body();load(3,STREET);run(5);load(3,bed());check(until(COPY_TORSO,60)<0,"a copied body: not in bed");
    fresh(PERSCHAR_JASON);want_hair();load(3,STREET);run(5);load(3,bed());check(until(HAIR_OF,60)<0,"somebody else's hairstyle: not in bed");
    fresh(PERSCHAR_JASON);want_his_look();load(3,STREET);run(5);load(3,bed());check(until(HIS_HEAD,60)<0,"Jason's look: not in bed");
    fresh(PERSCHAR_LUCIA);g_cc_size=1.1f;load(3,bed());run(2);check(size_of[played]==1,"the height: not in bed");
    g_cfg.bed_look=g_cfg.hold_again=true;
    return !failed;
}
// On the street: how long the person of a copied head is away after a load, and how often the game is asked.
double away(double load_s,double s=30){
    fresh(PERSCHAR_LUCIA);want_head();load(3,STREET);run(5);check(here(NICOLE),"in memory before the load");
    load(load_s,STREET);const double t=g_now;
    for(double end=g_now+s;g_now<end;){frame();if(here(NICOLE))return g_now-t;}
    return -1;
}
bool street(){
    double a=away(3);printf("  a load of 3 s: the person of the copied head is back after %.2f s\n",a);
    check(a>=0&&a<1.3,"asked for again at once after a load");
    check(asks==1,"with one request");
    run(120);check(asks==1,"and no more while they are there");
    a=away(20);check(a>=0&&a<1.3&&asks==1,"after a long load too");
    // A change of character: the requests go as well, without a load.
    fresh(PERSCHAR_LUCIA);want_head();load(3,STREET);run(5);asks=0;requests.clear();run(2);
    check(here(NICOLE)&&asks==1,"after a change of character too");
    // Somebody who does not come: asked for every 15 s, as before.
    fresh(PERSCHAR_LUCIA);want_head();never={NICOLE};load(3,STREET);run(5);load(3,STREET);run(60);
    check(asks>=3&&asks<=6,"somebody who does not come is asked for every 15 s");
    // In and out all the time: one request for each time, never more than one a second.
    fresh(PERSCHAR_LUCIA);want_head();person_needs=.1;load(3,STREET);asks=0;
    for(int n=0;n<600;++n){run(.1);requests.clear();}
    check(asks<=61,"never more than one request a second");
    g_cfg.hold_again=false;a=away(3);g_cfg.hold_again=true;
    printf("  with hold_again=0: after %.2f s\n",a);
    check(a>9,"hold_again=0: as before");
    return !failed;
}
int main(int argc,char**){
    telling=argc>1;
    struct{const char* name;bool(*run)();}cases[]={{"in bed after a load",new_way},{"the person after a load",street},{"switched off",old_way}};
    int bad=0;
    for(auto& c:cases){failed=0;const bool ok=c.run();printf("%s %s\n",ok?"PASS":"FAIL",c.name);bad+=!ok;}
    printf("bed_look: %d checks, %d of 3 cases failed\n",checks,bad);
    return bad!=0;
}
"""

if __name__ == "__main__":
    wheel.run(code, "bed_look")
