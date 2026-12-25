"""A character of the game that cannot be read must not cost the player F5 (modmee.ini look_keeps_f5=1, 0.42.7).

At its first start Modmee reads one character of the game for a look, also for a player who never wanted that look. When the game
did not make that character, four places gave up for good: every key was dead until the next start and only modmee.log said so.
The production lines of these four places and of the tick's gate run here. That it happens on a game nobody has changed is not
known: five sessions in players' logs, all before 0.42.0, all with a changed game."""
from _steady_fixture import cut, faults, run, src

plugin = (src / "plugin.cpp").read_text()
have = "void look_stops(" in plugin
rest = cut(plugin, "bool look_rests()", "\n}\n") + "\n}\n" if have else ""   # (with look_stops, up to its end)
code = cut(plugin, '            if (!g_spawn_ok) {\n                logf("spawn code differs', "            auto pos = coords_of(ped);")
tries = cut(plugin, "                if (++g_build_tries > 20000) {", "                return;\n            }\n            logf(")
fails = cut(plugin, "                if (++g_spawn_fails >= 3) {", "                return;\n")
bare = cut(plugin, "                if (++g_spawn_fails >= 3)\n", "                return;\n")
gate = cut(plugin, "    if (g_base && g_stage != Stage::Init && !(g_stage != Stage::Broken && in_load()))", "    if (g_stage == Stage::Init) {\n")
# between the gate and the editor nothing asks how far the look is: whoever comes through the gate has F5
behind = plugin.index("    if (g_stage == Stage::Init) {\n", plugin.index(gate))
start = cut(plugin, "    if (g_stage == Stage::Init) {\n", "\n    }\n\n", behind)
between = plugin[behind + len(start):plugin.index("    cc_tick_part();  // creator.inc", behind)]
# (one step there names a stage: while the game loads it asks for the character in good time, and gives nothing back for it)
early = cut(between, "        if (g_stage == Stage::WaitModel && g_now >= next_req) {  // requests only", "        }\n        return;\n    }\n")
assert "return" not in early and between.count("Stage::") == 1, "a step in front of the editor depends on the look"
looks = cut(plugin, "    const bool rests = ", "    if (!is_lucia) {") if have else ""
given = src / "look_given_up.inc"  # 0.42.9: with it nobody waits for that look any more; F5 must go on and nothing be put on, with and without it
kit = cut(plugin, "    if (rests && look_wanted())\n" if given.exists() else "    if (rests && g_cfg.enabled)\n", "else if (g_cap != Cap::None") + \
    "else if(true)" if have else "if(true)"

program = faults + r"""
enum class Stage{Init,WaitModel,BuildSrc,Ready,Broken};Stage g_stage=Stage::BuildSrc;
uintptr_t g_base=1;double g_now=100,g_next=0;
struct{bool look_keeps_f5=true,look_given_up=true,enabled=true;uint64_t src_model=1,head_model=0;float period=1;}g_cfg;
uint64_t g_src_active=1,g_head_active=0;bool g_src_force=false,g_pool_ok=true,g_spawn_ok=true;int g_build_tries=0,g_spawn_fails=0;
std::string g_cc_later_note;std::vector<std::string> lines;
void logf(const char* f,...){char b[700];va_list v;va_start(v,f);vsnprintf(b,sizeof b,f,v);va_end(v);lines.push_back(b);if(getenv("SHOW"))puts(b);}
bool log_has(const char* a){return std::any_of(lines.begin(),lines.end(),[&](auto& l){return l.find(a)!=l.npos;});}
bool chosen=false;bool src_default(){return !chosen;}
bool loading=false;bool in_load(){return loading;}
int keys=0,f5=0,failed=0,resets=0,kept=0,copies=0,kits=0,closed=0,ped=0;
void choice_tick(){++keys;}
void become_fail(const char*){++failed;chosen=false;g_stage=Stage::WaitModel;}
void source_reset(){++resets;g_src_active=g_cfg.src_model;g_stage=Stage::WaitModel;}
void cc_failed_look(){++closed;}void hh_clear_targets(){}void tk_lap(const char*){}
void keep_src(){++kept;}void dress_copies(int){++copies;}bool src_lost_fresh(){return false;}
#define STEADY_VITAL(name,...) do{__VA_ARGS__}while(0)
""" + rest + (given.read_text() if given.exists() else "") + r"""
void code_changed(){""" + code + r"""}
void no_script(){""" + tries + r"""}
void not_made(){""" + fails + r"""}
void no_clothes(){""" + bare + r"""}
void tick(){
    g_now+=.05;
""" + gate + r"""
    ++f5;                                                     // the editor's tick (between the gate and it: see above)
    if(g_stage!=Stage::Ready && g_stage!=Stage::Broken)return;
""" + looks + kit + r""" ++kits;                              // the kit is put on her to read her body from it
}
#define SAY(ok,text) do{if(!(ok)){printf("FAIL %s: %s\n",name,text);return 1;}}while(0)
int gives_up(const char* name,void(*step)(),int times){
    const auto fresh=[&]{g_stage=Stage::BuildSrc;g_cc_later_note.clear();lines.clear();g_build_tries=g_spawn_fails=0;keys=f5=failed=resets=kept=copies=kits=closed=0;chosen=false;g_src_active=g_cfg.src_model=1;g_cfg.enabled=g_cfg.look_keeps_f5=g_pool_ok=true;};
    const auto run_down=[&]{for(int i=0;i<times;++i)step();};
    fresh();for(int i=0;i+1<times;++i)step();SAY(g_stage==Stage::BuildSrc,"it gives up too early");
    fresh();run_down();SAY(g_stage==Stage::Broken,"it does not give up");
    for(int i=0;i<100;++i)tick();
    SAY(f5==100 && keys==100,"F5 is dead until the next start of the game, for a character this player perhaps never chose");
    SAY(!closed,"an open F5 is closed again and again");
    SAY(!kept && !copies && !kits,"the look that is not there is put on her: she would stand there without clothes");
    SAY(log_has("The character Modmee starts with is not put on"),"modmee.log does not say what is missing");
    SAY(!g_cc_later_note.empty(),"the player had that look chosen and does not hear that it is missing");
    g_cfg.src_model=2;tick();SAY(resets==1 && g_stage==Stage::WaitModel,"another character chosen in F5 is not read");
    fresh();g_cfg.enabled=false;run_down();for(int i=0;i<100;++i)tick();
    SAY(f5==100 && g_cc_later_note.empty() && kits==0,"her own look was chosen: F5 works and there is nothing to say");
    fresh();chosen=true;run_down();tick();SAY(failed==1 && f5==1 && g_stage==Stage::WaitModel,"a character the player chose: back to the one before, as until now");
    fresh();g_cfg.look_keeps_f5=false;run_down();for(int i=0;i<100;++i)tick();SAY(!f5 && closed==100 && keys==100,"look_keeps_f5=0 is not the way of 0.42.6");
    printf("PASS %s: only that look rests, F5 goes on\n",name);
    return 0;
}
int main(){
    int bad=0;
    for(const bool on:{true,false}){
    g_cfg.look_given_up=on;
    g_spawn_ok=false;bad+=gives_up("the game makes a character in another way",code_changed,1);g_spawn_ok=true;
    bad+=gives_up("no script can make it",no_script,20001);
    bad+=gives_up("three times not made",not_made,3);
    bad+=gives_up("three times without clothes",no_clothes,3);
    }
    return bad!=0;
}
"""
assert plugin.count("g_stage = Stage::Broken;") <= 2 if have else True, "another place gives up for good"
run({"look": program})
