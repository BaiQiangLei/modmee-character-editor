"""Lucia: a look picked after "Back to the original" in the same visit to F5 keeps its clothes (modmee.ini look_after_original=1, 0.42.9).

"Back to the original" leaves her own outfit due until F5 closes. A look picked after it did not end that wait: at the close the
list of the editor's copy was left out ("skipped Lucia's closing copy - reset or repair pending"), and she had the look's head and
body with her own clothes. For Jason a new look has always ended the wait (ol_ask). The program runs the mod's own code of the
press on a person, of a saved look of somebody who is not on the list, of the outfit that is due and of the close; the game and the
pieces are made up. In the game nothing of it was tried.
Run: python3 tests/look_after_original.py [another tree]"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / "source/src"
orig, creator, street, wear, other = ((src / n).read_text() for n in ("orig.inc", "creator.inc", "street_look.inc", "wear_ui.inc", "other_look.inc"))


def part(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


due = part(orig, "struct OrigDue {", "bool orig_pe_on()") + part(orig, "inline OrigDue& orig_due_of", "// the row's Undo")
cancel = fn(orig, "void orig_cancel(uint32_t who)\n{")
drop = "void cc_look_after_original()\n{"
drop = fn(creator, drop) if drop in creator else ""
pick = drop + fn(creator, "void cc_pick_person(int k)\n{") + part(street, "struct StreetLook {", "\n};\n") + "\n};\n" + \
    "std::string street_name(const StreetLook&){return \"somebody\";}\n" + fn(street, "void street_ask(const StreetLook& s, uint64_t head)")
close = fn(wear, "void wd_exact_note(uint32_t who, std::vector<Item> items)\n{")
assert "if (orig_due_for(OL_JASON)) orig_cancel(OL_JASON);" in other, "Jason: a new look ends the wait"

code = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>
namespace vise{struct NativeHandle{uint32_t lo=0,hi=0;};namespace game{uint64_t model_hash64(const char*){return 7;}}}
struct Item{uint32_t h=0,v=0;};
constexpr uint32_t PERSCHAR_LUCIA=1,PERSCHAR_JASON=2,OL_JASON=2;
constexpr int BC_STREET=-5;
enum class Stage{WaitModel,BuildSrc,Ready,Broken};
struct{bool look_after_original=true,enabled=true,group_rows=false;}g_cfg;
Stage g_stage=Stage::Ready;
uint32_t g_cc_who=1,g_load_over_gen=1,g_story_manual=0,g_src_head=0;
double g_now=10;
bool g_own_back_real=false;
int g_wd_gen=3;
double g_wd_keep_kick=0;
int g_full_model=0;
uint64_t g_bc_head_next=0,g_bc_street=0;
std::atomic<int> g_bc_want{-1};
std::string g_cc_note,said,asked;
std::vector<std::pair<std::string,std::string>> g_people{{"a_model","Somebody"}};
void logf(const char* f,...){char b[600];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said+=b;said+='\n';}
struct WdPut{int st=0;int drops=0;void drop(){st=0;++drops;}};
struct Check{int state=0;}g_checks[2];
Check& original_check(uint32_t w){return g_checks[w==PERSCHAR_JASON];}
struct OrigGuard{enum State{Idle,Requested,Verified,Blocked};State state=Idle;uint32_t who=0;}g_orig_guard;
bool orig_slot(uint32_t w){return w==1||w==2;}
const char* orig_name(uint32_t w){return w==1?"Lucia":"Jason";}
bool cc_other(){return g_cc_who&&g_cc_who!=PERSCHAR_LUCIA;}
void cc_head_pick_end(){} void cc_pick_hold(){} void reset_layers(uint32_t){}
bool grouped=false;
bool group_person_put(int k){if(!grouped)return false;g_bc_want.store(BC_STREET);return true;}
void ol_ask(int kind,uint64_t,const std::string&){asked="jason "+std::to_string(kind);}
""" + due + cancel + pick + r"""
// the close
struct WdExact{uint32_t who=0;std::vector<Item> items,before;double at=0;int gen=0;uintptr_t actor=0;uint32_t load=0;}g_wd_exact;
bool contains(const std::vector<Item>& v,uint32_t h){for(auto&i:v)if(i.h==h)return true;return false;}
bool story_ok(uint32_t,const std::vector<Item>&){return true;}
int wd_face_place(uint32_t){return 0;}
bool wd_prepare_close(uint32_t,const std::vector<Item>&,std::vector<Item>&){return true;}
uintptr_t real_player_ptr(){return 0x99;}
void orig_match_close(const WdExact&){}
""" + close + r"""
int bad=0;
void say(const char* what,bool ok){printf("%s %s\n",ok?"PASS":"FAIL",what);if(!ok)++bad;}
std::vector<Item> look(){std::vector<Item> v;for(uint32_t i=1;i<=12;++i)v.push_back({0x100+i,i});return v;}
void back(uint32_t who){auto& d=orig_due_of(who);d=OrigDue{};d.who=who;d.requested_load=1;said.clear();asked.clear();g_wd_exact={};g_bc_want=-1;g_orig_guard={OrigGuard::Requested,who};}
bool dressed(uint32_t who){return g_wd_exact.who==who&&g_wd_exact.items.size()==12;}  // the clothes of the copy go on the played one
int main(){
    back(1);cc_pick_person(0);wd_exact_note(1,look());
    say("Lucia, a look from the list: she wears its clothes after the close",g_bc_want==0&&dressed(1)&&!orig_due_for(1));
    back(1);grouped=true;cc_pick_person(0);wd_exact_note(1,look());grouped=false;
    say("Lucia, a person chosen from a group: the same",g_bc_want==BC_STREET&&dressed(1));
    back(1);{StreetLook s{};s.model=5;street_ask(s,0);}wd_exact_note(1,look());
    say("Lucia, a saved look of somebody who is not on the list: the same",g_bc_want==BC_STREET&&dressed(1));
    // what stays as it was
    back(1);cc_pick_person(-1);wd_exact_note(1,look());
    say("her own look after Back to the original: her own outfit is still due",g_bc_want==-4&&!dressed(1)&&orig_due_for(1));
    back(1);cc_pick_person(9);
    say("a row that is not there changes nothing",g_bc_want==-1&&orig_due_for(1));
    back(1);g_cc_who=2;cc_pick_person(0);
    say("a look for Jason does not end the wait of Lucia",asked=="jason 2"&&orig_due_for(1));
    {StreetLook s{};s.model=5;asked.clear();street_ask(s,0);}
    say("nor does a saved look for Jason",asked=="jason 2"&&orig_due_for(1));g_cc_who=1;
    orig_due_of(1)=OrigDue{};said.clear();cc_pick_person(0);wd_exact_note(1,look());
    say("without Back to the original: as ever, and nothing about it in the log",dressed(1)&&said.find("back to the original")==std::string::npos);
#ifdef SWITCH
    back(1);g_cfg.look_after_original=false;cc_pick_person(0);wd_exact_note(1,look());
    say("look_after_original=0: as in 0.42.8, her own clothes stay",orig_due_for(1)&&!dressed(1)&&said.find("reset or repair pending")!=std::string::npos);
#endif
    return bad?1:0;
}
"""
with tempfile.TemporaryDirectory() as td:
    p = Path(td)
    (p / "t.cpp").write_text(code)
    subprocess.run(["g++", "-std=c++20", "-O1", "-Wall", "-Wno-unused-function", "-Werror", *(["-DSWITCH"] if drop else []), "-o", p / "t", p / "t.cpp"], check=True)
    done = subprocess.run([p / "t"])
print("PASS look_after_original" if done.returncode == 0 else "FAIL look_after_original")
sys.exit(done.returncode)
