"""0.42.7 own_stays: Jason keeps his beard and his tattoos when a look tried on in F5 is undone before F5 closes.
Runs the look machine, the menu's own-look branch, the close of F5 and the building of his body as the mod has them
(jason_retry's engine doubles), with the played one and F5's copy as two bodies. All pieces here are made up.
Run with python3 tests/own_stays.py. MODMEE_OLD=1: only what the player sees, for a tree without the switch.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import jason_retry
from story_selection import src

old = os.environ.get('MODMEE_OLD') == '1'
code = jason_retry.code
cpp = Path(jason_retry.__file__).with_suffix('.cpp').read_text()
assert code.endswith(cpp)
code = code[:-len(cpp)]


def once(a, b):
    global code
    assert code.count(a) == 1, (code.count(a), a)
    code = code.replace(a, b)


# two bodies: Ped{2,3} is the played one while F5's copy stands (worn is the body the editor works on)
once('return p.lo==3 ? nearby : worn; }', 'return p.lo==3 ? nearby : p.lo==2 ? street : worn; }')
once('List nearby, worn, app,', 'List nearby, street, worn, app,')
# the beard, its colour and the tattoos: places his own body's table fills with stubble, and pieces that take no place of it
once('uint32_t wd_slot(uint32_t) { return 0; }', 'uint32_t wd_slot(uint32_t h);')
once('int wd_kind_of(uint32_t) { return -1; }', 'int wd_kind_of(uint32_t h);')
once('bool wd_piece_of_item(uint32_t) { return false; }', 'bool wd_piece_of_item(uint32_t h);')
code += r"""
constexpr uint32_t BEARD=0xbea2d001, SHADE=0xbea2d002, BEARD2=0xbea2d003, INK=0x7a770001, INK2=0x7a770002, STRAY=0x57a4a001;
uint32_t wd_slot(uint32_t h){return h==BEARD||h==BEARD2?jason[27].place:h==SHADE?jason[28].place:0;}
int wd_kind_of(uint32_t h){return h==BEARD||h==BEARD2?33:h==SHADE?34:h==INK||h==INK2?38:-1;}
bool wd_piece_of_item(uint32_t h){return wd_kind_of(h)>=0;}
const List A{donor[0],donor[1],donor[2],{0x9a20772d,base}};
const List B{{0xc98dae8b,base},{0x8c352341,base},{0x6326fdcb,base}};
int passed,total;
void check(const char* name,bool ok){++total;passed+=ok;printf("%s %s\n",ok?"PASS":"FAIL",name);
    if(!ok) printf("  st=%d real=%llx worn=%zu writes=%d\n",int(g_ol.st),(unsigned long long)g_ol_real_model,worn.size(),writes);}
