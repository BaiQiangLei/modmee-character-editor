"""#51: a saved look of somebody who is not on the list of people comes back when it is chosen.

"The nearest person" puts on anybody the adult check allows, also people whose name Modmee does not know. A saved character
kept only "look ?" of them: F5 called it "?", and choosing it said "Base look unavailable" and never asked for the person.

The production code runs here over small stand-ins: the save (cc_save_to), the list (cc_slots_take), the load (cc_slot_load),
the record of a person with its adult check (person_save, person_load, src_adult) and the request for Lucia (become_tick).
The file builds on a tree without the repair too and then tells what is missing there. That the game dresses the character
in what is asked for here can only be seen in the game."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
creator, plugin, pages = ((src / n).read_text() for n in ("creator.inc", "plugin.cpp", "pages_beside.inc"))
street = (src / "street_look.inc").read_text() if (src / "street_look.inc").exists() else ""


def part(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


def line(text, start):  # one line, or nothing on a tree that does not have it
    return part(text, start, "\n") + "\n" if start in text else ""


code = r"""
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <sstream>
#include <thread>
#include <string>
#include <vector>
#include "core/body_finish.hpp"
#include "core/document.hpp"
#include "impex_fmt.h"
namespace finish = modmee::finish;
namespace fs = std::filesystem;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
using List = std::vector<Item>;
bool contains(const List& l, uint32_t h) { return std::any_of(l.begin(), l.end(), [h](const Item& i) { return i.h == h; }); }
constexpr uint32_t PERSCHAR_LUCIA = 0xD058819F, PERSCHAR_JASON = 0x072B3FF4;
constexpr int MOVEFILE_REPLACE_EXISTING = 1, MOVEFILE_WRITE_THROUGH = 8, WD_N = 39;
FILE* _wfopen(const char* p, const wchar_t* m) {
    const std::wstring w(m);
    return std::fopen(p, w == L"wbx" ? "wbx" : w == L"wb" ? "wb" : "rb");
}
int MoveFileExW(const char* a, const char* b, int flags) { return ((flags & MOVEFILE_REPLACE_EXISTING) || !fs::exists(b)) && std::rename(a, b) == 0; }
int DeleteFileW(const char* p) { return std::remove(p) == 0; }
std::string log_text;
void logf(const char* f, ...) {
    char b[800];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    log_text += std::string(b) + "\n";
}
""" + fn(plugin, "std::string trim(std::string s)") + r"""
fs::path g_dir;
double g_now = 1000;
uint32_t g_cc_who = PERSCHAR_LUCIA;
bool cc_other() { return g_cc_who != PERSCHAR_LUCIA; }
std::string g_cc_note;
constexpr uint64_t DEFAULT_SOURCE_MODEL = 0x77;
struct { bool street_looks = true, enabled = false, picked = true, picked_seen = true, source_clothes = false; uint64_t src_model = 0, head_model = 0; uint32_t src_kit = 0; } g_cfg;
std::vector<std::pair<std::string, std::string>> g_people{{"known_a", "Known A"}, {"known_b", "Known B"}};
namespace vise::game { uint64_t model_hash64(const char* s) { return std::string(s) == "known_a" ? 0xA1 : std::string(s) == "known_b" ? 0xB1 : 0; } }
const std::vector<uint64_t>& cc_people_hashes() { static const std::vector<uint64_t> h{0xA1, 0xB1}; return h; }
constexpr uint32_t INVALID_MODEL_ID = ~0u;
uint64_t unknown_model = 0;  // this game does not know it
uint32_t model_id_of(uint64_t m) { return m == unknown_model ? INVALID_MODEL_ID : static_cast<uint32_t>(m); }
// ---- the pieces: heads 1 to f, a child's f0
namespace story_body { constexpr int head = 1; int model_slot(uint32_t h) { return h < 0x10 ? head : 2; } }
namespace zt { constexpr uint32_t HEADS[] = {1, 2, 3, 4}, CHILD_ITEMS[] = {0xf0}; }
constexpr float SRC_MIN_STATURE = 1.29f;
constexpr uint64_t KID = 0x5CCCC;
float src_stature(uintptr_t) { return 0; }
bool model_adult(uint64_t) { return false; }
bool model_child(uint64_t m) { return m == KID; }
""" + fn(plugin, "bool src_adult(const std::vector<Item>& worn") + part(plugin, "struct PersonRead {", "// People the adult check refused when everyone was read") + \
    part(plugin, "bool person_load(uint64_t model, PersonRead& r", "uint64_t g_src_active = 0;") + r"""
