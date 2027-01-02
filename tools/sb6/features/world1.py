"""World 1 of Super Bomberman 6: "WORLD" instead of "ZONE", the seven-stage chain, SB1-style exit doors.

Text (docs/ROM_MAP.md "Stage intro text"):
* Stage intro (task `$C5:0CD9`) and SB5's pause: set 4 arrangement `$E0` was "ZONE" (BG3 tiles
  `$A6-$AB` / `$B6-$BB` of set 3 archive `$4D`, LZ, VRAM `$5400`) + the dash; SB6 writes STAGE w-s
  instead: the 8 x 16 letters S T A G E of `features/pause.py` (LETTERS, drawn like SB5's big
  digits) in tiles `$A6-$AA` / `$B6-$BA` ($AB / $BB blanked). The new archive goes to `bulk`, the
  old one is freed. The arrangement is 8 wide (STAGE, two gaps, dash: the world digit goes in the
  second gap) and lives in `free_e2` (set 4's arrangements are words in bank `$E2`); the intro task
  places it and the digits through `intro_label` (asm/pause.asm, stage number without its leading
  zero, centred on column 16).
* World map label (BG3, tiles 1-8 / `$11-$18` + the zone digit `$0A+`): set 3 archive `$0D`
  (raw, `$E3:D110`), redrawn in place.
The map label's letters are drawn at build time from SB5's own glyphs (O, R, E, M of the intro
font): W = M upside down, L = E without its upper bars, D = O with round right corners, rendered
with the map font's rules (colour bands by row + 1-px shadow). Preview: build/world_text_preview.png.
"""
import os
import struct
import zlib

import numpy as np
from PIL import Image

from .. import lz
from ..rombuild import BuildError
from ..romlib import off
from . import pause, poyo, sb1_enemies, world2, world3

ARC_TABLE = 0xE3BE60          # archive entries (8 bytes), set 3 window starts at $E3:C158
SET3 = 0xE3C158
INTRO_ARC = 0x4D              # set 3: stage intro / HUD font, VRAM $5400 (tile $80), LZ
MAP_ARC = 0x0D                # set 3: world map label font, VRAM $5000, raw
INTRO_ARR = 0xE0              # set 4 arrangement "ZONE  -" -> "STAGE  -"
INTRO_TOP = [0xA6, 0xA7, 0xA8, 0xA9, 0xAA]   # S T A G E (bottoms + $10)
ROUND_ARR = 0xC7              # set 4 arrangement: "ROUND" (the slot of SB5's freed Password $C7), the creator's stages
DASH_ARR = 0xC6               # set 4 arrangement: "-" alone (the slot of SB5's freed Password $C6)
PAL_INTRO = 1                 # the letters' BG3 palette (SB5's ZONE / WORLD green)


def _entry(rb, set_base, n):
    return set_base + 8 * (n - 1)


def _tiles2bpp(data, first, tops, bots):
    """16-row picture (ints 0-3) from 2bpp tiles: `tops` above `bots`."""
    rows = []
    for tiles in (tops, bots):
        for y in range(8):
            line = []
            for t in tiles:
                o = (t - first) * 16
                b0, b1 = data[o + 2 * y], data[o + 2 * y + 1]
                line += [((b0 >> (7 - x)) & 1) | (((b1 >> (7 - x)) & 1) << 1) for x in range(8)]
            rows.append(line)
    return np.array(rows)


def _put2bpp(data, first, tops, bots, pic):
    for half, tiles in enumerate((tops, bots)):
        for i, t in enumerate(tiles):
            o = (t - first) * 16
            for y in range(8):
                b0 = b1 = 0
                for x in range(8):
                    c = int(pic[half * 8 + y, i * 8 + x])
                    b0 |= (c & 1) << (7 - x)
                    b1 |= ((c >> 1) & 1) << (7 - x)
                data[o + 2 * y], data[o + 2 * y + 1] = b0, b1


def _shift(m, dy, dx):
    o = np.zeros_like(m)
    h, w = m.shape
    o[dy:, dx:] = m[:h - dy, :w - dx]
    return o


def _crop(m):
    cols = [c for c in range(m.shape[1]) if m[:, c].any()]
    return m[:, cols[0]:cols[-1] + 1]


def _glyphs(font):
    """Fill masks (12 rows high, rows 1-12 of the intro font) of W, O, R, L, D."""
    zone = _tiles2bpp(font, 0x80, range(0xA6, 0xAC), range(0xB6, 0xBC))
    row = _tiles2bpp(font, 0x80, range(0xC0, 0xD0), range(0xD0, 0xE0))      # "RT TIMEHURR"
    o = _crop(zone[1:13, 12:24] == 3)
    e = _crop(zone[1:13, 36:48] == 3)
    r = _crop(row[1:13, 103:115] == 3)
    m = _crop(row[1:13, 55:67] == 3)
    w = m[::-1].copy()
    # L: E's stroke (the columns filled between the bars) down to the bottom bar
    stroke = [c for c in range(e.shape[1]) if e[4, c] and e[7, c]]
    l = e.copy()
    l[:9, :] = False
    l[:, stroke] = e[:, stroke]
    l = _crop(l)
    d = o.copy()
    rc, bot = d.shape[1] - 1, d.shape[0] - 1
    for k in range(4):                       # round right side: 4-px diagonal corners
        for j in range(4 - k):
            d[k, rc - j] = False
            d[bot - k, rc - j] = False
    return [w, o, r, l, d]


