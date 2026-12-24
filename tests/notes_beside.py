"""Two small files that were still written inside a picture are written beside the game (0.42.6, notes_beside).

The logs of 23 December name single long steps. "original", 37.6 ms at the start and 8.2 ms after a load, stands at the very
moment at which what Lucia or Jason wore before the mod's first change was written to its file. "imported garments", 19.0 ms
once, is the step in which a garment with its own picture went on: 16 ms of it lie before the game had the picture, and there
stands the note for the next start (written, read back, renamed), which has to be on the disk before the first step.

The production code of both runs here (orig.inc, garment_picture.inc). Counted: what the script thread itself writes, tick by
tick, by the system's own count for that thread. And whatever the disk does, the note is there before the game gets the
picture, no note stays that would count a game as crashed, and the outfit file is the one of 0.42.5 or stays as it was.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
src = root / 'source/src'
orig, picture, plugin, stream = ((src / n).read_text() for n in ('orig.inc', 'garment_picture.inc', 'plugin.cpp', 'characters/trial_stream.inc'))
new = 'g_cfg.notes_beside' in orig and 'g_cfg.notes_beside' in picture


def cut(text, start, end, inclusive=False):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j + (len(end) if inclusive else 0)]


code = ('#define NEW %d\n' % new) + r'''
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#include "core/file_lane.hpp"
#include "garment_studio/gs_util.hpp"
#define CORE_VERSION "9.9.9"
namespace fs = std::filesystem;
int wrong = 0;
void check(bool ok, const std::string& what) { printf("%s %s\n", ok ? "PASS" : "FAIL", what.c_str()); wrong += !ok; }
// ---- the disk: what this thread wrote so far, as the system counts it
const std::thread::id script = std::this_thread::get_id();
std::atomic<bool> full{false};
FILE* _wfopen(const char* p, const wchar_t* m) { return full && *m == L'w' ? fopen("/dev/full", "wb") : fopen(p, *m == L'w' ? "wb" : "rb"); }
long long written()
{
    char t[512] = {};
    FILE* f = fopen("/proc/thread-self/io", "r");
    if (!f || !fread(t, 1, sizeof t - 1, f)) { printf("FAIL no /proc/thread-self/io here\n"); exit(1); }
    fclose(f);
    long long r = 0, w = 0;
    sscanf(t, "rchar: %lld\nwchar: %lld", &r, &w);
    return w;
}
std::string slurp(const fs::path& p) { std::ifstream f(p, std::ios::binary); return {std::istreambuf_iterator<char>(f), {}}; }
void write(const fs::path& p, const std::string& s) { fs::create_directories(p.parent_path()); std::ofstream(p, std::ios::binary) << s; }
// ---- the program
struct { bool garment_picture = true, notes_beside = true; } g_cfg;
std::unique_ptr<modmee::FileLane> g_lane = std::make_unique<modmee::FileLane>();
#define g_disk (*g_lane)
fs::path g_dir;
double g_now = 100;
std::vector<std::string> g_log;
void logf(const char* f, ...) { char b[1200]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_log.push_back(b); }
int said(const std::string& s) { return int(std::count_if(g_log.begin(), g_log.end(), [&](const std::string& l) { return l.find(s) != std::string::npos; })); }
constexpr uint32_t PERSCHAR_LUCIA = 0xd058819f, PERSCHAR_JASON = 0x072b3ff4;
constexpr uint64_t CC_DOLL_JASON = 77;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
namespace vise {
struct NativeHandle { bool valid() const { return true; } };
struct NativeCall { bool return_bool() const { return false; } };
}
bool call(uint64_t, vise::NativeCall&) { return false; }
namespace story_body { int inspect(const std::vector<Item>&) { return 1; } bool own(uint32_t, int) { return true; } }
uint32_t g_who_played = PERSCHAR_LUCIA;
struct { bool on = false; } g_subj;
struct { bool open = false; } g_cc;
bool who_fresh() { return true; }
uintptr_t real_player_ptr() { return 1; }
vise::NativeHandle real_player_ped() { return {}; }
uint64_t g_lucia_model = 5;
uint64_t sk_model_of(uintptr_t) { return g_who_played == PERSCHAR_JASON ? CC_DOLL_JASON : g_lucia_model; }
std::vector<Item> g_worn;
std::vector<Item> capture(vise::NativeHandle) { return g_worn; }
bool ol_clothing(uint32_t h) { return h > 5; }
const char* orig_dirty(uint32_t, const std::vector<Item>&) { return nullptr; }
''' + cut(orig, 'struct OrigKeep {', '// Why nothing can be taken as "before"') + cut(orig, '// "before": the played story character, calm for 3 looks', '// The way back asked for in the editor') + \
    cut(plugin, 'std::string trim(std::string s)\n', '\n}\n', True) + cut(stream, 'std::vector<std::string> sc_split(', '\n}\n', True) + r'''
namespace garment_name { struct Look { uint64_t picture = 0, normal = 0, material = 0, palette = 0; }; constexpr uint64_t PAINTED = 9; }
namespace iris_live { std::string utf8(const fs::path& p) { return p.string(); } namespace pool { bool g_fault = false; } }
namespace garment_picture {
using garment_name::Look;
constexpr uint64_t BLACK = 1, FLAT = 2, CLOTH = 3;
bool g_off = false;
std::string g_off_why;
fs::path folder() { return g_dir / "modmee_garments/live/pictures"; }
struct Note { uint64_t size = 1; uint64_t key() const { return 42; } };
struct Checked { bool ok = true; std::string why; Note note; fs::path file; };
Checked check(const fs::path&) { return {}; }
bool abi(std::string&) { return true; }
bool known(uint32_t, uint64_t) { return true; }
int g_mounts = 0;
std::string g_at_mount;  // what the note said when the game got the picture
bool mount(const fs::path&, const Note&, std::string&) { ++g_mounts, g_at_mount = slurp(folder() / "trying.txt"); return true; }
bool name_in(uint64_t, uint64_t, std::string&) { return true; }
''' + cut(picture, '// ---- the latch (header)', '// ---- what a worn piece really draws') + cut(picture, '// ---- all of it. donors:', '}  // namespace garment_picture') + r'''
#if !NEW
bool noted(const std::string&) { return true; }
void over() { seen_on(); }
#endif
}
#if !NEW
void orig_saved() {}
#endif
namespace gp = garment_picture;

fs::path lucia() { return g_dir / "modmee_original_lucia.txt"; }
fs::path jason() { return g_dir / "modmee_original_jason.txt"; }
fs::path note() { return gp::folder() / "trying.txt"; }
fs::path g_at;
// a new start of the game; keep: in the same folder
void world(bool keep = false)
{
    static int n = 0;
    g_lane->stop(), g_lane = std::make_unique<modmee::FileLane>();
    if (!keep) g_dir = g_at / std::to_string(++n), fs::create_directories(g_dir);
    g_cfg = {}, g_orig_l = {}, g_orig_j = {}, g_log.clear(), g_cc.open = false, full = false;
    gp::g_latch = 0, gp::g_ended_there = 0, gp::g_tried_at = 0, gp::g_mounts = 0, gp::g_at_mount.clear(), gp::g_off = false;
#if NEW
    g_orig_saving.clear(), gp::g_noting.reset();
#endif
    g_now += 100;
}
// the disk is busy until `go`
struct Busy {
    std::shared_ptr<std::atomic<bool>> go = std::make_shared<std::atomic<bool>>(false);
    Busy() { g_disk.give([go = go] { while (!*go) std::this_thread::sleep_for(std::chrono::milliseconds(1)); }); }
    ~Busy() { *go = true; }
};
long long g_most = 0;  // the most the script thread wrote in one tick
template <class F> void tick(F&& f)
{
    const long long a = written();
    g_now += 0.02;
    orig_saved();
    orig_watch();
    gp::tick();
    f();
    g_most = std::max(g_most, written() - a);
}
void ticks(int n) { while (n-- > 0) tick([] {}); }
std::vector<Item> outfit(uint32_t from) { std::vector<Item> v; for (uint32_t i = 0; i < 24; ++i) v.push_back({from + i, i % 3}); return v; }
std::string list(const char* tag, const std::vector<Item>& v)
{
    std::string s = tag;
    char b[40];
    for (const auto& i : v) snprintf(b, sizeof b, " %08x:%08x", i.h, i.v), s += b;
    return s + "\n";
}
std::string head(const char* who) { return std::string("# Modmee: ") + who + " as the game had them, for \"Back to the original\" (delete this file to have it taken again)\n"; }
// one Wear, asked tick by tick as world_tick does: the ticks until the game got the picture, 0: not within 1000
int wear(const std::string& label, int at_most = 1000)
{
    const int before = gp::g_mounts;
    for (int i = 1; i <= at_most; ++i) {
        tick([&] {
            garment_name::Look look;
            std::string why;
            if (gp::noted(label)) gp::ready("kit", label, 1, look, why);
        });
        if (gp::g_mounts != before) return i;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return 0;
}
int main(int, char** v)
{
    setvbuf(stdout, nullptr, _IOLBF, 0);
    g_at = v[1];
    const auto a = outfit(0x1000), b = outfit(0x2000), c = outfit(0x3000);
    // ---- what they wore before
    world(), g_most = 0, g_worn = a, g_who_played = PERSCHAR_LUCIA;
    ticks(400);
    g_disk.wait();
    check(slurp(lucia()) == head("Lucia") + list("before", a) && !fs::exists(jason()) && !fs::exists(lucia().string() + ".tmp"), "Lucia's outfit is in her file, in the words of 0.42.5");
    check(!g_most, "no tick wrote any of it itself (the most: " + std::to_string(g_most) + " bytes)");
    check(said("Lucia before the mod's first change kept - 24 pieces") == 1 && !said("could not be written"), "said once");
    {
        Busy disk;  // F5 is opened on her while the disk has other work: two outfits in a row
        g_cc.open = true, g_most = 0;
        tick([&] { orig_fresh(PERSCHAR_LUCIA, b); });
        tick([&] { orig_fresh(PERSCHAR_LUCIA, c); });
        tick([&] { orig_fresh(PERSCHAR_JASON, b); });
        if (NEW) check(slurp(lucia()) == head("Lucia") + list("before", a), "the disk is busy: the game goes on, the file is still the one before");
    }
    g_disk.wait(), ticks(3);
    check(slurp(lucia()) == head("Lucia") + list("before", a) + list("default", c) && slurp(jason()) == head("Jason") + list("default", b), "the last one given is the one that stays, each of the two has their own file");
    check(!g_most, "opening F5 wrote none of it itself (the most: " + std::to_string(g_most) + " bytes)");
    tick([&] { orig_fresh(PERSCHAR_LUCIA, c); });
    check(!said("could not be written"), "nothing refused");
    // the next start reads it back
    world(true), g_most = 0, ticks(400), g_disk.wait();
    check(g_orig_l.before == a && g_orig_l.deflt == c && !said("before the mod's first change kept"), "the next start reads both lists and takes nothing again");
    // the disk is full, or half of the file was written: the file stays, it is said once
    full = true, g_cc.open = true;
    tick([&] { orig_fresh(PERSCHAR_LUCIA, b); });
    g_disk.wait(), ticks(400);
    check(slurp(lucia()) == head("Lucia") + list("before", a) + list("default", c) && g_orig_l.deflt == b, "a full disk: the file before stays whole, the outfit is kept for this session");
    check(said("could not be written (kept for this session only)") == 1, "a full disk is said, once");
    full = false;
    // the game ends right after
    world(), g_cc.open = true;
    {
        auto disk = std::make_unique<Busy>();
        tick([&] { orig_fresh(PERSCHAR_JASON, a); });
        disk.reset();
        g_disk.stop();  // core_shutdown
    }
    check(slurp(jason()) == head("Jason") + list("default", a), "the game ends right after: the file is whole");
    tick([&] { orig_fresh(PERSCHAR_JASON, b); });
    check(slurp(jason()) == head("Jason") + list("default", b), "no lane any more: written on the spot");
    g_cc.open = false, g_worn.clear();

    // ---- the note
    const std::string one = "9.9.9\nDenim jacket\n1\n";
    world(), g_most = 0;
    int n = wear("Denim jacket");
    check(n && gp::g_at_mount == one, "the note is on the disk before the game gets the picture");
    check(!g_most, "no tick wrote the note itself (the most: " + std::to_string(g_most) + " bytes)");
    check(slurp(note()) == one, "it stands until the garment was seen on");
    ticks(620);
    check(!fs::exists(note()), "nobody looks: it goes 12 s later");
    n = wear("Hat");
    check(n && gp::g_at_mount == "9.9.9\nHat\n1\n" && wear("Coat") == 1 && gp::g_at_mount == "9.9.9\nHat\n1\n", "the next garment has its own; one more while it stands goes on at once, as before");
    gp::seen_on();
    check(!fs::exists(note()), "seen on: it is gone");
#if NEW
    {   // a disk with other work
        world();
        auto disk = std::make_unique<Busy>();
        check(!wear("Denim jacket", 60) && !gp::g_mounts && !fs::exists(note()), "the disk is busy for 60 ticks: the garment waits, the game goes on");
        disk.reset();
        check(wear("Denim jacket") && gp::g_at_mount == one, "then it goes on, the note first");
        // one that takes longer than 10 s: as 0.42.5, the step waits for the disk; never without the note
        world();
        disk = std::make_unique<Busy>();
        tick([&] { check(!gp::noted("Denim jacket"), "asked for"); });
        g_now += 10.1;
        std::thread later([&] { std::this_thread::sleep_for(std::chrono::milliseconds(50)); disk->go->store(true); });
        check(wear("Denim jacket", 1) == 1 && gp::g_at_mount == one, "over 10 s: that step waits for the disk itself, the note is there first");
        later.join();
        // the game ends while the note is on its way: nothing stays that would count as a crash
        world();
        disk = std::make_unique<Busy>();
        tick([&] { gp::noted("Denim jacket"); });
        disk->go->store(true);
        gp::over(), g_disk.stop();
        check(!fs::exists(note()) && !gp::g_mounts, "the game ends while the note is on its way: no note stays");
        // the garment is given up after its note was asked for
        world();
        tick([&] { gp::noted("Denim jacket"); });
        g_disk.wait(), ticks(1);
        check(fs::exists(note()), "(given up: its note was written)");
        ticks(620);
        check(!fs::exists(note()) && gp::g_latch == 1, "given up: its note goes 12 s later");
        // another garment's look ends while a note is on its way: it does not take that one away
        world();
        disk = std::make_unique<Busy>();
        tick([&] { gp::noted("Denim jacket"); });
        gp::seen_on();
        disk.reset();
        check(wear("Denim jacket") && gp::g_at_mount == one, "somebody else's garment was seen on in between: the note is still there first");
    }
#endif
    // the disk refuses: the garment goes on all the same, said once; the next Wear asks again
    world(), write(g_dir / "modmee_garments/live/pictures", "a file where the folder should be");
    check(wear("Denim jacket") && gp::g_at_mount.empty() && said("the note for the next start could not be written") == 1, "the disk refuses the note: said once, the garment goes on as before");
    fs::remove(g_dir / "modmee_garments/live/pictures");
    check(wear("Denim jacket") && gp::g_at_mount == one, "the next Wear writes it again");
    // the count over two games that ended there
    world(true);
    check(wear("Boots") && gp::g_at_mount == "9.9.9\nBoots\n2\n" && said("Tried once more") == 1, "the game ended there: the second note says so");
    world(true), g_most = 0;
    check(!wear("Boots", 20) && said("ended twice in a row") == 1 && slurp(note()) == "9.9.9\nBoots\n2\n" && !g_most, "twice in a row: no more pictures, no other note");
    // switched off
    for (const int how : {0, 1}) {
        world(), g_cfg.garment_picture = how, g_cfg.notes_beside = false;
        check(how ? wear("Denim jacket") == 1 && gp::g_at_mount == one : !wear("Denim jacket", 5) && !fs::exists(note()), how ? "notes_beside=0: in one step, as 0.42.5" : "garment_picture=0: no note");
    }
    world(), g_cfg.garment_picture = false;
    check(!wear("Denim jacket", 5) && !fs::exists(note()), "garment_picture=0, notes_beside=1: no note either");
    world(), g_disk.stop();
    check(wear("Denim jacket") == 1 && gp::g_at_mount == one, "no lane: in one step, as 0.42.5");
    world(), g_cfg.notes_beside = false, g_cc.open = false, g_worn = a;
    ticks(400);
    check(slurp(g_who_played == PERSCHAR_LUCIA ? lucia() : jason()) == head("Lucia") + list("before", a), "notes_beside=0: the outfit is written in its step, the same file");
    g_lane->stop();
    if (wrong) { printf("%d failed\n", wrong); return 1; }
    puts("PASS notes_beside: the outfit before the first change and the note of a garment are written beside the game");
}
'''
with TemporaryDirectory(prefix='modmee-notes-') as folder:
    exe = Path(folder) / 'notes_beside'
    # without the check of virtual tables: it writes 16 bytes into a pipe of its own to look at one, and those would be counted
    subprocess.run(['clang++', '-std=c++20', '-O1', '-w', '-fsanitize=address,undefined', '-fno-sanitize=vptr', '-fno-sanitize-recover=all', '-pthread', '-I', src, '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    (Path(folder) / 'at').mkdir()
    raise SystemExit(subprocess.run([exe, Path(folder) / 'at'], timeout=120).returncode)
