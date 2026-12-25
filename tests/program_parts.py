"""The converter converts and nothing else; every program says who it is.

Until 0.42.3 one hidden program did both: it converted clothes and it held the Sketchfab search, the sign-in window, a
local web server and access to Windows' store of passwords. It was the one file of the package that virus scanners named.
Now modmee_garment.exe has no network code. Since 0.42.6 the search, the pictures and the files of F5 -> Models are requests
of the editor itself, in one small file: modmee_online.exe is the sign-in window and nothing else, and the converter looks
into the files.

  python -B tests/program_parts.py                   what the build puts together (offline)
  python -B tests/program_parts.py out/Release       the built Windows files: functions they import, version, manifest
"""
from hashlib import sha256
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"source/src"
sys.path.insert(0, str(ROOT/"tools"))
import release_pe

NOT_CODE = re.compile(r'//[^\n]*|/\*(?:.|\n)*?\*/')
NETWORK = re.compile(r"\b(?:WinHttp\w+|Internet(?:Open|Connect)\w*|URLDownload\w*|WSAStartup|socket\s*\(|Cred(?:Read|Write|Delete)\w*|BCryptGenRandom|"
                     r"ShellExecute\w*|CreateCoreWebView2\w*|ICoreWebView2\w*)|<(?:winhttp|wininet|winsock2?|ws2tcpip|wincred|shellapi|WebView2)\.h>")


def closure(*names):
    """the files a program is made of: its sources and every project file they include"""
    todo, seen = [SRC/n for n in names], {}
    while todo:
        path = todo.pop().resolve()
        if path in seen:
            continue
        seen[path] = text = NOT_CODE.sub(" ", path.read_text(encoding="utf-8"))
        for name in re.findall(r'^\s*#\s*include\s+"([^"]+)"', text, re.M):
            found = [p for p in (path.parent/name, SRC/name) if p.is_file()]
            assert found, f"{path.name} includes {name}"
            todo.append(found[0])
    return seen


cmake = re.sub(r"#[^\n]*", "", (ROOT/"source/CMakeLists.txt").read_text(encoding="utf-8"))
targets = {name: files.split() for name, files in re.findall(r"add_(?:executable|library)\((\w+)\s+([^)]*)\)", cmake)}


def sources(target):
    return [f.removeprefix("src/") for f in targets[target] if f.startswith("src/")]


converter = closure(*sources("modmee_garment"))
found = {f"{p.name}: {m.group(0)}" for p, text in converter.items() for m in NETWORK.finditer(text)}
assert not found, "the converter holds network, sign-in or password code: " + ", ".join(sorted(found))
for words in re.findall(r"target_(?:link_libraries|include_directories)\(modmee_garment\s+([^)]*)\)", cmake):
    assert "WEBVIEW2" not in words and "winhttp" not in words, "the converter is linked with " + words
print(f"PASS the converter: {len(converter)} source files, no network, sign-in window, local server, password store or browser start")

# The package may keep a program of an older release (release_pe.KEPT), as long as its source is still the one of that release.
for name, (_, version, made_of) in release_pe.KEPT.items():
    files = closure(*sources(name.removesuffix(".exe")))
    now = sha256("".join(f"{p.relative_to(SRC).as_posix()}\n{files[p]}\n" for p in sorted(files)).encode()).hexdigest()
    assert now == made_of, f"the source of {name} changed since {version}: take it out of KEPT in tools/release_pe.py and pack the new build"
    print(f"PASS {name} may stay the file of {version}: its {len(files)} source files are the same, comments aside")

# The editor goes online in two places: GTAFits' pages, and the search, pictures and files of F5 -> Models. One kind of request
# each, made of the same few calls, and no sign-in window, local server or password store in the game's process.
editor = closure(*sources("modmee_core"))
online_in = {}
for p, text in editor.items():
    for m in NETWORK.finditer(text):
        online_in.setdefault(p.name, set()).add(m.group(0))
browser_start = {n: calls for n, calls in online_in.items() if calls <= {"<shellapi.h>", "ShellExecuteW"}}  # (opens a folder or page of the player's)
assert set(online_in)-set(browser_start) == {"gtafits_net.cpp", "net_windows.cpp"}, online_in
assert online_in["net_windows.cpp"] == online_in["gtafits_net.cpp"], "the editor uses a new network function: " + str(online_in)
assert all(call == "<winhttp.h>" or call.startswith("WinHttp") for call in online_in["net_windows.cpp"]), online_in["net_windows.cpp"]
assert "src/models/net_windows.cpp" not in targets["character"]
print("PASS the editor goes online in gtafits_net.cpp and models/net_windows.cpp only, with the same WinHTTP calls in both")