def _word(masks, gap, height, scale=(1, 1), top=0):
    """Masks side by side (each scaled by (sy, sx), nearest), `gap` columns apart, in a 64-px field."""
    out = np.zeros((height, 64), bool)
    x = 1
    for m in masks:
        sy, sx = scale
        h, w = m.shape
        nh, nw = int(round(h * sy)), int(round(w * sx))
        ys = (np.arange(nh) * h // nh)
        xs = (np.arange(nw) * w // nw)
        s = m[ys][:, xs]
        if x + nw > 64:
            raise BuildError("WORLD does not fit in 64 pixels")
        out[top:top + nh, x:x + nw] |= s
        x += nw + gap
    return out, x - gap


def _render_map(b):
    band = np.array([3] * 5 + [2] * 7 + [3] * 4)[:, None] * np.ones((1, b.shape[1]), int)
    sh = (_shift(b, 1, 0) | _shift(b, 0, 1) | _shift(b, 1, 1)) & ~b
    out = np.zeros(b.shape, int)
    out[sh] = 1
    out[b] = band[b]
    return out


def mundo(rb):
    """The world map's label in Portuguese and Spanish: 16 tiles (upper row, lower row). Before text() (SB5's font)."""
    ea = _entry(rb, SET3, INTRO_ARC)
    src = int.from_bytes(rb.d[off(ea) + 4:off(ea) + 7], "little")
    font, _ = lz.decompress(bytes(rb.d[off(src):off(src) + 0x1000]), 0x770)
    w, o, _, _, d = _glyphs(font)
    side = [c for c in range(o.shape[1]) if o[5, c]]
    u = o.copy()
    u[:4] = False
    u[:4, side] = True
    n = np.zeros_like(o)
    n[:, side] = True
    wide = n.shape[1]
    for y in range(12):                              # (its diagonal, 3 wide)
        x = round(1 + (wide - 5) * y / 11)
        n[y, x:x + 3] = True
    b, _ = _word([w[::-1].copy(), u, n, d, o], 2, 16, scale=(15 / 12, 1.25))
    data = bytearray(256)
    _put2bpp(data, 0, range(8), range(8, 16), _render_map(b))
    return bytes(data)


def text(rb, base_rom, out_dir):
    # ---- intro font (archive $4D)
    ea = _entry(rb, SET3, INTRO_ARC)
    e = rb.d[off(ea):off(ea) + 8]
    vram, size, src = e[0] | e[1] << 8, e[2] | e[3] << 8, e[4] | e[5] << 8 | e[6] << 16
    if (vram, size, src, e[7]) != (0x5400, 0x0770, 0xD5C9DA, 0x03):
        raise BuildError(f"set 3 archive $4D is not the expected one: {bytes(e).hex(' ')}")
    font, used = lz.decompress(bytes(rb.d[off(src):off(src) + 0x1000]), size)
    masks = _glyphs(font)
    font = bytearray(font)
    for c, t in zip("STAGE", INTRO_TOP):
        top, bot = pause.big_letter(pause.LETTERS[c])
        font[(t - 0x80) * 16:(t - 0x7F) * 16] = top
        font[(t + 0x10 - 0x80) * 16:(t + 0x10 - 0x7F) * 16] = bot
    font += bytes(0x800 - len(font))                             # (tiles $F7-$FF: nothing else there)
    for c, t in zip("ROUND", pause.ROUND_TOP):                   # a creator stage's letters (O = the digit 0)
        if c != "O":
            top, bot = pause.big_letter(pause.LETTERS[c])
            for o, x in ((t, top), (t + 0x10, bot)):
                if any(font[(o - 0x80) * 16:(o - 0x7F) * 16]):
                    raise BuildError(f"tile ${o:02X} of the stage intro font is in use")
                font[(o - 0x80) * 16:(o - 0x7F) * 16] = x
    for t, x in zip((0xAB, 0xBB), pause.big_letter(pause.LETTERS["F"])):      # ZONE's last column: the F of FASE
        font[(t - 0x80) * 16:(t - 0x7F) * 16] = x
    # old font data: nothing else names it (one archive entry; the stock OBJ sheet table copy is freed); the
    # new font goes there when it fits (bank $E4 is full)
    old = bytes(base_rom[off(src):off(src) + used])
    rb.free_old("free_d5_font", src + 1, used - 1, zlib.crc32(old[1:]),
                "freed SB5 stage intro font with ZONE (set 3 archive $4D, LZ); its first byte stays")
    new_src = rb.alloc([r for r in ("free_d5_font", "free_d5", "bulk") if r in rb.regions], lz.compress(bytes(font)),
                       "STAGE: stage intro font (set 3 archive $4D)")
    rb.patch(ea, e, bytes([0x00, 0x54, 0x00, 0x08, new_src & 0xFF, (new_src >> 8) & 0xFF, new_src >> 16, 0x03]),
             "STAGE: set 3 archive $4D = the font with STAGE")

    # ---- the intro arrangement: STAGE (5), gap, gap (the world digit), dash; asm/pause.asm intro_label places it
    letter = 0x2000 | PAL_INTRO << 10
    words = [letter | t for t in INTRO_TOP] + [0x2080] * 2 + [0x208C]
    words += [letter | t + 0x10 for t in INTRO_TOP] + [0x2080] * 2 + [0x209C]
    lo = bytes(w & 0xFF for w in words)
    hi = bytes(w >> 8 for w in words)
    arr = bytes([8, 2, 0, 0, 0]) + lz.compress(lo) + lz.compress(hi) + bytes(1)
    tab = 0xC00000 | (rb.d[off(0xC08000 + 12)] | rb.d[off(0xC08000 + 13)] << 8 | rb.d[off(0xC08000 + 14)] << 16)
    slot = tab + 2 * (INTRO_ARR - 1)
    a = rb.alloc("free_e2", arr, "STAGE: stage intro arrangement (set 4 $E0)")
    if a >> 16 != tab >> 16:
        raise BuildError("WORLD arrangement outside the set 4 bank")
    rb.patch(slot, bytes([0x27, 0xDA]), bytes([a & 0xFF, (a >> 8) & 0xFF]), "STAGE: set 4 arrangement $E0")
    # the dash + a blank (2 wide as the digits; 1 wide hangs the drawer) (set 4 $C6, free since features/options.py freed SB5's Password): SB5's digit arrangements
    # $EA+ are 2 wide (digit, blank), so the world digit's blank covers $E0's dash; intro_label draws this after it
    dash = bytes([2, 2, 0, 0, 0]) + lz.compress(bytes([0x8C, 0x80, 0x9C, 0x80])) + lz.compress(bytes([0x20] * 4)) + bytes(1)
    dslot = tab + 2 * (DASH_ARR - 1)
    old = bytes(rb.d[off(dslot):off(dslot) + 2])
    if old != bytes([0xFB, 0xC3]):
        raise BuildError(f"set 4 slot ${DASH_ARR:02X} is not the freed Password arrangement: {old.hex()}")
    d = rb.alloc("free_e2", dash, "STAGE: stage intro dash (set 4 $C6)")
    if d >> 16 != tab >> 16:
        raise BuildError("dash arrangement outside the set 4 bank")
    rb.patch(dslot, old, bytes([d & 0xFF, (d >> 8) & 0xFF]), "STAGE: set 4 arrangement $C6 = the dash")

    # "ROUND " (6 x 2), asm/pause.asm intro_label puts the digits after it
    rw = [letter | t for t in pause.ROUND_TOP] + [0x2080] + [letter | t + 0x10 for t in pause.ROUND_TOP] + [0x2090]
    rnd = bytes([6, 2, 0, 0, 0]) + lz.compress(bytes(w & 0xFF for w in rw)) + lz.compress(bytes(w >> 8 for w in rw)) + bytes(1)
    r_ = rb.alloc("free_e2", rnd, "ROUND: a creator stage's intro arrangement (set 4 $C7)")
    if r_ >> 16 != tab >> 16:
        raise BuildError("ROUND arrangement outside the set 4 bank")
    rslot = tab + 2 * (ROUND_ARR - 1)
    rb.patch(rslot, bytes(rb.d[off(rslot):off(rslot) + 2]), bytes([r_ & 0xFF, r_ >> 8 & 0xFF]), "ROUND: set 4 arrangement $C7")

    # ---- world map label (archive $0D, raw): tiles 1-8 / $11-$18
    ma = _entry(rb, SET3, MAP_ARC)
    me = rb.d[off(ma):off(ma) + 8]
    msrc = me[4] | me[5] << 8 | me[6] << 16
    if msrc != 0xE3D110 or me[7] != 0x83:
        raise BuildError(f"set 3 archive $0D is not the expected one: {bytes(me).hex(' ')}")
    tops, bots = list(range(1, 9)), list(range(0x11, 0x19))
    o0 = off(msrc)
    old = bytearray(rb.d[o0:o0 + 0x200])
    mb, _ = _word(masks, 2, 16, scale=(15 / 12, 1.25))
    label = _render_map(mb)
    new = bytearray(old)
    _put2bpp(new, 0, tops, bots, label)
    rb.patch(msrc, old, new, "WORLD: world map label (set 3 archive $0D tiles 1-8 / $11-$18)")

    if out_dir:
        pal_m = [(40, 0, 60), (60, 0, 0), (180, 90, 90), (255, 200, 200)]
        img = Image.new("RGB", (64, 16))
        for y in range(16):
            for x in range(64):
                img.putpixel((x, y), pal_m[label[y, x]])
        img.resize((256, 64), Image.NEAREST).save(os.path.join(out_dir, "world_text_preview.png"))


# ---------------------------------------------------------------------------------------------------------
# Stage chain (docs/ROM_MAP.md "Stage records"): mode table $C6:0000 + 3 * (stage - 1) -> record = 3-byte
# pointers to roots (0 ends); root = [type, ptr24]... 00. Types: 04 stage start, 0D all enemies dead,
# 0B a portal's exit (`0F dest` = next mode), 0C its touch test. SB5 stages have up to three portal roots
# (0D `11 label x y`, 0B, 0C `12 x y`); World 1 stages get one door root instead (asm/world1.asm):
#   04 FF 1A F6 03 (a task picks the door once the blocks are out), 0D FF 1A F6 01 (queue it), 0B 0F next, 0C FF 1A F6 02 (touch).
# Intro numbers: word $80:8A8A + 2 * stage, decimal world * 1000 + stage (1001 = "1 - 01").
ASM = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                   "asm", "world1.asm")
MODE_TABLE = 0xC60000
NUMBERS = 0x808A8A
NEXT_WORLD = 0x1C                  # World 2's first stage (features/world2.py)
# World 1: (stage id, its number, next stage). 1-6 is two duels (SB5 bosses $67 then $69), 1-7 SB5's $68.
CHAIN = [
    (0x0D, 1, 0x11),               # 1-1: SB5 1-1
    (0x11, 2, 0x18),               # 1-2: SB5 1-5
    (0x18, 3, 0x10),               # 1-3: SB5 1-12
    (0x10, 4, 0x17),               # 1-4: SB5 1-4 (the green tank)
    (0x17, 5, 0x67),               # 1-5: SB5 1-11 (the knights)
]
# 1-6: three duels in SB1 World 5's tournament arena (features/sb1_stages.py "sb1_5-1"), the rival = character
# RIVAL_CHAR (char5_sb6.png) in a column of its palette picture (0 = key colors): white, black, golden
RIVALS = [(0x67, 1), (0x69, 2), (0x6B, 20)]
RIVAL_CHAR = 5
RIVAL_OWN_ID = 0x5A                # column 1 = palette id $5A (features/bombers.py OWN_ID; char5 shares his)
# each rival's stats (asm/world1.asm rival_stats): hits taken to die, fire range, bombs, kick, SB5's AI level
# ($1D26: 0 = Battle's EASY, 1 NORMAL, 2 HARD, 3 SUPER; all EASY), speed (1 = the players' start, $00E0; each level more = one skate, + $20); no other ability (char
# 1's table gave SB5's mine bomb)
RIVAL_STATS = {0x67: (1, 1, 1, False, 0, 1), 0x69: (1, 2, 2, False, 0, 2), 0x6B: (3, 3, 3, True, 0, 3)}
# SB1's intro: the rival walks in from the stands' corridor (column 7) down to (7, INTRO_ROW), then the gate
# closes (asm/world1.asm intro_task). Its FF 7C op (type 04 script: FF 7C 03 x y n) puts it at (7, 1).
RIVAL_OPS = {0x67: 0xC71D1E, 0x69: 0xC71FC1, 0x6B: 0xC72294}
INTRO_ROW = 5
# SB1 World 5's items (its routine $C4:3523, table $C4:3553: one of 16 entries every 640 frames, under 32 on
# the field) as SB5 item ids (asm/world1.asm item_task). SB1 -> SB5 (SB5's pictures checked in Mesen): 1 bomb
# -> 2, 2 fire -> 1, 3 heart -> $14, 4 skate -> 3, 5 vest -> 7, 9 clock -> 8, $A full fire -> $0E, $B remote
# (red bomb) -> 4, $C kick -> $0B, $D punch -> $11 (boxing glove), $F skull -> $12
# the owner's choice: bomb up, fire up, skate, blue glove ($0C), red (boxing) glove ($11), kick ($0B), bomb pass
# ($05: a bomb with speed lines, SB1's bomb pass picture); bombs and fire twice as likely, as in SB1's table
ITEM_POOL = [0x02, 0x02, 0x01, 0x01, 0x03, 0x0C, 0x11, 0x0B, 0x05]
ITEM_EVERY = 640
ITEM_FIRST = 640                   # frames after the rival walked in
BG1_MAP = 0x3000                   # arena field: BG1 map at VRAM word $3000
STAGE_OPS = {0x6B: [(4, "stands blink"), (7, "rival walks in"), (6, "crowd animated")],
             0x67: [(7, "rival walks in"), (6, "crowd animated")], 0x69: [(7, "rival walks in"), (6, "crowd animated")], 0x68: [(5, "electric fence")], 0x10: [(6, "bumpers animated")],
             0x17: [(6, "hard block lights blink")],
             world2.MAGNET_STAGE: [(8, "magnets")], world2.GATE4_STAGE: [(9, "enemies hidden in soft blocks")],
             world2.STAGE5: [(10, "light switch")], world2.STAGE7: [(11, "Sun Mask")], **world3.STAGE_OPS}
BOSSES = [                         # (boss stage, its first portal root, next stage)
    (0x67, 0xC71BE3, 0x69),        # 1-6, first duel (white)
    (0x69, 0xC71F6D, 0x6B),        # 1-6, second duel (black)
    (0x6B, 0xC721AD, 0x68),        # 1-6, the Golden Bomber (the stands blink first)
    (0x68, 0xC71DC1, NEXT_WORLD),  # 1-7
]


# World map stage markers (docs/ROM_MAP.md "World map"): $C2:1070 = 3-byte pointers per zone to
# [x, y, stage, n]... + 00 00 00 00. Op $18 draws a flag (object $48, 8x8 at x, y - 9) per entry, op $19
# gives the stage of the entry whose box [x - 8, x + 12) x [y - 8, y + 12) holds the cursor ($103A, $103C),
# op $1A puts the cursor on a stage; the label is set 4 arrangement $1B + n - 1 ("- n"). START plays the
# marker's stage when it is the zone's first one, the last one played ($4DB2) or cleared ($7E:2900 bit
# stage + 3), as in SB5.
MARKER_ZONES = 0xC21070
# 1-1 .. 1-7 where assets/world_map/zone1_stages.png has its red digits (centre cx, cy in the picture): the
# flag is centred on the digit, screen line = picture line + 1 (features/world_map.py) -> x = cx - 4, y = cy + 6
MARKERS = [(64, 166), (113, 160), (167, 150), (175, 80), (119, 124), (63, 83), (119, 94)]
# SB5's boss marker on ZONE3 whose stage is World 1's now (1-6's $6B): taken out (ZONE2's markers are all replaced)
MARKERS_DROP = {}                  # (ZONE3's SB5 markers are all replaced by the World 3 Hall's: features/world3.py)


def markers(rb):
    stages = [s for s, _, _ in CHAIN] + [BOSSES[0][0], BOSSES[-1][0]]
    assert len(stages) == len(MARKERS)

    def table(zone):
        a = _p24(rb, MARKER_ZONES + 3 * zone)
        o = off(a)
        n = 0
        while any(rb.d[o + 4 * n:o + 4 * n + 3]):
            n += 1
        return a, [bytes(rb.d[o + 4 * k:o + 4 * k + 4]) for k in range(n)]

    # SB5's marker op ($C2:0EBD) loads the marker sheet (archive $16) through $C0:1F09, the entry that keeps a
    # width preset in $0AE4/$0AE5, but sets none: it took the last sprite load's (in 1-3, 6 columns from the
    # stage start), so the pause's RETURN TO WORLD MAP drew the open stages' flags (column 12) with stage tiles.
    # $C0:1F03 clears them first: the width is the archive's, as the script ops' loads ($C2:2721).
    rb.patch(0xC20F54, bytes.fromhex("22 09 1F C0"), bytes.fromhex("22 03 1F C0"),
             "world map markers: sheet width from the archive, not the last load's")
    at, old = table(0)
    new = b"".join(bytes([cx - 4, cy + 6, s, n]) for n, ((cx, cy), s) in enumerate(zip(MARKERS, stages), 1))
    size = 4 * len(old) + 4
    rb.patch(at, bytes(rb.d[off(at):off(at) + size]), (new + bytes(4)).ljust(size, b"\x00"),
             "World 1 map: markers 1-1..1-7 (x, y, stage, label n)")
    at, old = table(1)                 # World 2: its seven stages (the rest of SB5's zone 2 goes)
    new = b"".join(bytes([cx - 4, cy + 6, st, n]) for n, ((cx, cy), st) in
                   enumerate(zip(world2.MARKERS, world2.STAGES), 1))
    size = 4 * len(old) + 4
    rb.patch(at, bytes(rb.d[off(at):off(at) + size]), (new + bytes(4)).ljust(size, b"\x00"),
             "World 2 map: markers 2-1..2-7 (x, y, stage, label n)")
    at, old = table(world3.ZONE)       # the World 3 Hall: its portals (Unity's cursor point, the beam's base) and chip
    w3 = world3.markers()
    size = 4 * len(old) + 4
    if 4 * len(w3) + 4 > size:
        raise BuildError(f"World 3 Hall: {len(w3)} markers, ZONE3's table holds {len(old)}")
    new = b"".join(bytes([x, y, st, n]) for x, y, st, n in w3)
    rb.patch(at, bytes(rb.d[off(at):off(at) + size]), (new + bytes(4)).ljust(size, b"\x00"),
             "World 3 Hall (ZONE3): markers 3-1..3-8 (x, y, stage, label n)")
    for zone, drop in MARKERS_DROP.items():
        at, old = table(zone)
        keep = [e for e in old if e[2] not in drop]
        if len(keep) + len(drop) != len(old):
            raise BuildError(f"world map zone {zone + 1}: markers {drop} not found")
        rb.patch(at, b"".join(old), b"".join(keep).ljust(4 * len(old), b"\x00"),
                 f"world map ZONE{zone + 1}: without the markers of stages "
                 + ", ".join(f"${s:02X}" for s in drop) + " (World 1's now)")
    return [f"1-{n} ${s:02X} at ({cx - 4}, {cy + 6})" for n, ((cx, cy), s) in enumerate(zip(MARKERS, stages), 1)]


def _p24(rb, a):
    o = off(a)
    return rb.d[o] | rb.d[o + 1] << 8 | rb.d[o + 2] << 16


def _roots(rb, stage):
    rec = _p24(rb, MODE_TABLE + 3 * (stage - 1))
    roots, a = [], rec
    while _p24(rb, a):
        r = _p24(rb, a)
        entries, b = [], r
        while rb.d[off(b)]:
            entries.append((rb.d[off(b)], _p24(rb, b + 1)))
            b += 4
        roots.append((r, entries))
        a += 3
    return rec, roots


def _blink_table(rb, blink):
    """Rows of the stands' BG1 map words (arena map at VRAM word $3000, 32 wide; cell (c, r) at
    $3000 + 64r + 2c): every row as (address, left word, right word), the empty stands first, then the crowd."""
    rows = {0: [], 1: []}
    for c, r, crowd, empty in blink:
        for dy in range(2):
            a = BG1_MAP + 64 * r + 32 * dy + 2 * c
            rows[0].append(struct.pack("<HHH", a, empty[2 * dy], empty[2 * dy + 1]))
            rows[1].append(struct.pack("<HHH", a, crowd[2 * dy], crowd[2 * dy + 1]))
    data = b"".join(rows[0] + rows[1])
    return rb.alloc("bulk", data, f"World 1: 1-6's stands, BG1 map words (empty / crowd, {len(rows[0])} rows)"), len(rows[0])


def _gate_table(rb, gate):
    """The closed gate's BG1 map rows (address, left word, right word), as _blink_table's, then the open gate's
    (next_rival opens it again for the next duel)."""
    rows, rows_open = [], []
    for c, r, opened, closed in gate:
        for dy in range(2):
            a = BG1_MAP + 64 * r + 32 * dy + 2 * c
            rows.append(struct.pack("<HHH", a, closed[2 * dy], closed[2 * dy + 1]))
            rows_open.append(struct.pack("<HHH", a, opened[2 * dy], opened[2 * dy + 1]))
    return (rb.alloc("bulk", b"".join(rows + rows_open), f"World 1: 1-6's gate, BG1 map words ({len(rows)} rows closed, "
                     "then open)"), len(rows))


def code(rb, arena, anim_start=0, clown=None, portal_defs=None):
    """arena: features/sb1_stages.py's result for "sb1_5-1" (ext ids, blink and gate cells); anim_start: the
    animated fence's task start (asm/stage_anim.asm, 0 = none)."""
    from .. import asar
    blink, nrows = _blink_table(rb, arena["blink"])
    gate, grows = _gate_table(rb, arena["gate"])
    if blink >> 16 != gate >> 16 or not grows:
        raise BuildError("1-6: the stands' and the gate's tables must share a bank (and the gate must change)")
    region = rb.regions["bulk"]
    defs = {"ORG": f"${region.cursor:06X}", "KNIGHT_STAGE": f"${KNIGHT_STAGE:02X}",
            "W1ARC": f"${arena['ext']['arc']:06X}", "BLINK": f"${blink:06X}", "BLINKN": str(nrows),
            "GATE": f"${gate:06X}", "GATEN": str(grows), "RIVALCHAR": str(RIVAL_CHAR), "INTROY": f"${INTRO_ROW * 16:02X}",
            "ANIMSTART": f"${anim_start:06X}", "CLOWNSTART": f"${clown['start']:06X}", "SUNSTART": f"${clown['sun']:06X}", "VENPADS": f"${clown['venpads']:06X}", "SUN_TYPE": f"${sb1_enemies.KINDS['sunbody']['type']:02X}", "SUN_STAGE": f"${world2.STAGE7:02X}", "VEN_STAGE": f"${world3.VENUS['stage']:02X}", "VEN_TYPE": f"${sb1_enemies.KINDS['venusbody']['type']:02X}", "MAGSTART": f"${world2.SYMS['start']:06X}", "INTRO6": f"${world2.SYMS['intro6']:06X}",
            "GATESTART": f"${world2.SYMS['gate']:06X}", "GATESTAGE": f"${world2.MAGNET_STAGE:02X}",
            "RIDE": f"${poyo.RIDE:06X}", "GATESTAGE3": f"${world2.GATE3_STAGE:02X}", "GATESTAGE2": f"${world2.HATCH_STAGE:02X}", "GATESTART2": f"${world2.SYMS['hatch']:06X}",
            "BOILERKIND": f"${world2.boiler_kind(rb) & 0xFFFF:04X}",
            "HREQ": f"${world2.HATCH_REQ:06X}", "HMADE": f"${world2.HATCH_MADE:06X}", "GATEROW": f"${world2.GATE[1]:02X}",
            "GATESTAGE4": f"${world2.GATE4_STAGE:02X}", "GATEROW4": f"${world2.GATE4[1]:02X}",
            "HIDESTART": f"${sb1_enemies.SYMS['hide_start']:06X}", "LIGHTSTART": f"${world2.SYMS['light']:06X}",
            "GATESTAGE5": f"${world2.STAGE5:02X}", "GATESTAGE6": f"${world2.STAGE6:02X}", "GATEROW6": f"${world2.GATE6[1]:02X}",
            "CLOWNHIT": f"${clown['hit']:06X}", "CLOWNHOLD": f"${clown['hold']:06X}", "CLOWN_TYPE": f"${sb1_enemies.KINDS['clownbody']['type']:02X}"}
    defs.update(portal_defs or {"PORTALKIND": "0"})
    defs.update(world3.exit_defs(rb, int(portal_defs["GATEKIND"][1:], 16) if portal_defs else None))
    defs.update(W3PLAY=f"${world3.SYMS['w3_play']:06X}", W3EXIT=f"${world3.SYMS['w3_exit']:06X}",
                W3FIRST=f"${world3.FIRST:02X}", W3START=f"${world3.SYMS['w3s_start']:06X}",
                LAVAST=f"${world3.SECOND:02X}",
                **world3.lava_kinds(rb),
                W3OPEN=f"${world3.SYMS['w3s_open']:06X}",
                W3HALLSTART=f"${world3.SYMS['hall_start']:06X}", W3HALLPADS=f"${world3.SYMS['hall_pads']:06X}",
                W3HALLFIX=f"${world3.SYMS['hall_fix']:06X}", W3HALL=f"${world3.HALL:02X}", BOSSEND=str(world3.BOSS_END))
    pool = ITEM_POOL
    if os.environ.get("SB6_ITEMTEST"):             # research: SB5 item ids 1-$10 at random, two a second
        pool = list(range(1, 0x11))
        defs.update(ITEMEVERY="30", ITEMFIRST="30")
    else:
        defs.update(ITEMEVERY=str(ITEM_EVERY), ITEMFIRST=str(ITEM_FIRST))
    from . import crowd
    defs["CHEERCMD"] = f"${crowd.CMD:02X}"
    defs["ITEMPOOL"] = ",".join(f"${x:02X}" for x in pool)
    defs["ITEMLAST"] = f"${len(pool) - 1:02X}"
    for k, (stage, col) in enumerate(RIVALS):
        defs[f"RIVAL{k + 1}"] = f"${stage:02X}"
        defs[f"NEXT{k + 1}"] = f"${dict((b[0], b[2]) for b in BOSSES)[stage]:02X}"
        defs[f"PAL{k + 1}"] = f"${RIVAL_OWN_ID + col - 1:02X}"
        hits, fire, bombs, kick, level, speed = RIVAL_STATS[stage]
        defs[f"SPEED{k + 1}"] = f"${0xE0 + 0x20 * (speed - 1):04X}"
        defs[f"HP{k + 1}"] = str(hits - 1)
        defs[f"FIRE{k + 1}"] = str(fire)
        defs[f"BOMBS{k + 1}"] = str(bombs)
        defs[f"ABIL{k + 1}"] = "$02" if kick else "$00"
        defs[f"LEVEL{k + 1}"] = str(level)
    # 2-6's Magnet Bomber: the 4th rival (world2.MAGNET_*), drawn as the boss character (features/bombers.py BOSS_CHARS)
    from . import bombers
    if world2.MAGNET_RIVAL != RIVAL_CHAR:
        raise BuildError("world1: rival_pal gives every rival character RIVAL_CHAR's SB5 tables; 2-6's is MAGNET_RIVAL")
    boss = bombers.BOSS_INFO[min(bombers.BOSS_CHARS)]
    hits, fire, bombs, kick, level, speed = world2.MAGNET_STATS
    defs.update(RIVAL4=f"${world2.STAGE6:02X}", PAL4=f"${boss['pal_id']:02X}", SPEED4=f"${0xE0 + 0x20 * (speed - 1):04X}",
                HP4=str(hits - 1), FIRE4=str(fire), BOMBS4=str(bombs), LEVEL4=str(level),
                # kick + SB6's magnet bomb ($20: features/magnet.py; every bomb of seat 4 is one, aimed at the players)
                ABIL4=f"${(0x02 if kick else 0) | (0x20 if world2.MAGNET_BOMBS else 0):02X}",
                BOSSTAB=f"${boss['table']:06X}")
    # 3-7's Pretty Bomber uses rival 5. Slot 6 stays unused since Venus has her own engine.
    boss2 = bombers.BOSS_INFO.get(11)
    for k, stage in ((5, 0x31), (6, 0x32)):
        hits, fire, bombs, kick, level, speed = world3.BOSS3[stage]["stats"] if stage in world3.BOSS3 else (1, 1, 1, False, 0, 1)
        defs.update({f"RIVAL{k}": f"${stage:02X}", f"PAL{k}": f"${boss2['pal_id'] if boss2 else 1:02X}",
                     f"SPEED{k}": f"${0xE0 + 0x20 * (speed - 1):04X}", f"HP{k}": str(hits - 1), f"FIRE{k}": str(fire),
                     f"BOMBS{k}": str(bombs), f"LEVEL{k}": str(level),
                     f"ABIL{k}": "$40" if world3.BOSS3.get(stage, {}).get("search") else "$02" if kick else "$00"})
    extra = next(iter(bombers.EXTRA_CHARS))        # the character past SB5's ten (its cells' tables; boss_row)
    defs.update(XSEAT=f"${bombers.EXTRA_SEAT:06X}", XBASE=str(bombers.EXTRA_BASE), XTAB=f"${bombers.BOSS_TABLES[extra]:06X}")
    defs["BOSSTAB2"] = f"${boss2['table']:06X}" if boss2 else "$000000"
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world1.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "World 1: exit door op FF 1A F6, knights (asm/world1.asm)")
    k = syms["knight_hit"]
    rb.patch(0xC349EC, bytes.fromhex("B9 52 10 29 04"), bytes([0x5C, k & 0xFF, k >> 8 & 0xFF, k >> 16, 0xEA]),
             "enemy flame test: World 1's knights are not hurt from the front (asm/world1.asm knight_hit)")
    rb.patch(0xC3005C + 16 * (8 - 1) + 14, b"", bytes([KNIGHT_HP]),
             "enemy type $08 (knights, 1-5; SB5's stage $15 is out of the chain): hearts 4 -> 2")

    def jsl(name, n):
        a = syms[name]
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16]) + bytes([0xEA] * (n - 4))
    rb.patch(0xC01B0E, bytes.fromhex("A9 E3 85 C8 C2 20 BF 96 1C C0 85 C6"), jsl("arc_entry", 12),
             "archive loader: set 4 ids $F0+ = World 1's entries (asm/world1.asm arc_entry)")
    if "w1_kind" in syms:
        rb.patch(0xC226AF, bytes.fromhex("18 A5 B5 69 E0 85 C9 A5 B6 69 CD 85 CA"), jsl("w1_kind", 4) + bytes([0x80, 0x07]),
                 "object maker: World 1's portal kind (features/portal.py) while portal_task makes it "
                 "(asm/world1.asm w1_kind)")
    rb.patch(0xC43CD5, bytes.fromhex("AA BD 4E BB 18 69 07"), jsl("rival_pal", 7),
             f"rival set-up: 1-6's rivals = character {RIVAL_CHAR} in their palette (asm/world1.asm rival_pal)")
    rb.patch(0xC43D28, bytes.fromhex("B1 BD 9D 7A 16"), jsl("rival_stats", 5),
             "rival set-up: 1-6's rivals' hits, fire, bombs, speed, kick (asm/world1.asm rival_stats)")
    rb.patch(0xC00B54, bytes.fromhex("22 33 47 C0"), jsl("intro_pads", 4),
             "main loop, before the objects: 1-6's rival intro holds the pads (asm/world1.asm intro_pads)")
    for stage, at in RIVAL_OPS.items():
        rb.patch(at, bytes([0xFF, 0x7C, 0x03, 0x07, 0x03]), bytes([0xFF, 0x7C, 0x03, 0x07, 0x01]),
                 f"boss ${stage:02X}: the rival starts in the stands' corridor (7, 1) (asm/world1.asm intro_task)")
    rb.patch(0xC43A31, bytes.fromhex("BD C2 16 0A A8 C2 20 B9 66 BB 85 BD E2 20 A5 A8 38 FD 92 16 0A A8 B1 BD 85 AB C8 B1 BD 85 AC"),
             jsl("boss_row", 4) + bytes([0x80, 0x3A50 - 0x3A37]) + bytes([0xEA] * 25),
             "a seat's animation strip: 2-6's rival reads the Magnet Bomber's [sheet, row] table (asm/world1.asm boss_row)")
    # $C4:2DF8 (an animation over: JSR $4318, SB5's 'just stopped' stand pose) through a bank $C4 stub in SB5's freed mine
    # setup (features/magnet.py): jsl boss_stop / bcs + / jmp $4318 / + rts (2-6's Magnet Bomber loops its idle)
    st = syms["boss_stop"]
    stub = bytes([0x22, st & 0xFF, st >> 8 & 0xFF, st >> 16, 0xB0, 0x03, 0x4C, 0x18, 0x43, 0x60])
    at = rb.alloc("free_c4_mine", stub, "2-6: the Magnet Bomber's idle loops until its release (asm/world1.asm boss_stop)")
    if at >> 16 != 0xC4:
        raise BuildError("world1: boss_stop's stub must be in bank $C4")
    rb.patch(0xC42DF8, bytes.fromhex("20 18 43"), bytes([0x20, at & 0xFF, at >> 8 & 0xFF]),
             "an animation over: 2-6's Magnet Bomber plays its idle again before the release (asm/world1.asm boss_stop)")
    rb.patch(0xC43E10, bytes.fromhex("BD CA B9 F0 04 22 57 45 C5"), jsl("rival_item", 9),
             "rival death: its item ($C4:B9CA); in 1-6 only the Golden Bomber drops kick (asm/world1.asm rival_item)")
    # SB1: a rival bomber dies with the player's death sound (SB5 skipped it for CPU bombers, $101F); 1-6's
    # white and black mechas with SB1 World 5's crowd (features/crowd.py)
    rb.patch(0xC4367F, bytes.fromhex("BD 1F 10 D0 09 A9 03 EB A9 01 22 ED 0C C0"), jsl("rival_sfx", 14),
             "bomber death (Normal Game): the death sound for rivals too, the crowd for 1-6's first two "
             "(asm/world1.asm rival_sfx)")
    rb.patch(0xC53ADC, bytes.fromhex("AD 2F 10 8D 46 10"), jsl("stage_last", 6),
             "stage end: a cleared stage leaves the next one as the map's / save's stage $1046 "
             "(asm/world1.asm stage_last)")
    rb.patch(0xC049C8, bytes.fromhex("9F 00 29 7E"), jsl("save_flags", 4),
             "save load: flags 5/6 (title / demo: one player forced) never come back from a save "
             "(asm/world1.asm save_flags)")
    return syms


