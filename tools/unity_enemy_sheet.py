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
if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):
    UNITY = sys.argv[1]           # (the frames' rects are read from its .meta files)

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
ROK, GRE, GAS = (f"Sprites/Enemies/{n}.png" for n in ("RockunSB3", "Grein", "Gashin"))     # 16 x 22, 24 x 24, 32 x 32
LEAP = "Sprites/StageAssets/World 3/3-2/VulcanFlame.png"                                 # 12 x 12
CART = [f"Sprites/StageAssets/MineCart{n}.png" for n in ("Horizontal", "Vertical")]     # 20 x 22 each
FRO, FLO, SLI = (f"Sprites/Enemies/{n}.png" for n in ("Frog", "Flower", "BusterSlime"))     # 20 x 24, 18 x 18, 16 x 32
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


def named(png, name, m=False, unity=UNITY):
    """(png, rect of the frame called `name` in its .meta, mirrored)"""
    import re
    t = open(os.path.join(unity, png + ".meta"), encoding="utf-8").read().replace(chr(13), "")
    for b in t.split(chr(10) + "    - serializedVersion:"):
        n = re.search(r"name: (.+)", b)
        r = re.search(r"x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)", b)
        if n and r and n.group(1).strip() == name:
            return (png, tuple(int(float(v)) for v in r.groups()), m)
    raise SystemExit(f"{png}: no frame {name}")


