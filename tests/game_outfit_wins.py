"""The game puts another outfit on while the clothes chosen in F5 still wait to be seen on the body (#103, #99).

F5 closes with a changed set and Modmee puts it on. When the game leaves one piece of it off, the set was never confirmed
(the log of #99, 0.41.0: 38 pieces asked for, 37 on, for the nine minutes until F5 was opened again). In that time an
outfit of the game without a head and a body, or with the head of an earlier look, was not taken for a new one: the look's
own clothes went on instead of it. Players' logs hold both kinds of outfit, sent by the game's wardrobe.
First half: what goes on, through the shipped clothes book, gate and look rules of both leads. Second half: how long the
wait lasts, through the shipped keeper of the set. The game itself is a stand-in, so this does not show that the game
sends such an outfit in just that time: no player's log does either."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
look = (src / "other_look.inc").read_text()
gate = (src / "dressgate.inc").read_text()
plugin = (src / "plugin.cpp").read_text()
creator = (src / "creator.inc").read_text()


def part(text, start, stop):
    at = text.index(start)
    return text[at:text.index(stop, at)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


fixture = (root / "tests/story_visibility.cpp").read_text().split("int main()")[0]
stand = part(fixture, "struct Entry {", "std::atomic<int> g_bc_want{-1};")
fixture = fixture.replace(stand, part(gate, "struct GtGame {", "\n};\n") + """
};
std::map<uint32_t,GtGame> g_gt_game;
unsigned g_gt_game_gen;
void gt_note_game(uint32_t who, List v, bool from_game);
""")
state = part(look, "struct OlState {", "void ol_word_drop(")
fixture = (fixture[:fixture.index("struct OlState {")] + '#include "core/redress.hpp"\n' + """
struct SpawnTask {};
struct IdOut {};
constexpr uint32_t INVALID_MODEL_ID=0, OL_JASON=PERSCHAR_JASON;
""" + state + fixture[fixture.index("struct BodySwap {"):])


def swap(old, new):
    global fixture
    assert fixture.count(old) == 1, (fixture.count(old), old)
    fixture = fixture.replace(old, new)


swap("body_meshes=true;", "body_meshes=true, custom_looks=true, look_redress=true, skip_noise=false, glasses=true, game_outfit_wins=true; std::set<uint32_t> skip;")
swap("bool on=false; uint32_t real_who=0;", "bool on=false,cross=false; uint32_t real_who=0,who=0;")
swap("struct { bool open=false; } g_cc;", "struct { bool open=false,cmp=false; } g_cc;")
swap("struct WdExact {};", "struct WdExact { uint32_t who=0; List items; bool current(uint32_t w) const { return who && who==w; } };")

code = fixture + r"""
bool mf_editor_open(){return g_cc.open;}
bool g_ol_kick, g_ol_kick_real, g_ol_kick_force, g_ol_bare;
bool ol_cross(){return false;}
bool wd_main_set_piece(uint32_t,uint32_t){return false;}
bool wd_main_set_kind(uint32_t,uint32_t){return false;}
std::vector<uint32_t> wd_places(uint32_t h){return {h};}
bool wd_share_place(const std::vector<uint32_t>& a,const std::vector<uint32_t>& b){return a==b;}
// The clothes: the look's own shirt, the street clothes of the game, and the outfit saved in the wardrobe.
constexpr Item theirs{0x7a1e0001,story_body::base}, street{0xdc09f658,0x1e2f0834}, saved{0x18cd978d,story_body::base};
const List look_cloth{theirs};
const List& person_cloth(uint64_t){return look_cloth;}
bool ol_clothing(uint32_t h){return h==theirs.h || h==street.h || h==saved.h;}
constexpr unsigned GT_MAX=255;
int g_cc_marks;
List g_ol_dress;
std::vector<int> g_wd_kind_slots{1};
int wd_main_sex(uint32_t w){return w==PERSCHAR_JASON ? 2 : 1;}
bool gt_preview_piece(const Item& i){return ol_clothing(i.h);}
bool full_pending(uint32_t){return false;}
bool full_pick(uint32_t,uint64_t){return true;}          // "whole look": it comes with its own clothes
void wd_sex_sync(){}
int skin_mark(uint32_t){return 0;}
void marks_note(const char*,const std::string&){}
List wd_on_main(List l,uint32_t,bool){return l;}
List gt_game_cloth(uint32_t){return {};}
bool keep_whole_layers(uint32_t,const List&,const List&){return false;}
void gt_whole_hair(uint32_t,const List&,List&){}
List retain_layers(uint32_t,List,const List&,const List* = nullptr);
bool g_load_now,g_wheel_picked,g_gt_test,g_wear_cross;
uint32_t gt_who_of(uintptr_t){return g_who_played;}
bool shower_active(uint32_t){return false;}
struct Kinds { std::map<int,List> kinds; } g_wear;
struct { void observe(uintptr_t,uint32_t,const List&,uint32_t){}
         List preview(uintptr_t,uint32_t,const List&,const List& selected,const Kinds&,uint32_t){return selected;} } g_native_style;
