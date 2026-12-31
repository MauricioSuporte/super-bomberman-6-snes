"""Battle Mode's score bar: SB6's heads (assets/hud/portraits, the Normal Game HUD's) instead of SB5's sheet of 18 faces
(set 3 archive $64), whose pixels name colors of SB5's bomber palettes: on SB6's own ones they came out pink and green.

Each head is drawn with its character's own colors, so every skin fits: a pixel takes the entry closest to the portrait's
color over all the skins. 2 OBJ tile pages (SB5's: 3)."""
import os
import zlib

import numpy as np

from .. import asar, lz
from ..rombuild import BuildError, off
from ..romlib import Rom
from . import hud

ASM = os.path.join(os.path.dirname(__file__), "..", "..", "..", "asm", "battle_heads.asm")
SHEET = 0x64


def _tile(px):
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            for p, o in enumerate((0, 1, 16, 17)):
                out[o + 2 * y] |= (int(px[y, x]) >> p & 1) << (7 - x)
    return bytes(out)


def sheet(palettes, chars):
    """(the pictures as 16 x 16 indexes, their count): `palettes` {character: [16 (r, g, b)] a skin}."""
    pics = []
    for (tpls, cols), c in zip(hud.portrait_heads(), chars):
        pals = [[r >> 3 | g >> 3 << 5 | b >> 3 << 10 for r, g, b in p] for p in palettes[c]]
        n = min(len(pals), len(cols))
        width = min(len(p) for p in pals[:n])
        best = [0]
        for k in range(1, len(cols[0])):
            best.append(min(range(1, width), key=lambda i: sum(hud._lab_err(cols[s][k], pals[s][i]) for s in range(n))))
        pics.append(np.vectorize(lambda v: best[v])(tpls[0]))
    return pics


def apply(rb, base_rom, palettes, chars, preview=None):
    pics = sheet(palettes, chars)
    rows = (len(pics) + 7) // 8
    # SB5's loader takes the tiles in columns of 8x16 (0, 16, 1, 17 of a 16x16 block)
    blob = b"".join(_tile(p[y:y + 8, x:x + 8]) for p in pics for x in (0, 8) for y in (0, 8))
    blob += bytes(rows * 1024 - len(blob))
    rom = Rom(base_rom)
    a = rom.archive(3, SHEET)
    e = a["entry"]
    src = rb.alloc("bulk", blob, "Battle score bar: SB6's heads", align=2)
    old = bytes(rom.d[off(e):off(e) + 8])
    rb.patch(e, old, bytes([0, 0]) + len(blob).to_bytes(2, "little") + src.to_bytes(3, "little") + bytes([0x80 | old[7]]),
             "Battle score bar: the heads' sheet (set 3 archive $64)")
    size = lz.decompress(bytes(base_rom[off(a["src"]):off(a["src"]) + 0x1000]), a["size"])[1]
    rb.free_old("free_d6_faces", a["src"], size, zlib.crc32(bytes(base_rom[off(a["src"]):off(a["src"]) + size])),
                "freed SB5 battle score faces (set 3 archive $64, LZ)")
    places = bytearray(16)
    for i, c in enumerate(chars):
        places[c] = (i & 7) * 2 + (i >> 3) * 32
    tmp = os.path.join(os.path.dirname(ASM), "..", "build", "battle_heads.bin").replace("\\", "/")
    open(tmp, "wb").write(places)
    region = rb.regions["bulk"]
    runs, syms = asar.assemble_into(rb.d, ASM, {"ORG": f"${region.cursor:06X}", "PLACES": os.path.abspath(tmp).replace("\\", "/")})
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError("battle_heads.asm wrote outside its section")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "Battle score bar: which head (asm/battle_heads.asm)")
    call = bytes([0x22]) + syms["head"].to_bytes(3, "little")
    rb.patch(0xC5129B, bytes.fromhex("BF 70 14 C2 FA 22 EC 11 C0"), call + b"\xFA" + b"\xEA" * 4, "Battle score bar: a seat's head")
    rb.patch(0xC214DC, bytes.fromhex("BF 70 14 C2 22 EC 11 C0"), call + b"\xEA" * 4, "a script's head (the same sheet)")
    rb.patch(0xC3049E, bytes.fromhex("AD 43 1D 8D 48 03"), bytes([0x22]) + syms["foepal"].to_bytes(3, "little") + b"\xEA\xEA",
             "Battle: the castle's foes keep off the seats' palettes")
    return dict(heads=len(pics), bytes=len(blob))
