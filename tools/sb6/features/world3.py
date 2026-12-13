"""World 3: the World 3 Hall (ZONE3 of the world map) and its stages, as SB6 Unity's World 3.

The Hall (SB6 Unity's Stage_World3Hall; its picture by tools/unity_hall3.py, drawn as ZONE3 by features/world_map.py):
its seven portals lead to 3-1 .. 3-7 and its chip to 3-8 (STAGES). Unity's rules (World3HallPortalSelectionController,
World3HallPortal.UnlockedBeforeClear, asm/world3.asm w3_locked): once World 3 is open (2-7 cleared), 3-1 .. 3-5 in any
order; 3-6 once all five are cleared; 3-7 once 3-6 is; 3-8 once 3-7 is. A stage not made yet (MADE) stays closed: no
portal drawn, no marker, nothing to play. Every World 3 stage ends back in the Hall (its exit: FF 1A F6 0D, 0F 03).
2-7's end opens World 3 and leads to the Hall (w3_enter). The map's R stops at ZONE3 (Worlds 4 and 5 are not in
this demo) and ZONE3 shows no R arrow.
"""
import os
import struct

from .. import asar
from ..rombuild import BuildError
from ..romlib import off

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "world3.asm")
ASSETS = os.path.join(ROOT, "assets", "world_map")
# 3-1 .. 3-8: SB5's own zone 3 ids ($2B = SB5's 3-1, a swamp too); 3-7 and 3-8 are fought in the Hall in Unity
STAGES = [0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32]
FIRST = STAGES[0]
MADE = {0x2B}                      # stages made so far: the others stay closed in the Hall
OPEN_BIT = 0x6A + 3                # 2-7's clear flag ($7E:2900 bit stage + 3): World 3 open
EXIT = bytes.fromhex("FF 1A F6 0D 0F 33 00")     # a World 3 stage's exit script: back to the Hall (the stage HALL)
CHAIN = [(0x2B, 1, 3)]             # (stage, number, next = 3: the map, i.e. the Hall: EXIT) wired by world1.chain
STAGE_OPS = {0x2B: [(6, "water animated"), (14, "its cores and Bubble Chip (asm/w3stage.asm)")]}
# world1.STAGE_OPS: type 04 roots FF 1A F6 n (14: w3s_start)
# SB5's swamp decorations in 3-1's scripts (its tile animation FF DB, waterfall objects FF D3, color math FF 26, its
# color cycles 2C 1 / 2C 2): out
# and its second field (SB5's stream on BG1: 0C 24 = map $24 in the type 02 script; type 01's 09 01 = the field whose
# cells are played is that one, $1B7C; 2E 30 with it), so the field is BG2's alone as on 2-5 / 2-6
DROP_OPS = {0x2B: {0x06: [bytes.fromhex("FF DB"), bytes.fromhex("FF D3")], 0x03: [bytes.fromhex("FF 26"), bytes.fromhex("2C")],
                   0x02: [(bytes.fromhex("0C 24"), bytes.fromhex("27 F9"))],     # (27 F9: its roof's tiles, sb1_stages ROOF_ARC)
                   0x01: [bytes.fromhex("09"), bytes.fromhex("2E")],
                   0x04: [bytes.fromhex("FF 7D")]}}     # (FF 7D 6 6: SB5's wooden cage at cell (6, 6), the pedestal's)
THEME = 0x2E                       # 3-1's theme past SB5's (asm/world2.asm w2_theme), its tables set by build.py
THEME_TABLES = []
HALL = 0x33                        # the World 3 Hall as a stage (SB5's 3-9): hall_record, asm/w3hall.asm
HALL_THEME = 0x2F
HALL_TABLES = []
PEDESTAL = [(c, r) for c in (6, 7, 8) for r in (4, 5, 6)]      # the Bubble Chip's pedestal: SB5 cells, walls
# 3-1's CoreMechanisms (tools/unity_stage31.py CORES): (cell, the cell above: its picture is 24 high) = SB5 cells; collision
# $30 (a soft block: SB5's flames stop there and burn it); asm/world3.asm draws the water there once it burns
CORES = [((3, 9), (3, 8)), ((11, 3), (11, 2))]
DOOR = (7, 5)                      # the exit: the pedestal's middle once opened (Unity's invisible EndStagePortal)
LADDER = [(7, 5), (7, 6)]          # floor once opened (the ladder down to the door)
ENEMIES = {}                       # stage: [(x, y, type)] (stages not listed keep SB5's)
ZONE = 2                           # $1036 of the Hall (ZONE3)
# Unity's 3-8 is the chip in the middle of the Hall (World3HallChipAssembly at (-0.5, -0.5)): its marker there
SYMS = {}


