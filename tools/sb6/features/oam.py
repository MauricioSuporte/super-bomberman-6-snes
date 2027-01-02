"""SB5's OAM builder ($C0:1459), its loops over the objects and their sprites replaced by faster ones with the same
result (asm/oam.asm): every stage."""
import os

from .. import asar
from ..rombuild import BuildError, off
from . import sb1_enemies

ASM = os.path.join(os.path.dirname(__file__), "..", "..", "..", "asm", "oam.asm")
REGION = "sb1_f3"


def apply(rb):
    region = rb.regions[REGION]
    runs, syms = asar.assemble_into(rb.d, ASM, {"ORG": f"${region.cursor:06X}", "STFIX": f"${sb1_enemies.SYMS['st_fix']:06X}"})
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"oam.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc(REGION, bytes(out[off(start):off(end)]), "OAM builder: its loops, faster (asm/oam.asm)")
    a = syms["oam_loop"]
    rb.patch(0xC0146A, bytes.fromhex("AC 9B 04 80 30"), bytes([0x5C, a & 0xFF, a >> 8 & 0xFF, a >> 16, 0xEA]),
             "OAM builder: the objects' loop (asm/oam.asm oam_loop; SB5's $C0:146F-$14A2, $C0:152E-$1690 no longer run)")
