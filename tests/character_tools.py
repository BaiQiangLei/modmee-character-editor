"""The tools for importing a whole character are a download of their own, and they work from any folder.

Microsoft Defender deleted character.bin on 1 of 24 fresh Windows machines, where it was handed over alone. Only these tools use it,
and "Import as character" in F5 uses these tools. So the main package has neither (tests/universal.py), and this second one brings its
own character.bin: nothing has to be copied into the plugins folder. This makes it twice, unpacks it and imports a made-up model with
made-up rig files, as a player would: by hand, and from F5 through the real converter with the arguments it hands over.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import _garment_fixtures as f  # noqa: E402
import package_characters as c  # noqa: E402
import package_universal as u  # noqa: E402
from _browser_character import textured  # noqa: E402
from _pe_fixture import image  # noqa: E402

NOTICES = sorted(p.name for p in ROOT.glob("NOTICE*.md"))
PAGE = "https://github.com/Modmee/modmee-character-editor/releases/tag/v0.43.1"
GUIDE = "https://github.com/Modmee/modmee-character-editor/blob/v0.43.1/tools/characters/README.md"


def flat(name):
    return " ".join((ROOT/name).read_text(encoding="utf-8").replace("*", "").replace("`", "").split())


def anchors(text):
    """the addresses that GitHub gives the headings of a page"""
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ +(.+?) *$", text, re.M)}


# ---- the texts: the main package says what it does not have and where it is, whether or not the second file is on the page yet
for name in ("installer/START.txt", "README.md"):
    text = flat(name)
    assert "tools for importing a whole character are a download of their own" in text, name
    assert "on 1 of 24 fresh Windows machines" in text and "character.bin" in text, name+": why"
    assert PAGE in text, name+": where"
for name in ("installer/START.txt", "README.md", "GARMENT-STUDIO.md", "tools/README.md"):
    text = flat(name)
    old = re.findall(r"[^.]*(?:tools folder from this release|this release's tools folder|this release’s tools folder|with the included Windows module|"
                     r"Keep character\.bin beside|character\.bin and the shipped data files|This build's tools)[^.]*\.", text)
    assert not old, (name, old)
playable = (ROOT/"GARMENT-STUDIO.md").read_text(encoding="utf-8").partition("### Playable characters\n")[2].partition("\n## ")[0]
assert PAGE in playable and GUIDE+"#set-up" in playable and "MODMEE_CHARACTER_PACK" in playable, "the converter's own message sends players here"
known = anchors((ROOT/"tools/characters/README.md").read_text(encoding="utf-8"))
mine = anchors((ROOT/"tools/README.md").read_text(encoding="utf-8"))
for name in ("README.md", "GARMENT-STUDIO.md", "tools/README.md", "tools/characters/README.md"):
    text = (ROOT/name).read_text(encoding="utf-8")
    for mark in re.findall(r"tools/characters/README\.md#([\w-]+)", text):
        assert mark in known, (name, mark)
    for mark in re.findall(r"tools/README\.md#([\w-]+)", text):
        assert mark in mine, (name, mark)
    for target in re.findall(r"\]\((?!https?:|#)([^)#]+)(?:#[\w-]*)?\)", text):
        inside = ((ROOT/name).parent/target).resolve()
        assert inside.exists(), (name, target)
        if name != "README.md":  # (that one is the page of the source, which has all of it)
            assert inside.is_relative_to(ROOT/"tools/characters") == (name == "tools/characters/README.md"), (name, target, "is in the other package")
start = flat("tools/characters/START.txt")
for words in ("character.bin", "on 1 of 24 fresh Windows machines", "Trojan:Win32/Wacatac.B!ml", "Python 3.12", "NumPy, SciPy and Pillow",
              "MODMEE_CHARACTER_PACK", "MODMEE_MODEL_PYTHON", "MODMEE_FR1_RIG", "tools\\characters\\README.md"):
    assert words in start, words
for name in ("installer/START.txt", "tools/characters/START.txt", "tools/characters/README.md", "tools/README.md"):
    text = flat(name)
    if name == "installer/START.txt":  # (the rest of it is about other things that players turn off)
        text = text.partition("Not in this package")[2].partition("LMB before launch")[0]
    said = [w for w in ("false alarm", "false positive", "file is safe", "harmless", "exclusion", "turn off", "switch off", "disable") if w in text.lower()]
    assert text and not said, (name, said)
for name in ("installer/START.txt", "README.md", "GARMENT-STUDIO.md", "tools/README.md", "tools/characters/README.md", "tools/characters/START.txt"):
    # F5 does use them, for this one row and only with the optional Python setup
    assert "everything else in F5 works without it" in flat(name) and "Import as character" in flat(name), name+": what works without it"
print("PASS the texts say where the character tools are, why, what works without them, and lead to headings that exist")

with tempfile.TemporaryDirectory(prefix="modmee-character-tools-") as tmp:
    tmp = Path(tmp)
    build = tmp/"Release"
    build.mkdir()
    module = image("character.bin")
    (build/"character.bin").write_bytes(module)
    tree = {n: (ROOT/n).read_bytes() for n in ("LICENSE", *NOTICES, "README.md", "tools/README.md", "tools/prepare_character.py",
                                               "tools/material_colours.py", "tools/stock_colours.py", "tools/clothing/README.md",
                                               "plugins/modmee_people.txt")}
    tree |= {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in (ROOT/"tools/characters").rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    u.sources = lambda: ("5"*40, dict(tree))
    first, second = tmp/"first.zip", tmp/"second.zip"
    c.package(build, first)
    c.package(build, second)
    assert first.read_bytes() == second.read_bytes(), "the same bytes every time"
    try:
        c.package(build, first)
    except FileExistsError:
        pass
    else:
        raise AssertionError("an older package replaced")
    (build/"character.bin").write_bytes(image("modmee.asi"))
    try:
        c.package(build, tmp/"wrong.zip")
    except ValueError:
        assert not (tmp/"wrong.zip").exists()
    else:
        raise AssertionError("another program taken for character.bin")
    home = tmp/"Tools of mine, unpacked"/"somewhere"
    with ZipFile(first) as z:
        names = z.namelist()
        want = {"character.bin", "START HERE.txt", "REVISION.txt", "SHA256SUMS.txt", "tools/prepare_character.py", "tools/material_colours.py"}
        want |= {n for n in tree if n.startswith("tools/characters/")} - {"tools/characters/START.txt"}
        want |= {"Licenses/"+n for n in ("LICENSE", *NOTICES)} | {"tools/characters/modmee_people.txt"}
        assert set(names) == want and len(names) == len(want), sorted(set(names) ^ want)
        assert z.read("character.bin") == module and z.read("START HERE.txt") == tree["tools/characters/START.txt"]
        assert z.read("tools/characters/modmee_people.txt") == tree["plugins/modmee_people.txt"], "the same list as in the main package (#145)"
        sums = dict(line.split("  ")[::-1] for line in z.read("SHA256SUMS.txt").decode().splitlines())
        assert sums == {n: hashlib.sha256(z.read(n)).hexdigest() for n in names if n != "SHA256SUMS.txt"}
        assert not any(n.lower().endswith((".exe", ".dll", ".asi", ".cmd", ".ps1", ".bat")) for n in names)
        z.extractall(home)
    print("PASS the second download: character.bin, the character tools, licences and checksums, twice the same bytes")

    # ---- the made-up rig: a wrapper beside the real pack.py knows its pins. No check of the tools is switched off.
    rig = tmp/"rig"
    rig.mkdir()
    pins = {}
    for name, (buf, v) in {**f.body_files(2, True), **f.carrier_files()}.items():
        if name.startswith("gilet"):
            buf, v = textured(buf, v)
        (rig/(name+".zdd")).write_bytes(buf)
        pins[name] = (v, hashlib.sha256(buf).hexdigest().upper())
    actual = home/"tools/characters/pack.py"
    asked = tmp/"asked.json"
    start = tmp/"wrapper"/"pack.py"  # (the converter takes no other name)
    start.parent.mkdir()
    start.write_text("import json, runpy, sys\nopen(%r, 'w').write(json.dumps(sys.argv[1:]))\nsys.path.insert(0, %r)\nfrom gta6imp import autofit\n"
                     "assert autofit.REFERENCES.keys() == %r.keys()\nautofit.REFERENCES = %r\nrunpy.run_path(%r, run_name='__main__')\n"
                     % (str(asked), str(actual.parent), pins, pins, str(actual)))
    raw = f.rigged_shirt_glb(full=True)
    size = struct.unpack_from("<I", raw, 12)[0]

    def hero(name):
        """a model of its own for every import: the tools refuse one that is already there"""
        doc = json.loads(raw[20:20+size])
        doc["asset"]["generator"] = name
        head = json.dumps(doc).encode()
        head += b" "*(-len(head) % 4)
        path = tmp/(name+".glb")
        path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, len(raw)-size+len(head), len(head), 0x4e4f534a)+head+raw[20+size:])
        return path

    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")

    def run(*args, fails=False):
        p = subprocess.run([sys.executable, "-B", str(start), *map(str, args)], capture_output=True, text=True, env=env, cwd=home, timeout=170)
        assert (p.returncode != 0) == fails, (args, p.returncode, p.stdout[-400:], p.stderr[-800:])
        return p.stderr.strip().splitlines()[-1] if fails else p.stdout

    def game(name, people=True):
        plugins = tmp/name/"plugins"
        plugins.mkdir(parents=True)
        if people:
            (plugins/"modmee_people.txt").write_text("fixture=1")
        return plugins

    # ---- by hand
    first_hero = hero("first")
    run(first_hero, "--rig", rig, "--check")
    plugins = game("game")
    assert "There is no modmee.asi in this folder" in run(first_hero, "--rig", rig, "--plugins", plugins, fails=True), "no editor there"
    (plugins/"modmee.asi").write_bytes(b"inert fixture")
    run(first_hero, "--rig", rig, "--plugins", plugins)
    slot = plugins/"modmee_character_0.asi"
    assert slot.read_bytes() == module, "the character runs with the module of this download"
    assert not (plugins/"modmee_core").exists(), "nothing is copied into the folder of the editor"
    assert (plugins/"modmee_characters/selected.txt").read_text().split()[0] == "0" and json.loads((home/"tools/characters/slots.json").read_text())
    assert (plugins/"modmee_characters/0/modmee_people.txt").read_text() == "fixture=1", "the installed list goes first"
    print("PASS a whole character imported from a folder of its own: no character.bin in the plugins folder before, and none after")

    # ---- F5 > Models > Import as character: the real converter starts these tools
    converter = tmp/"modmee_garment"
    subprocess.run(["clang++", "-std=c++20", "-O0", "-Isource/src", "-DMGS_TEST_PINS", "source/src/garment_studio/helper_main.cpp",
                    "-o", str(converter)], cwd=ROOT, check=True)
    f5 = env | {"MODMEE_MODEL_PYTHON": sys.executable, "MODMEE_CHARACTER_PACK": str(start), "MODMEE_FR1_RIG": str(rig)}

    def press(name, plugins, fails=False):
        """what F5 does for this row: the converter looks at the model, the player reads its credit, the converter imports it"""
        model, job = hero(name), tmp/("job "+name)
        job.mkdir()
        (job/"source.txt").write_text(str(model))

        def converts(*args, code=0):
            p = subprocess.run([converter, *map(str, args)], capture_output=True, text=True, env=f5, timeout=170)
            assert p.returncode == code, (args, p.returncode, p.stdout[-600:], p.stderr[-300:])
            return p.stdout
        converts("inspect", "--job", job, "--avatar-preview", "yes", "--plugins", plugins)
        (job/"credit.txt").write_text("Sketchfab / Synthetic by Test Creator / CC0")
        (job/"title.txt").write_text("Synthetic "+name)
        digest = hashlib.sha256(model.read_bytes()).hexdigest()
        out = converts("avatar", "--job", job, "--plugins", plugins, "--sha", digest, "--rig-mode", "skin", code=int(fails))
        assert json.loads(asked.read_text()) == [str(model), "--rig", str(rig), "--plugins", str(plugins), "--browser-sha", digest,
                                                 "--browser-job", str(job)], asked.read_text()
        assert ("OK avatar" in out) != fails, out[-400:]
        return out

    own = home/"character.bin"
    older = module+b" of an older version"
    # (the first one has no list of people beside modmee.asi either, as in #145: Modmee has the list inside and goes on without it)
    without, beside = game("a game without", people=False), game("a game that has an older one")
    for plugins in (without, beside):
        (plugins/"modmee.asi").write_bytes(b"inert fixture")
    installed = beside/"modmee_core/character.bin"
    installed.parent.mkdir()
    installed.write_bytes(older)
    for plugins in (without, beside):
        press("own "+plugins.parent.name, plugins)
        assert (plugins/"modmee_character_0.asi").read_bytes() == module, "its own module first"
    assert not (without/"modmee_core").exists() and installed.read_bytes() == older
    print("PASS Import as character in F5: the converter runs the tools from their own folder, with and without an older character.bin in the game")
    listed = tree["plugins/modmee_people.txt"]
    assert (without/"modmee_characters/0/modmee_people.txt").read_bytes() == listed, "the tools' own list when the game's folder has none (#145)"
    assert (beside/"modmee_characters/0/modmee_people.txt").read_text() == "fixture=1" and not (without/"modmee_people.txt").exists()
    mine = home/"tools/characters/modmee_people.txt"
    mine.unlink()  # a download that was not unpacked whole
    nobody = ("Missing character catalogue (modmee_people.txt). Run Modmee's setup again: it puts the file beside modmee.asi. "
              "Or unpack the whole download of the character tools once more")
    for empty in (None, b"", b"# nobody\n; =\n"):
        if empty is not None:
            (without/"modmee_people.txt").write_bytes(empty)
        said = run(hero("nobody"), "--rig", rig, "--plugins", without, fails=True)
        # F5 shows a line of up to 180 characters, and none with a path in it
        assert said == "Import failed - "+nobody and len(nobody) <= 180 and not re.search(r"[\\/]", nobody), said
    assert nobody in press("nobody at all", without, fails=True), "F5 shows the whole sentence"
    assert not (without/"modmee_characters/1").exists() and not (without/"modmee_character_1.asi").exists(), "nothing begun"
    mine.write_bytes(listed)
    (without/"modmee_people.txt").unlink()
    print("PASS no list of people beside modmee.asi: the tools take their own copy, and without one F5 says in full where the file comes from")

    # ---- the same choice for --refresh-slot, which players start by hand
    for plugins in (without, beside):
        slot = plugins/"modmee_character_0.asi"
        assert "already current" in run("--plugins", plugins, "--refresh-slot", 0)
        slot.write_bytes(module+b" of 0.42.0")
        assert "Backup saved" in run("--plugins", plugins, "--refresh-slot", 0) and slot.read_bytes() == module, "its own one first"
    own.unlink()  # as after a scanner took it
    slot = beside/"modmee_character_0.asi"
    assert "Backup saved" in run("--plugins", beside, "--refresh-slot", 0) and slot.read_bytes() == older, "the installed one, when its own is gone"
    press("installed one", beside)
    assert (beside/"modmee_character_1.asi").read_bytes() == older
    missing = ("character.bin is missing from the character tools. Unpack their whole download into a new folder. "
               "If a scanner removed the file, the import cannot run")
    said = run("--plugins", without, "--refresh-slot", 0, fails=True)
    # F5 shows a line of up to 180 characters, and none with a path in it
    assert said.endswith(missing) and len(said) <= 180 and not re.search(r"[\\/]", said), said
    assert missing in press("none at all", without, fails=True), "F5 shows the whole sentence"
    assert (without/"modmee_character_0.asi").read_bytes() == module and not (without/"modmee_character_1.asi").exists()
    assert not (without/"modmee_characters/1").exists() and not (without/"modmee_core").exists() and installed.read_bytes() == older
    own.write_bytes(module)
    assert "Backup saved" in run("--plugins", beside, "--refresh-slot", 0) and slot.read_bytes() == module
    print("PASS its own character.bin first, an installed one second, a plain sentence in F5 and by hand when there is none")
