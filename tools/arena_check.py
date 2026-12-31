"""Made rooms (features/arena_rooms.py: the stage creator's RANDOM ones) with 4 players bombing, as coop4_check.py: fps, Louie colors, own
colors, safe starts. usage: python tools/arena_check.py [n | room,theme,flip,cast,foes ...]   (n = that many, spread over themes,
mechanisms and casts; default 24). Env: as coop4_check.py's (JOBS, END, COOP4_SHOTS = pictures in build/coop4)."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop4_check as c4  # noqa: E402
from sb6.features import arena, arena_rooms  # noqa: E402


def spread(n):
    rooms = arena_rooms.make(arena_rooms.COUNT)
    names = [t for t in arena_rooms.THEMES]
    out = []
    for i in range(n):
        theme = names[i % len(names)]
        fit = [k for k, r in enumerate(rooms) if int.from_bytes(r[:3], "little") >> (theme - 1) & 1 and (any(v >= 0x58 for v in r[16:]))]
        out.append(f"{fit[(i * 37 + 5) % len(fit)]},{theme - 1},{i % 4},{i % len(arena.CASTS)},4")
    return out


def main():
    from qa import engine
    engine.fresh_sram(c4.ROM)
    args = sys.argv[1:] or ["24"]
    rooms = spread(int(args[0])) if len(args) == 1 and "," not in args[0] else args
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        results = list(ex.map(lambda r: c4.run(arena.CARRIER, r)[1], rooms))
    bad = 0
    for room, r in zip(rooms, results):
        why = ["no result"] if r is None else []
        if r:
            why += [f"{r['fps']} fps"] * (r["fps"] < c4.MIN_FPS) + [f"no Louie colors in {r['louie']} frames"] * bool(r["louie"])
            why += [f"P3/P4 without own colors in {r['shared']} frames"] * bool(r["shared"]) + r["spawn"]
        bad += bool(why)
        print(f"{room:18} {'FAIL' if why else 'ok  '}" + (f" worst {r['fps']} fps, {r['enemies']} enemies" if r else "") + (f"  <- {', '.join(why)}" if why else ""))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
