"""Limits of real time ("no tick of the game takes longer than 8 ms") on a computer that has other work as well.

spent.h leaves out the time in which another program had the processor. A few hold-ups stay in it: a page of memory that has
to come back from the disk, a lock inside the system. A program that kept every check except one of its limits ends with
Spent::LATE. It is then run again, twice at most: one run in time is enough. Code that really waits for a disk is late in
every run, and whatever else fails ends the test in its first run."""
import subprocess
from pathlib import Path

RUNS, LATE = 3, 3


def run(program, folder, *args, limit=100):
    """The program with a new, empty folder of its own for every run."""
    for turn in range(1, RUNS + 1):
        home = Path(folder) / f"run{turn}"
        home.mkdir()
        code = subprocess.run([str(program), str(home), *args], timeout=limit).returncode
        if code != LATE:
            break
        print(f"  too late in run {turn} of {RUNS}", flush=True)
    if code:
        raise SystemExit(f"FAILED {Path(program).name}: " + (f"too late in all {RUNS} runs" if code == LATE else f"exit code {code}"))
