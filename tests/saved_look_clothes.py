"""A saved character with somebody's whole look keeps the clothes of that look when F5 closes (modmee.ini saved_look_clothes=1, 0.43.0).

A saved look of somebody, with nothing picked in the wardrobe, went on Lucia with one click. F5 showed it with its clothes, F5
closed, and she had the look and her own clothes. Two gates stand between F5's copy and the played one, and both have to open:
the outfit still due from "Back to the original" (0.42.9, tests/look_after_original.py), and "is this the game's outfit or one
chosen in F5" (game_layers). A look from the list always told the second gate that it was chosen, a saved one did not. Jason has
the same gate. The program runs the mod's own code of the click, Undo, Back to the original, the close of F5, the keeper and the
list the played one is asked to wear, on the fixture of tests/body_presets.py. The game, the people and the pieces are made up.
In the game nothing of it was tried.
Run: python3 tests/saved_look_clothes.py [another tree]"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source" / "src"
editor, gate, wear, orig, plugin = ((src / n).read_text() for n in ("creator.inc", "dressgate.inc", "wear_ui.inc", "orig.inc", "plugin.cpp"))

fixture = (root / "tests" / "body_presets.py").read_text()
ns = {"__file__": str(root / "tests" / "body_presets.py")}
exec(compile(fixture[:fixture.index("with tempfile.TemporaryDirectory()")], "body_presets.py", "exec"), ns)
head = ns["code"][:ns["code"].index("int main(){")]
part, fn = ns["part"], ns["fn"]
SWITCH = "saved_look_clothes" in plugin  # not in 0.42.9


def swap(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def between(text, start, stop):
    return part(text, start, stop)[len(start):]


if "saved_look_clothes=true" not in head:
    head = swap(head, "body_keeps_face=true,", "body_keeps_face=true,saved_look_clothes=true,")
head = swap(head, "body_keeps_face=true,", "body_keeps_face=true,look_after_original=true,") if "look_after_original=" not in head else head
head = swap(head, "using List = std::vector<Item>;", "using List = std::vector<Item>;\nbool garment(uint32_t h){return h>>16==0xc10a;}  // the clothes of this test\n")
# two bodies: the played one and F5's copy
head = swap(head, "List capture(Ped p) { assert(exists(p)); return worn; }", "List on_player;\nList capture(Ped p) { assert(exists(p)); return p.lo==3 ? worn : on_player; }")
head = swap(head, "List items,before;};", "List items,before;int puts=0;bool again=false;double verify_at=0;bool current(uint32_t player) const;};")
head = swap(head, "bool orig_due_for(uint32_t) { return false; }", "bool orig_due_for(uint32_t who);")
head = swap(head, "void orig_cancel(unsigned){} void orig_ask(unsigned){}", "void orig_cancel(uint32_t);void orig_ask(uint32_t);")
head = swap(head, "struct { void request(uint32_t,uint32_t){} } g_orig_guard;",
            "struct OrigGuard{enum State{Idle,Requested};State state=Idle;uint32_t who=0;void request(uint32_t,uint32_t){}}g_orig_guard;")
head = swap(head, "void ol_ask(int,uint64_t,const std::string&){g_ol.st=OlState::Off;}",
            "int ol_kind=-1;uint64_t ol_asked=0;\nvoid ol_ask(int kind,uint64_t m,const std::string&){ol_kind=kind;ol_asked=m;}")
head = swap(head, "void cc_pick_person(int k){picked=k;}", "")
head = swap(head, "bool ol_clothing(uint32_t h){return h==0x77448899;}", "bool ol_clothing(uint32_t h){return garment(h);}")
head = swap(head, "bool gt_preview_piece(Item){return false;}", "bool gt_preview_piece(Item i){return garment(i.h);}")
head = swap(head, "const List& person_cloth(uint64_t){return clothes;}", "std::map<uint64_t,List> cloth_of;\nconst List& person_cloth(uint64_t m){return cloth_of[m];}")
head = swap(head, "bool ol_cross(){return false;}", "bool ol_cross(){return g_ol.model&&g_ol.model==ids[5];}")
head = swap(head, "int wd_main_sex(uint32_t){return sex;}", "int wd_main_sex(uint32_t who){return who==PERSCHAR_JASON&&ol_cross()?1:sex;}  // the body they show")
head = swap(head, "struct HcSpec{}g_cc_hair;", "struct HcSpec{bool operator==(const HcSpec&)const=default;}g_cc_hair;")
head = swap(head, "struct {unsigned who=0;}g_wd_yield;", "struct {unsigned who=0;bool holds(uintptr_t,uint32_t,uint32_t)const{return false;}}g_wd_yield;")
# a picked piece lies over the list (the catalogue does not know the pieces of this test, so none takes another's place)
head = swap(head, "List wd_merge(const List& w,const WearSet&,bool,bool=false){assert(false);return w;}",
            "List wd_merge(const List& w,const WearSet& set,bool,bool=false){List r=w;for(const auto& [k,v]:set.kinds)for(auto i:v)if(!contains(r,i.h))r.push_back(i);return r;}")
# the wardrobe's part of an Undo step, as in tests/undo_keeps_look.py
head = swap(head, "bool su_undo_wd_take(std::map<int,List>&,uint32_t& owner,bool&,List*){owner=g_cc_who;return false;}\n",
            "struct {const WearSet* committed(int)const{return nullptr;} void clear_focus(){}} g_sup;\nint su_owner(){return 0;}\nbool g_su_reselect=false;\n"
            "void wd_undo_picks(const std::map<int,List>&){}\n" + fn(editor, "bool su_undo_wd_take(std::map<int, std::vector<Item>>& kinds, uint32_t& owner, bool& cross, std::vector<Item>* off = nullptr)\n{"))
head = swap(head, "void su_undo_wd_put(const std::map<int,List>&,uint32_t,bool,const List&){}\n",
            fn(editor, "void su_undo_wd_put(const std::map<int, std::vector<Item>>& kinds, uint32_t owner, bool cross, const std::vector<Item>& off = {})\n{"))
# the second gate and the opening of F5: the real ones
layers = head[head.index("struct {\n    bool edited=false,style=false;"):]
layers = layers[:layers.index("} g_game_layers;\n") + len("} g_game_layers;\n")]
head = swap(head, layers, part(gate, "struct OwedPick {", "// A catalog revision is not an outfit choice.") +
            part(gate, "struct GameLayers {", "    // The editor's outfit is a single change") +
            part(gate, "    bool keep(uint32_t w, uintptr_t p, uint32_t gen) const {", "GameLayers g_game_layers;") + "GameLayers g_game_layers;\n")
opening = head[head.index("struct {\n    unsigned kit=0,load=0;"):]
opening = opening[:opening.index("} g_cc_opening_outfit;\n") + len("} g_cc_opening_outfit;\n")]
head = swap(head, opening, "extern bool g_game_open_fit;\nbool wd_hair_fitted();\n" + part(editor, "struct CcOpeningOutfit {", "bool full_look_edited()"))
head = swap(head, "bool wd_prepare_close(uint32_t,List&,List&){assert(false);return false;}", "bool wd_prepare_close(uint32_t,List&,List&);")

# F5 closes: from Jason's own part to the end of what is given out
CLOSE = "                if (!relook && !gone && d.ptr && g_subj.who == real && real == PERSCHAR_JASON"
close = part(editor, CLOSE, "                if (!relook)  // (made again for another look")
assert "commit_outfit(real);" in close and "wd_close_player(d);" in close and "owe_pick(real);" in close
keep = part(wear, "void wd_keep_tick()\n{", "    if (shower_active(g_who_played)) return;")
preserve = part(keep, "    const bool preserve=", ";\n") + ";\n"
leaves = "    if (!g_cc.open && !g_subj.on && (preserve || g_wd_kind_slots.empty())) {\n"
assert "        g_wd_exact = WdExact{};\n" in part(keep, leaves, "    }\n"), "the keeper drops the copy's list while the outfit is the game's"
exact = part(plugin, "    const bool exact = !g_subj.on && !g_cc.open && wd_exact_live(who) &&", ";\n") + ";\n"
want = "    const auto want = exact ? g_wd_exact.items : want_from(now);\n"
assert plugin.count(want) == 1

real = "bool WdExact::current(uint32_t player) const {" + between(wear, "    bool current(uint32_t player) const {", "\n    }\n") + "\n}\n" + r"""
struct {} g_checks[2];
auto& original_check(uint32_t w){return g_checks[w==PERSCHAR_JASON];}
""" + part(orig, "struct OrigDue {", "bool orig_pe_on()") + part(orig, "inline OrigDue& orig_due_of", "// the row's Undo") + fn(orig, "void orig_cancel(uint32_t who)\n{") + r"""
int g_gt_cur=0;
void wd_drop_copy_request(){}
unsigned g_outfit_epoch=0;
""" + fn(gate, "void reset_layers(uint32_t who)\n{") + r"""
void orig_ask(uint32_t who){auto& d=orig_due_of(who);d=OrigDue{};d.who=who;d.requested_load=g_load_over_gen;reset_layers(who);}  // its first and last lines
void cc_pick_hold(){}
bool group_person_put(int){return false;}
""" + (fn(editor, "void cc_look_after_original()\n{") if "void cc_look_after_original()\n{" in editor else "") + fn(editor, "void cc_pick_person(int k)\n{") + r"""
bool original_waits(){return false;}
void bs_back(const char*,bool){assert(false);}
std::string orig_what(uint32_t){return "";}
""" + ("" if "void cc_head_off()" in head else "void cc_head_off(){}\n") + fn(editor, "void cc_original()\n{") + r"""
bool wd_close_jacket(uint32_t,List&,List&){return true;}
List wd_main_base(uint32_t,const List& cur){return cur;}
bool wd_fill_garments(List&,const List&,const WearSet&,int){return false;}  // no copy of this test lacks a layer
""" + fn(wear, "bool wd_prepare_close(uint32_t who, std::vector<Item>& items, std::vector<Item>& before)\n{") + fn(wear, "bool wd_exact_live(uint32_t who)\n{") + r"""
bool g_ol_own_asked=false,g_ol_picked_in_subj=false;
List g_ol_real_own;
void owe_pick(uint32_t){}  // F5's choice for somebody who is not played any more: tests/lead_change.py
bool game_style_due(uint32_t){return false;}
struct Copy:CcDoll{uintptr_t ptr=1;};
void closes(uint32_t real){
    const bool relook=false,gone=false;
    Copy d;d.who=real;
    g_cc.open=false;
""" + close + r"""
    g_wd_changed_in_subj=false;
    g_subj.on=false;
}
void keeper(){
    const bool close_check=false;  // (the check comes seconds after the close)
""" + preserve + leaves + r"""        g_wd_exact = WdExact{};
    }
}
List asked_of_her(const List& now){  // the look machine: what the played Lucia is to wear
    const uint32_t who=PERSCHAR_LUCIA;
""" + exact + want + r"""    return want;
}
"""

main = r"""
int cases=0,wrong=0;
const char* who_name="";
void say(const std::string& what,bool ok){++cases;if(!ok)++wrong;printf("%s %s: %s\n",ok?"PASS":"FAIL",who_name,what.c_str());}
List cloth(int k){List v;for(uint32_t n=1;n<=5;++n)v.push_back({0xc10a0000u+uint32_t(k+2)*0x100+n,base});return v;}  // k -1: their own, -2: a mission's
List without_cloth(List v){std::erase_if(v,[](Item i){return garment(i.h);});return v;}
List only_cloth(const List& v){List r;for(auto i:v)if(garment(i.h))r.push_back(i);std::sort(r.begin(),r.end(),[](Item a,Item b){return a.h<b.h;});return r;}
List plus(List a,const List& b){a.insert(a.end(),b.begin(),b.end());return a;}
List somebody(int k){List v=parts(k);for(uint32_t n=1;n<=4;++n)v.push_back({0xfab00000u+n,base});return plus(v,cloth(k));}
List own_body(uint32_t who){
    List v=rebuild(who,{{1,base}},[](unsigned){return false;});
    if(who==PERSCHAR_JASON)for(auto& i:v){if(place(i.h)==face)i.v=0x6fa34840;if(place(i.h)==hair)i.v=0x2324;}
    else v.push_back({0xc3705dc9u,0x2324});
    v.push_back({0xdc09f658,0x123});
    return v;
}
uint32_t W;
bool his(){return W==PERSCHAR_JASON;}
// The look asked for is on the copy and the copy has come to rest. The mod and the game do this over some frames; the lists are theirs.
void settle(){
    g_wd_copy_gen=g_wd_gen;g_wd_copy_settled=1;  // (as the copy's own step does: wd_copy_tick)
    if(!his()){
        const int k=g_bc_want.exchange(-1);
        if(k==-4){g_cfg.enabled=false;g_cfg.src_model=0;g_src_active=0;g_src_items.clear();g_src_head=0;worn=plus(own_body(W),cloth(-1));}
        else if(k>=0){g_cfg.enabled=true;g_cfg.src_model=g_src_active=ids[k];g_src_items=somebody(k);g_src_head=g_src_items[0].h;worn=somebody(k);}
        if(g_cfg.enabled&&full_pick(W,g_cfg.src_model))worn=want_from(worn);  // the look machine, on the copy
        return;
    }
    if(ol_kind==0){g_ol.st=OlState::Off;g_ol.model=0;g_ol.items.clear();worn=plus(own_body(W),cloth(-1));}
    else if(ol_kind==2){g_ol.st=OlState::On;g_ol.who=W;g_ol.model=ol_asked;const int k=int(std::find(ids.begin(),ids.end(),ol_asked)-ids.begin());g_ol.items=somebody(k);worn=somebody(k);g_ol_picked_in_subj=true;}
    if(g_ol.st==OlState::On&&full_pick(W,g_ol.model))worn=ol_want(worn);
    ol_kind=-1;
}
// F5 opens. look: the whole look they have on already, over which the game has put their own clothes meanwhile (-1: themselves)
// picked: this top is in the set since an earlier visit
void opens(int look=-1,uint32_t picked=0){
    if(picked)g_wear.kinds[0]={{picked,base}};
    g_cc.open=true;g_subj.on=true;g_subj.cross=false;++g_subj.since;g_wd_changed_in_subj=false;
    if(look>=0)g_full_model=ids[look],g_full_edit=++g_wd_gen;
    if(his()&&look>=0){g_ol.st=OlState::On;g_ol.model=ids[look];g_ol.items=somebody(look);g_ol_real_model=ids[look];}
    if(!his()&&look>=0){g_cfg.enabled=true;g_cfg.src_model=g_src_active=ids[look];g_src_items=somebody(look);g_src_head=g_src_items[0].h;}
    on_player=plus(look>=0?without_cloth(somebody(look)):own_body(W),cloth(-1));
    worn=on_player;
    g_game_open_who=g_cc_who;g_game_open_clothes=wardrobe_clothes();g_game_open_set=g_wear.kinds;g_game_open_tattoo_off=g_wear.tattoo_off;  // as cc_toggle
    g_game_open_fit=wd_hair_fitted();g_game_open_face=g_wear.face;g_game_open_full=g_full_model;g_game_open_edit=g_full_edit;
    g_cc_opening_outfit.begin();
    g_wd_copy_gen=g_wd_gen;
}
void fresh(uint32_t who){
    bp::forget();W=who;who_name=his()?"Jason":"Lucia";
    g_cc_undo.clear();g_cc_redo.clear();g_ol={};g_ol.who=who;g_cfg={};g_cfg.src_model=0;
    g_cc_who=g_who_played=g_subj.real_who=g_subj.who=who;
    sex=his()?2:1;model=his()?CC_DOLL_JASON:g_lucia_model;
    g_src_items.clear();g_src_active=g_head_active=0;g_src_head=0;g_bc_want=-1;ol_kind=-1;
    g_wear={};g_wear_alt={};g_wear_cross=false;g_full_model=0;g_cpy_from={};clear_outfit_pick();g_wd_exact={};
    g_ol_kick=g_ol_kick_real=g_ol_kick_force=g_ol_back_real=g_ol_own_asked=g_ol_picked_in_subj=false;g_ol_real_model=0;g_ol_real_own.clear();
    g_orig_dues[0]=g_orig_dues[1]=OrigDue{};
    g_wd_copy_settled=1;g_gt_on=true;g_cc.page=0;++g_wd_gen;
    g_game_layers={};g_game_layers.observe(who,real_player_ptr(),g_load_over_gen,true);  // the game gave them the outfit they wear
    g_now+=10;
}
std::string place(int k,const char* more=""){char b[120];snprintf(b,sizeof b,"look test%d\nfull_look %016llx\n",k,(unsigned long long)ids[k]);return b+std::string(more);}
bool rested=false;  // the list the copy had come to rest in before the click still counts
void click(const std::string& saved){g_now+=2;std::ofstream("slot.txt")<<saved;cc_slot_load(1);rested=g_wd_copy_settled;settle();}
void undo(bool redo=false){g_now+=2;cc_undo(redo);settle();}
// F5 closes, the keeper looks once, and the played one is asked to wear this
List outcome(){
    const List was=on_player;
    closes(W);keeper();
    if(!his()){
        if(g_cfg.enabled&&!full_pick(W,g_cfg.src_model))return was;  // a look without its own clothes: not this repair's
        return g_cfg.enabled||wd_exact_live(W)?asked_of_her(was):was;
    }
    return g_ol.st==OlState::On?ol_want(was):was;
}
bool wears(const List& l,int k){return only_cloth(l)==cloth(k);}
bool same(const List& a,const List& b){return a.size()==b.size()&&std::is_permutation(a.begin(),a.end(),b.begin());}
bool gives(){return g_game_layers.edited;}
#ifdef SWITCH
constexpr bool SW=true;
#else
constexpr bool SW=false;
#endif
int main(){
    std::filesystem::create_directory("modmee_people");
    for(int i=0;i<8;i++){
        ids.push_back(i==6?CHILD_MODELS[0]:ADULT_MODELS[i]);
        g_people.push_back({"test"+std::to_string(i),"Person"+std::to_string(i)});
        tags[i].skin=1;file(i,parts(i));cloth_of[ids[i]]=cloth(i);
    }
    const std::string bodyOnly="look test0\nskin 9\n",ownLook="size 1.0\nskin 1\n";
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        List l;
        // what is repaired
        fresh(who);opens();click(place(1));assert(same(worn,somebody(1))&&g_full_model==ids[1]);const bool before=rested;l=outcome();
        say("one click on a saved look, F5 closes: they wear its clothes",wears(l,1)&&gives());
        say("... and exactly what the copy wore",same(l,worn)&&(his()||same(g_wd_exact.items,worn)));
        say("... never what the copy had come to rest in before the click",!before);
        fresh(who);opens(1);assert(wears(worn,-1));click(place(1));const bool shown=wears(worn,1);l=outcome();
        say("a click on the saved look that is worn already, with other clothes over it: its clothes come back",wears(l,1)&&gives());
        say("... and F5's copy shows them",shown&&same(l,worn));
        // with something picked in the wardrobe
        const unsigned shirt=his()?0x6be78b02u:0xc2896a70u;
        char top[64];snprintf(top,sizeof top,"wear 0 %08x:%08x\n",shirt,base);
        fresh(who);opens();click(place(1,top));l=outcome();
        say("a saved look with a picked top: the clothes of the look and the top",wears(l,1)&&contains(l,shirt)&&gives());
        fresh(who);opens(1);click(place(1,top));l=outcome();
        say("the same on the look that is worn already",wears(l,1)&&contains(l,shirt)&&gives());
        fresh(who);opens(1,shirt);click(place(1,top));l=outcome();
        say("... and with that top chosen since an earlier visit",wears(l,1)&&contains(l,shirt)&&gives());
        fresh(who);opens();click(place(1));click(place(2));l=outcome();
        say("a second saved look in the same visit: the clothes of the second",wears(l,2)&&gives());
        fresh(who);opens();click(place(1));undo();undo(true);l=outcome();
        say("the click, Undo, Redo: the clothes of the look",wears(l,1)&&gives());
        fresh(who);opens();click(place(1));click(place(2));undo();l=outcome();
        say("two saved looks, one Undo: the clothes of the first",wears(l,1)&&gives());
        fresh(who);opens();click(place(1));cc_original();settle();assert(orig_due_for(W)&&!g_full_model);undo();l=outcome();
        say("the click, Back to the original, Undo: the clothes of the look",!orig_due_for(W)&&wears(l,1)&&gives());
        // both gates: the outfit that is due, and whose outfit it is
        fresh(who);opens(2);cc_original();settle();assert(orig_due_for(W));
        if(!his()){
            click(place(1));l=outcome();
            say("Back to the original, then a saved look: its clothes, and the original outfit is not due any more",!orig_due_for(W)&&wears(l,1)&&gives());
        }
        // what stays as it was
        fresh(who);opens();click(place(1));undo();l=outcome();
        say("the click and Undo (or Esc): nothing is changed, their own clothes stay",!g_full_model&&wears(l,-1)&&!gives()&&!g_ol_kick_force);
        fresh(who);opens(2);click(place(1));undo();l=outcome();
        say("the same with another look on: that one is back, and the game's clothes over it",g_full_model==ids[2]&&wears(l,-1)&&!gives());
        fresh(who);opens(1);click(place(1));undo();l=outcome();
        say("the look worn already, the click and Undo: the game's clothes stay over it",g_full_model==ids[1]&&wears(l,-1)&&!gives());
        fresh(who);opens(1);l=outcome();
        say("F5 opened and closed: the game's clothes stay",wears(l,-1)&&!gives());
        fresh(who);opens();click(bodyOnly);l=outcome();
        say("a saved character without a whole look: their own clothes stay",!g_full_model&&!gives());
        fresh(who);opens();click(ownLook);l=outcome();
        say("a saved character of themselves: their own clothes stay",!g_full_model&&wears(l,-1)&&!gives());
        fresh(who);opens();click(place(1));click(ownLook);l=outcome();
        say("a saved look, then one of themselves: their own clothes stay",!g_full_model&&wears(l,-1)&&!gives());
        // a saved character of themselves while a look is on: taking the look off starts F5's wardrobe over, and what the
        // saved one brings still has to count when F5 closes, as on their own body
        auto own_click=[&](){click(ownLook+top);worn=wd_merge(worn,g_wear,false);};  // (the keeper puts the picks on the copy)
        auto top_goes=[&](){return !g_full_model&&gives()&&!game_layers(W)&&(his()||contains(l,shirt));};
        fresh(who);opens(2);own_click();l=outcome();
        say("a saved character of themselves with a picked top, a look on: the top goes on",top_goes());
        fresh(who);opens();click(place(1));own_click();l=outcome();
        say("... and after a saved look in the same visit",top_goes());
        fresh(who);opens(2);own_click();undo();l=outcome();
        say("... the click and Undo: as never clicked",g_full_model==ids[2]&&wears(l,-1)&&!gives());
        fresh(who);opens(2);own_click();undo();undo(true);worn=wd_merge(worn,g_wear,false);l=outcome();
        say("... the click, Undo, Redo: the top goes on",top_goes());
        // (given out at the close, F5's choice counts, a face on, tattoos taken off)
        auto closed=[&](int look,uint32_t earlier,const std::string& saved,bool again){
            fresh(who);opens(look,earlier);click(saved);if(again){undo();undo(true);}g_wd_keep_kick=0;closes(W);
            return std::to_string(g_wd_keep_kick!=0)+std::to_string(gives())+std::to_string(g_wear.face.on())+std::to_string(g_wear.tattoo_off.size());};
        const std::string face_only=ownLook+"copyface 0000000000001234 11111111:22222222:378ad10c\n";
        const std::string tattoo_only=ownLook+"wear 38 11112222:33334444\nwearoff 38 55556666:77778888\n";
        say("a copied face alone, a look on: the close as on their own body",closed(-1,0,face_only,false)=="1010"&&closed(2,0,face_only,false)=="1010");
        say("... also after Undo and Redo",closed(2,0,face_only,true)=="1010");
        say("a tattoo taken off alone, a look on: the close as on their own body",closed(-1,0,tattoo_only,false)=="1001"&&closed(2,0,tattoo_only,false)=="1001");
        say("nothing picked after a top of an earlier visit, a look on: as on their own body",closed(-1,shirt,ownLook,false)=="1100"&&closed(2,shirt,ownLook,false)=="1100");
        // (a whole look was on when F5 opened: taking it off never gave an outfit out, and must not begin to)
        fresh(who);opens(2);click(place(1));click(bodyOnly);const bool two=g_wd_changed_in_subj;closes(W);const bool after=gives();
        fresh(who);opens(2);click(bodyOnly);const bool one=g_wd_changed_in_subj;closes(W);
        say("a saved look before one without: as that one alone",one==two&&after==gives()&&!after);
        fresh(who);opens();click(place(1));cc_original();settle();closes(W);
        say("the click, then Back to the original: the original outfit is due, nothing else goes on",orig_due_for(W)&&!gives()&&!g_wd_exact.who);
        fresh(who);opens();click("look nobody\nfull_look 00000000deadbeef\n");closes(W);
        say("a saved look of a person who is gone: nothing goes on",g_cc_note.find("Partial load")!=std::string::npos||!gives());
        say("... and their own clothes stay",!gives()&&game_layers(W));
        fresh(who);opens();click(place(1));l=outcome();on_player=l;
        g_game_layers.observe(W,real_player_ptr(),g_load_over_gen,true);  // the game puts a mission's outfit on
        on_player=plus(without_cloth(on_player),cloth(-2));keeper();
        l=his()?ol_want(on_player):asked_of_her(on_player);
        say("the game's next outfit after the close wins, as ever",wears(l,-2)&&!gives()&&!g_wd_exact.who);
        // (their next visit: the look is on since the last one, nothing is chosen)
        opens();g_game_open_full=g_full_model;g_game_open_edit=g_full_edit;g_cc_opening_outfit.begin();closes(W);
        say("the next visit without a choice gives nothing out",!gives());
        fresh(who);opens();g_cfg.look_clothes=false;click(place(1));closes(W);
        say("look_clothes=0 (a look brings no clothes): nothing goes on",!gives());
        if(SW){
            fresh(who);g_cfg.saved_look_clothes=false;opens();click(place(1));l=outcome();
            say("saved_look_clothes=0: as in 0.42.9, the look with their own clothes",wears(l,-1)&&!gives());
            fresh(who);g_cfg.saved_look_clothes=false;opens(1);const auto gen=g_wd_gen,edit=g_full_edit;click(place(1));
            const bool still=g_wd_gen==gen&&g_full_edit==edit;l=outcome();
            say("... and a click on the look that is worn moves nothing",still&&wears(l,-1)&&!gives());
        }
    }
    {   // Jason in a woman's look has always kept her clothes: the body is not his
        fresh(PERSCHAR_JASON);opens();click(place(5));const List l=outcome();
        say("one click on a saved woman's look: her clothes, as ever",wears(l,5));
    }
    printf("%s saved_look_clothes: %d of %d\n",wrong?"FAIL":"PASS",cases-wrong,cases);
    return wrong!=0;
}
"""
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "saved.cpp"
    path.write_text(head + real + main)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", *(["-DSWITCH"] if SWITCH else []), "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
    result = subprocess.run([str(path.with_suffix(""))], cwd=d).returncode
sys.exit(result)