ICE, PEN, KOR, PYG = (f"Sprites/Enemies/{n}.png" for n in ("IceTower", "Pengo", "Korobokkuru", "Pygmin"))
SAN, HUR, FAR, CRA, MAT, DES = (f"Sprites/Enemies/{n}.png" for n in ("Sandi", "Hurricane", "Faroh", "Crawler", "Matango", "Despider"))
GOG, BII, ISO, FIS, JEL = (f"Sprites/Enemies/{n}.png" for n in ("Goga", "Biiron", "Isoginchakku", "FishMan", "JellyFishSB3"))
MEB, MAC, GUR, DAS = (f"Sprites/Enemies/{n}.png" for n in ("MechaBombSB3", "Machinda", "Gurun", "Dash"))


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
    # 3-1 (features/world3.py): room 3's enemies on one sheet. Unity's Fly 0-1, its child "Movimentation" (Fly_0 / Fly_1, 0.1 s
    # each, 0.27 unit = 4 px up), over its shadow (Fly.png y 0-7, as the prefab's shadow under it); Frog 2-7 (still 0, joke 1 2,
    # jump 3 4 5); Flower 8-15 (shut 0 1 2, opening 3 4, open 5 6 7); BusterSlime 16-28. Fly + BusterSlime in one OBJ palette,
    # Frog + Flower in the other (sb1_enemies.W31_CELLS); 29 = the jumping Frog's shadow (the Fly's)
    "sb6_w31": [("fly", i) for i in range(2)] + [meta(FRO, i) for i in range(6)] + [meta(FLO, i) for i in range(8)]
               + [meta(SLI, i) for i in range(13)] + [("shadow",)],
    # 3-2 (features/world3.py; asm/w32.asm): Unity's RockunSB3 (closed 0, peeping 1, down 2 3 4, up 5 6 7, left 8 9 10, right
    # 11 12 13: 3 of its 8 steps a way) in one OBJ palette with the Gashin;
    # Unity's mine cart (across 14, up / down 15) in the Grein's (W32G)
    "sb6_w32a": [meta(ROK, i) for i in (0, 2, 6, 8)] + [meta(ROK, 8, True)] + [meta(ROK, i) for i in (24, 26)]
                + [meta(ROK, 26, True)] + [meta(ROK, i) for i in (15, 17, 20)] + [meta(ROK, i, True) for i in (15, 17, 20)]
                + [("cart", i) for i in (0, 1)]
                # the volcanoes' flame leaps (Stage32VulcanFlameLeap) 16-18
                + [meta(LEAP, i) for i in range(3)],
    # Grein (walk 0-3) and Gashin (up 4-6, down 7-9, left 10-12, right 13-15), two OBJ palettes (sb1_enemies "cells")
    "sb6_w32b": [meta(GRE, i) for i in (0, 1, 2, 3)] + [meta(GAS, i) for i in range(9)]
                + [meta(GAS, i, True) for i in (6, 7, 8)]
                # the Gashin's eatFrames after the first (= 7): its mouth on the bomb 16-18, shut with smoke 19, 20
                + [meta(GAS, i) for i in (10, 11, 12, 17, 18)],
    # 3-3 (features/world3.py ROOM3, sb1_enemies "goga".. "jelly", stage-local tables): Unity's room 3. Sheet a (one OBJ palette,
    # 96 tiles: the Bubble Chip's crash needs an OBJ page): Goga down 0-2 (3 of its 8 frames), left 3-4, right 5-6
    # (mirrored), up 7-8, going under 9-10, under water 11; Biiron walk 12-15, its jump (the second picture) up 16, down 17,
    # left 18, right 19; JellyFishSB3 walk 20-22, shock 23-24
    "sb6_w33a": [meta(GOG, i) for i in (0, 3, 5, 8, 10)] + [meta(GOG, i, True) for i in (8, 10)]
                + [meta(GOG, i) for i in (12, 14, 19, 21, 23)]
                + [named(BII, f"Biiron_{n}") for n in ("Walk_1", "Walk_2", "Walk_3", "Walk_4", "JumpUp_2", "JumpDown_2",
                                                       "JumpLeft_2", "JumpRight_2")]
                + [named(JEL, n) for n in ("Walk_1", "Walk_2", "Walk_3", "Shock_1", "Shock_4")],
    # sheet b (the other palette): Isoginchakku walk 0-3, its strike down 4-6, up 7-9, right 10-12, left 13-15 (mirrored); FishMan's
    # spear up 16, down 17, left 18, right 19
    "sb6_w33b": [named(ISO, f"Walk_{i}") for i in (1, 2, 3, 4)]
                + [named(ISO, f"Attack{w}_{i}") for w in ("Down", "Up", "Right") for i in (1, 3, 4)]
                + [named(ISO, f"AttackRight_{i}", True) for i in (1, 3, 4)]
                + [named(FIS, "FishMan_Spear_Up"), named(FIS, "FishMan_Spear_Down"), named(FIS, "FishMan_Spear_Lef"),
                   named(FIS, "FishMan_Spear_Lef", True)],
    # (sheets "..f / c / p / i / k / m / g": the poses of a streamed kind, sent one at a time: sb1_enemies `stream`)
    # FishMan down 0-2, up 3-5, left 6-8, right 9-11, throwing down 12, up 13, left 14, right 15
    "sb6_w33f": [named(FIS, f"FishMan_{w}_{i}") for w in ("Down", "Up", "Left") for i in (1, 2, 3)]
                + [named(FIS, f"FishMan_Left_{i}", True) for i in (1, 2, 3)]
                + [named(FIS, f"FishMan_Throw_{w}") for w in ("Down", "Up", "Left")] + [named(FIS, "FishMan_Throw_Left", True)],
    # 3-4 (Unity's Stage_3-4 room 3). Sheet a: Sandi 0-11 (Unity's own numbers); Despider left 12-13, right 14-15 (mirrored), up
    # 16-17, down 18-19, its web up 20-21, down 22-23, left 24-25, right 26-27, opening 28-31
    "sb6_w34a": [meta(SAN, i) for i in range(12)]
                + [meta(DES, i) for i in (0, 1)] + [meta(DES, i, True) for i in (0, 1)]
                + [meta(DES, i) for i in (6, 7, 12, 13, 2, 3, 8, 9, 4, 5, 10, 11, 14, 15, 16, 17)],
    # sheet b: Faroh up 0-2, left 3-5, right 6-8 (mirrored), down 9-11, its flame 12-17
    "sb6_w34b": [meta(FAR, i) for i in range(6)] + [meta(FAR, i, True) for i in (3, 4, 5)] + [meta(FAR, i) for i in (6, 7, 8, 11, 12, 13, 14, 15, 16)],
    # Crawler left 0-1, down 2-3, up 4-5, getting ready left 6-7, down 8-9, up 10-11, rolling across 12-15, up / down 16-19; mirrored:
    # walk 20-21, ready 22-23, rolling 24-27
    "sb6_w34c": [meta(CRA, i) for i in (8, 9, 12, 13, 16, 17, 10, 11, 14, 15, 18, 19, *range(8))] + [meta(CRA, i, True) for i in (8, 9, 10, 11, 0, 1, 2, 3)],
    # 3-5 (Unity's Stage_3-5 room 3). Sheet a: the IceTower's star 0-3, its small ones 4-7, the Pengo's snow 8-13
    "sb6_w35a": [meta(ICE, i) for i in (20, 21, 24, 25, 12, 13, 14, 15)] + [meta(PEN, i) for i in range(19, 25)],
    # IceTower walk 0-3, going under 4-14, waiting 15-16
    "sb6_w35i": [meta(ICE, i) for i in (0, 1, 2, 9, 17, 18, 19, 27, 26, 8, 7, 6, 5, 3, 4, 10, 11)],
    # Pengo down 0-2, left 3-5, up 6-8, making snow down 9-11, left 12-14, up 15-17; mirrored: 18-20, 21-23
    "sb6_w35p": [meta(PEN, i) for i in (0, 1, 2, 7, 8, 9, 13, 14, 15, 3, 4, 5, 10, 11, 12, 16, 17, 18)]
                + [meta(PEN, i, True) for i in (7, 8, 9, 10, 11, 12)],
    # sheet b: Pygmin left 0-2, right 3-5 (mirrored), down 6-8, up 9-11, its throw left 12-13, right 14-15, down 16-17, up 18-19; the
    # ball 20, the chain up 21, down 22, across 23; the Korobokkuru's shadow, low 24, high 25
    "sb6_w35b": [meta(PYG, i) for i in (0, 1, 2)] + [meta(PYG, i, True) for i in (0, 1, 2)] + [meta(PYG, i) for i in (5, 6, 7, 11, 12, 13, 3, 4)]
                + [meta(PYG, i, True) for i in (3, 4)] + [meta(PYG, i) for i in (8, 9, 14, 15, 18, 16, 17, 19)] + [meta(KOR, i) for i in (27, 29)],
    # Korobokkuru 0-23 (Unity's own numbers: down 0-7, up 8-15, changing 16-17, falling 18, landing 19-20, jumping 21-23)
    "sb6_w35k": [meta(KOR, i) for i in range(24)],
    # 3-6 (Unity's Stage_3-6 room 3; its Roboido = 48 x 48 pictures, left out). Sheet a: the Gurun's rocket up 0-2, down 3-5, left
    # 6-8, right 9-11, its explosion 12-19
    "sb6_w36a": [meta(GUR, i) for i in (42, 41, 40, 39, 38, 37, 45, 44, 43)] + [meta(GUR, i, True) for i in (45, 44, 43)]
                + [meta(GUR, i) for i in range(29, 37)],
    # MechaBombSB3 down 0-2, up 3-5, left 6-8, right 9-11 (mirrored), its fuse lit 12-14
    "sb6_w36m": [meta(MEB, i) for i in (7, 8, 9, 0, 1, 2, 3, 4, 5)] + [meta(MEB, i, True) for i in (3, 4, 5)] + [meta(MEB, i) for i in (10, 11, 12)],
    # Gurun on the ground 0-2, getting ready 3-10, taking off 11-13, flying 14-15, getting its rocket out 16-19, shooting 20-25
    "sb6_w36g": [meta(GUR, i) for i in (5, 6, 7, *range(10, 18), 0, 1, 2, 3, 4, 19, 20, 21, 22, *range(23, 29))],
    # sheet b: Machinda down 0-3, left 4-7, up 8-11, right 12-15 (mirrored); Dash left 16-18, right 19-21 (mirrored), down 22-24,
    # up 25-27 (3 of Unity's 5 pictures a way), at full speed left 28, right 29, down 30, up 31
    "sb6_w36b": [meta(MAC, i) for i in range(12)] + [meta(MAC, i, True) for i in (4, 5, 6, 7)]
                + [meta(DAS, i) for i in (0, 2, 4)] + [meta(DAS, i, True) for i in (0, 2, 4)]
                + [meta(DAS, i) for i in (6, 8, 10, 12, 14, 16)] + [meta(DAS, 5), meta(DAS, 5, True), meta(DAS, 11), meta(DAS, 17)],
    # a Grein's copies (Unity's GreinMovementController fireSprites): coming up 0-3, their face 4 (and mirrored: _10 would not fit in its OBJ page)
    "sb6_w32c": [meta(GRE, i) for i in (5, 6, 7, 8, 9)],
}


