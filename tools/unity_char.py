#!/usr/bin/env python3
"""assets/bombers/char<n>_sb6.png, _pallete.png, _anims.txt, HUD heads and the picker's portrait of a playable character of SB6
Unity (Assets/Resources/Sprites/Bombers/<Name>), laid out like bomber_sb6.png:

    python tools/unity_char.py 9 12        (Grampa Bomber, Bonsaber Bomber)
    python tools/unity_char.py portraits   (only the character select's portraits, every character)

CELLS: Unity cell (row, column) of its 24 x 8 sheet, and the shift in pixels, of every pose of Bomberman's layout, found by
matching the sheets of the characters already ported with Unity's (the same cells for 8 of the 9). The poses without a Unity one
(SB5's vehicles) stay Bomberman's. CHARS: each character's own cells and sequences (PlayerBomberSkinController.cs: Afk,
TimeOver, EndStage frames). An animation holds 7 poses: Bonsaber's idle (12 in Unity) keeps 7 of them.
Running it again overwrites the pictures (not repainted by hand so far).
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb6 import bomber  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BDIR = os.path.join(ROOT, "assets", "bombers")
UNITY = os.path.join(os.path.expanduser("~"), "source", "repos", "Super-Bomberman-6-Unity", "Assets", "Resources", "Sprites")
CELL = 64
# animation -> [(row, column[, dx, dy]) of each pose]
CELLS = {
    0x01: [(1,2), (1,3), (1,4), (1,1), (1,0)], 0x02: [(0,2), (0,3), (0,4), (0,1), (0,0)],
    0x03: [(2,2), (2,3), (2,4), (2,1), (2,0)], 0x04: [(3,2), (3,3), (3,4), (3,1), (3,0)], 0x05: [(1,14,-6,-10)],
    0x06: [(0,14,0,-11)], 0x07: [(2,14,5,-10)], 0x08: [(3,14,0,-10)], 0x09: [(1,14,-4,-10)], 0x0A: [(0,14,0,-11)],
    0x0B: [(2,14,3,-10)], 0x0C: [(3,14,0,-10)], 0x0D: [(1,14,-9,-15)], 0x0E: [(0,14,0,-16)], 0x0F: [(2,14,8,-15)],
    0x10: [(3,14,0,-15)], 0x11: [(1,14,-8,-11)], 0x12: [(0,14,0,-12)], 0x13: [(2,14,7,-11)], 0x14: [(3,14,0,-9)],
    0x17: [(1,16)], 0x18: [(0,16)], 0x19: [(2,16)], 0x1A: [(3,16)], 0x21: [(4,15), (4,15), (4,15), (4,18), (4,19)],
    0x23: [(7,22,0,-12)], 0x24: [(6,22,0,-12)], 0x25: [(6,23,0,-12)], 0x26: [(7,23,0,-14)], 0x27: [(1,21), (1,22)],
    0x28: [(0,21), (0,22)], 0x29: [(2,21), (2,22)], 0x2A: [(3,21), (3,22)], 0x2B: [(1,8), (1,7)], 0x2C: [(0,7), (0,6)],
    0x2D: [(2,8), (2,7)], 0x2E: [(3,8), (3,7)], 0x2F: [(1,5), (1,9), (1,10)], 0x30: [(0,5), (0,8), (0,9)],
    0x31: [(2,5), (2,9), (2,10)], 0x32: [(3,5), (3,9), (3,10)], 0x33: [(1,5), (1,6), (1,7)], 0x34: [(0,5), (0,6), (0,7)],
    0x35: [(2,5), (2,6), (2,7)], 0x36: [(3,5), (3,6), (3,7)], 0x37: [(1,7)], 0x38: [(0,7)], 0x39: [(2,7)], 0x3A: [(3,7)],
    0x3F: [(0,14,0,-11)], 0x40: [(0,14,0,-16)], 0x41: [(0,14,0,-12)], 0x46: [(1,2)], 0x47: [(0,2)], 0x48: [(2,2)],
    0x49: [(3,2)], 0x4A: [(1,5)], 0x4B: [(0,5)], 0x4C: [(2,5)], 0x4D: [(3,5)], 
}
DEATH = [(5, 1), (5, 2, 0, -10), (5, 3, 0, -17), (5, 4, 0, -10), (5, 9), (5, 14), (5, 15)]
CHARS = {
    9: dict(name="GrampaBomber",
            cells={0x15: [(5, 16), (5, 17), (5, 18), (5, 19)], 0x16: DEATH, 0x1F: [(4, 0), (4, 1), (4, 2), (4, 3)],
                   0x20: [(4, 20), (4, 21), (4, 22), (5, 20), (5, 21), (5, 22)]},
            anims={0x15: ("8", "1*16 2 3 4*16 3 2", "parado: levanta a tigela de cha, bebe e baixa"),
                   0x1F: ("8", "1 2 3 4", "tempo esgotado"),
                   0x20: ("8", "1 2 3 4 5 [ 6", "vitoria: bengala, abre o leque e segura")}),
    12: dict(name="BonsaberBomber", recolor={(192, 192, 192): (248, 248, 248)},       # (17 pixels of a grey in the visor's white)
             cells={0x15: [(6, 0), (6, 1), (6, 2), (6, 4), (6, 5), (6, 6), (6, 9)], 0x16: DEATH,
                    0x1F: [(4, 0), (4, 1), (4, 2), (4, 3), (4, 4)], 0x20: [(4, 20), (4, 21), (4, 22), (5, 21), (5, 22)]},
             anims={0x15: ("8", "1*36 2*36 1*36 2*36 1*72 3*12 4*24 5*10 6*10 5*10 6*10 5*10 6*10 5*10 6*10 7*44 5*10 6*6 4*24 3*12 2*6",
                           "parado: pisca, baixa a viseira, a luz corre, levanta"),
                    0x1F: ("8", "1 2 3 4 5", "tempo esgotado"),
                    0x20: ("8", "1 2 3 4 5", "vitoria")}),
}


def make(n):
    c = CHARS[n]
    name, src = c["name"], os.path.join(UNITY, "Bombers", c["name"])
    a = np.asarray(Image.open(os.path.join(src, name + ".png")).convert("RGBA"))
    im = Image.open(os.path.join(BDIR, "bomber_sb6.png")).convert("RGBA")
    out = np.array(im)
    for an, poses in {**CELLS, **c["cells"]}.items():
        for col in range(bomber.COLS):
            x, y = bomber.cell_pos(an - 1, col)
            out[y:y + CELL, x:x + CELL] = 0
        for col, (r, k, *d) in enumerate(poses):
            dx, dy = d or (0, 0)
            px = a[r * CELL:(r + 1) * CELL, k * CELL:(k + 1) * CELL]
            ys, xs = np.nonzero(px[..., 3] >= 128)
            if not len(xs):
                raise SystemExit(f"{name}: Unity cell {(r, k)} is empty")
            if xs.min() + dx < 0 or xs.max() + dx >= CELL or ys.min() + dy < 0 or ys.max() + dy >= CELL:
                raise SystemExit(f"{name}: pose {an:02X}-{col + 1} leaves its cell")
            x, y = bomber.cell_pos(an - 1, col)
            out[y + ys + dy, x + xs + dx] = px[ys, xs]
    for a_, b_ in c.get("recolor", {}).items():         # colors that are not key colors of its palette picture
        out[(out[..., :3] == np.array(a_)).all(-1) & (out[..., 3] >= 128), :3] = b_
    im = Image.fromarray(out, "RGBA")
    title = f"SUPER BOMBERMAN 6 - personagem {n} ({name}) - folha de poses (layout do bomber_sb6.png)"
    from bomber_sheet import _titled
    path = os.path.join(BDIR, f"char{n}_sb6.png")
    im.save(path)
    _titled(path, title).save(path)
    Image.open(os.path.join(src, name + "Palette.png")).convert("RGB").save(os.path.join(BDIR, f"char{n}_pallete.png"))
    with open(os.path.join(BDIR, f"char{n}_anims.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"# Sequencias do char{n} ({name}) diferentes das do bomber_anims.txt (mesmo formato; tools/unity_char.py).\n"
                 "#   animacao : quadros por pose : sequencia\n\n")
        for an, (fr, seq, what) in c["anims"].items():
            fh.write(f"{an:02X} : {fr} : {seq:36s}# {what}\n")
    heads = os.path.join(ROOT, "assets", "hud", "portraits", name)
    os.makedirs(heads, exist_ok=True)
    skins = Image.open(os.path.join(src, name + "Palette.png")).width - 1
    for k in range(1, skins + 1):
        Image.open(os.path.join(UNITY, "Portraits", name, f"{name}{k}", f"{name}{k}_Portrait_0.png")).convert("RGBA").save(
            os.path.join(heads, f"{k}.png"))
    return c, skins


def portraits():
    """assets/picker/CharacterSelectPortrait.png: Unity's Sprites/CharacterSelect/<Name>.png (32 x 64: at rest, under the
    cursor, in key colors) of every character of the grid, and the palette pictures that color them."""
    from sb6.features.hud import PORTRAITS
    src = os.path.join(UNITY, "..", "..", "Sprites", "CharacterSelect")
    art = os.path.join(ROOT, "assets", "picker")
    out = Image.new("RGBA", (32 * len(PORTRAITS), 64))
    for i, name in enumerate(PORTRAITS):
        out.paste(Image.open(os.path.join(src, name + ".png")).convert("RGBA"), (32 * i, 0))
    out.save(os.path.join(art, "CharacterSelectPortrait.png"))
    for name, cols in (("SelectionPalette", 26), ("KamikazeSelectionPalette", 44), ("CossackSelectionPalette", 52)):
        im = Image.open(os.path.join(UNITY, "CharacterSelect", name + ".png")).convert("RGBA")
        if im.width != cols:
            raise SystemExit(f"{name}.png: {im.width} columns, not {cols}")
        im.save(os.path.join(art, f"SkinSelectPallete_{cols}.png"))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    portraits()
    for n in (int(v) for v in sys.argv[1:] if v != "portraits"):
        c, skins = make(n)
        print(f"char{n}: {c['name']}, {skins} colors")
