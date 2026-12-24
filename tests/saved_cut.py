"""A saved character, a saved outfit and Copy clothes put on the cut made for the body that wears them (saved_cut).

The game has many masks, glasses and pieces of jewellery twice, once for each body. Since 0.42.5 a click takes the right one, but a
look saved in an older version kept the other: the women's Surgical Mask hung under Jason's chin until it was clicked again. The
production loaders run here on the wardrobe rig of tests/garment.py, with every accessory that has two cuts, and what they put on is
compared with what a click on the same piece puts on.
Run python3 tests/saved_cut.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

rig = Path(__file__).resolve().with_name('saved_outfits.py')
text = rig.read_text()
scope = {'__file__': str(rig), '__name__': 'outfit_rig'}
exec(compile(text[:text.index('\n// Any outfit saved while')] + '\n"""\n', str(rig), 'exec'), scope)
code, section, src = scope['code'], scope['section'], scope['src']
if 'saved_cut=' not in code:  # 0.42.5 has no such switch
    code = code.replace('pages_beside=false;}g_cfg;', 'pages_beside=false,saved_cut=true;}g_cfg;', 1)

creator = (src / 'creator.inc').read_text()
bodies = (src / 'body_presets.inc').read_text()
later = 'void cc_slot_cuts()' in creator


def part(file, start, end):
    a = file.index(start)
    return file[a:file.index(end, a)]


load = part(creator, 'void cc_slot_load(int n)\n{', '\n}\n')
load = load[load.index('    cc_apply_profile(document, &look);'):load.index('    if (auto* controls = f5_controls(')]
person = part(creator, '    WearSet w = (own_sex && s.sex && own_sex != s.sex) ? alt : own;', '    s.wear = std::move(w);')

