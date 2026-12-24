#pragma once
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <mutex>
#include <string>
#ifdef _WIN32
#include <io.h>
#else
#include <unistd.h>
#endif

namespace modmee {
// modmee.log stays under a size (0.42.5). Up to 0.42.4 every start of the game wrote on in the same file, for ever:
// players sent logs of up to 17 MB. Past the limit the oldest lines go, down to half of it. When this session alone is
// longer than that, its beginning stays as well (the build, the settings, how the game came up) and the middle goes.
// A line in the gap says how much is missing.
//
// shorten() runs on a thread beside the game. It works in the same file, without a second one and without closing it:
// what stays is read, written over the beginning, and then the file is cut. The newest part also stands at the end of
// the file until that cut, so a game that ends in between loses nothing of it. Another thread's line waits for the
// writing only (a few ms), not for the reading; the lines that came during the reading are taken along.
class LogLimit {
    std::filesystem::path file;
    std::atomic<uint64_t> size{0}, limit{0}, again{0};
    std::atomic<bool> busy{false};
    uint64_t begin=0;             // where this session starts in the file
    uint64_t kept=0, note=0;      // once its middle was left out: the end of its beginning, and the length of the line there
    uint64_t missing=0;           // bytes of this session left out so far

    static FILE* open(const std::filesystem::path& p, bool write) {
#ifdef _WIN32
        return _wfopen(p.c_str(),write?L"r+b":L"rb");
#else
        return fopen(p.c_str(),write?"r+b":"rb");
#endif
    }
    static bool to(FILE* f, uint64_t at) {
#ifdef _WIN32
        return _fseeki64(f,int64_t(at),SEEK_SET)==0;
#else
        return fseeko(f,off_t(at),SEEK_SET)==0;
#endif
    }
    static bool cut(FILE* f, uint64_t at) {
#ifdef _WIN32
        return _chsize_s(_fileno(f),int64_t(at))==0;
#else
        return ftruncate(fileno(f),off_t(at))==0;
#endif
    }
    // [from, end) of the file goes to the end of `text`.
    static bool read(FILE* f, uint64_t from, uint64_t end, std::string& text) {
        if(end<=from)return true;
        const size_t had=text.size(), n=size_t(end-from);
        text.resize(had+n);
        return to(f,from)&&fread(text.data()+had,1,n,f)==n;
    }
    static uint64_t length(FILE* f) {
#ifdef _WIN32
        const int64_t n=_fseeki64(f,0,SEEK_END)==0?_ftelli64(f):0;
#else
        const int64_t n=fseeko(f,0,SEEK_END)==0?int64_t(ftello(f)):0;
#endif
        return n>0?uint64_t(n):0;
    }
public:
    static constexpr uint64_t BEGINNING=256*1024;
    std::mutex mx;                // held for each line, and while shorten() writes

    // The log was opened to write on at its end. The loader's lines just before belong to this session too.
    void opened(const std::filesystem::path& log) {
        std::lock_guard lock(mx);
        file=log;
        begin=size=0;
        kept=note=missing=0;
        again=0;
        if(FILE* f=open(file,false)) {
            begin=size=length(f);
            const uint64_t from=begin>16*1024?begin-16*1024:0;
            std::string end;
            if(read(f,from,begin,end)) {
                const auto at=end.rfind("[loader] ---- loader ");
                if(at!=std::string::npos) {
                    const auto line=end.rfind('\n',at);
                    begin=from+(line==std::string::npos?0:line+1);
                }
            }
            fclose(f);
        }
    }
    void most(uint64_t bytes) { limit=bytes; }           // 0: no limit
    void wrote(int bytes) { if(bytes>0)size+=uint64_t(bytes); }  // under mx

    // True once when it is time: the caller has shorten() called then, or later() when that cannot be.
    bool take() {
        const uint64_t top=limit;
        if(!top||size<=top||size<again||busy)return false;
        return !busy.exchange(true);
    }
    void later() { again=size+limit/8; busy=false; }

    // `stamp` stands in front of the line in the gap. False: the file stays as it was, the next try is an eighth of the
    // limit away.
    bool shorten(const std::string& stamp) {
        const uint64_t top=limit, stay=top/2;
        std::string text;
        uint64_t head=0, from=0, end=0, old=0;
        bool ok=false, middle=false;
        FILE* in=open(file,false);
        FILE* out=open(file,true);
        if(in&&out&&stay) {
            { std::lock_guard lock(mx); end=length(in); }
            middle=end>begin&&end-begin>stay;
            ok=end>top;
            if(ok&&middle) {
                // This session's beginning, up to the end of a line.
                ok=read(in,begin,kept?kept:begin+std::min<uint64_t>(BEGINNING,stay/4),text);
                if(!kept)text.resize(text.rfind('\n')+1);  // npos+1: none
                head=text.size();
            }
            if(ok) {
                // The newest part, from the start of a line.
                std::string tail;
                from=end-(stay-head)-1;
                ok=read(in,from,end,tail);
                const auto line=tail.find('\n');
                ok=ok&&line!=std::string::npos;
                if(ok) {
                    from+=line+1;
                    old=middle?missing+from-(begin+head)-note:from;
                    char says[200];
                    snprintf(says,sizeof says,"log: %llu KB of %s left out here, modmee.log stays under %llu MB (log_limit in modmee.ini)\n",
                             (unsigned long long)(old/1024),middle?"this session and everything before it are":"older lines are",
                             (unsigned long long)(top/1024/1024));
                    text+=stamp+says;
                    text.append(tail,line+1,std::string::npos);
                }
            }
        }
        if(ok) {
            std::lock_guard lock(mx);
            const uint64_t now=length(in), gap=stamp.size();
            ok=now>=end&&read(in,end,now,text);
            if(ok) {
                const bool wrote=to(out,0)&&fwrite(text.data(),1,text.size(),out)==text.size()&&fflush(out)==0;
                ok=wrote&&cut(out,text.size());
                if(ok) {
                    size=text.size();
                    const uint64_t line=text.find('\n',head+gap)+1-head;
                    if(middle) { begin=0; kept=head; note=line; missing=old; }
                    else begin=line+(begin>from?begin-from:0);
                    again=0;
                } else {
                    // The beginning was written over, the end is whole: this session starts here from now on.
                    begin=size=now;
                    kept=note=missing=0;
                }
            }
        }
        if(in)fclose(in);
        if(out)fclose(out);
        if(!ok)again=size+top/8;
        busy=false;
        return ok;
    }
};
}  // namespace modmee
