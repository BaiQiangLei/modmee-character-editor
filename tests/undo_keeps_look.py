"""Undo and a look chosen again in F5 (Try on, a saved outfit, a saved character).

The game shows other clothes, the player chooses their look once more, tries something else over it and presses Undo. F5 shows
the chosen look again, but up to 0.42.5 the choice itself was forgotten: F5 closed and the game's clothes stayed on. This runs
the production code of the saved characters, GTAFits' Try on, Undo and Redo and the close of F5 on the fixture of
tests/body_presets.py. In the game nothing of it was tried.
Run python3 tests/undo_keeps_look.py [another tree].
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source" / "src"
editor = (src / "creator.inc").read_text()

fixture = (root / "tests" / "body_presets.py").read_text()
ns = {"__file__": str(root / "tests" / "body_presets.py")}
exec(compile(fixture[:fixture.index("with tempfile.TemporaryDirectory()")], "body_presets.py", "exec"), ns)
head = ns["code"][:ns["code"].index("int main(){")]
if "undo_keeps_look=" not in head:  # 0.42.5 has no such switch
    head = head.replace("body_keeps_face=true,", "body_keeps_face=true,undo_keeps_look=true,", 1)


def swap(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


# The wardrobe's part of an Undo step is the real one here; no piece is only being tried on.
fn = ns["fn"]
head = swap(head, "bool su_undo_wd_take(std::map<int,List>&,uint32_t& owner,bool&,List*){owner=g_cc_who;return false;}\n",
            "struct {const WearSet* committed(int)const{return nullptr;} void clear_focus(){}} g_sup;\nint su_owner(){return 0;}\nbool g_su_reselect=false;\n"
            "void wd_undo_picks(const std::map<int,List>&){}\n" + fn(editor, "bool su_undo_wd_take(std::map<int, std::vector<Item>>& kinds, uint32_t& owner, bool& cross, std::vector<Item>* off = nullptr)\n{"))
head = swap(head, "void su_undo_wd_put(const std::map<int,List>&,uint32_t,bool,const List&){}\n",
            fn(editor, "void su_undo_wd_put(const std::map<int, std::vector<Item>>& kinds, uint32_t owner, bool cross, const std::vector<Item>& off = {})\n{"))

main = r"""
int cases=0,wrong=0;
enum After {Slot,SlotRedo,SlotTwice,Fit,FitRedo,Original,Haircut,SlotThenFit,Inks,AGameLoad,TheGamesOwn,Untouched,Afters};
const char* const WORDS[]={"another saved character, Undo","another saved character, Undo, Redo, Undo","two saved characters, Undo twice","another GTAFits outfit, Undo",
    "another GTAFits outfit, Undo, Redo, Undo","Original look, Undo","a haircut's release, Undo","a saved character and an outfit, Undo twice",
    "tattoos chosen again, another saved character, Undo","another saved character, a game loaded, Undo","Undo puts the game's own clothes in the set",
    "nothing chosen again, another saved character, Undo"};