code += r'''
// ---- what a saved character brings: its lines, and the body chosen with it
struct Doc { std::vector<std::string> lines; };
WearSet g_test_alt;
#define g_wear_alt g_test_alt
void cc_apply_profile(const Doc& d, std::string*)
{
    g_wear={};g_wear_alt={};
    for(const auto& l:d.lines)if(!wd_read_line(l.c_str(),g_wear) && l[0]=='x')wd_read_line(l.c_str()+1,g_wear_alt);
}
constexpr uint64_t A_WOMAN=0x101, A_MAN=0x102;
int test_sex_of(uint64_t m){return m==A_WOMAN?1:m==A_MAN?2:0;}
bool test_align=true;
namespace test_body {
constexpr uint64_t luciaBody=0x201, jasonBody=0x202, original=0x203;
constexpr int storySex(uint64_t key){return key==luciaBody?1:key==jasonBody?2:0;}
struct Choice { uint32_t who=0; uint64_t look=0, head=0, body=0; } saved;
struct { bool body_align=true, body_meshes=true; } g_cfg;
int wd_sex_of_model(uint64_t m){return test_sex_of(m);}
''' + part(bodies, 'bool cross_of(uint64_t m)\n{', '// bodysteal: the body the character shows is') + r'''
}
#define body_preset test_body
''' + (part(creator, 'void cc_slot_cuts()\n{', '\n}\n') + '\n}\n' if later else '') + r'''
void character(const Doc& document)
{
    std::string look;
''' + load + r'''
}
WearSet on_a_person(const WearSet& own,const WearSet& alt,int own_sex,int theirs)
{
    struct { int sex; WearSet wear; } s{theirs,{}};
''' + person + r'''
    return w;
}
#undef body_preset
#undef g_wear_alt
constexpr uint32_t HIS=0xA5897208u, HERS=0x4746AC23u;  // Surgical Mask - Light Blue
int at(uint32_t h){const auto* p=wd_find(h);assert(p);return int(p-wd::PIECES);}
std::string words(const std::vector<Item>& v){std::string s;char b[16];for(auto i:v){snprintf(b,sizeof b,"%08x ",i.h);s+=b;}return s;}
std::vector<Item> of(const WearSet& w,int k){return w.has(k)?w.kinds.at(k):std::vector<Item>{};}
void lead(bool jason){g_cc_who=g_who_played=jason?PERSCHAR_JASON:PERSCHAR_LUCIA;sex=jason?2:1;}
// what a click on this piece puts on this body
Item clicked(Item i)
{
    fresh();
    wd_press(A_WD_PIECE,at(i.h),-1);
    const auto v=of(g_wear,wd_find(i.h)->cat);
    return v.size()==1?v.front():Item{};
}
int main(int argc,char** argv){
    (void)argc;
    TemporaryFolder folder(argv[1]);
    const bool on=argc<3;  // "off": saved_cut=0
    g_cfg.saved_cut=on;
    struct Pair { Item mine, other; int k; };  // this body's own cut, and the other body's of the same piece
    for(bool jason:{true,false}){
        lead(jason);
        const int body=sex;
        std::vector<Pair> pairs;
        for(const auto& p:wd::PIECES){
            const int i=int(&p-wd::PIECES);
            if(!wd_fitted(p.cat) || !su_outfit_kind(p.cat) || p.sex!=body)continue;  // (in the table 1 is men and 2 women: the other body's pieces)
            if(const int own=wd_own_cut(i,body);own!=i)pairs.push_back({wd_arg_item(own),wd_arg_item(i),p.cat});
        }
        CHECK(pairs.size()>50,"%zu accessories with two cuts for body %d",pairs.size(),body);
        CHECK(std::any_of(pairs.begin(),pairs.end(),[&](const Pair& p){return p.mine.h==(jason?HIS:HERS) && p.other.h==(jason?HERS:HIS);}),"the Surgical Mask is one of them");
        for(const auto& p:pairs){
            const Item want=on?p.mine:p.other;
            // a click, as the yardstick
            if(on)CHECK(clicked(p.other)==p.mine,"a click on %08x puts on this body's %08x",p.other.h,p.mine.h);
            // 1. a saved character: its own set and the other sex's
            fresh();
            character({{row(p.k,{p.other}),"x"+row(p.k,{p.mine}),"x"+row(1,{})}});
            CHECK(of(g_wear,p.k)==std::vector<Item>{want},"a saved character on body %d keeps %s, not %08x",body,words(of(g_wear,p.k)).c_str(),p.mine.h);
            CHECK(of(g_test_alt,p.k)==std::vector<Item>{on?p.other:p.mine},"its set for the other sex holds %s",words(of(g_test_alt,p.k)).c_str());
            CHECK(g_test_alt.has(1) && of(g_test_alt,1).empty(),"a None stays a None");
        }
        // the files are slower: one pair of each kind
        std::map<int,Pair> some;
        for(const auto& p:pairs)some.emplace(p.k,p);
        some.insert_or_assign(19,Pair{wd_arg_item(at(jason?HIS:HERS)),wd_arg_item(at(jason?HERS:HIS)),19});
        for(const auto& [k,p]:some){
            const Item want=on?p.mine:p.other;
            // 2. a saved outfit; its file stays as it is
            fresh();
            const int n=put("modmee outfit\nsex "+std::to_string(body)+"\nname Test\n"+row(k,{p.other}));
            const auto bytes=file(n);
            load(n);
            CHECK(of(g_wear,k)==std::vector<Item>{want},"a saved outfit on body %d puts on %s, not %08x",body,words(of(g_wear,k)).c_str(),p.mine.h);
            CHECK(file(n)==bytes,"loading does not write the outfit");
            // cut in half: refused, and nothing changes
            std::ofstream(su_outfit_file(n),std::ios::binary)<<bytes.substr(0,bytes.size()-5);
            const auto before=g_wear.kinds;
            g_cc_note.clear();su_outfit_load(n);
            CHECK(g_wear.kinds==before && g_cc_note.find("unreadable")!=std::string::npos,"half a file: %s",g_cc_note.c_str());
            std::filesystem::remove(su_outfit_file(n));
            // 3. Copy clothes from a person who wears the other cut
            for(bool v2:{false,true}){
                fresh();g_copy_v2=v2;g_ol_clothing=true;
                const std::vector<Item> theirs{p.other};
                lc_put(0x1234,"Alicia",&theirs);
                CHECK(of(g_wear,k)==std::vector<Item>{want},"Copy clothes on body %d puts on %s, not %08x",body,words(of(g_wear,k)).c_str(),p.mine.h);
            }
            g_copy_v2=false;g_ol_clothing=false;
            // 4. a saved character put on a person of the world: on this body, and on one of the other sex
            WearSet own,alt;own.kinds[k]={p.other};alt.kinds[k]={p.mine};
            CHECK(of(on_a_person(own,alt,body,body),k)==std::vector<Item>{want},"a saved character on a person of the same sex");
            CHECK(of(on_a_person(own,alt,body,3-body),k)==std::vector<Item>{on?p.other:p.mine},"a saved character on a person of the other sex");
        }
        // Clothes: Copy takes the cut a click takes. A saved look keeps them (a click always took the right cut).
        unsigned shirts=0,alone=0;
        for(const auto& p:wd::PIECES){
            const int i=int(&p-wd::PIECES);
            if(!wd_garment(p.cat) || !su_outfit_kind(p.cat) || p.sex!=body)continue;
            const int own=wd_garment_arg(i,body);
            const Item other=wd_arg_item(i),want=on && own>=0?wd_arg_item(own):other;
            if(own==i ? ++alone>40 : ++shirts>200)continue;
            fresh();g_ol_clothing=true;
            const std::vector<Item> theirs{other};
            lc_put(0x1234,"Alicia",&theirs);
            CHECK(of(g_wear,p.cat)==std::vector<Item>{want},"Copy clothes on body %d puts on %s, not %08x",body,words(of(g_wear,p.cat)).c_str(),want.h);
            g_ol_clothing=false;
            fresh();
            character({{row(p.cat,{other})}});
            CHECK(of(g_wear,p.cat)==std::vector<Item>{other},"a saved garment stays");
        }
        CHECK(shirts>50 && alone>0,"%u garments with a cut of their own, %u without",shirts,alone);
        // Both cuts of one ring in a row (clicked in an older version): one is left, and the others keep their places.
        for(const auto& p:pairs)if(p.k==24 || p.k==23){
            Item third{};
            for(const auto& q:wd::PIECES)if(q.cat==p.k && wd_fits(q,body) && q.h!=p.mine.h && wd_own_cut(int(&q-wd::PIECES),body)==int(&q-wd::PIECES)){third=wd_arg_item(int(&q-wd::PIECES));break;}
            fresh();character({{row(p.k,{p.other,third,p.mine})}});
            CHECK(of(g_wear,p.k)==(on?std::vector<Item>{third,p.mine}:std::vector<Item>{p.other,third,p.mine}),"both cuts in one row: %s",words(of(g_wear,p.k)).c_str());
            break;
        }
        // The body chosen on the Body page decides, as for a click: a body of the other sex, a story body, one of the same sex.
        const Item mine=wd_arg_item(at(jason?HIS:HERS)),other=wd_arg_item(at(jason?HERS:HIS));
        const auto chosen=[&](uint64_t m,uint32_t who,bool align,Item have,Item want){
            fresh();test_body::saved={who,0,0,m};test_body::g_cfg.body_align=align;
            character({{row(19,{have})}});
            if(!on)want=have;
            CHECK(of(g_wear,19)==std::vector<Item>{want},"chosen body %llx, body_align %d: %s, not %08x",(unsigned long long)m,int(align),words(of(g_wear,19)).c_str(),want.h);
            test_body::saved={};test_body::g_cfg.body_align=true;
        };
        const uint32_t me=g_cc_who, not_me=jason?PERSCHAR_LUCIA:PERSCHAR_JASON;
        for(uint64_t m:{jason?A_WOMAN:A_MAN,jason?test_body::luciaBody:test_body::jasonBody}){
            chosen(m,me,true,mine,other);
            chosen(m,me,true,other,other);
            chosen(m,me,false,other,mine);    // body_align=0: the character's own body counts
            chosen(m,not_me,true,other,mine); // chosen for the other character
        }
        for(uint64_t m:{jason?A_MAN:A_WOMAN,jason?test_body::jasonBody:test_body::luciaBody,test_body::original,uint64_t(0x999)})chosen(m,me,true,other,mine);
        // own_cut=0: every piece as it was clicked, also from a file
        g_wd_own_cut=false;
        fresh();character({{row(19,{other})}});
        CHECK(of(g_wear,19)==std::vector<Item>{other},"own_cut=0: the piece as it was saved");
        g_wd_own_cut=true;
    }
    printf("%s: %u checks, %u wrong\n",on?"saved_cut=1":"saved_cut=0",checked,wrong);
    return wrong?1:0;
}
'''
with TemporaryDirectory() as folder:
    cpp, program = Path(folder) / 'cut.cpp', Path(folder) / 'cut'
    code = code.replace('TemporaryFolder folder(argv[1]);', 'g_dir=argv[1];')
    cpp.write_text(code)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-w', '-I', str(src), '-I', str(src.parents[1] / 'tests'), str(cpp), '-o', str(program)], check=True)
    failed = 0
    for args in ([], ['off']) if later else ([],):
        out = subprocess.run([str(program), folder, *args], capture_output=True, text=True, timeout=300)
        print(out.stdout[-3000:] + out.stderr[-1500:], end='')
        failed |= out.returncode
if failed:
    sys.exit(1)
print('PASS saved_cut: saved characters, saved outfits and Copy clothes use the cut a click takes')
