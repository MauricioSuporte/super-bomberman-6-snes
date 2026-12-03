#!/usr/bin/env python3
"""SB6 Unity enemy sprites -> an SNES enemy sheet (assets/enemies/<name>.png) for tools/sb6/features/sb1_enemies.py.

    python tools/unity_enemy_sheet.py [UNITY_ASSETS]

Each cell is 32 x 32 (KINDS cell (32, 32, 8, 16)): the Unity frame bottom-aligned, its left edge at x 8. A "m" cell is
the frame mirrored. SHEETS lists, per sheet, the cells: (Unity png, rect x y w h as in its .meta, mirrored).
"""
import os
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")

RED = "Sprites/Enemies/Red Mech Bomb.png"      # 16 x 24 frames (.meta Red Mech Bomb_0..12)
RM = {0: (0, 96), 1: (16, 96), 2: (0, 72), 3: (16, 72), 4: (0, 48), 5: (16, 48), 6: (32, 48), 7: (0, 24), 8: (16, 24),
      9: (32, 24), 10: (0, 0), 11: (16, 0), 12: (32, 0)}
MUN = "Sprites/Enemies/MunchieJump.png"        # 16 x 16 frames MunchieJump_0..26
BLK = "Sprites/Enemies/Blocker.png"            # 16 x 17 frames Blocker_0..3


def red(i, m=False):
    return (RED, RM[i] + (16, 24), m)


def mun(i, m=False):
    return (MUN, (16 * (i % 10), 32 - 16 * (i // 10), 16, 16), m)


def blk(i, m=False):
    return (BLK, (16 * i, 0, 16, 17), m)


# 2-4 (features/world2.py): RedMechaBomb, MunchieJump, Blocker on one sheet of 64 tiles (sb1_enemies.KINDS "redmech",
# "munchie", "blocker"; cell numbers there)
SHEETS = {
    "sb6_w24": [red(0), red(1), red(2), red(3), red(10), red(11), red(10, True), red(11, True),     # 0-7 walk D D U U L L R R
                red(7), red(8), red(9), red(4), red(5), red(6),                                   # 8-13 land 7 8 9, bomb 4 5 6
                mun(0), mun(4), mun(8), mun(10), mun(12), mun(14), mun(17), mun(14, True), mun(17, True),  # 14-22
                blk(0), blk(1), blk(2), blk(0, True), blk(1, True), blk(2, True)],                  # 23-28 left, right
}


def build(name, unity=UNITY):
    cells = SHEETS[name]
    out = Image.new("RGBA", (32 * len(cells), 32), (0, 0, 0, 0))
    for k, (png, (x, y, w, h), m) in enumerate(cells):
        im = Image.open(os.path.join(unity, png)).convert("RGBA")
        f = im.crop((x, im.height - y - h, x + w, im.height - y))
        if m:
            f = f.transpose(Image.FLIP_LEFT_RIGHT)
        out.alpha_composite(f, (32 * k + 8, 32 - h))
    path = os.path.join(ROOT, "assets", "enemies", name + ".png")
    out.save(path)
    print(f"{path}: {len(cells)} cells")


if __name__ == "__main__":
    for n in SHEETS:
        build(n, sys.argv[1] if len(sys.argv) > 1 else UNITY)
