# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the second download: the tools for importing a whole character, with the character.bin they use. The main package has neither."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import io

import package_universal as universal
import release_pe

MODULE = "character.bin"
START = "tools/characters/START.txt"
# pack.py reads and writes GLB files and their colours with material_colours.py
HELPERS = ("tools/prepare_character.py", "tools/material_colours.py")
# The list of people that an imported character's folder needs. pack.py takes the one beside modmee.asi, and this copy when it is not
# there (#145). It lies beside pack.py, so that nobody takes it for a file to copy into the game.
PEOPLE = {"plugins/modmee_people.txt": "tools/characters/modmee_people.txt"}


def package(build, output):
    if output.exists():
        raise FileExistsError(output)
    rev, source = universal.sources()
    module = (build / MODULE).read_bytes()
    release_pe.verify(MODULE, module)
    files = {MODULE: module, "START HERE.txt": source[START], "REVISION.txt": (rev + "\n").encode()}
    for name, data in source.items():
        if name.startswith("tools/characters/") and name != START or name in HELPERS:
            files[name] = data
        elif name in PEOPLE:
            files[PEOPLE[name]] = data
        elif name == "LICENSE" or "/" not in name and name.startswith("NOTICE") and name.endswith(".md"):
            files["Licenses/" + name] = data
    if not files.keys() >= set(PEOPLE.values()):
        raise ValueError("No list of people")
    files["SHA256SUMS.txt"] = universal.manifest(files)
    result = universal.archive(files)
    with ZipFile(io.BytesIO(result)) as packaged:
        release_pe.verify(MODULE, packaged.read(MODULE))
    with output.open("xb") as f:
        f.write(result)
    print(f"{universal.digest(result)}  {output.name}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("build", type=Path, help="CMake Release directory with character.bin")
    cli.add_argument("output", type=Path, help="New output ZIP")
    args = cli.parse_args()
    package(args.build, args.output)
