"""2-7's boss, SB6 Unity's Sun Mask, on BG2 as 1-7's clown (asm/sb1_enemies.asm: the same engine, `sun_*` and the kind
!CKIND = 1). Its 8 faces (assets/enemies/sb6_sunmask.png, 96 x 96 each: walking, damaged, wink, kiss, angry x 3) are cut
into 8 x 8 tiles; a tile equal to another one flipped horizontally, vertically or both is stored once (the map word
flips it), the transparent ones are map word 0. The 21 colors go into two BG palettes (SUN_PALS = the clown's rows 3
and 6: the 2-7 arena's field uses 4 and 5), each tile in one of them; below half its hits the red ones (Unity's low
health tint: SUN_RED of red over its colors). A picture is sent into one of the clown's two BG2 buffers (64 tiles each),
so a face of more tiles gets its most alike tiles merged (listed by the build).

Data (sun_bg(), one bank, offsets from its start):
    +0      8 words: each picture's offset
    +16     colors: palette 1's 15, palette 2's 15 (normal), the same red (as the clown's !CPAL)
    +136    the tiles (32 bytes each)
    picture: count n, n words (tile offsets), 12 x 12 map words (tile = its index in the picture, 0-63; flips, palette,
             priority 1: the eyes, OBJ priority 2, show through its eye holes over the field)
"""
import os
import struct

import numpy as np
from PIL import Image

from ..rombuild import BuildError
from ..snesgfx import encode_4bpp

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "assets", "enemies")
SHEET = "sb6_sunmask"
FACES, SIZE = 8, 96
WALK, HURT, WINK, KISS, ANGRY, CLOSED = 0, 1, 2, 3, 4, 7    # pictures (ANGRY .. ANGRY + 2 its animation; CLOSED: Closed.png)
SUN_PALS = (3, 6)
SUN_RED = 0.4
TILES_MAX = 64
CENTER = (48, 48)
VENUS = "sb6_venus"              # 3-8: its 8 pictures (the same numbers), its ground point VENUS_CENTER (the shadow)
VENUS_CENTER = (48, 84)
VENUS_TILES = 74                  # (98 -> 74: 5934 -> ~5.2 KB, the largest free run of one bank; tiles 1-7 pixels apart)


def _bgr(p):
    return (int(p[0]) >> 3) | (int(p[1]) >> 3) << 5 | (int(p[2]) >> 3) << 10


def _red(c, k=SUN_RED):
    r, g, b = c & 31, c >> 5 & 31, c >> 10 & 31
    return r | round(g * (1 - k)) << 5 | round(b * (1 - k)) << 10


def _palettes(sets):
    """Two palettes of 15 colors at most such that every tile's colors are in one of them: [set, set], tile -> 0 / 1."""
    pals, which = [set(), set()], {}
    for t, s in sorted(sets.items(), key=lambda x: -len(x[1])):
        best = None
        for k in (0, 1):
            u = pals[k] | s
            if len(u) <= 15 and (best is None or len(u) - len(pals[k]) < best[1]):
                best = (k, len(u) - len(pals[k]))
        if best is None:
            raise BuildError(f"sun mask: no two 15-color palettes hold its tiles ({len(pals[0])}, {len(pals[1])} + {len(s)})")
        pals[best[0]] |= s
        which[t] = best[0]
    return pals, which


