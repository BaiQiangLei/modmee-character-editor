"""A saved person whose outfit the game does not give is loaded all the same (load_without_outfit).

NPC variants saves a person with their own pieces and the number of the outfit these were in. F5 asks for the copy in that
outfit first. Up to 0.42.7 the load ended when the game did not give it, with "Try again in free roam", which changes nothing:
the game's list names the outfit, but the game has no record of that name for this person (spawn_outfit.inc), or it answers
the call with a no. The saved pieces go on over any outfit, so the person is asked for once more without one.

A number that the list does not name at all was never a fault: start() (npc_variant_menu.inc) asks without an outfit then. That
stands here too, and it is green on 0.42.7.

The production code runs from the press on the saved person to the finished copy: the page, the step of F5's copy that asks and
the one that waits (creator.inc), the outfit's record, the check of the copy (npc_variants.inc). The game is the one of
npc_variants.py with a few outfits that it does not give. Whether the real game then makes such a person can only be seen there."""
from pathlib import Path
import subprocess, tempfile

root = Path(__file__).resolve().parents[1]
fixture = (root / "tests/npc_variants.py").read_text()
exec(fixture[:fixture.index("with tempfile.TemporaryDirectory() as d:")])
code = code[:code.index("int main(")]


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


own = src / "load_without_outfit.inc"  # not there in 0.42.8
code = once(code, "struct IdOut{};", "")
code = once(code, "enum Status {Off,On,Setup} st=Off;", "enum Status {Off,On,Setup,Ask,Wait} st=Off;SpawnTask task;uint64_t made_of()const{return model;}")
code = once(code, "struct CcDoll{", part(plugin, "struct alignas(16) IdOut {", "struct alignas(16) Zero16 {") + r"""
struct {bool outfit_by_name=true,load_without_outfit=true;} g_cfg;
// ---- the game's side of the call
enum Gives {Yes,NoRecord,OtherRecord,OtherName,Refuses,Silent};
std::map<uint32_t,Gives> gives;          // by outfit (0: no outfit named); the others: Yes
Gives given(uint32_t kit){auto it=gives.find(kit);return it==gives.end()?Yes:it->second;}
bool model_outfit_id(uint32_t,uint32_t kit,IdOut& id){
    id={};
    const auto g=given(kit);
    if(g==NoRecord)return false;
    id.v[0]=g==OtherName?5:kit;id.v[1]=0x5E7;id.v[2]=g==OtherRecord?0xFF0F0403:0xFF030404;
    return true;
}
#include "spawn_outfit.inc"
struct SpawnTask {uintptr_t prog=1;bool active=false;double started=0;uint32_t kit=0;};
std::vector<uint32_t> asked;             // the outfits copies were asked for in, one after another
std::string broken;                      // the call itself does not work
std::string spawn_ped(uint64_t model,vise::Vec3,float,SpawnTask& t,uint32_t kit=0){
    t={};
    if(kit){uint64_t cell[2];if(auto why=outfit_cells(model,kit,cell);!why.empty())return why;}
    if(!broken.empty())return broken;
    asked.push_back(kit);
    t={1,true,g_now,kit};
    return {};
}
void made(uint32_t kit);
int spawn_poll(SpawnTask& t,H& out,double timeout){
    if(!t.active)return -1;
    const auto g=given(t.kit);
    if(g==Silent && g_now-t.started<=timeout)return 0;
    t.active=false;
    if(g==Silent || g==Refuses)return -1;
    out={3};made(t.kit);
    return 1;
}
struct CcDoll{""")
code = once(code, '#include "npc_variant_menu.inc"\n', ('#include "load_without_outfit.inc"\n' if own.exists() else "") + '#include "npc_variant_menu.inc"\n')
code = once(code, "void logf(const char*,...){}", r"""std::string said;  // modmee.log
void logf(const char* f,...){char b[600];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);said+=b;said+="\n";}""")
code += r"""
namespace script_moves {bool may_ask(){return true;} std::string asked_from(){return {};}}
constexpr uint32_t PERSCHAR_JASON=1,PERSCHAR_LUCIA=2;
uint32_t g_cc_who=1;
int deleted=0;
void delete_ped(H){++deleted;}
void cc_orphan_add(H,uintptr_t,uint64_t,double,bool,uintptr_t){}
void cc_env_sync(H,uintptr_t,uint64_t){}
void step(CcDoll& d){                    // cc_doll_tick, from the ask to the finished copy
    const vise::Vec3 pos{1,2,3};
    if(d.st==CcDoll::Off){if(d.want && g_cc.open)d.st=CcDoll::Ask,d.at=g_now;return;}
    if(!d.want || !g_cc.open){d.st=CcDoll::Off;return;}
    if(d.st==CcDoll::Ask){
""" + part(editor, "        const uint64_t model = d.made_of();\n        const bool variant=", "    if (!in_owner_script(d.owner)) {  // it can only be touched") + r"""
    if(d.st==CcDoll::Setup){
""" + part(editor, "        if (d.model && g_npc.variant && d.model==g_npc.model) {\n            auto result=", "        if (d.model && g_npc.model == d.model && !g_npc.checked) {") + r"""
        d.st=CcDoll::On;
    }
}
uint32_t arrives=0;                      // the clothes the game's own pick comes in; 666: somebody the check refuses
void made(uint32_t kit){copy=sample(7);copy.kit=kit?kit:5;if(arrives)copy.outfit.push_back({arrives,1});}

int failed=0;
#define TELL(ok,...) do{++checks;if(!(ok)){++failed;printf("FAIL ");printf(__VA_ARGS__);puts("");}}while(0)
bool in(const std::string& all,const char* part){return all.find(part)!=std::string::npos;}
std::string page(){CcView v;rows(v);std::string s;for(auto& r:v.rows)s+=r.name+"\n";return s;}
void clear(){
    ui=Browser{};g_pe={};g_doll={};g_npc=CcNpc{};pool.clear();memory.clear();home.clear();owners.clear();gives.clear();asked.clear();
    said.clear();broken.clear();arrives=0;deleted=0;g_cc.page=P_PEOPLE;g_cc.open=true;g_cc_note.clear();streaming=.4;g_now+=100;
    g_cfg.outfit_by_name=g_cfg.load_without_outfit=true;
}
struct Run {bool ready=false;double took=0;std::string asks,note,page;};
Run load(const L& x,double close=1e9){
    Run r;
    TELL(start(x),"the page takes the person");
    const double from=g_now;
    while(g_now-from<120){
        g_now+=.05;
        if(g_now-from>close)g_cc.open=false;
        step(g_doll);
        if(g_doll.st==CcDoll::On){r.ready=true;break;}
        if(g_doll.st==CcDoll::Off && !g_doll.want)break;
        if(!g_cc.open && g_doll.st==CcDoll::Off)break;
    }
    r.took=g_now-from;
    for(auto k:asked)r.asks+=std::to_string(k)+" ";
    if(r.ready){
        g_pe.on=true;g_pe.session=17;g_pe.model=copy.model;
        attach();apply_controls();g_pe.base_ok=true;
        g_now+=2;tick();
        r.ready=ui.checked && ui.equipped;
        r.page=page();
    } else {tick();r.note=g_cc_note;}
    return r;
}
L person(uint32_t kit,unsigned v=3){L x=sample(v);x.kit=kit;return x;}
int main(){
    setvbuf(stdout,nullptr,_IONBF,0);
    kits={{5,false},{99,true},{101,false},{102,false}};list.n=kits.size();
    // 1. As it should be: asked for in the outfit of the file, once.
    clear();
    auto r=load(person(99));
    TELL(r.ready && r.asks=="99 " && copy.outfit==person(99).outfit,"an outfit the game gives: asked for by it, once (asked: %s, %s)",r.asks.c_str(),r.note.c_str());
    TELL(!in(r.page,"did not give"),"and the page says nothing about an outfit");
    // 2. The steps of the reviewers: a number the game's list does not name. 0.42.7 loads this person as well.
    clear();
    r=load(person(777));
    TELL(r.ready && r.asks=="0 " && copy.outfit==person(777).outfit && r.took<5,"an outfit the list does not name: loaded without one, at once (asked: %s, %.1f s, %s)",r.asks.c_str(),r.took,r.note.c_str());
    // 3. The list names it, the game has no record of that name for this person, or one of another kind or name; or it says no.
    const std::pair<Gives,const char*> ways[]={{NoRecord,"the list names the outfit, the game has no record of it"},{OtherRecord,"the record is not one of an outfit by its name"},
        {OtherName,"the record is the one of another outfit"},{Refuses,"the game refuses the copy in this outfit"}};
    for(auto [g,w]:ways){
        clear();
        gives[99]=g;
        const auto x=person(99);
        r=load(x);
        TELL(r.ready && copy.outfit==x.outfit,"%s: the person is loaded with the saved clothes (asked: %s, F5 says: %s)",w,r.asks.c_str(),r.note.c_str());
        TELL(r.asks==(g==Refuses?"99 0 ":"0 "),"%s: asked for once more, without an outfit (asked: %s)",w,r.asks.c_str());
        TELL(in(r.page,"The game did not give this outfit. They wear the clothes you saved."),"%s: the page says so",w);
        TELL(in(said,"without an outfit") && in(said,"load_without_outfit=1"),"%s: the log says so",w);
        L kept;
        TELL(r.ready && ui.target==x && L::decode(g_pe.variant,kept) && kept==x,"%s: what is kept of the person is what was saved, the outfit's number too",w);
        TELL(r.took<12,"%s: within %.1f s",w,r.took);
    }
    // 4. Clothes that come only with that outfit: it stays in memory although the copy was made without it.
    clear();
    gives[99]=Refuses;
    for(auto h:{3u,4u})home[h]={21,99};
    r=load(person(99));
    TELL(r.ready && copy.outfit==person(99).outfit && ui.find.tried==0,"the clothes are from the refused outfit: it is still held, no search (%zu tried, %s)",ui.find.tried,r.note.c_str());
    TELL(r.ready && g_pe.kit==99,"and it stays asked for while they wear them (%u)",g_pe.kit);
    // ... and one the game cannot be asked for: their clothes are looked for in the other outfits, as for any saved person.
    clear();
    gives[99]=NoRecord;
    for(auto h:{3u,4u})home[h]={21,102};
    r=load(person(99));
    TELL(r.ready && ui.target.kit==102,"the clothes are found with another outfit (%u, %s)",ui.target.kit,r.note.c_str());
    // 5. Once more, not again and again.
    clear();
    gives[99]=gives[0]=Refuses;
    r=load(person(99));
    TELL(!r.ready && r.asks=="99 0 ","the game refuses both: two times asked (%s)",r.asks.c_str());
    TELL(in(r.note,"The game refused the copy of this person."),"and F5 says so (%s)",r.note.c_str());
    clear();
    gives[99]=Silent;
    r=load(person(99));
    TELL(!r.ready && r.asks=="99 " && r.took>14,"no answer for 15 s: not asked again, the first copy can still come (%s, %.1f s)",r.asks.c_str(),r.took);
    clear();
    broken="spawn call failed";
    r=load(person(99));
    TELL(!r.ready && r.asks.empty() && in(r.note,"Try again in free roam."),"the call itself does not work: it is not the outfit, the old words (%s)",r.note.c_str());
    // 6. Somebody from the list of outfits has no clothes of their own: no other outfit in its place, and words that help.
    clear();
    gives[99]=NoRecord;
    {L x;x.model=21;x.kit=99;r=load(x);}
    TELL(!r.ready && r.asks.empty(),"an outfit chosen from the list: nobody in another one instead (asked: %s)",r.asks.c_str());
    TELL(r.note=="The game does not give this person that outfit. Choose another one.","and the words help (%s)",r.note.c_str());
    clear();
    gives[99]=Refuses;
    {L x;x.model=21;x.kit=99;r=load(x);}
    TELL(!r.ready && r.asks=="99 ","... also when the game refuses it (asked: %s)",r.asks.c_str());
    // 7. The check for adults reads the copy as ever.
    clear();
    gives[99]=NoRecord;arrives=666;
    r=load(person(99));
    TELL(!r.ready && in(r.note,"could not be checked as an adult") && deleted==1,"somebody the check refuses stays refused (%s)",r.note.c_str());
    {
        clear();
        auto x=person(99);x.outfit.push_back({666,1});
        TELL(!start(x),"and nobody is loaded whose saved clothes do not pass it");
    }
    // 8. F5 closed in between: nothing more is asked.
    clear();
    gives[99]=Refuses;streaming=5;
    r=load(person(99),2);
    TELL(!r.ready && r.asks.empty(),"F5 closed while the outfit loads: nobody is asked for (%s)",r.asks.c_str());
    // 9. The next person starts from the beginning.
    clear();
    gives[99]=Refuses;
    r=load(person(99));
    click(Back);g_pe={};g_doll={};tick();asked.clear();gives.clear();g_cc.page=P_PEOPLE;
    r=load(person(101,5));
    TELL(r.ready && r.asks=="101 " && !in(r.page,"did not give"),"the next saved person is asked for in their outfit again (asked: %s)",r.asks.c_str());
    // 10. load_without_outfit=0: as in 0.42.8.
    for(auto g:{NoRecord,Refuses}){
        clear();
        if(!own_there)break;
        g_cfg.load_without_outfit=false;gives[99]=g;
        r=load(person(99));
        TELL(!r.ready && r.asks==(g==Refuses?"99 ":"") && in(r.note,"Try again in free roam."),"with 0 it ends as before (asked: %s, %s)",r.asks.c_str(),r.note.c_str());
    }
    // 11. outfit_by_name=0, the call of 0.42.6: the game refuses everybody in an outfit. Saved people come all the same.
    clear();
    g_cfg.outfit_by_name=false;
    for(uint32_t k:{5u,99u,101u,102u})gives[k]=Refuses;
    r=load(person(99));
    TELL(r.ready && r.asks=="99 0 ","outfit_by_name=0: loaded without an outfit (asked: %s)",r.asks.c_str());
    TELL(pool.empty(),"nothing half built is left");
    printf("%d checks, %d failed\n",checks,failed);
    return failed!=0;
}
"""
code = "#include <cstdarg>\n" + code.replace("int main(){", f"constexpr bool own_there={'true' if own.exists() else 'false'};\nint main(){{", 1)
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / "load"
    (Path(d) / "load.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-macro-redefined", "-Wno-sign-compare",
                    "-I", str(src), str(Path(d) / "load.cpp"), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], cwd=d, check=True, timeout=60)
print("PASS a saved person whose outfit the game does not give is loaded without it, once more and no oftener")
