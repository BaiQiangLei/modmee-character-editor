// F5 -> Models in the editor itself (source/src/models/net.hpp, inside.hpp, wire.hpp): the production code against a stand-in
// for Sketchfab that answers well, badly, too much, for ever, by halves or not at all. No network, no account, no game.
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <algorithm>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <fstream>
#include <map>
#include <new>
#include <thread>
#ifdef __linux__
#include <csignal>
#include <sys/resource.h>
#endif
#include "models/inside.hpp"
#include "models/wire.hpp"
#include "core/asker.hpp"
using namespace mgs;
namespace mb=mgs::models;
namespace in=mgs::models::inside;
using std::string;
using net_kind=mb::net::Kind;
using namespace std::chrono_literals;

static const string ID="0123456789abcdef0123456789abcdef";
static string card(const string& id=ID,const string& name="Blue shirt",const string& image="https://media.sketchfab.com/a.png"){
    return R"({"uid":")"+id+R"(","name":")"+name+R"(","user":{"username":"demo"},"license":{"uid":"322a749bcfa841b29dff1e8a1bb74b0b","label":"CC Attribution"},"thumbnails":{"images":[{"width":320,"url":")"+
        image+R"("}]},"isDownloadable":true,"isAgeRestricted":false})";
}
static string results(std::initializer_list<string> cards,const string& next="24"){
    string r;for(auto& c:cards)r+=(r.empty()?"":",")+c;
    return "{\"results\":["+r+"],\"cursors\":{\"next\":\""+next+"\"}}";
}
// One address of the stand-in: what it answers and how it behaves.
struct Reply{
    int status=200;string body;
    size_t piece=32768;            // bytes per read
    long long endless=0;           // so many bytes come, then the end (0: just the body)
    long long breaksAt=-1;         // the connection breaks after so many bytes
    long long slow=0;              // ms per read
    bool silent=false;             // open() never comes back until the server is let go
    int says=0;                    // read() claims so many bytes
    string failure;                // open() fails in these words
};
struct Server:in::Outside{
    std::mutex mx;std::condition_variable cv;
    std::map<string,Reply> at;     // by address without the query
    std::vector<string> asked,headers;
    std::atomic<long long> clock{1000};
    std::atomic<int> lines{0},inOpen{0},reads{0};
    std::atomic<long long> given{0};
    bool letGo=false;
    long long until=0;
    std::function<void()> onStep;  // called before every step of a request
    struct Connection:mb::net::Line{
        Server& s;Reply r;long long sent=0;bool opened=false;
        explicit Connection(Server& x):s(x){++s.lines;}
        ~Connection()override{--s.lines;}
        int open(const string& host,const string& path,const string& h)override{
            assert(!opened);opened=true;
            if(s.onStep)s.onStep();
            {
                std::unique_lock lock(s.mx);
                s.asked.push_back("https://"+host+path);s.headers.push_back(h);
                const string key=("https://"+host+path).substr(0,("https://"+host+path).find('?'));
                const auto i=s.at.find(key);
                if(i==s.at.end()){r.status=404;return 404;}
                r=i->second;
                if(r.silent){++s.inOpen;s.cv.wait(lock,[&]{return s.letGo;});--s.inOpen;fail("Provider connection failed. Check your network and retry.");}
            }
            if(!r.failure.empty())fail(r.failure);
            return r.status;
        }
        int read(char* to,int room)override{
            assert(opened&&room>0);
            ++s.reads;
            if(s.onStep)s.onStep();
            s.clock+=r.slow;
            if(r.says)return r.says;
            const long long all=r.endless?r.endless:(long long)r.body.size();
            if(r.breaksAt>=0&&sent>=r.breaksAt)return -1;
            long long n=std::min({(long long)room,(long long)r.piece,all-sent});
            if(r.breaksAt>=0)n=std::min(n,r.breaksAt-sent);
            for(long long i=0;i<n;++i)to[i]=r.body.empty()?'[':r.body[size_t((sent+i)%(long long)r.body.size())];
            sent+=n;s.given+=n;return int(n);
        }
        long long now()override{return s.clock;}
    };
    std::unique_ptr<mb::net::Line> line()override{return std::make_unique<Connection>(*this);}
    gtafits::Picture picture(string d)override{
        if(!d.starts_with("PNG"))return {};
        return std::make_shared<gtafits::Photo>(gtafits::Photo{1,1,{0xff112233}});
    }
    long long signedUntil()override{return until;}
    std::wstring copied;           // the clipboard
    mb::Token pasted()override{return mb::Token::from(copied.data(),copied.size());}
    void put(const string& url,Reply r){std::lock_guard lock(mx);at[url]=std::move(r);}
};
static const string SEARCH="https://api.sketchfab.com/v3/search",PICTURE="https://media.sketchfab.com/a.png";
static const string MODEL="https://api.sketchfab.com/v3/models/"+ID,FILE_URL="https://media.sketchfab.com/models/a.glb";
struct Done{int over=0;string text;mb::Page page;};
static Done finish(in::Task& t){
    Done d;int p=0;string s;d.over=t.look(p,s,d.text,d.page);return d;
}
static Done run(Server& s,in::Ask a){in::Task t;in::work(s,t,a);return finish(t);}
static in::Ask search(const string& q="shirt",const string& cursor={},int sort=0){
    in::Ask a;a.what=in::Ask::Search;a.query=q;a.cursor=cursor;a.sort=sort;return a;
}
static Reply reply(const string& b,int status=200){Reply r;r.body=b;r.status=status;return r;}

