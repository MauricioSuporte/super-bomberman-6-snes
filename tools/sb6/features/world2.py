"""World 2: its seven stages (CHAIN, wired by features/world1.py chain like World 1's) and what 2-1 adds.

2-1 ($1C, SB5's 2-1):
* two magnets (MAGNETS): hard blocks (metatiles MAGNET_ID + way of theme 7, SB6 Unity's sprites: assets/world2/magnet.png) that pull the bombs at
  rest in front of them (asm/magnet.asm sm_pull): each faces a way and turns a quarter clockwise when a flame reaches it
  (asm/world2.asm); a pulled bomb rolls until it is stopped.
* SB5's 1-3 bomb enemy (type 02: that slot is SB1's spring now, so its record, tiles and colors go in type $0B's, SB5's
  furnace enemy, played nowhere): it walks, becomes a bomb, explodes and comes back; immune meanwhile (w2_safe). Its
  tiles are drawn with the statues' OBJ palette (set 8 palette 9, 9 of 16 colors used by SB5), so the stage needs 2
  enemy OBJ palettes with 4 players and Louies.
* its exit: no portal is drawn; once the enemies are dead SB6 Unity's gate (Door2-1, the 3 x 2 cells at the top middle)
  opens as its EndStageGate does (asm/world2.asm w2_gate, sound: voice_sfx.GATE) and the portal object, undrawn
  (portal.py GATE_*), waits in its opening.
2-2 to 2-7 are SB5 zone 2 stages until the owner picks theirs. Music: 2-1 = features/sb1_music.py "w21m", the others SB5's.
"""
import os
import struct

import numpy as np

from .. import asar, lz
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "assets", "world2")
ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "asm", "world2.asm")
NEXT_WORLD = 0x2B                  # World 3's first stage (SB5's)
CHAIN = [                          # (stage id, number, next stage): SB5's 2-1 2-2 2-3 (castle) 2-9 2-10 2-11 (toys) 2-12
    (0x1C, 1, 0x1D), (0x1D, 2, 0x1E), (0x1E, 3, 0x24), (0x24, 4, 0x25), (0x25, 5, 0x26), (0x26, 6, 0x27),
    (0x27, 7, NEXT_WORLD),        # (the furnace stages $20-$23 have no safe start for P3 / P4)
]
STATUE, ROBOT, BOMB, TOY, TOY2 = 0x09, 0x0A, 0x0B, 0x0D, 0x0E
# stages whose enemies are placed here: (x, y, type); 6 or more walking cells away from the four corners
# (tools/coop4_check.py). Stages not listed keep SB5's.
ENEMIES = {
    0x1C: [(7, 3, ROBOT), (9, 5, ROBOT), (5, 8, STATUE), (7, 8, STATUE), (3, 5, BOMB)],
    0x1D: [(3, 6, ROBOT), (5, 6, ROBOT), (9, 7, STATUE), (9, 3, STATUE), (11, 6, ROBOT)],
    0x1E: [(7, 2, STATUE), (5, 8, STATUE), (7, 8, ROBOT), (9, 8, STATUE), (9, 6, ROBOT)],
    0x24: [(5, 5, TOY2), (3, 7, TOY), (9, 7, TOY), (11, 7, TOY2)],
    0x25: [(3, 7, TOY), (5, 9, TOY2), (7, 7, TOY2), (9, 9, TOY2), (11, 7, TOY)],
}
# world map markers 2-1..2-7 (centre of each on the screen, like world1.MARKERS): up the ships
MARKERS = [(131, 176), (131, 148), (82, 122), (180, 122), (131, 118), (131, 88), (131, 56)]

MAGNET_STAGE = 0x1C
MAGNETS = [(5, 5, 0), (9, 7, 3)]   # (x, y, way faced at the start: 0 right 1 down 2 left 3 up); odd cells
SMDIR = 0x7FFBB8                   # a way per magnet, then a byte per magnet (frames until a flame turns it again)
THEME, ARC = 7, 7
THEME_IDS, MAGNET_ID = 28, 28      # theme 7 has ids 0-27; a magnet = MAGNET_ID + way
FLOOR_ID = 16
MAGNET_PAL = 5                     # BG palette (CGRAM $50): it has the sheet's ten colors
MAGNET_PNG = "magnet.png"          # assets/world2 (SB6 Unity's 2-1 tiles 155, 156, 157, 154): right, down, left, up
MAGNET_COLORS = {(0, 0, 0): 1, (72, 24, 8): 2, (192, 32, 24): 4, (240, 88, 64): 5, (248, 144, 120): 6, (40, 40, 40): 11,
                 (120, 120, 120): 12, (200, 200, 200): 13, (96, 128, 64): 14, (248, 248, 248): 15}
