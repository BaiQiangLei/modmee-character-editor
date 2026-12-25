// gs_tools.hpp - the optional tools that bring a whole character in ("Import as character"): which Python, which pack.py and
// which folder with the six decoded body files. Until 0.42.6 any mistake in one of the three settings got the same words as no
// setup at all, and the folder had to be named although Modmee fills one itself (Custom clothing > Game files). Every
// sentence here is for a player: it names the one setting to mend, holds no path, and fits F5's 180 characters.
#pragma once
#include "gs_reference.hpp"
#include <utility>

namespace mgs::tools {
struct Found {
    fs::path python, pack, rig;
    bool own_rig = false;  // MODMEE_FR1_RIG is not set: the folder Modmee filled itself
    std::string wrong{};   // what is missing, for F5; empty: all three are there
};

// A user variable as a path. Explorer's "Copy as path" puts quotes around it.
inline fs::path setting(const fs::path& value)
{
    std::string s = trim(u8(value));
    if (s.size() >= 2 && s.front() == '"' && s.back() == '"')
        s = trim(s.substr(1, s.size() - 2));
    return from_u8(s);
}

// The six files pack.py asks for (gta6imp/autofit.py REFERENCES), by name. It checks each one by its SHA-256 itself.
inline bool six_files(const fs::path& dir)
{
    std::error_code ec;
    for (const std::string& name : ref::body_names(2))
        if (!fs::is_regular_file(dir / (name + ".zdd"), ec))
            return false;
    return ref::has_carrier_files(dir);
}

inline Found find(const fs::path& plugins, const fs::path& python, const fs::path& pack, const fs::path& rig)
{
    std::error_code ec;
    Found f{setting(python), setting(pack), setting(rig)};
    if (f.python.empty() && f.pack.empty()) {
        f.wrong = "Character import needs its optional setup (Python and the character tools, a download of their own): see "
                  "Playable characters in GARMENT-STUDIO.md. Garments work without it.";
        return f;
    }
    const std::string again = " Then start the launcher again.";
    if (!f.python.is_absolute() || !fs::is_regular_file(f.python, ec))
        f.wrong = std::string("MODMEE_MODEL_PYTHON ") + (f.python.empty() ? "is not set" : "is not the full path of a python.exe") +
                  ". Enter the python.exe that has NumPy, SciPy and Pillow." + again;
    else if (!f.pack.is_absolute() || f.pack.filename() != "pack.py" || !fs::is_regular_file(f.pack, ec) || is_link(f.pack))
        f.wrong = std::string("MODMEE_CHARACTER_PACK ") + (f.pack.empty() ? "is not set" : "is not the full path of pack.py") +
                  ". That file is in the character tools, Modmee's second download." + again;
    else if (!f.rig.empty() && (!f.rig.is_absolute() || !fs::is_directory(f.rig, ec) || is_link(f.rig)))
        f.wrong = "MODMEE_FR1_RIG is not the full path of a folder. Correct it, or remove it: Modmee then takes its own body files." + again;
    else if (f.rig.empty()) {
        f.rig = plugins / "modmee_garments" / "reference";
        f.own_rig = true;
        if (!six_files(f.rig))
            f.wrong = "The game's body files are not there yet. In F5 open Clothes, Custom clothing, Game files and read them with "
                      "your vicerpf.exe once. Then add the character again.";
    }
    return f;
}

// What to say when Python itself stopped at a package ("ModuleNotFoundError: No module named 'numpy'"); empty: it did not.
// The pack.py of 0.42.5 and 0.42.6 ends that way, a later one says it itself.
inline std::string missing_package(const std::string& output)
{
    const auto at = output.rfind("ModuleNotFoundError");
    if (at == std::string::npos)
        return {};
    const auto from = output.find('\'', at), to = from == std::string::npos ? from : output.find('\'', from + 1);
    const std::string name = to == std::string::npos ? "" : output.substr(from + 1, to - from - 1);
    for (const auto& [module, called] : {std::pair{"numpy", "NumPy"}, std::pair{"scipy", "SciPy"}, std::pair{"PIL", "Pillow"}})
        if (name == module || name.rfind(std::string(module) + ".", 0) == 0)
            return std::string("The Python in MODMEE_MODEL_PYTHON has no ") + called + ". Packages in your user folder do not "
                   "count. Make an environment (py -3.12 -m venv) and install NumPy, SciPy and Pillow there.";
    return "The character tools are not complete. Unpack their whole download once more into a new folder and point "
           "MODMEE_CHARACTER_PACK to its pack.py.";
}
// A reason of pack.py for F5: plain characters, at most 180 of them. Unlike label_text it leaves the names of files and
// settings whole (modmee_people.txt).
inline std::string reason(const std::string& said)
{
    std::string s;
    for (unsigned char c : said)
        if (c >= 32 && c < 127 && c != '|' && s.size() < 180)
            s += char(c);
    return trim(s);
}
}  // namespace mgs::tools
