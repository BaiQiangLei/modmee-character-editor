// SPDX-License-Identifier: GPL-3.0-or-later
// The downloaded models that stay on this PC: plugins\modmee_garments\sketchfab\<SHA-256 of the file>\model.glb with its
// credits. Edit the fit reads the file again, so Modmee takes none away by itself: 64 models or 1 GiB are the most.
// 0.42.7: the store is asked for room before a file is fetched (inside.hpp), and the answer names its folder. Until 0.42.6
// the whole file had arrived first, and one folder in there that is no model (the player's own, one whose model.glb is gone,
// a link) refused every further download.
#pragma once
#include "catalog.hpp"
#include "../garment_studio/gs_library.hpp"
#include <chrono>
#include <thread>

namespace mgs::models {
constexpr size_t StoreModels=64;
constexpr uint64_t StoreBytes=1024ull*1024*1024;
constexpr const char* StoreCount="64 downloaded models are the most Modmee keeps. Move one you no longer need out of plugins\\modmee_garments\\sketchfab, then try again.";
constexpr const char* StoreSize="Downloaded models may take 1 GiB together. Move one you no longer need out of plugins\\modmee_garments\\sketchfab, then try again.";
// F5 keeps the file it has for this answer: Retry does the last step again and fetches nothing (browser.inc).
constexpr const char* StoreHeld="The download is complete, but another program has the file open, so Windows did not let Modmee store it. Retry does not download it again.";

inline fs::path storeOf(const fs::path& plugins){return lib::root(plugins)/"sketchfab";}
// Does this folder of the store hold a model? A link is not followed.
inline bool storedModel(const fs::path& dir,uint64_t& size){
    const auto file=dir/"model.glb";
    std::error_code ec;
    if(!lib::hex64s(u8(dir.filename()))||is_link(dir)||is_link(file)||!fs::is_regular_file(file,ec))return false;
    size=fs::file_size(file,ec);
    return !ec;
}
// Do the credits in this folder name the listing? (Card::credit ends with its address.)
inline bool creditsName(const fs::path& dir,const string& id){
    std::error_code ec;
    for(auto it=fs::directory_iterator(dir,ec);!ec&&it!=fs::directory_iterator();it.increment(ec)){
        const auto name=u8(it->path().filename());
        if(!name.starts_with("CREDIT")||!name.ends_with(".txt")||is_link(it->path()))continue;
        try{if(read_text(it->path(),4096).find("https://sketchfab.com/models/"+id+"\n")!=string::npos)return true;}catch(const Error&){}
    }
    return false;
}
// Says so, with the place, when `more` bytes of another model do not go in. A listing whose file lies in the store already
// needs no room: its download ends with the file that is there.
inline void needRoom(const fs::path& plugins,uint64_t more,const string& id={}){
    size_t models=0;
    uint64_t bytes=more;
    bool here=false;
    for(const bool credits:{false,true}){
        std::error_code ec;
        for(auto it=fs::directory_iterator(storeOf(plugins),ec);!ec&&it!=fs::directory_iterator();it.increment(ec)){
            uint64_t size=0;
            if(!storedModel(it->path(),size))continue;
            if(credits)here|=creditsName(it->path(),id);
            else ++models,bytes+=size;
        }
        if((models<StoreModels&&bytes<=StoreBytes)||here)return;
        if(!ident(id,false))break;
    }
    fail(models>=StoreModels?StoreCount:StoreSize);
}
// Puts a finished folder in its place. Windows refuses that while a virus scanner or the indexer still looks into a file of
// it, so this asks again for two seconds.
inline bool putInPlace(const fs::path& from,const fs::path& to){
    for(int i=0;;++i){
        std::error_code ec;
        fs::rename(from,to,ec);
        if(!ec)return true;
        if(i==10)return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
    }
}
} // namespace mgs::models
