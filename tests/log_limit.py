"""modmee.log does not grow for ever (0.42.5, log_limit).

Players' logs had up to 17 MB: every start of the game wrote on in the same file. The real logf(), the lines of core_init()
that open the log and the real core/log_limit.hpp write files here, and this script reads them line by line:
  - old sessions go, oldest first; everything this session wrote is there;
  - a session that alone is too long keeps its beginning and its newest part, with one line about the gap in between;
  - no half lines, no lost ones apart from the gap, also with four threads writing during the work;
  - the file cannot be opened: nothing is lost, and it is tried again later;
  - log_limit=0: byte for byte what 0.42.4 wrote.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
from _tried import says_if_tried

root = Path(__file__).resolve().parents[1]
plugin = (root / "source/src/plugin.cpp").read_text()
MB = 1024 * 1024
SANITIZE = sys.argv[1] if len(sys.argv) > 1 else "address,undefined"  # by hand also: thread


def part(start, end, take_end=True):
    i = plugin.index(start)
    j = plugin.index(end, i)
    return plugin[i:j + len(end) if take_end else j]


has = "void log_keep()" in plugin
opening = plugin[plugin.index('    g_log = _wfopen((g_dir / MM_BASE L".log").c_str(), L"ab");'):]
opening = opening[:opening.index("    if (g_adopted[0]")]
tick = part('extern "C" __declspec(dllexport) void core_tick(double dt)', "\n}\n")
source = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <chrono>
#include <filesystem>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "core/file_lane.hpp"
""" + ('#include "core/log_limit.hpp"\n' if has else "") + r"""
struct SYSTEMTIME { int wHour = 1, wMinute = 2, wSecond = 3, wMilliseconds = 4; };
void GetLocalTime(SYSTEMTIME* t) { *t = {}; }
FILE* wide(const std::filesystem::path& p) { return fopen(p.c_str(), "ab"); }
#define _wfopen(p, m) wide(p)
#define MM_BASE ""
#define L
#define MM_NAME "modmee"
#define CORE_VERSION "0"
std::filesystem::path g_dir;
FILE* g_log = nullptr;
double g_now = 0;
modmee::FileLane& g_disk = *new modmee::FileLane;
""" + ("modmee::LogLimit& g_log_limit = *new modmee::LogLimit;\n" if has else "") + "struct { double log_ms = 0; uint32_t log_lines = 0; } g_tkl; thread_local bool t_in_tick = false; int64_t tk_qpc() { return 0; } double tk_ms(int64_t) { return 0; }\n" + \
    part("void logf(const char* fmt, ...)", "\n}\n") + \
    (part("void log_keep()", "\n}\n") if has else "") + r"""
void on_tick(void*, double) {}
""" + tick.replace('extern "C" __declspec(dllexport) ', "") + r"""
// folder, limit in MB, lines, bytes of a line, threads, what: "" or "gone" (the file cannot be opened for a while)
int main(int argc, char** argv) {
    g_dir = argv[1];
    const int most = atoi(argv[2]), lines = atoi(argv[3]), wide_line = atoi(argv[4]), threads = atoi(argv[5]);
    const bool gone = argc > 6 && !strcmp(argv[6], "gone");
    const auto log = g_dir / ".log", away = g_dir / "away";
#define L
    {
""" + opening.replace('L".log"', '".log"').replace('L"ab"', '"ab"') + r"""
    }
""" + ("    g_log_limit.most(uint64_t(most) * 1024 * 1024);\n" if has else "    (void)most;\n") + r"""
    const std::string fill(size_t(wide_line), 'x');
    std::vector<std::thread> others;
    std::atomic<int> alive{threads - 1}, begun{0};
    auto write = [&](int who, bool wait = false) {
        for (int n = 0; n < lines; ++n) {
            logf("w%d n%d %s", who, n, fill.c_str());
            if (n == 0) for (++begun; begun < threads;) std::this_thread::yield();  // (a busy server starts one of them late: all are here now)
            if (who == 0 && n % 50 == 0) core_tick(0);
            if (wait && n % 50 == 0) g_disk.wait();
        }
    };
    for (int k = 1; k < threads; ++k) others.emplace_back([&, k] { write(k); --alive; });
    uint64_t top = 0;
    if (!gone) write(0);
    else {
        // The log's name leads nowhere: the open file goes on under another one.
        std::filesystem::rename(log, away);
        write(0);
        g_disk.wait();
        printf("away %llu\n", (unsigned long long)std::filesystem::file_size(away));
        std::filesystem::rename(away, log);
        write(0, true);  // (the disk's thread may start late: more would have come by then, and more goes)
    }
    while (alive > 0) core_tick(0), std::this_thread::sleep_for(std::chrono::milliseconds(1));
    for (auto& t : others) t.join();
    // As in the game: ticks go on when nothing much is written.
    for (int n = 0; n < 5; ++n) { core_tick(0); g_disk.wait(); top = std::filesystem::file_size(log); }
    logf("core unloaded");
    g_disk.stop();
    fclose(g_log);
    printf("size %llu\n", (unsigned long long)top);
}
"""