DOOR_PNG = "door.png"              # assets/world2 (SB6 Unity's Door2-1): 48 x 32 closed / half open / open
DOOR_PAL = 6                       # BG palette (CGRAM $60): the walls', it has the door's colors (two nearly)
DOOR_COLORS = {(0, 0, 0): 1, (64, 32, 16): 2, (96, 80, 72): 3, (152, 128, 112): 4, (200, 184, 160): 5, (232, 208, 176): 6,
               (248, 248, 224): 7, (64, 96, 56): 11, (80, 128, 64): 12, (64, 128, 72): 12, (96, 128, 64): 12,
               (104, 136, 48): 13, (56, 24, 24): 14}
GATE = (7, 1)                      # the opening's cell (bottom middle of the 3 x 2 cells (6, 0)-(8, 1))
GATE_WAIT, GATE_MID = 60, 11       # frames: Unity's EndStageGate openDelay 1 s, midStepDelay 0.18 s
GATE_TIME = 0x7FFBBC
GATE_IDS = []                      # (filled by _stage: the half open frame's metatiles, then the open one's)
ENEMY_ARC, ENEMY_PAL, STATUE_PAL = 0x0D, 0x0B, 0x09
RECORDS = 0xC3005C
BOMB_REC = bytes.fromhex("0402380705010600005a4bc386070103")    # SB5's type 02
ORANGE_REC = bytes.fromhex("0d0b38080b000800005a4bc318080202")  # SB5's type $0B
TOY_STAGES, TOY_KICK_PAL = (0x24, 0x25, 0x26), 0x2B
OLD_DATA = [  # (region, start, size, crc32, purpose); an LZ's first byte stays (the decompressor of the data before
              # it reads it). Named only by their tables (and the freed stock OBJ sheet table)
    ("free_cb_bombenemy", 0xCB300E, 1106, 0x533C096F, "freed SB5 bomb enemy tiles (set 8 archive $0D)"),
    ("free_cd_stage7", 0xCD3C81, 2172, 0x58E96E52, "freed SB5 castle stage tiles (set 4 archive 7)"),
    ("free_d0_map10", 0xD0A803, 96, 0x7EC17A86, "freed SB5 stage map $10"),
    ("free_d0_theme7", 0xD00416, 224, 0x0F759973, "freed SB5 theme 7 metatiles"),
    ("free_d0_coll7", 0xD080CE, 28, 0xC50037C9, "freed SB5 theme 7 collision"),
    ("free_81_pal9", 0xC18A10, 22, 0xF91D5426, "freed SB5 set 8 palette 9, bank $81"),
]
STAGE_DATA = ("free_cd_stage7", "free_d0_map10", "free_d0_theme7", "free_d0_coll7")


def _w(rb, a):
    return rb.d[off(a)] | rb.d[off(a) + 1] << 8


def _lz(rb, src, size):
    return lz.decompress(bytes(rb.d[off(src):off(src) + 0x2000]), size)[0]


def _free(rb, names):
    for name, s, n, crc, what in OLD_DATA:
        if name in names:
            rb.free_old(name, s, n, crc, what)


def magnet_pixels(way):
    """The magnet facing `way`, 16 x 16 palette entries (14 = the floor's green)."""
    from PIL import Image
    im = Image.open(os.path.join(ASSETS, MAGNET_PNG)).convert("RGB")
    if im.size != (64, 16):
        raise BuildError("assets/world2/magnet.png must be 64 x 16")
    px = np.array(im)[:, 16 * way:16 * way + 16]
    try:
        return np.array([[MAGNET_COLORS[tuple(int(c) for c in p)] for p in row] for row in px], np.uint8)
    except KeyError as e:
        raise BuildError(f"magnet.png: color {e} is not in 2-1's palette {MAGNET_PAL}")


