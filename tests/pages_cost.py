#!/usr/bin/env python3
"""What the lists of saved characters and recovery copies cost the game's own thread (0.42.7; #52, #67).

pages_beside (0.42.5) read the files beside the game, but every list was still taken apart on the game's own thread, with every
line of every file: 40 saved characters took 7 ms every three seconds, a thousand recovery copies 100 ms every five seconds
(each load, Replace, Rename and Remove leaves such a copy and none is ever deleted, so there are more of them every week). It is
done beside the game now. Production code from creator.inc and sharing.inc over the stand-ins of slots_beside.py and
character_sharing.py. Measured is the processor time of the game's thread alone, against the whole work done on it as with
pages_beside=0 in the same run, so a slow or busy machine changes nothing."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tests"))
import slots_beside  # noqa: E402

common = r"""
#include <time.h>
double spent() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
template <class F> double cpu(F f) { const double a = spent(); f(); return spent() - a; }
// A saved character as F5 writes it: some 400 lines, 15 KB.
std::string look(int n, const std::string& more = "") {
    std::string s = "# name Character " + std::to_string(n) + "\n# Modmee profile 2\nlook cs_mandy\nsize 1.0000\nskin " + std::to_string(n % 100) + "\n" + more;
    char line[64];
    for (int i = 0; i < 400; ++i) s += (std::snprintf(line, sizeof line, "c %08x %.6f\n", 0x1000u + unsigned(i) * 77u, i * .001), line);
    return s + "# End Modmee profile 2\n";
}
int bad = 0;
void verdict(const char* what, double beside, double whole) {
    const bool ok = beside < whole / 5;
    std::printf("  %s: %s: %.2f ms of the game's own thread for a new list, %.2f ms when it does everything itself\n", ok ? "ok" : "FAILED", what, beside, whole);
    bad += !ok;
}
"""

saved = common + r"""
int main(int, char** v) {
    folder(fs::path(v[1]) / "saved");
    fs::create_directories(g_dir / "modmee_saved");
    for (int n = 1; n <= 40; ++n) std::ofstream(at(n), std::ios::binary) << look(n);
    double whole = 1e9, beside = 1e9;
    for (int round = 0; round < 5; ++round) {
        g_cfg.pages_beside = false;
        g_cc_slots_at = -1e9;
        whole = std::min(whole, cpu(cc_slots_page));
        g_cfg.pages_beside = true;
        opened();
        g_now += 10;
        double most = 0;  // the longest of the ticks around a new list
        const unsigned had = g_cc_slots_news;
        while (g_cc_slots_news == had) most = std::max(most, cpu(cc_slots_page)), std::this_thread::sleep_for(std::chrono::microseconds(300));
        beside = std::min(beside, most);
    }
    check(g_cc_slots.size() == 40 && listed(17) == "Character 17" && g_cc_slots[16].changes >= 400, "all 40 are listed");
    verdict("40 saved characters", beside, whole);
    g_disk.stop();
    return bad + failed != 0;
}
"""

copies = common + r"""
int main(int, char** v) {
    g_dir = v[1];
    fs::create_directories(sh::recovery());
    for (int n = 0; n < 400; ++n) {
        const std::string b = look(n);
        std::ofstream(sh::recovery() / (sh::target(PERSCHAR_LUCIA) + "-" + sh::hex(sh::digest(b)) + ".slot"), std::ios::binary) << b;
    }
    std::ofstream(sh::recovery() / (sh::target(PERSCHAR_LUCIA) + "-0000000000000000.slot"), std::ios::binary) << look(1);  // not what its name says
    std::ofstream(sh::recovery() / (sh::target(PERSCHAR_LUCIA) + "-1.slot"), std::ios::binary) << look(2).substr(0, 3000);  // cut off
    sh::history = true;
    g_cc_who = PERSCHAR_LUCIA;
    double whole = 1e9, beside = 1e9;
    for (int round = 0; round < 3; ++round) {
        whole = std::min(whole, cpu(sh::scan));
        g_cfg.pages_beside = true;
        g_now += 10;
        double most = 0;
        sh::cards.clear();
        while (sh::cards.empty()) most = std::max(most, cpu([] { CcView view; sh::rows(view); })), std::this_thread::sleep_for(std::chrono::milliseconds(1));
        beside = std::min(beside, most);
    }
    const bool all = sh::cards.size() == 400 && sh::invalid == 2 && std::any_of(sh::cards.begin(), sh::cards.end(), [](auto& c) { return c.label.starts_with("Lucia / skin 17 Character 17  ["); });
    std::printf("  %s: 400 recovery copies are listed, the two that are not whole are counted (%zu, %d)\n", all ? "ok" : "FAILED", sh::cards.size(), sh::invalid);
    bad += !all;
    verdict("400 recovery copies", beside, whole);
    std::fflush(stdout);
    std::_Exit(bad != 0);
}
"""


def sharing_program():
    text = (root / "tests/character_sharing.py").read_text()
    env = {"__file__": str(root / "tests/character_sharing.py"), "__name__": "sharing"}
    exec(compile(text[:text.rindex("with tempfile.TemporaryDirectory() as d:")], "character_sharing", "exec"), env)
    code = env["code"]
    assert "bool pages_beside=false;" in code
    return "#include <chrono>\n#include <cstdio>\n#include <fstream>\n#include <string>\n#include <thread>\n" + code[:code.index("int main(int argc,char**argv){")] + copies


if __name__ == "__main__":
    os.environ.setdefault("LC_ALL", "C.UTF-8")
    pages = slots_beside.program
    programs = {"saved": pages[:pages.index("int main(int, char** v) {")] + saved, "copies": sharing_program()}
    with TemporaryDirectory() as tmp:
        failed = False
        builds = {}
        for name, code in programs.items():
            (Path(tmp) / f"{name}.cpp").write_text(code)
            builds[name] = subprocess.Popen(["clang++", "-std=c++20", "-O2", "-w", "-pthread", "-I", str(root / "source/src"), "-I", str(root / "tests"), str(Path(tmp) / f"{name}.cpp"), "-o", str(Path(tmp) / name)])
        for name, build in builds.items():
            assert build.wait() == 0, name
            ran = subprocess.run([str(Path(tmp) / name), str(Path(tmp) / f"{name}-home")], timeout=100, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            print(f"{name}\n{ran.stdout}", end="", flush=True)
            failed |= ran.returncode != 0
    if failed:
        raise SystemExit("FAILED")
    print("PASS the lists of saved characters and recovery copies are taken apart beside the game")
