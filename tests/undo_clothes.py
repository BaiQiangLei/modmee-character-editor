"""0.42.7 undo_clothes: Undo of a person's whole look gives F5's copy of Jason his own clothes back. And own_clothes_back: a
look that did reach him takes its clothes along when it goes.
Runs the look machine, the menu's own-look branch and the building of his body as the mod has them, with the played one and
F5's copy as two bodies (the bench of own_stays). The person's whole look brings clothes of its own. All pieces are made up.
Run with python3 tests/undo_clothes.py. MODMEE_OLD=1: only what the player sees, for a tree without the switch.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import own_stays
from story_selection import src

old = os.environ.get('MODMEE_OLD') == '1'
code = own_stays.code[:own_stays.code.index('int main(){')]
there = 'bool exists(Ped p) { return bs_same(p,me) || p.lo==3; }'
assert code.count(there) == 1
code = code.replace(there, 'bool exists(Ped p) { return bs_same(p,me) || p.lo==3 || p.lo==2; }')  # the played one stands there too
if old:  # the bench has a stand-in for the page Clothes only in a tree with the switch
    code = code.replace('#include "undo_clothes.inc"\n', '')
    if 'f5_picks;' not in code:
        code = code.replace('using namespace story_body;\n', 'using namespace story_body;\nstd::map<int,List> f5_picks;\n', 1)
for a, b in (  # a hat and a jacket of the game's own wardrobe; the game leaves out what is no longer in its memory
        ('if(!lost) worn=requested;', 'if(!lost){worn=requested;std::erase_if(worn,[](const Item& i){return std::find(gone.begin(),gone.end(),i)!=gone.end();});}'),
        ('bool corrupt, reject;', 'bool corrupt, reject;\nList gone;'),
        ('uint64_t vise::game::model_hash64(const char*){return 123;}', 'uint64_t picked=123;uint64_t vise::game::model_hash64(const char*){return picked;}'),
        ('w==J && m==123;}', 'w==J && (m==123||m==124);}'), ('ids{123};return ids;', 'ids{123,124};return ids;'),
        ('h==INK||h==INK2?38:-1;}', 'h==INK||h==INK2?38:h==HAT?16:h==JACKET||h==SHIRT?7:-1;}'),
        ('STRAY=0x57a4a001;', 'STRAY=0x57a4a001, HAT=0x4a700001, JACKET=0x7ac70001, SHIRT=0x5417a001;')):
    assert code.count(a) == 1, (code.count(a), a)
    code = code.replace(a, b)
code += r"""
// Brian brings clothes[0]; Jason wears clothes[1]
List theirs{clothes[0]};
void brings(const List& l,const List& c){
    record={123,1,1,l,{{1,.25f}},true};
    record.items.insert(record.items.end(),c.begin(),c.end());
    nearby=l;nearby.insert(nearby.end(),c.begin(),c.end());
}
void begin(bool on=true){
    start(him());g_ol.cloth_model=0;g_ol.own_cloth.clear();g_ol_real_cloth_model=0;g_ol_real_own_cloth.clear();
#ifndef OLD
    g_ol.brought.clear();g_ol_real_brought.clear();
#endif
    f5_picks.clear();g_wd_extra_done=!g_wd_extra_done;  // (a new record: what was read of the person before is read again)
    everything=true;staging=false;layers=false;brings(A,theirs);
#ifndef OLD
    g_cfg.undo_clothes=g_cfg.own_clothes_back=on;gone.clear();
#else
    (void)on;
#endif
}
void whole(){staging=true;cc_pick_person(0);run();staging=false;}
bool in(const List& l,const Item& i){return std::find(l.begin(),l.end(),i)!=l.end();}
bool mine(const List& l){return in(l,clothes[1])&&!in(l,clothes[0]);}
bool his(const List& l){return in(l,clothes[0])&&!in(l,clothes[1]);}
int main(){
    begin();f5();whole();
    check("the whole look is on the copy, clothes and all; he does not have it",ol_on()&&wears(A)&&his(worn)&&same(street,him()));
    own_look();
    check("Undo: the copy wears his own clothes again",g_ol.st==OlState::Off&&mine(worn));
    check("... and his own head, body, beard and tattoos",same(worn,him()));
    {const int w=writes;run(200);check("nothing goes on again",w==writes&&same(worn,him()));}
    shut();run();
    check("F5 closed: he is as he was",g_ol.st==OlState::Off&&same(worn,him()));
    // Look, Undo, Redo, Undo: the other man's clothes were taken for his own after the first Undo.
    begin();f5();whole();own_look();whole();
    check("Redo: the whole look again",ol_on()&&wears(A)&&his(worn));
    own_look();
    check("a second Undo: his own clothes again",same(worn,him()));
    shut();run();check("F5 closed after that",same(worn,him()));
#ifndef OLD
    // While the way back loads the copy still wears the look's clothes: no new request again and again.
    begin();f5();whole();waiting=true;own_look();
    {const int a=asks;run(40);check("slow to load: asked for once",asks==a&&his(worn));}
    waiting=false;run();check("then it is on",same(worn,him()));
    // 0 is 0.42.6: the other man's clothes stay on the copy, he himself is right.
    begin(false);f5();whole();own_look();
    check("0: his own body in the other man's clothes, in F5",g_ol.st==OlState::Off&&his(worn)&&own(J,inspect(worn)));
    shut();run();check("0: he himself is as he was",same(worn,him()));
    // Something chosen on the Clothes page since the look went on: the clothes stay as they are.
    const auto as_before=[&](const char* name,auto&& play){
        List got[2];
        for(int on:{0,1}){begin(on!=0);play();got[on]=worn;}
        check(name,same(got[0],got[1])&&own(J,inspect(got[1])));
    };
    as_before("a piece chosen since then stays, as before",[&]{f5();whole();f5_picks[7]={{0x99887766,base}};own_look();f5_picks.clear();});
    as_before("and when the street cannot be read",[&]{f5();whole();street.clear();own_look();street=him();});
    as_before("nothing changes for a look without clothes",[&]{everything=false;f5();look();own_look();});
    as_before("nor at the close",[&]{f5();whole();own_look();shut();run();});
    // What he chose before the look is on the copy when the look goes on, and comes back with Undo.
    const Item chosen{clothes[0].h,55};
    begin();f5();worn.back()=chosen;f5_picks[7]={chosen};whole();
    check("the look over something he chose",ol_on()&&his(worn)&&!in(worn,chosen));
    own_look();check("Undo: what he chose before is on again",in(worn,chosen)&&!in(worn,clothes[0])&&!in(worn,clothes[1])&&own(J,inspect(worn)));
    f5_picks.clear();
    // The look's person wears what he himself wears in the street, and he had changed in F5: not certain, so as before.
    as_before("a garment he wears in the street is never taken off",[&]{
        f5();worn.back()=clothes[0];theirs={clothes[1]};brings(A,theirs);f5_picks[7]={clothes[0]};whole();own_look();
        theirs={clothes[0]};f5_picks.clear();
        if(!mine(worn)) worn.clear();
    });
    // The look's person wears the same garment as he does, in another colour.
    begin();theirs={{clothes[1].h,77}};brings(A,theirs);f5();whole();
    check("the same garment in their colour",ol_on()&&in(worn,theirs[0])&&!in(worn,clothes[1]));
    own_look();check("Undo: in his own colour",same(worn,him()));
    theirs={clothes[0]};

    // own_clothes_back: he wears the look in the street, and it comes off again in F5.
    begin();whole();
    check("he wears the whole look, clothes and all",ol_on()&&wears(A)&&his(worn)&&g_ol_real_model==123);
    f5();own_look();
    check("off again: F5 shows him in his own clothes",g_ol.st==OlState::Off&&same(worn,him()));
    shut();run();
    check("F5 closed: he wears them too, and his own body",g_ol.st==OlState::Off&&same(worn,him()));
    {const int w=writes;run(200);check("nothing goes on again after that",w==writes&&same(worn,him()));}
    // The person of the look has left the game's memory: the game puts none of their clothes on him any more.
    const auto left=[&](bool on){begin(on);whole();f5();own_look();gone=theirs;shut();run();gone.clear();};
    left(true);check("their clothes are gone from memory: he has his own",same(worn,him()));
    left(false);check("0: he stands there with nothing on",own(J,inspect(worn))&&!in(worn,clothes[0])&&!in(worn,clothes[1]));
    // The game has taken them off him before F5 closed.
    const auto bare=[&](bool on){begin(on);whole();f5();own_look();std::erase(street,clothes[0]);shut();run();};
    bare(true);check("nothing on him when F5 closes: his own go on",same(worn,him()));
    bare(false);check("0: nothing on him",!in(worn,clothes[0])&&!in(worn,clothes[1]));
    // More looks tried on in F5 before his own: the clothes of the last one come off the copy, those of the first off him.
    const auto two=[&](bool on){
        begin(on);whole();f5();picked=124;theirs={{clothes[0].h,99}};brings(B,theirs);record.model=124;whole();
        const bool over=ol_on()&&wears(B)&&in(worn,theirs[0])&&g_ol.model==124&&g_ol_real_model==123;
        own_look();const bool f5_own=same(worn,him());
        gone={clothes[0]};shut();run();gone.clear();picked=123;theirs={clothes[0]};return std::pair{over,f5_own};
    };
    {const auto [over,f5_own]=two(true);check("another person's look over it",over);check("his own clothes in F5",f5_own);
     check("... and on him",same(worn,him()));}
    {const auto [over,f5_own]=two(false);check("0: the clothes of the last one in F5, nothing on him",over&&!f5_own&&own(J,inspect(worn))&&
        !in(worn,clothes[0])&&!in(worn,clothes[1]));}
    // A hat out of the item wheel stays, and so does a jacket the game gave him since.
    const auto with=[&](const List& since,bool on){
        begin(on);whole();worn.insert(worn.end(),since.begin(),since.end());f5();own_look();
        const bool f5_right=std::all_of(since.begin(),since.end(),[](const Item& i){return in(worn,i);});
        shut();run();return f5_right&&std::all_of(since.begin(),since.end(),[](const Item& i){return in(worn,i);});
    };
    check("a hat put on since stays, his own clothes come back",with({{HAT,base}},true)&&mine(worn));
    check("0: the hat stays, their clothes too",with({{HAT,base}},false)&&his(worn));
    begin();whole();std::erase(worn,clothes[0]);worn.push_back({JACKET,base});f5();own_look();shut();run();
    check("the game gave him another outfit since: his own clothes go on beside it, never twice in one place",in(worn,{JACKET,base})&&own(J,inspect(worn)));
    // He wore a shirt of that very place before the look: the jacket he has now stays, the shirt does not come back over it.
    const auto swapped=[&](bool on){
        begin(on);worn=him();worn.push_back({SHIRT,base});whole();
        const bool noted=in(g_ol.own_cloth,clothes[1]);
        std::erase(worn,Item{SHIRT,base});worn.push_back({JACKET,base});f5();own_look();shut();run();
        return noted&&in(worn,{JACKET,base})&&!in(worn,{SHIRT,base});
    };
    check("of two pieces in one place the later one stays",swapped(true));
    as_before("a look that brought no clothes",[&]{everything=false;look();f5();own_look();shut();run();});
    as_before("his own clothes on him again already",[&]{
        whole();std::erase(worn,clothes[0]);worn.push_back(clothes[1]);f5();own_look();shut();run();});
    // While it loads: asked for once.
    begin();whole();f5();waiting=true;own_look();
    {const int a=asks;run(40);check("slow to load: asked for once, the look's clothes until then",asks==a&&his(worn));}
    waiting=false;run();check("then his own",same(worn,him()));
#endif
    printf("%d/%d passed\n",passed,total);
    return passed!=total;
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'undo'
        subprocess.run(['clang++', '-std=c++20', '-O0', '-fsanitize=address,undefined', *(['-DOLD'] if old else []), '-I', src,
                        '-x', 'c++', '-', '-o', exe], cwd=tmp, input=code, text=True, check=True)
        subprocess.run([exe], cwd=tmp, check=True)
