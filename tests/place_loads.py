"""look_click (0.42.8; place_loads in 0.42.7): Enter or a click on a saved look on the Character page puts it on.
Up to 0.42.6 nothing happened there except "Wait for the current character change to finish.", every time: the question whether a
saved character may be put on now knew the page Saved characters only. Runs the press on a saved character (creator.inc A_SLOT), that
question, the start of the load and the try-on's own state (ui1.inc) as the mod has them; what a load does to the body is a stand-in.
What the press does with the real load and the real Undo, and every way back, is in tests/look_click.py.
The second program is the way of a click (seen in the game on 25 December: two clicks on a saved look did nothing and left no line): the
cards of the Character page as they are built and as they are on the screen (thumbs.inc), the click stamped on the screen's row and
compared with the built one (core/menu.hpp). Up to 0.42.6 a click on Lucia, on Jason or on a saved look fitted no row and was dropped.
Run with python3 tests/place_loads.py. MODMEE_OLD=1: only what the player sees, for a tree without the switch.
"""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'source/src'
creator, tools, ui1, thumbs = ((src / n).read_text() for n in ('creator.inc', 'editor_tools.inc', 'ui1.inc', 'thumbs.inc'))
old = os.environ.get('MODMEE_OLD') == '1'


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def fn(text, start):
    return part(text, start, '\n}\n') + '\n}\n'


press = part(creator, '    case A_SLOT:\n        if (g_pe.on', '    case A_RESET_ALL:\n')
look = (src / 'look_click.inc').read_text() if (src / 'look_click.inc').is_file() else ''
own = 'using CcSnap=Step;\nnamespace look_click {\n' + ''.join(part(look, x, '\n') + '\n' if x.endswith('}') else fn(look, x) for x in (
    'bool trying() { return g_ui3_try.n && g_ui3_try.page == P_WHO && su_ui3_try_live(); }', 'std::string title(int n)',
    'std::string worth_saying(', 'void press(int n)')) + '}\n' if look else ''
