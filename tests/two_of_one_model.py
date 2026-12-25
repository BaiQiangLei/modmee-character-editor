"""0.42.7 undo_clothes, own_clothes_back: two people of one model, one after the other.

A whole look brings its person's clothes. Which ones those are was asked by the model of that person, and the game has many people
of one model (the entries that are a group, or twice the nearest person). The second one's clothes then stood for the first one's:
the first one's shirt was taken for Jason's own, stayed on F5's copy after "Jason's own look", or went on him beside his own. Now
the look machine remembers which clothes went on. The bench of undo_clothes; made up pieces. Found by a reviewer (rev5).
Run with python3 tests/two_of_one_model.py.
"""
from pathlib import Path
import subprocess
import tempfile
import undo_clothes
from story_selection import src

code = undo_clothes.code[:undo_clothes.code.rindex('int main(){')]
for a, b in (  # each person of a group has a read of its own; a coat, shoes and a shirt are clothing
        ('uint32_t group_read_of(uint64_t) { return 0; }', 'uint32_t g_read=0; uint32_t group_read_of(uint64_t) { return g_read; }'),
        ('bool ol_clothing(uint32_t h){return h==clothes[0].h || h==clothes[1].h;}',
         'bool ol_clothing(uint32_t h){return h==clothes[0].h || h==clothes[1].h || h==0x7ac70001 || h==0x5417a001 || h==0x5b0e5001;}')):
    assert code.count(a) == 1, (code.count(a), a)
    code = code.replace(a, b)
code += r"""
// X and Y are two people of one model (123). From a group: each has a read of its own. The nearest person: one record for the
// model, whoever was read last.
struct Who {const char* name; List c;};
uint32_t fresh=100, own_read=0;
bool group=false;
const Item coat{JACKET,base}, shoes{0x5b0e5001,base};
const Who X{"X",{clothes[0]}}, Y{"Y",{coat}}, X2{"X",{clothes[0],shoes}}, Y2{"Y",{coat,shoes}}, Z{"X",{clothes[1],shoes}};
void pick(const Who& w){
    g_people[0].second=w.name;theirs=w.c;brings(A,w.c);
    g_read=group ? own_read+(w.name[0]=='X'?1:2) : own_read;
    whole();
}
void anew(bool on=true){own_read=fresh+=10;g_read=own_read;begin(on);}
bool wears_all(const List& c){return std::all_of(c.begin(),c.end(),[](const Item& i){return in(worn,i);});}
int main(){
    for(const bool g:{false,true}){
        group=g;
        printf("%s\n",g?"two people chosen from one group":"twice the nearest person, the same model");
        anew();pick(X);check("X is on him, clothes and all",wears_all(X.c)&&!in(worn,clothes[1]));
        f5();own_look();shut();run();check("X off again: he is as he was",same(worn,him()));
        pick(Y);check("Y is on him",wears_all(Y.c)&&!in(worn,clothes[1])&&!in(worn,clothes[0]));
        f5();own_look();check("Y off again in F5: his own clothes",same(worn,him()));
        shut();run();check("... and on him, nothing of Y beside them",same(worn,him()));

        anew();f5();pick(X);pick(Y);shut();run();check("X, then Y in one visit: Y goes on him",wears_all(Y.c)&&!in(worn,clothes[0]));
        f5();own_look();shut();run();check("his own look: his own clothes, not X's",same(worn,him()));

        anew();f5();pick(X);pick(Y);own_look();check("X, then Y tried on, his own look: F5 shows his own clothes",same(worn,him()));
        shut();run();check("... he himself is as he was",same(worn,him()));

        anew();pick(X);f5();pick(Y);own_look();check("X on him, Y tried on, his own look: F5 shows his own clothes",same(worn,him()));
        shut();run();check("... and he wears them",same(worn,him()));

        anew();pick(X2);f5();pick(Y2);own_look();check("both in the same shoes: F5 shows his own clothes",same(worn,him()));
        shut();run();check("... and he wears them, nothing of X beside them",same(worn,him()));

        anew();pick(X2);pick(Y2);f5();own_look();check("X, then Y on him: F5 shows his own clothes",same(worn,him()));
        shut();run();check("... and he wears them",same(worn,him()));

        anew();pick(X2);f5();pick(Y2);pick(X2);own_look();check("X, Y and X again: F5 shows his own clothes",same(worn,him()));
        shut();run();check("... and he wears them",same(worn,him()));

        // X happens to wear the very shirt Jason has on
        anew();f5();pick(Z);own_look();check("the same shirt as his: F5 shows his own clothes",same(worn,him()));
        pick(Y);own_look();check("... and after Y too",same(worn,him()));shut();run();check("... and he wears them",same(worn,him()));
        anew();pick(Z);f5();pick(Y);own_look();shut();run();check("... also when that look was on him",same(worn,him()));
    }
    // 0 = as in 0.42.6: the last person's clothes stay on F5's copy
    group=true;anew(false);f5();pick(X);pick(Y);own_look();
    check("both switches 0: Y's clothes stay on F5's copy, as in 0.42.6",in(worn,coat)&&!in(worn,clothes[1]));
    printf("%d/%d passed\n",passed,total);
    return passed!=total;
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'two'
        subprocess.run(['clang++', '-std=c++20', '-O0', '-fsanitize=address,undefined', '-I', src,
                        '-x', 'c++', '-', '-o', exe], cwd=tmp, input=code, text=True, check=True)
        subprocess.run([exe], cwd=tmp, check=True)
