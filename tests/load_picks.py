"""Hair, beard, make-up, nails and tattoos chosen in F5 come back after a start, a load and a change of character - no
game needed.

A player's log (Lucia's own body, a make-up chosen in F5): after 21 starts, loads and changes of character the body had
one or two pieces less than the choice asks for, twice read in a row, and it stayed so for 14 seconds up to 100 minutes,
until she changed clothes. The gate is not in place yet at a start and leaves a dress during a loading screen or a save
alone, the wardrobe keeper rests over the game's clothes, and the outfit with the choice is only kept for the next dress.

This builds the real code (load_picks.inc, copied_head.inc, outfit_parts.hpp, the story checks and the gate's queue) with
stand-ins for the game and replays those moments, and every state in which nothing may be put on. Up to 0.42.6 the choice
stays away."""
from pathlib import Path
import subprocess
import tempfile

TESTS = Path(__file__).resolve().parent
world = {"__file__": str(TESTS / "copied_head.py"), "__name__": "harness"}
exec(compile((TESTS / "copied_head.py").read_text().split("with tempfile.TemporaryDirectory()")[0], "copied_head.py", "exec"), world)
SRC = world["SRC"]
code = world["code"].split("int main(int argc,char**){")[0]


def swap(old, new):
    global code
    assert code.count(old) == 1, old
    code = code.replace(old, new)


fix = world["read"]("load_picks.inc")
tick = world["section"](world["gate"], "void gt_tick()\n{", "\n}\n")
hooked = "load_picks::tick();" in tick and tick.index("copied_head::tick();") < tick.index("load_picks::tick();")
if fix and not hooked:
    print("FAIL load_picks.inc is there, but the gate's tick does not call it")

swap("copied_head=true,fc_on_looks=false", "copied_head=true,load_picks=true,fc_on_looks=false")
swap("struct WearSet { facecopy::Face face; } g_wear;",
     "struct WearSet { facecopy::Face face; std::map<int,List> kinds, was; List tattoo_off; } g_wear;")
swap("    body=w; return true;", "    body=shown(w); return true;")
swap("List gt_want(uint32_t,const List&){return {};}", r"""
// ---- the wardrobe, as far as this repair asks it: a make-up that the game keeps as two pieces, the rest single ones
constexpr uint32_t TOP=0x01010101,TROUSERS=0x01010102,OWN_HAIR=0x01010103,MISSION_TOP=0x01010109,MAKEUP=0x02020201,TATTOO=0x02020202,
    NAILS=0x02020203,CUT=0x02020204,BOUGHT=0x02020205,BEARD=0x02020206,OWN_INK=0x02020207,PART1=0x03030301,PART2=0x03030302;
namespace wd {
struct Piece { uint32_t h; int cat; };
constexpr Piece PIECES[]={{TOP,1},{TROUSERS,2},{OWN_HAIR,31},{MISSION_TOP,1},{MAKEUP,36},{TATTOO,38},{NAILS,37},{CUT,31},{BOUGHT,31},{BEARD,33},{OWN_INK,38}};
}
struct WdKit { std::vector<uint32_t> items; };
std::vector<WdKit> g_wd_kits;
const wd::Piece* wd_find(uint32_t h){ for(const auto& p:wd::PIECES) if(p.h==h) return &p; return nullptr; }
int wd_kind_of(uint32_t h){ const auto* p=wd_find(h); return p?p->cat:(h==PART1||h==PART2)?36:-1; }
bool wd_state_change(Item,Item){ return false; }
bool wd_garment(int k){ return k>=0&&k<=30; }
#include "outfit_parts.hpp"
void fill_kits(){ g_wd_kits.clear(); for(const auto& p:wd::PIECES) g_wd_kits.push_back(p.h==MAKEUP?WdKit{{PART1,PART2}}:WdKit{{p.h}}); }
int owner_in=2,main_sex=0;
bool lists_read=true,g_wd_slots_done=true,garment_too=false;
std::vector<std::vector<uint32_t>> g_wd_kind_slots(1);
bool wd_kits_ready(){ return lists_read; }
int wd_main_sex(uint32_t who){ return main_sex?main_sex:who==PERSCHAR_JASON?2:1; }
int wd_hold_set(const WearSet&){ return owner_in; }
bool gt_active(uint32_t who){ return who&&g_gt_game.count(who)!=0; }
List hidden;  // pieces that are taken and never read back off the body
List shown(const List& w){
    List v;
    for(auto i:w){
        if(contains(hidden,i.h)) continue;
        if(i.h==MAKEUP){ v.push_back({PART1,i.v}); v.push_back({PART2,i.v}); continue; }
        v.push_back(i);
    }
    return v;
}
// The gate's answer to a dress by the game with these pieces: its clothes, and the choices laid over them. A cut bought
// at the barber since the choice wins over it, but only when the list is known to be the game's own.
List gt_want(uint32_t who,const List& game){
    const bool barber=g_gt_game[who].from_game&&contains(game,BOUGHT);
    List out;
    for(auto i:game){
        const int k=outfit_parts::kind(i.h);
        if(contains(g_wear.tattoo_off,i.h)) continue;
        if(k>30&&k!=38&&g_wear.kinds.count(k)&&!(k==31&&barber)) continue;
        if(garment_too&&i.h==TOP) i.h=MISSION_TOP;
        out.push_back(i);
    }
    for(const auto& [k,row]:g_wear.kinds) if(k>30&&!(k==31&&barber)) for(auto i:row) if(!contains(out,i.h)) out.push_back(i);
    return wd_face_on(out,g_wear.face);
}
""")

