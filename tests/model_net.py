"""F5 -> Models in the editor itself (0.42.6): requests, answers, files, cancel and threads against a stand-in for Sketchfab.

Until 0.42.5 modmee_online.exe did all of this. Now a thread of the editor does, inside the game's process, so nothing a
server sends or does not send may stop the game. No network, no account, no game.
"""
from pathlib import Path
import os
import resource
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CXX = os.environ.get("CXX", "clang++")


def build(folder, name, flags):
    exe = Path(folder)/name
    subprocess.run([CXX, "-std=c++20", "-O1", "-g1", "-Wall", "-Wextra", flags, "-fno-sanitize-recover=all", "-pthread", "-Isource/src",
                    "tests/model_net.cpp", "-o", exe], cwd=ROOT, check=True)
    return exe


with tempfile.TemporaryDirectory() as tmp:
    env = {**os.environ, "TMPDIR": tmp}
    subprocess.run([build(tmp, "memory", "-fsanitize=address,undefined")], cwd=tmp, env=env, check=True, timeout=120)
    # Data races are looked for as well. Where a service may not switch off address randomisation, ThreadSanitizer gets a memory
    # layout it can use only by chance (about every eighth start on our server) and dies before main() otherwise: start it again.
    races = build(tmp, "races", "-fsanitize=thread")
    for start in range(1, 101):
        run = subprocess.run([races, "threads"], cwd=tmp, env=env, capture_output=True, text=True, timeout=120,
                             preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))
        never = run.returncode != 0 and not run.stdout and ("tsan_platform" in run.stderr or "unexpected memory mapping" in run.stderr)
        if not never:
            break
    if never:
        print("SKIP the search for data races: ThreadSanitizer did not start here in 100 tries")
    else:
        print(run.stdout + run.stderr, end="")
        run.check_returncode()
        print(f"PASS no data race between the game's thread and the editor's own ones (ThreadSanitizer, start {start})")
