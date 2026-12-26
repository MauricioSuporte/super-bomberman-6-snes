#!/usr/bin/env python3
"""assets/bombers/char10_sb6.png / char10_pallete.png: 2-6's Magnet Bomber (SB6 Unity's MagnetBomber.png, 23 poses of
32 x 32) laid out like bomber_sb6.png, so that the build inserts it as character 10 (features/bombers.py BOSS_CHARS: no
picker cell, drawn only as 2-6's rival, asm/world1.asm). Every pose cell of Bomberman's layout gets the Unity pose that
plays the same part (MagnetBomber.prefab's renderers: Down / Up / Rigth / Left = idle + 2 steps, Idle = 0-3 ping-pong,
Death = 19-22, Damaged / Stun = 16 / 17): the walks (idle, step A, step A, step B, step B as Bomberman's 12321454),
standing and every other one-way animation (its way's idle and steps), victory / dance (Idle), death (Death).
The palette picture: column 0 = the 15 colors of the Unity sheet (key colors), column 1 the same (its one variant).

Character 11 = 3-7's / 3-8's Pretty Bomber (PrettyBomber.png, the same 23-frame layout; its frames from the .meta rects:
PrettyBomber.prefab's Down 0 / 3 / 4, Up 5 / 6 / 7, Rigth 8 / 9 / 10, Left 15 / 16 / 17, Idle 0 0 0 0 0 1 2 1 0 0 1,
Damaged 11-14, Stun 11 12 19, Death 18).

    python tools/boss_sheet.py [10|11] [UNITY_ASSETS]
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb6 import bomber  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "bombers")
UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")
CHAR = 10

# Unity frame numbers: per way (right, down, left, up) idle, step A, step B (its renderers' sequences A idle B idle)
WAYS = [(10, 12, 11), (4, 6, 5), (15, 14, 13), (7, 8, 9)]
IDLE = [0, 1, 2, 3, 2, 1]
DEATH = [19, 19, 20, 21, 20, 21, 22]
HURT = [16, 17]
SPECIAL = {0x15: [0, 1, 2, 3, 2], 0x16: DEATH, 0x1F: [0, 1, 2], 0x20: [0, 1, 3], 0x21: [0, 1, 2, 3, 2], 0x22: HURT * 2}


PRETTY = dict(WAYS=[(8, 9, 10), (0, 3, 4), (15, 16, 17), (5, 6, 7)], IDLE=[0, 0, 0, 0, 0, 1, 2, 1, 0, 0, 1],
              DEATH=[11, 12, 13, 14, 18, 18, 18], HURT=[11, 12])
PRETTY["SPECIAL"] = {0x15: PRETTY["IDLE"], 0x16: PRETTY["DEATH"], 0x1F: [0, 1, 2], 0x20: [0, 1, 2], 0x21: PRETTY["IDLE"],
                     0x22: PRETTY["HURT"] * 2}


def pretty_frames(unity):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import unity_tilemap as ut
    png = os.path.join(unity, "Sprites", "Bombers", "PrettyBomber", "PrettyBomber.png")
    out = {}
    for n in range(22):
        f = ut.sprite(png, f"PrettyBomber_{n}")
        out[n] = f
    return out


def frames(unity):
    im = Image.open(os.path.join(unity, "Sprites", "Bombers", "MagnetBomber", "MagnetBomber.png")).convert("RGBA")
    rects = {}
    for n in range(23):
        row, col = [(0, k) for k in range(4)] + [(1, k) for k in range(3)] + [(2, k) for k in range(3)] + \
                   [(3, k) for k in range(3)] + [(4, k) for k in range(3)] + [(5, k) for k in range(3)] + \
                   [(6, k) for k in range(4)], None
        r, c = row[n]
        rects[n] = im.crop((32 * c, 32 * r, 32 * c + 32, 32 * r + 32))
    return rects


def way(a):
    name = bomber.NAMES.get(a, "")
    for k, w in enumerate(("direita", "baixo", "esquerda", "cima")):
        if name.endswith(w):
            return k
    return None


def pose_frames(a, n):
    if CHAR == 11:
        sp, ways = PRETTY["SPECIAL"], PRETTY["WAYS"]
    else:
        sp, ways = SPECIAL, WAYS
    if a in sp:
        return [sp[a][k % len(sp[a])] for k in range(n)]
    w = way(a)
    idle, sa, sb = ways[1 if w is None else w]
    return {1: [idle], 2: [idle, sa], 3: [idle, sa, sb], 4: [idle, sa, idle, sb], 5: [idle, sa, sa, sb, sb]}[n]


def _pose_frames_magnet(a, n):
    if a in SPECIAL:
        return [SPECIAL[a][k % len(SPECIAL[a])] for k in range(n)]
    w = way(a)
    idle, sa, sb = WAYS[1 if w is None else w]
    seq = {1: [idle], 2: [idle, sa], 3: [idle, sa, sb], 4: [idle, sa, idle, sb], 5: [idle, sa, sa, sb, sb]}[n]
    return seq


def build(unity=UNITY):
    rom = open(os.path.join(ROOT, "Super Bomberman 5 (USA).sfc"), "rb").read()
    br = bomber.BomberRom(rom, bomber.load_scripts(os.path.join(DIR, "bomber_anims.txt")))
    ref = Image.open(os.path.join(DIR, "bomber_sb6.png")).convert("RGBA")
    out = ref.copy()
    fr = pretty_frames(unity) if CHAR == 11 else frames(unity)
    # the soles of the down idle pose on Bomberman's (row 43), its middle at x = 32
    a = np.asarray(fr[0 if CHAR == 11 else 4])[:, :, 3]
    bottom = max(y for y in range(32) if a[y].any())
    dx, dy = 32 - 16, 43 - bottom
    for i, (anim, maps) in enumerate(br.poses()):
        for col in range(br.cols):
            x, y = bomber.cell_pos(i, col, br.cols)
            out.paste((0, 0, 0, 0), (x, y, x + bomber.CELL_W, y + bomber.CELL_H))
        for col, f in enumerate(pose_frames(anim, len(maps))):
            x, y = bomber.cell_pos(i, col, br.cols)
            out.alpha_composite(fr[f], (x + dx, y + dy))
    out.save(os.path.join(DIR, f"char{CHAR}_sb6.png"))
    colors = []
    for f in fr.values():
        for p in f.getdata():
            if p[3] and p[:3] not in colors:
                colors.append(p[:3])
    if len(colors) > 15:
        raise SystemExit(f"char{CHAR}: {len(colors)} colors, a bomber has 15")
    colors.sort(key=lambda c: -sum(c))
    pal = Image.new("RGB", (2, len(colors)))
    for r, c in enumerate(colors):
        pal.putpixel((0, r), c)
        pal.putpixel((1, r), c)
    pal.save(os.path.join(DIR, f"char{CHAR}_pallete.png"))
    print(f"assets/bombers/char{CHAR}_sb6.png, char{CHAR}_pallete.png ({len(colors)} colors)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0].isdigit():
        CHAR = int(args.pop(0))
    build(args[0] if args else UNITY)
