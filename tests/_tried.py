"""What a new switch's row in the README has to say about the game: not tried yet, or what was seen there and on which day.

So the row can be put right after a test in the game, without a change here, and can never say nothing at all.
"""
import re

TRIED = re.compile(r"Not tried in the game yet|Seen (?:right|wrong|to help|not to help) in the game on \d{1,2} [A-Z][a-z]+ 20\d\d\b")


def says_if_tried(row: str) -> bool:
    return bool(TRIED.search(row))


for good in ("**Not tried in the game yet when 0.42.5 was packed.**", "Seen right in the game on 24 December 2026.", "Seen not to help in the game on 5 January 2027."):
    assert says_if_tried(good), good
for bad in ("", "Seen right in the game.", "Tried in the game.", "Seen in the game on 24 December 2026.", "Seen right in the game on Thursday."):
    assert not says_if_tried(bad), bad
