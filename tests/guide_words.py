"""What the guides name is there (0.42.7).

0.42.4 to 0.42.6 told a player to run tools "from the extracted release folder" that only the source has, sent them to a
heading and to steps that do not exist, and said that a file they changed is never overwritten, which an update does.
Text only: the packer itself says what is in the package, and every guide in it is read. Nothing is compiled.
Another tree can be named: python tests/guide_words.py PATH
"""
from pathlib import Path
import posixpath
import re
import sys
import tempfile
from urllib.parse import unquote
from zipfile import ZipFile

sys.dont_write_bytecode = True
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_universal as u

bad = 0


def check(ok, what):
    global bad
    bad += not ok
    print(("ok     " if ok else "WRONG  ") + what)


# The packer over this tree's own names. The built files, the pictures and what only makes the ZIP big stay out.
tree = {}
for path in [*ROOT.glob("*"), *(ROOT / "installer").rglob("*"), *(ROOT / "tools").rglob("*")]:
    name = path.relative_to(ROOT).as_posix()
    if path.is_file() and "__pycache__" not in name and not name.startswith("."):
        tree[name] = path.read_bytes() if path.suffix in (".md", ".txt") else b""
u.payload = u.preview_files = lambda *_: {}
u.sources = lambda: ("0" * 40, tree)
u.lmb.BINARIES = {}
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    (base / "stage/payload").mkdir(parents=True)
    (base / "stage" / u.MANIFEST).write_bytes(b"")
    (base / "stage" / u.EXE).write_bytes(b"MZ")
    u.finish(base, base / "stage", base / "package.zip")
    with ZipFile(base / "package.zip") as z:
        names = set(z.namelist())
        guides = {n: z.read(n).decode("utf-8").replace("\r\n", "\n") for n in sorted(names)
                  if n == "START HERE.txt" or n.endswith(".md") and not n.startswith("Licenses/")}
check({"START HERE.txt", "REBUILD.md", "tools/README.md", "tools/clothing/README.md"} <= set(guides), f"{len(guides)} guides in the package")

SOURCE = re.compile(r"not in the package|needs the source|package has neither")
COMMAND = re.compile(r"\b(?:python3?|py(?: -3(?:\.\d+)?)?)(?: -[A-Za-z]+)* ((?:tools|tests)[\\/][\w\\/.-]+\.\w+)")


def sections(text):
    """(start, level, where its own words end, where all of it ends) of every heading that is not in a block of code"""
    marks, code, at = [], False, 0
    for line in text.splitlines(True):
        if line.startswith("```"):
            code = not code
        elif not code and re.match(r"#+ ", line):
            marks.append((at, len(line) - len(line.lstrip("#"))))
        at += len(line)
    for i, (start, level) in enumerate(marks):
        after = marks[i + 1:]
        yield start, level, after[0][0] if after else len(text), next((s for s, n in after if n <= level), len(text))


for name, text in guides.items():
    # A command of the package runs in its folder. One of the source says so under a heading it stands under.
    lost = []
    for m in COMMAND.finditer(text):
        tool = m[1].replace("\\", "/")
        if tool in names:
            continue
        around = [(text[s:own], text[s:end]) for s, _, own, end in sections(text) if s <= m.start() < end]
        said = any(SOURCE.search(own) for own, _ in around) and "release folder" not in around[-1][1]
        if not said or not (ROOT / tool).is_file():
            lost.append(tool)
    check(not lost, f"{name}: every command names a file of the package, or says that it needs the source {sorted(set(lost))[:4] or ''}")
    # A link into the source is right only on the page that needs it from its first lines on
    page = next((SOURCE.search(text[s:own]) for s, _, own, _ in sections(text)), None)
    links = [posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(t))) for t in re.findall(r"\]\((?!https?:|mailto:|#)([^)\s#]+)", text)]
    dead = sorted({t for t in links if t not in names and not (page and (ROOT / t).exists())})
    check(not dead, f"{name}: {len(links)} links inside the package {dead or ''}")
# "a file that you changed is never overwritten" is true for Undo and Recover. An update puts its own file there and keeps the other.
for name, text in {**guides, "README.md": (ROOT / "README.md").read_text(encoding="utf-8")}.items():
    short = [p for p in re.split(r"\n\s*\n|\n(?=- )", text) if re.search(r"never\s+overwr", p) and not re.search(r"\bUndo\b|\bRecover\b", p)]
    check(not short, f"{name}: who never overwrites a changed file {[p.strip()[:90] for p in short] or ''}")

# START HERE.txt has headings, no links: what it sends to is a line of its own
start = guides["START HERE.txt"]
for m in re.finditer(r'"([^"\n]+)"\s+(above|below)\b', start):
    part = start[:m.start()] if m[2] == "above" else start[m.end():]
    check(re.search(rf"^{re.escape(m[1])}$", part, re.M) is not None, f'START HERE.txt: "{m[1]}" stands {m[2]}')
for name, text in guides.items():
    for title in re.findall(r'START HERE\.txt says under "([^"\n]+)"', text):
        check(re.search(rf"^{re.escape(title)}$", start, re.M) is not None, f'{name}: START HERE.txt has the heading "{title}"')

# README, Install: the steps and the words it sends back to
install = "\n## Install\n" + (ROOT / "README.md").read_text(encoding="utf-8").partition("\n## Install\n")[2].partition("\n## ")[0]
for what, word in ((r"wrong folder \(see step (\d+)\)", "plugins"), (r"symbolic link \(step (\d+)\)", "symlink")):
    for n in re.findall(what, install):
        check(re.search(rf"^{n}\. .*{word}", install, re.M) is not None, f"README, Install: step {n} is about {word}")
steps = set(re.findall(r"^\s*(\d+)\. ", install, re.M))
named = set(re.findall(r"\bstep (\d+)", install))
check(steps and named <= steps, f"README, Install: it names step {sorted(named) or 'none'} of {len(steps)}")
for m in re.finditer(r'"([^"\n]+)"\s+above', install):
    check(m[1] in install[:m.start()], f'README, Install: "{m[1]}" stands above')

print("FAIL" if bad else "PASS the guides name what is there")
sys.exit(bool(bad))
