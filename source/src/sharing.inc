#include "sharing_npc.inc"
namespace sharing {
bool worldBackup()
{
    auto path=npc_file(g_pe.model);
    std::error_code ec;
    if (!std::filesystem::exists(path,ec) && !ec) return true;
    std::string raw;
    modmee::Document doc;
    if (read(path,raw) && doc.parse(raw,WD_N)) {
        ix::Head h;
        h.name=ix::display_name("World "+g_pe.label);
        h.kind="person";
        h.model=g_pe.model;
        auto data=ix::write(h,doc.lines);
        ix::File f;
        if (ix::parse(data,f,[](uint32_t){return true;})) {
            if (data.find("\nvariant ")!=data.npos || data.find("\nnv ")!=data.npos) {
                Draft d;
                if (legacyDraft(data,f,d) && preserve(d)) return true;
            } else if (!f.dropped && keep(recovery(),"world-",data,".txt")) return true;
        }
    }
    g_cc_note="Cannot back up previous world preset. Apply cancelled.";
    return false;
}
bool beforeLoad()
{
    if (g_cc_who!=PERSCHAR_LUCIA && g_cc_who!=PERSCHAR_JASON) {
        g_cc_note="Select Lucia or Jason before loading a story save.";
        return false;
    }
    std::error_code ec;
    std::filesystem::create_directories(recovery(),ec);
    const auto stage=recovery()/(target(g_cc_who)+"-before-"+hex(GetTickCount64())+".stage");
    if (ec || !cc_save_to(stage,true,false) || !backup(stage,g_cc_who)) {
        g_cc_note="Load paused. Cannot back up current appearance. Finish previews and check modmee_saved.";
        return false;
    }
    DeleteFileW(stage.c_str());
    return true;
}
enum { Person=1840, Restore, Toggle, SaveNPC, External, Retry };
struct Card {
    Path path;
    std::string label;
    uint64_t key=0;
    uint32_t who=0;
    bool external=false;
    std::shared_ptr<const variants::Look> base;  // a person's: read once, their adult check is made anew with every list
};
std::vector<Card> cards;
Card editing;
Path focus;
bool history=false;
int invalid=0;
bool dataFor(const Card& c,std::string& data)
{
    if (c.external) {
        std::string why;
        if (!ix_read(c.path.filename().wstring(),data,why,c.path.parent_path())) return false;
    } else if (!read(c.path,data,c.who?modmee::Document::max_bytes:ix::MAX_BYTES)) return false;
    if (digest(data)!=c.key) return false;
    if (c.who) {
        modmee::Document doc;
        return doc.parse(data,WD_N);
    }
    return true;
}
// The files of the page's folders (pages_beside: read beside the game, nothing of the mod is touched). A story character's
// copy is judged there as well (0.42.7): every load, Replace, Rename and Remove leaves one and none is ever removed, so there
// can be a thousand. Judging those took the game's own thread 100 ms, every five seconds. A person's copy is judged on the
// script thread (take): that needs the mod's own tables of people.
struct Folder { Path dir; bool external=false; };
struct Seen {
    struct File {
        Path path,ext;
        std::string bytes;
        uint32_t who=0;
        bool external=false,read=false;
        uint64_t key=0;
        bool judged=false,good=false;
        std::string label;
    };
    std::vector<File> files;
    int invalid=0;
};
void judge(Seen::File& c)
{
    c.key=digest(c.bytes);
    if (c.who) {
        modmee::Document doc;
        c.good=doc.parse(c.bytes,WD_N) && c.path.filename()==target(c.who)+"-"+hex(c.key)+".slot";
        c.label=target(c.who);
        for (auto& row:doc.lines) if (row.starts_with("skin ")) c.label+=" / "+row;
        for (auto& note:doc.comments) if (auto n=ix::saved_name(note);!n.empty()) c.label+=" "+n;
    } else if (c.ext==L".txt") {
        ix::File f;
        c.good=ix::parse(c.bytes,f,[](uint32_t){return true;}) && f.h.kind=="person";
        c.label="Legacy NPC / "+f.h.name;
    } else return;
    c.judged=true;
    c.bytes={};
}
Seen look(const std::vector<Folder>& folders,uint32_t who,bool world)
{
    Seen seen;
    for (const auto& [dir,external]:folders) {
        std::error_code ec;
        if (!std::filesystem::exists(dir,ec)) { if(ec) ++seen.invalid; continue; }
        for (auto it=std::filesystem::directory_iterator(dir,ec); !ec && it!=std::filesystem::directory_iterator(); it.increment(ec)) {
            Seen::File c;
            c.path=it->path();
            c.external=external;
            auto ext=c.path.extension();
            if (external) {
                // Match clipboard import without changing the path used to read the file.
                auto suffix=ext.native();
                for (auto& ch:suffix) if (ch>='A' && ch<='Z') ch+='a'-'A';
                ext=suffix;
            }
            if (ext==L".slot" && !external) {
                c.who=c.path.filename().wstring().starts_with(L"Jason-")?PERSCHAR_JASON:PERSCHAR_LUCIA;
                if (c.who!=who || world) continue;
            } else if (ext!=L".mmchar" && ext!=L".mmnpc" && (external || ext!=L".txt")) continue;
            c.ext=ext;
            std::string why;
            c.read=external?ix_read(c.path.filename().wstring(),c.bytes,why,dir):
                read(c.path,c.bytes,c.who?modmee::Document::max_bytes:ix::MAX_BYTES);
            if (c.read) try { judge(c); } catch (...) { c.judged=true; c.good=false; c.bytes={}; }
            seen.files.push_back(std::move(c));
        }
        if (ec) ++seen.invalid;
    }
    return seen;
}
modmee::LastAnswer<Seen> seen;
void take(const Seen& got)
{
    std::map<std::pair<Path,uint64_t>,Card> before;  // the people of the last list: the same file is not read again
    for (auto& c:cards) if (c.base) before.emplace(std::pair{c.path,c.key},std::move(c));
    cards.clear();
    invalid=got.invalid;
    for (const auto& file:got.files) {
            if (!file.read) { ++invalid; continue; }
            Card c;
            c.path=file.path;
            c.external=file.external;
            c.who=file.who;
            c.key=file.key;
            if (file.judged) {
                if (!file.good) { ++invalid; continue; }
                c.label=file.label;
            } else if (auto known=before.find({c.path,c.key});known!=before.end()) {
                if (!variants::acceptable(*known->second.base)) { ++invalid; continue; }
                cards.push_back(std::move(known->second));
                before.erase(known);
                continue;
            } else {
                Draft d;
                if (!Draft::decode(file.bytes,d)) { ++invalid; continue; }
                c.label=(file.ext==L".mmnpc"?"Original / ":"NPC / ")+d.name;
                if (history) c.label+=" / tint "+std::to_string(d.skin);
                c.base=std::make_shared<const variants::Look>(std::move(d.base));
            }
            c.label+="  ["+hex(c.key).substr(0,6)+"]";
            cards.push_back(std::move(c));
    }
    std::sort(cards.begin(),cards.end(),[](const auto& a,const auto& b){
        return std::tie(a.external,a.label,a.path)<std::tie(b.external,b.label,b.path);
    });
}
std::vector<Folder> folders()
{
    if (history) return {{recovery(),false}};
    return {{library(),false},{variants::folder("saved"),false},{variants::folder("import"),true},{ix_dir(),true}};
}
// Whose cards they are: another character's, or the recovery copies, are another question.
uint64_t about() { return uint64_t(history)<<32 | (g_pe.on?0u:g_cc_who); }
void scan()  // here and now
{
    scanned=g_now;
    seen.own(about());
    take(look(folders(),g_cc_who,g_pe.on));
}
void rows(CcView& v)
{
    static uint64_t previous=0;
    if (about()!=previous) scanned=-1e9;
    previous=about();
    if (page_reading(seen,about())) cards.clear(),invalid=0;
    page_look(seen,about(),scanned,5,[all=folders(),who=g_cc_who,world=bool(g_pe.on)]{ return look(all,who,world); },take);
    if (!retry.empty()) cc_row(v,0,"Retry unsaved NPC backups",Retry,0,"Memory only until exit");
    if (g_pe.on) cc_row(v,0,"Save current character",SaveNPC,g_pe.session,"Private NPC copy");
    cc_row(v,0,"Import copied file",A_IX_PASTE,0,"Ctrl+V");
    cc_row(v,0,g_ix_last.empty()?"Open shared folder":"Show last export",A_IX_REVEAL,0,
           g_ix_last.empty()?ix_dir_text():ix_u8(g_ix_last.wstring()));
    cc_row(v,0,history?"Back to saved NPCs":"Recovery copies",Toggle,0,"Restore as new");
    if (!cards.empty() || history) {
        cc_row(v,2,history?"Recovery / Enter restores a copy":"NPCs / Enter loads a private preview");
        cc_row(v,4,history?"Story backups appear on their own character. Restore keeps current edits.":
            "Partial appearance. Colours, height and hidden details may differ. F2 saves a named copy.");
    }
    if (page_reading(seen,about())) cc_row(v,4,"Reading the folder...");
    if (invalid) cc_row(v,4,std::to_string(invalid)+" unreadable entries. Check file version and folder access.");
    for (size_t i=0;i<cards.size();++i) {
        const auto& c=cards[i];
        bool naming=g_slot_edit.n==-1 && editing.path==c.path && editing.key==c.key;
        if (naming || focus==c.path) { g_cc.sel=int(v.rows.size()); focus.clear(); }
        auto title=naming?(g_slot_edit.name.empty()?"Type a name...":g_slot_edit.name+"|"):c.label;
        cc_row(v,6,title,history?Restore:c.external?External:Person,int(i),history?"Restore":c.external?"Import":"Preview");
        auto& r=v.rows.back();
        r.transaction=c.key;
        r.shareable=!history && !c.external;
        r.naming=naming;
        if (int(v.rows.size())==g_cc.sel+1) v.enter=naming?"Save name":history?"Restore":c.external?"Import":"Load";
    }
}
bool save(Draft& d,bool name)
{
    Path path;
    if (!preserve(d,&path)) {
        g_cc_note="Cannot save private copy. Check adult eligibility, space and modmee_saved access. Source kept.";
        return false;
    }
    history=false;
    focus=path;
    if (name) {
        editing={path,d.name,digest(d.encode())};
        g_slot_edit={-1,g_cc_who,d.name,true};
    }
    g_cc_note="Saved private NPC. Original in Recovery copies. Partial appearance. Enter saves name, Esc keeps copy.";
    return true;
}
bool rename(const std::string& name)
{
    std::string data;
    Draft d;
    if (!dataFor(editing,data) || !Draft::decode(data,d)) {
        g_cc_note="Saved copy changed. Cancel and select it again.";
        return false;
    }
    d.name=name;
    if (!save(d,false)) return false;
    g_cc_note="Named copy saved. Original retained. Select and press Ctrl+C to share.";
    return true;
}
void restore(const Card& c,const std::string& bytes)
{
    if (c.who) {
        if (g_pe.on || c.who!=g_cc_who || c.path.filename()!=target(c.who)+"-"+hex(digest(bytes))+".slot") {
            g_cc_note="Select the correct story character and retry."; return;
        }
        for (int n=1;n<=40;++n) {
            std::error_code ec;
            if (std::filesystem::exists(slot(c.who,n),ec)) continue;
            if (ec || !writeNew(slot(c.who,n),bytes)) {
                g_cc_note="Restore failed. Check modmee_saved access. Existing saves kept."; return;
            }
            // The place may be a removed character's: its portrait goes, as for an import.
            const uint32_t key=tb_slot_key(c.who==PERSCHAR_JASON,n);
            if (!g_su_thumb_dir.empty()) DeleteFileW(tb_path(SU_TB_PORTRAIT,key).c_str());
            tb_set_have(SU_TB_PORTRAIT,key,2);
            cc_slots_scan();
            g_pe_slots_at=-1e9;
            g_focus_slot=n;
            history=false;
            scanned=-1e9;
            g_cc_note="Restored to new "+target(c.who)+" slot "+std::to_string(n)+". Enter loads it.";
            return;
        }
        g_cc_note="All 40 slots occupied. No files replaced.";
    } else {
        importBytes(bytes,c.path);
    }
}
struct Request {
    Draft draft;
    ix::File legacy;
    uint64_t model=0;
    uint32_t generation=0;
    double until=0;
    bool waiting=false;
    unsigned revision=0;
} pending;
void tick()
{
    if (!pending.model) return;
    if (!g_cc.open || g_load_screen || g_load_now || pending.generation!=g_load_over_gen || g_now>pending.until+(variants::ui.find.on?variants::Search::limit:0)) {
        if (g_cc.open && !pending.waiting && pending.revision==variants::ui.revision &&
            variants::ui.page==variants::Browser::Preview) variants::back();
        pending={};
        g_cc_note="NPC preview cancelled or timed out. Saved copy kept. Retry Load.";
        return;
    }
    if (pending.waiting) {
        if (g_pe.on || (g_doll.st!=CcDoll::Off && g_doll.st!=CcDoll::On)) return;
        pending.waiting=false;
        auto& ui=variants::ui;
        if (pending.legacy.h.kind=="person") {
            auto hashes=cc_people_hashes();
            auto it=std::find(hashes.begin(),hashes.end(),pending.model);
            if (it==hashes.end() || !npc_pick_index(int(it-hashes.begin()))) {
                pending={};
                g_cc_note="Legacy NPC unavailable on this installation."; return;
            }
            g_npc_browse=true;
            g_doll.model=g_npc.model;
            g_doll.want_who=g_npc.who;
            g_doll.up=g_ccam_doll_up;
            g_doll.want=true;
        } else {
            ui.lead=g_subj.on?g_subj.who:g_who_played;
            if (!variants::start(pending.draft.base)) { pending={}; return; }
            pending.revision=ui.revision;
            g_npc_browse=true;
            g_cc.page=P_PEOPLE;
        }
        return;
    }
    if (pending.legacy.h.kind=="person") {
        if (g_npc.model!=pending.model || !g_doll.want || (g_pe.on && (g_pe.session<=0 || g_pe.dirty))) {
            pending={}; return;
        }
        if (!g_pe.on || !g_pe.base_ok || g_pe.look_apply || g_pe.model!=pending.model) return;
        auto f=std::move(pending.legacy);
        pending={};
        ix_put_on_person(f,L"legacy NPC");
        g_cc_note="Partial legacy preview. "+g_cc_note;
        return;
    }
    auto& ui=variants::ui;
    if (ui.page!=variants::Browser::Preview || ui.revision!=pending.revision) { pending={}; return; }
    if (ui.checked && !ui.equipped) {
        g_cc_note="Original pieces not confirmed. Retry Load when the outfit is available.";
        return;
    }
    if (!ui.checked || !ui.equipped || !g_pe.base_ok || ui.session<=0 || ui.session!=g_pe.session) return;
    pending.draft.base.kit=ui.target.kit;  // the outfit their clothes were found in (npc_variants.inc, search_done)
    g_cc_note=apply(pending.draft);
    pending={};
    ui.show(variants::Browser::Closed);
    g_cc.page=P_BODY;
}
void load(const std::string& data)
{
    Request next;
    if (pending.model || !g_wd_slots_done || ol_busy() || (g_pe.on && g_pe.session<=0)) {
        g_cc_note="Wait for the current preview and wardrobe to finish, then retry Load."; return;
    }
    if (Draft::decode(data,next.draft)) next.model=next.draft.base.model;
    else {
        g_ix_probe_left=64;
        if (!ix::parse(data,next.legacy,ix_known) || next.legacy.h.kind!="person" ||
            !variants::allowed(next.legacy.h.model)) {
            g_cc_note="NPC unavailable or damaged. No preview started."; return;
        }
        next.model=next.legacy.h.model;
    }
    if (!guard()) return;
    next.generation=g_load_over_gen;
    next.until=g_now+25;
    next.waiting=true;
    pending=std::move(next);
    if (g_pe.on) { g_pe.leave(); g_doll.want=false; }
    g_cc_note="Loading private NPC preview. World unchanged.";
    tick();
}
bool press(const CcRow& r,int chip)
{
    if (r.act<Person || r.act>Retry) return false;
    if (g_cc.page!=P_SAVED || g_cc.cmp) return true;
    if (r.act==Retry) {
        std::erase_if(retry,[](const auto& pair){return preserve(pair.second);});
        g_cc_note=retry.empty()?"Backups written. Open Recovery copies.":"Backup still unavailable. Check space and write access.";
        return true;
    }
    if (r.act==Toggle) {
        history=!history;
        scanned=-1e9;
        g_cc.sel=0;
        return true;
    }
    if (r.act==SaveNPC) {
        Draft d;
        if (g_pe.session<=0 || r.arg!=g_pe.session || !current(d)) g_cc_note="Wait for the NPC preview to finish reading, then save.";
        else save(d,true);
        return true;
    }
    if (r.arg<0 || size_t(r.arg)>=cards.size()) return true;
    const auto c=cards[r.arg];
    std::string bytes;
    if (c.key!=r.transaction || history!=(r.act==Restore) || !dataFor(c,bytes)) {
        scanned=-1e9;
        g_cc_note="File missing or changed. Select it again.";
    } else if (r.act==Restore) restore(c,bytes);
    else if (r.act==External) importBytes(bytes,c.path);
    else if (chip==101) {
        Draft d;
        if (!Draft::decode(bytes,d)) g_cc_note="Load this legacy NPC and save a new named copy.";
        else {
            editing=c;
            g_slot_edit={-1,g_cc_who,d.name,true};
        }
    } else if (chip==102) {
        Path out;
        if (exportFile(ix_dir(),L"NPC-"+ix_w(hex(c.key)),c.path.extension().wstring(),bytes,out)) ix_shared(out);
        else exportError();
    } else load(bytes);
    return true;
}
} // sharing
