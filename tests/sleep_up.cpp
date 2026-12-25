// The checks of tests/sleep_up.py.
constexpr uint32_t STREET=0x9d26590d;
struct Morning:Night{
    int whole=0;double worn_at=-1;  // since when the clothes of the day are on, from the slot's change
    List asks_for(const List& clothes)const{List l=body(who,own_head,{STOCK,story_body::base});for(auto i:clothes)l.push_back(i);return l;}
    void tick(uint32_t id){
        g_now+=1./60;land();
        g_shower.observe(who,player,g_load_over_gen,g_now,id);
        activity_tick(who,player,id);
        bed_up_tick(who,player,id);
        if(g_gt_pend>=0){  // gt_tick: what waits goes on, unless the game dressed them since
            if(queued_at==g_story_dresses){++ups;on_body=g_gt_outs[size_t(g_gt_pend)].want;}
            g_gt_pend=-1;
        }
    }
    struct Way{
        double ask=-0.067;     // the street clothes, seconds from the slot's change (above 9: never)
        double again=0.17;     // once more, made of what is worn then
        double late=0;         // what the game puts on in the morning lands that much later
        double quiet=0.3;      // since the bed's script asked last (within 0.5 s of that Modmee does not look at the outfit again)
        double black=9;        // a black screen is over
        bool screen=false;     // it was a real loading screen
        double sleep=5;
        double back=99;        // into bed again
        double f5=99;
    };
    void morning(const Way& w,const List& kept,const List& later={}){
        worn_at=-1;ups=0;noted=0;
        const List bed=slot_items;
        run(w.sleep);
        lag=w.late;
        bool asked=false,second=false,dark=false;
        for(double t=-w.quiet;t<6;t+=1./60){
            if(!asked&&t>=w.ask){asked=true;ask(asks_for(g_street));}
            if(!dark&&t>=w.black){dark=true;++g_load_over_gen;g_load_had_screen=w.screen;}
            if(!second&&t>=w.again){second=true;ask(later.empty()?on_body:asks_for(later));}
            if(t>=w.f5)g_cc.open=true;
            const bool bedded=t<0||t>=w.back;
            slot_items=bedded?bed:kept;
            tick(bedded?slot:STREET);
            if(t>=0&&worn_at<0&&cloth(on_body)==cloth(later.empty()?g_street:later))worn_at=t;
        }
        g_cc.open=false;g_load_had_screen=false;slot_items=bed;landing.clear();lag=0;
    }
};
int main(int,char** argv){
    g_dir=argv[1];
    std::filesystem::create_directories(g_dir/"modmee_saved");
    for(int s:{1,2}){
        pool[s].resize(WD_N);
        for(const auto& p:wd::PIECES)
            if(p.cat<WD_N&&p.name&&wd_fits(p,s)&&wd_kind_of(p.h)==p.cat&&pool[s][p.cat].size()<12&&!wd_needs_state({p.h,WD_BASE}))pool[s][p.cat].push_back(wd_catalog_item(p.h));
    }
    int mornings=0;
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(uint32_t head:{0u,LOOK_HEAD}){
        const int sex=who==PERSCHAR_LUCIA?1:2;
        const std::string name=std::string(who==PERSCHAR_LUCIA?"Lucia":"Jason")+(head?" in a whole look: ":": ");
        const List BED=who==PERSCHAR_LUCIA?List{{0x62d2e13b,7},{0x94dc8fc6,8}}:List{piece(2,0,3),piece(2,11,2)};
        g_street={piece(sex,1,5),piece(sex,10,4),piece(sex,15,2)};look_on=head!=0;
        const Item top=piece(sex,1,1),shorts=piece(sex,11,1);
        // (a whole look's own body comes back by its machine, which is not in this rig: only the clothes count there)
        const auto same=[&](const Morning& m,const List& want){return cloth(on_body)==cloth(want)&&(head||rest(on_body)==rest(m.asks_for({})))&&m.worn_at>=0;};
        const auto told=[&](const Morning& m,const std::string& what){
            char b[80];snprintf(b,sizeof b," (on after %.2f s, %d of ours)",m.worn_at,ups);return name+what+b+", worn"+text(cloth(on_body));};
        g_cfg.sleep_in=true;none();
        const int n=save(sex,row(1,{top})+row(11,{shorts}));
        Morning m;
        const auto night=[&]{none();save(sex,row(1,{top})+row(11,{shorts}),n);check(sleep_in::choose(n)!=0,name+"the outfit is chosen");m.start(who,head,BED);};
        // The mornings of players' logs, and the kit's: every distance, and the dress calls land at once or a moment later
        for(double quiet:{0.3,1.2})for(double late:{0.,0.03,0.06})for(double ask:{-0.136,-0.101,-0.067,-0.045,-0.037,-0.019})for(double again:{0.019,0.149,0.202,0.5,1.22}){
            night();
            char b[160];snprintf(b,sizeof b,"%.1f s after the bed's last request, asked %.0f ms before the slot, again after %.0f ms, landing after %.0f ms",quiet,-ask*1000,again*1000,late*1000);
            m.run(1);
            check(contains(cloth(on_body),top.h)&&contains(cloth(on_body),shorts.h),name+"in bed in the chosen outfit");
            m.morning({.ask=ask,.again=again,.late=late,.quiet=quiet},g_street);++mornings;
            check(same(m,g_street),told(m,b));
            check(m.worn_at>=0&&m.worn_at<2.0,told(m,std::string(b)+": in the first two seconds"));
            check(ups<=1,told(m,std::string(b)+": put on at most once"));
            check(cloth(g_gt_game[who].pieces)==cloth(g_street),name+b+": the night's clothes are never kept as the game's outfit");
            check(!sleep_in::g_up.who,name+b+": and it is over");
        }
        // A black screen in between: over a tick before the slot goes, with it, or a little later
        for(double black:{-0.02,0.,0.05})for(double late:{0.,0.03}){
            night();m.morning({.ask=-0.12,.again=0.7,.late=late,.black=black},g_street);++mornings;
            char b[80];snprintf(b,sizeof b,"a black screen, over at %.0f ms, landing after %.0f ms",black*1000,late*1000);
            check(same(m,g_street),told(m,b));check(ups<=1,told(m,std::string(b)+": put on at most once"));
        }
        // The game never asked before the slot went: what it keeps for the day
        night();m.morning({.ask=99,.again=0.17},g_street);++mornings;
        check(same(m,g_street),told(m,"no request before the slot: what the game keeps for the day"));
        check(ups==1,told(m,"no request before the slot: put on once"));
        // (none of its pieces is one of the night's: an outfit that shares one, and is neither the game's last word for the day nor
        // in its slot, counts as the night's clothes in the first moments after the bed)
        const auto none_of=[&](int k,int from){Item p=piece(sex,k,from);while(p.h==top.h||p.h==shorts.h||contains(g_street,p.h))p=piece(sex,k,++from);return p;};
        const List other={none_of(1,7),none_of(10,6),none_of(15,4)};
        night();m.morning({.ask=99,.again=99},other);++mornings;
        check(cloth(on_body)==cloth(other),told(m,"another outfit in the slot by the morning: that one"));
        // The day's own shirt and trousers were chosen for bed: the shoes come back
        none();save(sex,row(1,{g_street[0]})+row(10,{g_street[1]}),n);sleep_in::choose(n);m.start(who,head,BED);
        m.morning({},g_street);++mornings;
        check(same(m,g_street),told(m,"the day's own clothes chosen: the shoes come back"));
        // The chosen outfit has the day's shirt
        none();save(sex,row(1,{g_street[0]})+row(11,{shorts}),n);sleep_in::choose(n);m.start(who,head,BED);
        m.morning({},g_street);++mornings;
        check(same(m,g_street),told(m,"the day's shirt and other shorts chosen"));
        // A real new outfit right after the bed is the game's word
        night();m.morning({.again=0.17},other,other);++mornings;
        check(cloth(on_body)==cloth(other),told(m,"the game wants another outfit in the moment after the bed: that one"));
        night();m.morning({.again=0.6},other,other);++mornings;
        check(cloth(on_body)==cloth(other),told(m,"the game wants another outfit after the bed: that one"));
        check(cloth(g_gt_game[who].pieces)==cloth(other),name+"and it is kept as the game's outfit");
        // Back into bed, and F5 opened: nothing of ours in between
        night();m.morning({.again=99,.back=0.2},g_street);++mornings;
        check(contains(cloth(on_body),top.h)&&!sleep_in::g_up.over,told(m,"back into bed after 0.2 s: the chosen outfit again"));
        night();const int before=applied;m.morning({.ask=99,.again=99,.f5=0.1},g_street);++mornings;
        check(!ups&&!sleep_in::g_up.who,told(m,"F5 opened while getting up: nothing is put on")+std::to_string(applied-before));
        // Nothing chosen, and sleep_in=0: every request, every change and every moment as it was
        std::vector<std::string> seen[2];
        for(int off:{0,1}){
            none();g_cfg.sleep_in=!off;m.start(who,head,BED);
            for(double again:{0.019,0.17,1.22}){
                m.morning({.again=again},g_street);++mornings;
                char b[80];snprintf(b,sizeof b,"%.4f %d %d %d %d",m.worn_at,m.requests,applied,ups,noted);
                seen[off].push_back(b+text(cloth(on_body)));
                check(!ups&&!noted&&!sleep_in::g_up.who&&!logged("sleeps in: "),name+"nothing chosen: nothing of ours in the morning");
                m.start(who,head,BED);
            }
        }
        check(seen[0]==seen[1],name+"nothing chosen is as sleep_in=0");
        g_cfg.sleep_in=true;
    }
    printf("sleep up: %d mornings, %d checks passed, %d failed\n",mornings,passed,failed);
    return failed!=0;
}
