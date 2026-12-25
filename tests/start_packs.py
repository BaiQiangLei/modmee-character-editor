"""The sentences F5 shows since the start says why it stops have a line in both language packs.

F5 asks a pack for the whole text it is about to draw (creator.inc UiLanguage::display). These two do not stand behind
"g_cc_note =" in the code: one is added to the note, the other waits until F5 is open. So they are asked for here by name.
Run python3 tests/start_packs.py [another tree].
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
SAID = {
    "panel_says.inc": "F5 is drawn the plain way now, for Linux. Was it fine before? Set panel_plain=0 and plain_on_wine=0 in modmee.ini.",
    "plugin.cpp": "The chosen character could not be read. Choose somebody else or Lucia's own look.",
}
bad = 0
for name, sentence in SAID.items():
    file = root / "source/src" / name
    if not file.is_file() or f'"{sentence}"' not in file.read_text(encoding="utf-8"):
        bad += 1
        print(f"FAIL {name} does not say it, or says it in other words: {sentence}")
for pack in ("ko-KR", "zh-CN"):
    text = (root / f"plugins/modmee_language.{pack}.tsv").read_text(encoding="utf-8")
    have = dict(line.split("\t") for line in text.split("\n") if line.count("\t") == 1 and line[0] != "#")
    for sentence in SAID.values():
        there = have.get(sentence, "")
        if not there or there.isascii() or any(w not in there for w in ("panel_plain=0", "plain_on_wine=0") if w in sentence):
            bad += 1
            print(f"FAIL {pack}: no line for: {sentence}")
print(f"{'FAIL' if bad else 'PASS'} the start's two sentences in the two packs")
sys.exit(bool(bad))
