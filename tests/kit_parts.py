"""With somebody's look on Jason, a makeup from F5 is not taken for his own look coming back (kit_parts).

The makeup goes on as one piece and shows on the body as four others. If he had it before the look went on, those four are on the
list of his own pieces too, and the step that keeps him in the look put the whole look on again every 23 seconds (a player's
log). That step runs here as it stands in the program, together with F5's set over the look and the real rules for what belongs
to a category. Everything of the game itself is a stand-in: what goes on shows as the logs say it does.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
base = (root / "tests/jason_wardrobe.py").read_text()
stage = {"__file__": str(root / "tests/jason_wardrobe.py"), "__name__": "stage"}
exec(compile(base[:base.index("with tempfile.TemporaryDirectory()")], "jason_wardrobe.py", "exec"), stage)
code = stage["code"]
code = code[:code.rindex("int main(){")]
ui, wear = (src / "wear_ui.inc").read_text(), (src / "wear.inc").read_text()
file = src / "kit_parts.inc"
has = file.exists()          # 0.42.6 has no such file: there the runs show what went wrong


def body(text, head):
    a = text.index(head)
    return text[a:text.index("\n}\n", a) + 3]


def once(old, new):
    global code
    assert code.count(old) == 1, (code.count(old), old)
    code = code.replace(old, new)


once("void logf(const char*,...) {}", """
#include <cstdarg>
#include <cstdlib>
std::vector<std::string> lines;
int told=0;  // how often the new line stands in the log, over the whole run
void logf(const char* f,...){char b[900];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);told+=lines.back().find("(kit_parts=1, GUESS: not tried in the game yet)")!=std::string::npos;if(getenv("SHOW"))puts(b);}""")
# places and categories as the game's files and the catalogue give them: four places for makeup, one for nail polish, one for hats
once("uint32_t wd_slot(uint32_t) { return 0; }", """
constexpr uint32_t GLOW=0x6847e5ec, POLISH=0x3ae6f9cf, HAT=0x7001;
constexpr uint32_t four[4]={0x746ea53d,0xde1aa885,0x17401627,0x05058722};
uint32_t wd_slot(uint32_t h){
    for(uint32_t i=0;i<4;++i) if(h==four[i]) return 0x501+i;
    return h==POLISH ? 0x601 : h==HAT ? 0x701 : 0;
}""")
once("int wd_kind_of(uint32_t) { return -1; }", """int wd_kind_of(uint32_t h) {
    const uint32_t p=wd_slot(h);
    return h==GLOW || (p>=0x501 && p<=0x504) ? 36 : p==0x601 ? 37 : p==0x701 ? 17 : -1;
}""")
once("bool wd_main_set_piece(uint32_t,uint32_t){return false;}\nbool wd_main_set_kind(uint32_t,uint32_t){return false;}\n", """
struct WearSet{std::map<int,List> kinds,was;bool empty()const{return kinds.empty()&&was.empty();}} g_wear;
std::vector<std::vector<uint32_t>> g_wd_kind_slots;
bool wd_layers(int,int){return false;}
bool wd_top_bottom(int){return false;}
bool wd_find(uint32_t h){return h==GLOW || h==POLISH || h==HAT;}
bool wd_face_place(uint32_t){return false;}
bool wd_item_in(const List& v,uint32_t h){return contains(v,h);}
namespace hairwear{constexpr uint32_t choppy=1;bool active(uint32_t,const WearSet&){return false;}}
""")
once("std::vector<uint32_t> wd_places(uint32_t h){return {h};}\n", """
std::vector<uint32_t> wd_places(uint32_t h){
    if(h==GLOW) return {0x501,0x502,0x503,0x504};
    const uint32_t p=wd_slot(h);
    return p ? std::vector<uint32_t>{p} : std::vector<uint32_t>{};
}
""")
once("bool wd_share_place(const std::vector<uint32_t>& a,const std::vector<uint32_t>& b){return a==b;}\n",
     body(wear, "bool wd_share_place(") + body(wear, "bool wd_in_kind(int k, uint32_t h)") +
     body(ui, "bool wd_main_set_kind(uint32_t h, uint32_t who)") + body(ui, "bool wd_main_set_piece(uint32_t h, uint32_t who)"))
if "namespace kit_parts{" in code:          # the stand-in of the other test makes way for the real rule
    a = code.index("namespace kit_parts{")
    code = code[:a] + code[code.index("\n", a) + 1:]
if has:
    code = code.replace("bool wd_face_place(uint32_t){return false;}", "bool wd_face_place(uint32_t){return false;}\nnamespace kit_parts{bool of_a_pick(uint32_t,uint32_t);}", 1)
    once("constexpr Item shirt{", file.read_text() + "constexpr Item shirt{")
    once("look_redress=true;", "look_redress=true, kit_parts=true;")
once("std::vector<int> g_wd_kind_slots{1};\n", "")
once("int g_wear;\n", "")
once(",int,uint32_t){return selected;}", ",const WearSet&,uint32_t){return selected;}")
# F5's set over the look, as the program lays it: the category's places are cleared, the chosen piece comes last
once("    if(changeFace) for(auto& i:l)", """    for(const auto& [k,v]:g_wear.kinds){
        std::erase_if(l,[&](Item i){return wd_in_kind(k,i.h);});
        l.insert(l.end(),v.begin(),v.end());
    }
    if(changeFace) for(auto& i:l)""")
code += r"""
constexpr bool has=@HAS@;
bool rule(bool on){
#if @HAS@
    g_cfg.kit_parts=on;
#endif
    return has && on;
}
// what a body shows of a list: the makeup as its four parts, everything else as it is
List seen_on(const List& list){
    List v;
    for(auto i:list) if(i.h==GLOW) for(uint32_t p:four) v.push_back({p,base}); else v.push_back(i);
    return v;
}
// Jason in somebody's look; he had the makeup before it went on, so its parts are his own pieces as well
void begin(bool open){
    g_wear={}; init(false); lines.clear();
    for(uint32_t p:four) g_ol.own.push_back({p,base});
    if(open){ g_cc.open=true; g_subj.on=true; g_subj.cross=false; g_subj.who=g_subj.real_who=PERSCHAR_JASON; }
    else { g_cc.open=false; g_subj={}; }
}
void put(){ // the whole look goes on: the program's list, and the state it leaves behind (OlState::Apply)
    worn=seen_on(ol_want(worn));
    g_ol.st=OlState::On; g_ol.was_on=false; g_ol.settled.clear(); g_ol.fresh=true; g_ol.next=g_now+2.0;
}
// so many seconds of the real step; how often it asked for the whole look, and when for the first time
struct Ran{int again=0;double first=-1;};
Ran run(double seconds,bool game_adds=false){
    Ran r; const double from=g_now;
    while(g_now-from<seconds){
        g_now+=0.25; tick();
        if(g_ol.st!=OlState::Find) continue;
        if(!r.again++) r.first=g_now-from;
        g_now+=0.3; put();
        if(game_adds) for(uint32_t p:four) if(!contains(worn,p)) worn.push_back({p,base});
    }
    return r;
}
int said(const char* s){return static_cast<int>(std::count_if(lines.begin(),lines.end(),[&](const std::string& l){return l.find(s)!=std::string::npos;}));}
int wrong=0,cases=0;
void want(bool ok,const char* what,Ran r){++cases;wrong+=!ok;printf("%s: %s: the look went on again %d times",ok?"ok   ":"WRONG",what,r.again);if(r.again)printf(", first after %.1f s",r.first);puts("");}
int main(){
    g_wd_kind_slots.assign(40,{});
    g_wd_kind_slots[36]={0x501,0x502,0x503,0x504}; g_wd_kind_slots[37]={0x601}; g_wd_kind_slots[17]={0x701};
    for(bool open:{false,true}){
        const std::string w=open?" with F5 open":" with F5 closed";
        // the player's case: two minutes with the makeup chosen in F5
        rule(true); begin(open); g_wear.kinds[36]={{GLOW,base}}; put();
        assert(contains(worn,four[0]) && !contains(worn,GLOW) && contains(ol_want(worn),GLOW));
        Ran r=run(120);
        want(!r.again && !said("own pieces"),("a makeup chosen in F5"+w).c_str(),r);
        // together with a second choice, as in that log
        begin(open); g_wear.kinds[36]={{GLOW,base}}; g_wear.kinds[37]={{POLISH,base}}; put();
        r=run(120); want(!r.again,("a makeup and a nail polish"+w).c_str(),r);
        // the switch at 0 is 0.42.6
        rule(false); begin(open); g_wear.kinds[36]={{GLOW,base}}; put();
        r=run(120); want(r.again>=4 && r.again<=7,("the same with the rule off"+w).c_str(),r);
        rule(true);
        // the same four pieces without a choice in F5: the game brought them, that counts as before
        begin(open); put(); for(uint32_t p:four) worn.push_back({p,base});
        r=run(60,true); want(r.again>=2,("the game adds them, nothing chosen"+w).c_str(),r);
        // "None" for the makeup, or a choice in another category only
        begin(open); g_wear.kinds[36]={}; put(); for(uint32_t p:four) worn.push_back({p,base});
        r=run(60,true); want(r.again>=2,("the game adds them against None"+w).c_str(),r);
        begin(open); g_wear.kinds[37]={{POLISH,base}}; put(); for(uint32_t p:four) worn.push_back({p,base});
        r=run(60,true); want(r.again>=2,("the game adds them, only a nail polish chosen"+w).c_str(),r);
        // his own look really is back while a makeup is chosen: put right as soon and as often as with the switch at 0
        auto back=[&](const char* what,auto come){
            Ran got[2];
            for(bool on:{false,true}){
                rule(on); begin(open); g_wear.kinds[36]={{GLOW,base}}; put(); run(30);
                g_ol.tries=0;  // as after ten calm seconds; without the rule the makeup has cost one of the tries by now
                come(); got[on]=run(10);
            }
            want(got[1].again && got[1].first<=1.0 && got[1].again==got[0].again && got[1].first==got[0].first && story_ok(PERSCHAR_JASON,worn),(what+w).c_str(),got[1]);
        };
        back("his own look back",[&]{ worn=stock; for(uint32_t p:four) worn.push_back({p,base}); });
        back("his own head and face back",[&]{ for(auto i:stock) if(const auto p=place(i.h);p==head || p==face) worn.push_back(i); });
        // a piece of his own outside every chosen category
        back("another piece of his own back",[&]{ for(auto i:g_ol.own) if(!essential(place(i.h)) && !wd_slot(i.h) && !contains(worn,i.h)){ worn.push_back(i); break; } });
    }
    ++cases;
    if(told!=(has ? 4 : 0)){ ++wrong; printf("WRONG: the log names the pieces %d times, not once for each of the four\n",told); }
    printf("kit_parts: %d of %d wrong\n",wrong,cases);
    return wrong!=0;
}
"""
code = code.replace("@HAS@", "1" if has else "0")
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "kit"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-I", src, "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
