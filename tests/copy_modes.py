"""Copy modes (12-15): the F5 People page's one Copy choice - no game needed.

Part 1 reads the sources: the chip row and its wiring (help line, lit mode, per-row subtitles, on-now marks, Back to the
original on top), the old controls gone from the page, every mode's route, the named Undo, the ini switch, the open/close
log. Part 2 builds the real copy_modes.inc (and the CpyFrom lines of creator.inc) with stand-ins for the game and the
wardrobe and runs every mode on Lucia and Jason: what each copy takes and leaves, what it takes off, adults only, the
nearest person, the own rows, the subtitles and the on-now marks."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from _group import stand_in

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "src"
results = []


def check(name, ok, why=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - " + why), flush=True)


def read(name):
    p = SRC / name
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def between(text, start, end):
    a = text.find(start)
    if a < 0:
        return None
    b = text.find(end, a + len(start))
    return text[a:b] if b > 0 else None


creator, plugin, body, face_ui, cm, wear = (read(n) for n in
                                            ("creator.inc", "plugin.cpp", "body_presets.inc", "face_copy_ui.inc", "copy_modes.inc", "wear.inc"))

# ---- Part 1: the sources
people = between(creator, "    } else if (g_cc.page == P_PEOPLE) {", "    } else if (g_cc.page == P_PELOOK && g_pe.on) {") or ""
check("copy_modes.inc exists and creator.inc includes it after Copy face (it uses the face, the clothes and the body paths)",
      cm and creator.find('#include "copy_modes.inc"') > creator.find('#include "face_copy_ui.inc"') > 0, "not included")
check("the seven modes, in the owner's order: Everything | Clothes | Body | Head | Hair | Makeup & tattoos | Walk (walkstyle 12-15)",
      'CPY_CHIPS = "Everything|Clothes|Body|Head|Hair|Makeup & tattoos|Walk"' in cm, "chip labels changed")
check("the People page shows the Copy pills (a row of choices: all six visible, the chosen one lit)",
      "cc_row(v, 5, CPY_CHIPS, A_COPY_MODE, 0, cc_flags(CPY_N, mode))" in people, "no chip row")
order = [people.find(s) for s in ('"Back to the original "', "cc_row(v, 5, CPY_CHIPS", "cc_row(v, 4, cpy_help())", "cc_row(v, 4, cpy_now_line())",
                                  "A_SEARCH", "A_NEAREST", "A_PERSON")]
check("layout: Back to the original on top, then the pills, the help line, the on-now line, search, nearest, people",
      all(x > 0 for x in order) and order == sorted(order), f"order {order}")
check("the old controls are gone from the page (Their clothes too, the rows' clothes / face buttons, Experimental head from)",
      people and not any(s in people for s in ("Their clothes too", "Experimental - head from", "copyClothes", "copyFace", "A_LOOK_CLOTHES", "A_HEADFROM")),
      "an old control is still built")
check("each person row's subtitle says what the mode takes from them, or which of their parts are on now",
      "cpy_row_on(m, now)" in people and "cpy_take_text(mode, i, budget)" in people, "subtitles not per mode")
check("the character's own part has a row in every mode (Everything: their own look)", 'who + "\'s own " + OWN[mode]' in people, "no own row")
check("the mode press: the pills set it (chip or Left/Right), remembered in modmee.ini copy_mode",
      "case A_COPY_MODE:" in creator and "cpy_set_mode(chip)" in creator and 'ini_set("copy_mode"' in cm, "no mode press")
check("modmee.ini copy_mode is read (0..6, 6 = Walk) and copy_any_sex (GUESS) defaults off",
      re.search(r'k == "copy_mode"\) c\.copy_mode = std::clamp\(atoi\(v\.c_str\(\)\), 0, 6\)', plugin) is not None and "bool copy_any_sex = false;" in plugin
      and "copy_any_sex=0" in plugin, "ini keys missing")
person_case = between(creator, "    case A_PERSON:\n", "    case A_LOOK_CLOTHES:") or ""
check("a person row and The nearest person go through the mode (cpy_press_person)",
      "cpy_press_person(r)" in person_case and "case A_NEAREST:" in creator and creator.count("cpy_press_person(") >= 3, "not dispatched")
check("Everything = the whole-look path with their clothes (lc_arm + cc_pick_person, look_clothes on)",
      all(s in (between(cm, "void cpy_everything(", "\n}\n") or "") for s in ("lc_arm(r.arg)", "cc_pick_person(r.arg)", 'ini_set("look_clothes", "1")', "live_begin(")),
      "Everything does not bring the clothes")
check("Clothes = test10's Copy clothes (lc_put with the person's whole outfit)",
      "lc_put(donor.model, name, &donor.items)" in cm, "not lc_put")
check("Body = the body preset machine straight from the row (donor + check + commit, same sex unless copy_any_sex)",
      all(s in (between(body, "std::string take(uint64_t m", "\n}\n") or "") for s in ("donor(m, sex, b)", "check(id, fresh)", "commit(id)", "copy_any_sex")),
      "no body take")
check("Head = Copy face kept at once (fc_person_donor + fc_begin + fc_keep); Lucia's whole look: its head-from path",
      all(s in (between(cm, "void cpy_head(", "\n}\n") or "") for s in ("fc_person_donor(r, d)", "fc_begin(", "fc_keep(", "cc_pick_head(r.arg)")),
      "no head route")
check("Hair = kinds 31-35 (hairstyle, hair colour, beard, beard/brow colour, eyebrows); Makeup & tattoos = 36-38",
      "CPY_HAIR_KINDS[] = {31, 32, 33, 34, 35}" in cm and "CPY_MAKEUP_KINDS[] = {36, 37, 38}" in cm, "kinds changed")
check("adults only: every donor is a person record through the adults-only check (person_load / src_adult / model_child)",
      all(s in (between(cm, "std::string cpy_donor(", "\n}\n") or "") for s in ("person_load(m, donor, &why)", "src_adult(", "model_child(")),
      "a donor is not checked")
press = between(creator, "void cc_press(const CcRow& r, int chip)", "\n}\n") or ""
check("Clothes / Hair / Makeup copies and their own rows are one Undo step (cc_press), named",
      "cpy_wd_mode(cpy_mode())" in press and "A_OWN" in press and "g_cc_undo.back().what = cpy_undo_what" in press, "no undo step")
undo = between(creator, "void cc_undo(bool redo)", "\nCcSnap g_cc_cmp_keep;") or ""
check("Undo / Redo name the copy they undo ('Undone: Alicia's clothes')", '"Undone: " + what' in undo and "to.back().what = from.back().what" in undo,
      "undo note not named")
check("the whole look's Undo step is named and resets whose parts (lc_tick)",
      "s.prior->what = g_people[pk].second + \"'s whole look and clothes\"" in creator and "g_cpy_from = {};  // copy modes: the whole look's" in creator,
      "lc_tick not updated")
check("whose parts are saved with the character (copyfrom lines) and put back by Undo (CcSnap::cmf)",
      "cpy_write(f);  // copy modes" in creator and "cpy_read_from(line)" in creator and "g_cpy_from = s.cmf;" in creator, "not saved")
check("F5 open and close log whose parts are on (beside the dress_v2 'match:' lines)",
      'cpy_log(g_cc.open ? "at the open" : "at the close")' in creator, "no open/close log")
# 0.42.6: "Their body too" under Copy > Head
NEW = "bool cpy_both()" in cm
check("'Their body too' stands under Copy > Head, is off by default, read from modmee.ini and in the template",
      'if (mode == CPY_HEAD)\n                cc_row(v, 7, "Their body too\\x1f" "Off|On", A_COPY_HEAD_BODY, 0, cc_flags(2, g_cfg.copy_head_body ? 1 : 0));' in people
      and "case A_COPY_HEAD_BODY:" in creator and "cpy_both_press(chip);" in creator and "bool copy_head_body = false;" in plugin
      and '"copy_head_body=0\\n"' in plugin and 'k == "copy_head_body") c.copy_head_body = on;' in plugin, "no such row or key")
check("the seven pills stay as they are (an eighth would cut the words of the others)", people.count("CPY_CHIPS") == 1 and "CPY_N, mode" in people, "the pills changed")
check("copy_any_sex applies only to Body and never to Head",
      "copy_any_sex" not in face_ui and "!body || d.sex != body" in face_ui and "g_cfg.copy_any_sex" in body
      and "wd_sex_of_model(g_cfg.head_model) == sex" in plugin and "wd_sex_of_model(m) != bsex" in creator,
      "head compatibility check missing")

# ---- Part 2: the real copy_modes.inc with stand-ins
CPP = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>
struct Item { uint32_t h = 0, v = 0; bool operator==(const Item&) const = default; };
std::string trim(std::string s) { while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back(); size_t a = 0; while (a < s.size() && s[a] == ' ') ++a; return s.substr(a); }
@@CMFROM@@
double g_now = 100;
std::vector<std::string> g_log;
void logf(const char* fmt, ...) { char b[2048]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); g_log.push_back(b); }
bool logged(const char* s) { for (auto& l : g_log) if (l.find(s) != std::string::npos) return true; return false; }
constexpr uint32_t PERSCHAR_LUCIA = 0xD058819Fu, PERSCHAR_JASON = 0x072B3FF4u;
constexpr uint64_t CC_DOLL_JASON = 0xFBF1DAE41545B75Dull;
struct Cfg { int copy_mode = 0; bool copy_any_sex = false, look_clothes = false, copy_height = false, copy_head_body = false, body_keeps_face = true, shape_goes_too = true, head_copy_stays = true, own_head_back = true; int body_align = 1, skin_match = 1, skin_match_gain = 100; } g_cfg;
std::map<std::string, std::string> g_ini;
void ini_set(const char* k, const std::string& v) { g_ini[k] = v; }
uint32_t g_cc_who = PERSCHAR_LUCIA;
std::string g_cc_note;
struct { bool on = false; } g_pe;
bool cc_people_edit() { return false; }
bool cc_other() { return g_cc_who != PERSCHAR_LUCIA; }
enum { A_NONE, A_PERSON, A_NEAREST, A_OWN, A_RANDOM_PERSON };
struct CcRow { std::string text, value; int kind = 0, act = A_NONE, arg = 0; };
struct CcSnap { std::string what; bool hm_step = false, entire = false; int key = 0; };
std::vector<CcSnap> g_cc_undo;
bool cc_mark(int key)  // (creator.inc: the list holds 60 steps)
{
    g_cc_undo.push_back({});
    g_cc_undo.back().key = key;
    if (g_cc_undo.size() > 60) g_cc_undo.erase(g_cc_undo.begin());
    return true;
}
void cc_touch() {}
std::map<uint32_t, float> g_cc_over;
constexpr float CC_MIN_CTL = -1.0f, CC_MAX_CTL = 1.0f, CC_MIN_SIZE = 0.942f, CC_MAX_SIZE = 1.25f;
float g_cc_size = 0;
float cc_size_floor() { return g_cc_who == PERSCHAR_JASON ? 1.f : CC_MIN_SIZE; }  // (Jason never gets smaller than he is)
int g_cc_zone[3] = {0, 0, 0};
@@CCNAMES@@
// values of a person's record: two of the body, one of the body that was never read, three of the head and neck
constexpr uint32_t BELLY = 0xefc858c0u, CHEST = 0xfbc18785u, BREASTS = 0x377b0101u, HEAD_SIZE = 0x9c978205u, NECK = 0x334633c1u, TOOTH = 0x89c3f665u;
// the people list: Alicia (woman), Andy (man), Kid (a child: refused), Nora (no record yet), Bea (woman, bald, no makeup)
std::vector<std::pair<std::string, std::string>> g_people = {{"a_f_alicia", "Alicia"}, {"a_m_andy", "Andy"}, {"a_f_kid", "Kid"}, {"a_f_nora", "Nora"}, {"a_f_bea", "Bea"}};
namespace vise {
struct NativeHandle { int id = 0; bool valid() const { return id != 0; } };
namespace game { uint64_t model_hash64(const char* s) { uint64_t h = 1469598103934665603ull; for (; *s; ++s) h = (h ^ uint8_t(*s)) * 1099511628211ull; return h; } }
}
const std::vector<uint64_t>& cc_people_hashes() { static std::vector<uint64_t> h; if (h.empty()) for (auto& p : g_people) h.push_back(vise::game::model_hash64(p.first.c_str())); return h; }
uint64_t M(int i) { return cc_people_hashes()[i]; }
int fc_person_index(uint64_t m) { const auto& h = cc_people_hashes(); for (size_t i = 0; i < h.size(); ++i) if (h[i] == m) return int(i); return -1; }
std::string cc_person_tags(int i) { return g_people[i].first[2] == 'f' ? "woman" : "man"; }
struct CcPerson { std::string words; int sex; };
CcPerson cc_person(int i) { return {cc_person_tags(i), g_people[i].first[2] == 'f' ? 1 : 2}; }
int wd_sex_of_model(uint64_t m) { const int i = fc_person_index(m); return i < 0 ? 0 : g_people[i].first[2] == 'f' ? 1 : 2; }
int wd_body_sex() { return g_cc_who == PERSCHAR_JASON ? 2 : 1; }
// pieces
enum : uint32_t { HAIR_A = 0x100, HCOL_A = 0x101, BROW_A = 0x102, BCOL_A = 0x103, MAKEUP_A = 0x104, TAT_1 = 0x105, TAT_2 = 0x106,
                  SHIRT_A = 0x107, PANTS_A = 0x108, NECK_A = 0x109, BEARD_D = 0x10A, NAILS_L = 0x10B, HAIR_D = 0x10C, BROW_D = 0x10D,
                  NPC_HAIR = 0x10E, ODD_TAT = 0x10F, HEAD_A = 0x200, BODY_U = 0x201, BODY_L = 0x202, KIDTOP = 0x203, MAKEUP_L = 0x204 };
namespace zt {
constexpr uint32_t CHILD_ITEMS[] = {KIDTOP}, HEADS[] = {HEAD_A}, BARE_LAYERS[] = {0xFFFF0}, PUBIC[] = {0xFFFF1};
}
template <size_t N> bool in(const uint32_t (&a)[N], uint32_t h) { return std::binary_search(a, a + N, h); }
bool is_body_mesh(uint32_t h) { return h == BODY_U || h == BODY_L; }
constexpr uint32_t WD_BASE = 0x44E21C90u;
namespace wd { struct Piece { uint32_t h; int cat; uint8_t sex; }; }
const wd::Piece PIECES[] = {{HAIR_A, 31, 0}, {HCOL_A, 32, 0}, {BROW_A, 35, 0}, {BCOL_A, 34, 0}, {MAKEUP_A, 36, 0}, {TAT_1, 38, 0}, {TAT_2, 38, 0},
                            {SHIRT_A, 0, 0}, {PANTS_A, 10, 0}, {NECK_A, 22, 0}, {BEARD_D, 33, 1}, {NAILS_L, 37, 0}, {HAIR_D, 31, 0}, {BROW_D, 35, 0},
                            {MAKEUP_L, 36, 0}};
const wd::Piece* wd_piece_of_item(uint32_t h) { for (auto& p : PIECES) if (p.h == h) return &p; return nullptr; }
inline bool wd_fits_sex(uint8_t piece_sex, int sex) { return piece_sex == 0 || sex == 0 || (sex == 2 && piece_sex == 1) || (sex == 1 && piece_sex == 2); }
bool wd_fits(const wd::Piece& p, int sex) { return wd_fits_sex(p.sex, sex); }
bool wd_usable(const wd::Piece&) { return true; }
struct WdExtra { uint32_t h = 0, v = 0; int kind = -1; uint8_t sex = 0; uint64_t model = 0; };
std::vector<WdExtra> g_extras;
const WdExtra* wd_extra(uint32_t h) { for (auto& x : g_extras) if (x.h == h) return &x; return nullptr; }
bool g_v2 = true;
bool dv2_on() { return g_v2; }
int dv2_kind_any(uint32_t h) { return h == ODD_TAT ? 38 : -1; }
int g_extra_adds = 0;
int dv2_extra_add(uint32_t h, uint32_t v, uint64_t model, int kind, const std::string&) { ++g_extra_adds; g_extras.push_back({h, v, kind, 0, model}); return int(g_extras.size()) - 1; }
@@WDKINDS@@
@@PAGES@@
constexpr int SU_OUTFIT_PAGES[] = {3, 4};
bool su_outfit_kind(int k) { for (int pg : SU_OUTFIT_PAGES) for (int x : WD_PAGES[pg].kinds) if (x == k) return true; return false; }
struct Face { uint64_t model = 0; std::string name; bool on() const { return model != 0; } };
struct WearSet {
    std::map<int, std::vector<Item>> kinds;
    std::vector<Item> tattoo_off;
    Face face;
    bool has(int k) const { return kinds.count(k) != 0; }
    void forget(int k) { if (k == 38) tattoo_off.clear(); kinds.erase(k); }
} g_wear;
WearSet& wd_cur() { return g_wear; }
bool wd_item_in(const std::vector<Item>& v, uint32_t h) { return std::any_of(v.begin(), v.end(), [&](const Item& x) { return x.h == h; }); }
std::vector<Item> g_wd_seen;
int kind_of(uint32_t h) { if (auto* p = wd_piece_of_item(h)) return p->cat; if (auto* x = wd_extra(h)) return x->kind; return -1; }
std::vector<Item> wd_worn_in(const std::vector<Item>& cur, int k) { std::vector<Item> o; for (auto& i : cur) if (kind_of(i.h) == k) o.push_back(i); return o; }
void su_put(WearSet& w, int k, std::vector<Item> v) { if (v.empty() && !wd_can_none(k)) return; if (k == 38) w.tattoo_off.clear(); w.kinds[k] = std::move(v); }
void su_prev_back(const char*) {}
void wd_sex_sync() {}
int g_changes = 0;
void wd_changed(const std::string& note) { ++g_changes; g_cc_note = note; }
struct HcCol { bool on = false; };
struct HcSpec { HcCol t[3]; bool any() const { for (auto& c : t) if (c.on) return true; return false; } } g_cc_hair;
bool g_wd_slots_done = true, g_wd_extra_done = true;
bool busy=false;
bool ol_busy() { return busy; }
bool ol_pick_blocked() { return busy; }
std::atomic<int> g_bc_want{-1};
// the other paths the modes use (their own tests cover them): what was asked is recorded
std::vector<std::string> g_calls;
void lc_cancel() {}
void lc_staged() {}
bool unconfirmed=true;
bool lc_unconfirmed(){return unconfirmed;}
uint32_t g_load_over_gen=1;
int g_cc_undo_key=0;
void full_snapshot(CcSnap& s){s.entire=true;}
void lc_arm(int k) { g_calls.push_back("lc_arm " + std::to_string(k)); }
void lc_put(uint64_t model, const std::string& name, const std::vector<Item>* outfit)
{
    g_calls.push_back("lc_put " + name);
    for (const auto& i : *outfit) if (kind_of(i.h) >= 0 && su_outfit_kind(kind_of(i.h))) su_put(g_wear, kind_of(i.h), {i});
    (void)model;
}
void cc_pick_person(int k) { g_calls.push_back("cc_pick_person " + std::to_string(k)); }
void live_begin(bool jason, bool editor) { g_calls.push_back(std::string("live_begin ") + (jason ? "jason" : "lucia") + (editor ? " editor" : "")); }
void cc_pick_head(int k) { g_calls.push_back("cc_pick_head " + std::to_string(k)); }
void cc_head_off() { g_calls.push_back("cc_head_off"); }
void cc_head_pick_end() {}
int g_look = -1, g_head = -1;
int cc_look_now() { return g_look; }
int cc_head_now() { return g_head; }
uint64_t g_full_model = 0;
bool fc_resting() { return false; }
bool fc_on_looks() { return false; }
namespace body_preset {
struct Choice { uint32_t who = 0; uint64_t look = 0, head = 0, body = 0; uint32_t read = 0; };
uint32_t stands = 0;  // who stands for the group now (#51; 0: the model's own record)
uint32_t read_of(uint64_t m) { return m ? stands : 0; }
Choice saved;
constexpr uint64_t original = ~uint64_t(0);
std::string name(uint64_t m) { const int i = fc_person_index(m); return i >= 0 ? g_people[i].second : "Lucia"; }
void select(Choice c) { saved = c; }
void drop() { if (saved.body) select({}); }  // (its shape with it: tests/shape_goes_too.py)
uint64_t head_now = 0;  // the head worn: a choice is one body under one head
bool refuse = false;    // (a case: the body cannot go on)
std::string take(uint64_t m, const std::string& who)
{
    if (refuse) return who + "'s body cannot go on now.";
    if (wd_sex_of_model(m) != wd_body_sex() && !g_cfg.copy_any_sex) return who + " is of the other sex";
    if (saved.who == g_cc_who && saved.body == m && saved.head == head_now && saved.read == read_of(m)) return "Lucia has " + who + "'s body already.";  // (the real one: saved == id)
    cc_mark(-31);
    saved = {g_cc_who, 0, head_now, m, read_of(m)};
    g_calls.push_back("body take " + who);
    return {};
}
bool fits_own(uint64_t m) { return wd_sex_of_model(m) == wd_body_sex(); }
std::string take_own() { if (!saved.body) return "own already"; cc_mark(-31); saved = {}; g_calls.push_back("body own"); return {}; }
// bodysteal (body_presets.inc; tests/bodysteal.py runs the real ones): a man's controls on Lucia are halved here so the
// test sees they went through shape_for; match_skin records the call and sets a mark
bool cross_of(uint64_t m) { return m && wd_sex_of_model(m) != wd_body_sex(); }
std::vector<std::pair<uint32_t, float>> shape_for(uint64_t m, const std::vector<std::pair<uint32_t, float>>& d)
{
    if (!cross_of(m) || !g_cfg.body_align) return d;
    std::vector<std::pair<uint32_t, float>> o;
    for (auto [id, v] : d) o.push_back({id, v / 2});
    return o;
}
std::string match_skin(const char* why) { g_calls.push_back(std::string("skin ") + why); g_cc_zone[1] = g_cfg.skin_match == 1 ? -7 : 0; return g_cfg.skin_match ? "Skin: matched." : ""; }
void own_shape(uint64_t m) { g_calls.push_back("own shape " + name(m)); }
std::string worn_line() { return "; worn by the F5 copy: body test"; }  // bodyback (tests/bodyback.py runs the real one)
std::string wornNote;
void rematch() { g_calls.push_back("rematch"); }
}
uint32_t group_read_of(uint64_t m) { return body_preset::read_of(m); }  // (plugin.cpp)
// Copy face stand-ins: the donor and the preview
struct FcDonor { std::string title; uint64_t model = 0; };
struct { bool on = false; std::string name; uint64_t model = 0; } g_fc;
uint64_t g_near = 0;
bool head_unread = false;  // (a case: a head that no record is known of)
std::string fc_person_donor(const CcRow& r, FcDonor& d)
{
    if (r.act == A_NEAREST && g_near) {
        if (g_near == M(2)) return "Only adults' faces can be copied.";
        d.title = "The nearest person", d.model = g_near;
        return {};
    }
    if (r.act != A_PERSON) return "nearest: not in this test";
    if (head_unread) return "Nobody has read " + g_people[r.arg].second + "'s head yet.";
    const uint64_t m = M(r.arg);
    if (r.arg == 2) return "Only adults' faces can be copied.";
    d.title = g_people[r.arg].second, d.model = m;
    return {};
}
std::string fc_refusal(const FcDonor& d, bool& on)  // (the checks of fc_begin; tests/face_copy.py runs the real ones)
{
    on = false;
    if (wd_sex_of_model(d.model) != wd_body_sex()) return d.title + ": other sex. Nothing changed.";
    on = g_wear.face.model == d.model;
    return on ? "Lucia has " + d.title + "'s face already." : std::string();
}
void fc_begin(FcDonor d)
{
    bool on = false;
    if (const std::string why = fc_refusal(d, on); !why.empty()) { g_cc_note = why; return; }
    g_fc.on = true, g_fc.name = d.title, g_fc.model = d.model;
    g_cc_note = "Previewing ... the neck may show a seam.";
}
bool fc_pending() { return g_fc.on; }
void fc_cancel(const char*, bool = false) { g_fc = {}; }
void fc_keep(uint64_t = 0, bool at_once = false) { if (at_once && !g_cfg.head_copy_stays) return; cc_mark(-99); g_wear.face = {g_fc.model, g_fc.name}; g_fc = {}; }
std::string fc_head_bones_note(const std::string&) { return {}; }  // head_bones (face_copy_ui.inc; tests/headsteal.py runs the real one)
void fc_restore() { cc_mark(-98); g_wear.face = {}; }
void fc_checked_forget(uint64_t) {}
// the person records and the nearest person
struct PersonRead { uint64_t model = 0; float stature = 0, frame = 0; std::vector<Item> items; std::vector<std::pair<uint32_t, float>> dofs; bool sure = false; uint32_t kit = 0; };
std::map<uint64_t, std::vector<Item>> g_records;
std::vector<std::pair<uint32_t, float>> g_more_dofs;  // (a case adds values to Alicia's record)
bool person_load(uint64_t m, PersonRead& r, std::string* why = nullptr)
{
    r = {};
    if (m == M(2)) { if (why) *why = "not an adult"; return false; }
    const auto it = g_records.find(m);
    if (it == g_records.end()) return false;
    r.model = m, r.items = it->second;
    if (m == M(0)) r.dofs = {{BELLY, 0.5f}, {HEAD_SIZE, 0.31234f}, {CHEST, 9.f}, {BREASTS, NAN}, {NECK, -0.4f}, {TOOTH, 0.12f}}, r.frame = 1.03f;
    if (m == M(0)) r.dofs.insert(r.dofs.end(), g_more_dofs.begin(), g_more_dofs.end());
    if (m == M(4)) r.frame = 0.97f;  // Bea: a height, no body controls read
    if (m == M(1)) r.dofs = {{BELLY, 0.8f}, {HEAD_SIZE, 0.7f}}, r.frame = 1.1f;  // Andy (a man): bodysteal cross-sex checks
    return true;
}
bool person_known(uint64_t m) { return g_records.count(m) != 0; }
void person_save(const PersonRead& r) { g_records[r.model] = r.items; }
int storySex(uint64_t) { return 0; }
@@HEIGHT@@
float src_stature(uintptr_t) { return 1.7f; }
float frame_of(uintptr_t) { return 1.f; }
bool model_child(uint64_t m) { return m == M(2); }
bool src_adult(const std::vector<Item>&, uintptr_t, uint64_t m, std::string& why) { if (m == M(2)) { why = "child"; return false; } return true; }
std::vector<uintptr_t> g_near_skip;
uint64_t g_near_skip_model = 0;
uintptr_t cc_doll_ptr() { return 0; }
vise::NativeHandle real_player_ped() { return {1}; }
bool nearest_person(vise::NativeHandle, uintptr_t& p, vise::NativeHandle& g, uint64_t& m, float& d) { if (!g_near) return false; p = 77, g = {7}, m = g_near, d = 2; return true; }
std::vector<Item> g_near_items;
std::vector<Item> capture(vise::NativeHandle) { return g_near_items; }
uint32_t equipped_outfit(vise::NativeHandle) { return 0x31979dc0u; }
// walkstyle.inc (12-15): the Walk chip's and Everything's walk copy, the own walk back (recorded)
std::vector<std::string> g_walk_calls;
void walk_copy_person(const CcRow& r, bool with_look) { g_walk_calls.push_back((with_look ? "look+walk " : "walk ") + r.text); }
void walk_own_press() { g_walk_calls.push_back("own walk"); }
std::string walk_take_text(uint64_t) { return "walk, run and jump like them"; }
@@GROUP@@#include "copy_modes.inc"
@@NO_OWN_HEAD@@
int pass_n = 0, fail_n = 0;
void expect(bool ok, const char* what) { ok ? ++pass_n : ++fail_n; printf("%s %s\n", ok ? "ok  " : "FAIL", what); }
CcRow person(int i) { CcRow r; r.act = A_PERSON; r.arg = i; r.text = g_people[i].second; return r; }
CcRow nearest() { CcRow r; r.act = A_NEAREST; r.text = "The nearest person"; return r; }
void fresh(uint32_t who)
{
    g_cc_who = who, g_wear = {}, g_cpy_from = {}, g_cc_undo.clear(), g_cc_over.clear(), g_calls.clear(), g_cc_note.clear(), g_look = g_head = -1;
    g_full_model = 0, body_preset::saved = {}, g_fc = {}, g_wd_seen.clear(), g_cc_hair = {}, g_cfg.copy_any_sex = false, g_near = 0;
    g_cc_size = 0, g_cfg.copy_height = g_cfg.copy_head_body = false, body_preset::refuse = head_unread = false, body_preset::head_now = 0;
}
bool has_call(const std::string& s) { return std::find(g_calls.begin(), g_calls.end(), s) != g_calls.end(); }
std::vector<Item> kind(int k) { return g_wear.has(k) ? g_wear.kinds.at(k) : std::vector<Item>{{0xDEAD, 0}}; }

int main()
{
    // Alicia: hair, colour, brows, makeup, two tattoos, clothes, a necklace, her head and body parts (never copied as
    // a part), a tattoo no table knows (dress_v2: its own entry); Andy: a beard; Bea: no hair piece, no makeup
    g_records[M(0)] = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {HAIR_A, 3}, {HCOL_A, 2}, {BROW_A, 0}, {BCOL_A, 0}, {MAKEUP_A, 1}, {TAT_1, 0}, {TAT_2, 0},
                       {SHIRT_A, 4}, {PANTS_A, 0}, {NECK_A, 0}, {ODD_TAT, 0}};
    g_records[M(1)] = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {HAIR_A, 0}, {BEARD_D, 2}, {BROW_A, 0}, {SHIRT_A, 0}};
    g_records[M(4)] = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {SHIRT_A, 0}};

    // the mode: six of them, set by a pill (chip index) or Left/Right (chip -1: the next), remembered in the ini
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = 0;
    cpy_set_mode(4);
    expect(cpy_mode() == CPY_HAIR && g_ini["copy_mode"] == "4", "a pill sets the mode and writes copy_mode to the ini");
    cpy_set_mode(-1);
    expect(cpy_mode() == CPY_MAKEUP, "Left/Right (no chip) goes to the next mode");
    cpy_set_mode(-1);
    expect(cpy_mode() == CPY_WALK && g_ini["copy_mode"] == "6", "... then Walk (walkstyle)");
    cpy_set_mode(-1);
    expect(cpy_mode() == CPY_ALL, "... and round to Everything");
    g_cfg.copy_mode = 9;
    expect(cpy_mode() == CPY_WALK, "a bad ini value is clamped");
    for (int m = 0; m < CPY_N; ++m) {
        g_cfg.copy_mode = m;
        const std::string h = cpy_help();
        const char* want[CPY_N] = {"whole look", "clothes", "body", "head and face", "hairstyle", "makeup, nails and tattoos", "walks, runs and jumps"};
        expect(h.rfind("Click a person:", 0) == 0 && h.find(want[m]) != std::string::npos, "the help line says what a click does in each mode");
    }

    // Everything: the whole-look path with their clothes (look_clothes switched on), the nearest one through its own path
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_ALL, g_cfg.look_clothes = false;
    cpy_press_person(person(0));
    expect(has_call("lc_arm 0") && has_call("cc_pick_person 0") && g_cfg.look_clothes && g_ini["look_clothes"] == "1",
           "Everything: their look and clothes (lc_arm + cc_pick_person, look_clothes on)");
    body_preset::saved = {PERSCHAR_LUCIA, 0, 0, M(4)};
    cpy_press_person(person(0));
    expect(!body_preset::saved.body, "Everything: a body copied before comes off (their body comes with the look)");
    g_calls.clear();
    cpy_press_person(nearest());
    expect(has_call("live_begin lucia editor"), "Everything: the nearest person through the live pick");

    // Two rapid whole-look clicks must only arm one transaction, including the walk.
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_ALL;
    cpy_press_person(person(0));
    const auto calls = g_calls, walks = g_walk_calls;
    busy = true;
    cpy_press_person(person(0));
    cpy_press_person(person(1));
    cpy_press_person(nearest());
    expect(g_calls == calls && g_walk_calls == walks, "A busy whole look keeps the first choice and walk");
    busy = false;
    cpy_press_person(person(1));
    expect(has_call("lc_arm 1"), "The next choice is accepted after completion");

    // Clothes: Copy clothes (lc_put) with the whole outfit; whose clothes are recorded and marked
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_CLOTHES;
    cpy_press_person(person(0));
    expect(has_call("lc_put Alicia") && kind(0) == std::vector<Item>{{SHIRT_A, 4}} && kind(22) == std::vector<Item>{{NECK_A, 0}},
           "Clothes: their clothes and accessories (lc_put with their outfit)");
    expect(!g_wear.has(31) && !g_wear.has(36) && !g_wear.has(38) && !g_wear.face.on() && !body_preset::saved.body,
           "Clothes: no hair, makeup, tattoos, head or body of theirs");
    expect(g_cpy_from.part[0].model == M(0) && cpy_undo_what == "Alicia's clothes", "Clothes: whose they are, and the Undo step's name");
    {
        const CpyNow n = cpy_now();
        expect(n.clothes_t == "Alicia's" && n.head_t == "her own" && cpy_row_on(M(0), n) == "clothes on now", "Clothes: the on-now line and Alicia's row say so");
        g_wear.kinds[0] = {{PANTS_A, 0}};
        expect(cpy_now().clothes_t == "Alicia's, changed since", "a piece changed afterwards: 'changed since'");
        g_wear.kinds.clear();
        expect(cpy_now().clothes_t == "her own" && cpy_row_on(M(0), cpy_now()).empty(), "every copied kind given back: her own again, no mark");
    }
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_CLOTHES;
    cpy_press_person(person(3));
    expect(!g_cc_note.empty() && g_cc_note.find("No checked record") != std::string::npos && g_wear.kinds.empty(), "Clothes: no record - says so, nothing changes");
    cpy_press_person(person(2));
    expect(g_wear.kinds.empty() && g_calls.empty(), "Clothes: a child is refused (adults only)");

    // Hair: hairstyle, colour, brows (+ colour) of theirs; a beard they do not have comes off; the any-colour goes off
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_HAIR;
    g_wd_seen = {{BEARD_D, 1}, {HAIR_D, 0}, {BROW_D, 0}, {SHIRT_A, 0}};
    g_cc_hair.t[0].on = true;
    cpy_press_person(person(0));
    expect(kind(31) == std::vector<Item>{{HAIR_A, 3}} && kind(32) == std::vector<Item>{{HCOL_A, 2}} && kind(35) == std::vector<Item>{{BROW_A, WD_BASE}} &&
           kind(34) == std::vector<Item>{{BCOL_A, WD_BASE}}, "Hair: hairstyle, hair colour, eyebrows and brow colour, with their variants (Jason gets Alicia's)");
    expect(g_wear.has(33) && g_wear.kinds.at(33).empty(), "Hair: they have no beard - his comes off");
    expect(!g_wear.has(0) && !g_wear.has(36) && !g_wear.has(38) && !g_wear.face.on(), "Hair: no clothes, makeup, tattoos or head");
    expect(!g_cc_hair.any(), "Hair: the 'any colour' override goes off (their colour shows)");
    expect(g_cpy_from.part[1].model == M(0) && cpy_undo_what == "Alicia's hair" && logged("copy modes: hair from Alicia"), "Hair: recorded, named, logged");
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_HAIR;
    g_wd_seen = {{HAIR_D, 0}, {BROW_D, 0}};
    cpy_press_person(person(1));
    expect(g_wear.has(33) && kind(33) == std::vector<Item>{{BEARD_D, 2}}, "Hair: a man's beard goes on Lucia (dress_v2=1: anyone wears anything, GUESS T-CM6)");
    g_v2 = false;
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_HAIR;
    cpy_press_person(person(1));
    expect(!g_wear.has(33) && kind(31) == std::vector<Item>{{HAIR_A, WD_BASE}}, "Hair: dress_v2=0 - a man's beard is not put on her, the rest is");
    g_v2 = true;
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_HAIR;
    g_wd_seen = {{HAIR_D, 0}};
    cpy_press_person(person(4));
    expect(!g_wear.has(31) && g_changes >= 0 && g_cc_note.find("Nothing changed") != std::string::npos, "Hair: a person with no hair piece - her own stays, nothing changes");

    // Makeup & tattoos: makeup, tattoos (also one no table knows: its own entry), nails off when they have none
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_MAKEUP;
    g_wd_seen = {{NAILS_L, 0}, {MAKEUP_L, 0}, {HAIR_D, 0}};
    g_extra_adds = 0;
    cpy_press_person(person(0));
    expect(kind(36) == std::vector<Item>{{MAKEUP_A, 1}} && kind(38).size() == 3 && g_extra_adds == 1, "Makeup: their makeup and all three tattoos");
    expect(g_wear.has(37) && g_wear.kinds.at(37).empty(), "Makeup: they wear no nail polish - hers comes off");
    expect(!g_wear.has(31) && !g_wear.has(0), "Makeup: no hair or clothes");
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_MAKEUP;
    g_wd_seen = {{MAKEUP_L, 0}};
    cpy_press_person(person(4));
    expect(g_wear.has(36) && g_wear.kinds.at(36).empty() && !g_wear.has(38), "Makeup: a clean face - hers comes off, no tattoo kind touched she does not wear");

    // Body: the body preset machine, same sex (copy_any_sex: GUESS), one named Undo step
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_BODY;
    cpy_press_person(person(0));
    expect(body_preset::saved.body == M(0) && has_call("body take Alicia") && !g_cc_undo.empty() && g_cc_undo.back().what == "Alicia's body",
           "Body: Alicia's body on Lucia, one Undo step named");
    expect(g_wear.kinds.empty() && !g_wear.face.on(), "Body: her head, hair and clothes stay");
    expect(g_cc_over.count(BELLY) && g_cc_over[BELLY] == 0.5f && g_cc_over.count(CHEST) && g_cc_over[CHEST] == CC_MAX_CTL && !g_cc_over.count(BREASTS),
           "Body: Alicia's body controls become the sliders (clamped, NaN left out), body shape regression");
    expect(g_cc_undo.size() == 1, "Body: the shape rides in the same Undo step");
    // 0.42.5 (#140): the record's list holds the shape of the person's head too, and that stays with the person
    expect(g_cc_over.size() == 2 && !g_cc_over.count(HEAD_SIZE) && !g_cc_over.count(NECK) && !g_cc_over.count(TOOTH) && logged("2 of their body controls") &&
           logged("3 values that are not the body's left out"), "Body: Alicia's head size, neck and teeth stay hers, Lucia's face keeps its own shape");
    {
        // a character saved by 0.42.4 with Alicia's body: all of her values among the sliders (four decimals in the file), and
        // one the player had moved on the head
        const uint32_t mine = 0x5ebebbe7u;
        const auto old_file = [&] { g_cc_over = {{BELLY, 0.5f}, {CHEST, CC_MAX_CTL}, {HEAD_SIZE, 0.3123f}, {NECK, -0.4f}, {TOOTH, 0.12f}, {mine, 0.25f}}; };
        old_file(), g_cc_undo.clear(), g_log.clear();
        cpy_press_person(person(0));
        expect(g_cc_over == std::map<uint32_t, float>{{BELLY, 0.5f}, {CHEST, CC_MAX_CTL}, {mine, 0.25f}} && g_cc_undo.size() == 1 &&
               g_cc_undo.back().what == "Lucia's own head shape" && g_cc_note.find("own head shape is back") != std::string::npos && body_preset::saved.body == M(0),
               "Body: the same person clicked again takes the head's values of an older version off, the body and the player's own slider stay (one Undo step)");
        cpy_press_person(person(0));
        expect(g_cc_undo.size() == 1 && g_cc_note.find("already") != std::string::npos, "... and only once: after that the body is simply on already");
        // the same after another head or look was put on meanwhile: the body goes on again, and the head's values off with the
        // same click (up to 0.42.5 it took a second one)
        old_file(), g_cc_undo.clear(), g_log.clear(), body_preset::head_now = 5;
        cpy_press_person(person(0));
        expect(g_cc_over == std::map<uint32_t, float>{{BELLY, 0.5f}, {CHEST, CC_MAX_CTL}, {mine, 0.25f}} && g_cc_undo.size() == 1 && body_preset::saved.body == M(0) &&
               g_cc_undo.back().what == "Alicia's body" && g_cc_note.find("own head shape is back too") != std::string::npos,
               "Body: the same person after another head: body on, the head's values of an older version off, one click and one Undo step");
        old_file(), g_cc_undo.clear(), body_preset::head_now = 6, g_cfg.shape_goes_too = false;
        cpy_press_person(person(0));
        expect(g_cc_over.size() == 6 && g_cc_over.count(TOOTH) && g_cc_note.find("own head shape") == std::string::npos, "shape_goes_too=0: a second click, as in 0.42.5");
        cpy_press_person(person(0));
        expect(g_cc_over.size() == 3 && g_cc_note.find("own head shape is back") != std::string::npos, "... which takes them off");
        g_cfg.shape_goes_too = true;
        // another body after it: nothing of Alicia's is left, the new one's shape is not read yet
        old_file(), g_cc_undo.clear();
        cpy_press_person(person(4));
        expect(g_cc_over == std::map<uint32_t, float>{{mine, 0.25f}} && body_preset::saved.body == M(4) && g_cc_undo.size() == 1,
               "Body: another person's body takes the shape of the one before with it, in the same Undo step");
        // body_keeps_face=0: as 0.42.4
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_BODY, g_cfg.body_keeps_face = false;
        cpy_press_person(person(0));
        expect(g_cc_over.size() == 5 && g_cc_over.count(HEAD_SIZE) && g_cc_over.count(NECK) && g_cc_over.count(TOOTH), "body_keeps_face=0: all of the list, as in 0.42.4");
        cpy_press_person(person(0));
        expect(g_cc_over.size() == 5 && g_cc_note.find("already") != std::string::npos, "body_keeps_face=0: the same person again changes nothing");
        g_cfg.body_keeps_face = true;
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_BODY;
        cpy_press_person(person(0));
    }
    {   // six values without a name in F5 (the upper back and arm, as measured in pull request #139): a body always brought them
        constexpr uint32_t BACK[] = {0x1187f132u, 0x19810841u, 0x3acf6854u, 0x4afd8355u, 0x7e6cea33u, 0xd1bfe59bu}, NOBODY = 0x0badf00du;
        const auto all_six = [&] { return std::all_of(std::begin(BACK), std::end(BACK), [](uint32_t id) { return g_cc_over.count(id) && g_cc_over[id] == 0.25f; }); };
        for (uint32_t id : BACK) g_more_dofs.push_back({id, 0.25f});
        g_more_dofs.push_back({NOBODY, 0.25f});
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_BODY;
        cpy_press_person(person(0));
        expect(all_six() && g_cc_over.size() == 8 && !g_cc_over.count(NOBODY), "Body: the six values of the upper back and arm come along, as before; one nobody knows does not");
        g_cc_over[HEAD_SIZE] = 0.3123f;  // (from a copy of 0.42.4)
        cpy_press_person(person(0));
        expect(all_six() && g_cc_over.size() == 8 && !g_cc_over.count(HEAD_SIZE), "... and they stay when the head's values of an older version come off");
        g_more_dofs.clear();
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_BODY;
        cpy_press_person(person(0));
    }
    {   // the Undo list holds 60 steps: a full one keeps its length with every new step, and a copy still knows its own
        const auto full = [&](uint32_t who, int mode) {
            fresh(who);
            g_cfg.copy_mode = mode;
            for (int i = 0; i < 70; ++i) cc_mark(100 + i), g_cc_undo.back().what = "step " + std::to_string(i);
        };
        full(PERSCHAR_JASON, CPY_HEAD);
        cpy_press_person(person(1));
        expect(g_cc_undo.size() == 60 && g_cc_undo.back().what == "Andy's head" && has_call("skin head of Andy"), "60 steps to undo: a copied head is matched to the skin all the same");
        cpy_own();
        expect(g_cc_undo.size() == 60 && g_cc_undo.back().what == "Jason's own head back" && has_call("skin own head back"), "... and so is the own head");
        full(PERSCHAR_JASON, CPY_HEAD);
        cpy_press_person(person(2));
        expect(g_cc_undo.back().what == "step 69" && !has_call("skin head of Kid"), "... a refused head makes no step and matches nothing");
        full(PERSCHAR_LUCIA, CPY_BODY);
        cpy_press_person(person(0));
        expect(g_cc_undo.size() == 60 && g_cc_undo.back().what == "Alicia's body" && g_cc_undo[58].what == "step 69", "... a copied body takes one step, not two");
        g_cfg.head_copy_stays = false;
        full(PERSCHAR_LUCIA, CPY_BODY);
        cpy_press_person(person(0));
        expect(g_cc_undo.size() == 60 && g_cc_undo.back().what == "Alicia's body" && g_cc_undo[58].what.empty(), "head_copy_stays=0: two steps, as in 0.42.4");
        g_cfg.head_copy_stays = true;
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_BODY;
        cpy_press_person(person(0));
    }
    cpy_press_person(person(1));
    expect(body_preset::saved.body == M(0) && g_cc_note.find("other sex") != std::string::npos, "Body: a man's body refused on Lucia (copy_any_sex=0)");
    g_cfg.copy_any_sex = true;
    cpy_press_person(person(1));
    expect(body_preset::saved.body == M(1), "Body: copy_any_sex=1 (GUESS T-CM9) lets it through");
    // bodysteal: a man's body on Lucia - his controls through shape_for (body_align), his size, skin matched in the same step
    expect(std::fabs(g_cc_over[BELLY] - 0.4f) < 1e-6f && !g_cc_over.count(HEAD_SIZE) && std::fabs(g_cc_size - 1.1f) < 1e-6f && logged("laid on this rig") && logged("and their size"),
           "bodysteal: a man's body on Lucia - his body controls laid on her rig (shape_for) and his size (body_align=1)");
    expect(has_call("skin body from Andy") && g_cc_zone[1] == -7 && g_cc_note.find("Skin: matched.") != std::string::npos,
           "bodysteal: a Body copy matches the skin in its own Undo step (skin_match=1) and says so");
    {
        const size_t steps = g_cc_undo.size();
        g_cfg.skin_match = 1;
        cpy_skin_press(1);
        expect(g_cfg.skin_match == 2 && g_ini["skin_match"] == "2" && g_cc_undo.size() == steps + 1 && g_cc_undo.back().what == "skin: head to body" &&
               has_call("skin the Skin match row"), "bodysteal: the Skin match row - Head to body, remembered in the ini, one named Undo step");
        cpy_skin_press(-1);
        expect(g_cfg.skin_match == 0 && cpy_skin_chip() == 2 && g_cc_zone[1] == 0 && cpy_skin_line().find("off") != std::string::npos,
               "bodysteal: Left/Right on the row goes on to Off; the line says the tones stay their own");
        cpy_skin_press(0);
        expect(g_cfg.skin_match == 1 && cpy_skin_chip() == 0 && cpy_skin_line().find("legs") != std::string::npos, "bodysteal: Body to head again; the line names the zones moved");
        expect(cpy_skin_row_shown(CPY_HAIR) && !(g_cc_zone[1] = 0, body_preset::saved = {}, cpy_skin_row_shown(CPY_HAIR)) && cpy_skin_row_shown(CPY_BODY) && cpy_skin_row_shown(CPY_HEAD),
               "bodysteal: the Skin match row shows in Body and Head modes and while a body or head is copied");
        // bodyback: the Match strength row - the ini, one named Undo step, the records matched now and what is worn next
        g_cfg.skin_match = 1;
        const size_t s2 = g_cc_undo.size();
        cpy_gain_press(2);
        expect(g_cfg.skin_match_gain == 140 && g_ini["skin_match_gain"] == "140" && cpy_gain_chip() == 2 && g_cc_undo.size() == s2 + 1 &&
               g_cc_undo.back().what == "skin match strength" && has_call("skin the Match strength row") && has_call("rematch"),
               "bodyback: the Match strength row - More (140 %), remembered in the ini, one named Undo step, matched again from what is worn");
        cpy_gain_press(-1);
        expect(g_cfg.skin_match_gain == 180 && cpy_gain_chip() == 3, "bodyback: Left/Right on the strength row goes on to Much more");
        g_cfg.skin_match_gain = 100;
        g_cc_zone[1] = -7;
        expect(cpy_skin_line().find("Match strength") != std::string::npos && cpy_skin_line().find("cannot close it") != std::string::npos,
               "bodyback: the Skin line says which way to go by hand (Match strength; Skin tone cannot close a neck line)");
        body_preset::saved = {PERSCHAR_LUCIA, 0, 0, M(1)};
    }
    expect(cpy_now().body_t == "Andy's" && cpy_row_on(M(1), cpy_now()) == "body on now", "Body: the on-now line and the row");

    // Body with "Their height too" (pull request #59). Off: as before, a body of the same sex leaves the height alone
    const auto says = [](const char* s) { return g_cc_note.find(s) != std::string::npos; };
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_BODY;
    cpy_press_person(person(0));
    expect(g_cc_size == 0 && says("(their shape too)") && !says("height") && cpy_help() == "Click a person: Lucia gets their body. Lucia's head, hair and clothes stay.",
           "height off (the default): a body of the same sex brings its shape only, as before");
    // on, with that person's body worn: their height at once (their row would only say that the body is on already)
    cpy_height_press(1);
    expect(g_cfg.copy_height && g_ini["copy_height"] == "1" && std::fabs(g_cc_size - 1.03f) < 1e-6f, "height on: Alicia's height goes on at once, remembered in the ini");
    expect(g_cc_undo.size() == 2 && g_cc_undo.back().what == "Alicia's height" && says("Alicia's height is on Lucia now. Undo (Ctrl+Z) goes back."), "... as one named Undo step");
    expect(cpy_help() == "Click a person: Lucia gets their body and height. Lucia's head, hair and clothes stay.", "... and the help line says so");
    cpy_height_press(0);
    expect(!g_cfg.copy_height && g_ini["copy_height"] == "0" && g_cc_size == 0 && says("Copy body leaves the height as it is. Alicia's height is off again."), "height off again: hers comes back");
    cpy_height_press(-1);
    expect(g_cfg.copy_height && std::fabs(g_cc_size - 1.03f) < 1e-6f, "Left/Right (no chip) turns it round");
    cpy_set_mode(CPY_HEAD), cpy_set_mode(CPY_BODY);
    expect(g_cc_note == "Copy body: clicking a person puts on their body and height only.", "the mode's own line names the height");
    // a person clicked with it on: body, shape and height in one Undo step
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_height = true;
    cpy_press_person(person(0));
    expect(std::fabs(g_cc_size - 1.03f) < 1e-6f && g_cc_undo.size() == 1 && says("(their shape and height too)") && logged("and their size"), "a person clicked: body, shape and height, one Undo step");
    cpy_press_person(person(4));  // Bea: her height is read, her body controls are not
    expect(std::fabs(g_cc_size - 0.97f) < 1e-6f && says("(their height too, their shape is not read yet"), "a person whose shape is not read brings the height alone, and it is said");
    cpy_own();
    expect(has_call("own shape Bea"), "own body back: the height goes with it (own_shape, tests/copy_person.py)");
    // Jason never gets smaller than he is: said, not promised
    fresh(PERSCHAR_JASON);
    g_cfg.copy_any_sex = g_cfg.copy_height = true;
    cpy_press_person(person(4));
    expect(says("Jason cannot get smaller than he is: the height stays.") && !says("height too"), "a smaller person on Jason: the note says that his height stays");
    cpy_press_person(person(1));
    expect(std::fabs(g_cc_size - 1.1f) < 1e-6f && says("(their shape and height too)"), "a taller person on Jason brings the height");
    // nobody's body on: the switch alone
    fresh(PERSCHAR_LUCIA);
    g_cc_size = 1.2f;
    cpy_height_press(0);
    expect(g_cc_note == "Copy body leaves the height as it is." && g_cc_undo.empty() && std::fabs(g_cc_size - 1.2f) < 1e-6f, "switched with no person's body on: nothing worn changes");
    cpy_height_press(1);
    expect(g_cc_note == "Copy body brings the person's height too." && g_cc_undo.empty() && std::fabs(g_cc_size - 1.2f) < 1e-6f, "... either way");
    g_records[M(3)] = g_records[M(0)];  // Nora: read without her height
    cpy_press_person(person(3));
    expect(std::fabs(g_cc_size - 1.2f) < 1e-6f && says("Their height is not read yet: 'Read everyone once'."), "a height nobody has read: said, the height stays");
    cpy_height_press(1);
    expect(says("Their height is not read yet"), "... at the switch too");
    g_records.erase(M(3));
    g_cfg.copy_height = false, g_cc_size = 0;

    // Head: Copy face kept at once (one Undo step, named); a whole look on Lucia: its head-from path
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_HEAD;
    cpy_press_person(person(1));
    expect(g_wear.face.on() && g_wear.face.name == "Andy" && !g_fc.on && !g_cc_undo.empty() && g_cc_undo.back().what == "Andy's head",
           "Head: Andy's head on Jason, kept at once, one Undo step named");
    expect(g_cc_note.find("check the neck") != std::string::npos && g_wear.kinds.empty() && !body_preset::saved.body, "Head: the seam warning; hair, clothes, body stay");
    cpy_press_person(person(0));
    expect(g_wear.face.name == "Andy", "Head: a woman's head refused on Jason (copy_any_sex=0)");
    cpy_press_person(person(2));
    expect(g_wear.face.name == "Andy" && g_cc_note.find("adults") != std::string::npos, "Head: a child refused");
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_HEAD;
    g_look = 4;
    g_cfg.copy_any_sex = true;
    cpy_press_person(person(1));
    expect(!has_call("cc_pick_head 1") && g_cc_undo.empty(), "Head on a whole look rejects a different rig even with the body option");
    {   // a person never read, or one the mod may not use: said before anything changes (0.41.2 took the whole look off)
        const auto had = g_records;
        g_records.erase(M(0));
        cpy_press_person(person(0));
        expect(!has_call("cc_pick_head 0") && g_cc_undo.empty() && g_cc_note.find("No checked record of Alicia") != std::string::npos,
               "Head on a whole look: a person never read changes nothing and the page says what to do");
        g_records = had;
    }
    cpy_press_person(person(0));
    expect(has_call("cc_pick_head 0") && !g_cc_undo.empty() && g_cc_undo.back().hm_step && g_cc_undo.back().what == "Alicia's head",
           "Head on Lucia wearing a whole look: the look's head-from, an Undo step that puts the head back");
    fresh(PERSCHAR_JASON);
    g_cfg.copy_mode = CPY_HEAD;
    g_look = 4;
    cpy_press_person(person(1));
    expect(!g_wear.face.on() && g_cc_note.find("whole look") != std::string::npos, "Head on Jason wearing a whole look: says why (own look first)");

    // 0.42.6 (an idea of #139): "Their body too" under Copy > Head - head and body with one press and one Undo step
    {
        const auto both = [&](uint32_t who) { fresh(who), g_cfg.copy_mode = CPY_HEAD, g_cfg.copy_head_body = true, g_log.clear(); };
        const auto nothing = [] { return !g_wear.face.on() && !body_preset::saved.body && g_cc_undo.empty() && !g_fc.on && g_cc_over.empty() && !has_call("body take Alicia"); };
        const auto on = [](int i) { return g_wear.face.model == M(i) && body_preset::saved.body == M(i); };
        both(PERSCHAR_LUCIA);
        g_wear.kinds[31] = {{HAIR_D, 0}}, g_wear.kinds[0] = {{SHIRT_A, 1}};
        cpy_press_person(person(0));
        expect(on(0), "Head with their body too: Alicia's head and her body are on after one press");
        expect(g_cc_undo.size() == 1 && g_cc_undo.back().what == "Alicia's head and body" && g_cc_undo.back().key == -31,
               "... one Undo step with a name, and it holds how Lucia was before the first of the two");
        expect(g_cc_over.count(BELLY) && !g_cc_over.count(HEAD_SIZE) && !g_cc_over.count(NECK) && !g_cc_over.count(TOOTH), "... only values of the body come with it, as with Copy > Body");
        expect(kind(31) == std::vector<Item>{{HAIR_D, 0}} && kind(0) == std::vector<Item>{{SHIRT_A, 1}} && g_wear.kinds.size() == 2, "... her hair and clothes stay");
        expect(g_cc_size == 0 && g_cc_note.find("Alicia's head and body onto Lucia") != std::string::npos, "... no height unless that is on, and F5 says what it did");
        cpy_press_person(person(0));
        expect(on(0) && g_cc_undo.size() == 1 && g_cc_note.find("already") != std::string::npos, "... pressed again: nothing to do, no Undo step");
        cpy_press_person(person(4));
        expect(on(4) && g_cc_undo.size() == 2 && g_cc_undo.back().what == "Bea's head and body", "... another person after her: both change, one more step");

        // the steps the player had stay below it, also in a full list
        both(PERSCHAR_JASON);
        for (int i = 0; i < 60; ++i) cc_mark(1000 + i);
        cpy_press_person(person(1));
        expect(on(1) && g_cc_undo.size() == 60 && g_cc_undo.back().what == "Andy's head and body" && g_cc_undo[0].key == 1001 && g_cc_undo[58].key == 1059,
               "a full Undo list loses its oldest step only (Andy on Jason)");

        // a person one of the two is refused for changes nothing at all
        both(PERSCHAR_LUCIA);
        g_cfg.copy_any_sex = true;  // (the body alone could go on)
        cc_mark(5);
        cpy_press_person(person(1));
        expect(!g_wear.face.on() && !body_preset::saved.body && g_cc_undo.size() == 1 && g_cc_undo.back().key == 5 && g_cc_over.empty() && g_cc_note.find("other sex") != std::string::npos,
               "a head of the other sex: no body either, though copy_any_sex would allow it");
        both(PERSCHAR_LUCIA);
        body_preset::refuse = true;
        cc_mark(5);
        cpy_press_person(person(0));
        expect(!g_wear.face.on() && !body_preset::saved.body && g_cc_undo.size() == 1 && g_cc_undo.back().key == 5 && g_cc_note.find("cannot go on") != std::string::npos,
               "a body that is refused: no head either, and F5 says why");
        both(PERSCHAR_LUCIA);
        head_unread = true;
        cpy_press_person(person(0));
        expect(nothing() && g_cc_note.find("Nobody has read") != std::string::npos, "a head nobody has read: no body either");
        both(PERSCHAR_LUCIA);
        cpy_press_person(person(2));
        expect(nothing() && !person_known(M(2)) && g_cc_note.find("No checked record of Kid") != std::string::npos, "a child is refused (adults only): no record, nothing changes");
        both(PERSCHAR_LUCIA);
        cpy_press_person(person(3));
        expect(nothing() && g_cc_note.find("No checked record") != std::string::npos, "a person with no record: said, nothing changes");
        both(PERSCHAR_LUCIA);
        g_look = 4;
        cpy_press_person(person(0));
        expect(nothing() && !has_call("cc_pick_head 0") && g_cc_note.find("whole look") != std::string::npos, "a whole look worn: nothing changes and F5 says what to do first");

        // one of the two is on already: the other one follows
        both(PERSCHAR_LUCIA);
        g_wear.face = {M(0), "Alicia"}, body_preset::head_now = M(0);
        cpy_press_person(person(0));
        expect(on(0) && g_cc_undo.size() == 1 && has_call("body take Alicia"), "their head is on already: the body follows, one step");
        both(PERSCHAR_LUCIA);
        body_preset::saved = {PERSCHAR_LUCIA, 0, 0, M(0)};
        cpy_press_person(person(0));
        expect(on(0) && g_cc_undo.size() == 1 && g_cc_undo.back().what == "Alicia's head and body" && !has_call("body take Alicia"), "their body is on already: the head follows, one step");
        // somebody else of the same group (#51), whose body is refused: F5 says that, not that both are on
        both(PERSCHAR_LUCIA);
        cpy_press_person(person(0));
        body_preset::stands = 5, body_preset::refuse = true;
        cpy_press_person(person(0));
        expect(on(0) && g_cc_undo.size() == 1 && !body_preset::saved.read && g_cc_note.find("cannot go on") != std::string::npos,
               ("another one of the group whose body is refused: nothing changes, and F5 says why (" + g_cc_note + ")").c_str());
        body_preset::refuse = false;
        cpy_press_person(person(0));
        expect(on(0) && g_cc_undo.size() == 2 && body_preset::saved.read == 5, "... and without that refusal their body goes on");
        body_preset::stands = 0;

        // the nearest person, read now
        both(PERSCHAR_LUCIA);
        g_near = M(4), g_near_items = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {SHIRT_A, 0}};
        cpy_press_person(nearest());
        expect(on(4) && g_cc_undo.size() == 1, "The nearest person: head and body");
        both(PERSCHAR_LUCIA);
        g_near = M(2), g_near_items = {{KIDTOP, 0}, {HEAD_A, 0}, {BODY_U, 0}};
        cpy_press_person(nearest());
        expect(nothing(), "The nearest person: a child is refused");
        g_near = 0;

        // their height too, when that is on
        both(PERSCHAR_LUCIA);
        g_cfg.copy_height = true;
        cpy_press_person(person(0));
        expect(on(0) && std::fabs(g_cc_size - 1.03f) < 1e-6f && g_cc_undo.size() == 1, "'Their height too' on: the height comes with the body");

        // head_copy_stays=0: the head is a preview until Keep, so the body keeps a step of its own
        both(PERSCHAR_LUCIA);
        g_cfg.head_copy_stays = false;
        cpy_press_person(person(0));
        expect(body_preset::saved.body == M(0) && !g_wear.face.on() && g_fc.on && g_cc_undo.size() == 1 && g_cc_undo.back().what == "Alicia's body",
               "head_copy_stays=0: the body is on, the head waits for Keep, each with its own step");
        g_cfg.head_copy_stays = true;

        // the own row takes both off
        both(PERSCHAR_LUCIA);
        cpy_press_person(person(0));
        g_calls.clear();
        cpy_own();
        expect(!g_wear.face.on() && !body_preset::saved.body && has_call("own shape Alicia") && g_cc_undo.size() == 2 && g_cc_undo.back().what == "Lucia's own head and body back",
               "the own row: head and body are hers again with one press, the copied shape off, one step");
        cpy_own();
        expect(g_cc_undo.size() == 2 && g_cc_note.find("own head and body already") != std::string::npos, "... pressed again: nothing to do");
        both(PERSCHAR_LUCIA);
        g_wear.face = {M(0), "Alicia"};
        cpy_own();
        expect(!g_wear.face.on() && g_cc_undo.size() == 1 && !has_call("body own"), "the own row with a copied head only: the head goes off");
        both(PERSCHAR_LUCIA);
        body_preset::saved = {PERSCHAR_LUCIA, 0, 0, M(0)};
        cpy_own();
        expect(!body_preset::saved.body && g_cc_undo.size() == 1 && has_call("own shape Alicia"), "the own row with a copied body only: the body goes off");

        // the words, and the switch itself
        both(PERSCHAR_LUCIA);
        expect(cpy_help().find("head and body") != std::string::npos && cpy_help().find("body and clothes stay") == std::string::npos, "the help line says head and body");
        int words = 5;
        g_cpy_take.clear();
        expect(cpy_take_text(CPY_HEAD, 0, words).rfind("head and body", 0) == 0, "each person's line says head and body");
        cpy_press_person(person(0));
        expect(logged("copy modes: head and body of Alicia asked for on Lucia"), "the log says it too");
#if @@NEW@@
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_HEAD, g_ini.erase("copy_head_body");
        cpy_both_press(1);
        expect(g_cfg.copy_head_body && g_ini["copy_head_body"] == "1" && nothing(), "the switch on: remembered in modmee.ini, nothing worn changes");
        cpy_both_press(1);
        expect(g_cfg.copy_head_body, "... On pressed again stays on");
        cpy_both_press(-1);
        expect(!g_cfg.copy_head_body && g_ini["copy_head_body"] == "0" && nothing(), "... Left/Right turns it round, and Off is remembered");
#else
        expect(false, "there is no switch for the body under Copy > Head");
#endif

        // off (the default), and in the other modes: as before
        fresh(PERSCHAR_LUCIA);
        g_cfg.copy_mode = CPY_HEAD;
        cpy_press_person(person(0));
        expect(g_wear.face.model == M(0) && !body_preset::saved.body && g_cc_undo.size() == 1 && g_cc_undo.back().what == "Alicia's head", "off: Copy > Head brings the head only, as before");
        g_cpy_take.clear();
        expect(cpy_help().find("head and face") != std::string::npos && cpy_take_text(CPY_HEAD, 0, words).rfind("head and face", 0) == 0, "off: the words of before");
        for (int m : {CPY_CLOTHES, CPY_BODY, CPY_HAIR, CPY_MAKEUP}) {
            both(PERSCHAR_LUCIA);
            g_cfg.copy_mode = m;
            cpy_press_person(person(0));
            expect(!g_wear.face.on() && (body_preset::saved.body != 0) == (m == CPY_BODY), "on: Clothes, Body, Hair and Makeup copy what they copied before");
        }
        fresh(PERSCHAR_LUCIA);
    }

    // the nearest person: read now, adults only, saved as their record
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_MAKEUP;
    g_near = M(1), g_near_items = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {MAKEUP_A, 0}};
    g_records.erase(M(1));
    cpy_press_person(nearest());
    expect(kind(36) == std::vector<Item>{{MAKEUP_A, WD_BASE}} && person_known(M(1)), "the nearest person: their makeup, their record saved");
    g_records[M(1)] = {{HEAD_A, 0}, {BODY_U, 0}, {BODY_L, 0}, {HAIR_A, 0}, {BEARD_D, 2}, {BROW_A, 0}, {SHIRT_A, 0}};
    g_near = M(2), g_near_items = {{KIDTOP, 0}, {HEAD_A, 0}, {BODY_U, 0}};
    fresh(PERSCHAR_LUCIA);
    g_near = M(2);
    g_cfg.copy_mode = CPY_CLOTHES;
    cpy_press_person(nearest());
    expect(g_wear.kinds.empty() && g_cc_note.find("adult") != std::string::npos, "the nearest person: a child is refused");
    g_near = 0;
    cpy_press_person(nearest());
    expect(g_cc_note.find("4 m") != std::string::npos, "the nearest person: nobody near - says so");

    // the own rows: just that part back
    fresh(PERSCHAR_LUCIA);
    g_cfg.copy_mode = CPY_CLOTHES;
    cpy_press_person(person(0));
    g_wear.kinds[31] = {{HAIR_A, 0}};
    cpy_own();
    expect(!g_wear.has(0) && !g_wear.has(22) && g_wear.has(31) && !g_cpy_from.part[0].on() && cpy_undo_what == "Lucia's own clothes back",
           "own clothes: the clothes back, her hair pick stays");
    g_cfg.copy_mode = CPY_HAIR;
    cpy_own();
    expect(!g_wear.has(31), "own hair");
    g_cfg.copy_mode = CPY_BODY;
    body_preset::saved = {PERSCHAR_LUCIA, 0, 0, M(0)};
    cpy_own();
    expect(!body_preset::saved.body && g_cc_undo.back().what == "Lucia's own body back", "own body (one named Undo step)");
    expect(has_call("own shape Alicia") && has_call("skin own body back"), "bodysteal: own body - their body controls come off and the skin is matched again (same step)");
    g_cfg.copy_mode = CPY_HEAD;
    g_wear.face = {M(0), "Alicia"};
    cpy_own();
    expect(!g_wear.face.on() && g_cc_undo.back().what == "Lucia's own head back", "own head: the copied face off");

    // the subtitles: what the mode takes from each person
    fresh(PERSCHAR_LUCIA);
    int budget = 10;
    g_cfg.copy_mode = CPY_CLOTHES;
    expect(cpy_take_text(CPY_CLOTHES, 0, budget) == "2 clothes, 1 accessory", "subtitle, Clothes: counts of clothes and accessories");
    expect(cpy_take_text(CPY_HAIR, 1, budget) == "hairstyle, beard, eyebrows", "subtitle, Hair: what they have");
    expect(cpy_take_text(CPY_MAKEUP, 0, budget) == "makeup, 3 tattoos", "subtitle, Makeup: makeup and tattoos");
    expect(cpy_take_text(CPY_MAKEUP, 4, budget) == "none: takes yours off", "subtitle, Makeup: a clean face");
    expect(cpy_take_text(CPY_HEAD, 1, budget).find("other sex") != std::string::npos && cpy_take_text(CPY_HEAD, 0, budget).rfind("head and face", 0) == 0,
           "subtitle, Head: 'head and face', the other sex says it is not offered");
    expect(cpy_take_text(CPY_HAIR, 3, budget) == "no checked record yet", "subtitle: a person with no record");
    int none = 0;
    g_cpy_take.clear();
    expect(cpy_take_text(CPY_HAIR, 0, none) == "reading ...", "subtitle: records are read a few per view (budget)");

    // 0.42.5 (#140, own_head_back): "Lucia's own head" while a person's whole look is worn - the look goes off, that person's
    // body and clothes come back on, one Undo step
    {
        const auto whole = [&](uint32_t who, int look) {
            fresh(who);
            g_cfg.copy_mode = CPY_HEAD, g_look = look, g_wear.kinds[31] = {{HAIR_D, 0}}, unconfirmed = false, busy = false;
            g_bc_want = -1, g_now += 100, g_changes = 0, g_log.clear();
        };
        const auto run = [&](double seconds) { for (double t = 0; t < seconds; t += 0.1) g_now += 0.1, own_head_tick(); };
        const auto same_words = [] { return g_cc_note.find("is part of the whole look worn") != std::string::npos; };
        whole(PERSCHAR_LUCIA, 0);
        cpy_own();
        expect(has_call("cc_pick_person -1") && g_cc_undo.size() == 1 && g_cc_undo.back().entire && g_cc_undo.back().what == "Lucia's own head back",
               "Own head under a whole look: the look goes off, in one Undo step that holds all of it");
        g_bc_want = -4;
        run(2);
        g_bc_want = -1;
        run(2);  // (the game still shows the look)
        expect(!has_call("body take Alicia") && !has_call("lc_put Alicia"), "... nothing goes on before the own look is back");
        g_look = -1;
        run(0.5);
        expect(!has_call("body take Alicia"), "... nor in the moment the game still builds the pieces");
        run(1);
        expect(body_preset::saved.body == M(0) && has_call("lc_put Alicia") && kind(0) == std::vector<Item>{{SHIRT_A, 4}},
               "... then that person's body and clothes come back on");
        expect(kind(31) == std::vector<Item>{{HAIR_D, 0}} && !g_wear.face.on() && !g_cc_over.count(HEAD_SIZE),
               "... the head, its shape and the hair are the character's own");
        expect(g_cc_undo.size() == 1 && g_cc_undo.back().what == "Lucia's own head back" && g_cc_note.find("own head is back") != std::string::npos,
               "... still one Undo step, and F5 says what it did");
        const size_t calls_then = g_calls.size();
        run(20);
        expect(g_calls.size() == calls_then, "... once, nothing is put on again later");

        // a press while the look is still loading waits for the player
        whole(PERSCHAR_LUCIA, 0);
        busy = true;
        cpy_own();
        expect(g_calls.empty() && g_cc_undo.empty() && g_cc_note.find("Still loading") != std::string::npos, "Own head: while a look is loading nothing changes, and F5 says so");
        busy = false;

        // Undo, another choice, a load, another character: the body does not come later out of nowhere
        for (int how = 0; how < 4; ++how) {
            whole(PERSCHAR_LUCIA, 0);
            cpy_own();
            run(0.3);
            if (how == 0) g_cc_undo.clear();
            if (how == 1) cc_mark(7);
            if (how == 2) ++g_load_over_gen;
            if (how == 3) g_cc_who = PERSCHAR_JASON;
            g_look = -1;
            run(20);
            expect(!has_call("body take Alicia") && !has_call("lc_put Alicia") && g_cc_note.find("did not follow") != std::string::npos,
                   how == 0   ? "Own head, then Undo: nothing follows, and F5 says so"
                   : how == 1 ? "Own head, then another choice: nothing follows, and F5 says so"
                   : how == 2 ? "Own head, then a load: nothing follows, and F5 says so"
                              : "Own head, then the other character: nothing goes onto that one, and F5 says so");
        }
        whole(PERSCHAR_LUCIA, 0);
        cpy_own();
        run(20);  // the look never comes off
        expect(!has_call("body take Alicia") && g_cc_note.find("did not come off") != std::string::npos, "Own head: a look that does not come off is said, nothing is put over it");

        // no way back for these: the words of 0.42.4
        whole(PERSCHAR_JASON, 0);
        cpy_own();
        expect(g_calls.empty() && g_cc_undo.empty() && same_words(), "Own head under a look of the other sex: the words of before, nothing changes");
        whole(PERSCHAR_LUCIA, -3);
        cpy_own();
        expect(g_calls.empty() && g_cc_undo.empty() && same_words(), "Own head under the look of a person not on the list: the words of before, nothing changes");
        whole(PERSCHAR_LUCIA, 0);
        g_cfg.own_head_back = false;
        cpy_own();
        expect(g_calls.empty() && g_cc_undo.empty() && same_words(), "own_head_back=0: the words of 0.42.4, nothing changes");
        g_cfg.own_head_back = true, unconfirmed = true;
    }

    // whose parts are on: the character file lines
    fresh(PERSCHAR_LUCIA);
    g_cpy_from.part[0] = {M(0), "Alicia", {}, true};
    g_cpy_from.part[2] = {M(1), "Andy", {}, true};
    FILE* f = tmpfile();
    cpy_write(f);
    rewind(f);
    g_cpy_from = {};
    char line[256];
    int lines = 0;
    while (fgets(line, sizeof line, f)) lines += cpy_read_from(line);
    fclose(f);
    expect(lines == 2 && g_cpy_from.part[0].name == "Alicia" && g_cpy_from.part[0].model == M(0) && g_cpy_from.part[2].name == "Andy" && !g_cpy_from.part[1].on(),
           "the character file keeps whose clothes / makeup (copyfrom lines)");
    expect(!cpy_read_from("c 12345678 0.5\n") && !cpy_read_from("copyface 1 2\n"), "other lines are not taken for copyfrom");

    // another character: nothing but Everything's own refusal
    // walkstyle (12-15): the Walk chip copies just their walk; Everything copies it too; Walk's own row gives the own walk back
    fresh(PERSCHAR_LUCIA);
    g_walk_calls.clear();
    g_cfg.copy_mode = CPY_WALK;
    cpy_press_person(person(0));
    expect(g_walk_calls.size() == 1 && g_walk_calls[0] == "walk Alicia" && g_wear.kinds.empty() && !has_call("cc_pick_person 0"),
           "Walk: just their walk (walk_copy_person, no look, no clothes)");
    cpy_own();
    expect(g_walk_calls.size() == 2 && g_walk_calls[1] == "own walk", "Walk: the own row gives the own walk back");
    int wb = 12;
    expect(cpy_take_text(CPY_WALK, 0, wb).rfind("walk, run and jump like them", 0) == 0, "Walk: the row says what it takes");
    fresh(PERSCHAR_LUCIA);
    g_walk_calls.clear();
    g_cfg.copy_mode = CPY_ALL;
    cpy_press_person(person(0));
    expect(g_walk_calls.size() == 1 && g_walk_calls[0] == "look+walk Alicia", "Everything copies their walk too (in the look's step)");
    fresh(0x12345678u);
    g_cfg.copy_mode = CPY_HAIR;
    cpy_press_person(person(0));
    expect(g_wear.kinds.empty() && g_cc_note.find("Lucia and Jason only") != std::string::npos, "another story character: parts go onto Lucia and Jason only");

    printf("%s: %d copy mode checks passed, %d failed\n", fail_n ? "FAIL" : "PASS", pass_n, fail_n);
    return fail_n ? 1 : 0;
}
'''


def build_and_run():
    cmfrom = between(creator, "struct CpyFrom {", "uint32_t g_full_edit") or ""
    kinds = re.search(r"inline bool wd_stack\(int k\)[^\n]*\n(?://[^\n]*\n)*inline bool wd_can_none\(int k\)[^\n]*\n", wear)
    pages = between(wear, "struct WdPage {", "constexpr int WD_NPAGES")
    if not cm or not cmfrom or not kinds or not pages:
        check("copy modes build and run offline", False, "copy_modes.inc, CpyFrom (creator.inc) or wear.inc pieces not found")
        return
    # the height of a picked person: production code of body_presets.inc (0.42.1 and older have none of it)
    height = between(body, "// A person's height as the size slider holds it", "// bodysteal: the body controls a Copy -> Body wrote come off")
    ofbody = "".join(m.group(0) for m in re.finditer(r"^bool (?:of|goes_with)_body\(uint32_t id\)\n\{.*?^\}\n", body, re.M | re.S))  # (0.42.4 has none)
    names = between(creator, "struct CcName {", "bool g_cc_ctl_v2")
    height = "namespace body_preset {\n" + ofbody + height + "}\n" if height else "void cpy_height_press(int) {}  // (this source has no height switch)\n"
    code = (CPP.replace("@@GROUP@@", stand_in("group_nearest", "GroupPress")).replace("@@CMFROM@@", cmfrom)
               .replace("@@WDKINDS@@", '#include "core/wardrobe.hpp"\nconstexpr int WD_N = 43;\n' + kinds.group(0))
               .replace("@@PAGES@@", pages)
               .replace("@@NO_OWN_HEAD@@", "" if "void own_head_tick()" in cm else "void own_head_tick() {}")  # (0.42.4 has none)
               .replace("@@HEIGHT@@", height).replace("@@CCNAMES@@", names).replace("@@NEW@@", str(int(NEW))))
    compiler = shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        check("copy modes build and run offline", False, "no C++ compiler")
        return
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "copy_modes.cpp", Path(tmp) / "copy_modes"
        cpp.write_text(code)
        flags = ["-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-Wall", "-Wno-unused-function",
                 "-Wno-unused-variable", "-Wno-unused-but-set-variable", "-Wno-format-security", "-I", str(SRC)]
        b = subprocess.run([compiler, *flags, str(cpp), "-o", str(exe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if b.returncode:
            print(b.stdout[-8000:])
            check("copy modes build and run offline", False, "build failed")
            return
        check("copy modes build offline (clang, ASan + UBSan, -Wall)", True)
        r = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={"ASAN_OPTIONS": "detect_leaks=1"})
        print(r.stdout.rstrip())
        m = re.search(r"(\d+) copy mode checks passed, (\d+) failed", r.stdout)
        check("copy mode behaviour checks (" + (m.group(1) + " passed, " + m.group(2) + " failed" if m else "no result") + ")", r.returncode == 0 and m is not None,
              "see the lines above")


build_and_run()
failed = [n for n, ok in results if not ok]
print(f"copy_modes: {len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
