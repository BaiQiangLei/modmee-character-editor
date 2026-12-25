"""0.42.8 watch_goes_too: a watch that came with a person's look goes with it.

Many people of the street wear a watch, a bracelet or an earring that is in no list of the game: no wardrobe entry and no item
definition. Only its place on the body says what it is. The look machine took such a piece for a part of the body, so it went on
with the look, and nothing noted that the look had brought it. "Jason's own look" and "Back to the original Jason" then took it
for something he had put on since, and left it on him (seen in the game on 24 December, watch f60f7b11, "1 put on since stay").
The bench of undo_clothes: the look machine as the mod has it, the played one and F5's copy as two bodies. Made up pieces.
Run with python3 tests/watch_goes_too.py. In a tree without the switch: only what the player sees.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import undo_clothes
from story_selection import src

old = os.environ.get('MODMEE_OLD') == '1' or 'watch_goes_too' not in (Path(src) / 'undo_clothes.inc').read_text()
code = undo_clothes.code[:undo_clothes.code.rindex('int main(){')]
for a, b in (  # watches: known by their place only. Each person of a group has a read of its own
        ('h==HAT?16:', 'h==HAT?16:h==WATCH||h==WATCH2||h==MINE?23:'),
        ('STRAY=0x57a4a001,', 'STRAY=0x57a4a001, WATCH=0x3a7c4001, WATCH2=0x3a7c4002, MINE=0x3a7c4003,'),
        ('uint32_t group_read_of(uint64_t) { return 0; }', 'uint32_t g_read=0; uint32_t group_read_of(uint64_t) { return g_read; }')):
    assert code.count(a) == 1, (code.count(a), a)
    code = code.replace(a, b)
if old:
    code = '#define WITHOUT\n' + code
code += r"""
// Two people of one model (123), each with a read of its own; `gear` is what they wear that only its place names.
const Item watch{WATCH,0xb8ccc339}, watch2{WATCH2,base}, mine_w{MINE,base}, hat{HAT,base};
uint32_t fresh=100;
void pick(const char* name,const List& gear,const List& clothing={clothes[0]}){
    g_people[0].second=name;g_read=fresh+(name[0]=='X'?1:2);
    List all=A;all.insert(all.end(),gear.begin(),gear.end());
    brings(all,clothing);whole();
}
void anew(bool on=true,const List& also={}){
    fresh+=10;g_read=fresh;begin();
#ifndef WITHOUT
    g_cfg.watch_goes_too=on;
#else
    (void)on;
#endif
    worn=him();worn.insert(worn.end(),also.begin(),also.end());
}
List with(const List& also){List l=him();l.insert(l.end(),also.begin(),also.end());return l;}
void off(){f5();own_look();}
int main(){
    anew();pick("X",{watch});check("a whole look with a watch is on him",ol_on()&&wears(A)&&his(worn)&&in(worn,watch));
    off();check("his own look: no watch on F5's copy",same(worn,him()));
    shut();run();check("... and none on him",same(worn,him()));
    {const int w=writes;run(200);check("nothing goes on again after that",w==writes&&same(worn,him()));}

    // The order of the game that showed it: X in F5, Y with the watch goes on him at the close, X again in F5, the way back.
    anew();f5();pick("X",{});pick("Y",{watch});shut();run();check("Y and the watch are on him",ol_on()&&in(worn,watch));
    f5();pick("X",{});check("X tried on: the watch is off F5's copy",!in(worn,watch));
    own_look();check("the way back in F5: his own",same(worn,him()));
    shut();run();check("... and on him, without Y's watch",same(worn,him()));

    anew();pick("X",{watch});pick("Y",{watch2});off();shut();run();check("X, then Y on him, each with a watch: both gone",same(worn,him()));
    anew();pick("X",{watch});f5();pick("Y",{watch2});own_look();shut();run();check("X on him, Y tried on: neither watch stays",same(worn,him()));
    anew();f5();pick("X",{watch});own_look();check("Undo in F5 before it reached him: his own",same(worn,him()));
    shut();run();check("... and he is as he was",same(worn,him()));

    // The person's own clothes stay out: only the head and the body, and the watch that nothing takes for clothing.
    const auto body_only=[&](const char* name,const List& gear){everything=false;
        g_people[0].second=name;g_read=fresh+(name[0]=='X'?1:2);
        List all=A;all.insert(all.end(),gear.begin(),gear.end());brings(all,{});cc_pick_person(0);run();everything=true;};
    anew();body_only("X",{watch});check("only the body: his own clothes stay on",ol_on()&&wears(A)&&mine(worn));
    off();check("his own look: no watch on F5's copy",same(worn,him()));shut();run();check("... and none on him",same(worn,him()));
    anew();body_only("X",{watch});f5();body_only("Y",{});own_look();shut();run();
    check("X on him, Y tried on, without their clothes: X's watch goes",same(worn,him()));
#ifndef WITHOUT
    // What is his own is never taken for the look's.
    anew(true,{mine_w});pick("X",{watch});check("he had a watch of his own: X's is on",in(worn,watch));
    off();shut();run();check("the way back: his own watch again, X's gone",same(worn,with({mine_w})));
    anew(true,{watch});pick("X",{watch});off();check("the very same watch as X: it stays on F5's copy",same(worn,with({watch})));
    shut();run();check("... and on him",same(worn,with({watch})));
    anew(true,{watch});body_only("X",{watch});off();shut();run();check("the same without X's clothes",same(worn,with({watch})));
    // What he put on since stays: a hat, another watch.
    const auto since=[&](const List& own,const List& more){
        anew(true,own);pick("X",{watch});std::erase(worn,watch);worn.insert(worn.end(),more.begin(),more.end());off();shut();run();};
    since({},{hat});check("a hat put on since stays",same(worn,with({hat})));
    since({},{watch2});check("another watch put on since stays, X's is gone",same(worn,with({watch2})));
    since({mine_w},{watch2});check("... and his own from before does not come over it",same(worn,with({watch2})));
    anew();pick("X",{watch});worn.push_back(hat);off();shut();run();check("a hat beside X's watch: the hat stays, the watch goes",same(worn,with({hat})));
    // The game took the watch off him meanwhile, or dressed him anew.
    anew();pick("X",{watch});std::erase(worn,watch);off();shut();run();check("the game took the watch off: nothing comes back",same(worn,him()));
    // 0 = as in 0.42.7
    anew(false);pick("X",{watch});off();check("0: the watch stays on F5's copy, as in 0.42.7",same(worn,with({watch})));
    shut();run();check("0: ... and on him",same(worn,with({watch})));
    anew(false,{mine_w});pick("X",{});off();shut();run();check("0: a watch of his own does not come back, as in 0.42.7",same(worn,him()));
#endif
    printf("%d/%d passed\n",passed,total);
    return passed!=total;
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'watch'
        subprocess.run(['clang++', '-std=c++20', '-O0', '-fsanitize=address,undefined', '-I', src,
                        '-x', 'c++', '-', '-o', exe], cwd=tmp, input=code, text=True, check=True)
        subprocess.run([exe], cwd=tmp, check=True)
