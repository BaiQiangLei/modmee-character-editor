// SPDX-License-Identifier: GPL-3.0-or-later
// One request of F5 -> Models to Sketchfab, without Windows in it: where it may go, how much may come back, how long it may
// take, and the words for the player when it does not work. The connection itself is a Line: net_windows.cpp in the game, a
// stand-in in tests/model_net.cpp, which plays broken, endless, huge and half answers.
// What comes back is untrusted. No address and no answer is ever put into a message or into modmee.log.
#pragma once
#include "catalog.hpp"
#include "token.hpp"

namespace mgs::models::net {

// What a request is for. Each has its hosts, its size and its time.
enum class Kind { Api, Picture, Model };
constexpr size_t MaxAnswer=2u<<20;            // JSON of the API
constexpr size_t Piece=32768;                 // read at a time: a cancelled request ends between two pieces

inline size_t most(Kind k){return k==Kind::Api?MaxAnswer:k==Kind::Picture?gtafits::maxImage:MaxModel;}
inline long long patience(Kind k){return k==Kind::Model?600000:15000;}  // ms for the answer after its first line

inline bool allowed(Kind kind,const string& url){
    const auto name=host(url);
    if(name.empty())return false;
    if(kind==Kind::Api)return name=="api.sketchfab.com"&&url.compare(8+name.size(),4,"/v3/")==0;
    return cdn(url,sketchfab,kind==Kind::Picture);
}

// The one address the player's API token goes to: where the file of a model lies.
inline bool takesToken(const string& url){
    const string head="https://api.sketchfab.com/v3/models/",tail="/download";
    return url.size()==head.size()+32+tail.size()&&url.starts_with(head)&&url.ends_with(tail)&&ident(url.substr(head.size(),32),false);
}
// F5 -> Models forgets the token when it sees these words.
constexpr const char* TokenRefused="Sketchfab did not accept this API token. Copy it again and paste it once more.";

// One connection, used by one thread from its first call to its end. Every wait in it has a limit of its own.
struct Line{
    virtual ~Line()=default;
    // Asks for https://<host><path>. Returns the HTTP status; fails in our own words when nothing comes back.
    virtual int open(const string& host,const string& path,const string& headers)=0;
    virtual int read(char* to,int room)=0;    // so many bytes, 0 = the answer is over, -1 = the connection broke
    virtual long long now()=0;                // ms, never backwards
};

// Asks, checks, and hands the answer over piece by piece. `stopped` is looked at before every step.
template<class Stopped,class Take>
void fetch(Line& line,Kind kind,const string& url,Stopped stopped,Take take,const Token* token=nullptr){
    if(!allowed(kind,url)||(token&&!(*token&&takesToken(url))))fail("Invalid provider URL.");
    const auto name=host(url);
    const auto check=[&]{if(stopped())throw Cancelled();};
    check();
    struct Headers{string s;~Headers(){wipe(s);}}headers;
    headers.s.reserve(Token::Room);
    headers.s="Cache-Control: no-store\r\n";
    if(token)token->header(headers.s);
    const int code=line.open(name,url.substr(8+name.size()),headers.s);
    wipe(headers.s);
    check();
    if(code==429)fail("Rate limit reached. Wait a few minutes before retrying.");
    if(code==401&&token)fail(TokenRefused);
    if(code==401||code==403)fail("Access denied. Check permissions.");
    if(code<200||code>=300)fail("Provider returned HTTP "+std::to_string(code)+".");
    const auto end=line.now()+patience(kind);
    std::vector<char> piece(Piece);
    for(size_t all=0;;){
        check();
        if(line.now()>end)fail("Incomplete response. Retry.");
        const int n=line.read(piece.data(),int(piece.size()));
        if(n<0||size_t(n)>piece.size())fail("Incomplete response. Retry.");
        if(!n)return;
        all+=size_t(n);
        if(all>most(kind))fail("Provider response exceeds the size limit.");
        take(piece.data(),size_t(n));
    }
}
template<class Stopped>
string text(Line& line,Kind kind,const string& url,Stopped stopped,const Token* token=nullptr){
    string all;
    fetch(line,kind,url,stopped,[&](const char* p,size_t n){all.append(p,n);},token);
    return all;
}
} // namespace mgs::models::net
