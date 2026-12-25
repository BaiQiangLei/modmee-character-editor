"""Undo and Redo while Jason cannot change his look just now.

He takes one look at a time and refuses the next until that one is on him. A press on a person says so and changes nothing. Undo
and Redo took their step off the list all the same and said "Undone", and the look of the step was lost. This runs the
production code of the steps, of the presses that take one back and of his look machine's gate (other_look.inc) on the
fixture of tests/body_presets.py. In the game nothing of it was tried.
Run python3 tests/undo_waits.py [another tree].
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source" / "src"
editor = (src / "creator.inc").read_text()
other = (src / "other_look.inc").read_text()
group = (src / "group_pick_menu.inc").read_text()

fixture = Path(__file__).with_name("body_presets.py").read_text()  # (the stand-ins of this tree, the code of the other)
ns = {"__file__": str(root / "tests" / "body_presets.py")}
exec(compile(fixture[:fixture.index("with tempfile.TemporaryDirectory()")], "body_presets.py", "exec"), ns)
head = ns["code"][:ns["code"].index("int main(){")]


def swap(old, new):
    global head
    assert head.count(old) == 1, old
    head = head.replace(old, new)


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


# His look machine: the real state, gate and request in place of the fixture's small ones.
line = next(x for x in head.split("\n") if x.startswith("struct OlState {"))
swap(line, """#include "core/delivery.hpp"
#include "core/redress.hpp"
struct SpawnTask {}; struct IdOut {}; constexpr uint32_t INVALID_MODEL_ID=0;
""" + part(other, "struct OlState {", "void ol_word_drop("))
swap("void ol_ask(int,uint64_t,const std::string&){g_ol.st=OlState::Off;}\n", "void ol_ask(int,uint64_t,const std::string&);\n")
swap("bool ol_busy() { return false; }\n", part(other, "bool ol_busy() {", "\n") + "\n")
swap("bool hv_on() { return false; }\n", "bool reading=false; bool hv_on() { return reading; }\n")
swap("bool group_undo_other(const GroupReads&){return false;}", "bool group_undo_other(const GroupReads&);")
swap("void ol_stop_replay(){} bool ol_pick_blocked(){return false;} std::string hv_status(){return {};}", 'void ol_stop_replay(); bool ol_pick_blocked(); std::string hv_status(){return "5 of 9";}')
swap("bool exists(Ped p) { return bs_same(p,me)||p.lo==3; }\n", "bool gone=false; bool exists(Ped p) { return !gone && (bs_same(p,me)||p.lo==3); }\n")
swap("struct { bool enabled=false,", "struct { bool group_rows=true, enabled=false,")
swap("bool cc_ui3_on(){return false;}", "bool cc_ui3_on(){return true;}")
# A whole look (Everything) that is not confirmed yet: the real wait and its end; lc_tick's commit is main's confirm().
swap("bool whole_loading=false;\nbool lc_unconfirmed(){return whole_loading;}\n", "bool lc_unconfirmed();\n")
swap("void lc_cancel() {}\n", "void lc_cancel();\n")
swap("struct {bool on=false; uint64_t target=0; unsigned who=0;}g_lc;\n", "")
swap(fn(head, "bool full_pending(uint32_t who)\n{"), "bool full_pending(uint32_t);\n")
swap(fn(head, "bool full_pick(uint32_t who, uint64_t model)\n{"), "bool full_pick(uint32_t,uint64_t);\n")
swap("int cc_look_now();            // (below)\n", "int cc_look_now();\n#include \"core/whole.hpp\"\n" + part(editor, "struct LookClothes {", "void full_target("))
swap("int picked=-9;\nvoid cc_pick_person(int k){picked=k;}\n", "")

real = """constexpr int BC_STREET=-6;
uint64_t g_bc_street; bool g_ol_own_asked,g_ol_picked_in_subj; List g_ol_base_own;
void live_cancel(){} void ol_drop(uint32_t&){} void ol_base_load(){} void ol_prev_drop(){} bool ol_try_cached(uint64_t){return false;}
uint32_t model_id_of(uint64_t m){return uint32_t(m);} void cc_pick_hold(){} void reset_layers(uint32_t){}
bool group_person_put(int){return false;}
void cc_look_after_original(){}  // tests/look_after_original.py
struct{struct{void reset(){}}delivery;}g_look_backend;
""" + fn(editor, "void full_target(uint32_t who, uint64_t model)\n{") + fn(editor, "bool full_pending(uint32_t who)\n{") + fn(editor, "bool full_pick(uint32_t who, uint64_t model)\n{") + \
    fn(editor, "bool lc_unconfirmed()\n{") + fn(editor, "void lc_cancel()\n{") + \
    fn(other, "void ol_stop_replay()\n{") + fn(other, "void ol_forget_actions()\n{") + fn(other, "bool ol_pick_blocked()\n{") + \
    fn(other, "void ol_ask(int kind, uint64_t model, const std::string& label)\n{") + fn(editor, "void cc_pick_person(int k)\n{")

OWN = "bool group_undo_other(const GroupReads& map)"
helpers = fn(group, "uint64_t group_look_model()\n{").replace("group_pick::model_at(w)", "ids[w]")
helpers += fn(group, OWN + "\n{") if OWN in group else ""  # 0.42.5 did not ask
callers = part(editor, "struct Ui3Try {", "int g_ui3_slot_more") + "constexpr int P_OUTFITS=77;\n" + fn((src / "ui1.inc").read_text(), "bool su_ui3_try_live()") + """
bool reached;
void tile(){ if(true) {
""" + part(editor, "        if (g_ui3_try.n && g_ui3_try.page == P_OUTFITS && su_ui3_try_live()) {  // another outfit",
            "    // copy modes: Clothes, Hair, Makeup & tattoos from a person (or their own part back) are") + """    reached=true;
}
void esc(){ if(false) {
""" + part(editor, "            } else if (cc_ui3_on() && g_cc.page == g_ui3_try.page && su_ui3_try_live()", "            } else if (cc_ui3_on() && now.tab > 0") + """}
}
"""

main = r"""
constexpr uint32_t L=PERSCHAR_LUCIA,J=PERSCHAR_JASON;
constexpr int OWN=-1,AVA=0,BEA=1,CLEO=2,STREET=-3;  // cc_look_now()
constexpr const char* WAIT="Still loading the previous look. Try again in a moment.";
constexpr const char* READS="Still reading everyone (5 of 9): wait for it, or stop it on Saved characters.";
int cases=0,wrong=0;
std::string now_case;
void want(bool ok,const char* what){
    ++cases;
    if(!ok)++wrong,printf("WRONG %s: %s (look %d, Undo %zu, Redo %zu, slider %.1f, \"%s\")\n",now_case.c_str(),what,cc_look_now(),g_cc_undo.size(),g_cc_redo.size(),g_cc_over.count(7)?g_cc_over[7]:0.f,g_cc_note.c_str());
}
bool starts(const char* with){return g_cc_note.rfind(with,0)==0;}
uint64_t model_of(int look){return look==STREET?99:look<0?0:ids[look];}
void slider(float v){g_cc_over.clear();if(v)g_cc_over[7]=v;}
float slider(){return g_cc_over.count(7)?g_cc_over[7]:0.f;}
// F5 is open on that character, who wears that look
void start(uint32_t who,int look){
    g_now+=100;gone=reading=false;g_lc={};g_cc_undo.clear();g_cc_redo.clear();g_cc_undo_key=0;g_ol={};g_cfg={};g_ui3_try={};
    g_group_read.clear();another_person=false;g_cc_size=0;slider(0);g_wear={};g_full_model=0;body_preset::forget();
    g_who_played=g_cc_who=g_subj.real_who=g_subj.who=who;g_subj.on=g_cc.open=true;g_cc.page=0;g_bc_want=-1;
    g_ol.who=who;g_ol_kick=g_ol_kick_real=g_ol_kick_force=false;
    if(who==J){if(look!=OWN)g_ol.st=OlState::On,g_ol.model=model_of(look),g_ol.label="before";}
    else g_cfg.enabled=look!=OWN,g_cfg.src_model=model_of(look);
    g_cc_note="before";
}
// The machine has done what it was asked for, and its hidden copy is gone
void land(){
    if(g_who_played==J){
        const auto model=g_ol.model;
        const bool own=g_ol.st==OlState::Back||g_ol.st==OlState::Off||reading;
        g_ol={};g_ol.who=J;
        if(!own)g_ol.st=OlState::On,g_ol.model=model;
    }else if(const int w=g_bc_want.exchange(-1);w!=-1)g_cfg.enabled=w>=0,g_cfg.src_model=w>=0?ids[w]:0;
    gone=reading=false;g_now+=5;
}
// One step of the list: that look and that slider were there before a press that changed the look (or only the slider)
CcSnap step(int look,float v,bool with_look=true,const char* what=""){
    CcSnap s=cc_snap_take();
    s.look=look;s.look_ok=with_look;s.over.clear();if(v)s.over[7]=v;s.what=what;
    return s;
}
struct List4{size_t undo,redo;float v;int look;OlState::St st;uint64_t model;};
List4 seen(){return {g_cc_undo.size(),g_cc_redo.size(),slider(),cc_look_now(),g_ol.st,g_ol.model};}
bool same(const List4& a){const auto b=seen();return a.undo==b.undo&&a.redo==b.redo&&a.v==b.v&&a.look==b.look&&a.st==b.st&&a.model==b.model;}

// ---- why he cannot take a look just now
enum Way{OnItsWay,FromOwn,CopyStands,OwnComesBack,Reading,Gone,JustChanged,Ways};
const char* const WAYS[]={"another look is on its way","a look is on its way, his own look before it","the hidden copy still stands","his own look is on its way back",
    "everyone is being read","he is not there for a moment","right after a change of character"};
void hold_up(Way w){
    switch(w){
    case OnItsWay: g_ol.st=OlState::Hold;g_ol.was_on=true;g_ol.prev_model=g_ol.model;g_ol.model=ids[CLEO];break;
    case FromOwn: g_ol.st=OlState::WaitSpawn;g_ol.model=ids[CLEO];break;
    case CopyStands: g_ol.src={9,9};g_ol.ours=true;break;
    case OwnComesBack: g_ol.st=OlState::Back;break;
    case Reading: g_ol.st=OlState::Find;g_ol.read_only=reading=true;break;
    case Gone: gone=true;break;
    case JustChanged: g_ol.who=L;break;
    default:break;
    }
}
void cannot_now(){
    for(int w=0;w<Ways;++w)for(const bool redo:{false,true}){
        now_case=std::string(redo?"Redo":"Undo")+", "+WAYS[w];
        const bool own=w==FromOwn||w==Reading;                     // what he wears before
        const int to=w==FromOwn?OWN:AVA;                           // the look of the step
        start(J,own?OWN:BEA);slider(.5f);
        (redo?g_cc_redo:g_cc_undo)={step(CLEO,.1f),step(to,.3f,true,"Ava's whole look and clothes")};
        hold_up(Way(w));
        const auto before=seen();
        cc_undo(redo);
        want(same(before),"nothing changes and the step stays on the list");
        want(g_cc_note==(w==Reading?READS:WAIT),"the words say that it did not happen");
        cc_undo(redo);
        want(same(before)&&g_ol.st==before.st,"a third press at once does nothing either");
        if(w==JustChanged)g_ol.who=J;                              // the look machine has noticed him
        land();g_cc_note.clear();
        cc_undo(redo);
        want((redo?g_cc_redo:g_cc_undo).size()==1&&(redo?g_cc_undo:g_cc_redo).size()==1,"the next press takes the step");
        want(starts(redo?"Redone: Ava's":"Undone: Ava's")&&slider()==.3f,"... and says so, with its sliders");
        land();
        want(cc_look_now()==to,"the look of the step is on");
        const int was=(redo?g_cc_undo:g_cc_redo).back().look;
        want(was==(w==OnItsWay||w==FromOwn?CLEO:w==OwnComesBack||w==Reading?OWN:BEA),"the other list holds the look he wore then");
    }
}
// Two presses on Undo one after the other, a look on each step: the second waits for the first
void two_in_a_row(){
    now_case="Undo twice, a look on each step";
    start(J,CLEO);
    g_cc_undo={step(AVA,0),step(BEA,.2f)};
    cc_undo(false);
    want(starts("Undone")&&g_ol.st!=OlState::On&&g_cc_undo.size()==1,"the first one goes through");
    cc_undo(false);
    want(g_cc_undo.size()==1&&g_cc_note==WAIT,"the second one waits");
    cc_undo(true);
    want(g_cc_redo.size()==1&&g_cc_note==WAIT,"so does Redo of the first one");
    land();want(cc_look_now()==BEA,"the look of the first step");
    cc_undo(false);land();want(cc_look_now()==AVA&&g_cc_undo.empty(),"the look of the second step");
    cc_undo(true);land();want(cc_look_now()==BEA,"Redo");
    cc_undo(true);land();want(cc_look_now()==CLEO&&g_cc_redo.empty(),"Redo again");
}
// What does not need him: a step without a look, or with the look he wears
void goes_through(){
    for(int w=0;w<Ways;++w)for(const bool redo:{false,true}){
        now_case=std::string(redo?"Redo":"Undo")+" of a slider, "+WAYS[w];
        start(J,w==FromOwn||w==Reading?OWN:BEA);slider(.5f);
        (redo?g_cc_redo:g_cc_undo)={step(AVA,.3f,false)};
        hold_up(Way(w));
        const auto st=g_ol.st;
        cc_undo(redo);
        want(slider()==.3f&&(redo?g_cc_redo:g_cc_undo).empty()&&starts(redo?"Redone":"Undone")&&g_ol.st==st,"done at once, his look stays as it is");
    }
    for(const Way w:{CopyStands,Reading,Gone}){
        now_case=std::string("Undo of a step with the look he wears, ")+WAYS[w];
        start(J,w==Reading?OWN:BEA);slider(.5f);
        g_cc_undo={step(w==Reading?OWN:BEA,.3f)};
        hold_up(w);
        const auto st=g_ol.st;
        cc_undo(false);
        want(slider()==.3f&&g_cc_undo.empty()&&starts("Undone")&&g_ol.st==st,"done at once, no look is asked for");
    }
    now_case="nothing on the list, a look on its way";
    start(J,BEA);hold_up(OnItsWay);cc_undo(false);want(g_cc_note=="Nothing to undo.","the words");
    cc_undo(true);want(g_cc_note=="Nothing to redo.","the words of Redo");
}
// His look goes on again by itself (after a load, a change of clothes): that gives way to the step
void replay(){
    for(const int to:{OWN,AVA,BEA})for(const bool redo:{false,true}){
        now_case=std::string(redo?"Redo":"Undo")+" to "+(to==OWN?"his own look":to==AVA?"another look":"the same look")+" while his look goes on again by itself";
        start(J,BEA);
        (redo?g_cc_redo:g_cc_undo)={step(to,.3f)};
        g_ol.was_on=true;g_ol.st=OlState::Apply;
        assert(g_ol.replaying()&&!ol_pick_blocked());
        cc_undo(redo);
        want(starts(redo?"Redone":"Undone")&&slider()==.3f&&(redo?g_cc_redo:g_cc_undo).empty(),"done with one press");
        want((redo?g_cc_undo:g_cc_redo).back().look==BEA,"the other list holds the look he wore");
        land();want(cc_look_now()==to,"the look of the step is on");
    }
}
// Everything from a person: its own step comes onto the list when the look is confirmed (lc_tick)
void everything(uint32_t who,int k){
    g_lc.on=true;g_lc.at=g_now;g_lc.want=k;g_lc.who=who;
    g_lc.prior=std::make_unique<CcSnap>(cc_snap_take());full_snapshot(*g_lc.prior);
    cc_pick_person(k);
}
void confirm(){
    land();
    if(!lc_unconfirmed())return;  // (0.42.5: called off by the press)
    g_lc.prior->what="Bea's whole look and clothes";
    g_cc_undo.push_back(std::move(*g_lc.prior));g_cc_redo.clear();g_lc.prior.reset();lc_cancel();
    slider(0);
}
void whole_look(){
    for(const uint32_t who:{J,L})for(const bool below:{false,true})for(const bool redo:{false,true}){
        if(redo&&below)continue;
        now_case=std::string(redo?"Redo":"Undo")+" right after a press on a person, Everything, "+(who==J?"Jason":"Lucia")+(below?", a slider step before it":", no step before it");
        start(who,AVA);slider(.5f);
        if(below)g_cc_undo={step(AVA,.3f,false)};
        everything(who,BEA);
        cc_undo(redo);
        want(lc_unconfirmed()&&slider()==.5f&&g_cc_undo.size()==size_t(below),"the look is still waited for, the step before it stays");
        want(g_cc_note==WAIT,"the words say that it did not happen");
        if(!lc_unconfirmed())continue;
        confirm();
        want(cc_look_now()==BEA&&g_cc_undo.size()==1+size_t(below),"the look came with its own step");
        cc_undo(false);land();
        want(cc_look_now()==AVA&&slider()==.5f&&starts("Undone: Bea's whole look and clothes"),"the next Undo takes the whole look back");
        cc_undo(true);land();
        want(cc_look_now()==BEA&&g_cc_redo.empty(),"Redo puts it on again");
    }
}
// The look of the step is of somebody who is not on the list: it cannot be asked for by its place there
void not_on_the_list(){
    for(const uint32_t who:{J,L})for(const bool redo:{false,true}){
        now_case=std::string(redo?"Redo":"Undo")+" to somebody who is not on the list, "+(who==J?"Jason":"Lucia");
        start(who,BEA);
        (redo?g_cc_redo:g_cc_undo)={step(STREET,.3f)};
        cc_undo(redo);land();
        want(slider()==.3f&&(redo?g_cc_redo:g_cc_undo).empty(),"the rest of the step is done");
        want(cc_look_now()==BEA&&g_cc_note.find("not on the list")!=std::string::npos&&starts(redo?"Redone":"Undone"),"the words say that the look stays");
        start(who,STREET);(redo?g_cc_redo:g_cc_undo)={step(STREET,.3f)};cc_undo(redo);
        want(g_cc_note.find("not on the list")==std::string::npos,"not when that look is worn already");
    }
}
// The same model, but the step means somebody else of the group (group_rows)
void of_a_group(){
    for(const bool stands:{true,false}){
        now_case=std::string("Undo to somebody else of the same group, ")+(stands?WAYS[CopyStands]:"he can take a look");
        start(J,BEA);
        g_group_read[ids[BEA]].read=5;
        g_cc_undo={step(BEA,.3f)};                                 // person 5 at that step
        g_group_read[ids[BEA]].read=6;
        another_person=true;                                       // (what the real group_undo says then)
        if(stands)hold_up(CopyStands);
        cc_undo(false);
        want(stands==(g_cc_undo.size()==1&&g_cc_note==WAIT&&slider()==0&&g_group_read[ids[BEA]].read==6),stands?"waits as well":"goes through");
        if(!stands)want(ol_busy()&&g_ol.model==ids[BEA],"the look is asked for again");
        else{
            g_cfg.group_rows=false;cc_undo(false);
            want(g_cc_undo.empty(),"group_rows=0: the same look, nothing to wait for");
        }
    }
}
// Esc / B, and the tile of another saved outfit, take a step back too, with words of their own
void with_words_of_their_own(){
    for(const Way w:{OnItsWay,Reading}){
        now_case=std::string("Esc / B on a saved character tried on, ")+WAYS[w];
        const bool own=w==Reading;
        start(J,own?OWN:BEA);slider(.5f);g_cc.page=5;
        g_cc_undo={step(AVA,.3f,true,"Look 2")};
        g_ui3_try={2,J,1,"Look 2",5};
        hold_up(w);
        const auto before=seen();
        esc();
        want(same(before)&&g_ui3_try.n==2&&su_ui3_try_live(),"it stays tried on");
        want(g_cc_note==(own?READS:WAIT),"the words say so");
        land();esc();
        want(!g_ui3_try.n&&g_cc_note=="Back to before Look 2."&&g_cc_undo.empty()&&slider()==.3f,"the next press takes it off");
        land();want(cc_look_now()==AVA,"with its look");
    }
    now_case="another outfit's tile while one is tried on and a whole look is on its way";
    start(J,AVA);g_cc.page=P_OUTFITS;
    everything(J,BEA);
    g_cc_undo={step(AVA,.3f,false,"Outfit 1")};g_ui3_try={1,J,1,"Outfit 1",P_OUTFITS};
    reached=false;tile();
    want(!reached&&g_cc_undo.size()==1&&g_ui3_try.n==1&&g_cc_note==WAIT,"nothing is put on over it");
    confirm();g_cc_undo={step(BEA,.3f,false,"Outfit 1")};
    reached=false;tile();
    want(reached&&g_cc_undo.empty()&&!g_ui3_try.n&&slider()==.3f,"then the first one goes off and the second can go on");
}
// undo_waits=0 is 0.42.5: the step goes off the list, "Undone", and the look he should get is lost
void switched_off(){
    now_case="undo_waits=0, another look is on its way";
    start(J,BEA);slider(.5f);g_cfg.undo_waits=false;
    g_cc_undo={step(AVA,.3f)};hold_up(OnItsWay);
    cc_undo(false);
    want(g_cc_undo.empty()&&starts("Undone")&&slider()==.3f&&g_ol.model==ids[CLEO],"as in 0.42.5");
    now_case="undo_waits=0, a whole look is on its way";
    start(L,AVA);g_cfg.undo_waits=false;g_cc_undo={step(AVA,.3f,false)};everything(L,BEA);
    cc_undo(false);
    want(!lc_unconfirmed()&&g_cc_undo.empty()&&starts("Undone"),"as in 0.42.5");
}
int main(){
    ids={11,12,13};g_people={{"a","Ava"},{"b","Bea"},{"c","Cleo"}};
    cannot_now();two_in_a_row();goes_through();replay();whole_look();not_on_the_list();of_a_group();with_words_of_their_own();switched_off();
    if(!wrong)printf("PASS %d checks: a step whose look he cannot take just now stays on the list, whole, and the next press does it; both leads, Undo and Redo\n",cases);
    else printf("%d of %d checks wrong\n",wrong,cases);
    return wrong!=0;
}
"""
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "undo_waits.cpp"
    path.write_text(head + real + helpers + callers + main)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
    result = subprocess.run([str(path.with_suffix(""))], cwd=d).returncode
sys.exit(result)
