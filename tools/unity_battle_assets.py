#!/usr/bin/env python3
"""Battle Mode's art and arenas from the SB6 Unity project (research tool; the build only reads what it writes).

    python tools/unity_battle_assets.py [UNITY_ASSETS]

Writes assets/battle/theme_<n>.png (one 16 x 16 cell each: ground, wall, block, second wall, floor under a wall, under the
second wall; magenta = none), burn_<n>.png (its block destroyed: 5 pictures of the theme's `breakEffect`, see-through where
the ground shows), assets/battle/frame_<n>.png (the border round the 13 x 11 field, 17 x 13 cells),
assets/battle/gimmicks.png + gimmicks.json (the stage creator's pieces, a cell each) and assets/battle/arenas.json (the 5
variants of each arena as written in BattleArenaLayout.cs / BuiltInArenas.cs, 11 rows of 13 symbols).
"""
import functools
import json
import os
import re
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_tilemap as ut  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "battle")
NONE = (255, 0, 255, 255)
REF = r"\{fileID: (-?\d+)(?:, guid: ([0-9a-f]+))?"


@functools.lru_cache(None)
def docs(path):
    """{fileID: body} of a Unity YAML asset."""
    text = open(path, encoding="utf-8").read().replace("\r", "")
    parts = re.split(r"(?:^|\n)--- !u!\d+ &(-?\d+)[^\n]*\n", text)
    return dict(zip(parts[1::2], parts[2::2]))


def tile_image(fid, guid):
    """The picture of a tile or a sprite reference (None: nothing there)."""
    path = ut.guid_paths().get(guid)
    if not path:
        return None
    if path.lower().endswith((".png", ".gif")):
        rects = ut.sprite_rects(path)
        return ut.sprite(path, rects[int(fid)][0]) if int(fid) in rects else None
    body = docs(path).get(str(fid), "")
    m = re.search(r"m_AnimatedSprites:\s*\n\s*- " + REF, body) or re.search(r"m_(?:Default)?Sprite: " + REF, body)
    return tile_image(m.group(1), m.group(2)) if m and m.group(2) else None


