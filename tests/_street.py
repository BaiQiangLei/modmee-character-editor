"""Saved characters and the people they sit on (#51), for street_look.py and group_pick.py: production code over stand-ins.

Real here: the records of people with their adult check (plugin.cpp), the saves, the list and the loads of saved characters
(creator.inc), street_look.inc, the request for Lucia (become_tick), the press on a person's row (copy_modes.inc) and, on a
tree that has them, group_pick.inc with group_pick_menu.inc. Made up: the game (its people, the copies it makes, its script
threads) and what a press does in the end, which asks for the record of the model as the real code does."""
from pathlib import Path

import _sleep_in
import _slots

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
creator, plugin, pages = ((src / n).read_text() for n in ("creator.inc", "plugin.cpp", "pages_beside.inc"))
bodies, story = (src / "body_presets.inc").read_text(), (src / "story_body.inc").read_text()
npc, modes, snapshots = ((src / n).read_text() for n in ("npc_variants.inc", "copy_modes.inc", "snapshot_files.inc"))
street, group, group_menu = ((src / n).read_text() if (src / n).exists() else ""
                             for n in ("street_look.inc", "group_pick.inc", "group_pick_menu.inc"))


def part(text, start, stop):
    pos = text.index(start)
    return text[pos:text.index(stop, pos)]


def fn(text, start):
    return part(text, start, "\n}\n") + "\n}\n"


def line(text, start):  # one line, or nothing on a tree that does not have it
    return part(text, start, "\n") + "\n" if start in text else ""


def maybe(text, start, stop):  # a part, or nothing on a tree that does not have it
    return part(text, start, stop) if start in text else ""