def door_frames():
    """Closed, half open, open: 32 x 48 palette entries each."""
    from PIL import Image
    im = Image.open(os.path.join(ASSETS, DOOR_PNG)).convert("RGBA")
    if im.size != (48, 96):
        raise BuildError("assets/world2/door.png must be 48 x 96")
    try:
        px = np.array([[DOOR_COLORS[tuple(int(c) for c in p[:3])] for p in row] for row in np.array(im)], np.uint8)
    except KeyError as e:
        raise BuildError(f"door.png: color {e} is not in 2-1's palette {DOOR_PAL}")
    return [px[32 * k:32 * k + 32] for k in range(3)]


def _door(tiles):
    """-> (tiles + the door's, its metatiles' words, ids of the three frames' six cells): 8 x 8 tiles stored once,
    flips included, and metatiles too."""
    tiles = bytearray(tiles)
    have = {}

    def word(g):
        for hf, vf in ((0, 0), (1, 0), (0, 1), (1, 1)):
            f = g[::-1 if vf else 1, ::-1 if hf else 1]
            t = have.get(f.tobytes())
            if t is not None:
                return t | DOOR_PAL << 10 | hf << 14 | vf << 15
        have[g.tobytes()] = t = 0x100 + len(tiles) // 32
        tiles.extend(encode_4bpp(g))
        return t | DOOR_PAL << 10
    meta, ids = [], []
    for fr in door_frames():
        for cy in (0, 16):
            for cx in (0, 16, 32):
                w = tuple(word(fr[cy + y:cy + y + 8, cx + x:cx + x + 8].copy()) for y in (0, 8) for x in (0, 8))
                if w not in meta:
                    meta.append(w)
                ids.append(MAGNET_ID + 4 + meta.index(w))
    return bytes(tiles), [x for w in meta for x in w], ids


def _tile(t):
    return [[sum((t[y * 2 + (p & 1) + (p >> 1) * 16] >> (7 - x) & 1) << p for p in range(4)) for x in range(8)]
            for y in range(8)]


def _arc_patch(rb, e, data, regions, label):
    a = rb.alloc(regions, lz.compress(data), label)
    rb.patch(e + 2, bytes(rb.d[off(e + 2):off(e + 7)]), struct.pack("<H", len(data)) + a.to_bytes(3, "little"), label)
    return a


def gate_cells():
    return [16 * y + x for y in (GATE[1] - 1, GATE[1]) for x in (GATE[0] - 1, GATE[0], GATE[0] + 1)]


