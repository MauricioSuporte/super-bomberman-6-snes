"""World 1 stages drawn like Super Bomberman 1's (1-4 = SB1 4-4, 1-5 = SB1 6-4).

SB5 draws a stage's field on BG2 from (op `0A map theme` of the stage record's type 02 script, $C2:0BED):

  * map: 16 x 13 metatile ids (row 13 = 0), LZ; map m = the first 24-bit pointer of the list that the
    3 bytes at $D0:A000 + 3*(m-1) point to;
  * theme: metatile table (word at $D0:0000 + 2*(t-1), bank $D0: 4 BG2 tilemap words TL TR BL BR per id)
    and collision table (word at $D0:8000 + 2*(t-1): $80 wall, $30 soft block, $00 floor per id). Id 2 is
    the soft block the stage scatters at random; a burnt soft block shows the map's own id again;
  * tiles: set 4 archive n (`27 n`, LZ, BG tiles $100+); burning soft block = tiles $116-$129 in palette 3
    (5 frames of 4 tiles, $126 first), flames are common tiles $050-$07B in palette 2;
  * palette: set 4 palette n (`2A n`, bank $81: CGRAM $20 + 80 colors = BG palettes 2-6; 2 holds the
    flames' colors).

The SB1 pictures (assets/stages/<name>_field.png 17 x 13 cells, _soft.png; tools/sb1_stage_assets.py) become a
new map, metatile/collision table, archive and palette for the theme of the stage (theme 2: SB5 stages $0F /
$10, theme 5: $15-$17; only $10 and $17 are still played): SB5 column c = SB1 column c + 1 (SB1's walls are 2
cells wide, SB5's 1 + an outer column 15). Palettes 4-6 take SB1's colors, palette 3 the burning frames (made
from SB1's soft block), palette 2 stays SB5's (flames).
"""
import os
import struct

import numpy as np
from PIL import Image

from .. import lz
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import explosions, world2
from .world_map import _fit, _dist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "stages")

