#!/usr/bin/env python3
"""Difficulties, unlocks and the Boss Rush through the real menus, in Mesen 2 headless (tools/mesen/plan.lua).

    python tools/modes_check.py [case ...]          (also run by tools/qa_check.py, suite "modes")

One player from the title on (the 4-player rules: suite "rules" of tools/qa_check.py), one Mesen run a case, at the same time:
  locks     a new cartridge: the BOSS RUSH shown and refused, HARDCORE refused, the cursor starts on NORMAL
  easy      a death is back at once, lives without end, enemies as on NORMAL
  normal    a defeat starts the stage again, lives without end
  hard      enemies with one hit more and 1.5 times as fast; 3 defeats, then GAME OVER with CONTINUE; the file's difficulty comes
            back with Continue
  hardcore  GAME OVER with END only (down does not move the hand), the file erased, the title after it
  rush      the Boss Rush: its six stages in order, the loadout, the time, the result in the list and in battery RAM, no save file
            touched, its unlocks
  unlock_*  the campaign's end (3-8 won) and 1-6 won unlock what SB6 Unity's do, by difficulty
Prints one "ok" / "FAIL" line per check; exit code 1 when one fails. Env: MESEN, SB6_ROM, MODES_JOBS (4)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sb6.features import achievements as A  # noqa: E402

MESEN = os.environ.get("MESEN", "D:/sb6-tools/mesen/Mesen.exe")
ROM = os.environ.get("SB6_ROM", os.path.join(ROOT, "build", "Super Bomberman 6.sfc"))
OUT = os.path.join(ROOT, "build", "qa", "modes_")
BIT = A.BITS
PLACE = 0x42                                             # SRAM: the first file's place ($FF = empty)
ALL = (1 << 13) - 1                  # every one of the first 13 (the Battle stages' own are not in this block)
LOADOUT = ((5, 4, 4), (4, 3, 3), (1, 2, 2), (1, 1, 1))    # Boss Rush: life, bombs, fire on EASY / NORMAL / HARD / NIGHTMARE (Unity's)
RUSH = (0x67, 0x68, 0x26, 0x6A, 0x31, 0x6C)              # 1-6, 1-7, 2-6, 2-7, 3-7, 3-8

TITLE = ("until 7E1031 FF 02 1800 title\nuntil 7FFD02 FF 04 900 idle\nuntil 7FFD04 FF 01 900 logo\nwait 20\n"
         "until 7E1036 FF 00 900 menu0\nwait 10\n")


def menu(n):
    return f"until 7E1036 FF {n:02X} 200 menu{n}\nwait 25\n"


GAMES = "press a\n" + menu(5)                           # GAME MODES
PICK = ("press a\n" + menu(1) + "press a\nuntil 7E1031 FF 04 500 picker\nuntil 7FFC00 FF 02 500 choosing\nwait 40\n"
        "press a\nuntil 7E1031 FF 03 400 files\nwait 140\n")       # NORMAL GAME -> 1 player -> Bomberman -> the file screen
NEW = TITLE + GAMES + PICK + "press a\nwait 80\npress a\nwait 60\n"           # New Game, the first file: the difficulties
MAP = "press a\nwait 480\npress a\nuntil 7E1031 FF 0D 900 1-1\nwait 330\n"   # accept -> the map -> 1-1
DIE = "press a\nuntil 7E17FA 80 80 400 dead\nuntil 7E17FA 80 00 900 back\nwait 250\n"                             # its own bomb, then the stage again
WIN = "poke 7E1D1A 40\npoke 7E1D1E 04\nwait 20\n"        # the stage's end, won


def down(n):
    return "press down\nwait 12\n" * n


def state(k):
    return f"get diff{k} 7FFCA2 1\nget lives{k} 7E1D23 1\nget mode{k} 7E1031 1\nget hp{k} 7E1662 24\nget sp{k} 7E15D2 24\n"


def sram(flags):
    lo, hi = flags & 0xFF, flags >> 8
    c = (lo + hi + 0x5A) & 0xFF
    return (b"SB6A" + bytes([lo, hi, c, c ^ 0xFF])).hex()


def run(name, plan, flags):
    out, pf = OUT + name + ".txt", OUT + name + ".plan"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(out):
        os.remove(out)
    with open(pf, "w") as fh:
        fh.write(plan)
    env = dict(os.environ, PLAN=pf, SB6_OUT=out, SHOTS=OUT + name + "_", SRAM0=sram(flags))
    try:
        subprocess.run([MESEN, "--testrunner", ROM, os.path.join(ROOT, "tools", "mesen", "plan.lua")], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=200)
    except subprocess.TimeoutExpired:
        pass
    g, end = {}, "no log"
    if os.path.exists(out):
        for ln in open(out).read().splitlines():
            p = ln.split(None, 2)
            if p[0] == "G":
                g[p[1]] = bytes.fromhex(p[2]) if len(p) > 2 else b""
            elif p[0] == "E":
                end = ln
    return g, end


def frames(b):
    return int.from_bytes(b[:3], "little")


def best(s, diff, hard, place=0):
    """A list's time in the battery RAM block ($30:7F10 on: `sram s 1F10 80`)."""
    return frames(s[5 + 18 * diff + 9 * hard + 3 * place:])


