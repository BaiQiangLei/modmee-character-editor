"""A press on a saved look of the Character page puts it on, and every way back and on works (look_click, 0.42.8).

Promised for 0.42.8. Up to 0.42.6 such a press did nothing. place_loads of 0.42.7 was off, because with a second look tried on
over the first one Esc only went back to the first, and because the mouse on the cards of Lucia and Jason was never tried. This
plays the whole way for both characters, from their own look, from somebody on the list and from somebody of the street: click,
second click, another look, Enter, the pad, the wheel, Esc, Undo, Redo, "Back to the original", F5 closed and opened, the other
character, a file that is gone or broken, a person who is gone, a look that is still on its way.

Production code: the rows of the page and its cards (ui1.inc, thumbs.inc), the stamp of a click (core/menu.hpp), the event loop's
own lines for the mouse, the keys and the pad, the press (look_click.inc), the load, the save, Undo and Redo (creator.inc,
street_look.inc, street_undo.inc), the records of people with their adult check (plugin.cpp), Jason's look machine up to the
request. Made up: the game, which puts on what was asked for. Built on tests/undo_waits.py and tests/look_waits.py.
Run python3 tests/look_click.py [another tree]. PLACE_LOADS=1: an 0.42.7 tree with its switch on.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

here = Path(__file__).resolve()
sys.path.insert(0, str(here.parent))
neighbour = here.with_name("look_waits.py").read_text()  # (it reads the other tree's name itself)
ns = {"__file__": str(here.with_name("look_waits.py"))}
exec(compile(neighbour[:neighbour.index('checks = r"""')], "look_waits.py", "exec"), ns)
src, editor, head, part, fn, base = ns["src"], ns["editor"], ns["head"], ns["part"], ns["fn"], ns["ns"]
ui1, thumbs, tools, street = ((src / n).read_text() for n in ("ui1.inc", "thumbs.inc", "editor_tools.inc", "street_look.inc"))
new = (src / "look_click.inc").is_file()  # 0.42.7 has neither of the two
look, undo = ((src / n).read_text() if new else "" for n in ("look_click.inc", "street_undo.inc"))


def swap(old, text, count=1):
    global head
    assert head.count(old) == count, (head.count(old), old)
    head = head.replace(old, text)


def line(text, start):
    return part(text, start, "\n") + "\n"


def one(text, start, end):  # a piece whose start stands there once
    assert text.count(start) == 1, (text.count(start), start)
    return part(text, start, end)


# The rows and the view are the real ones, the log is kept, every place has a file of its own.
swap(line(head, "struct CcRow{int kind=0"), '#include "core/view.hpp"\n')
swap(line(head, "struct CcView{uint64_t view_session=0"), "")
swap("void logf(const char*,...) {}", """std::vector<std::string> said;
void logf(const char* f,...){char b[900];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said.push_back(b);}""")
swap("struct {bool mir=false,veiled=false;}g_doll;", "struct {bool mir=false,veiled=false,want=false;uint64_t model=0;uint32_t want_who=0;}g_doll;")
swap("double since=1; } g_subj, g_pe;", "double since=1; std::string label; bool dirty=false,saved=false; } g_subj, g_pe;")
swap('std::filesystem::path cc_slot_file(int){return "slot.txt";}', 'std::filesystem::path cc_slot_file(int n){return "slot"+std::to_string(n)+".txt";}')
swap("bool cc_saved_ready(){return true;}", "bool cc_saved_ready();")
swap(line(head, "void street_write(FILE*){}"), "void street_write(FILE*);\n")
swap(line(head, "bool street_load(const std::vector<std::string>&"), "bool street_load(const std::vector<std::string>&,const std::string&);\n")
swap("place_loads=true,", "ui3=true,stock_cards=false,place_loads=" + ("true," if new or os.environ.get("PLACE_LOADS") == "1" else "false,"))
if new:  # else the stand-ins of the older tests stay: that tree asks nobody
    swap("namespace look_click { template <class Document> bool waits(const Document&) { return false; } }",
         "namespace look_click { bool waits(const modmee::Document& document); }")
    swap("void street_keep(CcSnap&){} bool street_step(const CcSnap&){return false;} bool street_on(const CcSnap&){return false;}\n", "")
    swap(line(head, "bool street_undo(const CcSnap&){return false;}"), "")

