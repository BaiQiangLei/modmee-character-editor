// 0.42.9, imported_holds: what an imported character holds is drawn (namespace visual, included by model_view.inc).
// The model hides the player's own body with SET_ENTITY_VISIBLE(false). The game's own routine for that (0xB19CC0, place +0x1E0 of an
// entity's class) keeps one bit per part of the game that may hide something, draws the thing only while every bit is set, and takes the
// same bit away from everything that is attached to it. So the gun in the hand, its magazine, a holster, a phone and a bottle went with
// the body. Here the thing gets back exactly the bit that the hidden body lacks as well. What the game itself hides (a gun put away, a
// magazine that is out) lacks another bit too and stays hidden, and so does what a script had hidden before the body was (before()).
// 0.41 to 0.42.7 asked for the thing in the hand alone, with SET_ENTITY_VISIBLE, and nothing was to be seen: "reveal=1 visible=0".
//
// That was half of it: in the game of 25 December the gun stayed out of sight with imported_holds=1 too, without one line about it. It had
// come into the hand after the body was hidden, so it had that bit, and lacked another one. After every change
// of a body, and when a weapon comes into the hand, the game looks at everything the person holds (0x19F1CD0, one thing after the other in
// 0x19F1D30) and takes bit 4 away from it when the holder is not drawn; for a drawn holder it decides by itself what is seen of it (in the
// hand yes, put away no). So it is asked for exactly that look once more, and reads for this one call that the body is drawn. What it
// decides then is what the player would see without the model.
namespace held {
const Site S_SHOW{0x00B19CC0, {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x50, 0x45, 0x89, 0xce, 0x44, 0x89, 0xc3, 0x89, 0xd7, 0x48, 0x89}};
// where that routine makes a mask: lea rax,[its class], then "all bits set" at +8
const Site S_MASK{0x00B19D22, {0x48, 0x8d, 0x05, 0x07, 0xdd, 0x7c, 0x05, 0x49, 0x89, 0x07, 0x41, 0xc7, 0x47, 0x08, 0xff, 0xff, 0xff, 0xff}};
constexpr uint32_t MASK_CLASS=0x062E7A30;
const Site S_FIRST{0x04F99DA0, {0x48, 0x83, 0xec, 0x28, 0xe8, 0xa7, 0xc4, 0xe4, 0xff, 0x48, 0x85, 0xc0, 0x74, 0x09, 0x48, 0x8b, 0x40, 0x18, 0x48, 0x83}};
const Site S_NEXT{0x04F99DC0, {0x48, 0x83, 0xec, 0x28, 0xe8, 0x87, 0xc4, 0xe4, 0xff, 0x48, 0x85, 0xc0, 0x74, 0x09, 0x48, 0x8b, 0x40, 0x20, 0x48, 0x83}};
// the game's look at what a person holds; where it reads whether the holder is drawn; where it sets bit 4
const Site S_HOLDS{0x019F1CD0, {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x28, 0x48, 0x85, 0xc9, 0x74, 0x44, 0x8b, 0x89, 0x9c, 0x00, 0x00, 0x00, 0xe8, 0x37, 0xf8, 0x6e, 0x03}};
const Site S_HOLDER{0x019F1DF2, {0x40, 0x8a, 0x6b, 0x34, 0xe8, 0x75, 0xef, 0x0e, 0xff, 0x49, 0x89, 0xc6, 0x40, 0xf6, 0xc5, 0x01, 0x75, 0x19}};
const Site S_HOLD_BIT{0x019F1E3A, {0x48, 0x89, 0xf1, 0xba, 0x04, 0x00, 0x00, 0x00, 0x41, 0x89, 0xe8, 0x41, 0xb1, 0x01, 0xe8, 0xb3, 0x10, 0x1b, 0xff}};
constexpr uint32_t HOLD_BIT=1u<<4;
constexpr uint32_t SCRIPT_BIT=1u<<2;    // SET_ENTITY_VISIBLE; the hidden body lacks it, and with it all that hung on the body by then
constexpr uint8_t OBJECT=4;             // an entity's kind at +0x30: 2 a vehicle, 3 a person, 4 an object
constexpr unsigned LIMIT=12;            // so often one thing gets its bit back; after that the game means it
constexpr unsigned LINES=24;
bool ready(){
    static const bool ok=site_ok(S_SHOW)&&site_ok(S_MASK)&&site_ok(S_FIRST)&&site_ok(S_NEXT);
    return ok;
}
bool canAsk(){
    static const bool ok=site_ok(S_HOLDS)&&site_ok(S_HOLDER)&&site_ok(S_HOLD_BIT);
    return ok;
}
// The bits of a thing: all set when it has no mask yet. The mask is one of the notes that hang on an entity (list at +0x10).
bool mask(uintptr_t ent,uint32_t& bits){
    bits=~0u;
    uintptr_t node=0,note=0,kind=0;
    if(!rd(ent+0x10,node))return false;
    for(int i=0;i<64&&node;++i){
        if(!rd(node,note)||!rd(note,kind))return false;
        if(kind==g_base+MASK_CLASS)return rd(note+8,bits);
        if(!rd(node+8,node))return false;
    }
    return !node;
}
bool drawn(uintptr_t ent){uint32_t v=0;return rd(ent+0x34,v)&&(v&1);}
// The game's own routine, for this one bit, with everything that hangs on the thing (a magazine, a silencer) - as it was taken away. The
// bit of scripts goes through SET_ENTITY_VISIBLE, which calls the routine of the thing's own class with exactly that bit (0x2083150): a gun
// has another one at that place than a person, so the direct call below reached none ("gave back 00000004 (0)", 25 December).
bool give(uintptr_t ent,int bit){
    if(1u<<bit==SCRIPT_BIT)return visibility(entity_guid(ent),true);
    uintptr_t kind=0,show=0;
    if(!rd(ent,kind)||!rd(kind+0x1E0,show)||show!=g_base+S_SHOW.rva)return false;
    __try {
        reinterpret_cast<void (*)(uintptr_t,uint32_t,uint32_t,uint32_t)>(show)(ent,uint32_t(bit),1,1);
        return true;
    } __except(EXCEPTION_EXECUTE_HANDLER) {return false;}
}
// The game's own look at what the body holds, with the body's flag set for as long as it takes. The body stays hidden: its mask, which
// decides about it, is not touched.
bool flagged(uintptr_t body,bool on){
    uint8_t flags=0;
    return rd(body+0x34,flags)&&wr_byte(body+0x34,on?uint8_t(flags|1u):uint8_t(flags&~1u));
}
bool ask(uintptr_t body){
    if(drawn(body)||!flagged(body,true))return false;
    call_getter(g_base+S_HOLDS.rva,body);
    return flagged(body,false);
}
struct Thing {uintptr_t ent=0;uint32_t id=0;unsigned gives=0;bool seen=false,kept=false;};   // kept: hidden by a script before the body was
Thing things[24];
struct State {
    uint64_t next=0,until=0,last=0; // no look before this; looks go on until then; the last one
    uint32_t lacking=0,told=0;      // which things lacked bit 4 the last time; what the last line about all of them said
    unsigned asks=0,lines=0,asked=0; // looks that were needed, one after the other; lines about all of them, and about the looks
    bool begun=false,hides=false;
} state;
void forget(){for(auto& t:things)t={};state={};}
Thing* known(uintptr_t ent,uint32_t id){
    Thing* free=nullptr;
    for(auto& t:things){
        if(t.ent==ent&&t.id==id)return &t;
        if(!t.ent&&!free)free=&t;
    }
    if(free)*free={ent,id,0,false,false};
    return free;
}
// Right before the body is hidden. Later such a thing cannot be told from one that went with the body.
void before(const View& v){
    uint32_t body=~0u,id=0;
    if(!ready()||!mask(v.source,body)||!(body&SCRIPT_BIT)||!rd(v.source+0x9C,id))return;
    uintptr_t ent=call_getter(g_base+S_FIRST.rva,id);
    for(int i=0;i<32&&ent;++i){
        uint8_t kind=0;uint32_t bits=0,eid=0;
        if(!rd(ent+0x30,kind)||!rd(ent+0x9C,eid))break;
        if(ent!=v.model&&kind==OBJECT&&mask(ent,bits)&&!(bits&SCRIPT_BIT))if(Thing* t=known(ent,eid))t->kept=true;
        ent=call_getter(g_base+S_NEXT.rva,eid);
    }
}
uint32_t mix(uint32_t h,uint32_t v){return (h^v)*16777619u;}
// Which of them lack bit 4, as one number (0: none), and whether the thing in the hand is one of them.
uint32_t lackers(uintptr_t hand,bool& handLacks){
    uint32_t all=0,bits=0;handLacks=false;
    for(const auto& t:things)if(t.ent&&t.seen&&mask(t.ent,bits)&&(~bits&HOLD_BIT)){all^=mix(2166136261u,t.id)|1u;handLacks|=t.ent==hand;}
    return all;
}
uint32_t modelOf(uintptr_t ent){return ent?uint32_t(entity_model(entity_guid(ent))):0;}
// Looks at what is attached to the hidden player, and acts only when a thing lacks one of the two bits: when it came into the hand, when
// the game looked at the hands again, or was hidden anew.
void look(const View& v,uint64_t now){
    if(!state.begun){
        state.begun=true;
        logf("MODEL holds: %s%s",ready()?"what hangs on the player can be read":"cannot work here, a place of the game is not what this version expects",
             canAsk()?"":"; the game's own look at the hands is not what this version expects");
    }
    if(!ready())return;
    uint32_t body=~0u,id=0;
    if(drawn(v.source)||!mask(v.source,body)||!rd(v.source+0x9C,id))return;
    const uint32_t taken=~body&~HOLD_BIT;
    uint32_t all=mix(2166136261u,~body);
    char list[420]="";size_t used=0;
    for(auto& t:things)t.seen=false;
    uintptr_t ent=call_getter(g_base+S_FIRST.rva,id);
    for(int i=0;i<32&&ent;++i){
        uint8_t kind=0;uint32_t bits=0,eid=0;
        if(!rd(ent+0x30,kind)||!rd(ent+0x9C,eid))break;
        const bool masked=mask(ent,bits);
        Thing* t=ent!=v.model&&kind==OBJECT&&masked?known(ent,eid):nullptr;
        if(t){
            t->seen=true;
            const uint32_t lacks=~bits&taken&~(t->kept?SCRIPT_BIT:0u);
            if(lacks&&t->gives<LIMIT){
                const bool before=drawn(ent);
                int asked=0;
                for(int b=0;b<32;++b)if(lacks>>b&1)asked+=give(ent,b);
                uint32_t after=0;mask(ent,after);
                ++t->gives;
                logf("MODEL holds object %08x: lacked %08x, gave back %08x (%d), lacks %08x now, visible %d -> %d%s",modelOf(ent),
                     ~bits,lacks,asked,~after,int(before),int(drawn(ent)),t->gives==LIMIT?"; the game hides it again and again: left alone now":"");
                if(!asked)t->gives=LIMIT;
                mask(ent,bits);
            }
        }
        if(ent!=v.model&&state.lines<LINES){
            all=mix(mix(mix(all,eid),~bits),uint32_t(drawn(ent)));
            if(used+64<sizeof list)used+=size_t(snprintf(list+used,sizeof list-used," %08x (kind %u) lacks %08x, drawn %d;",modelOf(ent),kind,masked?~bits:0u,int(drawn(ent))));
        }
        ent=call_getter(g_base+S_NEXT.rva,eid);
    }
    for(auto& t:things)if(t.ent&&!t.seen)t={};
    if(all!=state.told&&state.lines<LINES){
        ++state.lines;state.told=all;
        logf("MODEL holds: the hidden body lacks %08x, on it hang:%s%s",~body,*list?list:" nothing",state.lines==LINES?" no more lines about this":"");
    }
    // Bit 4: the game decides. It is asked when something new lacks it and for a while after that, because the game changes its mind while the
    // arm goes up; for the weapon in the hand as long as it is not there. Ten times a second at most; a game that takes the bit away again
    // each time (LIMIT times without three seconds of rest) is asked once a second only. A look for a weapon that was put away, which leaves
    // it hidden, does not count.
    bool handLacks=false;
    uint32_t lacking=lackers(0,handLacks);
    if(!lacking){state.lacking=0;return;}
    if(!canAsk())return;
    const H prop=heldObject(v);
    uintptr_t hand=0;
    if(prop.valid())for(const auto& t:things)if(t.ent&&bs_same(entity_guid(t.ent),prop))hand=t.ent;
    lackers(hand,handLacks);
    if(now-state.last>3000)state.asks=0;
    const bool fresh=lacking!=state.lacking;
    if(fresh)state.until=now+1500;
    state.lacking=lacking;
    if((!fresh||state.asks>=LIMIT)&&now<state.next||!handLacks&&now>=state.until)return;
    const bool wanted=handLacks,before=hand&&drawn(hand),asked=ask(v.source),after=hand&&drawn(hand);
    state.lacking=lackers(hand,handLacks);
    if(wanted||state.lacking!=lacking)++state.asks;
    state.last=now;state.next=now+(state.asks>=LIMIT?1000:100);
    const bool hides=state.asks>=LIMIT&&!state.hides;
    if(hides||state.asked<LINES&&(after!=before||fresh)){
        ++state.asked;state.hides|=hides;
        uint32_t bits=~0u;if(hand)mask(hand,bits);
        logf("MODEL holds object %08x: the game's own look at the hands, as if the body were drawn (%d), it lacks %08x now, visible %d -> %d%s",modelOf(hand),
             int(asked),~bits,int(before),int(after),hides?"; the game hides it again and again: asked once a second from now on":"");
    }
}
}