def flags_of(g, k="fl"):
    return g[k][0] | g[k][1] << 8


CASES = {}


def case(name, plan, flags=0):
    return lambda f: CASES.setdefault(name, (plan, flags, f))


@case("locks", TITLE + GAMES + "get n 7E1037 1\npress up\nwait 15\nget i 7E1032 1\nshot menu\npress a\nwait 40\nshot locked\nwait 110\nshot after\nget lm 7E1036 1\nget li 7E1032 1\nget lb 7FFCA3 1\npress down\nwait 15\n" + PICK
      + "press a\nwait 80\npress a\nwait 60\nget it 7E1032 1\n" + down(2) + "get it2 7E1032 1\npress a\nwait 60\nget m 7E1031 1\n"
      "get it3 7E1032 1\nget p 7FFCA2 1\n")
def _(g, ok):
    ok("GAME MODES shows the BOSS RUSH before the campaign was cleared", g["n"][0] == 3 and g["i"][0] == 3, f"{g['n'][0]} {g['i'][0]}")
    ok("... A on it: still in GAME MODES on it", g["lm"][0] == 5 and g["li"][0] == 3 and g["lb"][0] == 0, f"{g['lm'][0]} {g['li'][0]}")
    ok("the difficulty page starts on NORMAL", g["it"][0] == 1, f"item {g['it'][0]}")
    ok("HARDCORE can be pointed at, not chosen, before a HARD clear", g["it2"][0] == 3 and g["it3"][0] == 3 and g["m"][0] == 3,
       f"item {g['it2'][0]} -> {g['it3'][0]}, mode {g['m'][0]:02X}")


@case("easy", NEW + "press up\nwait 12\n" + MAP + state(1) + "press a\nwait 420\nget o 7E17FA 1\n" + state(2) + "shot hud\n")
def _(g, ok):
    ok("EASY is kept", g["diff1"][0] == 0, f"{g['diff1'][0]}")
    ok("a dead player is back, the stage goes on, lives without end", g["o"][0] < 0x80 and g["mode2"][0] == 0x0D
       and g["lives1"] == g["lives2"] == b"\x09", f"object {g['o'][0]:02X}, mode {g['mode2'][0]:02X}, lives {g['lives2'][0]}")


@case("normal", NEW + MAP + state(1) + DIE + DIE + state(2))
def _(g, ok):
    ok("NORMAL is kept", g["diff1"][0] == 1, f"{g['diff1'][0]}")
    ok("two defeats: the stage again, lives without end", g["mode2"][0] == 0x0D and g["lives2"][0] == 9,
       f"mode {g['mode2'][0]:02X}, lives {g['lives2'][0]}")
    ok("1-1's enemies: one hit, speed $60", max(g["hp1"][5:]) == 1 and max(g["sp1"][5:]) == 0x60, f"{g['hp1'].hex()} {g['sp1'].hex()}")


@case("hard", NEW + down(1) + MAP + state(1) + "".join(DIE + f"get l{k} 7E1D23 1\n" for k in (1, 2, 3))
      + "press a\nuntil 7E1031 FF 08 900 gameover\nwait 200\nget it 7E1032 1\nshot over\npress a\nwait 900\n" + state(3)
      + "press a\nuntil 7E1031 FF 0D 900 again\nwait 300\n" + state(2), ALL)
def _(g, ok):
    ok("HARD: 3 lives, enemies with 2 hits and speed $90", g["diff1"][0] == 2 and g["lives1"][0] == 3 and max(g["hp1"][5:]) == 2
       and max(g["sp1"][5:]) == 0x90, f"lives {g['lives1'][0]}, {g['hp1'].hex()} {g['sp1'].hex()}")
    ok("a defeat costs a life, the stage again", [g[f"l{k}"][0] for k in (1, 2, 3)] == [2, 1, 0], str([g[f"l{k}"][0] for k in (1, 2, 3)]))
    ok("no life left: GAME OVER with the hand on CONTINUE", g["it"][0] == 0, f"item {g['it'][0]}")
    ok("CONTINUE: the stage again on HARD with 3 lives", g["mode2"][0] == 0x0D and g["diff2"][0] == 2 and g["lives2"][0] == 3,
       f"mode {g['mode2'][0]:02X}, difficulty {g['diff2'][0]}, lives {g['lives2'][0]}")


