#!/usr/bin/env python3
"""assets/world_map/zone3_hall.png, zone3_portal.png and zone3_portals.json from SB6 Unity's Stage_World3Hall
(features/world_map.py ZONE3 = the World 3 Hall, features/world3.py).

    python tools/unity_hall3.py [UNITY_ASSETS]

zone3_hall.png: the scene's Ground and Indestructibles tilemaps (17 x 13 cells, Unity x -9..7, y 5..-7) on the map's
256 x 224 screen: picture x - CROP_X, y + SHIFT_Y (SHIFT_Y keeps its 16 x 16 cells on the BG map's 8 x 8 tiles: map
line = screen line + 1). zone3_portals.png: World3HallPortal_0 (the beam, 22 x 64) of 3-1 .. 3-7 side by side, each in its portal's theme
(World3HallPortalPalette.shader: lerp(color, white, g) * r of the magenta-to-white source). zone3_portals.json: per stage
3-1 .. 3-7 the beam's top left corner on the screen (Unity's Portal_3-n position, its Visual 1.5625 above, the sprite
centred there) and its base (the portal's own point: Unity's cursor), as [x, y].
"""
import json
import os
import re
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets", "world_map")
BOX = (-9, -7, 7, 5)
CROP_X, SHIFT_Y = 8, 7
VISUAL_DY = 1.5625                 # World3HallPortal.prefab: Visual's local y
BEAM_X8, BEAM_Y8 = 5, 7            # the stage's beams' 8-pixel phase (3-1's, Unity x -6.5: picture x 37, y 63)


def portals(unity):
    text = open(os.path.join(unity, "Scenes", "Stage_World3Hall.unity"), encoding="utf-8").read()
    out = {}
    for b in text.split("--- !u!")[1:]:
        if not b.startswith("1001 "):
            continue
        nm = re.findall(r"propertyPath: m_Name\s*\n\s*value: Portal_3-(\d)", b)
        if not nm:
            continue
        xy = dict(re.findall(r"propertyPath: m_LocalPosition\.(x|y)\s*\n\s*value: (\S+)", b))
        col = dict(re.findall(r"propertyPath: m_Color\.([rgb])\s*\n\s*value: (\S+)", b))
        out[int(nm[0])] = (float(xy["x"]), float(xy["y"]), tuple(float(col.get(k, 1)) for k in "rgb"))
    return out


def screen(wx, wy):
    return 16 * (wx - BOX[0]) - CROP_X, 16 * (BOX[3] + 1 - wy) + SHIFT_Y


CHIP_DIR = os.path.join("Sprites", "StageAssets", "World 3", "World3Hall", "ChipParts")
CHIP_AT = (-0.5, -0.5)             # World3HallChipAssembly: its 7 ChipPart_n (42 x 42, centred on it, order -1: the floor)


def chip_at():
    """The chip parts' top left in the room picture."""
    return int(16 * (CHIP_AT[0] - BOX[0])) - 21, int(16 * (BOX[3] + 1 - CHIP_AT[1])) - 21


def chip_field(room, unity):
    """sb6_hall3_chip_field: the room with every chip part (sb1_stages: the Hall's one-shot animation = the chip's tiles in
    a block of their own; world3.hall_chip writes each part's state into them)."""
    pic = room.copy()
    for n in range(1, 8):
        pic.alpha_composite(Image.open(os.path.join(unity, CHIP_DIR, f"ChipPart_{n}.png")).convert("RGBA"), chip_at())
    return pic


