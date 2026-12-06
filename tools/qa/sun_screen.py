"""2-7's Sun Mask seen on the screen (QA screenshots, one a frame): its face (BG2, features/sunmask.py faces drawn as
the SNES draws them), its eyes (OBJ behind the face, seen through its eye holes) and its heart (OBJ), checked against
the state read 2 frames before each shot (the NMI shows the shadows of the frame before: SHOT_LAG).

    face_frames(tag, sc, sv, frames, ref) -> list of per-frame dicts, and the problems found:
      see-through    the face on the screen, its eye holes showing the floor (no eye behind them)
      eyes alone     its eyes' pixels in the holes' places, no face
      face no eyes   the face with eye holes on the screen, no eye pixel in them
      face gone      no face while it is shown in the 3 states before (BG2 on, outside its blinks)
      heart under    its flying heart's place over the face, the heart's picture not there
Lines 0-43 (the HUD and the lives tab over the field) are left out: they cover the face and its eyes alike."""
import os
import struct
from collections import deque

import numpy as np
from PIL import Image

from sb6.features import sunmask as sm

SHOT_LAG = 2
OX, OY = 7, 18          # the picture's center on the screen - (!CXP+1, !CYP+1) (+-2 px: the scroll's rounding)
TOP = 44                # first screen line below the HUD and the lives tab
CLOSED = sm.CLOSED


def _tile(b):
    t = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            t[y, x] = sum(((b[2 * y + (q & 1) + (q >> 1) * 16] >> (7 - x)) & 1) << q for q in range(4))
    return t


def _holes(mask):
    """Transparent pixels enclosed by the face (not reaching the picture's border): its eye holes."""
    free = ~mask
    seen = np.zeros_like(free)
    out = np.zeros_like(free)
    for y0, x0 in zip(*np.where(free)):
        if seen[y0, x0]:
            continue
        q, comp, edge = deque([(y0, x0)]), [], False
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            comp.append((y, x))
            if y in (0, 95) or x in (0, 95):
                edge = True
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                v, u = y + dy, x + dx
                if 0 <= v < 96 and 0 <= u < 96 and free[v, u] and not seen[v, u]:
                    seen[v, u] = True
                    q.append((v, u))
        if not edge and len(comp) > 6:
            for y, x in comp:
                out[y, x] = True
    return out


_FACES = None


def faces():
    """(picture, red) -> (96 x 96 x 3 BGR555 channels, opaque mask, eye holes)."""
    global _FACES
    if _FACES:
        return _FACES
    data = sm.sun_bg()["data"]
    offs = struct.unpack_from(f"<{sm.FACES}H", data, 0)
    cols = struct.unpack_from("<60H", data, 2 * sm.FACES)
    pals = {False: [cols[0:15], cols[15:30]], True: [cols[30:45], cols[45:60]]}
    out = {}
    for f in range(sm.FACES):
        o = offs[f]
        n = data[o]
        toffs = struct.unpack_from(f"<{n}H", data, o + 1)
        words = struct.unpack_from("<144H", data, o + 1 + 2 * n)
        tiles = [_tile(data[t:t + 32]) for t in toffs]
        for red in (False, True):
            img = np.zeros((96, 96, 3), np.int16)
            mask = np.zeros((96, 96), bool)
            for i, w in enumerate(words):
                if not w:
                    continue
                t = tiles[w & 0x3FF]
                if w & 0x4000:
                    t = t[:, ::-1]
                if w & 0x8000:
                    t = t[::-1]
                p = sm.SUN_PALS.index((w >> 10) & 7)
                ty, tx = divmod(i, 12)
                for y in range(8):
                    for x in range(8):
                        c = t[y, x]
                        if c:
                            v = pals[red][p][c - 1]
                            img[8 * ty + y, 8 * tx + x] = (v & 31, v >> 5 & 31, v >> 10 & 31)
                            mask[8 * ty + y, 8 * tx + x] = True
            out[(f, red)] = (img, mask, _holes(mask))
    _FACES = out
    return out


def _fx():
    a = np.asarray(Image.open(os.path.join(sm.ASSETS, "sb6_sun_fx.png")).convert("RGBA"))
    cell = lambda c: a[:, 16 * c:16 * c + 16]
    eyes = np.concatenate([cell(c) for c in (12, 13, 14, 15)], axis=1)
    eyec = {(int(p[0]) >> 3) << 10 | (int(p[1]) >> 3) << 5 | int(p[2]) >> 3 for p in eyes[eyes[:, :, 3] > 0]}
    stars = np.concatenate([cell(c) for c in (0, 1, 2, 3)], axis=1)     # (its hit's stars: their colors are not eyes)
    eyec -= {(int(p[0]) >> 3) << 10 | (int(p[1]) >> 3) << 5 | int(p[2]) >> 3 for p in stars[stars[:, :, 3] > 0]}
    hearts = [(cell(c)[:, :, :3].astype(np.int16) >> 3, cell(c)[:, :, 3] > 0) for c in (9, 10)]
    return eyec, hearts


def _load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.int16) >> 3


def _key(a):
    return a[..., 0].astype(np.int32) << 10 | a[..., 1].astype(np.int32) << 5 | a[..., 2]