load = part(tools, 'void cc_load_part(int n)\n{', '    if (part<1 || part>=saved_part::Count') + '    ++sections;\n}\n'
code = r"""
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
#include "core/editor_options.hpp"
namespace saved_part = modmee::editor;
constexpr uint32_t PERSCHAR_LUCIA=1, PERSCHAR_JASON=2;
""" + part(creator, 'enum CcPage {', '\n') + '\n' + part(creator, 'constexpr int P_WHO = -30;', '\n') + '\n' + \
    part(creator, 'inline std::string su_look_title(', '\n') + '\n' + part(creator, 'struct Ui3Try {', 'int g_ui3_slot_more') + r"""
enum { A_SLOT=7 };
struct Model { bool on=false; };
struct { bool look_click=true, place_loads=true, ui3=true; } g_cfg;
struct { bool on=false; } g_pe;
struct { int page=0; bool cmp=false; std::string search; } g_cc;
struct { bool on=false; } g_su_surp;
struct { bool want=false; uint64_t model=0; uint32_t want_who=0; } g_doll;
struct CcSlot { int n; std::string custom; };
struct Row { int act=A_SLOT, kind=8, arg=0, gx=0; uint32_t transaction=0; };
struct Step { std::string what; };
std::vector<CcSlot> g_cc_slots;
std::vector<Step> g_cc_undo;
uint32_t g_cc_who=PERSCHAR_LUCIA;
bool g_load_screen=false, g_load_now=false, look_busy=false, whole=false, face=false, saving=false, copy_kept=true, g_npc_browse=false;
int g_ui3_slot_more=0, g_focus_slot=0, g_cc_undo_key=0, sections=0, copies=0;
double g_now=100, g_cc_undo_at=-1, g_cc_slots_at=0;
std::string g_cc_note, said;
std::vector<int> loads;
template <class... A> void logf(const char* f,A... a){char b[300];snprintf(b,sizeof b,f,a...);said=b;}
bool cc_ui3_on(){return g_cfg.ui3&&!g_pe.on&&!g_npc_browse;}
bool su_look_busy(bool){return look_busy;}
bool lc_unconfirmed(){return whole;}
bool fc_pending(){return face;}
namespace slotsave { bool wait_for(int){if(saving)g_cc_note="Look 2 is still being saved. Try again in a moment.";return saving;} }
namespace sharing { bool beforeLoad(){++copies;if(!copy_kept)g_cc_note="Load paused.";return copy_kept;} }
saved_part::Options chosen;
saved_part::Options& cc_options(){return chosen;}
void cc_slot_load(int n){g_cc_undo_key=-1;g_cc_undo_at=g_now;g_cc_undo.push_back({"load"});loads.push_back(n);}  // (its step, as the real one)
""" + part(ui1, 'bool su_ui3_try_live()', '\n}\n') + '\n}\n' + \
    (fn(tools, 'bool cc_saved_page()\n{') if 'bool cc_saved_page()' in tools else '') + fn(tools, 'bool cc_saved_ready()\n{') + load + own + \
    'void act(const Row& r)\n{\n    switch (r.act) {\n' + press + r"""    }
}
int total=0, passed=0;
void check(const char* name,bool ok){++total;passed+=ok;if(!ok)printf("WRONG %s (%zu loads, page %d, \"%s\")\n",name,loads.size(),g_cc.page,g_cc_note.c_str());}
constexpr const char* WAIT="Wait for the current character change to finish.";
void fresh(uint32_t who=PERSCHAR_LUCIA){
    g_cfg={};g_pe={};g_cc={};g_cc.page=P_WHO;g_su_surp={};g_doll={};g_cc_who=who;g_cc_undo={{"before"}};g_ui3_try={};chosen={};
    g_load_screen=g_load_now=look_busy=whole=face=saving=g_npc_browse=false;copy_kept=true;sections=copies=g_ui3_slot_more=g_focus_slot=0;
    g_cc_undo_key=0;g_cc_undo_at=-1;g_cc_note.clear();said.clear();loads.clear();g_cc_slots={{1,"calmtest"},{2,""}};g_now+=1;
}
void press(int n,int gx=0){g_now+=1;g_cc_note.clear();act({A_SLOT,8,n,gx,g_cc_who});}
int main(){
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        fresh(who);g_ui3_slot_more=1;press(1);
        check("one press on a place of the Character page puts the saved look on",loads==std::vector<int>{1});
        check("... and F5 says how it is kept and taken back",g_cc_note.rfind("Trying on calmtest.",0)==0);
        check("... it is the last step of Undo, under its name",g_cc_undo.size()==2&&g_cc_undo.back().what=="calmtest"&&su_ui3_try_live());
        check("... with a copy of what was worn before",copies==1);
        check("... F5 stays on the page, its MORE is closed",g_cc.page==P_WHO&&!g_ui3_slot_more);
        press(1);
        check("the second press keeps it and loads nothing again",loads.size()==1&&g_cc_note=="Kept: calmtest."&&!g_ui3_try.n);
        press(2,1);
        check("another place after that",loads==std::vector<int>({1,2})&&g_cc_note.rfind("Trying on Look 2.",0)==0);
        press(1);
        check("and another one while that is only tried on",loads==std::vector<int>({1,2,1})&&g_ui3_try.n==1);
        check("... in its place: one step back is before both",g_cc_undo.size()==3&&g_cc_undo.back().what=="calmtest"&&su_ui3_try_live());
    }
    // While something is on its way the press waits, as on the page Saved characters, and nothing changes.
    const auto waits=[&](const char* name,auto&& busy){fresh();busy();press(1);check(name,loads.empty()&&g_cc_undo.size()==1&&!g_ui3_try.n&&g_cc_note==WAIT);};
    waits("a look on its way",[]{look_busy=true;});
    waits("a loading screen",[]{g_load_screen=true;});
    waits("a load of the game",[]{g_load_now=true;});
    waits("Compare held",[]{g_cc.cmp=true;});
    waits("Surprise me at work",[]{g_su_surp.on=true;});
    waits("a whole look not on yet",[]{whole=true;});
    waits("a copied face on its way",[]{face=true;});
    waits("another person on the way to the editor",[]{g_doll.want=true;g_doll.want_who=PERSCHAR_JASON;});
    fresh();saving=true;press(1);check("a place that is still being written",loads.empty()&&!g_ui3_try.n);
    fresh();copy_kept=false;press(1);check("no copy of what is worn: nothing changes",loads.empty()&&g_cc_note=="Load paused.");
    fresh();g_now+=1;act({A_SLOT,8,1,0,PERSCHAR_JASON});check("a row of somebody else",loads.empty());
    // The page Saved characters and the page without ui3 are as they were.
    fresh();g_cc.page=P_SAVED;act({A_SLOT,6,2,-1,g_cc_who});check("the row of the page Saved characters loads",loads==std::vector<int>{2}&&g_cc.page==P_SAVED&&!g_ui3_try.n);
    fresh();g_cc.page=P_SAVED;chosen.part=saved_part::Face;act({A_SLOT,6,2,-1,g_cc_who});check("... and only a part when one is chosen",loads.empty()&&sections==1);
    fresh();g_cfg.ui3=false;act({A_SLOT,6,2,-1,g_cc_who});check("ui3=0: the press leads to that page and loads there",loads==std::vector<int>{2}&&g_cc.page==P_SAVED);
#ifndef OLD
    fresh();g_cfg.look_click=false;press(1);check("0: it only says to wait, as in 0.42.6",loads.empty()&&g_cc_note==WAIT&&g_cc_undo.size()==1);
    for(int page:{int(P_FACE),int(P_PEOPLE),int(P_BODY),int(P_WD)}){fresh();g_cc.page=page;check("no other page",!cc_saved_ready());}
#endif
    printf("%d/%d passed\n",passed,total);
    return passed!=total;
}
"""