KNIGHT_HP = 2            # 1-5's knights: 2 hits (SB5: 4)
KNIGHT_STAGE = 0x17      # 1-5 (SB1's 6-4): its knights (enemy type $08) take no hit from the front
# enemies kept (stage: types; the other type 04 roots that place an enemy `A2 x y type` go): 1-5 = SB1's 6-4,
# its two knights only
KEEP_ENEMIES = {0x17: {0x08}}      # 1-5: SB1 6-4's knights (1-4: SB5's tanks are gone, sb1_enemies "horn")


# script ops left out (stage: {type: [op prefixes]}): 1-4 is SB1's 4-4 now (features/sb1_stages.py), without
# SB5's clouds (its type 06 script draws them on BG1 with FF 8D DA 04 / FF 8D DB 04, set 4 arrangements)
# 1-4: SB5's clouds on BG1 (FF 8D) and its decoration objects (FF DD, $C5:49A1: one of them, $C5:49D7, rewrites
# tiles $12C-$12F, where SB1's pillars turned into arches) and the clouds' BG1 scroll (FF 21 01 x y) and drift
# (FF 42 01 ...), color math (FF 26 41 02 12: BG1 + half the subscreen) and flame layer (FF 79 02: $0F61 =
# flames on BG2 over the field instead of BG1, the default 3 - $1B7C): its flames go on BG1 over the SB1 floor,
# scrolled as the field, as in 1-1 (features/explosions.py tiles())
DROP_OPS = {0x10: {0x06: [bytes.fromhex("FF 8D DA"), bytes.fromhex("FF 8D DB"), bytes.fromhex("FF DD"),
                          bytes.fromhex("FF 21 01"), bytes.fromhex("FF 42 01"), bytes.fromhex("FF 26"),
                          bytes.fromhex("FF 79")]},
            # 1-5: SB5's decoration objects of theme 5 (FF DF, $C5:4A94; $C5:4AB6 rewrites tiles $12C-$12F too)
            0x17: {0x06: [bytes.fromhex("FF DF")]},
            # 1-7: SB5's arena scatters 16 soft blocks (type 01 `10 10`, $0E1F -> $C5:0160); the SB1 4-8 arena
            # has none (its soft block picture is the floor: they were invisible)
            0x68: {0x01: [bytes([0x10])]},
            # 2-6 (SB5's toy stage 2-11 as Unity's room): SB5's springs (FF F3 7: on the walls of the smaller field) and
            # their animation (FF E3: it rewrote tiles the gate's stairs use)
            0x26: {0x06: [bytes.fromhex("FF F3"), bytes.fromhex("FF E3")]},
            # 2-7 (SB5's zone 3 boss arena): the same, and its fixed soft blocks (FF F1 list $10): Unity's room has none
            # and SB5's boss start FF 7B 04 (its two rival seats: seat 4 died at the start) is 1-7's FF 7B 02
            world2.STAGE7: {0x01: [bytes([0x10]), (bytes.fromhex("FF 7B 04"), bytes.fromhex("FF 7B 02"))],
                            0x04: [bytes.fromhex("FF F1")],
                            0x06: [bytes.fromhex("FF F3")]},    # (its springs, list 4: the field's outer ring)
            # 1-6's duels: the same 16 random soft blocks, drawn as the floor (SB1's tournament arena has none)
            0x67: {0x01: [bytes([0x10])]}, 0x69: {0x01: [bytes([0x10])]}, 0x6B: {0x01: [bytes([0x10])]},
            **world3.DROP_OPS}