def code(rb):
    """asm/world3.asm; its hooks into SB5's map ops and the map script."""
    region = rb.regions["bulk"]
    defs = {"ORG": f"${region.cursor:06X}", "OPENBIT": f"${OPEN_BIT:02X}",
            "STAGES": ",".join(f"${s:02X}" for s in STAGES),
            "MADE": ",".join("1" if s in MADE else "0" for s in STAGES), "HALL": f"${HALL:02X}"}
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world3.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "World 3: the Hall's rules (asm/world3.asm)")

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    rb.patch(0xC20EF6, bytes.fromhex("8A 18 69 03"), jsl(syms["w3_mark"]),
             "world map marker op $18: no marker on a closed World 3 stage (asm/world3.asm w3_mark)")
    rb.patch(0xC20FD3, bytes.fromhex("A5 BB CD 49 10 F0 09 8D 49 10 A5 BC 22 A7 0D C5"),
             jsl(syms["w3_pick"]) + bytes([0xB0, 0x12, 0x80, 0x08]) + bytes([0xEA] * 8),
             "world map op $19: a closed World 3 stage under the cursor is none (asm/world3.asm w3_pick)")
    # the map's START test ($C7:12A8): SB5's `5D 38 10 86 0D 47 17` (1-1) and `5D 38 10 88 B2 4D 47 0F` (an id up to
    # the last one played) -> a call of a script doing w3_play (1-1 or an open World 3 stage) and, if not, SB5's second
    # test; 47 then goes to the accept, 45 on to SB5's cleared test
    test = rb.alloc("bulk", bytes.fromhex("FF 1A F6 0C 47 06 5D 38 10 88 B2 4D 00"),
                    "World 3: the map's START test (w3_play, then SB5's last-played test)")
    old = bytes.fromhex("5D 38 10 86 0D 47 17 5D 38 10 88 B2 4D 47 0F")
    new = bytes([0x24, test & 0xFF, test >> 8 & 0xFF, test >> 16, 0x47, 0x18, 0x45, 0x07]) + bytes(7)
    rb.patch(0xC712A8, old, new, "world map START: 1-1 or an open World 3 stage (w3_play), SB5's last-played test, "
                                 "then SB5's cleared test")
    rb.patch(0xC2079A, bytes.fromhex("6F 28 C4"), syms["w3_reset"].to_bytes(3, "little"),
             "script op FF 6F (player reset, every way into the world map): items and lives kept coming back from a stage "
             "(asm/world3.asm w3_reset)")
    rb.patch(0xC71398, bytes([0x8A, 0x05]), bytes([0x8A, ZONE]), "world map R: not past ZONE3 (World 3 Hall)")
    SYMS.update(syms)
    return syms


HALL_ASM = os.path.join(ROOT, "asm", "w3hall.asm")
# the Hall's portals (Unity's Portal_3-n positions; 3-8 = the chip at (-0.5, -0.5)) as SB5 cells: column = x + 8 (a half
# toward the middle), row = 5 - y; the seats walk to these
HALL_CELLS = [(2, 7), (3, 5), (5, 3), (9, 3), (11, 5), (12, 7), (7, 3), (7, 6)]
HALL_SPAWN = ((5, 10), (9, 10))    # P1 / P2 (Unity's PlayersSpawner overrides x -3 / 1, y -5); P3 / P4 two cells beside


BEAM_PALS = (3, 5, 6)               # the Hall's BG palettes for its beams (no burning block; the field's 2nd / 3rd palette)
BEAM_TILE = 0x010                  # BG1 tiles $010-$07F (SB5's see-through flames: the Hall has none), sent by stage_anim


