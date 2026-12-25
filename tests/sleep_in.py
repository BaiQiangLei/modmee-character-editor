"""What Lucia and Jason wear in bed: the game's own bed clothes, or one saved outfit chosen for each of them (F5 > Clothes >
Outfits > "Lucia sleeps in"; modmee.ini sleep_in).

Up to 0.42.7 it was always the game's own, whatever was chosen in F5. The game's bed script is played here against the
source's own code, as in tests/sleep_turns.py: its slot holds two pieces, it asks ten times a second as soon as one of them
is missing, and it builds the request from what is worn. Real: the catalogue of clothes, the outfit files, the merge of an
outfit with a body (the rig of tests/saved_outfits.py), the bed's code in the dress gate, and sleep_in.inc.
Run python3 tests/sleep_in.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import _sleep_in

rig = Path(__file__).resolve().with_name("saved_outfits.py")
text = rig.read_text()
scope = {"__file__": str(rig), "__name__": "outfit_rig"}
exec(compile(text[:text.index("unsigned wrong=0,checked=0;")] + '"""\n', str(rig), "exec"), scope)
code, section, src = scope["code"], scope["section"], scope["src"]
new = (src / "sleep_in.inc").exists()


def swap(old, now):
    global code
    assert code.count(old) == 1, (code.count(old), old)
    code = code.replace(old, now)


swap(_sleep_in.page, "namespace sleep_in{void replaced(int);void removed(int);}\n")
swap("uint32_t g_pending=0,PERSCHAR_LUCIA=11;", "uint32_t g_pending=0;constexpr uint32_t PERSCHAR_LUCIA=0xd058819f;")
swap("constexpr uint32_t PERSCHAR_JASON=12;", "constexpr uint32_t PERSCHAR_JASON=0x072b3ff4;")
swap("namespace zt { constexpr uint32_t CHILD_ITEMS[]={0xffffffffu}; }", '#include "zrox_tables.hpp"\n#include "appearance_slots.hpp"')
swap("int wd_main_sex(uint32_t){return sex;}", "int g_body=0;int wd_main_sex(uint32_t who){return g_body?g_body:who==PERSCHAR_LUCIA?1:2;}")
swap("""namespace story_body {
    bool essential(uint32_t place){return place==999;}
    uint32_t place(uint32_t h){return h==0xdeadbeef?999:0;}
}
""", """template<size_t N> bool in(const uint32_t (&keys)[N],uint32_t h){return std::binary_search(keys,keys+N,h);}
bool is_wearable(uint32_t h){return in(zt::WARDROBE,h)||in(zt::CLOTHING,h);}
#include "story_body.inc"
""")
swap("template<size_t N> bool in(const uint32_t (&keys)[N],uint32_t h){return std::find(keys,keys+N,h)!=keys+N;}", "")
swap("namespace zt { constexpr uint32_t HEADS[]={0xfffffff0u}, BARE_LAYERS[]={0xfffffff1u}, PUBIC[]={0xfffffff2u}; }", "")
swap("int wd_clothing_body(){return sex;}", "extern uint32_t g_cc_who;int wd_clothing_body(){return wd_main_sex(g_cc_who);}")

