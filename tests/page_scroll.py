"""Custom clothing opens its pages on their own rows (page_scroll).

Up to 0.42.4 "Import a garment file" and "Edit the fit" opened at the top of the Clothes page: the wardrobe's settings
stand there, and the list of files or the numbers of the fit began in the lower half of the panel, or below it. The
production page (gs_ui.hpp), its glue to F5 (garment_studio.inc: gs_tick, gs_rows, gs_aim, gs_press), the end of the row
builder (creator.inc) and the lines that scroll the list (shopui.inc) run here with the heights the panel gives its rows,
at three sizes of the screen. Measured: where the first file, the preview and the first number stand."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess

root = Path(__file__).resolve().parents[1]
src = root / "source" / "src"
inc, creator, shop, plugin, wear = ((src / n).read_text() for n in ("garment_studio.inc", "creator.inc", "shopui.inc", "plugin.cpp", "wear_ui.inc"))
new = (src / "garment_studio/gs_aim.hpp").exists()
late = "virtual bool ask(" in (src / "garment_studio/gs_ui.hpp").read_text()  # the page can wait for a folder


def cut(text, start, end, last=False):
    a = text.index(start)
    b = text.index(end, a)
    return text[a:b + (len(end) if last else 0)]


tick = cut(inc, "void gs_tick()\n{", "\n}\n", True)
rows = cut(inc, "bool gs_rows(CcView& v, int page)\n{", "\n}\n", True)
aim = cut(inc, "void gs_aim(CcView& v)\n{", "\n}\n", True) if new else "void gs_aim(CcView&) {}\n"
press = cut(inc, "bool gs_press(const CcRow& r, int chip)\n{", "\n}\n", True)
own = cut(inc, "struct OwnTime {\n", "g_rows_most = 0;\n", True) if "struct OwnTime {" in inc else ""  # (its times: tests/folders_beside.py)
chosen = cut(creator, "    const int n = static_cast<int>(v.rows.size());\n    g_cc.sel = std::clamp(", "    v.sel = g_cc.sel;\n", True)
heights = cut(shop, "int cc_row_h(const CcRow& r)\n{", "\n}\n", True)
scroll = cut(shop, "    const int total = cc_row_y(n), room = L.bot - L.top;", "    w.scroll = std::clamp(w.scroll, 0, std::max(0, total - room));\n", True)

code = r"""
#define MODMEE_LOCAL_GARMENTS
#include "garment_studio/gs_ui.hpp"
#include <memory>
namespace gtafits { using Picture = std::shared_ptr<const int>; }
#include "core/view.hpp"
""" + ('#include "garment_studio/gs_aim.hpp"\n' if new else "") + r"""#include <cmath>
#include <deque>
#undef NDEBUG
#include <cassert>
using namespace mgs;
int failed = 0;
void check(bool ok, const std::string& what) { printf("  %s: %s\n", ok ? "ok" : "FAILED", what.c_str()); fflush(stdout); failed += !ok; }
struct Host : ui::Host {
    fs::path plugins_;
    std::deque<std::function<void()>> later;  // what the page asked for and nobody has answered yet
    bool slow = false;
    double t = 0;
    double now() override { return t; }
    int lead() override { return 2; }
    uint64_t identity() override { return 1; }
    bool free_to_wear(std::string&) override { return true; }
    fs::path plugins() override { return plugins_; }
    fs::path game() override { return {}; }
    std::vector<std::pair<std::string, fs::path>> places() override {
        return {{"Downloads", plugins_ / "Downloads"}, {"Desktop", plugins_ / "Desktop"}, {"Documents", plugins_ / "Documents"}, {"Modmee folder", plugins_}, {"C:", "/c"}, {"D:", "/d"}, {"E:", "/e"}};
    }
    bool start(const std::vector<std::string>&, std::string&) override { return true; }
""" + (r"""    bool give(std::function<void()> work) { if (!slow) return false; later.push_back(std::move(work)); return true; }
    bool ask(std::function<void()> work) override { return give(std::move(work)); }
    bool ask_own(std::function<void()> work) override { return give(std::move(work)); }
""" if late else "") + r"""    void answer() { while (!later.empty()) { auto w = std::move(later.front()); later.pop_front(); w(); } }
    void cancel() override {}
    int poll(int&, std::string&, std::string&) override { return 0; }
    bool worn(const lib::Entry&) override { return false; }
    bool equip(const lib::Entry&, std::string&) override { return true; }
    bool take_off(const lib::Entry&, std::string&) override { return true; }
    void changed() override {}
};
// ---- F5 around it
struct { bool additem = true, page_scroll = true; } g_cfg;
struct { bool open = true; int sel = 0, page = 1; uint32_t top = 0; } g_cc;
constexpr int P_MODELS = 77;
std::string g_cc_note;
namespace finder_ui { int quietRow = -1; }
namespace material_rgb { constexpr int studioFirst = 100; }
struct { int W = 0; float s = 1; } g_ccw;
int cc_px(float v) { return static_cast<int>(std::lround(v * g_ccw.s)); }
int su_card_line_h() { return cc_px(300); }
bool su_is_card(const CcRow& r) { return r.kind == 6 && (r.pic == 50 || r.pic == 51 || r.pic == 52); }
bool su_is_tile(const CcRow& r) { return r.kind == 8 && r.gx >= 0; }
int su_help_h(const std::string& t) { return std::max(cc_px(30), cc_px(float((t.size() + 77) / 78 * 18 + 12))); }  // about 78 letters to a line
""" + heights + r"""
void cc_row(CcView& v, int kind, std::string text, int act = 0, int arg = 0, std::string value = {}, bool on = false) {
    CcRow& r = v.rows.emplace_back();
    r.kind = kind, r.text = std::move(text), r.value = std::move(value), r.act = act, r.arg = arg, r.on = on;
}
void vw_rows(CcView&) {}
void furrvi_finished() {}
void furrvi_export_tick() {}
namespace gstudio {
Host g_host;
ui::Studio g_studio(g_host);
bool g_open = false;
""" + ("mgs::ui::Opening g_opening;\n" if new else "") + r"""struct { void ran() {} } g_wait;
struct { bool seen = false; bool empty() { return true; } bool bad() { return false; } std::string text() { return {}; } void clear() {} } g_notes;
gtafits::Picture g_local_avatar;
struct { int base = 0, rgb = 0; bool edited = false; void read(int) {} void draw(CcView& v, const std::string& t, int a) { cc_row(v, 4, t, a); v.rows.back().pic = 30; } } g_wheel[8];
void refresh_wearing() {}
void world_tick() {}
void wheels() {}
void draw_preview() {}
void contain(const char* at, const char* what) { printf("%s: %s\n", at, what); assert(false); }
int64_t tk_qpc() { return 0; }
double tk_ms(int64_t d) { return double(d); }
void logf(const char*, ...) {}
""" + own + r"""
namespace browser { struct { bool open = false, direct = false; } b; void rows(CcView&) {} void tick() {} bool press(const CcRow&, int) { return false; } }
}
""" + tick + rows + aim + press + r"""
// ---- the panel
struct { int scroll = 0, drag = -1, last_sel = -1, last_tab = -1, lastFits = 0, fitsScroll = 0; uint32_t last_top = 0; float scroll_s = 0; bool sel_shown = false; } w;
struct { int top, bot; } L;
CcView shown;
int cc_row_y(int i) { int y = 0; for (int k = 0; k < i; ++k) y += cc_row_h(shown.rows[k]); return y; }
int su_card_head(const CcView&, int i) { return i; }
int su_row_top(const CcView&, int i) { return cc_row_y(i); }
int su_row_hh(const CcView& v, int i) { return cc_row_h(v.rows[i]); }
void panel(const CcView& v) {
    const int n = static_cast<int>(v.rows.size());
""" + scroll + r"""}
void build(CcView& v) {
    v.tab = 5;
    // what stands above it on the Clothes page (wear_ui.inc wd_build)
    cc_row(v, 2, "CLOTHES - LUCIA");
    cc_row(v, 0, "Return to Defaults", 9001, 0, "Tops");
    cc_row(v, 7, "Show pieces\x1f" "For this body|Both sexes|All", 9002, 0, "100");
    cc_row(v, 7, "Cards\x1f" "Compact|Large|Styles", 9003, 0, "100");
    cc_row(v, 7, "Clothing fit\x1f" "Layered|Classic|Solo", 9004, 0, "100");
    cc_row(v, 4, "Auto-fit layers up to 4 extra pieces. More layers can lower FPS.");
    cc_row(v, 7, "Failed fits\x1f" "Hide|Show", 9005, 0, "10");
    cc_row(v, 4, "Click to try on. Click again or press Enter to keep. Close F5 to apply.");
    cc_row(v, 4, "Only matching cuts are shown. Changing the filter keeps your current outfit.");
    cc_row(v, 0, "Surprise me", 9006, 0, "a random outfit");
    if (!gs_rows(v, 3))
        for (int i = 0; i < 40; ++i) cc_row(v, 6, "Shirt " + std::to_string(i), 9007, i);
""" + chosen + r"""    v.top = g_cc.top;
}
void frame() {  // one tick with its rows and its picture
    gstudio::g_host.t += .25;
    gs_tick();
    CcView v;
    build(v);
    gs_aim(v);
    shown = v;
    panel(shown);
}
void click(int act, int arg = 0) {  // on a row that is there
    for (const auto& r : shown.rows)
        if (r.act == act && r.arg == arg) { const CcRow row = r; gs_press(row, -1); frame(); return; }
    printf("no row %d %d on page %d, run %d, note %s\n", act, arg, int(gstudio::g_studio.page), int(gstudio::g_studio.run), gstudio::g_studio.note.c_str());
    for (const auto& r : shown.rows) printf("    %d %s | %s | %d %d\n", r.kind, r.text.c_str(), r.value.c_str(), r.act, r.arg);
    fflush(stdout);
    assert(false);
}
int find(int act, int arg) { for (size_t i = 0; i < shown.rows.size(); ++i) if (shown.rows[i].act == act && shown.rows[i].arg == arg && (act != 0 || shown.rows[i].pic == arg)) return int(i); return -1; }
int room() { return L.bot - L.top; }
int at(int i) { return cc_row_y(i) - w.scroll; }                       // where a row stands, from the list's upper edge
bool full(int i) { return i >= 0 && at(i) >= 0 && at(i) + cc_row_h(shown.rows[i]) <= room(); }
int in_view(int act) { int n = 0; for (size_t i = 0; i < shown.rows.size(); ++i) n += shown.rows[i].act == act && shown.rows[i].arg >= 0 && full(int(i)); return n; }
int picture() { for (size_t i = 0; i < shown.rows.size(); ++i) if (shown.rows[i].kind == 4 && shown.rows[i].pic == ui::PREVIEW_PIC) return int(i); return -1; }
int bottom() { return std::max(0, cc_row_y(int(shown.rows.size())) - room()); }
int heading() { for (size_t i = 0; i < shown.rows.size(); ++i) if (shown.rows[i].text.find("CUSTOM CLOTHING - ") == 0) return int(i); return -1; }
bool from_heading() { return at(heading()) >= 0 && (at(heading()) <= cc_px(12) || w.scroll == bottom()); }  // (a short page ends before its heading gets there)
bool list_is_there(const char* what) {
    const int first = find(ui::Item, int(gstudio::g_studio.first_item));
    printf("  %-34s first file at %4d of %d px, %d files in view\n", what, first < 0 ? -1 : at(first), room(), in_view(ui::Item));
    return first >= 0 && at(first) >= 0 && at(first) < room() * .3 && in_view(ui::Item) >= 7;
}
void edit(const char* label) {
    if (find(ui::Edit, 0) < 0)  // (its row unfolds, and folds again when it is pressed once more)
        for (const auto& r : shown.rows)
            if (r.kind == 6 && r.text.find(label) != std::string::npos) { click(r.act, r.arg); break; }
    click(ui::Edit);
}
int main(int, char** v) {
    const fs::path base = v[1], plugins = base / "plugins";
    for (const char* d : {"Downloads", "Downloads/Sets", "Desktop", "Documents", "Downloads/Many", "Empty"}) fs::create_directories(plugins / d);
    for (int i = 0; i < 40; ++i) std::ofstream(plugins / "Downloads" / ("shirt" + std::to_string(100 + i) + ".glb")) << "x", std::ofstream(plugins / "Downloads/Sets" / ("coat" + std::to_string(100 + i) + ".glb")) << "x";
    for (int i = 0; i < 300; ++i) std::ofstream(plugins / "Desktop" / ("hat" + std::to_string(100 + i) + ".glb")) << "x";
    {   // one saved garment
        Fitted f;
        f.sex = 2;
        f.pos.assign(3, V3{0, 0, 1}), f.nrm.assign(3, V3{0, 0, 1}), f.uv.assign(3, V2{0, 0}), f.region.assign(3, 0), f.weld.assign(3, 0), f.joint.assign(3, {}), f.weight.assign(3, {});
        f.idx = {0, 1, 2}, f.auto_colours = {{1, 2, 3}}, f.colours = {{1, 2, 3}}, f.region_area = {1};
        Plan plan;
        plan.source = plugins / "Downloads" / "shirt100.glb", plan.source_sha256 = std::string(64, 'a'), plan.source_size = 1, plan.sex = 2, plan.parts = {0}, plan.label = "Near";
        lib::Entry e;
        e.id = "near-1", e.label = plan.label, e.sex = 2, e.created = 2;
        const auto fit = mgf_write(f);
        e.source_sha256 = plan.source_sha256, e.plan_sha256 = sha256_hex(plan.text()), e.fit_sha256 = sha256_hex(fit);
        const auto dir = lib::lead_dir(plugins, 2) / e.id;
        fs::create_directories(dir);
        write_file_atomic(dir / "fit.mgf", fit), write_text_atomic(dir / "plan.txt", plan.text()), write_text_atomic(dir / "fit.txt", "shape_key " + plan.shape_key() + "\n");
        std::ofstream(dir / picnote::PICTURE_NAME) << "x";  // (without its picture it would be fitted again)
        std::ofstream(dir / "entry.txt") << lib::entry_text(e);
    }
    auto& s = gstudio::g_studio;
    auto& h = gstudio::g_host;
    h.plugins_ = plugins;
    for (const float scale : {1.f, 2.f / 3.f, 2.f}) {
        g_ccw.s = scale, L = {cc_px(250), cc_px(926)};
        printf("a screen of %d lines\n", int(1080 * scale + .5f));
        gstudio::g_open = false;
        s.folder = plugins / "Downloads";
        frame(), frame();
        check(w.scroll == 0 && shown.rows[g_cc.sel].act == 9001, "the Clothes page itself opens at its top, as before");
        click(ui::Open);
        check(from_heading() && g_cc.sel > heading() && full(g_cc.sel), "Custom clothing opens on its own first rows");
        click(ui::Browse);
        frame();
        check(list_is_there("Import a garment file"), "Import a garment file: its list is there without scrolling");
        check(g_cc.sel == find(ui::Item, 0), "and its first line is chosen: Enter goes on from here");
        const int up = find(ui::Up, 0);
        check(up >= 0 && full(up) && shown.rows[up].value == "Now in Downloads", "the way up stands above it and says which folder this is");
        for (const auto& r : shown.rows) if (r.text == "[ ] Sets") { click(r.act, r.arg); break; }
        frame();
        check(s.folder.filename() == "Sets" && list_is_there("a folder in it"), "a folder in it: its list");
        for (int i = 0; i < 25; ++i) { ++g_cc.sel; frame(); }
        check(full(g_cc.sel) && w.scroll > 0, "the arrow keys move through it as before");
        const int kept = w.scroll, row = g_cc.sel;
        for (int i = 0; i < 5; ++i) frame();
        check(w.scroll == kept && g_cc.sel == row, "and nothing moves by itself");
        click(ui::Up);
        frame();
        check(s.folder.filename() == "Downloads" && list_is_there("Up one folder"), "Up one folder: its list");
        for (const auto& r : shown.rows) if (r.text == "Desktop") { click(r.act, r.arg); break; }
        frame();
        check(list_is_there("another place"), "another place: its list");
        click(ui::More);
        frame();
        check(s.first_item == 120 && list_is_there("More"), "More: from its next line on");
        // back, and the saved garment
        click(ui::Back);
        frame();
        check(s.page != ui::Page::Browse && from_heading() && g_cc.sel > heading(), "Back: the page before, from its heading");
        edit("Near");
        for (int i = 0; i < 4; ++i) frame();
        const auto numbers = [&](const char* what) {
            const int size = find(ui::Slider, 0);
            printf("  %-34s first number at %4d of %d px, preview at %d\n", what, size < 0 ? -1 : at(size), room(), picture() < 0 ? -1 : at(picture()));
            return s.page == ui::Page::Adjust && size >= 0 && full(size) && full(size + 1) && full(size + 2) && full(picture()) && g_cc.sel == size;
        };
        check(numbers("Edit the fit"), "Edit the fit: three numbers and the whole preview are there without scrolling");
        click(ui::Back);
        while (s.page != ui::Page::Home) click(ui::Back);
        click(ui::Close);
        frame();
        check(w.scroll == 0 && shown.rows[g_cc.sel].act == 9001, "closed: the wardrobe from its top");
""" + (r"""        // a folder that takes its time
        h.slow = true;
        click(ui::Open), click(ui::Browse);
        for (int i = 0; i < 8; ++i) h.later.size() > 1 ? h.later.front()(), h.later.pop_front() : void(), frame();
        check(s.looking() && from_heading() && find(ui::Item, 0) < 0, "a folder that takes its time: the page is there from its heading");
        h.answer(), frame(), h.answer(), frame(), frame();
        check(list_is_there("its answer comes"), "and moves to the list when it comes");
        click(ui::Back);
        click(ui::Browse);
        frame();
        if (!s.looking()) { for (const auto& r : shown.rows) if (r.text == "Desktop") { click(r.act, r.arg); break; } frame(); }
        check(s.looking(), "another one that takes its time");
        ++g_cc.sel;  // the player goes on through the places meanwhile
        frame();
        const int own = g_cc.sel, own_scroll = w.scroll;
        const std::string on = shown.rows[own].text;
        h.answer(), frame(), h.answer(), frame(), frame();
        check(find(ui::Item, 0) >= 0 && g_cc.sel == own && shown.rows[own].text == on && w.scroll == own_scroll, "a player who has moved meanwhile stays on their row");
        while (s.page != ui::Page::Home) click(ui::Back);
        // Edit the fit, which reads the saved garment beside the game
        edit("Near");
        check(s.page != ui::Page::Adjust, "Edit the fit waits for its files");
        for (int i = 0; i < 6; ++i) h.answer(), frame();
        check(numbers("its files come"), "and opens on its numbers");
        h.slow = false;
        while (s.page != ui::Page::Home) click(ui::Back);
        // F5 closed and opened again on it; the search of F5 on a row of its own
        click(ui::Browse), frame();
        for (int i = 0; i < 12; ++i) ++g_cc.sel, frame();
        g_cc.open = false, frame(), g_cc.open = true, frame();
        check(list_is_there("F5 opened again"), "F5 opened again: the list");
        g_cc.sel = 4, ++g_cc.top, finder_ui::quietRow = 4, click(ui::Up);
        g_cc.sel = 4, frame();
        check(g_cc.sel == 4 && full(4), "a row the search went to is not left");
        finder_ui::quietRow = -1, frame(), frame();
        check(g_cc.sel == 4, "nor afterwards");
        while (s.page != ui::Page::Home) click(ui::Back);
        // the old way
        g_cfg.page_scroll = false;
        click(ui::Browse), frame();
        check(w.scroll == 0 && shown.rows[g_cc.sel].act == 9001, "page_scroll=0: at the top, as in 0.42.4");
        click(ui::Back);
        h.slow = true;
        g_cc.sel = int(shown.rows.size()) - 1, frame();
        check(w.scroll > 0, "scrolled down");
        edit("Near");
        for (int i = 0; i < 6; ++i) h.answer(), frame();
        check(s.page == ui::Page::Adjust && w.scroll == 0 && shown.rows[g_cc.sel].act == 9001, "Edit the fit, with its files read beside the game: at the top as well");
        h.slow = false, g_cfg.page_scroll = true;
        while (s.page != ui::Page::Home) click(ui::Back);
        click(ui::Close);
""" if new else "") + r"""    }
    printf("%d failed\n", failed);
    return failed != 0;
}
"""
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    (t / "home").mkdir()
    (t / "scroll.cpp").write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-DMGS_TEST_PINS", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread", "-I", str(src), "-I", str(src / "garment_studio"),
                    str(t / "scroll.cpp"), "-o", str(t / "scroll")], check=True)
    subprocess.run([str(t / "scroll"), str(t / "home")], check=True, timeout=60)
publish = creator[creator.index("void cc_publish_rows("):]
assert publish.index("iu_select(v);") < publish.index("gs_aim(v);") < publish.index("cc_pick_hold_tick();"), "the rows that go to the screen do not ask where the page opens"
assert "v.lead=v.studio=-1;" in creator[creator.index("void cc_build(CcView& v)"):], "a page keeps the row of the last one"
assert re.search(r"iu_rows\(v,page\)", wear) and "if(gs_rows(v,page)){  // Custom clothing is open" in wear
print("PASS Custom clothing opens on its own rows: the list of files, the preview with the numbers")