@case("hardcore", NEW + down(2) + "sram s0 0 128\n" + MAP + state(1) + "poke 7E1D1A 40\npoke 7E1031 11\npoke 7E1D1E 04\nwait 600\nuntil 7E1031 FF 11 900 1-2\nwait 60\nsram s1 0 128\n"
      + "press a\nuntil 7E1031 FF 08 900 gameover\nwait 200\nget it 7E1032 1\npress down\nwait 20\nget it2 7E1032 1\npress up\nwait 20\n"
      "get it3 7E1032 1\nshot over\nsram s2 0 128\npress a\nwait 500\npress a\nwait 300\npress a\nwait 300\npress a\nwait 200\npress a\n"
      "until 7E1031 FF 02 1200 title\nget m 7E1031 1\nsram s3 0 128\n", ALL)
def _(g, ok):
    ok("HARDCORE: no spare life", g["diff1"][0] == 3 and g["lives1"][0] == 0, f"{g['diff1'][0]} {g['lives1'][0]}")
    ok("a defeat: GAME OVER, the hand on END whatever the pad", g["it"][0] == g["it2"][0] == g["it3"][0] == 1,
       f"{g['it'][0]} {g['it2'][0]} {g['it3'][0]}")
    ok("its save file is erased", g["s1"][PLACE] != 0xFF == g["s2"][PLACE] == g["s3"][PLACE],
       f"{g['s1'][PLACE]:02X} {g['s2'][PLACE]:02X} {g['s3'][PLACE]:02X}")
    ok("END -> the title", g["m"][0] == 2)


# 1-6's first duel and the other rivals: $1662 + 4 (hits left - 1); 1-7, 2-7, 3-8: asm/sb1_enemies.asm !CHITS
HITS = [0, 8, 2, 10, 2, 11]
HARD_HITS = [1, 10, 3, 12, 3, 14]


def rush_plan(diff_downs, hard=False, toast=False):
    p = TITLE + GAMES + down(3) + "sram f0 0 512\n" + PICK + ("press l\nwait 12\n" if hard else "") + down(diff_downs) + "shot page\n"
    p += "get hb 7FFCA5 1\npress a\n"
    for k, st in enumerate(RUSH):
        p += f"until 7E1031 FF {st:02X} 900 s{st:02X}\nwait 500\nget m{k} 7E1031 1\nget t{k} 7FFCA9 3\nget hp{k} 7E1662 1\nget bo{k} 7E4EBD 1\n"
        p += f"get fi{k} 7E17CA 1\nget sp{k} 7E15D2 1\nget boss{k} 7E1662 24\nget ch{k} 7FE008 1\n"
        if st == 0x67:                                  # (1-6 has two more duels in the same stage: the last one's end)
            p += "poke 7E102F 6B\npoke 7E1031 0D\nwait 2\n"
        p += WIN + "wait 80\n"
    return p + ("until 7E1031 FF 0B 900 scene\n"        # (what it unlocks: the achievements' black screen first)
                "until 7E1031 FF 03 900 back\nwait 260\nget rank 7FFCAD 1\nget end 7FFCA9 3\nsram s 1F10 80\nsram f1 0 512\n"
                "get fl 7FFD82 2\nshot result\npress b\nuntil 7E1031 FF 04 600 picker\nuntil 7FFC00 FF 02 600 choosing\nwait 30\npress b\n"
                + (f"until 7E1031 FF 02 600 title\nuntil 7E1036 FF 00 900 menu\nwait 200\nget toast 7FFD85 1\n" if toast else ""))


def rush_unlocks(diff, hard):
    """What a run under 10 minutes unlocks (Unity's StageUnlockProgress)."""
    return {0: ("GRAMPA",), 1: ("BONSABER",), 2: ("NIGHTMARE", "BOOKWORM"), 3: ("NIGHTMARE", "BIGBOMBER")}[diff]