# stage name: SB5 stage, theme, map, set 4 archive / palette (gfx; or arc / pal written from the stage's own
# src_arc / src_pal); new_theme: the theme's tables are new ones in bank $D0 (a freed theme id); script: the
# stage's type 02 script bytes rewritten to name them
STAGES = {
    # soft_anim: the soft block's pictures (16 x 16 each, the first = _soft.png) shown anim_hold frames each,
    # in a loop (SB1 4-4's bumpers: 5 pictures, 3 frames; from SB1's VRAM, tiles 2/3/$12/$13)
    "sb1_4-4": dict(stage=0x10, theme=2, map=4, gfx=2, soft_anim="sb1_4-4_soft_anim", anim_hold=3, wrap=True),
    # anim: the field's other pictures in order (field = the first), anim_hold frames each. SB1 6-4's hard blocks:
    # the red light off 16 frames, lit 32 (SB1's VRAM, tiles $14/$15); wrap: see _pic
    "sb1_6-4": dict(stage=0x17, theme=5, map=0x0B, gfx=5, anim=["sb1_6-4_lit", "sb1_6-4_lit"], anim_hold=16,
                    wrap=True),
    # 1-7 (SB5 boss arena $68: theme $27, archive $1F and palette $1B shared with the other arenas, map $8F its
    # own) gets SB1's 4-8 arena in theme 4 (free: its room serves theme 5 above), set 4 archive / palette 4
    # 1-6 = SB1 World 5's tournament arena (tools/sb1_stage_assets.py --raw: 5-1 with its corridor open), SB1
    # 5-8's stone stands as the alternate picture (asm/world1.asm blinks them before the Golden Bomber), the
    # corridor's gate closed as in SB1 once the rival walked in (gate: cells written by the intro task); ids
    # past SB5's (theme $28 is named by no script; archive / palette $F0 through arc_entry / pal_lookup);
    # stages $67/$69/$6B (white, black, golden bomber) all draw map $8E
    "sb1_5-1": dict(stage=0x67, theme=0x28, map=0x8E, arc=0xF0, pal=0xF0, src_arc=0x1F, src_pal=0x1B,
                    new_theme=True, ext=True, rows=(3, 11), alt="sb1_5-8", gate="sb1_5-1_closed", wrap=True,
                    # the crowd: SB1 swaps 4 blocks of tiles between 2 pictures, each at its own pace (16, 24 and
                    # 19 frames; its VRAM, tiles $20-$27 / $30-$37: frames 1400-2400 of 5-1)
                    anim_groups=[("sb1_5-1_crowda", 16), ("sb1_5-1_crowdb", 24), ("sb1_5-1_crowdc", 19)],
                    anim_stages=(0x67, 0x69, 0x6B),
                    scripts=[(0xC71BB1, "2A 1B 27 1F 0B 27 0C 8E", "2A F0 27 F0 0B 28 0C 8E"),
                             (0xC71F3B, "2A 1C 27 1F 0B 27 0C 90", "2A F0 27 F0 0B 28 0C 8E"),
                             (0xC72178, "2A 1B 27 1F 0B 27 0C 92", "2A F0 27 F0 0B 28 0C 8E")]),
    "sb1_4-8": dict(anim="sb1_4-8_shock", anim_hold=2, stage=0x68, theme=4, map=0x8F, arc=4, pal=4, src_arc=0x1F, src_pal=0x1B, new_theme=True,
                    script=(0xC71D8F, "2A 1B 27 1F 0B 27 0C 8F", "2A 04 27 04 0B 04 0C 8F")),
    # 2-5 (stage $25, SB5's 2-10: map $19 its own): SB2 5-4's 13 x 11 drawn with SB6 Unity's 2-5 tiles (tools/unity_stage25.py).
    # Its theme / archive / palette ids are past SB5's: theme EXT_THEME (tables named by asm/world2.asm w2_theme), archive and
    # palette id $F5 after the kicked blocks' (ext_late: entries appended to the World 1 ids, arc_entry / pal_lookup); its
    # base tiles / palette layout = 1-4's (archive / palette 2: the stage's BG palettes 2-6)
    # Its exit (world2.GATE5: the gate's flanks and opening are walls), light switch and fragile floor (collision $40: SB5's
    # scatter puts no soft block there, as on 3-11's igloo) and their other pictures (variants: name, collision or None =
    # the cell's own; world2 reads their metatile ids)
    "sb6_2-5": dict(stage=0x25, theme=0x2C, map=0x19, arc=0xF5, pal=0xF5, src_arc=2, src_pal=2, ext_late=True, wrap=True,
                    script=(0xC62DDB, "2A 09 27 09 0A 19 0A", "2A F5 27 F5 0A 19 2C"),
                    coll={**{(world2.GATE5[0] + d, world2.GATE5[1]): 0x80 for d in (-1, 0, 1)},
                          **{c: 0x40 for c in [world2.SWITCH5] + world2.FRAGILE5}},
                    variants=[("sb6_2-5_lit", None), ("sb6_2-5_crack", None), ("sb6_2-5_hole", 0x80)]
                    + [(f"sb6_2-5_gate{k}", None) for k in range(1, world2.GATE5_PICS + 1)]),
    # 2-6 (stage $26, SB5's 2-11: map $1A its own): SB6 Unity's Stage_2-6 top room (tools/unity_stage26.py), a field of rows 3-11;
    # theme $2D past SB5's (w2_theme), archive / palette $F6 after 2-5's; its gate's pictures as 2-5's (world2.GATE6); the
    # rings are soft blocks of FF F1's list (world2.RINGS6), the floor under them Unity's empty socket
    "sb6_2-6": dict(stage=0x26, theme=0x2D, map=0x1A, arc=0xF6, pal=0xF6, src_arc=2, src_pal=2, ext_late=True, wrap=True,
                    rows=(3, 11), script=(0xC62EBC, "2A 09 27 09 0A 1A 0A", "2A F6 27 F6 0A 1A 2D"),
                    variants=[(f"sb6_2-6_gate{k}", None) for k in range(1, world2.GATE5_PICS + 1)]),
    # 2-7 (SB5's zone 3 boss arena $6A: 1-7's arena, map $91 its own): SB6 Unity's Stage_2-7 (tools/unity_stage27.py), the Sun
    # Mask's room; theme 9, archive $13 and palette $12 (ids no played stage names any more) in new tables, as 1-7's; no soft
    # block (its random ones are dropped: features/world1.py DROP_OPS); BG palettes 3 and 6 are the Sun Mask's (asm/sunmask.asm):
    # its colors are BG palettes 2-5 only, over SB5's palette $12 (bank $81 is full)
    "sb6_2-7": dict(stage=0x6A, theme=0x09, map=0x91, arc=0x13, pal=0x12, src_arc=0x1F, src_pal=0x1B, new_theme=True,
                    pal_rows=6, pal_inplace=True, flames_only=True,
                    script=(0xC7202C, "2A 1B 27 1F 0B 27 0C 91", "2A 12 27 13 0B 09 0C 91")),
}
EXT_THEME = 0x2C               # SB5's themes are 1-$2B (word table $D0:0000): an id past them is world2.asm's w2_theme
EXT_LATE = []                  # ext_late stages' [id, archive entry, palette data] (apply: after the kicked blocks)
SPARE_THEMES = (4,)            # theme 4 (SB5 stages $13 / $14, not played): its tables can hold a bigger theme
SOFT_ID = 2
PALS = (4, 5, 6)                # SB1 colors
BURN_PAL = 3
FLAME_FLOOR = explosions.FLOOR  # palette 2 entries of the floor around the flames (tiles $010-$07F)
FLAME_VRAM = explosions.FLAME_VRAM   # SB6's flame tiles (features/explosions.py): see-through, fire in FIRE
BURN_TILES = range(0x16, 0x2A)  # archive tile indices of the 5 burning frames ($116-$129)
BURN_FIRST = 0x26               # first frame shown; then $22, $1E, $1A, $16
N_TILES = 0xB0                  # archive tiles $100-$1AF (theme 2's size; VRAM up to $3600 is the stage's)


def _w(rb, a):
    return rb.d[off(a)] | rb.d[off(a) + 1] << 8


def _p24(rb, a):
    return _w(rb, a) | rb.d[off(a) + 2] << 16


def _bgr(rgb):
    r, g, b = (int(x) >> 3 for x in rgb)
    return r | g << 5 | b << 10


def _rgb555(path):
    a = np.asarray(Image.open(path).convert("RGB"))
    return (a[..., 0].astype(np.int32) >> 3) | (a[..., 1].astype(np.int32) >> 3) << 5 | \
        (a[..., 2].astype(np.int32) >> 3) << 10


def _decode_4bpp(b):
    t = np.zeros((8, 8), np.int32)
    for y in range(8):
        for p in range(4):
            v = b[(2 * y if p < 2 else 16 + 2 * y) + (p & 1)]
            for x in range(8):
                t[y, x] |= ((v >> (7 - x)) & 1) << p
    return t


def _flame_tiles(fcell, fcols):
    """SB6's flame tiles drawn over the arena's own floor: the pixels around the fire take the floor cell's
    pixel at the same place (tile n sits in quadrant n & 3 of its cell: TL TR BL BR, never flipped), in palette 2
    entries FLAME_FLOOR.start + fcols.index(color)."""
    idx = np.vectorize(lambda c: FLAME_FLOOR.start + fcols.index(c))(fcell)
    return explosions.tiles(floor=idx)


