// Clothes page. Network results cannot issue actions. Only Try reaches
// the regular wardrobe edit transaction, after all selected rows revalidate.
#include <fstream>
namespace gf {
using namespace gtafits;
enum Cat { CAT_OUTFIT=0, CAT_HAIR, CAT_MAKEUP, CAT_TATTOOS, CAT_N };
constexpr int CAT_ALL=(1<<CAT_N)-1;
struct Pick {
    int arg=-1;
    std::string reason;
    bool adapted=false,conflict=false,chosen=false;
};
struct Screen {
    bool open=false,loading=false,prompt=false;
    int filter=0,page=0,saved=1,lead=0;
    std::string detail,error,query;
    std::vector<size_t> hits;
    uint64_t photoDue=0;
    std::vector<Card> cards;
    Outfit outfit;
    std::vector<Pick> picks;
    bool inc[CAT_N]={true,true,true,true};  // copy prompt: categories to include
} ui;
uint64_t revision=1;
modmee::gtafits::Stars g_stars;
bool g_stars_loaded=false,g_stars_valid=true;
std::map<std::string,Picture> g_photo_cache;
std::filesystem::path stars_path(){ return g_dir / L"modmee_gtafits_stars.txt"; }
bool read_stars_file(const std::filesystem::path& path,modmee::gtafits::Stars& dest){
    std::ifstream f(path,std::ios::binary|std::ios::ate);
    if(!f||f.tellg()<0||f.tellg()>static_cast<std::streamoff>(modmee::gtafits::Stars::maxBytes))return false;
    std::string data(static_cast<size_t>(f.tellg()),'\0');
    if(!data.empty()){
        f.seekg(0);
        if(!f.read(data.data(),static_cast<std::streamsize>(data.size())))return false;
    }
    return dest.read(data);
}
bool load_stars(bool force=false){
    if(g_stars_loaded&&!force)return g_stars_valid;
    g_stars_loaded=true;g_stars_valid=true;
    modmee::gtafits::Stars next;
    std::error_code ec;
    const auto path=stars_path();
    const bool exists=std::filesystem::exists(path,ec);
    if(ec){g_stars_valid=false;logf("gtafits: unreadable starred outfits file");}
    else if(exists){
        if(read_stars_file(path,next))g_stars=std::move(next);
        else {g_stars={};g_stars_valid=false;logf("gtafits: unreadable starred outfits file left untouched");}
    }else g_stars={};
    return g_stars_valid;
}
bool save_stars(const modmee::gtafits::Stars& next){
    const auto data=next.encode();
    return publish_file(stars_path(),true,[&](FILE* f){
        return fwrite(data.data(),1,data.size(),f)==data.size();
    },[&](const auto& file){
        modmee::gtafits::Stars check;
        return read_stars_file(file,check)&&check.encode()==data;
    });
}
uint32_t id_number(const std::string& id){
    if(id.empty()||id.size()>10||(id.size()>1&&id.front()=='0'))return 0;
    uint32_t v=0;
    const auto r=std::from_chars(id.data(),id.data()+id.size(),v);
    return r.ec==std::errc{}&&r.ptr==id.data()+id.size()?v:0;
}
void cache_photo(const std::string& id,const Picture& p){
    if(id.empty()||!p)return;
    g_photo_cache[id]=p;
    while(g_photo_cache.size()>256)g_photo_cache.erase(g_photo_cache.begin());
}
std::string star_file_for(const std::string& id){
    for(auto& c:ui.cards)if(c.id==id)return c.file;
    if(const uint32_t n=id_number(id))
        if(const auto* e=g_stars.find(n))return e->file;
    return {};
}
int lead(){
    return g_cc_who==PERSCHAR_JASON && wd_clothing_body()==2?1:
           g_cc_who==PERSCHAR_LUCIA && wd_clothing_body()==1?2:0;
}
bool indexed(){return wd_kits_ready() && g_wd_slots_done && !g_wd_unavailable;}
std::string fullName(const wd::Piece& p) {
    std::string s=wd::STR[p.name];
    if(p.var)s+=" ("+std::string(wd::STR[p.var])+")";
    return s;
}
Pick resolve(const Tag& t,int owner,int target) {
    (void)owner;
    auto miss=[](const char* msg){return Pick{-1,msg};};
    auto src=t.hash?wd_find(t.hash):nullptr;
    if(!src)return miss("ID unavailable");
    if(src->name){
        if(fullName(*src)!=t.label)return miss("Name or colour mismatch");
    }else if(src->var){
        // Some catalogue pieces have no name string (e.g. the Pressed Crease Pants):
        // the tag's label still names them on GTAFits, so match its colour/variant.
        const std::string var=wd::STR[src->var], suffix=" ("+var+")";
        if(t.label!=var && !(t.label.size()>=suffix.size() &&
            t.label.compare(t.label.size()-suffix.size(),suffix.size(),suffix)==0))
            return miss("Name or colour mismatch");
    }
    auto exact=src;
    if(src->sex && src->sex!=target){
        if(!wd_garment(src->cat))return miss("Other character");
        exact=nullptr;
        for(auto& p:wd::PIECES)
            if(p.cat==src->cat && p.sex==target && p.name==src->name && p.var==src->var){
                if(exact)return miss("Ambiguous variant");
                exact=&p;
            }
        if(!exact)return miss("Other character");
    }
    if(!target || !wd_fits(*exact,3-target))return miss("Other character");
    if(!wd_usable(*exact)||wd_hidden_fit(exact->h))return miss("Unavailable in this wardrobe");
    if(wd_places(exact->h).empty())return miss("Unknown clothing slot");
    return {int(exact-wd::PIECES),{},src!=exact};
}
int kind_cat(int k){
    if((k>=31&&k<=35)||k==41)return CAT_HAIR;
    if(k==36||k==37)return CAT_MAKEUP;
    if(k==38)return CAT_TATTOOS;
    return CAT_OUTFIT;
}
const char* item_cat(int k){
    if((k>=31&&k<=35)||k==41)return "Hair";
    if(k==36||k==37)return "Makeup";
    if(k==38)return "Tattoos";
    if((k>=17&&k<=25)||k==39||k==40||k==42)return "Accessory";
    return "Clothes";
}
bool clash(int a,int b){
    if(a<0||b<0)return false;
    int x=wd_arg_kind(a),y=wd_arg_kind(b);
    if(x==y)return !wd_stack(x);  // stackable kinds hold several distinct pieces at once
    if(modmee::wardrobe::blocked(x)&wd_bit(y))return true;
    if(wd_stack(x)||wd_stack(y))return false;  // stackables may share places with other layers
    const bool ax=(x>=31&&x<=35)||x==41,ay=(y>=31&&y<=35)||y==41;
    if(ax&&ay)return false;  // hair, colour, beard and brows are separate picks
    return wd_share_place(wd_places(wd_arg_item(a).h),wd_places(wd_arg_item(b).h));
}
void match(){
    ui.lead=lead();ui.picks.clear();++revision;
    ui.prompt=false;
    for(int c=0;c<CAT_N;++c)ui.inc[c]=true;
    if(!indexed()||!ui.lead)return;
    for(auto& t:ui.outfit.tags)ui.picks.push_back(resolve(t,ui.outfit.lead,ui.lead));
    for(size_t i=0;i<ui.picks.size();++i)for(size_t k=0;k<i;++k)
        if(clash(ui.picks[i].arg,ui.picks[k].arg))ui.picks[i].conflict=ui.picks[k].conflict=true;
    for(auto& p:ui.picks)p.chosen=p.arg>=0 && !p.conflict && ui.outfit.lead!=3;
}
int present_mask(){
    int m=0;
    for(auto& p:ui.picks)if(p.arg>=0)m|=1<<kind_cat(wd_arg_kind(p.arg));
    return m;
}
int chosen_mask(){
    int m=0;
    for(auto& p:ui.picks)if(p.chosen&&p.arg>=0)m|=1<<kind_cat(wd_arg_kind(p.arg));
    return m;
}
int cat_pieces(int c){
    int n=0;
    for(auto& p:ui.picks)if(p.chosen&&p.arg>=0&&kind_cat(wd_arg_kind(p.arg))==c)++n;
    return n;
}
bool applies(int act){return act==Try||act==Cat||act==ApplyPrompt;}
std::string undo_label(int act,int arg){
    if(act==Cat){
        if(arg==CAT_HAIR)return "GTAFits hair";
        if(arg==CAT_MAKEUP)return "GTAFits makeup";
        if(arg==CAT_TATTOOS)return "GTAFits tattoos";
        if(arg==CAT_N)return "GTAFits everything";
        return "GTAFits outfit";
    }
    if(act==ApplyPrompt){
        static const char* const parts[CAT_N]={"outfit","hair","makeup","tattoos"};
        const int pm=present_mask();
        std::string s="GTAFits";
        bool first=true;
        for(int c=0;c<CAT_N;++c)
            if(ui.inc[c]&&(pm&(1<<c))){
                s+=first?" ":", ";
                s+=parts[c];
                first=false;
            }
        return first?"GTAFits outfit":s;
    }
    return "GTAFits outfit";
}
void jump(int sel=1){++revision;++g_cc.top;g_cc.sel=sel;}
void close(){
    if(ui.open){g_cc.search.clear();gtafits::cancel();ui={};++revision;}
}
void photos(){
    ui.photoDue=0;
    Job j;
    for(size_t n=ui.page*pageSize;n<ui.hits.size()&&n<(ui.page+1)*pageSize;++n){
        auto& card=ui.cards[ui.hits[n]];
        if(!card.photo&&!card.file.empty())j.photos.push_back(card);
    }
    if(!j.photos.empty())gtafits::start(std::move(j));
}
void build_star_cards(){
    std::vector<Card> cards;
    cards.reserve(g_stars.entries.size());
    for(const auto& e:g_stars.entries){
        Card c;
        c.id=std::to_string(e.id);c.title=e.title;c.file=e.file;
        if(auto it=g_photo_cache.find(c.id);it!=g_photo_cache.end())c.photo=it->second;
        cards.push_back(std::move(c));
    }
    ui.cards=std::move(cards);
    ui.hits=matches(ui.cards,ui.query);
    const size_t pages=(ui.hits.size()+pageSize-1)/pageSize;
    if(ui.page>=static_cast<int>(pages))ui.page=pages?static_cast<int>(pages)-1:0;
}
void request(std::string id={}){
    ui.photoDue=0;
    if(id.empty()){
        gtafits::cancel();
        ui.cards.clear();ui.hits.clear();ui.page=0;
        g_cc.search.clear();ui.query.clear();
    }
    ui.detail=id;ui.outfit={};ui.picks.clear();ui.error.clear();ui.prompt=false;
    for(int c=0;c<CAT_N;++c)ui.inc[c]=true;
    if(id.empty()&&ui.filter==3){
        ui.loading=false;
        if(load_stars())build_star_cards();
        else {ui.cards.clear();ui.hits.clear();ui.error="Could not read starred outfits. The file is left untouched.";}
        photos();
        jump();
        return;
    }
    load_stars();
    ui.loading=gtafits::start({ui.filter,id});
    if(!ui.loading)ui.error="Could not start outfit reader.";
    jump();
}
void receive(Result r){
    if(!ui.open)return;
    if(!r.photoId.empty()){
        cache_photo(r.photoId,r.photo);
        for(auto& c:ui.cards)if(c.id==r.photoId)c.photo=r.photo;
        return;
    }
    if(!ui.loading)return;
    ui.loading=false;ui.error=r.error;
    if(!ui.error.empty()){++revision;return;}
    if(ui.detail.empty()){
        ui.cards=std::move(r.cards);ui.hits=matches(ui.cards,ui.query);++revision;
        photos();
    }else if(r.outfit.id==ui.detail){
        ui.outfit=std::move(r.outfit);
        match();
    }else ui.error="Outfit changed. Please retry.";
}
bool toggle_star_entry(const std::string& id,const std::string& title,const std::string& file){
    if(!load_stars()){g_cc_note="Could not read starred outfits. The file is left untouched.";return false;}
    const uint32_t n=id_number(id);
    if(!n){g_cc_note="Cannot star this outfit.";return false;}
    auto next=g_stars;
    if(!next.toggle(n,title,file)||!save_stars(next)){
        g_cc_note="Could not save stars. Your list is unchanged.";
        return false;
    }
    const bool added=next.has(n);
    const std::string label=title.empty()?("outfit "+id):title;
    g_stars=std::move(next);
    g_cc_note=(added?"Starred ":"Unstarred ")+label+".";
    if(ui.open&&ui.filter==3){
        build_star_cards();
        if(!ui.detail.empty()&&ui.saved>=static_cast<int>(ui.hits.size()))ui.saved=1;
        photos();
    }
    ++revision;
    logf("gtafits: %s outfit %u (%s)",added?"starred":"unstarred",unsigned(n),title.c_str());
    return true;
}
std::string clipboard(){
    if(!OpenClipboard(nullptr))return {};
    char ascii[80]{};size_t len=0;
    if(auto h=GetClipboardData(CF_UNICODETEXT)){
        auto count=std::min<size_t>(GlobalSize(h)/sizeof(wchar_t),sizeof ascii);
        if(auto s=static_cast<const wchar_t*>(GlobalLock(h))){
            while(len<count && s[len]>0 && s[len]<128)ascii[len]=char(s[len]),++len;
            if(len==count||s[len]!=0)len=0;
            GlobalUnlock(h);
        }
    }
    CloseClipboard();
    return gtafits::link(View(ascii,len));
}
bool compatible(){return ui.lead && (ui.outfit.lead==ui.lead||ui.outfit.lead==3);}
int count(){return int(std::count_if(ui.picks.begin(),ui.picks.end(),[](auto& p){return p.chosen;}));}
bool apply(int mask){
    if(!compatible()||ui.lead!=lead()||!indexed()||ui.loading||ui.detail.empty()||ui.detail!=ui.outfit.id||
       ui.picks.size()!=ui.outfit.tags.size()||!count()||g_pe.on||g_wear_cross||g_cc.cmp||!g_cc.open||
       g_cc.page!=P_WD-3||su_tryon_on()||g_wd_bake_saved||!sharing::guard()){
        g_cc_note="Character or preview changed. Review again.";return false;
    }
    std::vector<int> args;
    std::map<int,std::vector<Item>> want;
    for(size_t i=0;i<ui.picks.size();++i){
        auto& p=ui.picks[i];
        if(!p.chosen||p.arg<0)continue;
        const int k=wd_arg_kind(p.arg);
        if(!(mask&(1<<kind_cat(k))))continue;
        if(resolve(ui.outfit.tags[i],ui.outfit.lead,ui.lead).arg!=p.arg){
            match();g_cc_note="Wardrobe changed. Review the list again.";return false;
        }
        if(std::any_of(args.begin(),args.end(),[&](int a){return clash(a,p.arg);})){
            g_cc_note="These pieces cannot be combined. Nothing applied.";return false;
        }
        Item it=wd_arg_item(p.arg);
        auto& v=want[k];
        if(wd_stack(k)){
            if(!wd_item_in(v,it.h))v.push_back(it);
        }else v={it};
        args.push_back(p.arg);
    }
    if(args.empty()){
        g_cc_note=ui.prompt?"Choose at least one category with selected pieces.":"No selected pieces in that category.";
        return false;
    }
    // Clean the selected categories first, then apply the new pieces:
    // stackable kinds keep every selected piece; single-piece kinds replace.
    // Bra (6), underwear (13) and the lower-body garments (bodysuits/dresses/
    // coveralls 7-9, pants/shorts/skirts/bikini bottoms/leggings 10-14, shoes
    // and socks 15-16) are never blanket-cleaned by copying: an outfit that
    // supplies them replaces them through the normal conflict resolution
    // below (and keeps bra/underwear), otherwise the current lower-body
    // outfit stays on. Backing out of the editor or an outfit must never
    // leave the character bottomless.
    // Do not toggle an already worn piece off, even in Layered mode.
    auto next=g_wear;
    for(int k=0;k<WD_N;++k){
        if(!(mask&(1<<kind_cat(k)))||wd_keep_on_clean(k)||wd_keep_lower_on_clean(k)||!wd_can_none(k))continue;
        const auto it=next.kinds.find(k);
        if(it!=next.kinds.end()&&!it->second.empty())su_put(next,k,{},true);
    }
    for(auto& [k,v]:want)su_put(next,k,v,true);
    for(auto& [k,v]:want)if(!next.has(k)||next.kinds.at(k)!=v){
        g_cc_note="These pieces cannot be combined. Nothing applied.";return false;
    }
    const bool hair=(mask&(1<<CAT_HAIR))!=0;
    bool hairOff=false;
    if(hair&&g_cc_hair.any()){
        // The outfit's hair colour wins: turn any-colour overrides off (Undo restores them).
        for(auto& c:g_cc_hair.t)c.on=false;
        hairOff=true;
    }
    if(next.kinds==g_wear.kinds&&!hairOff){g_cc_note="Already selected.";return false;}
    if(hairOff)cc_touch();
    g_wear=std::move(next);
    const bool wasPrompt=ui.prompt;
    ui.prompt=false;
    if(wasPrompt){++g_cc.top;g_cc.sel=1;}
    wd_changed("Trying "+std::to_string(args.size())+" pieces. Undo before closing F5 to revert.");
    ++revision;
    return true;
}
int save_count(){
    int n=0;
    for(auto& p:ui.picks)if(p.chosen&&p.arg>=0&&su_outfit_kind(wd_arg_kind(p.arg)))++n;
    return n;
}
bool save_outfit(){
    if(!compatible()||ui.lead!=lead()){
        g_cc_note="This outfit is for the other lead. Switch to the matching character to save it.";
        return false;
    }
    if(!indexed()||ui.loading||ui.detail.empty()||ui.detail!=ui.outfit.id||ui.picks.size()!=ui.outfit.tags.size()){
        g_cc_note="Wait for the outfit to finish loading, then save it.";
        return false;
    }
    const int body=wd_clothing_body();
    const int sex=ui.outfit.lead==1?2:ui.outfit.lead==2?1:body;
    if(!sex){g_cc_note="Cannot tell this character's body; nothing saved.";return false;}
    std::vector<int> args;
    std::map<int,std::vector<Item>> want;
    for(size_t i=0;i<ui.picks.size();++i){
        auto& p=ui.picks[i];
        if(!p.chosen||p.arg<0)continue;
        const int k=wd_arg_kind(p.arg);
        if(!su_outfit_kind(k))continue;
        if(resolve(ui.outfit.tags[i],ui.outfit.lead,ui.lead).arg!=p.arg){
            match();g_cc_note="Wardrobe changed. Review the list again.";return false;
        }
        if(std::any_of(args.begin(),args.end(),[&](int a){return clash(a,p.arg);})){
            g_cc_note="These pieces cannot be combined. Nothing saved.";return false;
        }
        Item it=wd_arg_item(p.arg);
        auto& v=want[k];
        if(wd_stack(k)){
            if(!wd_item_in(v,it.h))v.push_back(it);
        }else v={it};
        args.push_back(p.arg);
    }
    WearSet o;
    for(auto& [k,v]:want)o.kinds[k]=v;
    int pieces=0;
    for(auto& [k,v]:o.kinds)pieces+=int(v.size());
    if(!pieces){
        g_cc_note="No clothes or accessories selected to save. Choose pieces on the review page first.";
        return false;
    }
    std::string label=modmee::gtafits::Stars::clean(ui.outfit.title,modmee::gtafits::Stars::maxTitle);
    if(label.empty())label="GTAFits "+ui.outfit.id;
    const int n=su_outfit_write_new(o,sex,label);
    if(!n)return false;
    g_cc_note="Saved as outfit "+std::to_string(n)+": "+label+".";
    logf("gtafits: outfit %d saved (%d pieces, body %d): %s",n,pieces,sex,label.c_str());
    return true;
}
bool rows(CcView& v){
    if(!ui.open)return false;
    load_stars();
    if(ui.detail.empty()&&ui.query!=g_cc.search){
        ui.query=g_cc.search;
        ui.hits=matches(ui.cards,ui.query);
        ui.page=0;
        ++revision;
        // Never cancel a pending list fetch. Delay thumbnails during rapid typing.
        if(!ui.loading){
            gtafits::cancel();
            ui.photoDue=GetTickCount64()+220;
        }
    }
    if(ui.photoDue&&GetTickCount64()>=ui.photoDue)photos();
    Result r;while(gtafits::poll(r))receive(std::move(r));
    bool detail=!ui.detail.empty();
    v.fitsList=(detail?-1:1)*(1+ui.filter*100+ui.page);
    v.keys=detail?"Enter or Left/Right change   Up/Down choose   Undo reverts a try-on"
                 :"Choose an outfit to review   Enter select   Undo reverts a try-on";
    size_t first=v.rows.size();
    if(!detail){
        cc_row(v,2,"GTAFits   /   Browse outfits");
        cc_row(v,7,"Show\x1f" "Latest|Jason|Lucia|Starred",Filter,0,cc_flags(4,ui.filter));
        cc_row(v,3,g_cc.search,A_SEARCH,0,ui.filter==3?"Search starred outfits":"Search titles in this feed");
        if(ui.filter==3)cc_row(v,4,"Starred outfits are stored locally. Selecting one opens its GTAFits page.");
        if(!ui.loading)cc_row(v,0,"Paste outfit link",Paste,0,"gtafits.com");
        cc_row(v,0,"Back to Clothes",Close);
        if(ui.filter==3&&ui.cards.empty()&&!ui.loading&&ui.error.empty())
            cc_row(v,4,"No starred outfits yet. Star one from any feed.");
        else if(!ui.cards.empty()&&ui.hits.empty())
            cc_row(v,4,ui.filter==3?"0 matches in starred outfits. Clear the search or choose another feed."
                                   :"0 matches in this feed. Clear the search or choose another feed.");
        if(!ui.hits.empty()){
            size_t pages=(ui.hits.size()+pageSize-1)/pageSize;
            auto total=std::to_string(ui.hits.size())+(ui.query.empty()?" outfits":ui.hits.size()==1?" match":" matches");
            cc_row(v,2,total+"   /   Page "+std::to_string(ui.page+1)+" of "+std::to_string(pages));
            for(size_t n=ui.page*pageSize;n<ui.hits.size()&&n<(ui.page+1)*pageSize;++n){
                size_t i=ui.hits[n];
                auto& c=ui.cards[i];
                const uint32_t id=id_number(c.id);
                cc_row(v,0,c.title,Select,int(i),ui.filter==1?"Jason   /   Review":ui.filter==2?"Lucia   /   Review":
                                                         ui.filter==3?"Starred   /   Review":"Review outfit");
                v.rows.back().pic=96;v.rows.back().outfitPhoto=c.photo;
                v.rows.back().favorite_key=id;v.rows.back().favorite=id&&g_stars.has(id);
            }
            if(ui.page+1<int(pages))cc_row(v,0,"Next page",Page,ui.page+1);
            if(ui.page)cc_row(v,0,"Previous page",Page,ui.page-1);
        }
    }else if(ui.prompt){
        cc_row(v,2,"GTAFits   /   Copy categories");
        cc_row(v,4,"Choose what to copy from this outfit. Enter or Left/Right changes Yes/No.");
        static const char* const ask[CAT_N]={"Copy clothes & accessories?","Copy hair & facial hair?",
                                             "Copy makeup & nails?","Copy tattoos?"};
        const int pm=present_mask();
        int chosen=0;
        for(int c=0;c<CAT_N;++c){
            if(!(pm&(1<<c)))continue;
            cc_row(v,7,std::string(ask[c])+"\x1f" "Yes|No",PromptToggle,c,ui.inc[c]?"10":"01",ui.inc[c]);
            if(ui.inc[c])chosen+=cat_pieces(c);
        }
        if(chosen)
            cc_row(v,0,"Copy selected categories",ApplyPrompt,0,std::to_string(chosen)+(chosen==1?" piece":" pieces"));
        else
            cc_row(v,4,"Choose at least one category with selected pieces.");
        cc_row(v,0,"Back to review",PromptBack,0,"change pieces");
    }else{
        cc_row(v,2,"GTAFits   /   Review");
        cc_row(v,0,"Back to outfits",Back);
        if(ui.outfit.lead){
            if(lead()!=ui.lead || (!ui.picks.size() && indexed()&&lead()))match();
            auto& o=ui.outfit;
            cc_row(v,4,std::string(o.lead==3?"Both leads":o.lead==1?"Jason":"Lucia")+"   /   "+o.title);
            if(!compatible())cc_row(v,4,"Wrong lead or body. Switch to the matching character to try this outfit.");
            else if(!indexed())cc_row(v,4,"Waiting for the wardrobe index. Close F5 once in free roam if needed.");
            else {
                cc_row(v,4,"Choose one per conflict. Only selected categories change. Undo before closing F5 to revert.");
                if(o.lead==3)cc_row(v,4,"Couple outfit. Select pieces for the current lead.");
            }
            for(size_t i=0;i<o.tags.size();++i){
                auto& t=o.tags[i];
                if(!compatible()||i>=ui.picks.size()){cc_row(v,4,t.label);continue;}
                auto& p=ui.picks[i];
                if(p.arg<0){cc_row(v,4,t.label+"  /  "+p.reason);continue;}
                const int k=wd_arg_kind(p.arg);
                std::string hint=p.chosen?"Selected":p.conflict?"Conflict - choose one":"Off";
                if(p.adapted)hint+=ui.lead==1?" / Jason cut":" / Lucia cut";
                cc_row(v,0,std::string(item_cat(k))+"  -  "+t.label,Toggle,int(i),hint+"   /   "+WD_SHORT[k],p.chosen);
                v.rows.back().pic=97;
            }
            if(compatible()&&count()&&indexed()){
                cc_row(v,0,"Try on selected",Try,count(),std::to_string(count())+" of "+std::to_string(o.tags.size()));
                v.rows.back().pic=82;
                if(chosen_mask()&~1)cc_row(v,4,"Hair, makeup or tattoos selected: choose which categories to copy next.");
            }else if(compatible()&&indexed())cc_row(v,4,"No pieces selected.");
            if(compatible()&&indexed()){
                static const char* const copy[CAT_N+1]={"Copy outfit & accessories","Copy hair & facial hair",
                    "Copy makeup & nails","Copy tattoos","Copy everything"};
                for(int c=0;c<CAT_N;++c){
                    const int n=cat_pieces(c);
                    cc_row(v,0,copy[c],Cat,c,n?std::to_string(n)+(n==1?" piece":" pieces"):"none");
                }
                const int all=count();
                cc_row(v,0,copy[CAT_N],Cat,CAT_N,std::to_string(all)+(all==1?" piece":" pieces"));
            }
            if(const uint32_t id=id_number(ui.outfit.id)){
                const bool starred=g_stars.has(id);
                cc_row(v,0,starred?"Unstar this outfit":"Star this outfit",Star,0,starred?"in Starred":"Starred section");
                v.rows.back().favorite_key=id;v.rows.back().favorite=starred;
            }
            const int savable=save_count();
            cc_row(v,0,"Save as Modmee outfit",SaveOutfit,0,savable?std::to_string(savable)+(savable==1?" piece":" pieces"):"none");
            if(present_mask()&~1)
                cc_row(v,4,"Hair, makeup and tattoos are not part of Modmee presets - use Copy hair/makeup/tattoos.");
            cc_row(v,0,"Back to outfits",Back);
        }
    }
    if(ui.loading)cc_row(v,4,detail?"Loading outfit...":"Loading GTAFits...");
    if(!ui.error.empty())cc_row(v,4,ui.error);
    if(!ui.loading&&(!detail||!ui.error.empty()))cc_row(v,0,detail?"Retry":"Refresh outfits",Refresh);
    for(size_t i=first;i<v.rows.size();++i)v.rows[i].transaction=revision;
    return true;
}
bool press(const CcRow& r,int chip){
    if(r.act<Open||r.act>Star)return false;
    if(!g_cc.open||g_cc.cmp||g_pe.on||g_wear_cross||g_cc.page!=P_WD-3)return true;
    if(r.act==Open){
        if(!ui.open){
            su_prev_back("GTAFits");g_cc.search.clear();g_cc_note.clear();
            ui.open=true;request();
        }
        return true;
    }
    if(!ui.open||r.transaction!=revision)return true;
    switch(r.act){
    case Filter:
        ui.filter=chip>=0&&chip<4?chip:(ui.filter+1)%4;
        request();break;
    case Refresh:
        if(ui.filter==3&&ui.detail.empty()){
            if(load_stars(true))build_star_cards();
            else ui.error="Could not read starred outfits. The file is left untouched.";
            ++revision;photos();break;
        }
        request(ui.detail);break;
    case Page:
        if(r.arg>=0&&size_t(r.arg)*pageSize<ui.hits.size()){
            gtafits::cancel();ui.page=r.arg;jump(6);photos();
        }
        break;
    case Paste:{
        auto id=clipboard();
        if(id.empty()){g_cc_note="Copy https://gtafits.com/outfit/ followed by digits only.";break;}
        ui.saved=g_cc.sel;request(id);break;
    }
    case Select:
        if(r.arg>=0&&std::find(ui.hits.begin(),ui.hits.end(),size_t(r.arg))!=ui.hits.end()){
            ui.saved=g_cc.sel;request(ui.cards[r.arg].id);
        }
        break;
    case Back:
        gtafits::cancel();ui.loading=false;ui.detail.clear();ui.outfit={};ui.picks.clear();ui.error.clear();
        ui.prompt=false;jump(ui.saved);photos();break;
    case Toggle:
        if(compatible()&&r.arg>=0&&size_t(r.arg)<ui.picks.size()){
            auto& p=ui.picks[r.arg];
            if(p.arg>=0){
                if(!p.chosen)for(auto& q:ui.picks)if(q.chosen && clash(p.arg,q.arg))q.chosen=false;
                p.chosen=!p.chosen;++revision;
            }
        }
        break;
    case Try:
        if(chosen_mask()&~1){
            const int pm=present_mask();
            for(int c=0;c<CAT_N;++c)ui.inc[c]=(pm&(1<<c))!=0;
            ui.prompt=true;++revision;++g_cc.top;g_cc.sel=1;
        }else apply(CAT_ALL);
        break;
    case Cat:
        if(r.arg>=0&&r.arg<=CAT_N){
            const int mask=r.arg==CAT_N?CAT_ALL:(1<<r.arg);
            if(!(chosen_mask()&mask)){g_cc_note="No selected pieces in that category.";++revision;break;}
            apply(mask);
        }
        break;
    case PromptToggle:
        if(r.arg>=0&&r.arg<CAT_N){
            ui.inc[r.arg]=chip==0?true:chip==1?false:!ui.inc[r.arg];
            ++revision;
        }
        break;
    case ApplyPrompt:{
        int mask=0;
        for(int c=0;c<CAT_N;++c)if(ui.inc[c])mask|=1<<c;
        apply(mask);
        break;
    }
    case PromptBack:
        ui.prompt=false;++revision;++g_cc.top;g_cc.sel=1;break;
    case Star:
        if(!ui.detail.empty())toggle_star_entry(ui.outfit.id,ui.outfit.title,star_file_for(ui.outfit.id));
        break;
    case SaveOutfit:
        save_outfit();break;
    case Close:close();jump(0);break;
    }
    return true;
}
bool toggle_star(const CcRow& r){
    if(!g_cc.open||g_cc.page!=P_WD-3||g_pe.on||g_wear_cross||!ui.open)return false;
    if(r.act==Star&&r.transaction==revision&&!ui.detail.empty()){
        toggle_star_entry(ui.outfit.id,ui.outfit.title,star_file_for(ui.outfit.id));
        return true;
    }
    if(!ui.detail.empty()||r.arg<0||size_t(r.arg)>=ui.cards.size()||!r.favorite_key||r.transaction!=revision)
        return false;
    const auto& c=ui.cards[size_t(r.arg)];
    if(id_number(c.id)!=r.favorite_key)return false;
    toggle_star_entry(c.id,c.title,c.file);
    return true;
}
}
