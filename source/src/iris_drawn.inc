// With which material does the game draw somebody's eyes? (0.42.5, #135: Jason.) Part of iris_surface.inc, namespace surface.
//
// "4/4 readback 1" says that our texture is loaded and stands on the three materials of the eye piece. It does not say that the
// game draws with them: in two runs Jason's own eyes showed no colour in any picture while every line said 4/4. But the game
// notes it: with every draw it writes the number of the running frame beside the words of the material it uses (0x4da8bd0), and
// its setter gives a material that was drawn new words with 0 there (0x4f669b0, 0xf9f00). So that number moves on exactly the
// materials that are drawn. Read out of the game's program; in the game test of 0.42.5 (24 December 2026) the notes came as expected.
// They said that the game draws Jason's eyes with our copy and never with the model's own: eye_follow had nothing to do, and the
// picture stayed grey-blue all the same. So the cause of #135 is somewhere else.
// 0.42.6: the facts also name the item and the picture the piece was built from, every other piece of the actor that has an iris
// at all (until then only one with one of our two textures was named), and with eye_facts=1 the numbers of the material.
// Everything here only reads, except take() and give_back() (modmee.ini: eye_follow, off until a picture proves it).
constexpr uintptr_t DRAW_STAMP=0x4da8c3f, FRAME_NO=0xa9437ac;
bool stamps_known() {
    return pool::sig(DRAW_STAMP,{0x48,0x8b,0x03,0x48,0x8b,0x00,0x8b,0x0d,0x61,0xab,0xb9,0x05,0x49,0x8b,0x17,0x0f,0xb6,0x00,
                                 0xc1,0xe0,0x04,0x48,0x89,0x4c,0x02,0x08});
}
uint32_t frame_no() { return at<uint32_t>(IRIS_AT(FRAME_NO)); }
// `later`: frames that were already on their way when the colour went on do not count.
bool drawn_since(const Material& m,uint32_t frame,int later) {
    const auto n=at<uint32_t>(m.stamp);
    return n && int32_t(n-frame)>=later;
}

// A material the eye piece of an actor can be drawn with.
struct Place {
    Material m;
    uintptr_t holder=0, group=0, mesh=0;  // holder: where the pointer to the group stands
    char level='A';
    bool own=false;     // the model's own one, taken for a row without a group. Everybody who wears this model shares it
    bool copy=false;    // stands only in the list the game draws from (+0x48), not in the one it builds (+0x30)
    bool second=false;  // stands only in the handler's second look (+0x158)
};
std::vector<Place> places(uintptr_t dh,uint32_t item) {
    std::vector<Place> out;
    uintptr_t first=0;
    for (unsigned side:{0x150u,0x158u}) {
        const auto data=ptr(dh+side), list=ptr(data+32);
        const auto n=at<uint32_t>(data+28);
        if (!data || data==first || !list || n>128 || n>at<uint32_t>(data+24)) continue;
        first=data;
        for (unsigned i=0;i<n;++i) {
            if (own_eyes::plain(at<uint32_t>(list+272*i+16))!=item) continue;
            for (unsigned off:{48u,72u}) {
                const auto rows=ptr(data+off);
                if (!rows || at<uint32_t>(data+off-4)<=i || at<uint32_t>(data+off-8)<=i) continue;
                for (unsigned k=0;k<3;++k) {
                    const auto row=rows+i*(off==48?80:96)+k*24, mesh=ptr(row);
                    if (!mesh) continue;
                    for (const bool own:{false,true}) {
                        Place p;
                        p.holder=own?mesh+16:row+8;
                        p.group=ptr(p.holder);
                        if (!material_of(p.group,p.m)) continue;
                        if (std::any_of(out.begin(),out.end(),[&](const Place& o){return o.m.par==p.m.par;})) continue;
                        p.mesh=mesh; p.level=char('A'+k); p.own=own || p.group==ptr(mesh+16);
                        p.copy=off==72; p.second=side==0x158;
                        out.push_back(p);
                    }
                }
            }
        }
    }
    return out;
}

// What a colour is called in the log, and its two textures.
struct Colour {
    const char* who="player";
    int rgb=-1;
    uint64_t map=0;
    uintptr_t stock=0, entry=0;
    std::string text() const { return std::string(who)+" "+hex6(uint32_t(rgb)); }
};

