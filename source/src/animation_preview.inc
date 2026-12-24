// Temporary playback on the existing editor model, which stays held in its place. No calls on the player.
namespace motion_preview {
constexpr int action=7705;
constexpr uint64_t blend=0x8E96ED3AE167D537ULL, readBlend=0x357AEC127AE82B59ULL, clearBlend=0xE0B32438927A18FFULL;
// GUESS (0.42.5, #87): a wished pace is for somebody who is on the way somewhere, and the model in F5 has nothing to do at
// all: its legs stayed still in every saved log. So a press gives it something to do while it stays held in its place: a
// walk to a point far in front of it and, when its legs stay still for two seconds, the state of walking or running
// itself. The legs decide. The way that moved them comes first at the next press; when none does, the row says so in place
// of buttons that do nothing. walk_task=0: the pace alone, as in 0.42.4.
constexpr uint64_t walkTo=0xB0E190742894A84BULL, keepState=0x0010E854B0FA91E5ULL, endTasks=0xE9500D321E10C3EDULL,
                   readHeading=0x91D0AAF83DCF226AULL, putAt=0x53E25C7ADC65CCAEULL;
enum Way : int { PACE, AHEAD, STATE, WAYS };
constexpr const char* WAY_NAME[WAYS]={"the pace alone","a walk straight ahead","kept walking by its state"};
constexpr float STEP=.08f;  // a second in which the feet's distance changes by less is a second without a step
int known=PACE;             // the way that moved the legs in this session
bool still=false;           // every way was tried and the legs stayed still
struct Preview {
    uintptr_t actor=0,part=0;
    vise::NativeHandle copy{};
    uint32_t generation=0,base=0,animation=0,style=0,priorStyle=0;
    int mode=0,page=0;
    double end=0,audit=0,judge=0;
    float asked=0,told=-1.f;        // the pace we asked for, the speed the game reports
    float least=1e9f,most=-1e9f;    // the feet's distance so far
    int looks=0;
    std::string choice;
    bool checked=false,judged=false;
    int way=PACE,turn=0,again=0;
    unsigned tried=0;
    bool placed=false,give=false,given=false,walks=false;
    vise::Vec3 at{};                // where it stands
    float look=0,off=0;             // the direction it looks in (radians), how far a walk carried it off
    double second=0;
    float low=1e9f,high=-1e9f;      // the feet's distance in this second
    std::string seconds;
} live;
// What the model was given to do is ended in the script that made the model, like everything that is asked of it.
struct Ending { uintptr_t actor=0; vise::NativeHandle copy{}; uint32_t generation=0; } ending;
// How far apart the feet are, in metres, -1 when they cannot be read. A step changes it by half a metre; turning or moving
// the model does not change it at all. Reading only, with the calls the F5 view uses for the same feet.
float feet_apart(uintptr_t actor){
    StSkel s;
    if(!site_ok(S_BONE_ID_TO_IDX) || !site_ok(S_SKEL_WORLD_POS) || !st_open(actor,s))return -1.f;
    StV4 at[2];
    const char* const names[2]={"skel_l_foot","skel_r_foot"};
    for(int i=0;i<2;++i){
        const int b=un_bone_idx(s.obj,st_bone_id(names[i]));
        if(b<0 || !st_world_pos(s.obj,b,at[i]) || !std::isfinite(at[i].x+at[i].y+at[i].z))return -1.f;
    }
    const float x=at[0].x-at[1].x,y=at[0].y-at[1].y,z=at[0].z-at[1].z;
    return std::sqrt(x*x+y*y+z*z);
}
bool ours(uintptr_t actor,vise::NativeHandle copy,uint32_t generation){
    return actor && generation==g_load_over_gen && !in_load() &&
           actor==g_doll.ptr && actor==g_subj.ptr && g_editor_peds.count(actor) &&
           actor!=real_player_ptr() && !same_h(copy,real_player_ped()) &&
           same_h(copy,g_doll.h) && same_h(copy,entity_guid(actor)) &&
           exists(copy) && ped_ptr_by_handle(copy)==actor;
}
bool owned(){return ours(live.actor,live.copy,live.generation);}
void end_task(){
    if(!ending.actor || !g_subj.tick)return;
    const Ending e=ending;
    ending={};
    if(!ours(e.actor,e.copy,e.generation))return;
    vise::NativeCall n{};
    n.push_handle(e.copy);n.push_i32(0);
    call(endTasks,n);
}
void put_back(){
    vise::NativeCall n{};
    n.push_handle(live.copy);n.push_vec3(live.at);n.push_bool(false);n.push_bool(false);n.push_bool(false);
    call(putAt,n);
}
void stop(){
    if(!live.mode)return;
    if(live.walks)
        logf("motion preview: over (%s); the feet's distance changed second by second by%s m, given again %d times, carried off "
             "by %.2f m at most",WAY_NAME[live.way],live.seconds.c_str(),live.again,live.off);
    if(live.given){
        ending={live.actor,live.copy,live.generation};
        end_task();
    }
    if(owned()){
        if(live.off>0.f)put_back();
        vise::NativeCall n{};
        n.push_handle(live.copy);
        if(!call(clearBlend,n)){
            vise::NativeCall reset{};
            reset.push_handle(live.copy);reset.push_f32(0.f);call(blend,reset);
        }
        if(live.style && walk::field_of(live.actor)==live.style){
            if(live.priorStyle)walk::set_style(live.copy,live.priorStyle);
            else walk::clear_style(live.copy);
        }
        uint32_t value=0;
        if(live.animation && live.part==walk::loco_part(live.actor) &&
           rd(live.part+walk::LOCO_WANT,value) && value==live.animation){
            if(live.base)walk::put_guarded(live.part+walk::LOCO_WANT,live.base,4);
            else walk::put_guarded(live.part+walk::LOCO_REPICK,1,1);
        }
    }
    live={};
}
void rows(CcView& v){
    if(!walk::here() || g_npc_browse)return;
    if(still && !live.mode && g_cfg.walk_task && g_cfg.walk_preview){  // (a press tries once more)
        cc_row(v,0,"The model stays still here",action,0,"Close F5 to see the walk");
        return;
    }
    cc_row(v,7,"Preview motion\x1f" "Stop|Walk|Run",action,0,cc_flags(3,live.mode));
}
void go(int way){
    live.way=way;live.tried|=1u<<way;live.give=way!=PACE;
    live.least=live.low=1e9f;live.most=live.high=-1e9f;live.looks=0;
    live.checked=live.judged=false;live.seconds.clear();
    live.end=g_now+6.;live.audit=g_now+.35;live.judge=g_now+2.;live.second=g_now+1.;
}
void start(int chip){
    const int mode=chip<0?(live.mode+1)%3:chip;
    stop();
    if(mode<1||mode>2)return;
    auto p=cc_pose_target();
    if(!p || !walk::here() || g_cc.cmp || g_subj.cross || in_load() || g_npc_browse ||
       !g_editor_peds.count(p) || g_doll.mir || g_game_cut){
        g_cc_note="Wait for the F5 preview model.";return;
    }
    live.actor=p;live.generation=g_load_over_gen;live.copy=g_doll.h;
    if(!owned()){live={};g_cc_note="Preview model unavailable.";return;}
    editor_pose::stop();
    live.mode=mode;live.page=g_cc.page;live.choice=g_walk_pick;
    auto k=g_cfg.walk_style?walk::pick():walk::Pick{};
    if(g_cfg.walk_motion && k.kind==1 && !k.loco && k.model)k.loco=walk::loco_of_model(k.model);
    if(g_cfg.walk_motion && k.loco && walk::loco_by_hash(k.loco)){
        live.part=walk::loco_part(p);
        if(!live.part || !rd(live.part+walk::LOCO_WANT,live.base) || live.base==walk::UNREAD ||
           (live.base!=k.loco && !walk::put_guarded(live.part+walk::LOCO_WANT,k.loco,4))){
            live={};g_cc_note="That walk is unavailable on the preview.";return;
        }
        if(live.base!=k.loco)live.animation=k.loco;
    }
    live.priorStyle=walk::field_of(p);
    if(k.style && live.priorStyle!=walk::UNREAD && live.priorStyle!=k.style && walk::in_table(k.style)){
        live.style=k.style;walk::set_style(live.copy,k.style);
    }
    go(!g_cfg.walk_task || !g_cfg.walk_preview?PACE:known?known:AHEAD);
    g_cc_note="Six-second preview. Stop returns to idle.";
    logf("motion preview: %s on editor copy, style=%08x loco=%08x",mode==1?"walk":"run",live.style,k.loco);
}
// The model gets its walk, in the direction it looks in, and stays where it stands: held in its place it walks on the spot,
// and if the walk carries it off all the same, it is put back every time.
bool task(){
    const auto here=coords_of(live.copy);
    if(!std::isfinite(here.x+here.y+here.z))return false;
    if(!live.placed || live.turn!=g_model_angle){  // (Turn model was pressed: the walk goes the new way)
        vise::NativeCall q{};q.push_handle(live.copy);
        if(!call(readHeading,q) || !std::isfinite(q.return_f32()))return false;
        live.look=q.return_f32();
        if(!live.placed)live.at=here;
        live.placed=live.give=true;live.turn=g_model_angle;
    }
    const float x=here.x-live.at.x,y=here.y-live.at.y,z=here.z-live.at.z,off=std::sqrt(x*x+y*y+z*z);
    if(off>.02f){
        live.off=std::max(live.off,off);
        put_back();
    }
    if(!live.give)return true;
    live.give=false;
    vise::NativeCall n{};
    n.push_handle(live.copy);
    if(live.way==STATE){
        n.push_u32(live.mode==1?0xD827C3DBu:0xFFF7E7A4u);n.push_bool(true);
    }else{
        const auto two=[](float a,uint32_t b){return uint64_t(b)<<32|std::bit_cast<uint32_t>(a);};
        constexpr float far_off=50.f;
        n.push_vec3(vise::Vec3{live.at.x-std::sin(live.look)*far_off,live.at.y+std::cos(live.look)*far_off,live.at.z});
        n.push_u64(two(live.mode==1?1.f:2.f,~0u));             // the pace, and no time limit
        n.push_u64(two(0.f,std::bit_cast<uint32_t>(.25f)));    // how near counts as there
        n.push_u64(two(40000.f,0));                            // no direction to look in at the end
        for(int i=0;i<5;++i)n.push_u64(0);
    }
    const bool took=call(live.way==STATE?keepState:walkTo,n);
    live.given|=took;
    return took;
}
// Second by second, for the log; a walk that stops before the six seconds are over is given once more.
void watch(float apart){
    if(apart<0.f)return;
    live.low=std::min(live.low,apart);live.high=std::max(live.high,apart);
    if(g_now<live.second)return;
    const float moved=live.high-live.low;
    char b[16];
    std::snprintf(b,sizeof b," %.2f",moved);
    live.seconds+=b;
    if(live.walks && moved<STEP){live.give=true;++live.again;}
    live.second=g_now+1.;live.low=live.high=apart;
}
// GUESS (0.42.2, #87): what the game reports is the speed the body wants to move at, not the pace we asked for, and in every
// saved log it was 0.00 for this model, which is held in its place: each preview ended after a third of a second. So the legs
// decide now: they get two seconds. Only when the feet cannot be read does the reported speed decide, as in 0.42.1.
void judge(){
    const float apart=feet_apart(live.actor);
    if(live.way!=PACE)watch(apart);
    if(live.judged)return;
    if(apart>=0.f){
        live.least=std::min(live.least,apart);live.most=std::max(live.most,apart);++live.looks;
    }
    if(g_now<live.judge || !live.checked)return;
    live.judged=true;
    const bool seen=live.looks>1;
    if(!seen && live.way!=PACE){  // no feet to look at: the speed now, not the one from before its first step
        vise::NativeCall q{};q.push_handle(live.copy);
        live.told=call(readBlend,q)?q.return_f32():-1.f;
    }
    const float moved=seen?live.most-live.least:-1.f;
    const bool walks=seen?moved>=STEP:live.told>.05f;
    int next=PACE;
    if(!walks && live.way!=PACE)
        for(int w=WAYS-1;w>PACE;--w)if(!(live.tried>>w&1))next=w;
    logf("motion preview: %s: after 2 s the legs %s (the feet's distance changed by %.2f m, looked at %d times; asked for %.1f, "
         "game reported %.2f, held in place %d)%s",WAY_NAME[live.way],!seen?"could not be read":walks?"move":"do not move",moved,
         live.looks,live.asked,live.told,cc_q(0xA848BFF0F7C2B682ULL,live.copy),walks?"":next?" - the next way":" - ended");
    if(walks){
        live.walks=live.way!=PACE;
        if(live.walks){known=live.way;still=false;}
        return;
    }
    if(next){go(next);return;}
    const bool none=live.way!=PACE && !known;
    stop();
    still|=none;
    g_cc_note=none?"The model in F5 stays still. Close F5 to see the walk.":"The preview model stayed still.";
}
void tick(){
    end_task();
    if(!live.mode)return;
    if(!g_cc.open || live.page!=g_cc.page || live.actor!=cc_pose_target() || g_now>=live.end ||
       !owned() || g_game_cut || g_cc.cmp || g_subj.cross || g_doll.mir || editor_pose::active.load()){
        stop();return;
    }
    if(!g_subj.tick)return;
    if(live.choice!=g_walk_pick){start(live.mode);return;}
    if(live.way!=PACE && !task()){stop();g_cc_note="Movement preview unavailable.";return;}
    const float speed=live.mode==1?1.f:2.f;
    vise::NativeCall n{};
    n.push_handle(live.copy);n.push_f32(speed);
    if(!call(blend,n)){stop();g_cc_note="Movement preview unavailable.";return;}
    if(!live.checked && g_now>=live.audit){
        vise::NativeCall q{};q.push_handle(live.copy);
        const float applied=call(readBlend,q)?q.return_f32():-1.f;
        live.checked=true;live.asked=speed;live.told=applied;
        logf("motion preview: requested %.1f, game reported %.2f",speed,applied);
        if(!g_cfg.walk_preview && !(applied>.05f)){stop();g_cc_note="The preview model stayed still.";}
    }
    if(g_cfg.walk_preview && live.mode && (!live.judged || live.way!=PACE))judge();
}
} // namespace motion_preview
