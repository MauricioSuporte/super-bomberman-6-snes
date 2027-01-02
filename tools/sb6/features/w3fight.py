"""3-7 and 3-8 fought in the World 3 Hall itself, as SB6 Unity's World3HallStageSevenSequence: the Hall's picture is held on
the screen while the fight's stage loads (the field is the same archive, sb1_stages "family"), then its blocks fall in
place, the players dance and, in 3-7, the Pretty Bomber comes up in her magic ellipse (asm/w3fight.asm)."""
import math
import os

import numpy as np
from PIL import Image

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import bombers, stage_items, world2, world3
from .world_map import _dist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "w3fight.asm")
TABLES = os.path.join(ROOT, "build", "w3fight_tables.asm")
STAGES = os.path.join(ROOT, "assets", "stages")
REGION, DATA = "stream_ef", ["stream_ef", "music_ff"]
PARK_N = 8                          # sprites put aside a frame
OFY = 19                            # OAM y of row 0 (x = 16 column + 8)
DROP0, FALL, SPREAD = 21, 45, 135   # Unity: 0.35 s, each block 0.75 s, the first to the last 2.25 s
THUD, MAGIC_SFX = 0x29, 0x61        # (commands: a thrown bomb's bounce; the entrance, Unity's sound: sb1_music.FIGHT_SFX)
BOSS_AT = (7, 5)


def cells37():
    """Unity's CreateDropCells(false) in field cells: two rows of hard blocks, the pillars, the soft blocks (kind 1)."""
    b = world3.BOSS3[0x31]
    hard = [(x, y) for y in (1, 2) for x in range(1, 14)] + [(x, y) for y in range(4, 11, 2) for x in range(2, 13, 2)]
    return [(c, 0) for c in hard] + [(c, 1) for c in b["soft"]]


def cells38():
    return [(c, 0) for c in world3.VENUS["pillars"]]


def order(cells):
    """[(frame, cell, kind)]: bottom left to top right, a diagonal at a time (Unity's x + y, its y upwards)."""
    key = lambda c: c[0] - c[1]
    lo, hi = min(key(c) for c, _ in cells), max(key(c) for c, _ in cells)
    return sorted((DROP0 + round((key(c) - lo) / (hi - lo) * SPREAD), c, k) for c, k in cells)


def dance(final):
    """180 frames of [dx, dy, pad] (Unity's MovePlayersRoutine from the Hall's row to the one above); pad $80 = facing up."""
    tile = 2.6 * 60 / (15 if final else 13)
    u, d, l, r = (0, -1), (0, 1), (-1, 0), (1, 0)
    steps = [(u, 1), (None, 0), (l, 1)] + [(r, 2), (l, 2)] * 2 + [(r, 2), (l, 1)]
    if final:
        steps += [(d, 1), (None, 0), (u, 1)]
    pad = {u: 8, d: 4, l: 2, r: 1}
    out, x, y, at = [], 0.0, 1.0, 0.0
    for way, n in steps:
        at += 12 if way is None else n * tile
        k = round(at) - len(out)
        for i in range(1, k + 1):
            f = n * i / k
            out.append((x + way[0] * f, y + way[1] * f, pad[way]) if way else (x, y, 0x80))
        if way:
            x, y = x + way[0] * n, y + way[1] * n
    while len(out) < 180:                       # (3-7: they face the boss's way, down, 0.2 s, then up)
        out.append((0, 0, 0x80))
    return b"".join(bytes([round(16 * a) & 0xFF, round(16 * b) & 0xFF, p]) for a, b, p in out[:180])


def yrows():
    """OAM y of a falling block per row (1-11) and frame: from the top of the screen or 6 cells up, $F0 under the HUD."""
    rows, tab = [0] * 16, bytearray()
    for r in range(1, 12):
        rows[r] = r
    for r in range(12):
        end = OFY + 16 * r
        start = min(end - 96, -8)
        for t in range(FALL):
            y = round(start + (end - start) * t / FALL)
            tab.append(y if y >= 22 else 0xF0)
    return bytes(rows), bytes(tab)