// The materials that are not the actor's own copy and got our texture all the same, and what was on them.
struct Taken {
    uintptr_t holder=0, group=0;
    Material m;
    uint64_t map=0;
    uintptr_t stock=0, is=0;
    bool there() const {
        return ptr(holder)==group && ptr(ptr(group+16))==m.sh && ptr(m.sh+16)==m.par && ptr(m.par+32)==(TAG|is);
    }
};
std::vector<Taken> g_taken;
bool take(const Place& p,const Colour& c) {
    auto old=std::find_if(g_taken.begin(),g_taken.end(),[&](const Taken& t){return t.m.par==p.m.par;});
    if (old!=g_taken.end() && !old->there()) { g_taken.erase(old); old=g_taken.end(); }  // (another model stands there now)
    if (p.m.entry==c.entry) return old!=g_taken.end();
    // Only the game's own texture of these eyes is replaced, or what we put there ourselves. Anything else is not ours to touch.
    if (old==g_taken.end() ? p.m.entry!=c.stock : old->stock!=c.stock || p.m.entry!=old->is) return false;
    if (pool::g_fault || !assign(p.m,p.m.entry,c.entry)) return false;
    if (old!=g_taken.end()) { old->is=c.entry; return true; }
    g_taken.push_back({p.holder,p.group,p.m,c.map,c.stock,c.entry});
    return true;
}
// A colour comes off: the game's texture goes back on every material it stood on beside the actor's own copy. When that texture
// is not loaded any more ours stays (the material itself holds it), and the next colour or the next look takes it from there.
void give_back(uintptr_t entry) {
    for (auto i=g_taken.begin();i!=g_taken.end();) {
        if (i->is!=entry) { ++i; continue; }
        const bool there=i->there();
        const bool back=there && !pool::g_fault && tex::read(i->map).entry==i->stock && assign(i->m,i->is,i->stock);
        if (there && !back) { ++i; continue; }
        i=g_taken.erase(i);
    }
}

// What is known about a colour that is on: does the game draw with it?
struct Shown {
    uint32_t frame=0;     // the game's frame when the colour went on; 0: this game does not say what it draws
    double since=0;
    enum { open, ours, both, other } is=open;  // ours: only with our colour. both: with another material too. other: only with that
    bool follow=false;    // it stands on that other material too
    bool waited=false;    // said that nothing of these eyes was drawn so far
    bool facts=false;     // written for this colour
};
uint32_t g_elsewhere=0;   // the eye piece whose colour had to go on another material: the next one goes there at once
int g_facts_written=0;
constexpr int FACTS_MOST=2, FACTS_ASKED=8;