Item piece(int lead,int skip){
    for(const auto& p:wd::PIECES)if(p.cat==0&&p.name&&(!p.sex||p.sex==lead)&&!skip--)return {p.h,WD_BASE};
    assert(false);return {};
}
void try_on(int lead,Item what){  // GTAFits, Try on
    gf::ui={};gf::ui.open=true;gf::ui.detail="3015";
    gf::ui.outfit={"3015","Fixture",lead,{{gf::fullName(*wd_find(what.h)),what.h}}};
    gf::match();assert(gf::count()==1);gf::apply();gf::ui={};
}
void step_of(CcSnap before){g_cc_undo.push_back(std::move(before));g_cc_redo.clear();}  // cc_press
void load(const char* line){std::ofstream("slot.txt")<<line;cc_slot_load(1);}
int main(){
    for(int keeps:{2,1,0})for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(int then=0;then<Afters;++then){  // 2 both switches on, 1 undo_keeps_look=0, 0 look_stays=0
        body_preset::forget();g_cc_undo.clear();g_cc_redo.clear();g_ol={};g_cfg={};g_cfg.undo_keeps_look=keeps!=1;g_cfg.look_stays=keeps!=0;
        g_cc_who=g_who_played=g_game_open_who=g_subj.real_who=g_subj.who=who;
        g_cc.open=g_subj.on=true;g_subj.cross=g_wear_cross=false;g_cc.page=P_WD-3;
        g_gt_on=true;g_game_layers={};g_wd_changed_in_subj=false;clear_outfit_pick();
        sex=who==PERSCHAR_JASON?2:1;g_wd_copy_settled=1;
        g_full_model=g_game_open_full=0;g_game_open_edit=g_full_edit;g_wear={};g_wear_alt={};
        const int lead=who==PERSCHAR_JASON?1:2;
        const Item top=piece(lead,0),other=piece(lead,1),third=piece(lead,2),games=piece(lead,3),ink{0x384ff72eu,WD_BASE};
        char b[80],c[80],inks[80];
        snprintf(b,sizeof b,"wear 0 %08x:%08x\n",other.h,WD_BASE);snprintf(c,sizeof c,"wear 0 %08x:%08x\n",third.h,WD_BASE);snprintf(inks,sizeof inks,"wear 38 %08x:%08x\n",ink.h,WD_BASE);
        g_wear.kinds[0]={top};
        if(then==Inks)g_wear.kinds={{38,{ink}}};
        g_game_open_set=g_wear.kinds;g_game_open_tattoo_off=g_wear.tattoo_off;g_game_open_clothes=wardrobe_clothes();
        assert(game_layers(who));
        if(then==Inks)load(inks);
        else if(then!=Untouched)try_on(lead,top);
        const bool style=then==Inks;
        assert(g_wear.kinds==g_game_open_set && (style?g_style_pick:g_outfit_pick).current(who)==(then!=Untouched));
        g_cc_undo.clear();
        const auto chosen=g_wear.kinds;auto expected=chosen;
        const auto fit=[&](Item what,Item instead=Item{}){  // a press on Try on: one Undo step
            CcSnap before=cc_snap_take();
            assert(before.wd && before.wkinds==g_wear.kinds);
            if(instead.h)before.wkinds[0]={instead};  // su_outfit_before: the clothes that were seen, not the ones in the set
            try_on(lead,what);step_of(std::move(before));
        };
        switch(then){
        case Slot: case SlotRedo: case Inks: case AGameLoad: case Untouched: load(b);break;
        case SlotTwice: load(b);load(c);break;
        case Fit: case FitRedo: fit(other);break;
        case SlotThenFit: load(b);fit(third);break;
        case TheGamesOwn: fit(top,games);expected[0]={games};break;
        case Original:{
            CcSnap before=cc_snap_take();before.orig=true;before.orig_who=who;
            g_wear.kinds.clear();wd_changed("Original look");clear_outfit_pick();step_of(std::move(before));break;}
        case Haircut:{  // the game's own haircut was still on its way back; the step called that off and changed no piece
            g_wear.was[31]={{hairwear::choppy,WD_BASE}};
            CcSnap before=cc_snap_take();before.cut.take(g_wear);
            assert(before.cut.release);g_wear.was.erase(31);step_of(std::move(before));break;}
        }
        if(then==AGameLoad)++g_load_over_gen;
        const int undos=then==SlotTwice||then==SlotThenFit?2:1;
        assert(int(g_cc_undo.size())==undos && (then==Haircut || then==TheGamesOwn || g_wear.kinds!=chosen));
        for(int i=0;i<undos;++i)cc_undo(false);
        if(then==SlotRedo||then==FitRedo){
            cc_undo(true);assert(g_wear.kinds.at(0)==List{other});  // Redo: the other one, and its choice too
            if(g_outfit_pick.current(who)!=(keeps==2)){
                ++wrong;
                printf("FAIL %s, %s: after Redo the other look counts as chosen %d (expected %d)\n",keeps==2?"0.42.6":keeps?"undo_keeps_look=0":"look_stays=0",WORDS[then],int(keeps!=2),int(keeps==2));
            }
            cc_undo(false);
        }
        assert(g_wear.kinds==expected && (then!=Haircut || g_wear.was.count(31)));
        const bool back=keeps==2 && then!=AGameLoad && then!=TheGamesOwn && then!=Untouched;
        const bool current=(style?g_style_pick:g_outfit_pick).current(who);
        if(then==AGameLoad)--g_load_over_gen;
        close_visit(who);
        // with the choice the close puts the look on the played character; without it the game's clothes stay
        const bool on=style?g_game_layers.style:g_game_layers.edited;
        const bool want_on=back || then==TheGamesOwn;  // (there the set itself is another one)
        ++cases;
        if(current!=back || on!=want_on){
            ++wrong;
            printf("FAIL %s, %s: chosen %d (expected %d), goes on when F5 closes %d (expected %d)\n",keeps==2?"0.42.6":keeps?"undo_keeps_look=0":"look_stays=0",WORDS[then],int(current),int(back),int(on),int(want_on));
        }
        g_cc.open=g_subj.on=false;g_cc.page=0;
    }
    if(!wrong)printf("PASS %d visits: a look chosen again counts again after the steps over it are undone, both leads; not with undo_keeps_look=0, after a load, or for other pieces\n",cases);
    return wrong!=0;
}
"""
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "undo.cpp"
    path.write_text(head + main)
    subprocess.run(["clang++", "-std=c++20", "-O0", "-w", "-I" + str(src), str(path), "-o", str(path.with_suffix(""))], check=True)
    result = subprocess.run([str(path.with_suffix(""))], cwd=d).returncode
sys.exit(result)
