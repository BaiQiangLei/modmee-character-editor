"""Find (Ctrl+K) knows underwear, lingerie, panties, briefs, boxers, nightwear, sleepwear, pajamas, pyjamas, swimwear and T-shirts.

The clothes were there, under "Bras", "Bodysuits", "Bikini", "Tops" and "Shorts", but none of these words led to them, so a
player asked whether Modmee has any. "T-shirt" led to Shirts and Sweatshirts, and nearly all of the game's stand under Tops. The list of places is built here by the source's own finder (finder.inc), over the real
catalogue of clothes and the real language packs. Run python3 tests/find_words.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "source/src"
WORDS = "underwear lingerie panties briefs boxers nightwear sleepwear pajamas pyjamas swimwear".split()


def cut(name, start, end):
    text = (src / name).read_text()
    a = text.index(start)
    return text[a:text.index(end, a)]


finder = (src / "finder.inc").read_text()
new = "const char* wear_words(int kind,int sex){" in finder
code = r"""
#include "core/find_value.hpp"
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <unordered_map>
#include "wardrobe.inc"
using namespace finder;
""" + cut("wear.inc", "struct WdPage {", 'static_assert(std::size(WD_SHORT)') + cut(
    "wear_ui.inc", "const char* const WD_ONE[]", "static_assert(std::size(WD_ONE)") + r"""
// ---- what the finder asks the editor for
enum{P_FACE=1,P_BODY,P_EXTRA,P_SETTINGS,P_SAVED,P_OUTFITS,P_PEOPLE,P_WD=-1};
enum{A_SETTING=1,A_FS,A_CF,A_PAIR,A_CTL,A_SIZE,A_SKIN,A_WARMTH,A_WET,A_FINISH_OPEN,A_FAT,A_MUSCLE,A_LOCAL_REPORT,A_SLOT_NEW,A_SLOT,A_NPC,A_PERSON,A_SLEEP_IN};
struct UiLanguage{std::unordered_map<std::string,std::string> labels;
    const std::string& display(const std::string& s)const{auto it=labels.find(s);return it==labels.end()?s:it->second;}
    void load(const char* file){labels.clear();if(!file)return;std::ifstream f(file);std::string l;while(std::getline(f,l)){auto t=l.find('\t');if(!l.empty()&&l[0]!='#'&&t!=std::string::npos)labels[l.substr(0,t)]=l.substr(t+1);}}
}g_ui_language;
struct CcRow{std::string text;};
struct CcView{std::vector<std::string> tabs;std::vector<CcRow> rows;};
std::vector<int> cc_pages(){return {P_FACE,P_BODY,P_EXTRA,P_WD,P_WD-1,P_WD-2,P_WD-3,P_WD-4,P_OUTFITS,P_SAVED,P_PEOPLE,P_SETTINGS};}
struct Setting{const char *label,*head;};
std::vector<Setting> su_settings(){return {{"Stop time while editing","Menu"},{"Night light","Menu"}};}
constexpr int FS_N=1,CF_N=1;struct{const char *label,*sect;}FS_CTLS[]={{"Nose bridge","Nose"}},CF_CTLS[]={{"Tops: chest",""}};
struct{bool on=false;}g_pe;struct{bool cross=false;}g_subj;
struct Ctl{int id;std::string group;};std::vector<Ctl> g_cc_ctls={{1,"Face"}};std::vector<std::string> g_cc_groups={"Face"};
struct Pair{int l,m;const char* label;}CC_PAIRS[1]={};const Pair* cc_pair_of(int){return nullptr;}
bool cc_hidden(const Ctl&){return false;}bool cg_has(int){return false;}std::string cc_slider_name(const Ctl&){return "Jaw";}
namespace variants{std::string hex(int){return "00000001";}}
namespace shape_library{bool regular(){return true;}}
int cc_macro_n(int){return 1;}
namespace regional_ui{constexpr int adjust=900;template<class F> void members(int,F f){f(0,0,0);}}
struct Slot{int n;std::string custom,label;};std::vector<Slot> g_cc_slots={{1,"","Full look"}};
int body=1;int wd_ui_sex(){return body;}
bool in_reach(int k,int sex){return std::any_of(std::begin(wd::PIECES),std::end(wd::PIECES),[&](const wd::Piece& p){return p.cat==k&&(!p.sex||p.sex==(sex==1?2:1));});}
std::vector<int> wd_page_kinds(int page,int sex){std::vector<int> out;for(int k:WD_PAGES[page].kinds)if(in_reach(k,sex))out.push_back(k);return out;}
std::vector<uint32_t> g_hashes={7};const std::vector<uint32_t>& cc_people_hashes(){return g_hashes;}
std::vector<std::pair<std::string,std::string>> g_people={{"key","A Person"}};
bool not_offered(uint32_t){return false;}bool model_child(uint32_t){return false;}bool cc_people_edit(){return false;}
constexpr uint32_t PERSCHAR_LUCIA=0xd058819f,PERSCHAR_JASON=0x072b3ff4;uint32_t g_cc_who=PERSCHAR_LUCIA;
bool row_there=true;namespace sleep_in{bool here(){return row_there;}}
""" + (cut("finder.inc", "const char* wear_words(int kind,int sex){", "std::vector<Destination> destinations(") if new else "const char* wear_words(int,int){return \"\";}\n") + cut(
    "finder.inc", "std::vector<Destination> destinations(", "void draw(CcView& v){") + r"""
