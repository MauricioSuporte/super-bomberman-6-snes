#!/usr/bin/env python3
"""SB6 Unity enemy sprites -> an SNES enemy sheet (assets/enemies/<name>.png) for tools/sb6/features/sb1_enemies.py.

    python tools/unity_enemy_sheet.py [UNITY_ASSETS]

Each cell is 32 x 32 (KINDS cell (32, 32, 8, 16)): the Unity frame bottom-aligned, centered on x 16. A "m" cell is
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


PIK = "Sprites/Enemies/Pikarin.png"            # 24 x 24 frames Pikarin_0..21 (rects read from its .meta)
KUR = "Sprites/Enemies/Kuragarin.png"          # 16 x 24 frames Kuragarin_0..17
FLY = "Sprites/Enemies/Fly.png"                # 16 x 16 frames Fly_0..2 (x 1, 21, 41; y 8), shadows below


def meta(png, i, m=False, unity=UNITY):
    """(png, rect of frame <name>_i as its .meta gives it, mirrored)"""
    import re
    t = open(os.path.join(unity, png + ".meta"), encoding="utf-8").read().replace(chr(13), "")
    base = os.path.splitext(os.path.basename(png))[0]
    for b in t.split(chr(10) + "    - serializedVersion:"):
        n = re.search(r"name: (.+)", b)
        r = re.search(r"x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)", b)
        if n and r and n.group(1).strip() == f"{base}_{i}":
            return (png, tuple(int(float(v)) for v in r.groups()), m)
    raise SystemExit(f"{png}: no frame {i}")


# 2-4 (features/world2.py): RedMechaBomb, MunchieJump, Blocker on one sheet of 64 tiles (sb1_enemies.KINDS "redmech",
# "munchie", "blocker"; cell numbers there)
SHEETS = {
    "sb6_w24": [red(0), red(1), red(2), red(3), red(10), red(11), red(10, True), red(11, True),     # 0-7 walk D D U U L L R R
                red(7), red(8), red(9), red(4), red(5), red(6),                                   # 8-13 land 7 8 9, bomb 4 5 6
                mun(0), mun(4), mun(8), mun(10), mun(12), mun(14), mun(17), mun(14, True), mun(17, True),  # 14-22
                blk(0), blk(1), blk(2), blk(0, True), blk(1, True), blk(2, True)],                  # 23-28 left, right
    # 2-5: Pikarin and Kuragarin (Unity's LightSensitiveEnemyMovementController: walk, and "Charge" = energized), one sheet
    # each (one OBJ palette each), the same cells: walk down 0-2, left 3-5, up 6-8, right 9-11 (left mirrored, as Unity's
    # Rigth = Left flipped); energized down 12-13, left 14-15, up 16-17, right 18-19.
    # Pikarin: walk down 7 8 9, left 0 1 2, up 10 11 12; energized down 16 17, left 18 19, up 14 15
    "sb6_w25a": [meta(PIK, i) for i in (7, 8, 9, 0, 1, 2, 10, 11, 12)] + [meta(PIK, i, True) for i in (0, 1, 2)]
                + [meta(PIK, i) for i in (16, 17, 18, 19, 14, 15)] + [meta(PIK, i, True) for i in (18, 19)],
    "sb6_w25b": [meta(KUR, i) for i in range(9)] + [meta(KUR, i, True) for i in (3, 4, 5)]           # 0-8, 9-11 right
                + [meta(KUR, i) for i in (9, 10, 12, 13, 15, 16)] + [meta(KUR, i, True) for i in (12, 13)],  # charged 12-17, 18-19 right
    # (charged: 2 of Unity's 3 pictures a way, so that the sheet fits in 64 tiles)
    # 3-1 (features/world3.py): Unity's Fly, its child "Movimentation" (Fly_0 / Fly_1, 0.1 s each, 0.27 unit = 4 px up),
    # over its shadow (Fly.png y 0-7, as the prefab's shadow under it) for SB5's fly (type $11, sb1_enemies.KINDS "fly")
    "sb6_fly": [("fly", i) for i in range(2)],
}


MOST = {"sb6_fly": 7}             # (3-1's fly: SB5's fly palette, 8 colors, rewritten in place: bank $81 is full)


def fit15(im, most=15):
    """At most `most` opaque colors (one OBJ palette): over that, k-means on the opaque pixels (weighted by use,
    farthest-point start: small details such as the eyes keep a color of their own)."""
    import numpy as np
    a = np.array(im.convert("RGBA"))
    opaque = a[:, :, 3] > 0
    cols, cnt = np.unique(a[opaque][:, :3].astype(float), axis=0, return_counts=True)
    if len(cols) <= most:
        return im
    c = [cols[cnt.argmax()]]
    for _ in range(most - 1):
        c.append(cols[np.min([((cols - x) ** 2).sum(1) for x in c], 0).argmax()])
    c = np.array(c)
    for _ in range(50):
        lab = np.argmin(((cols[:, None] - c[None]) ** 2).sum(2), 1)
        for k in range(most):
            if (lab == k).any():
                c[k] = np.average(cols[lab == k], 0, weights=cnt[lab == k])
    lab = np.argmin(((a[:, :, :3][..., None, :].astype(float) - c) ** 2).sum(-1), -1)
    a[:, :, :3] = np.where(opaque[..., None], c[lab].round(), 0)
    a[:, :, 3] = np.where(opaque, 255, 0)
    return Image.fromarray(a.astype(np.uint8))


def build(name, unity=UNITY):
    cells = SHEETS[name]
    out = Image.new("RGBA", (32 * len(cells), 32), (0, 0, 0, 0))
    for k, cell in enumerate(cells):
        if cell[0] == "fly":                       # Fly_i 4 px over its shadow (both in Fly.png)
            im = Image.open(os.path.join(unity, FLY)).convert("RGBA")
            x = 1 + 20 * cell[1]
            out.alpha_composite(im.crop((x, im.height - 8, x + 16, im.height)), (32 * k + 8, 24))
            out.alpha_composite(im.crop((x, im.height - 24, x + 16, im.height - 8)), (32 * k + 8, 4))
            continue
        png, (x, y, w, h), m = cell
        im = Image.open(os.path.join(unity, png)).convert("RGBA")
        f = im.crop((x, im.height - y - h, x + w, im.height - y))
        if m:
            f = f.transpose(Image.FLIP_LEFT_RIGHT)
        out.alpha_composite(f, (32 * k + 16 - w // 2, 32 - h))
    out = fit15(out, MOST.get(name, 15))
    path = os.path.join(ROOT, "assets", "enemies", name + ".png")
    out.save(path)
    print(f"{path}: {len(cells)} cells")


if __name__ == "__main__":
    for n in (sys.argv[2:] or SHEETS):
        build(n, sys.argv[1] if len(sys.argv) > 1 else UNITY)