def hall_beams():
    """The Hall's portal beams on BG1 (tools/unity_hall3.py sb6_hall3_beam<n>.png): two beams per palette of BEAM_PALS
    (entries 1-7 / 8-14), 8x8 tiles from BEAM_TILE (flips shared). Returns (tile bytes, {palette row: 15 colors},
    per portal 3-1.. [(SB5 cell, 4 BG1 words top left, top right, bottom left, bottom right)])."""
    import numpy as np
    from PIL import Image
    from .. import snesgfx
    sdir = os.path.join(ROOT, "assets", "stages")
    ts = snesgfx.TileSet()
    pals, per = {}, []
    for n in range(1, len(STAGES) + 1):
        path = os.path.join(sdir, f"sb6_hall3_beam{n}.png")
        if not os.path.exists(path):
            per.append([])
            continue
        k = n - 1
        row, base = BEAM_PALS[k // 2], 1 + 7 * (k % 2)
        a = np.array(Image.open(path).convert("RGBA"))
        src = np.array(Image.open(path.replace(".png", "_idx.png")))      # (the untinted sprite's shade, 1..)
        if src.max() > 7:
            raise BuildError(f"world3: the Hall's beam has {src.max()} shades (7 at most)")
        pal = pals.setdefault(row, [0] * 15)
        for v in range(1, int(src.max()) + 1):
            ys, xs = np.nonzero(src == v)
            if len(ys):
                pal[base - 1 + v - 1] = snesgfx.bgr555(tuple(int(c) >> 3 for c in a[ys[0], xs[0], :3]))
        idx = np.where(src > 0, src + base - 1, 0).astype(np.int32)
        cells = []
        for r in range(13):
            for c in range(16):
                sub = idx[16 * r:16 * r + 16, 16 * (c + 1):16 * (c + 1) + 16]      # (SB5 cell = picture cell - 1 column)
                if not sub.any():
                    continue
                words = []
                for qy, qx in ((0, 0), (0, 8), (8, 0), (8, 8)):
                    t = sub[qy:qy + 8, qx:qx + 8]
                    if not t.any():
                        words.append(0)
                        continue
                    tn, hf, vf = ts.add(t)
                    words.append((BEAM_TILE - 1 + tn) | row << 10 | hf << 14 | vf << 15)
                cells.append((16 * r + c, words))
        per.append(cells)
    if len(ts.tiles) - 1 > 0x80 - BEAM_TILE:
        raise BuildError(f"world3: the Hall's beams need {len(ts.tiles) - 1} tiles (BG1 $010-$07F)")
    return ts.data()[32:], pals, per


# The Hall's chip (Unity's World3HallChipAssembly: 7 ChipPart_n, 42 x 42 over its middle, order -1 = the floor): the Hall's
# picture with every part is a one-shot animation (sb1_stages: its tiles in a block of their own); per tile of that
# block, its picture for each set of the parts it shows (2^parts touching it), written by asm/w3hall.asm when the parts
# shown change: a cleared stage's part shown, the one under the cursor (not cleared yet) blinking (0.27 s), the part of a
# first clear revealed after the reverse celebration (6 blinks, the item sound).
CHIP_DIR = os.path.join(ROOT, "assets", "stages", "hall3_chip")
CHIP_PIC = (115, 83)               # the parts' top left in the Hall's picture (tools/unity_hall3.py chip_at)
CHIP_PARTS = 7
HALL_CHIP_Y = 111                      # the chip's centre on the Hall's screen (x 128): its reverse celebration
CHIP_REC = 8                       # a tile: parts touching it, their numbers (4), its pictures (word), 0


def hall_chip(info):
    """(records, pictures) of the chip's block (slot order) and its first slot; offsets in records are from the blob."""
    import numpy as np
    from PIL import Image
    from ..snesgfx import encode_4bpp
    from . import sb1_stages as S
    if 0 not in info.get("anim_slots", {}):
        raise BuildError("world3: the Hall's chip has no tiles of its own (sb1_stages anim_groups)")
    grid, pals = info["grid"], info["pals"]
    base, allp = S._field("sb6_hall3"), S._field("sb6_hall3_chip")
    ox, oy = CHIP_PIC
    masks = []
    for n in range(1, CHIP_PARTS + 1):
        a = np.asarray(Image.open(os.path.join(CHIP_DIR, f"ChipPart_{n}.png")).convert("RGBA"))[..., 3] > 0
        m = np.zeros(base.shape, bool)
        m[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
        masks.append(m)
    pos = {}
    for i, q, n, hf, vf, p in info["anim_slots"][0]:
        for r in range(13):
            for c in range(16):
                if int(grid[r, c]) == i:
                    pos.setdefault(n, []).append((16 * (c + 1) + 8 * (q & 1), 16 * r + 8 * (q >> 1), hf, vf, p))
    lo, hi = min(pos), max(pos)
    if hi - lo + 1 != len(pos):
        raise BuildError("world3: the Hall's chip tiles are not one block")

    def flip(t, hf, vf):
        t = t[:, ::-1] if hf else t
        return t[::-1, :] if vf else t

    def pictures(x0, y0, hf, vf, p, parts):
        out = []
        for m in range(1 << len(parts)):
            t = base[y0:y0 + 8, x0:x0 + 8].copy()
            for j, k in enumerate(parts):
                if m >> j & 1:
                    sel = masks[k][y0:y0 + 8, x0:x0 + 8]
                    t[sel] = allp[y0:y0 + 8, x0:x0 + 8][sel]
            idx, _ = S._index(flip(t, hf, vf), pals[p])
            out.append(bytes(encode_4bpp(idx)))
        return out
    recs, pics = bytearray(), bytearray()
    for n in range(lo, hi + 1):
        x0, y0, hf, vf, p = next(v for v in pos[n] if not v[2] and not v[3]) if any(not v[2] and not v[3] for v in pos[n]) \
            else pos[n][0]
        parts = [k for k in range(CHIP_PARTS) if masks[k][y0:y0 + 8, x0:x0 + 8].any()]
        if len(parts) > 4:
            raise BuildError(f"world3: a Hall chip tile shows {len(parts)} parts (4 at most)")
        mine = pictures(x0, y0, hf, vf, p, parts)
        for x1, y1, hf1, vf1, p1 in pos[n]:
            parts1 = [k for k in range(CHIP_PARTS) if masks[k][y1:y1 + 8, x1:x1 + 8].any()]
            if parts1 != parts or pictures(x1, y1, hf1, vf1, p1, parts1) != mine:
                raise BuildError(f"world3: the Hall's chip tile slot {n} stands for two different tiles")
        recs += bytes([len(parts)] + parts + [0] * (4 - len(parts))) + len(pics).to_bytes(2, "little") + b"\0"
        pics += b"".join(mine)
    return recs, pics, lo


def hall_code(rb, info, anim_start):
    """asm/w3hall.asm (the Hall stage's choice and walk); info = sb1_stages' build of "sb6_hall3": its portals picture's
    metatiles per open portal's cells (assets/stages/sb6_hall3_portals.json, tools/unity_hall3.py)."""
    import json
    region = rb.regions[CODE_REGION]
    _, _, per = hall_beams()
    words = []                     # the beams' cells as metatiles of their own ([$99] = BEAMS while drawn: w3hall beams)
    pofs, pcells = [], []
    for cells in per:
        pofs.append(len(pcells))
        for cell, w in cells:
            pcells += [cell, len(words) // 4]
            words += w
        pcells.append(0xFF)
    if len(pcells) > 255 or len(words) // 4 > 255:
        raise BuildError("world3: the Hall's portal cells list is over 255 bytes")
    blank = len(words) // 4
    words += [0, 0, 0, 0]
    beams = rb.alloc("bulk", b"".join(w.to_bytes(2, "little") for w in words),
                     "World 3 Hall: its beams' cells (BG1 words, 4 per cell)")
    defs = {"ORG": f"${region.cursor:06X}", "HALL": f"${HALL:02X}", "NP": str(len(STAGES)),
            "STAGES": ",".join(f"${s:02X}" for s in STAGES), "LOCKED": f"${SYMS['w3_locked']:06X}",
            "CELLS": ",".join(f"${16 * r + c:02X}" for c, r in HALL_CELLS),
            "POFS": ",".join(f"${o:02X}" for o in pofs), "PCELLS": ",".join(f"${b:02X}" for b in pcells),
            "BEAMS": f"${beams:06X}", "BLANK": f"${blank:02X}", "ANIMSTART": f"${anim_start:06X}"}
    recs, pics, lo = hall_chip(info)
    ca = region.cursor
    blob = bytearray(recs + pics)
    for k in range(len(recs) // CHIP_REC):          # (pictures' offsets -> their addresses' low words)
        o = CHIP_REC * k + 5
        blob[o:o + 2] = ((ca + len(recs) + int.from_bytes(blob[o:o + 2], "little")) & 0xFFFF).to_bytes(2, "little")
    if rb.alloc(CODE_REGION, bytes(blob), "World 3 Hall: its chip's tiles per parts shown (world3.hall_chip)") != ca:
        raise BuildError("world3: the Hall's chip tiles moved")
    if (ca & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("world3: the Hall's chip tiles cross a bank")
    from . import w3celeb
    from . import portal_sfx       # (the chip's reveal sound: portal_sfx CHIME, SFX $62 on the Hall)
    defs["CHIMECMD"] = f"${portal_sfx.CMD:02X}"
    defs["FLSIZE"] = f"${len(info['anim'][0]['flames']):04X}"       # (the beams' tiles, sent by asm/stage_anim.asm)
    defs.update(ORG=f"${region.cursor:06X}", CHIPREC=f"${ca & 0xFFFF:04X}", CHIPBANK=f"${ca >> 16:02X}",
                NS=str(len(recs) // CHIP_REC), CHIPVRAM=f"${0x1000 + 16 * lo:04X}", NPARTS=str(CHIP_PARTS),
                CELEB=f"${w3celeb.SYMS['celeb_go']:06X}", CHIPY=str(HALL_CHIP_Y), PENDA=f"${PEND:06X}")
    print(f"world3: the Hall's chip = {len(recs) // CHIP_REC} tiles of their own, {len(pics) // 32} pictures")
    runs, syms = asar.assemble_into(rb.d, HALL_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3hall.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(CODE_REGION, bytes(out[off(start):off(end)]), "World 3: the Hall's choice and walk (asm/w3hall.asm)")
    SYMS.update(syms)


def hall_record(rb, roots_of, mode_table, numbers):
    """The Hall's stage record: 3-1's set-up roots (music, palettes, its type 02 script for the Hall's field), the seats'
    spawn (op 21), no soft block (type 01 without SB5's 10 n), the Hall's op (FF 1A F6 15); no enemy, no door."""
    def p(a):
        return a.to_bytes(3, "little")
    rec, roots = roots_of(rb, FIRST)
    first = roots[0][1]
    ents = []
    for t, a in first:
        if t == 0x0E:               # (3-1's music request after the start jingle: the Hall asks for it at once, hall_task)
            continue
        if t == 0x02:
            a = rb.alloc("bulk", bytes([0x2A, 0xF8, 0x27, 0xF8, 0x0A, 0x2F, HALL_THEME, 0x00]),
                         "World 3 Hall: its field (set 4 palette / archive $F8, map $2F, theme $2F)")
        elif t == 0x01:
            src = bytes(rb.d[off(a):off(a) + 64])
            if src[0] != 0x10:
                raise BuildError("world3: 3-1's type 01 script does not start with SB5's 10 n")
            a = rb.alloc("bulk", bytes([0x10, 0x00]) + _script_tail(rb, a + 2), "World 3 Hall: type 01 (no soft block)")
        ents.append((t, a))
    r1 = rb.alloc("bulk", b"".join(bytes([t]) + p(a) for t, a in ents) + b"\x00", "World 3 Hall: set-up root")
    # 3-1's roots of other types than 04 (its music, ...), then one root per type 04 script (a root runs one per type)
    keep = [r for r, e in roots[1:] if all(t != 0x04 for t, _ in e) and any(t != 0x0D for t, _ in e)]
    spawn = rb.alloc("bulk", bytes([0x21, *HALL_SPAWN[0], *HALL_SPAWN[1], 0x00]), "World 3 Hall: P1 / P2 spawn")
    op = rb.alloc("bulk", bytes.fromhex("FF 1A F6 0F 00"), "World 3 Hall: its op 15 (hall_start)")
    r2 = rb.alloc("bulk", bytes([0x04]) + p(spawn) + b"\x00", "World 3 Hall: spawn root")
    r3 = rb.alloc("bulk", bytes([0x04]) + p(op) + b"\x00", "World 3 Hall: its op's root")
    new = rb.alloc("bulk", b"".join(p(r) for r in [r1, *keep, r2, r3]) + bytes(3), "World 3 Hall: stage record")
    old = bytes(rb.d[off(mode_table + 3 * (HALL - 1)):off(mode_table + 3 * (HALL - 1)) + 3])
    rb.patch(mode_table + 3 * (HALL - 1), old, p(new), f"stage ${HALL:02X} = the World 3 Hall")
    o = off(numbers + 2 * HALL)
    rb.patch(numbers + 2 * HALL, bytes(rb.d[o:o + 2]), (3000).to_bytes(2, "little"), "the World 3 Hall shows 3-00")


def _script_tail(rb, a):
    """A type 01 script's bytes from a (to its 00 end), op by op: only the ops 3-1's has (42 x y, FF A0 n 00)."""
    out = bytearray()
    while True:
        b = rb.d[off(a)]
        if b == 0x00:
            return bytes(out) + b"\x00"
        if b == 0x42:
            n = 3
        elif b == 0xFF and rb.d[off(a) + 1] == 0xA0:
            n = 4
        else:
            raise BuildError(f"world3: 3-1's type 01 script op {b:02X} not known here")
        out += rb.d[off(a):off(a) + n]
        a += n


STAGE_ASM = os.path.join(ROOT, "asm", "w3stage.asm")
CODE_REGION = "music_fe"         # World 3 stages' code and tables (bank $E4 is full; their code reads its data long)
WATER = {}                         # 3-1's water pictures in ROM (sb1_stages _anim_code): at, hold, vram, size, n
STAGE_INFO = {}                    # sb1_stages' result for "sb6_3-1" (build.py)
RAIN_HOOK = 0xC0F41D               # JSL in SB5's NMI after the OAM DMA, before its VRAM queue (cham_nmi's, ...): w3s_rain first
OPEN_K = 2                         # its animation of the room opened (sb1_stages anim_groups: water, cores, opened)


# The Bubble Chip's crash (Unity's World3GateOpenedSequenceController, Stage_3-1's values): 1 s after the cores, with the
# room opened, 6 pieces around the chip (radius 0.35 tile, centre 0.1 tile under the chip; the upper ones behind it,
# the left ones flipped), 1 s later they blink out (0.25 s, 0.04 s a step), the crash sound, 8 pieces thrown (1 s: 2 tiles
# away and a 4-tile arc; 1 s: 2 tiles more and 3 bounces from 1 tile down to 0), then blink out. A piece = Unity's
# BubbleCrash.png (11 x 10) in a 16 x 16 sprite of OBJ palette 0 (the bombs' palette $58: its blues 4 and 3).
CRASH_PNG = os.path.join(ROOT, "assets", "stages", "sb6_w3_bubble_crash.png")
CRASH_COLORS = {(255, 255, 255): 4, (97, 151, 195): 3}
CRASH_AT = (128, 86)               # the chip's centre + Unity's centre offset on 3-1's screen (scroll fixed at (-8, -20))
CRASH_RING, CRASH_N, CRASH_R = 6, 8, 0.35
CRASH_HOLD, CRASH_BLINK, CRASH_FLY, CRASH_BOUNCE = 60, 15, 60, 60
CRASH_TOP = 24                     # the HUD's last line + 1: a piece's top above it is hidden (dy = $80)


def crash_data():
    """[tiles (TL TR | BL BR), ring (dx dy attr) x 6, thrown frames: (dx dy) x 8 a frame then (attr x 8), visible
    bits a frame (ring blink, thrown blink)]; the counts as defines."""
    import math
    from PIL import Image
    from ..snesgfx import encode_4bpp
    im = Image.open(CRASH_PNG).convert("RGBA")
    pix = [[0] * 16 for _ in range(16)]
    ox, oy = (16 - im.width) // 2, (16 - im.height) // 2
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = im.getpixel((x, y))
            if a:
                pix[oy + y][ox + x] = CRASH_COLORS[(r, g, b)]
    tile = lambda tx, ty: encode_4bpp([row[8 * tx:8 * tx + 8] for row in pix[8 * ty:8 * ty + 8]])
    out = bytearray(tile(0, 0) + tile(1, 0) + tile(0, 1) + tile(1, 1))
    s8 = lambda v: int(round(v)) & 0xFF
    for i in range(CRASH_RING):
        a = 2 * math.pi * i / CRASH_RING
        c, s = math.cos(a), math.sin(a)
        attr = (0x20 if s > 0.001 else 0x30) | (0x40 if c < -0.001 else 0)
        out += bytes([s8(16 * CRASH_R * c), s8(-16 * CRASH_R * s), attr])
    dirs = [(math.cos(2 * math.pi * i / CRASH_N), math.sin(2 * math.pi * i / CRASH_N)) for i in range(CRASH_N)]
    frames = []
    for f in range(CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK):
        row = bytearray()
        for dx, dy in dirs:
            if f < CRASH_FLY:
                t = (f + 1) / CRASH_FLY
                px, py = dx * 32 * t, dy * 32 * t + math.sin(t * math.pi) * 64
            elif f < CRASH_FLY + CRASH_BOUNCE:
                t = (f - CRASH_FLY + 1) / CRASH_BOUNCE
                h = max(0.0, math.sin(t * math.pi * 3)) * 16 * (1 - t)
                px, py = dx * 32 * (1 + t), dy * 32 * (1 + t) + h
            else:
                px, py = dx * 64, dy * 64
            top = CRASH_AT[1] - py - 8
            row += bytes([s8(px), 0x80 if top < CRASH_TOP else s8(-py)])     # (over the HUD: hidden)
        frames.append(row)
    for fr in frames:
        out += fr
    out += bytes(0x30 | (0x40 if dx < -0.001 else 0) for dx, _ in dirs)
    blink = bytes(int((k / 60) / 0.04) % 2 == 0 for k in range(CRASH_BLINK))
    out += blink
    defs = {"CRHOLD": str(CRASH_HOLD), "CRBLINK": str(CRASH_BLINK), "CRFRAMES": str(len(frames)),
            "CRX": str(CRASH_AT[0]), "CRY": str(CRASH_AT[1]), "CRRING": str(CRASH_RING), "CRN": str(CRASH_N)}
    return bytes(out), defs


# A core destroyed: an enemy's death (the owner's call, 2026-12-11: no OBJ page or colors of its own): SB5's enemy death
# puff (type 0 animation 6, as features/bombs.py leaves it: its tiles are in the static bomb sheet, OBJ palette 0) drawn
# by asm/w3stage.asm in OAM slots 120-123 (2 a core) and SB1's enemy death sound (game_sfx.CMD_ENEMY).
PUFF_REC = 10                      # a frame: last frame shown, size bits, 2 pieces (dx, dy, tile, attr)
PUFF_UP = 4                        # pixels over an enemy's spot (the core is 24 high)
CHIP_Y = 84                        # the chip's centre on 3-1's screen (x 128): the celebration's (crash_data's centre - 1.6)
PEND = 0x7FFDEF                    # $80 + part: the World 3 stage being played was not cleared when it started (its
                                   # exit's celebration; the Hall shows that part's reveal once it is)
CELL_X, CELL_Y = 8, 20             # a cell's top left on 3-1's screen: 16 c + 8, 16 r + 20 (scroll fixed at (-8, -20))


def puff_data(d):
    """(records, frames shown) of SB5's enemy death puff from the built ROM `d` (type 0 animation bombs.DEATH_ANIM):
    per mapping shown, PUFF_REC bytes: its last frame, size bits (piece 0 big: 2, piece 1 big: 8, $80: piece 1 off),
    then each piece's dx, dy (from the cell's top left + (8, 9)), tile low byte and OAM attribute."""
    from . import bombs
    w = lambda a: d[a & 0x3FFFFF] | d[(a & 0x3FFFFF) + 1] << 8
    o = (bombs.ANIMS & 0xFF0000 | w(bombs.ANIMS + 2 * (bombs.DEATH_ANIM - 1))) & 0x3FFFFF
    out, t = bytearray(), 0
    while d[o] and d[o + 1] and d[o] != 0xFF:
        m, f = d[o], d[o + 1]
        o += 2
        t += f
        mo = (bombs.MAPS & 0xFF0000 | w(bombs.MAPS + 2 * (m - 1))) & 0x3FFFFF
        n = d[mo]
        if not 1 <= n <= 2:
            raise BuildError(f"world3: the death puff's mapping {m} has {n} pieces (2 at most)")
        rec, size = bytearray([t, 0]), 0
        for k in range(2):
            if k < n:
                x, y, tile, attr = struct.unpack_from("<hhHB", d, mo + 1 + 7 * k)
                tile += 0xE0
                size |= (attr & 1) << (2 * k + 1)
                rec += bytes([x & 0xFF, (y - PUFF_UP) & 0xFF, tile & 0xFF, attr & 0xFE | tile >> 8])
            else:
                size |= 0x80
                rec += bytes(4)
        rec[1] = size
        out += rec
    if not out or t > 0xFF:
        raise BuildError("world3: SB5's enemy death puff is not as expected")
    return bytes(out), t


def stage_code(rb):
    """asm/w3stage.asm for 3-1: its cores' cells, their water ids once gone, the cells whose roof changes when it opens."""
    from . import w3celeb
    w3celeb.code(rb, CODE_REGION)  # (the celebration: 3-1's exit and the Hall's chip call it)
    info = STAGE_INFO
    if "variants" not in info:
        raise BuildError("world3: 3-1's stage pictures are not set (build.py, from sb1_stages)")
    gone = info["variants"]["sb6_3-1_nocore"]
    cell = lambda xy: 16 * xy[1] + xy[0]
    defs = {"ORG": f"${rb.regions[CODE_REGION].cursor:06X}", "STAGE": f"${FIRST:02X}", "PKIND": "$7FFB14",
            "OPENK": str(OPEN_K),
            # the roof (sb1_stages roof_bg1: BG1 metatiles of the roof's own pixels): drawn when the map is in, the cells
            # that change when the room opens, per cell its metatile before / after and whether it is under a thick roof
            "ROOF": ",".join(f"${cell(xy):02X},${i:02X}" for xy, i in sorted(info["roof"].items())) or "$FF",
            "AFTER": ",".join(f"${cell(xy):02X},${i:02X}" for xy, i in sorted(info["roof_after"].items())) or "$FF",
            "LADDER": ",".join(f"${cell(xy):02X}" for xy in LADDER), "CELEB": f"${w3celeb.SYMS['celeb_go']:06X}",
            "CHIPY": str(CHIP_Y), "PENDA": f"${PEND:06X}"}
    crash, cdefs = crash_data()
    ca = rb.alloc(CODE_REGION, crash, "World 3: 3-1's Bubble Chip crash: piece tiles, ring, thrown paths (world3.crash_data)")
    if (ca & 0xFFFF) + len(crash) > 0x10000:
        raise BuildError("world3: the crash data crosses a bank")
    defs.update(cdefs, CRBANK=f"${ca >> 16:02X}", CRTILES=f"${ca & 0xFFFF:04X}", CRRINGT=f"${(ca + 128) & 0xFFFF:04X}",
                CRPATH=f"${(ca + 128 + 3 * CRASH_RING) & 0xFFFF:04X}")
    defs["CRATTR"] = f"${(ca + 128 + 3 * CRASH_RING + 2 * CRASH_N * (CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK)) & 0xFFFF:04X}"
    defs["CRBLINKT"] = f"${(ca + 128 + 3 * CRASH_RING + 2 * CRASH_N * (CRASH_FLY + CRASH_BOUNCE + CRASH_BLINK) + CRASH_N) & 0xFFFF:04X}"
    import math
    fl = info["ext"]["float"]       # the Bubble Chip's bob (sb1_stages roof_float, asm/w3stage.asm w3s_bob)
    nstr = len(b"".join(fl["streams"]))     # (then zeros: the chip gone once a seat is on the exit, w3s_seq)
    streams = b"".join(fl["streams"]) + bytes(2 * fl["rows"] + 16 * fl["h"])
    fa = rb.alloc(CODE_REGION, streams, "World 3: 3-1's Bubble Chip, its BG1 tiles' pictures (with / without the bubble, "
                                        "gone)")
    if (fa & 0xFFFF) + len(streams) > 0x10000:
        raise BuildError("world3: the Bubble Chip's pictures cross a bank")
    col = 4 * fl["rows"]
    bob = [round(2 * math.sin(2 * math.pi * k / 96)) + fl["pad"] for k in range(96)]
    defs.update(FBANK=f"${fa >> 16:02X}", FSTATE=str(len(fl["streams"][0])), FROWB=str(2 * fl["rows"]), FW=str(fl["w"]),
                FH=str(fl["h"]), VCOLS=",".join(f"${16 * (fl['tile'] + fl['h'] * x):04X}" for x in range(fl["w"])),
                SCOLS=",".join(f"${(fa + col * x) & 0xFFFF:04X}" for x in range(fl["w"])),
                BOBT=",".join(str(v) for v in bob), FZERO=f"${(fa + nstr) & 0xFFFF:04X}")
    from . import game_sfx
    puff, pn = puff_data(rb.d)
    pa = rb.alloc(CODE_REGION, puff, "World 3: 3-1's cores' death = SB5's enemy death puff, its frames (world3.puff_data)")
    defs.update(PUFF=f"${pa:06X}", PUFFN=str(pn), CMDENEMY=f"${game_sfx.CMD_ENEMY:02X}")
    from . import w3rain
    nmi = bytes(rb.d[off(RAIN_HOOK):off(RAIN_HOOK) + 4])          # (chained: whatever the NMI calls there now)
    if nmi[0] != 0x22:
        raise BuildError(f"world3: no JSL at the rain's NMI hook ({nmi.hex()})")
    from . import w3water
    cells = [cell(xy) for xy in LADDER]
    wakes = w3water.code(rb, CODE_REGION, cells)
    defs.update({k: f"${w3water.SYMS[s]:06X}" for k, s in (("WRESET", "w3w_reset"), ("WTICK", "w3w_tick"),
                                                             ("WOFF", "w3w_off"), ("WNMI", "w3w_nmi"))})
    wt, parts = WATER, 4            # a picture goes in `parts` pieces, one a frame from its first
    if not wt or wt["hold"] != 8 or wt["size"] % 32:
        raise BuildError(f"world3: 3-1's water animation is not as w3stage.asm's `sea` needs it ({wt})")
    tl = wt["size"] // 32
    cut = [32 * (tl * k // parts) for k in range(parts + 1)]
    words = lambda vs: ",".join(f"${v:04X}" for v in vs)
    defs.update(WBANK=f"${wt['at'] >> 16:02X}", WPASS=str(wt["hold"] * wt["n"]),
                WSRC=words((wt["at"] & 0xFFFF) + wt["size"] * p + c for p in range(wt["n"]) for c in cut[:-1]),
                WVR=words(wt["vram"] + c // 2 for c in cut[:-1]), WSZ=words(b - a for a, b in zip(cut, cut[1:])))
    defs.update(w3rain.apply(rb), **wakes, RNEXT=f"${int.from_bytes(nmi[1:], 'little'):06X}")
    defs["ORG"] = f"${rb.regions[CODE_REGION].cursor:06X}"
    if 2 * len(info["roof"]) > 0xFF:
        raise BuildError("world3: 3-1's roof list is over 255 bytes (w3s_seq: ldx.b #after-roof)")
    rmap, rmap2, dense = [0] * 208, [0] * 208, [0] * 208
    for (c, r), i in info["roof"].items():
        rmap[16 * r + c] = rmap2[16 * r + c] = i
    for (c, r), i in info["roof_after"].items():
        rmap2[16 * r + c] = i
    # (dense = 0: 3-1's flames are on the BG2 field under the BG1 roof (w3s_task), the roof's pixels cover them as they cover
    # the sprites, so no flame cell keeps roof words: w3s_dense / w3s_flame do nothing there)
    if max(rmap + rmap2) > 0xFF:
        raise BuildError("world3: a roof metatile id over $FF")
    defs.update(ROOFMAP=",".join(f"${v:02X}" for v in rmap), ROOFMAP2=",".join(f"${v:02X}" for v in rmap2),
                QUADS=",".join(f"${v:02X}" for v in dense))
    grid = info["grid"]
    for k, (c, t) in enumerate(CORES):
        if c not in gone:
            raise BuildError(f"world3: 3-1's nocore picture leaves core cell {c} as it is")
        defs.update({f"D{k}X": str(16 * c[0] + CELL_X + 8), f"D{k}Y": str(16 * c[1] + CELL_Y + 9)})
        defs.update({f"C{k}": f"${cell(c):02X}", f"C{k}T": f"${cell(t):02X}", f"W{k}": f"${gone[c]:02X}",
                     f"W{k}T": f"${gone.get(t, int(grid[t[1], t[0]])):02X}"})     # (the cell above: under the leaves)
    region = rb.regions[CODE_REGION]
    runs, syms = asar.assemble_into(rb.d, STAGE_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3stage.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(CODE_REGION, bytes(out[off(start):off(end)]), "World 3: 3-1's cores and opening (asm/w3stage.asm)")
    SYMS.update(syms)

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])
    # a flame gone from a cell (flames on their own layer): SB5's metatile 0 -> 3-1's roof there (w3s_none)
    rb.patch(0xC51F68, bytes.fromhex("A9 00 EB A9 00 80 06"), jsl(syms["w3s_none"]) + bytes.fromhex("80 07 EA"),
             "flames: a cell's flame gone -> its roof metatile on 3-1 (asm/w3stage.asm w3s_none), else SB5's 0")
    from . import explosions
    rb.patch(explosions.SKIP_JSL, bytes.fromhex("22 A3 42 C0"), jsl(syms["w3s_dense"]),
             "explosions: no flame drawn in a cell all under 3-1's roof (asm/w3stage.asm w3s_dense)")
    rb.patch(0xC51F77, bytes.fromhex("22 0A 42 C0"), jsl(syms["w3s_flame"]),
             "explosions: a flame cell's quadrants under 3-1's roof keep the roof (asm/w3stage.asm w3s_flame)")
    rb.patch(RAIN_HOOK, nmi, jsl(syms["w3s_rain"]), "NMI: 3-1's rain (asm/w3stage.asm w3s_rain), then the poses' DMA")
    return syms


def markers():
    """ZONE3's marker entries [(x, y, stage, label n)]: SB5 draws the flag at (x, y - 9) and its cursor box is
    [x - 8, x + 12) x [y - 8, y + 12): on each planet of SB6 Unity's World 3 map (tools/unity_w3map.py; 3-7 / 3-8 on
    3-6's ship, as Unity's map has no planet of theirs)."""
    import json
    info = json.load(open(os.path.join(ASSETS, "zone3_map.json")))
    at = {p["stage"]: p["center"] for p in info["planets"]}
    out = []
    for n, st in enumerate(STAGES, 1):
        cx, cy = at[min(n, 6)]
        out.append((cx - 2, cy - 2, st, n))
    return out


def stage_enemies(stage):
    """Type 04 scripts placing the stage's enemies (A2 x y type), or None to keep SB5's."""
    if stage not in ENEMIES:
        return None
    return [bytes([0xA2, x, y, t, 0x00]) for x, y, t in ENEMIES[stage]]


# ZONE3's label arrangement ($48, "WORLD n - m") carries SB5's R arrow (map tiles 28-31, rows 11-15 on BG3): cleared
NO_R = bytes.fromhex("FF 91 1C 0B 04 05 03")


