"""Screens one player walks through (tools/mesen/plan.lua plays the pad): python tools/screens_check.py [case ...]

lang_en / lang_pt / lang_es   the title, GAME MODES, the character selection, the save files, 1-1 and its pause menu in each language: every screen comes up,
         the pause opens and closes, and the texts differ from one language to the next
battle   a match of two rounds: the round waits for its countdown, the HUD is ours, the next round after the score board, the menus after the match
Env: MESEN, SB6_ROM, JOBS (2)."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modes_check as M  # noqa: E402

LANGS = ("en", "pt", "es")
SCREENS = ("modes", "picker", "files", "pause")


def lang_plan(v):
    p = f"spoke 1F60 {v:02X}{255 - v:02X}\n" + M.TITLE + M.GAMES + "shot modes\n"
    p += ("press a\n" + M.menu(1) + "press a\nuntil 7E1031 FF 04 500 picker\nuntil 7FFC00 FF 02 500 choosing\nwait 60\nshot picker\n"
          "press a\nuntil 7E1031 FF 03 400 files\nwait 140\nshot files\n")
    p += "press a\nwait 80\npress a\nwait 60\n" + M.MAP
    p += "wait 260\npress start\nwait 60\nget p0 7E1D1D 1\nshot pause\npress start\nwait 60\nget p1 7E1D1D 1\nget m 7E1031 1\nsram l 1F60 2\n"
    return p


KILL = "poke 7E170B 00000000\npoke 7E15A3 5A5A5A\n"       # the other seats: no shield, $15A2 = a COM ($1A) + bit 6, dies now
ROUND = ("until 7E1031 FF 74 1500 battle%d\nuntil 7E0300 FF 0F 900 lit%d\nwait 40\nget held%d 7E1D1D 1\nget cell%d 7E16AA 1\nhold right\nwait 30\nhold none\n"
         "get cellb%d 7E16AA 1\nget hud%d 7FFB40 64\nuntil 7E1D1D FF 00 900 go%d\nwait 60\nshot round%d\n")


def battle_plan():
    p = M.TITLE + M.GAMES + "press down\nwait 15\npress a\nuntil 7E1031 FF 04 600 menus\nwait 60\n" + "press a\nwait 45\n" * 16
    p += ROUND.replace("%d", "0") + "poke 7E6259 01\n" + KILL + "until 7E1031 FF 05 1500 score0\nwait 150\nshot score0\n"
    p += "hold a\nwait 3\nhold none\n" + ROUND.replace("%d", "1") + KILL + "until 7E1031 FF 05 1500 score1\nwait 200\nshot score1\n"
    for _ in range(12):
        p += "press a\nwait 60\n"
    return p + "until 7E1031 FF 04 1500 menus_again\nwait 60\nshot menus\n"


def shot(name, s):
    f = f"{M.OUT}{name}_{s}.png"
    return np.asarray(Image.open(f).convert("L"), dtype=float) if os.path.exists(f) else None


def main():
    bad = 0

    def ok(what, good, why=""):
        nonlocal bad
        bad += not good
        print(("ok   " if good else "FAIL ") + "screens: " + what + ("" if good else f"  [{why}]"), flush=True)
    plans = {f"lang_{n}": lang_plan(v) for v, n in enumerate(LANGS)}
    plans["battle"] = battle_plan()
    want = [c for c in plans if not sys.argv[1:] or any(c.startswith(a) for a in sys.argv[1:])]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "2"))) as ex:
        res = dict(zip(want, ex.map(lambda c: M.run("scr_" + c, plans[c], 0), want)))
    for c in want:
        g, end = res[c]
        ok(f"{c}: the plan ran to its end", end.endswith(" ok"), end)
        if not end.endswith(" ok"):
            continue
        if c.startswith("lang"):
            v = LANGS.index(c[5:])
            ok(f"{c}: kept in battery RAM", g["l"] == bytes((v, 255 - v)), g["l"].hex())
            ok(f"{c}: the pause opens, closes, the stage goes on", g["p0"][0] != 0 and g["p1"][0] == 0 and g["m"][0] == 0x0D,
               f"{g['p0'].hex()} {g['p1'].hex()} {g['m'].hex()}")
        else:
            for k in "01":
                ok(f"battle: round {int(k) + 1} waits for its countdown", g["held" + k][0] != 0 and g["cell" + k] == g["cellb" + k],
                   f"{g['held' + k].hex()} {g['cell' + k].hex()} {g['cellb' + k].hex()}")
    for a, b in (("en", "pt"), ("pt", "es"), ("en", "es")):
        if f"lang_{a}" in want and f"lang_{b}" in want:
            for s in SCREENS:
                x, y = shot(f"scr_lang_{a}", s), shot(f"scr_lang_{b}", s)
                n = 0 if x is None or y is None else int((abs(x - y) > 60).sum())
                ok(f"{s}: {a} and {b} differ", n > 60, f"{n} pixels")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
