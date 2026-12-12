"""World 3's end-stage celebration (SB6 Unity's World3EndStageCelebrationEffect, 2.35 s): two translucent cyan triangles
growing and spinning round the World 3 Chip and ten stars orbiting it; played forward when a seat enters 3-1's exit for
the stage's first clear (asm/w3stage.asm) and in reverse round the Hall's chip before its new part shows
(asm/w3hall.asm). asm/w3celeb.asm plays it:

* the triangles: color math (add the fixed color, Unity's cyan x its alpha) inside window 1, whose left / right per pair of
  lines comes from HDMA channel 7: per 2 frames a body of [lines, left, right] entries (the union of both triangles on
  those lines, x absolute: both chips are at x 128) from TOP lines over the centre; the task puts the lines above it in
  front, in a WRAM buffer (two, swapped);
* the stars: 16 x 16 OBJ pieces (a small and a big star: Unity's 0.62-0.9 scale) in a free OBJ page, OBJ palette 0 (the
  bombs' $58: its light cyan 4 and white 15), OAM slots 112-121, positions per 2 frames.
"""
import math
import os

from .. import asar
from ..rombuild import BuildError
from ..romlib import off

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "w3celeb.asm")
DURATION = 2.35
FRAMES = round(DURATION * 60)          # 141
STEP = 2                               # frames per entry
N = (FRAMES + STEP - 1) // STEP        # 71
TRI_SCALE, TRI_ORBIT, TRI_SPIN = 1.9, 3000.0, 2160.0
TRI = [(1.0, 18.0), (-1.0, -27.0)]     # (direction, angle offset): Unity's TriangleA, TriangleB (flipped: the same shape)
CYAN = (0.42, 0.9, 1.0)
TOP_MIN = 24 - 84                      # the HUD's last line + 1 over 3-1's chip (y 84): no window above
STAR_COLORS = (4, 15)                  # arms, centre
STARS = 10
SLOT = 112
SYMS = {}


def ease(v):
    v = min(1.0, max(0.0, v))
    return 1 - (1 - v) ** 3


def triangle(p, direction, offset):
    """Screen-relative vertices (x right, y down, pixels) of a triangle at visual progress p."""
    size = 0.18 + (TRI_SCALE - 0.18) * ease(p)
    a = math.radians(offset + direction * p * TRI_ORBIT)
    r = 0.05 + (1.35 - 0.05) * ease(p)
    px, py = math.cos(a) * r, math.sin(a) * r
    rot = math.radians(direction * p * TRI_SPIN)
    c, s = math.cos(rot), math.sin(rot)
    out = []
    for x, y in ((0.0, -0.66), (-1.0, 1.34), (1.0, 1.34)):     # 32 x 32 sprite, apex at its bottom, pivot (0.5, 0.33)
        x, y = x * size, y * size
        x, y = x * c - y * s + px, x * s + y * c + py
        out.append((16 * x, -16 * y))
    return out


def span(tri, y):
    """x range of the triangle on the line through y (None: off it)."""
    xs = []
    for k in range(3):
        (x0, y0), (x1, y1) = tri[k], tri[(k + 1) % 3]
        if (y0 <= y < y1) or (y1 <= y < y0):
            xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def body(p):
    """(top line relative to the centre, HDMA entries [lines, left, right] ... ending with the window off and 0)."""
    tris = [triangle(p, d, o) for d, o in TRI]
    ys = [y for t in tris for _, y in t]
    top = max(TOP_MIN, math.floor(min(ys)) & ~1)
    bottom = math.ceil(max(ys))
    rows = []
    for y in range(top, bottom + 1, 2):
        lo, hi = None, None
        for dy in (0.5, 1.5):
            for t in tris:
                s = span(t, y + dy)
                if s:
                    lo = s[0] if lo is None else min(lo, s[0])
                    hi = s[1] if hi is None else max(hi, s[1])
        if lo is None:
            rows.append((0xFF, 0x00))
        else:
            rows.append((max(0, min(255, round(128 + lo))), max(0, min(255, round(128 + hi)))))
    out = bytearray()
    k = 0
    while k < len(rows):
        n = 1
        while k + n < len(rows) and rows[k + n] == rows[k] and 2 * (n + 1) <= 127:
            n += 1
        out += bytes([2 * n, *rows[k]])
        k += n
    out += bytes([1, 0xFF, 0x00, 0])
    return top, bytes(out)


