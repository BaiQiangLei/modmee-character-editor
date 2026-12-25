"""Back to the original, Surprise me and a whole look, pressed while another look is on its way to Jason (look_waits).

He takes one look at a time. While one was loading, "Back to the original" took everything else off, said that it was done, and
the look came on all the same; the same went for a moment in which he cannot change his look at all. "Surprise me" and a whole
look (Everything) wrote down his own look as the one from before, because nobody's look counts as worn while one is on its way
or goes on again by itself: Undo then took off the look he had worn before the press. This runs the production code of the
presses, of the steps and of his look machine's gate, on the fixture of tests/undo_waits.py. In the game nothing of it was tried.
Run python3 tests/look_waits.py [another tree].
"""
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve()
sys.path.insert(0, str(here.parent))
neighbour = here.with_name("undo_waits.py").read_text()  # (it reads the other tree's name itself)
ns = {"__file__": str(here.with_name("undo_waits.py"))}
exec(compile(neighbour[:neighbour.index("\nwith tempfile.TemporaryDirectory()")], "undo_waits.py", "exec"), ns)
src, editor, head, part, fn = ns["src"], ns["editor"], ns["head"], ns["part"], ns["fn"]


def swap(old, new):
    global head
    assert head.count(old) == 1, old
    head = head.replace(old, new)


swap("void su_surprise_cancel(){}", "void su_surprise_cancel();")
swap("void orig_ask(unsigned){}", "int originals=0; void orig_ask(unsigned){++originals;}")
swap("enum class Stage { Ready };", "enum class Stage { Ready, WaitModel, BuildSrc };")
swap("uint32_t owner, bool cross, const std::vector<Item>& off);", "uint32_t owner, bool cross, const std::vector<Item>& off = {});")

file = src / "look_waits.inc"  # (0.42.6 has none)
new = file.read_text() if file.is_file() else ""
swap("undo_waits=true,", "undo_waits=true," + ("look_waits=true," if new else ""))
own_row = part(editor, "    case A_OWN:", "        break;\n    case ").split("\n", 1)[1]  # "Jason's own look" on the People page
presses = """
std::string orig_what(uint32_t){return "the game's own clothes";} void bs_back(const char*,bool){}
bool g_su_reselect; void su_cover(bool){} int composed;
constexpr int CPY_ALL=0; int copy_part=CPY_ALL; int cpy_mode(){return copy_part;} int own_part; void cpy_own(){++own_part;}
int chance; std::vector<int> cc_face_people(){return {chance};} int su_rand_i(size_t){return 0;}
""" + part(editor, "struct SuSurprise {", "void tw_tick();") + "void su_surprise_compose(){++composed;g_su_surp.st=3;}\n" + \
    fn(editor, "void su_surprise_cancel()\n{") + fn(editor, "void su_surprise_drop(const std::string& why, const std::string& note)\n{") + \
    fn(editor, "bool su_look_busy(bool to_ask)\n{") + "void su_surprise_tick();\n" + \
    ("int look_before_press();\n" if new else "") + fn(editor, "void su_surprise_all()\n{") + \
    part(editor, "void su_surprise_tick()\n{", "    // st 3: all is written.") + "}\n" + new + \
    fn(editor, "void lc_arm(int want)\n{") + fn(editor, "void cc_original()\n{") + "void own_look(){ switch(0){case 0:\n" + own_row + "        break;\n}}\n"
if new:
    presses = presses.replace("#include", "// #include")