void run(int count=24){while(count--){g_now+=.25;ol_tick();orig_tick_one(orig_due_of(J));}}
bool same(const List& a,const List& b){return orig_sorted(a)==orig_sorted(b);}
bool wears(const List& l){return selected(inspect(worn),worn,l,true,J);}
// Jason with a full beard from the barber, its colour and two tattoos, one of them on the list of pieces from earlier looks
List him(uint32_t beard=BEARD){
    List l;
    for(const auto& p:story_body::jason) if(p.place!=jason[27].place&&p.place!=jason[28].place) l.push_back({p.h,p.variant});
    for(uint32_t h:{beard,SHADE,INK,INK2}) l.push_back({h,base});
    l.push_back(clothes[1]);
    return l;
}
void person(const List& l){
    record={123,1,1,l,{{1,.25f}},true};
    record.items.insert(record.items.end(),clothes.begin(),clothes.end());
    nearby=l;
}
void start(const List& l,bool stays=true){
    orig_cancel(J);g_now+=100;++g_load_over_gen;
    g_who_played=g_cc_who=J;model=CC_DOLL_JASON;
    g_cc.open=g_subj.on=false;g_subj.real_who=g_subj.who=J;
    ol_load(J);std::error_code ec;std::filesystem::remove(ol_file(J),ec);ol_reset(J);
    g_ol_base_own=orig_appearance(J);g_ol_real_model=0;g_ol_real_own.clear();
    g_story_fix={};g_gt_game.clear();g_story_loop={};g_story_manual=0;
    g_wd_kind_slots={1};reject=decline=waiting=refused=corrupt=lost=false;
    g_people={{"catalog","selected"}};g_old={INK2};
    everything=staging=false;layers=g_cfg.body_meshes=true;
#ifndef OLD
    g_cfg.own_stays=stays;own_stays::undone=false;
#else
    (void)stays;
#endif
    worn=l;person(A);writes=applies=asks=0;
}
void f5(){street=worn;editor_open();g_subj.on=true;}               // the copy is dressed as he is
void shut(){editor_close();worn=street;}                           // the copy goes, he is looked at again
void look(){cc_pick_person(0);run();}
void own_look(){cc_pick_person(-1);run();}                          // Undo of a look, or "Jason's own look"
int main(){
    start(him());f5();look();
    check("the look is on the copy, he does not have it",ol_on()&&wears(A)&&same(street,him()));
    own_look();
    check("Undo: the copy has his beard and tattoos back",g_ol.st==OlState::Off&&same(worn,him()));
    shut();run();
    check("F5 closed: he has his beard, its colour and his tattoos",g_ol.st==OlState::Off&&same(worn,him()));
    check("nothing is left to do",!g_ol_back_real&&!g_ol_backing_real&&!g_ol_own_asked&&!g_ol_real_model&&!std::filesystem::exists(ol_file(J)));
    {const int w=writes;run(200);check("and nothing goes on again",w==writes&&same(worn,him()));}
    // The next visit: he was at the barber's in between.
    worn=him(BEARD2);f5();look();own_look();shut();run();
    check("the next visit keeps the beard he has then",same(worn,him(BEARD2)));
    // Look, Undo, another look: that one is his at the close.
    start(him());f5();look();own_look();person(B);look();shut();run();
    check("another look after Undo goes on him",ol_on()&&wears(B)&&g_ol_real_model==123);
    person(A);f5();own_look();shut();run();
    check("a look he wore in the street comes off as before, with all of his own pieces",g_ol.st==OlState::Off&&same(worn,him()));
#ifndef OLD
    // 0 is 0.42.6: no beard, no colour, not every tattoo.
    start(him(),false);f5();look();own_look();shut();run();
    check("0: his body comes from the table",own(J,inspect(worn))&&!contains(worn,BEARD)&&!contains(worn,SHADE)&&!contains(worn,INK2)&&
          contains(worn,jason[27].h)&&contains(worn,clothes[1].h));
    // What must be the same with 0 and 1.
    const auto both=[&](const char* name,auto&& play){
        List got[2];
        for(int on:{0,1}){play(on!=0);got[on]=worn;}
        check(name,same(got[0],got[1])&&own(J,inspect(got[1]))&&contains(got[1],clothes[1].h));
    };
    both("own look with no look on the copy still cleans him from the table",[&](bool on){
        auto l=him();l.push_back({STRAY,base});g_old.insert(STRAY);
        start(l,on);g_old.insert(STRAY);f5();own_look();shut();run();
        if(contains(worn,STRAY)||contains(worn,BEARD)) worn.clear();
    });
    both("so does a second press after Undo",[&](bool on){
        start(him(),on);f5();look();own_look();own_look();
        const bool shown=contains(worn,BEARD);  // F5 shows what he will get
        shut();run();
        if(shown||contains(worn,BEARD)) worn.clear();
    });
    both("another man's head on him: from the table",[&](bool on){
        auto l=him();for(auto& i:l) if(place(i.h)==head) i=donor[0];
        start(l,on);f5();look();own_look();shut();run();
    });
    // Her head under his own one: such a list is refused, and the table takes its place.
    both("a hidden second head is never put on again",[&](bool on){
        auto l=him();l.insert(l.begin(),donor[0]);
        start(l,on);f5();look();own_look();shut();run();
        if(contains(worn,donor[0].h)) worn.clear();
    });
    // The game refuses the first way back: nothing is lost, and the next Undo works.
    start(him());f5();look();own_look();shut();reject=true;run(200);
    check("refused by the game: he stays as he is",same(worn,him()));
    reject=false;f5();look();own_look();shut();run();
    check("the next Undo works",g_ol.st==OlState::Off&&same(worn,him()));
    // A press of Undo that is still on its way when F5 closes goes on with his pieces, as before.
    start(him());f5();look();cc_pick_person(-1);run(1);shut();run();
    check("F5 closed while Undo is on its way",g_ol.st==OlState::Off&&same(worn,him()));
    // Dressed anew by the game while his way back loads: his pieces are read again.
    start(him());f5();look();own_look();shut();waiting=true;run(3);
    worn.back()=clothes[0];waiting=false;run();
    {auto l=him();l.back()=clothes[0];check("other clothes while it loads: his body and those clothes",same(worn,l));}
    // F5 opened again before his way back is through: it goes on on the copy, which wears what he wears.
    start(him());f5();look();own_look();shut();waiting=true;run(3);f5();waiting=false;run();
    check("F5 opened again meanwhile: the copy has his beard",g_ol.st==OlState::Off&&same(worn,him())&&!g_ol_backing_real);
    shut();run();
    check("and so has he",g_ol.st==OlState::Off&&same(worn,him()));
    // The body of another man, copied onto him: his own one is put on, as before, and the body's keeper brings the copied one.
    start(him());
    {
        auto& a=body_preset::active;const auto was=a;
        a={};a.id.who=J;a.id.body=1;a.base=inspect(worn);a.pair=a.base;a.pair.u=donor[1];a.pair.l=donor[2];
        body_preset::replace(worn,a.pair);
        const bool copied=a.worn(J,worn)&&!same(worn,him());
        f5();worn=him();look();own_look();shut();run();
        check("a copied body: his beard and tattoos stay",copied&&g_ol.st==OlState::Off&&same(worn,him()));
        a=was;
    }
    // He wears a look in the street. The game has just put its own body on him, without his beard, when F5 closes: his own
    // pieces come from the list that was put aside, as before.
    start(him());look();check("a look in the street",ol_on()&&wears(A)&&g_ol_real_model==123);
    f5();own_look();shut();
    {List bare=orig_appearance(J);bare.push_back(clothes[1]);worn=bare;}
    run();
    check("a look that did reach him: his pieces come from the list put aside",g_ol.st==OlState::Off&&same(worn,him()));
    // Lucia is played before F5 closes for him: nothing of his is put on her.
    start(him());f5();look();own_look();
    g_who_played=g_cc_who=L;model=g_lucia_model;g_subj.on=g_cc.open=false;worn.clear();
    for(auto p:lucia) worn.push_back({p.h,p.variant});
    {const auto hers=worn;run(60);check("Lucia keeps what she wears",same(worn,hers));}
#endif
    printf("%d/%d passed\n",passed,total);
    return passed!=total;
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'own'
        subprocess.run(['clang++', '-std=c++20', '-O0', '-fsanitize=address,undefined', *(['-DOLD'] if old else []), '-I', src,
                        '-x', 'c++', '-', '-o', exe], cwd=tmp, input=code, text=True, check=True)
        subprocess.run([exe], cwd=tmp, check=True)