def cell(img):
    out = Image.new("RGBA", (16, 16), NONE)
    if img is not None:
        out.paste((0, 0, 0, 0), (0, 0, 16, 16))
        out.alpha_composite(img.crop((max(0, (img.width - 16) // 2), max(0, img.height - 16),
                                      max(0, (img.width - 16) // 2) + 16, max(0, img.height - 16) + 16)))
    return out


def field(body, key):
    m = re.search(rf"\n  {key}: " + REF, body)
    return tile_image(m.group(1), m.group(2)) if m and m.group(2) else None


def theme(name):
    path = os.path.join(ut.UNITY, "Resources", "StageEditor", "Themes", f"Theme {name}.asset")
    body = "".join(docs(path).values())
    out = Image.new("RGBA", (96, 16))
    for i, k in enumerate(("ground", "wall", "block", "otherWall", "wallFoot", "otherWallFoot")):
        out.paste(cell(field(body, k)), (16 * i, 0))
    out.save(os.path.join(OUT, f"theme_{name}.png"))
    burn(name, body)


BURN = 5                            # SB5's burning block has 5 pictures (28 frames in all); Unity's 5-9 in 30


def burn(name, body):
    m = re.search(r"\n  breakEffect: " + REF, body)
    path = ut.guid_paths().get(m.group(2)) if m and m.group(2) else None
    if not path:
        return                      # (the Power Zone has no soft blocks)
    text = open(path, encoding="utf-8").read().replace("\r", "")
    refs = re.findall(REF, re.search(r"\n  animationSprite:\s*\n((?:  - .*\n)+)", text).group(1))
    pics = [cell(tile_image(*r)) for r in refs if r[1]]
    pics = [p for i, p in enumerate(pics) if not i or p.tobytes() != pics[i - 1].tobytes()]
    n = len(pics)
    out = Image.new("RGBA", (16 * BURN, 16))
    for k in range(BURN):
        out.paste(pics[min(n - 1, (2 * k + 1) * n // (2 * BURN))], (16 * k, 0))
    print(f"theme {name}: {os.path.basename(path)}, {n} pictures")
    out.save(os.path.join(OUT, f"burn_{name}.png"))


def turned(img, turn):
    # CustomArena.Turn: 0-3 quarter turns clockwise, 4-7 mirrored sideways first
    if turn & 4:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return img.rotate(-90 * (turn & 3)) if turn & 3 else img


def frame(name, turn_of):
    path = os.path.join(ut.UNITY, "Resources", "StageEditor", "Frames", f"Frame {name}.asset")
    body = "".join(docs(path).values())
    out = Image.new("RGBA", (17 * 16, 13 * 16), (0, 0, 0, 0))
    parts = re.split(r"\n  - layer: ", body)[1:]
    for part in sorted(parts, key=lambda p: int(p.split("\n")[0])):
        m = re.search(r"turn: (\d+)", part)
        t = re.search(r"tile: " + REF, part)
        img = tile_image(t.group(1), t.group(2))
        if img is None:
            continue
        img = turn_of(img, int(m.group(1)))
        for c in re.finditer(r"\{x: (-?\d+), y: (-?\d+), z", part):
            x, y = int(c.group(1)) + 9, 5 - int(c.group(2))
            if 0 <= x < 17 and 0 <= y < 13:
                out.alpha_composite(img, (16 * x + 8 - img.width // 2, 16 * y + 8 - img.height // 2))
    out.save(os.path.join(OUT, f"frame_{name}.png"))


def gimmicks():
    path = os.path.join(ut.UNITY, "Resources", "StageEditor", "Gimmick Art.asset")
    body = "".join(docs(path).values())
    cells, key = [], None
    for line in body.split("\n"):
        m = re.match(r"  (\w+): ?(.*)$", line)
        if m:
            key, n = m.group(1), 0
            line = m.group(2)
        r = re.search(REF, line)
        if r and r.group(2) and key and not key.startswith("m_"):
            cells.append((f"{key}{n}", tile_image(r.group(1), r.group(2))))
            n += 1
    names = {}
    out = Image.new("RGBA", (16 * 32, 32 * ((len(cells) + 31) // 32)), (0, 0, 0, 0))
    for i, (k, img) in enumerate(cells):
        x, y = 16 * (i % 32), 32 * (i // 32)
        if img is not None:
            names[k] = [x, y + 32 - min(32, img.height), min(16, img.width), min(32, img.height)]
            out.alpha_composite(img.crop((0, max(0, img.height - 32), min(16, img.width), img.height)),
                                (x, y + 32 - min(32, img.height)))
    out.save(os.path.join(OUT, "gimmicks.png"))
    json.dump(names, open(os.path.join(OUT, "gimmicks.json"), "w", newline="\n"), indent=0)
    return names


def arenas():
    src = open(os.path.join(ut.UNITY, "Scripts", "BattleMode", "BattleArenaLayout.cs"), encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"readonly Zone (\w+) = new\((\d+)\)\s*\{(.*?)\n    \};", src, re.S):
        out[m.group(2)] = [re.findall(r'"([^"]{13})"', v) for v in re.split(r"new\[\]", m.group(3))[1:]]
    src = open(os.path.join(ut.UNITY, "Scripts", "StageEditor", "BuiltInArenas.cs"), encoding="utf-8").read()
    for name, n in (("ice", 22), ("electric", 23), ("castle", 24)):
        body = re.search(rf"string\[\]\[\] {name} =\s*\{{(.*?)\n    \}};", src, re.S).group(1)
        out[str(n)] = [re.findall(r'"([^"]{13})"', v) for v in re.split(r"new\[\]", body)[1:]]
    for k, v in out.items():
        assert len(v) == (4 if k == "2" else 5) and all(len(r) == 11 for r in v), (k, [len(r) for r in v])
    json.dump(out, open(os.path.join(OUT, "arenas.json"), "w", newline="\n"), indent=1)
    return {k: len(v) for k, v in out.items()}


def hatch(names):
    """Theme 15 has no wall in Unity (its pillars are grates, which let the fire through): its solid pillars = the grate shut."""
    x, y, w, h = names["grate0"]
    g = Image.open(os.path.join(OUT, "gimmicks.png")).convert("RGBA").crop((x, y, x + w, y + h))
    for a in range(3, 13):
        for b in range(3, 13):
            v = 176 if a + b < 14 else 136 if a + b < 20 else 104
            g.putpixel((a, b), (v, v, v + 8, 255))
    for q in ((4, 4), (11, 4), (4, 11), (11, 11)):
        g.putpixel(q, (56, 56, 64, 255))
    t = Image.open(os.path.join(OUT, "theme_15.png")).convert("RGBA")
    t.paste(g, (16, 0))
    t.save(os.path.join(OUT, "theme_15.png"))


def worm():
    """The pyramids' worm (Stage34BigWormHazard): its eyes under the sand, its head out."""
    im = Image.open(os.path.join(ut.UNITY, "Resources", "StageAssets", "Worm.png")).convert("RGBA")
    out = Image.new("RGBA", (32, 16), (0, 0, 0, 0))
    out.paste(im.crop((48, 68, 64, 84)), (0, 0))
    out.paste(im.crop((112 * 8 + 48, 74, 112 * 8 + 64, 90)), (16, 0))
    out.save(os.path.join(OUT, "worm.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(os.path.join(ut.UNITY, "Resources", "StageEditor", "Themes"))):
        if f.endswith(".asset"):
            theme(f[6:-6])
    for n in range(1, 25):
        frame(n, turned)
    names = gimmicks()
    hatch(names)
    worm()
    print(len(names), "gimmick pictures;", "arenas", arenas())


if __name__ == "__main__":
    main()