code += (fix or "namespace load_picks { void tick(){} }\n") + ("void forget(){ load_picks::g_hidden.clear(); }" if fix else "void forget(){}") + r"""
void play(double seconds,const std::function<void()>& each={}){
    for(const double end=g_now+seconds;g_now<end;){
        g_now+=0.033;
        if(each) each();
        gate_queue(); hold(); copied_head::tick(); load_picks::tick();
    }
}
constexpr uint32_t LUCIA=PERSCHAR_LUCIA,JASON=PERSCHAR_JASON;
// A load is just over: the game has dressed them itself and the gate had no say in it. F5 chose the make-up.
void loaded(uint32_t who){
    fresh_world(who); forget(); fill_kits();
    g_wear=WearSet{}; g_wear.kinds[36]={{MAKEUP,5}};
    hidden.clear(); garment_too=false; owner_in=2; main_sex=0; lists_read=true;
    g_gt_game.clear(); g_gt_game[who]=GameRow{body,false};
    g_cfg.load_picks=true; g_cfg.enabled=false; g_src_items.clear(); g_ol=OlState{}; g_load_screen=false; g_pending=0xFFFFFFFF;
}
void only(int kind,Item i){ g_wear.kinds.clear(); g_wear.kinds[kind]={i}; }
void dress(const List& v,bool gate_saw=true){ body=v; ++g_story_dresses; g_gt_game[g_who_played]=GameRow{v,gate_saw}; }
void load_again(uint32_t who){ ++g_load_over_gen; dress(who==LUCIA?lucia_row():jason_row(),false); }
List mission(){ List v=lucia_row(); for(auto& i:v) if(i.h==TOP) i={MISSION_TOP,9}; return v; }
bool made_up(){ return contains(body,PART1)&&contains(body,PART2); }
List rest(const List& v){ List r; for(auto i:v) if(i.h!=PART1&&i.h!=PART2) r.push_back(i); return r; }  // all but the make-up, in order

int main(int argc,char**){
    loud=argc>1;
    for(auto h:zt::HEADS) if(story_body::place(h)==story_body::head && h!=0x144e6ee3u && h!=0x1ffa54dcu){ copied={h,7}; break; }
    check("the test has a head that is nobody's of the story",copied.h!=0);
    loaded(LUCIA); auto before=body; play(0.9);
    check("right after a load nothing is read or put on",!put_ons && !captures);
    play(3.1);
    check("after a load the chosen make-up is on her within 4 s",made_up());
    check("one put-on is enough",put_ons==1);
    check("every garment, the head and her own hair are as they were, in the same order",rest(body)==rest(before));
    check("the note what the game itself dressed her with is as it was",!g_gt_game[LUCIA].from_game && g_gt_game[LUCIA].pieces==before);
    const int reads=captures; play(300);
    check("then nothing more is read or put on for five minutes",put_ons==1 && captures==reads);
    load_again(LUCIA); play(4);
    check("after the next load it comes back again",made_up() && put_ons==2);
    // the game kept it itself
    loaded(LUCIA); body.push_back({PART1,1}); body.push_back({PART2,1}); before=body; play(60);
    check("a make-up that the game brought back itself, as its two pieces, is left alone",!put_ons && !made && body==before);
    // the other ways into the same gap
    loaded(LUCIA); play(5); g_who_played=g_cc_who=JASON; actor+=8; ++g_wd_gen; only(33,{BEARD,5}); dress(jason_row(),false); before=body; put_ons=0; play(4);
    check("after a change of character Jason has his chosen beard within 4 s",contains(body,BEARD) && put_ons==1);
    { auto v=body; std::erase_if(v,[](Item i){return i.h==BEARD;}); check("and everything else he wears is as it was",v==before); }
    loaded(LUCIA); play(5); put_ons=0; saving=true; play(0.5); dress(mission()); play(1);
    check("(while the game saves nothing goes on)",!put_ons && !made_up());
    saving=false; play(4);
    check("dressed for a mission during a save: the make-up is back within 4 s of its end",made_up() && put_ons==1);
    check("and the mission's clothes stay on",rest(body)==rest(mission()));
    loaded(LUCIA); play(5); put_ons=0; g_load_screen=true; play(0.5); dress(mission()); play(1); g_load_screen=false; play(4);
    check("the same behind a black screen",made_up() && put_ons==1 && rest(body)==rest(mission()));
    loaded(LUCIA); play(5); put_ons=0; { const int r=captures; auto v=mission(); v.push_back({PART1,5}); v.push_back({PART2,5}); dress(v); play(60);
    check("after an ordinary change of clothes nothing is looked at: the gate has answered it",!put_ons && captures==r); }
    // hair, a barber, a tattoo that was taken off
    loaded(LUCIA); only(31,{CUT,5}); play(4);
    check("a chosen hairstyle takes the place of her own hair",contains(body,CUT) && !contains(body,OWN_HAIR) && put_ons==1);
    loaded(LUCIA); only(31,{CUT,5}); for(auto& i:body) if(i.h==OWN_HAIR) i={BOUGHT,2}; g_gt_game[LUCIA]=GameRow{body,false}; before=body; play(30);
    check("a cut bought at the barber since the choice stays",!put_ons && body==before);
    loaded(LUCIA); g_wear.kinds.clear(); g_wear.tattoo_off={{OWN_INK,3}}; body.push_back({OWN_INK,3}); play(4);
    check("a tattoo of her own that F5 took off is off again",!contains(body,OWN_INK) && put_ons==1);
    // never an endless fight
    loaded(LUCIA); hidden={{TATTOO,0}}; only(38,{TATTOO,5}); play(60);
    check("a piece that never reads back off the body: one put-on",put_ons==1);
    for(int n=0;n<5;++n) load_again(LUCIA),play(30);
    check("and none at the next five loads",put_ons==1);
    g_wear.kinds[36]={{MAKEUP,5}}; load_again(LUCIA); play(30);
    check("another choice beside it still comes back, with one put-on",made_up() && put_ons==2);
    loaded(LUCIA); play(600,[]{ std::erase_if(body,[](Item i){return i.h==PART1||i.h==PART2;}); });
    check("a game that takes the make-up off again: one put-on, then none",put_ons==1);
    loaded(LUCIA); refuses=true; play(600);
    check("a refused piece: two requests at most, nothing put on",made<=2 && !put_ons);
    loaded(LUCIA); unread=true; play(600);
    check("a body that cannot be read: at most eight looks",captures<=8 && !put_ons);
    loaded(LUCIA); garment_too=true; before=body; play(600);
    check("an outfit that would change a garment as well is never put on",!put_ons && !made && body==before && captures<=8);
    loaded(LUCIA); for(int n=0;n<20;++n) load_again(LUCIA),play(0.8);
    check("twenty loads in a row: nothing goes on in between",!put_ons);
    play(4);
    check("and the make-up is on after the last one",made_up() && put_ons==1);
    // what else may be on its way
    loaded(LUCIA); owner_in=0; play(8);
    check("nothing goes on while the owner of a chosen piece still comes into memory",!put_ons && !made);
    owner_in=2; play(4);
    check("it goes on once that person is there",made_up() && put_ons==1);
    loaded(LUCIA); file_wait=1.0; play(1.5);
    check("(our outfit waits for its files)",g_gt_pend>=0 && !put_ons);
    dress(mission()); play(0.2);
    check("a dress of the game meanwhile wins",g_gt_pend<0 && !put_ons && body==mission());
    loaded(LUCIA); g_wear.face=face_of(9000+(++g_wd_gen)); play(8);
    check("with a copied head both are on her in the end",head_on() && made_up());
    check("with one put-on each",put_ons==2);
    loaded(LUCIA); resting=true; play(40);
    check("nothing goes on in bed or in the shower",!put_ons && !captures);
    resting=false; play(4);
    check("but after it",made_up() && put_ons==1);
    loaded(LUCIA); { List hollow; for(auto i:body) if(!story_body::place(i.h)) hollow.push_back(i); body=hollow; } play(3);
    check("a hollow body is left to the body repair",!put_ons);
    body=lucia_row(); play(4);
    check("after it the make-up goes on",made_up());
    struct Case { const char* name; std::function<void()> set; };
    const std::vector<Case> cases={
        {"in a cutscene",[]{g_game_cut=true;}},{"with F5 open",[]{g_cc.open=true;}},{"with F5's copy up",[]{g_subj.on=true;}},
        {"while the game saves",[]{saving=true;}},{"with Naked on",[]{naked=true;}},{"while the played one is not known for sure",[]{fresh=false;}},
        {"while the wardrobe keeper has a request out",[]{g_wd_keep.st=1;}},{"while a change of clothes is on its way",[]{g_pending=1;}},
        {"while the keeper's own turn is due",[]{style=true;}},{"when the clothes are F5's (the keeper's job)",[]{layers=false;}},
        {"with a whole look on Lucia",[]{g_cfg.enabled=true;g_src_items=lucia_row();}},{"before the clothing lists are read",[]{lists_read=false;}},
        {"when they are of the other sex now",[]{main_sex=2;}},{"when the gate does not know them",[]{g_gt_game.clear();}},
        {"when F5 chose nothing",[]{g_wear=WearSet{};}},{"with load_picks=0",[]{g_cfg.load_picks=false;}},
    };
    for(const auto& c:cases){
        loaded(LUCIA); c.set(); play(60);
        check((std::string("nothing is put on ")+c.name).c_str(),!put_ons && !made && !captures);
    }
    loaded(JASON); only(33,{BEARD,5}); g_ol.st=OlState::On; g_ol.who=JASON; g_ol.items=jason_row(); play(60);
    check("nothing is put on with a whole look on Jason",!put_ons && !made && !captures);
    printf("%d failed\n",fails);
    return fails?1:0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "load_picks.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-everything",
                    "-I", str(SRC), str(tmp / "load_picks.cpp"), "-o", str(tmp / "load_picks")], check=True)
    r = subprocess.run([str(tmp / "load_picks")], text=True, capture_output=True, timeout=300)
    print(r.stdout[-9000:], r.stderr[-2000:], sep="")
    if r.returncode or (fix and not hooked):
        raise SystemExit("load picks: FAILED")
print("PASS: what F5 chose of hair, beard, make-up, nails and tattoos comes back after a load and a change of character")
