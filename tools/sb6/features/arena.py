"""Arenas: SB6 Unity's battle stages (24 themes x 5 layouts), the rooms made by the generator and the stages of the editor.

Every arena is the same stage to the engine: a map of 13 x 11 cells whose metatile ids mean the same thing in every
theme (`IDS`), so that a layout can be drawn with any of them:

  0 nothing, 1 the ground, 2 the soft block (SB5's id), 3 the wall, 4 the theme's other wall, 5 / 6 the ground
  under a wall / the other wall (their shadow), 7-9 the same three where no soft block may fall (Unity's reserved cells:
  round the starts), FRAME + n the cells of the border.

A theme (`theme`) = its BG tiles (set 4 archive `ARC`, SB5's LZ, tiles $100-$1AF), its colors (set 4 palette `ARC`: BG
palettes 2 flames, 3 the burning block, 4 / 5 the theme, 6 the mechanisms) and its tables (metatiles, then collisions),
all made here from assets/battle/theme_<n>.png and frame_<n>.png (tools/unity_battle_assets.py).
"""
import json
import os
import struct

import numpy as np
from PIL import Image

from . import arena_rooms, explosions, gimmicks as gm
from .. import asar, lz, mdtable, memo
from ..mdtable import ARENA, ARENA_END, ARENA_ID, ARENA_THEME, UNPACK_BASE
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import unpack, world2
from .sb1_stages import BURN_FIRST, BURN_TILES, _decode_4bpp, FLAME_FLOOR, N_TILES, _burn_frames, _index, _pic, _split, _Tiles
from .world_map import _dist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "assets", "battle")
ARC = ARENA_ID                  # set 4 archive / palette id: the current arena's theme
W, H = 13, 11
GROUND, SOFT, WALL, WALL2, FOOT, FOOT2, KEPT = 1, 2, 3, 4, 5, 6, 7
NO_SOFT = 0x40                  # collision: SB5's scatter leaves the cell alone
N_IDS = 256                     # ids a blob has room for (its metatiles, then its collisions)
SEATS = 5                       # a battle's bombers (Unity: 6)
FRAME = 0x10                    # border cells, in reading order
PALS = (4, 5)                   # the theme's BG palettes (6 = the mechanisms')
MAGENTA = 0x7C1F
FRAME_CELLS = [(c, r) for r in range(13) for c in range(16) if not (1 <= c <= W and 1 <= r <= H)]
COUNT = FRAME + len(FRAME_CELLS)
THEMES = [str(n) for n in range(1, 25)]
MAX_TILES = 104                 # a theme's own tiles; the rest of the archive is the mechanisms'


def _rgb(path, ground=False):
    """BGR555 of a picture; ground = its see-through pixels are the ground's (MAGENTA), as in Unity, not black."""
    img = np.asarray(Image.open(os.path.join(ASSETS, path)).convert("RGBA")).astype(np.int32)
    a = img >> 3
    c = a[..., 0] | a[..., 1] << 5 | a[..., 2] << 10
    return np.where(img[..., 3] < 128, MAGENTA if ground else 0, c)


def _fewer(quads, room):
    """At most `room` different tiles (flips count once): the nearest pair becomes the more used one (a sea's border)."""
    def flips(t):
        return [t, t[:, ::-1], t[::-1], t[::-1, ::-1]]
    kinds, of = {}, []
    for _, _, t in quads:
        k = min(range(4), key=lambda j: flips(t)[j].tobytes())
        c = flips(t)[k]
        kinds.setdefault(c.tobytes(), [c, 0])[1] += 1
        of.append((c.tobytes(), k))
    if len(kinds) <= room:
        return quads
    keys = list(kinds)
    ch = np.stack([np.stack([kinds[k][0] >> s & 31 for s in (0, 5, 10)], -1) for k in keys]).astype(np.int32)
    n = len(keys)
    dist = np.full((n, n), 1 << 40, np.int64)
    turn = np.zeros((n, n), np.int8)
    for j, f in enumerate((ch, ch[:, :, ::-1], ch[:, ::-1], ch[:, ::-1, ::-1])):
        for a in range(n):
            d = ((f - ch[a]) ** 2).sum((1, 2, 3))         # (b turned by j against a)
            better = d < dist[a]
            dist[a][better], turn[a][better] = d[better], j
    np.fill_diagonal(dist, 1 << 40)
    alive, to = set(range(n)), {}
    uses = np.array([kinds[k][1] for k in keys])
    while len(alive) > room:
        a, b = divmod(int((dist * np.minimum(uses[:, None], uses[None, :])).argmin()), n)
        if uses[a] < uses[b] or (uses[a] == uses[b] and a > b):
            a, b = b, a
        to[b] = (a, int(turn[a, b]))
        uses[a] += uses[b]
        alive.discard(b)
        dist[b, :] = dist[:, b] = 1 << 40
    pos = {k: i for i, k in enumerate(keys)}
    out = []
    for (cell, q, _), (k, j) in zip(quads, of):
        i = pos[k]
        while i in to:                  # (flips are their own inverse and commute: XOR)
            i, t2 = to[i]
            j ^= t2
        out.append((cell, q, flips(kinds[keys[i]][0])[j]))
    return out


def _two_palettes(tiles):
    """Two palettes of 15 colors for the tiles (lists of colors): the least used colors go to their nearest until it fits."""
    use = {}
    for t in tiles:
        for c in t.reshape(-1).tolist():
            if c >= 0:
                use[c] = use.get(c, 0) + 1
    near = {c: c for c in use}
    while True:
        sets = sorted({frozenset(near[c] for c in t.reshape(-1).tolist() if c >= 0) for t in tiles}, key=lambda s: (-len(s), sorted(s)))
        pals = [set(), set()]
        for s in sets:
            fit = [p for p in pals if len(p | s) <= 15]
            if not fit:
                break
            best = min(fit, key=lambda p: (len(p | s) - len(p), -len(p)))
            best |= s
        else:
            return [sorted(p) for p in pals], near
        live = sorted(set(near.values()))
        a, b = min(((x, y) for x in live for y in live if x != y),
                   key=lambda p: (_dist(p[0], p[1]) * min(use[p[0]], 400), p))
        for c, n in near.items():       # (a = the one that goes: weighed by its use)
            if n == a:
                near[c] = b
        use[b] += use[a]