// ---- the look worn now
List g_src_items;
enum class OlState { Off, On };
struct { OlState st = OlState::Off; uint64_t model = 0; List items; std::string label; } g_ol;
bool ol_on() { return g_ol.st == OlState::On; }
struct Asked { int kind = -1; uint64_t model = 0; std::string label; } asked;
void ol_ask(int kind, uint64_t model, const std::string& label) { asked = {kind, model, label}; }
std::map<std::string, std::string> ini;
void ini_set(const char* k, const std::string& v) { ini[k] = v; }
bool g_src_force = false;
uint64_t g_bc_head_next = 0, g_full_model = 0;
std::atomic<int> g_bc_want{-1};
""" + line(plugin, "constexpr int BC_STREET") + line(plugin, "uint64_t g_bc_street") + r"""
#define MM_SRC L"modmee_src_"
void live_cancel() {}
void live_begin(bool, bool) {}
bool bc_other() { return cc_other(); }
void become_back(const char*) {}
void full_target(uint32_t, uint64_t) {}
uint64_t lc_model() { return cc_other() ? (g_cc_who == PERSCHAR_JASON && ol_on() ? g_ol.model : 0) : (g_cfg.enabled ? g_cfg.src_model : 0); }
void lucia_request() {
""" + part(plugin, "    const int w = g_bc_want.exchange(-1);", "\n}\n") + r"""
}
// ---- F5
bool head_on() { return g_cfg.head_model != 0; }
void cc_head_pick_end() {}
void cc_pick_hold() {}
void reset_layers(uint32_t) {}
bool lc_unconfirmed() { return false; }
void lc_cancel() {}
void fc_cancel(const char*) {}
namespace body_preset {
void write(FILE*) {}
struct Line { uint64_t body = 0; };
Line parse(const char*) { return {}; }
std::string name(uint64_t) { return "?"; }
bool slot_ok(const modmee::Document&) { return true; }
}
namespace facecopy { bool face_key(const char*) { return true; } }
namespace sharing { bool backup(const fs::path&, uint32_t) { return true; } }
void cpy_write(FILE*) {}
std::string g_walk_pick = "walkstyle 0";
float g_cc_size = 1.0f;
int g_cc_warmth = 0, g_cc_skin = 12, g_cc_zone[3] = {}, g_cc_wet = 0, g_cc_marks = 0;
finish::Settings g_finish;
void hc_write(FILE*) {}
uint32_t g_cc_head = 0;
std::map<uint32_t, float> g_cc_over;
constexpr int FS_N = 1, JG_N = 1, CF_N = 1;
float g_fs_v[FS_N] = {}, g_jg_v[JG_N] = {}, g_cf_v[CF_N] = {};
struct { const char* key; } FS_CTLS[FS_N] = {{"jaw_width"}}, CF_CTLS[CF_N] = {{"tops"}};
struct { const char* key; float def; } JG_CTLS[JG_N] = {{"chest", 0.f}};
void cm_write(FILE*) {}
int su_wear_for_file() { return 0; }
void wd_write_both(FILE* f, int) { std::fprintf(f, "wear 4 0000abcd:00000000\n"); }
std::map<fs::path, modmee::Document> cc_pending_files;
FILE* cc_save_text = nullptr;
std::string cc_look_name();
std::string cc_head_name();
void street_write(FILE*);
""" + part(creator, "enum class CcPlaced", "uint32_t g_character_revision[2]{};").replace("FILE* cc_save_text", "FILE* cc_save_text_unused") + \
    fn(creator, "int cc_look_now()\n{") + fn(creator, "std::string cc_look_name()\n{") + r"""