def stars(e, reverse):
    """[(dx, dy, kind)] x 10 at e seconds: kind 0 hidden, 1 small, 2 big; dx, dy = the piece's top left from the centre."""
    out = []
    for i in range(STARS):
        a0 = 360.0 * i / STARS + 10
        r0 = 0.22 + (i % 5) * 0.12 + (i // 5) * 0.07
        growth = 0.62 + (i % 4) * 0.16
        orbit = -(640 - r0 * 240)
        delay = i * 0.075
        dur = max(0.01, DURATION - delay)
        if reverse:
            if e >= dur:
                out.append((0, 0, 0))
                continue
            p = min(1.0, max(0.0, 1 - e / dur))
        else:
            if e < delay:
                out.append((0, 0, 0))
                continue
            p = min(1.0, max(0.0, (e - delay) / dur))
        a = math.radians(a0 + orbit * p)
        r = r0 + growth * p
        alpha = min(1.0, max(0.0, (1 - p) * 5)) * 0.95
        if alpha < 0.35:
            out.append((0, 0, 0))
            continue
        scale = 0.62 + 0.28 * p
        x, y = 16 * r * math.cos(a), -16 * r * math.sin(a)
        out.append((round(x) - 8, round(y) - 8, 1 if scale < 0.76 else 2))
    return out


def star_piece(scale):
    """16 x 16 pixels of Unity's star (a 3-pixel cross over the 16 x 16, a 7 x 7 centre) drawn at `scale`."""
    pix = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            u, v = (x - 7.5) / scale, (y - 7.5) / scale
            if abs(u) > 7.5 or abs(v) > 7.5:
                continue
            if abs(u) <= 3 and abs(v) <= 3:
                pix[y][x] = STAR_COLORS[1]
            elif abs(u) <= 1 or abs(v) <= 1:
                pix[y][x] = STAR_COLORS[0]
    return pix


def data():
    """[body offsets (word a step), tops (byte a step), colors (r g b a step), stars forward, stars reverse (30 bytes a
    step), star tiles (top row: small TL TR big TL TR, then the bottom row), bodies]."""
    from ..snesgfx import encode_4bpp
    bodies, tops, cols = [], [], []
    for k in range(N):
        p = min(1.0, k * STEP / FRAMES)
        t, b = body(p)
        if not -128 <= t <= 127:
            raise BuildError(f"w3celeb: a triangle's top {t} is out of a byte")
        tops.append(t & 0xFF)
        bodies.append(b)
        a = 0.62 * (1 - p ** 1.6)
        cols.append(bytes(min(31, round(31 * c * a)) for c in CYAN))
    sf = b"".join(bytes(v & 0xFF for s in stars(k * STEP / 60, False) for v in s) for k in range(N))
    sr = b"".join(bytes(v & 0xFF for s in stars(k * STEP / 60, True) for v in s) for k in range(N))
    small, big = star_piece(0.66), star_piece(0.86)
    tile = lambda pix, tx, ty: encode_4bpp([row[8 * tx:8 * tx + 8] for row in pix[8 * ty:8 * ty + 8]])
    tiles = (tile(small, 0, 0) + tile(small, 1, 0) + tile(big, 0, 0) + tile(big, 1, 0)
             + tile(small, 0, 1) + tile(small, 1, 1) + tile(big, 0, 1) + tile(big, 1, 1))
    head = 2 * N + N + 3 * N + 2 * len(sf) + len(tiles)
    offs, pos = [], head
    for b in bodies:
        offs.append(pos)
        pos += len(b)
    blob = (b"".join(o.to_bytes(2, "little") for o in offs) + bytes(tops) + b"".join(cols) + sf + sr + tiles
            + b"".join(bodies))
    return blob, dict(OFFS=0, TOPS=2 * N, COLS=3 * N, STARF=6 * N, STARR=6 * N + len(sf), STILES=6 * N + 2 * len(sf))


def code(rb, region):
    """asm/w3celeb.asm and its data in `region`; SYMS: celeb_go (JSL: A = 0 forward / 1 reverse, X = the centre's y)."""
    blob, rel = data()
    base = rb.regions[region].cursor
    if rb.alloc(region, blob, "World 3: the end-stage celebration's triangles / stars (w3celeb.data)") != base:
        raise BuildError("w3celeb: its data moved")
    if (base & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("w3celeb: its data crosses a bank")
    defs = {k: f"${(base + v) & 0xFFFF:04X}" for k, v in rel.items()}
    defs.update(ORG=f"${rb.regions[region].cursor:06X}", CBANK=f"${base >> 16:02X}", BASE=f"${base & 0xFFFF:04X}",
                N=str(N), STEP=str(STEP),
                FRAMES=str(FRAMES), SLOT=str(SLOT))
    r = rb.regions[region]
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    start, end = r.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3celeb.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(region, bytes(out[off(start):off(end)]), "World 3: the end-stage celebration (asm/w3celeb.asm)")
    SYMS.update(syms)
    return syms
