// Script thread only. Render and dress callbacks consume projections, never
// open files. One immutable read supplies the unplayed character's features.
#include "core/body_finish.hpp"
struct ProfileMirror {
    struct Asked {
        std::filesystem::file_time_type time{};
        std::error_code error;
        std::atomic<bool> done{false};  // set last
    };
    modmee::Document document;
    modmee::finish::Settings proportions;
    bool validFinish=true;
    std::unordered_map<uint32_t,float> values;
    std::filesystem::file_time_type modified{};
    double next=0;
    uint32_t revision=0,load=0;
    uint64_t serial=0;
    bool retry=false,missing=false;
    std::shared_ptr<Asked> asked;  // on its way

    // mirror_beside (0.42.7): whether the file changed is asked beside the game. It hardly ever has, and up to 0.42.6 the
    // game waited for the disk's answer every two seconds. False: ask on the spot, as before.
    bool ask(const std::filesystem::path& file) {
        if (!g_cfg.mirror_beside) return false;
        const auto a=std::make_shared<Asked>();
        if (!g_disk.give([a,file]{
                a->time=std::filesystem::last_write_time(file,a->error);
                a->done.store(true,std::memory_order_release);
            })) return false;
        asked=a;
        return true;
    }
    void refresh(uint32_t who,uint32_t saved,uint32_t generation,double now) {
        const bool newLoad=!serial || load!=generation;
        const bool changed=newLoad || saved!=revision;
        // Only the regular question goes beside the game. After a save, a load or a pause the file is asked on the spot, and
        // an answer to an older question no longer counts.
        const bool regular=!changed && now<next+2.0 && now>=next-2.0;
        if (!regular) asked=nullptr;
        const bool answer=asked && asked->done.load(std::memory_order_acquire);
        if (!changed && !answer && now<next && now>=next-2.0) return;
        next=now+2.0;
        const auto file=cc_char_file_of(who);
        std::error_code ec;
        std::filesystem::file_time_type stamp{};
        if (answer) {
            stamp=asked->time;
            ec=asked->error;
            asked=nullptr;
        } else if (asked || (regular && !retry && ask(file)))
            return;  // the answer counts in a later picture, the game does not wait for it
        else
            stamp=std::filesystem::last_write_time(file,ec);
        const bool absent=ec==std::errc::no_such_file_or_directory;
        if (!changed && !retry && ((absent && missing) || (!ec && !missing && stamp==modified))) return;

        modmee::Document staged;
        retry=!absent && (ec || !staged.read(_wfopen(file.c_str(),L"rb"),WD_N));
        load=generation;
        revision=saved;
        // A sharing violation or interrupted edit may resolve on the next
        // read. Never reuse a previous load or saved revision on failure.
        if (retry && !changed) return;
        document=std::move(staged);
        values.clear();
        proportions={};
        validFinish=!retry;
        bool found=false;
        for (const auto& row:document.lines) {
            if (row.starts_with("finish1 ")) {
                validFinish=validFinish && !found &&
                    proportions.parse(std::string_view(row).substr(8),who==PERSCHAR_JASON);
                found=true;
                continue;
            }
            unsigned id=0;
            float v=0;
            if (sscanf(row.c_str(),"c %x %f",&id,&v)==2 && std::isfinite(v) &&
                values.size()<2000 && id!=0x0b8484e2u)
                values[id]=std::clamp(v,CC_MIN_CTL,CC_MAX_CTL);
        }
        modified=stamp;
        missing=absent;
        ++serial;
    }
};
const ProfileMirror& cc_mirror(uint32_t who) {
    static ProfileMirror mirrors[2];
    const unsigned i=who==PERSCHAR_JASON ? 1u : 0u;
    auto& mirror=mirrors[i];
    if (cc_saving_of(who)) {  // its file is being written beside the game: read when it is in place, the revision goes up then
        if (mirror.serial && (g_cfg.saves_beside || mirror.load==g_load_over_gen)) return mirror;
        cc_save_settle();
    }
    mirror.refresh(i ? PERSCHAR_JASON : PERSCHAR_LUCIA,g_character_revision[i],g_load_over_gen,g_now);
    return mirror;
}

const std::unordered_map<uint32_t,float>& lucia_over() {
    return cc_mirror(PERSCHAR_LUCIA).values;
}
