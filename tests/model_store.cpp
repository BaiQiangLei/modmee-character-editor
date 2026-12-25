// SPDX-License-Identifier: GPL-3.0-or-later
// tests/model_store.py: the store of downloaded models (models/store_room.hpp, service.hpp saveSketchfab, inside.hpp). Room is
// asked for before a download and the answer names the folder, folders that hold no model are stepped over, and a refused last
// step leaves nothing behind and can be done again. The production code against a stand-in for Sketchfab. It also compiles
// against 0.42.6, where the same steps are red.
//   ./model_store <a GLB file>
#include "models/inside.hpp"
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <map>
#include <sys/syscall.h>
#include <unistd.h>
using namespace mgs;
namespace mb=mgs::models;
namespace in=mgs::models::inside;
using std::string;

// Windows refuses to move a folder while another program has a file in it open. Here the next `refuse` tries to move a
// finished download into the store are refused; everything else goes to the system.
static std::atomic<int> refuse{0},refused{0};
extern "C" int rename(const char* from,const char* to) noexcept{
    const char* name=strrchr(from,'/');
    name=name?name+1:from;
    if(refuse>0&&!strncmp(name,"incoming-sketchfab-",19)){--refuse;++refused;return errno=EACCES,-1;}
    return int(syscall(SYS_renameat,AT_FDCWD,from,AT_FDCWD,to));
}

static int bad=0;
static void check(bool ok,const string& what,const string& said={}){
    printf("%s %s%s\n",ok?"PASS":"FAIL",what.c_str(),said.empty()?"":("   ["+said.substr(0,150)+"]").c_str());
    fflush(stdout);
    bad+=!ok;
}
static const string ID="0123456789abcdef0123456789abcdef",OTHER="fedcba9876543210fedcba9876543210";
static string listing(const string& id=ID){
    return R"({"uid":")"+id+R"(","name":"Blue shirt","user":{"username":"demo"},"license":{"uid":"322a749bcfa841b29dff1e8a1bb74b0b","label":"CC Attribution"},"thumbnails":{"images":[]},"isDownloadable":true,"isAgeRestricted":false})";
}
static mb::Card card(const string& id=ID){return mb::parseCard(json::parse(listing(id)),false);}

// Sketchfab, as the editor's own thread asks it: every address that was asked for, and one answer.
struct Server:in::Outside{
    std::vector<string> asked;
    string body;
    struct Connection:mb::net::Line{
        Server& s;size_t sent=0;
        explicit Connection(Server& x):s(x){}
        int open(const string& host,const string& path,const string&)override{s.asked.push_back(host+path);return 200;}
        int read(char* to,int room)override{
            const size_t n=std::min(size_t(room),s.body.size()-sent);
            memcpy(to,s.body.data()+sent,n);sent+=n;return int(n);
        }
        long long now()override{return 0;}
    };
    std::unique_ptr<mb::net::Line> line()override{return std::make_unique<Connection>(*this);}
    gtafits::Picture picture(string)override{return {};}
    long long signedUntil()override{return 0;}
    mb::Token pasted()override{return {};}
};
struct Done{int over=0;string text;};
static Done run(Server& s,const in::Ask& ask){
    in::Task t;in::work(s,t,ask);
    Done d;int p=0;string step;mb::Page page;d.over=t.look(p,step,d.text,page);return d;
}

