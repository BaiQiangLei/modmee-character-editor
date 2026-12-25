// The checks of tests/sleep_in.py.
// What of an outfit is worn in bed: these kinds, and nothing else of it.
bool for_night(int k){return (k>=0&&k<=14)||k==16||k==29;}
bool upper(int k){return (k>=0&&k<=9)||k==29;}
bool lower(int k){return (k>=7&&k<=14)||k==29;}
bool any(const List& l,bool(*f)(int)){return std::any_of(l.begin(),l.end(),[&](Item i){return f(wd_kind_of(i.h));});}
struct Case{const char* name;std::vector<int> kinds;};
int main(int,char** argv){
    g_dir=argv[1];
    std::filesystem::create_directories(g_dir/"modmee_saved");
    for(int s:{1,2}){
        pool[s].resize(WD_N);
        for(const auto& p:wd::PIECES)
            if(p.cat<WD_N&&p.name&&wd_fits(p,s)&&wd_kind_of(p.h)==p.cat&&pool[s][p.cat].size()<12&&!wd_needs_state({p.h,WD_BASE}))pool[s][p.cat].push_back(wd_catalog_item(p.h));
    }
    const Item BRIEFS{0x8211522f,WD_BASE};  // the one pair of briefs the game's shops have for a man
    check(wd_kind_of(BRIEFS.h)==13&&wd_find(BRIEFS.h),"a man's briefs are in the catalogue");
    const List HERS={{0x62d2e13b,7},{0x94dc8fc6,8}},HIS=[&]{return List{piece(2,0,3),piece(2,11,2)};}();
    check(wd_kind_of(HERS[0].h)==0&&wd_kind_of(HERS[1].h)==11,"the game's bed clothes: a top and shorts");
    int nights=0;
    for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON})for(uint32_t head:{0u,LOOK_HEAD}){
        const int sex=who==PERSCHAR_LUCIA?1:2;
        const List& bed=who==PERSCHAR_LUCIA?HERS:HIS;
        const std::string name=who==PERSCHAR_LUCIA?"Lucia: ":"Jason: ";
        Night b;
        // Nothing chosen: the bed as it always was. Every other night is compared with this one.
        none();g_cfg.sleep_in=false;b.start(who,head,bed);b.run(20);
        const List before=on_body;const int requests=b.requests,changes=b.changes,puts=applied;
        g_cfg.sleep_in=true;b.start(who,head,bed);b.run(20);
        check(on_body==before&&b.requests==requests&&b.changes==changes&&applied==puts&&!logged("sleeps in"),name+"nothing chosen: every list, request and change is as before");
        check(cloth(on_body)==cloth(bed)&&held==0&&cut_asked==0,name+"nothing chosen: the game's own bed clothes, no file read, nobody held in memory");
        const List skin=rest(before);
        // Each kind of outfit, saved with shoes, a hat, a bag, a watch and glasses too.
        std::vector<Case> cases={{"underwear only",sex==1?std::vector<int>{6,13}:std::vector<int>{13}},{"a top only",{1}},{"trousers only",{10}},{"shorts and socks",{11,16}},
                                 {"a hoodie and trousers",{3,10}},{"a whole street outfit",{1,4,10,16}}};
        if(sex==1){cases.push_back({"a dress",{8}});cases.push_back({"a bodysuit",{7}});cases.push_back({"a bra and leggings",{6,14}});}
        else cases.push_back({"a coverall",{9}});
        for(const auto& c:cases){
            if(std::any_of(c.kinds.begin(),c.kinds.end(),[&](int k){return pool[sex][k].empty();}))continue;
            none();List want;std::string rows;
            for(int k:c.kinds){const Item i=sex==2&&k==13?BRIEFS:piece(sex,k,nights+k);want.push_back(i);rows+=row(k,{i});}
            for(int k:{15,17,27,23,20})if(!pool[sex][k].empty())rows+=row(k,{piece(sex,k,1)});
            const int n=save(sex,rows);
            check(sleep_in::choose(n)==1,name+c.name+": it can be chosen");
            b.start(who,head,bed);b.run(20);++nights;
            const List got=cloth(on_body);
            const std::string at=name+c.name+" (head "+std::to_string(head!=0)+"): ";
            bool all=true;for(auto i:want)all=all&&contains(got,i.h);
            check(all,at+"the outfit chosen for bed is worn, not only the game's own:"+text(got));
            if(!new_source)continue;
            for(auto i:got){
                const bool game=contains(bed,i.h),mine=contains(want,i.h);
                check(mine||game,at+"nothing else is worn:"+text({i}));
                check(for_night(wd_kind_of(i.h)),at+"no shoes, hat, bag, watch or glasses in bed:"+text({i}));
            }
            const bool up=any(want,upper),low=any(want,lower);
            for(auto i:bed){
                const int k=wd_kind_of(i.h);
                const bool stays=(upper(k)&&!lower(k)&&!up)||(lower(k)&&!upper(k)&&!low);
                check(contains(got,i.h)==stays,at+"the game's piece stays only where the outfit has nothing:"+text({i}));
            }
            check(any(got,lower)&&(sex==2&&!any(bed,upper)?true:any(got,upper)),at+"no half of the body is bare");
            check(rest(on_body)==skin,at+"head, body and hair are the same as in the game's own bed clothes");
            for(auto i:on_body)check(!in(zt::CHILD_ITEMS,i.h),at+"no child's piece");
            check(story_ok(who,on_body),at+"the body is whole");
            check(b.changes<=8&&applied<=4&&logged("sleeps in: ")==1&&!logged("keeps the game's own"),at+"a few changes at the start, one line in the log: "+std::to_string(b.changes)+" "+std::to_string(applied));
            const int was=b.changes;b.run(60);
            check(b.changes==was,at+"quiet for another minute");
            // the same scene dresses once more
            b.ask(b.wants());b.run(5);
            check(cloth(on_body)==got&&b.changes-was<=6,at+"another request of the scene settles the same way");
            // copies of the character in the scene: in the game's bed clothes they get the chosen ones, in others not
            List copy=body(who,b.own_head,{STOCK,story_body::base});for(auto i:bed)copy.push_back(i);
            check(cloth(gt_copy_want(who,copy))==got,at+"a copy in the game's bed clothes gets the same");
            GtRegs r;r.rcx=500;
            if(head)check(activity_answer(&r,who,0,true,copy)&&r.given&&cloth(ours(r.given)->want)==got,at+"also in the game's own call");
            copy=body(who,b.own_head,{STOCK,story_body::base});for(auto i:{piece(sex,4,5),piece(sex,10,7),piece(sex,15,4)})copy.push_back(i);r.given=nullptr;
            check(cloth(gt_copy_want(who,copy))!=got&&!activity_answer(&r,who,0,true,copy)&&!r.given,at+"a copy in a street outfit does not");
            // a street outfit is never answered with the bed's
            const int gave=given;b.ask(copy);check(given==gave,at+"a street outfit goes on as the game asked");
            // F5's profile line
            FILE* f=tmpfile();sleep_in::write(f);rewind(f);char line[80]={};check(fgets(line,sizeof line,f)&&!strncmp(line,"sleepsin ",9),"a line of the profile");fclose(f);
            const auto pick=sleep_in::g_pick;sleep_in::forget();check(!sleep_in::g_pick.n&&sleep_in::read(line)&&sleep_in::g_pick.n==pick.n&&sleep_in::g_pick.fp==pick.fp,"and read back the same");
        }
        if(!new_source)break;
        // The shower is not a bed.
        none();int n=save(sex,row(1,{piece(sex,1,3)})+row(10,{piece(sex,10,3)}));sleep_in::choose(n);
        g_cfg.sleep_in=false;b.start(who,head,bed,ShowerOutfit::key);b.run(5);const List shower=on_body;
        g_cfg.sleep_in=true;b.start(who,head,bed,ShowerOutfit::key);b.run(5);
        check(on_body==shower&&!logged("sleeps in"),name+"the shower's outfit is left alone");
        // What cannot be worn: the game's own, one line, the reason for F5, and quiet.
        const auto refused_night=[&](const char* what,const char* why){
            b.start(who,head,bed);b.run(30);
            check(cloth(on_body)==cloth(bed)&&rest(on_body)==skin,name+what+": the game's own bed clothes stay on"+text(cloth(on_body)));
            check(!strcmp(sleep_in::g_why,why)&&logged("keeps the game's own bed clothes")==1,name+what+": the reason, once: "+sleep_in::g_why);
            const int was=b.changes;b.run(30);check(b.changes==was&&b.changes<=16,name+what+": then quiet, "+std::to_string(b.changes));
            BedView v;sleep_in::row(v);check(v.rows.size()==2&&v.rows[1].text==why,name+what+": F5 says it");
        };
        std::filesystem::remove(su_outfit_file(n));su_outfits_scan(true);refused_night("the file is gone",sleep_in::GONE);
        none();n=save(sex,row(1,{piece(sex,1,3)}));sleep_in::choose(n);save(sex,row(4,{piece(sex,4,3)}),n);refused_night("another outfit under the number",sleep_in::GONE);
        none();n=save(3-sex,row(1,{piece(3-sex,1,3)}));sleep_in::choose(n);refused_night("the other body's outfit",sleep_in::BODY);
        g_body=3-sex;none();n=save(sex,row(1,{piece(sex,1,3)}));sleep_in::choose(n);refused_night("the look's body is of the other sex",sleep_in::BODY);g_body=0;
        none();n=save(sex,row(15,{piece(sex,15,3)})+row(17,{piece(sex,17,3)}));check(sleep_in::choose(n)==-1,name+"shoes and a hat alone cannot be chosen");
        {uint32_t fp=su_outfit_listed(n);sleep_in::g_pick={n,fp};refused_night("shoes and a hat alone, from an older file",sleep_in::NONE);}
        for(auto g:{Game::No,Game::Short,Game::Late}){
            none();const List mine={piece(sex,1,3),piece(sex,10,3)};n=save(sex,row(1,{mine[0]})+row(10,{mine[1]}));sleep_in::choose(n);
            game=g,refused=mine;refused_night(g==Game::No?"the game cannot make it":g==Game::Short?"the game leaves a piece out":"the game does not know it",sleep_in::KEPT);
            game=Game::Takes,refused.clear();
        }
        // A little late is no refusal.
        {none();const List mine={piece(sex,1,3),piece(sex,10,3)};n=save(sex,row(1,{mine[0]})+row(10,{mine[1]}));sleep_in::choose(n);
        game=Game::Late,refused=mine;b.start(who,head,bed);known_at=g_now+0.6;b.run(10);game=Game::Takes,refused.clear();
        check(contains(on_body,mine[0].h)&&contains(on_body,mine[1].h)&&!logged("keeps the game's own"),name+"known to the game after half a second: worn");}
        // People's own pieces: their owner is not in memory yet.
        {none();const List mine={piece(sex,1,3),piece(sex,10,3)};n=save(sex,row(1,{mine[0]})+row(10,{mine[1]}));sleep_in::choose(n);
        in_memory=0;b.start(who,head,bed);b.run(12);check(cloth(on_body)==cloth(bed)&&!logged("keeps the game's own")&&held>10&&held<40,name+"while its owner is on the way: the game's own, asked for twice a second");
        in_memory=1;b.run(3);check(contains(on_body,mine[0].h)&&contains(on_body,mine[1].h)&&logged("sleeps in: ")==1,name+"then the outfit, without another request of the game");}
        // The two switches.
        g_cfg.sleep_look=false;b.start(who,head,bed);b.run(5);check(logged("nothing changes while sleep_look=0")>0&&!contains(on_body,piece(sex,1,3).h),name+"sleep_look=0: the game's own, and the log says why");g_cfg.sleep_look=true;
        g_cfg.sleep_in=false;b.start(who,head,bed);b.run(5);check(cloth(on_body)==cloth(bed),name+"sleep_in=0: the game's own");
        {BedView v;sleep_in::row(v);sleep_in::more(v,n);check(v.rows.empty(),name+"sleep_in=0: no row");}g_cfg.sleep_in=true;
        // Another character's choice is not this one's.
        g_cc_who=who==PERSCHAR_LUCIA?PERSCHAR_JASON:PERSCHAR_LUCIA;check(!sleep_in::chosen(who),name+"a choice counts for the character whose profile is loaded");g_cc_who=who;
        // It never takes turns with the game: a request that differs each time ends with the game's own.
        b.start(who,head,bed);for(int k=0;k<600;++k){b.frame();if(k%6==0&&contains(on_body,piece(sex,1,3).h)){List l=rest(on_body);for(auto i:bed)l.push_back(i);l.back().v=100+uint32_t(k);slot_items=bed;b.ask(l);}}
        check(cloth(on_body).size()==bed.size()&&logged("keeps the game's own")==1,name+"taken off again and again: the game's own stays, one line");
    }
    if(new_source){  // ---- F5: the row, MORE, Replace and Remove
        for(uint32_t who:{PERSCHAR_LUCIA,PERSCHAR_JASON}){
            const int sex=who==PERSCHAR_LUCIA?1:2;g_who_played=g_cc_who=who;none();lowest+=40;
            const std::string title=who==PERSCHAR_LUCIA?"Lucia sleeps in":"Jason sleeps in";
            const auto shown=[&]{BedView v;sleep_in::row(v);return v.rows.empty()?std::string("-"):v.rows[0].text+" = "+v.rows[0].value+(v.rows.size()>1?" ! "+v.rows[1].text:"");};
            check(shown()==title+" = The game's own","the row says what it is now: "+shown());
            dirty=false;sleep_in::next();check(g_cc_note.rfind("No outfit is saved",0)==0&&!dirty,"no outfit saved: a sentence, nothing changes");
            const int shoes=save(sex,row(15,{piece(sex,15,1)}));sleep_in::next();check(g_cc_note.rfind("None of the saved outfits",0)==0&&!sleep_in::g_pick.n,"only shoes saved: a sentence");
            const int other=save(3-sex,row(1,{piece(3-sex,1,1)}));
            const int a=save(sex,row(1,{piece(sex,1,1)}),0,"Soft"),c=save(sex,row(10,{piece(sex,10,1)}),0,"A name that is much longer than the row has room for");
            (void)shoes;(void)other;
            sleep_in::next();check(sleep_in::g_pick.n==a&&dirty&&shown()==title+" = Outfit "+std::to_string(a)+": Soft","the first one for this body: "+shown());
            sleep_in::next();check(sleep_in::g_pick.n==c&&shown().size()<90&&shown().find("...")!=std::string::npos,"the next one: "+shown());
            sleep_in::next();check(!sleep_in::g_pick.n&&shown()==title+" = The game's own","then the game's own again");
            const auto mark=[&](int n){BedView v;sleep_in::more(v,n);return v.rows.at(0).text+" "+v.rows[0].value+" "+std::to_string(v.rows[0].arg);};
            check(mark(a)=="Sleep in this outfit off 6","MORE: off");sleep_in::only(a);check(sleep_in::g_pick.n==a&&mark(a)=="Sleep in this outfit on 6"&&mark(c)=="Sleep in this outfit off 6","MORE: this one");
            sleep_in::only(a);check(!sleep_in::g_pick.n,"MORE again: the game's own");
            sleep_in::only(shoes);check(!sleep_in::g_pick.n&&g_cc_note.rfind("This outfit has nothing",0)==0,"MORE of shoes only: a sentence");
            sleep_in::only(999);check(!sleep_in::g_pick.n&&g_cc_note.rfind("This outfit could not be read",0)==0,"an outfit that is not there: a sentence");
            // Replace keeps the choice, a file changed behind F5's back does not, Remove sets it back
            sleep_in::only(a);WearSet w;w.kinds[1]={piece(sex,1,2)};
            check(su_outfit_write_over(a,w,sex,"Soft")&&sleep_in::g_pick.n==a&&sleep_in::g_pick.fp==su_outfit_listed(a)&&shown().find("!")==std::string::npos,"Replace: still the one for bed: "+shown()+" / "+g_cc_note);
            save(sex,row(4,{piece(sex,4,1)}),a);check(shown().find("! "+std::string(sleep_in::GONE))!=std::string::npos,"changed by somebody else: the row says so");
            sleep_in::only(c);su_outfit_del(a);check(sleep_in::g_pick.n==c,"removing another one changes nothing");
            dirty=false;su_outfit_del(c);check(!sleep_in::g_pick.n&&dirty&&shown()==title+" = The game's own","removing the chosen one: the game's own again");
            // not for a person of the world, nor while one is edited
            g_pe.on=true;check(shown()=="-","no row for a person");g_pe.on=false;g_npc_browse=true;check(shown()=="-","no row on the people's pages");g_npc_browse=false;
            g_cc_who=77;check(shown()=="-"&&!sleep_in::chosen(77),"no row for anybody else");g_cc_who=who;
        }
        for(const char* bad:{"sleepsin","sleepsin ","sleepsin x y","sleepsin -3 12345678","sleepsin 0 12345678","sleepsin 5","sleepsin 5 0","sleepsin 100000 12345678","size 1.0"}){
            sleep_in::forget();sleep_in::read(bad);check(!sleep_in::g_pick.n,std::string("a damaged line chooses nothing: ")+bad);}
        check(!sleep_in::read("size 1.0")&&sleep_in::read("sleepsin 5 1234abcd")&&sleep_in::g_pick.n==5,"only its own line");
        FILE* f=tmpfile();sleep_in::forget();sleep_in::write(f);check(ftell(f)==0,"nothing chosen: no line in the profile, the file is the same as before");fclose(f);
    }
    if(failed){printf("FAIL %d of %d checks\n",failed,failed+passed);return 1;}
    printf("PASS what they wear in bed: %d checks, %d nights\n",passed,nights);
}