def _field(name):
    f = _rgb555(os.path.join(ASSETS, name + "_field.png"))
    if f.shape != (13 * 16, 17 * 16):
        raise BuildError(f"{name}: the field must be 17 x 13 cells")
    return f


def _pic(img, r, c, wrap):
    """SB5 cell (c, r) = SB1 cell (c + 1, r). wrap: SB5 shows BG2 8 pixels to the right (screen x 0-7 = the
    right half of column 15, wrapped around): column 15's right half takes SB1 column 0's right half, the
    outer left wall next to column 0 (it is seen nowhere else)."""
    cell = img[r * 16:r * 16 + 16, (c + 1) * 16:(c + 1) * 16 + 16]
    if wrap and c == 15:
        cell = np.concatenate([cell[:, :8], img[r * 16:r * 16 + 16, 8:16]], axis=1)
    return cell


def _cells(name):
    field = np.asarray(Image.open(os.path.join(ASSETS, name + "_field.png")).convert("RGB"))
    soft = np.asarray(Image.open(os.path.join(ASSETS, name + "_soft.png")).convert("RGB"))
    if field.shape[:2] != (13 * 16, 17 * 16) or soft.shape[:2] != (16, 16):
        raise BuildError(f"{name}: the field must be 17 x 13 cells, the soft block 16 x 16")
    f = (field[..., 0].astype(np.int32) >> 3) | (field[..., 1].astype(np.int32) >> 3) << 5 | \
        (field[..., 2].astype(np.int32) >> 3) << 10
    s = (soft[..., 0].astype(np.int32) >> 3) | (soft[..., 1].astype(np.int32) >> 3) << 5 | \
        (soft[..., 2].astype(np.int32) >> 3) << 10
    return f, s


def _burn_frames(soft):
    """5 frames (first shown first) of the soft block burning: fire colors eat it from the edges."""
    rng = np.random.RandomState(7)
    noise = rng.rand(16, 16)
    yy, xx = np.mgrid[0:16, 0:16]
    edge = np.minimum(np.minimum(xx, 15 - xx), np.minimum(yy, 15 - yy)) / 7.5   # 0 at the edge, 1 inside
    fire = [0x001F, 0x00BF, 0x017F, 0x027F, 0x03FF, 0x0010]       # red .. yellow, dark red (BGR15)
    frames = []
    for k in range(5):
        t = (k + 1) / 6.0
        fr = soft.copy()
        burnt = (noise * 0.5 + (1 - edge) * 0.5) < t * 1.1
        gone = (noise * 0.5 + (1 - edge) * 0.5) < t * 0.75
        fr[burnt] = np.array(fire)[((noise[burnt] * 6).astype(int) + k) % 5]
        fr[gone] = -1
        frames.append(fr)
    return frames


def _palettes(tiles8, cap=15, most=3):
    sets = [set(t[t >= 0].tolist()) for t in tiles8]
    pals, where = _fit(sets, cap=cap, most=most)
    return [sorted(p) for p in pals], where


def _index(t, pal):
    lut = {c: i + 1 for i, c in enumerate(pal)}
    out = np.zeros((8, 8), np.uint8)
    approx = 0
    for y in range(8):
        for x in range(8):
            c = int(t[y, x])
            if c < 0:
                continue
            if c not in lut:
                approx += 1
                c = min(pal, key=lambda d: _dist(c, d))
            out[y, x] = lut[c]
    return out, approx


def _split(cell):
    return [cell[0:8, 0:8], cell[0:8, 8:16], cell[8:16, 0:8], cell[8:16, 8:16]]


class _Tiles:
    """Archive tiles with flip-aware dedup into the free slots."""

    def __init__(self, base, free):
        self.data = bytearray(base)
        self.free = list(free)
        self.known = {}

    def add(self, idx):
        for hf in (False, True):
            for vf in (False, True):
                t = idx[:, ::-1] if hf else idx
                t = t[::-1, :] if vf else t
                k = encode_4bpp(t)
                if k in self.known:
                    return self.known[k], hf, vf
        if not self.free:
            raise BuildError("SB1 stage: no free tile slot left in the archive")
        n = self.free.pop(0)
        enc = encode_4bpp(idx)
        self.data[32 * n:32 * n + 32] = enc
        self.known[enc] = n
        return n, False, False


