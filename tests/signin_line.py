"""A sign-in window the player closed is not written to modmee.log as a converter that failed (0.42.5), and one that is not
part of the package not as a converter that did not start (0.42.7).

The real poll() of garment_studio.inc runs here with a helper program that has ended: its words, its exit code and whether it was
the one that signs in are given, and the line in the log is compared. What the page shows (the answer) stays as it was.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
text = (root / "source/src/garment_studio.inc").read_text()


def part(start, end):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


words = "".join(part(f"std::string {name}(", "\n}\n") for name in ("ended_line", "unstarted_line") if f"std::string {name}(" in text)
source = r"""
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <vector>
using DWORD = unsigned long; using HANDLE = void*; using ULONGLONG = uint64_t;
constexpr DWORD STILL_ACTIVE = 259;
DWORD g_exit = 0;
ULONGLONG GetTickCount64() { return 5; }
bool GetExitCodeProcess(HANDLE, DWORD* c) { *c = g_exit; return true; }
bool WriteFile(HANDLE, const char*, DWORD, DWORD* w, void*) { *w = 1; return true; }
void CloseHandle(HANDLE) {}
double g_now = 0;
std::string g_line;
void logf(const char* f, ...) { char b[600]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_line = b; }
namespace mgs::models { struct Card { int photo = 0; }; struct Page { std::vector<Card> cards; }; struct Reader { Page page; bool complete() const { return true; } }; }
int g_local_avatar = 0;
struct Runner {
    mgs::models::Reader models;
    HANDLE proc = nullptr, commit = nullptr;
    bool signingIn = false;
    ULONGLONG deadline = 100;
    std::mutex mu;
    int pct = 0;
    std::string step, ok, fail, tail;
    bool eof = true, cancelled = false;
    double t0 = 0, eof_at = 0;
};
std::unique_ptr<Runner> g_run;
void stop(bool) { g_run.reset(); }
""" + words + part("int poll(int& pct, std::string& step", "\n}\n") + r"""
int fails = 0;
void look(const char* what, bool sign_in, DWORD code, const char* said, const char* fallback, int want, const std::string& answer, const std::string& line, bool started = true)
{
    g_run = std::make_unique<Runner>();
    g_run->proc = started ? &g_exit : nullptr;
    g_run->signingIn = sign_in, g_run->fail = said, g_run->tail = fallback, g_exit = code;
    if (started && !code) g_run->ok = said, g_run->fail.clear();
    int pct = 0;
    std::string step, got;
    const int r = poll(pct, step, got);
    const bool ok = r == want && got == answer && g_line == line;
    printf("%s %s: \"%s\"\n", ok ? "ok  " : "FAIL", what, g_line.c_str());
    if (!ok) printf("     wanted \"%s\", poll %d answer \"%s\"\n", line.c_str(), r, got.c_str());
    fails += !ok;
}
int main()
{
    const std::string s = "garment studio: ";
    look("the player closes the sign-in window", true, 1, "Sign-in window closed.", "", 2, "Sign-in window closed.", s + "the Sketchfab sign-in window was closed, nobody was signed in");
    look("the sign-in runs out of time", true, 1, "Sign-in expired. Try again.", "", 2, "Sign-in expired. Try again.", s + "the Sketchfab sign-in did not finish (exit 1): Sign-in expired. Try again.");
    look("the sign-in program stops without a word", true, 3, "", "", 2, "it stopped (exit 3)", s + "the Sketchfab sign-in did not finish (exit 3): it stopped (exit 3)");
    look("signed in", true, 0, "OK signed in", "", 1, "OK signed in", s + "converter OK: OK signed in");
    look("a garment that could not be read", false, 1, "The file has no meshes.", "", 2, "The file has no meshes.", s + "converter FAILED (exit 1): The file has no meshes.");
    look("a converter that crashed", false, 0xC0000005, "", "last line", 2, "last line", s + "converter FAILED (exit 3221225477): last line");
    const std::string none = "There is no sign-in window in this installation (modmee_online.exe).";
    look("a package without the sign-in window", true, 0, none.c_str(), "", 2, none, s + "the Sketchfab sign-in did not start: " + none, false);
    look("a converter that is missing", false, 0, "modmee_garment.exe is missing.", "", 2, "modmee_garment.exe is missing.", s + "converter did not start: modmee_garment.exe is missing.", false);
    look("a converter that did not start, without a word", false, 0, "", "", 2, "it did not start", s + "converter did not start: it did not start", false);
    puts(fails ? "FAILED" : "PASS");
    return fails != 0;
}
"""
with tempfile.TemporaryDirectory() as t:
    exe = Path(t) / "signin"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-x", "c++", "-", "-o", str(exe)], input=source, text=True, check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