struct { bool current(uint32_t) const {return false;} bool includes(int) const {return false;} } g_outfit_pick;
void gt_note_pick(Kinds&,int,uint32_t){}
void gt_base_fill(uint32_t,const List&){}
namespace garment { bool jewellery(int){return false;} }
Kinds g_wd_copy_skip_set;
struct { bool has(uint32_t) const {return false;} } g_wd_copy_skip;
uint32_t g_wd_copy_skip_who,g_wd_copy_skip_gen;
bool changed=true;                                       // F5 closed with other clothes
bool wardrobe_edited(uint32_t){return changed;}
struct { uint32_t who=0; } g_wd_yield;
void choose_after_sleep(uint32_t){}
bool src_never(uint32_t){return false;}
constexpr uint32_t SRC_NOISE_LAYER=1, SRC_GLASSES=2;
bool is_body_mesh(uint32_t h){return in(zt::BODY_UPPER,h) || in(zt::BODY_LOWER,h);}
std::string g_custom_text;
""" + part(gate, "struct OwedPick {", "void choose_after_sleep(uint32_t who);") + fn(gate, "void commit_outfit(uint32_t who)\n{") + \
    fn(gate, "void finish_outfit(uint32_t who)\n{") + part(gate, "struct ShowerOutfit {", "ShowerOutfit g_shower;") + \
    fn(gate, "std::vector<Item> retain_layers(") + fn(look, "std::vector<Item> ol_want(") + r"""
// Lucia's rule for a whole look: the first branch of want_from_plain, then the line that lays the game's clothes over it.
List want_from_plain(const List& lucia_in){
""" + part(plugin, "    if (full_pick(PERSCHAR_LUCIA, g_cfg.src_model)) {", "    const bool cross = src_cross() && !src_default();") + r"""
    return {};
}
""" + part(plugin, "std::vector<Item> want_from(const std::vector<Item>& lucia) { auto w", "\n#endif") + "\n" + \
    (fn(gate, "std::vector<Item> companion_clothes(") + fn(gate, "bool gt_brings_clothes(const std::vector<Item>& now, const std::vector<Item>& before)\n{") +
     "void gt_say(const char*,...){}\n" + fn(gate, "bool gt_newer_clothes(") if "bool gt_newer_clothes(" in gate else "") + \
    fn(gate, "void gt_note_game(uint32_t who, std::vector<Item> pieces, bool from_game)\n{") + \
    part(gate, "std::vector<Item> story_restore(", "std::string gt_diff(") + r"""