def line(text, start):
    return part(text, start, '\n') + '\n'


click = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <string>
#include <vector>
#include "core/view.hpp"
#include "core/menu.hpp"
using CcEv=editor_input::Event;
constexpr uint32_t PERSCHAR_LUCIA=1, PERSCHAR_JASON=2;
enum { A_NONE, A_SLOT=7, A_SLOT_NEW=8, A_UI3_SLOT=9, A_WD_PIECE=10 };
struct { bool look_click=true, place_loads=true, stock_cards=false; } g_cfg;
struct { bool on=false; uint32_t who=0x5a5a1234; std::string label="Vicki"; } g_pe;
struct { int page=0; } g_cc;
struct { bool on=false; int slot=0; } g_sul;
struct CcSlot { int n; std::string custom, label; };
std::vector<CcSlot> g_cc_slots;
uint32_t g_cc_who=PERSCHAR_LUCIA;
int g_ui3_slot_more=0, g_ui3_arm_n=0, g_ui3_arm_op=0, g_tb_gen=0;
double g_now=100, g_ui3_arm_t=-10;
struct Undo { std::string what; };
std::vector<Undo> g_cc_undo;
struct { uint32_t cur=0; } g_tbl;
struct { bool load(){return true;} } g_stock;
struct TbItem { uint32_t key=0; std::string name; bool retake=false; };
std::vector<TbItem> g_tbq;
struct { bool on=false; int done=0, mode=0; std::vector<int> pre; TbItem one; std::string kind_name, what; } g_tb;
namespace slotsave { bool busy(int){return false;} void rows(CcView&){} }
int tb_body(){return 1;}
bool tb_capture_blocked(){return false;}
bool su_stock_has(int,uint32_t){return false;}
int tb_have(uint32_t,uint32_t){return 1;}
int tb_card_status(int,int,uint32_t){return 0;}
bool cc_is_wd(int){return false;}
""" + line(creator, 'constexpr int A_WHO_CARD = 900;') + line(creator, 'constexpr int P_WHO = -30;') + line(creator, 'constexpr int SU_STRIP_N') + \
    line(creator, 'inline std::string su_look_title(') + part(creator, 'struct Ui3Try {', 'int g_ui3_slot_more') + \
    line(thumbs, 'constexpr uint32_t TB_PK_LUCIA') + line(thumbs, 'uint32_t tb_slot_key(') + fn(thumbs, 'uint32_t tb_who_key()\n{') + \
    (fn(thumbs, 'void tb_card_keys(CcView& v)\n{') if 'void tb_card_keys(' in thumbs else '') + fn(thumbs, 'void tb_fill(CcView& v)\n{') + \
    fn(creator, 'void cc_row(CcView& v,') + fn(ui1, 'void su_who_card(CcView& v,') + fn(ui1, 'bool su_ui3_try_live()') + \
    fn(ui1, 'void su_slot_strip(CcView& v,') + r"""
