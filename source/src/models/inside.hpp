// SPDX-License-Identifier: GPL-3.0-or-later
// F5 -> Models, the jobs that run in the editor itself (0.42.6): is the player signed in, search, pages and pictures, the
// listing and the file of a download, and with the player's own API token (token.hpp) also the address of that file. Until
// 0.42.5 modmee_online.exe did them. A job runs on a thread of its own (core/asker.hpp), gets copies of what it needs and
// hands back one Task; it never touches the game, the editor or modmee.log. A downloaded file is written to disk and nothing
// else: the converter looks into it, outside the game's process.
// No Windows in here, so tests/model_net.cpp runs all of it.
#pragma once
#include "marker.hpp"
#include "net.hpp"
#include "service.hpp"
#include <atomic>
#include <fstream>
#include <memory>
#include <mutex>
#include <thread>

namespace mgs::models::inside {

// What F5 asks for.
struct Ask{
    enum What { Session, Search, Listing, File, Paste, Address, SignOut } what=Session;
    string query,cursor;
    int sort=0;
    fs::path plugins;     // Search: the imported characters lie there, the page says how many. Listing, File: the downloaded models
    fs::path window;      // Session: the program of Modmee's sign-in window. A package may come without it
    fs::path profile;     // SignOut, without that program: the window's own folder (marker.hpp)
    string id,check;      // Listing: which model, and the fingerprint of what the player read. Address, File: which model
    Token token;          // Address: the player's own
    Delivery file;        // File: where it lies (delivery.hpp: locate)
    string listing;       // File: the site's own answer about the model, kept beside the file for the converter
    fs::path into;        // File: a folder of its own in modmee_garments/jobs
    bool guard=true;      // modmee.ini fault_guard
};

// What Session answers when there is no such program here: that is no fault, and a sign-in of a version that had one opens
// nothing without it. The rest stands behind it when such a sign-in is still on this PC.
constexpr const char* NoWindow="models no window";
// Only the signed-in window gets such a file (Public::locate).
constexpr const char* OwnPageOnly="Sketchfab gives this file to its own page only. Use Sign in with Sketchfab for this model.";

// So many jobs may be on their way at a time, with those nobody waits for any more: a server that says nothing holds its
// thread for up to half a minute.
constexpr size_t MostAtOnce=4;

// One job on its way. The page looks at it once per tick, the thread writes into it. After stop() the page is told so at once;
// the thread ends at its next step, and whatever it still brings is dropped.
class Task{
    std::mutex mx;
    int pct=0,over=0;     // over: 0 on its way, 1 done, 2 failed (gstudio::poll has the same numbers)
    string step,answer;
    Page page;
    Token token;
    std::atomic<bool> off{false};
public:
    void stop(){off=true;}
    const std::atomic<bool>& stopped()const{return off;}
    void say(int p,const string& s){
        std::lock_guard lock(mx);
        pct=p;step=s;
    }
    // The last word of a job. An error here (no memory for a copy) must not leave the page waiting.
    void end(bool good,const string& text,Page p={})noexcept{
        std::lock_guard lock(mx);
        if(over)return;
        over=good?1:2;
        try{answer=text;page=std::move(p);}catch(...){over=2;answer.clear();page={};}
    }
    // A pasted token goes this way, never through the words above: those are shown, and they stand in modmee.log.
    void keep(const Token& t){
        std::lock_guard lock(mx);
        token=t;
    }
    Token taken(){
        std::lock_guard lock(mx);
        const Token t=token;
        token.wipe();
        return t;
    }
    // Never waits: while the thread is writing, the job is still on its way.
    int look(int& p,string& s,string& text,Page& out){
        if(off)return 2;
        std::unique_lock lock(mx,std::try_to_lock);
        if(!lock)return 0;
        p=pct;
        if(!step.empty())s=step;
        if(!over)return 0;
        text=std::move(answer);out=std::move(page);
        return over;
    }
};

// What a job needs from the world around it.
struct Outside{
    virtual ~Outside()=default;
    virtual std::unique_ptr<net::Line> line()=0;            // a new connection
    virtual gtafits::Picture picture(string data)=0;        // decoded, at most 320 x 320; nothing when it is no picture
    virtual long long signedUntil()=0;                      // WebMarker::until
    virtual Token pasted()=0;                               // what the player copied, if it can be a token
};

// The catalog's requests (service.hpp): public ones only, no login of any kind. The player's token has its own way (locate).
struct Public final:Transport{
    Outside& out;
    const Task& task;
    Public(Outside& o,const Task& t):out(o),task(t){}
    string ask(net::Kind kind,const string& url){
        const auto line=out.line();
        return net::text(*line,kind,url,[&]{return task.stopped().load();});
    }
    // Where the file of a model lies, asked with the player's token: one question to one address, as Sketchfab documents it.
    Delivery locate(const string& id,const Token& token,const Job& job){
        return delivery::locate([&](const string& path){
            const string url="https://api.sketchfab.com"+path;
            if(!net::takesToken(url))fail(OwnPageOnly);
            const auto line=out.line();
            return net::text(*line,net::Kind::Api,url,[&]{return task.stopped().load();},&token);
        },id,job);
    }
    void authorize(bool)override{fail("Sign-in unavailable in this build.");}
    string api(bool hub,string path,string method,string form)override{
        if(hub||method!="GET"||!form.empty())fail("Invalid provider.");
        return ask(net::Kind::Api,"https://api.sketchfab.com"+path);
    }
    string bytes(string url,size_t limit)override{
        if(limit!=gtafits::maxImage)fail("Invalid provider.");
        return ask(net::Kind::Picture,url);
    }
    gtafits::Picture thumbnail(string data)override{return out.picture(std::move(data));}
};

// Takes the folder of a download away again. A program that was stopped a moment ago may still hold the file. What cannot
// go now goes with the first look at Custom clothing in the next session (gs_ui.hpp: clean_jobs).
inline void forget(const fs::path& folder)noexcept{
    try{
        if(folder.parent_path().filename()!="jobs"||!u8(folder.filename()).starts_with("download-")||is_link(folder)||is_link(folder.parent_path()))return;
        for(int i=0;i<5;++i){
            std::error_code ec;
            fs::remove_all(folder,ec);
            if(!ec)return;
            std::this_thread::sleep_for(std::chrono::milliseconds(200));
        }
    }catch(...){}
}
// Ends the sign-in of Modmee's window on this PC without that window: its folder holds nothing else, and Modmee made it. The
// date by which F5 knows of the sign-in goes last, so one that could not be ended is still offered.
inline bool signOut(const fs::path& profile){
    if(profile.filename()!="SketchfabBrowser"||!profile.is_absolute()||is_link(profile))return false;
    const auto data=profile/"EBWebView";  // the window's cookies are in there (websession.cpp)
    for(int i=0;i<5;++i){
        std::error_code ec;
        fs::remove_all(data,ec);
        if(!ec&&!fs::exists(data,ec)&&!ec){
            WebMarker(profile).erase();
            fs::remove(profile,ec);  // (only when it is empty now)
            return true;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
    }
    return false;
}
// The file of a model, piece by piece to disk. The signed address is used once and then forgotten.
inline void download(Public& net,const Ask& ask,const Job& job){
    constexpr const char* disk="Could not write the download to disk. Check the free space.";
    const string what=ask.file.gltf?"Downloading a glTF archive":"Downloading a self-contained GLB";
    const long long size=ask.file.size,whole=size>0?size:(long long)MaxModel;
    const auto half=[&]{fail(ask.file.gltf?"Incomplete glTF archive.":"Incomplete GLB.");};
    job.step(35,what);
    if(!ask.plugins.empty())needRoom(ask.plugins,uint64_t(std::max(size,0ll)),ask.id);  // (0.42.7; an archive says its own size, not the model's)
    const auto jobs=ask.into.parent_path();
    if(!ask.into.is_absolute()||is_link(jobs)||is_link(jobs.parent_path()))fail(disk);
    std::error_code ec;
    fs::create_directories(jobs,ec);
    if(!fs::create_directory(ask.into,ec))fail(disk);
    // From here on the folder is this job's own: unless all of it arrived, it goes away again.
    struct Folder{const fs::path& at;bool keep=false;~Folder(){if(!keep)forget(at);}}folder{ask.into};
    std::ofstream list(ask.into/"listing.json",std::ios::binary),file(ask.into/"model.part",std::ios::binary);
    if(!list.write(ask.listing.data(),std::streamsize(ask.listing.size()))||!list.flush()||!file)fail(disk);
    long long got=0,told=0;
    const auto line=net.out.line();
    net::fetch(*line,net::Kind::Model,ask.file.url,[&]{return net.task.stopped().load();},[&](const char* p,size_t n){
        got+=(long long)n;
        if(size>=0&&got>size)half();
        if(!file.write(p,std::streamsize(n)))fail(disk);
        if(const auto mb=got>>20;mb!=told){
            told=mb;
            job.step(35+int(45*got/whole),what+"   /   "+std::to_string(mb)+(size>0?" of "+std::to_string((size+(1<<20)-1)>>20):"")+" MB");
        }
    });
    if(!got||(size>=0&&got!=size))half();
    file.close();
    if(!file)fail(disk);
    folder.keep=true;
}

inline void work(Outside& out,Task& task,const Ask& ask){
    try{
        Job job;
        job.cancel=&task.stopped();
        job.progress=[&](int p,const string& s){task.say(p,s);};
        job.check();
        Public net(out,task);
        Page page;
        switch(ask.what){
        case Ask::Session:{
            const auto until=out.signedUntil();
            std::error_code ec;
            if(!ask.window.empty()&&!fs::is_regular_file(ask.window,ec))
                task.end(true,string(NoWindow)+(until>0?", signed in before":""));
            else task.end(true,until>0?"models until "+std::to_string(until):string("models"));
            break;
        }
        case Ask::SignOut:
            if(!signOut(ask.profile))fail("Could not sign out on this PC. Restart Windows and try again.");
            task.end(true,"models");
            break;
        case Ask::Search:
            page=browse(net,sketchfab,ask.query,ask.sort,ask.cursor,job);
            page.slotsUsed=occupiedSlots(ask.plugins);
            task.end(true,"models",std::move(page));
            break;
        case Ask::Listing:
            if(!ident(ask.id,false))fail("Invalid model selection.");
            if(!ask.plugins.empty())needRoom(ask.plugins,0,ask.id);  // 0.42.7: said now and not after the whole download
            job.step(5,"Rechecking author and conditions");
            page.listing=net.api(false,"/v3/models/"+ask.id,"GET",{});
            page.cards.push_back(recheck(json::parse(page.listing),sketchfab,ask.id,ask.check));
            task.end(true,"models",std::move(page));
            break;
        case Ask::Paste:{
            const Token token=out.pasted();
            if(!token)fail("There is no API token in the clipboard. Copy the whole token, then paste it here.");
            task.keep(token);
            task.end(true,"models");
            break;
        }
        case Ask::Address:
            page.file=net.locate(ask.id,ask.token,job);
            task.end(true,"models",std::move(page));
            break;
        case Ask::File:
            download(net,ask,job);
            task.end(true,"models");
            if(task.stopped())forget(ask.into);   // (nobody waits for it any more)
            break;
        }
    }
    catch(const Cancelled&){task.end(false,{});}
    catch(const Error& e){task.end(false,clean(e.what(),200));}
    catch(...){task.end(false,"Could not complete the request.");}
}

// The job on Windows (net_windows.cpp). Only ever on a thread of its own.
void run(Task& task,const Ask& ask);

} // namespace mgs::models::inside
