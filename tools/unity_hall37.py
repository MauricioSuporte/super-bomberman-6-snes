#!/usr/bin/env python3
"""assets/stages/sb6_3-7_field.png / _soft.png and sb6_3-8_field.png / _soft.png: SB6 Unity's 3-7 / 3-8 arena = the World 3
Hall (sb6_hall3_field.png, tools/unity_hall3.py) with the hard blocks World3HallStageSevenSequence drops in it
(CreateDropCells: 3-7 rows y 3-4 for x -7..5 and the pillars x -6..4, y -5..1 step 2; 3-8 the pillars up to y 3, no rows),
its indestructibleTile (Tiles/World3Hall Tiles_49) drawn on those cells. Its destructibleTile (2-3 tiles_0) is the soft
block (sb6_3-7_burn.png = its destruction over the floor); 3-7's 14 DestructibleCells are fixed soft blocks (features/world3.py BOSS37). SB5 cell (c, r) = Unity (x + 8, 5 - y);
picture column = c + 1.

    python tools/unity_hall37.py [UNITY_ASSETS]
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SDIR = os.path.join(ROOT, "assets", "stages")
BLOCK = ("2b3ee1a29c1126b40b55bb53e55d4420", -2117749052)      # Tiles_49 (World3Hall)
SOFT = ("6941c19c1cba83a4cbc94f1207289cd9", 742555169669989133)  # 2-3 tiles_0
BURN = ("76a7fa955a622ad4881f2ccb22d7ee40", (-6516459092989386093, -4272425943821075466, 402815961051554184,
                                             7889269808043950333, -6041832778126409986))    # Destructible_2-3.prefab (5 of its 6)
DESTRUCTIBLE = [(-5, -5), (-3, -5), (1, -5), (3, -5), (-6, -4), (4, -4), (-3, -3), (3, -3), (-6, 0), (4, 0), (-5, 1),
                (-3, 1), (1, 1), (3, 1)]


def drop_cells(final):
    cells = [] if final else [(x, y) for y in (3, 4) for x in range(-7, 6)]
    cells += [(x, y) for y in range(-5, (3 if final else 1) + 1, 2) for x in range(-6, 5, 2)]
    return cells


def cell(x, y):
    return x + 8, 5 - y


def build(unity=ut.UNITY):
    g = ut.guid_paths(unity)
    block = ut.sprite(g[BLOCK[0]], BLOCK[1])
    soft = ut.sprite(g[SOFT[0]], SOFT[1])
    hall = Image.open(os.path.join(SDIR, "sb6_hall3_field.png")).convert("RGBA")
    for name, final in (("3-7", False), ("3-8", True)):
        im = hall.copy()
        for x, y in drop_cells(final):
            c, r = cell(x, y)
            im.alpha_composite(block, (16 * (c + 1), 16 * r))
        im.convert("RGB").save(os.path.join(SDIR, f"sb6_{name}_field.png"))
        Image.alpha_composite(Image.new("RGBA", (16, 16), (0, 0, 0, 255)), soft).convert("RGB").save(
            os.path.join(SDIR, f"sb6_{name}_soft.png"))
    # its burning pictures over the Hall's floor: the most common floor cell under those 14 blocks (a transparent pixel shows
    # the backdrop, blue, on the field's layer)
    under = [hall.crop((16 * (c + 1), 16 * r, 16 * (c + 2), 16 * r + 16)) for c, r in (cell(x, y) for x, y in DESTRUCTIBLE)]
    count = {}
    for u in under:
        count[u.tobytes()] = count.get(u.tobytes(), 0) + 1
    floor = max(under, key=lambda u: count[u.tobytes()])
    strip = Image.new("RGB", (80, 16))
    for k, i in enumerate(BURN[1]):
        strip.paste(Image.alpha_composite(floor, ut.sprite(g[BURN[0]], i)).convert("RGB"), (16 * k, 0))
    strip.save(os.path.join(SDIR, "sb6_3-7_burn.png"))
    print("3-7 soft blocks:", sorted(cell(x, y) for x, y in DESTRUCTIBLE))


if __name__ == "__main__":
    build(*sys.argv[1:])
