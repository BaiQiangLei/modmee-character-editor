#pragma once
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>

// modmee.log when the plugins folder cannot be written (0.42.7): the game may stand where Windows does not let it write, and then the
// file that would say so could not be written either. It goes into the user's folder for temporary files, where the note on the
// screen says it is (start_note.inc). Loader and core write the same file. Tested in tests/start_note.py.
namespace modmee {
inline std::wstring log_elsewhere(const std::wstring& name)
{
    // The note says %TEMP%, so it is that one (GetTempPath would take TMP first). Windows itself is asked: the C runtime's getenv
    // would bring its whole list of the environment into modmee.asi, and with it a function that changes the environment.
    wchar_t dir[1024];
    const DWORD n = GetEnvironmentVariableW(L"TEMP", dir, 1024);
    if (!n || n >= 1024)
        return {};
    std::filesystem::path at(dir);
    at /= name;
    return at.wstring();
}
// `fresh`: the loader's first line of a start. Older ones are of no use there.
inline FILE* open_elsewhere(const std::wstring& name, bool fresh)
{
    const std::wstring at = log_elsewhere(name);
    return at.empty() ? nullptr : _wfopen(at.c_str(), fresh ? L"wb" : L"ab");
}
}  // namespace modmee
