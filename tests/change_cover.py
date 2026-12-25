"""The chosen look stays on while the next clothes load (report #58, modmee.ini calm_change), through the production callback.

"Skin tone, makeup and hair change after quick clothing changes": the game asks for other clothes, the mod's outfit with
these clothes is not in yet, and up to 0.42.6 the game's own outfit went on until it was, with the game's own head, skin
and body. Here the game asks as in the players' logs, on the character and on the stand-in a shop shows, and the test looks
at what is on the body in between. Run python3 tests/change_cover.py.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
start = (root/'tests/start_dress.py').read_text()
exec(start[:start.index('int main(int argc,char**){')] + '"""')
cover, tops = src/'change_cover.inc', src/'piece_on_top.inc'
has = cover.exists()

# ---- what this test adds to the harness ----
swap('std::set<uint32_t> refused,loading_files;', 'bool loading_all=false,slow=false;  // slow: an outfit of ours made now has to load\n'
     'std::set<uint64_t> late;  // the outfits that are not in\nstd::set<uint32_t> refused,loading_files;')
swap('    for(const auto& i:it->second)if(loading_files.count(i.h))return -1;\n', '    if(loading_all || late.count(number(look)))return -1;\n')
swap('collections[id]=w;g_gt_outs.push_back(o);', 'collections[id]=w;g_gt_outs.push_back(o);if(slow)late.insert(id);')
swap('Row story_restore(uint32_t,Row,Row){return {};}', 'Row restored;\nRow story_restore(uint32_t,Row,Row){return restored;}')
swap('dress_v2=false,salon_picks=true,', 'dress_v2=false,calm_change=true,clothes_arrive=true,piece_on_top=true,salon_picks=true,')
swap('struct Ped{uintptr_t ptr=0;bool valid()const{return ptr!=0;}};',
     'struct Ped{uintptr_t ptr=0;bool valid()const{return ptr!=0;}operator vise::NativeHandle()const{return {ptr,1};}};')
# the mod's own put-on goes through the callback too, as in the game
a, b = code.index('bool apply_request(Ped,'), code.index('void wheel_applied(')
code = code[:a] + r"""
std::vector<uint64_t> own_puts;  // the outfits the mod put on itself
Row& body(uintptr_t ped);
Row plus(Row a,const Row& b);
bool no_piece=false;             // the game does not take a single piece from the mod
bool apply_request(vise::NativeHandle h,std::pair<uint64_t,uint64_t> id){
    ++put_ons;own_puts.push_back(id.first);
    tick_runs=true;g_gt_mx_owner=2;
    {
        GtOwn own(h);
        alignas(16) uint8_t mem[16]{};memcpy(mem,&id.first,8);memcpy(mem+8,&id.second,4);
        GtRegs r;r.rcx=h.lo;r.rdx=reinterpret_cast<uint64_t>(mem);
        gt_cb(&r);
    }
    tick_runs=false;g_gt_mx_owner=0;
    if((id.second&0xF)==1){  // one piece on top of what is on
        if(!no_piece)body(h.lo)=plus(body(h.lo),collections.at(id.first));
        return true;
    }
    if(h.lo==player)puts_on(id.first);else on_copy[h.lo]=collections.at(id.first);
    return true;
}
Row capture(vise::NativeHandle h){return h.lo==player?on_body:on_copy[h.lo];}
struct {bool allowed(){return true;}} g_copy_recovery;
bool g_load_black=false;
vise::NativeHandle entity_guid(uintptr_t ped){return {ped,1};}
""" + code[b:]
if has:
    text, top = cover.read_text(), tops.read_text()
    cut, top_cut = text.index("// The mod's tick, after what waited"), top.index("// The mod's tick from here on.")
    swap(no_cover, top[:top_cut] + text[:cut])
    ticks = top[top_cut:] + text[cut:]
else:
    ticks = 'void gt_cover_tick(){}  // 0.42.6 has none of them\nvoid gt_cover_fade(){}\nvoid gt_top_tick(){}\nstd::atomic<uint32_t> g_gt_copy_tops{0};\n'
