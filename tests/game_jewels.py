"""Over another person's look, the jewellery Lucia or Jason have on in the game is one click away (#100, game_jewels).

With a look on, the pages Piercings and Grills offered the look's own pieces, nothing, or Default: what a fresh Lucia wears, always
her gold earrings. What she had bought before could not be had back. The real cards, their marks and their press run here for both
leads; the pieces are the catalogue's.
"""
import subprocess
import tempfile
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "source/src"


def part(file, start, end):
    text = (src / file).read_text()
    a = text.index(start)
    return text[a:text.index(end, a)]


new = "bool cr_game_list(" in (src / "cat_reset.inc").read_text()
code = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "zrox_tables.hpp"
extern bool g_wd_wear_any;
struct { bool ui3=false, brow_place=true, game_jewels=true, custom_looks=true; uint64_t src_model=7; } g_cfg;
constexpr uint32_t PERSCHAR_LUCIA=0xD058819Fu, PERSCHAR_JASON=0x072B3FF4u;
''' + part("plugin.cpp", "struct Item {", "bool g_pool_ok") + part("plugin.cpp", "template <size_t N>\nbool in(", "bool is_known_identity(") + \
    '#include "face_copy.inc"\n' + part("wear.inc", '#include "wardrobe.inc"', "double wd_ms()") + \
    part("wear.inc", "struct WdPage {", "static_assert(std::size(WD_SHORT)") + part("wear.inc", "struct WearSet {", "std::vector<Item> g_game_open_tattoo_off;") + r'''
struct GtGame { std::vector<Item> pieces; };
std::map<uint32_t,GtGame> g_gt_game;
uint32_t g_cc_who=PERSCHAR_LUCIA, g_who_played=PERSCHAR_LUCIA;
bool contains(const std::vector<Item>& v,uint32_t h){return std::any_of(v.begin(),v.end(),[&](const Item& x){return x.h==h;});}
// whole looks: hers and his
bool g_full_model=true;
std::vector<Item> g_src_items;
struct { std::vector<Item> items; uint64_t model=7; } g_ol;
bool full_pick(uint32_t,uint64_t model){return model!=0;}
''' + part("salon.inc", "bool salon_whole(uint32_t who)", "// Over a whole look every kind.") + r'''
struct { bool on=false; std::string label="Andy"; } g_pe;
struct OrigKeep { std::vector<Item> deflt; };
std::map<uint32_t,OrigKeep> fresh;
const OrigKeep& orig_read(uint32_t who){return fresh[who];}
int wd_kind_of(uint32_t h){const auto* p=wd_find(h);return p?p->cat:-1;}
WearSet g_wear;
WearSet& wd_cur(){return g_wear;}
std::string wd_who(){return g_cc_who==PERSCHAR_JASON?"Jason":"Lucia";}
std::string g_cc_note;
int changes=0, notes=0;
void wd_kind_changed(int,const std::string& note,bool=false){++changes;g_cc_note=note;}
bool wd_retry_wrist_default(int){return false;}
void wd_note_was(WearSet&,int){}
void gt_note_pick(WearSet& w,int k,uint32_t who){++notes;w.base[k]=g_gt_game[who].pieces;}
void logf(const char*,...){}
enum { A_NONE=0, A_WD_NONE, A_WD_DEFAULT };
constexpr int SU_GRID_COLS=3;
int g_su_col0=0;
struct CcRow { int kind=0; std::string text; int act=A_NONE,arg=-1; std::string value; bool on=false; int pic=0,gx=0,tag=0,wk=0; uint32_t key=0; std::string var; };
struct CcView { std::vector<CcRow> rows; };
void cc_row(CcView& v,int kind,const std::string& text,int act=A_NONE,int arg=-1,const std::string& value={},bool on=false){
    CcRow r;r.kind=kind;r.text=text;r.act=act;r.arg=arg;r.value=value;r.on=on;v.rows.push_back(r);
}
''' + (part("wear_ui.inc", "constexpr int CR_GAME", "\n") if new else "") + r'''
#include "cat_reset.inc"
// the first cards of one page, as wd_build makes them
CcView page(int k){
    CcView v;
    WearSet& w=wd_cur();
    const std::string kn="things",who=wd_who();
    const bool decided=w.has(k),none=decided && w.kinds.at(k).empty() && !w.partial(k);
    (void)who;
''' + part("wear_ui.inc", "        // ui2 (12-11): None and Default, the first two cards of the category's grid", "        if (lucia_hair) {") + r'''
        g_su_col0=col;
    return v;
}
const CcRow* card(const CcView& v,const char* text){for(auto& r:v.rows)if(r.text==text)return &r;return nullptr;}
int wrong=0,checks=0;
std::string stage;
void expect(bool ok,const char* what){++checks;if(!ok){++wrong;printf("FAIL %s: %s\n",stage.c_str(),what);}}
const Item gold{0x6851E279,WD_BASE},twist{0x493604D5,WD_BASE},nose{0x514D4B1A,WD_BASE},septum{0xB31EF9E1,WD_BASE},
           huggie{0xC6AAC15F,WD_BASE},stud{0x0DFB4885,WD_BASE},grillA{0x052BB0D0,WD_BASE},grillB{0x2D949F89,WD_BASE},shirt{wd::PIECES[0].h,WD_BASE};
