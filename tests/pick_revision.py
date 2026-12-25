"""A look chosen again in F5 (Try on, a saved outfit, a saved character) counts until the choice itself is undone.

The choice is known by the revision of the wardrobe set, so every line that moves the revision on decides what becomes of
it. Up to 0.42.4 six places forgot it without a reason: the other fit of the Choppy Mullet, a garment imported or taken out
of F5's lists, an imported piece removed, a saved character or a shared one loaded onto a person of the street. What
happens to the choice in play is run in tests/garment.py; here each place in the source is on one of two lists.
Run python3 tests/pick_revision.py.
"""
from pathlib import Path
import re
import sys

src = Path(__file__).resolve().parents[1] / "source" / "src"

# The choice goes on counting: these ask pick_stays() themselves, all others go through wd_revision_on().
KEEPS = {
    ("creator.inc", "wd_revision_on"): 1,
    ("wear_ui.inc", "wd_changed"): 1,
    ("wear_ui.inc", "wd_check_fitting"): 1,  # a piece the game left off (a whole outfit it left off ends the choice)
    ("creator.inc", "su_wd_touched"): 1,
    ("creator.inc", "su_prev_back"): 1,
    ("creator.inc", "su_undo_wd_put"): 1,
    ("body_presets.inc", "changed"): 1,
    ("face_copy_ui.inc", "fc_next_gen"): 1,
}
# The choice is over there, or none can be there: how many places, and why.
ENDS = {
    ("creator.inc", "cc_snap_put"): (1, "an undo of everything puts another set in place, see 3"),
    ("creator.inc", "cc_undo"): (2, "the undo of a hairstyle's release, and of Original look, see 3"),
    ("creator.inc", "cc_original"): (2, "Original look"),
    ("creator.inc", "cc_slot_wardrobe"): (1, "another saved character, one without clothes, was loaded"),
    ("creator.inc", "lc_tick"): (1, "a whole person's look was put on"),
    ("wear_ui.inc", "wd_cross_was_fix"): (1, "the set of the other body"),
    ("wear_ui.inc", "wd_sex_sync"): (1, "the set of the other body"),
    ("wear_ui.inc", "wd_keep_tick"): (1, "a choice made in a shop, with F5 closed"),
    ("salon.inc", "salon_keep"): (1, "a choice made at a barber's, with F5 closed"),
    ("thumbs.inc", "tb_stop"): (1, "pictures of the cards on the copy, not in the public version"),
    ("thumbs.inc", "tb_one_step"): (1, "pictures of the cards on the copy, not in the public version"),
}

wrong = 0


def check(ok, words):
    global wrong
    wrong += not ok
    print(("ok    " if ok else "WRONG ") + words)


def around(text, at):
    """The name of the function a line stands in: the last one that begins at the left edge."""
    names = re.findall(r"^(?!\s|#|//|namespace|struct|if|for|else)[^\n;=]*?\b(\w+)\([^\n;]*\n?(?:[^\n;]*\n)?\{", text[:at], re.M)
    return names[-1] if names else "?"


moved = {}
for file in sorted(src.glob("*.inc")) + [src / "plugin.cpp"]:
    text = file.read_text()
    for hit in re.finditer(r"\+\+g_wd_gen\b", text):
        moved.setdefault((file.name, around(text, hit.start())), []).append(text[max(0, hit.start() - 700):hit.end() + 400])

# 1. The six places move the revision on through the one function that keeps the choice.
helper = (src / "creator.inc").read_text()
found = re.search(r"\nvoid wd_revision_on\(\)\n\{(.*?)\n\}", helper, re.S)
check(bool(found) and found.group(1).count("pick_stays(") == 2 and found.group(1).count(".revision = g_wd_gen") == 2,
      "wd_revision_on() moves the revision on and takes both choices, clothes and style, with it")
for file, name, times, what in (
        ("wear_ui.inc", "wd_hair_fit_press", 1, "the other fit of the Choppy Mullet"),
        ("local_garment.inc", "list_in", 1, "a garment comes into F5's lists"),
        ("local_garment.inc", "list_out", 1, "a garment leaves F5's lists"),
        ("local_garment.inc", "remove", 1, "an imported piece is taken out of the sets"),
        ("sharing_npc.inc", None, 1, "a shared character on a person of the street"),
        ("creator.inc", "pe_put_saved", 1, "a saved character on a person of the street"),
        # (saved_look_clothes: whether the choice stays is said beside the two calls in cc_slot_wardrobe: over in the one
        #  without picked pieces, marked anew in the other)
        ("creator.inc", "saved_look_note", 1, "a saved character with somebody's whole look")):
    text = (src / file).read_text()
    calls = [m.start() for m in re.finditer(r"\n +wd_revision_on\(\);", text)]
    inside = [c for c in calls if name is None or around(text, c) == name]
    check(len(inside) == times and not (name and (file, name) in moved), f"{what} ({file}): the choice stays")

# 2. Every other place is known: it keeps the choice by itself, or the choice is over there.
for (file, name), places in sorted(moved.items()):
    if (file, name) in KEEPS:
        asks = all("pick_stays(" in text or "g_outfit_pick" in text for text in places)
        check(asks and len(places) == KEEPS[file, name], f"{file}, {name}(): keeps the choice by itself")
    else:
        times, why = ENDS.get((file, name), (0, "NOT ON A LIST: does the choice stay? then wd_revision_on()"))
        check(len(places) == times, f"{file}, {name}(): {why}")
for key in list(KEEPS) + list(ENDS):
    if key not in moved:
        check(False, f"{key[0]}, {key[1]}(): on a list here, but it moves nothing any more")

# 3. An Undo gives back the choice that stood before its step, after the last line that moves the revision on (undo_keeps_look).
undo = helper[helper.index("void cc_undo(bool redo)"):]
undo = undo[:undo.index("\n}\n")]
check(undo.count("picks_again(f.picks);") == 1 and undo.rindex("picks_again(f.picks);") > undo.rindex("++g_wd_gen;") and
      undo.rindex("picks_again(f.picks);") < undo.rindex("from.pop_back();"), "Undo and Redo: the choice from before the step counts again")

print("PASS every change of the wardrobe's revision says what becomes of a look chosen again" if not wrong else f"FAIL {wrong} wrong")
sys.exit(1 if wrong else 0)
