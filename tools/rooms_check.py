#!/usr/bin/env python3
"""The Endless mode's rooms (features/rooms.py) in the game, 4 seats: each one opened from a savestate taken before the stage loads.

    python tools/rooms_check.py [STAGE_HEX ...]        (default: the 16 stages; ~1 min)

Per room: the map in WRAM is the one the build made (no other cell changed), every enemy starts where the room puts it (or in the
stage's own place when the room says nothing), every seat's start is safe (coop4_check.spawn_safety). ROOMS_SHOTS="0,7,12": screenshots
build/rooms/<stage>.txt_<room>.png. Env: JOBS (default 4), SB6_ROM, MESEN.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import coop4_check as C
from sb6.features import rooms
from sb6.features.modes import CARDS

OUT = os.path.join(C.ROOT, "build", "rooms")
STAGES = [s for s in rooms.STAGES]


class _Rom:
    def __init__(self):
        self.d = open(C.ROM, "rb").read()


def index(stage, seed, round_, count):
    """asm/modes.asm `room`."""
    return ((16 * CARDS.index(stage) + (seed & 255) & 255 ^ seed >> 8) + round_ & 255) % count


def seed(stage):
    """So that round n opens room n."""
    return -16 * CARDS.index(stage) & 255


def run(stage):
    out = os.path.join(OUT, f"{stage:02X}.txt")
    if os.path.exists(out):
        os.remove(out)
    env = dict(os.environ, SB6_PLAYERS="4", PLAN="a", STAGE_WAIT="99999", SB6_OUT=os.path.join(OUT, f"{stage:02X}_nav"),
               OUT=os.path.join(OUT, f"{stage:02X}_run"), RING=os.path.join(C.ROOT, "tools", "mesen", "rooms_check.lua"),
               ROOMS_STAGE=f"{stage:02X}", ROOMS_OUT=out, ROOMS_SEED=str(seed(stage)), END="999999", SB6_LUA=os.path.join(C.ROOT, "tools", "mesen"))
    subprocess.run([C.MESEN, "--testrunner", C.ROM, os.path.join(C.ROOT, "tools", "mesen", "stage_test.lua")], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    return open(out).read() if os.path.exists(out) else ""


def check(stage, st, made, text):
    bad, seen = [], set()
    chain = {s for s, _, _ in C.CHAIN} - {0x26, 0x31}
    parts = [p for p in text.split("room ")[1:]]
    for p in parts:
        n = int(p.split("\n", 1)[0])
        body = p.split("\n", 1)[1]
        lines = {l.split(" ", 1)[0]: l.split(" ", 1)[1] for l in body.splitlines() if " " in l}
        i = index(stage, seed(stage), n, len(made))
        seen.add(i)
        soft, foes, new = made[i]
        want, ids = bytearray(st.map), bytes.fromhex(lines["ids"])
        for c, v in new.items():
            want[c] = v
        diff = [c for c in rooms.FIELD if ids[c] != want[c]]
        if diff:
            bad.append(f"room {i}: map differs at " + " ".join(f"{c:02X}:{ids[c]:02X}/{want[c]:02X}" for c in diff[:6]))
        got = [int(e.split(":")[0], 16) for e in lines.get("enemies", "").split()]
        lost = [c for c in got if foes and c not in foes]
        if lost:
            bad.append(f"room {i}: enemies at {' '.join(f'{c:02X}' for c in lost)}, not in {' '.join(f'{c:02X}' for c in foes)}")
        if foes and len(got) < len(foes) - 1:             # (one kind is left out with 4 seats on 1-4, 3-3 and 3-4)
            bad.append(f"room {i}: {len(got)} enemies of {len(foes)}")
        bad += [f"room {i}: {w}" for w in C.spawn_safety(body, stage in chain, stage in C.FIXED, stage in C.LAVA, stage in C.PASS40)]
    return parts, seen, bad


def main():
    os.makedirs(OUT, exist_ok=True)
    from qa import engine
    engine.fresh_sram(C.ROM)
    stages = [int(a, 16) for a in sys.argv[1:]] or STAGES
    made = rooms.generate(_Rom())
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        texts = list(ex.map(run, stages))
    fail = 0
    for s, text in zip(stages, texts):
        st, mine = made[s]
        parts, seen, bad = check(s, st, mine, text)
        if not parts:
            bad = ["the rooms did not run"]
        elif len(seen) < len(mine):
            bad.append(f"only {len(seen)} of {len(mine)} rooms opened")
        fail += bool(bad)
        print(f"{C.NAMES[s]:5} ${s:02X}  {'FAIL' if bad else 'ok  '}  {len(seen)} rooms"
              + (f"  <- {len(bad)}: " + "; ".join(bad[:4]) if bad else ""))
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
