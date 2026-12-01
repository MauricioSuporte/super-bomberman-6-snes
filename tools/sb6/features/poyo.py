"""SB6 Unity's PoyoTank / PoyoMole mounts and shot (asm/poyo.asm), used by 2-3's enemies (features/sb1_enemies.py kinds
"poyotank" / "poyomole", routine sb6_poyo in asm/sb1_enemies.asm).

The mounts are SB5's unused mount characters 7 (Mole) and 8 (Tank): tiles `assets/louies/sb6_mounts.png` (Unity's
Mounts/Tank, Mounts/Mole: tank right x2, left x2, up x2, down x2, mole 2 1 0) in two sheets (colors 8-15 and, for the low
half of the Louie palette, 1-7), their 8 colors at `pal` (palette id MPAL of asm/louies.asm), object type 7 with
mappings / animations in the SB1 enemies' tables. Rules: asm/poyo.asm.
"""
import os
import struct

import numpy as np
from PIL import Image

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import poyo_sfx

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
ASM = os.path.join(ROOT, "asm", "poyo.asm")
PNG = os.path.join(ROOT, "assets", "louies", "sb6_mounts.png")
MOLE, TANK = 7, 8
RIDE = None                     # the riders' animation bases per mount (code())
MPAL = 0xF0                     # palette id of both in asm/louies.asm (its colors are not in set 0)
STATE = 0x7FE700                # docs/FREE_SPACE.md; the first 20 bytes: a bomb slot is a tank shot
LASTC = STATE + 0x5C
SPRING_LIST = 0xC23B7D          # 2-3's springs (world2._stage23)
OUTLINE = 0x1466                # every Louie palette's first color
# the pictures' colors; the sheet's gray (136) is drawn with the light one
COLORS = [(0, 0, 0), (16, 64, 8), (40, 88, 0), (64, 128, 24), (104, 168, 88), (160, 232, 144), (208, 208, 208),
          (248, 248, 248)]
CELL = (32, 32, 8, 16)
# cells of each 32-tile strip: tank right, down, left, up; mole; its drill, sinking, dust (an empty cell last)
STRIPS = [[0, 1], [6, 7], [2, 3], [4, 5], [8, 9, 10], list(range(11, 17)), list(range(17, 23)), list(range(23, 30))]
DRILL_T, DIG_T = 2, 5           # frames per picture (Unity: 10 ms, 62-71 ms)
TANK_T, MOLE_T = 5, 9           # frames per picture
ANIMS = 9                       # per mount: right, down, left, up, burnt, then the red walks / the drill, sinking, dust, rising
DIG_SINK = 120                  # asm/poyo.asm !DIG_SINK
MOLE_PNG = os.path.join(ROOT, "assets", "louies", "sb6_mole_dig.png")      # SB6 Unity's Mounts/Mole/Mole.png, rows 3-5
# a Tank cooling down: its 8 colors in palette 0 (the fire's reds), as the sheet's are 8-15
RED = {8: 14, 9: 14, 10: 8, 11: 7, 12: 6, 13: 13, 14: 13, 15: 15}


def _word(r, g, b):
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


def colors(rb):
    """The palette entry asm/louies.asm load_half reads ([dest, count, 8 colors])."""
    data = struct.pack("<HH", 0x110, 8) + struct.pack("<H", OUTLINE)
    data += b"".join(struct.pack("<H", _word(*c)) for c in COLORS[1:])
    return rb.alloc("bulk", data, "mounts: Tank / Mole colors (asm/louies.asm load_half)")


