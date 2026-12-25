// 0.42.9, imported_turns: an imported character stands where the player stands and looks where the player looks (namespace visual,
// included by model_view.inc). The model is a person of its own, linked to the player with offset 0 and turn 0. The game keeps both in the
// link's record, places the model with them in every frame, and lets tasks of a linked person change them (0x20AE5E0 is one of those). In
// the log of a real game the model stood 0 to 0.003 m from the player, then a fight moved it, and it stayed 0.10 to 0.14 m away to the end:
// the look after the link in tick() acts above 1.5 m only and never compares the turn. Which routine did it is not known; the likely one is
// an answer of the model itself to the fight, because nothing kept it from having tasks. So: the model answers to nothing any more, and
// when its link still gets other numbers, it is linked anew. The log says what the numbers are with 0 as well.
namespace turned {
// The link's record of a thing: a look-up in the game's table by the thing's number, nothing is written.
const Site S_LINK{0x050ED6C0, {0xb8, 0x11, 0x05, 0x00, 0x00, 0x48, 0x8d, 0x15, 0xe4, 0x1c, 0xad, 0x05, 0xc4, 0xe2, 0x78, 0xf7, 0xc1, 0x4c, 0x69, 0xc0, 0x38, 0x02, 0x00, 0x00}};
// Where one of the game's tasks compares the offset (+0x50), writes it, and compares the turn (+0x60) in that record. At most 32 bytes: a
// longer list never counts as right (site_result). It had 35 up to the game of 25 December, so there this whole part stood still.
const Site S_NUMBERS{0x020AE633, {0xc5, 0xf8, 0x50, 0xd2, 0xf6, 0xd2, 0xf6, 0xc2, 0x07, 0x74, 0x0c, 0xc5, 0xf8, 0x29, 0x48, 0x50, 0x80, 0x88, 0x54, 0x01, 0x00, 0x00, 0x02, 0xc5, 0xf8, 0xc2, 0x48, 0x60, 0x04}};
constexpr uint64_t BLOCK_EVENTS=0x9268240B607556B2ULL,CAN_RAGDOLL=0xA95AB1D54ED7C88FULL;  // SET_BLOCKING_OF_NON_TEMPORARY_EVENTS, SET_PED_CAN_RAGDOLL
constexpr uint64_t IN_MELEE=0xE152AEA6B1DF64D3ULL;                                         // IS_PED_IN_MELEE_COMBAT
constexpr float FAR_MM=20.f,FAR_DEG=3.f;    // from here on it can be seen
constexpr unsigned TRIES=6,LINES=24;
struct Place {float at[4]{},turn[4]{0,0,0,1};};   // metres in the player's own axes, and a quaternion (x, y, z, w)
struct State {
    Place said{};               // the numbers of the last log line
    bool begun=false,known=false;   // known: they have been right once, from then on another number is the game's doing
    unsigned tries=0,lines=0,bodyLines=0;
    bool measured=false;        // the first look at the two bodies is in the log
    uint64_t next=0,good=0;
    bool crooked=false,wasCrooked=false;
} state;
void forget(){state={};}
bool ready(){
    static const bool ok=site_ok(S_LINK)&&site_ok(S_NUMBERS);
    return ok;
}
// WHY: for the log, when nothing can be read.
bool read(const View& v,Place& p,const char** why=nullptr){
    uint32_t id=0;uint8_t on=0;uintptr_t parent=0;
    const auto no=[&](const char* what){if(why)*why=what;return false;};
    if(!site_ok(S_LINK))return no("the look-up at +050ed6c0 is not what this version expects");
    if(!ready())return no("the place at +020ae633 is not what this version expects");
    if(!rd(v.model+0x9C,id))return no("the model has no number");
    const uintptr_t r=call_getter(g_base+S_LINK.rva,id);
    if(!r)return no("the game has no record of the link");
    if(!rd(r+0x10,parent)||parent!=v.source)return no("the record names another thing than the player");
    if(!rd(r+0x14C,on)||!on)return no("the record says that nothing hangs there");
    if(!rd(r+0x50,p.at)||!rd(r+0x60,p.turn))return no("the record cannot be read");
    const float* q=p.turn;
    const float n=q[0]*q[0]+q[1]*q[1]+q[2]*q[2]+q[3]*q[3];
    return std::isfinite(p.at[0]+p.at[1]+p.at[2])&&n>.9f&&n<1.1f?true:no("the record holds no turn");
}
float mm(const Place& a,const Place& b){
    const float x=a.at[0]-b.at[0],y=a.at[1]-b.at[1],z=a.at[2]-b.at[2];
    return 1000.f*std::sqrt(x*x+y*y+z*z);
}
float deg(const Place& a,const Place& b){
    float d=0;
    for(int i=0;i<4;++i)d+=a.turn[i]*b.turn[i];
    return 114.59156f*std::acos(std::min(1.f,std::abs(d)));
}
bool apart(const Place& a,const Place& b){return mm(a,b)>FAR_MM||deg(a,b)>FAR_DEG;}
// It is only there to be seen: it does not answer to what happens around it, does not fall and cannot be hurt.
void quiet(const View& v){
    if(!g_cfg.imported_turns)return;
    ent_call(BLOCK_EVENTS,v.copy,1);
    ent_call(CAN_RAGDOLL,v.copy,0);
    ent_call(nat::SET_ENTITY_INVINCIBLE,v.copy,1);
}
void look(View& v,uint64_t now){
    Place p;
    if(!v.linked)return;
    const Place right{};
    const char* why="";
    const bool got=read(v,p,&why);
    if(!state.begun){
        state.begun=true;
        if(got)logf("MODEL link: at the start %.0f mm and %.0f degrees off",mm(p,right),deg(p,right));
        else logf("MODEL link: its numbers cannot be read here: %s",why);
    }
    if(!got)return;
    const bool off=apart(p,right);
    if(!off)state.known=true;
    if(!state.known)return;
    if(state.lines<LINES&&apart(p,state.said)){
        ++state.lines;state.said=p;
        logf("MODEL link: the game %s, now %.0f mm and %.0f degrees off (player in a fight %d, model falls %d)%s",off?"moved it":"put it back",
             mm(p,right),deg(p,right),bs_q(IN_MELEE,v.player),bs_q(bsn::IS_PED_RAGDOLL,v.copy),state.lines==LINES?"; no more lines about this":"");
    }
    if(!off){
        if(!state.good)state.good=now;
        if(now-state.good>10000)state.tries=0;
        return;
    }
    state.good=0;
    if(!g_cfg.imported_turns||now<state.next)return;
    state.next=now+400;
    detach(v);v.linked=false;
    bs_clear_tasks(v.copy);
    quiet(v);
    // After six times in a row it stays without the link: tick() then places it itself, as it does when the game refuses the link.
    if(++state.tries<=TRIES&&moveCopy(v))v.linked=linkCopy(v);
    logf("MODEL link made anew, try %u, linked=%d",state.tries,int(v.linked));
}
// For the log only: how far the finished model is from the player's finished body, whatever the reason (the link, or a bone that is not
// copied). A line when it was so in two looks in a row, 0.7 seconds apart, and one when it is over.
void bodies(const View& v){
    StSkel a{},b{};
    StV4 p{},q{},r{},s{};
    if(state.bodyLines>=LINES||!site_ok(S_SKEL_WORLD_POS)||!site_ok(S_SKEL_WORLD_ROT)||!st_open(v.source,a)||!st_open(v.model,b))return;
    const auto id=st_bone_id("skel_pelvis");
    const int i=un_bone_idx(a.obj,id),j=un_bone_idx(b.obj,id);
    if(i<0||j<0||!st_world_pos(a.obj,i,p)||!st_world_pos(b.obj,j,q)||!st_world_rot(a.obj,i,r)||!st_world_rot(b.obj,j,s))return;
    const float away=1000.f*std::sqrt((q.x-p.x)*(q.x-p.x)+(q.y-p.y)*(q.y-p.y)+(q.z-p.z)*(q.z-p.z));
    const float turn=114.59156f*std::acos(std::min(1.f,std::abs(r.x*s.x+r.y*s.y+r.z*s.z+r.w*s.w)));
    if(!std::isfinite(away+turn))return;
    if(!state.measured){state.measured=true;logf("MODEL hips: first look, %.0f mm and %.0f degrees from the player's own",away,turn);}
    const bool now=turn>20.f||away>80.f,said=state.crooked;
    if(now==state.wasCrooked)state.crooked=now;
    state.wasCrooked=now;
    if(state.crooked==said)return;
    ++state.bodyLines;
    logf("MODEL body: %s the player's own, %.0f mm and %.0f degrees at the hips (player in a fight %d)%s",state.crooked?"stands apart from":"is on",away,turn,
         bs_q(IN_MELEE,v.player),state.bodyLines==LINES?"; no more lines about this":"");
}
}