def rgb5(im):
    a = np.asarray(im.convert("RGBA")).astype(int)
    v = (a[..., 0] >> 3) | (a[..., 1] >> 3) << 5 | (a[..., 2] >> 3) << 10
    return np.where(a[..., 3] > 0, v, -1)


def sheet(pics, fixed=()):
    """Up to 8 16x16 pictures ([y][x] BGR555, -1 see-through) -> (1 KB of tiles, 16 colors)."""
    colors = {}
    for p in pics:
        for c in p[p >= 0].tolist():
            colors[c] = colors.get(c, 0) + 1
    while len(colors) > 15:             # the closest pair, the rarer one goes
        pairs = [(_dist(a, b) * min(colors[a], colors[b]), a, b) for a in colors for b in colors if a < b]
        _, a, b = min(pairs)
        a, b = (a, b) if colors[a] < colors[b] else (b, a)
        colors[b] += colors.pop(a)
    pal = sorted(colors)
    near = {}
    rows = [bytearray(0x200), bytearray(0x200)]
    for k, p in enumerate(pics):
        idx = np.zeros((16, 16), np.int32)
        for y in range(16):
            for x in range(16):
                c = int(p[y, x])
                if c >= 0:
                    if c not in near:
                        near[c] = 1 + min(range(len(pal)), key=lambda i: _dist(c, pal[i]))
                    idx[y, x] = near[c]
        for h in (0, 1):
            for w in (0, 1):
                rows[h][64 * k + 32 * w:64 * k + 32 * w + 32] = encode_4bpp(idx[8 * h:8 * h + 8, 8 * w:8 * w + 8])
    return bytes(rows[0] + rows[1]), [0] + pal + [0] * (15 - len(pal))


def in_colors(pics, colors):
    """Up to 8 16x16 pictures -> 1 KB of tiles, each color the closest of `colors` (16: r, g, b; 0 = see-through)."""
    v = [(r >> 3) | (g >> 3) << 5 | (b >> 3) << 10 for r, g, b in (tuple(int(x) for x in c[:3]) for c in colors)]
    rows = [bytearray(0x200), bytearray(0x200)]
    for k, p in enumerate(pics):
        idx = np.zeros((16, 16), np.int32)
        for y, x in np.argwhere(p >= 0):
            idx[y, x] = min(range(1, len(v)), key=lambda i: _dist(int(p[y, x]), v[i]))
        for h in (0, 1):
            for w in (0, 1):
                rows[h][64 * k + 32 * w:64 * k + 32 * w + 32] = encode_4bpp(idx[8 * h:8 * h + 8, 8 * w:8 * w + 8])
    return bytes(rows[0] + rows[1])


def block_pics():
    field = rgb5(Image.open(os.path.join(STAGES, "sb6_3-7_field.png")))
    c, r = 2, 10
    out = [field[16 * r:16 * r + 16, 16 * (c + 1):16 * (c + 1) + 16], rgb5(Image.open(os.path.join(STAGES, "sb6_3-7_soft.png")))]
    for size in (5, 10, 15):            # Unity's black shadow, 65 % see-through at the end: a grid of dots
        p = np.full((16, 16), -1)
        a = (16 - size) // 2
        for y in range(a, a + size):
            for x in range(a, a + size):
                if (x + y) % 2 == 0:
                    p[y, x] = 0
        out.append(p)
    return out


