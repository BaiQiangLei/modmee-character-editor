// On reload, game_layers deliberately leaves the game's clothes alone until a
// player edit. Repair an old Modmee choice only if the character still wears
// that exact shirt. Never merge a saved outfit into an unrelated game outfit.
namespace garment {
// A stack includes existing game pieces as well as the player's new choices.
// Restore explicit additions and removals. A new item in the same slot wins. Only the
// exact pre-edit item (including its variant) can give way to a saved pick.
bool jewellery(int k){return k>=22 && k<=25;}
// A missing watch can still be repaired without retrying a rejected necklace.
// A different outfit, even without a dress callback, ends the exception.
bool same_outfit(const std::vector<Item>& a,const std::vector<Item>& b)
{
    if(wd_exact_same(a,b))return true;
    auto only_cloth=[](std::vector<Item> items){
        std::erase_if(items,[](const Item& i){return !wd_cloth(wd_kind_of(i.h));});
        return items;
    };
    return wd_exact_same(only_cloth(a),only_cloth(b));
}
WearSet missing(const WearSet& saved,const std::vector<Item>& live,int sex)
{
    WearSet add;
    if(!sex || live.empty())return add;
    auto& close=g_game_layers.close;
    if(!close.omitted.empty() && (close.revision!=g_wd_gen ||
       !g_game_layers.same(g_who_played,real_player_ptr(),g_load_over_gen) ||
       !same_outfit(close.outfit,live)))close={};
    for(const auto& [k,row]:saved.kinds){
        if(!jewellery(k))continue;
        const auto was=saved.was.find(k);
        auto original=[&](const Item& i){
            return was!=saved.was.end() && std::find(was->second.begin(),was->second.end(),i)!=was->second.end();
        };
        for(const auto& x:row){
            if(!x.h || contains(live,x.h) || original(x) || wd_kind_of(x.h)!=k)continue;
            if(std::find(close.omitted.begin(),close.omitted.end(),x)!=close.omitted.end())continue;
            const auto* shop=wd_find(x.h);
            const auto* extra=wd_extra(x.h);
            if(shop ? (!wd_fits(*shop,sex) || !wd_usable(*shop)) :
               (!extra || !wd_fits_sex(extra->sex,sex) || !wd_extra_usable(x.h)))continue;
            const auto places=wd_places(x.h);
            if(places.empty())continue;
            bool blocked=false;
            for(const auto& i:live)
                if(wd_share_place(places,wd_places(i.h)) && !(wd_kind_of(i.h)==k && original(i))) blocked=true;
            for(const auto& [unused,others]:add.kinds)
                for(const auto& i:others) if(wd_share_place(places,wd_places(i.h))) blocked=true;
            if(!blocked)add.kinds[k].push_back(x);
        }
    }
    return add;
}
// An explicit removal may only take off the exact pre-edit piece. The
// absence of a category in the file is not a request to clear that slot.
void removals(const WearSet& saved,std::vector<Item>& live)
{
    std::erase_if(live,[&](const Item& item){
        const int k=wd_kind_of(item.h);
        if(!jewellery(k) || !saved.has(k) || !saved.was.count(k) ||
           contains(saved.kinds.at(k),item.h)) return false;
        const auto& original=saved.was.at(k);
        // If the replacement is unavailable, leave its predecessor in place.
        if(!saved.kinds.at(k).empty() &&
           std::any_of(saved.kinds.at(k).begin(),saved.kinds.at(k).end(),[&](const Item& pick){
               return wd_share_place(wd_places(pick.h),wd_places(item.h));
           }))return false;
        return std::find(original.begin(),original.end(),item)!=original.end();
    });
}
// A settled repair belongs to one outfit. A native wrist preview or
// a change to the hands alone must not re-arm it. Require a new garment.
bool new_clothes(const std::vector<Item>& before,const std::vector<Item>& now)
{
    return std::any_of(now.begin(),now.end(),[&](const Item& item){
        const int k=wd_kind_of(item.h);
        return ((k>=0 && k<=16) || k==29) &&
               std::find(before.begin(),before.end(),item)==before.end();
    });
}
struct Repair {
    uint32_t who=0,load=0,revision=0;
    uintptr_t actor=0;
    uint64_t epoch=0,dresses=0;
    uint32_t collection=0xffffffffu;
    std::pair<uint64_t,uint64_t> request{};
    std::vector<Item> initial,wanted;
    double next=0;
    bool asking=false,checking=false,settled=false,fitted=false,privateStyle=false,accessories=false,reverting=false;
    unsigned stock_checks=0;
    bool stock_retried=false;
} state;
bool pending()
{
    return state.asking && g_wd_keep.st==1 && g_wd_keep.coll==state.collection && g_wd_keep.req==state.request;
}

bool sameActor(const Repair& r)
{
    return r.who==g_who_played && r.actor==real_player_ptr() && r.load==g_load_over_gen &&
           r.revision==g_wd_gen && r.epoch==g_outfit_epoch.load() && r.dresses==g_story_dresses.load();
}

void tick(bool preserve)
{
    auto& r=state;
    const uint32_t who=g_who_played;
    auto cancel=[&] {
        if(pending())g_wd_keep.drop();
        r={};
    };
    if(!preserve || g_cc.open || g_subj.on || g_pe.on || g_bs_on || !who || g_cc_who!=who ||
       g_load_now || g_load_screen || g_hl_transition || g_game_cut || g_cc_release.pending ||
       !g_pool_ok || !g_req_ok || g_gt_pend>=0 || g_story_manual || orig_due_for(who)){
        cancel();return;
    }
    if(r.actor && !sameActor(r)){cancel();return;}
    static story_style::Recovery owners;
    const int body=wd_main_sex(who);
    const bool normal=!g_wear_cross && body==(who==PERSCHAR_JASON ? 2 : 1);
    if(normal) owners.refresh(real_player_ptr(),who,g_load_over_gen,g_wd_gen,body,g_wear);
    else owners={};
    if(owners.poll(g_now)){
        if (r.privateStyle && pending()) cancel();
        r.settled=false;
        r.initial.clear();
        r.next=0;
    }
    const bool privateStyle=owners.ready && owners.active();
    if(g_now<r.next)return;
    const Item selected=g_wear.has(1) && g_wear.kinds.at(1).size()==1 ? g_wear.kinds.at(1).front() : Item{};
    const bool shirt=selected.h && wd_needs_state({selected.h,WD_BASE});
    const bool gems=g_wear.has(22)||g_wear.has(23)||g_wear.has(24)||g_wear.has(25);
    if(r.settled && !gems && !r.stock_checks)return;
    if(r.settled)r.next=g_now+2;
    const bool hair=hairwear::reload_cut(who,g_wear)!=0;
    if(!shirt && !gems && !hair && !privateStyle){cancel();return;}
    if(g_now<3 || bs_game_switching() || !who_fresh() || !real_player_ptr() || !real_player_ped().valid() ||
       ol_busy() || story_saving() || ch_hold() || coll_valid(g_pending) ||
       (who==PERSCHAR_LUCIA && g_cfg.enabled && g_stage!=Stage::Ready)){
        if(!r.settled)cancel();
        return;
    }
    const auto me=real_player_ped();
    if((gems || hair || privateStyle) && *bs_unsafe(me,false)){
        if(!r.settled)cancel();
        return;
    }
    bool completeRead=false;
    auto current=capture(me,&completeRead);
    g_layer_trace.record("recovery",who,me,g_load_over_gen,g_wd_gen,g_story_dresses.load(),
                         g_wear,current,completeRead,r.wanted);
    // A second native dress can repeat the exact pre-repair list without a
    // new dress notification. Only follow a verified single stock removal.
    if(r.settled && r.stock_checks){
        --r.stock_checks;
        if(!hair || !story_ok(who,current))r.stock_checks=0;
        else if(orig_sorted(current)!=orig_sorted(r.wanted)){
            r.stock_checks=0;
            auto clean=current;
            if(g_wd_keep.st!=1 && orig_sorted(current)==orig_sorted(r.initial) &&
               hairwear::restore(who,g_wear,clean) && orig_sorted(clean)==orig_sorted(r.wanted)){
                const auto it=g_gt_game.find(who);
                if(it!=g_gt_game.end() && g_now-it->second.at<1.0)return;
                // The normal polling path rechecks the actor, initial list
                // and full collection before it writes. Never retry a retry.
                r.stock_retried=true;
                std::string why;
                if(g_wd_keep.ask(r.wanted,&why)){
                    r.asking=true;r.settled=false;r.next=0;
                    r.collection=g_wd_keep.coll;r.request=g_wd_keep.req;
                }
                return;
            }
        }
    }
    if(r.settled){
        if(!story_ok(who,current) || !new_clothes(r.wanted,current))return;
        r={};
    }
    if(r.checking){
        const bool exact=orig_sorted(current)==orig_sorted(r.wanted);
        logf("garment: readback %08x exact items and states %d count %zu",selected.h,int(exact),current.size());
        r.checking=false;
        if(r.accessories && !r.reverting){
            uint32_t stripped=0;
            for(const auto& item:r.initial){
                if(wd_cloth(wd_kind_of(item.h)) && !contains(current,item.h)){
                    stripped=item.h;
                    break;
                }
            }
            if(stripped){
                logf("garment: jewellery restore stripped clothing %08x - reverting and omitting conflicting jewellery",stripped);
                auto& close=g_game_layers.close;
                close.revision=g_wd_gen;
                close.outfit=r.initial;
                for(const auto& x:r.wanted){
                    if(jewellery(wd_kind_of(x.h)) && !contains(r.initial,x.h)){
                        if(std::find(close.omitted.begin(),close.omitted.end(),x)==close.omitted.end())
                            close.omitted.push_back(x);
                    }
                }
                std::string why;
                auto revert_to=r.initial;
                r.initial=std::move(current);
                r.wanted=std::move(revert_to);
                r.accessories=false;
                r.reverting=true;
                r.settled=false;
                r.asking=g_wd_keep.ask(r.wanted,&why);
                if(r.asking){r.next=0; r.collection=g_wd_keep.coll; r.request=g_wd_keep.req;}
                else {r.settled=true; r.next=g_now+2;}
                logf("garment: revert request for %zu pieces, queued=%d %s",r.wanted.size(),int(r.asking),why.c_str());
                return;
            }
        }
        r.reverting=false;
        r.settled=true;
        // Four normal two-second observations. Never watch an absent cut,
        // a changed outfit, an unconfirmed write or an automatic fit.
        if(exact && r.fitted && !r.stock_retried && !hairwear::active(who,g_wear) &&
           r.initial.size()==r.wanted.size()+1){
            auto clean=r.initial;
            if(hairwear::restore(who,g_wear,clean) && orig_sorted(clean)==orig_sorted(r.wanted))
                r.stock_checks=4;
        }
        r.next=g_now+2;
        return;
    }
    if(r.asking){
        // Recheck actor, live outfit and the complete prepared collection before applying.
        // A new native choice can reach the gate one tick before the
        // actor shows it. Check the gate directly while game layers are
        // preserved, since gt_main_set keeps the saved hair in that mode.
        const auto game=g_gt_game.find(who);
        const bool replaced=r.fitted && gt_active(who) && game!=g_gt_game.end() &&
            game->second.at>=g_wd_keep.at && gt_steps_aside(who,31,game->second.pieces,g_wear);
        if(!pending() || replaced || (r.privateStyle && !privateStyle) || (r.fitted && (!hair || !story_ok(who,current))) ||
           g_now-g_wd_keep.at>3 || orig_sorted(current)!=orig_sorted(r.initial) ||
           orig_sorted(coll_items(g_wd_keep.coll))!=orig_sorted(r.wanted) || !sameActor(r)){
            logf("garment: changed or incomplete collection, skipped");
            if(pending())g_wd_keep.drop();
            // No write took place. If a preview interrupted the request,
            // its cancellation may bring back exactly the initial list.
            if(gems && !wd_exact_same(current,r.initial))r.initial.clear();
            r.asking=false; r.next=g_now+2; return;
        }
        const int rc=g_wd_keep.poll(me);
        if(rc){
            r.asking=false; r.checking=rc>0;
            // Applying the collection increments the story dress counter too.
            // Only the read-only receipt follows that callback.
            if(rc>0)r.dresses=g_story_dresses.load();
            r.next=g_now+.6;
            logf("garment: applied state change %d for %08x",rc,selected.h);
        }
        return;
    }
    r.next=g_now+2;
    if(g_wd_keep.st==1 || current.empty())return;
    if((gems || hair || privateStyle) && !story_ok(who,current))return;
    auto add=gems ? missing(g_wear,current,wd_main_sex(who)) : WearSet{};
    if(!add.empty() && wd_hold_set(add)==0)return;
    auto want=wd_merge(current,add,false);
    if(gems)removals(g_wear,want);
    const bool accessories=want!=current;
    const bool fitted=hair && hairwear::restore(who,g_wear,want);
    const auto native=g_gt_game.find(who);
    static const std::vector<Item> empty;
    const bool recovered=privateStyle && owners.restore(want,g_wear,
        native!=g_gt_game.end() && native->second.from_game ? native->second.pieces : empty);
    if(want.empty() || want.size()>255 || ((gems || hair || privateStyle) && !story_ok(who,want)))return;
    const bool changed=shirt && wd_repair_present(want,selected);
    if(!changed && want==current){
        if (privateStyle) {
            r.actor=real_player_ptr(); r.who=who; r.load=g_load_over_gen; r.revision=g_wd_gen;
            r.epoch=g_outfit_epoch.load(); r.dresses=g_story_dresses.load();
            r.settled=true; r.wanted=current;
        }
        r.initial.clear();
        if(shirt)for(const auto& item:current)if(item.h==selected.h && !wd_needs_state(item)){
            r.actor=real_player_ptr(); r.who=who; r.load=g_load_over_gen; r.revision=g_wd_gen;
            r.epoch=g_outfit_epoch.load(); r.dresses=g_story_dresses.load(); r.settled=true;
            r.wanted=current;
            logf("garment: already wearing %08x:%08x among %zu pieces, no change",item.h,item.v,current.size());
            break;
        }
        return;
    }
    if(!r.initial.empty() && orig_sorted(current)==orig_sorted(r.initial))return;
    if(accessories || fitted || recovered){
        const auto it=g_gt_game.find(who);
        if(it!=g_gt_game.end() && g_now-it->second.at<1.0){r.next=g_now+.5;return;}
        if(accessories)logf("wardrobe: %08x restoring jewellery edits on %zu live pieces, result %zu",who,current.size(),want.size());
        if(fitted)logf("wardrobe: %08x repairing the selected hairstyle",who);
    }
    r.actor=real_player_ptr();r.who=who;r.load=g_load_over_gen;r.revision=g_wd_gen;
    r.epoch=g_outfit_epoch.load();r.dresses=g_story_dresses.load();
    r.initial=std::move(current);r.wanted=std::move(want);r.fitted=fitted;r.privateStyle=recovered;
    r.accessories=accessories;r.reverting=false;
    std::string why;
    r.asking=g_wd_keep.ask(r.wanted,&why);
    if(r.asking){r.next=0; r.collection=g_wd_keep.coll; r.request=g_wd_keep.req;}
    logf("wardrobe: shirt %08x, request for %zu pieces, queued=%d %s",selected.h,r.wanted.size(),int(r.asking),why.c_str());
}
} // namespace garment
