"""3-8's boss, SB6 Unity's Freezer Venus / Queen Oyobee: the data of asm/venus.asm (assets cut by tools/venus_assets.py),
unpacked in $7F while the stage runs (unpack.stage_put), every pointer an address in bank $7F:

    table     37 words: each picture's record
    record    its tiles n (word), n x [slot x 2, tile] (words), 12 words: its map rows
    rows      24 bytes each: 12 map words, tile = the slot (0-95), 0 = blank
    tiles     32 bytes each, flipped ones shared
    bg colors 4 x [15 words of BG palette PALS[0], 15 of PALS[1]]: Venus, Venus red (low life), the queen, (all white)
    obj       4 x 15 words: OBJ colors of the fight (her sheet + the dolls), entrance, queen, death

and, raw in ROM (one bank), the sets: up to 24 cells of 16 x 16 as VRAM holds them (rows of 16 tiles: SETS, SET_CHUNKS x 256 bytes).

A tile keeps its slot in (nearly) every picture, so that going from a picture to the next one sends only the tiles and the
rows that changed (asm/venus.asm v_load knows what each of the two BG2 buffers holds). Slots 0-63 are the buffer's own 64
tiles ($3400 / $3800), 64-95 its spare ones (EXT: VRAM 3-8's field leaves free)."""
import os
import struct

import numpy as np
from PIL import Image

from ..rombuild import BuildError
from ..snesgfx import encode_4bpp
from . import unpack
from .sunmask import _bgr, _red, _palettes

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "assets", "enemies")
STAGE = 0x6C
SIZE, CELL = 96, 12
VENUS_PICS, QUEEN_PICS = 22, 15
TRANS = VENUS_PICS + QUEEN_PICS - 1              # her transformation (Venus's colors)
CENTER, QUEEN_CENTER = (48, 84), (40, 96)
PALS = (3, 7)
SLOTS, OWN = 96, 64
EXT = (0x2480, 0x2680)                           # VRAM of slots 64-95 of buffer 0 / 1
CELLS = 24
NEAR = 3                                         # pixels two tiles of the queen may differ by and be one
SETS = ("dolls", "intro", "queen", "death")      # set ids 1-4; the rows of sb6_venus_sets.png are intro, dolls, queen, death
SET_CHUNKS = {"dolls": 12, "intro": 12, "queen": 12, "death": 8}
SET_REGIONS = ["stream_ee", "free_c8_sheets", "music_fe"]
ROWS = {"intro": 0, "dolls": 1, "queen": 2, "death": 3}


