"""Battle Mode's arenas walked and worked by real pads in Mesen: python tools/battle_gimmick_check.py [stage | stage-layout ...] [--tests=walk,...]

Every cell Unity leaves free is walked both ways along its row and column (`walk`), every mechanism is set off with a player, a bomb
and a block and compared with what Unity's does (tests in tools/mesen/battle_tests.lua, driven by battle_gimmick.lua; `TESTS` says which a
stage has). What is free comes from the drawings of BattleArenaLayout.cs / BuiltInArenas.cs (assets/battle/arenas.json), not from the
ROM's tables. Env: MESEN, SB6_ROM, JOBS (2), GIM_V=1 (information lines too)."""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import battle_carts  # noqa: E402
from qa import engine  # noqa: E402
from sb6.features import arena  # noqa: E402

ROOT = engine.ROOT
OUT = os.path.join(ROOT, "build", "battle")
MES = os.path.join(ROOT, "tools", "mesen")
# symbols nobody walks through, a stage (besides '#')
SOLID = {14: "<>^vD", 15: "O", 18: "O", 19: "O", 20: "C", 21: "W", 22: "q", 23: "XK", 24: "LMXK"}
# cells where a mechanism takes the walker: not walked over by `walk`, their own tests enter them
TAKES = {4: "S", 5: "<>^v", 7: "BRG", 10: "BRG", 11: "BRG", 9: "SX", 12: "AHIJK", 20: "G<>^v", 21: "<>^v", 22: "z", 23: "<>^v", 24: "BEs"}
TESTS = {2: ["falls"], 4: ["spring"], 7: ["portal", "portalbomb"], 9: ["cart"], 12: ["cart"], 14: ["blast"], 18: ["boiler"], 19: ["volcano"], 20: ["spring"], 21: ["worm"], 22: ["ice"],
         23: ["shock", "blast", "rocket"], 24: ["blast", "rocket", "spring", "portal"]}
ONLY = {(10, 4): ["falls"], (11, 4): ["falls"], (10, 5): ["portal", "portalbomb"], (11, 5): ["portal", "portalbomb"]}
NEEDS = dict(blast="DX", rocket="K", shock="ey", ice="z", portal="BRG", portalbomb="BRG", spring="SGs")        # a test runs where its symbols are


def free(stage, rows):
    """11 strings: '#' solid, '.' walked, '*' a mechanism's cell."""
    solid, takes = "#" + SOLID.get(stage, ""), TAKES.get(stage, "")
    return ["".join("#" if ch in solid else "*" if ch in takes else "." for ch in r) for r in rows]


def plan(st, lay, tests, seats=4):
    rows = arena.layouts()[st][lay]
    data = battle_carts.plan(st, lay, rows) if "cart" in tests else []
    tests = [t for t in tests if t not in NEEDS or any(c in r for r in rows for c in NEEDS[t])]
    ids = dict(shockid=arena.gm.ID["shockH"], wormid=arena.gm.ID["worm0"], iceid=arena.gm.ID["ice0"])
    return dict(ids, data=data, st=st - 1, lay=lay, rows=list(rows), free=free(st, rows), tests=list(tests), seats=seats)


def lua(v):
    if isinstance(v, dict):
        return "{" + ", ".join(f"[\"{k}\"] = {lua(x)}" for k, x in v.items()) + "}"
    return "{" + ", ".join(map(lua, v)) + "}" if isinstance(v, (list, tuple)) else engine.lua(v)


def run(arenas, name):
    """{(stage, layout): [lines]} of one Mesen process."""
    os.makedirs(OUT, exist_ok=True)
    at = os.path.join(OUT, name)
    with open(at + ".plan.lua", "w", encoding="utf-8") as h:
        h.write("return " + lua(dict(arenas=arenas)))
    env = dict(os.environ, GIM_PLAN=at + ".plan.lua", GIM_OUT=at + ".txt", GIM_LIB=os.path.join(MES, "battle_tests.lua"), GIM_STATE=state())
    subprocess.run([engine.MESEN, "--testrunner", engine.ROM, os.path.join(MES, "battle_gimmick.lua")], env=env, timeout=300,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res, cur = {}, None
    for line in open(at + ".txt", encoding="utf-8"):
        p = line.rstrip("\n").split(" ")
        if p[0] == "A":
            cur = res.setdefault((int(p[1]), int(p[2])), [])
        elif cur is not None:
            cur.append(line.rstrip("\n"))
    return res


def state():
    return os.path.join(OUT, f"menus_{engine.rom_sha1()}.mss")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    jobs = [(s, l) for s in range(1, 25) for l in range(1, 6)]
    if args:
        want = {tuple(int(v) for v in a.split("-")) for a in args}
        jobs = [j for j in jobs if j in want or j[:1] in want]
    tests = opt.get("tests", "").split(",") if opt.get("tests") else None
    arenas = [plan(s, l - 1, tests or ["walk"] + TESTS.get(s, []) + ONLY.get((s, l), [])) for s, l in jobs]
    if not os.path.exists(state()):
        engine.fresh_sram()
        run(arenas[:1], "gim_state")
    per = int(opt.get("per", "5"))
    lots = [arenas[i:i + per] for i in range(0, len(arenas), per)]
    bad, verbose = 0, os.environ.get("GIM_V")
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "2"))) as ex:
        for lot, res in zip(lots, ex.map(lambda x: run(x[1], f"gim_{os.getpid()}_{x[0]}"), list(enumerate(lots)))):
            for a in lot:
                key = (a["st"] + 1, a["lay"] + 1)
                lines = res.get(key, [])
                fails = [l[2:] for l in lines if l.startswith("F ")]
                done = {l.split()[1]: int(l.split()[2]) for l in lines if l.startswith("K ")}
                fails += [f"{t} did not end" for t in a["tests"] if t not in done]
                bad += bool(fails)
                print(f"{'FAIL' if fails else 'ok  '} {key[0]}-{key[1]}: " + ", ".join(f"{t} {n}" for t, n in done.items()), flush=True)
                for l in fails + ([l for l in lines if l[:2] in ("I ", "M ")] if verbose else []):
                    print("       " + l, flush=True)
    print(f"{len(arenas) - bad} of {len(arenas)} layouts pass")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