bool is(int k,std::vector<Item> want){return g_wear.has(k) && cr_same(g_wear.kinds.at(k),std::move(want));}
void start(uint32_t who,bool look){
    g_cc_who=g_who_played=who;g_pe.on=false;g_wear={};g_full_model=look;g_cc_note.clear();changes=notes=0;
    fresh[PERSCHAR_LUCIA].deflt={shirt,gold};fresh[PERSCHAR_JASON].deflt={shirt,huggie};
    (who==PERSCHAR_JASON?g_ol.items:g_src_items)={shirt,septum};      // the person of the look has rings in the nose
    (who==PERSCHAR_JASON?g_src_items:g_ol.items).clear();
    g_gt_game.clear();
}
void lead(uint32_t who){
    const bool him=who==PERSCHAR_JASON;
    const Item own=him?stud:twist, first=him?huggie:gold, grill=him?grillA:grillB;
    stage=him?"Jason":"Lucia";
    start(who,true);
    g_gt_game[who].pieces={shirt,own,nose,grill};                      // bought before the look went on
    auto v=page(39);
    const auto* c=card(v,"In the game");
    expect(c!=nullptr,"over a look the page has a card for the jewellery worn in the game");
    if(!c)return;
    expect(v.rows.size()==3 && v.rows[0].text=="None" && v.rows[1].text=="Default" && &v.rows[2]==c,"it stands behind None and Default");
    expect(c->kind==6 && c->pic==52 && c->gx==2 && c->tag==0 && c->key==own.h && g_su_col0==0,"it takes the third place of the line and shows its picture");
    expect(!c->on && !v.rows[1].on && !v.rows[0].on && c->var==(him?"Jason's own":"Lucia's own"),"nothing is picked yet");
    cr_default(c->arg);
    expect(is(39,{own,nose}) && changes==1 && notes==1,"a press puts on exactly what the game has on them");
    expect(!g_wear.has(40) && !g_wear.has(0) && g_wear.base.count(39),"no other kind changes, and a later choice of the game's still counts");
    v=page(39);
    expect(card(v,"In the game")->on && !card(v,"Default")->on && !card(v,"None")->on,"the card says it is on now, and only it");
    cr_default(39);
    v=page(39);
    expect(is(39,{first}) && card(v,"Default")->on && !card(v,"In the game")->on,"Default stays what it was");
    v=page(40);
    c=card(v,"In the game");
    expect(c && c->key==grill.h,"grills have the card too");
    stage+=", the look's own piece";
    g_wear={};g_gt_game[who].pieces={shirt,septum,own};               // read back from the body: the look's rings are in it
    cr_default(39+CR_GAME);
    expect(is(39,{own}),"a piece of the look's is not taken for hers or his");
    for(const auto& [name,pieces]:std::vector<std::pair<const char*,std::vector<Item>>>{
            {"the same as Default",{shirt,first}},{"nothing on in the game",{shirt}},{"only the look's",{shirt,septum}}}){
        stage=std::string(him?"Jason, ":"Lucia, ")+name;
        g_wear={};changes=0;g_gt_game[who].pieces=pieces;
        expect(!card(page(39),"In the game"),"no card");
        cr_default(39+CR_GAME);
        expect(changes==0 && g_wear.kinds.empty(),"and an old press does nothing");
    }
    g_gt_game[who].pieces={shirt,own};
    auto none=[&](const char* what,int k=39){
        stage=std::string(him?"Jason, ":"Lucia, ")+what;
        const auto rows=page(k);
        expect(!card(rows,"In the game") && card(rows,"Default"),"no card, Default is there");
        g_wear={};changes=0;cr_default(k+CR_GAME);
        expect(changes==0 && g_wear.kinds.empty(),"no press");
    };
    none("clothes",0);
    g_full_model=false;none("their own body: the game's jewellery shows by itself");g_full_model=true;
    g_pe.on=true;none("a person of the world");g_pe.on=false;
    g_who_played=him?PERSCHAR_LUCIA:PERSCHAR_JASON;none("the lead who is not played");g_who_played=who;
    g_gt_game.clear();none("no outfit of the game's seen yet");g_gt_game[who].pieces={shirt,own};
    g_cfg.game_jewels=false;none("game_jewels=0");g_cfg.game_jewels=true;
    stage=him?"Jason, at the end":"Lucia, at the end";
    expect(card(page(39),"In the game")!=nullptr,"the card is back");
}
int main(){
''' + ("" if new else "    constexpr int CR_GAME=1000;(void)CR_GAME;\n") + r'''
    for(const auto& i:{gold,twist,nose,septum,huggie,stud})assert(wd_kind_of(i.h)==39);
    assert(wd_kind_of(grillA.h)==40 && wd_kind_of(grillB.h)==40 && wd_kind_of(shirt.h)<39);
    lead(PERSCHAR_LUCIA);
    lead(PERSCHAR_JASON);
    printf("%s: %d checks, %d wrong\n",wrong?"FAIL":"PASS",checks,wrong);
    return wrong?1:0;
}
'''
if not new:  # 0.42.4: the number is only known to the test
    code = code.replace('#include "cat_reset.inc"\n', '#include "cat_reset.inc"\nconstexpr int CR_GAME=1000;\n', 1).replace("    constexpr int CR_GAME=1000;(void)CR_GAME;\n", "", 1)
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / "game_jewels"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-Wall",
                    "-Wno-unused-function", "-Wno-unused-variable", "-I", src, "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
    raise SystemExit(subprocess.run([exe]).returncode)