def build(rb, name, spec):
    field, soft = _cells(name)
    th, mp = spec["theme"], spec["map"]
    gfx = spec.get("arc", spec.get("gfx"))
    pal_id = spec.get("pal", gfx)
    src_arc, src_pal = spec.get("src_arc", gfx), spec.get("src_pal", pal_id)
    # ---- metatiles: SB5 columns 0-15 = SB1 columns 1-16 ----
    ids, cells, coll = {}, [], []
    grid = np.zeros((14, 16), np.uint8)
    next_id = [1]

    def new_id():
        while next_id[0] == SOFT_ID:
            next_id[0] += 1
        i = next_id[0]
        next_id[0] += 1
        return i

    top, bottom = spec.get("rows", (1, 11))
    alt = _field(spec["alt"]) if "alt" in spec else None
    wrap = spec.get("wrap", False)
    blink = []                      # (column, row, metatile id, id in the alternate picture)
    gate = _field(spec["gate"]) if "gate" in spec else None
    gates = []                      # (column, row, metatile id, id in the gate's picture)

    # animations: (the field's other pictures, frames each is held); `anim` (one name, SB1 4-8's fence, or a
    # list) is one, `anim_groups` several running side by side (SB1 World 5's crowd: blocks of their own pace)
    groups = spec.get("anim_groups") or ([(spec["anim"], spec["anim_hold"])] if spec.get("anim") else [])
    groups = [([_field(a) for a in ([g] if isinstance(g, str) else g)], hold) for g, hold in groups]
    second = {}                     # metatile id -> (animation, its cells in that animation's other frames)

    def meta(cell, col, cell1=None):
        key = (cell.tobytes(), col, None if cell1 is None else (cell1[0], tuple(x.tobytes() for x in cell1[1])))
        if key not in ids:
            ids[key] = new_id()
            cells.append((ids[key], cell, col))
            if cell1 is not None:
                second[ids[key]] = list(cell1)
        return ids[key]

    floors, fcells, colls = {}, {}, {}
    for r in range(13):
        for c in range(16):
            cell = _pic(field, r, c, wrap)
            inner = 1 <= c <= 13 and top <= r <= bottom
            hard = inner and c % 2 == 0 and r % 2 == 0
            col = 0x00 if inner and not hard else 0x80
            col = spec.get("coll", {}).get((c, r), col)
            colls[(c, r)] = col
            if col == 0:
                for v in cell.reshape(-1).tolist():
                    floors[v] = floors.get(v, 0) + 1
                fcells[cell.tobytes()] = fcells.get(cell.tobytes(), 0) + 1
            cell1 = None
            for gi, (pics, _) in enumerate(groups):
                other = [_pic(a, r, c, wrap) for a in pics]
                if not all((x == cell).all() for x in other):
                    if cell1 is not None:
                        raise BuildError(f"{name}: cell ({c}, {r}) changes in two animations")
                    cell1 = (gi, other)
            grid[r, c] = meta(cell, col, cell1)
            if alt is not None:
                other = _pic(alt, r, c, wrap)
                if (other != cell).any():
                    blink.append((c, r, int(grid[r, c]), meta(other, col)))
            if gate is not None:
                other = _pic(gate, r, c, wrap)
                if (other != cell).any():
                    gates.append((c, r, int(grid[r, c]), meta(other, col)))
    variants = {}                   # name -> {(column, row): metatile id of its picture there}
    for vname, vcol in spec.get("variants", []):
        vpic, got = _field(vname), {}
        for r in range(13):
            for c in range(16):
                other = _pic(vpic, r, c, wrap)
                if (other != _pic(field, r, c, wrap)).any():
                    got[(c, r)] = meta(other, colls[(c, r)] if vcol is None else vcol)
        if not got:
            raise BuildError(f"{name}: {vname} is the field itself")
        variants[vname] = got
    cells.append((SOFT_ID, soft, 0x30))
    if "soft_anim" in spec:
        if groups:
            raise BuildError(f"{name}: one animation per stage")
        groups = [(None, spec["anim_hold"])]
        strip = _rgb555(os.path.join(ASSETS, spec["soft_anim"] + ".png"))
        if strip.shape[0] != 16 or strip.shape[1] % 16 or not (strip[:, :16] == soft).all():
            raise BuildError(f"{name}: {spec['soft_anim']}.png must be 16 x 16 pictures, the first = the soft block")
        second[SOFT_ID] = (0, [strip[:, x:x + 16] for x in range(16, strip.shape[1], 16)])
    floor = max(floors, key=floors.get)
    count = max(i for i, _, _ in cells) + 1
    # ---- palettes and tiles ----
    tiles8 = [np.concatenate([t] + [_split(c)[q] for c in second[i][1]]) if i in second else t for i, cell, _ in cells
              for q, t in enumerate(_split(cell))]
    pals, where = _palettes(tiles8)
    if len(pals) > len(PALS):
        raise BuildError(f"{name}: {len(pals)} palettes needed")
    entry = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (gfx - 1)
    sentry = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (src_arc - 1)
    src, size = _p24(rb, sentry + 4), _w(rb, sentry + 2)
    base, _ = lz.decompress(bytes(rb.d[off(src):off(src) + 0x4000]), size)
    n_tiles = N_TILES if "src_arc" not in spec else size // 32      # an arena keeps its archive's size
    base = bytearray(base[:32 * n_tiles]) + bytes(max(0, 32 * n_tiles - len(base)))
    free = [n for n in range(1, n_tiles) if n not in BURN_TILES]
    tiles = _Tiles(base, free)
    table = bytearray(8 * count)
    approx = 0
    pairs, frame1 = {}, {}          # animated tiles: (animation, frame 0, other frames...) -> slot;
                                    # animation -> {slot -> the others' tiles}

    def flip(t, hf, vf):
        t = t[:, ::-1] if hf else t
        return t[::-1, :] if vf else t

    def add_pair(g, idx, others):
        for hf in (False, True):
            for vf in (False, True):
                k = (g,) + tuple(encode_4bpp(flip(x, hf, vf)) for x in [idx] + others)
                if k in pairs:
                    return pairs[k], hf, vf
        if not tiles.free:
            raise BuildError(f"{name}: no free tile slot left for the animation")
        n = tiles.free.pop()        # from the archive's end: one block of slots per animation
        tiles.data[32 * n:32 * n + 32] = encode_4bpp(idx)
        frame1.setdefault(g, {})[n] = [encode_4bpp(x) for x in others]
        pairs[(g,) + tuple(encode_4bpp(x) for x in [idx] + others)] = n
        return n, False, False

    for animated in [None] + list(range(len(groups))):     # still tiles, then each animation's block
        for k, (i, cell, _) in enumerate(cells):
            if (second[i][0] if i in second else None) != animated:
                continue
            for q, t in enumerate(_split(cell)):
                p = where[4 * k + q]
                idx, a = _index(t, pals[p])
                approx += a
                if animated is not None:
                    others = []
                    for c in second[i][1]:
                        x, a = _index(_split(c)[q], pals[p])
                        approx += a
                        others.append(x)
                    n, hf, vf = add_pair(animated, idx, others)
                else:
                    n, hf, vf = tiles.add(idx)
                word = (0x100 + n) | PALS[p] << 10 | (0x4000 if hf else 0) | (0x8000 if vf else 0)
                table[8 * i + 2 * q:8 * i + 2 * q + 2] = struct.pack("<H", word)
    # burning frames (palette 3)
    burn = os.path.join(ASSETS, name + "_burn.png")       # SB1's own pictures (5 of its 6, from its VRAM)
    if os.path.exists(burn):
        strip = _rgb555(burn)
        if strip.shape != (16, 80):
            raise BuildError(f"{name}_burn.png must be 5 pictures of 16 x 16")
        frames = [strip[:, 16 * k:16 * k + 16] for k in range(5)]
    else:
        frames = _burn_frames(soft)
    bset = set()
    for fr in frames:
        bset |= set(fr[fr >= 0].tolist())
    bpal = sorted(bset)
    if len(bpal) > 15:
        bpal = _palettes([fr for fr in frames], cap=15, most=1)[0][0]
    for k, fr in enumerate(frames):
        first = BURN_FIRST - 4 * k
        for q, t in enumerate(_split(fr)):
            idx, a = _index(t, bpal)
            tiles.data[32 * (first + q):32 * (first + q) + 32] = encode_4bpp(idx)
    used = n_tiles - 1 - len(BURN_TILES) - len(tiles.free)
    shock = []                      # per animation: every frame of its block (VRAM: BG tiles $100+ at word $1000)
    for g in sorted(frame1):
        f1 = frame1[g]
        lo, hi = min(f1), max(f1)
        if hi - lo + 1 != len(f1):
            raise BuildError(f"{name}: animation {g}'s tiles are not one block")
        f0 = bytes(tiles.data[32 * lo:32 * hi + 32])
        frames_ = [f0]
        for k in range(len(next(iter(f1.values())))):
            fk = bytearray(f0)
            for n, encs in f1.items():
                fk[32 * (n - lo):32 * (n - lo) + 32] = encs[k]
            frames_.append(bytes(fk))
        shock.append(dict(vram=0x1000 + 16 * lo, frames=frames_, tiles=len(f1), hold=groups[g][1]))
    if spec.get("flames_only") and not shock:    # no animation, only the flames over its floor (the task sends them):
        shock.append(dict(vram=0x1000 + 16, frames=[bytes(tiles.data[32:64])], tiles=1, hold=255))   # (tile 1 as is)
    # ---- archive ----
    packed = lz.compress(bytes(tiles.data))
    a = rb.alloc([r for r in ("free_cd_stage2", "free_cd_stage45", "free_c9_sheets", "free_c8_sheets", "obj_f9",
                              "obj_f8", "bulk") if r in rb.regions], packed,
                 f"{name}: BG tiles (set 4 archive {gfx:02X}, LZ)")
    ent = bytes(rb.d[off(sentry):off(sentry) + 2]) + struct.pack("<H", len(tiles.data)) + a.to_bytes(3, "little") +         bytes([rb.d[off(sentry) + 7]])
    ext = {}
    kicks = spec.get("kicks", [])   # (ids $F1+ after this stage's $F0: the kicked soft blocks, kick_blocks())
    if spec.get("ext"):             # an id past SB5's tables: its own entry (asm/world1.asm `arc_entry`)
        ext["arc"] = rb.alloc("e3_tables", ent + b"".join(k["arc"] for k in kicks),
                              f"{name}: set 4 archive {gfx:02X} entry (World 1 ids, then {len(kicks)} kicked blocks')")
    elif spec.get("ext_late"):      # (appended to the World 1 ids' entries by apply)
        ext["arc_entry"] = ent
    else:
        rb.patch(entry, bytes(rb.d[off(entry):off(entry + 8)]), ent, f"{name}: set 4 archive {gfx} -> SB1 tiles")
    # ---- palette (bank $81) ----
    pt = 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (pal_id - 1)
    old = 0x810000 + _w(rb, 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (src_pal - 1))
    dest, cnt = _w(rb, old), _w(rb, old + 2)
    colors = [_w(rb, old + 4 + 2 * i) for i in range(cnt)]
    first_row = dest // 16
    def put(row, pal):
        o = (row - first_row) * 16
        colors[o:o + 16] = [colors[o]] + list(pal) + [0] * (15 - len(pal))
    put(BURN_PAL, bpal)
    # the flames (palette 2, SB6's fire in explosions.FIRE) on a BG2 field (1-4, 1-5) are drawn on BG1 over it with
    # the see-through set (explosions.tiles(), as in 1-1), sent once by the animation task; an arena's field is BG1 itself (1-6, 1-7):
    # that set's color 0 pixels take the floor cell's (colors FLAME_FLOOR). SB5's set for the field's own layer
    # showed its grass shadows and sparks around every explosion. Without the task: the SB1 floor's most common
    # color in FLAME_FLOOR
    o = (2 - first_row) * 16
    fcell = np.frombuffer(max(fcells, key=fcells.get), dtype=field.dtype).reshape(16, 16)
    fcount = {}
    for v in fcell.reshape(-1).tolist():
        fcount[v] = fcount.get(v, 0) + 1
    fcols = sorted(fcount, key=lambda c: -fcount[c])
    flames = None
    if shock and "src_arc" not in spec:
        flames = explosions.tiles()
        for i in FLAME_FLOOR:
            colors[o + i] = floor
    elif shock and 1 < len(fcols) <= len(FLAME_FLOOR):
        flames = _flame_tiles(fcell, fcols)
        for k, i in enumerate(FLAME_FLOOR):
            colors[o + i] = fcols[min(k, len(fcols) - 1)]
    else:
        for i in FLAME_FLOOR:
            colors[o + i] = floor
    for i, w in zip(explosions.FIRE, explosions.fire_words()):     # SB6's fire
        colors[o + i] = w
    if shock:
        shock[0]["flames"] = flames
    for p, pal in zip(PALS, pals):
        put(p, pal)
    for row, pal in spec.get("extra_pals", {}).items():    # rows the field leaves free (1-7: the clown's)
        if row in PALS[:len(pals)]:
            raise BuildError(f"{name}: palette {row} is the field's")
        put(row, pal)
    if spec.get("pal_rows"):        # only these BG palettes (2-7: 2-5; 3 and 6 are its boss's, written by its code)
        cnt = 16 * (spec["pal_rows"] - first_row)
        colors = colors[:cnt]
    data = struct.pack("<HH", dest, cnt) + b"".join(struct.pack("<H", c) for c in colors)
    regs81 = [r for r in ("free_81_stage45", "free_81_stage2", "bank81") if r in rb.regions]
    if spec.get("ext"):             # pointer words ($F0, the kicked blocks' $F1..) + colors in one bank (pal_lookup
        start = rb.regions["bulk"].cursor       # in asm/bombers.asm sets it)
        blobs = [data] + [k["pal"] for k in kicks]
        a, ptrs = start + 2 * len(blobs), []
        for b in blobs:
            ptrs.append(a & 0xFFFF)
            a += len(b)
        ext["pal"] = rb.alloc("bulk", struct.pack(f"<{len(ptrs)}H", *ptrs) + b"".join(blobs),
                              f"{name}: set 4 palette {pal_id:02X} (pointer words + colors; then the kicked blocks')")
        if ext["pal"] != start:
            raise BuildError(f"{name}: palette moved")
    elif spec.get("ext_late"):
        if dest != 0x20:
            raise BuildError(f"{name}: palette {src_pal:02X} is not BG palettes 2-6")
        ext["pal_data"] = data
    elif spec.get("pal_inplace"):   # over the palette's own data (an id no stage names: bank $81 is full)
        at = 0x810000 + _w(rb, pt)
        size = 4 + 2 * _w(rb, at + 2)
        if len(data) > size:
            raise BuildError(f"{name}: {len(data)} bytes of colors, palette {pal_id:02X} holds {size}")
        rb.patch(at, bytes(rb.d[off(at):off(at) + len(data)]), data, f"{name}: BG palettes (set 4 palette {pal_id:02X}, in place)")
    else:
        pa = rb.alloc(regs81, data, f"{name}: BG palettes (set 4 palette {pal_id:02X})")
        rb.patch(pt, bytes(rb.d[off(pt):off(pt) + 2]), struct.pack("<H", pa & 0xFFFF), f"{name}: set 4 palette {pal_id}")
    # ---- theme tables (bank $D0) ----
    def theme_slot(t):
        a1, a2 = _w(rb, 0xD00000 + 2 * (t - 1)), _w(rb, 0xD00000 + 2 * t)
        c1, c2 = _w(rb, 0xD08000 + 2 * (t - 1)), _w(rb, 0xD08000 + 2 * t)
        return a1, (a2 - a1) // 8, c1, c2 - c1

    late_theme = th >= EXT_THEME    # no word in SB5's table: world2.asm w2_theme names the tables
    a1, cap, c1, ccap = theme_slot(th) if not late_theme else (None, 0, None, 0)
    own = spec.get("new_theme") or late_theme
    if not own and count > min(cap, ccap):
        s = SPARE_THEMES[0]
        sa, scap, sc, sccap = theme_slot(s)
        if sa + 8 * scap == a1 and sc + sccap == c1:     # the spare's tables just before ours: both
            scap, sccap = scap + cap, sccap + ccap
        if count > min(scap, sccap):                    # still too big: new tables in bank $D0 (SB5's
            own = True                                  # rooms of themes 4 and 5 are freed, OLD_DATA)
    if own:
        cb = bytearray(count)
        for i, _, cl in cells:
            cb[i] = cl
        cb[0] = 0x80
        room = [r for r in D0_ROOM if r in rb.regions]
        ma = rb.alloc(room, bytes(table), f"{name}: theme {th} metatiles ({count})")
        ca = rb.alloc(room, bytes(cb), f"{name}: theme {th} collisions")
        for base_t, val in ((0xD00000, ma), (0xD08000, ca)):
            at = base_t + 2 * (th - 1)
            if late_theme:
                ext["theme"] = (ma, ca)
                break
            rb.patch(at, bytes(rb.d[off(at):off(at) + 2]), struct.pack("<H", val & 0xFFFF), f"{name}: theme {th} tables")
        a1, cap, c1, ccap = None, count, None, count
    elif count > min(cap, ccap):
        s = SPARE_THEMES[0]
        sa, scap, sc, sccap = theme_slot(s)
        if sa + 8 * scap == a1 and sc + sccap == c1:     # the spare's tables just before ours: both
            scap, sccap = scap + cap, sccap + ccap
        a1, cap, c1, ccap = sa, scap, sc, sccap
        if count > min(cap, ccap):
            raise BuildError(f"{name}: {count} metatiles, theme {th} holds {cap}, spare theme {s} {cap}")
        for base_t, val in ((0xD00000, a1), (0xD08000, c1)):
            at = base_t + 2 * (th - 1)
            rb.patch(at, bytes(rb.d[off(at):off(at) + 2]), struct.pack("<H", val),
                     f"{name}: theme {th} tables -> theme {s}'s room")
    if a1 is not None:
        rb.patch(0xD00000 + a1, bytes(rb.d[off(0xD00000 + a1):off(0xD00000 + a1) + len(table)]), bytes(table),
                 f"{name}: theme {th} metatiles ({count})")
        cbytes = bytearray(count)
        for i, _, cl in cells:
            cbytes[i] = cl
        cbytes[0] = 0x80
        rb.patch(0xD00000 + c1, bytes(rb.d[off(0xD00000 + c1):off(0xD00000 + c1) + count]), bytes(cbytes),
                 f"{name}: theme {th} collisions")
    for at, old_s, new_s in spec.get("scripts", [spec["script"]] if "script" in spec else []):
        rb.patch(at, bytes.fromhex(old_s), bytes.fromhex(new_s), f"{name}: stage field ids ({at:06X})")
    # ---- map ----
    lst = _p24(rb, 0xD0A000 + 3 * (mp - 1))
    m = rb.alloc("bulk", lz.compress(bytes(grid.flatten())), f"{name}: map {mp} (16 x 13 metatiles, LZ)")
    rb.patch(lst, bytes(rb.d[off(lst):off(lst) + 3]), m.to_bytes(3, "little"), f"{name}: map {mp} -> SB1 layout")
    words = {i: [struct.unpack("<H", table[8 * i + 2 * q:8 * i + 2 * q + 2])[0] for q in range(4)]
             for i, _, _ in cells}
    return dict(metatiles=count, tiles=used, palettes=len(pals), approx=approx, bytes=len(packed), ext=ext, anim=shock, variants=variants,
                grid=grid,
                blink=[(c, r, words[a], words[b]) for c, r, a, b in blink],
                gate=[(c, r, words[a], words[b]) for c, r, a, b in gates])