def build(unity=ut.UNITY):
    maps = ut.tilemaps("Stage_World3Hall", unity)
    room = Image.new("RGBA", (16 * 17, 16 * 13), (0, 0, 0, 255))
    for name in ("Ground", "Indestructibles"):
        room.alpha_composite(ut.render(maps[name], BOX))
    # the Hall as a stage of its own (world3.HALL, sb1_stages "sb6_hall3"): the room = the 17 x 13 field, a floor cell as
    # its (never scattered) soft block
    sdir = os.path.join(ROOT, "assets", "stages")
    room.convert("RGB").save(os.path.join(sdir, "sb6_hall3_field.png"))
    room.crop((16 * 4, 16 * 10, 16 * 5, 16 * 11)).convert("RGB").save(os.path.join(sdir, "sb6_hall3_soft.png"))
    chip_field(room, unity).convert("RGB").save(os.path.join(sdir, "sb6_hall3_chip_field.png"))
    pic = Image.new("RGBA", (256, 224), (0, 0, 0, 255))
    pic.alpha_composite(room.crop((CROP_X, 0, CROP_X + 256, 208)), (0, SHIFT_Y))
    os.makedirs(OUT, exist_ok=True)
    pic.convert("RGB").save(os.path.join(OUT, "zone3_hall.png"))
    png = os.path.join(unity, "Sprites", "StageAssets", "World 3", "World3Hall", "World3HallPortal.png")
    beam = ut.sprite(png, "World3HallPortal_0")
    ps = sorted(portals(unity).items())
    strip = Image.new("RGBA", (beam.width * len(ps), beam.height))
    for k, (n, (wx, wy, col)) in enumerate(ps):
        b = beam.copy()
        px = b.load()
        for y in range(b.height):
            for x in range(b.width):
                r, g, bl, a = px[x, y]
                if a:
                    t = [int(round(255 * ((c + (1 - c) * g / 255) * r / 255))) for c in col]
                    px[x, y] = (t[0], t[1], t[2], a)
        strip.paste(b, (beam.width * k, 0))
    strip.save(os.path.join(OUT, "zone3_portals.png"))
    # the stage's portals (world3.hall_beams): every beam alone on a clear room (BG1 over the field), the Unity centre
    # of tile x at picture x 16 (x + 9) + 8, y at 16 (5 - y) + 8 (SB5 cell = picture cell - 1 column: sb1_stages._pic)
    beams = Image.new("RGBA", room.size, (0, 0, 0, 0))
    shades = sorted({p[:3] for p in beam.getdata() if p[3]}, key=lambda c: sum(c))
    for k, (n, (wx, wy, col)) in enumerate(ps):
        if n == 7:                 # (3-7 is fought in the Hall itself, its beam over 3-3's / 3-4's cells: later)
            continue
        b = strip.crop((beam.width * k, 0, beam.width * k + beam.width, beam.height))
        x0 = int(round(16 * (wx + 9) + 8 - beam.width / 2))
        y0 = int(round(16 * (5 - wy - VISUAL_DY) + 8 - beam.height / 2))
        x0 += (BEAM_X8 - x0 + 4) % 8 - 4       # (every beam on the same 8-pixel phase: their tiles shared, at most 4 px off)
        y0 += (BEAM_Y8 - y0 + 4) % 8 - 4
        one = Image.new("RGBA", room.size, (0, 0, 0, 0))
        one.alpha_composite(b, (max(x0, 0), max(y0, 0)), (max(-x0, 0), max(-y0, 0)))
        one.save(os.path.join(sdir, f"sb6_hall3_beam{n}.png"))
        # its source shade per pixel (1.. by the untinted sprite's colors, 0 clear): every beam's tiles the same indices
        idx = Image.new("L", room.size, 0)
        src = beam.crop((max(-x0, 0), max(-y0, 0), beam.width, beam.height))
        sp, ip = src.load(), idx.load()
        for y in range(src.height):
            for x in range(src.width):
                if sp[x, y][3]:
                    ip[max(x0, 0) + x, max(y0, 0) + y] = 1 + shades.index(sp[x, y][:3])
        idx.save(os.path.join(sdir, f"sb6_hall3_beam{n}_idx.png"))
    out = {}
    for n, (wx, wy, col) in ps:
        cx, cy = screen(wx, wy + VISUAL_DY)
        bx, by = screen(wx, wy)
        out[f"3-{n}"] = dict(beam=[int(round(cx - beam.width / 2)), int(round(cy - beam.height / 2))],
                            base=[int(round(bx)), int(round(by))])
    json.dump(out, open(os.path.join(OUT, "zone3_portals.json"), "w"), indent=1)
    print("assets/world_map/zone3_hall.png, zone3_portals.png, zone3_portals.json:", out)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ut.UNITY)
