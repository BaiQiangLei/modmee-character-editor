// SPDX-License-Identifier: GPL-3.0-or-later
// F5 -> Models in the editor itself: the connection to Sketchfab (WinHTTP) and the decoder of the preview pictures (WIC),
// as modmee_online.exe had them until 0.42.5. What is asked and what may come back stands in net.hpp and inside.hpp.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <winhttp.h>
#include <wincodec.h>
#include <wrl/client.h>
#include "core/fault.hpp"
#include "models/inside.hpp"
#pragma comment(lib,"winhttp.lib")
#pragma comment(lib,"windowscodecs.lib")
#pragma comment(lib,"ole32.lib")

namespace mgs::models::inside {
namespace {
#ifdef GTAFITS_OFFLINE
constexpr bool Offline=true;   // the panel test: no network at all, as with gtafits_net.cpp
#else
constexpr bool Offline=false;
#endif
struct Handle{
    HINTERNET h=nullptr;
    ~Handle(){if(h)WinHttpCloseHandle(h);}
};
// Every call answers on the thread that makes it, and only that thread touches the handles. Microsoft on closing one from
// outside: "An application should never call WinHttpCloseHandle on a synchronous request. This can create a race condition."
// So Cancel closes nothing: the page stops waiting, and the request ends by itself within the limits set here.
class Connection final:public net::Line{
    Handle session,server,call;
public:
    int open(const string& host,const string& path,const string& headers)override{
        if(Offline)fail("Network unavailable.");
        const auto wide=[](const string& s){return std::wstring(s.begin(),s.end());};
        session.h=WinHttpOpen(L"Modmee/0.40 Browser",WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,nullptr,nullptr,0);
        if(!session.h||!WinHttpSetTimeouts(session.h,5000,5000,8000,10000))fail("Network unavailable.");
        server.h=WinHttpConnect(session.h,wide(host).c_str(),INTERNET_DEFAULT_HTTPS_PORT,0);
        if(!server.h)fail("Could not connect to provider.");
        call.h=WinHttpOpenRequest(server.h,L"GET",wide(path).c_str(),nullptr,nullptr,nullptr,
                                  WINHTTP_FLAG_SECURE|WINHTTP_FLAG_ESCAPE_DISABLE|WINHTTP_FLAG_REFRESH);
        DWORD off=WINHTTP_DISABLE_REDIRECTS|WINHTTP_DISABLE_COOKIES|WINHTTP_DISABLE_AUTHENTICATION;
        if(!call.h||!WinHttpSetOption(call.h,WINHTTP_OPTION_DISABLE_FEATURE,&off,sizeof off))fail("Secure request unavailable.");
        auto asking=wide(headers);
        const bool sent=WinHttpSendRequest(call.h,asking.c_str(),DWORD(-1),nullptr,0,0,0);
        wipe(asking);  // (the player's token may be in it; WinHTTP's own copy ends with the request)
        if(!sent||!WinHttpReceiveResponse(call.h,nullptr))
            fail("Could not reach Sketchfab. Check your network, and that no firewall blocks the game.");
        DWORD code=0,n=sizeof code;
        if(!WinHttpQueryHeaders(call.h,WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,nullptr,&code,&n,nullptr))fail("No HTTP status.");
        return int(code);
    }
    int read(char* to,int room)override{
        DWORD got=0;
        return WinHttpReadData(call.h,to,DWORD(room),&got)?int(got):-1;
    }
    long long now()override{return (long long)GetTickCount64();}
};
using Microsoft::WRL::ComPtr;
using gtafits::Photo;
using gtafits::maxImage;
struct Windows final:Outside{
    const HRESULT com=CoInitializeEx(nullptr,COINIT_MULTITHREADED);  // (this thread does other jobs later)
    ~Windows(){if(SUCCEEDED(com))CoUninitialize();}
    std::unique_ptr<net::Line> line()override{return std::make_unique<Connection>();}
    gtafits::Picture picture(string data)override{
#include "models/thumbnail.inc"
    }
    long long signedUntil()override{return WebMarker(webProfile()).until();}
    // Only when the player presses Paste API token. Read, never changed; another program may hold the clipboard for a moment.
    Token pasted()override{
        Token t;
        if(Offline)return t;
        for(int i=0;i<5&&!OpenClipboard(nullptr);++i){
            if(i==4)return t;
            Sleep(20);
        }
        if(const HANDLE data=GetClipboardData(CF_UNICODETEXT)){
            const size_t room=GlobalSize(data)/sizeof(wchar_t);
            if(const auto s=static_cast<const wchar_t*>(GlobalLock(data))){
                t=Token::from(s,wcsnlen(s,std::min<size_t>(room,1024)));
                GlobalUnlock(data);
            }
        }
        CloseClipboard();
        return t;
    }
};
} // namespace

void run(Task& task,const Ask& ask){
    struct Both{Task& task;const Ask& ask;}both{task,ask};
    const auto go=[](void* p){
        const auto& b=*static_cast<Both*>(p);
        Windows out;
        work(out,b.task,b.ask);
    };
    if(!ask.guard)return go(&both);
    // A picture that breaks Windows' decoder ends this request, not the game.
    fault::Report r;
    if(fault::run(go,&both,&r))return;
    char text[96];
    snprintf(text,sizeof text,"An error stopped this request (0x%08X). Try again.",r.code);
    task.end(false,text);
}
} // namespace mgs::models::inside