const char* texture_name(uintptr_t e,const Colour& c) { return e==c.entry?"ours":e==c.stock?"the game's":e?"another":"none"; }
// The slot of an effect that holds an iris, or -1: no eye.
int iris_slot(uintptr_t eff) {
    const auto defs=ptr(eff+80);
    for (unsigned d=0, n=at<uint8_t>(eff+4);d<n && d<128;++d)
        if (at<uint32_t>(defs+16*d)==0xc8e8c282 && at<uint8_t>(defs+16*d+12)==0) return at<uint16_t>(defs+16*d+8);
    return -1;
}
// The numbers of a material, by name: read the way the game reads one (0x5269b13).
std::vector<std::pair<uint32_t,float>> numbers(uintptr_t sh) {
    std::vector<std::pair<uint32_t,float>> out;
    const auto object=ptr(sh), eff=ptr(object), defs=ptr(eff+80), table=ptr(object+0xc88);
    if (!defs || !table) return out;
    const auto rows=table+24*at<uint16_t>(table)+12;
    for (unsigned d=0, n=at<uint8_t>(eff+4);d<n && d<128;++d) {
        if (at<uint8_t>(defs+16*d+12)!=3) continue;
        const auto block=ptr(ptr(sh+8)+8*at<uint16_t>(defs+16*d+8));
        float v=0;
        if (block && rd(block+at<uint16_t>(rows+24*at<uint16_t>(defs+16*d+10)),v)) out.push_back({at<uint32_t>(defs+16*d),v});
    }
    return out;
}
// Everything the log needs to say why a colour is not seen: every material of the eyes with the frame of its last draw, their
// switches, other pieces and other actors with the same texture. Read once, at most 2 times in a start (8 with eye_facts=1).
void write_facts(const Eye& eye,const Colour& c,const Shown& v,const char* why) {
    if (g_facts_written>=(g_cfg.eye_facts?FACTS_ASKED:FACTS_MOST)) return;
    ++g_facts_written;
    const auto t=c.text();
    const auto now=frame_no();
    const auto look=eye.appearance;
    logf("IRIS facts %d: %s item %08x, %s. Frame %u, the colour went on at %u. Actor %llx handler %llx looks %llx %llx, piece %u of %u, game's texture %llx refs %u, ours %llx refs %u",
         g_facts_written,t.c_str(),eye.item,why,now,v.frame,(unsigned long long)eye.ped,(unsigned long long)eye.dh,(unsigned long long)ptr(eye.dh+0x150),
         (unsigned long long)ptr(eye.dh+0x158),eye.index,at<uint32_t>(look+28),(unsigned long long)c.stock,unsigned(tex::read(c.map).refs),
         (unsigned long long)c.entry,unsigned(at<uint16_t>(c.entry+8)));
    const auto material=[&](const Place& p,const char* of) {
        const auto eff=ptr(ptr(p.m.sh));
        const unsigned blocks=at<uint8_t>(eff);
        std::string constants;
        for (unsigned b=0;b<blocks && b<4;++b) constants+=" "+std::to_string(at<uint32_t>(p.m.desc+16*b+8));
        logf("IRIS facts %d: %s %c %s%s%s mesh %llx group %llx shader %llx effect %llx, drawn in frame %u (constants%s), word %x, texture %s",
             g_facts_written,of,p.level,p.own?"model's own":"own copy",p.copy?", only in the drawn list":"",p.second?", second look":"",
             (unsigned long long)p.mesh,(unsigned long long)p.group,(unsigned long long)p.m.sh,(unsigned long long)eff,at<uint32_t>(p.m.stamp),
             constants.c_str(),p.m.id,texture_name(p.m.entry,c));
    };
    for (const auto& p:places(eye.dh,eye.item)) material(p,"eyes");
    for (unsigned off:{48u,72u}) {
        const auto rows=ptr(look+off), row=rows+eye.index*(off==48?80:96);
        if (!rows) continue;
        logf("IRIS facts %d: %s groups %llx %llx %llx switches %02x %02x, more to draw %llx",g_facts_written,off==48?"built row":"drawn row",
             (unsigned long long)ptr(row+8),(unsigned long long)ptr(row+32),(unsigned long long)ptr(row+56),at<uint8_t>(row+74),at<uint8_t>(row+75),
             (unsigned long long)(off==48?0:ptr(row+80)));
        for (unsigned k=0;k<3;++k) {  // (as it stands there, also when it is not laid out as known)
            const auto group=ptr(ptr(row+k*24)+16), sh=ptr(ptr(group+16)), par=ptr(sh+16);
            Material m;
            if (material_of(group,m)) continue;
            logf("IRIS facts %d: %s %c model's own group %llx is not as known: %u shaders, shader %llx, slot 4 %llx, words %llx",g_facts_written,off==48?"built row":"drawn row",
                 char('A'+k),(unsigned long long)group,at<uint16_t>(group+24),(unsigned long long)sh,(unsigned long long)ptr(par+32),(unsigned long long)ptr(sh+48));
        }
    }
    // What the piece was built from: the item the game holds there, the picture that item names and the one in the game's own
    // record of the piece. The material can hold another one by now: that is all a colour changes without jason_eyes.
    {
        const auto entry=ptr(look+32)+272*eye.index, records=ptr(eye.dh+0x300), record=records?records+0x80*eye.index:0;
        logf("IRIS facts %d: built from item %08x with picture %016llx, in its record: %s; layers %llx, use %02x, buffer %u, flags %02x %02x, options %x, state %x; look %.2f, merged %u",
             g_facts_written,at<uint32_t>(entry+16),(unsigned long long)at<uint64_t>(ptr(entry+0x60)),texture_name(ptr(record)&~TAG,c),(unsigned long long)ptr(entry+8),
             at<uint8_t>(entry+0x26),at<uint8_t>(record+0x74),at<uint8_t>(record+0x5c),at<uint8_t>(record+0x61),at<uint32_t>(eye.dh+0x318+4*eye.index),
             at<uint32_t>(eye.dh+0x418+4*eye.index),double(at<float>(look+80)),at<uint32_t>(look+0x170));
    }
    const auto piece=ptr(look+16)+16*eye.index;
    logf("IRIS facts %d: piece switches %02x %02x, left out %d, look %02x",g_facts_written,at<uint8_t>(piece+10),at<uint8_t>(piece+11),
         int(at<uint32_t>(look+0x38c+4*(eye.index/32))>>(eye.index%32)&1),at<uint8_t>(look+84));
    // Every texture of the first material: does another of its slots hold the game's one?
    {
        const auto& m=eye.m[0];
        const auto eff=ptr(ptr(m.sh)), defs=ptr(eff+80), map=ptr(eff+8);
        std::string all;
        for (unsigned d=0, n=at<uint8_t>(eff+4);d<n && d<64;++d) {
            if (at<uint8_t>(defs+16*d+12)!=0) continue;
            const unsigned slot=at<uint16_t>(defs+16*d+8), word=at<uint8_t>(map+slot);
            const auto held=ptr(m.par+8*slot);
            char b[96];
            snprintf(b,sizeof b," %u:%08x word %u=%x %s",slot,at<uint32_t>(defs+16*d),word,word==0xff?0u:at<uint32_t>(m.words+4*word),
                     held&TAG?texture_name(held&~TAG,c):held?"fixed":"none");
            all+=b;
        }
        logf("IRIS facts %d: slots%s",g_facts_written,all.c_str());
    }
    // The numbers of the nearest one: colours and strengths. Only when asked for, to hold two actors against each other.
    if (g_cfg.eye_facts) {
        std::string all;
        int n=0;
        const auto flush=[&] { if (!all.empty()) logf("IRIS facts %d: numbers%s",g_facts_written,all.c_str()); all.clear(); };
        for (const auto& [name,value]:numbers(eye.m[2].sh)) {
            char b[40];
            snprintf(b,sizeof b," %08x=%.4g",name,double(value));
            all+=b;
            if (++n%12==0) flush();
        }
        flush();
    }
    // Other pieces of the same actor: every one that has an iris at all, whatever is on it, and every one that carries one of
    // the two textures. Two irises in one place, and the game shows the one Modmee does not know: this is where it would stand.
    int said=0, irises=0;
    std::vector<uintptr_t> seen;
    std::vector<std::pair<uintptr_t,int>> effects;
    for (const auto whole:{look,ptr(eye.dh+0x158)}) for (unsigned off:{48u,72u}) for (unsigned i=0, n=at<uint32_t>(whole+28);i<n && i<128;++i) {
        const auto rows=ptr(whole+off), entry=ptr(whole+32)+272*i;
        if (!rows || at<uint32_t>(whole+off-4)<=i || own_eyes::plain(at<uint32_t>(entry+16))==eye.item) continue;
        for (unsigned k=0;k<3;++k) for (const bool own:{false,true}) {
            const auto row=rows+i*(off==48?80:96)+k*24, group=ptr(own?ptr(row)+16:row+8), shaders=ptr(group+16);
            for (unsigned s=0, m=at<uint16_t>(group+24);s<m && s<16;++s) {
                const auto sh=ptr(shaders+8*s), par=ptr(sh+16), eff=ptr(ptr(sh));
                if (!par || !eff || std::find(seen.begin(),seen.end(),par)!=seen.end()) continue;
                seen.push_back(par);
                auto known=std::find_if(effects.begin(),effects.end(),[&](const auto& e){return e.first==eff;});
                if (known==effects.end()) known=effects.insert(effects.end(),{eff,iris_slot(eff)});
                const int iris=known->second;
                irises+=iris>=0;
                for (int slot=0, most=std::clamp(iris+1,8,64);slot<most;++slot) {
                    const auto held=ptr(par+8*slot), e=held&~TAG;
                    if (!(slot==iris || ((held&TAG) && e && (e==c.stock || e==c.entry))) || said>=12) continue;
                    ++said;
                    logf("IRIS facts %d: also on piece %u item %08x %c %s shader %u slot %u: %s%s, drawn in frame %u",g_facts_written,i,at<uint32_t>(entry+16),
                         char('A'+k),own?"model's own":"own copy",s,slot,texture_name(e,c),slot==iris?", AN IRIS OF ITS OWN":"",
                         at<uint32_t>(ptr(sh+48)+16*at<uint8_t>(eff)+8));
                }
            }
        }
    }
    if (!irises) logf("IRIS facts %d: no other piece of this actor has an iris (%zu materials read)",g_facts_written,seen.size());
    // Everybody else with these eyes, or with eyes in the same place, whose material was drawn since.
    said=0;
    visit_ped_pool([&](const RawPool&,size_t,uint32_t,uintptr_t p,uint64_t) {
        if (p==eye.ped || said>=12) return;
        const auto dh=ptr(p+40), data=ptr(dh+0x150), pieces=ptr(data+32);
        const auto n=at<uint32_t>(data+28);
        if (!data || !pieces || n>128) return;
        for (unsigned i=0;i<n && said<12;++i) {
            const auto item=at<uint32_t>(pieces+272*i+16);
            if (own_eyes::plain(item)!=eye.item && at<uint32_t>(pieces+272*i+28)!=story_body::face) continue;
            for (const auto& q:places(dh,own_eyes::plain(item))) {
                if (!drawn_since(q.m,v.frame,0) || said>=12) continue;
                ++said;
                char b[96];
                snprintf(b,sizeof b,"actor %llx (%s) item %08x",(unsigned long long)p,p==real_player_ptr()?"the played one":p==cc_doll_ptr()?"F5's copy":"somebody else",item);
                material(q,b);
            }
        }
    });
}

