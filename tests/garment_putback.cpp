// SPDX-License-Identifier: GPL-3.0-or-later
// tests/garment_putback.py: "Put back the last deleted" after a garment was saved again with other colours only. The library
// functions themselves (garment_studio/gs_library.hpp), called the way the converter calls them (helper_main.cpp: "save",
// "remove", "restore"). Written so that it also compiles against 0.42.6, where the same steps are refused.
#include "garment_studio/gs_library.hpp"
#include <cerrno>
#include <fcntl.h>
#include <cstdio>
#include <map>
#include <sys/syscall.h>
#include <unistd.h>
using namespace mgs;

// The n-th rename from now on is refused, as Windows refuses one while another program has a file of the folder open.
static int refuse = 0;
extern "C" int rename(const char* from, const char* to) noexcept
{
    if (refuse > 0 && --refuse == 0)
        return errno = EACCES, -1;
    return int(syscall(SYS_renameat, AT_FDCWD, from, AT_FDCWD, to));
}

static int bad = 0;
static void check(bool ok, const std::string& what)
{
    printf("%s %s\n", ok ? "PASS" : "FAIL", what.c_str());
    fflush(stdout);
    bad += !ok;
}
static Plan plan_of(const std::string& label, char file, int sex = 2)
{
    Plan p;
    p.source = "/shop/" + label + ".glb";
    p.source_sha256 = std::string(64, file);
    p.source_size = 1000;
    p.sex = sex;
    p.parts = {0};
    p.label = label;
    return p;
}
static Plan in_colour(Plan p, int rgb) { return p.region_rgb[0] = rgb, p; }
// The trash is read by whole seconds. A garment that goes there in a test is made one second older for each later one, so
// that the test need not wait (`to_trash` names a folder "<seconds>-<number>-<lead>-<id>").
static void older(const fs::path& plugins)
{
    std::error_code ec;
    std::vector<fs::path> all;
    for (const auto& e : fs::directory_iterator(lib::trash_dir(plugins), ec))
        all.push_back(e.path());
    for (const auto& p : all) {
        const std::string n = p.filename().string();
        const size_t dash = n.find('-');
        fs::rename(p, p.parent_path() / (std::to_string(std::stoull(n.substr(0, dash)) - 1) + n.substr(dash)));
    }
}
static lib::Entry put(const fs::path& plugins, const Plan& p, const std::string& replace = {})
{
    Fitted f;
    f.sex = p.sex, f.kind = p.kind;
    f.pos = {V3{0, 0, 0}, V3{1, 0, 0}, V3{0, 1, 0}};
    f.nrm.assign(3, V3{0, 0, 1});
    f.uv.resize(3), f.region.assign(3, 0), f.weld = {0, 1, 2}, f.joint.resize(3), f.weight.resize(3);
    f.idx = {0, 1, 2};
    f.auto_colours.resize(1), f.colours.resize(1), f.region_area = {1.f};
    if (const int c = p.region_rgb[0]; c >= 0)
        f.colours[0] = {uint8_t(c >> 16), uint8_t(c >> 8), uint8_t(c)};
    f.adjust = p.adjust;
    const fs::path job = lib::jobs_dir(plugins) / ("job-" + lib::stamp());
    fs::create_directories(job);
    write_file_atomic(job / "fit.mgf", mgf_write(f));
    older(plugins);
    return lib::save(plugins, p, job, std::nullopt, replace);
}
static void drop(const fs::path& plugins, const lib::Entry& e)
{
    older(plugins);
    lib::remove(plugins, e.sex, e.id);
}
// the answer of one press: the id that came back, "+" behind it when two changed places, or why not
static std::string back(const fs::path& plugins, const std::string& worn = {}, int sex = 2)
{
    const auto press = [&](auto lead) -> std::string {
        if constexpr (requires { lib::restore_last(plugins, lead, std::vector<std::string>{}, nullptr); }) {
            bool changed = false;
            const std::string id = lib::restore_last(plugins, lead, worn.empty() ? std::vector<std::string>{} : split(worn, ','), &changed);
            return id + (changed ? "+" : "");
        } else
            return lib::restore_last(plugins, lead);
    };
    try {
        return press(sex);
    } catch (const Error& e) {
        return std::string("refused: ") + e.what();
    }
}
// what the list of a lead shows: id -> the fit's checksum, which holds the colours; "damaged" for one that is not whole
static std::map<std::string, std::string> shown(const fs::path& plugins, int sex = 2)
{
    std::map<std::string, std::string> m;
    for (const auto& e : lib::list(plugins, sex))
        m[e.id] = e.ok ? e.fit_sha256 : "damaged: " + e.problem;
    return m;
}
static size_t folders(const fs::path& plugins, int sex = 2)
{
    std::error_code ec;
    size_t n = 0;
    for (const fs::path& d : {lib::trash_dir(plugins), lib::lead_dir(plugins, sex)})
        for (const auto& e : fs::directory_iterator(d, ec))
            n += e.is_directory();
    return n;
}

