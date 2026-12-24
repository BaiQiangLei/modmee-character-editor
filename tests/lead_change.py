"""A piece chosen in F5, F5 closed and the other character played before the piece is on (0.42.6, change_keeps_pick)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

here=Path(__file__).resolve()
src=here.parents[1]/'source/src'
text={name:(src/name).read_text() for name in ('plugin.cpp','creator.inc','dressgate.inc','outfitlib.inc')}
def cut(file,start,stop):
    index=text[file].index(start)
    return text[file][index:text[file].index(stop,index)]+'\n'
def swap(old,new):
    global code
    assert code.count(old)==1,(code.count(old),old)
    code=code.replace(old,new)

# The keeper, the pieces and their stand-ins as tests/garment.py has them, up to its first case for the keeper.
harness=(here.parent/'garment.py').read_text().split('\nwith TemporaryDirectory() as d:')[0]
names={'__file__':str(here.parent/'garment.py'),'__name__':'harness'}
exec(compile(harness,'garment.py','exec'),names)
code=names['code'].split('// A failed capture between request and apply is not a new outfit.')[0]
swap('Handle real_player_ped(){return {};}','extern Handle playedBody;\nHandle real_player_ped(){return playedBody;}')
swap('saved_cut=true;}g_cfg;','saved_cut=true,change_keeps_pick=true;uint64_t head_model=0;}g_cfg;')
swap('struct {bool on=false,cross=false;uint32_t real_who=0;uintptr_t ptr=0;Handle h;}g_subj;',
     'struct Subj {bool on=false,cross=false;uint32_t real_who=0,who=0;uintptr_t ptr=0;Handle h;}g_subj;')
swap('Outfit playerList; Outfit capture(Handle h,bool* ok=nullptr){if(ok)*ok=true;',
     'bool readable=true;\nOutfit playerList; Outfit capture(Handle h,bool* ok=nullptr){if(ok)*ok=readable;if(!readable)return {};')
swap('enum class OlState{Off};','enum class OlState{Off,On};')
swap('bool game_style_due(uint32_t){return false;}','bool game_style_due(uint32_t);')
swap('std::string gt_diff(const Outfit&,const Outfit&){return "";}','')
swap('bool gt_active(uint32_t){return gate;}','bool gt_active(uint32_t who){return gate && g_gt_game.count(who);}')
index=code.index('bool game_layers(uint32_t who){\n')                # the real one, below
code=code[:index]+'bool game_layers(uint32_t who);'+code[code.index('\n}\n',index)+2:]
swap('bool g_wear_cross=false,gate=false,keep=false;','bool g_wear_cross=false,gate=false,keep=false;\nstd::string gt_diff(const Outfit&,const Outfit&){return " other";}')

kept='void owe_pick(uint32_t who)\n{' in text['dressgate.inc']  # the tree before the repair has neither
code+=r"""
// ---- the game's side: two leads, each with a body, clothes and a file
struct Lead { uint32_t who; uintptr_t actor; Outfit worn; WearSet file; } leads[2];
Lead& lead(uint32_t who){return leads[who==PERSCHAR_JASON];}
uint32_t script=PERSCHAR_LUCIA;                    // the one the game plays
uint32_t played_character(){return script;}
bool story_model(uint32_t,uintptr_t){return true;}
uint64_t sk_model_of(uintptr_t){return 1;}
uint32_t gt_who_of(uintptr_t p){for(auto& l:leads)if(l.actor==p)return l.who;return 0;}
bool g_load_had_screen=false,g_ol_kick_real=false;
uintptr_t g_shape_hold=0,g_frame_ped=0,g_other_frame_ped=0;
enum class Cap{None} g_cap=Cap::None;
Outfit g_cap_saved,g_pending_reset;
struct {struct {void reset(){}} delivery;} g_look_backend;
struct Shown {} g_played_look,g_preview_look;
int g_gt_cur=-1;
double g_next=0;
struct {void wait(uint32_t){}} g_story_open;
void choose_after_sleep(uint32_t){}
bool wd_hair_fitted(){return false;}
bool g_ol_picked_in_subj=false;
void body_of(uint32_t who){
    sex=who==PERSCHAR_JASON ? 2 : 1;
    actor=lead(who).actor;playedBody={who==PERSCHAR_JASON ? 2 : 1,2};
}
void cc_who_sync(){g_cc_who=g_who_played;g_wear=lead(g_who_played).file;++g_wd_gen;}
struct {
    unsigned kit=0,load=0;
    uintptr_t actor=0;
    bool clothes=false,tracked=false;
    std::map<int,Outfit> picks;
    bool same_appearance() const {return true;}
} g_cc_opening_outfit;
namespace body_preset {Outfit closing(Outfit v,bool){return v;}}
"""+cut('outfitlib.inc','constexpr int SU_OUTFIT_PAGES[]','\n')+cut('outfitlib.inc','bool su_outfit_kind(int k)\n{','\n}\n')+'}\n'
code+='bool g_gt_test=false;\n'+cut('dressgate.inc','bool game_layers(uint32_t who)\n{','void choose_after_sleep(')
code+=cut('creator.inc','void wd_close_player(const CcDoll& d)\n{','\n}\n')+'}\n'+cut('dressgate.inc','void commit_outfit(uint32_t who)\n{','void finish_outfit(')
code+=cut('dressgate.inc','std::vector<uint64_t> owed_pick_from()\n{' if kept else 'void reset_layers(uint32_t who)\n{','bool wheel_current(uint32_t who)\n{')
if kept:code+=cut('dressgate.inc','void reset_layers(uint32_t who)\n{','// The set and the look of the character worked on')
code+=cut('plugin.cpp','bool sync_story_actor()\n{','#ifndef MODMEE_CHARACTER')
code+='void observe()\n{\n'+cut('dressgate.inc',
    '    if (!g_subj.on && !g_cc.open && !g_bs_on && !g_pe.on && who_fresh() &&\n        (g_who_played==PERSCHAR_LUCIA',
    '    // Invalidate stale rows before a missed callback')+'}\n'
code+='void close_path(CcDoll& d,uint32_t real,bool relook=false,bool gone=false)\n{\n'+cut('creator.inc',
    '                if (!relook && !gone && g_subj.who == real && g_cc_who == real && g_wd_changed_in_subj &&',
    '                g_subj = Subj{};')+'                g_subj = Subj{};\n                g_subj.real_who = real;\n}\n'
code+=r"""
int failed=0;
void check(bool ok,const std::string& name,const char* what){
    if(!ok){++failed;printf("FAILED %s: %s\n",name.c_str(),what);}
}
Item piece(int kind,int n,int s){
    for(const auto& p:wd::PIECES)if(p.cat==kind && wd_fits(p,s) && wd_usable(p) && !p.style && !n--)
        return wd_arg_item(int(&p-wd::PIECES));
    assert(false);return {};
}
Outfit base_of(uint32_t who){return {{who,10},{2,20},{3,30},{4,40},{5,50},{6,60},{7,70},{8,80}};}
void frame(double dt=1./60){
    g_now+=dt;
    if(!g_subj.on && !g_bs_on)sync_story_actor();
    observe();
    wd_keep_tick();
}
void wait(double s){for(const double end=g_now+s;g_now<end;)frame();}
void play(uint32_t who){           // the game changes the character: another body, and what each wears stays on them
    lead(script).worn=worn;
    script=who;body_of(who);
    worn=lead(who).worn;
}
void fresh(){
    g_game_layers={};g_wd_exact={};g_wd_keep.drop();g_wd_keep_kick=0;g_ol_kick_real=false;
    g_ol={};g_ol.who=PERSCHAR_JASON;                 // his look is read: none is on
    g_cc_who=0;g_wear={};
    g_cfg.change_keeps_pick=true;readable=true;activity=g_game_cut=false;g_gt_on=gate=true;g_wear_cross=false;
    g_cc.open=false;g_subj={};g_gt_game.clear();g_cc_opening_outfit={};hairwear::enabled(11)=hairwear::enabled(12)=false;
    ++g_load_over_gen;
    for(auto who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
        lead(who)={who,uintptr_t(who*100),base_of(who),{}};
        g_gt_game[who]={g_now,base_of(who)};         // the game has dressed both of them before
    }
    script=PERSCHAR_LUCIA;body_of(script);worn=lead(script).worn;
    g_who_played=0;g_now=std::ceil(g_now)+40;
    wait(3);
    applies=0;
}
// F5 on the one played: `kind` gets `x`. Then F5 closes; her copy wears it already.
void choose(int kind,Item x){
    const auto who=script;
    CcDoll d;d.who=who;d.h.lo=456;
    g_cc.open=g_subj.on=true;g_subj.who=g_subj.real_who=who;g_subj.ptr=d.ptr;
    g_game_open_who=who;g_game_open_set=g_wear.kinds;g_game_open_tattoo_off=g_wear.tattoo_off;
    g_game_open_fit=wd_hair_fitted();g_game_open_face=g_wear.face;g_game_open_full=g_full_model;g_game_open_edit=g_full_edit;
    g_game_open_clothes=wardrobe_clothes();
    g_cc_opening_outfit.load=g_load_over_gen;g_cc_opening_outfit.actor=actor;g_cc_opening_outfit.picks=g_wear.kinds;
    frame();
    ++g_wd_gen;
    g_wear.kinds[kind]={x};g_wd_changed_in_subj=true;
    lead(who).file=g_wear;
    playerList=worn;                                // what the played body wears
    if(who==PERSCHAR_JASON)playerList.clear();
    else{std::erase_if(worn,[&](Item i){return wd_kind_of(i.h)==kind;});worn.push_back(x);}
    const auto body=who==PERSCHAR_JASON ? worn : playerList;
    g_cc.open=false;
    close_path(d,who);
    worn=body;playerList.clear();
}
const char* called(uint32_t who){return who==PERSCHAR_JASON ? "Jason" : "Lucia";}
int main(){
    struct Kind {const char* name;int kind;};
    const Kind kinds[]={{"mask",19},{"hat",17},{"top",0},{"glasses",20}};
    for(const uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(const auto& [what,kind]:kinds){
        const uint32_t other=who==PERSCHAR_JASON ? PERSCHAR_LUCIA : PERSCHAR_JASON;
        const int s=who==PERSCHAR_JASON ? 2 : 1;
        const Item x=piece(kind,0,s),y=piece(kind,1,s);
        assert(wd_kind_of(x.h)==kind && x!=y);
        const std::string called_=std::string(called(who))+", "+what;
        auto start=[&]{fresh();if(who!=script){play(who);wait(3);}applies=0;};
        auto whole=[&]{auto v=base_of(who);v.push_back(x);return v;};

        start();choose(kind,x);wait(1.5);                      // no change of character: on, as ever
        check(wd_exact_same(worn,whole()) && applies==1,called_+", nobody else played","not on, or put on more than once");
        play(other);wait(2);play(who);wait(3);
        check(wd_exact_same(worn,whole()) && applies==1,called_+", changed later","put on once more");

        for(const double before:{0.,.02,.1,.2}){               // what the owner's game did: 0.19 and 0.24 s after the close
            const auto name=called_+", changed "+std::to_string(int(before*1000))+" ms after the close";
            start();choose(kind,x);
            if(before)wait(before);
            check(!applies,name,"on too early for this case");
            play(other);wait(2.4);
            check(wd_exact_same(worn,base_of(other)),name,"the other one got something");
            play(who);wait(3);
            check(wd_exact_same(worn,whole()),name,"the choice is not on after the return");
            check(applies==1,name,"not put on exactly once");
            play(other);wait(2);
            check(wd_exact_same(worn,base_of(other)),name,"the other one got something later");
        }
        {   // there and back faster than anything goes on
            const auto name=called_+", changed three times in half a second";
            start();choose(kind,x);frame();
            for(int i=0;i<3;++i){play(other);wait(.1);play(who);wait(.1);}
            wait(3);
            check(wd_exact_same(worn,whole()) && applies==1,name,"the choice is not on");
        }
        {   // away for long
            const auto name=called_+", back after ten minutes";
            start();choose(kind,x);frame();play(other);wait(1);g_now+=600;wait(1);play(who);wait(3);
            check(wd_exact_same(worn,whole()) && applies==1,name,"the choice is not on");
        }
        {   // the body cannot be read at first, and a cut runs at the return
            const auto name=called_+", unread and a cut at the return";
            start();choose(kind,x);frame();play(other);wait(1);play(who);readable=false;wait(1);readable=true;
            g_game_cut=true;wait(1);
            check(!applies,name,"something was put on in the cut");
            g_game_cut=false;wait(3);
            check(wd_exact_same(worn,whole()) && applies==1,name,"the choice is not on after it");
        }
        {   // on, taken off in the game, then the character changed
            const auto name=called_+", taken off in the game";
            start();choose(kind,x);wait(1.5);
            worn=base_of(who);g_game_layers.observe(who,actor,g_load_over_gen,true);
            wait(1);play(other);wait(1);play(who);wait(3);
            check(wd_exact_same(worn,base_of(who)) && applies==1,name,"it came back");
        }
        {   // the game gives other clothes while the other one is played
            const auto name=called_+", other clothes from the game";
            start();choose(kind,x);frame();play(other);wait(1);
            auto own=base_of(who);own.back()={9,90};own.push_back({10,100});
            lead(who).worn=own;play(who);g_game_layers.observe(who,actor,g_load_over_gen,true);wait(3);
            check(wd_exact_same(worn,own) && !applies,name,"they did not stay");
        }
        {   // the game gives the same clothes once more at the return: that is no other outfit
            const auto name=called_+", the same clothes from the game";
            start();choose(kind,x);frame();play(other);wait(1);
            play(who);sync_story_actor();g_game_layers.observe(who,actor,g_load_over_gen,true);wait(3);
            check(wd_exact_same(worn,whole()) && applies==1,name,"the choice is not on");
        }
        {   // a loading screen in between
            const auto name=called_+", a load in between";
            start();choose(kind,x);frame();play(other);wait(1);++g_load_over_gen;wait(1);play(who);wait(3);
            check(wd_exact_same(worn,base_of(who)) && !applies,name,"something was put on after a load");
        }
        {   // the set was changed while they were not played: the new choice, not the old list
            const auto name=called_+", another choice in between";
            start();choose(kind,x);frame();play(other);wait(1);
            lead(who).file.kinds[kind]={y};play(who);wait(3);
            auto v=base_of(who);v.push_back(y);
            check(wd_exact_same(worn,v),name,"the newer choice is not what is worn");
        }
        {   // both of them, one after the other
            const auto name=called_+", a choice for each";
            start();choose(kind,x);frame();play(other);wait(.5);
            const Item z=piece(20,1,3-s);
            choose(20,z);frame();play(who);wait(3);
            check(wd_exact_same(worn,whole()),name,"the first is not on");
            play(other);wait(3);
            auto v=base_of(other);v.push_back(z);
            check(wd_exact_same(worn,v),name,"the second is not on");
        }
        {   // the look or the clothes were given up in between (F5: back to their own)
            const auto name=called_+", taken back";
            start();choose(kind,x);frame();reset_layers(who);play(other);wait(1);play(who);wait(3);
            check(!applies,name,"it went on although it was taken back");
        }
        {   // the way of 0.42.5
            const auto name=called_+", change_keeps_pick=0";
            start();g_cfg.change_keeps_pick=false;choose(kind,x);frame();play(other);wait(1);play(who);wait(3);
            check(wd_exact_same(worn,base_of(who)) && !applies,name,"not as in 0.42.5");
            start();g_cfg.change_keeps_pick=false;choose(kind,x);wait(1.5);
            check(wd_exact_same(worn,whole()) && applies==1,name,"without a change of character: not on");
        }
    }
    {   // hair and make-up are kept beside the clothes: only they are given out again
        const Item hair{0x6324c736,WD_BASE};
        assert(wd_kind_of(hair.h)==31);
        fresh();choose(31,hair);frame();
        play(PERSCHAR_JASON);wait(1);play(PERSCHAR_LUCIA);
        const auto left=worn;wait(3);
        auto v=left;v.push_back(hair);
        check(wd_exact_same(worn,v) && applies==1,"Lucia, hair","the hair is not on after the return");
    }
    {   // Jason in another person's look: his look machine lays the set over it, as at the close
        fresh();play(PERSCHAR_JASON);wait(3);
        g_ol.who=PERSCHAR_JASON;g_ol.st=OlState::On;
        choose(17,piece(17,0,2));
        check(g_ol_kick_real,"Jason, a look","the close no longer asks his look machine");
        g_ol_kick_real=false;frame();play(PERSCHAR_LUCIA);wait(1);
        check(!g_ol_kick_real,"Jason, a look","asked for while Lucia is played");
        play(PERSCHAR_JASON);wait(.5);
        check(g_ol_kick_real,"Jason, a look","his look machine is not asked at the return");
    }
    if(failed){printf("%d FAILED\n",failed);return 1;}
    puts("PASS a choice right before the change of character: mask, hat, top and glasses, on Lucia and on Jason");
}
"""
with TemporaryDirectory() as d:
    exe=Path(d)/'lead_change'
    subprocess.run(['clang++','-std=c++20','-O1','-I',str(src),'-x','c++','-','-o',str(exe)],input=code.encode(),check=True)
    subprocess.run([str(exe)],check=True)
