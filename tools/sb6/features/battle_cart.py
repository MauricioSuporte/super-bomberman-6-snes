"""Battle's REVENGE as SB6 Unity's (BattleRevengeCartController): who is out rides the same cart whatever their character, with only
their head showing. SB5 drew a vehicle of its own in each character's sheet (animations $42-$45, thrown $3B-$3E): now the head alone
($23-$26, the mine cart's) and, after the builder's sprites, Unity's cart (assets/battle/revenge, its Sprites/MadBomber) in the colors
of the bombs' palette (OBJ 0, always there). Its 28 tiles go in a free OBJ page when the first one comes. asm/battle_cart.asm."""
import os

import numpy as np
from PIL import Image

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "battle_cart.asm")
ASSETS = os.path.join(ROOT, "assets", "battle", "revenge")
# Unity's colors -> entries of OBJ palette 0 (features/bombs.py: blues 1-4, reds 7-8, gray 9, black 14, white 15)
COLORS = {(248, 248, 248): 15, (224, 224, 224): 15, (176, 176, 176): 4, (96, 96, 96): 9, (0, 0, 0): 14, (0, 0, 1): 14, (40, 16, 16): 14,
          (24, 48, 64): 1, (248, 56, 192): 7, (184, 0, 136): 8, (80, 200, 248): 3, (96, 232, 248): 4, (176, 240, 248): 4, (208, 248, 248): 15}
HEAD, OLD, OLD_THROW = 0x22, 0x41, 0x3A      # animation - way: the head, SB5's vehicle, its throw
# where the cart's picture goes from the head's object (x = its middle, y = its feet): down (top wall), up, left / right
AT = {"down": -14, "up": -10, "side": -12}


def picture(name):
    a = np.array(Image.open(os.path.join(ASSETS, f"MadBomber{name}.png")).convert("RGBA"))
    out = np.zeros(a.shape[:2], np.uint8)
    for y, x in np.argwhere(a[..., 3] > 127):
        c = tuple(int(v) for v in a[y, x, :3])
        if c not in COLORS:
            raise BuildError(f"revenge cart: color {c} of MadBomber{name}.png has no entry")
        out[y, x] = COLORS[c]
    return out


def tiles():
    """-> the page (16 x 2 tiles): right half of the front (16x16 at 0, 8x16 at 2, three 8x8 at 9-11) and of the back ($6, $8; 16 lines only),
    the side ($3, $5, $19-$1B), the three flames ($C, $D, $1C)."""
    front, back, side = picture("Front"), picture("Back"), picture("R")
    page = np.zeros((16, 128), np.uint8)

    def put(img, col, low):
        page[0:16, 8 * col:8 * col + 24] = img[:16]
        if low is not None:
            page[8 * low[0]:8 * low[0] + 8, 8 * low[1]:8 * low[1] + 24] = img[16:24]
    f = np.pad(front, ((0, 0), (0, 2)))[:24, 22:46].copy()
    f[:, 22:] = 0
    f[20:, 12:] = 0
    put(f, 0, (0, 9))
    b = back[4:20, 22:46].copy()
    b[:, 22:] = 0
    b[14:, 12:] = 0
    put(b, 6, None)
    s = side[2:26, 1:25].copy()
    put(s, 3, (1, 9))
    for k, (ty, tx) in enumerate(((0, 12), (0, 13), (1, 12))):
        page[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8] = front[20:28, 44 * k + 35:44 * k + 43]
    return b"".join(encode_4bpp(page[y:y + 8, x:x + 8]) for y in (0, 8) for x in range(0, 128, 8))


def pieces():
    """-> 4 lists (way 1-4: right, down, left, up) of (x, y, tile, flags: 1 = 16x16, 2 = turned left-right, 4 = a flame)."""
    def half(big, col, low, rows):
        p = [(0, 0, big, 1), (16, 0, col, 0), (16, 8, col + 16, 0)]
        if rows == 24:
            p += [(8 * i, 16, low + i, 0) for i in range(3)]
        return p

    def turned(p, width, x0):
        return [(x0 + width - x - (16 if f & 1 else 8), y, t, f | 2) for x, y, t, f in p]
    out = {}
    for name, big, col, low, rows, flame in (("down", 0, 2, 9, 24, 20), ("up", 6, 8, None, 16, 14)):
        p = half(big, col, low, rows)
        p = p + turned(p, 24, -23)
        p += [(13, flame, 0, 4), (-20, flame, 0, 4)]
        out[name] = [(x, y + AT[name], t, f) for x, y, t, f in p if not (name == "down" and y == 16 and t == low + 2)]
    s = half(3, 5, 0x19, 24)
    s = [(x - 12, y, t, f) for x, y, t, f in s] + [(-1, 24, 0, 4)]
    left = [(x, y + AT["side"], t, f) for x, y, t, f in s]
    right = [(-x - (16 if f & 1 else 8), y, t, f ^ 2) for x, y, t, f in left]
    return [right, out["down"], left, out["up"]]


def apply(rb, ar_syms):
    data = rb.alloc([r for r in rb.regions if r.startswith(("pad_", "free_"))], tiles(), "Battle revenge: Unity's cart (OBJ)")
    vec = ar_syms["ar_oam_vec"]
    stub = bytes(rb.d[off(vec):off(vec) + 4])
    if stub[0] != 0x5C:
        raise BuildError("battle cart: the arenas' sprite vector moved")
    region = max((r for r in rb.regions if r.startswith(("pad_", "free_"))), key=lambda r: rb.regions[r].free())
    start = rb.regions[region].cursor
    lists, heads = [], []
    for p in pieces():
        heads.append(len(lists))
        for x, y, t, f in p:
            lists += [x & 0xFF, y & 0xFF, t, f]
        lists += [0x80]
    dbs = lambda v: ",".join(str(x & 0xFF) for x in v)
    defs = dict(ORG=f"${start:06X}", TILES=f"${data:06X}", NEXT=f"${int.from_bytes(stub[1:], 'little'):06X}", HEAD=f"${HEAD:02X}",
                HEADS=dbs(heads), PIECES=dbs(lists))
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(start):off(s["end"])])
    for o, x in runs:
        if not (off(start) <= o and o + len(x) <= off(s["end"])):
            raise BuildError("battle_cart.asm wrote outside its section")
        code[o - off(start):o - off(start) + len(x)] = x
    if rb.alloc(region, bytes(code), "Battle revenge: its cart (asm/battle_cart.asm)") != start:
        raise BuildError("battle cart: code moved")
    rb.patch(vec, stub, b"\x5C" + s["bc_oam"].to_bytes(3, "little"), "arenas' sprites: the revenge carts first")
    for at, old in ((0xC424F8, OLD), (0xC42685, OLD), (0xC4279C, OLD), (0xC42733, OLD_THROW)):
        rb.patch(at, bytes([0xA9, old]), bytes([0xA9, HEAD]), "Battle revenge: only the head of who rides")
    return dict(code=len(code))