def sun_bg(sheet=SHEET, pool_max=None):
    """The pictures' data (2-7's Sun Mask; VENUS: 3-8's Freezer Venus, tools/venus_assets.py, the same layout); pool_max:
    tiles kept in all (the most alike of a palette merged: VENUS_TILES, so that it fits a free region of one bank)."""
    img = np.asarray(Image.open(os.path.join(ASSETS, sheet + ".png")).convert("RGBA"))
    faces = [img[:, SIZE * i:SIZE * (i + 1)] for i in range(FACES)]
    cut = []                                        # (face, ty, tx, 8 x 8 BGR words or -1)
    sets = {}
    for f, face in enumerate(faces):
        for ty in range(SIZE // 8):
            for tx in range(SIZE // 8):
                t = face[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]
                w = np.full((8, 8), -1, np.int32)
                for y in range(8):
                    for x in range(8):
                        if t[y, x, 3] >= 128:
                            w[y, x] = _bgr(t[y, x])
                cut.append((f, ty, tx, w))
                if (w >= 0).any():
                    sets[(f, ty, tx)] = set(w[w >= 0].tolist())
    pals, which = _palettes(sets)
    order = [sorted(p) for p in pals]
    lut = [{c: i + 1 for i, c in enumerate(o)} for o in order]
    pool, keys = [], {}                              # canonical (palette, index bytes) -> pool index
    pics = [dict(tiles=[], map=[0] * 144) for _ in range(FACES)]
    for f, ty, tx, w in cut:
        if not (w >= 0).any():
            continue
        p = which[(f, ty, tx)]
        idx = np.zeros((8, 8), np.uint8)
        for y in range(8):
            for x in range(8):
                if w[y, x] >= 0:
                    idx[y, x] = lut[p][int(w[y, x])]
        variants = [(idx, 0), (idx[:, ::-1], 0x4000), (idx[::-1], 0x8000), (idx[::-1, ::-1], 0xC000)]
        found = None
        for v, fl in variants:
            k = (p, v.tobytes())
            if k in keys:
                found = (keys[k], fl)
                break
        if found is None:
            keys[(p, idx.tobytes())] = len(pool)
            pool.append(idx.copy())
            found = (len(pool) - 1, 0)
        pics[f]["map"][12 * ty + tx] = (found[0], found[1] | (SUN_PALS[p] << 10) | 0x2000)
    merged = []
    pool_pal = {i: p for (p, _), i in keys.items()}
    # Only references change when two tiles merge. Rank immutable tile pairs
    # once, keeping the same tie order (distance, a, b, flip).
    if pool_max is not None and len(pool) > pool_max:
        live = set(range(len(pool)))
        pairs = []
        for a, tile in enumerate(pool):
            for b in range(a+1, len(pool)):
                if pool_pal[a] != pool_pal[b]:
                    continue
                other = pool[b]
                for v, fl in ((other, 0), (other[:, ::-1], 0x4000), (other[::-1], 0x8000), (other[::-1, ::-1], 0xC000)):
                    d = np.count_nonzero(tile != v) / max(8, np.count_nonzero((tile > 0) | (v > 0)))
                    pairs.append((d, a, b, fl))
        for d, a, b, fl in sorted(pairs):
            if len(live) <= pool_max:
                break
            if a not in live or b not in live:
                continue
            live.remove(b)
            for pic in pics:
                pic["map"] = [(a, m[1] ^ fl) if m and m[0] == b else m for m in pic["map"]]
            merged.append(("all", round(d, 2)))
    if pool_max is not None:                        # the pool without the tiles no picture shows
        live = sorted({m[0] for pic in pics for m in pic["map"] if m})
        new = {t: i for i, t in enumerate(live)}
        pool = [pool[t] for t in live]
        for pic in pics:
            pic["map"] = [(new[m[0]], m[1]) if m else m for m in pic["map"]]
    for f, pic in enumerate(pics):
        used = []
        for m in pic["map"]:
            if m and m[0] not in used:
                used.append(m[0])
        while len(used) > TILES_MAX:                # the two most alike tiles of the face: one
            best = None
            for i, a in enumerate(used):
                for b in used[i + 1:]:
                    d = int((pool[a] != pool[b]).sum())
                    if best is None or d < best[0]:
                        best = (d, a, b)
            _, a, b = best
            used.remove(b)
            pic["map"] = [(a, m[1]) if m and m[0] == b else m for m in pic["map"]]
            merged.append((f, best[0]))
        pic["tiles"] = used
    head = 2 * FACES + 120
    tiles_at = head
    pic_at, blobs, at = [], [], tiles_at + 32 * len(pool)
    for pic in pics:
        local = {t: i for i, t in enumerate(pic["tiles"])}
        words = [0 if not m else local[m[0]] | m[1] for m in pic["map"]]
        b = bytes([len(pic["tiles"])]) + b"".join(struct.pack("<H", tiles_at + 32 * t) for t in pic["tiles"]) + \
            struct.pack("<144H", *words)
        pic_at.append(at)
        blobs.append(b)
        at += len(b)
    colors = []
    for red in (False, True):
        for o in order:
            colors += [(_red(c) if red else c) for c in o] + [0] * (15 - len(o))
    data = struct.pack(f"<{FACES}H", *pic_at) + struct.pack("<60H", *colors) + b"".join(encode_4bpp(t) for t in pool) + b"".join(blobs)
    if len(data) > 0x8000:
        raise BuildError(f"sun mask: {len(data)} bytes of pictures")
    return dict(data=data, tiles=len(pool), per_face=[len(p["tiles"]) for p in pics], merged=merged,
                colors=[len(o) for o in order], pals=order)


# Its end (Unity's EndStageAfterMagnetRunner): the Magnet Bomber where it died, MagnetBomber.prefab's death renderer (25 steps
# of 1/14 s: frames 19-22 of assets/enemies/sb6_magnet_death.png, None = not drawn: its blink out), then gone until
# MAGNET_DEATH_S (its deathDisableSeconds) + MAGNET_AFTER_S (endStageDelayAfterMagnetDeath) have passed: the victory.
MAGNET_SHEET = "sb6_magnet_death"
MAGNET_STEPS = [0, 0, 0, 0, 1, 2, 1, 2, 1, 2, 2, 1, 2, 2, 2, 3, 3, 3, None, 3, None, 3, None, 3, None]
MAGNET_STEP_S, MAGNET_DEATH_S, MAGNET_AFTER_S = 1 / 14, 2.0, 1.0


def magnet():
    """The Magnet Bomber's death in the Sun Mask's OBJ page (its stars, heart, eyes are gone by then): 64 tiles as VRAM
    holds them from the page's first tile (rows of 16: frame f = tiles 4 f .. 4 f + 3 of rows 0-3, four 16x16 OBJ at
    tiles 4 f, 4 f + 2, 4 f + 32, 4 f + 34), its 15 colors (the page's OBJ palette), the steps [picture ($FF none),
    frames] ending with frames 0, and the frames to wait after them."""
    img = np.asarray(Image.open(os.path.join(ASSETS, MAGNET_SHEET + ".png")).convert("RGBA"))
    colors = sorted({_bgr(p) for p in img.reshape(-1, 4) if p[3] >= 128})
    if len(colors) > 15:
        raise BuildError(f"Magnet Bomber's death: {len(colors)} colors (15 at most)")
    lut = {c: i + 1 for i, c in enumerate(colors)}
    tiles = b""
    for ty in range(4):
        for tx in range(16):
            idx = np.zeros((8, 8), np.uint8)
            for y in range(8):
                for x in range(8):
                    p = img[8 * ty + y, 8 * tx + x]
                    if p[3] >= 128:
                        idx[y, x] = lut[_bgr(p)]
            tiles += encode_4bpp(idx)
    steps, t = b"", 0.0
    for i, f in enumerate(MAGNET_STEPS):
        n = round((i + 1) * MAGNET_STEP_S * 60) - round(i * MAGNET_STEP_S * 60)
        steps += bytes([0xFF if f is None else f, n])
    shown = round(len(MAGNET_STEPS) * MAGNET_STEP_S * 60)
    wait = round((MAGNET_DEATH_S + MAGNET_AFTER_S) * 60) - shown
    data = tiles + struct.pack("<15H", *(colors + [0] * (15 - len(colors)))) + steps + bytes(2)
    return dict(data=data, tiles=0, colors=2048, steps=2048 + 30, wait=wait, shown=shown)   # (offsets in data)