main = ns["main"]
shared = main[:main.index("void cannot_now(){")] + part(main, "void confirm(){", "void whole_look(){")
checks = r"""
constexpr const char* DONE="Back to the original Jason: the game's own clothes (Undo brings your choices back).";
void begin(uint32_t who,int look){start(who,look);originals=composed=own_part=0;copy_part=CPY_ALL;g_su_surp={};slider(.5f);}
// Everything on a person, as the People page does it
void whole(int k){lc_arm(k);assert(lc_unconfirmed());cc_pick_person(k);}
const char* const PRESS[]={"Back to the original","Jason's own look"};
void back(int which){which?own_look():cc_original();}

// ---- Back to the original
void waits(){
    for(int which=0;which<2;++which)for(const Way w:{OnItsWay,FromOwn,CopyStands,Gone,JustChanged}){
        now_case=std::string(PRESS[which])+", "+WAYS[w];
        begin(J,w==FromOwn?OWN:BEA);
        g_cc_undo={step(AVA,.1f)};
        hold_up(w);
        const auto before=seen();
        back(which);
        want(same(before)&&!originals,"nothing changes");
        want(g_cc_note==WAIT,"the words say that it did not happen");
        if(w==JustChanged)g_ol.who=J;
        land();
        const int worn=w==OnItsWay||w==FromOwn?CLEO:BEA;
        want(cc_look_now()==worn,"he wears the look that was on its way, or the one he had");
        if(cc_look_now()==OWN)continue;
        back(which);
        want(g_cc_note==DONE&&originals==1&&slider()==0,"the next press takes everything off");
        land();
        want(cc_look_now()==OWN,"with the look");
        cc_undo(false);land();
        want(cc_look_now()==worn&&slider()==.5f,"and Undo brings all of it back");
    }
}
void whole_look_waits(){
    for(int which=0;which<2;++which){
        now_case=std::string(PRESS[which])+" right after a press on a person, Everything, Jason";
        begin(J,AVA);whole(BEA);
        back(which);
        want(lc_unconfirmed()&&slider()==.5f&&g_cc_undo.empty()&&!originals&&g_cc_note==WAIT,"the look is still waited for, with its step");
        if(!lc_unconfirmed()){land();want(cc_look_now()==OWN,"no look comes on after it");continue;}
        confirm();
        want(cc_look_now()==BEA&&g_cc_undo.size()==1,"it came");
        back(which);land();
        want(cc_look_now()==OWN&&originals==1,"the next press takes it off");
        now_case=std::string(PRESS[which])+" right after a press on a person, Everything, Lucia";
        begin(L,AVA);whole(BEA);
        back(which);
        want(!lc_unconfirmed()&&originals==1&&slider()==0,"she takes the next look at any time");
        land();
        want(cc_look_now()==OWN,"her own look");
    }
}
void at_once(){
    for(int which=0;which<2;++which){
        for(const Way w:{OwnComesBack,Reading}){
            now_case=std::string(PRESS[which])+", "+WAYS[w];
            begin(J,w==Reading?OWN:BEA);hold_up(w);
            const auto st=g_ol.st;
            back(which);
            want(g_cc_note==DONE&&originals==1&&slider()==0&&g_ol.st==st,"done at once, no look is asked for");
        }
        now_case=std::string(PRESS[which])+" while his look goes on again by itself";
        begin(J,BEA);g_ol.was_on=true;g_ol.st=OlState::Apply;assert(g_ol.replaying());
        back(which);
        want(g_cc_note==DONE&&g_ol.st==OlState::Back&&g_cc_undo.back().look==BEA,"that gives way");
        now_case=std::string(PRESS[which])+", he wears his own look or another one";
        for(const int look:{OWN,BEA,STREET}){
            begin(J,look);back(which);
            want(g_cc_note==DONE&&originals==1&&g_ol.st==(look==OWN?OlState::Off:OlState::Back),"as before");
        }
    }
    now_case="Jason's own clothes (Copy: Clothes) while a look is on its way";
    begin(J,BEA);copy_part=2;hold_up(OnItsWay);own_look();
    want(own_part==1&&!originals,"only the whole look waits here");
}

// ---- Surprise me: whose look its step of Undo brings back
void surprise(int before,const char* what){
    const size_t n=g_cc_undo.size();
    chance=AVA;su_surprise_all();
    want(g_su_surp.on&&g_cc_undo.size()==n+1&&g_cc_undo.back().look_ok&&g_cc_undo.back().look==before,what);
}
void surprises(){
    const char* what="Undo brings back the look that was on its way";
    now_case="Surprise me, another look is on its way (its step is on the list)";
    begin(J,BEA);hold_up(OnItsWay);surprise(CLEO,what);
    land();g_now+=1;su_surprise_tick();
    want(g_ol.model==ids[AVA]&&ol_busy(),"the Surprise asks for its look once that one is on");
    land();for(int i=0;i<4&&!composed;++i)g_now+=1,su_surprise_tick();
    want(composed==1&&cc_look_now()==AVA,"and is put together");
    cc_undo(false);land();
    want(cc_look_now()==CLEO&&slider()==.5f,what);
    now_case="Surprise me, a look is on its way, his own look before it";
    begin(J,OWN);hold_up(FromOwn);surprise(CLEO,what);
    now_case="Surprise me while his look goes on again by itself";
    begin(J,BEA);g_ol.was_on=true;g_ol.st=OlState::Apply;surprise(BEA,"Undo brings back the look he wears");
    now_case="Surprise me, the look of somebody who is not on the list is on its way";
    begin(J,BEA);hold_up(OnItsWay);g_ol.model=99;surprise(STREET,"the step says so");
    land();for(int i=0;i<4&&!composed;++i)g_now+=1,su_surprise_tick(),land();
    want(composed==1&&cc_look_now()==AVA,"the Surprise is put together");
    cc_undo(false);
    want(g_cc_note.find("not on the list")!=std::string::npos&&cc_look_now()==AVA,"Undo leaves its look on and says why");
    now_case="Surprise me, nothing is on its way";
    for(const int look:{OWN,BEA,CLEO}){begin(J,look);surprise(look,"the look he wears");begin(L,look);surprise(look,"the look she wears");}
    for(const Way w:{CopyStands,OwnComesBack,Reading}){
        now_case=std::string("Surprise me, ")+WAYS[w];
        begin(J,w==Reading?OWN:BEA);hold_up(w);surprise(w==CopyStands?BEA:OWN,"as before");
    }
    for(const uint32_t who:{J,L})for(const bool worn:{false,true}){
        now_case=std::string("Surprise me right after a press on a person, Everything, ")+(who==J?"Jason":worn?"Lucia, the look is on, its clothes are not":"Lucia");
        if(worn&&who==J)continue;
        begin(who,CLEO);whole(BEA);
        if(worn)g_bc_want=-1,g_cfg.src_model=ids[BEA];
        surprise(CLEO,"that look never came with its own step: Undo goes back to before it");
        want(!lc_unconfirmed(),"it is called off");
    }
}
// ---- Everything while his look goes on again by itself
void whole_look_in_a_repeat(){
    now_case="Everything while his look goes on again by itself";
    begin(J,CLEO);g_ol.was_on=true;g_ol.st=OlState::Hold;assert(g_ol.replaying()&&!ol_pick_blocked());
    whole(BEA);confirm();
    want(cc_look_now()==BEA&&g_cc_undo.size()==1,"the look came with its step");
    cc_undo(false);land();
    want(cc_look_now()==CLEO&&slider()==.5f,"Undo brings back the look he wore");
}
"""
off = r"""
// look_waits=0 is 0.42.6
void switched_off(){
    now_case="look_waits=0";
    begin(J,BEA);g_cfg.look_waits=false;hold_up(OnItsWay);cc_original();
    want(g_cc_note==DONE&&originals==1&&slider()==0,"Back to the original says that it is done");
    land();want(cc_look_now()==CLEO,"and the look comes on all the same");
    begin(J,BEA);g_cfg.look_waits=false;hold_up(CopyStands);own_look();
    want(g_cc_note==DONE&&g_ol.st==OlState::On,"the look stays while the hidden copy stands");
    begin(J,BEA);g_cfg.look_waits=false;hold_up(OnItsWay);surprise(OWN,"the step of the Surprise holds his own look");
    begin(J,AVA);g_cfg.look_waits=false;whole(BEA);surprise(OWN,"also over a whole look");
    begin(L,AVA);g_cfg.look_waits=false;whole(BEA);surprise(AVA,"Lucia: the look worn then");
    begin(J,CLEO);g_cfg.look_waits=false;g_ol.was_on=true;g_ol.st=OlState::Hold;whole(BEA);
    want(g_lc.prior->look==OWN,"and so does the step of a whole look in a repeat");
}
""" if new else "void switched_off(){}\n"
run = r"""
int main(){
    ids={11,12,13};g_people={{"a","Ava"},{"b","Bea"},{"c","Cleo"}};
    waits();whole_look_waits();at_once();surprises();whole_look_in_a_repeat();switched_off();
    if(!wrong)printf("PASS %d checks: Back to the original waits for a look on its way, whole; Undo of Surprise me and of a whole look brings back whose look it was\n",cases);
    else printf("%d of %d checks wrong\n",wrong,cases);
    return wrong!=0;
}
"""
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "look_waits.cpp"
    path.write_text(head + ns["real"] + ns["helpers"] + ns["callers"] + presses + shared + checks + off + run)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
    result = subprocess.run([str(path.with_suffix(""))], cwd=d).returncode
sys.exit(result)