page = r"""
constexpr int P_BODY=-1,P_SAVED=-5,P_WHO=-30;
int DeleteFileW(const char* p){return std::remove(p)==0;}
void group_write(FILE*){}
""" + line(editor, "uint64_t lc_model() {") + street.replace("uint64_t lc_model();", "// uint64_t lc_model();") + undo + r"""
bool g_npc_browse=false; int g_ui3_slot_more=0,g_ui3_outfit_more=0,g_ui3_arm_n=0,g_ui3_arm_op=0,g_tb_gen=0,g_focus_slot=0; bool g_ui3_more=false; double g_ui3_arm_t=-10;
struct{bool on=false;int slot=0;}g_sul;
struct{uint32_t cur=0;}g_tbl; struct{bool load(){return true;}}g_stock;
struct TbItem{uint32_t key=0;std::string name;bool retake=false;}; std::vector<TbItem> g_tbq;
struct{bool on=false;int done=0,mode=0;std::vector<int> pre;TbItem one;std::string kind_name,what;}g_tb;
int tb_body(){return 1;} bool tb_capture_blocked(){return false;} bool su_stock_has(int,uint32_t){return false;} int tb_have(uint32_t,uint32_t){return 1;}
int tb_card_status(int,int,uint32_t){return 0;}
""" + ("bool cc_is_wd(int){return false;}\n" if "bool cc_is_wd(" not in head else "") + \
    part(editor, "struct CcSlot {", "};\n") + "};\nstd::vector<CcSlot> g_cc_slots; double g_cc_slots_at=-1e9;\n" + r"""
namespace sharing { bool copy_kept=true; bool beforeLoad(){if(!copy_kept)g_cc_note="Load paused. Cannot back up current appearance.";return copy_kept;} }
""" + fn(tools, "bool cc_saved_page()\n{") + fn(tools, "bool cc_saved_ready()\n{") + \
    line(editor, "constexpr int A_WHO_CARD = 900;") + line(editor, "constexpr int SU_STRIP_N") + line(editor, "inline std::string su_look_title(") + \
    line(thumbs, "constexpr uint32_t TB_PK_LUCIA") + line(thumbs, "uint32_t tb_slot_key(") + fn(thumbs, "uint32_t tb_who_key()\n{") + \
    fn(thumbs, "void tb_card_keys(CcView& v)\n{") + fn(thumbs, "void tb_fill(CcView& v)\n{") + r"""
// The places as their files say: read again after three seconds, or at once when somebody asked for it
std::map<int,std::string> names;
void cc_slots_page(){
    if(g_now-g_cc_slots_at<3.0)return;
    g_cc_slots_at=g_now;g_cc_slots.clear();
    for(int n=1;n<=40;++n)if(std::filesystem::exists(cc_slot_file(n))){CcSlot s;s.n=n;s.custom=names[n];s.label="somebody";g_cc_slots.push_back(s);}
}
struct{}g_cc_slots_look; template<class T> bool page_reading(const T&,uint64_t){return false;}
struct PeSlot{std::string label;int changes=0;}; std::vector<PeSlot> g_pe_slots; void pe_slots_page(){}
namespace ix{std::string slot_title(const std::string& own,int n){return own.empty()?"Character "+std::to_string(n):own;}}
int cc_who_state(){return 1;} std::vector<int> who_asked; void cc_who_ask(int a){who_asked.push_back(a);}
""" + ("std::string wd_lower(std::string s){return cc_lower(s);}\n" if "std::string wd_lower(" not in head else "") + \
    fn(ui1, "int su_who_editing()\n{") + fn(ui1, "void su_who_card(CcView& v,") + fn(ui1, "void su_slot_strip(CcView& v,") + \
    fn(ui1, "void su_who_build(CcView& v)\n{") + fn(ui1, "void su_who_pick(int a)\n{") + r"""
void cc_build(CcView& v){  // the rows of the page, and the last lines of the real cc_build
    v.tab=g_cc.page==P_WHO?0:1;v.who=g_cc_who==PERSCHAR_JASON?2:1;const bool busy=false;
    if(g_cc.page==P_WHO)su_who_build(v);else cc_row(v,0,"Something of another page",A_NONE,0);
""" + one(editor, "    v.busy = busy ? 1 + static_cast<int>(g_now * 10.0) % 8 : 0;\n", "\n}\n") + "\n}\n" + look + r"""
void cc_press(const CcRow& r,int){
    switch(r.act){
""" + one(editor, "    case A_SLOT:\n        if (g_pe.on", "    case A_RESET_ALL:\n") + r"""
    case A_WHO_CARD: su_who_pick(r.arg); break;
    default: break;
    }
}
struct Keys{bool enter=false,esc=false,left=false,right=false,apps=false;};
struct Pad{bool up=false,dn=false,lf=false,rt=false,a=false,b=false,x=false,y=false,l3=false,r3=false,lb=false,rb=false,view_down=false,a_down=false;};
struct{int st=0;}g_ccm; struct{int n=0;}g_slot_edit; float zoomed=0; CcView screen; std::deque<CcEv> clicks;
void cc_publish(){screen={};cc_build(screen);tb_fill(screen);}  // what the window shows
void cc_cam_zoom(float by){zoomed+=by;} void su_kind_pick(int){} bool su_preview_click(const CcView&,int){return false;}
void pe_reset(){} void cc_reset_all(){} int cc_page_of(int tab){return tab?P_BODY:P_WHO;}
void toggle(){  // F5: of cc_toggle the lines that a look tried on lives through
    g_cc.open = !g_cc.open;
""" + one(editor, "    if (g_cc.open) {\n        " + ("look_click::new_visit();" if new else "copy_warm::opened();"), "        copy_warm::opened();") + r"""
        g_cc_note.clear(); g_cc_slots_at=-1e9;
    }
    cc_publish();
}
void tick(Keys k={},Pad ph={}){  // one tick of the event loop
    std::deque<CcEv> evs;evs.swap(clicks);
    const bool front=true;
    CcView now;cc_build(now);
    auto row_ok=[&](int i){return i>=0&&i<int(now.rows.size());};
""" + one(editor, "    const bool evBack = std::any_of(", "\n") + "\n    for (const CcEv& e : evs) {\n" + \
    one(editor, "        if (!e.matches_row(now))", "        if (e.type == 5) {") + \
    one(editor, "        if (e.type == 1) {\n            g_cc.page = cc_page_of(e.a);", "        } else if (e.type == 2) {") + \
    one(editor, "        } else if (e.type == 14 || e.type == 15) {", "        } else if (e.type == 27) {") + \
    one(editor, "        } else if (e.type == 27) {  // ui1: RESET", "        } else if (e.type == editor_input::Favorite) {") + "        }\n" + \
    one(editor, "        else if (e.type == editor_input::MoreFold) {", "        else if (e.type == 18)") + \
    one(editor, "        else if (e.type == 22)\n            cc_cam_zoom(e.f);", "        else if (e.type == 24)") + \
    one(editor, "        else if (e.type == 4) {\n            g_cc.sel = e.a;", "        if (g_cfg.rows_once) {").replace(" && (e.f!=103.f || now.rows[e.a].copyClothes) && (e.f!=104.f || now.rows[e.a].copyFace)", "") + r"""
        now=CcView{};cc_build(now);
    }
    bool up=false,dn=false,lf=k.left,rt=k.right,en=k.enter,bk=k.esc,pu=false,pd=false;const bool apps=k.apps;
""" + one(editor, "    up = up || ph.up, dn = dn || ph.dn, lf = lf || ph.lf", "\n") + "\n" + \
    one(editor, "    if (front && !g_ccm.st && !g_cc.cmp && (ph.x || apps) && cc_ui3_on()", "    if (front && !g_ccm.st && !g_cc.cmp && bk && group_pick::esc())") + \
    one(editor, "    if (front && !g_ccm.st && g_cfg.ui3 && !g_pe.on) {  // ui3: the pad's own Undo", "    if (front && !g_ccm.st && !g_cc.cmp && g_cc.page == P_SAVED) {") + r"""
    const int n=int(now.rows.size());
    if (false) {
""" + one(editor, "        } else if ((lf || rt) && g_cc.sel < n && now.rows[g_cc.sel].kind == 8", "        else if (g_cc.sel < n && del && su_row_deletable(") + r"""
    if (bk) {
        if (false) {
""" + one(editor, "            } else if (cc_ui3_on() && g_cc.page == P_WHO && g_ui3_slot_more) {", "            } else if (cc_ui3_on() && g_cc.page == P_OUTFITS && g_ui3_outfit_more) {") + \
    part(editor, "            } else if (cc_ui3_on() && g_cc.page == g_ui3_try.page && su_ui3_try_live()", "            } else if (cc_ui3_on() && now.tab > 0") + r"""
            } else if (g_cc.page != P_WHO) {
                g_cc.page = P_WHO;  // (the one back chain: another page goes back to the Character page)
            } else {
                toggle();
                return;
            }
    }
    cc_publish();
}
// The other story character is played now: of cc_who_sync the lines that a look tried on lives through
void change(uint32_t who){
    g_who_played=who;
""" + one(editor, "        g_cc_undo.clear();\n        g_cc_redo.clear();\n        g_cc_slots_at = -1e9;\n        g_cc_who = g_who_played;", "        cc_load();") + r"""
    g_subj.real_who=g_subj.who=who;g_cc_over.clear();g_ol={};g_ol.who=who;g_cfg.enabled=false;cc_publish();
}
"""
page = page.replace("now.kinds.empty()", "true").replace("static_cast<int>(now.kinds.size())", "1")

