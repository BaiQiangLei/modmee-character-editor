// Same script events, view, renderer, WIC and worker, but the panel executable
// reads synthetic pages only. No external actions, clipboard or game.
static int fits_test(){
    CoInitializeEx(nullptr,COINIT_MULTITHREADED);
    struct Stop { ~Stop(){gf::close();gtafits::shutdown();su_free();CoUninitialize();} } stop;
    g_dir=std::filesystem::temp_directory_path()/L"fits-panel";
    std::filesystem::create_directories(g_dir);
    {std::error_code ec;std::filesystem::remove_all(g_dir/"modmee_saved",ec);std::filesystem::remove(g_dir/"modmee_gtafits_stars.txt",ec);}
    gf::g_photo_cache.clear();
    gf::load_stars(true);
    g_cc.open=true;g_cc.page=P_WD-3;g_cc_who=g_who_played=PERSCHAR_JASON;
    g_cfg.enabled=false;g_cfg.f5_session_yield=false;g_not_offered_read=true;
    g_wd_slots_done=true;g_wd_read=std::size(wd::PIECES);g_wd_kits.resize(g_wd_read);
    for(size_t i=0;i<g_wd_read;++i){
        auto& p=wd::PIECES[i];
        g_wd_kits[i].items={p.h};g_wd_slot[p.h]=p.cat+1;
    }
    auto& w=g_ccw;w=CcWin{};w.W=1920;w.H=1080;w.s=1;g_su_still=true;
    auto& v=w.v;
    unsigned ver=1;
    auto build=[&]{v={};cc_build(v);v.ver=++ver;};
    auto draw=[&](const wchar_t* path){
        build();return su_render(v,w,w.W,w.H)&&su_save_png(path);
    };
    auto find=[&](int act,int arg=-1){
        for(int i=0;i<int(v.rows.size());++i)if(v.rows[i].act==act&&(arg<0||v.rows[i].arg==arg))return i;
        return -1;
    };
    auto click=[&](int act,int arg=-1,int chip=-1){
        build();int i=find(act,arg);if(i<0)return false;
        CcEv e{editor_input::Press,i};if(!e.bind(v)||!e.matches_row(v))return false;
        auto row=v.rows[i];g_cc.sel=i;cc_press(row,chip);return true;
    };
    auto wait=[&](){
        for(int i=0;i<500;++i){build();if(!gf::ui.loading)return gf::ui.error.empty();Sleep(4);}
        return false;
    };
#define CHECK_FITS(x) do{if(!(x)){printf("FAIL line %d %s note=%s error=%s lead=%d count=%d\n",__LINE__,#x,g_cc_note.c_str(),gf::ui.error.c_str(),gf::lead(),gf::count());return 201;}}while(0)
    puts("F5 build");
    build();CHECK_FITS(find(mgs::ui::Open)>=0&&find(gf::Open)>=0);
    CHECK_FITS(click(gf::Open)&&wait()&&gf::ui.cards.size()==36);
    CHECK_FITS(cc_has_search(v));
    auto beforeSearch=v.rows[find(gf::Select,0)];
    g_cc.search="blue";build();
    CHECK_FITS(gf::ui.hits.size()==7&&find(gf::Select,7)>=0&&find(gf::Select,0)<0);
    cc_press(beforeSearch,-1);CHECK_FITS(gf::ui.detail.empty());
    for(int i=0;i<500&&!gf::ui.cards[8].photo;++i){Sleep(5);build();}
    g_cc.sel=find(gf::Select,7);
    CHECK_FITS(gf::ui.cards[8].photo&&draw(L"search.png"));
    CHECK_FITS(click(gf::Page,1)&&click(gf::Select,15)&&wait()&&!cc_has_search(v));
    CHECK_FITS(click(gf::Back));build();
    CHECK_FITS(gf::ui.page==1&&g_cc.search=="blue"&&find(gf::Select,15)>=0);
    g_cc.search="nothing";build();
    CHECK_FITS(gf::ui.page==0&&gf::ui.hits.empty()&&find(gf::Page)<0&&find(gf::Select)<0);
    g_cc.search.clear();build();CHECK_FITS(gf::ui.hits.size()==36);
    g_cc.search="street";build();
    CHECK_FITS(click(gf::Refresh)&&wait()&&g_cc.search.empty());
    g_cc.search="blues";build();
    CHECK_FITS(click(gf::Filter,0,1)&&wait()&&gf::ui.cards.size()==48);
    CHECK_FITS(g_cc.search.empty());
    g_cc.search="WeAr 47";build();CHECK_FITS(find(gf::Select,47)>=0);
    puts("PASS cross-page search, clear, no matches, stale press, review focus, Back, refresh and filter reset");
    CHECK_FITS(click(gf::Filter,0,2)&&wait()&&gf::ui.cards.size()==48);
    CHECK_FITS(click(gf::Filter,0,0)&&wait()&&gf::ui.cards.size()==36);
    CHECK_FITS(click(gf::Page,1)&&click(gf::Page,2));
    for(int i=0;i<500;++i){build();if(gf::ui.cards[15].photo&&gf::ui.cards[14].photo&&gf::ui.cards[12].photo)break;Sleep(5);}
    CHECK_FITS(gf::ui.cards[12].photo&&gf::ui.cards[14].photo&&gf::ui.cards[15].photo);
    g_cc.sel=find(gf::Select,15);
    CHECK_FITS(draw(L"gallery.png")&&w.scroll>0);
    auto original=g_wear.kinds;int scroll=w.scroll,sel=v.sel;
    CHECK_FITS(click(gf::Select,15)&&wait()&&gf::ui.outfit.id=="3015"&&gf::count()==7);
    CHECK_FITS(gf::ui.picks.at(4).adapted && wd_arg_item(gf::ui.picks.at(4).arg).h==0x1cd3f55fu);
    CHECK_FITS(gf::resolve({"Unknown",0},1,1).arg<0);
    CHECK_FITS(gf::resolve({"Wrong label",0x8bf724a7u},1,1).arg<0);
    CHECK_FITS(draw(L"jason.png")&&g_wear.kinds==original&&g_cc_undo.empty());
    auto stale=v.rows[find(gf::Try)];
    CHECK_FITS(click(gf::Toggle,1));cc_press(stale,-1);CHECK_FITS(g_wear.kinds==original&&gf::count()==6);
    CHECK_FITS(click(gf::Toggle,1));
    auto old=g_wd_slot[0x8bf724a7u];g_wd_slot[0x8bf724a7u]=12;
    CHECK_FITS(click(gf::Try)&&g_wear.kinds==original&&g_cc_undo.empty());
    g_wd_slot[0x8bf724a7u]=old;gf::match();
    CHECK_FITS(click(gf::Try)&&g_cc_undo.size()==1&&g_wear.kinds.size()==7);
    auto jason=g_wear.kinds;
    cc_undo(false);CHECK_FITS(g_wear.kinds==original);
    cc_undo(true);CHECK_FITS(g_wear.kinds==jason);
    cc_undo(false);CHECK_FITS(g_wear.kinds==original);
    CHECK_FITS(click(gf::Back)&&draw(L"returned.png")&&gf::ui.page==2&&w.scroll==scroll&&v.sel==sel);
    printf("PASS gallery, filters, JPEG/PNG/WebP, Jason 7, stale events, same-slot rejection, undo redo, scroll %d\n",scroll);
    CHECK_FITS(click(gf::Page,3)&&click(gf::Select,19)&&wait());
    CHECK_FITS(!gf::compatible()&&find(gf::Try)<0&&draw(L"wrong-lead.png"));
    g_cc_who=g_who_played=PERSCHAR_LUCIA;
    CHECK_FITS(draw(L"lucia.png")&&gf::ui.outfit.id=="3019"&&gf::count()==4);
    CHECK_FITS(gf::ui.picks[6].arg>=0 && gf::ui.picks[1].conflict && gf::ui.picks[3].conflict);
    CHECK_FITS(click(gf::Toggle,1)&&click(gf::Toggle,2)&&!gf::ui.picks[1].chosen&&click(gf::Toggle,3)&&gf::count()==6);
    CHECK_FITS(g_wear.kinds==original && g_cc_undo.empty());
    build();g_cc.sel=find(gf::Try);
    CHECK_FITS(draw(L"selection.png")&&click(gf::Try)&&gf::ui.prompt&&g_wear.kinds==original&&g_cc_undo.empty());
    CHECK_FITS(click(gf::ApplyPrompt)&&g_wear.kinds.size()==6&&g_cc_undo.size()==1);
    CHECK_FITS(g_wear.kinds.at(12).front().h==0x3421f55b&&g_wear.kinds.at(15).front().h==0x536c21f7&&g_wear.kinds.at(31).front().h==0x990817b3u);
    cc_undo(false);CHECK_FITS(g_wear.kinds==original);
    puts("PASS Lucia hair + conflict selection through the copy prompt");
    g_cc_who=g_who_played=PERSCHAR_JASON;
    gf::request("3021");
    CHECK_FITS(wait());
    CHECK_FITS(gf::ui.outfit.id=="3021"&&gf::ui.picks.size()==10&&gf::count()==10);
    CHECK_FITS(find(gf::Cat,gf::CAT_OUTFIT)>=0&&find(gf::Cat,gf::CAT_HAIR)>=0&&find(gf::Cat,gf::CAT_MAKEUP)>=0&&
               find(gf::Cat,gf::CAT_TATTOOS)>=0&&find(gf::Cat,gf::CAT_N)>=0);
    auto mixed=g_wear.kinds;
    CHECK_FITS(click(gf::Try)&&gf::ui.prompt&&g_wear.kinds==mixed&&g_cc_undo.empty());
    build();
    CHECK_FITS(find(gf::PromptToggle,gf::CAT_OUTFIT)>=0&&find(gf::PromptToggle,gf::CAT_HAIR)>=0&&
               find(gf::PromptToggle,gf::CAT_MAKEUP)>=0&&find(gf::PromptToggle,gf::CAT_TATTOOS)>=0);
    CHECK_FITS(draw(L"prompt.png"));
    CHECK_FITS(click(gf::PromptToggle,gf::CAT_HAIR,1)&&!gf::ui.inc[gf::CAT_HAIR]);
    CHECK_FITS(click(gf::ApplyPrompt)&&!gf::ui.prompt&&g_wear.kinds.count(31)==0&&g_wear.kinds.count(32)==0&&
               g_wear.kinds.count(36)&&g_wear.kinds.count(37)&&g_wear.kinds.count(38)&&g_wear.kinds.at(38).size()==2&&
               g_wear.kinds.count(0)&&g_wear.kinds.count(17)&&g_wear.kinds.count(39));
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits outfit, makeup, tattoos");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    g_cc_hair.t[0].on=true;
    CHECK_FITS(click(gf::Cat,gf::CAT_HAIR)&&g_wear.kinds.size()==3&&g_wear.kinds.count(31)&&
               g_wear.kinds.count(32)&&g_wear.kinds.count(33)&&!g_cc_hair.any());
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits hair");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    CHECK_FITS(click(gf::Cat,gf::CAT_MAKEUP)&&g_wear.kinds.size()==2&&g_wear.kinds.count(36)&&g_wear.kinds.count(37));
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits makeup");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    CHECK_FITS(click(gf::Cat,gf::CAT_TATTOOS)&&g_wear.kinds.size()==1&&g_wear.kinds.count(38)&&g_wear.kinds.at(38).size()==2);
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits tattoos");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    CHECK_FITS(click(gf::Cat,gf::CAT_OUTFIT)&&g_wear.kinds.size()==3&&g_wear.kinds.count(0)&&g_wear.kinds.count(17)&&g_wear.kinds.count(39));
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits outfit");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    CHECK_FITS(click(gf::Cat,gf::CAT_N)&&g_wear.kinds.size()==9&&g_wear.kinds.at(38).size()==2);
    CHECK_FITS(g_cc_undo.size()==1&&g_cc_undo.back().what=="GTAFits everything");
    cc_undo(false);CHECK_FITS(g_wear.kinds==mixed);
    CHECK_FITS(click(gf::Try)&&gf::ui.prompt&&click(gf::PromptBack)&&!gf::ui.prompt);
    puts("PASS hair, makeup, tattoos, stackables, category buttons and copy prompt");
    // Clean the selected categories before copying; bra (6) and underwear (13) survive every path.
    g_wear={};
    g_wear.kinds[4]={{0x0C6BC76FU,0}};   // old jacket, not in 3021
    g_wear.kinds[10]={{0x51A9C1BEU,0}};  // old pants, not in 3021
    g_wear.kinds[20]={{0x614A7A58U,0}};  // old glasses, not in 3021
    g_wear.kinds[41]={{0x83675BCEU,0}};  // old chest hair, not in 3021
    g_wear.kinds[36]={{0x1B3FCBDDU,0}};  // old makeup, replaced by 3021
    g_wear.kinds[6]={{0x9F022EE9U,0}};   // old bra, kept (3021 has a shirt but no bra)
    g_wear.kinds[13]={{0xA0BB721BU,0}};  // old underwear, kept (3021 has no underwear)
    auto seeded=g_wear.kinds;
    gf::request("3021");CHECK_FITS(wait());
    CHECK_FITS(click(gf::Cat,gf::CAT_HAIR)&&g_wear.kinds.at(41).empty()&&
               g_wear.kinds.at(4)==seeded.at(4)&&g_wear.kinds.at(10)==seeded.at(10)&&
               g_wear.kinds.at(6)==seeded.at(6)&&g_wear.kinds.at(13)==seeded.at(13)&&
               g_wear.kinds.at(31).front().h==0xb54c9127u&&g_wear.kinds.at(32).front().h==0x1f0805bfu&&
               g_wear.kinds.at(33).front().h==0x24cdc4d4u);
    CHECK_FITS(g_cc_undo.back().what=="GTAFits hair");
    cc_undo(false);CHECK_FITS(g_wear.kinds==seeded);
    CHECK_FITS(click(gf::Cat,gf::CAT_N)&&g_wear.kinds.at(4).empty()&&
               g_wear.kinds.at(20).empty()&&g_wear.kinds.at(41).empty()&&
               g_wear.kinds.at(36).front().h==0xd7286217u&&g_wear.kinds.at(37).front().h==0x11cf6789u&&
               g_wear.kinds.at(0).front().h==0x8bf724a7u&&g_wear.kinds.at(38).size()==2);
    // 3021 has no lower-body or footwear pieces: cleaning must not strip the seeded pants/bra/underwear.
    CHECK_FITS(g_wear.kinds.at(10)==seeded.at(10)&&g_wear.kinds.at(6)==seeded.at(6)&&g_wear.kinds.at(13)==seeded.at(13));
    CHECK_FITS(g_cc_undo.back().what=="GTAFits everything");
    cc_undo(false);CHECK_FITS(g_wear.kinds==seeded);
    // Seeded pants/shoes/socks/underwear survive opening the feed, backing out with Back/Close
    // (Escape path) without applying, and a Copy everything that supplies no lower-body pieces.
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};  // pants
    g_wear.kinds[15]={{0xE202D665U,0}};  // shoes
    g_wear.kinds[16]={{0x12510F45U,0}};  // socks
    g_wear.kinds[13]={{0xA0BB721BU,0}};  // underwear
    g_wear.kinds[6]={{0x9F022EE9U,0}};   // bra
    g_wear.kinds[4]={{0x0C6BC76FU,0}};   // old jacket, cleaned by an outfit copy
    auto seededLower=g_wear.kinds;
    gf::request("3021");CHECK_FITS(wait());
    CHECK_FITS(click(gf::Back)&&g_wear.kinds==seededLower);
    gf::request("3021");CHECK_FITS(wait());
    CHECK_FITS(click(gf::Cat,gf::CAT_OUTFIT)&&g_wear.kinds.at(10)==seededLower.at(10)&&
               g_wear.kinds.at(15)==seededLower.at(15)&&g_wear.kinds.at(16)==seededLower.at(16)&&
               g_wear.kinds.at(13)==seededLower.at(13)&&g_wear.kinds.at(6)==seededLower.at(6)&&
               g_wear.kinds.at(4).empty());
    // Backing out of the review/feed or closing the editor keeps the lower body intact.
    CHECK_FITS(click(gf::Back)&&click(gf::Close)&&!gf::ui.open&&g_wear.kinds.at(10)==seededLower.at(10)&&
               g_wear.kinds.at(15)==seededLower.at(15)&&g_wear.kinds.at(16)==seededLower.at(16));
    CHECK_FITS(click(gf::Open)&&wait());
    gf::close();CHECK_FITS(g_wear.kinds.at(10)==seededLower.at(10)&&g_wear.kinds.at(15)==seededLower.at(15)&&
               g_wear.kinds.at(16)==seededLower.at(16)&&g_wear.kinds.at(13)==seededLower.at(13)&&
               g_wear.kinds.at(6)==seededLower.at(6));
    cc_undo(false);CHECK_FITS(g_wear.kinds==seededLower);
    CHECK_FITS(click(gf::Open)&&wait());
    // Actual Escape/editor-close path: the Escape handler calls g_wd_close_fit.take(true) then
    // cc_toggle(). Seed pants/shorts/shoes/socks/underwear/bra, copy 3021 (which supplies no
    // lower-body pieces) with an active fitting/preview, close through cc_toggle(), and verify
    // the lower body survives both the finish restore and Undo.
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};  // pants
    g_wear.kinds[11]={{0x591711D9U,0}};  // shorts
    g_wear.kinds[15]={{0xE202D665U,0}};  // shoes
    g_wear.kinds[16]={{0x12510F45U,0}};  // socks
    g_wear.kinds[13]={{0xA0BB721BU,0}};  // underwear
    g_wear.kinds[6]={{0x9F022EE9U,0}};   // bra
    g_wear.kinds[4]={{0x0C6BC76FU,0}};   // old jacket, cleaned by the copy
    auto escapeLower=g_wear.kinds;
    auto escapeBefore=g_wear;
    gf::request("3021");CHECK_FITS(wait());
    CHECK_FITS(click(gf::Cat,gf::CAT_N));
    auto copiedEscape=g_wear;
    CHECK_FITS(copiedEscape.kinds.at(10)==escapeLower.at(10)&&copiedEscape.kinds.at(11)==escapeLower.at(11)&&
               copiedEscape.kinds.at(15)==escapeLower.at(15)&&copiedEscape.kinds.at(16)==escapeLower.at(16)&&
               copiedEscape.kinds.at(13)==escapeLower.at(13)&&copiedEscape.kinds.at(6)==escapeLower.at(6)&&
               copiedEscape.kinds.at(4).empty()&&copiedEscape.kinds.at(0).size()==1);
    // The real click leaves g_wd_fitting active when a stand-in exists. The panel harness has no
    // game actor to read back, so restore that active fitting state with the same pre-copy snapshot.
    g_subj=Subj{};
    g_subj.on=true;g_subj.tick=true;g_subj.ptr=0x5100;g_subj.who=g_cc_who;g_subj.real_who=g_cc_who;
    g_wd_fitting=WdFitting{};
    g_wd_fitting.actor=g_subj.ptr;g_wd_fitting.who=g_cc_who;g_wd_fitting.load=g_load_over_gen;g_wd_fitting.gen=g_wd_gen;
    g_wd_fitting.before.who=g_cc_who;g_wd_fitting.before.set=escapeBefore;
    g_wd_fitting.selected=g_wear;
    CHECK_FITS(g_wd_fitting.current());
    // The state a first Escape leaves when the close gate defers the close: the gate holds this
    // fitting; a second Escape clears it and closes through cc_toggle().
    g_wd_close_fit={};
    g_wd_close_fit.actor=g_wd_fitting.actor;g_wd_close_fit.who=g_wd_fitting.who;
    g_wd_close_fit.gen=g_wd_fitting.gen;g_wd_close_fit.load=g_wd_fitting.load;g_wd_close_fit.until=g_now+3.0;
    CHECK_FITS(g_wear.kinds==copiedEscape.kinds&&g_wd_fitting.current());
    CHECK_FITS(g_wd_close_fit.take(true)&&!g_wd_close_fit.actor);
    cc_toggle();                            // the Escape handler's full editor close
    CHECK_FITS(!g_cc.open&&!gf::ui.open&&!g_wd_fitting.current()&&!g_wd_fitting.owner());
    CHECK_FITS(g_wear.kinds==escapeLower);
    g_subj=Subj{};
    g_cc.open=true;g_cc.page=P_WD-3;g_cc_who=g_who_played=PERSCHAR_JASON;
    cc_undo(false);CHECK_FITS(g_wear.kinds==escapeLower);
    // Escape close with an active try-on preview snapshot (su_prev_back's Restore branch): the
    // snapshot taken when the preview began is restored, so a draft is never left without the lower body.
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};
    g_wear.kinds[11]={{0x591711D9U,0}};
    g_wear.kinds[15]={{0xE202D665U,0}};
    g_wear.kinds[16]={{0x12510F45U,0}};
    g_wear.kinds[13]={{0xA0BB721BU,0}};
    g_wear.kinds[6]={{0x9F022EE9U,0}};
    g_wear.kinds[0]={{0x8BF724A7U,0}};   // shirt, changed by the try-on draft below
    auto previewSaved=g_wear;
    g_sup={};
    g_sup.pe=false;g_sup.owner=g_cc_who;g_sup.cross=false;
    g_sup.preview(g_wear,{},false,g_wd_changed_in_subj);
    CHECK_FITS(g_sup.active()&&g_sup.committed(su_owner()));
    g_wear.kinds[0]={{0x0C6BC76FU,0}};
    g_wear.kinds[10].clear();  // damaged draft: the restore snapshot must bring the lower body back
    g_wd_fitting={};
    g_wd_close_fit={};
    CHECK_FITS(g_wd_close_fit.take(true));
    cc_toggle();
    CHECK_FITS(!g_cc.open&&!g_sup.active());
    CHECK_FITS(g_wear.kinds==previewSaved.kinds);
    g_subj=Subj{};
    g_cc.open=true;g_cc.page=P_WD-3;g_cc_who=g_who_played=PERSCHAR_JASON;
    CHECK_FITS(click(gf::Open)&&wait());
    // An outfit that does supply different lower-body pieces still replaces the seeded pants
    // (shorts from 3015) and keeps bra/underwear/socks.
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};
    g_wear.kinds[16]={{0x12510F45U,0}};
    g_wear.kinds[13]={{0xA0BB721BU,0}};
    g_wear.kinds[6]={{0x9F022EE9U,0}};
    auto seededShorts=g_wear.kinds;
    gf::request("3015");CHECK_FITS(wait()&&gf::count()==7);
    CHECK_FITS(click(gf::Cat,gf::CAT_OUTFIT)&&
               !(g_wear.kinds.count(10)&&!g_wear.kinds.at(10).empty())&&
               g_wear.kinds.at(11).size()==1&&g_wear.kinds.at(11).front().h==0x591711D9U&&
               g_wear.kinds.at(15).size()==1&&g_wear.kinds.at(16).front().h==0x1CD3F55FU&&
               g_wear.kinds.at(13)==seededShorts.at(13)&&g_wear.kinds.at(6)==seededShorts.at(6));
    cc_undo(false);CHECK_FITS(g_wear.kinds==seededShorts);
    gf::request("3022");CHECK_FITS(wait()&&gf::count()==2);
    CHECK_FITS(click(gf::Cat,gf::CAT_OUTFIT)&&g_wear.kinds.at(6).front().h==0x7641dbfbu&&
               g_wear.kinds.at(13).front().h==0x8211522fu&&
               g_wear.kinds.at(10)==seededShorts.at(10)&&g_wear.kinds.at(16)==seededShorts.at(16));
    CHECK_FITS(g_cc_undo.back().what=="GTAFits outfit");
    cc_undo(false);CHECK_FITS(g_wear.kinds==seededShorts);
    // GTAFits fixes: unnamed pants resolve, couple outfits adapt shoes to the lead's cut,
    // and Copy outfit / Copy everything replace seeded pants and shoes while cleaning stays intact.
    g_wear={};
    g_wear.kinds[10]={{0x9D58B3A0U,0}};  // old pants, not in 3023
    g_wear.kinds[15]={{0xE202D665U,0}};  // old shoes, not in 3023
    g_wear.kinds[4]={{0x0C6BC76FU,0}};   // old jacket, not in 3023
    g_wear.kinds[6]={{0x9F022EE9U,0}};   // old bra, kept
    g_wear.kinds[13]={{0xA0BB721BU,0}};  // old underwear, kept
    auto seeded2=g_wear.kinds;
    gf::request("3023");CHECK_FITS(wait());
    CHECK_FITS(gf::ui.outfit.lead==3&&gf::ui.picks.size()==3);
    CHECK_FITS(gf::ui.picks[0].arg>=0&&!gf::ui.picks[0].adapted&&wd_arg_item(gf::ui.picks[0].arg).h==0x51A9C1BEU);
    CHECK_FITS(gf::ui.picks[1].arg>=0&&gf::ui.picks[1].adapted&&wd_arg_item(gf::ui.picks[1].arg).h==0xF5CA6141U);
    CHECK_FITS(gf::ui.picks[2].arg>=0&&!gf::ui.picks[2].adapted&&wd_arg_item(gf::ui.picks[2].arg).h==0x8BF724A7U);
    CHECK_FITS(gf::count()==0);
    CHECK_FITS(click(gf::Toggle,0)&&click(gf::Toggle,1)&&click(gf::Toggle,2)&&gf::count()==3);
    CHECK_FITS(click(gf::Cat,gf::CAT_OUTFIT)&&g_wear.kinds.at(10).front().h==0x51A9C1BEU&&
               g_wear.kinds.at(15).front().h==0xF5CA6141U&&g_wear.kinds.at(0).front().h==0x8BF724A7U&&
               g_wear.kinds.at(4).empty()&&g_wear.kinds.at(6)==seeded2.at(6)&&g_wear.kinds.at(13)==seeded2.at(13));
    cc_undo(false);CHECK_FITS(g_wear.kinds==seeded2);
    gf::request("3023");CHECK_FITS(wait());
    CHECK_FITS(click(gf::Toggle,0)&&click(gf::Toggle,1)&&click(gf::Toggle,2)&&gf::count()==3);
    CHECK_FITS(click(gf::Cat,gf::CAT_N)&&g_wear.kinds.at(10).front().h==0x51A9C1BEU&&
               g_wear.kinds.at(15).front().h==0xF5CA6141U&&g_wear.kinds.at(0).front().h==0x8BF724A7U&&
               g_wear.kinds.at(4).empty()&&g_wear.kinds.at(6)==seeded2.at(6)&&g_wear.kinds.at(13)==seeded2.at(13));
    cc_undo(false);CHECK_FITS(g_wear.kinds==seeded2);
    g_wear.kinds=seeded;  // restore the earlier seeded set for the Copy clothes check below
    // People's Copy clothes with dress_v2 clears old upper clothing but never bra/underwear/lower body.
    g_cfg.dress_v2=true;
    std::vector<Item> donor{{0x8bf724a7u,0}};
    lc_put(0,"Donor",&donor);
    g_cfg.dress_v2=false;
    CHECK_FITS(g_wear.kinds.at(6)==seeded.at(6)&&g_wear.kinds.at(13)==seeded.at(13)&&
               g_wear.kinds.at(4).empty()&&g_wear.kinds.at(10)==seeded.at(10)&&
               g_wear.kinds.at(0).front().h==0x8bf724a7u);
    // GTAFits stars: star a card, render the badge, filter Starred, search, unstar,
    // star from Review, and keep the list across a simulated restart.
    gf::close();
    CHECK_FITS(click(gf::Open)&&wait()&&gf::ui.filter==0&&gf::ui.cards.size()==36);
    build();
    const int cardRow=find(gf::Select,0);
    CHECK_FITS(cardRow>=0&&v.rows[cardRow].favorite_key==3000&&!v.rows[cardRow].favorite);
    auto staleStar=v.rows[cardRow];staleStar.transaction^=1;
    CHECK_FITS(!gf::toggle_star(staleStar));
    auto wearStar=g_wear.kinds;
    const auto undoStar=g_cc_undo.size();
    CHECK_FITS(gf::toggle_star(v.rows[cardRow]));
    CHECK_FITS(g_wear.kinds==wearStar&&g_cc_undo.size()==undoStar);
    CHECK_FITS(std::filesystem::exists(gf::stars_path()));
    CHECK_FITS(gf::load_stars(true)&&gf::g_stars.has(3000));
    build();
    CHECK_FITS(v.rows[find(gf::Select,0)].favorite);
    CHECK_FITS(draw(L"card-star.png"));
    bool badge=false;
    for(const auto& b:g_suh.boxes)if(b.kind==19&&b.i==find(gf::Select,0))badge=true;
    CHECK_FITS(badge);
    CHECK_FITS(click(gf::Filter,0,3));
    build();
    CHECK_FITS(gf::ui.filter==3&&gf::ui.cards.size()==1&&gf::ui.hits.size()==1&&gf::ui.cards[0].id=="3000");
    CHECK_FITS(find(gf::Select,0)>=0);
    g_cc.search="street";build();CHECK_FITS(gf::ui.hits.size()==1);
    g_cc.search="ocean";build();CHECK_FITS(gf::ui.hits.empty());
    bool noMatch=false;
    for(const auto& r:v.rows)if(r.kind==4&&r.text.find("0 matches")!=std::string::npos)noMatch=true;
    CHECK_FITS(noMatch);
    g_cc.search.clear();build();CHECK_FITS(gf::ui.hits.size()==1);
    CHECK_FITS(draw(L"starred.png"));
    CHECK_FITS(gf::toggle_star_entry("3010","Streetwear 10","00000000-0000-0000-0000-000000000010.png"));
    build();
    CHECK_FITS(gf::ui.cards.size()==2&&gf::ui.cards[0].id=="3010"&&gf::ui.cards[1].id=="3000");
    CHECK_FITS(gf::toggle_star(v.rows[find(gf::Select,0)]));
    build();CHECK_FITS(gf::ui.cards.size()==1&&gf::ui.cards[0].id=="3000");
    CHECK_FITS(gf::toggle_star(v.rows[find(gf::Select,0)]));
    build();CHECK_FITS(gf::ui.cards.empty()&&gf::ui.hits.empty());
    bool noStars=false;
    for(const auto& r:v.rows)if(r.kind==4&&r.text.find("No starred outfits yet")!=std::string::npos)noStars=true;
    CHECK_FITS(noStars&&draw(L"starred-empty.png"));
    CHECK_FITS(gf::load_stars(true)&&!gf::g_stars.has(3000)&&!gf::g_stars.has(3010));
   // Star from the Review page and the Insert-key path.
    gf::request("3015");CHECK_FITS(wait());
    build();
    CHECK_FITS(find(gf::Star)>=0&&v.rows[find(gf::Star)].text=="Star this outfit");
    CHECK_FITS(click(gf::Star));build();
    CHECK_FITS(gf::g_stars.has(3015)&&v.rows[find(gf::Star)].text=="Unstar this outfit");
    CHECK_FITS(gf::toggle_star(v.rows[find(gf::Star)]));build();
    CHECK_FITS(!gf::g_stars.has(3015)&&v.rows[find(gf::Star)].text=="Star this outfit");
    // Save as Modmee outfit: writes a preset without touching g_wear or Undo.
    auto wearSave=g_wear.kinds;
    const auto undoBeforeSave=g_cc_undo.size();
    CHECK_FITS(click(gf::SaveOutfit));
    CHECK_FITS(g_wear.kinds==wearSave&&g_cc_undo.size()==undoBeforeSave);
    CHECK_FITS(g_cc_note.find("Saved as outfit 1")!=std::string::npos);
    WearSet savedOutfit;int savedSex=0;std::string savedLabel;
    CHECK_FITS(su_outfit_read(1,savedOutfit,savedSex,savedLabel));
    CHECK_FITS(savedSex==2&&savedLabel=="Boardwalk Blues");
    CHECK_FITS(savedOutfit.kinds.count(0)&&savedOutfit.kinds.at(0).front().h==0x8BF724A7U);
    CHECK_FITS(savedOutfit.kinds.count(11)&&savedOutfit.kinds.at(11).front().h==0x591711D9U);
    CHECK_FITS(savedOutfit.kinds.count(15)&&savedOutfit.kinds.at(15).size()==1);
    // Hair/makeup/tattoo picks are skipped with an explicit hint.
    gf::request("3021");CHECK_FITS(wait());
    build();
    bool hint=false;
    for(const auto& r:v.rows)if(r.kind==4&&r.text.find("Hair, makeup and tattoos are not part")!=std::string::npos)hint=true;
    CHECK_FITS(hint);
    auto wearSave2=g_wear.kinds;
    const auto undoBeforeSave2=g_cc_undo.size();
    CHECK_FITS(click(gf::SaveOutfit));
    CHECK_FITS(g_wear.kinds==wearSave2&&g_cc_undo.size()==undoBeforeSave2);
    CHECK_FITS(g_cc_note.find("Saved as outfit 2")!=std::string::npos);
    CHECK_FITS(su_outfit_read(2,savedOutfit,savedSex,savedLabel)&&savedSex==2&&savedLabel=="Together");
    CHECK_FITS(savedOutfit.kinds.count(0)&&!savedOutfit.kinds.count(31)&&!savedOutfit.kinds.count(36)&&!savedOutfit.kinds.count(38));
    // Wrong lead is refused with a note and no file.
    gf::request("3019");CHECK_FITS(wait()&&gf::ui.outfit.id=="3019"&&!gf::compatible());
    build();CHECK_FITS(find(gf::SaveOutfit)>=0);
    CHECK_FITS(click(gf::SaveOutfit));
    CHECK_FITS(g_cc_note.find("other lead")!=std::string::npos&&!std::filesystem::exists(g_dir/"modmee_saved"/L"outfit_3.txt"));
    // Saved outfits: a preset saved from GTAFits 3021 (no lower-body pieces) must not strip the
    // seeded pants/shoes/socks/underwear/bra when it is loaded; a preset that supplies lower pieces
    // still replaces the current ones.
    gf::request("3021");CHECK_FITS(wait()&&gf::compatible());
    build();CHECK_FITS(find(gf::SaveOutfit)>=0);
    CHECK_FITS(click(gf::SaveOutfit)&&g_cc_note.rfind("Saved as outfit ",0)==0);
    int lowerSaved=0;
    CHECK_FITS(sscanf(g_cc_note.c_str(),"Saved as outfit %d",&lowerSaved)==1&&lowerSaved>0);
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};  // pants
    g_wear.kinds[15]={{0xF5CA6141U,0}};  // old shoes, replaced by outfit 1 below
    g_wear.kinds[16]={{0x12510F45U,0}};  // socks
    g_wear.kinds[13]={{0xA0BB721BU,0}};  // underwear
    g_wear.kinds[6]={{0x9F022EE9U,0}};   // bra
    g_wear.kinds[4]={{0x0C6BC76FU,0}};   // old jacket, cleared by the preset
    auto presetLower=g_wear.kinds;
    g_cc.page=P_OUTFITS;g_cc.sel=1;build();
    CHECK_FITS(click(A_OUTFIT,lowerSaved));
    CHECK_FITS(g_wear.kinds.at(0).size()==1&&g_wear.kinds.at(0).front().h==0x8BF724A7U&&
               g_wear.kinds.at(10)==presetLower.at(10)&&g_wear.kinds.at(15)==presetLower.at(15)&&
               g_wear.kinds.at(16)==presetLower.at(16)&&g_wear.kinds.at(13)==presetLower.at(13)&&
               g_wear.kinds.at(6)==presetLower.at(6)&&!(g_wear.kinds.count(4)&&!g_wear.kinds.at(4).empty()));
    cc_undo(false);CHECK_FITS(g_wear.kinds==presetLower);
    g_wear={};
    g_wear.kinds[10]={{0x51A9C1BEU,0}};  // pants, replaced by outfit 1's shorts
    g_wear.kinds[15]={{0xF5CA6141U,0}};  // old shoes, replaced by outfit 1's
    auto replacedBefore=g_wear;
    g_cc.page=P_OUTFITS;build();
    CHECK_FITS(click(A_OUTFIT,1));
    CHECK_FITS(!(g_wear.kinds.count(10)&&!g_wear.kinds.at(10).empty())&&
               g_wear.kinds.at(11).size()==1&&g_wear.kinds.at(11).front().h==0x591711D9U&&
               !g_wear.kinds.at(15).empty()&&g_wear.kinds.at(15)!=replacedBefore.kinds.at(15));
    g_cc.page=P_WD-3;g_cc.search.clear();g_cc.sel=1;g_cc_who=g_who_played=PERSCHAR_JASON;
    // Restart persistence: reload stars from disk and show them in Starred without loading a feed.
    gf::close();
    CHECK_FITS(gf::toggle_star_entry("3002","Streetwear 2","00000000-0000-0000-0000-000000000002.webp"));
    CHECK_FITS(gf::toggle_star_entry("3010","Streetwear 10","00000000-0000-0000-0000-000000000010.png"));
    gf::g_stars={};gf::g_stars_loaded=false;
    CHECK_FITS(gf::load_stars(true)&&gf::g_stars.has(3002)&&gf::g_stars.has(3010));
    CHECK_FITS(click(gf::Open)&&wait());
    CHECK_FITS(click(gf::Filter,0,3));build();
    CHECK_FITS(gf::ui.filter==3&&!gf::ui.loading&&gf::ui.cards.size()==2&&
               gf::ui.cards[0].id=="3010"&&gf::ui.cards[1].id=="3002");
    CHECK_FITS(gf::ui.cards[0].title=="Streetwear 10"&&gf::ui.cards[1].title=="Streetwear 2");
    CHECK_FITS(gf::ui.cards[0].file=="00000000-0000-0000-0000-000000000010.png");
    g_wear={};
    gf::request("1");gtafits::cancel();CHECK_FITS(draw(L"loading.png"));
    gf::request("1");CHECK_FITS(!wait()&&!gf::ui.loading&&draw(L"offline.png")&&find(gf::Try)<0);
    CHECK_FITS(click(gf::Back)&&click(gf::Close)&&!gf::ui.open&&g_wear.kinds==original);
    puts("PASS wrong lead, Lucia hair, categories, stackables, prompt, undo, clean-before-copy, underwear kept, loading, network error, Back");
    puts("PASS GTAFits stars: card badge, Starred chips/search/empty, unstar, Review star, restart reload; Save as Modmee outfit");
    return 0;
#undef CHECK_FITS
}
