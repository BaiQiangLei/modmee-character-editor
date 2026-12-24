// SPDX-License-Identifier: GPL-3.0-or-later
// modmee_online.exe on Windows (online_main.cpp): Modmee's Sketchfab sign-in window (websession.hpp), signing out, and the one
// question only the signed-in window gets an answer to: where the file of a model lies. The program opens no connection of its
// own and writes nothing that came from the net; searching and downloading is the editor's (inside.hpp).
// The player's login cookie stays inside that window's profile and is only used by the page itself. No password, no cookie and
// no answer of the site goes to the editor or its log, only the signed address of one file.
#include <windows.h>
#include "delivery.hpp"
#include "marker.hpp"
#include "registration.hpp"
#include "websession.hpp"
#include "wire.hpp"

namespace mgs::models {
namespace {
// Signing in through the player's own browser needs a verified app registration, and no build has one. Its parts
// (app_signin.hpp) are in no program: whoever enables a registration has to put them into one first.
static_assert(!registration(false).enabled()&&!registration(true).enabled());

web::Options webOptions(){
    web::Options o;
    o.profile=web::defaultProfile();
    return o;
}
// F5 only needs to know that a sign-in happened, and reads this file by itself (marker.hpp). It holds no cookie, token or
// password. A download that the site refuses clears it.
WebMarker webMarker(){return WebMarker(web::defaultProfile());}

// The player signs in on sketchfab.com in Modmee's window. Returns until when the sign-in counts.
long long login(const Job& job,bool named){  // named: the title of the window names the open site
    // Only the interactive editor has the private acknowledgement pipe.
    HANDLE input=GetStdHandle(STD_INPUT_HANDLE);
    if(GetFileType(input)!=FILE_TYPE_PIPE||GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE)fail("Start sign-in from Models.");
    for(auto h:{input,GetStdHandle(STD_OUTPUT_HANDLE),GetStdHandle(STD_ERROR_HANDLE)})
        if(!SetHandleInformation(h,HANDLE_FLAG_INHERIT,0))fail("Cannot start sign-in.");
    auto o=webOptions();
    o.named=named;
    (void)web::signIn(o);
    job.step(95,"Finishing sign-in");
    char ack=0;DWORD got=0;
    if(!(ReadFile(input,&ack,1,&got,nullptr)&&got==1&&ack=='1')){
        // Cancelled in F5 after the site accepted the login: do not keep it.
        try{(void)web::signOut(o);}catch(...){}
        webMarker().erase();
        fail("Sign-in cancelled.");
    }
    return webMarker().write();
}
void logout(){
    const bool cleared=web::signOut(webOptions());
    webMarker().erase();
    if(!cleared)fail("Could not sign out on this PC.");
}
// Requests that need the player's login run inside Modmee's signed-in window. The answers hold
// the site's download choices or a short-lived signed file address, never a cookie.
string webFetch(const std::vector<string>& paths,size_t limit){
    const auto mark=webMarker();
    if(!mark.until())fail("Session expired. Sign in again.");
    const auto replies=web::fetchAll(webOptions(),paths,limit,true);
    const auto r=web::pick(replies);
    if(r.status==200){(void)mark.write();return r.body;}
    if(r.status==429)fail("Rate limit reached. Wait a few minutes before retrying.");
    if(r.status==401){
        for(const auto& x:replies)
            if(x.path=="me"&&x.status==200)fail("Sketchfab did not accept this login for downloads. Sign out, sign in again and retry.");
        mark.erase();
        fail("Session expired. Sign in again.");
    }
    if(r.status==403)fail("Sketchfab refused this download. The model may no longer be downloadable.");
    if(r.status==404)fail("Model not found. Search again.");
    if(r.status==0)fail("Provider connection failed. Check your network and retry.");
    fail("Provider returned HTTP "+std::to_string(r.status)+".");
}
// The two questions of delivery::locate: a model's download choices, and the site's own address of one archive of it.
string ask(const string& path){
    if(delivery::archivePath(path))return webFetch({path},64<<10);
    const string head="/v3/models/",tail="/download";
    if(path.size()!=head.size()+32+tail.size()||!path.starts_with(head)||!path.ends_with(tail))fail("Invalid provider.");
    const string id=path.substr(head.size(),32);
    if(!ident(id,false))fail("Invalid model selection.");
    return webFetch({"/v3/models/"+id+"/download","/i/models/"+id+"/download",
        "https://api.sketchfab.com/v3/models/"+id+"/download"},2<<20);
}
} // namespace

int runWindows(const std::map<string,string>& opts){
    try{
        auto get=[&](string key){auto i=opts.find(key);return i==opts.end()?string{}:i->second;};
        if(get("--provider")!="sf")fail("Invalid provider.");
        const auto mode=get("--mode");
        Job job;
        job.progress=[](int n,const string& s){printf("PROGRESS %d %s\n",n,s.c_str());fflush(stdout);};
        Page p;
        long long until=0;
        if(mode=="login"){
            job.step(10,"Sign in to Sketchfab in the Modmee window");
            until=login(job,get("--title")!="plain");
        }
        else if(mode=="logout")logout();
        else if(mode=="address")p.file=delivery::locate(ask,get("--id"),job);
        else fail("Unknown sign-in action.");
        sendPage(p,[](const string& line){puts(line.c_str());});
        if(until)printf("OK models until %lld\n",until);
        else puts("OK models");
        return 0;
    }catch(const Error& e){
        string message=clean(e.what(),200);
        printf("FAIL %s\n",message.c_str());
    }catch(...){puts("FAIL Could not complete the request.");}
    return 1;
}
} // namespace mgs::models