def _stage(rb):
    """2-1's magnets: archive 7 + 4 tiles, theme 7 + an id, map $10 with the magnets."""
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (ARC - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCD3C80:
        raise BuildError("world2: set 4 archive 7 is not SB5's")
    tiles = _lz(rb, 0xCD3C80, 0xCA0)
    first = 0x100 + len(tiles) // 32
    if len(tiles) // 32 != 0x65:
        raise BuildError("world2: set 4 archive 7 is not 101 tiles")
    newtiles = tiles
    for way in range(4):
        g = magnet_pixels(way)
        newtiles += b"".join(encode_4bpp(g[y:y + 8, x:x + 8]) for y in (0, 8) for x in (0, 8))
    mt, ct = _w(rb, 0xD00000 + 2 * (THEME - 1)), _w(rb, 0xD08000 + 2 * (THEME - 1))
    meta = bytes(rb.d[off(0xD00000 + mt):off(0xD00000 + mt) + 8 * THEME_IDS])
    meta += struct.pack("<16H", *(first + k | MAGNET_PAL << 10 for k in range(16)))
    newtiles, words, ids = _door(newtiles)
    meta += struct.pack(f"<{len(words)}H", *words)
    GATE_IDS[:] = ids[6:]
    coll = bytes(rb.d[off(0xD00000 + ct):off(0xD00000 + ct) + THEME_IDS]) + b"\x80" * (4 + len(words) // 4)
    src = int.from_bytes(rb.d[off(0xD0A2C4):off(0xD0A2C4) + 3], "little")
    if src != 0xD0A802:
        raise BuildError("world2: map $10 is not SB5's")
    grid = bytearray(_lz(rb, src, 208))
    for x, y, way in MAGNETS:
        if grid[16 * y + x] != FLOOR_ID:
            raise BuildError(f"world2: magnet cell ({x}, {y}) is not floor (id {grid[16 * y + x]})")
        grid[16 * y + x] = MAGNET_ID + way
    for k, c in enumerate(gate_cells()):
        grid[c] = ids[k]
    _free(rb, STAGE_DATA)
    regs = ["free_cd_stage7", "free_d4_options", "free_d0_map10", "bulk"]
    _arc_patch(rb, e, newtiles, regs, "2-1: castle tiles (set 4 archive 7) + the magnet")
    for at, data, what in ((0xD00000 + 2 * (THEME - 1), meta, "metatiles"),
                           (0xD08000 + 2 * (THEME - 1), coll, "collisions")):
        a = rb.alloc("d0", data, f"2-1: theme 7 {what} + the magnet")
        rb.patch(at, bytes(rb.d[off(at):off(at) + 2]), rb.le16(a & 0xFFFF), f"2-1: theme 7 {what}")
    a = rb.alloc(["free_d0_map10", "free_d4_options", "bulk"], lz.compress(bytes(grid)), "2-1: map $10 with the magnets")
    rb.patch(0xD0A2C4, b"\x02\xa8\xd0", rb.le24(a), "2-1: map $10")


def _enemy(rb):
    """SB5's 1-3 bomb enemy in the statues' palette (entries 9-15 get its colors, the others the nearest)."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    ps = 0x810000 + _w(rb, pt + 2 * (STATUE_PAL - 1))
    ns = _w(rb, ps + 2)
    cs = [_w(rb, ps + 4 + 2 * k) for k in range(ns)]
    cb = BASE["colors"]
    if ps & 0xFFFF != 0x8A10 or ns != 9:
        raise BuildError("world2: set 8 palette 9 is not SB5's")
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8) + 8 * (ENEMY_ARC - 1)
    if int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little") != 0xCB300D:
        raise BuildError("world2: set 8 archive $0D is not SB5's")
    data = BASE["tiles"]
    tiles = [_tile(data[32 * i:32 * i + 32]) for i in range(len(data) // 32)]
    use = {}
    for t in tiles:
        for row in t:
            for v in row:
                if v:
                    use[v] = use.get(v, 0) + 1

    def dist(a, b):
        return sum(((a >> s & 31) - (b >> s & 31)) ** 2 for s in (0, 5, 10))
    have = {k: cs[k] for k in range(1, 9)}
    for _ in range(7):                                   # each free entry: the color that gains most
        best = max(use, key=lambda v: use[v] * min(dist(cb[v], c) for c in have.values()))
        have[max(have) + 1] = cb[best]
    lut = {v: min(have, key=lambda k: dist(cb[v], have[k])) for v in use}
    err = sum(use[v] * dist(cb[v], have[lut[v]]) for v in use) / sum(use.values())
    out = b"".join(encode_4bpp(np.array([[lut.get(v, 0) for v in row] for row in t], np.uint8)) for t in tiles)
    entry = struct.pack("<HH", _w(rb, ps), 16) + struct.pack("<16H", cs[0], *(have[k] for k in range(1, 16)))
    _free(rb, ("free_cb_bombenemy", "free_81_pal9"))
    _arc_patch(rb, e, out, ["free_cb_bombenemy", "free_d4_options", "bulk"],
               "2-1's bomb enemy tiles (SB5's type 02; set 8 archive $0D), statues' palette")
    a = rb.alloc(["free_81", "bank81"], entry, "statues' and bomb enemy's OBJ palette (set 8 palette 9, 16 colors)")
    rb.patch(pt + 2 * (STATUE_PAL - 1), b"\x10\x8a", rb.le16(a & 0xFFFF), "set 8 palette 9: 16 colors")
    rec = RECORDS + 16 * (BOMB - 1)
    rb.patch(rec, ORANGE_REC, bytes([ENEMY_ARC, STATUE_PAL]) + BOMB_REC[2:], "2-1's bomb enemy: SB5's type 02 record in type $0B's slot")
    return err


def _toy_kick(rb):
    """The toy stages' ($24-$26) kicked soft block: SB5's palette (set 4 $2B, 32 colors) needs two free OBJ slots, which
    4 players and a Louie never leave (no kick at all); its piece only uses the second row: that row alone, 16 colors,
    and the animation that draws with the slot's own palette ($13, as the castle's)."""
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (TOY_KICK_PAL - 1)
    e = 0x810000 + _w(rb, pt)
    rec = bytes(rb.d[off(e):off(e) + 68])
    if rec[:4] != bytes([0, 0, 32, 0]):
        raise BuildError("world2: set 4 palette $2B is not SB5's 32 colors")
    rb.patch(e, rec, struct.pack("<HH", 0, 16) + rec[36:68], "toy stages' kicked soft block: 16 colors")
    for stage in TOY_STAGES:
        at = 0x80C21C + 3 * (stage - 0x0D)
        rb.patch(at, bytes([0x18, TOY_KICK_PAL, 0x2D]), bytes([0x13]), f"stage ${stage:02X}: kicked soft block's animation")


BASE = {}
SYMS = {}


def capture(rb):
    """SB5's type 02 (record, tiles, colors) before the SB1 enemies replace them (tools/build.py: first)."""
    if bytes(rb.d[off(RECORDS + 16):off(RECORDS + 32)]) != BOMB_REC:
        raise BuildError("world2: SB5's type 02 record is not the expected one")
    e = 0xE30000 + _w(rb, 0xC01C96 + 2 * 8) + 8 * (BOMB_REC[0] - 1)
    size, src = _w(rb, e + 2), int.from_bytes(rb.d[off(e) + 4:off(e) + 7], "little")
    if (size, src) != (0x400, 0xCB0461):
        raise BuildError("world2: set 8 archive 4 is not SB5's")
    BASE["tiles"] = _lz(rb, src, size)
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 8)
    p = 0x810000 + _w(rb, pt + 2 * (BOMB_REC[1] - 1))
    BASE["colors"] = [_w(rb, p + 4 + 2 * k) for k in range(16)]