# SB5's ZONE1 stage data nothing reads any more: set 4 archives 2 (themes 2: stages $0F/$10, rebuilt above), 4
# (theme 4: $13/$14, not played) and 5 (theme 5: $15-$17, rebuilt) and their palettes 2, 4, 5 (also named set
# 0 archives $F7/$F9/$FA, set 3 $98/$9A/$9B, set 6 $9B/$9D/$9E, set 8 $D3/$D5/$D6: no script or native load
# names them), maps 2-4 and 6-11 (stages $0E/$0F/$10/$12-$17; map 5 is 1-2's, 1 is 1-1's; each map is named
# only by its list entry at $D0:A29A+). The first byte of the archive and map ranges stays: SB5's LZ
# reader ($C0:1D46) reads one command byte past the stream before it (1-1's / 1-2's data).
OLD_DATA = [
    ("free_cd_stage2", 0xCD0885, 3400, 0x89DCE6C4, "freed SB5 stage tiles (set 4 archive 2, LZ)"),
    ("free_cd_stage45", 0xCD1F39, 4802, 0x00A7340C, "freed SB5 stage tiles (set 4 archives 4, 5, LZ)"),
    ("free_81_stage2", 0xC1ACE8, 164, 0x6070E93D, "freed SB5 stage palette (set 4 palette 2), bank $81"),
    ("free_81_stage45", 0xC1AE10, 264, 0xDDD55F25, "freed SB5 stage palettes (set 4 palettes 4, 5), bank $81"),
    ("free_d0_maps1", 0xD0A550, 167, 0x753E61CC, "freed SB5 stage maps 2-4 (LZ)"),
    ("free_d0_maps2", 0xD0A627, 261, 0x0A052514, "freed SB5 stage maps 6-11 (LZ)"),
    # themes 4 and 5's metatile / collision tables (15 + 17 ids): 1-7 (theme 4) and 1-5 (theme 5) have their
    # own tables now, themes 4 / 5 are named by no other played stage
    ("free_d0_themes45", 0xD00286, 256, 0xC13CDE1E, "freed SB5 theme 4/5 metatile tables"),
    ("free_d0_coll45", 0xD0809C, 32, 0x1138DEA5, "freed SB5 theme 4/5 collision tables"),
]