code += r"""
void copies(){
    const uint32_t who=g_who_played;const char* name="";const char* why_not=gt_why_not(who);
    for(size_t i=0;i<g_gt_copies.size();){
        auto& cp=g_gt_copies[i];
        cp.h={cp.ptr,1};
""" + section('dressgate.inc', '            if (cp.pend >= 0 && !story_ok(', '            ++i;\n        }\n    }\n    ') + r"""
        ++i;
    }
}
""" + ticks + r"""
constexpr uintptr_t stand_in=0x900000;          // the one a shop shows
Row& body(uintptr_t ped){return ped==player?on_body:on_copy[ped];}
uint64_t asked=0,given=0;                       // the last request, and what the game was handed for it
void asks(uintptr_t ped,const Row& items,bool forced=false,uint64_t again=0){
    asked=again?again:next_look++;
    if(!again)collections[asked]=items;
    alignas(16) uint8_t mem[16]{};memcpy(mem,&asked,8);
    GtRegs r;r.rcx=ped;r.rdx=reinterpret_cast<uint64_t>(mem);r.r9=forced;
    gt_cb(&r);
    given=number(reinterpret_cast<const uint8_t*>(r.rdx));
    if(ped==player)puts_on(given);else on_copy[ped]=collections.at(given);
}
void goes_on(double seconds){for(double t=0;t<seconds-1e-9;t+=.05){g_now+=.05;tick();copies();gt_cover_tick();gt_top_tick();}}
void arrives(){late.clear();goes_on(.05);}
bool ours(uintptr_t ped,const Row& with){return holds(body(ped),look) && holds(body(ped),with) && !holds(body(ped),own);}
bool games(uintptr_t ped){return holds(body(ped),own);}  // the game's own head and body show
// The character in the chosen look, with ours on; the stand-in of a shop beside it
Row other,third;                                 // the same person's own outfit with other clothes
void world(uint32_t person,const char* what){
    begin(person,true);
    stage=std::string(person==PERSCHAR_JASON?"Jason, ":"Lucia, ")+what;
    slow=false;late.clear();own_puts.clear();on_copy.clear();on_body.clear();g_cfg.calm_change=true;g_now+=1000;
    slots[0x0b33daf3]=slots[0x285d9472]=0x7bd84ca6;
    other=plus(home,{{0x0b33daf3,WD_BASE}});third=plus(home,{{0x285d9472,WD_BASE}});
    asks(player,home);goes_on(.05);
    expect("(the look is on)",ours(player,clothes));
    g_now+=30;slow=true;put_ons=0;own_puts.clear();
}
const Row hat{{0x0b33daf3,WD_BASE}},cap{{0x285d9472,WD_BASE}};
int main(int argc,char**){
    talk=argc>1;g_wd_kind_slots.resize(WD_N);
    for(uint32_t person:{PERSCHAR_JASON,PERSCHAR_LUCIA})for(uintptr_t ped:{player,stand_in}){
        const bool me=ped==player;
        const auto named=[&](const char* what){static std::string s;s=std::string(me?"the character, ":"the stand-in, ")+what;world(person,s.c_str());};
        {   // the report: other clothes, ours a tenth of a second later
            named("other clothes");
            asks(ped,other);
            expect("the look's own head and skin stay on while the new clothes load",ours(ped,clothes) && !games(ped));
            goes_on(.1);
            expect("... and nothing is put on meanwhile",ours(ped,clothes) && !put_ons);
            arrives();
            expect("then the new clothes are there with the look",ours(ped,plus(clothes,hat)) && put_ons==1);
            goes_on(3);
            expect("and that is all",ours(ped,plus(clothes,hat)) && put_ons==1);
            g_now+=30;asks(ped,third);
            expect("the next change is covered as well",ours(ped,plus(clothes,hat)) && !games(ped));
            arrives();
            expect("... and arrives",ours(ped,plus(clothes,cap)) && !contains(body(ped),hat[0].h));
        }
        {   // the game's second call for what it was just given is no new wish
            named("the second call");
            asks(ped,other);
            const auto kept=given;
            g_now+=.02;asks(ped,{},true,kept);
            expect("nothing changes",given==kept && !games(ped));
            arrives();
            expect("ours still follows",ours(ped,plus(clothes,hat)));
        }
        {   // slow files: never longer than 0.6 seconds behind other clothes
            named("slow files");
            asks(ped,other);
            const auto wanted=asked;
            goes_on(.55);
            expect("covered for half a second",!games(ped));
            goes_on(.1);
            expect("then the game's own outfit goes on, once",games(ped) && holds(body(ped),hat) && own_puts==std::vector<uint64_t>{wanted});
            if(me){g_now+=.02;asks(ped,{},false,wanted);}
            goes_on(1);
            expect("... and stays until ours is in",games(ped) && put_ons==1);
            arrives();
            expect("ours follows",ours(ped,plus(clothes,hat)) && put_ons==2);
            goes_on(3);
            expect("and that is all",ours(ped,plus(clothes,hat)) && put_ons==2);
        }
        {   // files that never come: as before from then on
            named("files that never come");
            asks(ped,other);goes_on(8);
            expect("the game's outfit is on, put on once",games(ped) && put_ons==1);
            expect("nothing waits any more",g_gt_pend<0 && (g_gt_copies.empty() || g_gt_copies[0].pend<0));
        }
        {   // quick changes: the 0.6 seconds are counted from the first one
            named("quick changes");
            double shown=-1;const double from=g_now;
            for(int i=0;i<10;++i){
                asks(ped,i%2?third:other);
                late.clear();for(int k=0;k<int(g_gt_outs.size());++k)if(holds(g_gt_outs[size_t(k)].want,hat)||holds(g_gt_outs[size_t(k)].want,cap))late.insert(7000+uint64_t(k));
                if(shown<0 && games(ped))shown=g_now-from;
                for(int step=0;step<3;++step){goes_on(.05);if(shown<0 && games(ped))shown=g_now-from;}
            }
            expect("the new clothes show after 0.6 seconds at most",shown>.55 && shown<.7);  // or at the next step of 0.05
            arrives();
            expect("the last ones stay, with the look",ours(ped,plus(clothes,cap)));
            g_now+=10;asks(ped,home);
            expect("(clothes whose outfit is ready come at once)",ours(ped,clothes));
        }
        {   // back to the clothes from before while the others load
            named("changed one's mind");
            asks(ped,other);goes_on(.2);asks(ped,home);
            expect("the old clothes",ours(ped,clothes));
            goes_on(2);
            expect("nothing is owed any more",ours(ped,clothes) && !put_ons);
        }
        for(const char* what:{"a cutscene","a load","right after the change a cutscene begins","right after the change a load begins","right after the change F5 opens"}){
            named(what);
            const bool after=!strncmp(what,"right",5),cut=strstr(what,"cutscene"),f5=strstr(what,"F5");
            if(!after)(cut?g_game_cut:g_load_now)=true;
            asks(ped,other);
            if(after){
                if(f5)g_cc.open=true;else (cut?g_game_cut:g_load_now)=true;
                // while the screen fades or is black the program returns before the gate's tick (plugin.cpp, in_load();
                // cover_fade.py runs that part of it)
                if(cut||f5)goes_on(.05);else{g_now+=.05;gt_cover_fade();}
            }
            expect("the game's own clothes are there at once, as in 0.42.6",games(ped) && holds(body(ped),hat));
        }
        {   // the game saves when the time is over: nothing is put on into a save
            named("a save");
            asks(ped,other);goes_on(.3);saving=true;goes_on(1);
            expect("nothing is put on while the game saves",!put_ons);
            saving=false;goes_on(.05);
            expect("then the game's own",games(ped) && holds(body(ped),hat));
            arrives();
            expect("and ours",ours(ped,plus(clothes,hat)));
        }
        {   // another look was chosen meanwhile: the old one is not shown again
            named("another look");
            for(auto& i:person==PERSCHAR_LUCIA?g_src_items:g_ol.items)i.h|=0x100;
            for(int k=0;k<6;++k)slots[(0xee000000u|(person==PERSCHAR_LUCIA?0u:0x10u)|unsigned(k))|0x100]=slots[0xee000000u|(person==PERSCHAR_LUCIA?0u:0x10u)|unsigned(k)];
            asks(ped,other);
            expect("the look of before does not come back",!holds(body(ped),look));
        }
        {   // two calls, the first of them left to the game: the second is as well (#125)
            named("a dress in two calls");
            g_game_cut=true;asks(ped,other);
            const auto first=given;
            expect("the first call is the game's",given==asked);
            g_game_cut=false;
            for(auto& c:g_gt_copies)c.cur=-1;
            g_now+=.03;asks(ped,{},true,first);
            expect("the second call keeps it",given==first);
        }
        {   // the switch: as in 0.42.6
            named("calm_change=0");
            g_cfg.calm_change=false;asks(ped,other);
            expect("the game's own goes on at once",games(ped) && given==asked);
            arrives();
            expect("ours follows",ours(ped,plus(clothes,hat)) && put_ons==1);
        }
        if(me){   // the mod's own put-on meanwhile (the look machines): it is what counts
            named("the mod dresses");
            asks(ped,other);goes_on(.1);
            const uint64_t mine=next_look++;collections[mine]=plus(look,plus(clothes,cap));
            apply_request({player,1},{mine,0});
            goes_on(2);
            expect("what the mod put on stays",ours(ped,plus(clothes,cap)) && own_puts==std::vector<uint64_t>{mine});
        }else{    // a stand-in the game made just now, before anything of ours was on it
            named("a new one");
            asks(ped,other);
            expect("it shows what the character wears",same(on_copy[ped],on_body));
            asks(0x910000,third);
            expect("a second one too",same(on_copy[0x910000],on_body));
            arrives();
            expect("each gets its own clothes",ours(ped,plus(clothes,hat)) && ours(0x910000,plus(clothes,cap)));
        }
    }
    {   // a body without a look: nothing of all this
        begin(PERSCHAR_JASON,false);stage="Jason as he is";slow=true;late.clear();
        const Row plain=plus(home,{{0x0b33daf3,WD_BASE}});
        asks(player,plain);
        expect("the game's outfit",same(on_body,plain));
    }
    printf("%s change cover: %d checks, %d failed\n",fails?"FAIL":"PASS",done,fails);
    return fails!=0;
}
"""
code = code.replace('#include <cstring>\n', '#include <cstring>\n#include <cstdarg>\n' + ('#define SALON 1\n' if rule.exists() else ''), 1)
with TemporaryDirectory() as folder:
    exe = Path(folder)/'change_cover'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', src,
                    '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    sys.exit(subprocess.run([exe, *sys.argv[1:]]).returncode)