static void rules(){
    using mb::net::allowed;
    for(auto u:{"https://api.sketchfab.com/v3/search?q=a","https://api.sketchfab.com/v3/models/0123456789abcdef0123456789abcdef"})
        assert(allowed(net_kind::Api,u)&&!allowed(net_kind::Picture,u));
    assert(allowed(net_kind::Picture,PICTURE)&&!allowed(net_kind::Api,PICTURE));
    for(auto u:{"http://api.sketchfab.com/v3/search","https://api.sketchfab.com.example.org/v3/search","https://example.org/v3/search",
                "https://api.sketchfab.com@example.org/v3/x","https://api.sketchfab.com:444/v3/search","https://api.sketchfab.com/i/models/a",
                "https://api.sketchfab.com/v3","https://api.sketchfab.com/v3/a b","https://api.sketchfab.com/v3/a\r\nX: y","https://api.sketchfab.com/v3/#a",
                "https://sketchfab.com/v3/search","https://media.sketchfab.com.example.org/a.png","https://media.sketchfab.com:80/a.png","","https://",
                "file:///C:/a","https://hub.vroid.com/api/x","https://sketchfab-prod-media.s3.amazonaws.com/a"})
        assert(!allowed(net_kind::Api,u)&&!allowed(net_kind::Picture,u));
    // The file of a model comes from the hosts the program took it from until now, and from nowhere else.
    for(auto u:{"https://media.sketchfab.com/models/a.glb?t=1","https://sketchfab-prod-media.s3.amazonaws.com/archives/a?X-Amz-Signature=1",
                "https://sketchfab-prod-media.s3.us-east-1.amazonaws.com/x"})
        assert(allowed(net_kind::Model,u)&&!allowed(net_kind::Api,u));
    for(auto u:{"http://media.sketchfab.com/a.glb","https://api.sketchfab.com/v3/models/a","https://sketchfab.com/i/archives/latest","https://example.org/a.glb",
                "https://media.sketchfab.com.example.org/a.glb","https://media.sketchfab.com@example.org/a.glb","https://media.sketchfab.com:444/a.glb",
                "https://media.sketchfab.com/a.glb\r\nX: y","https://media.sketchfab.com/a b","https://a.s3.us-east-1.amazonaws.com/x","file:///C:/a","","https://"})
        assert(!allowed(net_kind::Model,u));
    Server s;const auto never=[]{return false;};
    for(const auto kind:{net_kind::Api,net_kind::Picture,net_kind::Model}){
        bool refused=false;
        try{(void)mb::net::text(*s.line(),kind,"https://example.org/v3/x",never);}catch(const Error& e){refused=string(e.what())=="Invalid provider URL.";}
        assert(refused&&s.asked.empty());
    }
    puts("PASS only https to api.sketchfab.com/v3, media.sketchfab.com and the hosts of its files; everything else is refused before a connection is made");
}
static void good(const fs::path& root){
    Server s;
    s.put(SEARCH,reply(results({card(),card("fedcba9876543210fedcba9876543210","Hat","https://media.sketchfab.com/b.png")})));
    s.put(PICTURE,reply("PNG picture"));
    s.put("https://media.sketchfab.com/b.png",reply("no picture"));
    in::Ask a=search("red boots","24",2);a.plugins=root;
    fs::create_directories(root/"modmee_characters"/"3");
    const auto d=run(s,a);
    assert(d.over==1&&d.text=="models"&&d.page.cards.size()==2&&d.page.next=="24"&&d.page.slotsUsed==1);
    assert(d.page.cards[0].id==ID&&d.page.cards[0].photo&&d.page.cards[0].block.empty()&&!d.page.cards[1].photo);
    assert(s.asked.size()==3&&s.asked[0]==mb::searchUrl(false,"red boots",2,"24")&&s.asked[1]==PICTURE);
    for(auto& h:s.headers)assert(h=="Cache-Control: no-store\r\n");   // nothing else is ever sent along
    assert(s.lines==0);
    // The words on the way, and the last look: the answer is handed over once.
    in::Task t;t.say(28,"Loading thumbnails");
    int p=0;string step="Starting",text;mb::Page page;
    assert(t.look(p,step,text,page)==0&&p==28&&step=="Loading thumbnails");
    t.end(true,"models",d.page);t.end(false,"too late");t.say(99,"too late");
    assert(t.look(p,step,text,page)==1&&text=="models"&&page.cards.size()==2);
    puts("PASS a search with two pictures: the same addresses and headers as before, the cards, the next page, the used slots");
}
static void bad(){
    struct Case{const char* what;Reply reply;const char* words;};
    string deep(2000000,'[');
    string nested="{\"results\":"+string(100000,'[')+string(100000,']')+"}";
    Reply half=reply(results({card()}));half.body.resize(half.body.size()/2);
    Reply broke=reply(results({card()}));broke.breaksAt=100;broke.piece=7;
    Reply claims;claims.says=1000000000;
    Reply negative;negative.says=-5;
    Reply dead;dead.failure="Provider connection failed. Check your network and retry.";
    const std::vector<Case> cases={
        {"nothing",reply(""),nullptr},{"not JSON",reply("<html>Sorry</html>"),nullptr},{"half an answer",half,nullptr},
        {"two million brackets",reply(deep),nullptr},{"100000 levels",reply(nested),nullptr},{"zeros",reply(string(5000,'\0')),nullptr},
        {"a number",reply("7"),"Unexpected provider response. Try again later."},{"another shape",reply("{\"results\":{}}"),"Unexpected provider response. Try again later."},
        {"seven cards",reply(results({card(),card(),card(),card(),card(),card(),card()})),"Unexpected provider response. Try again later."},
        {"a cursor with a line break",reply(results({card()},"1\\nX")),"Invalid cursor."},{"a cursor of 5000",reply(results({card()},string(5000,'1'))),"Invalid cursor."},
        {"302",reply("x",302),"Provider returned HTTP 302."},{"401",reply("x",401),"Access denied. Check permissions."},{"403",reply("x",403),"Access denied. Check permissions."},
        {"404",reply("x",404),"Provider returned HTTP 404."},{"429",reply("x",429),"Rate limit reached. Wait a few minutes before retrying."},
        {"503",reply("x",503),"Provider returned HTTP 503."},{"0",reply("x",0),"Provider returned HTTP 0."},{"-1",reply("x",-1),"Provider returned HTTP -1."},
        {"no connection",dead,"Provider connection failed. Check your network and retry."},{"breaks in the middle",broke,"Incomplete response. Retry."},
        {"more than there was room for",claims,"Incomplete response. Retry."},{"less than nothing",negative,"Incomplete response. Retry."}};
    for(auto& c:cases){
        Server s;s.put(SEARCH,c.reply);
        const auto d=run(s,search());
        const bool ok=d.over==2&&!d.text.empty()&&d.text.size()<=200&&d.page.cards.empty()&&s.lines==0&&(!c.words||d.text==c.words)&&
            d.text.find("Sorry")==string::npos&&d.text.find("sketchfab.com")==string::npos;
        printf("%s %s: %s\n",ok?"ok  ":"FAIL",c.what,d.text.c_str());
        assert(ok);
    }
    // Endless: stopped by the size, and by the clock when it only drips.
    {
        Server s;Reply r;r.endless=1ll<<40;s.put(SEARCH,r);
        const auto d=run(s,search());
        assert(d.over==2&&d.text=="Provider response exceeds the size limit."&&s.given<=(long long)(mb::net::MaxAnswer+mb::net::Piece));
    }
    {
        Server s;Reply r;r.endless=1ll<<40;r.piece=1;r.slow=100;s.put(SEARCH,r);
        const auto d=run(s,search());
        assert(d.over==2&&d.text=="Incomplete response. Retry."&&s.given<=152);
    }
    // One broken card, a restricted one and pictures that are too big, endless or missing: the others are still there.
    {
        Server s;Reply big;big.endless=1ll<<40;
        s.put(SEARCH,reply(results({card(),"{\"uid\":5}",card("fedcba9876543210fedcba9876543210","Hat","https://example.org/a.png"),
            "{\"isAgeRestricted\":true}"})));
        s.put(PICTURE,big);
        const auto d=run(s,search());
        assert(d.over==1&&d.page.cards.size()==2&&!d.page.cards[0].photo&&!d.page.cards[1].photo);
        assert(s.asked.size()==2&&s.given<=(long long)(gtafits::maxImage+mb::net::Piece+4096));  // (another host is not even asked)
    }
    assert(run(*std::make_unique<Server>(),search("   ")).text=="Choose a search or enter a keyword.");
    puts("PASS broken, half, huge, endless, slow and refused answers end the request in our own words; nothing of them is repeated");
}
// Cancel before every single step of a search with pictures: it ends there, asks nothing more, and the page heard of it at once.
static void cancel(){
    int steps=0;
    {
        Server s;s.put(SEARCH,reply(results({card(),card("fedcba9876543210fedcba9876543210","Hat")})));s.put(PICTURE,reply("PNG picture"));
        s.onStep=[&]{++steps;};assert(run(s,search()).over==1);
    }
    assert(steps>=9);
    for(int at=1;at<=steps;++at){
        Server s;s.put(SEARCH,reply(results({card(),card("fedcba9876543210fedcba9876543210","Hat")})));s.put(PICTURE,reply("PNG picture"));
        in::Task t;int n=0;
        s.onStep=[&]{
            assert(n<at);                        // no step after the one it was cancelled in
            if(++n==at){t.stop();assert(finish(t).over==2);}
        };
        in::work(s,t,search());
        const auto d=finish(t);
        assert(n==at&&d.over==2&&d.text.empty()&&d.page.cards.empty()&&s.lines==0);
    }
    Server s;in::Task t;t.stop();in::work(s,t,search());assert(s.asked.empty());
    printf("PASS cancelled in each of the %d steps of a search: no further request, no answer, the page knows at once\n",steps);
}
// The listing as it is now, before anything is downloaded: the same model with the same author, licence and conditions, or nothing.
static in::Ask listing(const string& check){in::Ask a;a.what=in::Ask::Listing;a.id=ID;a.check=check;return a;}
static void recheck(){
    const auto check=mb::parseCard(json::parse(card()),false).fingerprint();
    {
        Server s;s.put(MODEL,reply(card()));
        const auto d=run(s,listing(check));
        assert(d.over==1&&d.text=="models"&&d.page.listing==card()&&d.page.cards.size()==1&&d.page.cards[0].fingerprint()==check);
        assert(s.asked.size()==1&&s.asked[0]==MODEL&&s.headers[0]=="Cache-Control: no-store\r\n"&&s.lines==0);
    }
    Reply half=reply(card());half.body.resize(200);
    Reply broke=reply(card());broke.breaksAt=50;
    Reply big;big.endless=1ll<<40;
    string restricted=card();restricted.replace(restricted.find("\"isAgeRestricted\":false"),24,"\"isAgeRestricted\":true ");
    string gone=card();gone.replace(gone.find("\"isDownloadable\":true"),21,"\"isDownloadable\":false");
    struct Case{const char* what;Reply reply;};
    for(auto& c:std::vector<Case>{{"another title",reply(card(ID,"Red shirt"))},{"another model",reply(card("fedcba9876543210fedcba9876543210"))},
            {"another licence",reply([&]{auto t=card();t.replace(t.find("322a749bcfa841b29dff1e8a1bb74b0b"),32,"b9ddc40b93e34cdca1fc152f39b9f375");return t;}())},
            {"restricted since",reply(restricted)},{"no download any more",reply(gone)},{"half",half},{"broken",broke},{"endless",big},
            {"nothing",reply("")},{"zeros",reply(string(900,'\0'))},{"404",reply("x",404)},{"429",reply("x",429)}}){
        Server s;s.put(MODEL,c.reply);
        const auto d=run(s,listing(check));
        const bool ok=d.over==2&&!d.text.empty()&&d.page.cards.empty()&&d.page.listing.empty()&&s.asked.size()==1&&s.lines==0;
        printf("%s listing, %s: %s\n",ok?"ok  ":"FAIL",c.what,d.text.c_str());assert(ok);
    }
    for(string id:{"","0123","0123456789abcdef0123456789abcdeX","../../../search?q=a","0123456789ABCDEF0123456789abcdef/x"}){
        Server s;auto a=listing(check);a.id=id;const auto d=run(s,a);assert(d.over==2&&s.asked.empty());
    }
    puts("PASS a listing that changed, broke or never ended starts no download");
}
// The file of a model on its way to disk.
static in::Ask file(const fs::path& jobs,const char* name,long long size=-1,bool gltf=false,const string& url=FILE_URL){
    in::Ask a;a.what=in::Ask::File;a.file={url,gltf,size};a.listing=card();a.into=jobs/name;return a;
}
static size_t inside(const fs::path& d){
    std::error_code ec;size_t n=0;
    for(auto i=fs::directory_iterator(d,ec);!ec&&i!=fs::directory_iterator();i.increment(ec))++n;
    return n;
}
static void files(const fs::path& root){
    const auto jobs=root/"modmee_garments"/"jobs";
    string model="glTF";for(int i=0;i<100000;++i)model+=char(i*7);
    for(const bool gltf:{false,true})for(const long long size:{(long long)model.size(),-1ll}){
        Server s;auto r=reply(model);r.piece=5000;s.put(FILE_URL,r);
        const auto a=file(jobs,"download-good",size,gltf,FILE_URL+"?token=SIGNED");
        const auto d=run(s,a);
        assert(d.over==1&&d.text=="models"&&d.page.cards.empty()&&d.page.file.url.empty());
        assert(read_text(a.into/"model.part",1<<20)==model&&read_text(a.into/"listing.json",1<<20)==card()&&inside(a.into)==2);
        assert(s.asked.size()==1&&s.asked[0]==FILE_URL+"?token=SIGNED"&&s.headers[0]=="Cache-Control: no-store\r\n"&&s.lines==0);
        in::forget(a.into);assert(!fs::exists(a.into)&&fs::is_directory(jobs));
    }
    // The words on the way: how much of how much, never an address.
    {
        Server s;auto r=reply("0123456789abcdef");r.endless=3<<20;s.put(FILE_URL,r);
        const auto a=file(jobs,"download-words",3<<20);
        in::Task t;std::vector<string> said;int before=0;
        s.onStep=[&]{
            int p=0;string step,text;mb::Page page;
            assert(t.look(p,step,text,page)==0&&p>=35&&p<=80&&p>=before);before=p;
            if(said.empty()||said.back()!=step)said.push_back(step);
        };
        in::work(s,t,a);assert(finish(t).over==1);
        const std::vector<string> want={"Downloading a self-contained GLB","Downloading a self-contained GLB   /   1 of 3 MB",
            "Downloading a self-contained GLB   /   2 of 3 MB","Downloading a self-contained GLB   /   3 of 3 MB"};
        assert(said==want&&before==80);in::forget(a.into);
    }
    // Everything a server can do wrong. Nothing stays on the disk, and the words are ours.
    Reply none=reply(""),half=reply(model);half.body.resize(model.size()/2);
    Reply broke=reply(model);broke.breaksAt=60000;
    Reply drips=reply(model);drips.piece=1;drips.slow=1000;
    Reply claims;claims.says=1000000000;Reply negative;negative.says=-5;
    Reply dead;dead.failure="Provider connection failed. Check your network and retry.";
    Reply longer=reply(model+"x");
    struct Case{const char* what;Reply reply;long long size;const char* words;};
    for(auto& c:std::vector<Case>{{"nothing",none,-1,"Incomplete GLB."},{"half",half,(long long)model.size(),"Incomplete GLB."},
            {"one byte too many",longer,(long long)model.size(),"Incomplete GLB."},{"breaks",broke,(long long)model.size(),"Incomplete response. Retry."},
            {"drips for ever",drips,(long long)model.size(),"Incomplete response. Retry."},{"claims",claims,-1,"Incomplete response. Retry."},
            {"less than nothing",negative,-1,"Incomplete response. Retry."},{"dead",dead,-1,"Provider connection failed. Check your network and retry."},
            {"302",reply("x",302),-1,"Provider returned HTTP 302."},{"403",reply("<html>expired</html>",403),-1,"Access denied. Check permissions."},
            {"503",reply("x",503),-1,"Provider returned HTTP 503."}}){
        Server s;s.put(FILE_URL,c.reply);
        const auto a=file(jobs,"download-bad",c.size);const auto d=run(s,a);
        const bool ok=d.over==2&&d.text==c.words&&!fs::exists(a.into)&&s.lines==0;
        printf("%s file, %s: %s\n",ok?"ok  ":"FAIL",c.what,d.text.c_str());assert(ok);
    }
    {
        Server s;Reply r=reply("0123456789abcdef");r.endless=1ll<<40;s.put(FILE_URL,r);
        const auto a=file(jobs,"download-endless",1<<20,true);const auto d=run(s,a);
        assert(d.over==2&&d.text=="Incomplete glTF archive."&&s.given<=(1<<20)+(long long)mb::net::Piece&&!fs::exists(a.into));
    }
    // Another host, and places that are not a new folder of ours: refused before anything is asked for or written.
    {
        Server s;s.put("https://example.org/a.glb",reply(model));
        assert(run(s,file(jobs,"download-host",-1,false,"https://example.org/a.glb")).text=="Invalid provider URL."&&s.asked.empty()&&!fs::exists(jobs/"download-host"));
        s.put(FILE_URL,reply(model));
        const string disk="Could not write the download to disk. Check the free space.";
        fs::create_directories(jobs/"download-mine");std::ofstream(jobs/"download-mine"/"keep.txt")<<"mine";
        assert(run(s,file(jobs,"download-mine")).text==disk&&read_text(jobs/"download-mine"/"keep.txt",9)=="mine"&&inside(jobs/"download-mine")==1);
        std::ofstream(root/"plain")<<"x";
        assert(run(s,file(root/"plain","download-a")).text==disk);
        assert(run(s,file("relative/jobs","download-a")).text==disk&&!fs::exists("relative"));
#ifndef _WIN32
        fs::create_directories(root/"elsewhere");fs::create_directories(root/"linked");fs::create_directory_symlink(root/"elsewhere",root/"linked"/"jobs");
        assert(run(s,file(root/"linked"/"jobs","download-a")).text==disk&&inside(root/"elsewhere")==0);
#endif
        assert(s.asked.empty());
    }
#ifdef __linux__
    {   // A full disk: the write fails, the words say so, and what was written is gone.
        Server s;s.put(FILE_URL,reply(model));
        rlimit was{};getrlimit(RLIMIT_FSIZE,&was);signal(SIGXFSZ,SIG_IGN);
        rlimit small=was;small.rlim_cur=50000;setrlimit(RLIMIT_FSIZE,&small);
        const auto d=run(s,file(jobs,"download-full"));
        setrlimit(RLIMIT_FSIZE,&was);
        assert(d.over==2&&d.text=="Could not write the download to disk. Check the free space."&&!fs::exists(jobs/"download-full"));
    }
#endif
    // Cancelled in every single step: no further request, no answer and no folder.
    int steps=0;
    {Server s;auto r=reply(model);r.piece=9000;s.put(FILE_URL,r);s.onStep=[&]{++steps;};assert(run(s,file(jobs,"download-c")).over==1);in::forget(jobs/"download-c");}
    assert(steps>=12);
    for(int at=1;at<=steps;++at){
        Server s;auto r=reply(model);r.piece=9000;s.put(FILE_URL,r);
        in::Task t;int n=0;
        s.onStep=[&]{assert(n<at);if(++n==at){t.stop();assert(finish(t).over==2);}};
        in::work(s,t,file(jobs,"download-c"));
        const auto d=finish(t);
        assert(n==at&&d.over==2&&d.text.empty()&&s.lines==0&&!fs::exists(jobs/"download-c"));
    }
    // What is taken away: a download's own folder in "jobs", nothing else and nothing behind a link.
    for(const auto& keep:{jobs/"studio-1",root/"download-1",jobs,root,jobs/"download-1"/"deeper"}){fs::create_directories(keep);in::forget(keep);assert(fs::is_directory(keep));}
    in::forget({});in::forget("download-1");in::forget(jobs/"download-none");
#ifndef _WIN32
    fs::create_directories(root/"behind"/"x");fs::create_directory_symlink(root/"behind",jobs/"download-link");
    in::forget(jobs/"download-link");assert(fs::is_directory(root/"behind"/"x"));
#endif
    printf("PASS a model's file goes to a new folder of its own: whole or not at all, cancelled in each of its %d steps, and no other folder is ever taken away\n",steps);
}
// The answer of a program about the file (wire.hpp): the page takes an address of Sketchfab's own hosts, once.
static void wire(){
    auto page=[](std::initializer_list<string> lines){
        mb::Reader r;
        for(auto& l:lines)r.line(l);
        return r;
    };
    mb::Page p;p.file={FILE_URL+"?token=a",true,1234};
    std::vector<string> lines;
    mb::sendPage(p,[&](const string& l){lines.push_back(l);});
    mb::Reader r;for(auto& l:lines)r.line(l);
    assert(r.complete()&&r.page.file.url==p.file.url&&r.page.file.gltf&&r.page.file.size==1234&&r.page.cards.empty());
    p.file.size=-1;p.file.gltf=false;lines.clear();mb::sendPage(p,[&](const string& l){lines.push_back(l);});
    mb::Reader r2;for(auto& l:lines)r2.line(l);
    assert(r2.complete()&&!r2.page.file.gltf&&r2.page.file.size==-1);
    lines.clear();mb::sendPage(mb::Page{},[&](const string& l){lines.push_back(l);});
    for(auto& l:lines)assert(!l.starts_with("M file"));
    const string head=lines.at(0);
    for(const string& bad:std::vector<string>{"M file\t1\t5\thttps://example.org/a","M file\t1\t5\thttp://media.sketchfab.com/a","M file\t2\t5\t"+FILE_URL,"M file\t1\t-5\t"+FILE_URL,
                    "M file\t1\t5x\t"+FILE_URL,"M file\t1\t999999999999999999999\t"+FILE_URL,"M file\t1\t5","M file\t1\t5\t","M file\t\t\t"+FILE_URL,
                    "M file\t1\t5\t"+FILE_URL+"\tmore","M file\t1\t5\t"+FILE_URL+string(9000,'a')})
        assert(!page({head,bad}).complete());
    const string fine="M file\t1\t5\t"+FILE_URL;
    assert(page({head,fine}).complete()&&!page({head,fine,fine}).complete());
    puts("PASS a program's answer about the file: one address of Sketchfab's hosts, everything else spoils the whole answer");
}
// The threads the editor uses (core/asker.hpp): the game's thread looks, a silent server holds only its own thread.
static void threads(){
    Server s;Reply r;r.silent=true;s.put(SEARCH,r);
    s.put(PICTURE,reply("PNG picture"));
    auto* lane=new modmee::Asker;
    std::vector<std::shared_ptr<in::Task>> all;
    auto give=[&](in::Ask a){auto t=std::make_shared<in::Task>();all.push_back(t);assert(lane->give([t,a,&s]{in::work(s,*t,a);}));return t;};
    for(int i=0;i<4;++i)give(search());
    while(s.inOpen<4)std::this_thread::sleep_for(1ms);
    long long worst=0;
    for(int i=0;i<2000;++i){
        const auto t0=std::chrono::steady_clock::now();
        for(auto& t:all)assert(finish(*t).over==0);
        worst=std::max<long long>(worst,std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-t0).count());
    }
    for(auto& t:all){t->stop();assert(finish(*t).over==2);}
    // Others go on beside them.
    s.put(SEARCH,reply(results({card()})));
    auto good=give(search());
    Done d;for(int i=0;i<5000&&!(d=finish(*good)).over;++i)std::this_thread::sleep_for(1ms);
    assert(d.over==1&&d.page.cards.size()==1);
    // The end of the game: never longer than asked for, whoever hangs stays behind, and what it has is still its own.
    const auto t0=std::chrono::steady_clock::now();
    int kept=0;
    const auto left=lane->stop(200ms,[](auto){},[&]{++kept;});
    const auto took=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-t0).count();
    assert(left==4&&kept==1&&took<1500);
    all.clear();good.reset();
    {std::lock_guard lock(s.mx);s.letGo=true;}s.cv.notify_all();
    while(s.lines)std::this_thread::sleep_for(1ms);
    std::this_thread::sleep_for(20ms);
    delete lane;
    printf("PASS four silent servers: looking at them took %lld us at most, a search beside them went through, the end took %lld ms\n",worst,(long long)took);
}
// The player's own API token: what can be one, the one question it goes with, and that it is nowhere else.
static const string TOKEN="0a1b2c3d4e5f60718293a4b5c6d7e8f9",PLAIN="Cache-Control: no-store\r\n";
static mb::Token token(const string& s=TOKEN){return mb::Token::from(s.data(),s.size());}
static string header(const mb::Token& t){string h;h.reserve(mb::Token::Room);const auto at=h.data();t.header(h);assert(h.data()==at);return h;}
static in::Ask address(const string& id=ID){in::Ask a;a.what=in::Ask::Address;a.id=id;a.token=token();return a;}
static void tokens(const fs::path& root){
    const string line="Authorization: Token "+TOKEN+"\r\n";
    assert(header(token())==line);
    for(const string& s:{" "+TOKEN,TOKEN+"\r\n","\t\r\n "+TOKEN+"  \n"})assert(header(token(s))==line);
    const std::wstring wide=L"\x00a0"+std::wstring(TOKEN.begin(),TOKEN.end())+L"\r\n";
    assert(header(mb::Token::from(wide.data(),wide.size()))==line);
    assert(token(string(16,'a'))&&token(string(128,'z'))&&token("AZaz09-._~+/ab=="));
    for(const string& no:{string(),string("  \r\n"),string(15,'a'),string(129,'a'),TOKEN+" "+TOKEN,TOKEN+"\r\nX: y",TOKEN+"\n"+TOKEN,
        string("https://sketchfab.com/settings/password"),string("a password with blanks"),string("somebody@example.org"),
        string("p\xC3\xA4sswordpassword"),TOKEN+string(1,'\0')+"a",string("\"")+TOKEN+"\""})
        assert(!token(no));
    assert(!mb::Token::from(L"\x0430\x0431\x0432\x0433\x0434\x0435\x0436\x0437\x0438\x0439\x043a\x043b\x043c\x043d\x043e\x043f\x0440",17));
    {   // It overwrites itself: when it goes, when it is replaced, and when the player removes it.
        alignas(mb::Token) unsigned char place[sizeof(mb::Token)]{};
        const auto there=[&]{return std::search(place,place+sizeof place,TOKEN.begin()+4,TOKEN.end())!=place+sizeof place;};
        auto* t=new(place) mb::Token(token());
        assert(there());
        *t=token(string(20,'x'));assert(!there()&&header(*t)=="Authorization: Token "+string(20,'x')+"\r\n");
        *t=token();assert(there());
        const auto& same=*t;*t=same;assert(there()&&*t);
        t->wipe();assert(!there()&&!*t);
        *t=token();t->~Token();assert(!there());
        string s=line;const char* at=s.data();mb::wipe(s);
        assert(s.empty()&&string(at+1,line.size()-1)==string(line.size()-1,'\0'));
    }
    // One question, to one address, with the header Sketchfab's documents name. The answer names the file.
    const string at=MODEL+"/download",zip="https://media.sketchfab.com/archives/a.zip?X-Amz-Signature=abc";
    const string answer=R"({"gltf":{"url":")"+zip+R"(","size":1234,"expires":300},"usdz":{"url":"https://media.sketchfab.com/a.usdz","size":9}})";
    {
        Server s;s.put(at,reply(answer));
        const auto d=run(s,address());
        assert(d.over==1&&d.text=="models"&&d.page.cards.empty()&&d.page.file.url==zip&&d.page.file.gltf&&d.page.file.size==1234);
        assert(s.asked==std::vector<string>{at}&&s.headers==std::vector<string>{PLAIN+line}&&s.lines==0);
        s.put(at,reply(R"({"glb":{"url":"https://media.sketchfab.com/models/a.glb?sig=1","size":77,"expires":300},"gltf":{"url":")"+zip+R"(","size":5}})"));
        const auto g=run(s,address());
        assert(g.over==1&&!g.page.file.gltf&&g.page.file.size==77&&g.page.file.url=="https://media.sketchfab.com/models/a.glb?sig=1");
    }
    {   // No other request takes it along, even when it is handed to one: search, pictures, listing, file.
        Server s;
        s.put(SEARCH,reply(results({card()})));s.put(PICTURE,reply("PNG"));s.put(MODEL,reply(card()));s.put(FILE_URL,reply("glb"));
        auto a=search();a.token=token();assert(run(s,a).over==1);
        a={};a.what=in::Ask::Listing;a.id=ID;a.check=mb::parseCard(json::parse(card()),false).fingerprint();a.token=token();assert(run(s,a).over==1);
        a={};a.what=in::Ask::File;a.token=token();a.file={FILE_URL,false,3};a.listing=card();a.into=root/"jobs"/"download-token";
        assert(run(s,a).over==1);in::forget(a.into);
        assert(s.asked.size()==4);
        for(auto& h:s.headers)assert(h==PLAIN);
    }
    {   // Any other address is refused before a connection is made. So is an empty token.
        Server s;const auto never=[]{return false;};
        const auto refused=[&](net_kind k,const string& url,const mb::Token& t){
            const auto c=s.line();
            try{mb::net::text(*c,k,url,never,&t);}catch(const Error& e){return string(e.what())=="Invalid provider URL."&&s.asked.empty();}
            return false;
        };
        const string bigger="https://api.sketchfab.com/v3/models/0123456789ABCDEF0123456789ABCDEF/download";
        for(const string& u:{MODEL,SEARCH,at+"?x=1",at+"/",MODEL+"0/download",bigger,MODEL+"/downloads",string("https://api.sketchfab.com/v3/me"),
            "https://api.sketchfab.com.example.org/v3/models/"+ID+"/download","http://api.sketchfab.com/v3/models/"+ID+"/download",
            "https://sketchfab.com/v3/models/"+ID+"/download",FILE_URL,PICTURE,string()})
            for(auto k:{net_kind::Api,net_kind::Picture,net_kind::Model})assert(refused(k,u,token()));
        assert(refused(net_kind::Picture,at,token())&&refused(net_kind::Model,at,token())&&refused(net_kind::Api,at,mb::Token()));
        assert(mb::net::takesToken(at)&&!mb::net::takesToken(MODEL));
    }
    {   // Refusals and bad answers, in our own words: nothing of the token, an address or the answer is repeated.
        Server s;
        const auto says=[&](Reply r){
            s.put(at,std::move(r));const auto before=s.asked.size();
            const auto d=run(s,address());
            assert(d.over==2&&d.page.file.url.empty()&&s.asked.size()==before+1&&s.lines==0&&!d.text.empty()&&d.text.size()<=200);
            for(auto word:{TOKEN.substr(0,8),string("://"),string("SECRET"),string("example.org")})assert(d.text.find(word)==string::npos);
            return d.text;
        };
        assert(says(reply("SECRET",401))==mb::net::TokenRefused&&says(reply("SECRET",403))=="Access denied. Check permissions.");
        assert(says(reply("",429))=="Rate limit reached. Wait a few minutes before retrying."&&says(reply("",500))=="Provider returned HTTP 500.");
        assert(says(reply("",302))=="Provider returned HTTP 302."&&says(reply("",404))=="Provider returned HTTP 404.");
        assert(says(reply(R"({"gltf":{"url":"https://example.org/SECRET.zip","size":5}})"))=="Sketchfab offered glTF in an unexpected form. Nothing was downloaded. Use a permitted local file.");
        assert(says(reply(R"({"gltf":{"url":")"+zip+R"(","size":900000000}})")).find("over the 96 MiB limit")!=string::npos);
        // The site's own answer is for its signed-in page. No second question goes out.
        assert(says(reply(R"({"latest":{"glb":[{"url":"/i/archives/latest?archiveType=glb&model=)"+ID+R"(","size":77}]}})"))==
            "Sketchfab gives this file to its own page only. Use Sign in with Sketchfab for this model.");
        for(const string& bad:{string(),string("<html>SECRET</html>"),string("{}"),string("[]"),string("{\"gltf\":"),string(300000,'[')})says(reply(bad));
        Reply r;r.endless=1ll<<40;assert(says(r)=="Provider response exceeds the size limit.");
        r={};r.body=answer;r.breaksAt=20;assert(says(r)=="Incomplete response. Retry.");
        r={};r.body=answer;r.piece=1;r.slow=60000;assert(says(r)=="Incomplete response. Retry.");
        for(const string& id:{string(),ID+"0",string("../../x"),string("0123456789ABCDEF0123456789ABCDEF")}){
            const auto before=s.asked.size();const auto d=run(s,address(id));assert(d.over==2&&d.text=="Invalid model selection."&&s.asked.size()==before);
        }
        in::Task t;t.stop();in::work(s,t,address());int p=0;string step,text;mb::Page page;assert(t.look(p,step,text,page)==2&&text.empty());
    }
    {   // Pasting: the token goes from the clipboard to the page in a way of its own, never in the words.
        Server s;in::Ask a;a.what=in::Ask::Paste;
        s.copied=std::wstring(TOKEN.begin(),TOKEN.end());
        in::Task t;in::work(s,t,a);const auto d=finish(t);
        assert(d.over==1&&d.text=="models"&&header(t.taken())==line&&!t.taken()&&s.asked.empty()&&s.lines==0);
        for(const std::wstring& no:{std::wstring(),std::wstring(L"hello"),std::wstring(L"https://sketchfab.com/settings/password"),std::wstring(5000,L'a')}){
            s.copied=no;in::Task u;in::work(s,u,a);const auto e=finish(u);
            assert(e.over==2&&!u.taken()&&e.text=="There is no API token in the clipboard. Copy the whole token, then paste it here.");
        }
    }
    puts("PASS the player's own API token: one word, one question to one address, never in words, overwritten when it goes");
}
static void session(const fs::path& dir){
    Server s;in::Ask a;
    assert(run(s,a).text=="models"&&s.asked.empty());
    s.until=std::time(nullptr)+99;assert(run(s,a).text=="models until "+std::to_string(s.until));
    // The file the sign-in window leaves (marker.hpp): a date in the future counts, nothing else does.
    mb::WebMarker m(dir/"profile");
    assert(!m.until());
    const auto until=m.write();assert(until>std::time(nullptr)+29*86400&&m.until()==until&&read_text(m.file,99)=="until "+std::to_string(until)+"\n");
    const auto now=std::time(nullptr);
    for(string t:{string(),string("until "),string("until x"),"until "+std::to_string(now-1),string("until -5"),string("UNTIL 99999999999"),string(300,'9'),
                  string("\0\0\0",3),"until "+std::to_string(now+100)+string(400,' ')}){
        std::ofstream(m.file,std::ios::binary|std::ios::trunc)<<t;assert(!m.until());
    }
    std::ofstream(m.file,std::ios::binary|std::ios::trunc)<<"until "<<now+100<<"\r\n";assert(m.until()==now+100);
    m.erase();assert(!m.until()&&!fs::exists(m.file));
#ifndef _WIN32
    std::ofstream(dir/"elsewhere")<<"until "<<now+100<<"\n";fs::create_symlink(dir/"elsewhere",m.file);assert(!m.until());
    bool refused=false;try{m.write();}catch(const Error&){refused=true;}assert(refused);fs::remove(m.file);
#endif
    fs::create_directory(m.file);assert(!m.until());
    assert(!mb::WebMarker(fs::path()).until());
    puts("PASS signed in or not: only the date of a small, plain file counts, no request is made for it");
}

// A package without the program of the sign-in window (0.42.6): the page hears it, and a sign-in of an older version counts for
// nothing but its end. That end takes the window's own folder away and nothing beside it.
template<class A> void window(const fs::path& dir){
    if constexpr(requires(A a){a.window;a.profile;}){
        Server s;A a;
        const auto program=dir/"modmee_core"/"modmee_online.exe";
        fs::create_directories(program.parent_path());
        const auto later=std::time(nullptr)+99;
        a.window=program;
        assert(run(s,a).text=="models no window"&&run(s,a).over==1);
        s.until=later;assert(run(s,a).text=="models no window, signed in before");
        fs::create_directory(program);assert(run(s,a).text=="models no window, signed in before");fs::remove(program);  // a folder is no program
        std::ofstream(program)<<"MZ";assert(run(s,a).text=="models until "+std::to_string(later));
        s.until=0;assert(run(s,a).text=="models");
        // Signing out without it.
        const auto profile=dir/"Local"/"Modmee"/"SketchfabBrowser",data=profile/"EBWebView"/"Default"/"Network";
        const auto beside=dir/"Local"/"Modmee"/"other"/"keep.txt",above=dir/"Local"/"keep.txt",elsewhere=dir/"elsewhere"/"keep.txt";
        const auto fill=[&]{
            for(auto& f:{data/"Cookies",beside,above,elsewhere}){fs::create_directories(f.parent_path());std::ofstream(f)<<"x";}
            fs::create_directory_symlink(elsewhere.parent_path(),profile/"EBWebView"/"link");
            mb::WebMarker(profile).write();
        };
        const auto rest=[&]{return fs::exists(beside)&&fs::exists(above)&&fs::exists(elsewhere);};
        const auto out=[&](const fs::path& p){A x;x.what=A::SignOut;x.profile=p;return run(s,x);};
        fill();assert(mb::WebMarker(profile).until());
        auto d=out(profile);assert(d.over==1&&d.text=="models"&&!fs::exists(profile)&&rest()&&s.asked.empty());
        d=out(profile);assert(d.over==1&&rest());                       // nothing there any more: signed out
        // Only that folder, never one that merely leads somewhere, and never a path Windows did not name.
        const string no="Could not sign out on this PC. Restart Windows and try again.";
        for(auto& p:{fs::path(),dir/"Local"/"Modmee",dir/"Local",fs::path("SketchfabBrowser")}){d=out(p);assert(d.over==2&&d.text==no&&rest());}
        fill();const auto away=dir/"Local"/"Modmee"/"away";fs::rename(profile,away);fs::create_directory_symlink(away,profile);
        d=out(profile);assert(d.over==2&&d.text==no&&fs::exists(away/"EBWebView"/"Default"/"Network"/"Cookies")&&mb::WebMarker(away).until());
        fs::remove(profile);fs::rename(away,profile);
        // Something of the player's own beside the profile stays; the sign-in is over all the same.
        std::ofstream(profile/"mine.txt")<<"x";d=out(profile);
        assert(d.over==1&&!fs::exists(profile/"EBWebView")&&!mb::WebMarker(profile).until()&&fs::exists(profile/"mine.txt"));
        puts("PASS no sign-in window in the package: the page hears it, and an old sign-in ends with its own folder only");
    }else{puts("FAIL the session job does not look for the sign-in window");assert(false);}
}
int main(int argc,char** argv){
    const string only=argc>1?argv[1]:"";
    const auto dir=fs::temp_directory_path()/("modmee-net-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(dir);
    if(only!="threads"){rules();good(dir/"plugins");bad();cancel();session(dir);window<in::Ask>(dir/"window");recheck();files(dir/"files");wire();tokens(dir/"tokens");}
    threads();
    fs::remove_all(dir);
    puts("PASS F5 Models inside the editor");
}