D0_ROOM = ["free_d0_themes45", "free_d0_coll45", "free_d0_maps2", "free_d0_maps1", "d0"]    # bank $D0 room for new theme tables


# The Yellow Louie's soft block kick (SB5's task $C4:57B8, asm/louie_abilities.asm) draws the sliding block as one
# 16 x 16 OBJ piece: animation / set 4 palette / set 4 archive from the table at $80:C21C + 3 * (stage - $0D)
# ($0AE7 = 4). SB5's ids there are its zones' blocks (archive: 4 tiles in column pairs TL BL TR BR, LZ; palette:
# dest 0, 16 colors); a stage drawn here with SB1's soft block gets its own pair of World 1 ids (arc_entry /
# pal_lookup, after the arena's $F0): stage -> id. SB5's ids stay (stages $0F / $15 / $16 still name them).
KICK_TABLE = 0x80C21C
KICK = {"sb1_4-4": 0xF1, "sb1_6-4": 0xF2, "sb6_2-5": 0xF3, "sb6_2-6": 0xF4}
# stages whose SB5 kicked block is not one picture (2-5 = SB5's toy stage: 32 colors, several pictures): the animation and
# the archive whose entry is the model (1-4's: one 16 x 16 picture)
KICK_MODEL = {"sb6_2-5": (0x0C, 0x26), "sb6_2-6": (0x0C, 0x26)}