std::string cc_head_name() { return ""; }
""" + fn(creator, "void cc_pick_person(int k)\n{") + (street or "void street_write(FILE*) {}\n") + r"""
""" + part(pages, "struct PageLines {", "#ifdef MODMEE_LOCAL_GARMENTS") + part(creator, "struct CcSlot {", "struct SlotEdit {") + r"""
std::vector<CcSlot> g_cc_slots;
fs::path cc_slot_file(int n) { return g_dir / "modmee_saved" / ("character_" + std::string(cc_other() ? "072b3ff4_" : "d058819f_") + std::to_string(n) + ".txt"); }
struct CcSlotText { int n = 0; std::string text; };
unsigned g_cc_slots_news = 0;
std::string text(const fs::path& p) { std::ifstream f(p, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
""" + fn(creator, "void cc_slots_take(const std::vector<CcSlotText>& got)") + r"""
void cc_slots_scan() {
    std::vector<CcSlotText> got;
    for (int n = 1; n <= 40; ++n) if (fs::exists(cc_slot_file(n))) got.push_back({n, text(cc_slot_file(n))});
    cc_slots_take(got);
}
constexpr int SU_STRIP_N = 8, P_SAVED = 1;
struct { int page = 0; } g_cc;
bool cc_ui3_on() { return true; }
void cc_start_name(int) {}
void tb_after_slot_save(int) {}
""" + fn(creator, "void cc_slot_new(int want = 0)") + r"""
// what a load asks of the rest of F5
int g_cc_undo_key = 0, JUNK = 0;
bool g_cc_retry_all = false;
struct Undo { std::vector<int> v{0}; int& back() { return v.back(); } } g_cc_undo;
bool cc_mark(int) { return true; }
void full_snapshot(int) {}
struct Controls { std::map<int, int> manual; };
Controls* f5_controls(int) { return nullptr; }
uintptr_t player_ptr() { return 0; }
int sk_model_of(uintptr_t) { return 0; }
void cc_slot_wardrobe(int) {}
void cc_apply_profile(const modmee::Document& d, std::string* look) {
    for (const auto& row : d.lines) {
        if (row.rfind("look ", 0) == 0) *look = trim(row.substr(5));
        unsigned long long full = 0;
        if (sscanf(row.c_str(), "full_look %llx", &full) == 1) g_full_model = full;
    }
}
""" + fn(creator, "void cc_slot_load(int n)\n{") + r"""
// ---- the script
int failed = 0;
void check(bool ok, const std::string& what) { std::printf("  %s: %s\n", ok ? "ok" : "FAILED", what.c_str()); failed += !ok; }
constexpr uint64_t STREET = 0x51111;  // not on the list
const PersonRead ANNE{STREET, 1.43f, 1.f, {{1, 7}, {0x20, 1}, {0x30, 1}}, {{5, .25f}}, true, 0x11};
const PersonRead BELL{STREET, 1.39f, 1.f, {{2, 7}, {0x21, 4}, {0x31, 2}}, {{5, .5f}}, true, 0x22};  // another one of the same model
void take(const PersonRead& r) {  // "The nearest person" (exact_pick.inc): the look goes on, the record is written
    if (cc_other()) g_ol = {OlState::On, r.model, r.items, "the person next to him"};
    else g_cfg.enabled = true, g_cfg.src_model = r.model, g_cfg.src_kit = r.kit, g_src_items = r.items;
    person_save(r);
}
void own() { g_cfg.enabled = false; g_cfg.src_model = 0; g_src_items.clear(); g_ol = {}; }
bool nobody() { return asked.kind == -1 && g_bc_want.load() == -1 && ini.empty(); }
// Chosen in Saved characters, and what the mod then does with the request: the look comes from the person's record.
void choose(int n) {
    asked = {};
    ini.clear();
    g_cc_note.clear();
    g_src_force = false;
    cc_slot_load(n);
    if (cc_other()) {
        PersonRead r;
        if (asked.kind == 2 && person_load(asked.model, r)) g_ol = {OlState::On, asked.model, r.items, asked.label};
        return;
    }
    if (g_bc_want.load() == -1) return;
    lucia_request();
    if (ini.count("enabled")) g_cfg.enabled = ini["enabled"] == "1";
    if (!ini.count("source_model")) return;
    const uint64_t m = strtoull(ini["source_model"].c_str(), nullptr, 16);
    PersonRead r;
    if (g_src_force && person_load(m ? m : DEFAULT_SOURCE_MODEL, r)) g_cfg.src_model = m, g_cfg.src_kit = r.kit, g_src_items = r.items;
}
const List& worn() { return cc_other() ? g_ol.items : g_src_items; }
std::string label(int n) { for (auto& s : g_cc_slots) if (s.n == n) return s.label; return "(none)"; }
bool says(const char* what) { return g_cc_note.find(what) != std::string::npos; }
void fresh(uint32_t who) {
    for (const wchar_t* d : {L"modmee_saved", L"modmee_people"}) { fs::remove_all(g_dir / d); fs::create_directories(g_dir / d); }
    g_cc_who = who;
    own();
    asked = {};
    ini.clear();
    g_full_model = 0;
    g_cfg.street_looks = true;
    unknown_model = 0;
    g_cc_note.clear();
}
void place(int n, const std::string& rows) { std::ofstream(cc_slot_file(n)) << "# Modmee profile 2\n" << rows << "size 1.0000\n# End Modmee profile 2\n"; cc_slots_scan(); }
int main(int, char** v) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    g_dir = v[1];
    for (const uint32_t who : {PERSCHAR_LUCIA, PERSCHAR_JASON}) {
        const std::string w = who == PERSCHAR_LUCIA ? "Lucia: " : "Jason: ";
        fresh(who);
        take(ANNE);
        cc_slot_new();
        check(text(cc_slot_file(1)).find("look ?") != std::string::npos, w + "the nearest person is saved, nobody on the list has that model");
        check(label(1).find('?') == std::string::npos && !label(1).empty(), w + "the place has a name that is not \"?\" (" + label(1) + ")");
        check(!says("could not be kept"), w + "nothing to complain about at the save");
        own();
        choose(1);
        check(worn() == ANNE.items, w + "chosen again, the person is asked for and comes back");
        check(!says("unavailable"), w + "and F5 does not call the look unavailable (" + g_cc_note + ")");
        if (who == PERSCHAR_LUCIA) check(ini["source_kit"] == "00000011" && ini["enabled"] == "1", w + "with the outfit the pieces are from, as after a restart");

        take(BELL);
        cc_slot_new();
        check(label(2) != label(1) && label(2).find('?') == std::string::npos, w + "somebody else of the same model: a second place with a name of its own (" + label(2) + ")");
        choose(1);
        check(worn() == ANNE.items, w + "the first place brings the first person, although the second was read since");
        choose(2);
        check(worn() == BELL.items, w + "and the second place the second");
        choose(2);
        check(worn() == BELL.items && !says("unavailable") && !says("without"), w + "chosen while it is worn: it stays");
        person_save(ANNE);  // the first person was asked for, but the game did not put them on: their record is there, the second is still worn
        choose(1);
        check(worn() == ANNE.items, w + "asked for again while somebody else of that model is worn: the first person comes");

        fresh(who);
        person_save(ANNE);
        place(1, "look ?\nfull_look 0000000000051111\n");
        check(label(1).find('?') == std::string::npos, w + "a place of 0.42.4 that tells the model gets a name too (" + label(1) + ")");
        choose(1);
        check(worn() == ANNE.items, w + "and comes back from the record of that model");

        fresh(who);
        place(1, "look ?\n");
        choose(1);
        check(nobody() && says("without the person") && says("save again"), w + "a place of 0.42.4 that does not tell: nobody is asked for, and F5 says what to do (" + g_cc_note + ")");

        fresh(who);
        place(1, "look ?\nlookmodel 0000000000051111 0000abcd\n");
        choose(1);
        check(nobody() && says("no record of them") && says("save again"), w + "a place from another PC: said in words, nobody asked for (" + g_cc_note + ")");

        fresh(who);
        take(ANNE);
        fs::remove(person_file(STREET));
        cc_slot_new();
        check(says("could not be kept") && says("save again") && fs::exists(cc_slot_file(1)), w + "saved without a record: the place is made, F5 says at once what is missing (" + g_cc_note + ")");
        check(label(1).find('?') == std::string::npos, w + "and it still has a name (" + label(1) + ")");

        fresh(who);
        take(ANNE);
        cc_slot_new();
        own();
        unknown_model = STREET;
        choose(1);
        check(nobody() && says("does not know them"), w + "a model this game does not have: nobody asked for (" + g_cc_note + ")");

        // Adults only: the record is checked at the save and at the load, a kept copy like any other.
        fresh(who);
        PersonRead kid{KID, 1.43f, 1.f, {{1, 7}, {0x20, 1}, {0x30, 1}}, {}, true, 0x11};
        take(kid);
        cc_slot_new();
        check(says("could not be kept") && says("child") && !says("save again"), w + "a child is never kept (" + g_cc_note + ")");
        own();
        choose(1);
        check(nobody() && worn().empty() && says("child"), w + "nor asked for (" + g_cc_note + ")");
        fresh(who);
        take(ANNE);
        cc_slot_new();
        own();
        fs::remove(person_file(STREET));
        for (auto& e : fs::directory_iterator(g_dir / "modmee_people")) {  // the kept copy, changed by hand: a child's piece, too small
            std::string t = text(e.path());
            const auto at = t.find("item 00000020");
            if (at != std::string::npos) t.replace(at, 13, "item 000000f0");
            std::ofstream(e.path()) << t;
        }
        choose(1);
        check(nobody() && worn().empty() && says("child"), w + "a kept copy with a child's piece is refused (" + g_cc_note + ")");
        check(!fs::exists(person_file(STREET)), w + "and does not stay as the record of that model");

        // Somebody on the list, and the old way.
        fresh(who);
        take({0xB1, 1.43f, 1.f, {{3, 1}, {0x20, 1}, {0x30, 1}}, {}, true, 0x33});
        cc_slot_new();
        check(label(1) == "Known B" && text(cc_slot_file(1)).find("lookmodel") == std::string::npos, w + "somebody on the list is saved as before");
        own();
        choose(1);
        check(cc_other() ? asked.model == 0xB1 : ini["source_model"] == "00000000000000b1", w + "and asked for as before");
        fresh(who);
        g_cfg.street_looks = false;
        take(ANNE);
        cc_slot_new();
        check(label(1) == "?" && text(cc_slot_file(1)).find("lookmodel") == std::string::npos, w + "street_looks=0: the file and the list of 0.42.4");
        own();
        choose(1);
        check(nobody() && says("Base look unavailable"), w + "and its words");
    }
    std::printf("%d failed\n", failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "data").mkdir()
    (t / "street.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-Wno-format-security",
                    "-I", str(src), str(t / "street.cpp"), "-o", str(t / "street")], check=True)
    subprocess.run([str(t / "street"), str(t / "data")], check=True, timeout=60)
print("PASS a saved look of somebody who is not on the list has a name and comes back, or F5 says why not")