def _img(name):
    return np.asarray(Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA"))


def _words(a):
    w = np.full(a.shape[:2], -1, np.int32)
    op = a[:, :, 3] >= 128
    w[op] = ((a[:, :, 0].astype(np.int32) >> 3) | (a[:, :, 1].astype(np.int32) >> 3) << 5 | (a[:, :, 2].astype(np.int32) >> 3) << 10)[op]
    return w


def _near(c, cols):
    return min(cols, key=lambda d: sum(((c >> s & 31) - (d >> s & 31)) ** 2 for s in (0, 5, 10)))


def pictures():
    v, q = _words(_img("sb6_venus")), _words(_img("sb6_queen"))
    vcols = sorted(set(v[v >= 0].tolist()))
    if len(vcols) > 15:
        raise BuildError(f"Freezer Venus: {len(vcols)} colors")
    pics = [v[:, SIZE * i:SIZE * (i + 1)] for i in range(VENUS_PICS)] + [q[:, SIZE * i:SIZE * (i + 1)].copy() for i in range(QUEEN_PICS)]
    t = pics[TRANS]
    for c in set(t[t >= 0].tolist()) - set(vcols):
        t[t == c] = _near(c, vcols)
    cells = [(p, ty, tx, pics[p][8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]) for p in range(len(pics)) for ty in range(CELL) for tx in range(CELL)]
    cells = [c for c in cells if (c[3] >= 0).any()]
    qc = [c for c in cells if VENUS_PICS <= c[0] < TRANS]
    while True:                                      # (the cheapest color into its nearest until two palettes hold every tile)
        try:
            qpals, which = _palettes({c[:3]: set(c[3][c[3] >= 0].tolist()) for c in qc})
            break
        except BuildError:
            n = np.bincount(np.concatenate([c[3][c[3] >= 0] for c in qc]))
            cols = np.nonzero(n)[0].tolist()
            dist = lambda c, d: sum(((c >> s & 31) - (d >> s & 31)) ** 2 for s in (0, 5, 10))
            c = min(cols, key=lambda c: n[c] * min(dist(c, d) for d in cols if d != c))
            d = min((d for d in cols if d != c), key=lambda d: dist(c, d))
            for x in qc:
                x[3][x[3] == c] = d
    qpals = [sorted(p) for p in qpals]
    pool, palette, keys, recs = [], [], {}, [dict() for _ in pics]
    for p, ty, tx, w in cells:
        k = which.get((p, ty, tx), 0)
        cols = qpals[k] if (p, ty, tx) in which else vcols
        idx = np.zeros((8, 8), np.uint8)
        for c in set(w[w >= 0].tolist()):
            idx[w == c] = cols.index(c) + 1
        for img, fl in ((idx, 0), (idx[:, ::-1], 0x4000), (idx[::-1], 0x8000), (idx[::-1, ::-1], 0xC000)):
            t = keys.get(img.tobytes())
            if t is None and p >= VENUS_PICS:        # (the queen: a tile a few pixels apart serves too)
                t = next((n for n in range(len(pool)) if palette[n] == k and np.count_nonzero(pool[n] != img) <= NEAR), None)
            if t is not None:
                break
        else:
            t, fl = len(pool), 0
            keys[idx.tobytes()] = t
            pool.append(idx)
            palette.append(k if p >= VENUS_PICS else -1)
        recs[p][ty, tx] = (t, fl | PALS[k] << 10 | 0x2000)
    return pool, recs, vcols, qpals


def slots(pool, recs):
    """picture -> {tile: slot}: the same slot in every picture when it can."""
    used = [sorted({t for t, _ in r.values()}) for r in recs]
    inp = {}
    for p, ts in enumerate(used):
        if len(ts) > SLOTS:
            raise BuildError(f"3-8's boss: picture {p} has {len(ts)} tiles ({SLOTS} at most)")
        for t in ts:
            inp.setdefault(t, set()).add(p)
    own, at = {}, [dict() for _ in recs]                 # tile -> its slot; picture -> {slot: tile}
    for t in sorted(inp, key=lambda t: (-len(inp[t]), t)):
        ps = inp[t]
        room = OWN if max(ps) < VENUS_PICS else SLOTS    # (Venus's stay in the buffer's own tiles)
        best = None
        for s in range(room):
            if any(s in at[p] for p in ps):
                continue
            n = sum(s in at[q] for p in ps for q in (p - 1, p + 1) if 0 <= q < len(recs))
            if best is None or n < best[0]:
                best = (n, s)
        if best is not None:
            own[t] = best[1]
            for p in ps:
                at[p][best[1]] = t
    res = [{t: s for s, t in a.items()} for a in at]
    for p, ts in enumerate(used):                        # (those without a common slot: any free one of each picture)
        free = [s for s in range(SLOTS) if s not in at[p]]
        for t in ts:
            if t not in res[p]:
                res[p][t] = free.pop(0)
    return res


def rise_cells(w):
    """The entrance's set with the Pretty Bomber coming up out of the floor (asm/venus.asm o_rise): cells 8-13 her first 8 / 12 /
    16 lines at the bottom of a 32 x 16 picture, 16-19 20 lines in a 32 x 32 one, 14-15 / 20-21 / 22-23 3-7's magic ellipse in
    her own colors (Unity's Reveal, its floor a mask)."""
    from . import w3fight
    w = w.copy()
    cols = sorted(set(w[w >= 0].tolist()))
    big = np.full((32, 32), -1, w.dtype)
    for i in range(4):
        big[16 * (i >> 1):16 * (i >> 1) + 16, 16 * (i & 1):16 * (i & 1) + 16] = w[:, 16 * i:16 * i + 16]
    top = int(np.argmax((big >= 0).any(1)))
    for c, h in ((8, 8), (10, 12), (12, 16), (16, 20)):
        p = np.full((32, 32), -1, w.dtype)
        p[32 - h:] = big[top:top + h]
        rows = (1,) if h <= 16 else (0, 1)
        for i, (r, k) in enumerate((r, k) for r in rows for k in (0, 1)):
            w[:, 16 * (c + i):16 * (c + i) + 16] = p[16 * r:16 * r + 16, 16 * k:16 * k + 16]
    for c, args in ((14, (0.3, 0)), (20, (0.65, 3)), (22, (1, 6))):
        for i, p in enumerate(w3fight.ellipse(*args)):
            w[:, 16 * (c + i):16 * (c + i) + 16] = [[_near(int(v), cols) if v >= 0 else -1 for v in line] for line in p]
    return w


def obj_sets():
    """(sets in VRAM's order, the 4 OBJ palettes): the fight's = her sheet's colors (sb1_enemies._kind_fx's order), then
    the dolls' others."""
    fx = _words(_img("sb6_venus_fx"))
    fcols = sorted(set(fx[fx >= 0].tolist()))
    sheet = _words(_img("sb6_venus_sets"))
    data, pals = [], [None] * 4
    spark = sorted(set(fx[4:12, 16 * 11 + 4:16 * 11 + 12].ravel().tolist()) - {-1})      # the small light (the queen's dots)
    for n, name in enumerate(SETS):
        w = sheet[16 * ROWS[name]:16 * ROWS[name] + 16]
        if name == "intro":
            w = rise_cells(w)
        cols = sorted(set(w[w >= 0].tolist()))
        if name == "dolls":
            order = fcols + [c for c in cols if c not in fcols]
            while len(order) > 15:                        # (the least used of the dolls' -> its nearest)
                c = min(order[len(fcols):], key=lambda c: int((w == c).sum()))
                order.remove(c)
                w = np.where(w == c, _near(c, order), w)
        elif name == "queen":                            # the small light's colors there: the crown's golds
            gold = sorted((c for c in cols if (c & 31) > 18 and (c >> 10 & 31) < 16), key=lambda c: -((c & 31) + (c >> 5 & 31)))
            gold += gold[-1:] * (len(spark) - len(gold))
            order, rest = [None] * 15, [c for c in cols]
            for c, g in zip(spark, gold):
                order[fcols.index(c)] = g
                if g in rest:
                    rest.remove(g)
            for i in range(15):
                if order[i] is None and rest:
                    order[i] = rest.pop(0)
            if rest:
                raise BuildError("3-8's boss: the queen's OBJ colors")
            order = [0 if c is None else c for c in order]
        else:
            order = cols
        if len(order) > 15:
            raise BuildError(f"3-8's boss: set {name} has {len(order)} colors")
        vram = bytearray()
        for row in range(6):
            for tx in range(16):
                c = 8 * (row // 2) + tx // 2
                y, x = 8 * (row % 2), 16 * c + 8 * (tx % 2)
                t = w[y:y + 8, x:x + 8]
                idx = np.zeros((8, 8), np.uint8)
                for v in set(t[t >= 0].tolist()):
                    idx[t == v] = order.index(v) + 1
                vram += encode_4bpp(idx)
        if any(vram[256 * SET_CHUNKS[name]:]):
            raise BuildError(f"3-8's boss: set {name} has more cells than SET_CHUNKS")
        data.append(bytes(vram[:256 * SET_CHUNKS[name]]))
        pals[n] = (order + [0] * 15)[:15]
    return data, pals


def build(rb):
    """Puts everything in the stage's block; returns asm/venus.asm's defines."""
    pool, recs, vcols, qpals = pictures()
    slot = slots(pool, recs)
    sets, opals = obj_sets()
    base = unpack.UNPACK_BASE + len(unpack.STAGE.get(STAGE, b""))
    rows, row_at = [], {}
    out = []
    for p, r in enumerate(recs):
        ids = []
        for ty in range(CELL):
            w = struct.pack("<12H", *(0 if (ty, tx) not in r else slot[p][r[ty, tx][0]] | r[ty, tx][1] for tx in range(CELL)))
            # (slot 0 with no flag never happens: priority 1 is set)
            if w not in row_at:
                row_at[w] = len(rows)
                rows.append(w)
            ids.append(row_at[w])
        out.append((sorted((s, t) for t, s in slot[p].items()), ids))
    at = base + 2 * len(recs)
    rec_at = []
    for ts, _ in out:
        rec_at.append(at)
        at += 2 + 4 * len(ts) + 24
    rows_at = at
    tiles_at = rows_at + 24 * len(rows)
    bgp = tiles_at + 32 * len(pool)
    objp = bgp + 4 * 60
    sets_at = rb.alloc(SET_REGIONS, b"".join(sets), "3-8's boss: its four sets of OBJ tiles (dolls, entrance, queen, death)")
    set_at = [sets_at + sum(map(len, sets[:i])) for i in range(4)]
    if set_at[3] + len(sets[3]) - 1 >> 16 != sets_at >> 16:
        raise BuildError("3-8's boss: its OBJ sets cross a bank")
    pad = lambda c: (list(c) + [0] * 15)[:15]
    blob = struct.pack(f"<{len(recs)}H", *rec_at)
    for ts, ids in out:
        blob += struct.pack("<H", len(ts)) + b"".join(struct.pack("<HH", 2 * s, tiles_at + 32 * t) for s, t in ts)
        blob += struct.pack("<12H", *(rows_at + 24 * i for i in ids))
    blob += b"".join(rows) + b"".join(encode_4bpp(t) for t in pool)
    for a, b in ((vcols, []), ([_red(c) for c in vcols], []), qpals):
        blob += struct.pack("<30H", *pad(a), *pad(b))
    blob += struct.pack("<30H", *([0x7FFF] * 30))
    blob += b"".join(struct.pack("<15H", *p) for p in opals)
    if len(blob) != objp + 120 - base:
        raise BuildError("3-8's boss: layout")
    a = unpack.stage_put(STAGE, blob, "3-8's Freezer Venus and Queen Oyobee: pictures, colors")
    if a & 0xFFFF != base:
        raise BuildError("3-8's boss: its data moved")
    sent = []
    for p in range(len(recs) - 1):
        a, b = dict(out[p][0]), dict(out[p + 1][0])
        sent.append(sum(a.get(s) != t for s, t in b.items()))
    print(f"3-8's boss: {len(recs)} pictures, {len(pool)} tiles, queen's colors {len(set(qpals[0] + qpals[1]))}, {len(rows)} rows, most tiles {max(len(o[0]) for o in out)}, "
          f"sent from a picture to the next {sent}, {len(blob)} bytes")
    hx = lambda v: f"${v:04X}"
    return dict(VPT=hx(base), VBGP=hx(bgp), VSETB=f"${sets_at >> 16:02X}", VSETA=",".join(hx(a & 0xFFFF) for a in set_at),
                VSETN=",".join(str(SET_CHUNKS[n]) for n in SETS), VOBJP=hx(objp), VEXT0=hx(EXT[0]), VEXT1=hx(EXT[1]),
                VQ0=str(VENUS_PICS), VTRANS=str(TRANS), VPALB=str(PALS[1]), VCX=str(CENTER[0]), VCY=str(CENTER[1]),
                VQX=str(QUEEN_CENTER[0]), VQY=str(QUEEN_CENTER[1]))
