"""look_head_kept (0.42.7): a whole look keeps the person's head when a piece is picked over it in F5, also a head that is on no list.

Alicia's look on Lucia, with the pieces the game reported for it: her head and eyes are not on the list of heads, the game's own places
are not read for them, and her teeth and skin are Lucia's. Up to 0.42.6 that list read as "one of Lucia's with no head", Lucia's head and
eyes went in behind Alicia's, and the game keeps the later one: a necklace picked in F5 cost the head, then the whole look.
The real wd_merge, wd_satisfied and wd_head_guard are compiled here: 50 cases, half of them with the switch at 0 (as 0.42.6). Over the
code of 0.42.6 itself 12 of the first 25 are wrong.  python3 tests/look_head_kept.py [tree]
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / 'source/src'
f = root / 'tests/garment.py'
ns = {'__file__': str(f)}
exec(f.read_text(encoding='utf-8').split('\ncode+=r"""')[0], ns)
section = ns['section']
code = ns['code'].split('int wardrobe_test()')[0]
code = code.replace('namespace zt { constexpr uint32_t CHILD_ITEMS[]={0xffffffffu}; }', '#include "zrox_tables.hpp"')
code = code.replace('std::vector<Item> wd_head_guard(const std::vector<Item>& c){return c;}', '')
switch = 'look_head_kept' in (src / 'wear_ui.inc').read_text(encoding='utf-8')
if not switch:  # a tree without the switch: every case that needs it fails, as in the game
    print('this tree has no look_head_kept')
