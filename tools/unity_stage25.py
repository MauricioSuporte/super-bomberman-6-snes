#!/usr/bin/env python3
"""assets/stages/sb6_2-5_field.png / _soft.png / _burn.png (and the variants below) from SB6 Unity's 2-5 tiles
(Sprites/Tiles/2-5/2-5 tiles.png, 2-5Gate.png) in Super Bomberman 2's 5-4 layout (features/sb1_stages.py "sb6_2-5": 17 x 13
cells, SB5 column c = picture column c + 1).

    python tools/unity_stage25.py [UNITY_ASSETS]

Walls: Stage_2-5's own cells (Indestructibles, with their flips): the top wall = its lowest wall row (y 15: ledge, lights),
the side walls = its columns x -10 / -9 and 4 / 5 (3 rows a period), the bottom wall = its row y -10, one more middle piece
(Unity's field is 12 cells wide, SB5's 13). The exit as 2-4's: 3 x 2 cells (6, 0)-(8, 1) = Unity's cells around its
opening (x -2..0, y 16 / 15: 74, 75 flipped, 74 flipped over 100, the opening 101, 100 flipped) with its gate, 2-5Gate
(stairs, 48 x 32), over them; (6, 1) / (8, 1) are walls, (7, 1) the opening. Field: SB2 5-4's 13 x 11 (hard blocks on
even columns / rows, as every SB5 stage), Unity's floor 6, floor 7 (the shadow along the top) under the top wall and under
each hard block, hard block 70. Soft block: Unity's Destructibles tile 2; burning: 2-5 tiles 126-130. The light switch
(world2.SWITCH5) as the stage starts (dark: tiles_1); the fragile floor cells (world2.FRAGILE5) plain floor.

Variants sb6_2-5_<v>_field.png (same picture, only those cells changed; sb1_stages gives each changed cell a metatile of its
own): lit (the switch: tiles_0), crack (fragile cells: tiles_31), hole (tiles_30), gate1 .. gate4 (2-5Gate_1 .. 4: the
stairs sink), gate5 (open: no stairs).
"""
import os
import re
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb6.features import world2  # noqa: E402

UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets")
OUT = os.path.join(ROOT, "assets", "stages")

# Stage_2-5's wall cells (sprite number, mirrored) by Unity column x -10..5 (the scene's Indestructibles)
TOP = [(73, 0), (97, 0), (99, 1), (152, 0), (99, 0), (99, 1), (152, 0), (99, 0), (100, 0), None, (100, 1), (99, 1), (152, 0),
       (99, 0), (97, 1), (73, 1)]
SIDE = [((120, 0), (121, 0)), ((59, 0), (82, 0)), ((52, 0), (165, 0))]     # rows 14, 13, 12 of the scene, then again
BOTTOM = [(164, 0), (176, 0), (177, 0), (79, 0), (177, 1), (177, 0), (79, 0), (177, 1), (177, 0), (79, 0), (177, 1), (177, 0),
          (79, 0), (177, 1), (176, 1), (164, 1)]
OPENING = 101                      # Ground under the exit's opening
FLOOR, FLOOR_TOP, HARD, SOFT = 6, 7, 70, 2
BURN = (126, 127, 128, 129, 130)
GATE_TOP = [(74, 0), (75, 1), (74, 1)]          # Unity's (x -2..0, y 16), above the opening's row
GATE_BOTTOM = [(100, 0), None, (100, 1)]        # (y 15; None = the opening)
DARK, LIT, CRACK, HOLE = 1, 0, 31, 30           # the switch (Unity's tileA = dark, tileB = lit), FragileFloor's tiles


def sprites(unity):
    png = os.path.join(unity, "Sprites", "Tiles", "2-5", "2-5 tiles.png")
    t = open(png + ".meta", encoding="utf-8").read().replace("\r", "")
    im = Image.open(png).convert("RGBA")
    out = {}
    for b in t.split("\n    - serializedVersion:"):
        n = re.search(r"name: 2-5 tiles_(\d+)", b)
        r = re.search(r"x: (\S+)\s*\n\s*y: (\S+)\s*\n\s*width: (\S+)\s*\n\s*height: (\S+)", b)
        if n and r:
            x, y, w, h = [int(float(v)) for v in r.groups()]
            out[int(n.group(1))] = im.crop((x, im.height - y - h, x + w, im.height - y))
    return out