base = r"""
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <thread>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>
#include "core/body_finish.hpp"
#include "core/document.hpp"
#include "core/npc_variant.hpp"
#include "core/snapshot.hpp"
#include "core/view.hpp"
#include "impex_fmt.h"
namespace finish = modmee::finish;
namespace fs = std::filesystem;
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
using List = std::vector<Item>;
bool contains(const List& l, uint32_t h) { return std::any_of(l.begin(), l.end(), [h](const Item& i) { return i.h == h; }); }
constexpr uint32_t PERSCHAR_LUCIA = 0xD058819F, PERSCHAR_JASON = 0x072B3FF4;
constexpr int MOVEFILE_REPLACE_EXISTING = 1, MOVEFILE_WRITE_THROUGH = 8, WD_N = 39;
std::map<std::string, int> opened;  // how often a file was read
FILE* _wfopen(const char* p, const wchar_t* m) {
    const std::wstring w(m);
    if (w == L"rb") ++opened[p];
    return std::fopen(p, w == L"wbx" ? "wbx" : w == L"wb" ? "wb" : "rb");
}
int MoveFileExW(const char* a, const char* b, int flags) { return ((flags & MOVEFILE_REPLACE_EXISTING) || !fs::exists(b)) && std::rename(a, b) == 0; }
int DeleteFileW(const char* p) { return std::remove(p) == 0; }
struct {  // the thread that writes small files beside the game: what it was given is done between two ticks
    std::vector<std::function<void()>> jobs;
    bool slow = false, gone = false;  // it is not through yet; there is none
    bool give(std::function<void()> job) {
        if (gone) return false;
        jobs.push_back(std::move(job));
        return true;
    }
    void work() { if (!slow) for (auto& job : std::exchange(jobs, {})) job(); }
} g_disk;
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
uint64_t DEFAULT_SOURCE_MODEL = 0x77;  // (the built-in person: group_pick.py makes the group hers)
struct { bool street_looks = true, save_keeps_look = true, enabled = false, picked = true, picked_seen = true, source_clothes = false; uint64_t src_model = 0, head_model = 0; uint32_t src_kit = 0;
         bool group_rows = true, head_copy_stays = true, copy_head_body = false; int copy_mode = 0; } g_cfg;
std::vector<std::pair<std::string, std::string>> g_people{{"known_a", "Known A"}, {"known_b", "Known B"}};
namespace vise::game { uint64_t model_hash64(const char* s) { return std::string(s) == "known_a" ? 0xA1 : std::string(s) == "known_b" ? 0xB1 : 0; } }
const std::vector<uint64_t>& cc_people_hashes() { static const std::vector<uint64_t> h{0xA1, 0xB1}; return h; }
namespace vise {
struct Vec3 { float x = 0, y = 0, z = 0; };
struct NativeHandle { uint64_t lo = 0, hi = 0; bool valid() const { return lo != 0; } };
}
constexpr uint32_t INVALID_MODEL_ID = ~0u;
uint64_t unknown_model = 0;  // this game does not know it
uint32_t model_id_of(uint64_t m) { return m == unknown_model ? INVALID_MODEL_ID : static_cast<uint32_t>(m); }
// ---- the pieces: heads 1 to f, a child's f0
namespace story_body { constexpr int head = 1; int model_slot(uint32_t h) { return h < 0x10 ? head : 2; } }
namespace zt { constexpr uint32_t HEADS[] = {1, 2, 3, 4}, CHILD_ITEMS[] = {0xf0}; }
constexpr float SRC_MIN_STATURE = 1.29f;
constexpr uint64_t KID = 0x5CCCC;
float src_stature(uintptr_t p);
bool model_adult(uint64_t) { return false; }
bool model_child(uint64_t m) { return m == KID; }
""" + fn(plugin, "bool src_adult(const std::vector<Item>& worn") + part(plugin, "struct PersonRead {", "// People the adult check refused when everyone was read") + \
    part(plugin, "bool person_load(uint64_t model, PersonRead& r", "uint64_t g_src_active = 0;") + \
    (fn(plugin, "void group_switch()") if group else "void group_switch() {}\nbool group_back() { return false; }\n") + r"""
// ---- the look worn now
List g_src_items;
enum class OlState { Off, Find, On, Hold, Apply, Back };
struct { OlState st = OlState::Off; uint64_t model = 0; List items; std::string label, prev_label; bool read_only = false; } g_ol;
bool ol_on() { return g_ol.st == OlState::On; }
bool ol_busy();
bool his_copy_stands = false;  // the copy his last look was read from is not deleted yet: ol_ask takes nothing meanwhile
bool ol_pick_blocked() { return ol_busy() || his_copy_stands; }
enum class Stage { Ready, WaitModel, BuildSrc } g_stage = Stage::Ready;
uint32_t g_who_played = PERSCHAR_LUCIA;
struct Asked { int kind = -1; uint64_t model = 0; std::string label; } asked;
bool busy_at_once = false;  // group_pick.py runs his look machine as well: the press itself makes it busy (ol_ask)
bool ol_busy() { return (g_ol.st != OlState::Off && g_ol.st != OlState::On) || (busy_at_once && asked.kind != -1); }
void ol_ask(int kind, uint64_t model, const std::string& label) {
    if (ol_pick_blocked()) { g_cc_note = "Still busy with the last choice: try in a moment."; return; }
    asked = {kind, model, label};
}
std::map<std::string, std::string> ini;
void ini_set(const char* k, const std::string& v) { ini[k] = v; }
bool g_src_force = false;
uint64_t g_bc_head_next = 0, g_full_model = 0, g_src_active = 0, g_head_active = 0;
uint32_t g_src_kit = 0;
std::atomic<int> g_bc_want{-1};
""" + line(plugin, "constexpr int BC_STREET") + line(plugin, "uint64_t g_bc_street") + r"""
#define MM_SRC L"modmee_src_"
void live_cancel() {}
void live_begin(bool, bool) {}
void lc_cancel();
""" + part(plugin, "struct SrcBack {", "void live_begin(") + fn(plugin, "void become_fail(const char* why)\n{") + r"""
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
""" + (line(story, "inline uint32_t (*g_bp_read)") or "uint32_t (*g_bp_read)(uint64_t) = nullptr;\n") + r"""
namespace body_preset {
struct Choice { uint32_t who = 0; uint64_t look = 0, head = 0, body = 0; uint32_t read = 0; } saved;
bool browsing = false;
uint32_t read_of(uint64_t body) { return g_bp_read && body ? g_bp_read(body) : 0; }
void match_skin(const char*) {}
""" + fn(bodies, "void write(FILE* f)\n{") + r"""
Choice parse(const char* row) {
    unsigned who = 0;
    unsigned long long l = 0, h = 0, b = 0;
    if (sscanf(row, "bodypreset %8x %16llx %16llx %16llx", &who, &l, &h, &b) != 4) return {};
    return {who, l, h, b, read_of(b)};
}
std::string name(uint64_t) { return "?"; }
bool slot_ok(const modmee::Document&) { return true; }
}
namespace facecopy { bool face_key(const char*) { return true; } }
namespace sharing { bool backup(const fs::path&, uint32_t) { return true; } }
void cpy_write(FILE*) {}
""" + _sleep_in.profile + r"""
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
""" + maybe(creator, "bool group_undo(", "const char* orig_evidence(") + r"""
std::string cc_look_name();
std::string cc_head_name();
void street_write(FILE*);
""" + part(creator, "enum class CcPlaced", "uint32_t g_character_revision[2]{};").replace("FILE* cc_save_text", "FILE* cc_save_text_unused") + \
    fn(creator, "int cc_look_now()\n{") + maybe(creator, "uint64_t cc_look_coming()\n{", "std::string cc_look_name()\n{") + \
    fn(creator, "std::string cc_look_name()\n{") + r"""
std::string cc_head_name() { return ""; }
void cc_look_after_original() {}  // tests/look_after_original.py
""" + fn(creator, "void cc_pick_person(int k)\n{") + (street or "void street_write(FILE*) {}\n") + r"""
void own_load_note() {}  // tests/saved_look_clothes.py
""" + part(pages, "struct PageLines {", "#ifdef MODMEE_LOCAL_GARMENTS") + part(creator, "struct CcSlot {", "struct SlotEdit {") + r"""
std::vector<CcSlot> g_cc_slots;
fs::path cc_slot_file(int n) { return g_dir / "modmee_saved" / ("character_" + std::string(cc_other() ? "072b3ff4_" : "d058819f_") + std::to_string(n) + ".txt"); }
""" + (part(creator, "struct CcSlotFacts {", "std::vector<CcSlotText> cc_slots_read(") if "struct CcSlotFacts {" in creator else
      "struct CcSlotText { int n = 0; std::string text; };\n") + r"""
unsigned g_cc_slots_news = 0;
std::string text(const fs::path& p) { std::ifstream f(p, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }
""" + _slots.IDLE + (fn(creator, "CcSlot cc_slot_of(const CcSlotText& t)") if "CcSlot cc_slot_of(" in creator else "") + \
    fn(creator, "void cc_slots_take(const std::vector<CcSlotText>& got)") + r"""
void cc_slots_scan() {
    std::vector<CcSlotText> got;
    for (int n = 1; n <= 40; ++n) if (fs::exists(cc_slot_file(n))) got.push_back({n, text(cc_slot_file(n))});
    cc_slots_take(got);
}
constexpr int SU_STRIP_N = 8, P_SAVED = 1;
struct { int page = 0, sel = 0; bool open = true, cmp = false; } g_cc;
bool cc_ui3_on() { return true; }
void cc_start_name(int) {}
void tb_after_slot_save(int) {}
""" + fn(creator, "void cc_slot_new(int want = 0)") + r"""
// what a load asks of the rest of F5
int g_cc_undo_key = 0, JUNK = 0;
bool g_cc_retry_all = false;
// one Undo step, as cc_snap_take writes it: who was worn, whose body, and who stood for a group of people at that step
struct Snap {
    int look = -1;
    body_preset::Choice body;
""" + ("    GroupReads group = g_group_press ? g_group_was : g_group_read;\n" if group else "") + r"""
    bool look_ok = true, group_ok = true;  // look_ok: the step brings its look back (one of a slider alone does not)
};
std::vector<Snap> g_cc_undo, g_cc_redo;
bool cc_mark(int) { g_cc_undo.push_back({cc_look_now(), body_preset::saved}); return true; }
void full_snapshot(Snap&) {}
struct Controls { std::map<int, int> manual; };
Controls* f5_controls(int) { return nullptr; }
uintptr_t player_ptr() { return 0; }
int sk_model_of(uintptr_t) { return 0; }
void cc_slot_wardrobe(int) {}
void cc_apply_profile(const modmee::Document& d, std::string* look) {
    for (const auto& row : d.lines) {
        if (row.rfind("look ", 0) == 0) *look = trim(row.substr(5));
        if (row.rfind("bodypreset ", 0) == 0) body_preset::saved = body_preset::parse(row.c_str());
        unsigned long long full = 0;
        if (sscanf(row.c_str(), "full_look %llx", &full) == 1) g_full_model = full;
    }
}
void cc_slot_cuts() {}  // tests/saved_cut.py
""" + fn(creator, "void cc_slot_load(int n)\n{") + r"""
// ---- the game: its people, the copies it makes for the mod, the script threads that run the mod
using H = vise::NativeHandle;
using DWORD = unsigned long;
bool same_h(H a, H b) { return a.valid() && a.lo == b.lo && a.hi == b.hi; }
void SetEnvironmentVariableA(const char* k, const char* v) { v ? setenv(k, v, 1) : unsetenv(k); }
DWORD GetEnvironmentVariableA(const char* k, char* out, DWORD n) {
    const char* v = getenv(k);
    if (!v || std::strlen(v) >= n) return v ? std::strlen(v) + 1 : 0;
    std::strcpy(out, v);
    return std::strlen(v);
}
namespace nat { constexpr uint64_t FREEZE_ENTITY_POSITION = 1, SET_ENTITY_INVINCIBLE = 2, SET_ENTITY_COMPLETELY_DISABLE_COL = 3; }
namespace game {
struct Person { List outfit, looks; float frame = 1.f, stature = 1.43f; int shape = 30; bool mute = false; };
std::map<std::pair<uint64_t, uint32_t>, Person> cast;                      // a model's outfit number: one whole person
std::map<uint64_t, std::vector<std::pair<uint32_t, bool>>> lists;          // the numbers the game lists for a model
struct Ped { uint64_t model = 0, hi = 1; uint32_t kit = 0; uintptr_t owner = 0; uint32_t key = 0; double dressed = 0; bool fresh = true; std::set<uint32_t> hides; };
std::map<uint64_t, Ped> peds;
uint64_t serial = 0x10;
uintptr_t script = 0;                // the script that runs the mod just now (0: none) and its thread
uint32_t thread = 0;
double arrives = .4, dresses = .3, streaming = 0;  // seconds until a copy stands there, until it is dressed, for an outfit to load
bool refuses = false;                // a request for a copy is not taken
uint32_t instead = 0;                // the game makes this number instead of the one asked for
std::vector<std::pair<uint64_t, uint32_t>> asked;
struct Late { uint64_t model; uint32_t kit; uintptr_t owner; uint32_t key; double at; };
std::vector<Late> late;              // requests nobody asks about any more: the game makes the copies all the same
std::vector<std::string> wrong;      // what must never happen
void never(const std::string& s) { if (wrong.size() < 20 && std::find(wrong.begin(), wrong.end(), s) == wrong.end()) wrong.push_back(s); }
Ped* find(H h) { const auto it = peds.find(h.lo); return it != peds.end() && it->second.hi == h.hi ? &it->second : nullptr; }
Ped& at(uintptr_t p) { return peds.at(p / 0x1000); }
bool seen(const Ped& p) { return !p.fresh && p.hides.empty(); }
const Person* person(const Ped& p) { const auto it = cast.find({p.model, p.kit}); return it == cast.end() || g_now < p.dressed ? nullptr : &it->second; }
void come() {
    std::erase_if(late, [](const Late& x) {
        if (g_now < x.at) return false;
        peds[++serial] = {x.model, 1, x.kit, x.owner, x.key, g_now + dresses, true, {}};
        return true;
    });
}
}
bool g_load_now = false, g_load_screen = false, g_wear_ok = true, g_pool_ok = true, g_shape_ok = true, g_spawn_ok = true;
uint32_t g_load_over_gen = 1;
constexpr int S_MODEL_REQUEST_RELEASE = 1;
constexpr uint64_t CC_DOLL_JASON = 0x1A;
constexpr float CC_MIN_CTL = -.5f, CC_MAX_CTL = 1.5f;
bool site_ok(int) { return true; }
std::vector<uint64_t> g_copy_models;
uint64_t banned = 0;  // refused when everyone was read
bool not_offered(uint64_t m) { return m && m == banned; }
std::vector<std::pair<uint32_t, bool>> model_outfits(uint64_t m, bool* whole = nullptr) {
    if (whole) *whole = true;
    const auto it = game::lists.find(m);
    return it == game::lists.end() ? std::vector<std::pair<uint32_t, bool>>{} : it->second;
}
bool exists(H h) { return game::find(h) != nullptr; }
uintptr_t ped_ptr_by_handle(H h) { return exists(h) ? h.lo * 0x1000 : 0; }
H entity_guid(uintptr_t p) { return {p / 0x1000, game::at(p).hi}; }
uint64_t entity_model(H h) { return game::find(h)->model; }
uint32_t equipped_outfit(H h) { return game::find(h)->kit; }
float frame_of(uintptr_t p) { const auto* x = game::person(game::at(p)); return x ? x->frame : 0; }
float src_stature(uintptr_t p) { const auto* x = p ? game::person(game::at(p)) : nullptr; return x ? x->stature : 0; }
std::vector<std::pair<uint32_t, float>> read_body(uintptr_t p) {
    std::vector<std::pair<uint32_t, float>> v;
    if (const auto* x = game::person(game::at(p))) for (int i = 1; i <= x->shape; ++i) v.emplace_back(i, .01f * float((game::at(p).kit + i) % 50));
    return v;
}
List capture(H h, bool* = nullptr) { const auto* p = game::find(h); const auto* x = p ? game::person(*p) : nullptr; return x && !x->mute ? x->outfit : List{}; }
std::map<uint32_t, List> pool;
uint32_t coll_new() { static uint32_t n = 0; pool[++n] = {}; return n; }
bool coll_valid(uint32_t c) { return pool.count(c) != 0; }
void coll_release(uint32_t c) { pool.erase(c); }
bool coll_capture(uint32_t c, H h) { const auto* x = game::person(*game::find(h)); if (x && !x->mute) pool[c] = x->outfit; return x && !x->mute; }
bool coll_capture_appearance(uint32_t c, H h) { const auto* x = game::person(*game::find(h)); if (x && !x->mute) pool[c] = x->looks; return x && !x->mute; }
List coll_items(uint32_t c, bool* whole) { *whole = true; return pool.at(c); }
bool hc_variant_ids(uintptr_t, List& ids) { ids.clear(); return true; }
struct { bool on = false; int skin = 0; } g_pe;
struct NpcEdit { uint64_t model = 0; int skin = 0; };
std::vector<NpcEdit> g_npc_edits;
uintptr_t cc_doll_ptr();
bool safe_read(uintptr_t, void* out, size_t n) { std::memset(out, 0, n); return true; }
vise::Vec3 coords_of(H) { return {10, 20, 30}; }
""" + part(npc, "namespace variants {", "struct Entry {") + r"""}  // namespace variants
""" + part(plugin, "struct SpawnTask {", "uint32_t cur_script_key(uintptr_t* thr_out);") + r"""
std::string spawn_ped(uint64_t m, vise::Vec3, float, SpawnTask& t, uint32_t kit = 0) {
    t = {};
    if (!game::script) { game::never("a copy was asked for outside a script"); return "no script"; }
    if (game::refuses) return "not now";
    game::asked.push_back({m, kit});
    t.prog = game::script, t.key = game::thread, t.active = true, t.started = g_now, t.strong = static_cast<uint32_t>(game::asked.size());
    return {};
}
int spawn_poll(SpawnTask& t, H& out, double timeout) {
    out = {};
    if (!t.active) return -1;
    if (g_now - t.started >= game::arrives) {
        const auto [m, kit] = game::asked.at(t.strong - 1);
        t.active = false;
        out = {++game::serial, 1};
        game::peds[out.lo] = {m, 1, game::instead ? game::instead : kit, t.prog, t.key, g_now + game::dresses, true, {}};
        return 1;
    }
    if (g_now - t.started > timeout) {
        const auto [m, kit] = game::asked.at(t.strong - 1);
        game::late.push_back({m, game::instead ? game::instead : kit, t.prog, t.key, t.started + game::arrives});
        t.active = false;
        return -1;
    }
    return 0;
}
bool in_owner_script(uintptr_t owner) { return owner && owner == game::script; }
uint32_t cur_script_key(uintptr_t*) { return game::thread; }
void ent_call(uint64_t native, H h, int a, int = -1) {
    game::Ped* p = game::find(h);
    if (!p) return game::never("a native was called for a body that is gone");
    if (p->owner != game::script) game::never("a body was touched from another game script than its own");
    if (native != 0x37B27ED0E86B4B03ull) return;
    if (a) p->fresh = false, p->hides.erase(game::thread);
    else p->hides.insert(game::thread);
}
bool cc_seen(H h) { const auto* p = game::find(h); return p && game::seen(*p); }
constexpr uint32_t VIS_REASON_SCRIPT = 0x48391b87u;
uintptr_t vis_part(uintptr_t p) { return p; }
bool vis_take(uintptr_t p, int, uint32_t key, uint32_t) { return game::at(p).hides.erase(key) != 0; }
struct Orphan { H h; uintptr_t owner = 0; };
std::vector<Orphan> orphans;
void cc_orphan_add(H h, uintptr_t owner, uint64_t, double, bool, uintptr_t = 0) { orphans.push_back({h, owner}); }
void orphan_tick() {  // cc_orphan_tick: from inside the script that made them
    std::erase_if(orphans, [](const Orphan& o) { return !exists(o.h) || (o.owner == game::script && game::peds.erase(o.h.lo)); });
}
void delete_ped(H& h) {
    if (auto* p = game::find(h)) { if (p->owner != game::script) game::never("a body was deleted from another game script than its own"); game::peds.erase(h.lo); }
}
std::map<std::pair<uint64_t, uint32_t>, double> holds;  // outfits asked for, and since when
int hold_outfit(uint64_t m, uint32_t kit = 0) {
    const double since = holds.emplace(std::pair{m, kit}, g_now).first->second;
    return g_now - since >= game::streaming ? 2 : g_now - since > 8.0 ? 1 : 0;
}
bool hold_known(uint64_t m, uint32_t kit) { return holds.count({m, kit}) != 0; }
void hold_drop(uint64_t m, uint32_t kit) { holds.erase({m, kit}); }
void hl_drop(uintptr_t) {}
void doll_forget(uintptr_t) {}
std::unordered_map<uintptr_t, double> g_editor_peds;
// ---- F5: its own copy, its page of people, and what is busy
struct CcDoll {
    enum St { Off, Ask, Wait, Setup, On, Gone } st = Off;
    H h{};
    uintptr_t owner = 0, ptr = 0;
    float up = 0;
    uint64_t model = 0;
    bool veiled = false, want = false;
    uint32_t want_who = 0, who = 0;
} g_doll;
uintptr_t cc_doll_ptr() { return g_doll.ptr; }
struct { bool on = true; } g_subj;
constexpr int P_PEOPLE = 2;
enum { A_NONE, A_PERSON = 5001, A_NEAREST, A_RANDOM_PERSON };
bool g_cc_head_pick = false, g_npc_browse = false, reading_everyone = false, taking_pictures = false, face_preview = false;
bool su_look_busy(bool) { return ol_busy() || g_bc_want.load() != -1; }
bool cc_people_edit() { return false; }
bool hv_on() { return reading_everyone; }
bool tb_busy() { return taking_pictures; }
bool fc_pending() { return face_preview; }
struct Face { uint64_t model = 0; bool on() const { return model != 0; } };
struct { Face face; } g_wear;
struct FcVerdict { uint64_t model = 0; uint32_t head = 0; bool ok = false; };
std::vector<FcVerdict> g_fc_verdicts;
struct CpyTake {};
std::unordered_map<uint64_t, CpyTake> g_cpy_take;
""" + part(snapshots, "bool publish_file(", "bool save_snapshot(") + fn(creator, "void cc_row(CcView& v, int kind, std::string text") + r"""
""" + part(modes, "enum CpyMode {", "// walkstyle.inc:") + line(modes, "int cpy_mode()") + line(modes, "bool cpy_both()") + line(modes, "const char* cpy_what()") + line(modes, "std::string cpy_who()") + line(modes, "std::string cpy_undo_what;") + r"""
void cc_press(const CcRow& r, int chip);
""" + (group + group_menu if group else r"""
namespace group_pick {  // a tree without the other people of a group: no rows, nothing to press
void rows(CcView&, int, uint64_t) {}
bool press(const CcRow&) { return false; }
bool esc() { return false; }
void tick() {}
}
""") + r"""
// what a press on a person's row does in the end. Each asks for the record of the model, as the real ones do.
H real_player_ped() { return {1, 1}; }
std::vector<uintptr_t> g_near_skip;
uint64_t g_near_skip_model = 0;
H beside{};  // the person of the world next to the player
bool nearest_person(H, uintptr_t& p, H& h, uint64_t& m, float& d) {
    if (!exists(beside)) return false;
    h = beside, p = ped_ptr_by_handle(h), m = entity_model(h), d = 1;
    return true;
}
void fc_checked_forget(uint64_t) {}
int fc_person_index(uint64_t m) { for (size_t i = 0; i < cc_people_hashes().size(); ++i) if (cc_people_hashes()[i] == m) return static_cast<int>(i); return -1; }
""" + fn(plugin, "bool person_known(") + fn(modes, "std::string cpy_donor(const CcRow& r, PersonRead& donor, std::string& name)\n{") + r"""
bool g_wd_slots_done = true, g_wd_extra_done = true;
std::map<int, PersonRead> copied;  // by mode: whose part it was
bool part_of(const CcRow& r, int mode) {
    PersonRead donor;
    std::string name;
    if (const std::string why = cpy_donor(r, donor, name); !why.empty()) { g_cc_note = why; return false; }
    cc_mark(0);
    copied[mode] = donor;
    return true;
}
size_t cpy_steps() { if (g_cc_undo.size() >= 60) g_cc_undo.erase(g_cc_undo.begin()); return g_cc_undo.size(); }
void cpy_everything(const CcRow& r) { cc_mark(0); if (r.act == A_PERSON) cc_pick_person(r.arg); }
void walk_copy_person(const CcRow& r, bool with_look) { if (!with_look) part_of(r, CPY_WALK); }
void lc_staged() {}
void cpy_clothes(const CcRow& r) { part_of(r, CPY_CLOTHES); }
void cpy_put_kinds(const PersonRead& donor, const std::string&, int mode) { cc_mark(0); copied[mode] = donor; }
bool body_refused = false;  // the body's own check says no after all
void cpy_body(const CcRow& r) {
    if (body_refused) { g_cc_note = "That body cannot be used."; return; }
    if (part_of(r, CPY_BODY)) body_preset::saved = {g_cc_who, 0, 0, copied[CPY_BODY].model, body_preset::read_of(copied[CPY_BODY].model)};
}
void cpy_head(const CcRow& r) { if (part_of(r, CPY_HEAD)) g_wear.face = {copied[CPY_HEAD].model}; }
void cpy_head_body(const CcRow& r) {  // "Their body too" (copy_modes.py runs the real one): both or none, one Undo step
    if (body_refused) { g_cc_note = "That body cannot be used."; return; }
    if (!part_of(r, CPY_BODY)) return;
    copied[CPY_HEAD] = copied[CPY_BODY];
    body_preset::saved = {g_cc_who, 0, 0, copied[CPY_BODY].model, body_preset::read_of(copied[CPY_BODY].model)};
    g_wear.face = {copied[CPY_HEAD].model};
}
""" + fn(modes, "void cpy_press_person(const CcRow& r)\n{") + r"""
void cc_press(const CcRow& r, int) {
    if (group_pick::press(r)) return;
    if (r.act == A_PERSON || r.act == A_NEAREST) cpy_press_person(r);
}
CcView people_page() {  // the entries, and the rows of a group under one of them (creator.inc)
    CcView v;
    for (size_t i = 0; i < g_people.size(); ++i) {
        cc_row(v, 6, g_people[i].second, A_PERSON, static_cast<int>(i));
        group_pick::rows(v, static_cast<int>(i), cc_people_hashes()[i]);
    }
    return v;
}
"""