int failed=0,passed=0;
void check(bool ok,const std::string& what){if(ok){++passed;return;}if(++failed<=12)printf("FAIL %s\n",what.c_str());}
std::string show(const std::vector<Destination>& all,const std::vector<int>& hits){std::string s;for(int i:hits)s+=(s.empty()?"":", ")+all[i].label;return s;}
int main(int argc,char** argv){
    // word -> the kinds it leads to: Lucia, Jason; and whether the row "... sleeps in" comes first
    const struct{const char* word;std::set<int> her,his;bool bed;}WANT[]={
        {"underwear",{6,7,13},{13},false},{"lingerie",{6,7,13},{13},false},{"panties",{13},{13},false},{"briefs",{13},{13},false},
        {"boxers",{11,13},{11,13},false},{"nightwear",{0,8,11},{0,11},true},{"sleepwear",{0,8,11},{0,11},true},
        {"pajamas",{0,11},{0,11},true},{"pyjamas",{0,11},{0,11},true},{"swimwear",{6,7,11,13},{11,13},false}};
    for(int pack=0;pack<argc;++pack)for(int sex:{1,2})for(bool row:{true,false}){
        g_ui_language.load(pack?argv[pack]:nullptr);
        body=sex;g_cc_who=sex==1?PERSCHAR_LUCIA:PERSCHAR_JASON;row_there=row;
        const std::string at=std::string(pack==0?"English":pack==1?"Korean":"Chinese")+(sex==1?", Lucia, ":", Jason, ");
        CcView v;v.tabs={"1 Face","2 Body","3 Fit","4 Hair and beard","5 Makeup and nails","6 Tattoos","7 Clothes","8 Jewellery and accessories","9 Outfits","10 Saved characters","11 People","12 Settings"};
        const auto all=destinations(v);
        const auto find=[&](const std::string& word,const std::set<int>& kinds,bool bed,const std::string& how){
            const auto hits=rank(all,word);std::set<int> got;int beds=0;
            for(int i:hits){if(all[i].kind>=0&&all[i].page==P_WD-3)got.insert(all[i].kind);else if(all[i].action==A_SLEEP_IN)++beds;}
            check(got==kinds,at+how+word+" leads to the pages that have it, not to: "+(hits.empty()?"nothing":show(all,hits)));
            check(beds==(bed&&row)&&got.size()+size_t(beds)==hits.size(),at+how+word+": nothing else is found: "+show(all,hits));
            if(bed&&row&&!hits.empty())check(all[hits[0]].action==A_SLEEP_IN&&all[hits[0]].page==P_OUTFITS&&all[hits[0]].arg==0&&
                all[hits[0]].label==(sex==1?"Lucia sleeps in":"Jason sleeps in"),at+how+word+": what they sleep in comes first: "+show(all,hits));
        };
        for(const auto& w:WANT)find(w.word,sex==1?w.her:w.his,w.bed,"");
        // Shirts and Sweatshirts have the letters of "T-shirt" in their names: Tops, where they are, comes first
        for(const char* word:{"t-shirt","T-Shirts","t shirt","tshirt","tshirts","tee","tees"}){
            const auto hits=rank(all,word);
            check(!hits.empty()&&all[hits[0]].kind==0&&all[hits[0]].page==P_WD-3,at+word+": Tops comes first: "+show(all,hits));
            if(word[1]=='e')check(hits.size()==1,at+word+": nothing else is found: "+show(all,hits));
        }
        find("Under",sex==1?std::set<int>{6,7,13}:std::set<int>{13},false,"half a word: ");
        // the words of the packs: each leads at least to every place whose line has it
        for(int k=0;k<int(std::size(WD_SHORT));++k){
            const std::string words=wear_words(k,sex);
            if(words.empty()||!pack||!in_reach(k,sex))continue;
            const std::string& line=g_ui_language.display(words);
            check(line!=words,at+"the pack has the words of "+WD_SHORT[k]);
            for(size_t n=0;n<line.size();){size_t e=line.find(' ',n);if(e==std::string::npos)e=line.size();const auto word=line.substr(n,e-n);n=e+1;
                const auto hits=rank(all,word);
                check(std::any_of(hits.begin(),hits.end(),[&](int i){return all[i].kind==k&&all[i].page==P_WD-3;}),at+word+" leads to "+WD_SHORT[k]);}
        }
        // every other place is found by the words it always had, and nothing of the new words is shown
        for(const auto& d:all){
            const std::string words=d.kind>=0?wear_words(d.kind,sex):"";
            const auto& l=g_ui_language;
            const std::string old=normalize(d.label+" "+l.display(d.label)+" "+d.context+" "+l.display(d.context)+" "+d.key);
            check(d.action==A_SLEEP_IN||(words.empty()?d.terms==old:d.terms.starts_with(old)),at+d.label+": found by its own words as before");
            for(const char* w:{"underwear","nightwear","swimwear","boxers","tees"})check((d.label+d.context+d.key).find(w)==std::string::npos,at+d.label+": the word is searched, not shown");
        }
        std::string clothes;for(int i:rank(all,"bras"))clothes+=all[i].label;check(clothes=="Bras",at+"Bras as before: "+clothes);
        clothes.clear();for(int i:rank(all,"hats"))clothes+=all[i].label;check(clothes.rfind("Hats",0)==0,at+"Hats as before: "+clothes);
    }
    if(failed){printf("FAIL %d of %d checks\n",failed,failed+passed);return 1;}
    printf("PASS %d checks: underwear, nightwear, swimwear and T-shirts are found, in three languages\n",passed);
}
"""


def catalogue():
    """The kinds the words lead to have such a piece for that body: said by the names in the catalogue itself."""
    text = (src / "wardrobe.inc").read_text()
    a = text.index("STR[4112]")
    names = re.findall(r'"((?:[^"\\]|\\.)*)"', text[text.index("{", a):text.index("};", a)])
    pieces = re.findall(r"\{0x[0-9A-F]{8}U, (\d+), (\d+), \d+, (\d)", text[text.index("PIECES["):])
    assert len(names) == 4112 and len(pieces) == 6311, (len(names), len(pieces))
    has = lambda kind, sex, name: any(int(c) == kind and int(s) in (0, sex) and re.search(name, names[int(n)]) for c, n, s in pieces)
    woman, man = 2, 1
    for kind, sex, name in ((6, woman, r"Bra$"), (6, woman, "Bikini Top"), (7, woman, "Swimsuit"), (13, woman, "Bikini Bottoms"), (13, man, "Briefs"),
                            (0, woman, "Pajama"), (11, woman, "Pajama Shorts"), (11, woman, "Lounge Shorts"), (11, man, "Lounge Shorts"), (11, man, "Swim Shorts"),
                            (8, woman, "Slip Dress"), (0, woman, "T-Shirt"), (0, man, "T-Shirt")):
        assert has(kind, sex, name), (kind, sex, name)
    shirts = [int(c) for c, n, _ in pieces if "T-Shirt" in names[int(n)]]
    assert shirts.count(0) > .95*len(shirts) > 400, "T-shirts are under Tops"
    # and the search opens the row by the very name, action and number it has on the Outfits page
    if new:
        row = cut("sleep_in.inc", "void row(CcView& v)", "\n}")
        assert '"Jason sleeps in" : "Lucia sleeps in", A_SLEEP_IN, 0,' in row, row


if __name__ == "__main__":
    catalogue()
    with TemporaryDirectory() as d:
        exe = Path(d) / "find_words"
        subprocess.run(["clang++", "-std=c++20", "-O0", "-I", str(src), "-x", "c++", "-", "-o", str(exe)], input=code.encode(), check=True)
        subprocess.run([str(exe)] + [str(ROOT / "plugins" / ("modmee_language." + p + ".tsv")) for p in ("ko-KR", "zh-CN")], check=True)