def build(sheets):
    """Sheets, mappings and scripts of the mounts (mapping ids in the scripts count from 0)."""
    from . import bombs
    from .louies import _low_half
    from .sb1_enemies import _bgr, _kind_big
    img = np.asarray(Image.open(PNG).convert("RGBA"))
    cells = [img[:, 32 * i:32 * i + 32] for i in range(img.shape[1] // 32)]
    img = np.asarray(Image.open(MOLE_PNG).convert("RGBA"))
    cells += [img[32 * y:32 * y + 32, 32 * x:32 * x + 32] for y in range(3) for x in range(6)] + [np.zeros((32, 32, 4), np.uint8)]
    lut = {_word(*c): 8 + i for i, c in enumerate(COLORS)}
    lut[_word(136, 136, 136)] = 14
    if {_bgr(p) for c in cells for p in c.reshape(-1, 4) if p[3]} - set(lut):
        raise BuildError("poyo: a mount color is not in COLORS")
    data, maps, first = bytearray(), [], []
    for s, strip in enumerate(STRIPS):
        k = dict(cell=CELL, anims=[[(i, 1) for i in range(len(strip))]])
        tiles, ms = _kind_big("mount", k, [cells[c] for c in strip], lut, 0, budget=32)
        if len(tiles) > 32:
            raise BuildError(f"poyo: mount strip {s} has {len(tiles)} tiles (32 at most)")
        grid = [bytes(32)] * 32
        for n, t in enumerate(tiles):
            grid[n % 2 * 16 + n // 2] = t
        data += b"".join(grid)
        first.append(len(maps))
        for m in ms:
            pieces = [list(struct.unpack_from("<hhHB", m, 1 + 7 * i)) for i in range(m[0])]
            for p in pieces:
                p[2] += 32 * s
            maps.append(bytes([len(pieces)]) + b"".join(struct.pack("<hhHB", *p) for p in pieces))
    sheet = sheets.add(bytes(data), "mounts: Tank, Mole (SB6 Unity)")
    low = sheets.add(_low_half(bytes(data)), "mounts: Tank, Mole in colors 1-7")
    if low != sheet + 1:
        raise BuildError("poyo: the two mount sheets are not side by side")
    red = bytearray(data[:4 * 32 * 32])
    for t in range(0, len(red), 32):
        b = np.unpackbits(np.frombuffer(bytes(red[t:t + 32]), np.uint8)).reshape(2, 8, 2, 8)     # planes 0 1 / 2 3
        px = b[0, :, 0] + 2 * b[0, :, 1] + 4 * b[1, :, 0] + 8 * b[1, :, 1]
        red[t:t + 32] = encode_4bpp(np.vectorize(lambda v: RED.get(v, 0))(px))
    red = sheets.add(bytes(red), "mounts: the red Tank (palette 0)")
    tank = [[(first[s], TANK_T), (first[s] + 1, TANK_T)] for s in range(4)]
    tank += [[(first[1], 60)]] + tank
    f = first[4]
    mole = [[(f, MOLE_T), (f + 1, MOLE_T), (f + 2, MOLE_T), (f + 1, MOLE_T)]] * 4 + [[(f, 60)]]
    d, s, u = first[5:8]
    mole += [[(d + i, DRILL_T) for i in range(6)], [(s + i, DIG_T) for i in range(5)] + [(s + 5, 60)],
             [(u + i, DIG_T) for i in range(6)] + [(u + 6, 120)], [(s + i, DIG_T) for i in range(5, 0, -1)] + [(s, 60)]]
    print(f"mounts: Tank and Mole in sheets ${sheet:02X} / ${low:02X} ({len(data)} bytes each), "
          f"{[m[0] for m in maps]} pieces")
    shot = [[(len(maps), 60)]]
    maps.append(bombs.shot_mapping())
    return dict(sheet=sheet, maps=maps, scripts=mole + tank + shot, red=red,
                rows={MOLE: [(sheet, r) for r in [8] * 5 + [10, 12, 14, 12]],
                      TANK: [(sheet, r) for r in (0, 2, 4, 6, 2)] + [(red, r) for r in (0, 2, 4, 6)]})


def code(rb, b, louie, gs_poyo):
    """asm/poyo.asm and its hooks, before the enemies' routine that calls it."""
    c4, c5 = rb.regions["c4"], rb.regions["c5"]
    egg = rb.d[off(0xC45141)]
    defs = {"C4": f"${c4.cursor:06X}", "C5": f"${c5.cursor:06X}", "MPAL": f"${MPAL:02X}", "EGGPAL": f"${egg:02X}",
            "MOUNTOK": f"${louie['louie_mount_ok']:06X}", "SHOTFIRE": f"${c5.cursor:06X}", "PADS": "$C00000",
            "GSPOYO": f"${gs_poyo:06X}", "SFX_SHOT": f"${poyo_sfx.SHOT:02X}", "SFX_DRILL": f"${poyo_sfx.DRILL:02X}",
            "SFX_HURT": f"${poyo_sfx.HURT:02X}", "STAGE": f"${poyo_sfx.STAGE:02X}", "SPRINGS": f"${SPRING_LIST:06X}"}
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    if syms["po_shot"] != c5.cursor:
        raise BuildError("poyo: po_shot is not first in its section")
    secs = [("c4", c4.cursor, syms["end_c4"]), ("c5", c5.cursor, syms["end_c5"])]
    out = bytearray(rb.d)
    for o, d in runs:
        if not any(off(s) <= o and o + len(d) <= off(e) for _, s, e in secs):
            raise BuildError(f"poyo.asm wrote outside its sections at file offset {o:06X}")
        out[o:o + len(d)] = d
    for reg, s, e in secs:
        if rb.alloc(reg, bytes(out[off(s):off(e)]), f"Poyo mounts (asm/poyo.asm, {reg})") != s:
            raise BuildError("poyo: code moved")

    def jsr(n):
        return bytes([0x20, syms[n] & 0xFF, syms[n] >> 8 & 0xFF])

    def jsl(n):
        return bytes([0x22, syms[n] & 0xFF, syms[n] >> 8 & 0xFF, syms[n] >> 16])
    rb.patch(0xC45481, bytes.fromhex("18 7D 92 16"), jsr("po_base") + b"\xEA", "poyo: animations of the Tank / Mole mounts")
    rb.patch(0xC454C0, bytes.fromhex("BD 32 16 C9 02 D0 08"), jsr("po_front") + bytes.fromhex("D0 0A EA EA"),
             "poyo: the Tank / Mole mounts in front of their riders")
    rb.patch(0xC450B8, bytes.fromhex("BD C2 16 C9 09 D0 F3"), jsr("po_isegg") + bytes.fromhex("D0 F5 EA EA"),
             "poyo: a mount left on the map is taken / burnt like an egg")
    rb.patch(0xC44FDA, bytes.fromhex("A9 05 20 68 54 A9 01 99 00 08"), jsr("po_burn") + b"\xEA" * 7,
             "poyo: a Tank / a Mole lost turns into the enemies' death puff")
    rb.patch(0xC450CE, bytes.fromhex("8A 20 AB 4F"), jsr("po_taken") + b"\xEA", "poyo: which mount was taken")
    rb.patch(0xC45140, bytes([0xA9, egg, 0x20, 0xEB, 0x53]), jsr("po_moved") + b"\xEA\xEA",
             "poyo: colors of a mount moved to another actor")
    rb.patch(0xC45160, bytes.fromhex("A9 02 EB A9 28 18 65 9F 22 ED 0C C0"), jsl("po_cry") + b"\xEA" * 8,
             "poyo: no cry of the Tank / Mole")
    rb.patch(0xC54122, bytes.fromhex("A9 02 EB A9 1F 22 ED 0C C0"), jsl("po_item") + b"\xEA" * 5,
             "poyo: no item sound for a mount left on the map")
    rb.patch(0xC451B3, bytes.fromhex("A9 02 EB A9 22 22 ED 0C C0"), jsl("po_hurt") + b"\xEA" * 5,
             "poyo: the sound of a Tank / Mole lost")
    rb.patch(0xC4436A, bytes.fromhex("20 5E 3A"), jsr("po_idle"), "poyo: idle riders of a Tank / Mole keep their facing")
    for n, name in ((MOLE, "po_mole"), (TANK, "po_tank")):
        rb.patch(0xC4551B + 2 * n, bytes.fromhex("2F 55"), bytes([syms[name] & 0xFF, syms[name] >> 8 & 0xFF]),
                 f"poyo: Y on mount {n}")
        # ([sheet, row] per animation: read with bank $80)
        data = b"".join(bytes(r) for r in b["rows"][n])
        at = rb.alloc("c0_hi", data, f"poyo: mount {n} [sheet, row] per animation")
        t = 0x80C415 + 2 * n
        rb.patch(t, bytes(rb.d[off(t):off(t) + 2]), bytes([at & 0xFF, at >> 8 & 0xFF]), f"poyo: mount {n} tiles table")
    # the riders' animation bases by mount, 7 entries each in SB5 (walk $80:BB58, idle $80:BB5F)
    ride = bytes(rb.d[off(0x80BB58):off(0x80BB58) + 7]) + bytes([0x22, 0x22])
    idle = bytes(rb.d[off(0x80BB5F):off(0x80BB5F) + 7]) + bytes([0x22, 0x22])
    global RIDE
    RIDE = at = rb.alloc("bulk", ride + idle, "poyo: riders' animations per mount (9 mounts)")
    for a, old, t in ((0xC44351, "BF 58 BB 80", at), (0xC44365, "BF 5F BB 80", at + 9)):
        rb.patch(a, bytes.fromhex(old), bytes([0xBF, t & 0xFF, t >> 8 & 0xFF, t >> 16]),
                 "poyo: riders' animations, table with the new mounts")
    return syms


def anims(rb, first, syms):
    """The mounts' tables ($80:C3ED first animation, flags, type, palette id). first: the Mole's, the Tank's follow."""
    at = syms["po_shotanim"] + 1                         # the shot's animation
    rb.patch(at, b"\x00", bytes([first + 2 * ANIMS]), "poyo: the shot's animation")
    for n in (MOLE, TANK):
        for t, v in ((0x80C3ED, first + (n - MOLE) * ANIMS), (0x80C3F7, 0xA7), (0x80C401, 0x07), (0x80C40B, MPAL)):
            if rb.d[off(t + n)] != v:
                rb.patch(t + n, bytes([rb.d[off(t + n)]]), bytes([v]), f"poyo: mount {n} table")


def hook(rb, syms):
    """The per-frame routine, around everybody else's hook of the pad reader."""
    b = bytes(rb.d[off(0xC00B54):off(0xC00B54) + 4])
    t = syms["po_tick"]
    if b[0] != 0x22:
        raise BuildError("poyo: no JSL at $C0:0B54")
    rb.patch(t, bytes.fromhex("22 00 00 C0"), b, "poyo: po_tick runs the old pad hook first")
    rb.patch(0xC00B54, b, bytes([0x22, t & 0xFF, t >> 8 & 0xFF, t >> 16]), "poyo: po_tick")