# ---- the game around the bed (tests/sleep_turns.py has the same), under names of its own where the rig has another one
code += r"""
#include <cstdarg>
#include <functional>
#include "core/redress.hpp"
using List=std::vector<Item>;
using Ped=Handle;
#define g_cfg bed_cfg
#define story_ok bed_story_ok
#define capture bed_capture
#define exists bed_exists
#define apply_request bed_apply
#define logf bed_logf
#define wd_hold_set bed_hold
#define shower_active bed_active
#define ol_on bed_ol_on
#define g_ol bed_ol
#define gt_active bed_gt_active
#define wd_own_cuts bed_cuts
#define CcRow BedRow
#define CcView BedView
constexpr size_t GT_MAX=255;
struct{bool sleep_look=true,shape=true,sleep_in=true,saved_cut=true;}g_cfg;
std::vector<std::string> log_lines;
void logf(const char* f,...){char b[600];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);log_lines.push_back(b);}
int logged(const std::string& what){return int(std::count_if(log_lines.begin(),log_lines.end(),[&](const std::string& l){return l.find(what)!=std::string::npos;}));}
bool g_gt_test=false,g_shape_ok=true,g_npc_browse=false;
uintptr_t player=11;
#define real_player_ptr bed_player
uintptr_t real_player_ptr(){return player;}
uint32_t gt_who_of(uintptr_t){return g_who_played;}
bool story_model(uint32_t,uintptr_t p){return p!=0;}
bool ol_on(){return false;}
bool ol_copy_delete(const char*){return true;}
void ol_load(uint32_t){}
struct{bool loaded=true;uint32_t who=PERSCHAR_JASON;std::vector<int> dofs;}g_ol;
uintptr_t g_shape_hold=0;std::vector<int>* g_shape_base=nullptr;
const char* gt_why_not(uint32_t,bool=false){return "";}
struct GtRegs{uintptr_t rcx=11;const uint8_t* given=nullptr;};
struct GtOut{uint8_t look[12]={};List want;double used=0;};
std::vector<GtOut> g_gt_outs;
int g_gt_cur=-1;uint32_t g_gt_done=0,g_gt_left=0;
std::atomic<uint32_t> g_gt_seen_seq{0};
struct GtCopy{int cur=-1;int done=0;}a_copy;
GtCopy* gt_copy_of(uintptr_t,bool){return &a_copy;}
// What the game does with an outfit of ours: takes it; does not know it for a while; cannot make it; makes it without one piece.
enum class Game{Takes,Late,No,Short}game=Game::Takes;
List refused;double known_at=0;
bool ours_has(const List& w){return !refused.empty()&&std::all_of(refused.begin(),refused.end(),[&](Item i){return contains(w,i.h);});}
int gt_out_find(const List& w){for(size_t i=0;i<g_gt_outs.size();++i)if(g_gt_outs[i].want==w)return int(i);return -1;}
int gt_out_make(const List& w,void*){
    if(game==Game::No&&ours_has(w))return -1;
    GtOut o;o.want=w;if(game==Game::Short&&ours_has(w))o.want.pop_back();
    const uint32_t id=uint32_t(1000+g_gt_outs.size());memcpy(o.look,&id,4);g_gt_outs.push_back(o);return int(g_gt_outs.size())-1;
}
const GtOut* ours(const uint8_t* look){for(auto& o:g_gt_outs)if(!memcmp(o.look,look,12))return &o;return nullptr;}
int gt_fits_raw(const uint8_t* look,uint64_t,uint64_t*){auto* o=ours(look);return !o?0:game==Game::Late&&ours_has(o->want)&&g_now<known_at?0:1;}
bool gt_read_raw(const uint8_t* look,Item* raw,uint32_t* n){auto* o=ours(look);if(!o)return false;std::copy(o->want.begin(),o->want.end(),raw);*n=uint32_t(o->want.size());return true;}
redress::Echo g_gt_echo;
void gt_hand(GtRegs* r,const uint8_t* look){r->given=look;g_gt_echo.put(r->rcx,look,g_now);}
void gt_say(const char*,...){}
bool exists(Ped){return true;}
List on_body;  // what is really on the character
List capture(Ped){return on_body;}
List the_look;  // the look: a head, a body, a chosen hair, the street clothes
List gt_compose(uint32_t,const List&){return the_look;}
List slot_items;
List orig_stored(uint32_t,uint32_t){return slot_items;}
uint32_t body_head=0;
bool story_ok(uint32_t who,const List& l){  // whole, with the look's head, and nothing of the other protagonist's
    const auto s=story_body::inspect(l);
    return !s.mixed(who)&&s.f.h&&s.h.h==body_head&&s.u.h&&s.l.h;
}
namespace bed_look{struct Have{bool operator==(const Have&)const=default;const char* news(const Have&)const{return "";}};Have have(uint32_t){return {};}void shape(uint32_t,uintptr_t){}}
bool gt_active(uint32_t){return true;}
List gt_want(uint32_t,const List&){return {};}
bool gt_keep_native_jason(uint32_t,const List&,const List&){return false;}
int in_memory=1;int held=0;  // people's own pieces: 0 their owner is not in memory yet
int wd_hold_set(const WearSet&){++held;return in_memory;}
int cut_asked=0;
int wd_own_cuts(std::map<int,List>&,int){++cut_asked;return 0;}
// F5
enum{A_NONE=0,A_SLEEP_IN=5000,A_UI3_OUTFIT};
struct CcRow{std::string text,value;int kind=0,act=0,arg=0;uint32_t transaction=0;bool on=false;};
struct CcView{std::vector<CcRow> rows;};
void cc_row(CcView& v,int kind,std::string text,int act=A_NONE,int arg=0,std::string value={},bool on=false){CcRow r;r.kind=kind,r.text=text,r.act=act,r.arg=arg,r.value=value,r.on=on;v.rows.push_back(r);}
""" + section("dressgate.inc", "struct ShowerOutfit {", "// May the gate change what the game puts on the played one now?") + (
    '#include "sleep_in.inc"\n' if new else r"""
// The source before 0.42.8: nothing of what is chosen reaches the bed.
namespace sleep_in{struct Pick{int n=0;uint32_t fp=0;}g_pick;void replaced(int){}void removed(int){}bool read(const char*){return false;}void write(FILE*){}void forget(){}int choose(int){return 1;}
void next(){}void only(int){}void row(CcView&){}void more(CcView&,int){}std::string value(){return {};}const char* g_why="";constexpr const char *GONE="",*BODY="",*NONE="",*KEPT="";}
""") + section("outfitlib.inc", "void su_outfit_del(int n)", "void su_outfit_copy_classic(int n)") + section("dressgate.inc", "struct ActivityPlan {", "// game_layers() is also false") + r"""
int applied=0;
void dress(uint32_t who,const uint8_t* id,const List& items);
bool apply_request(Ped,std::pair<uint64_t,uint64_t> req){
    uint8_t look[12];memcpy(look,&req.first,8);memcpy(look+8,&req.second,4);
    const auto* o=ours(look);assert(o);++applied;on_body=o->want;g_gt_echo.put(player,look,g_now);return true;
}
List orig_stored(uint32_t who,uint32_t key);
""" + section("dressgate.inc", "void activity_tick(uint32_t who, uintptr_t actor, uint32_t id)", "void choose_after_sleep(") + r"""
bool gate_answer(GtRegs* r,uint32_t who,uint64_t token,const List& game){
""" + section("dressgate.inc", "    if (shower_active(who)) {\n        g_gt_cur = g_gt_pend = -1;", "    gt_note_game(who, game,").replace("return;", "return true;") + r"""
    return false;
}
int given=0;
void dress(uint32_t who,const uint8_t* id,const List& items){
    if(g_gt_echo.is(player,id,g_now)){on_body=items;return;}
    g_gt_echo.clear(player);
    g_story_dresses.fetch_add(1);
    GtRegs r;
    gate_answer(&r,who,0,items);
    given+=r.given!=nullptr;
    on_body=r.given?ours(r.given)->want:items;
}
int passed=0,failed=0;
void check(bool ok,const std::string& what){if(ok){++passed;return;}if(++failed<=12)printf("FAIL %s\n",what.c_str());}

std::vector<List> pool[3];  // by sex and kind
Item piece(int sex,int k,int n=0){assert(!pool[sex][k].empty());return pool[sex][k][size_t(n)%pool[sex][k].size()];}
List body(uint32_t who,uint32_t head,Item hair){
    List l;
    const auto put=[&](const auto& parts){for(auto& p:parts)if(p.place!=story_body::hair)l.push_back({p.place==story_body::head?head:p.h,p.variant});};
    if(who==PERSCHAR_LUCIA)put(story_body::lucia);else put(story_body::jason);
    l.push_back(hair);return l;
}
List cloth(const List& l){List c;for(auto i:l)if(gt_preview_piece(i))c.push_back(i);std::sort(c.begin(),c.end(),[](Item a,Item b){return a.h<b.h;});return c;}
List rest(const List& l){List c;for(auto i:l)if(!gt_preview_piece(i))c.push_back(i);std::sort(c.begin(),c.end(),[](Item a,Item b){return a.h<b.h;});return c;}
std::string text(const List& l){std::string s;char b[40];for(auto i:l){snprintf(b,sizeof b," %d:%08x",wd_kind_of(i.h),i.h);s+=b;}return s;}
constexpr uint32_t STOCK=0x02b84ee7,LOOK_HEAD=0x7283cce7;
// The bed's script (tests/sleep_turns.py): its two pieces over what is worn, ten times a second while one is missing.
struct Night{
    uint32_t who,slot,own_head;int sex;double asked=-1;int requests=0,changes=0;uint32_t serial=0;List shown;
    void start(uint32_t w,uint32_t head,const List& bed,uint32_t in=0){
        *this={};who=w;sex=w==PERSCHAR_LUCIA?1:2;own_head=w==PERSCHAR_LUCIA?0x144e6ee3:0x1ffa54dc;
        slot=in?in:w==PERSCHAR_LUCIA?ShowerOutfit::lucia_bed:ShowerOutfit::jason_bed;
        g_who_played=g_cc_who=who;g_activity={};g_shower={};g_gt_outs.clear();g_gt_echo.clear(player);g_gt_cur=-1;applied=given=0;g_now+=100;known_at=g_now+1e9;
        body_head=head?head:own_head;log_lines.clear();held=cut_asked=0;g_gt_on=freshLead=true;
        the_look=body(who,body_head,piece(sex,31,3));
        for(auto i:{piece(sex,1,5),piece(sex,10,4),piece(sex,15,2)})the_look.push_back(i);
        g_gt_game[who].pieces=body(who,own_head,{STOCK,story_body::base});
        slot_items=bed;
        auto first=body(who,own_head,{STOCK,story_body::base});for(auto i:bed)first.push_back(i);
        on_body=the_look;frame();ask(first);
    }
    void ask(const List& l){uint8_t id[12]={};const uint32_t n=++serial;memcpy(id+4,&n,4);++requests;asked=g_now;dress(who,id,l);}
    List wants(){List l=rest(on_body);for(auto& i:slot_items)l.push_back(i);return l;}
    void frame(){
        g_now+=1.0/60;
        g_shower.observe(who,player,g_load_over_gen,g_now,slot);
        if(asked>=0&&g_now-asked>=0.1-1e-9)for(auto& i:slot_items)if(!contains(on_body,i.h)){ask(wants());break;}
        activity_tick(who,player,slot);
        if(on_body!=shown)++changes;
        shown=on_body;
    }
    void run(double seconds){for(int n=int(seconds*60);n>0;--n)frame();}
};
std::string row(int k,std::initializer_list<Item> v){
    std::string s="wear "+std::to_string(k);char b[24];for(auto i:v){snprintf(b,sizeof b," %08x:%08x",i.h,i.v);s+=b;}return s+"\n";
}
int lowest=1;  // a number that Remove gave free is not used again while F5 runs
int save(int sex,const std::string& rows,int n=0,const char* name="Night"){  // an outfit file, as F5 writes it
    if(!n){n=lowest;while(std::filesystem::is_regular_file(su_outfit_file(n)))++n;}
    std::filesystem::create_directories(g_dir/"modmee_saved");
    std::ofstream(su_outfit_file(n),std::ios::binary)<<"modmee outfit\nsex "<<sex<<"\nname "<<name<<"\n"<<rows;su_outfits_scan(true);return n;
}
void none(){for(auto& e:std::filesystem::directory_iterator(g_dir/"modmee_saved"))if(e.is_regular_file())std::filesystem::remove(e);su_outfits_scan(true);sleep_in::g_pick={};}
constexpr bool new_source=""" + ("true" if new else "false") + ";\n" + Path(__file__).with_name("sleep_in.cpp").read_text()

if __name__ == "__main__":
    with TemporaryDirectory() as d:
        exe = Path(d) / "sleep_in"
        subprocess.run(["clang++", "-std=c++20", "-O0", "-I", str(src), "-x", "c++", "-", "-o", str(exe)], input=code.encode(), check=True)
        (Path(d) / "home").mkdir()
        subprocess.run([str(exe), str(Path(d) / "home")], check=True)