def apply(rb):
    err = _enemy(rb)
    _toy_kick(rb)
    _stage(rb)
    reg = rb.regions["c5"]
    runs, syms = asar.assemble_into(rb.d, ASM, {
        "C5": f"${reg.cursor:06X}", "STAGE": f"${MAGNET_STAGE:02X}", "SMDIR": f"${SMDIR:06X}", "COUNT": str(len(MAGNETS)),
        "FIRST": str(MAGNET_ID), "CELLS": ",".join(f"${16 * y + x:02X}" for x, y, _ in MAGNETS),
        "WAYS": ",".join(str(w) for _, _, w in MAGNETS),
        "GATETIME": f"${GATE_TIME:06X}", "GATEWAIT": str(GATE_WAIT), "GATEMID": str(GATE_MID),
        "GATECELL": f"${16 * GATE[1] + GATE[0]:02X}", "GATECELLS": ",".join(f"${c:02X}" for c in gate_cells()),
        "GATEIDS": ",".join(str(i) for i in GATE_IDS)})
    start, end = reg.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world2.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("c5", bytes(out[off(start):off(end)]), "2-1's bomb enemy and magnets (asm/world2.asm)")
    rb.patch(0xC30F1E, bytes.fromhex("A9 00 9D 4A 16"), b"\x22" + rb.le24(syms["w2_safe"]) + b"\xEA",
             "bomb enemy: immune from its transformation's start (asm/world2.asm w2_safe)")
    rb.patch(0xC30FB8, bytes.fromhex("A9 FB 3D A2 15 9D A2 15"), b"\xEA" * 8,"bomb enemy: still immune while it comes back")
    rb.patch(0xC30FE0, bytes.fromhex("A9 02 9D DD 1E"), b"\x22" + rb.le24(syms["w2_back"]) + b"\xEA",
             "bomb enemy: back, vulnerable again (asm/world2.asm w2_back)")
    SYMS["start"], SYMS["gate"] = syms["w2_magnets_start"], syms["w2_gate_start"]
    return dict(err=err)


def stage_enemies(stage):
    """`A2 x y type` scripts of a World 2 stage whose enemies are placed here, else None."""
    if stage not in ENEMIES:
        return None
    return [bytes([0xA2, x, y, t, 0x00]) for x, y, t in ENEMIES[stage]]