using namespace story_body;
int wrong=0;
void check(bool ok,const char* who,const char* what){
    printf("%-6s %-5s %s\n",ok ? "ok" : "WRONG",who,what);
    if(!ok) ++wrong;
}
// Andy's head, body and legs, as a whole look brings them.
const List donor_lucia{{0xda41b1ae,base},{0x806b7d17,base},{0x2d338191,base},theirs};
const List donor_jason{{0xc98dae8b,base},{0x8c352341,base},{0x6326fdcb,base}};
void start(uint32_t who){
    g_who_played=g_cc_who=who; g_now+=100; ++g_load_over_gen;
    g_gt_game.clear(); g_owed_picks.clear(); g_wd_exact={}; g_gt_pend=-1; changed=true;
    const bool lucia=who==PERSCHAR_LUCIA;
    model=lucia ? g_lucia_model : CC_DOLL_JASON;
    g_cfg.enabled=lucia; g_src_items=lucia ? donor_lucia : List{};
    g_ol={}; if(!lucia){ g_ol.who=who; g_ol.st=OlState::On; g_ol.items=donor_jason; g_ol.model=11; }
    g_game_layers={};
}
List whole(uint32_t who,Item shirt){                     // the game's complete outfit: its own head and body, and the shirt
    List v=story_restore(who,{shirt},{});
    assert(own(who,inspect(v)) && contains(v,shirt.h));
    return v;
}
List headless(uint32_t who,Item shirt){                  // the same without head, chest and legs
    List v=whole(who,shirt);
    std::erase_if(v,[](Item i){return essential(place(i.h));});
    assert(bodyless(who,v,story_look(who)));
    return v;
}
List earlier(uint32_t who,Item shirt){                   // the same with the head of a look worn before (a player's log)
    List v=whole(who,shirt);
    for(auto& i:v)if(place(i.h)==head)i.h=who==PERSCHAR_LUCIA ? 0xf305b195 : 0x652f0c9b;
    assert(!own(who,inspect(v)) && !bodyless(who,v,story_look(who)) && !story_ok(who,v) && !inspect(v).mixed(who));
    return v;
}
List dress(uint32_t who,const List& game){               // what gt_body does with an outfit of the game
    gt_note_game(who,game,true);
    return gt_want(who,game);
}
int main(){
    for(const uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        const char* name=who==PERSCHAR_LUCIA ? "Lucia" : "Jason";
        const bool lucia=who==PERSCHAR_LUCIA;
        const auto has=[&](const List& w,Item with,Item without){
            return contains(w,with.h) && !contains(w,without.h) && story_ok(who,w) &&
                   contains(w,lucia ? 0xda41b1ae : 0xc98dae8b);
        };
        // 1 the look is on, nothing waits: the game's clothes go on over it (as it always was)
        start(who);
        dress(who,whole(who,street));
        assert(game_layers(who));
        check(has(dress(who,whole(who,saved)),saved,theirs),name,"nothing waits: a whole outfit goes on");
        check(has(dress(who,headless(who,street)),street,theirs),name,"nothing waits: one without a body goes on");
        // 2 F5 closed with other clothes, they are never seen on the body, and a whole outfit comes
        commit_outfit(who);
        assert(!game_layers(who) && g_game_layers.edited);
        check(has(dress(who,whole(who,saved)),saved,theirs),name,"F5's clothes wait: a whole outfit goes on");
        check(game_layers(who),name,"and the clothes belong to the game again");
        // 3 the same, and the outfit comes without a body
        start(who);
        dress(who,whole(who,street));
        commit_outfit(who);
        const auto got=dress(who,headless(who,saved));
        check(has(got,saved,theirs),name,"F5's clothes wait: one without a body goes on");
        check(has(dress(who,headless(who,saved)),saved,theirs),name,"and it stays at the game's second call");
        // the same with the head of an earlier look, and with the switch at 0 both stay off, as in 0.42.6
        start(who);
        dress(who,whole(who,street));
        commit_outfit(who);
        check(has(dress(who,earlier(who,saved)),saved,theirs),name,"F5's clothes wait: one with an earlier look's head goes on");
        g_cfg.game_outfit_wins=false;
        for(const bool body:{false,true}){
            start(who);
            dress(who,whole(who,street));
            commit_outfit(who);
            check(!contains(dress(who,body ? earlier(who,saved) : headless(who,saved)),saved.h),name,"game_outfit_wins=0: it stays off");
        }
        g_cfg.game_outfit_wins=true;
        // 4 the game's own second look at what it asked for before F5 (the same clothes again) is not a new outfit:
        //   the clothes chosen in F5 win over it, as before
        start(who);
        dress(who,headless(who,street));
        commit_outfit(who);
        check(!contains(dress(who,headless(who,street)),street.h),name,"the outfit from before F5 again: F5's clothes stay");
        check(!game_layers(who),name,"and they still wait");
    }
    printf("%d wrong\n",wrong);
    return wrong!=0;
}
"""
# The state itself: F5 closes, its clothes go on, and the game leaves one of them off. The keeper of the set, the close and
# the clothes book are those of tests/lead_change.py; here the game's answer to the put-on lacks a piece.
lead = (root / "tests/lead_change.py").read_text().split("\nwith TemporaryDirectory() as d:")[0]
names = {"__file__": str(root / "tests/lead_change.py"), "__name__": "harness"}
exec(compile(lead, "lead_change.py", "exec"), names)
close = names["code"][:names["code"].rindex("int main(){")]


def change(old, new):
    global close
    assert close.count(old) == 1, (close.count(old), old)
    close = close.replace(old, new)


if "game_outfit_wins=true" not in close:
    change("change_keeps_pick=true;uint64_t head_model=0;}g_cfg;", "change_keeps_pick=true,game_outfit_wins=true;uint64_t head_model=0;}g_cfg;")
change("worn=queue;++applies;", "worn=queue;std::erase_if(worn,[](Item i){return i.h==left_off;});++applies;")
change("unsigned applies=0;", "unsigned applies=0;uint32_t left_off=0;   // a piece the game does not put on beside the others")
close += r"""
// The tick of the script's character (plugin.cpp): Lucia's wait ends as soon as she wears exactly the list of the close.
void her_tick(){
    if(script==PERSCHAR_LUCIA && !g_cc.open && !g_subj.on && wd_exact_live(script) && !game_layers(script) &&
       g_wd_exact.puts && g_wd_keep.st!=1 && wd_exact_same(worn,g_wd_exact.items))finish_outfit(script);
}
void live(double s){for(const double end=g_now+s;g_now<end;){frame();her_tick();}}
int main(){
    // Jason's clothes go on without such a list: for him this shows that nothing changed
    for(const uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(const bool dropped:{false,true})for(const bool on:{true,false}){
        const Item x=piece(17,0,who==PERSCHAR_JASON ? 2 : 1);
        const auto name=std::string(called(who))+(dropped ? ", the game leaves the hat off" : ", all of it goes on")+(on ? "" : ", game_outfit_wins=0");
        left_off=0;
        fresh();if(who!=script){play(who);live(3);}
        g_cfg.game_outfit_wins=on;
        applies=0;
        if(dropped)left_off=x.h;
        choose(17,x);
        check(!game_layers(who),name,"the clothes from F5 do not count right after the close");
        live(4);
        const bool waits=g_game_layers.edited;
        printf("%-62s %s after 4 s\n",name.c_str(),waits ? "still waits" : "is done");
        if(on || !dropped)check(!waits,name,"the clothes from F5 still wait although the body has been checked");
        const auto body=worn;
        const auto puts=applies;
        live(20);
        check(worn==body && applies==puts,name,"put on again and again");
    }
    if(failed){printf("%d FAILED\n",failed);return 1;}
    puts("PASS the clothes from F5 count as worn once the body has been checked");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    parts = {"wins": (code, ["-fsanitize=address,undefined"]), "checked": (close, [])}
    builds = {}
    for name, (text, extra) in parts.items():
        (Path(tmp) / (name + ".cpp")).write_text(text)
        builds[name] = subprocess.Popen(["clang++", "-std=c++20", "-O0", "-w", *extra, "-I", src, Path(tmp) / (name + ".cpp"), "-o", Path(tmp) / name])
    assert not [name for name, build in builds.items() if build.wait()]
    failed = [name for name in builds if subprocess.run([Path(tmp) / name]).returncode]
    assert not failed, failed
