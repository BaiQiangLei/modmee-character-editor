// SPDX-License-Identifier: GPL-3.0-or-later
// Until when the player counts as signed in to Sketchfab on this PC: one line with a date, beside the profile of Modmee's
// sign-in window. modmee_online.exe writes and deletes it; the editor only reads it. No cookie, token or password is in it.
#pragma once
#include "../garment_studio/gs_util.hpp"
#include <cstdlib>
#include <ctime>

namespace mgs::models {
constexpr long long WebDays=30;
// Modmee's own folder for that window, never the profile of the player's browser. Empty: Windows names no such place.
inline fs::path webProfile(){
#ifdef _WIN32
    const wchar_t* local=_wgetenv(L"LOCALAPPDATA");
    const fs::path base=local?local:L"";
#else
    const fs::path base;
#endif
    return base.is_absolute()?base/"Modmee"/"SketchfabBrowser":fs::path();
}
struct WebMarker{
    fs::path file;
    explicit WebMarker(const fs::path& profile):file(profile.empty()?profile:profile/"modmee-signed-in.txt"){}
    long long until()const{   // 0 = not signed in
        std::error_code ec;
        if(file.empty()||is_link(file)||!fs::is_regular_file(file,ec))return 0;
        try{
            const auto t=read_text(file,256);
            if(!t.starts_with("until "))return 0;
            const long long v=std::strtoll(t.c_str()+6,nullptr,10);
            return v>std::time(nullptr)?v:0;
        }catch(const Error&){return 0;}
    }
    long long write()const{
        const long long v=std::time(nullptr)+WebDays*86400;
        std::error_code ec;
        fs::create_directories(file.parent_path(),ec);
        if(ec||is_link(file.parent_path())||is_link(file))fail("Could not save the sign-in on this PC.");
        write_text_atomic(file,"until "+std::to_string(v)+"\n");
        return v;
    }
    void erase()const{std::error_code ec;fs::remove(file,ec);}
};
} // namespace mgs::models
