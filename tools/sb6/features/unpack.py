"""Data kept packed in the ROM (sb6/pack.py) and unpacked into bank $7F while a screen or a stage loads (asm/unpack.asm),
never while it runs: read or sent from $7F it costs what it cost in ROM.

$7F:1000-$DFFF is free on every screen and stage (docs/FREE_SPACE.md, `qa_check.py wram`).
Screens: `wram(size)` = where a screen's data lies unpacked, `store` packs it (the screen's code calls `JSL !UNPACK`).
Stages: `stage_put(stages, data, label)` gives the data a place in the stages' own block ($7F:1000 up to the HUD's), `hud_put` in
the HUD's; `finish`, once every feature is built, packs a block a stage; the stage init (asm/coop.asm c4_stage_slots -> modes.asm
`stage`) unpacks the stage's, asm/hud.asm hud_load the HUD's."""
import os

from .. import asar, pack
from ..mdtable import UNPACK, UNPACK_BASE, UNPACK_END
from ..rombuild import BuildError
from ..romlib import off

ASM = os.path.join(os.path.dirname(__file__), "..", "..", "..", "asm", "unpack.asm")
HUD_SIZE = 0x3E00
PART = 0x2800                           # bytes of a stage's block in a record, before packing
HUD_BASE = UNPACK_END - HUD_SIZE
SAVED = {}                              # label -> (raw, packed) bytes
STAGE = {}                              # stage -> its block
HUD = bytearray()


def wram(size, base=UNPACK_BASE):
    if base + size > UNPACK_END:
        raise BuildError(f"unpack: {size} bytes at $7F:{base:04X} do not fit")
    return 0x7F0000 | base


def _regions(rb):
    """The regions with most room first (the bank-bound ones left alone)."""
    names = [n for n in rb.regions if not n.startswith(("bank81", "free_81", "e3_", "c0", "c7", "objmap", "bulk", "modes", "unpack"))]
    return sorted(names, key=lambda n: -rb.regions[n].free())


def store(rb, regions, data, dest, label):
    """Allocates `data` packed; returns the defines' values (bank, source, destination)."""
    p = pack.compress(bytes(data))
    regions = [regions] if isinstance(regions, str) else list(regions)
    a = rb.alloc(regions + [n for n in _regions(rb) if n not in regions], p, f"{label} (packed, {len(data)} B in $7F:{dest & 0xFFFF:04X})")
    if (a & 0xFFFF) + len(p) > 0x10000:
        raise BuildError(f"unpack: {label} crosses a bank")
    SAVED[label] = (len(data), len(p))
    return f"${a >> 16:02X}", f"${a & 0xFFFF:04X}", f"${dest & 0xFFFF:04X}"


def defs(prefix, at):
    return dict(zip((prefix + "_BANK", prefix + "_SRC", prefix + "_DST"), at))


def stage_put(stages, data, label, need=True):
    """A place ($7F address) for `data` in the block of each of `stages`; None if it does not fit (need=False)."""
    stages = [stages] if isinstance(stages, int) else list(stages)
    at = max(len(STAGE.get(s, b"")) for s in stages)
    if UNPACK_BASE + at + len(data) > HUD_BASE:
        if need:
            raise BuildError(f"unpack: no room for {label} ({len(data)} bytes) on stage(s) {[hex(s) for s in stages]}")
        return None
    for s in stages:
        b = STAGE.setdefault(s, bytearray())
        b.extend(bytes(at - len(b)))
        b.extend(data)
    return 0x7F0000 | UNPACK_BASE + at


def stage_write(stage, addr, data):
    o = (addr & 0xFFFF) - UNPACK_BASE
    STAGE[stage][o:o + len(data)] = data


def hud_put(data, label):
    at = len(HUD)
    HUD.extend(data)
    if len(HUD) > HUD_SIZE:
        raise BuildError(f"unpack: {label}: the HUD's data is over {HUD_SIZE} bytes")
    return 0x7F0000 | HUD_BASE + at


def finish(rb):
    recs = []
    for st, data, base in [(0xFF, HUD, HUD_BASE)] + [(s, STAGE[s], UNPACK_BASE) for s in sorted(STAGE)]:
        name = "the HUD, every stage" if st == 0xFF else f"stage ${st:02X}: BG animations, bosses, Bubble Chip, weather"
        parts = -(-len(data) // PART)                # (a big block: several records, each where there is room)
        size = -(-len(data) // parts)
        for i in range(parts):
            recs.append((st, *store(rb, _regions(rb), data[size * i:size * (i + 1)], base + size * i,
                                    name + (f", part {i + 1}" if parts > 1 else ""))))
    rows = " : ".join(f"db ${st:02X},{bank} : dw {src},{dst}" for st, bank, src, dst in recs)
    runs, syms = asar.assemble_into(rb.d, ASM, {"ROWS": rows})
    lo, hi = off(UNPACK), off(syms["end"])
    code = bytearray(rb.d[lo:hi])
    for o, x in runs:
        if o < lo or o + len(x) > hi:
            raise BuildError("unpack.asm wrote outside its section")
        code[o - lo:o - lo + len(x)] = x
    if rb.alloc("unpack", bytes(code), "unpacks a screen's / stage's data into $7F (asm/unpack.asm)") != UNPACK:
        raise BuildError("unpack.asm moved")
    raw, packed = (sum(v[k] for v in SAVED.values()) for k in (0, 1))
    return f"packed data: {raw} -> {packed} bytes ({raw - packed} saved), {len(STAGE)} stages' blocks of at most " \
           f"{max(map(len, STAGE.values()))} bytes, HUD {len(HUD)}"
