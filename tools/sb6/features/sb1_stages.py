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
import random
import struct

import numpy as np
from PIL import Image

from .. import lz, palfit
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import explosions, world2, world3
from .world_map import _fit, _dist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "stages")

# stage name: SB5 stage, theme, map, set 4 archive / palette (gfx; or arc / pal written from the stage's own
# src_arc / src_pal); new_theme: the theme's tables are new ones in bank $D0 (a freed theme id); script: the
# stage's type 02 script bytes rewritten to name them
MAP3 = {0x2D: 0x28, 0x2E: 0x29, 0x2F: 0x2B, 0x30: 0x25}     # SB5's maps of 3-3 .. 3-6 (their type 02 scripts' 0A m t)
# their animations before the cores' (the first one is sent from ROM by the NMI: world3.WATER, at least 4 frames a picture)
ANIM3 = {"3-3": [([f"sb6_3-3_a1_{k}" for k in range(1, 5)], 4)],
         "3-4": [([f"sb6_3-4_a1_{k}" for k in range(1, 6)], 6), ([f"sb6_3-4_a2_{k}" for k in range(1, 4)], 12)],
         "3-5": [], "3-6": [([f"belt{k}" for k in (1, 2, 3)], 12)]}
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
    # 3-1 (stage $2B, SB5's own 3-1, a swamp too: map $23 its own): SB6 Unity's Stage_3-1 room 3 (tools/unity_stage31.py), the
    # Bubble Chip's; theme $2E past SB5's (w2_theme: world3.THEME), archive / palette $F7 after 2-6's; its water animated (Unity's 6
    # pictures, 8 frames each: world1 op FF 1A F6 6); the chip's pedestal (world3.PEDESTAL) walls
    "sb6_3-1": dict(stage=0x2B, theme=0x2E, map=0x23, arc=0xF7, pal=0xF7, src_arc=2, src_pal=2, ext_late=True, wrap=True,
                    script=(0xC632BE, "2A 0B 27 0B 0A 23 0C", "2A F7 27 F7 0A 23 2E"),
                    coll={**{c: 0x80 for c in world3.PEDESTAL}, **{c: 0x30 for c, _ in world3.CORES}},
                    # the water (6 pictures, 8 frames each), the cores (Unity's CoreMechanisms: 6 pictures, 6 frames), the
                    # chip's room opened (hold 0: one picture sent once by asm/world3.asm, World3GateOpenedSequence)
                    anim_groups=[([f"sb6_3-1_w{k}" for k in range(1, 6)], 8), ([f"sb6_3-1_c{k}" for k in range(1, 6)], 6),
                                 (["sb6_3-1_open"], 0)],
                    see_through=True, flames_field=True, roof="sb6_3-1_roof", roof_after="sb6_3-1_roof_open", roof_bg1=True,
                    variants=[("sb6_3-1_nocore", None)], variant_anim={"sb6_3-1_nocore": 0}, reuse=True, soft_group=(0, "sb6_3-1_soft_anim"),
                    roof_float=(14, 5, 5, 6)),       # (the Bubble Chip: picture pixels 112-151 x 40-87)
    # 3-2 (stage $2C, SB5's own 3-2, a mine too: map $27 its own): SB6 Unity's Stage_3-2 room 1 (tools/unity_stage32.py), the
    # Bubble Chip's pedestal in the place of its door; theme $30 (w2_theme), archive / palette $F9 after the Hall's; walls from
    # world3.GRID32 (no hard block pattern); flames on BG1 over the field (its floor is rock: see-through), the Bubble Chip on
    # BG1 too (roof_quads: its tiles stay over a flame); $90 = the cart's ways through walls (the lava's jump, the wrap)
    "sb6_3-2": dict(stage=0x2C, theme=world3.THEME32, map=0x27, arc=0xF9, pal=0xF9, src_arc=2, src_pal=2, ext_late=True,
                    wrap=True, open=True, script=(0xC633B7, "2A 0C 27 0C 0A 27 0D", "2A F9 27 F9 0A 27 30"),
                    coll=world3.coll32(),
                    anim_groups=[([f"sb6_3-2_m{k}" for k in (1, 2, 3, 2, 1)], 12), (["sb6_3-2_v1", "sb6_3-2_v2", "sb6_3-2_v1"], 8),
                                 ([f"sb6_3-2_c{k}" for k in range(1, 6)], 6), (["sb6_3-2_open"], 0)],
                    see_through=True, roof="sb6_3-2_roof", roof_after="sb6_3-2_roof_open", roof_bg1=True,
                    variants=[("sb6_3-2_nocore", None)], roof_float=(8, 1, 5, 6),
                    spread=31),                      # (the roof's archive: the chip's 30 tiles, the rest the field's)
    # 3-3 .. 3-5 (stages $2D-$2F, SB5's own: their maps $28 / $29 / $2B): SB6 Unity's room 3 of each (tools/unity_room3.py), as
    # 3-2's: the Bubble Chip's pedestal (world3.ROOM3 door), walls from its grid, flames on BG1 over the field (see-through),
    # themes $31-$33 (w2_theme), archives / palettes and roofs' ids in world3.ROOM3
    **{f"sb6_{r['name']}": dict(
        stage=st, theme=r["theme"], map=MAP3[st], arc=r["arc"], pal=r["arc"], src_arc=2, src_pal=2, ext_late=True, wrap=True,
        open=True, script=(r["script"][0], r["script"][1], f"2A {r['arc']:02X} 27 {r['arc']:02X} 0A {MAP3[st]:02X} {r['theme']:02X}"),
        coll=world3.coll_room3(st),
        anim_groups=ANIM3[r["name"]] + [([f"sb6_{r['name']}_c{k}" for k in range(1, 6)], 6), ([f"sb6_{r['name']}_open"], 0)],
        see_through=True, roof=f"sb6_{r['name']}_roof", roof_after=f"sb6_{r['name']}_roof_open", roof_bg1=True,
        variants=[(f"sb6_{r['name']}_nocore", None)], roof_float=r["roof_float"], spread=r.get("spread", 31), fit=True,
        **(dict(roof_base=f"sb6_{r['name']}_roof_base") if r.get("iglu") else {}))
       for st, r in world3.ROOM3.items()},
    # 3-7 (stage $31, SB5's 3-7: map $2D its own) = SB6 Unity's 3-7, the Hall with the hard blocks its sequence drops
    # (tools/unity_hall37.py): SB5's pillars on rows 3-11, rows 1-2 walls; theme $35, set 4 archive / palette $E4; flames on
    # BG1 (its type 03 FF 79 01: SB5's see-through set); world3.BOSS3
    # (3-7 and 3-8 are fought in the Hall: its archive, metatiles and field colors, `family`; a held load keeps them: asm/w3fight.asm)
    **{f"sb6_{b['name']}": dict(stage=st, theme=b["theme"], map=b["map"], arc=b["arc"], pal=b["arc"], src_arc=2, src_pal=2,
                                ext_late=True, family="sb6_hall3",
                                script=(b["script"][0], b["script"][1], f"2A {b['arc']:02X} 27 {b['arc']:02X} 0A {b['map']:02X} {b['theme']:02X}"))
       for st, b in world3.BOSS3.items()},
    # 3-8 (stage $6C, SB5's zone 4 boss arena: its field on BG1 as 2-7's, map $93 its own) = SB6 Unity's 3-8, the Hall with its
    # pillars (tools/unity_hall37.py); built from the arena's own archive / palette as 2-7's, ids $E5 (after 3-7's) and theme $36
    # (w2_theme); BG palettes 3 and 6 are the Freezer Venus's (asm/sb1_enemies.asm, as 2-7's Sun Mask); world3.VENUS
    "sb6_3-8": dict(stage=world3.VENUS["stage"], theme=world3.VENUS["theme"], map=world3.VENUS["map"], arc=world3.VENUS["arc"],
                    pal=world3.VENUS["arc"], src_arc=0x1F, src_pal=0x1B, ext_late=True, pal_rows=6, flames_only=True,
                    family="sb6_hall3",
                    script=(world3.VENUS["script"][0], world3.VENUS["script"][1],
                            f"2A {world3.VENUS['arc']:02X} 27 {world3.VENUS['arc']:02X} 0B {world3.VENUS['theme']:02X} 0C {world3.VENUS['map']:02X}")),
    # the World 3 Hall (stage $33, SB5's 3-9: map $2F its own) = SB6 Unity's Stage_World3Hall (tools/unity_hall3.py): one open
    # room (no hard blocks, walls only round it), theme $2F past SB5's (w2_theme), archive / palette $F8 after 3-1's; its
    # record is world3.hall_record's
    "sb6_hall3": dict(stage=world3.HALL, theme=world3.HALL_THEME, map=0x2F, arc=0xF8, pal=0xF8, src_arc=2, src_pal=2,
                      ext_late=True, wrap=True, open=True, flames_only=True, bg1=world3.hall_beams,
                      # the hard blocks of 3-7 / 3-8 and 3-7's soft block are in its archive too (`family`), its field
                      # and the blocks in two palettes (3-8 has only two: BG palette 6 is the Freezer Venus's)
                      variants=[("sb6_3-7", 0x80), ("sb6_3-8", 0x80)], soft_of="sb6_3-7", two_pals=True,
                      # its chip's parts (world3.hall_chip): every part drawn, a one-shot animation nobody sends: the
                      # chip's tiles get a block of their own, its colors in the palettes
                      anim_unsent=True, anim_groups=[(["sb6_hall3_chip"], 0)], anim_unique=(0,)),     # (its halves mirror: parts differ)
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
FLOAT_PAD = 2                   # roof_float: its bob (pixels up and down; its tiles are free slots of the field's archive)
ROOF_TILE, ROOF_MAX = 0x1B0, 0x50     # roof_bg1's tiles: VRAM word $1B00 on (free in 3-1, checked in Mesen: no map names them)
STAGES["sb6_3-2"] = STAGES.pop("sb6_3-2")      # (ids follow each other in this order: the Hall's $F8, then 3-2's $F9)
ROOF_ARCS = {"sb6_3-1": 0xFA, "sb6_3-2": 0xFB, **{f"sb6_{r['name']}": r["roof"] for r in world3.ROOM3.values()}}     # their set 4 archives (after the fields'; the type 02 scripts load them: world3.DROP_OPS)
ROOF_QUAD = 32                  # roof_bg1: an 8 x 8 quadrant this many of its 64 pixels under the roof keeps the roof over a
#                                 flame there (the others show the flame; a cell with all four keeps no flame at all)
ROOF_PART = 1                   # pixels of an 8 x 8 tile under the roof for it to cover the bombers (any: the owner wants every
#                                 roof pixel over them; the floor sharing such a tile covers them too)
REUSE_PIXELS = 40               # a variant cell takes the id of a field cell this near ("reuse")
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