@memo.disk("sb6.features.gimmicks", "sb6.features.sb1_stages", "sb6.features.explosions", "sb6.snesgfx", "sb6.lz")
def _theme(sheet, frame, names=(), burning=None):
    """(archive LZ, raw archive, 96 colors from CGRAM $20, metatiles, collisions, slots used, colors merged, the shocks' rest color).
    names: its mechanisms (features/gimmicks.py); burning: Unity's pictures of its block destroyed (None: our own fire)."""
    cells = {}
    for i, (n, col) in enumerate(((GROUND, 0), (WALL, 0x80), (SOFT, 0x30), (WALL2, 0x80), (FOOT, 0), (FOOT2, 0))):
        c = sheet[:, 16 * i:16 * i + 16].copy()
        c[c == MAGENTA] = -1
        cells[n] = (c, col)
    ground = cells[GROUND][0]
    for n, other in ((WALL, GROUND), (SOFT, WALL), (WALL2, WALL), (FOOT, GROUND), (FOOT2, FOOT)):
        c, col = cells[n]
        if (c < 0).all():
            c = cells[other][0]         # (a theme without the piece shows the usual one)
        cells[n] = (np.where(c < 0, ground, c), col)
    for k, (c, r) in enumerate(FRAME_CELLS):
        p = _pic(frame, r, c, True)
        cells[FRAME + k] = (np.where(p == MAGENTA, ground, p), 0x80)
    for n, other in ((KEPT, GROUND), (KEPT + 1, FOOT), (KEPT + 2, FOOT2)):
        cells[n] = (cells[other][0], NO_SOFT)
    order = sorted(cells)
    quads = [(n, q, t) for n in order for q, t in enumerate(_split(cells[n][0]))]
    quads = _fewer(quads, MAX_TILES)
    pals, near = _two_palettes([t for _, _, t in quads])
    tiles = _Tiles(bytes(32 * N_TILES), [n for n in range(1, N_TILES) if n not in BURN_TILES])
    table, coll = bytearray(8 * gm.LAST), bytearray(gm.LAST)
    lut = np.vectorize(lambda c: near.get(c, c))
    for n, q, t in quads:
        t = lut(t)
        s = set(t.reshape(-1).tolist())
        p = next(k for k, pal in enumerate(pals) if s <= set(pal))
        i, hf, vf = tiles.add(_index(t, pals[p])[0])
        w = (0x100 + i) | PALS[p] << 10 | (0x4000 if hf else 0) | (0x8000 if vf else 0)
        table[8 * n + 2 * q:8 * n + 2 * q + 2] = w.to_bytes(2, "little")
    for n, (_, col) in cells.items():
        coll[n] = col
    coll[0] = 0x80
    colors = [0] * 96
    g = ground.reshape(-1).tolist()
    floor = max(set(g), key=lambda c: (g.count(c), c))
    if names:                               # the mechanisms, palettes 6 and 7
        arts = {n: gm.picture(gm.PIECES[gm.ID[n] - gm.FIRST], ground, cells[WALL][0]) for n in names}
        pic = {}
        for k in (6, 7):
            mine = [n for n in names if gm.PIECES[gm.ID[n] - gm.FIRST].pal == k]
            fixed = (gm.FIXED7 + [gm.SHOCK]) if k == 7 else []
            pal, near2 = gm.palette([arts[n] for n in mine], fixed, 15 - len(fixed))
            entry = {c: i + 1 for i, c in enumerate(fixed + pal)}
            for i, c in enumerate(fixed + pal):
                colors[16 * (k - 2) + 1 + i] = floor if c == gm.SHOCK else c
            for n in mine:
                pic[n] = np.vectorize(lambda c: entry[near2.get(int(c), int(c))])(arts[n]).astype(np.int32)
        quads2 = _fewer([(n, q, t) for n in names for q, t in enumerate(_split(pic[n]))], len(tiles.free)) if _count(pic, names) > len(tiles.free) else \
            [(n, q, t) for n in names for q, t in enumerate(_split(pic[n]))]
        for n, q, t in quads2:
            p, m = gm.PIECES[gm.ID[n] - gm.FIRST], gm.ID[n]
            i, hf, vf = tiles.add(t.astype(np.uint8))
            w = (0x100 + i) | p.pal << 10 | (0x2000 if p.prio else 0) | (0x4000 if hf else 0) | (0x8000 if vf else 0)
            table[8 * m + 2 * q:8 * m + 2 * q + 2] = w.to_bytes(2, "little")
            coll[m] = p.col
    frames = _burn_frames(cells[SOFT][0]) if burning is None else [burning[:, 16 * k:16 * k + 16].astype(np.int32) for k in range(5)]
    frames = [np.where((fr < 0) | (fr == MAGENTA), ground, fr) for fr in frames]      # (the field has nothing under it: its holes show the ground)
    burn, near3 = gm.palette(frames, [], 15)
    for k, fr in enumerate(frames):
        for q, t in enumerate(_split(np.vectorize(lambda c: near3[int(c)])(fr))):
            a = BURN_FIRST - 4 * k + q
            tiles.data[32 * a:32 * a + 32] = encode_4bpp(_index(t, burn)[0])
    for i in FLAME_FLOOR:
        colors[i] = floor
    for i, w in zip(explosions.FIRE, explosions.fire_words()):
        colors[i] = w
    for row, pal in ((3, burn), (PALS[0], pals[0]), (PALS[1], pals[1])):
        colors[16 * (row - 2) + 1:16 * (row - 2) + 1 + len(pal)] = pal
    raw = bytes(tiles.data)
    shown = {int.from_bytes(table[i:i + 2], "little") & 0xFF for i in range(0, len(table), 2) if any(table[i:i + 2])} | set(BURN_TILES)
    holes = [i for i in sorted(shown) if (_decode_4bpp(raw[32 * i:32 * i + 32]) == 0).any()]
    if holes:                               # (a hole shows CGRAM 0: the black behind blocks the owner saw)
        raise BuildError(f"arena theme: see-through pixels in field tiles {holes}")
    used = N_TILES - 1 - len(BURN_TILES) - len(tiles.free)
    return lz.compress(raw), raw, colors, bytes(table), bytes(coll), used, sum(k != v for k, v in near.items()), floor