def gate_frames(unity):
    """2-5Gate_0 .. 4 (48 x 32 each, side by side in the PNG)."""
    im = Image.open(os.path.join(unity, "Sprites", "Tiles", "2-5", "2-5Gate.png")).convert("RGBA")
    if im.size != (240, 32):
        raise SystemExit("2-5Gate.png: 5 pictures of 48 x 32 expected")
    return [im.crop((48 * k, 0, 48 * k + 48, 32)) for k in range(5)]


def build(unity=UNITY):
    sp = sprites(unity)
    gates = gate_frames(unity)

    def cell(n, flip=0):
        c = sp[n]
        return c.transpose(Image.FLIP_LEFT_RIGHT) if flip else c

    def field(gate=0, switch=DARK, fragile=None):
        img = Image.new("RGBA", (17 * 16, 13 * 16), (0, 0, 0, 255))

        def put(c, r, im):
            img.alpha_composite(im, (16 * c, 16 * r))
        # 13 field columns: Unity's 6 cells left of the opening (lights 3 apart), the right side their mirror
        left = [(99, 1), (152, 0), (99, 0), (152, 0), (99, 0), (100, 0)]
        top = TOP[:2] + left + [None] + [(n, 1 - f) for n, f in reversed(left)] + TOP[14:]
        if len(top) != 17:
            raise SystemExit(f"top row: {len(top)} cells")
        for c, t in enumerate(top):
            if t is not None:
                put(c, 0, cell(*t))
        bottom = BOTTOM[:8] + [(177, 0)] + BOTTOM[8:]
        for c, t in enumerate(bottom):
            put(c, 12, cell(*t))
        for r in range(1, 12):
            (a, fa), (b, fb) = SIDE[(r - 1) % 3]
            put(0, r, cell(a, fa))
            put(1, r, cell(b, fb))
            put(15, r, cell(b, 1 - fb))
            put(16, r, cell(a, 1 - fa))
            for c in range(1, 14):                             # SB5 columns 1-13
                hard = c % 2 == 0 and r % 2 == 0
                if hard:
                    put(c + 1, r, cell(HARD))
                elif r == 1 or (c % 2 == 0 and (r - 1) % 2 == 0 and r > 1):
                    put(c + 1, r, cell(FLOOR_TOP))
                else:
                    put(c + 1, r, cell(FLOOR))
        gx, gy = world2.GATE5                                  # the exit: SB5 cells (gx - 1 .. gx + 1, gy - 1 .. gy)
        for k in range(3):
            put(gx + k, gy - 1, cell(*GATE_TOP[k]))
            if GATE_BOTTOM[k] is None:
                put(gx + k, gy, cell(FLOOR_TOP))
                put(gx + k, gy, cell(OPENING))
            else:
                put(gx + k, gy, cell(*GATE_BOTTOM[k]))
        if gate < 5:
            img.alpha_composite(gates[gate], (16 * gx, 16 * (gy - 1)))
        sx, sy = world2.SWITCH5
        put(sx + 1, sy, cell(switch))
        for x, y in world2.FRAGILE5:
            if x % 2 == 0 and y % 2 == 0:
                raise SystemExit(f"fragile floor ({x}, {y}) is a hard block")
            if fragile is not None:
                put(x + 1, y, cell(fragile))
        return img.convert("RGB")
    os.makedirs(OUT, exist_ok=True)
    pics = {"field": field(), "lit": field(switch=LIT), "crack": field(fragile=CRACK), "hole": field(fragile=HOLE)}
    for k in range(1, 6):
        pics[f"gate{k}"] = field(gate=k)
    for name, img in pics.items():
        img.save(os.path.join(OUT, "sb6_2-5_field.png" if name == "field" else f"sb6_2-5_{name}_field.png"))
    soft = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
    soft.alpha_composite(cell(FLOOR))
    soft.alpha_composite(cell(SOFT))
    soft.convert("RGB").save(os.path.join(OUT, "sb6_2-5_soft.png"))
    burn = Image.new("RGBA", (80, 16), (0, 0, 0, 255))
    for k, n in enumerate(BURN):
        burn.alpha_composite(cell(FLOOR), (16 * k, 0))
        burn.alpha_composite(cell(n), (16 * k, 0))
    burn.convert("RGB").save(os.path.join(OUT, "sb6_2-5_burn.png"))
    print("assets/stages/sb6_2-5_field.png, _soft.png, _burn.png, " + ", ".join(f"sb6_2-5_{n}_field.png" for n in pics if n != "field"))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else UNITY)