def _drop_ops(rb, a, prefixes):
    """The script at a (to its 00) without the ops starting with one of the prefixes (or, for a (prefix,
    replacement) pair, with that op replaced: same length). Operand lengths: op n
    at $C2:0AF5+n-1, FF n at $C2:09D8+n-1, FE n at $C2:0AD7+n-1 (tools/scriptdis.py)."""
    out = bytearray()
    while True:
        op = rb.d[off(a)]
        if op == 0:
            return bytes(out + b"\x00")
        if op in (0xFE, 0xFF):
            sub = rb.d[off(a) + 1]
            ln = 2 + rb.d[off(0xC20AD7 if op == 0xFE else 0xC209D8) + sub - 1]
        else:
            ln = 1 + rb.d[off(0xC20AF5) + op - 1]
        b = bytes(rb.d[off(a):off(a) + ln])
        swap = [n for x, n in (p for p in prefixes if isinstance(p, tuple)) if b == x]
        if swap:
            out += swap[0]
        elif not any(b.startswith(x) for x in prefixes if not isinstance(x, tuple)):
            out += b
        a += ln


def shock_timing(rb):
    """3-6's lightning (SB5's FF F6, $C5:58FF) as Unity's Stage36RoomOneElectricityController: its Shock.mp3 (SFX $61 of the stage:
    sb1_music.water_entries; SB5's group 2 $62 needs a sound bank this song is not with), 1 s of lit conductors, 2 s of lightning,
    10-18 s apart (SB5: 0.4 s, 4 s, ~4 s)."""
    p = lambda a: bytes([a & 0xFF, a >> 8 & 0xFF, a >> 16])
    snd = rb.alloc(["music_fd", "sb1_f4", "free_cd_zone3"], bytes.fromhex("A9 61 8F 8C 01 00 6B"), "ZONE 3-12: the barrier's sound (lda #$61 : sta $00018C, game_sfx's !gs_pend)")
    # (its wait: $0CD7,x, SB5's count of the conductors' blinks, in steps of 8 frames: 75 + 0-63 of them; A = 0: now)
    rnd = rb.alloc(["music_fd", "sb1_f4", "free_cd_zone3"], bytes.fromhex("AD EB 0A 29 07 D0 20 BD D7 0C F0 0F C9 8C B0 0B 3A 9D D7 0C C9 00 D0 0F A9 00 6B"
                                         "22 C4 1D C0 29 3F 18 69 4B 9D D7 0C A9 01 6B"), "ZONE 3-12: a barrier's wait")
    rb.patch(0xC55977, bytes.fromhex("A9 02 EB A9 62 22 ED 0C C0"), b"\x22" + p(snd) + b"\xEA" * 5, "ZONE 3-12: barrier sound")
    rb.patch(0xC5596C, bytes.fromhex("22 C4 1D C0"), b"\x22" + p(rnd), "ZONE 3-12: barriers less often")
    rb.patch(0xC55983, bytes.fromhex("A9 03 9D D7 0C"), bytes.fromhex("A9 07 9D D7 0C"), "ZONE 3-12: conductors lit 1 s (7 x 8 frames)")
    rb.patch(0xC55A2C, bytes.fromhex("A9 F0 9D 5F 0C"), bytes.fromhex("A9 78 9D 5F 0C"), "ZONE 3-12: lightning 2 s")


