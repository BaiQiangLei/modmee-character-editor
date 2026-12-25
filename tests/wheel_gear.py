"""A hat and glasses from the item wheel stay on with a look of the other sex.

Seen in the game with 0.42.6: Jason with a woman's look puts on a hat and glasses with the wheel, F5 is opened, and Modmee
takes both off: they were "his own clothes" to it, which such a look puts off. The look machine's own pass, the list it asks
for, the wheel's note of what it put on and its rule for its kinds run here as they are; the player's body is a list.
What a try-on in F5 left on him still comes off: the wheel did not put it there.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
base = root / "tests/jason_wardrobe.py"
ctx = {"__file__": str(base)}
exec(base.read_text().split("with tempfile.TemporaryDirectory()")[0], ctx)
code = ctx["code"]
new = (src / "wheel_gear.inc").exists()
gate = (src / "dressgate.inc").read_text()
start = gate.index("std::vector<Item> g_wheel_picks;")
applied = gate[start:gate.index("\n}\n", gate.index("void wheel_applied(", start)) + 3]
plugin = (src / "plugin.cpp").read_text()
start = plugin.index("bool converged(const std::vector<Item>& now, const std::vector<Item>& want")
converged = plugin[start:plugin.index("\n}\n", start) + 3]


def swap(old, text):
    global code
    assert code.count(old) == 1, (code.count(old), old)
    code = code.replace(old, text)


swap("look_redress=true;", "look_redress=true, wheel_gear_stays=true; std::set<uint32_t> remove;")
swap("int wd_kind_of(uint32_t) { return -1; }", """
// What the test wears. Kinds as in the wardrobe: 19 hats, 20 glasses, 2 jackets, 10 trousers.
constexpr uint32_t HAT=0x7b000001, GLASSES=0x7b000002, HER_HAT=0x7b000003, JACKET=0x7b000004, HER_TOP=0x7b000005, HER_LEGS=0x7b000006, TRIED=0x7b000007;
int wd_kind_of(uint32_t h) {
    switch(h){case HAT:case HER_HAT:case TRIED:return 19;case GLASSES:return 20;case JACKET:case HER_TOP:return 2;case HER_LEGS:return 10;default:return -1;}
}
bool cross=true;                                          // a look of the other sex is on
""")
swap("bool un_manual_on() { return false; }", "bool naked=false;\nbool un_manual_on() { return naked; }")
swap("bool ol_cross(){return false;}", "bool ol_cross(){return cross;}")
swap("const List& person_cloth(uint64_t){static const List empty; return empty;}", "List her_cloth; const List& person_cloth(uint64_t){return her_cloth;}")
swap("bool ol_clothing(uint32_t h){return h==shirt.h || h==extra.h;}", "bool ol_clothing(uint32_t h){return h==shirt.h || h==extra.h || wd_kind_of(h)>=0;}")
swap("int wd_main_sex(uint32_t){return 2;}", "int wd_main_sex(uint32_t w){return (w==PERSCHAR_JASON)==cross ? 1 : 2;}")
swap("bool wd_main_set_kind(uint32_t,uint32_t){return false;}", "int set_kind=-1; bool wd_main_set_kind(uint32_t h,uint32_t){return set_kind>=0 && wd_kind_of(h)==set_kind;}")
swap("struct Entry { List pieces; uintptr_t stripped_on=0; unsigned gen=0; };", "struct Entry { List pieces; uintptr_t stripped_on=0; unsigned gen=0; double at=0; };")
code = code[:code.rindex("int main(){")]
# (the wheel's rule for its kinds comes first in the mod too: dressgate.inc includes both files)
code += r"""
void gt_say(const char*,...){}
#include "wheel.inc"
""" + applied + ("""#include "wheel_gear.inc"
""" if new else "") + r"""
// ---- Lucia's look machine: what differs from the list she should wear
bool src_clothes(){return true;}                          // the look goes with its person's clothes
bool src_default(){return false;}
bool is_old(uint32_t){return false;}
std::set<uint32_t> g_nostick,g_stuck;
""" + converged + r"""
int wrong=0,checks=0;
void check(bool ok,const char* what){++checks; if(!ok){++wrong; printf("WRONG %s\n",what);}}
constexpr Item hat{HAT,base}, glasses{GLASSES,base}, her_hat{HER_HAT,base}, jacket{JACKET,base}, her_top{HER_TOP,base}, her_legs{HER_LEGS,base}, tried{TRIED,base};
bool has(const List& l,Item i){return contains(l,i.h);}
void without(List& l,Item x){std::erase_if(l,[&](Item i){return i.h==x.h;});}
void look_on(List clothes)
{
    init(false);
    her_cloth=std::move(clothes); naked=false; set_kind=-1; g_gt_game.clear(); g_wheel_picks.clear();
    worn=ol_want(stock);                                  // the look goes on over his own clothes
    tick(); g_now+=1; tick();
}
bool calm(int rounds=8){for(int i=0;i<rounds;++i){g_now+=1; tick(); if(!ol_on())return false;} return true;}
// What the item wheel does: the game asks for his outfit with the piece, and that is on
void wheel_on(Item i){worn.push_back(i); wheel_applied(worn);}
void wheel_off(Item i){without(worn,i); wheel_applied(worn);}
// The game dresses him as a whole, a second after the wheel (a shop, a scene)
void game_dresses(List pieces){g_now+=1; g_gt_game[PERSCHAR_JASON].pieces=std::move(pieces); g_gt_game[PERSCHAR_JASON].at=g_now;}
int main()
{
    cross=true; g_cfg.wheel_gear_stays=true;
    // The look goes on: her clothes, none of his, and nothing happens after that
    init(false); her_cloth={her_top,her_legs}; stock.push_back(hat);
    check(!has(ol_want(stock),hat),"the look goes on: the hat he wore with his own clothes comes off with them");
    check(!has(ol_want(stock),shirt),"the look goes on: his own shirt comes off");
    look_on({her_top,her_legs});
    const auto plain=worn;
    check(ol_on() && calm() && has(worn,her_top) && !has(worn,shirt),"the look is on and stays on");
    // The wheel puts a hat and glasses on
    wheel_on(hat); wheel_on(glasses);
    const auto geared=worn;
    const auto copy=ol_want(worn);
    check(has(copy,hat) && has(copy,glasses),"F5's copy of him wears the hat and the glasses");
    check(copy.size()==geared.size() && std::all_of(plain.begin(),plain.end(),[&](Item i){return has(copy,i);}),"nothing of the look is missing beside them");
    check(calm() && !g_ol.tries,"the hat and the glasses are no reason to put the look on again");
    // ... and takes the hat off again: it does not come back
    wheel_off(hat);
    check(!has(ol_want(worn),hat) && has(ol_want(worn),glasses),"a hat taken off with the wheel is not asked for again");
    worn.push_back(hat);
    check(!has(ol_want(worn),hat),"... also when the body still shows it");
    // F5: what the wheel did not put on him comes off as before when the choice there ends
    look_on({her_top,her_legs}); worn.push_back(glasses);
    check(!has(ol_want(worn),glasses),"glasses tried on in F5 and given back come off");
    look_on({her_top,her_legs}); wheel_on(hat); worn.push_back(glasses);
    check(has(ol_want(worn),hat) && !has(ol_want(worn),glasses),"... and the hat from the wheel stays on");
    without(worn,glasses); without(worn,hat); worn.push_back(tried);
    check(has(ol_want(worn),hat) && !has(ol_want(worn),tried),"another hat tried on in F5 and given back: the one from the wheel is back");
    set_kind=19;
    check(!has(ol_want(worn),hat),"a hat picked in F5 wins over the one from the wheel");
    set_kind=-1;
    without(worn,tried); worn.push_back(hat); worn.push_back(jacket);
    check(has(ol_want(worn),hat) && !has(ol_want(worn),jacket),"a jacket given back in F5 comes off and does not cost him the hat");
    check(!calm(),"... and the look goes on again without the jacket");
    set_kind=2;
    check(has(ol_want(worn),hat),"a jacket picked in F5 does not cost him the hat");
    // Her own hat gives its place to the one from the wheel
    look_on({her_top,her_legs,her_hat});
    check(has(worn,her_hat),"her own hat comes with the look");
    without(worn,her_hat); wheel_on(hat);
    check(has(ol_want(worn),hat) && !has(ol_want(worn),her_hat),"one hat: the one from the wheel, not hers");
    check(calm() && !g_ol.tries,"her hat, gone for the other one, is no reason to put the look on again");
    // The game, a load, another look
    look_on({her_top,her_legs}); wheel_on(hat);
    game_dresses({shirt,hat});
    check(has(ol_want(worn),hat),"the game dresses him anew and still has the hat: it stays on");
    game_dresses({shirt});
    check(!has(ol_want(worn),hat),"the game dresses him anew without the hat: it comes off");
    look_on({her_top,her_legs}); wheel_on(hat); ++g_load_over_gen;
    check(!has(ol_want(worn),hat),"after a load the wheel's note counts no longer");
    look_on({her_top,her_legs}); wheel_on(hat);
    auto other=ol_want(worn); auto items=g_ol.items;
    for (auto& i:g_ol.items) if (i.h==story_body::inspect(items).h.h) i.h=0x144e6ee3;
    check(has(other,hat) && !has(ol_want(worn),hat),"another look chosen after it goes on whole, without the hat");
    // What stays as it was
    look_on({her_top,her_legs}); wheel_on(hat); naked=true;
    check(!has(ol_want(worn),hat),"Naked takes the hat off too");
    naked=false;
    g_cfg.wheel_gear_stays=false;
    check(!has(ol_want(worn),hat),"wheel_gear_stays=0: the hat comes off");
    check(!calm(),"wheel_gear_stays=0: ... and the look goes on again");
    g_cfg.wheel_gear_stays=true;
    // A man's look on Lucia: her look machine takes off whatever its list does not have
    init(false); cross=true; g_who_played=PERSCHAR_LUCIA; g_gt_game.clear();
    const List his{{0x62b55301,base},{0x8c352341,base},{0x6326fdcb,base},{JACKET,base}};
    check(converged(his,retain_layers(PERSCHAR_LUCIA,his,his)),"Lucia with a man's look: calm");
    auto she=his; she.push_back(hat); wheel_applied(she);
    List missing,extra;
    check(converged(she,retain_layers(PERSCHAR_LUCIA,his,she),&missing,&extra) && extra.empty(),"Lucia with a man's look: the hat from the wheel stays on");
    g_who_played=PERSCHAR_JASON;
    // A look of his own sex: the clothes are the game's, as before
    cross=false; init(false); her_cloth={}; g_ol.model=12;
    worn=ol_want(stock); worn.push_back(hat);
    check(has(ol_want(worn),hat),"a man's look on Jason: the hat stays, as it did");
    printf("%d of %d wrong\n",wrong,checks);
    return wrong!=0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "gear"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-w", "-fsanitize=address,undefined", "-I", src, "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
print("PASS a hat and glasses from the item wheel stay on with a look of the other sex")
