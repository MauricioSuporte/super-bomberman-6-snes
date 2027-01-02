#!/usr/bin/env python3
"""The title's attract demo in Mesen 2 headless (tools/mesen/demo.lua, features/demo.py).

    python tools/demo_check.py [all]     (also run by tools/qa_check.py, suite "demo")

Left alone, the title plays one of SB6's stages (Worlds 1-3, every second time Battle): four COMs on the field, nobody else's seat,
then the title again, the character select's and the Battle menus' choices as they were; a button ends it at once.
"all": every stage of demo.STAGES instead of three. Env: MESEN, SB6_ROM, JOBS. One "ok" / "FAIL" line per check.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sb6.features.demo import STAGES  # noqa: E402

LUA = os.path.join(ROOT, "tools", "mesen", "demo.lua")
ROM = os.environ.get("SB6_ROM", os.path.join(ROOT, "build", "Super Bomberman 6.sfc"))
MESEN = os.environ.get("MESEN", "D:/sb6-tools/mesen/Mesen.exe")
DEMO = 1920             # asm/demo.asm: frames it lasts at most
bad = 0


def run(job):
    name, env = job
    out = os.path.join(ROOT, "build", "qa", f"demo_{name}.txt")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        subprocess.run([MESEN, "--testrunner", ROM, LUA], env=dict(os.environ, SB6_OUT=out, **env), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=150)
    except subprocess.TimeoutExpired:
        pass
    rows = {}
    for line in open(out).read().splitlines() if os.path.exists(out) else ():
        k, _, v = line.partition(" ")
        rows.setdefault(k, []).append(v.split())
    return name, env, rows


def check(text, ok, detail=""):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + "demo: " + text + (f"  ({detail})" if detail else ""))


def main():
    jobs = [("own", dict(SEED="2")), ("battle", dict(SEED="1")), ("battle2", dict(SEED="7")), ("press", dict(SEED="4", PRESS="300")),
            ("pressb", dict(SEED="5", PRESS="300"))]
    jobs += [(f"s{s:02X}", dict(SEED="2", FORCE=f"{s:02X}")) for s in (STAGES if "all" in sys.argv[1:] else (0x0D, 0x25, 0x30))]
    with ThreadPoolExecutor(1 if "MESEN" in os.environ else int(os.environ.get("JOBS", "2"))) as ex:
        for name, env, rows in ex.map(run, jobs):
            on = rows.get("on", [])
            modes = {r[1] for r in on}
            want = {env["FORCE"]} if "FORCE" in env else {"74"} if int(env["SEED"]) % 2 else {f"{s:02X}" for s in STAGES}
            check(f"{name}: its stage", len(modes) == 1 and modes <= want, " ".join(sorted(modes)))
            seats = [s.split(":") for r in on[:3] for s in r[2:]]
            check(f"{name}: four COMs on the field", len(seats) == 12 and all(int(a, 16) & 3 == 2 and int(b, 16) < 0x80 for a, b in seats),
                  " ".join(":".join(s) for s in seats[:4]))
            last = int(on[-1][0]) if on else 0
            if "PRESS" in env:
                check(f"{name}: START ends it", 270 <= last <= 360, f"{last} frames")
            else:
                check(f"{name}: it lasts", 300 <= last <= DEMO * 2, f"{last} frames")
            check(f"{name}: then the title", bool(rows.get("title")) and rows["title"][0][1] == "02", str(rows.get("title") or "no end line"))
            check(f"{name}: the menus' choices as they were", bool(rows.get("after")) and rows["after"] == rows["before"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