int main()
{
    const fs::path top = fs::temp_directory_path() / ("putback-" + lib::stamp());
    const Plan red = plan_of("Red shirt", 'a'), blue = plan_of("Blue trousers", 'b');
    {
        const fs::path p = top / "plain";
        const auto a = put(p, red), b = put(p, blue);
        drop(p, a);
        check(shown(p).size() == 1 && back(p) == a.id && shown(p) == std::map<std::string, std::string>{{a.id, a.fit_sha256}, {b.id, b.fit_sha256}},
              "a deleted garment comes back, as before");
        check(back(p) == "refused: nothing to put back", "and then there is nothing to put back");
    }
    {
        const fs::path p = top / "fit";
        const auto a = put(p, red), b = put(p, blue);
        drop(p, a);
        Plan wider = blue;
        wider.adjust.width = 1.1f;
        const auto b2 = put(p, wider, b.id);
        check(b2.id != b.id && back(p) == b.id && back(p) == a.id && shown(p).size() == 3, "after a changed fit: the old one, then the one deleted before it, as before");
    }
    {   // GARMENT-STUDIO.md, step 6: "the old one can be put back with Put back the last deleted"
        const fs::path p = top / "colours";
        const auto a = put(p, red), b = put(p, blue);
        drop(p, a);
        const auto b2 = put(p, in_colour(blue, 0x00ff00), b.id);
        check(b2.id == b.id && b2.fit_sha256 != b.fit_sha256 && shown(p) == std::map<std::string, std::string>{{b.id, b2.fit_sha256}},
              "saved again with other colours only: one row, the same id");
        const size_t all = folders(p);
        const std::string one = back(p);
        check(one == b.id + "+" && shown(p) == std::map<std::string, std::string>{{b.id, b.fit_sha256}}, "press 1: the garment is back in its old colours (" + one + ")");
        const std::string two = back(p);
        check(two == a.id && shown(p) == std::map<std::string, std::string>{{a.id, a.fit_sha256}, {b.id, b.fit_sha256}},
              "press 2: the garment deleted before that save is back (" + two + ")");
        const std::string three = back(p);
        check(three == b.id + "+" && shown(p) == std::map<std::string, std::string>{{a.id, a.fit_sha256}, {b.id, b2.fit_sha256}},
              "press 3: the new colours again (" + three + ")");
        check(folders(p) == all, "nothing was lost and nothing was doubled");
    }
    {   // three versions: each one can be reached, in the order they were saved
        const fs::path p = top / "three";
        std::vector<lib::Entry> v;
        for (const int rgb : {0x111111, 0x222222, 0x333333})
            v.push_back(put(p, in_colour(blue, rgb), v.empty() ? "" : v[0].id));
        std::string seen;
        for (int i = 0; i < 6; ++i) {
            const std::string said = back(p);
            const auto now = shown(p);
            for (size_t k = 0; k < v.size(); ++k)
                if (said == v[0].id + "+" && now.size() == 1 && now.begin()->second == v[k].fit_sha256)
                    seen += char('1' + k);
        }
        check(seen == "213213", "three versions of one garment take turns: " + (seen.empty() ? back(p) : seen));
        check(folders(p) == 3, "and all three are still there");
    }
    {   // a worn one keeps its place: its row is what takes it off
        const fs::path p = top / "worn";
        const auto b = put(p, blue);
        const auto b2 = put(p, in_colour(blue, 0x00ff00), b.id);
        const std::string said = back(p, "some-hat-12345678," + b.id);
        check(said.find("refused: you wear the one") == 0 && shown(p) == std::map<std::string, std::string>{{b.id, b2.fit_sha256}} && folders(p) == 2,
              "the one in its place is worn: nothing changes, and the reason is said (" + said + ")");
        check(back(p, "some-hat-12345678") == b.id + "+" && shown(p)[b.id] == b.fit_sha256, "taken off, it works");
    }
    {   // Windows refuses to move a folder while another program has a file in it open
        const fs::path p = top / "refused";
        const auto b = put(p, blue);
        const auto b2 = put(p, in_colour(blue, 0x00ff00), b.id);
        const std::map<std::string, std::string> green{{b.id, b2.fit_sha256}};
        refuse = 1;
        std::string said = back(p);
        refuse = 0;
        check(said == "refused: the saved garment is in use and could not be moved" && shown(p) == green && folders(p) == 2,
              "the one in its place is in use: nothing changes (" + said + ")");
        refuse = 2;
        said = back(p);
        refuse = 0;
        check(said == "refused: the saved garment could not be put back" && shown(p) == green && folders(p) == 2,
              "the old one is in use: the one in its place stands there again (" + said + ")");
        check(back(p) == b.id + "+" && shown(p)[b.id] == b.fit_sha256, "at the next press it works");
    }
    {   // the leads stay apart, also when a name holds the other's
        const fs::path p = top / "leads";
        const auto his = put(p, plan_of("My lucia tee", 'c', 1)), hers = put(p, plan_of("My jason tee", 'c', 2));
        const auto his2 = put(p, in_colour(plan_of("My lucia tee", 'c', 1), 0x00ff00), his.id);
        const auto hers2 = put(p, in_colour(plan_of("My jason tee", 'c', 2), 0x00ff00), hers.id);
        const std::string first = back(p, {}, 1);
        check(first == his.id + "+" && shown(p, 1)[his.id] == his.fit_sha256 && shown(p, 2)[hers.id] == hers2.fit_sha256, "Jason's press changes only his garment (" + first + ")");
        check(back(p, {}, 2) == hers.id + "+" && shown(p, 2)[hers.id] == hers.fit_sha256 && back(p, {}, 1) == his.id + "+" &&
                  shown(p, 1)[his.id] == his2.fit_sha256, "and Lucia's only hers");
    }
    std::error_code ec;
    fs::remove_all(top, ec);
    printf("%s garment_putback: %d wrong\n", bad ? "FAIL" : "PASS", bad);
    return bad ? 1 : 0;
}