LOADER = "01:02:03.004 [loader] ---- loader 0.4.4 started; core at C:\\game\\plugins\n01:02:03.004 [loader] VISE version 0.9.1\n"
fails = 0


def ok(good, what):
    global fails
    print(("ok   " if good else "FAIL ") + what)
    fails += not good


def old_sessions(size):
    """Sessions of earlier starts, about `size` bytes, each line with its own number."""
    out, n, have = [], 0, 0
    while have < size:
        out.append(LOADER)
        have += len(LOADER)
        for _ in range(4000):
            out.append(f"01:02:03.004 [{n:8.2f}] old {n} " + "o" * 120 + "\n")
            have += len(out[-1])
            n += 1
    return "".join(out)


def runs(numbers):
    """[1,2,3,7,8] -> [(1,3),(7,8)]"""
    out = []
    for n in numbers:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return [tuple(r) for r in out]


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "log.cpp").write_text(source)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-Wall", "-Wextra", "-Werror", "-pthread", "-fsanitize=" + SANITIZE, "-I", str(root / "source/src"),
                    str(t / "log.cpp"), "-o", str(t / "log")], check=True)

    def play(name, before, most, lines, wide, threads=1, what="", then=0):
        folder = t / name
        folder.mkdir(exist_ok=True)
        if before is not None:
            (folder / ".log").write_bytes((before + LOADER).encode())
        r = subprocess.run([str(t / "log"), str(folder), str(most), str(lines), str(wide), str(threads), what], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (name, r.returncode, r.stderr[-400:])
        return (folder / ".log").read_bytes().decode(), r.stdout

    def whole(text):
        """No half and no mixed lines: each has the time in front and its own words to the end."""
        bad = [l for l in text.split("\n")[:-1] if not re.fullmatch(r"01:02:03\.004 (\[loader\] .*|\[ *[0-9.]+\] (old \d+ o{120}|w\d n\d+ x+|---- modmee core 0 loaded|core unloaded|log: \d+ KB of .*))", l)]
        return text.endswith("\n") and not bad

    def numbers(text, who):
        return [int(n) for n in re.findall(rf"\] {who} ?n?(\d+) ", text)]

    def notes(text):
        return re.findall(r"^01:02:03\.004 \[ *[0-9.]+\] log: (\d+) KB of (.*)$", text, re.M)

    # 17 MB of earlier starts, then a short session.
    before = old_sessions(17 * MB)
    text, _ = play("old", before, 8, 500, 80)
    ok(len(text) <= 8 * MB, f"17 MB of earlier starts: the file has {len(text) / MB:.1f} MB afterwards, 8 at the most")
    ok(numbers(text, "w0") == list(range(500)) and text.count("---- modmee core 0 loaded") == 1, "every line of this session is there")
    old = numbers(text, "old")
    last = before.count("] old ") - 1
    ok(whole(text) and runs(old) == [(old[0], last)] and len(text) > 3.9 * MB, "of the earlier ones the newest part is, without a gap, about 4 MB, no half lines")
    gap = notes(text)
    lost = before.encode().index(b"] old %d " % old[0]) if old else 0
    ok(len(gap) == 1 and text.startswith("01:02:03.004 [    0.00] log: ") and "older lines" in gap[0][1] and "8 MB (log_limit in modmee.ini)" in gap[0][1]
       and abs(int(gap[0][0]) - lost / 1024) < 2, f"the first line says how much is missing: {gap}")

    # The game starts again: the file is under the limit now, nothing is taken from it.
    again, _ = play("old", text, 8, 500, 80)
    ok(again.startswith(text) and whole(again), "the next start leaves a file under the limit as it is")

    # One session of 30 MB, after 3 MB of earlier ones: its beginning and its newest part.
    text, _ = play("long", old_sessions(3 * MB), 8, 100000, 280)
    n = numbers(text, "w0")
    parts = runs(n)
    ok(len(text) <= 8 * MB + MB, f"30 MB in one session: the file has {len(text) / MB:.1f} MB")
    ok(len(parts) == 2 and parts[0][0] == 0 and parts[1][1] == 99999 and whole(text), f"its beginning and its newest part, nothing else missing: lines {parts}")
    first = text[:text.index("] log: ")] if "] log: " in text else ""
    ok(text.startswith(LOADER) and "---- modmee core 0 loaded" in first and 200 * 1024 < len(first) <= 256 * 1024, f"the beginning starts with the loader's lines and has {len(first) / 1024:.0f} KB")
    gap = notes(text)
    line = len("01:02:03.004 [    0.00] w0 n50000 ") + 280 + 1
    ok(len(gap) == 1 and "this session and everything before it" in gap[0][1] and len(parts) == 2 and abs(int(gap[0][0]) * 1024 / line - (parts[1][0] - parts[0][1])) < 60,
       f"one line about the gap, with everything that went: {gap}")
    ok(len(text) - len(first) > 3.5 * MB, f"the newest part has {(len(text) - len(first)) / MB:.1f} MB")

    # A small limit, as a player may set it.
    text, _ = play("small", old_sessions(3 * MB), 1, 30000, 100)
    parts = runs(numbers(text, "w0"))
    ok(len(text) <= 1.2 * MB and whole(text) and len(parts) == 2 and parts[0][0] == 0 and parts[1][1] == 29999 and text.startswith(LOADER), f"log_limit=1: {len(text) / MB:.2f} MB, lines {parts}")

    # Four threads write while the file is made shorter.
    text, _ = play("threads", old_sessions(9 * MB), 8, 40000, 200, 4)
    each = [runs(numbers(text, f"w{k}")) for k in range(4)]
    ok(whole(text) and len(text) <= 8 * MB + 3 * MB, f"four threads at once: whole lines, {len(text) / MB:.1f} MB")
    gap = notes(text)
    lost = sum(len(f"01:02:03.004 [    0.00] w{k} n{n} ") + 201 for k in range(4) for n in set(range(40000)) - set(numbers(text, f"w{k}")))
    ok(all(len(p) <= 2 and p[0][0] == 0 for p in each) and any(p[-1][1] == 39999 for p in each) and len(gap) == 1 and abs(int(gap[0][0]) - lost / 1024) < 2,
       f"what is missing is the gap and nothing else: {lost // 1024} KB, {gap}, {each}")

    # Nobody can open the file by its name for a while.
    text, out = play("gone", old_sessions(9 * MB), 8, 20000, 100, 1, "gone")
    away = int(re.search(r"away (\d+)", out)[1])
    n = numbers(text, "w0")
    ok(away > 11 * MB, f"the file cannot be opened: it is written on as before ({away / MB:.1f} MB)")
    ok(whole(text) and len(text) <= 8 * MB + MB and runs(n) == [(0, 19999), (0, 19999)], f"and made shorter when it can be opened again: {len(text) / MB:.1f} MB, lines {runs(n)}")

    # 0 = as in 0.42.4.
    before = old_sessions(9 * MB)
    text, _ = play("none", before, 0, 5000, 100)
    want = before + LOADER + "01:02:03.004 [    0.00] ---- modmee core 0 loaded\n" + "".join(f"01:02:03.004 [    0.00] w0 n{k} {'x' * 100}\n" for k in range(5000)) + "01:02:03.004 [    0.00] core unloaded\n"
    ok(text == want, "log_limit=0: byte for byte as in 0.42.4")

readme = (root / "README.md").read_text()
row = re.search(r"^\| `log_limit` \| 8 \(the default; new in 0\.42\.5\): (.+) \|$", readme, re.M)
ok(bool(row) and "0 = as in 0.42.4" in row[1] and says_if_tried(row[1]), "README: a row for log_limit")
ok('"log_limit=8\\n"' in plugin and "int log_limit = 8;" in plugin and 'k == "log_limit"' in plugin and "g_log_limit.most(uint64_t(g_cfg.log_limit)" in plugin, "modmee.ini: written, read and used")
print("PASS" if not fails else f"FAILED {fails}")
sys.exit(bool(fails))
