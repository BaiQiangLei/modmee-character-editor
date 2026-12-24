"""modmee_online.exe is the Sketchfab sign-in window and nothing else (0.42.6).

The real models/windows.cpp runs here, all of the program but its window: Windows' few calls and the window itself
(websession.hpp) are stand-ins that note what they are asked. Checked: it signs in, signs out and asks the signed-in window
where a file lies, refuses everything else, prints one address and no answer of the site, and leaves nothing on disk but the
date of the sign-in.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
text = (src / "models/windows.cpp").read_text(encoding="utf-8")
needs = re.findall(r"^\s*#\s*include\s+(<[^>]+>)", text, re.M)
assert needs == ["<windows.h>"], "the sign-in program needs more of Windows than its window: " + ", ".join(needs)

windows = r"""
#pragma once
using DWORD = unsigned long; using HANDLE = void*; using BOOL = int;
constexpr DWORD STD_INPUT_HANDLE = 10, STD_OUTPUT_HANDLE = 11, STD_ERROR_HANDLE = 12, FILE_TYPE_PIPE = 3, HANDLE_FLAG_INHERIT = 1;
HANDLE GetStdHandle(DWORD); DWORD GetFileType(HANDLE); BOOL SetHandleInformation(HANDLE, DWORD, DWORD);
BOOL ReadFile(HANDLE, void*, DWORD, DWORD*, void*);
"""
main = r"""
#undef NDEBUG
#include <cassert>
#include <unistd.h>
#include <windows.h>
#include "models/marker.hpp"
#include "models/websession.hpp"
#include "models/wire.hpp"
using namespace mgs;
using std::string;
namespace web = mgs::models::web;
namespace mgs::models { int runWindows(const std::map<string, string>&); }

const string ID(32, 'a'), HOST = "https://sketchfab-prod-media.s3.amazonaws.com";
fs::path home;
bool pipes = true, cleared = true;
char typed = '1';                         // what F5 writes into the pipe after the window closed; 0 = nothing
int windowsOpened = 0, signedOut = 0;
bool named = false;
std::vector<std::vector<string>> asked;   // the window's questions, in order
std::vector<std::vector<web::Reply>> answers;