code += r'''
using Row=std::vector<Item>;
constexpr uint32_t PERSCHAR_LUCIA=0xd058819f, PERSCHAR_JASON=0x072b3ff4;
template<size_t N>bool in(const uint32_t (&a)[N],uint32_t h){return std::binary_search(a,a+N,h);}
bool is_wearable(uint32_t h){return in(zt::WARDROBE,h)||in(zt::CLOTHING,h);}
uint32_t g_cc_who=0;
std::map<uint32_t,uint32_t> slots;  // the places the game's own files gave
uint32_t wd_slot(uint32_t h){auto it=slots.find(h);return it==slots.end()?0:it->second;}
#include "story_body.inc"
int choice=-1,head_choice=-1;
int cc_look_now(){return choice;}
int cc_head_now(){return head_choice;}
struct {bool enabled=false,look_head=true,look_head_kept=true;}g_cfg;
struct OlState{enum {Off,Find,Hold,Apply,On} st=Off;Row items;}g_ol;
Row g_src_items;
''' + section('wear_ui.inc', 'template<size_t N> void wd_add_story_head', '// a piece in the places of the face worn now') + r'''
using namespace story_body;
constexpr uint32_t PLAIN=0x44e21c90, LUCIA_HEAD=0x144e6ee3, LUCIA_EYES=0x9b098d4e, JASON_HEAD=0x1ffa54dc, JASON_EYES=0x90355d25;
constexpr uint32_t ALICIA_HEAD=0xc30eabcc, ALICIA_EYES=0x704da2b2, CHAIN=0xf6d0a7fd, NECKLACE=0xabcd9999;
// what the game had on Lucia with Alicia's look, 24 December 2026
constexpr uint32_t ALICIA[]={0xc514d9f1,0x704da2b2,0x9a20772d,0xadb206b7,0xc30eabcc,0x6675a3a8,0x06bed6f8,0x4511408f,0x2c95832e,0xb233fc57,
    0xd51fa5d8,0xc4f0ce7b,0x7418e26e,0x6538931a,0x53392913,0xc8d0a147,0x441fa8d1,0x25931df4,0x72c83830,0x31726cd6,0x55bc168d,0x3845e72b,
    0x0246007a,0xc16b785b,0x9187134f,0x01f83d44,0x535c3858,0x4a8df156,0x1045854b,0xb54e447f,0xf110f5a7,0x521363e7,0x0edb44c1,0xa0e60af2,
    0x8a752f88,0xa822a955,0xda9a45cf,0x9d054f0c,0x8797fe45,0xee3464f3,0x88d358fe,0xea01734b,0x359d86fa,0xf6d0a7fd,0xc13281a0,0xd292a2e0,
    0x1058a252};
int cases=0,wrong=0;
void want(bool ok,const char* what){++cases;if(!ok){++wrong;printf("  WRONG: %s\n",what);}}
Row row(const uint32_t* a,size_t n){Row r;for(size_t i=0;i<n;++i)r.push_back({a[i],PLAIN});return r;}
template<size_t N> Row own_row(const Part (&parts)[N]){Row r;for(const auto& p:parts)r.push_back({p.h,p.variant});return r;}
Row bare_of_head(Row r){std::erase_if(r,[](Item x){return place(x.h)==story_body::head||place(x.h)==face;});return r;}
WearSet necklace(){WearSet s;s.kinds[0]={{NECKLACE,PLAIN}};return s;}
// what the game shows of a list: the last piece in a place wins (the places the mod brings, as the game knows them)
uint32_t shown(const Row& r,uint32_t at){uint32_t h=0;for(const auto& i:r)if(model_slot(i.h)==at)h=i.h;return h;}
void start(uint32_t who){slots.clear();g_cc_who=who;choice=head_choice=-1;g_cfg.enabled=false;g_ol={};g_src_items.clear();}
int main(){
    const Row alicia=row(ALICIA,std::size(ALICIA));
    for(bool kept:{true,false}){
        g_cfg.look_head_kept=kept;
        // (1) her look on Lucia, nothing picked: nothing is to be done, nobody asks for another list
        for(bool copy_only:{false,true}){  // the choice in F5, or only the body that wears it (after F5)
            start(PERSCHAR_LUCIA);
            g_cfg.enabled=true;g_src_items=alicia;choice=copy_only?-1:7;
            want(wd_satisfied(alicia,{},false)==kept,kept?"Alicia's look counts as not finished: Lucia's head is to go in":"0: as 0.42.6, her head went in");
            // (2) a necklace over it
            const auto got=wd_merge(alicia,necklace(),false);
            want(contains(got,NECKLACE),"the necklace is not in the list");
            want((shown(got,story_body::head)==ALICIA_HEAD)==kept,kept?"the necklace takes Alicia's head away":"0: as 0.42.6, Lucia's head is shown");
            want(shown(got,face)==(kept?ALICIA_EYES:LUCIA_EYES),"the eyes are the wrong ones");
            want(contains(got,LUCIA_HEAD)!=kept&&contains(got,LUCIA_EYES)!=kept,"Lucia's own head or eyes in the list");
            want(got.size()==alicia.size()+(kept?1:3),"the list has the wrong length");
            // and once it is on, the list stays as it is
            want(!kept||wd_satisfied(got,necklace(),false),"with the necklace on, the look counts as not finished");
        }
        // (3) only her head on Lucia's body (Copy: Head)
        start(PERSCHAR_LUCIA);
        auto mixed=bare_of_head(own_row(lucia));
        mixed.push_back({ALICIA_HEAD,PLAIN});mixed.push_back({ALICIA_EYES,PLAIN});
        g_cfg.enabled=true;head_choice=3;g_src_items=mixed;
        want((shown(wd_merge(mixed,necklace(),false),story_body::head)==ALICIA_HEAD)==kept,kept?"Copy: Head loses the head":"0: as 0.42.6");
        // (4) the same head with no look and no copy on it is one that was left over: Lucia's own comes back, with 1 and with 0
        start(PERSCHAR_LUCIA);
        want(shown(wd_merge(mixed,necklace(),false),story_body::head)==LUCIA_HEAD,"a head left over stays on Lucia");
        want(!wd_satisfied(mixed,{},false),"a head left over counts as hers");
        // (5) no head at all under a look: the lead's own goes in, never a body without one
        start(PERSCHAR_LUCIA);
        auto none=alicia;std::erase_if(none,[](Item x){return x.h==ALICIA_HEAD;});
        g_cfg.enabled=true;choice=7;g_src_items=none;
        want(!wd_satisfied(none,{},false)&&contains(wd_merge(none,necklace(),false),LUCIA_HEAD),"a body with no head stays without one");
        // (6) once the game's own places are read, 1 and 0 are the same
        start(PERSCHAR_LUCIA);
        slots[ALICIA_HEAD]=story_body::head;slots[ALICIA_EYES]=face;
        g_cfg.enabled=true;choice=7;g_src_items=alicia;
        want(wd_satisfied(alicia,{},false)&&shown(wd_merge(alicia,necklace(),false),story_body::head)==ALICIA_HEAD,"with the places read the look is not left alone");
        // (7) the own bodies: left alone whole, and given their head back without one
        for(auto who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
            start(who);
            const Row whole=who==PERSCHAR_LUCIA?own_row(lucia):own_row(jason);
            want(wd_satisfied(whole,{},false),"an own body is not left alone");
            want(own(who,inspect(wd_merge(bare_of_head(whole),necklace(),false))),"the own head does not come back");
        }
        // (8) a man's look with Jason's teeth on Jason, his head on no list
        start(PERSCHAR_JASON);
        uint32_t his=0;
        for(const auto& p:ps::PIECES)if(p.slot==story_body::head&&!in(zt::HEADS,p.h)&&!in(zt::CHILD_ITEMS,p.h)&&p.h!=ALICIA_HEAD){his=p.h;break;}
        want(his!=0,"no second head that is on no list");
        Row man={{his,PLAIN},{0xf8185625,PLAIN},{0x6219b6a2,PLAIN},{0xd2d31d4a,PLAIN},{0x9bb292b4,PLAIN}};
        g_ol.st=OlState::On;g_ol.items=man;
        const auto got=wd_merge(man,necklace(),false);
        want((shown(got,story_body::head)==his)==kept&&contains(got,JASON_HEAD)!=kept,kept?"Jason's own head takes the look's away":"0: as 0.42.6");
    }
    printf("look_head_kept: %d cases, %d wrong\n",cases,wrong);
    return wrong?1:0;
}
'''
if not switch:
    code = code.replace('g_cfg.look_head_kept=kept;', 'g_cfg.look_head_kept=kept;if(!kept)break;')
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'test'
    subprocess.run(['clang++', '-std=c++20', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', src, '-x', 'c++', '-', '-o', exe],
                   input=code, text=True, cwd=d, check=True)
    sys.exit(subprocess.run([exe], cwd=d).returncode)