shared = ns["shared"][:ns["shared"].index("// The machine has done what it was asked for")].replace("void want(bool ok,const char* what){", "void want(bool ok,const std::string& what_){\n    const char* what=what_.c_str();")
ways = part(ns["shared"], "// ---- why he cannot take a look just now", "void confirm(){")
checks = r"""
#define OLD_TREE """ + str(int(not new)) + r"""
constexpr const char* BUSY="Wait for the current character change to finish.";
const char* const WHO[]={"Lucia","Jason"};
const char* who_name(uint32_t who){return WHO[who==J];}
const char* const FROM[]={"their own look","Ava's look","somebody of the street"};
const int BEFORE[]={OWN,AVA,STREET};
bool told(const char* part_){return std::any_of(said.begin(),said.end(),[&](const std::string& s){return s.find(part_)!=s.npos;});}
bool note(const char* part_){return g_cc_note.find(part_)!=g_cc_note.npos;}
List person(int n){return parts(n);}
constexpr uint64_t STREET_MODEL=99;
// Somebody of that model was read: their record stands for the model
PersonRead read(uint64_t model,int n){PersonRead r;r.model=model;r.stature=1.77f;r.items=person(n);r.sure=true;person_save(r);return r;}
void wear(uint32_t who,uint64_t model){
    PersonRead r;
    if(model)person_load(model,r);
    if(who==J){g_ol.st=model?OlState::On:OlState::Off;g_ol.model=model;g_ol.items=r.items;}
    else g_cfg.enabled=model!=0,g_cfg.src_model=model,g_src_items=r.items;
}
void arrive(){  // what was asked for has come
    if(g_who_played==J){
        const auto model=g_ol.model;
        const bool own=g_ol.st==OlState::Back||g_ol.st==OlState::Off||reading;
        g_ol={};g_ol.who=J;wear(J,own?0:model);
    }else if(const int w=g_bc_want.exchange(-1);w!=-1){
        g_cfg.head_model=w==-4?0:g_bc_head_next;g_bc_head_next=0;
        wear(L,w==-4?0:w==BC_STREET?g_bc_street:ids[w]);
    }
    gone=reading=false;g_now+=5;cc_publish();
}
// Whose look is worn, told by the head: the list of people says only "somebody" of those who are not on it
uint32_t worn_head(){for(const auto& i:g_who_played==J?g_ol.items:g_src_items)if(story_body::model_slot(i.h)==story_body::head)return i.h;return 0;}
// F5 is open on the Character page
void begin(uint32_t who,int look,float v=.5f){
    start(who,look);g_src_items.clear();g_ol.items.clear();
    if(look!=OWN)wear(who,look==STREET?STREET_MODEL:ids[look]);
    slider(v);g_cfg.ui3=true;g_cc.page=P_WHO;g_cc.sel=0;g_cc.search.clear();g_cc.cmp=false;g_ui3_slot_more=0;g_npc_browse=false;g_pe={};g_pe.on=false;g_sul={};
    g_doll={};g_load_screen=g_load_now=false;g_stage=Stage::Ready;g_su_surp={};sharing::copy_kept=true;clicks.clear();g_cc_slots_at=-1e9;g_ccm={};who_asked.clear();
    cc_publish();said.clear();
}
// The saved look n: that person with that slider, written by the mod's own save
void place(int n,uint32_t who,int look,float v,const char* name){
    begin(who,look,v);std::error_code ec;std::filesystem::remove(cc_slot_file(n),ec);
    if(!cc_save_to(cc_slot_file(n),true)){printf("WRONG the save of place %d\n",n);++wrong;}
    names[n]=name;
}
void places(uint32_t who){read(STREET_MODEL,5);place(1,who,BEA,.1f,"Party");place(2,who,CLEO,.2f,"Beach");place(3,who,STREET,.3f,"Alley");place(4,who,OWN,.4f,"");}
struct Look{int look;float v;const char* name;};
const Look LOOK[]={{},{BEA,.1f,"Party"},{CLEO,.2f,"Beach"},{STREET,.3f,"Alley"},{OWN,.4f,"Look 4"}};
int row_of(int act,int arg,const CcView& v){for(int i=0;i<int(v.rows.size());++i)if(v.rows[i].kind==8&&v.rows[i].act==act&&v.rows[i].arg==arg)return i;return -1;}
void push(CcEv e){static editor_input::Queue queue;queue.push(clicks,e,screen);}
void mouse(int act,int arg){const int i=row_of(act,arg,screen);if(i<0){printf("WRONG %s: there is no card %d of %d\n",now_case.c_str(),arg,act);++wrong;return;}push(CcEv{editor_input::Press,i,-1.f});}
void event(int type,int a=0,float f=0){push(CcEv{type,a,f});}
void select(int n){g_cc.sel=row_of(A_SLOT,n,screen);}
std::string value(int n){const int i=row_of(A_SLOT,n,screen);return i<0?"-":screen.rows[i].value;}
void click(int n){mouse(A_SLOT,n);tick();}
void esc(){tick({.esc=true});}
std::string trying(const char* name){return std::string("Trying on ")+name+". KEEP (or Enter / A again) keeps it, Esc / B goes back.";}
struct State{int look;float v;uint32_t head;size_t undo;};
State state(){return {cc_look_now(),slider(),worn_head(),g_cc_undo.size()};}
bool as_in(const State& s){return cc_look_now()==s.look&&std::abs(slider()-s.v)<1e-4f&&(s.look!=STREET||worn_head()==s.head);}
bool wears(int n){return cc_look_now()==LOOK[n].look&&std::abs(slider()-LOOK[n].v)<1e-4f;}

// ---- one look, by mouse, key and pad: on, kept, taken back
enum Hand{Mouse,Enter,PadA};
const char* const HAND[]={"the mouse","Enter","the pad's A"};
void hand(Hand h,int n){if(h==Mouse){click(n);return;}select(n);h==Enter?tick({.enter=true}):tick({},{.a=true});}
void back(Hand h){h==PadA?tick({},{.b=true}):h==Enter?esc():(event(editor_input::Back),tick());}
void one_look(uint32_t who,int from,Hand h,int n){
    now_case=std::string(who_name(who))+" from "+FROM[from]+", "+LOOK[n].name+" with "+HAND[h];
    begin(who,BEFORE[from]);
    if(LOOK[n].look==BEFORE[from])return;
    const State was=state();
    hand(h,n);
    want(note(trying(LOOK[n].name).c_str()),"the note says what is tried on and how it goes on");
    want(told(("ui3: saved character "+std::to_string(n)+" tried on").c_str())&&told(("creator: character "+std::to_string(n)+" put on").c_str()),"the log says it");
    want(value(n)=="trying on","its place says so");
    arrive();
    want(wears(n),"the look is on, with its slider");
    want(g_cc_undo.size()==was.undo+1&&g_cc_undo.back().what==LOOK[n].name,"one step of Undo, with its name");
    want(g_cc.open&&g_cc.page==P_WHO&&!clicks.size(),"F5 stays where it is");
    back(h);
    want(g_cc_note==std::string("Back to before ")+LOOK[n].name+".","Esc / B says that it goes");
    want(told("ui3: the saved character tried on went back off"),"the log says that too");
    arrive();
    want(as_in(was)&&g_cc_undo.size()==was.undo,"what was worn before is on again");
    want(value(n)!="trying on"&&g_cc.open,"its place says nothing any more, F5 is open");
    back(h);
    want(!g_cc.open,"the next Esc / B closes F5");
    // again, and this time it stays
    begin(who,BEFORE[from]);
    hand(h,n);arrive();said.clear();
    hand(h,n);
    want(g_cc_note==std::string("Kept: ")+LOOK[n].name+"."&&told(("ui3: saved character "+std::to_string(n)+" kept").c_str()),"the second press keeps it");
    want(wears(n)&&g_cc_undo.size()==was.undo+1&&!told("put on"),"nothing is loaded again");
    want(value(n)!="trying on","its place is a place again");
    back(h);
    want(!g_cc.open&&wears(n),"Esc / B closes F5 and the look stays");
    toggle();
    h==PadA?tick({},{.y=true}):(event(editor_input::Undo),tick());
    want(note((std::string("Undone: ")+LOOK[n].name).c_str()),"Undo still finds it");
    arrive();
    want(as_in(was),"and brings back what was worn before");
    h==PadA?tick({},{.l3=true}):(event(editor_input::Redo),tick());
    arrive();
    want(wears(n)&&note((std::string("Redone: ")+LOOK[n].name).c_str()),"Redo puts it on once more");
}
void every_look(){
    for(const uint32_t who:{L,J}){
        places(who);
        for(int from=0;from<3;++from)for(const Hand h:{Mouse,Enter,PadA})for(int n=1;n<=4;++n)one_look(who,from,h,n);
    }
}
// ---- a second look while the first one is only tried on
void another_look(){
    for(const uint32_t who:{L,J}){
        places(who);
        for(int from=0;from<3;++from)for(int a=1;a<=4;++a)for(int b=1;b<=4;++b){
            if(a==b||LOOK[a].look==BEFORE[from]||LOOK[b].look==BEFORE[from])continue;
            now_case=std::string(who_name(who))+" from "+FROM[from]+", "+LOOK[a].name+" and then "+LOOK[b].name;
            begin(who,BEFORE[from]);const State was=state();
            click(a);arrive();said.clear();
            click(b);
            want(note(trying(LOOK[b].name).c_str())&&told(("ui3: saved character "+std::to_string(b)+" tried on").c_str()),"the second one is tried on");
            arrive();
            want(wears(b)&&value(b)=="trying on"&&value(a)!="trying on","it is on");
            want(g_cc_undo.size()==was.undo+1&&g_cc_undo.back().what==LOOK[b].name,"it took the first one's step");
            esc();arrive();
            want(as_in(was)&&g_cc_note==std::string("Back to before ")+LOOK[b].name+".","Esc goes back to before both");
            event(editor_input::Redo);tick();arrive();
            want(wears(b),"Redo puts the second one back on");
            event(editor_input::Undo);tick();arrive();
            want(as_in(was),"and Undo takes it off");
            esc();
            want(!g_cc.open,"then Esc closes F5");
        }
        now_case=std::string(who_name(who))+", three looks and back to the first";
        begin(who,AVA);const State was=state();
        for(const int n:{1,2,3,1})click(n),arrive();
        want(wears(1)&&g_cc_undo.size()==was.undo+1,"one step for all of them");
        esc();arrive();want(as_in(was),"one Esc for all of them");
        now_case=std::string(who_name(who))+", a look over one that was kept";
        begin(who,AVA);
        click(1);arrive();click(1);click(2);arrive();
        want(wears(2)&&g_cc_undo.size()==2,"a step of its own");
        esc();arrive();want(wears(1),"Esc goes back to the one that was kept");
        esc();want(!g_cc.open,"and then F5 closes");
        now_case=std::string(who_name(who))+", a slider moved while a look is tried on";
        begin(who,AVA);click(1);arrive();cc_mark(77);slider(.9f);cc_publish();
        want(value(1)!="trying on","the look counts as kept");
        esc();want(!g_cc.open&&std::abs(slider()-.9f)<1e-4f,"Esc closes F5, the slider stays");
    }
}
// ---- a press that cannot be done says why, changes nothing, and what was tried on stays tried on
void no_way(){
    for(const uint32_t who:{L,J})for(const bool first:{false,true}){
        places(who);
        const auto still=[&](const char* why,auto&& break_it,const char* words,auto&& mend){
            now_case=std::string(who_name(who))+", "+why+(first?", another look tried on":"");
            begin(who,AVA);cc_mark(77);slider(.45f);cc_publish();const State was=state();  // (a step of before is on the list)
            if(first)click(1),arrive();
            const State now=state();said.clear();
            break_it();click(2);
            want(note(words),"the note says why");
            want(state().look==now.look&&state().v==now.v&&g_cc_undo.size()==now.undo&&(who==L||!ol_busy())&&g_bc_want==-1,"nothing was changed");
            want(told("ui3: saved character 2 not put on, nothing was changed - "),"the log says that it was not put on, and why");
            want(!told("tried on"),"and does not say that it was");
            mend();cc_publish();
            if(!first){want(!g_ui3_try.n,"nothing is tried on");return;}
            want(value(1)=="trying on","the first one is still tried on");
            esc();arrive();want(as_in(was),"Esc takes it back off");
            event(editor_input::Redo);tick();arrive();want(wears(1),"Redo puts it on again");
        };
        const auto file=cc_slot_file(2);
        std::filesystem::copy_file(file,"whole.txt",std::filesystem::copy_options::overwrite_existing);
        const auto mend=[&]{std::filesystem::copy_file("whole.txt",file,std::filesystem::copy_options::overwrite_existing);g_cc_slots_at=-1e9;};
        still("its file is gone",[&]{std::filesystem::remove(file);},"Saved character missing.",[&]{
            cc_publish();want(row_of(A_SLOT,2,screen)<0&&row_of(A_SLOT_NEW,2,screen)>=0,"the place is empty at once");mend();});
        still("its file is half written",[&]{std::filesystem::resize_file(file,std::filesystem::file_size(file)/2);},"Incomplete saved character. Current character unchanged.",mend);
        still("its file is empty",[&]{std::filesystem::resize_file(file,0);},"Incomplete saved character. Current character unchanged.",mend);
        still("something else is in its file",[&]{std::ofstream(file)<<"GIF89a\n\x01\x02 and so on\n";},"Incomplete saved character. Current character unchanged.",mend);
        still("no copy of what is worn",[]{sharing::copy_kept=false;},"Load paused.",[]{sharing::copy_kept=true;});
        still("a loading screen",[]{g_load_screen=true;},BUSY,[]{g_load_screen=false;});
        still("a whole look not on yet",[]{g_lc.on=true;g_lc.who=g_cc_who;g_lc.prior=std::make_unique<CcSnap>();},BUSY,[]{g_lc={};});
        still("Surprise me at work",[]{g_su_surp.on=true;},BUSY,[]{g_su_surp={};});
    }
}
// ---- pressed while something is on its way
void on_its_way(){
    for(const uint32_t who:{L,J}){
        places(who);
        now_case=std::string(who_name(who))+", a second look before the first one is there";
        begin(who,AVA);State was=state();
        click(1);click(2);
        want(note("Try again in a moment.")||g_cc_note==BUSY,"the note says that it is too early");
        want(std::abs(slider()-.1f)<1e-4f&&g_cc_undo.size()==was.undo+1,"the second one leaves nothing behind");
        arrive();
        want(wears(1)&&value(1)=="trying on","the first one comes whole");
        click(2);arrive();want(wears(2),"now the second one goes on");
        esc();arrive();want(as_in(was),"Esc goes back to before both");

        now_case=std::string(who_name(who))+", Esc right after the click";
        begin(who,AVA);was=state();
        click(1);esc();
        if(cc_look_now()!=was.look||slider()!=was.v||g_ui3_try.n){  // not yet: it says so, and the next one does it
            want(note("Try again in a moment.")&&g_ui3_try.n==1,"it stays tried on until it can go");
            arrive();want(wears(1),"and is there whole");esc();
        }
        arrive();want(as_in(was),"what was worn before is on");
        want(!g_ui3_try.n&&g_cc.open,"nothing is tried on any more, F5 is open");

        now_case=std::string(who_name(who))+", the click and Undo in one tick";
        begin(who,AVA);was=state();
        mouse(A_SLOT,1);event(editor_input::Undo);tick();
        const bool stays=g_cc_undo.size()==was.undo+1;
        arrive();
        want(stays?wears(1):as_in(was),"the look is on whole, or not at all");
        if(stays){event(editor_input::Undo);tick();arrive();}
        want(as_in(was),"Undo takes it off");
    }
    places(J);
    for(const Way w:{OnItsWay,FromOwn,CopyStands,Reading,Gone}){
        now_case=std::string("Jason, ")+WAYS[w];
        begin(J,w==FromOwn||w==Reading?OWN:AVA);hold_up(w);const auto before=slider();const size_t steps=g_cc_undo.size();
        click(1);
        want(slider()==before&&g_cc_undo.size()==steps&&!g_ui3_try.n,"no slider and no clothes without the person");
        want(note("Try again in a moment.")||g_cc_note==BUSY||g_cc_note==READS,"the note says to wait");
        arrive();click(1);arrive();
        want(wears(1),"later the same click puts all of it on");
    }
}
// ---- the wheel, other pages, the search, MORE
void around(){
    for(const uint32_t who:{L,J}){
        places(who);
        now_case=std::string(who_name(who))+", the wheel";
        begin(who,AVA);const State was=state();zoomed=0;
        click(1);arrive();
        event(editor_input::Zoom,0,3.f);tick();
        want(zoomed==3.f&&wears(1)&&value(1)=="trying on","over the character: the view, the look stays tried on");
        event(editor_input::Tab,1);tick();
        want(g_cc.page!=P_WHO&&wears(1),"over the pages: another page, the look stays on");
        esc();
        want(g_cc.page==P_WHO&&wears(1)&&g_cc.open&&value(1)=="trying on","Esc comes back to the page first");
        esc();arrive();
        want(as_in(was)&&g_cc.open,"and then takes the look off");

        now_case=std::string(who_name(who))+", along the strip";
        begin(who,AVA);select(1);tick({.right=true});tick({.enter=true});arrive();
        want(wears(2),"Right and Enter: the second look");
        tick({},{.lf=true});tick({},{.a=true});arrive();
        want(wears(1)&&g_cc_undo.size()==was.undo+1,"the pad: back to the first one, in its place");
        tick({},{.b=true});arrive();want(as_in(was),"B: before both");

        now_case=std::string(who_name(who))+", MORE";
        begin(who,AVA);click(1);arrive();select(1);
        tick({},{.x=true});want(g_ui3_slot_more==1&&wears(1),"X opens it");
        tick({},{.b=true});want(!g_ui3_slot_more&&wears(1)&&value(1)=="trying on","B closes it first");
        select(1);tick({.apps=true});want(g_ui3_slot_more==1,"the Menu key opens it");
        click(2);arrive();want(wears(2)&&!g_ui3_slot_more,"a click on another look closes it");
        esc();arrive();want(as_in(was),"Esc: before both");

        now_case=std::string(who_name(who))+", found by its name";
        begin(who,AVA);g_cc.search="part";cc_publish();
        want(row_of(A_SLOT,1,screen)>=0&&row_of(A_SLOT,2,screen)<0,"the search shows the one look");
        click(1);arrive();
        want(wears(1),"a click puts it on");
        event(editor_input::Undo);tick();arrive();want(as_in(was),"Undo takes it off");
    }
}
// ---- "Back to the original", F5 closed, the other character, the mouse on the cards
void visits(){
    for(const uint32_t who:{L,J}){
        places(who);
        now_case=std::string(who_name(who))+", Back to the original with a look tried on";
        begin(who,AVA);const State was=state();
        click(1);arrive();
        event(editor_input::ResetAll);tick();
        want(note("Back to the original"),"it goes");
        want(value(1)!="trying on","nothing is tried on");
        arrive();want(cc_look_now()==OWN&&slider()==0,"their own look");
        event(editor_input::Undo);tick();arrive();want(wears(1),"Undo: the saved look");
        event(editor_input::Undo);tick();arrive();want(as_in(was),"Undo again: what was worn before it");
        now_case=std::string(who_name(who))+", Back to the original from somebody of the street";
        begin(who,STREET);const State there=state();
        event(editor_input::ResetAll);tick();arrive();want(cc_look_now()==OWN,"their own look");
        for(int i=0;i<2;++i){
            event(editor_input::Undo);tick();arrive();want(as_in(there),"Undo brings that person back");
            event(editor_input::Redo);tick();arrive();want(cc_look_now()==OWN,"Redo: their own look again");
        }

        now_case=std::string(who_name(who))+", F5 closed with a look tried on";
        begin(who,AVA);click(1);arrive();
        toggle();want(!g_cc.open&&wears(1),"the look stays on");
        said.clear();toggle();
        want(g_cc.open&&wears(1)&&value(1)!="trying on","at the next visit it is the look");
        want(told("ui3: saved character 1 stays on - F5 was closed while it was tried on"),"the log says so");
        esc();want(!g_cc.open&&wears(1),"Esc closes F5 and leaves it on");
        toggle();event(editor_input::Undo);tick();arrive();want(as_in(was),"Undo still takes it off");

        now_case=std::string("from ")+who_name(who)+" to the other one with a look tried on";
        const uint32_t other=who==L?J:L;
        begin(who,AVA);click(1);arrive();
        mouse(A_SLOT,2);change(other);said.clear();tick();
        want(cc_look_now()==OWN&&slider()==0&&g_cc_undo.empty()&&!ol_busy()&&g_bc_want==-1,"a click made on the other one's page does nothing");
        want(told("is dropped"),"and the log says that it was dropped");
        want(value(1)!="trying on","nothing is tried on here");
        click(1);arrive();want(wears(1),"a click here puts the look on");
        esc();arrive();want(cc_look_now()==OWN&&slider()==0&&g_cc.open,"and Esc takes it off");
        esc();want(!g_cc.open,"then F5 closes");

        now_case=std::string("the cards with the mouse, ")+who_name(who)+" in the editor";
        begin(who,AVA);
        mouse(A_WHO_CARD,who==J?2:1);tick();
        want(note(" is in the editor now.")&&who_asked.empty(),"their own card says that they are there already");
        mouse(A_WHO_CARD,who==J?1:2);tick();
        want(who_asked==std::vector<int>{who==J?1:2},"the other one's card changes to them");
        click(1);arrive();mouse(A_WHO_CARD,who==J?1:2);tick();
        want(who_asked.size()==2&&wears(1),"also with a look tried on");
    }
}
// ---- people who are not on the list
void of_the_street(){
    for(const uint32_t who:{L,J}){
        std::error_code ec;
        now_case=std::string(who_name(who))+", from one of the street to another of the same model";
        read(STREET_MODEL,6);place(5,who,STREET,.6f,"Other");
        read(STREET_MODEL,5);begin(who,STREET);State was=state();
        want(was.head==person(5)[0].h,"(the first one is worn)");
        click(5);arrive();
        want(worn_head()==person(6)[0].h&&std::abs(slider()-.6f)<1e-4f,"the saved one is on");
        esc();arrive();
        want(as_in(was),"Esc brings the first one back, not the one read last");
        event(editor_input::Redo);tick();arrive();
        want(worn_head()==person(6)[0].h,"Redo the second");

        now_case=std::string(who_name(who))+", somebody else of that model was read meanwhile";
        places(who);begin(who,STREET);was=state();
        click(1);arrive();read(STREET_MODEL,7);
        esc();arrive();
        want(as_in(was),"the one who was worn comes back all the same");

#if !OLD_TREE
        now_case=std::string(who_name(who))+", somebody else of that model was read before the click";
        begin(who,STREET);const auto worn_one=worn_head();const float at=slider();read(STREET_MODEL,7);
        click(1);arrive();
        want(wears(1)&&!g_cc_undo.back().street,"the step keeps nobody it cannot know");
        esc();
        want(!ol_busy()&&g_bc_want==-1&&note("Only the look stays"),"somebody who was never worn is not asked for, and the note says so");
        arrive();
        want(worn_one!=person(7)[0].h&&worn_head()!=person(7)[0].h&&std::abs(slider()-at)<1e-4f,"the sliders are back, the other one is not on");
        read(STREET_MODEL,5);
        now_case=std::string(who_name(who))+", the adult check on the way back";
        const auto child=[](PersonRead r){r.items[0].h=zt::CHILD_ITEMS[0];return r;};
        places(who);begin(who,STREET);
        click(1);arrive();
        g_cc_undo.back().street=std::make_shared<PersonRead>(child(*g_cc_undo.back().street));  // (no step has one: person_load)
        esc();
        want(!ol_busy()&&g_bc_want==-1&&note("Only the look stays"),"a child is never asked for, whatever the step says");
        arrive();want(cc_look_now()==BEA,"nobody else is put on");
        begin(who,STREET);person_save(child(read(STREET_MODEL,5)));
        click(1);arrive();
        want(!g_cc_undo.back().street,"nor kept in a step");
        esc();want(!ol_busy()&&g_bc_want==-1,"nor asked for");
        read(STREET_MODEL,5);
#endif
        now_case=std::string(who_name(who))+", the person of the saved look is gone";
        places(who);begin(who,AVA);was=state();
        std::filesystem::remove_all("modmee_people",ec);read(ids[AVA],1);
        click(3);
        want(note("Trying on Alley.")&&note("Loaded without the person:"),"the note says both");
        arrive();
        want(std::abs(slider()-.3f)<1e-4f&&cc_look_now()==AVA,"the rest of the look is on");
        esc();arrive();want(as_in(was),"Esc takes it off");
    }
}
// ---- the list of steps is full, the page has changed, the switch is off
void edges(){
    for(const uint32_t who:{L,J}){
        places(who);
        now_case=std::string(who_name(who))+", sixty steps in the list";
        begin(who,AVA);
        for(int i=0;i<60;++i){g_now+=5;cc_mark(1000+i);slider(.5f+i*.001f);}
        const State was=state();
        for(const int n:{1,2,1,2})click(n),arrive();
        want(wears(2)&&g_cc_undo.size()==60&&value(2)=="trying on","the list stays as long as it may be");
        esc();arrive();want(as_in(was),"one Esc goes back to before them");
        event(editor_input::Undo);tick();want(std::abs(slider()-.558f)<1e-4f,"and only the oldest step fell off the list");

        now_case=std::string(who_name(who))+", the place is another one by now";
        begin(who,AVA);const State now=state();
        std::filesystem::copy_file(cc_slot_file(1),"kept.txt",std::filesystem::copy_options::overwrite_existing);
        mouse(A_SLOT,1);std::filesystem::remove(cc_slot_file(1));g_cc_slots_at=-1e9;tick();
        want(as_in(now)&&!g_ui3_try.n&&told("creator: a press on row ")&&told("is dropped"),"the click does nothing and the log says so");
        std::filesystem::copy_file("kept.txt",cc_slot_file(1),std::filesystem::copy_options::overwrite_existing);

        now_case=std::string(who_name(who))+", look_click=0";
        begin(who,AVA);g_cfg.look_click=false;cc_publish();
        click(1);want(as_in(now)&&!g_ui3_try.n,"a click does nothing, as in 0.42.7");
        select(1);tick({.enter=true});want(as_in(now)&&!g_ui3_try.n&&g_cc_note==BUSY,"Enter says to wait, as in 0.42.7");
    }
}
int main(){
    ids={11,12,13};g_people={{"a","Ava"},{"b","Bea"},{"c","Cleo"}};
    for(int i=0;i<3;++i)read(ids[i],i+1);
    every_look();another_look();no_way();on_its_way();around();visits();of_the_street();edges();
    if(!wrong)printf("PASS %d checks: a press on a saved look puts it on, a second one keeps it, and every way back works, for Lucia and Jason\n",cases);
    else printf("%d of %d checks wrong\n",wrong,cases);
    return wrong!=0;
}
"""

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "look_click.cpp"
        path.write_text("#include <cstdarg>\n#include <deque>\n#include <memory>\n" + head + base["real"] + base["helpers"] +
                        part(base["callers"], "struct Ui3Try {", "bool reached;") + ns["presses"] + page + shared + ways + checks)
        if os.environ.get("KEEP"):
            Path(os.environ["KEEP"]).write_text(path.read_text())
        subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-ferror-limit=40", "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
        result = subprocess.run([str(path.with_suffix(""))], cwd=d).returncode
    sys.exit(result)
