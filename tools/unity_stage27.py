#!/usr/bin/env python3
"""assets/stages/sb6_2-7_field.png / _soft.png from SB6 Unity's Stage_2-7 (the Sun Mask's room: Unity cells x -11..5,
y 4..-8 = the 17 x 13 picture, as 2-6's; features/sb1_stages.py "sb6_2-7").

    python tools/unity_stage27.py [UNITY_ASSETS]

The scene's Ground and Indestructibles tilemaps as they are (tools/unity_tilemap.py); its Destructibles are the room
below (2-6's copy), out of the box. The arena has no soft block (SB5's random ones are dropped, as 1-7's): the soft
block picture is the floor.
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "stages")
BOX = (-11, -8, 5, 4)
FLOOR = (1, 1)          # a floor cell of the picture (SB5 cell (0, 1)... picture column 1, row 1)


def build(unity=ut.UNITY):
    maps = ut.tilemaps("Stage_2-7", unity)
    base = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    for name in ("Ground", "Indestructibles"):
        base.alpha_composite(ut.render(maps[name], BOX))
    os.makedirs(OUT, exist_ok=True)
    base.convert("RGB").save(os.path.join(OUT, "sb6_2-7_field.png"))
    x, y = FLOOR
    base.crop((16 * (x + 1), 16 * y, 16 * (x + 2), 16 * y + 16)).convert("RGB").save(os.path.join(OUT, "sb6_2-7_soft.png"))
    print("assets/stages/sb6_2-7_field.png, _soft.png")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ut.UNITY)