def kick_blocks(rb):
    """[{id, stage, arc (8-byte entry), pal (dest, count, 16 colors)}] in id order; the table entries patched."""
    out = []
    for name, kid in sorted(KICK.items(), key=lambda x: x[1]):
        stage = STAGES[name]["stage"]
        _, soft = _cells(name)
        cols = sorted(set(soft.reshape(-1).tolist()))
        if len(cols) > 15:
            raise BuildError(f"{name}: the soft block has {len(cols)} colors, a kicked block 15 at most")
        lut = {c: i + 1 for i, c in enumerate(cols)}
        idx = np.vectorize(lut.get)(soft)
        raw = b"".join(encode_4bpp(idx[y:y + 8, x:x + 8]) for x, y in ((0, 0), (0, 8), (8, 0), (8, 8)))
        packed = lz.compress(raw)
        regs = [r for r in ("free_cd_stage2", "free_cd_stage45", "free_c9_sheets", "free_c8_sheets", "obj_f9",
                            "obj_f8", "bulk") if r in rb.regions]
        a = rb.alloc(regs, packed, f"{name}: the kicked soft block (set 4 archive {kid:02X}, LZ)")
        at = KICK_TABLE + 3 * (stage - 0x0D)
        old = bytes(rb.d[off(at):off(at) + 3])
        anim, model = KICK_MODEL.get(name, (old[0], old[2]))
        arc_tab = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4)
        ent = bytearray(rb.d[off(arc_tab + 8 * (model - 1)):off(arc_tab + 8 * (model - 1)) + 8])
        if ent[2:4] != b"\x80\x00" or ent[7] != 5:
            raise BuildError(f"{name}: SB5's kicked block archive {old[2]:02X} is not one 16 x 16 OBJ picture")
        ent[4:7] = a.to_bytes(3, "little")
        pal = struct.pack("<HH", 0, 16) + struct.pack("<16H", 0, *(cols + [0] * (15 - len(cols))))
        rb.patch(at, old, bytes([anim, kid, kid]), f"{name}: kicked soft block -> set 4 palette / archive {kid:02X}")
        out.append(dict(id=kid, stage=stage, arc=bytes(ent), pal=pal))
    ext = [n for n, s in STAGES.items() if s.get("ext")]
    if [k["id"] for k in out] != list(range(0xF1, 0xF1 + len(out))) or len(ext) != 1:
        raise BuildError("kicked blocks: ids $F1.. right after the one World 1 stage with ids $F0")
    STAGES[ext[0]]["kicks"] = out
    return out