def chain(rb):
    def p(a):
        return bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])

    pick = rb.alloc("bulk", bytes.fromhex("FF 1A F6 03 00"), "World 1 door: start the task that picks it")
    queue = rb.alloc("bulk", bytes.fromhex("FF 1A F6 01 00"), "World 1 door: queue the portal (clear)")
    touch = rb.alloc("bulk", bytes.fromhex("FF 1A F6 02 00"), "World 1 door: players on it")
    report = []
    for world, stage, num, nxt in [(1,) + c for c in CHAIN] + [(2,) + c for c in world2.CHAIN] + [(3,) + c for c in world3.CHAIN]:
        placed = (sb1_enemies.stage_enemies(stage) if world == 1 else world2.stage_enemies(stage) if world == 2
                  else world3.stage_enemies(stage))
        rec, roots = _roots(rb, stage)
        kept = []
        for r, entries in roots:
            if any(t == 0x0D for t, _ in entries):
                continue
            if placed is not None and any(t == 0x04 and rb.d[off(a)] == 0xA2 and rb.d[off(a) + 3]
                                                                   not in KEEP_ENEMIES.get(stage, ())
                                                                   for t, a in entries):
                continue                      # replaced below
            if stage in KEEP_ENEMIES and any(t == 0x04 and rb.d[off(a)] == 0xA2 and rb.d[off(a) + 3]
                                             not in KEEP_ENEMIES[stage] for t, a in entries):
                continue
            repl = DROP_OPS.get(stage, {})
            extra = ({2: world2.STAGE_ROOTS, 3: world3.STAGE_ROOTS}.get(world, {}).get(stage, [])
                     if any(t == 0x01 for t, _ in entries) else [])
            if any(t in repl for t, _ in entries) or extra:     # (2-6: a rival's type 08 in the first root, as SB5's
                ents = [(t, rb.alloc("bulk", _drop_ops(rb, a, repl[t]),        # boss records: SB5 finds it there)
                                     f"World 1: stage ${stage:02X} type {t:02X} script without some ops")
                         if t in repl else a) for t, a in entries]
                ents += [(t, rb.alloc("bulk", scr, f"World {world}: stage ${stage:02X} type {t:02X} script")) for t, scr in extra]
                r = rb.alloc("bulk", b"".join(bytes([t]) + p(a) for t, a in ents) + bytes(1),
                             f"World 1: stage ${stage:02X} root with new scripts")
            kept.append(r)
        if stage == 0x30:
            # Keep the original object scripts, timers, sound and hit detection.
            barriers = [r for r, es in _roots(rb, 0x36)[1] for t, a in es
                        if t == 6 and rb.d[off(a):off(a)+2] == b"\xff\xf6"]
            if len(barriers) != 3:
                raise BuildError("ZONE 3-12: missing shock barriers")
            kept.extend(barriers)
            shock_timing(rb)
        for n, what in STAGE_OPS.get(stage, []):     # 1-4's bumpers (n = 6): a type 04 root with FF 1A F6 n
            op = rb.alloc("bulk", bytes([0xFF, 0x1A, 0xF6, n, 0x00]), f"World 1: stage ${stage:02X} {what} (op)")
            kept.append(rb.alloc("bulk", bytes([0x04]) + p(op) + bytes(1), f"World 1: stage ${stage:02X} {what} (root)"))
        for k, scr in enumerate(placed or []):
            sa = rb.alloc("bulk", scr, f"World {world}: stage ${stage:02X} enemy {k}")
            kept.append(rb.alloc("bulk", bytes([0x04]) + p(sa) + bytes(1), f"World {world}: stage ${stage:02X} enemy root {k}"))
        exit_ = rb.alloc("bulk", world3.EXIT if world == 3 else bytes([0x0F, nxt, 0x00]),
                         f"World {world} door: stage ${stage:02X} -> " + ("the World 3 Hall" if world == 3 else f"${nxt:02X}"))
        if world == 3 and stage in world3.BOSS3:     # 3-7: the rival's death ends it (boss_end)
            bend = rb.alloc("bulk", bytes.fromhex("FF 1A F6 10 00"), f"World 3: stage ${stage:02X} its rival dead -> the Hall")
            door = rb.alloc("bulk", bytes([0x04]) + p(bend) + b"\x00", f"World 3: stage ${stage:02X} boss_end root")
        else:
            door = rb.alloc("bulk", bytes([0x04]) + p(pick) + bytes([0x0D]) + p(queue) + bytes([0x0B]) + p(exit_)
                            + bytes([0x0C]) + p(touch) + b"\x00", f"World 1 door root, stage ${stage:02X}")
        new = rb.alloc("bulk", b"".join(p(r) for r in kept + [door]) + b"\x00\x00\x00",
                       f"World 1: stage ${stage:02X} record ({world}-{num}, door -> ${nxt:02X})")
        rb.patch(MODE_TABLE + 3 * (stage - 1), p(rec), p(new), f"World {world}: stage ${stage:02X} = {world}-{num}")
        o = off(NUMBERS + 2 * stage)
        old = bytes(rb.d[o:o + 2])
        word = 1000 * world + num
        rb.patch(NUMBERS + 2 * stage, old, bytes([word & 0xFF, word >> 8]), f"World {world}: stage ${stage:02X} shows {world}-{num:02d}")
        report.append(f"{world}-{num} = ${stage:02X}")
    for stage, root, nxt in BOSSES + world2.BOSSES + world3.BOSSES:
        rec, roots = _roots(rb, stage)
        portal = [e for r, e in roots if r == root]
        if not portal:
            raise BuildError(f"boss ${stage:02X}: root ${root:06X} not in its record")
        kept = [r for r, entries in roots if r == root or not any(t == 0x0D for t, _ in entries)]
        if sb1_enemies.stage_enemies(stage) is not None:     # the boss is an SB1 enemy: no SB5 rival
            kept = [r for r in kept if not any(t == 0x04 and (bytes(rb.d[off(a):off(a) + 2]) == bytes([0xFF, 0x7C]) or
                                                              stage == world3.VENUS["stage"] and rb.d[off(a)] == 0xA2)
                                               for t, a in dict(roots)[r])]     # (3-8: SB5's enemies A2 x y $30 out too)
            for k, scr in enumerate(sb1_enemies.stage_enemies(stage)):
                sa = rb.alloc("bulk", scr, f"World 1: boss ${stage:02X} SB1 enemy {k}")
                kept.append(rb.alloc("bulk", bytes([0x04]) + p(sa) + bytes(1), f"World 1: boss ${stage:02X} enemy root {k}"))
        repl = DROP_OPS.get(stage, {})
        for i, r in enumerate(kept):
            entries = dict(roots).get(r)
            if entries and any(t in repl for t, _ in entries):
                ents = [(t, rb.alloc("bulk", _drop_ops(rb, a, repl[t]),
                                     f"World 1: boss ${stage:02X} type {t:02X} script without some ops")
                         if t in repl else a) for t, a in entries]
                kept[i] = rb.alloc("bulk", b"".join(bytes([t]) + p(a) for t, a in ents) + bytes(1),
                                   f"World 1: boss ${stage:02X} root with new scripts")
        if stage == 0x30:
            # Keep the original object scripts, timers, sound and hit detection.
            barriers = [r for r, es in _roots(rb, 0x36)[1] for t, a in es
                        if t == 6 and rb.d[off(a):off(a)+2] == b"\xff\xf6"]
            if len(barriers) != 3:
                raise BuildError("ZONE 3-12: missing shock barriers")
            kept.extend(barriers)
            shock_timing(rb)
        for n, what in STAGE_OPS.get(stage, []):     # 1-6's stands (4) / intro (7), 1-7's fence (5): FF 1A F6 n
            op = rb.alloc("bulk", bytes([0xFF, 0x1A, 0xF6, n, 0x00]), f"World 1: stage ${stage:02X} {what} (op)")
            kept.append(rb.alloc("bulk", bytes([0x04]) + p(op) + bytes(1), f"World 1: stage ${stage:02X} {what} (root)"))
        if sb1_enemies.stage_enemies(stage) is not None:     # no portal, no door: the boss's own routine
            kept = [r for r in kept if r != root]               # ends the stage into nxt (sb1_enemies CNEXT)
            new = rb.alloc("bulk", b"".join(p(r) for r in kept) + bytes(3),
                           f"World 1: boss ${stage:02X} record (SB1 enemy boss, no door; -> ${nxt:02X} by its routine)")
            rb.patch(MODE_TABLE + 3 * (stage - 1), p(rec), p(new), f"World 1: boss ${stage:02X} = SB1 enemy boss")
            report.append(f"boss ${stage:02X} -> ${nxt:02X}")
            continue
        exit_ = dict(portal[0])[0x0B]
        o = off(exit_)
        if rb.d[o] != 0x0F:
            raise BuildError(f"boss ${stage:02X}: exit script at ${exit_:06X} is not 0F dest")
        rb.patch(exit_, bytes(rb.d[o:o + 3]), bytes([0x0F, nxt, 0x00]), f"World 1: boss ${stage:02X} exit -> ${nxt:02X}")
        new = rb.alloc("bulk", b"".join(p(r) for r in kept) + b"\x00\x00\x00",
                       f"World 1: boss ${stage:02X} record (one exit -> ${nxt:02X})")
        rb.patch(MODE_TABLE + 3 * (stage - 1), p(rec), p(new), f"World 1: boss ${stage:02X} has one exit")
        report.append(f"boss ${stage:02X} -> ${nxt:02X}")
    return report
