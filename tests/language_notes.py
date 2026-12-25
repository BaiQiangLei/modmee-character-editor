"""Every sentence that F5 shows as its note has a Korean and a Chinese line.

F5 asks a pack for the whole text it is about to draw (creator.inc UiLanguage::display). So a sentence that stands in the code
as it is shown can have a line, one that is put together from a name or a number and its rest cannot. A new sentence needs one
line in each pack (plugins/modmee_language.*.tsv, in the order of the English text); until somebody has written it, it can wait
in LATER. Run python3 tests/language_notes.py [another tree].
"""
from pathlib import Path
import re
import sys

LATER = set()

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
TEXT = r'"(?:[^"\\]|\\.)*"'
notes = {}
for file in sorted((root / "source/src").rglob("*")):
    if file.suffix not in (".inc", ".cpp", ".hpp"):
        continue
    text = file.read_text(errors="replace")
    for m in re.finditer(rf'\b(?:g_cc_note|b\.message)\s*=(?!=)\s*((?:[^;"]|{TEXT})*);', text):
        said = re.sub(r'"\s*\n\s*"', "", m[1])  # one text in two lines
        # each answer of a ? : by itself, with the marks inside the texts out of the way
        apart = re.sub(TEXT, lambda t: t[0].replace("?", "\1").replace(":", "\2"), said)
        for one in re.split(r"\?|(?<!:):(?!:)", apart):
            words = re.fullmatch(rf"\s*(?:std::string|string)?\(?\s*({TEXT})\s*\)?\s*", one)
            if words:
                sentence = words[1][1:-1].replace("\1", "?").replace("\2", ":").replace('\\"', '"').replace("\\\\", "\\")
                if re.match(r"[A-Z0-9]", sentence) and sentence.endswith("."):
                    notes.setdefault(sentence, f"{file.name}:{text.count(chr(10), 0, m.start()) + 1}")
assert len(notes) > 250, "the notes are written in another way now"
missing = 0
for pack in ("ko-KR", "zh-CN"):
    lines = [l.split("\t") for l in (root / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8").split("\n") if "\t" in l and l[0] != "#"]
    have = {l[0] for l in lines if len(l) == 2 and l[1].strip()}
    for sentence, where in sorted(notes.items()):
        if sentence not in have and sentence not in LATER:
            missing += 1
            print(f"FAIL {pack}: {where}: {sentence}")
print(f"{'FAIL' if missing else 'PASS'} {len(notes)} sentences of F5, {missing} lines missing in the two packs")
sys.exit(bool(missing))