static fs::path store(const fs::path& plugins){return lib::root(plugins)/"sketchfab";}
static fs::path model(const fs::path& plugins,int i){char name[65];snprintf(name,sizeof name,"%064x",i);return store(plugins)/name;}
// `count` other models. bytes: how large each one's file is (nothing is written, so that costs no room on this disk).
static void fill(const fs::path& plugins,int count,uint64_t bytes=1000){
    for(int i=1;i<=count;++i){
        fs::create_directories(model(plugins,i));
        std::ofstream(model(plugins,i)/"model.glb",std::ios::binary)<<"glTF";
        fs::resize_file(model(plugins,i)/"model.glb",bytes);
    }
}
static size_t halfDone(const fs::path& plugins){
    size_t n=0;std::error_code ec;
    for(auto& x:fs::directory_iterator(lib::root(plugins),ec))n+=u8(x.path().filename()).starts_with("incoming-");
    return n;
}
static std::vector<uint8_t> shirt;
static string sha;
static string save(const fs::path& plugins,const mb::Card& c=card()){
    try{return "saved "+mb::saveSketchfab(plugins,c,shirt,{});}
    catch(const std::exception& e){return e.what();}
}
static bool inPlace(const fs::path& plugins){
    std::error_code ec;
    return fs::file_size(store(plugins)/sha/"model.glb",ec)==shirt.size()&&!ec&&fs::file_size(store(plugins)/sha/"CREDIT.txt",ec)>40&&!ec&&!halfDone(plugins);
}
static bool namesTheFolder(const string& said){return said.find("plugins\\modmee_garments\\sketchfab")!=string::npos&&said.size()<200;}

