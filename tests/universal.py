"""Offline release invariants. Uses synthetic binaries."""
from pathlib import Path
import sys
import subprocess
import tempfile
import hashlib
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
import package_universal as u

from _pe_fixture import image

version = "0.43.1"
for path in ("installer/START.txt", "installer/Window.cs", "installer/Pictures.cs", "source/src/plugin.cpp",
             "EDITOR-GUIDE.md", "README.md", "REBUILD.md", "NPC-VARIANTS.md", "CHARACTER-SHARING.md"):
    assert version in (root/path).read_text(encoding="utf-8"), path
assert 'AssemblyVersion("0.43.1.0")' in (root/"installer/Window.cs").read_text(encoding="utf-8")
for path in ("EDITOR-GUIDE.md", "README.md", "installer/START.txt", "source/src/creator.inc"):
    assert b"worldsmith by worldsmithh" in (root/path).read_bytes(), path

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    build = base / "Release"
    build.mkdir()
    # the build makes modmee_online.exe and character.bin too
    built = sorted({*u.lmb.BINARIES, "modmee_online.exe", "character.bin"})
    for k in built:
        (build / k).write_bytes(image(k))
    for name in ("modmee_character_1.asi", "modmee.ini", "modmee.log", "save.dat", "model.glb"):
        (build / name).write_bytes(b"private")
    folder = base / "stage"
    u.stage(build, folder)
    listed = {}
    for line in (folder/u.MANIFEST).read_text().splitlines():
        checksum, name = line.split("  ")
        content = (folder/"payload"/name).read_bytes()
        assert hashlib.sha256(content).hexdigest() == checksum
        assert name.split("/",1)[1] not in listed and content != b"private"
        listed[name.split("/",1)[1]] = name
    assert len(listed)==11 and all(name.startswith("editor/plugins/") for name in listed.values())
    assert {str(p.relative_to(folder/"payload").as_posix()) for p in (folder/"payload").rglob("*") if p.is_file()} == {*listed.values(), "files.sha256"}
    assert "plugins/modmee_language.ko-KR.tsv" in listed
    assert "plugins/modmee_core/modmee_garment.exe" in listed and "plugins/modmee_core/additem-hosts.txt" in listed
    assert not any("modmee_online" in p or "vise" in p.lower() or "luau" in p.lower() for p in listed), "left out of 0.42.5"
    # Only the tools for importing whole characters use this one, so it comes with them (tests/character_tools.py)
    assert not any("character.bin" in p or p.endswith(".bin") for p in listed), "character.bin is in the download of the character tools"
    assert set(u.EDITOR)=={p.name for p in (root/"plugins").iterdir() if p.is_file()}
    assert not any(p.endswith((".ini", ".cmd", ".ps1", ".log")) for p in listed)
    # README, "On Linux, by hand": merging the folder keeps what belongs to the player, because the ZIP has none of it
    assert not any("modmee_saved" in p or "modmee.ini" in p for p in listed)
    by_hand = (root/"README.md").read_text(encoding="utf-8").partition("**On Linux, by hand**")[2].partition("Still open on Linux")[0]
    assert all(word in by_hand for word in ("payload/editor/plugins", "Merge the two folders", "`modmee.ini`", "`modmee_saved`")), "README, Linux by hand"
    assert {"plugins/modmee.asi", "plugins/modmee_core/modmee_core.dll"} < {*listed}
    assert u.archive({"a":b"1","b":b"2"}) == u.archive({"b":b"2","a":b"1"})
    (build/"modmee.asi").write_bytes(b"MZbad")
    try:
        u.payload(build)
    except ValueError:
        pass
    else:
        raise AssertionError("unverified Windows architecture")
    print("PASS single payload, Windows x64, no VISE, no modmee_online.exe and no character.bin, portable paths and private-file exclusion")

    (build/"modmee.asi").write_bytes(image("modmee.asi"))
    # The finished package: the source and the tests lie beside it as a ZIP of their own, not inside
    guides = ("EDITOR-GUIDE.md", "NPC-VARIANTS.md", "CHARACTER-SHARING.md", "REBUILD.md", "GARMENT-STUDIO.md")
    tree = {n: (root/n).read_bytes() for n in (*u.preview_files(), "installer/START.txt", "installer/" + u.CONFIG, "LICENSE", "NOTICE.md", *guides)}
    tree |= {p.relative_to(root).as_posix(): p.read_bytes() for d in ("tools/characters", "tools/clothing") for p in (root/d).rglob("*")
             if p.is_file() and "__pycache__" not in p.parts}
    tree |= {n: (root/n).read_bytes() for n in ("tools/TattooStudio.html", "tools/README.md", "tools/prepare_character.py", "tools/material_colours.py", "tools/stock_colours.py")}
    u.sources = lambda: ("5"*40, tree)
    (folder/u.EXE).write_bytes(b"MZ" + (folder/u.MANIFEST).read_bytes() + u.manifest(u.preview_files()))
    for inside in (False, True):
        out = base/("inside" if inside else "beside")
        out.mkdir()
        u.finish(build, folder, out/"Modmee.zip", inside)
        assert {p.name for p in out.iterdir()} == {"Modmee.zip", "Modmee-source.zip"}
        with ZipFile(out/"Modmee.zip") as z:
            names = z.namelist()
            sums = dict(line.split("  ")[::-1] for line in z.read("SHA256SUMS.txt").decode().splitlines())
            assert sums == {n: hashlib.sha256(z.read(n)).hexdigest() for n in names if n != "SHA256SUMS.txt"}
            assert ("Modmee-source.zip" in names) == inside
            assert not any("modmee_online" in n or "vise" in n.lower() or "luau" in n.lower() or n.startswith("payload/runtime") for n in names), names
            assert sum(n.startswith("payload/editor/") for n in names) == 11 and "Licenses/NOTICE.md" in names
            assert z.read(u.CONFIG) == (root/"installer"/u.CONFIG).read_bytes(), "setup's file for .NET is not beside it"
            # The tools for importing whole characters are a download of their own. What works without them stays.
            theirs = [n for n in names if n.endswith(".bin") or n.startswith("tools/characters") or n == "tools/prepare_character.py"]
            assert not theirs, theirs
            kept = {n for n in tree if n.startswith("tools/clothing/")} | {"tools/TattooStudio.html", "tools/README.md", "tools/material_colours.py"}
            assert kept == {n for n in names if n.startswith("tools/")}, sorted(kept ^ {n for n in names if n.startswith("tools/")})
            alone = out/"unpacked"
            z.extractall(alone)
        # The material tool is in this ZIP and has to work with what is in it
        model, painted = base/"model.glb", out/"painted.glb"
        from material_colours import read, write
        if not model.exists():
            write(model, {"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}], "materials": [{"name": "Shirt"}]}, bytearray(4))
        said = subprocess.run([sys.executable, "-B", str(alone/"tools/material_colours.py"), str(model), str(painted), "--set", "0=336699"],
                              capture_output=True, text=True, cwd=alone)
        assert said.returncode == 0 and "Shirt" in said.stdout, said.stderr[-400:]
        assert [round(x, 2) for x in read(painted)[0]["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"]] == [.03, .13, .32, 1.]
        with ZipFile(out/"Modmee-source.zip") as z:
            assert set(z.namelist()) == {*tree, "REVISION.txt", "SOURCE-SHA256.txt"} and z.read("REVISION.txt") == b"5"*40 + b"\n"
        try:
            u.finish(build, folder, out/"again.zip", inside)
        except FileExistsError:
            assert not (out/"again.zip").exists(), "nothing half written"
        else:
            raise AssertionError("an older source ZIP would have been taken for this one")
    print("PASS finished package: no VISE, no modmee_online.exe, no character.bin and no character tools, the source as a file of its own")

    core = image("modmee_core.dll")
    for broken in (core.replace(b"core_tick", b"core_tock"), image("character.bin"),
                   core.replace(b"kernel32.dll", b"injected.dll"), core[:-1],
                   core.replace(b"PE\0\0d\x86", b"PE\0\0L\x01"), core[:96]):
        (build/"modmee_core.dll").write_bytes(broken)
        try:
            u.payload(build)
        except ValueError:
            continue
        raise AssertionError("bad core accepted")
    print("PASS export, module substitution, dependency, section truncation, architecture and short header rejection")

    # The two programs: only a console program without exports passes. The converter may not even be linked with
    # network, sign-in or window libraries; the sign-in window not with a connection of its own, sockets or graphics. That one is
    # not packed, so its rules are asked directly.
    def look(name):
        if name in u.lmb.BINARIES:
            return u.payload(build)["editor/plugins/modmee_core/"+name]
        u.release_pe.verify(name, (build/name).read_bytes())
        return (build/name).read_bytes()

    (build/"modmee_core.dll").write_bytes(image("modmee_core.dll"))
    for name, libraries in (("modmee_garment.exe", (b"winhttp.dll", b"ws2_32.dll", b"advapi32.dll", b"user32.dll", b"bcrypt.dll", b"gdi32.dll")),
                            ("modmee_online.exe", (b"winhttp.dll", b"wininet.dll", b"ws2_32.dll", b"bcrypt.dll", b"gdi32.dll"))):
        program = image(name)
        for broken in (image("modmee_core.dll"), image(name, exports={"core_init"}), bytearray(program[:156]) + b"\2\0" + program[158:],
                       *(program.replace(b"kernel32.dll", library.ljust(12, b"\0")) for library in libraries)):
            (build/name).write_bytes(bytes(broken))
            try:
                look(name)
            except ValueError as e:
                assert name in str(e), e
                continue
            raise AssertionError("bad program accepted")
        (build/name).write_bytes(program)
        assert look(name) == program
    print("PASS both programs: DLL, exports, GUI subsystem, network, sign-in and window imports rejected")

    # Every file says who it is, and all of them are of the version the source tree names
    for name in built:
        good = image(name)
        for broken in (image(name, ProductName="Other"), image(name, OriginalFilename="other.exe"), image(name, FileDescription=""),
                       image(name, FileVersion="0.0.1", ProductVersion="0.0.1"), image(name, LegalCopyright=""),
                       good[:216] + bytes(8) + good[224:]):
            (build/name).write_bytes(broken)
            try:
                look(name)
            except ValueError as e:
                assert name in str(e) and "version information" in str(e), e
                continue
            raise AssertionError("file without its version information accepted")
        (build/name).write_bytes(good)
    print("PASS version information: product, file name, version, licence")

    # A program that did not change keeps the file of an older release (release_pe.KEPT): exactly that file, with the version
    # that is written there. Every other one that names an older version is refused.
    name, table = "modmee_garment.exe", dict(u.release_pe.KEPT)
    old = image(name, FileVersion="0.0.1", ProductVersion="0.0.1")
    (build/name).write_bytes(old)
    for kept, fine in ((None, False), ((u.digest(old), "0.0.1", ""), True), ((u.digest(old), "0.0.2", ""), False),
                       (("0"*64, "0.0.1", ""), False)):
        u.release_pe.KEPT.clear()
        if kept:
            u.release_pe.KEPT[name] = kept
        try:
            assert look(name) == old and fine, "an older program accepted"
        except ValueError as e:
            assert not fine and name in str(e) and "version information" in str(e), e
    u.release_pe.KEPT.update(table)
    (build/name).write_bytes(image(name))
    assert look(name) == image(name)
    print("PASS a program of an older release: only the very file that release_pe.KEPT names")