def _count(pic, names):
    seen = set()
    for n in names:
        for t in _split(pic[n]):
            seen.add(min(f.tobytes() for f in (t, t[:, ::-1], t[::-1], t[::-1, ::-1])))
    return len(seen)


EXTRA = arena_rooms.extra()                      # pieces a theme carries besides its layouts' (the generator, the editor)


def theme(name):
    sheet, frame = _rgb(f"theme_{name}.png", True), _rgb(f"frame_{name}.png")
    if sheet.shape != (16, 96) or frame.shape != (208, 272):
        raise BuildError(f"arena theme {name}: its pictures are not 6 cells and 17 x 13 cells")
    burning = _rgb(f"burn_{name}.png", True) if os.path.exists(os.path.join(ASSETS, f"burn_{name}.png")) else None
    return _theme(sheet, frame, tuple(gm.pieces(int(name), layouts()[int(name)], EXTRA.get(int(name), ()))), burning)


def _stage1(variant):
    """Unity's stage 1 (BattleArenaLayout IsWall / Spawn): the classic grid, four walls more, four rooms, inner starts, all items."""
    def wall(x, y):
        if x & 1 and y & 1:
            return True
        if variant == 1:
            return y in (1, 9) and x in (2, 10)
        if variant != 2:
            return False
        if x in (1, 11):
            return 1 <= y <= 9
        if y in (1, 9):
            return x == 6
        return y in (3, 7) and x in (4, 8)
    inset = {1: 4, 3: 2}.get(variant, 0)
    starts = [(inset, inset), (W - 1 - inset, inset), (inset, H - 1 - inset), (W - 1 - inset, H - 1 - inset), (2, 5), (10, 5)]
    rows = [["#" if wall(x, y) else "." for x in range(W)] for y in range(H)]
    for x, y in starts:
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            if 0 <= x + dx < W and 0 <= y + dy < H and rows[y + dy][x + dx] == ".":
                rows[y + dy][x + dx] = "+"
    for k, (x, y) in enumerate(starts):
        rows[y][x] = str(k + 1)
    return ["".join(r) for r in rows]


def layouts():
    """{stage: [5 layouts of 11 rows of 13 symbols]} (assets/battle/arenas.json, tools/unity_battle_assets.py)."""
    a = json.load(open(os.path.join(ASSETS, "arenas.json"), encoding="utf-8"))
    a.setdefault("11", a["10"])       # (Unity's PowerZone: both stages)
    out = {n: list(a.get(str(n), [])) for n in range(1, 25)}
    out[1] = [_stage1(v) for v in range(5)]
    out[2] = [_stage1(0)] + out[2]
    for n in range(3, 16):            # (Unity's shared pillar grid, whatever the drawing says)
        out[n] = [["".join("#" if x & 1 and y & 1 and ch != "O" else ch for x, ch in enumerate(r)) for y, r in enumerate(v)] for v in out[n]]
    if any(len(v) != 5 or any(len(m) != H or any(len(r) != W for r in m) for m in v) for v in out.values()):
        raise BuildError("arenas: 24 stages of 5 layouts of 13 x 11 cells expected")
    return out


# walls drawn with the theme's other wall / the usual one, a stage; every other symbol but '.' is a cell without soft blocks
WALLS2 = {}
BLOCKS = {21: 52, 20: 52, 19: 57, 18: 46, 17: 64, 16: 42, 15: 60, 14: 68, 13: 70, 12: 55, 11: 0, 10: 0, 9: 68, 8: 56, 7: 77,
          6: 71, 5: 67, 4: 48, 3: 63, 2: 76, 1: 75, 22: 60, 23: 60, 24: 55}      # Unity's BlockCount


def cells(stage, rows):
    """The 143 metatile ids of a layout, its starts (y * 16 + x on the map) and its soft blocks."""
    ids, starts, room, at = bytearray(), {}, 0, gm.place(stage, rows)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in "123456":
                starts[int(ch)] = (y + 1) * 16 + x + 1
            n = WALL if ch == "#" else WALL2 if ch in WALLS2.get(stage, "") else GROUND if ch == "." else KEPT
            n = gm.ID[at[x, y]] if (x, y) in at else n
            room += n == GROUND
            ids.append(n)
    if any(k + 1 not in starts for k in range(SEATS)):
        raise BuildError(f"arena {stage}: a start is missing")
    return bytes(ids), bytes(starts[k + 1] for k in range(SEATS)), min(BLOCKS[stage], max(0, room - 6))


def border():
    g = bytearray(16 * 13)
    for k, (c, r) in enumerate(FRAME_CELLS):
        g[16 * r + c] = FRAME + k
    return bytes(g)


def grid(stage, rows):
    """The 16 x 13 ids asm/arena.asm ar_grid writes."""
    g = np.frombuffer(border(), np.uint8).reshape(13, 16).copy()
    ids = cells(stage, rows)[0]
    for r in range(H):
        for c in range(W):
            n = ids[W * r + c]
            if n in (GROUND, KEPT):
                n = {WALL: (FOOT, KEPT + 1), WALL2: (FOOT2, KEPT + 2)}.get(int(g[r, c + 1]), (GROUND, KEPT))[n == KEPT]
            g[r + 1, c + 1] = n
    return g