def rush_eval(diff, hard, new):
    def f(g, ok):
        ok("the six boss stages in order", [g[f"m{k}"][0] for k in range(6)] == list(RUSH), " ".join(f"{g[f'm{k}'][0]:02X}" for k in range(6)))
        life, bombs, fire = LOADOUT[diff]
        ok(f"its loadout on every stage (life {life}, bombs {bombs}, fire {fire})",
           all((g[f"hp{k}"][0], g[f"bo{k}"][0], g[f"fi{k}"][0]) == (life - 1, bombs, fire) for k in range(6)),
           " ".join(f"{g[f'hp{k}'][0]}/{g[f'bo{k}'][0]}/{g[f'fi{k}'][0]}" for k in range(6)))
        hard_ = HARD_HITS if hard else HITS
        got = [g[f"boss{k}"][4] if k in (0, 2, 4) else g[f"ch{k}"][0] for k in range(6)]
        ok(f"its bosses' hits{' (hard bosses)' if hard else ''}", got == hard_, f"{got} wanted {hard_}")
        t = [frames(g[f"t{k}"]) for k in range(6)]
        ok("the time runs on from stage to stage", all(b > a for a, b in zip(t, t[1:])) and t[0] > 0, str(t))
        ok("its end: the menu, first place, its time in battery RAM", g["rank"][0] == 1 and best(g["s"], diff, hard) == frames(g["end"]) >= t[-1],
           f"rank {g['rank'][0]}, {best(g['s'], diff, hard)} / {frames(g['end'])}")
        ok("no save file touched", g["f0"] == g["f1"])
        if "toast" in g:
            ok("back on the title no toast: it was shown after the run", g["toast"][0] == 0)
        want = {BIT[n] for n in new}
        got = {b for b in range(16) if flags_of(g) >> b & 1}
        ok(f"unlocks {', '.join(new)}", got == want, f"{sorted(got)} wanted {sorted(want)}")
    return f


SEED = ("BOSSRUSH", "HARDBOSS", "NIGHTMARE")
_s = sum(1 << BIT[n] for n in SEED)
case("rush", rush_plan(0), _s)(rush_eval(1, 0, SEED + rush_unlocks(1, 0)))
case("rush_easy", rush_plan(3, toast=True), 1 << BIT["BOSSRUSH"])(rush_eval(0, 0, ("BOSSRUSH",) + rush_unlocks(0, 0)))
case("rush_hard", rush_plan(1, True), _s)(rush_eval(2, 1, SEED + rush_unlocks(2, 1)))
case("rush_night", rush_plan(2), _s)(rush_eval(3, 0, SEED + rush_unlocks(3, 0)))


def won(stage):
    """1-1 played as the end of `stage` ($102F), won: the unlocks alone."""
    return f"poke 7E102F {stage:02X}\n" + WIN + "wait 60\nget fl 7FFD82 2\nsram s 1F00 8\n"


def unlock_eval(new, seed=()):
    def f(g, ok):
        want = sum(1 << BIT[n] for n in set(new) | set(seed))
        ok(f"unlocks {', '.join(new) or 'nothing'}", flags_of(g) == want, f"{flags_of(g):04X} wanted {want:04X}")
        ok("... in battery RAM", g["s"][4] | g["s"][5] << 8 == want, g["s"].hex())
    return f


CLEAR = ("MINER", "BOSSRUSH")
HARD_CLEAR = CLEAR + ("KAMIKAZE", "HARDCORE", "HARDBOSS")
_hc = ("HARDCORE",)
case("unlock_easy", NEW + "press up\nwait 12\n" + MAP + won(0x6C))(unlock_eval(CLEAR))
case("unlock_16", NEW + MAP + won(0x6B))(unlock_eval(()))
case("unlock_16hard", NEW + down(1) + MAP + won(0x6B))(unlock_eval(("MECHA",)))
case("unlock_hard", NEW + down(1) + MAP + won(0x6C))(unlock_eval(HARD_CLEAR))
case("unlock_hardcore", NEW + down(2) + MAP + won(0x6C), 1 << BIT["HARDCORE"])(unlock_eval(HARD_CLEAR + ("COSSACK",), _hc))


def main():
    want = sys.argv[1:] or list(CASES)
    bad = 0
    with ThreadPoolExecutor(int(os.environ.get("MODES_JOBS", "4"))) as ex:
        futs = {n: ex.submit(run, n, *CASES[n][:2]) for n in want}
        for n in want:
            g, end = futs[n].result()

            def ok(label, good, detail=""):
                nonlocal bad
                bad += not good
                print(f"{'ok  ' if good else 'FAIL'} modes: {n}: {label}" + (f"  ({detail})" if detail else ""), flush=True)
            done = end.endswith("ok")
            ok("the plan ran to its end", done, "" if done else end)
            if done:
                try:
                    CASES[n][2](g, ok)
                except KeyError as e:
                    ok("its values", False, f"missing {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
