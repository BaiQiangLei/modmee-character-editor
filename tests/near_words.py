"""The nearest person is refused: F5 says why, nothing of theirs goes on, and the log has the reason.

Up to 0.42.6 "Copy: Everything" of the nearest person put their walk on although their look was refused, and the words about
the walk covered the reason. One sentence stood for a dozen causes, also where standing beside them again could not help.
Real here: exact_pick.inc, the press on the row (copy_modes.inc), the walk's part of it (walkstyle.inc), and the NPC variants
(npc_variants.inc, npc_variant_menu.inc). The world around them is the one of near_person.py and npc_variants.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re, runpy, subprocess

here = Path(__file__).resolve().parent
root = here.parent
src = root / "source" / "src"
modes, walk = ((src / n).read_text() for n in ("copy_modes.inc", "walkstyle.inc"))


def part(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


def world_of(test):  # the C++ a test hands to the compiler, without building or running it
    seen, real = [], subprocess.run

    class Done:
        returncode = 0

    def keep(args, **more):
        if more.get("input"):
            seen.append(more["input"])
        return Done()
    subprocess.run = keep
    try:
        runpy.run_path(str(here / test))
    finally:
        subprocess.run = real
    assert len(seen) == 1, f"{test}: one program expected"
    return seen[0]


def swap(text, old, new):
    assert text.count(old) == 1, f"the world of the other test has changed: {old}"
    return text.replace(old, new)


# ---- 1. Copy: Everything of the nearest person
code = world_of("near_person.py")
code = code[:code.index("int main()\n{")]
code = swap(code, "void logf(const char*,...){}", r"""std::vector<std::string> told;
void logf(const char* f,...){char b[900];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);told.push_back(b);}""")
code = swap(code, "bool nearest_person(Ped,uintptr_t& p,Ped& h,uint64_t& m,float& d){p=77,h={77,0},m=M,d=1;return true;}",
            "bool nobody=false;\nbool nearest_person(Ped,uintptr_t& p,Ped& h,uint64_t& m,float& d){if(nobody)return false;p=77,h={77,0},m=M,d=.9f;return true;}")
code = swap(code, "bool src_adult(const Row&,uintptr_t,uint64_t,std::string&,float=-1.f){return true;}",
            "const char* no=nullptr;size_t only=0;  // the check for adults says no (only: to a row of that many pieces)\n"
            "bool src_adult(const Row& r,uintptr_t,uint64_t,std::string& why,float=-1.f){if(!no||(only&&r.size()!=only))return true;why=no;return false;}")
code = swap(code, "struct Config{bool enabled=true,", "struct Config{bool look_clothes=true,walk_style=true,walk_motion=true,enabled=true,")
code = swap(code, "bool hv_on(){return false;}", "bool reading=false;bool hv_on(){return reading;}")
code = swap(code, "bool exists(Ped p){return p.valid();}", "bool gone=false;\nbool exists(Ped p){return p.valid()&&!(gone&&p.lo==77);}")
code = swap(code, "std::vector<std::pair<uint32_t,float>> read_body(uintptr_t){return {{1,.5f}};}",
            "bool bodyless=false;\nstd::vector<std::pair<uint32_t,float>> read_body(uintptr_t){if(bodyless)return {};return {{1,.5f}};}")
code += r"""
#include <memory>
// ---- the press on the row, and the walk
enum { A_NONE, A_PERSON, A_NEAREST };
struct CcRow { std::string text; int act = A_NONE, arg = 0; };
struct Step { std::string what; };
std::vector<Step> g_cc_undo;
int g_cc_undo_key = 0;
bool cc_mark(int) { g_cc_undo.push_back({}); return true; }
struct { std::unique_ptr<int> prior; } g_lc;
bool lc_unconfirmed() { return false; }
void lc_staged() {}
bool cc_other() { return g_cc_who != PERSCHAR_LUCIA; }
bool model_child(uint64_t) { return false; }
namespace walk {
enum { A_OWN = 1, A_NEAREST, A_PERSON, A_DATA };
""" + part(walk, "struct Pick {", "};") + r"""};
Pick g_pick;
const Pick& pick() { return g_pick; }
void set_pick(const Pick& k) { g_pick = k; }
std::string who_name(uint32_t w) { return w == PERSCHAR_JASON ? "Jason" : "Lucia"; }
std::string pick_text(const Pick& k) { return k.name; }
std::string hex8(uint32_t h) { char b[12]; snprintf(b, sizeof b, "%08x", h); return b; }
std::string pick_of(int act, int, Pick& out) {  // the nearest person's walk: found by itself, as in the mod
    uintptr_t p = 0; Ped h{}; uint64_t m = 0; float d = 0;
    if (act != A_NEAREST || !nearest_person({5, 0}, p, h, m, d)) return "Move within 4 m of a person first.";
    out.kind = 1, out.model = m, out.name = "somebody", out.style = 0xA1A1A1A1;
    return {};
}
""" + fn(walk, "bool here()") + fn(walk, "void choose(const Pick& k, bool own_step, const std::string& what)") + "}\n" \
    + fn(walk, "void walk_copy_person(const CcRow& r, bool with_look)") \
    + part(modes, "void cpy_everything(const CcRow& r)", "    if (r.arg < 0") + "}\n" \
    + "void press_row() {\n    CcRow r;\n    r.act = A_NEAREST;\n    enum { CPY_ALL };\n    switch (CPY_ALL) {\n" \
    + part(modes, "    case CPY_ALL:\n        cpy_everything(r);", "    case CPY_WALK:") + r"""    }
}
const std::string STAY = "Could not confirm that person. Stand beside them and try again.",
                  ADULT = "This person could not be checked as an adult. Nothing changed.";
