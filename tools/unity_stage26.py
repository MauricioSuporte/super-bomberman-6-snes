#!/usr/bin/env python3
"""assets/stages/sb6_2-6_field.png / _soft.png / _burn.png and sb6_2-6_gate1..5_field.png from SB6 Unity's Stage_2-6 (its top
room: Unity cells x -11..5, y 4..-8 = the 17 x 13 picture, SB5 column c = picture column c + 1, row r = Unity y 4 - r;
features/sb1_stages.py "sb6_2-6").

    python tools/unity_stage26.py [UNITY_ASSETS]

The scene's Ground and Indestructibles tilemaps as they are (tools/unity_tilemap.py), without its Destructibles: the 14 gold
rings (2-5 tiles_2) are soft blocks SB5 places from a fixed list (world2.RINGS6, op FF F1 / FF F2), so the field under them
is floor. Its gate (Unity's Gate: 2-5Gate, 48 x 32, centre (-2.5, 3) = SB5 cells (6, 1)-(8, 2), finishTriggerCell (-3, 2) =
the opening (7, 2)) closed over the field; gate1 .. gate5 = its pictures 1 .. 4, then none (open), as 2-5's.
Soft block: the ring over the floor under it; burning: 2-5 tiles 126-130 over that floor (Destructible_2-5's, as 2-5's).
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402
from sb6.features import world2  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "stages")
BOX = (-11, -8, 5, 4)
RING, BURN = "2-5 tiles_2", ("2-5 tiles_126", "2-5 tiles_127", "2-5 tiles_128", "2-5 tiles_129", "2-5 tiles_130")


def build(unity=ut.UNITY):
    maps = ut.tilemaps("Stage_2-6", unity)
    base = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    for name in ("Ground", "Indestructibles"):
        base.alpha_composite(ut.render(maps[name], BOX))
    rings = sorted((x + 10, 4 - y) for (x, y) in maps["Destructibles"] if BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3])
    if rings != sorted(world2.RINGS6):
        raise SystemExit(f"Stage_2-6's rings {rings} are not world2.RINGS6")
    png = os.path.join(unity, "Sprites", "Tiles", "2-5", "2-5Gate.png")
    gates = [ut.sprite(png, f"2-5Gate_{k}") for k in range(5)]
    gx, gy = world2.GATE6
    tiles = os.path.join(unity, "Sprites", "Tiles", "2-5", "2-5 tiles.png")
    os.makedirs(OUT, exist_ok=True)
    for k in range(6):
        img = base.copy()
        if k < 5:
            img.alpha_composite(gates[k], (16 * gx, 16 * (gy - 1)))
        img.convert("RGB").save(os.path.join(OUT, "sb6_2-6_field.png" if k == 0 else f"sb6_2-6_gate{k}_field.png"))
    x, y = world2.RINGS6[0]
    floor = base.crop((16 * (x + 1), 16 * y, 16 * (x + 2), 16 * y + 16))
    soft = floor.copy()
    soft.alpha_composite(ut.sprite(tiles, RING))
    soft.convert("RGB").save(os.path.join(OUT, "sb6_2-6_soft.png"))
    burn = Image.new("RGBA", (16 * len(BURN), 16))
    for k, n in enumerate(BURN):
        burn.paste(floor, (16 * k, 0))
        burn.alpha_composite(ut.sprite(tiles, n), (16 * k, 0))
    burn.convert("RGB").save(os.path.join(OUT, "sb6_2-6_burn.png"))
    print("assets/stages/sb6_2-6_field.png, _soft.png, _burn.png, sb6_2-6_gate1..5_field.png")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ut.UNITY)