def face_frames(out_dir, tag, sc, sv, frames, ref="ref"):
    """sv: frame -> the Sun Mask's block ($7F:E000, >= $F2 bytes) read every frame. Returns (rows, problems)."""
    F = faces()
    eyec, hearts = _fx()
    eyek = np.array(sorted(eyec))
    refim = _load(os.path.join(out_dir, f"{tag}.log_{sc}_{ref}.png"))
    rows, probs = [], []
    for k in frames:
        s = sv.get(k - SHOT_LAG)
        p = os.path.join(out_dir, f"{tag}.log_{sc}_f{k}.png")
        if s is None or not os.path.exists(p):
            continue
        ph = s[0]
        if ph == 0 or ph >= 7:
            continue
        im = _load(p)
        cx, cy = s[0x0B], s[0x0D] - (256 if s[0x0D] >= 0xC0 else 0)
        shown = s[0x13 + s[0x12]]
        best = (0.0, shown, False, cx + OX - 48, cy + OY - 48)
        both = sorted({p for d in range(-1, 3) for p in sv.get(k - SHOT_LAG - d, s)[0x13:0x15] if p < sm.FACES})
        for pics in (both, range(sm.FACES)):        # (a lag frame: the screen 3-4 frames behind, 3 px off)
          if best[0] >= 0.6:
            break
          for ddy in (-3, -2, -1, 0, 1, 2, 3):
            for ddx in (-2, -1, 0, 1, 2, 3):
                x0, y0 = cx + OX - 48 + ddx, cy + OY - 48 + ddy
                sy0, sy1, sx0, sx1 = max(TOP, y0), min(224, y0 + 96), max(0, x0), min(256, x0 + 96)
                if sy1 - sy0 < 8 or sx1 - sx0 < 8:
                    continue
                sub = im[sy0:sy1, sx0:sx1]
                for pic in pics:
                    for red in (False, True):
                        img, m, _ = F[(pic, red)]
                        pm = m[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
                        if pm.sum() < 200:
                            continue
                        f = (np.all(sub == img[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0], axis=2) & pm).sum() / pm.sum()
                        if f > best[0]:
                            best = (f, pic, red, x0, y0)
        _, pic, red, x0, y0 = best
        sy0, sy1, sx0, sx1 = max(TOP, y0), min(224, y0 + 96), max(0, x0), min(256, x0 + 96)
        if sy1 - sy0 < 16 or sx1 - sx0 < 16:
            continue
        face = best[0] >= 0.6
        sub, rsub = im[sy0:sy1, sx0:sx1], refim[sy0:sy1, sx0:sx1]
        hp = F[(pic if face else shown if shown < sm.FACES else 0, False)][2][sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
        iseye = np.isin(_key(sub), eyek)
        floor = np.all(sub == rsub, axis=2) & ~iseye     # (the reference shot has the bombers at their starts)
        see = int((floor & hp).sum())
        eyepx = int((iseye & hp).sum())
        vis3 = all(sv.get(k - SHOT_LAG - d, s)[0x1A] and not sv.get(k - SHOT_LAG - d, s)[0x3C] for d in range(-2, 3))
        row = dict(k=k, ph=ph, vis=s[0x1A], inv=s[0x3C], match=round(best[0], 2), pic=pic, shown=shown, see=see,
                   eye=eyepx, holes=int(hp.sum()))
        rows.append(row)
        if face and see > 2:
            probs.append((k, "see-through", f"phase {ph}, face {pic}, {see} floor px"))
        if not face and eyepx > 6:
            probs.append((k, "eyes alone", f"phase {ph}, {eyepx} eye px"))
        if face and hp.sum() > 20 and eyepx < 3 and pic != CLOSED:
            probs.append((k, "face no eyes", f"phase {ph}, face {pic}"))
        if not face and vis3 and y0 >= TOP and y0 + 96 <= 224 and ph in (2, 3, 4, 5):
            probs.append((k, "face gone", f"phase {ph}, best match {best[0]:.2f}"))
        if face and s[0xC4] == 1 and sv.get(k - SHOT_LAG - 1, s)[0xC4] == 1:
            hx, hy = s[0xC1], s[0xC3]
            img, m, _ = F[(pic, red)]
            fy, fx = hy + OY + 1 - y0, hx + 8 - x0           # (its OAM: x = !HX, y = !HY + OY - 7, 16 x 16)
            if 0 <= fy < 96 and 0 <= fx < 96 and m[fy, fx] and hy + OY - 7 >= TOP:
                # its picture's place (the most heart pixels, its OAM place when a bomber covers it all): where the
                # heart is opaque and the face too, the screen must not show the face (a bomber's OBJ comes first)
                top = (0, hx, hy + OY - 7, hearts[0][1])
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        X, Y = hx + dx, hy + OY - 7 + dy
                        if X < 0 or Y < TOP or X + 16 > 256 or Y + 16 > 224:
                            continue
                        hs = im[Y:Y + 16, X:X + 16]
                        for hi, hm in hearts:
                            n = int((np.all(hs == hi, axis=2) & hm).sum())
                            if n > top[0]:
                                top = (n, X, Y, hm)
                n, X, Y, hm = top
                under = 0
                for v in range(16):
                    for u in range(16):
                        fv, fu = Y - y0 + v, X - x0 + u
                        if (hm[v, u] and 0 <= fv < 96 and 0 <= fu < 96 and m[fv, fu] and 0 <= Y + v < 224
                                and 0 <= X + u < 256 and np.array_equal(im[Y + v, X + u], img[fv, fu])):
                            under += 1
                row["heart"] = (n, under)
                if under > 4:
                    probs.append((k, "heart under", f"phase {ph}, {n} heart px, {under} face px in its place"))
    return rows, probs
