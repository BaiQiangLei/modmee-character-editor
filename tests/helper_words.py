"""A helper program that is missing or that Windows does not start: F5 says why and what to do (#116, #131, #132; 0.42.5).

Up to 0.42.4 Custom clothing said "modmee_garment.exe is missing ... (reinstall this build)" or "it did not start (error 225)":
the player installed again, the virus scanner took the file again. The lines of garment_studio.inc that find this when
they start a program run here, for both programs and for the answers of Windows that matter.
Since 0.42.6 modmee_online.exe is the sign-in window and nothing else: its words begin with what works without it. A package may
come without it, so when it is not there F5 says only that: no fault, no virus scanner, nothing to install again.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
text = (root / "source/src/garment_studio.inc").read_text()


def part(begin, end):
    assert text.count(begin) == 1, begin
    i = text.index(begin)
    return text[i:text.index(end, i) + len(end)]


words = part("std::string helper_words(", "\n}\n") if "std::string helper_words(" in text else ""
missing = part("    if (!std::filesystem::is_regular_file(exe, ec)) {", "\n    }\n")
refused = part("    if (!ok) {\n        if(commit)CloseHandle(commit);", "\n    }\n")
source = r"""
#include <cstdarg>
#include <cstdio>
#include <filesystem>
#include <string>
using DWORD = unsigned long; using HANDLE = void*;
void CloseHandle(HANDLE) {}
std::string g_line;
void logf(const char* f, ...) { char b[900]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); g_line = b; }
""" + words + r"""
bool gone(bool online, std::string& why)
{
    const std::filesystem::path exe = "/nowhere/helper.exe"; std::error_code ec; (void)online;
""" + missing + r"""    return true;
}
bool blocked(bool online, DWORD err, std::string& why)
{
    const bool ok = false; HANDLE commit = nullptr, rd = nullptr; (void)online;
""" + refused + r"""    return true;
}
int fails = 0;
void look(const char* what, bool started, const std::string& why, std::initializer_list<const char*> has, std::initializer_list<const char*> not_)
{
    bool ok = !started && why.size() < 330 && g_line.find(why) != std::string::npos;
    for (const char* w : has) ok = ok && why.find(w) != std::string::npos;
    for (const char* w : not_) ok = ok && why.find(w) == std::string::npos;
    printf("%s %s: %s\n", ok ? "ok  " : "FAIL", what, why.c_str());
    fails += !ok;
    g_line.clear();
}
int main()
{
    std::string why;
    const char* only = "Only the sign-in window is missing: search works, and so do downloads with an API token. ";
    const auto first = [&] { if (why.rfind(only, 0)) printf("FAIL the first line: %s\n", why.c_str()), ++fails; };
    bool r = gone(false, why);
    look("the converter is not there", r, why, {"modmee_garment.exe is missing", "plugins\\modmee_core", "virus scanner", "Leave it on", "#116"}, {"modmee_online", "sign-in", "API token"});
    r = gone(true, why);
    look("the sign-in window is not there", r, why, {"There is no sign-in window in this installation (modmee_online.exe).", "Search works without it", "API token"},
         {"modmee_garment", "scanner", "missing", "install this", "#116"});
    for (DWORD e : {225ul, 226ul}) {
        r = blocked(false, e, why);
        look("Windows names a virus", r, why, {"your virus scanner blocks modmee_garment.exe", "(error 22", "Leave it on", "#116"}, {"sign-in", "API token"});
        r = blocked(true, e, why); first();
        look("Windows names a virus in the sign-in window", r, why, {"Your virus scanner blocks modmee_online.exe", "(error 22", "Leave it on", "#116"}, {"modmee_garment"});
    }
    for (DWORD e : {5ul, 1260ul, 4551ul}) {
        r = blocked(true, e, why); first();
        look("Windows refuses", r, why, {"Windows does not let modmee_online.exe start", std::to_string(e).c_str(), "Most often", "Leave it on", "#116"}, {"our virus scanner blocks"});
    }
    // not a scanner's doing, as far as anybody can tell: no blame
    r = blocked(false, 193, why);
    look("another error", r, why, {"it did not start (error 193)"}, {"scanner"});
    r = blocked(true, 193, why); first();
    look("another error of the sign-in window", r, why, {"It did not start (error 193)"}, {"scanner"});
    puts(fails ? "FAILED" : "PASS");
    return fails != 0;
}
"""
with tempfile.TemporaryDirectory() as t:
    exe = Path(t) / "words"
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-x", "c++", "-", "-o", str(exe)], input=source, text=True, check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
