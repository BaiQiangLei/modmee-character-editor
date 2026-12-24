// F5 -> Models on Windows, against the real Sketchfab and without an account: the editor's own requests, sent the way the
// page sends them (src/models/net_windows.cpp on the threads of core/asker.hpp). A search with its pictures, its next page,
// one listing, one small file to disk (a preview picture, because the files of models need a sign-in), Cancel, and the end
// of the game in the middle of a request. It prints counts and times and no address. For somebody with a Windows build
// (REBUILD.md): tests/model_net.py needs no network and has everything that can go wrong.
// First, without the network: a package without Modmee's sign-in window, in folders of its own below the temporary one.
#define NOMINMAX
#include <windows.h>
#include "core/asker.hpp"
#include "models/inside.hpp"
#include <cstdio>

using namespace mgs::models;
namespace fs=mgs::fs;
namespace {
modmee::Asker& threads=*new modmee::Asker;   // (never destroyed, as in the editor)
double worst=0;                              // the longest the asking thread was held up: in the editor it is the game's
double now(){
    static const double each=[]{LARGE_INTEGER f;QueryPerformanceFrequency(&f);return 1000.0/double(f.QuadPart);}();
    LARGE_INTEGER t;QueryPerformanceCounter(&t);
    return double(t.QuadPart)*each;
}
void need(bool good,const char* what,const string& why={}){
    if(good)return;
    printf("FAIL %s: %s\n",what,why.c_str());
    fflush(stdout);
    ExitProcess(1);
}
std::shared_ptr<inside::Task> begin(inside::Ask ask){
    const double from=now();
    auto task=std::make_shared<inside::Task>();
    const bool given=threads.give([task,ask=std::move(ask)]{inside::run(*task,ask);});
    worst=std::max(worst,now()-from);
    need(given,"a thread for the request");
    return task;
}
struct Answer{int over=0;string text;Page page;double ms=0;};
Answer wait(const std::shared_ptr<inside::Task>& task){
    Answer a;
    const double start=now();
    int pct=0;string step;
    while(!a.over&&now()-start<60000){
        const double from=now();
        a.over=task->look(pct,step,a.text,a.page);
        worst=std::max(worst,now()-from);
        if(!a.over)Sleep(5);
    }
    a.ms=now()-start;
    return a;
}
Answer good(const char* what,inside::Ask ask){
    auto a=wait(begin(std::move(ask)));
    need(a.over==1,what,a.text);
    return a;
}
inside::Ask search(const string& query,const string& cursor={}){
    inside::Ask a;a.what=inside::Ask::Search;a.query=query;a.cursor=cursor;
    return a;
}
int pictures(const Page& p){return int(std::count_if(p.cards.begin(),p.cards.end(),[](const Card& c){return c.photo&&c.photo->w>0;}));}
// Is the program of the sign-in window there, and the end of an older version's sign-in the way Windows does it: with a file
// that is still open, and with a junction among the window's files.
void window(const fs::path& root){
    const auto profile=root/"Modmee"/"SketchfabBrowser",data=profile/"EBWebView",mark=profile/"modmee-signed-in.txt",
        cookies=data/"Default"/"Network"/"Cookies",other=root/"other";
    const auto put=[](const fs::path& p){fs::create_directories(p.parent_path());mgs::write_text_atomic(p,"x\n");};
    for(const auto& p:{cookies,mark,other/"keep.txt",root/"Modmee"/"neighbour.txt"})put(p);
    const auto kept=[&]{return fs::exists(other/"keep.txt")&&fs::exists(root/"Modmee"/"neighbour.txt");};

    inside::Ask ask;ask.window=root/"modmee_online.exe";
    need(good("no window",ask).text.starts_with(inside::NoWindow),"the program is not there");
    put(ask.window);
    need(good("a window",ask).text.starts_with("models")&&!good("a window",ask).text.starts_with(inside::NoWindow),"the program is there");

    const auto link=data/"link";
    need(!_wsystem((L"mklink /J \""+link.wstring()+L"\" \""+other.wstring()+L"\" >nul").c_str())&&fs::exists(link/"keep.txt"),"a junction");
    const HANDLE held=CreateFileW(cookies.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
    need(held!=INVALID_HANDLE_VALUE,"a file that is open");
    ask={};ask.what=inside::Ask::SignOut;ask.profile=profile;
    const auto a=wait(begin(ask));
    need(a.over==2&&a.text.starts_with("Could not sign out on this PC.")&&fs::exists(mark)&&kept(),"a sign-out while a file is open",a.text);
    CloseHandle(held);
    good("sign-out",ask);
    need(!fs::exists(profile)&&kept(),"the window's folder is gone, and nothing else");
    printf("PASS no sign-in window: the page hears it; a sign-out takes that window's folder and nothing else, and says when it cannot (%.0f ms)\n",a.ms);
}
} // namespace

int main(){
    const auto root=fs::temp_directory_path()/("modmee-model-search-"+std::to_string(GetCurrentProcessId()));
    window(root);
    auto a=good("search",search("chair"));
    const Page first=std::move(a.page);
    need(!first.cards.empty()&&!first.next.empty()&&pictures(first)>0,"search: models, pictures and a next page");
    printf("PASS search: %zu models, %d pictures, %.0f ms\n",first.cards.size(),pictures(first),a.ms);

    a=good("next page",search("chair",first.next));
    need(!a.page.cards.empty()&&a.page.cards[0].id!=first.cards[0].id,"next page: other models");
    printf("PASS next page: %zu models, %d pictures, %.0f ms\n",a.page.cards.size(),pictures(a.page),a.ms);

    const auto card=std::find_if(first.cards.begin(),first.cards.end(),[](const Card& c){return c.block.empty()&&!c.image.empty();});
    need(card!=first.cards.end(),"a model that may be imported");
    inside::Ask ask;ask.what=inside::Ask::Listing;ask.id=card->id;ask.check=card->fingerprint();
    a=good("listing",ask);
    need(a.page.cards.size()==1&&a.page.cards[0].fingerprint()==ask.check&&!a.page.listing.empty(),"listing: the same model");
    printf("PASS listing: the same model, %zu bytes, %.0f ms\n",a.page.listing.size(),a.ms);

    ask={};ask.what=inside::Ask::File;ask.file.url=card->image;ask.listing="{}";ask.into=root/"jobs"/"download-1";
    a=good("file",ask);
    std::error_code ec;
    const auto size=fs::file_size(ask.into/"model.part",ec);
    need(!ec&&size>500&&fs::file_size(ask.into/"listing.json",ec)==2,"file: there and not empty");
    printf("PASS file: %llu bytes on disk, %.0f ms\n",(unsigned long long)size,a.ms);
    inside::forget(ask.into);
    need(!fs::exists(ask.into),"file: gone again");
    fs::remove_all(root,ec);

    // Cancel: the page has its answer in the next tick, the thread is free once Sketchfab has answered.
    auto task=begin(search("table"));
    Sleep(40);
    double from=now();
    task->stop();
    a=wait(task);
    need(a.over==2,"cancel");
    const double told=now()-from;
    while(task.use_count()>1&&now()-from<60000)Sleep(1);
    need(task.use_count()==1,"cancel: the thread comes back");
    printf("PASS cancel: the page knows after %.2f ms, the thread is free after %.0f ms\n",told,now()-from);

    // The end of the game in the middle of a request, as core_shutdown does it.
    task=begin(search("lamp"));
    Sleep(40);
    from=now();
    task->stop();
    const size_t left=threads.stop(std::chrono::milliseconds(500),[](auto thread){CancelSynchronousIo(thread);},[]{});
    const double end=now()-from;
    need(end<900,"the end of the game waits half a second at most");
    printf("PASS end of the game: %.0f ms, %zu threads left behind\n",end,left);
    printf("PASS the asking thread was never held up for longer than %.2f ms\n",worst);
    fflush(stdout);
    ExitProcess(0);   // (a thread that was left behind may still wait for its answer)
}
