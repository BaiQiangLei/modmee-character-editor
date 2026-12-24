// SPDX-License-Identifier: GPL-3.0-or-later
// Signing in through the player's own browser (oauth.hpp), the Windows half: a listener on this PC for the site's answer, and
// the entry in Windows' Credential Manager. It needs a verified app registration (registration.hpp), and no build has one, so
// this file is in NO program: modmee_online.exe had to carry it until 0.42.5, half of it compiled out. It is kept for the day
// VRoid Hub registers Modmee, and tests/model_browser.cpp compiles it and runs the listener on Windows. What is missing then is
// the one POST to tokenEndpoint() (0.42.5, models/windows.cpp: request()).
#pragma once
#include <winsock2.h>
#include <windows.h>
#include <wincred.h>
#include <bcrypt.h>
#include "oauth.hpp"
#pragma comment(lib,"ws2_32.lib")
#pragma comment(lib,"advapi32.lib")
#pragma comment(lib,"bcrypt.lib")

namespace mgs::models {
inline string nonce(){
    unsigned char data[32];
    if(BCryptGenRandom(nullptr,data,sizeof data,BCRYPT_USE_SYSTEM_PREFERRED_RNG)!=0)fail("Cannot start sign-in.");
    return sha256_hex(data,sizeof data);
}
struct Socket{
    SOCKET s;
    ~Socket(){if(s!=INVALID_SOCKET)closesocket(s);}
};
struct Sockets {
    Sockets(){WSADATA w{};if(WSAStartup(MAKEWORD(2,2),&w))fail("Local sign-in unavailable.");}
    ~Sockets(){WSACleanup();}
};
inline void respond(SOCKET s){
    string body="<!doctype html><title>Modmee</title><body>Return to Modmee to check sign-in."
        "<script>history.replaceState(null,'','/')</script>";
    string r="HTTP/1.1 200 OK\r\nConnection: close\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n"
        "Content-Type: text/html; charset=utf-8\r\nContent-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; frame-ancestors 'none'\r\n"
        "Content-Length: "+std::to_string(body.size())+"\r\n\r\n"+body;
    send(s,r.data(),int(r.size()),0);
}
template<class Launch>
string receiveForm(bool hub,SignIn& tx,Launch launch,ULONGLONG end){
    Sockets init;
    Socket server{socket(AF_INET,SOCK_STREAM,IPPROTO_TCP)};
    sockaddr_in addr{};addr.sin_family=AF_INET;addr.sin_port=htons(49637);addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    BOOL on=TRUE;
    if(server.s==INVALID_SOCKET||setsockopt(server.s,SOL_SOCKET,SO_EXCLUSIVEADDRUSE,(char*)&on,sizeof on)||
        bind(server.s,(sockaddr*)&addr,sizeof addr)||listen(server.s,4))fail("Sign-in port 49637 unavailable.");
    launch(tx.url());
    while(GetTickCount64()<end){
        fd_set f;FD_ZERO(&f);FD_SET(server.s,&f);timeval tv{1,0};
        const int ready=select(0,&f,nullptr,nullptr,&tv);
        if(ready==SOCKET_ERROR)fail("Local sign-in unavailable.");
        if(!ready)continue;
        sockaddr_in source{};int len=sizeof source;
        Socket peer{accept(server.s,(sockaddr*)&source,&len)};
        if(peer.s==INVALID_SOCKET||source.sin_family!=AF_INET||source.sin_addr.s_addr!=htonl(INADDR_LOOPBACK))continue;
        DWORD ms=1000;
        if(setsockopt(peer.s,SOL_SOCKET,SO_RCVTIMEO,(char*)&ms,sizeof ms)||
           setsockopt(peer.s,SOL_SOCKET,SO_SNDTIMEO,(char*)&ms,sizeof ms))continue;
        string req;
        const auto until=std::min(end,GetTickCount64()+3000);
        while(req.size()<12288&&GetTickCount64()<until){
            char buf[2048];int n=recv(peer.s,buf,sizeof buf,0);
            if(n<=0)break;
            req.append(buf,n);
            if(req.find("\r\n\r\n")==string::npos)continue;
            string query;
            try{query=callbackQuery(hub,req);}catch(const Error&){break;}
            respond(peer.s);
            if(GetTickCount64()>=end)break;
            return tx.exchangeForm(query);
        }
    }
    fail("Sign-in expired. Try again.");
}
struct WindowsSession{
    std::wstring target;
    explicit WindowsSession(bool hub,Registration app){
        // Deliberately distinct from T2 implicit and confidential-client sessions.
        const string id=sha256_hex(redirect(hub)+"\n"+string(app.client)+"\n"+string(app.scope));
        target=L"Modmee.PKCE."+std::wstring(id.begin(),id.end());
    }
    void erase(){
        if(!CredDeleteW(target.c_str(),CRED_TYPE_GENERIC,0)&&GetLastError()!=ERROR_NOT_FOUND)
            fail("Could not sign out on this PC.");
    }
    string read(){
        PCREDENTIALW c=nullptr;
        if(!CredReadW(target.c_str(),CRED_TYPE_GENERIC,0,&c)){
            if(GetLastError()==ERROR_NOT_FOUND)return {};
            fail("Windows Credential Manager unavailable.");
        }
        string blob;
        if(c->CredentialBlobSize){
            if(c->Persist==CRED_PERSIST_SESSION)
                blob.assign((const char*)c->CredentialBlob,c->CredentialBlobSize);
            SecureZeroMemory(c->CredentialBlob,c->CredentialBlobSize);
        }
        CredFree(c);
        return blob;
    }
    void write(string blob){
        if(blob.empty()||blob.size()>CRED_MAX_CREDENTIAL_BLOB_SIZE)fail("Invalid sign-in response.");
        CREDENTIALW c{};c.Type=CRED_TYPE_GENERIC;c.Persist=CRED_PERSIST_SESSION;
        c.TargetName=target.data();
        c.CredentialBlob=(BYTE*)blob.data();c.CredentialBlobSize=DWORD(blob.size());
        auto ok=CredWriteW(&c,0);
        SecureZeroMemory(blob.data(),blob.size());
        if(!ok)fail("Windows Credential Manager unavailable.");
    }
};
} // namespace mgs::models