# modmee_online.exe is the sign-in window: signing in, signing out, and the one question the site answers only there. No
# connection of its own, no local server, no password store, no picture decoder, no archive, no model, and on disk only the
# date of the sign-in (marker.hpp).
online = closure(*sources("modmee_online"))
text = "\n".join(online.values())
found = {m.group(0) for words in online.values() for m in NETWORK.finditer(words)}
assert found and all("WebView2" in call for call in found), "the sign-in program has more than its window: " + ", ".join(sorted(found))
more = {p.name for p in online} & {"service.hpp", "gltfzip.hpp", "gs_pipeline.hpp", "thumbnail.inc", "net.hpp", "inside.hpp", "oauth.hpp", "app_signin.hpp"}
assert not more, "the sign-in program holds " + ", ".join(sorted(more))
WRITES = re.compile(r"\b(?:write_(?:file|text)_atomic|ofstream|fopen\w*|_wfopen\w*|CreateFile\w*|WriteFile)\b")
writes = {p.name for p, words in online.items() if p.parent.name == "models" and WRITES.search(words)}
assert writes == {"marker.hpp"}, f"the sign-in program writes files in {sorted(writes)}"
assert re.findall(r'mode=="(\w+)"', text) == ["login", "logout", "address"], "the sign-in program does something else"
studio = (SRC/"garment_studio.inc").read_text(encoding="utf-8")
assert 'online = !args.empty() && args[0] == "models"' in studio and "exe_path(online)" in studio
page = NOT_CODE.sub(" ", (SRC/"models/browser.inc").read_text(encoding="utf-8"))
assert 'const bool program=b.hub||mode=="login"||(mode=="logout"&&b.window);' in page  # (without that window F5 ends an old sign-in itself)
assert re.findall(r'\bstart\(\{"(\w+)"', page) == ["models", "unpack"], "F5 -> Models starts something else"
assert re.findall(r'\bstart\(\{"models","--provider","sf","--mode","(\w+)"', page) == ["address"]
assert '"unpack"' in converter[(SRC/"garment_studio/helper_main.cpp").resolve()], "the converter lost unpack"
# Signing in through the player's own browser needs an app registration. No build has one, so no program has its parts.
assert re.search(r"static_assert\(\s*!registration\(false\)\.enabled\(\)\s*&&\s*!registration\(true\)\.enabled\(\)\s*\)", text)
for program in ("modmee", "modmee_core", "character", "modmee_garment", "modmee_online"):
    assert "app_signin.hpp" not in {p.name for p in closure(*sources(program))}, program
print(f"PASS modmee_online.exe is the sign-in window: {len(online)} source files, no connection of its own, and on disk only the date of the sign-in")
print("PASS F5 starts it for sign-in, sign-out and the address of a file, modmee_garment.exe to look into files, no program for the rest")

# The loader draws one thing itself, the note over the game when VISE does not fit (note_window.inc). tools/release_pe.py refuses a
# file with a library it does not expect, and the real files are packed only on the day of a release: so the list is held against
# the source here.
loader = "\n".join(closure(*sources("modmee")).values())
windows = {"kernel32.dll"} | {library for library, calls in {
    "user32.dll": r"\w*Window\w*|\w*Message\w*|RegisterClassW|DrawTextW|FillRect|FrameRect|InflateRect|BeginPaint|EndPaint|GetDC|ReleaseDC",
    "gdi32.dll": r"CreateFontW|CreateSolidBrush|SelectObject|DeleteObject|SetTextColor|SetBkMode|TextOutW|BitBlt",
    "shell32.dll": r"Shell\w+|SHGet\w+", "advapi32.dll": r"Reg(?:Open|Get|Query|Set)\w+", "ole32.dll": r"Co(?:Initialize|Create)\w+"}.items()
    if re.search(rf"(?<![\w:.>])(?:{calls})\s*\(", loader)}
assert release_pe.IMPORTS["modmee.asi"] == windows, f"the loader needs {sorted(windows)}, tools/release_pe.py allows {sorted(release_pe.IMPORTS['modmee.asi'])}"
assert not NETWORK.search(loader), "the loader goes online"
print(f"PASS the loader: {', '.join(sorted(windows))}, as the packer expects it")

named = dict(re.findall(r'modmee_identity\((\w+)\s+(\S+)\s+"[^"]+"\)', cmake))
assert set(named.values()) == set(release_pe.EXPORTS), named
rc = (ROOT/"source/res/version.rc.in").read_text(encoding="utf-8")
for part in ("GPL-3.0-or-later", "https://github.com/Modmee/modmee-character-editor", "@MODMEE_VERSION@", "@FILE@", f'"{release_pe.PRODUCT}"'):
    assert part in rc, part
assert "src/plugin.cpp core_version" in cmake and not re.search(r"\d+\.\d+\.\d+", rc), "the version has one place: CORE_VERSION"
print("PASS every program and library carries product, version, licence and address, the version from CORE_VERSION")

if len(sys.argv) > 1:
    for name in sorted(release_pe.EXPORTS):
        data = (Path(sys.argv[1])/name).read_bytes()
        libraries = release_pe.verify(name, data)
        if name in release_pe.PROGRAMS:
            assert data.count(b'level="asInvoker"')+data.count(b"level='asInvoker'") == 1, name+": manifest"
            assert b"requireAdministrator" not in data and b"highestAvailable" not in data, name
        for text in (data, data[0::2], data[1::2]):      # as it is, and both ways UTF-16 text can lie
            m = re.search(rb"[A-Za-z]:\\(?:Users|s6)\\|/home/|\.pdb\0", text, re.I)
            assert not m, f"{name}: a private path, {text[max(0, m.start()-20):m.end()+60]!r}"
        print(f"PASS {name}: {', '.join(libraries)}")
