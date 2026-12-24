// SPDX-License-Identifier: GPL-3.0-or-later
// The player's own API token of Sketchfab: a second way to download in F5 -> Models, without a window and without a program
// (0.42.6). The player copies it from sketchfab.com/settings/password and pastes it into F5.
// Sketchfab documents it for exactly this question, where a model's file lies: docs.sketchfab.com/data-api/v3, "for API
// Token: Authorization: Token {INSERT_API_TOKEN_HERE}". Its own Blender plugin sends the same header.
// It lives here until the game ends and nowhere else: not on disk, not in modmee.log, not in a message, on the page as dots.
// It leaves in one header to one address (net.hpp: fetch). Every copy overwrites itself when nobody needs it any more.
#pragma once
#include <cstddef>
#include <string>

namespace mgs::models {

template<class Text>
void wipe(Text& s)noexcept{
    volatile typename Text::value_type* p=s.data();
    for(size_t i=0;i<s.size();++i)p[i]=0;
    s.clear();
}

class Token{
    static constexpr size_t Least=16,Most=128;
    char at[Most]{};
    size_t n=0;
public:
    static constexpr const char* Dots="\xC2\xB7\xC2\xB7\xC2\xB7\xC2\xB7\xC2\xB7\xC2\xB7\xC2\xB7\xC2\xB7";  // always eight
    Token()=default;
    Token(const Token& o){*this=o;}
    Token& operator=(const Token& o){
        if(this==&o)return *this;
        wipe();
        for(;n<o.n;++n)at[n]=o.at[n];
        return *this;
    }
    ~Token(){wipe();}
    void wipe()noexcept{
        volatile char* p=at;
        for(size_t i=0;i<sizeof at;++i)p[i]=0;
        n=0;
    }
    explicit operator bool()const{return n>0;}
    // From what was copied, with the spaces and line ends around it. Sketchfab names no length: one word of the characters a
    // token may have in such a header (RFC 7235), nothing else. So a sentence or an address never becomes one.
    template<class Char>
    static Token from(const Char* s,size_t count){
        const auto blank=[](Char c){return c==' '||c=='\t'||c=='\r'||c=='\n'||c==Char(0xA0);};
        Token t;
        size_t a=0;
        while(a<count&&blank(s[a]))++a;
        while(count>a&&blank(s[count-1]))--count;
        if(count-a<Least||count-a>Most)return t;
        for(;a<count;++a){
            const Char c=s[a];
            const bool fine=(c>='0'&&c<='9')||(c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='-'||c=='.'||c=='_'||c=='~'||c=='+'||c=='/'||c=='=';
            if(!fine)return Token();
            t.at[t.n++]=char(c);
        }
        return t;
    }
    // The header line Sketchfab's documents name. `to` has room for all of it before, so no copy stays behind.
    void header(std::string& to)const{
        to.append("Authorization: Token ");
        to.append(at,n);
        to.append("\r\n");
    }
    static constexpr size_t Room=Most+64;
};

} // namespace mgs::models