def ellipse(expansion, phase):
    """PrettyBomberMagicEffect.DrawPixels, 32 x 12 in the middle of 32 x 16."""
    W, H = 32, 12
    w = round(4 + (W - 4) * expansion)
    h = max(2, round(w * H / W))
    v = lambda r, g, b: (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
    out = np.full((16, 32), -1)
    for y in range(H):
        for x in range(W):
            d = ((x + .5 - W / 2) / (w / 2)) ** 2 + ((y + .5 - H / 2) / (h / 2)) ** 2
            if d > 1:
                continue
            s = (y - max(0, phase) + round(math.sin((x + phase) * .5))) % 8
            c = (80, 220, 255) if s < 2 else (95, 135, 255) if s < 4 else (255, 105, 210) if s < 6 else (255, 190, 240)
            if d > 0.7:
                c = (145, 240, 255) if s < 4 else (255, 160, 230)
            out[H - 1 - y + 2, x] = v(*c)
    return [out[:, :16], out[:, 16:]]


def jsl(a):
    return b"\x22" + a.to_bytes(3, "little")


def jml(a):
    return b"\x5C" + a.to_bytes(3, "little")


def db(name, data):
    return f"{name}:\n" + "".join("    db " + ",".join(f"${b:02X}" for b in data[i:i + 32]) + "\n" for i in range(0, len(data), 32))


def words(v):
    return b"".join(int(x).to_bytes(2, "little") for x in v)


def apply(rb, hall, w1):
    e7, e8 = order(cells37()), order(cells38())
    g7 = world3.BOSS3[0x31]
    if len(e7) > 64 or g7["at"] != BOSS_AT:
        raise BuildError("w3fight: 3-7's blocks")
    both = e7 + e8
    rows, ytab = yrows()
    tiles, pal = sheet(block_pics())
    pics = ellipse(0.3, 0) + ellipse(0.65, 3) + ellipse(1, 6) + ellipse(1, 10)
    tiles2, pal2 = sheet(pics)
    # which picture (its first tile: 4 tiles apart) every frame: grows 30, full 30 (its two waves), closes 30
    show = [0 if t < 10 else 4 if t < 20 else 8 for t in range(30)] + [8 + 4 * (t // 4 % 2) for t in range(30)]
    show += [8 + 4 * (t // 4 % 2) if t < 10 else 4 if t < 20 else 0 for t in range(30)]
    rise = bytes(round(26 * (1 - t / 30)) for t in range(30))
    floor = bytearray(256)
    for r in range(hall["grid"].shape[0]):
        floor[16 * r:16 * r + 16] = bytes(hall["grid"][r].tolist())
    tiles3 = in_colors(pics, [(0, 0, 0), *bombers.BOSS_INFO[11]["colors"]])       # the ellipse again, in her own colors: her end
    data3 = rb.alloc(DATA + ["bulk"], tiles3, "3-7: the magic ellipse in the Pretty Bomber's colors (OBJ)")
    if (data3 & 0xFFFF) + len(tiles3) > 0x10000:
        raise BuildError("w3fight: its last tiles cross a bank")
    data = rb.alloc(DATA, tiles + tiles2, "3-7 / 3-8: falling blocks, their shadows, the magic ellipse (OBJ)")
    if (data & 0xFFFF) + len(tiles + tiles2) > 0x10000:
        raise BuildError("w3fight: its tiles cross a bank")
    os.makedirs(os.path.dirname(TABLES), exist_ok=True)
    with open(TABLES, "w") as fh:
        fh.write(db("etime", bytes(t - 1 for t, _, _ in both)) + db("ecell", bytes(16 * r + c for _, (c, r), _ in both)) +
                 db("ekind", bytes(2 * k for _, _, k in both)) + db("dance", dance(False) + dance(True)) +
                 db("rowy", rows) + db("ytab", ytab) + db("pal_blocks", words(pal)) + db("pal_last", words(pal2)) +
                 db("magic_pic", bytes(show)) + db("magic_dy", rise) + db("floor", bytes(floor)))
    name = next(n for n in (REGION, "sb1_f3", "title_fc", "music_fd", "music_fe") if rb.regions[n].free() >= 0x1400 and (rb.regions[n].cursor & 0xFFFF) + 0x1400 <= 0x10000)   # (one bank)
    region = rb.regions[name]
    start = region.cursor
    pads, oam = 0xC00B54, 0xC00B5D
    old = bytes(rb.d[off(oam):off(oam) + 4])
    call = w1["fight_call"]
    stub = bytes(rb.d[off(call):off(call) + 4])
    if old[0] != 0x22 or stub[0] != 0x22:
        raise BuildError("w3fight: no JSL at its hooks")
    defs = {"ORG": f"${start:06X}", "PARKN": str(PARK_N), "OAM": f"${int.from_bytes(old[1:], 'little'):06X}", "N7": str(len(e7)),
            "N8": str(len(e8)), "TILES": f"${data:06X}", "TILES2": f"${data + 0x400:06X}", "TILES3": f"${data3:06X}", "LIE": str(60 - 17), "LAY": "30", "SEARCH": f"${stage_items.SEARCH:02X}", "OFY": str(OFY), "THUD": f"${THUD:02X}", "DROP0": str(DROP0),
            "MAGICSFX": f"${MAGIC_SFX:02X}", "MAGICX": str(16 * BOSS_AT[0] + 8 - 8), "MAGICY": str(OFY + 16 * BOSS_AT[1] + 8),
            "MAGICF": str(OFY + 16 * BOSS_AT[1] + 10), "SJINGLE": str(world2.START6_MUSIC), "FLOOR": "floor",
            "CHIPSHOW": f"${world3.SYMS['chip_show']:06X}", "TABLES": "../build/w3fight_tables.asm"}
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    end = s["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"w3fight.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    if rb.alloc(name, bytes(out[off(start):off(end)]), "3-7 / 3-8 in the World 3 Hall (asm/w3fight.asm)") != start:
        raise BuildError("w3fight: code moved")
    rb.patch(0xC0F403, bytes.fromhex("22 44 02 C0"), jsl(s["hold_nmi"]), "NMI: CGRAM / OAM left alone while the Hall is held")
    rb.patch(0xC00642, bytes.fromhex("A9 80 8D 00 03 6B"), jml(s["hold_blank"]) + b"\xEA\xEA", "forced blank, not while held")
    rb.patch(0xC1084B, bytes.fromhex("AD 00 03 29 0F"), jsl(s["hold_out"]) + b"\xEA", "fade-out, not while held")
    rb.patch(0xC10838, bytes.fromhex("22 48 06 C0"), jsl(s["hold_in"]), "fade-in: a held picture shows the new stage at once")
    oldm = bytes.fromhex("20 10 32 22 42 06 C0 9C 72 03 9C 05 03 9C 18 03 9C 03 03 9C 1D 03 9C 1E 03 9C 23 03 9C 24 03")
    new = jsl(s["hold_mode"]) + b"\xB0\x37" + b"\x20\x10\x32" + jsl(0xC00642) + jsl(s["hold_mode2"])
    new += b"\x80" + bytes([len(oldm) - len(new) - 2])
    rb.patch(0xC031C9, oldm, new + b"\xEA" * (len(oldm) - len(new)), "a mode's PPU registers, kept while held")
    rb.patch(0xC539D3, bytes.fromhex("22 4C 06 C0"), jsl(s["hold_clear"]), "a stage's maps cleared, not while held")
    rb.patch(0xC01B86, bytes.fromhex("AD 00 03 30 3B"), jml(s["hold_lz"]) + b"\xEA", "LZ -> VRAM while held: through the queue")
    rb.patch(0xC0357B, bytes.fromhex("5A DA AD 7E 1B"), jml(s["map_draw"]) + b"\xEA", "a stage's map drawn: 3-7 / 3-8 the Hall's floor")
    rb.patch(oam, old, jsl(s["fight_oam"]), "main loop OAM hook: 3-7 / 3-8's falling blocks (then the older hooks)")
    rb.patch(call, stub, jsl(s["fight_pads"]), "world1's intro_pads: 3-7 / 3-8's start")
    rb.patch(0xC436D2, bytes.fromhex("DE 4A 16 D0 5C"), jml(s["die_hold"]) + b"\xEA", "a bomber's death: 3-7's Pretty Bomber stays down (asm/w3fight.asm)")
    rb.patch(0xC401A4, bytes.fromhex("29 07 85 9F E4 9F"), jsl(s["think"]) + b"\xEA\xEA",
             "computer players' thinking frames: 3-7's Pretty Bomber twice as often, after the nearest player (asm/w3fight.asm think)")
    rb.patch(0xC502CE, bytes.fromhex("AD 2F 10 C9 67 30 0F C9 71 10 0B"), jsl(s["boss_win"]) + bytes([0x90, 0x10]) + b"\xEA" * 5,
             "the boss victory music: 3-7 too")
    return dict(tables=len(tiles + tiles2), code=end - start, **s)