static void room(const fs::path& base){
    {   const auto p=base/"63";fill(p,63);const auto r=save(p);
        check(r=="saved "+sha&&inPlace(p),"63 models are there, the 64th is saved",r);}
    {   const auto p=base/"64";fill(p,64);const auto r=save(p);
        check(!r.starts_with("saved")&&!halfDone(p),"64 models are there: no more",r);
        check(namesTheFolder(r),"the answer says which folder to look into",r);}
    {   const auto p=base/"full-with-it";fill(p,63);save(p);const auto r=save(p);
        check(r=="saved "+sha,"with a full store the model that is there already still loads",r);}
    {   const auto p=base/"bytes";fill(p,11,90ull<<20);auto r=save(p);
        check(r=="saved "+sha,"990 MiB are there: one more goes in",r);
        fill(p,12,90ull<<20);fs::remove_all(store(p)/sha);r=save(p);
        check(!r.starts_with("saved")&&namesTheFolder(r),"more than 1 GiB: no, with the folder's name",r);}
}
static void others(const fs::path& base){
    {   const auto p=base/"lost";fill(p,2);fs::remove(model(p,1)/"model.glb");const auto r=save(p);
        check(r=="saved "+sha&&inPlace(p),"a folder without its model.glb stops no other download",r);}
    {   const auto p=base/"own-folder";fill(p,2);fs::create_directories(store(p)/"unused");std::ofstream(store(p)/"unused"/"a.glb")<<"mine";
        const auto r=save(p);
        check(r=="saved "+sha&&fs::exists(store(p)/"unused"/"a.glb"),"the player's own folder in there stops no download and stays",r);}
    {   const auto p=base/"link";fill(p,2);fs::create_directories(base/"elsewhere");fs::create_directory_symlink(base/"elsewhere",store(p)/"link");
        const auto r=save(p);
        check(r=="saved "+sha&&fs::is_symlink(store(p)/"link"),"a link in there stops no download and stays",r);}
    {   const auto p=base/"64-others";fill(p,40);
        for(int i=0;i<70;++i)fs::create_directories(store(p)/("mine "+std::to_string(i)));
        const auto r=save(p);
        check(r=="saved "+sha,"40 models and 70 other folders: only the models count",r);}
    {   const auto p=base/"same";save(p);fs::remove(store(p)/sha/"model.glb");const auto r=save(p);
        check(r=="saved "+sha&&inPlace(p),"the model whose own folder has lost its model.glb gets it again",r);}
    {   const auto p=base/"same-empty";fs::create_directories(store(p)/sha);const auto r=save(p);
        check(r=="saved "+sha&&inPlace(p),"its folder is there and empty: model and credits come back",r);}
    {   const auto p=base/"changed";save(p);std::ofstream(store(p)/sha/"model.glb",std::ios::binary)<<"changed";const auto r=save(p);
        check(r=="Cached model changed. Check the matching Sketchfab hash folder.","a changed model.glb is still refused",r);}
    {   const auto p=base/"linked-store";fs::create_directories(lib::root(p));fs::create_directory_symlink(base/"elsewhere",store(p));const auto r=save(p);
        check(!r.starts_with("saved")&&fs::is_empty(base/"elsewhere"),"a store that is a link itself is still refused",r);}
}
// The same limits before the first request and before the first byte.
static void before(const fs::path& base){
    const auto ask=[&](const fs::path& p,const string& id){in::Ask a;a.what=in::Ask::Listing;a.plugins=p;a.id=id;a.check=card(id).fingerprint();return a;};
    const auto file=[&](const fs::path& p,long long size,const char* name){
        in::Ask a;a.what=in::Ask::File;a.plugins=p;a.id=ID;a.file={"https://media.sketchfab.com/models/a.glb",false,size};a.listing=listing();a.into=lib::jobs_dir(p)/name;return a;
    };
    {   const auto p=base/"64";Server s;s.body=listing();const auto d=run(s,ask(p,ID));
        check(d.over==2&&s.asked.empty()&&namesTheFolder(d.text),"a full store is said before the first request ("+std::to_string(s.asked.size())+" went out)",d.text);}
    {   const auto p=base/"64";Server s;s.body=string(5000,'x');const auto a=file(p,5000,"download-1");const auto d=run(s,a);
        check(d.over==2&&s.asked.empty()&&!fs::exists(a.into)&&namesTheFolder(d.text),"and before the first byte of a file",d.text);}
    {   const auto p=base/"63-left";fill(p,63);Server s;s.body=listing();const auto d=run(s,ask(p,ID));
        check(d.over==1&&s.asked.size()==1,"63 models: the listing is asked for",d.text);}
    {   // The store is full, and the model of this very listing is in it: its download ends with the file that is there.
        const auto p=base/"with-this";fill(p,63);save(p);
        Server s;s.body=listing();auto d=run(s,ask(p,ID));
        check(d.over==1&&s.asked.size()==1,"a full store, and the model is there already: it goes on",d.text);
        Server t;t.body=listing(OTHER);d=run(t,ask(p,OTHER));
        check(d.over==2&&t.asked.empty()&&namesTheFolder(d.text),"another model is refused there",d.text);}
    {   const auto p=base/"990";fill(p,11,90ull<<20);
        Server s;s.body=string(5000,'x');auto a=file(p,60ll<<20,"download-2");auto d=run(s,a);
        check(d.over==2&&s.asked.empty()&&!fs::exists(a.into)&&namesTheFolder(d.text),"990 MiB there, 60 MiB announced: said before the first byte",d.text);
        for(const long long size:{5000ll,-1ll}){
            Server t;t.body=string(5000,'x');a=file(p,size,size>0?"download-3":"download-4");d=run(t,a);
            check(d.over==1&&t.asked.size()==1&&fs::exists(a.into/"model.part"),size>0?"5 KB announced: it is fetched":"no size announced: it is fetched",d.text);
        }}
    {   const auto p=base/"no-store-yet";Server s;s.body=listing();const auto d=run(s,ask(p,ID));
        check(d.over==1&&s.asked.size()==1&&!fs::exists(p),"no store yet: nothing is in the way, and nothing is made",d.text);}
}
// The move into the store is refused: once, for a moment, for good.
static void held(const fs::path& base){
    for(const int times:{1,5}){
        const auto p=base/("held-"+std::to_string(times));refused=0;refuse=times;const auto r=save(p);refuse=0;
        check(r=="saved "+sha&&inPlace(p)&&refused==times,"the last step is refused "+std::to_string(times)+" time(s): it is done all the same",r);
    }
    const auto p=base/"held";refused=0;refuse=1000000;
    const auto t0=std::chrono::steady_clock::now();
    const auto r=save(p);
    const double took=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count();
    refuse=0;
    check(r.starts_with("The download is complete, but another program has the file open")&&r.size()<200,"refused for good: the player reads why",r);
    char text[80];snprintf(text,sizeof text,"%d tries in %.1f s",int(refused),took);
    check(refused>=5&&took>1&&took<20,"several tries, and an end",text);
    check(!halfDone(p),"nothing is left beside the store",std::to_string(halfDone(p))+" folder(s)");
    const auto again=save(p);
    check(again=="saved "+sha&&inPlace(p),"the next try puts it in place",again);
}
// What earlier versions left behind goes in a later session, and nothing else does.
static void leftovers(const fs::path& base){
#if __has_include("models/store_room.hpp")
    const auto p=base/"leftovers",at=lib::root(p);
    const auto now=fs::file_time_type::clock::now(),old=now-std::chrono::hours(30);
    const auto make=[&](const string& name,fs::file_time_type when){
        fs::create_directories(at/name);std::ofstream(at/name/"model.glb")<<"glTF";fs::last_write_time(at/name,when);
    };
    fill(p,1);
    fs::create_directories(lib::jobs_dir(p)/"download-1-2");fs::create_directories(base/"far");std::ofstream(base/"far"/"x")<<"mine";
    make("incoming-sketchfab-1766000000-17",old);make("incoming-sketchfab-1766000001-18",now-std::chrono::minutes(5));
    make("incoming-sketchfab-mine",old);make("incoming-sketchfab-",old);make("incoming",old);make("my incoming-sketchfab-1766000000-17",old);
    std::ofstream(at/"incoming-sketchfab-1766000002-19")<<"a file";fs::last_write_time(at/"incoming-sketchfab-1766000002-19",old);
    fs::create_directory_symlink(base/"far",at/"incoming-sketchfab-1766000003-20");
    lib::clean_incoming(at,now-std::chrono::hours(1));
    check(!fs::exists(at/"incoming-sketchfab-1766000000-17"),"a folder that an earlier session left goes");
    check(fs::exists(at/"incoming-sketchfab-1766000001-18"/"model.glb"),"one of a few minutes ago stays: it may be written in right now");
    check(fs::exists(at/"incoming-sketchfab-mine")&&fs::exists(at/"incoming-sketchfab-")&&fs::exists(at/"incoming")&&fs::exists(at/"my incoming-sketchfab-1766000000-17")&&
          fs::exists(at/"incoming-sketchfab-1766000002-19"),"other names and files stay");
    check(fs::is_symlink(at/"incoming-sketchfab-1766000003-20")&&fs::exists(base/"far"/"x"),"a link stays, and so does what it points to");
    check(fs::exists(model(p,1)/"model.glb")&&fs::exists(lib::jobs_dir(p)/"download-1-2"),"store and jobs are not touched");
    fs::remove_all(at);fs::create_directory_symlink(base/"far",at);fs::create_directories(base/"far"/"incoming-sketchfab-1766000000-17");
    fs::last_write_time(base/"far"/"incoming-sketchfab-1766000000-17",old);
    lib::clean_incoming(at,now);lib::clean_incoming(base/"nowhere",now);
    check(fs::exists(base/"far"/"incoming-sketchfab-1766000000-17"),"nothing is taken behind a link, and a missing folder is no error");
#else
    (void)base;
    check(false,"a folder that an earlier session left goes","there is no such step");
#endif
}
int main(int,char** argv){
    shirt=read_file(argv[1],64u<<20);
    sha=sha256_hex(string(shirt.begin(),shirt.end()));
    const auto base=fs::temp_directory_path()/"model-store";
    fs::remove_all(base);fs::create_directories(base);
    room(base);others(base);before(base);held(base);leftovers(base);
    fs::remove_all(base);
    printf(bad?"FAIL model_store: %d\n":"PASS model_store\n",bad);
    return bad?1:0;
}