bool logged(const std::string& s) { return std::any_of(told.begin(), told.end(), [&](auto& t) { return t.find(s) != std::string::npos; }); }
void fresh(uint32_t who = PERSCHAR_LUCIA) {
    clear(who);
    nobody = reading = gone = bodyless = false, no = nullptr, only = 0;
    g_bc_want = -1, g_src_force = false, g_cc.open = true;
    walk::g_pick = {}, g_cc_undo.clear(), told.clear();
}
void wait(double s) { for (double t = 0; t < s; t += .05) g_now += .05, live_tick(); }
bool untouched() { return walk::pick().kind == 0 && g_cc_undo.empty() && g_src_items.empty() && records.empty(); }
#define SAYS(words, name) TELL(g_cc_note == (words), "%s: F5 says \"%s\"", name, g_cc_note.c_str())
#define NOTHING(at) TELL(untouched(), "%s: something of theirs went on (walk: %s, Undo steps: %zu)", at, walk::pick().name.c_str(), g_cc_undo.size())
int main() {
    // taken: their look and their walk
    fresh(), press_row(), wait(1);
    SAYS("Selected person read.", "an adult");
    TELL(g_src_items == person && walk::pick().name == "somebody", "an adult: the look and the walk go on");
    // refused: fourteen presses, as in a player's log
    fresh(), no = "no adult head";
    for (int i = 0; i < 14; ++i) press_row(), wait(.5);
    SAYS(ADULT, "refused as an adult");
    NOTHING("refused as an adult");
    TELL(logged("no adult head") && logged("0000000000000021") && logged("0.9 m"), "refused as an adult: the log names nobody and no reason");
    // the same for Jason
    fresh(PERSCHAR_JASON), no = "body length 1.268 is under the adult minimum", press_row(), wait(1);
    SAYS(ADULT, "refused, for Jason");
    NOTHING("refused, for Jason");
    // nobody there
    fresh(), nobody = true, press_row(), wait(1);
    SAYS("Move within 4 m of a person first.", "nobody near");
    NOTHING("nobody near");
    // F5 on the one who is not played: standing beside them again would not help
    fresh(), g_who_played = PERSCHAR_JASON, press_row(), wait(1);
    SAYS("Only for the character you play now.", "the one who is not played");
    NOTHING("the one who is not played");
    // something else is under way
    fresh(), g_stage = Stage::WaitModel, press_row();
    SAYS("Still loading the previous look. Try again in a moment.", "a look is loading");
    NOTHING("a look is loading");
    fresh(), g_bc_want = 3, press_row();
    SAYS("Still loading the previous look. Try again in a moment.", "a look was asked for");
    NOTHING("a look was asked for");
    fresh(), reading = true, press_row();
    SAYS("Still busy with the last choice: try in a moment.", "a preview");
    NOTHING("a preview");
    // refused a moment later: they walk away, their body cannot be read, a piece that comes with their appearance is a child's
    fresh(), press_row(), gone = true, wait(1);
    SAYS(STAY, "they walk away");
    TELL(g_src_items.empty() && records.empty() && logged("nearest person: nobody is taken - they left"), "they walk away: no line in the log says so");
    fresh(), bodyless = true, press_row(), wait(4);
    SAYS(STAY, "not read in time");
    TELL(g_src_items.empty() && logged("nearest person: nobody is taken - their look was not read"), "not read in time: no line in the log says so");
    fresh(), press_row(), no = "wears something from a child's wardrobe", wait(1);
    SAYS(STAY, "refused with all their pieces");
    TELL(g_src_items.empty() && records.empty() && logged("child's wardrobe"), "refused with all their pieces: no line in the log says so");
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
"""

# ---- 2. NPC variants
two = world_of("npc_variants.py")
two = two[:two.index("int main(){")]
two = swap(two, "    for(auto id:{2u,4u}) {", "    for(auto id:nobody?std::vector<unsigned>{}:std::vector<unsigned>{2u,4u}) {")
two = swap(two, "bool nearest_person(H,", "bool nobody=false;\nbool nearest_person(H,")
two = swap(two, "void logf(const char*,...){}", "std::string told;\n#include <cstdarg>\nvoid logf(const char* f,...){char b[900];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);told+=b;told+='\\n';}")
two = swap(two, "std::none_of(items.begin(),items.end(),[](auto i){return i.h==666;});", "(std::none_of(items.begin(),items.end(),[](auto i){return i.h==666;})||(why=\"no adult head\",false));")
two = swap(two, "bool src_adult(const std::vector<Item>& items,uintptr_t,uint64_t,std::string&,", "bool src_adult(const std::vector<Item>& items,uintptr_t,uint64_t,std::string& why,")
two += r"""
int failed=0;
void says(const std::string& got,const std::string& want,const char* name){++checks;if(got!=want){++failed;printf("FAILED: %s: F5 says \"%s\"\n",name,got.c_str());}}
Result wait(double s){auto end=Result::Waiting;for(double t=0;t<s && end==Result::Waiting;t+=.2){g_now+=.2;end=prepare(g_doll);}return end;}
void leave(){click(Back);g_pe={};g_doll={};tick();}
int main(){
    const std::string ADULT="This person could not be checked as an adult. Nothing changed.";
    kits={{5,false},{99,true}};list.n=kits.size();
    source=sample(3),other=sample(7);
    CHECK(press({Open,0,""}));
    // Capture nearest adult
    nobody=true;click(Nearby);
    says(g_cc_note,"Move within 4 m of a person first.","nobody near");
    nobody=false;source.outfit[0].h=666;click(Nearby);
    says(g_cc_note,ADULT,"the nearest is refused");
    CHECK(!ui.captured.model);  // and nobody else is taken instead
    ++checks;if(told.find("no adult head")==std::string::npos){++failed;puts("FAILED: the nearest is refused: the log has no reason");}
    source=sample(3);unstable=true;click(Nearby);unstable=false;
    says(g_cc_note,"No stable, eligible adult within 4 m. No other person substituted.","they change their clothes meanwhile");
    // an outfit of the list: the game makes somebody the check refuses
    click(Model,1);click(Kit,1);setup();
    copy.outfit[0].h=666;told.clear();
    CHECK(wait(20)==Result::Failed && !writes);
    says(ui.why,ADULT,"the person the game made is refused");
    ++checks;if(told.find("no adult head")==std::string::npos){++failed;puts("FAILED: the person the game made is refused: the log has no reason");}
    leave();
    // ... or somebody in another outfit: that is still what it says, also right after a refusal
    click(Kit,1);setup();copy.kit=5;
    CHECK(wait(20)==Result::Failed);
    says(ui.why,"The game gave this person another outfit than the chosen one. Nothing changed.","another outfit than the chosen one");
    leave();
    click(Kit,1);setup();incomplete=true;
    CHECK(wait(20)==Result::Failed);incomplete=false;
    says(ui.why,"The game gave this person another outfit than the chosen one. Nothing changed.","somebody who cannot be read");
    leave();
    printf("%d checks, %d failed\n",checks,failed);
    return failed!=0;
}
"""
bad = 0
with TemporaryDirectory() as tmp:
    for name, text in (("press", code), ("variants", two)):
        exe = Path(tmp) / name
        subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-unused-value",
                        "-I", src, "-x", "c++", "-", "-o", exe], input=text, text=True, check=True)
        bad += subprocess.run([exe], cwd=tmp).returncode != 0

# ---- 3. every sentence of these refusals is in the language packs
exact, menu, variants = ((src / n).read_text() for n in ("exact_pick.inc", "npc_variant_menu.inc", "npc_variants.inc"))
said = set(re.findall(r'live_retry\([^;]*?,\s*"([^"]+)"\)', exact)) | set(re.findall(r'say = "([^"]+)"', exact))
said |= {s for t in (part(menu, "void nearby()", "\n}\n"), fn(variants, "Result prepare(CcDoll& d)")) for s in re.findall(r'"([A-Z][^"]+\.)"', t) if "adult" in s or "4 m" in s}
for pack in sorted((root / "plugins").glob("modmee_language.??-??.tsv")):
    known = {row.split("\t")[0] for row in pack.read_text(encoding="utf-8").splitlines()}
    for s in sorted(said - known):
        bad += 1
        print(f"FAILED: {pack.name} does not have: {s}")
if len(said) < 7:
    bad += 1
    print(f"FAILED: only {len(said)} sentences for all the refusals")
if bad:
    raise SystemExit(1)
print(f"near_words: PASS ({len(said)} sentences)")
