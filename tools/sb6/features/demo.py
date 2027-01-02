"""The title's attract demo: one of SB6's own stages played by four COMs, its HUD and random characters (asm/demo.asm).

Called last: its routines go before the mode gate ($C0:313F, achievements.py) and the per-frame upkeep ($C0:0B44, coop.py)."""
import os

from .. import asar, mdtable
from ..romlib import off
from ..rombuild import BuildError
from . import battle_menu

ASM = os.path.join(os.path.dirname(__file__), "..", "..", "..", "asm", "demo.asm")
# Worlds 1 to 3 (modes); 1-7, 2-7, 3-7, 3-8: their intros take most of the demo's 32 s
STAGES = (0x0D, 0x11, 0x18, 0x10, 0x17, 0x1C, 0x23, 0x24, 0x27, 0x25, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30)


def apply(rb, chcol):
    """`chcol`: colors of each of the character select's cells."""
    dbs = lambda v: ",".join(str(x) for x in v)
    call = lambda a: int.from_bytes(rb.d[off(a) + 1:off(a) + 4], "little")
    for a in (0xC0313F, 0xC00B44):
        if rb.d[off(a)] != 0x22:
            raise BuildError(f"demo: no JSL at ${a:06X}")
    region = max((r for r in rb.regions if r.startswith(("pad_", "free_"))), key=lambda r: rb.regions[r].free())
    start = rb.regions[region].cursor
    defs = dict(mdtable.DEFS, ORG=f"${start:06X}", GATE=f"${call(0xC0313F):06X}", TICK=f"${call(0xC00B44):06X}", NCELL=str(len(chcol)), CHCOL=dbs(chcol),
                STAGES=dbs(STAGES), NSTAGE=str(len(STAGES)), CFGN=str(battle_menu.CFGN), T_DEFAULT=f"${battle_menu.DEFAULT_AT[0]:06X}", DIFF="$7FFCA2",
                **{f"C_{k}": str(v) for k, v in battle_menu.C.items()})
    runs, s = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(start):off(s["end"])])
    for o, x in runs:
        if not (off(start) <= o and o + len(x) <= off(s["end"])):
            raise BuildError("demo.asm wrote outside its section")
        code[o - off(start):o - off(start) + len(x)] = x
    if rb.alloc(region, bytes(code), "Attract demo (asm/demo.asm)") != start:
        raise BuildError("demo: code moved")
    jsl = lambda a: b"\x22" + a.to_bytes(3, "little")
    jml = lambda a: b"\x5C" + a.to_bytes(3, "little")
    for a, n in ((0xC0313F, "dm_gate"), (0xC00B44, "dm_tick")):
        rb.patch(a, bytes(rb.d[off(a):off(a) + 4]), jsl(s[n]), f"attract demo: {n}")
    rb.patch(0xC56EFE, bytes.fromhex("AF1C647EAABF1C6FC58D31108A1A290F8F1C647EA9028F5C627E5C3F31C0"),
             jsl(s["dm_start"]) + jml(0xC0313F) + b"\xEA" * 22, "attract demo: SB6's stages (SB5: 16 of its own)")
    rb.patch(0xC42A6B, bytes.fromhex("858DAABDA215"), jsl(s["dm_seat"]) + b"\xEA\xEA", "attract demo: its bombers are COMs")
