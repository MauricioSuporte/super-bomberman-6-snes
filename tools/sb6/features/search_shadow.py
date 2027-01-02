"""The shadow on the ground under a search bomb, which hovers (Unity's SearchBomb.cs; asm/search_shadow.asm): every stage
and Battle Mode. Drawn after SB5's OAM builder, nothing but one test when no search bomb is out."""
import os

from .. import asar
from ..rombuild import BuildError
from ..romlib import off
from . import bombs

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "search_shadow.asm")
HOOK = 0xC00B5D                     # the main loop's OAM builder JSL (clown_oam, louie_abilities' la_oam chained before)
REGION = "stream_ef"


def apply(rb):
    """After every other hook of HOOK."""
    b = bytes(rb.d[off(HOOK):off(HOOK) + 4])
    if b[0] != 0x22:
        raise BuildError("search_shadow: no JSL at $C0:0B5D")
    region = rb.regions[REGION]
    start = region.cursor
    runs, syms = asar.assemble_into(rb.d, ASM, {"ORG": f"${start:06X}", "OAM": f"${int.from_bytes(b[1:], 'little'):06X}",
                                                "TILE": f"${bombs.SHADOW_TILE - 0xE0:04X}"})
    end = syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"search_shadow.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    if rb.alloc(REGION, bytes(out[off(start):off(end)]), "search bombs' shadow (asm/search_shadow.asm)") != start:
        raise BuildError("search_shadow: code moved")
    rb.patch(HOOK, b, b"\x22" + rb.le24(syms["sh_oam"]), "main loop OAM hook: the search bombs' shadows (then the older hooks)")
    return syms