CcView built(){  // the rows as the game's thread builds them: the cards, and the last lines of cc_build
    CcView v; const bool busy=false;
    if(g_pe.on)su_who_card(v,4,g_pe.label,"In the editor now",A_WHO_CARD,3,true);
    su_who_card(v,0,"Lucia","Story character",A_WHO_CARD,1,!g_pe.on&&g_cc_who==PERSCHAR_LUCIA);
    su_who_card(v,1,"Jason","Story character",A_WHO_CARD,2,!g_pe.on&&g_cc_who==PERSCHAR_JASON);
    su_who_card(v,2,"Any person","",A_WHO_CARD,3,false);
    su_who_card(v,5,"The nearest person","",A_WHO_CARD,4,false);
    su_slot_strip(v,"Lucia");
""" + part(creator, '    v.busy = busy ? 1 + static_cast<int>(g_now * 10.0) % 8 : 0;\n', '\n}\n') + r"""
    return v;
}
int total=0, passed=0;
void check(const std::string& name,bool ok){++total;passed+=ok;if(!ok)printf("WRONG %s\n",name.c_str());}
bool taken(int act,int arg,int type=editor_input::Press){  // a click on that card of the screen: does the game's thread find its row?
    CcView screen=built();
    tb_fill(screen);
    std::deque<CcEv> events;
    editor_input::Queue queue;
    for(int i=0;i<int(screen.rows.size());++i)if(screen.rows[i].kind==8&&screen.rows[i].act==act&&screen.rows[i].arg==arg&&(act!=A_WHO_CARD||arg!=3||screen.rows[i].on==g_pe.on))
        {queue.push(events,CcEv{type,i,-1.f},screen);break;}
    return events.size()==1&&events[0].matches_row(built());
}
int main(){
    g_cc_slots={{1,"calmtest","a"},{3,"","b"}};
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        g_cc_who=who;
        check("a click on Lucia's card",taken(A_WHO_CARD,1));
        check("a click on Jason's card",taken(A_WHO_CARD,2));
        check("a click on Any person",taken(A_WHO_CARD,3));
        check("a click on The nearest person",taken(A_WHO_CARD,4));
        check("a click on a saved look",taken(A_SLOT,1));
        check("a click on another one, without a name",taken(A_SLOT,3));
        check("a click on an empty place",taken(A_SLOT_NEW,2));
        check("the row chosen with the mouse",taken(A_SLOT,1,editor_input::Select));
    }
    g_pe.on=true;
    check("a click on the person of the world in the editor",taken(A_WHO_CARD,3));
    g_pe.on=false;
    {   // The same click is still refused when its row became another one meanwhile.
        CcView screen=built();tb_fill(screen);std::deque<CcEv> ev;editor_input::Queue q;int at=-1;
        for(int i=0;i<int(screen.rows.size());++i)if(screen.rows[i].act==A_SLOT&&screen.rows[i].arg==1)at=i;
        q.push(ev,CcEv{editor_input::Press,at,-1.f},screen);
        auto kept=g_cc_slots;g_cc_slots.erase(g_cc_slots.begin());check("a click on a place that is empty by now",!ev[0].matches_row(built()));g_cc_slots=kept;
        g_cc_who=PERSCHAR_LUCIA;check("a click on the saved look of somebody else",!ev[0].matches_row(built()));g_cc_who=PERSCHAR_JASON;
        check("(and it is taken when nothing changed)",ev[0].matches_row(built())==(g_cfg.look_click&&!OLD_TREE));
    }
#if !OLD_TREE
    {   // The pictures of the cards are the same as before, with the switch and without it.
        CcView a=built();tb_fill(a);g_cfg.look_click=false;CcView b=built();tb_fill(b);
        check("the pictures of the cards do not change",a==b&&a.rows[0].key==TB_PK_LUCIA&&a.rows[1].key==TB_PK_JASON);
        check("0: the click is lost, as in 0.42.6",!taken(A_SLOT,1)&&!taken(A_WHO_CARD,1)&&taken(A_WHO_CARD,4)&&taken(A_SLOT_NEW,2));
        g_cfg.look_click=true;
    }
#endif
    printf("%d/%d clicks passed\n",passed,total);
    return passed!=total;
}
"""

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        failed = 0
        for name, text in (('place', code), ('click', click)):
            exe = Path(tmp) / name
            subprocess.run(['clang++', '-std=c++20', '-O0', '-fsanitize=address,undefined', *(['-DOLD'] if old else []),
                            f'-DOLD_TREE={int("void tb_card_keys(" not in thumbs)}', '-I', src,
                            '-x', 'c++', '-', '-o', exe], cwd=tmp, input=text, text=True, check=True)
            failed += subprocess.run([exe], cwd=tmp).returncode != 0
        raise SystemExit(failed != 0)