def apply(rb):
    # stages built from SB5's own archive / palette first (those are freed next), then the ones in new tables
    out = {name: build(rb, name, spec) for name, spec in STAGES.items() if not spec.get("new_theme")}
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)
    out["kicks"] = kick_blocks(rb)
    ext = [n for n, s in STAGES.items() if s.get("ext")][0]
    for name, spec in STAGES.items():       # ext_late stages' entries after the kicked blocks' ($F5: 2-5, $F6: 2-6)
        if spec.get("ext_late"):
            kicks = STAGES[ext]["kicks"]
            if spec["arc"] != spec["pal"] or spec["arc"] != kicks[-1]["id"] + 1:
                raise BuildError(f"{name}: its archive / palette id must follow the kicked blocks' (${kicks[-1]['id'] + 1:02X})")
            kicks.append(dict(id=spec["arc"], stage=spec["stage"], arc=out[name]["ext"]["arc_entry"],
                              pal=out[name]["ext"]["pal_data"]))
    out.update({name: build(rb, name, spec) for name, spec in STAGES.items() if spec.get("new_theme")})
    out["anim"] = _anim_code(rb, [(spec, a) for name, spec in STAGES.items() for a in out[name]["anim"]])
    return out


ANIM_ASM = os.path.join(ROOT, "asm", "stage_anim.asm")


def _anim_code(rb, anims):
    """asm/stage_anim.asm: per animated stage [stage, frames held, frames, VRAM word, block size, first
    block (long)] in a table; every stage's blocks in one bank (the task copies them with MVN)."""
    if not anims:
        return 0
    from .. import asar
    blob, rows = bytearray(), []
    for spec, a in anims:
        rows.append((spec, a, len(blob)))
        blob += b"".join(a["frames"]) + (a.get("flames") or b"")
    regs = [r for r in ("free_cd_stage2", "free_cd_stage45", "obj_f9", "obj_f8", "bulk") if r in rb.regions]
    src = rb.alloc(regs, bytes(blob), "World 1: animated BG tiles, every frame of " +
                   ", ".join(f"stage ${spec['stage']:02X} ({len(a['frames'])} x {a['tiles']} tiles"
                             + (", flames over its floor" if a.get("flames") else "") + ")"
                             for spec, a, _ in rows))
    if src >> 16 != (src + len(blob) - 1) >> 16:
        raise BuildError("animated tiles cross a bank")
    table = bytearray()
    by_stage = {}                   # a stage's animations: consecutive rows (the task runs them all); anim_stages:
    for spec, a, o in rows:         # the other stages drawing the same field (1-6's three duels)
        for st in spec.get("anim_stages", (spec["stage"],)):
            by_stage.setdefault(st, []).append((a, o))
    for st, a, o in [(st, a, o) for st, lst in by_stage.items() for a, o in lst]:
        fl = a.get("flames") or b""
        table += bytes([st, a["hold"], len(a["frames"])]) + struct.pack(
            "<HH", a["vram"], len(a["frames"][0])) + (src + o).to_bytes(3, "little") + struct.pack(
            "<HHH", FLAME_VRAM, len(fl), (src + o + sum(map(len, a["frames"]))) & 0xFFFF)
    table.append(0xFF)
    t = rb.alloc("bulk", bytes(table), "World 1: animated stages (stage, hold, frames, VRAM, size, tiles)")
    region = rb.regions["bulk"]
    defs = {"ORG": f"${region.cursor:06X}", "TABLE": f"${t:06X}", "BANK": f"${src >> 16:02X}"}
    runs, syms = asar.assemble_into(rb.d, ANIM_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"stage_anim.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "World 1: animated stage tiles, task (asm/stage_anim.asm)")
    return syms["anim_start"]