// Asked at every look at a colour that is on, until there is an answer. true: not sure yet, look again soon.
bool look_at_screen(Shown& v,const Eye& eye,const Colour& c) {
    if (!v.frame) return false;
    const double after=g_now-v.since;
    if (v.is==Shown::ours && !v.facts && g_cfg.eye_facts && after>=0.5) v.facts=true, write_facts(eye,c,v,"it is drawn");
    if (v.is!=Shown::open && !v.follow) return false;
    const auto all=places(eye.dh,eye.item);
    const auto follow=[&] {
        int n=0;
        for (const auto& p:all) if (std::none_of(std::begin(eye.m),std::end(eye.m),[&](const Material& m){return m.par==p.m.par;})) n+=take(p,c);
        return n;
    };
    if (v.follow) follow();  // (F5's copy gave the game's texture back, or another detail level came into memory)
    if (v.is!=Shown::open) return false;
    if (after<0.4 || int32_t(frame_no()-v.frame)<8) return true;  // (pictures that were already on their way)
    // Both can mean two things: somebody else wears this model, or a shadow is drawn with ours and the face with the other one.
    bool ours=false, other=false, takes=false;
    for (const auto& p:all) {
        if (p.m.entry==c.entry) ours|=drawn_since(p.m,v.frame,0);
        else if (drawn_since(p.m,v.frame,4)) other=true, takes|=p.m.entry==c.stock;
    }
    const auto t=c.text();
    if (other) {
        if (!v.facts) v.facts=true, write_facts(eye,c,v,ours?"the game draws another material as well":"the game draws another material");
        if (g_cfg.eye_follow && !v.follow && takes) if (const int n=follow()) {
            v={}; v.follow=true; v.frame=frame_no(); v.since=g_now; g_elsewhere=eye.item;
            logf("IRIS: %s: the game draws these eyes with the model's own material%s, the colour goes there too (%d)",t.c_str(),ours?" as well":"",n);
            return true;
        }
        v.is=ours?Shown::both:Shown::other;
        const auto also=v.follow?", also after the model's own one got it":"";
        if (ours) logf("IRIS: %s is drawn, and another material of these eyes too%s: whether it shows is not known",t.c_str(),also);
        else logf("IRIS: %s is bound but NOT drawn: the game draws these eyes with another material%s",t.c_str(),also);
        return false;
    }
    if (ours) {
        v.is=Shown::ours;
        logf("IRIS: %s is drawn (frame %u, on since %u)%s",t.c_str(),frame_no(),v.frame,v.follow?", with the model's own material":"");
        return false;
    }
    if (after>=3 && !v.waited) {
        v.waited=true;
        logf("IRIS: %s: nothing of these eyes was drawn for 3 s, whether it shows is not known",t.c_str());
        if (!v.facts) v.facts=true, write_facts(eye,c,v,"nothing of these eyes was drawn");
    }
    return false;
}
// The colour went on: from here on the frames count.
void goes_on(Shown& v,const Eye& eye,const Colour& c) {
    v={};
    v.since=g_now;
    if (stamps_known()) v.frame=frame_no();
    if (!v.frame || !g_cfg.eye_follow || g_elsewhere!=eye.item) return;
    for (const auto& p:places(eye.dh,eye.item))
        if (std::none_of(std::begin(eye.m),std::end(eye.m),[&](const Material& m){return m.par==p.m.par;}) && take(p,c)) v.follow=true;
}