def picture(name, g):
    """What the SNES shows of a map (RGB array): tests and previews."""
    _, raw, colors, table, *_ = theme(name)
    from .sb1_stages import _decode_4bpp
    out = np.zeros((208, 256, 3), np.uint8)
    for r in range(13):
        for c in range(16):
            for q in range(4):
                w = int.from_bytes(table[8 * int(g[r, c]) + 2 * q:8 * int(g[r, c]) + 2 * q + 2], "little")
                t = _decode_4bpp(raw[32 * (w & 0xFF):32 * (w & 0xFF) + 32])
                t = t[:, ::-1] if w & 0x4000 else t
                t = t[::-1] if w & 0x8000 else t
                rgb = np.array(colors)[t + 16 * ((w >> 10 & 7) - 2)]
                y, x = 16 * r + 8 * (q >> 1), 16 * c + 8 * (q & 1)
                out[y:y + 8, x:x + 8] = np.stack([(rgb >> s & 31) * 255 // 31 for s in (0, 5, 10)], -1)
    return out


# ---- ROM ------------------------------------------------------------------
ASM = os.path.join(ROOT, "asm", "arena.asm")
CARRIER = 0x11                  # the campaign stage (1-2) a made room is played on: its rules, HUD, exit and items
# the enemies of a made room, the easy ones first; a cast = at most 2 OBJ palettes (4 players and their Louies need the others)
CASTS = [(1, 1, 1, 1, 1, 1), (1, 8, 1, 8, 1, 1), (3, 6, 3, 2, 6, 3), (1, 0x0A, 1, 1, 0x0A, 1), (0x41, 0x42, 0x41, 0x42, 0x41, 0x42),
         (0x0C, 0x10, 0x0C, 0x0C, 0x10, 0x0C), (0x36, 0x04, 0x36, 0x04, 0x35, 0x36), (2, 3, 2, 6, 2, 3), (0x43, 0x44, 0x43, 0x44, 0x44, 0x43),
         (0x40, 0x41, 0x40, 0x42, 0x40, 0x41), (0x35, 0x04, 0x35, 0x36, 0x04, 0x36), (0x0C, 0x08, 0x08, 0x0C, 0x08, 0x0C)]
# the castle's (stage 24) enemies per layout, for its cells * @ % & (Unity's mini balloons; big ones; ghosts; knights and Dogmen; one of each)
CASTLE = ((1, 1, 0, 0), (0x10, 0x10, 0x10, 0), (0x11,) * 4, (8, 0, 0, 8), (0x0A,) * 4)       # (one kind each: a second OBJ palette takes a player's; one less in 1 and 2: 46-49 fps)
FAR = ("obj_f7", "pad_dfb", "obj_f0")       # where asm/arena2.asm goes
MODE = 0x74                     # the stage record every arena is played on (SB5's Battle stage 1, first variant)
LSIZE = W * H + SEATS + 1
SET4 = 0xE30000


def blob(stage):
    """What a stage opens in $7F: metatiles, collisions, its 5 layouts."""
    _, _, _, table, coll, _, _, floor = theme(str(stage))
    out = bytearray(table.ljust(8 * N_IDS, b"\0") + coll.ljust(N_IDS, b"\x80"))
    names = gm.pieces(stage, layouts()[stage], EXTRA.get(stage, ()))
    for n in ("pass", "passB"):             # (no picture of their own: the ground)
        out[8 * gm.ID[n]:8 * gm.ID[n] + 8], out[8 * N_IDS + gm.ID[n]] = out[8 * GROUND:8 * GROUND + 8], NO_SOFT
    ways, bits, cols, effs = (bytearray(N_IDS) for _ in range(4))
    for n in names:
        p, m = gm.PIECES[gm.ID[n] - gm.FIRST], gm.ID[n]
        ways[m], bits[m], cols[m], effs[m] = p.way, p.bits, p.col if p.col == gm.GRATE else 0, p.eff
    out += ways + bits + cols + effs + (bytes(gm.head(stage, gm.pieces(stage, layouts()[stage]))) + b"\0" + struct.pack("<H", floor)).ljust(16, b"\0")
    for rows in layouts()[stage]:
        ids, starts, blocks = cells(stage, rows)
        out += ids + starts + bytes([blocks])
    return bytes(out)


def gim_defs():
    h = lambda v: f"${v:02X}"
    d = {f"E_{n}": h(getattr(gm, "E_" + n)) for n in "POWDER SPIN LIGHT DYN ROCKET PORTAL REV FAST ICE SHOCK POWER CELLS RAILB MAGNET PUSH".split()}
    d.update({f"G_{n}": h(getattr(gm, "G_" + n)) for n in "SPRINGS BELTS LIGHTS SHOCK POWER RAILS".split()})
    d.update({f"BELT{i}": f"${gm.c15(c):04X}" for i, c in enumerate(gm.BELT)})
    d.update({f"POW{i}": f"${gm.c15(c):04X}" for i, c in enumerate(gm.POWDER)})
    d.update({f"FIRE{i}": f"${gm.c15(c):04X}" for i, c in enumerate(gm.FIRE)})
    d.update(P_SPIN=h(gm.ID["spin0"]), P_LIGHT=h(gm.ID["light"]), P_ICE=h(gm.ID["ice0"]), P_BELT=h(gm.ID["belt0"]),
             P_ARROW=h(gm.ID["arrow0"]), BACK=",".join(map(str, gm.BACK)), T_SHOCKC=f"${UNPACK_BASE + 0xD04:04X}", SHOCK1=f"${gm.c15(0xF8E000):04X}",
             SHOCK2=f"${gm.c15(0xF8F8F8):04X}", POWDER="36",
             BELTSLOW="10", BELTFAST="5", NOBODY="$17", SFX_CLICK="$01", SFX_PORTAL="$23",
             SFX_SHOCK="$2F", SFX_ROCK="$08", SFX_BOOM="$0A", P_DYN=h(gm.ID["dynamite"]), P_BUSH=h(gm.ID["bushOpen0"]), P_SOCKET=h(gm.ID["socket"]), P_PORTAL=h(gm.ID["portal0"]), P_SPRING=h(gm.ID["spring"]), P_GEYS=h(gm.ID["geyser"]),
             P_SHOCK=h(gm.ID["shockH"]), P_POLE=h(gm.ID["pole"]), P_POLEL=h(gm.ID["poleLit"]), P_VOLC=h(gm.ID["volcano4"]), P_BOIL=h(gm.ID["boiler4"]), P_BOIL0=h(gm.ID["boiler0"]), P_PYR=h(gm.ID["pyramid4"]),
             P_FUSE=h(gm.ID["fuse0"]), P_WORM=h(gm.ID["worm0"]), WALLED=h(gm.WALLED), P_PUSH=h(gm.ID["push"]), P_PENG=h(gm.ID["penguin"]),
             P_RAIL=h(gm.ID["rail0"]), P_RAILK=h(gm.ID["railK"]), P_RAILB=h(gm.ID["railB0"]), P_LAST=h(gm.ID["pass"]), P_PASS=h(gm.ID["pass"]), P_PASSB=h(gm.ID["passB"]), P_MAGNET=h(gm.ID["magnet0"]), MCELLS=f"${mdtable.AR_MAGNETS:06X}", W25DARK=f"${world2.SYMS['darkl']:06X}", W25LIT=f"${world2.SYMS['litl']:06X}")
    return d


def carts():
    """The mine carts' ways of stages 9 and 12 (asm/arena.asm gm_leg): a word (bank offset, added by `apply`) for each layout and way
    of the switches, then its legs: cells, their speed (1/256 pixels a frame: 9 runs 1.5 s, 12 0.5 s each side of the tunnels), the cells."""
    import battle_carts as bc
    heads, out = [], bytearray()
    for stage, frames in ((9, 90), (12, 30)):
        for lay, rows in enumerate(layouts()[stage]):
            for turned in (False, True):
                heads.append(len(out))
                if stage == 9:
                    legs = [[bc.cell(p) for p in bc.path9(rows, turned)]]
                else:
                    c = bc.Cart12(rows, lay)
                    c.div = turned
                    legs = [[bc.cell(p) for p in r] for r in c.routes()]
                for leg in legs:
                    out += bytes([len(leg)]) + struct.pack("<H", (len(leg) - 1) * 4096 // frames) + bytes(leg)
                if max(map(len, legs)) * (1 if stage == 9 else 2) > 48:
                    raise BuildError("the carts' ways are longer than !GWAY")
    return heads, bytes(out)


def _script(rb, record, kind):
    at = rb.rl(record)
    while rb.rb(at):
        if rb.rb(at) == kind:
            return rb.rl(at + 1)
        at += 4
    raise BuildError(f"arenas: the record {record:06X} has no script of type {kind:02X}")


def _root_patch(rb, record, kind, script, label):
    """The script of type `kind` in the record's first root -> `script`."""
    at = rb.rl(record)
    while rb.rb(at):
        if rb.rb(at) == kind:
            rb.patch(at + 1, bytes(rb.d[off(at + 1):off(at + 1) + 3]), rb.le24(script), label)
            return
        at += 4
    raise BuildError(f"arenas: the record {record:06X} has no script of type {kind:02X}")


# SB5's own Battle stages (modes $75-$A7: tools/battle_old_data.py): what only their scripts name
OLD_DATA = [
    ("free_ce_bt16", 0xCE15A2, 213, 0xFA86739E, "freed SB5 Battle stage tiles (set 4 archive $16)"),
    ("free_ce_bt21", 0xCEEC6A, 5014, 0xBBE6F599, "freed SB5 Battle stage tiles (set 4 archives $21, $22), first part"),
    ("free_cf_bt22", 0xCF0000, 845, 0xE58EDDAD, "freed SB5 Battle stage tiles (set 4 archive $22), the rest"),
    ("free_cf_bt23", 0xCF034E, 3044, 0xE639A8A9, "freed SB5 Battle stage tiles (set 4 archive $23)"),
    ("free_d0_bt11", 0xD012B6, 472, 0xAC402BAF, "freed SB5 Battle theme $11 metatiles"),
    ("free_d0_bt17", 0xD01ECE, 680, 0x3F5307A8, "freed SB5 Battle theme $17 metatiles"),
    ("free_d0_bt1a", 0xD02776, 1192, 0xA88E33CB, "freed SB5 Battle theme $1A metatiles"),
    ("free_d0_bt1c", 0xD0305E, 1088, 0x244B9476, "freed SB5 Battle theme $1C metatiles"),
    ("free_d0_bt1e", 0xD03C96, 2040, 0x74E838A4, "freed SB5 Battle theme $1E metatiles"),
    ("free_d0_bt21", 0xD047DE, 2040, 0x996CEF66, "freed SB5 Battle themes $21-$24 metatiles"),
    ("free_d0_bt26", 0xD055EE, 1560, 0xF2D93FE9, "freed SB5 Battle theme $26 metatiles"),
    ("free_d0_btmaps", 0xD0CD81, 5590, 0x1C613F00, "freed SB5 Battle maps $9C-$DD but $B9"),
    # what only SB5's stages out of SB6 name (modes $0E-$73 but SB6's chains', tools/battle_old_data.py with `BATTLE` = those)
    ("free_cd_st10", 0xCDAD1C, 15329, 0xED848A4A, "freed SB5 stage tiles (set 4 archives $10-$12)"),
    ("free_cd_st14", 0xCDEBD6, 4596, 0x74C5AE7D, "freed SB5 stage tiles (set 4 archive $14)"),
    ("free_ce_st17", 0xCE1677, 4204, 0x791784C6, "freed SB5 stage tiles (set 4 archive $17)"),
    ("free_d0_st10", 0xD010DE, 472, 0xAC402BAF, "freed SB5 theme $10 metatiles"),
    ("free_d0_st12", 0xD0148E, 2624, 0xC273CE52, "freed SB5 themes $12-$16 metatiles"),
    ("free_d0_st18", 0xD02176, 1536, 0x7A83594C, "freed SB5 themes $18, $19 metatiles"),
    ("free_d0_st1b", 0xD02C1E, 1088, 0x244B9476, "freed SB5 theme $1B metatiles"),
    ("free_d0_st1d", 0xD0349E, 2040, 0xD859C5BE, "freed SB5 theme $1D metatiles"),
    ("free_d0_st1f", 0xD0448E, 800, 0xD2229C43, "freed SB5 theme $1F metatiles"),
    ("free_d0_st25", 0xD04FD6, 1560, 0xF2D93FE9, "freed SB5 theme $25 metatiles"),
    ("free_d0_st27", 0xD05C06, 1120, 0x3127B406, "freed SB5 theme $27 metatiles"),
]


def retire(rb):
    """SB5's Battle stages out: every one of their modes is the arenas' ($74), what only they used is freed."""
    table = 0xC60000 + 3 * (MODE - 1)
    for m in range(MODE + 1, 0xA8):
        at = 0xC60000 + 3 * (m - 1)
        rb.patch(at, bytes(rb.d[off(at):off(at) + 3]), bytes(rb.d[off(table):off(table) + 3]), f"SB5's Battle stage mode ${m:02X} -> the arenas'")
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)


def tractors(rb):
    """Stage 17's tractors (assets/battle/tractor.png = Unity's, 2 pictures of 22 x 36) and the bomb they push, in their 14
    colors: (4bpp tiles: 32 x 48 pictures at tiles $00 / $20 as 16 x 16 pieces, the bomb at $2C; 15 BGR555 words)."""
    from . import bombs
    img = np.asarray(Image.open(os.path.join(ROOT, "assets", "battle", "tractor.png")).convert("RGBA"))
    if img.shape != (36, 44, 4):
        raise BuildError("tractor.png is not 44 x 36")
    colors = sorted({bombs.bgr555(p) for p in img.reshape(-1, 4) if p[3] > 127})
    if len(colors) > 14:
        raise BuildError(f"tractor.png: {len(colors)} colors")
    colors.append(bombs.bgr555(bombs.BLUES[len(bombs.BLUES) // 2]))        # (the bomb's)
    lab = bombs._lab([bombs.rgb(c) for c in colors])
    page = np.zeros((32, 128), np.int32)

    def put(pic, x0, y0):
        for y, x in zip(*np.nonzero(pic[..., 3] > 127)):
            c = bombs.bgr555(pic[y, x])
            page[y0 + y, x0 + x] = 1 + (colors.index(c) if c in colors else
                                        int(np.argmin(np.linalg.norm(lab - bombs._lab([pic[y, x, :3]])[0], axis=1))))
    for k in range(2):
        big = np.zeros((48, 32, 4), np.uint8)
        big[12:, 5:27] = img[:, 22 * k:22 * k + 22]
        for i in range(6):
            put(big[16 * (i // 2):16 * (i // 2) + 16, 16 * (i % 2):16 * (i % 2) + 16], 16 * i, 16 * k)
    put(bombs._cells()["BombLarge"], 96, 16)
    tiles = _obj_blocks(page)
    return tiles, colors + [0] * (15 - len(colors))


def snow(rb):
    """Stage 22's snowballs, rockets and crosses (assets/battle/snowball.png, rocket.png = Unity's 3-5 sheets): (4bpp tiles in
    16 x 16 blocks: balls $00 / $04 (32 x 32), rocket up $08, down $0A (16 x 32), crosses $0C / $2C, a ball's foot $0E / $2E;
    15 BGR555 words)."""
    from . import bombs
    load = lambda n: np.asarray(Image.open(os.path.join(ROOT, "assets", "battle", n)).convert("RGBA"))
    ball, rocket = load("snowball.png"), load("rocket.png")
    page = np.zeros((32, 128, 4), np.uint8)
    page[:, 0:64] = ball
    page[:, 64:80] = rocket[0:32, 136:152]
    page[:, 80:96] = rocket[0:32, 200:216]
    page[0:16, 96:112] = rocket[8:24, 232:248]
    page[16:32, 96:112] = rocket[40:56, 104:120]
    page[0:6, 112:128] = ball[26:32, 0:16]
    page[16:22, 112:128] = ball[26:32, 16:32]
    return _sheet(page)


def falls(rb):
    """What falls on stages 2, 10, 11 and 19 (assets/battle: Unity's target.png, eruption.png, eruption_target.png, volcano_eyes.png):
    (4bpp tiles in 16 x 16 blocks: two rocks $00 / $02 (16 x 32), their mark $04 / $06, the bomb's $08, the bomb $0A, a volcano's eyes, 4
    pictures of 32 x 12, $0C, $24, $28, $2C; 15 BGR555 words)."""
    from . import bombs
    load = lambda n: np.asarray(Image.open(os.path.join(ROOT, "assets", "battle", n)).convert("RGBA"))
    rocks, marks, eyes = load("eruption.png"), load("eruption_target.png"), load("volcano_eyes.png")
    page = np.zeros((32, 128, 4), np.uint8)
    page[:, 0:16], page[:, 16:32] = rocks[:, 167:183], rocks[:, 200:216]
    for k in range(2):
        page[5:11, 33 + 16 * k:47 + 16 * k] = marks[:, 14 * k:14 * k + 14]
    page[0:16, 64:80] = load("target.png")
    page[0:16, 80:96] = bombs._cells()["BombLarge"]
    for k, (x, y) in enumerate(((96, 0), (32, 16), (64, 16), (96, 16))):
        page[y + 2:y + 14, x:x + 32] = eyes[36 - 12 * k:48 - 12 * k]
    return _sheet(page)


def _sheet(page):
    """A 128 x 32 RGBA picture in at most 15 colors: its tiles (_obj_blocks), the colors."""
    from . import bombs
    count = {}
    for p in page.reshape(-1, 4):
        if p[3] > 127:
            count[bombs.bgr555(p)] = count.get(bombs.bgr555(p), 0) + 1
    lab = lambda c: bombs._lab([bombs.rgb(c)])[0]
    while len(count) > 15:                      # the least used color joins the nearest one
        c = min(count, key=lambda k: (count[k], k))
        n = count.pop(c)
        count[min(count, key=lambda k: (np.linalg.norm(lab(k) - lab(c)), k))] += n
    colors = sorted(count)
    near = lambda c: colors.index(c) if c in count else min(range(len(colors)), key=lambda i: np.linalg.norm(lab(colors[i]) - lab(c)))
    idx = np.zeros((32, 128), np.int32)
    for y, x in zip(*np.nonzero(page[..., 3] > 127)):
        idx[y, x] = 1 + near(bombs.bgr555(page[y, x]))
    return _obj_blocks(idx), colors + [0] * (15 - len(colors))


def _obj_blocks(page):
    """A 128 x 32 picture as an OBJ archive: 16 x 16 blocks, each upper left, lower left, upper right, lower right (SB5's loader)."""
    return b"".join(encode_4bpp(page[8 * (t // 16):8 * (t // 16) + 8, 8 * (t % 16):8 * (t % 16) + 8])
                    for b in range(16) for t in (32 * (b // 8) + 2 * (b % 8) + o for o in (0, 16, 1, 17)))


def apply(rb):
    retire(rb)
    regs = lambda n: sorted((r for r in rb.regions if r.startswith(("pad_", "free_c", "free_e", "sb1_f4", "title_f", "stream_"))
                             and rb.regions[r].free() >= n), key=lambda r: rb.regions[r].free())
    themes = [theme(n) for n in THEMES]
    tab4 = SET4 + (rb.rb(0xC01C9E) | rb.rb(0xC01C9F) << 8)
    model = bytes(rb.d[off(tab4 + 8):off(tab4 + 8) + 8])          # (set 4 archive 2: BG tiles $100+)
    arcs, total = bytearray(), 0
    for n, t in zip(THEMES, themes):
        a = rb.alloc(regs(len(t[0])), t[0], f"arena theme {n}: BG tiles (LZ)")
        arcs += model[:2] + struct.pack("<H", len(t[1])) + a.to_bytes(3, "little") + model[7:]
        total += len(t[0])
    pals = [struct.pack("<HH", 0x20, 96) + struct.pack("<96H", *t[2]) for t in themes]
    size = 2 * len(pals) + sum(map(len, pals))
    region = rb.regions[regs(size)[0]]
    base = region.cursor + 2 * len(pals)
    words = [(base + sum(map(len, pals[:i]))) & 0xFFFF for i in range(len(pals))]
    t_pal = rb.alloc(region.name, struct.pack(f"<{len(words)}H", *words) + b"".join(pals), "arena themes: colors (words, then BG palettes 2-6)")
    if t_pal != base - 2 * len(pals):
        raise BuildError("arenas: the colors moved")
    at = [unpack.store(rb, regs(1), blob(n), UNPACK_BASE, f"arenas: stage {n}'s metatiles and 5 layouts") for n in range(1, 25)]
    small = lambda data, label: rb.alloc(regs(len(data)), data, label)
    defs = dict(T_ARC=small(bytes(arcs), "arena themes: archive entries"), T_PAL=t_pal,
                T_SRC=small(b"".join(int(s[1:], 16).to_bytes(2, "little") for _, s, _ in at), "arenas: their blobs' addresses"),
                T_BANK=small(bytes(int(b[1:], 16) for b, _, _ in at), "arenas: their blobs' banks"),
                T_BORDER=small(border(), "arenas: the border's ids (16 x 13)"))
    rooms = arena_rooms.make(arena_rooms.COUNT)
    ats = [unpack.store(rb, regs(1), b"".join(rooms[i:i + 8]), UNPACK_BASE + 0x3000, f"arena rooms {i}-{i + 7}") for i in range(0, len(rooms), 8)]
    lr, ud = arena_rooms.mirrors()
    defs.update(T_RSRC=small(b"".join(int(s[1:], 16).to_bytes(2, "little") for _, s, _ in ats), "arena rooms: their blocks' addresses"),
                T_RBANK=small(bytes(int(b[1:], 16) for b, _, _ in ats), "arena rooms: their blocks' banks"),
                T_RMASK=small(b"".join(r[:3] for r in rooms), "arena rooms: the themes of each"),
                T_LR=small(lr, "arena rooms: ids turned left-right"), T_UD=small(ud, "arena rooms: ids turned up-down"),
                T_CASTS=small(b"".join(bytes(c).ljust(8, b"\0") for c in CASTS), "arena rooms: the enemies"))
    foes = bytearray()
    for rows, kinds in zip(layouts()[24], CASTLE):
        at = [(y + 1) << 4 | x + 1 for y, r in enumerate(rows) for x, ch in enumerate(r) if ch in "*@%&"]
        at = (at + at)[:4] if len(at) < 4 else at[:4]
        foes += b"".join(bytes(p) for p in zip(at, kinds))
    heads, legs = carts()                       # (words from the table's own start: gm_leg adds it)
    defs["T_CARTS"] = small(b"".join(struct.pack("<H", 2 * len(heads) + n) for n in heads) + legs, "arenas: the mine carts' ways")
    defs["T_FOES"] = small(bytes(foes), "arenas: the castle's enemies (cell, type; 4 a layout)")
    script2 = bytes.fromhex(f"2A {ARC:02X} 27 {ARC:02X} 0A 01 {ARENA_THEME:02X} 00")
    defs["SCRIPT2"] = rb.alloc([r for r in regs(8) if rb.regions[r].cursor >> 16 >= 0xC6], script2, "arenas: the theme's script")
    songs = b"".join(bytes.fromhex(x).ljust(8, b"\0") for x in (             # (own songs: music id 6 = asm/title_music.asm sb1m_song)
        "42 05 04 FF A0 06 00", "42 20 04 FF A0 14 00", "42 22 04 FF A0 15 00", "42 06 00", "42 14 00", "42 15 00",
        "42 21 04 FF A0 06 00", "42 21 04 FF A0 14 00", "42 21 04 FF A0 15 00"))        # (stages 9, 12: SB5's Battle set with its mine cart's sound)
    defs["S_SONG"] = rb.alloc([r for r in regs(len(songs)) if rb.regions[r].cursor >> 16 >= 0xC6], songs, "arenas: the songs' scripts")
    defs = {k: f"${v:06X}" for k, v in defs.items()}
    from . import battle_menu
    defs["ROPEFAR"] = "$47"
    tab8 = 0xE30000 | rb.rb(0xC01C96 + 16) | rb.rb(0xC01C96 + 17) << 8
    e = bytes(rb.d[off(tab8 + 8 * 0x10):off(tab8 + 8 * 0x10) + 8])         # (set 8 archive $11: an enemy's)
    from . import sb1_enemies
    head = sb1_enemies.NEW_PAL_DATA[sb1_enemies.W32_PAL][:6]               # (an enemy's: destination, 16 colors, the first)
    for n, k, (tiles, cols), what in ((0x40, "TRAC", tractors(rb), "17: the tractors"), (0x41, "SNOW", snow(rb), "22: the snowballs, rockets"),
                                     (0x42, "FALL", falls(rb), "2, 10, 11, 19: what falls")):
        a = small(lz.compress(tiles), f"arena {what} (OBJ tiles, LZ)")
        entry = bytes([n, 0]) + struct.pack("<H", len(tiles)) + a.to_bytes(3, "little") + e[7:]
        defs[k + "ENTRY"] = ",".join(f"${b:02X}" for b in entry)
        defs[k + "COLORS"] = ",".join(f"${w:04X}" for w in struct.unpack("<3H", head) + tuple(cols))
    balls = [[x + 1 for x, ch in enumerate(rows[0]) if ch == "o"] for rows in layouts()[22]]
    defs["SNOWBALLS"] = ",".join(str(v) for b in balls for v in (b + [0, 0])[:2])
    defs["SNOWRISE"] = ",".join(str(min(8 + n * n // 4, 240)) for n in range(30))
    defs["C_MUSIC"] = str(battle_menu.C["MUSIC"])
    defs.update(ROOMS=str(len(rooms)), CARRIER=f"${CARRIER:02X}")
    defs.update(BLOB=f"${UNPACK_BASE:04X}", LSIZE=str(LSIZE), **gim_defs(), GROUND=str(GROUND), KEPT=str(KEPT), WALL=str(WALL), WALL2=str(WALL2),
                FOOT=str(FOOT), FOOT2=str(FOOT2))
    far = next(r for r in FAR if rb.regions[r].free() >= 0x1000)
    at2 = rb.regions[far].cursor
    defs["ARENA2"] = f"${at2:06X}"
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    code, code2 = (bytearray(rb.d[off(a):off(syms[e])]) for a, e in ((ARENA, "end"), (at2, "end2")))
    for o, x in runs:
        for a, c in ((ARENA, code), (at2, code2)):
            if off(a) <= o and o + len(x) <= off(a) + len(c):
                c[o - off(a):o - off(a) + len(x)] = x
                break
        else:
            raise BuildError("arena.asm wrote outside its section")
    if rb.alloc(far, bytes(code2), "the arenas' second part (asm/arena2.asm)") != at2:
        raise BuildError("arena2.asm moved")
    if rb.alloc("arena", bytes(code), "the arenas (asm/arena.asm)") != ARENA:
        raise BuildError("arena.asm moved")
    rb.patch(0xC501AD, bytes.fromhex("68 8D 1F 0E"), b"\x22" + rb.le24(syms["ar_left"]), "arenas: $0E1F = the soft blocks there are")
    rb.patch(0xC44A2D, bytes.fromhex("BD 14 1D C9 28 90 05 A9 27 9D 14 1D"), b"\x22" + rb.le24(syms["ar_rope"]) + bytes.fromhex("80 06") + b"\xEA" * 6,
             "springs: a rope's flight (stage 11) goes further")
    rb.patch(0xC51E13, bytes.fromhex("AD 60 0F 29 7F A8"), b"\x22" + rb.le24(syms["ar_arm"]) + b"\xEA\xEA", "a blast of range 0 is its own cell only")
    rb.patch(0xC43E5F, bytes.fromhex("A9 2F 4C B6 3E"), b"\x22" + rb.le24(syms["ar_fly"]) + b"\xEA", "springs: Unity's flights in the arenas")
    rb.patch(0xC43F27, bytes.fromhex("FE 4A 16 BC 4A 16 B9 2E BA"), b"\x22" + rb.le24(syms["ar_hop"]) + b"\xEA" * 5, "springs: a flight's height")
    rb.patch(0xC4281A, bytes.fromhex("BC AA 16 B9 B2 1B"), b"\x22" + rb.le24(syms["ar_way"]) + b"\xEA\xEA", "belts: rails and arrows carry nobody")
    rb.patch(0xC441CC, bytes.fromhex("BD 32 16 0A AA BD FE BA"), b"\x22" + rb.le24(syms["ar_step"]) + bytes.fromhex("B0 23 EA EA"),
             "the mine cart: Unity's ways and speed in the arenas")
    record = rb.rl(0xC60000 + 3 * (MODE - 1))
    for kind, script, what in (
            (0x01, "08 03 49 04 10 00 45 04 FF 1A EF 00 0D 03 FF 1A EF 05 00", "soft blocks, music"),
            (0x02, f"2A {ARC:02X} 27 {ARC:02X} 0A 01 {ARENA_THEME:02X} 00", "its theme"),
            (0x04, "A2 07 07 01 " * 4 + "0E 08 06 49 02 FF C8 FF 1A EF 01 00", "the starts"),
            (0x07, "08 06 49 02 FF D0 FF 1A EF 06 00", "the music plays")):
        script = bytes.fromhex(script)       # (a script in a bank below $C6 is found but never run)
        a = rb.alloc([r for r in regs(len(script)) if rb.regions[r].cursor >> 16 >= 0xC6], script, f"arenas: the stage's script {kind:02X} ({what})")
        _root_patch(rb, record, kind, a, f"mode {MODE:02X}: {what} of the arena")
    carrier = rb.rl(0xC60000 + 3 * (CARRIER - 1))        # 1-2: its scripts ask for the room first
    for kind, n, length in ((0x01, 2, 10), (0x02, 3, 8), (0x0E, 4, 4)):
        at = _script(rb, carrier, kind)
        own = bytes(rb.d[off(at):off(at) + length])
        if own[-1]:
            raise BuildError(f"arenas: 1-2's script {kind:02X} changed ({own.hex(' ')})")
        a = rb.alloc([r for r in regs(length + 4) if rb.regions[r].cursor >> 16 >= 0xC6], bytes((0xFF, 0x1A, 0xEF, n)) + own,
                     f"arenas: 1-2's script {kind:02X}, the made rooms' way in")
        _root_patch(rb, carrier, kind, a, f"1-2: script {kind:02X} (made rooms)")
    return dict(syms=syms, rooms=len(rooms), themes=total, blobs=sum(unpack.SAVED[f"arenas: stage {n}'s metatiles and 5 layouts"][1] for n in range(1, 25)),
                code=len(code) + len(code2), src=defs["T_SRC"], bank=defs["T_BANK"])