def _two_palettes(tiles8, cap=15, tries=4000):
    """Two palettes for every tile, the few colors that do not fit drawn with their nearest (the best of `tries` orders of the
    tiles' color sets, always the same ones)."""
    sets = [frozenset(t[t >= 0].tolist()) for t in tiles8]
    uniq = sorted(set(sets), key=sorted)
    largest = [s for s in uniq if not any(s < o for o in uniq)]
    rng, best = random.Random(0), None
    for _ in range(tries):
        order = largest[:]
        rng.shuffle(order)
        pals, left, cost = [set(), set()], [], 0
        for s in order:
            fits = [(len(p | s) - len(p), i) for i, p in enumerate(pals) if len(p | s) <= cap]
            if fits:
                pals[min(fits)[1]] |= s
            else:
                left.append(s)
        for s in left:
            p = pals[min((0, 1), key=lambda k: len(s - pals[k]) - (cap - len(pals[k])))]
            for c in sorted(s - p, key=lambda c: (-min(_dist(c, d) for d in p), c)):
                if len(p) < cap:
                    p.add(c)
                else:
                    cost += min(_dist(c, d) for d in p)
        if best is None or cost < best[0]:
            best = (cost, pals)
    pals = [sorted(p) for p in best[1]]
    return pals, [min((0, 1), key=lambda k: (sum(min(_dist(c, d) for d in pals[k]) for c in s), k)) for s in sets]


def _index(t, pal, near=None):
    lut = {c: i + 1 for i, c in enumerate(pal)}
    near = near or (lambda c: min(pal, key=lambda d: _dist(c, d)))
    out = np.zeros((8, 8), np.uint8)
    approx = 0
    for y in range(8):
        for x in range(8):
            c = int(t[y, x])
            if c < 0:
                continue
            if c not in lut:
                approx += 1
                c = near(c)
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


BELT_OUT = [(7, 8), (7, 9), (7, 10), (7, 11)]     # 3-6: SB5's belt ending under the Bubble Chip's pedestal