MOST = {n: 99 for n in SHEETS if n.startswith(("sb6_w31", "sb6_w32", "sb6_w33", "sb6_w34", "sb6_w35", "sb6_w36"))}       # (two palettes: sb1_enemies merges the colors)


# 3-2's fire palette holds the Grein, its copies, the flame leaps and the mine cart: 15 colors (5-bit RGB), these merged by hand
# (the Grein's rarest reds / yellows; the cart's 11 -> 5 of its own, black and white)
W32G = {(17, 0, 0): (22, 0, 0), (31, 31, 0): (31, 25, 0), (31, 19, 0): (31, 14, 0),
        (5, 2, 2): (0, 0, 0), (12, 4, 4): (14, 5, 4), (16, 7, 6): (14, 5, 4), (20, 9, 8): (22, 11, 9), (24, 13, 11): (22, 11, 9),
        (28, 16, 14): (30, 19, 17), (30, 25, 24): (31, 31, 31)}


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
        if cell[0] == "shadow":
            im = Image.open(os.path.join(unity, FLY)).convert("RGBA")
            out.alpha_composite(im.crop((1, im.height - 8, 17, im.height)), (32 * k + 8, 24))
            continue
        if cell[0] == "fly":                       # Fly_i 4 px over its shadow (both in Fly.png)
            im = Image.open(os.path.join(unity, FLY)).convert("RGBA")
            x = 1 + 20 * cell[1]
            out.alpha_composite(im.crop((x, im.height - 8, x + 16, im.height)), (32 * k + 8, 24))
            out.alpha_composite(im.crop((x, im.height - 24, x + 16, im.height - 8)), (32 * k + 8, 4))
            continue
        if cell[0] == "cart":
            im = Image.open(os.path.join(unity, CART[cell[1]])).convert("RGBA")
            im = im.crop(im.getbbox())
            out.alpha_composite(im, (32 * k + 16 - im.width // 2, 31 - im.height))
            continue
        png, (x, y, w, h), m = cell
        im = Image.open(os.path.join(unity, png)).convert("RGBA")
        f = im.crop((x, im.height - y - h, x + w, im.height - y))
        if m:
            f = f.transpose(Image.FLIP_LEFT_RIGHT)
        out.alpha_composite(f, (32 * k + 16 - w // 2, 32 - h))
    out = fit15(out, MOST.get(name, 15))
    if name.startswith("sb6_w32"):
        out.putdata([(*(8 * v for v in W32G[c]), 255) if p[3] and (c := tuple(v >> 3 for v in p[:3])) in W32G else p for p in out.getdata()])
    path = os.path.join(ROOT, "assets", "enemies", name + ".png")
    out.save(path)
    print(f"{path}: {len(cells)} cells")


if __name__ == "__main__":
    for n in (sys.argv[2:] or SHEETS):
        build(n, sys.argv[1] if len(sys.argv) > 1 else UNITY)
