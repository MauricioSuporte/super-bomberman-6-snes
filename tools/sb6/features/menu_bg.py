"""Blue background in the Normal Game's menu (file lists) and character selection.

SB5 draws that background (checkerboard + Bomberman / rabbit heads, the same
BG2 map and tiles on both screens) with palette 0 of the screen's palette,
set 3:

  * id 14 (`$81:9796`, 80 colors from CGRAM 0): the Normal menu, orange;
  * id 70 (`$81:A9F6`, 48 colors): Battle's picker, green checker and grey
    heads; its colors 16-47 (frame, title) are id 14's.

The checker scrolls by swapping entries 3-4 from a cycle table (`$81:E216`,
records `[3, 2, color, color]`, orange; Battle's green one follows it).

The hack recolors palette 0 (entries 1-15) of a copy of id 14 to the SB6
fan game's blue (BackgroundNormalGame1.png): same brightness, hue ~200
degrees; the orange cycle table is only the Normal menu's, so it is patched
in place. `pal_lookup` (asm/bombers.asm) returns the copy for id 14 in mode
3 and for id 70 while the Normal Game's picker runs (`$7F:FF00` = 1): the
character selection happens over the save file screen's background. Battle
keeps its palettes.
"""
import colorsys
import struct

from ..romlib import off

SET3_TABLE = 0xC190EA       # set 3's word table (bank $81 = $C1), entry per id - 1
MENU_ID, PICK_ID = 14, 70
CYCLE = 0xC1E216            # orange checker cycle: 18 records of [03 00 02 00 c c]
CYCLE_RECORDS = 18
HUE = 200 / 360
VALUE = 0.92                # a bit darker than SB5's orange
SAT = 1.1


def _rgb(v):
    return (v & 31) / 31, (v >> 5 & 31) / 31, (v >> 10 & 31) / 31


def _bgr(r, g, b):
    return round(r * 31) | round(g * 31) << 5 | round(b * 31) << 10


def blue(v):
    """An SB5 background color in the SB6 blue, keeping its brightness."""
    if v == 0:
        return 0
    h, s, val = colorsys.rgb_to_hsv(*_rgb(v))
    return _bgr(*colorsys.hsv_to_rgb(HUE, min(1.0, s * SAT), val * VALUE))


def _palette(rom, pid):
    addr = 0xC10000 | struct.unpack_from("<H", rom, off(SET3_TABLE + 2 * (pid - 1)))[0]
    dest, count = struct.unpack_from("<HH", rom, off(addr))
    colors = list(struct.unpack_from(f"<{count}H", rom, off(addr) + 4))
    return addr, dest, colors


def apply(rb):
    """Allocates the blue copies; returns their addresses for pal_lookup."""
    cyc = bytearray(rb.d[off(CYCLE):off(CYCLE) + 8 * CYCLE_RECORDS])
    pair = set()
    for k in range(CYCLE_RECORDS):
        start, n, a, b = struct.unpack_from("<HHHH", cyc, 8 * k)
        if (start, n) != (3, 2):
            raise RuntimeError(f"checker cycle record {k} is not [3, 2, c, c]")
        pair |= {a, b}
    if pair != {0x3634, 0x2DD1}:
        raise RuntimeError(f"checker cycle colors {sorted(map(hex, pair))}, expected the orange pair")
    new = bytearray(cyc)
    for k in range(CYCLE_RECORDS):
        _, _, a, b = struct.unpack_from("<HHHH", cyc, 8 * k)
        struct.pack_into("<HH", new, 8 * k + 4, blue(a), blue(b))
    rb.patch(CYCLE, bytes(cyc), bytes(new), "Normal menu: checker cycle colors in blue")

    _, dest, colors = _palette(rb.d, MENU_ID)
    _, pdest, pick = _palette(rb.d, PICK_ID)
    if dest or pdest or len(colors) < len(pick) or pick[16:] != colors[16:len(pick)]:
        raise RuntimeError("set 3 palette 70 (picker) does not share palette 14's colors past the background's")
    colors[1:16] = [blue(c) for c in colors[1:16]]
    blob = struct.pack("<HH", dest, len(colors)) + struct.pack(f"<{len(colors)}H", *colors)
    # the lookup reads [table + 2 * index]: entry 0 (one bank)
    table = rb.alloc("bulk", bytes(2) + blob, "Normal menu / character selection: blue palette and its table")
    rb.d[off(table):off(table) + 2] = struct.pack("<H", table + 2 & 0xFFFF)
    return dict(table=table, checker=(blue(0x3634), blue(0x2DD1)))
