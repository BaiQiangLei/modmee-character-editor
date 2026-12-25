"""The file of the one you do not play is asked about beside the game (modmee.ini mirror_beside, #64: what runs with F5 closed).

What the player made for Lucia and for Jason is in one file each. While one of them is played, companion_fit.inc asks for the
other one's in every picture (cc_mirror), and profile_mirror.inc looks every two seconds whether that file was changed by
hand. Up to 0.42.6 the game's own thread asked the disk for it, all session long: a disk that has to wake up, or a program
that looks into every question, holds up the picture that long.

The production code (profile_mirror.inc) runs here on files of its own. The thread beside the game is worked by hand, so an
answer comes exactly when the play says so; the last play has the real one (core/file_lane.hpp) under the thread checker.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
mirror = (root / "source/src/profile_mirror.inc").read_text()
if mirror.count("std::filesystem::last_write_time(") not in (1, 2):
    sys.exit("RED: profile_mirror.inc asks for the file's time in another way: this check has to be written again")

stand_in = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <filesystem>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#include "core/document.hpp"
#include "core/file_lane.hpp"
constexpr uint32_t PERSCHAR_LUCIA=11,PERSCHAR_JASON=12;
constexpr int WD_N=43;
constexpr float CC_MIN_CTL=-0.5f,CC_MAX_CTL=1.5f;
uint32_t g_character_revision[2]{},g_load_over_gen=1;
double g_now=100;
std::filesystem::path cc_char_file_of(uint32_t who){return who==PERSCHAR_JASON?"J.txt":"L.txt";}
bool cc_saving_of(uint32_t){return false;}
void cc_save_settle(const std::filesystem::path* =nullptr){}
struct{bool saves_beside=true,mirror_beside=true;}g_cfg;
struct File{bool there=true,held=false;int64_t time=1;std::string text;};
std::mutex disk_mx;
std::map<std::string,File> disk;
const auto game=std::this_thread::get_id();
bool by_hand=false;  // the thread beside the game, worked by hand
std::atomic<int> on_game{0},on_lane{0},reads{0};
std::filesystem::file_time_type when(const std::filesystem::path& p,std::error_code& ec) noexcept {
    ++(std::this_thread::get_id()!=game||by_hand?on_lane:on_game);
    std::lock_guard lock(disk_mx);
    const auto& f=disk[p.string()];
    ec.clear();
    if(!f.there){ec=std::make_error_code(std::errc::no_such_file_or_directory);return std::filesystem::file_time_type::min();}
    return std::filesystem::file_time_type(std::filesystem::file_time_type::duration(f.time));
}
FILE* _wfopen(const char* name,const wchar_t*){
    ++reads;
    std::lock_guard lock(disk_mx);
    auto& f=disk[name];
    if(!f.there||f.held)return nullptr;
    FILE* out=tmpfile();
    fwrite(f.text.data(),1,f.text.size(),out);rewind(out);
    return out;
}
#ifdef REAL
modmee::FileLane g_disk;
#else
struct{
    std::deque<std::function<void()>> jobs;
    bool thread=true;size_t most=0;
    bool give(std::function<void()> job){
        if(!thread)return false;
        jobs.push_back(std::move(job));most=std::max(most,jobs.size());
        return true;
    }
    void work(){
        by_hand=true;
        for(;!jobs.empty();jobs.pop_front())jobs.front()();
        by_hand=false;
    }
}g_disk;
#endif
"""
plays = r"""
int says=0;  // what the file says now, in ten thousandths; -1: it is not there
void edit(int v){  // with another program
    std::lock_guard lock(disk_mx);
    auto& f=disk["J.txt"];
    f.there=v>=0;++f.time;says=v;
    char line[64];snprintf(line,sizeof line,"size 1.0\nc 2 %.4f\n",v/10000.);f.text=line;
}
int shown(){  // what the game goes by
    const auto& m=cc_mirror(PERSCHAR_JASON);
    return m.values.empty()?-1:int(lround(m.values.at(2)*10000));
}
int picture(double step=1/53.3){g_now+=step;return shown();}
#ifdef REAL
int main(int,char**){
    edit(1);assert(picture()==1);
    int seen=0,was=1;
    for(int i=0;i<40000;++i){
        if(i%900==0)edit(2+i/900);
        const int v=picture(.05);
        assert(v>=was);seen+=v!=was;was=v;  // never back to an older one
        if(i%900==899)g_disk.wait();  // (whatever else the machine does, the thread gets its turn)
    }
    g_disk.wait();
    for(int i=0;i<60;++i){picture(.05);g_disk.wait();}
    printf("real: 2000 seconds with the real thread: the game asked the disk %d times, the thread beside it %d times, %d changes by hand seen\n",on_game.load(),on_lane.load(),seen);
    assert(shown()==says&&on_game==1&&on_lane>5&&seen>5);
    g_disk.stop();
}
#else
void until_asked(){for(int i=0;i<300&&g_disk.jobs.empty();++i)picture();}  // (up to 0.42.6 there is never a question on its way)
int main(int argc,char** argv){
    const std::string w=argc>1?argv[1]:"";
    setvbuf(stdout,nullptr,_IONBF,0);
    edit(2500);
    assert(picture()==2500&&on_game==1&&reads==1);  // the first time: on the spot
    on_game=0;
    if(w=="quiet"||w=="switched-off"||w=="no-thread"){
        g_cfg.mirror_beside=w!="switched-off";g_disk.thread=w!="no-thread";
        for(int i=0;i<3198;++i){assert(picture()==2500);g_disk.work();}
        printf("%s: a minute of play, nothing changed: the game waited for the disk %d times, %d questions beside it, the file was read %d times\n",
               w.c_str(),on_game.load(),on_lane.load(),reads.load());
        assert(reads==1);
        if(w=="quiet")assert(on_game==0&&on_lane>=29&&on_lane<=31);
        else assert(on_lane==0&&on_game>=29&&on_game<=31);  // 0 = as 0.42.6
        edit(1200);
        const double t=g_now;
        while(picture()!=1200){g_disk.work();assert(g_now-t<2.1);}
    }else if(w=="slow"){
        // a disk that takes five seconds for every answer
        for(int i=0;i<3198;++i){assert(picture()==2500);if(i%266==265)g_disk.work();}
        printf("slow: a disk that takes 5 seconds: the game waited for it %d times, never more than %zu question on its way\n",on_game.load(),g_disk.most);
        assert(on_game==0&&g_disk.most==1&&on_lane>=10);
        edit(700);
        const double t=g_now;
        for(int i=0;picture()!=700;++i){if(i%266==265)g_disk.work();assert(g_now-t<12);}
    }else if(w=="hand"){
        double longest=0;
        for(int k=0;k<200;++k){
            for(int i=0;i<k*7%131;++i){picture();g_disk.work();}
            edit(3000+k);
            const double t=g_now;
            while(picture()!=3000+k){g_disk.work();assert(g_now-t<2.1);}
            longest=std::max(longest,g_now-t);
        }
        printf("hand: 200 changes by hand, each counts after %.2f seconds at most\n",longest);
        assert(on_game==0);
    }else if(w=="own"){
        // Modmee saves, or a save is loaded, while an older question is on its way: at once, and the old answer is not used
        for(int k=0;k<4;++k){
            until_asked();
            if(k&1)g_disk.work();  // the answer is there already, from before
            const int r=reads,asked=on_game;
            edit(4000+k);
            if(k&2)++g_load_over_gen;else ++g_character_revision[1];
            assert(shown()==4000+k&&reads==r+1&&on_game==asked+1);
            g_disk.work();
            for(int i=0;i<530;++i){assert(picture()==4000+k);g_disk.work();}
            assert(reads==r+1&&on_game==asked+1);
        }
        puts("own: what Modmee saves and what a load brings counts at once, an older answer changes nothing");
    }else if(w=="gone"){
        for(int k=0;k<3;++k){
            edit(-1);
            double t=g_now;
            while(picture()!=-1){g_disk.work();assert(g_now-t<2.1);}
            const int r=reads;
            for(int i=0;i<530;++i){assert(picture()==-1);g_disk.work();}
            assert(reads==r);
            edit(5000+k);t=g_now;
            while(picture()!=5000+k){g_disk.work();assert(g_now-t<2.1);}
        }
        assert(on_game==0);
        puts("gone: a file that goes away and comes back");
    }else if(w=="held"){
        edit(6000);disk["J.txt"].held=true;
        for(int i=0;i<533;++i){assert(picture()==2500);g_disk.work();}  // ten seconds: what it said last stays
        printf("held: a changed file that another program holds is tried again on the spot, %d times in ten seconds, as before\n",on_game.load());
        assert(on_game>=3&&on_game<=5);
        disk["J.txt"].held=false;
        const double t=g_now;
        while(picture()!=6000){g_disk.work();assert(g_now-t<2.1);}
        on_game=0;
        for(int i=0;i<533;++i){assert(picture()==6000);g_disk.work();}
        assert(on_game==0);  // the regular question is beside the game again
    }else if(w=="late"){
        // nobody asked for ten minutes: the answer from then is not an answer to the question now
        for(int k=0;k<2;++k){
            until_asked();
            if(k)g_disk.work();
            edit(7000+k);
            const int asked=on_game;
            assert(picture(600)==7000+k&&on_game==asked+1);
            g_disk.work();
        }
        puts("late: after a pause the file is asked on the spot");
    }else if(w=="mixed"){
        std::mt19937 rng(20261224);
        std::vector<std::pair<double,int>> was{{0,2500}};  // what the file said, and since when
        int next=0,busy=0,own=0,changes=0;
        for(int i=0;i<400000;++i){
            const unsigned e=rng()%4000;
            bool now=false;
            if(e<6){edit(e?1+next++%9000:-1);was.push_back({g_now,says});++changes;}
            else if(e==6){edit(1+next++%9000);was.push_back({g_now,says});++g_character_revision[1];now=true;++own;}
            else if(e==7){++g_load_over_gen;now=true;}
            else if(e==8&&g_disk.jobs.empty())busy=int(rng()%160);  // the thread has other work, three seconds at most
            const int v=picture(e==9?30:1/53.3);
            if(now||e==9)assert(v==says);
            bool right=false;
            for(size_t k=was.size();k--&&!right;){
                right=was[k].second==v;
                if(was[k].first<g_now-5.2)break;  // two seconds, three of other work, a picture
            }
            assert(right);
            if(busy)--busy;else g_disk.work();
        }
        printf("mixed: 400000 pictures, %d changes by hand, %d saves of Modmee's own: never older than the last question\n",changes,own);
        assert(changes>400&&own>50&&g_disk.most<=1);
    }else return 2;
}
#endif
"""
code = stand_in + mirror.replace("std::filesystem::last_write_time(", "when(") + plays
wrong = []


def build(exe, *extra):
    subprocess.run(["clang++", "-std=c++20", "-O1", *extra, "-fno-sanitize-recover=all", "-I", str(root / "source/src"), "-x", "c++", "-", "-o", str(exe), "-pthread"],
                   input=code, text=True, check=True)


def play(exe, name):
    r = subprocess.run([exe, name], text=True, capture_output=True, timeout=120)
    print(r.stdout, end="")
    if r.returncode:
        wrong.append(name)
        print(f"RED {name}: {r.stderr.strip().splitlines()[0][:300] if r.stderr.strip() else r.returncode}")


with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "mirror"
    build(exe, "-fsanitize=address,undefined")
    for name in ("quiet", "switched-off", "no-thread", "slow", "hand", "own", "gone", "held", "late", "mixed"):
        play(exe, name)
    build(exe, "-DREAL", "-fsanitize=thread")
    play(exe, "real")
if wrong:
    sys.exit("RED: " + ", ".join(wrong))
print("PASS the other one's file: with F5 closed the game never waits for the disk to hear that nothing changed; what is saved or loaded counts at once")
