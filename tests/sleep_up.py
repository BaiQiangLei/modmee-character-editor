"""Up again after a night in the outfit chosen for bed (F5 > Clothes > Outfits > "Lucia sleeps in"): in the clothes of the day.

A test game of 0.42.8 showed Lucia up again still in the pajamas. The mornings here are the ones of players' logs: the game asks
for the street clothes 37 to 136 ms before the bed's slot goes and once more 149 to 1220 ms after it, and that second request is
made of what is worn at that moment; right after the bed's own last request, and 1.2 s later (within 0.5 s of it Modmee does
not look at the outfit again, so the chosen one did not go on over the street clothes there). Also: a black screen in between, a dress call that lands after the slot went (the order of
the test kit), no request at all before the slot goes, the day's own clothes chosen for bed, and a night without a chosen
outfit, which has to stay exactly as it was. The rig is tests/sleep_in.py: the real catalogue, outfit files, merge and bed code.
Run python3 tests/sleep_up.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import sleep_in

section, src = sleep_in.section, sleep_in.src
code = sleep_in.code[:sleep_in.code.index("constexpr bool new_source=")]
gate = (src / "dressgate.inc").read_text()
new = "void bed_up_tick(" in gate


def swap(old, now):
    global code
    assert code.count(old) == 1, (code.count(old), old)
    code = code.replace(old, now)


# a dress call of the game lands a moment later (one of ours is on at once), and the game's own outfit has clothes
swap("int applied=0;\nvoid dress(", r"""struct Landing{double at;List l;};
std::vector<Landing> landing;double lag=0;
void put_on(const List& l){if(lag<=0)on_body=l;else landing.push_back({g_now+lag,l});}
void land(){for(size_t i=0;i<landing.size();)if(g_now>=landing[i].at-1e-9){on_body=landing[i].l;landing.erase(landing.begin()+long(i));}else ++i;}
void note(uint32_t who,const List& game){g_gt_game[who].pieces=game;}
int applied=0;
void dress(""")
swap("if(g_gt_echo.is(player,id,g_now)){on_body=items;return;}", "if(g_gt_echo.is(player,id,g_now)){put_on(items);return;}")
swap("on_body=r.given?ours(r.given)->want:items;", "put_on(r.given?ours(r.given)->want:items);")
swap("    void frame(){\n        g_now+=1.0/60;\n", "    void frame(){\n        g_now+=1.0/60;land();\n")
swap("List slot_items;\n", "List slot_items,g_street;bool look_on=false;\n")
swap("List gt_want(uint32_t,const List&){return {};}", """bool gt_preview_piece(const Item& i);
List gt_want(uint32_t,const List& game){  // a whole look is on: its body, in the game's clothes
    List l;if(!look_on)return l;
    for(auto i:the_look)if(!gt_preview_piece(i))l.push_back(i);
    for(auto i:game)if(gt_preview_piece(i))l.push_back(i);
    return l;
}""")
swap("for(auto i:{piece(sex,1,5),piece(sex,10,4),piece(sex,15,2)})the_look.push_back(i);", "for(auto i:g_street)the_look.push_back(i);")
swap("g_gt_game[who].pieces=body(who,own_head,{STOCK,story_body::base});", "g_gt_game[who].pieces=body(who,own_head,{STOCK,story_body::base});for(auto i:g_street)g_gt_game[who].pieces.push_back(i);")
swap("bool gate_answer(GtRegs* r,uint32_t who,uint64_t token,const List& game){\n",
     "bool gate_answer(GtRegs* r,uint32_t who,uint64_t token,const List& game){\n" + ("    sleep_in::heard(who, game);\n" if new else ""))
swap("\n    return false;\n}\nint given=0;", """
    note(who,game);
    if(const auto w=gt_want(who,game);!w.empty()){int k=gt_out_find(w);if(k<0)k=gt_out_make(w,nullptr);gt_hand(r,g_gt_outs[size_t(k)].look);return true;}
    return false;
}
int given=0;""")
assert not new or "    sleep_in::heard(who, game);\n    if (shower_active(who)) {\n        g_gt_cur = g_gt_pend = -1;" in gate
tick = gate[gate.index("\nvoid shower_tick()\n"):]
assert not new or tick.index("activity_tick(who,actor,id);") < tick.index("bed_up_tick(who,actor,id);") < tick.index("\n}\n")
code += r"""
bool g_load_had_screen=false;
List capture(Ped,bool* complete){*complete=true;return on_body;}
bool gt_same_clothes(const List& a,const List& b){return cloth(a)==cloth(b);}
int noted=0;void gt_note_game(uint32_t who,const List& l,bool){++noted;note(who,l);}
uint32_t queued_at=0;int ups=0;
void gt_queue_story(int hit,uintptr_t,uint32_t){g_gt_pend=hit;queued_at=g_story_dresses;}
""" + (section("dressgate.inc", "void bed_up_tick(", "// While the played one sleeps or has a shower nobody is dressed") if new else
       "void bed_up_tick(uint32_t,uintptr_t,uint32_t){}\nnamespace sleep_in{struct{uint32_t who=0;double over=0;}g_up;}\n") + \
    "constexpr bool new_source=" + ("true" if new else "false") + ";\n" + Path(__file__).with_name("sleep_up.cpp").read_text()

if __name__ == "__main__":
    with TemporaryDirectory() as d:
        exe = Path(d) / "sleep_up"
        subprocess.run(["clang++", "-std=c++20", "-O0", "-I", str(src), "-x", "c++", "-", "-o", str(exe)], input=code.encode(), check=True)
        (Path(d) / "home").mkdir()
        subprocess.run([str(exe), str(Path(d) / "home")], check=True)