def factory(rb):
    """Decode SB5 ZONE 3-12 (map $33, theme $12, archive/palette $10)."""
    mp = _p24(rb, _p24(rb, 0xD0A000 + 3 * 0x32))
    grid = lz.decompress(bytes(rb.d[off(mp):off(mp)+2048]), 208)[0]
    theme = 0xD00000 + _w(rb, 0xD00022)
    entry = 0xE30000 + _w(rb, 0xC01C9E) + 8 * 15
    src = off(_p24(rb, entry + 4))
    gfx = lz.decompress(bytes(rb.d[src:src+0x4000]), _w(rb, entry + 2))[0]
    pal = 0x810000 + _w(rb, 0x810000 + _w(rb, 0xC00381) + 30)
    colors = np.array([_w(rb, pal + 4 + 2*i) for i in range(_w(rb, pal+2))])
    def metatile(n, under=None, step=0):
        """`step`: the belts' (their palette's entries 2-5 rotate, SB5's color cycle 9: a stripe a step)."""
        cols = colors.copy()
        b = 16*4 - _w(rb, pal)
        for k in range(4):
            cols[b+2+k] = colors[b+2+(k+step)%4]
        out = np.zeros((16,16), np.int32)
        for q in range(4):
            w = _w(rb, theme + 8*n + 2*q)
            t = 32*((w & 1023) - _w(rb, entry)//16)
            pix = _decode_4bpp(gfx[t:t+32])
            if w & 0x4000:
                pix = pix[:, ::-1]
            if w & 0x8000:
                pix = pix[::-1]
            y, x = 8*(q//2), 8*(q%2)
            rgb = cols[pix + 16*((w >> 10) & 7) - _w(rb, pal)]
            # SB5 draws soft blocks over the factory floor. Our BG2 is opaque.
            if under is not None:
                rgb = np.where(pix == 0, under[y:y+8,x:x+8], rgb)
            out[y:y+8,x:x+8] = rgb
        return out
    r3 = world3.ROOM3[0x30]
    for c, r in BELT_OUT:                   # (the belt's end under the pedestal: floor)
        grid = grid[:16*r+c] + bytes([3]) + grid[16*r+c+1:]
    def base(step=0):
        out = np.zeros((208,272), np.int32)
        for k, n in enumerate(grid):
            y, x = 16*(k//16), 16*(k%16+1)
            out[y:y+16,x:x+16] = metatile(n, step=step)
        out[:,:16] = out[:,256:]
        out[:8] = out[8:16]  # top half is behind the fixed HUD
        return out
    still = base()
    unity = ((13,8),(5,4))                  # its two cores in Unity's picture (SB5 cells)
    gone = _field("sb6_3-6_nocore")
    at = lambda c, r: np.s_[16*r-16:16*r+16, 16*c+16:16*c+32]
    shape = [np.any([_field(nm)[at(*u)] != gone[at(*u)] for nm in ["sb6_3-6"] + [f"sb6_3-6_c{k}" for k in range(1, 6)]], axis=0)
             for u in unity]
    def overlay(key):
        """Unity's picture `key`: its pedestal and its cores (their own pixels) on SB5's field; belt<k>: the belts' step k."""
        if key.startswith("belt"):
            out, pic = base(int(key[4:])), _field("sb6_3-6")
        else:
            out, pic = still.copy(), _field(key)
        out[128:176,112:160] = pic[128:176,112:160]
        if key != "sb6_3-6_nocore":
            for c, u, m in zip(r3["cores"], unity, shape):
                out[at(*c)][m] = pic[at(*u)][m]
        return out
    return overlay, metatile


def _fit_stage(spec, cells, grid, tiles8, fbox):
    """BG palettes 4-7 of a `fit` stage (palfit): a tile weighs its cells in the field, the middle's more than the scenery's round
    it, the soft block and the cores (the cells of collision $30, the one above) most; the Bubble Chip's pixels are a unit too."""
    count = {}
    cores = {c for pair in world3.ROOM3[spec["stage"]]["core_cells"] for c in pair}
    rows = world3.ROOM3[spec["stage"]]["grid"]
    px, py = world3.ROOM3[spec["stage"]]["door"]
    moving = world3.ROOM3[spec["stage"]].get("nosoft", ())      # (3-3's geysers and currents)
    for r in range(13):
        for c in range(16):
            edge = all(rows[v][u] == "#" for u in range(max(0, c - 1), min(16, c + 2)) for v in range(max(0, r - 1), min(13, r + 2)))
            w = 12 if (c, r) in cores else 6 if (c, r) in moving else 3 if abs(c - px) < 2 and abs(r - py) < 2 else 0.25 if edge else 1.5 if rows[r][c] == "#" else 1
            count[int(grid[r, c])] = count.get(int(grid[r, c]), 0) + w
    weights = [count.get(i, 20 if i == SOFT_ID else 1) for i, _, _ in cells for _ in range(4)]
    units = list(tiles8)
    if fbox:
        for nm in (spec["roof"], spec["roof_after"]):
            a = np.asarray(Image.open(os.path.join(ASSETS, nm + ".png")).convert("RGBA"))[..., 3]
            px = np.where(a > 0, _rgb555(os.path.join(ASSETS, nm + ".png")), -1)
            units.append(px[8 * fbox[1]:8 * (fbox[1] + fbox[3]), 8 * fbox[0]:8 * (fbox[0] + fbox[2])])
            weights.append(120)
    pals, where, err = palfit.fit(units, weights, 4)
    print(f"stage ${spec['stage']:02X}: BG palettes 4-7 fitted, {[len(p) for p in pals]} colors, error {err:.2f}")
    return pals, where


def build(rb, name, spec):
    field, soft = _cells(name)
    if "soft_of" in spec:
        soft = _cells(spec["soft_of"])[1]
    native = spec["stage"] == 0x30
    picture = _field
    if native:
        overlay, factory_tile = factory(rb)
        field, soft = overlay(name), factory_tile(2, factory_tile(3))
        picture = overlay
    th, mp = spec["theme"], spec["map"]
    gfx = spec.get("arc", spec.get("gfx"))
    pal_id = spec.get("pal", gfx)
    src_arc, src_pal = spec.get("src_arc", gfx), spec.get("src_pal", pal_id)
    # ---- metatiles: SB5 columns 0-15 = SB1 columns 1-16 ----
    ids, cells, coll = {}, [], []
    grid = np.zeros((14, 16), np.uint8)
    next_id = [1]

    def new_id():
        while next_id[0] == SOFT_ID or (native and next_id[0] in (0x2B, 0x3E)):
            next_id[0] += 1
        i = next_id[0]
        next_id[0] += 1
        return i

    top, bottom = spec.get("rows", (1, 11))
    alt = _field(spec["alt"]) if "alt" in spec else None
    wrap = spec.get("wrap", False)
    fit = spec.get("fit")           # (3-3 on: their own colors fitted here, BG palette 7 too: tools/sb6/palfit.py)
    PALS = (4, 5, 6, 7) if fit else globals()["PALS"]
    ROOF_MAX = 0x150 if fit else globals()["ROOF_MAX"]      # (VRAM $2000-$2FFF: no stage's map names those tiles)
    blink = []                      # (column, row, metatile id, id in the alternate picture)
    gate = _field(spec["gate"]) if "gate" in spec else None
    gates = []                      # (column, row, metatile id, id in the gate's picture)

    # animations: (the field's other pictures, frames each is held); `anim` (one name, SB1 4-8's fence, or a
    # list) is one, `anim_groups` several running side by side (SB1 World 5's crowd: blocks of their own pace)
    groups = spec.get("anim_groups") or ([(spec["anim"], spec["anim_hold"])] if spec.get("anim") else [])
    groups = [([picture(a) for a in ([g] if isinstance(g, str) else g)], hold) for g, hold in groups]
    second = {}                     # metatile id -> (animation, its cells in that animation's other frames)

    # roof: what covers the bombers (a picture whose opaque pixels are the stage's roof, 3-1's leaves and Bubble Chip): an
    # 8 x 8 tile at least ROOF_PART covered gets BG priority (over OBJ priority 2: the bombers, bombs, enemies)
    roofpic = np.asarray(Image.open(os.path.join(ASSETS, spec["roof"] + ".png")).convert("RGBA"))[..., 3] \
        if "roof" in spec else None
    prio = {}                       # metatile id -> its 4 quadrants' priority bits

    bg1_roof = spec.get("roof_bg1", False)

    def roof_bits(r, c, cover=False):
        if roofpic is None or (bg1_roof and not cover):
            return 0
        x0 = (c + 1) * 16
        bits = 0
        for q in range(4):
            x, y = x0 + 8 * (q & 1), r * 16 + 8 * (q >> 1)
            if c == 15 and wrap and q & 1:
                x = 8
            if (roofpic[y:y + 8, x:x + 8] > 0).sum() >= ROOF_PART:
                bits |= 1 << q
        return bits

    def key1(cell1):
        if cell1 is None:
            return None
        if cell1[0] == "q":         # (per quadrant: None or (animation, its 8 x 8 tile in the others))
            return ("q", tuple(None if e is None else (e[0], tuple(t.tobytes() for t in e[1])) for e in cell1[1]))
        return (cell1[0], tuple(x.tobytes() for x in cell1[1]))

    def meta(cell, col, cell1=None, rb_=0):
        key = (cell.tobytes(), col, key1(cell1), rb_)
        if key not in ids:
            ids[key] = new_id()
            cells.append((ids[key], cell, col))
            prio[ids[key]] = rb_
            if cell1 is not None:
                second[ids[key]] = list(cell1)
        return ids[key]

    floors, fcells, colls = {}, {}, {}
    for r in range(13):
        for c in range(16):
            cell = _pic(field, r, c, wrap)
            inner = 1 <= c <= 13 and top <= r <= bottom
            hard = inner and c % 2 == 0 and r % 2 == 0 and not spec.get("open")
            col = 0x00 if inner and not hard else 0x80
            rbits = roof_bits(r, c)
            if col == 0 and roof_bits(r, c, True):
                col = 0x40          # (under a roof: SB5's scatter puts no soft block there, its picture would hide it)
            col = spec.get("coll", {}).get((c, r), col)
            colls[(c, r)] = col
            if col == 0:
                for v in cell.reshape(-1).tolist():
                    floors[v] = floors.get(v, 0) + 1
                fcells[cell.tobytes()] = fcells.get(cell.tobytes(), 0) + 1
            cell1, ch = None, []
            for gi, (pics, _) in enumerate(groups):
                other = [_pic(a, r, c, wrap) for a in pics]
                if not all((x == cell).all() for x in other):
                    ch.append((gi, other))
            if len(ch) == 1 and not spec.get("spread"):     # (spread: the still quadrants apart, to save tiles)
                cell1 = ch[0]
            elif ch:                # (3-1: a core or the opening next to the moving water: an animation per quadrant)
                qs = []
                for q in range(4):
                    by = [(gi, [_split(x)[q] for x in other]) for gi, other in ch
                          if any((_split(x)[q] != _split(cell)[q]).any() for x in other)]
                    if len(by) > 1:
                        raise BuildError(f"{name}: cell ({c}, {r}) quadrant {q} changes in two animations")
                    qs.append(by[0] if by else None)
                cell1 = ("q", qs)
            grid[r, c] = meta(cell, col, cell1, rbits)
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
        vpic, got = picture(vname), {}
        # variant_anim: the variant's cells in an animation too (3-1's cores gone: the water moves there), its other
        # pictures <name>_w1.. as the group's
        vg = spec.get("variant_anim", {}).get(vname)
        vpics = [_field(f"{vname}_w{k}") for k in range(1, len(groups[vg][0]) + 1)] if vg is not None else []
        for r in range(13):
            for c in range(16):
                other = _pic(vpic, r, c, wrap)
                if (other != _pic(field, r, c, wrap)).any():
                    col_ = colls[(c, r)] if vcol is None else vcol
                    vo = [_pic(a, r, c, wrap) for a in vpics]
                    moving = vo and not all((x == other).all() for x in vo)
                    if spec.get("reuse"):   # the field's own cell nearest to it (3-1's cores gone: its water, animated)
                        def dist(rr, cc):
                            d = int((_pic(field, rr, cc, wrap) != other).sum())
                            if moving:      # (the same animation, near in every picture)
                                if second.get(int(grid[rr, cc]), (None,))[0] != vg:
                                    return 1 << 30
                                d = max([d] + [int((_pic(a, rr, cc, wrap) != x).sum())
                                               for a, x in zip(groups[vg][0], vo)])
                            return d
                        best = min(((dist(rr, cc), rr, cc) for rr in range(13)
                                    for cc in range(16) if colls[(cc, rr)] in (0, 0x40) and (cc, rr) != (c, r)
                                    and prio.get(int(grid[rr, cc]), 0) == roof_bits(r, c)), default=None)
                        if best and best[0] <= REUSE_PIXELS:
                            got[(c, r)] = int(grid[best[1], best[2]])
                            continue
                    got[(c, r)] = meta(other, col_, (vg, vo) if moving else None, roof_bits(r, c))
        if not got:
            raise BuildError(f"{name}: {vname} is the field itself")
        variants[vname] = got
    # roof_bg1 (3-1, SB6 Unity's Roof tilemap, order 10 over the players' 5): only the roof's own pixels cover the
    # sprites. They are BG1 metatiles of their own (the cell's pixels under the roof, the rest see-through; BG priority:
    # over OBJ priority 2), drawn over the BG2 field by the stage's code (world3 stage_code: roof, after, dense); the
    # field's tiles keep no priority
    roof_ids, roof_after, roof_quads, roof_quads2, roof_base = {}, {}, {}, {}, {}

    # roof_float (3-1's Bubble Chip, Unity's BubbleChipFloatBobber): those 8 x 8 tiles of the picture (tx0, ty0, w, h) are
    # tiles of their own (free slots of the field's archive, column after column), rewritten by the stage's code as it bobs: their cells get
    # metatiles of their own, the same before / after the room opens
    fbox = spec.get("roof_float")
    ftiles = {(fbox[0] + x, fbox[1] + y) for x in range(fbox[2]) for y in range(fbox[3])} if fbox else set()
    float_ids, float_ext = {}, None

    def fquads(r, c):
        return [q for q in range(4) if (2 * (c + 1) + (q & 1), 2 * r + (q >> 1)) in ftiles]

    def roof_cells(alpha, colors=None):
        rf = np.where(alpha > 0, field if colors is None else colors, -1)
        out = {}
        for r in range(13):
            for c in range(16):
                cell = _pic(rf, r, c, wrap)
                fq = fquads(r, c)
                if fq:                # (its quadrants with the float's pixels stay over a flame: world3 QUADS)
                    # Sparse rim quadrants must let the flame through.
                    qs = sum(1 << q for q, t in enumerate(_split(cell))
                             if q in fq and (t >= 0).sum() >= ROOF_QUAD)
                    if (c, r) not in float_ids:
                        cell = cell.copy()
                        for q in fq:
                            cell[8 * (q >> 1):8 * (q >> 1) + 8, 8 * (q & 1):8 * (q & 1) + 8] = -1
                        float_ids[(c, r)] = new_id()
                        cells.append((float_ids[(c, r)], cell, 0x80))
                        prio[float_ids[(c, r)]] = 0xF
                    out[(c, r)] = (float_ids[(c, r)], qs)
                    continue
                if (cell >= 0).any():
                    # Preserve even the narrow curved edges of a resting igloo. While it
                    # jumps, iglu_cell releases the entire cell for the flame.
                    igloo = any(abs(16 * (c + 1) + 8 - cx) < 24 and -24 < 16 * r + 8 - cy < 32
                                for _, (cx, cy) in world3.ROOM3.get(spec["stage"], {}).get("iglu", ()))
                    threshold = 1 if igloo else ROOF_QUAD
                    qs = sum(1 << q for q, t in enumerate(_split(cell)) if (t >= 0).sum() >= threshold)
                    out[(c, r)] = (meta(cell, 0x80, None, 0xF), qs)
        return out
    def roof_rgb(nm):                # (roof_bg1: the roof picture's own colors, the field's palettes: tools/unity_stage31.py)
        a = np.asarray(Image.open(os.path.join(ASSETS, nm + ".png")).convert("RGB"))
        return (a[..., 0].astype(np.int32) >> 3) | (a[..., 1].astype(np.int32) >> 3) << 5 | \
            (a[..., 2].astype(np.int32) >> 3) << 10
    if bg1_roof:
        got = roof_cells(roofpic, roof_rgb(spec["roof"]))
        roof_ids = {k: i for k, (i, _) in got.items()}
        roof_quads = {k: q for k, (_, q) in got.items()}
        roof_quads2 = dict(roof_quads)
        if "roof_after" in spec:
            a2 = np.asarray(Image.open(os.path.join(ASSETS, spec["roof_after"] + ".png")).convert("RGBA"))[..., 3]
            got2 = roof_cells(a2, roof_rgb(spec["roof_after"]))
            roof_quads2 = {k: q for k, (_, q) in got2.items()}
            got2 = {k: i for k, (i, _) in got2.items()}
            roof_after = {k: got2.get(k, 0) for k in set(roof_ids) | set(got2) if got2.get(k, 0) != roof_ids.get(k, 0)}
        if "roof_base" in spec:         # (3-5's igloos while their roof jumps: cell -> (id, quadrants), (0, 0) = nothing left)
            a3 = np.asarray(Image.open(os.path.join(ASSETS, spec["roof_base"] + ".png")).convert("RGBA"))[..., 3]
            got3 = roof_cells(a3, roof_rgb(spec["roof_base"]))
            roof_base = {k: got3.get(k, (0, 0)) for k in roof_ids if got3.get(k, (0, 0))[0] != roof_ids[k]}
    if native:
        # FF F6 switches the adjacent conductors between these exact IDs.
        cells.extend((i, factory_tile(i), 0x80) for i in (0x2B, 0x3E))
    cells.append((SOFT_ID, soft, 0x30))
    if "soft_anim" in spec:
        if groups:
            raise BuildError(f"{name}: one animation per stage")
        groups = [(None, spec["anim_hold"])]
        strip = _rgb555(os.path.join(ASSETS, spec["soft_anim"] + ".png"))
        if strip.shape[0] != 16 or strip.shape[1] % 16 or not (strip[:, :16] == soft).all():
            raise BuildError(f"{name}: {spec['soft_anim']}.png must be 16 x 16 pictures, the first = the soft block")
        second[SOFT_ID] = (0, [strip[:, x:x + 16] for x in range(16, strip.shape[1], 16)])
    if "soft_group" in spec:        # (3-1: the soft block over the water, in the water's animation group)
        g, nm = spec["soft_group"]
        strip = _rgb555(os.path.join(ASSETS, nm + ".png"))
        if strip.shape != (16, 16 * (len(groups[g][0]) + 1)) or not (strip[:, :16] == soft).all():
            raise BuildError(f"{name}: {nm}.png must be the soft block in each picture of animation {g}")
        second[SOFT_ID] = (g, [strip[:, x:x + 16] for x in range(16, strip.shape[1], 16)])
    floor = max(floors, key=floors.get)
    count = max(i for i, _, _ in cells) + 1
    # ---- palettes and tiles ----
    def squad(i):                   # a metatile's quadrants: None (still) or (animation, the tile in its other pictures)
        if i not in second:
            return [None] * 4
        g, oth = second[i]
        return list(oth) if g == "q" else [(g, [_split(c)[q] for c in oth]) for q in range(4)]
    tiles8 = [np.concatenate([t] + list(squad(i)[q][1])) if squad(i)[q] else t for i, cell, _ in cells
              for q, t in enumerate(_split(cell))]
    if spec.get("two_pals"):        # (the last metatile = the soft block: the third palette)
        pals, where = _two_palettes(tiles8[:-4])
        pals.append(sorted(set(soft.reshape(-1).tolist())))
        where += [2] * 4
    elif fit:
        pals, where = _fit_stage(spec, cells, grid, tiles8, fbox)
    else:
        pals, where = _palettes(tiles8)
    if len(pals) > len(PALS):
        raise BuildError(f"{name}: {len(pals)} palettes needed")
    nears = [palfit.near(p) if fit else None for p in pals]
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
                if k in pairs and g not in spec.get("anim_unique", ()):
                    return pairs[k], hf, vf
        if not tiles.free:
            raise BuildError(f"{name}: no free tile slot left for the animation {g} ({ {a: len(v) for a, v in frame1.items()} } "
                             f"tiles so far, {len(rtiles.free)} free in the roof's archive)")
        n = tiles.free.pop()        # from the archive's end: one block of slots per animation
        tiles.data[32 * n:32 * n + 32] = encode_4bpp(idx)
        frame1.setdefault(g, {})[n] = [encode_4bpp(x) for x in others]
        pairs[(g,) + tuple(encode_4bpp(x) for x in [idx] + others)] = n
        return n, False, False

    # roof_bg1: the roof metatiles' tiles in an archive of their own (ROOF_ARC, VRAM tiles ROOF_TILE+: no map of the
    # stage names them; the stage's archive stays its size, SB5's set 4 buffer)
    roof_set = set(roof_ids.values()) | set(roof_after.values()) | {i for i, _ in roof_base.values() if i}
    rtiles = _Tiles(bytearray(32 * ROOF_MAX), list(range(ROOF_MAX)))
    anim_slots = {}                 # animation -> [(metatile id, quadrant, slot, h flip, v flip, palette)] (world3.hall_chip)
    for animated in [None] + list(range(len(groups))):     # still tiles, then each animation's block
        for k, (i, cell, _) in enumerate(cells):
            sq = squad(i)
            for q, t in enumerate(_split(cell)):
                if (sq[q][0] if sq[q] else None) != animated:
                    continue
                p = where[4 * k + q]
                idx, a = _index(t, pals[p], nears[p])
                approx += a
                if i in roof_set:
                    n, hf, vf = rtiles.add(idx)
                    word = (ROOF_TILE + n) | PALS[p] << 10 | (0x4000 if hf else 0) | (0x8000 if vf else 0) | 0x2000
                    table[8 * i + 2 * q:8 * i + 2 * q + 2] = struct.pack("<H", word)
                    continue
                if animated is not None:
                    others = []
                    for c in sq[q][1]:
                        x, a = _index(c, pals[p], nears[p])
                        approx += a
                        others.append(x)
                    n, hf, vf = add_pair(animated, idx, others)
                    anim_slots.setdefault(animated, []).append((i, q, n, hf, vf, p))
                elif spec.get("spread") and i != SOFT_ID and len(rtiles.free) > spec["spread"]:
                    n, hf, vf = rtiles.add(idx)     # (a field too big for its archive: still tiles in the roof's)
                    n += ROOF_TILE - 0x100
                    if native or spec["stage"] == 0x2D:
                        # Reuse field tiles across both banks once the roof fills.
                        tiles.known[encode_4bpp(flip(idx, hf, vf))] = n
                else:
                    n, hf, vf = tiles.add(idx)
                word = (0x100 + n) | PALS[p] << 10 | (0x4000 if hf else 0) | (0x8000 if vf else 0) | \
                    (0x2000 if prio.get(i, 0) >> q & 1 else 0)
                table[8 * i + 2 * q:8 * i + 2 * q + 2] = struct.pack("<H", word)
    if float_ids:                   # (roof_float: its quadrants name its own tiles, in the palette that fits it best)
        pics_ = [(np.asarray(Image.open(os.path.join(ASSETS, nm + ".png")).convert("RGBA"))[..., 3], roof_rgb(nm))
                 for nm in (spec["roof"], spec["roof_after"])]
        x0, y0, fw, fh = 8 * fbox[0], 8 * fbox[1] - FLOAT_PAD, 8 * fbox[2], 8 * fbox[3] + 2 * FLOAT_PAD
        px = np.concatenate([rgb[y0:y0 + fh, x0:x0 + fw][a[y0:y0 + fh, x0:x0 + fw] > 0] for a, rgb in pics_])
        nfloat = fbox[2] * fbox[3]  # (its tiles: a run of the field archive's free slots, BG tiles $100+)
        pool, at0 = (rtiles, ROOF_TILE) if spec.get("spread") else (tiles, 0x100)
        fr = sorted(pool.free)
        start = next((fr[k] for k in range(len(fr) - nfloat + 1) if fr[k + nfloat - 1] - fr[k] == nfloat - 1), None)
        if start is None:
            raise BuildError(f"{name}: no {nfloat} free tile slots in a row for roof_float")
        pool.free = [n for n in pool.free if not start <= n < start + nfloat]
        float_tile = at0 + start
        pf = min(range(len(pals)), key=lambda k: sum(min(_dist(int(c), d) for d in pals[k]) for c in set(px.tolist()))) if not fit \
            else min(range(len(pals)), key=lambda k: palfit.dist(np.concatenate([px, pals[k]]))[:len(px), len(px):].min(1).sum())
        for (c, r), i in float_ids.items():
            for q in fquads(r, c):
                tx, ty = 2 * (c + 1) + (q & 1) - fbox[0], 2 * r + (q >> 1) - fbox[1]
                word = (float_tile + tx * fbox[3] + ty) | PALS[pf] << 10 | 0x2000
                table[8 * i + 2 * q:8 * i + 2 * q + 2] = struct.pack("<H", word)
        streams = []                # per picture, per column: planes 0-1 then planes 2-3, 2 bytes a pixel row
        for a, rgb in pics_:
            out = bytearray()
            for tx in range(fbox[2]):
                p01, p23 = bytearray(), bytearray()
                for y in range(fh):
                    row = [0] * 8
                    for x in range(8):
                        X, Y = x0 + 8 * tx + x, y0 + y
                        if a[Y, X] > 0:
                            cc = int(rgb[Y, X])
                            row[x] = 1 + (pals[pf].index(cc) if cc in pals[pf] else
                                          pals[pf].index(palfit.near(pals[pf])(cc) if fit else min(pals[pf], key=lambda d: _dist(cc, d))))
                    pl = [sum(((v >> k) & 1) << (7 - x) for x, v in enumerate(row)) for k in range(4)]
                    p01 += bytes(pl[0:2])
                    p23 += bytes(pl[2:4])
                out += p01 + p23
            streams.append(bytes(out))
        for a, _ in pics_:         # (what bobs must stay in the box: nothing in its padding rows or next to it)
            if (a[y0:y0 + FLOAT_PAD, x0:x0 + fw] > 0).any() or (a[y0 + fh - FLOAT_PAD:y0 + fh, x0:x0 + fw] > 0).any() \
                    or (a[y0:y0 + fh, x0 - 1] > 0).any() or (a[y0:y0 + fh, x0 + fw] > 0).any():
                raise BuildError(f"{name}: roof_float's box cuts its picture")
        float_ext = dict(tile=float_tile, w=fbox[2], h=fbox[3], pad=FLOAT_PAD, rows=fh, streams=streams, pal=PALS[pf])
        print(f"{name}: roof_float = {fbox[2]} x {fbox[3]} tiles from {float_tile:03X}, palette {PALS[pf]}, "
              f"{len(streams[0])} bytes a picture")
    # roof_after: the roof once a one-shot picture is sent (3-1: no bubble): cells whose tiles' priority changes get an id of
    # their own (the same tiles), drawn by the stage's code then
    after = {}
    if "roof_after" in spec and not bg1_roof:
        rpic2 = np.asarray(Image.open(os.path.join(ASSETS, spec["roof_after"] + ".png")).convert("RGBA"))[..., 3]
        keep, roofpic = roofpic, rpic2
        for r in range(13):
            for c in range(16):
                i = int(grid[r, c])
                b2 = roof_bits(r, c)
                if b2 != prio.get(i, 0):
                    ws = bytearray(table[8 * i:8 * i + 8])
                    for q in range(4):
                        w = struct.unpack("<H", ws[2 * q:2 * q + 2])[0] & ~0x2000 | (0x2000 if b2 >> q & 1 else 0)
                        ws[2 * q:2 * q + 2] = struct.pack("<H", w)
                    j = count
                    count += 1
                    table += ws
                    cells.append((j, None, colls[(c, r)]))
                    after[(c, r)] = j
        roofpic = keep
    # burning frames (palette 3)
    burn = os.path.join(ASSETS, spec.get("soft_of", name) + "_burn.png")       # SB1's own pictures (5 of its 6, from its VRAM)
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
    if len(bpal) > 15 and fit:
        bpal = palfit.fit([fr for fr in frames], [1] * len(frames), 1)[0][0]
    if len(bpal) > 15:
        bpal = _palettes([fr for fr in frames], cap=15, most=1)[0][0]
    for k, fr in enumerate(frames):
        first = BURN_FIRST - 4 * k
        for q, t in enumerate(_split(fr)):
            idx, a = _index(t, bpal, palfit.near(bpal) if fit else None)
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
        if len(f1) > 16:
            print(f"{name}: animation {g} = {len(f1)} tiles x {len(frames_)} pictures")
    if spec.get("flames_only") and not shock:    # no animation, only the flames over its floor (the task sends them):
        shock.append(dict(vram=0x1000 + 16, frames=[bytes(tiles.data[32:64])], tiles=1, hold=255))   # (tile 1 as is)
    # ---- archive ----
    packed = lz.compress(bytes(tiles.data))
    a = rb.alloc([r for r in (["free_cd_zone3"] if fit else []) + list(("free_cd_stage2", "free_cd_stage45", "free_c9_sheets", "free_c8_sheets", "obj_f9",
                              "obj_f8", "bulk")) if r in rb.regions], packed,
                 f"{name}: BG tiles (set 4 archive {gfx:02X}, LZ)")
    a_arc = a
    ent = bytes(rb.d[off(sentry):off(sentry) + 2]) + struct.pack("<H", len(tiles.data)) + a.to_bytes(3, "little") +         bytes([rb.d[off(sentry) + 7]])
    ext = {} if float_ext is None else {"float": float_ext}
    if roof_set:
        used_r = ROOF_MAX - len(rtiles.free)
        ra = rb.alloc([r for r in (["free_cd_zone3"] if fit else []) + list(("free_cd_stage2", "free_cd_stage45", "free_c9_sheets", "free_c8_sheets", "obj_f9",
                                   "obj_f8", "bulk")) if r in rb.regions], lz.compress(bytes(rtiles.data[:32 * used_r])),
                      f"{name}: its roof's BG1 tiles (set 4 archive {ROOF_ARCS[name]:02X}, LZ)")
        ext["roof_entry"] = struct.pack("<HH", 16 * ROOF_TILE, 32 * used_r) + ra.to_bytes(3, "little") + \
            bytes([rb.d[off(sentry) + 7]])
        print(f"{name}: roof = {len(roof_ids)} cells, {len(roof_set)} metatiles, {used_r} tiles")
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
    if fit:                         # (BG palette 7: SB5's stages stop at 6, its CGRAM was the last screen's)
        cnt = 16 * (8 - first_row)
        colors += [0] * (cnt - len(colors))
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
    if spec.get("flames_field"):    # (3-1: its roof is BG1, over the flames as over the sprites: flames on the BG2
        if len(fcols) > len(FLAME_FLOOR):       # field, round its most common cell (the water), in its 7 most used colors)
            keep = fcols[:len(FLAME_FLOOR)]
            near = lambda c: min(keep, key=lambda k: sum((((c >> s_) & 31) - ((k >> s_) & 31)) ** 2 for s_ in (0, 5, 10)))
            fcell = np.vectorize(lambda c: c if c in keep else near(c))(fcell)
            fcols = keep
        flames = _flame_tiles(fcell, fcols)
        for k, i in enumerate(FLAME_FLOOR):
            colors[o + i] = fcols[min(k, len(fcols) - 1)]
    elif shock and ("src_arc" not in spec or spec.get("see_through")):    # (a BG2 field with animations)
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
    if spec.get("bg1"):             # the World 3 Hall: its portal beams instead of flames (BG1, world3.hall_beams)
        flames, bpals, _, frames = spec["bg1"]()
        # Synchronized rows fit the remaining ROM banks individually (3 at most beside the chip's: asm/stage_anim.asm !RTROWS).
        for start in range(0, len(frames[0]), 16 * 32):
            group = [frame[start:start+16*32] for frame in frames]
            shock.append(dict(hold=8, frames=group,
                              regs=("free_cd_zone3", "stream_ef")[::1 if len(group[0]) == 16 * 32 else -1], tiles=len(group[0]) // 32,
                              vram=FLAME_VRAM + (len(flames) + start) // 2))
        for row, pal in bpals.items():
            put(row, pal)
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
        a, ptrs, seen, kept = start + 2 * len(blobs), [], {}, []
        for b in blobs:                         # (a roof archive's id names its stage's palette: stored once)
            if b not in seen:
                seen[b] = a & 0xFFFF
                kept.append(b)
                a += len(b)
            ptrs.append(seen[b])
        ext["pal"] = rb.alloc("bulk", struct.pack(f"<{len(ptrs)}H", *ptrs) + b"".join(kept),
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
    _put_map(rb, name, mp, grid)
    words = {i: [struct.unpack("<H", table[8 * i + 2 * q:8 * i + 2 * q + 2])[0] for q in range(4)]
             for i, _, _ in cells}
    return dict(after=after, roof=roof_ids, roof_after=roof_after, roof_base=roof_base, roof_quads=roof_quads, roof_quads2=roof_quads2, metatiles=count, tiles=used, palettes=len(pals), approx=approx, bytes=len(packed), ext=ext, anim=shock, variants=variants,
                grid=grid, anim_slots=anim_slots, pals=pals, pal_ids=list(PALS),
                family=dict(at=a_arc, size=len(tiles.data), tile1=bytes(tiles.data[32:64]), bpal=bpal, fcell=fcell, fcols=fcols,
                            floor=floor, words=words, soft=soft),
                blink=[(c, r, words[a], words[b]) for c, r, a, b in blink],
                gate=[(c, r, words[a], words[b]) for c, r, a, b in gates])


def _put_map(rb, name, mp, grid):
    lst = _p24(rb, 0xD0A000 + 3 * (mp - 1))
    # The map loader follows a 24-bit pointer. Keep E4 available for co-op.
    map_region = ["c0_pad", "bulk"]
    m = rb.alloc(map_region, lz.compress(bytes(grid.flatten())), f"{name}: map {mp} (16 x 13 metatiles, LZ)")
    rb.patch(lst, bytes(rb.d[off(lst):off(lst) + 3]), m.to_bytes(3, "little"), f"{name}: map {mp} -> SB1 layout")


def build_member(rb, name, spec, base):
    """A stage drawn with another stage's field (`family`: 3-7 and 3-8 in the Hall): its archive, metatiles, collisions and
    field colors; its own are the map (`base`'s variant of this name), BG palettes 2 (the flames) and 3 (the burning block)
    and the archive's VRAM place (its layer: src_arc's entry)."""
    fam = base["family"]
    grid = base["grid"].copy()
    for (c, r), i in base["variants"][name].items():
        grid[r, c] = i
    sentry = 0xE30000 + _w(rb, 0xC01C96 + 2 * 4) + 8 * (spec["src_arc"] - 1)
    ent = bytes(rb.d[off(sentry):off(sentry) + 2]) + struct.pack("<H", fam["size"]) + fam["at"].to_bytes(3, "little") + \
        bytes([rb.d[off(sentry) + 7]])
    old = 0x810000 + _w(rb, 0x810000 + _w(rb, 0xC00379 + 2 * 4) + 2 * (spec["src_pal"] - 1))
    dest, cnt = _w(rb, old), _w(rb, old + 2)
    if dest != 0x20:
        raise BuildError(f"{name}: palette {spec['src_pal']:02X} is not BG palettes 2-6")
    colors = [_w(rb, old + 4 + 2 * i) for i in range(cnt)]

    def put(row, pal):
        o = (row - 2) * 16
        colors[o:o + 16] = [colors[o]] + list(pal) + [0] * (15 - len(pal))
    put(BURN_PAL, fam["bpal"])
    fcols, anim = fam["fcols"], []
    if spec.get("flames_only") and 1 < len(fcols) <= len(FLAME_FLOOR):      # (3-8: its field is BG1, the flames on it too)
        anim = [dict(vram=0x1000 + 16, frames=[fam["tile1"]], tiles=1, hold=255, flames=_flame_tiles(fam["fcell"], fcols))]
        for k, i in enumerate(FLAME_FLOOR):
            colors[i] = fcols[min(k, len(fcols) - 1)]
    elif spec.get("flames_only"):
        raise BuildError(f"{name}: its floor has {len(fcols)} colors")
    else:
        for i in FLAME_FLOOR:
            colors[i] = fam["floor"]
    for i, w in zip(explosions.FIRE, explosions.fire_words()):
        colors[i] = w
    for p, pal in zip(PALS, base["pals"]):
        put(p, pal)
    cnt = 16 * (spec.get("pal_rows", 7) - 2)
    data = struct.pack("<HH", dest, cnt) + b"".join(struct.pack("<H", c) for c in colors[:cnt])
    at, old_s, new_s = spec["script"]
    rb.patch(at, bytes.fromhex(old_s), bytes.fromhex(new_s), f"{name}: stage field ids ({at:06X})")
    _put_map(rb, name, spec["map"], grid)
    return dict(base, grid=grid, variants={}, bytes=0, approx=0, anim=anim, blink=[], gate=[],
                ext=dict(arc_entry=ent, pal_data=data, theme=base["ext"]["theme"]))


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
    # set 4 palette $0C: named only by `2A 0C` in stages $2C / $2D's scripts, which 3-2 / 3-3 rewrite (2A $Fx); its table entry
    # ($81:ABF8) is the only pointer to it, and no other set's table window reaches that entry
    ("free_81_pal0c", 0x81B250, 132, 0xA7AC496E, "freed SB5 stage palette (set 4 palette $0C: 3-2 / 3-3's), bank $81"),
    # set 4 archives $0B-$0F (SB5's ZONE 3 tiles of stages $2B-$35: 3-1 .. 3-8 load their own, 27 Ex / Fx; $34 / $35 are out
    # of the chain, as World 2's $1D-$22) and palettes $0B / $0D (2A 0B / 2A 0D only in those stages' type 02 scripts; $0E stays:
    # stage 3's script names it); their table entries ($E3:C658+, $81:ABF6 / $81:ABFA) are the only pointers (sets 3 / 6 would
    # need ids $A1+ / $A4+, named nowhere). The first byte of $0B stays (LZ reader)
    ("free_cd_zone3", 0xCD6EF6, 15910, 0xF2E3C094, "freed SB5 stage tiles (set 4 archives $0B-$0F: ZONE 3's, LZ)"),
    ("free_81_pal0b", 0x81B1CC, 132, 0x1BB72C39, "freed SB5 stage palette (set 4 palette $0B: 3-1 / 3-6's), bank $81"),
    ("free_81_pal0d", 0x81B2D4, 164, 0x342C9F91, "freed SB5 stage palette (set 4 palette $0D: 3-4 / 3-5's), bank $81"),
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


EXT_LO = 0xE0                   # set 4 ids $F0-$FF, then $E0-$EF (SB5's set 4 has 69 archives): the World 1 entries
                                # (asm/world1.asm arc_entry, asm/bombers.asm pal_lookup: !EXTLO)


def next_id(i):
    """The set 4 id after i in the World 1 entries' order ($F0 .. $FF, $E0 .. $EF)."""
    if i == 0xFF:
        return EXT_LO
    if i == EXT_LO + 15:
        raise BuildError("sb1_stages: no set 4 id left after $EF (asm/world1.asm arc_entry)")
    return i + 1


def apply(rb):
    # stages built from SB5's own archive / palette first (those are freed next), then the ones in new tables
    out = {name: build(rb, name, spec) for name, spec in STAGES.items() if not (spec.get("new_theme") or spec.get("family"))}
    out.update({name: build_member(rb, name, spec, out[spec["family"]]) for name, spec in STAGES.items() if spec.get("family")})
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)
    out["kicks"] = kick_blocks(rb)
    ext = [n for n, s in STAGES.items() if s.get("ext")][0]
    late = []                               # ext_late stages' entries after the kicked blocks' ($F5: 2-5, $F6: 2-6, ...)
    for name, spec in STAGES.items():       # and World 3's roof tiles (ROOF_ARCS), in id order (next_id)
        if spec.get("ext_late"):
            if spec["arc"] != spec["pal"]:
                raise BuildError(f"{name}: its archive and palette ids differ")
            late.append(dict(id=spec["arc"], stage=spec["stage"], arc=out[name]["ext"]["arc_entry"],
                             pal=out[name]["ext"]["pal_data"]))
        if "roof_entry" in out.get(name, {}).get("ext", {}):
            late.append(dict(id=ROOF_ARCS[name], stage=spec["stage"], arc=out[name]["ext"]["roof_entry"],
                             pal=out[name]["ext"]["pal_data"]))
    kicks = STAGES[ext]["kicks"]
    for k in sorted(late, key=lambda k: (k["id"] - 0xF0) & 0xFF):
        if k["id"] != next_id(kicks[-1]["id"]):
            raise BuildError(f"stage ${k['stage']:02X}: set 4 id ${k['id']:02X}, ${next_id(kicks[-1]['id']):02X} expected")
        kicks.append(k)
    out.update({name: build(rb, name, spec) for name, spec in STAGES.items() if spec.get("new_theme")})
    out["anim"] = _anim_code(rb, [(spec, a) for name, spec in STAGES.items() for a in out[name]["anim"]])
    return out


ANIM_ASM = os.path.join(ROOT, "asm", "stage_anim.asm")


def _anim_code(rb, anims):
    """asm/stage_anim.asm: per animated stage [stage, frames held, frames, VRAM word, block size, first
    block (long)] in a table; a stage's blocks in one bank (the task copies them with MVN: mvnb)."""
    if not anims:
        return 0
    from .. import asar
    from . import unpack
    rows = []                       # (each stage's pictures and flames: one allocation, in one bank; asm/stage_anim.asm
    regs = [r for r in ("free_cd_stage2", "free_cd_stage45", "obj_f9", "obj_f8", "free_c9_sheets", "free_c8_sheets",
                        "free_c7_sheets", "stream_ef", "objmap2", "free_cd_zone3", "bulk") if r in rb.regions]           # mvnb: up to 6 banks)
    for spec, a in anims:
        a["stored"] = b"" if spec.get("anim_unsent") and not a["hold"] else b"".join(a["frames"])   # (the Hall's chip: its
        data = a["stored"] + (a.get("flames") or b"")                    # tiles are written by asm/w3hall.asm, never from here)
        name = (f"World 1: animated BG tiles of stage ${spec['stage']:02X} ({len(a['frames'])} x {a['tiles']} tiles"
                + (", flames over its floor" if a.get("flames") else "") + ")")
        at = unpack.stage_put(spec.get("anim_stages", (spec["stage"],)), data, name, need=False)
        if at is None:
            at = rb.alloc(a.get("regs", regs), data, name)
        rows.append((spec, a, at))
    banks = sorted({at >> 16 for _, _, at in rows})
    if len(banks) > 6:
        raise BuildError(f"animated tiles in {len(banks)} banks (asm/stage_anim.asm mvnb: 6)")
    src = 0
    table = bytearray()
    by_stage = {}                   # a stage's animations: consecutive rows (the task runs them all); anim_stages:
    for spec, a, o in rows:         # the other stages drawing the same field (1-6's three duels)
        for st in spec.get("anim_stages", (spec["stage"],)):
            by_stage.setdefault(st, []).append((a, o))
    if max(len(lst) for lst in by_stage.values()) > 4:     # (asm/stage_anim.asm copies a stage's rows to !RT: !RTROWS)
        raise BuildError("animated tiles: more than 4 rows for a stage")
    for st, a, o in [(st, a, o) for st, lst in by_stage.items() for a, o in lst]:
        fl = a.get("flames") or b""
        hold = a["hold"]
        if st in world3.MADE and st not in world3.WATER:     # 3-1's water, 3-2's lava: sent from ROM by the NMI (asm/w3stage.asm sea: no
            world3.WATER[st] = dict(at=src + o, hold=hold, vram=a["vram"], size=len(a["frames"][0]), n=len(a["frames"]))
            hold = 0                                     # copy to SB5's queue, and it moves on during the pause)
        table += bytes([st, hold, len(a["frames"])]) + struct.pack(
            "<HH", a["vram"], len(a["frames"][0])) + (src + o).to_bytes(3, "little") + struct.pack(
            "<HHH", FLAME_VRAM, len(fl), (src + o + len(a["stored"])) & 0xFFFF)
    table.append(0xFF)
    t = rb.alloc("bulk", bytes(table), "World 1: animated stages (stage, hold, frames, VRAM, size, tiles)")
    region = rb.regions["bulk"]
    defs = {"ORG": f"${region.cursor:06X}", "TABLE": f"${t:06X}", "NB": str(len(banks)),
            **{f"BANK{k}": f"${(banks + [0] * 6)[k]:02X}" for k in range(6)},
            "FASTST": f"${world3.HALL:02X}", "FDELAYF": "6"}
    runs, syms = asar.assemble_into(rb.d, ANIM_ASM, defs)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"stage_anim.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "World 1: animated stage tiles, task (asm/stage_anim.asm)")
    return syms["anim_start"]
