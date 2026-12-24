// SPDX-License-Identifier: GPL-3.0-or-later
// modmee_online.exe - Modmee's Sketchfab sign-in window (F5 -> Models), and nothing else. F5 starts it for one request at a
// time, in a job object that ends it with the game or on Cancel, and reads its lines:
//   PROGRESS <pct> <text> | M <where the file lies> | OK <answer> | FAIL <reason>
//   models --provider sf --mode login     opens the window (websession.hpp); only with F5's pipes
//                                         (--title plain: one fixed title, as in 0.42.4)
//   models --provider sf --mode logout    forgets the sign-in on this PC
//   models --provider sf --mode address --id ID    asks the signed-in window where the file of that model lies
// Searching, pictures and the download itself are requests of the editor (inside.hpp), and the converter modmee_garment.exe
// looks into the file. Without this program F5 still searches; until 0.42.5 it did all of that.
#include <windows.h>
#include <cstdio>
#include <filesystem>
#include <map>
#include <string>
#include <vector>
#include "garment_studio/gs_util.hpp"

namespace mgs::models { int runWindows(const std::map<std::string, std::string>&); }

int wmain(int argc, wchar_t** argv)
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    std::vector<std::string> v;
    for (int i = 1; i < argc; ++i)
        v.push_back(mgs::u8(std::filesystem::path(argv[i])));
    if (v.size() == 1 && v[0] == "--version") {
        puts("Modmee Online 1 (" MODMEE_VERSION ")");
        return 0;
    }
    if (v.empty() || v[0] != "models") {
        puts("FAIL usage: modmee_online models --provider sf --mode login|logout|address ...");
        return 2;
    }
    std::map<std::string, std::string> options;
    for (size_t i = 1; i + 1 < v.size(); i += 2) {
        if (v[i].rfind("--", 0) != 0) {
            puts("FAIL bad arguments");
            return 2;
        }
        options[v[i]] = v[i + 1];
    }
    return mgs::models::runWindows(options);
}