HANDLE GetStdHandle(DWORD n) { return reinterpret_cast<HANDLE>(n); }
DWORD GetFileType(HANDLE) { return pipes ? FILE_TYPE_PIPE : 2; }
BOOL SetHandleInformation(HANDLE, DWORD, DWORD) { return 1; }
BOOL ReadFile(HANDLE, void* to, DWORD, DWORD* got, void*) { *got = typed ? 1 : 0; if (typed) *static_cast<char*>(to) = typed; return typed != 0; }
namespace mgs::models::web {
fs::path defaultProfile() { return home; }
string signIn(const Options& o) { ++windowsOpened; named = o.named; assert(o.visible && o.profile == home && o.origin == L"https://sketchfab.com"); return "player"; }
bool signOut(const Options& o) { ++signedOut; assert(o.profile == home); return cleared; }
std::vector<Reply> fetchAll(const Options& o, const std::vector<string>& paths, size_t limit, bool probeMe)
{
    assert(o.profile == home && probeMe && limit == (paths.size() == 1 ? size_t(64) << 10 : size_t(2) << 20));
    asked.push_back(paths);
    assert(!answers.empty());
    auto a = answers.front();
    answers.erase(answers.begin());
    return a;
}
}
struct Ran { int code; string out; };
Ran run(std::map<string, string> o)
{
    o.emplace("--provider", "sf");
    asked.clear();
    fflush(stdout);
    FILE* f = tmpfile();
    const int old = dup(1);
    dup2(fileno(f), 1);
    const int code = models::runWindows(o);
    fflush(stdout);
    dup2(old, 1);
    close(old);
    rewind(f);
    Ran r{code, {}};
    for (int c; (c = fgetc(f)) != EOF;) r.out += char(c);
    fclose(f);
    // Whatever happened: the only thing this program ever leaves behind is the date.
    for (const auto& e : fs::recursive_directory_iterator(home)) assert(e.path().filename() == "modmee-signed-in.txt");
    return r;
}
string last(const Ran& r) { auto l = split(r.out, '\n'); while (!l.empty() && l.back().empty()) l.pop_back(); return l.empty() ? "" : l.back(); }
models::WebMarker mark() { return models::WebMarker(home); }
void fails(std::map<string, string> o, const string& words, size_t questions, bool stillSignedIn)
{
    const auto r = run(o);
    if (r.code != 1 || last(r) != "FAIL " + words || asked.size() != questions || (mark().until() > 0) != stillSignedIn || !answers.empty()) {
        printf("wanted: %s (%zu questions)\ngot (%zu questions, signed in %d): %s\n", words.c_str(), questions, asked.size(), mark().until() > 0, r.out.c_str());
        assert(false);
    }
    assert(r.out.find("http") == string::npos && r.out.find("M file") == string::npos);
}
int main(int, char** argv)
{
    home = fs::path(argv[1]) / "Modmee" / "SketchfabBrowser";
    fs::create_directories(home);
    const std::map<string, string> address{{"--mode", "address"}, {"--id", ID}};

    // Everything else is gone, for either site.
    for (const char* mode : {"search", "load", "session", "", "Login"})
        fails({{"--mode", mode}, {"--id", ID}, {"--query", "hat"}, {"--plugins", argv[1]}}, "Unknown sign-in action.", 0, false);
    for (const char* mode : {"login", "logout", "address", "search"})
        fails({{"--provider", "hub"}, {"--mode", mode}, {"--id", "1"}}, "Invalid provider.", 0, false);
    assert(!windowsOpened && !signedOut);
    puts("PASS search, load, session and VRoid Hub are not in this program");

    // Signing in: only from F5, kept only when F5 says so.
    pipes = false;
    fails({{"--mode", "login"}}, "Start sign-in from Models.", 0, false);
    assert(!windowsOpened);
    pipes = true;
    typed = 0;
    fails({{"--mode", "login"}}, "Sign-in cancelled.", 0, false);
    typed = 'x';
    fails({{"--mode", "login"}}, "Sign-in cancelled.", 0, false);
    assert(windowsOpened == 2 && signedOut == 2);
    typed = '1';
    auto r = run({{"--mode", "login"}});
    assert(!r.code && last(r) == "OK models until " + std::to_string(mark().until()) && mark().until() > std::time(nullptr) + 29 * 86400 && named);
    assert(!run({{"--mode", "login"}, {"--title", "plain"}}).code && !named && windowsOpened == 4 && signedOut == 2);
    puts("PASS signing in: only with F5's pipes, kept only after F5's word, the title as F5 wants it");

    // Where a file lies: the documented answer needs one question, the site's own a second one.
    const string file = HOST + "/archives/t.glb?X-Amz-Signature=abc";
    answers = {{{401, "", "/v3/models/" + ID + "/download"}, {200, R"({"gltf":{"url":")" + file + R"(","size":1234,"expires":300}})", "/i/models/" + ID + "/download"}}};
    r = run(address);
    assert(!r.code && asked.size() == 1 && asked[0] == (std::vector<string>{"/v3/models/" + ID + "/download", "/i/models/" + ID + "/download",
        "https://api.sketchfab.com/v3/models/" + ID + "/download"}));
    models::Reader reader;
    for (const auto& line : split(r.out, '\n')) if (line.starts_with("M ")) reader.line(line);
    assert(reader.complete() && reader.page.cards.empty() && reader.page.file.url == file && reader.page.file.gltf && reader.page.file.size == 1234);
    const string archive = "/i/archives/latest?archiveType=glb&model=" + ID + "&textureMaxResolution=1024";
    answers = {{{200, R"({"status":"Authorized","latest":{"glb":[{"url":")" + archive + R"(","size":77,"textureMaxResolution":1024}]}})", "/i/models/" + ID + "/download"}},
               {{200, R"({"url":")" + file + R"(","size":78})", archive}}};
    r = run(address);
    reader = {};
    for (const auto& line : split(r.out, '\n')) if (line.starts_with("M ")) reader.line(line);
    assert(!r.code && asked.size() == 2 && asked[1] == std::vector<string>{archive} && reader.complete() && reader.page.file.url == file &&
        !reader.page.file.gltf && reader.page.file.size == 78 && r.out.find(archive) == string::npos);
    puts("PASS the address of a file: three addresses of the site at once, then its own archive address, and one line for F5");

    // Refusals, each in words. Only a login the site no longer knows ends the sign-in.
    const auto says = [&](int code, const string& body = {}) { answers = {{{code, body, "/i/models/" + ID + "/download"}}}; };
    says(429); fails(address, "Rate limit reached. Wait a few minutes before retrying.", 1, true);
    says(403); fails(address, "Sketchfab refused this download. The model may no longer be downloadable.", 1, true);
    says(404); fails(address, "Model not found. Search again.", 1, true);
    says(0); fails(address, "Provider connection failed. Check your network and retry.", 1, true);
    says(503); fails(address, "Provider returned HTTP 503.", 1, true);
    answers = {{{401, "", "/i/models/" + ID + "/download"}, {200, "", "me"}}};
    fails(address, "Sketchfab did not accept this login for downloads. Sign out, sign in again and retry.", 1, true);
    for (const string& body : {string(), string("<html>"), string("{}"), string("[1"), string(R"({"gltf":{"url":"https://example.org/x.zip"}})"),
                               string(R"({"gltf":{"url":"http://media.sketchfab.com/x.zip"}})"), string(1 << 20, '[')}) {
        says(200, body);
        r = run(address);
        assert(r.code == 1 && last(r).starts_with("FAIL ") && r.out.find("http") == string::npos && r.out.find("M file") == string::npos);
    }
    for (const char* id : {"", "abc", "../../../../../../../../../../x", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA?"})
        fails({{"--mode", "address"}, {"--id", id}}, "Invalid model selection.", 0, true);
    says(401); fails(address, "Session expired. Sign in again.", 1, false);
    fails(address, "Session expired. Sign in again.", 0, false);
    puts("PASS refusals and broken answers: in words, without an address, and only a login the site no longer knows ends the sign-in");

    // Signing out forgets the date even when the window could not delete its cookies.
    for (bool good : {true, false}) {
        assert(!run({{"--mode", "login"}}).code && mark().until());
        cleared = good;
        r = run({{"--mode", "logout"}});
        assert(r.code == (good ? 0 : 1) && last(r) == (good ? "OK models" : "FAIL Could not sign out on this PC.") && !mark().until());
    }
    puts("PASS signing out");
}
"""
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "stand-in").mkdir()
    (t / "stand-in/windows.h").write_text(windows)
    (t / "main.cpp").write_text(main)
    subprocess.run([os.environ.get("CXX", "clang++"), "-std=c++20", "-O0", "-g1", "-Wall", "-Wextra", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", "-I" + str(t / "stand-in"), "-I" + str(src), str(t / "main.cpp"), str(src / "models/windows.cpp"),
                    str(src / "models/websession.cpp"), "-o", str(t / "program")], check=True)
    (t / "local").mkdir()
    subprocess.run([str(t / "program"), str(t / "local")], check=True, timeout=60)
