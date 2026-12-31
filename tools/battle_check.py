"""Battle Mode's stages (features/arena.py) in Mesen: python tools/battle_check.py [stage | stage-layout ...]   (default: all 24 x 5)

Each layout for 25 s with 4 seats (3 COM), tools/mesen/arena_shot.lua: 50 fps or more, the soft blocks and seats are there, every seat
can hide from a bomb of any range dropped on its start or a cell it walks to, somebody bombs or walks (the match goes on).
Env: MESEN, SB6_ROM, JOBS (4), BATTLE_OUT (build/battle: a picture each)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESEN = os.environ.get("MESEN", r"D:\sb6-tools\mesen\Mesen.exe")
ROM = os.environ.get("SB6_ROM") or os.path.join(ROOT, "build", "Super Bomberman 6.sfc")
OUT = os.environ.get("BATTLE_OUT") or os.path.join(ROOT, "build", "battle")
END = int(os.environ.get("END", "1500"))
MIN_FPS = 50


def hides(cells, at):
    """A way from a bomb on `at` to a cell its fire cannot reach."""
    solid = lambda c: cells[c] & 0xB0 or c < 16 or c >= 192
    fire = {at}
    for d in (1, -1, 16, -16):
        c = at + d
        while not solid(c):
            fire.add(c)
            c += d
    seen, todo = {at}, [at]
    while todo:
        c = todo.pop()
        if c not in fire:
            return True
        for d in (1, -1, 16, -16):
            if c + d not in seen and not solid(c + d):
                seen.add(c + d)
                todo.append(c + d)
    return False


def reach(cells, at):
    """Where a seat can walk before any bomb."""
    seen, todo = {at}, [at]
    while todo:
        c = todo.pop()
        for d in (1, -1, 16, -16):
            if c + d not in seen and not (cells[c + d] & 0xB0 or c + d < 16 or c + d >= 192):
                seen.add(c + d)
                todo.append(c + d)
    return seen


def run(job):
    st, lay = job
    out = os.path.join(OUT, f"b{st + 1:02d}_{lay + 1}")
    env = dict(os.environ, SB6_OUT=out, ARENA=f"{st},{lay}", SHOTS=f"230,{END}", WATCH="1052,208 16AA,4")
    try:
        subprocess.run([MESEN, "--testrunner", ROM, os.path.join(ROOT, "tools", "mesen", "arena_shot.lua")], env=env, timeout=200,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        lines = open(out + ".txt", encoding="utf-8").read().splitlines()
        rows = [bytes.fromhex(l.split(":")[1]) for l in lines if l.startswith(("1052:", "16AA:"))]
        ks = [l.split() for l in lines if l.startswith("k ")]
        fps = next(l.split() for l in lines if l.startswith("fps"))
    except (OSError, StopIteration, subprocess.TimeoutExpired) as e:
        return job, "", [f"did not run to its end ({type(e).__name__})"]
    bad = []
    worst = None if fps[2] == "nil" else int(fps[2])
    if worst is not None and worst < MIN_FPS:
        bad.append(f"{worst} fps at frame {fps[4]}")
    for s, c in enumerate(rows[1]):
        if not any(hides(rows[0], b) for b in reach(rows[0], c)):
            bad.append(f"P{s + 1} cannot drop a bomb and hide from it ({c:02X})")
    if len(set(rows[1])) < 3:              # (a COM may have walked onto another's cell already)
        bad.append(f"seats on {rows[1].hex(' ')}")
    if ks[0][3] != "74":
        bad.append(f"mode {ks[0][3]} at frame {ks[0][1]}")
    if rows[1] == rows[3] and rows[0] == rows[2]:
        bad.append("nothing moved")
    return job, f"{worst} fps, mean {fps[-1]}", bad


def main():
    jobs = [(s, l) for s in range(24) for l in range(5)]
    if sys.argv[1:]:
        want = {tuple(int(v) - 1 for v in a.split("-")) for a in sys.argv[1:]}
        jobs = [j for j in jobs if j in want or j[:1] in want]
    os.makedirs(OUT, exist_ok=True)
    fails = 0
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        for (s, l), what, bad in ex.map(run, jobs):
            fails += bool(bad)
            print(f"{'FAIL' if bad else 'ok  '} {s + 1}-{l + 1}: {what} {'; '.join(bad)}", flush=True)
    print(f"{len(jobs) - fails} of {len(jobs)} layouts pass")
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
