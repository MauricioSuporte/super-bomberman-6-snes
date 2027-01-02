"""World map: ZONE1 = Super Bomberman 1's World 1 map, ZONE2 = Super Bomberman 2's.

SB5's map script ($C7:1440, task 9, mode 3) loads, for every zone (also on
each L/R zone change, while the screen is dark), the lava background (set 3
archive $0E + arrangement $0E of set 4 on BG2) and, at $C7:148C, the BG3
archives $4C/$4D/$0D and palette $0F (CGRAM 0-15, whose entries 1-11 are also
the BG3 text colors); then it jumps on the zone ($1036, table at $C7:149B).
Zones 1 and 2 begin with

    27 nn  2A nn  FF 8D nn 04 01 00 00   island tiles, palettes 1-5, BG1
    ...
    2C 02 01  2C 03 01                   lava palette cycles (CGRAM $11-$1A)
    2C 09 01                             stage marker blink (OBJ CGRAM $92-$95)

The hack:
* $C7:1481 calls a script that runs `FF 1A F5` and then the same loads
  (first, since SB5 draws the lava arrangement relative to BG2's V scroll,
  which ZONE2's stars move) (wmap_op, asm/world_map.asm): per zone, the animation of asm/world_map.asm
  ($0190), CGADSUB shadow $0314 (SB5 subtracts half of BG2: the dark lava;
  off on ZONE1/ZONE2) and BG2 V scroll $0321, then the map music
  (asm/title_music.asm map_music: SB1's driver on ZONE1, SB2's on ZONE2,
  SB5's own map song elsewhere; switching drivers takes ~0.6-0.9 s of the dark
  screen);
* the first line of zones 1 and 2 calls a script that loads graphics set 1
  (null in the cartridge's three set tables): archives = BG1/BG2 tiles
  (raw) in the tiles SB5 reloads on every zone change (TILE_RANGES: $100-$1FF,
  the island's, then 1-$40, the lava's; tile 0 stays blank); palette n = BG palettes from 1
  (palette 0 stays the BG3 text's), arrangements on BG2 (sea / stars) and BG1 (island / ships);
* the lava cycles of zones 1 and 2 are skipped.

ZONE1: assets/world_map/zone1_sb1.png (SB1's island, clouds and tower) with
start_sign.png (SB5's START sign) on top; the sea is water.png, one 16x16
tile whose 7 frames the NMI sends every FRAME_TIME frames.
ZONE2: zone2_ships.png (SB2's ships, OBJ there, BG1 here) over zone2_stars.png
(BG2, 256x256, scrolled up half a pixel per frame like SB2's); the lights of
zone2_lights.png cycle their colors from zone2_lights.json (one color per
frame and light, 64 frames), written to CGRAM by the NMI.

Music: tools/extract_world_map.py made assets/sound/sb1_world_map.bin (SB1's
sound RAM $0800-$A1BB as SB1 uploads it at boot; song $87 on port 0) and
sb2_world_map.bin + _ff00.bin (SB2's $0800-$E6DF and $FF00-$FF38 while its map
song plays; song $02). sound() builds, per driver, an IPL upload list (a small
loader at $0200 with a segment table, plus extra blocks) and the parts of the
image the map plays (DRIVERS keep: 3 bytes per handshake, SB1's samples read
from the World 1 songs' copies), and a table for asm/title_music.asm.
"""
import json
import os
import struct

import numpy as np
from PIL import Image

from .. import asar, lz
from ..rombuild import BuildError
from ..romlib import off
from ..snesgfx import encode_4bpp
from . import world3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "world_map.asm")
SET = 1                   # graphics set of the map (null in the cartridge)
FIRST_PAL = 1             # BG palettes 1-7 (palette 0 = lava/BG3 text colors, kept)
MAX_PALS = 7
# BG tiles SB5 reloads on every zone change (VRAM words; chr base 0): $1000-$1FFF (tiles $100-$1FF, the
# zone's island) and $0000-$040F (tiles 0-$40, the lava); tiles $41-$FF and $200-$2FF are loaded once
# per map and must stay. Packed tile n goes to TILE_RANGES in order.
TILE_RANGES = ((0x100, 0x100), (0x001, 0x40))      # (first tile, count); tile 0 stays SB5's blank
# (the stages' BG3 map is mostly tile 0 and they do not reload it)
TILE_BASE = TILE_RANGES[0][0]
MAX_TILES = sum(n for _, n in TILE_RANGES)


def _vt(i):
    for first, n in TILE_RANGES:
        if i < n:
            return first + i
        i -= n
    raise BuildError("world map: too many tiles")


ROWS = 30                 # BG1 map rows drawn (V scroll 0 shows map lines 1-224)
WATER_TILE = 1            # ZONE1: tiles 1-4 = the sea tile (top left, top right, bottom left, bottom right)
FRAME_TIME = 12           # frames per sea frame (SB1: ~12, measured in Mesen)
WMAP_OP = 0xF5            # FF 1A F5 (asm/picker.asm pick_op)
COMMON_AT = 0xC71481
COMMON_ORIG = bytes.fromhex("26 03 27 0E FF 8D 0E 04 02 00 00 27 4C 27 4D 27 0D 2A 0F")
# FF 1A F5 runs first: SB5 draws the lava arrangement (FF 8D 0E) relative to BG2's V scroll ($0321),
# which ZONE2's stars leave anywhere
ZONES = {   # zone: (first line, its bytes, lava cycles address)
    1: (0xC714A9, bytes.fromhex("27 0F 2A 10 FF 8D 0F 04 01 00 00"), 0xC714B9),
    2: (0xC714D2, bytes.fromhex("27 10 2A 11 FF 8D 10 04 01 00 00"), 0xC714EB),
}
CYCLES_ORIG = bytes.fromhex("2C 02 01 2C 03 01")
MAP_REQ = 0x04            # SB5's map music: request group 0 id 4
STUB_AT = 0x1100          # Hudson driver code that its loader ($0FF0-$1043) does not use
LOADER_AT = 0x0200        # under SB1's / SB2's drivers
# foreign drivers (index 1, 2): sound RAM image, extra IPL blocks, entry, ready ports 2/3, song, echo
# xor of port 0, SFX for SB5's menu move / accept (SB1: port 1 commands 0 / 1; SB2: port 0 $51 / $52)
# $1036 = zone - 1: (animation start, driver, CGADSUB); the other zones (0, 0, $C2)
ZONE_TABLE = {0: (1, 1, 0x00), 1: (3, 2, 0x00), 2: (5, 0, 0x00)}    # (ZONE3: Unity's World 3 map, Hudson's driver: its
#                                                                  song = sb1_music "w3mapm" through sb1m_song)
ZONE3_AT, ZONE3_LEN = 0xC714FD, 0x3D    # SB5's ZONE3 lines up to its marker blink (2C 09 01 at $C7:153A)
# the SPC's boot ROM ($FFC0-$FFFF): SB2's driver leaves it switched off ($F1 = $33), so its "back to the
# IPL" command 6 would jump into RAM; a copy goes there with the driver
IPL_ROM = bytes.fromhex("CD EF BD E8 00 C6 1D D0 FC 8F AA F4 8F BB F5 78 CC F4 D0 FB 2F 19 EB F4 D0 FC 7E F4 D0 0B"
                        "E4 F5 CB F4 D7 00 FC D0 F3 AB 01 10 EF 7E F4 10 EB BA F6 DA 00 BA F4 C4 F4 DD 5D D0 DB 1F"
                        "00 00 C0 FF")
# keep: the ARAM ranges uploaded (the rest of the image is other songs, SFX and samples the map never plays),
# measured in Mesen with tools/mesen/qa.lua aramuse (every SPC700 / S-DSP read from the driver's cold start on,
# 30 s of the map song + SFX move / accept; S-DSP reads of silent voices left out; then 120 s watching only
# what is left out: nothing but silent voices' BRR fetches): SB1 = driver code and
# tables $0800-$231F, samples 2, 4 (song), 6 (move), 7 (song), SFX data, the map song (read $9DDE-$9EE3),
# song / instrument / sample maps, SB6's instrument 6 + directory + accept recording ($A200 on); SB2 = driver
# code and the map song ($32C0-$3DA9), directory $5800, samples 2-13 ($640E-$A9BB), data read at $BC8E, SB6's
# accept recording (SFX $52) at $A9BC, over samples $0E / $0F (_sb2_accept; only its length is uploaded). dir / samples: the sample directory and its entries (pieces are cut at their
# samples, found in the ROM whole).
DRIVERS = [
    dict(name="SB1", image="sb1_world_map.bin", extra=(), entry=0x0812, ready=(0x68, 0x09), song=0x87,
         echo=0x00, sfx=(0x00, 0x01), dir=0xA300, samples=9,
         keep=[(0x0800, 0x2320), (0x58E2, 0x5BB2), (0x6096, 0x68AC), (0x6BC4, 0x89F0), (0x89F0, 0x8B10),
               (0x9D00, 0xA1BC), (0xA200, 0x10000)]),
    dict(name="SB2", image="sb2_world_map.bin", extra=((0xFF00, "sb2_world_map_ff00.bin"), (0xFFC0, IPL_ROM)), entry=0x0800,
         ready=(0xAA, 0xAA), song=0x02, echo=0x80, sfx=(0x51, 0x52), dir=0x5800, samples=0x14,
         # (sample 1 for 9: _sb2_bass; sample 9, $8DFF-$97A9, not played any more)
         keep=[(0x0800, 0x3E00), (0x5800, 0x5A00), (0x5A36, 0x8DFF), (0x97AA, 0xA9BC), (0xA9BC, None), (0xBC80, 0xBCB0)]),
]
DRV_ENTRY = 12            # bytes per driver in the table (asm/title_music.asm)


# SB5's own ZONE1 / ZONE2 data, unused since apply() replaces both zones: set 3 archives $0F / $10 (island
# tiles, LZ), set 3 palettes $10 / $11, set 4 arrangements $0F / $10 (islands, BG1). The same tiles and
# palettes are also listed in sets 0 (archives $6E / $6F) and 6 (archives $12 / $13, palettes $3E / $3F),
# but no script loads them there (set 6 is only selected natively at $C5:13DE, for its ids 1 / 2) and the
# only script lines that load them are the zone lines apply() bypasses. Each block is contiguous.
OLD_ZONE_DATA = [
    ("free_d3", 0xD3C670, 7838, 0x121EA85B, "freed SB5 ZONE1/ZONE2 island tiles (set 3 archives $0F/$10)"),
    ("free_e2", 0xE21371, 1952, 0x025298F6, "freed SB5 ZONE1/ZONE2 island arrangements (set 4 $0F/$10)"),
    ("free_81", 0xC1985E, 328, 0x734615E7, "freed SB5 ZONE1/ZONE2 palettes (set 3 $10/$11), bank $81"),
    # ZONE3, now the World 3 Hall: its only loader was SB5's ZONE3 script ($C7:14FD `27 11 2A 12 FF 8D 11 04`)
    ("free_d3_z3", 0xD3E50E, 3017, 0x3414F6ED, "freed SB5 ZONE3 planet tiles (set 3 archive $11)"),
    ("free_e2_z3", 0xE21B11, 868, 0x71970964, "freed SB5 ZONE3 arrangement (set 4 $11)"),
    ("free_81_z3", 0xC199A6, 196, 0x67AD8B2A, "freed SB5 ZONE3 palette (set 3 $12), bank $81"),
]


def free_old_zones(rb):
    """Fills SB5's unused ZONE1 / ZONE2 data with $FF and declares it as free regions (the table
    entries stay: nothing loads them)."""
    for name, start, size, crc, purpose in OLD_ZONE_DATA:
        rb.free_old(name, start, size, crc, purpose)


def _accept_sample(sound_dir, cache_dir):
    """SB6's menu accept recording: (BRR ending in END without loop, S-DSP pitch)."""
    from .title_music import menu_samples
    return next((d, p) for sid, d, p, *_ in menu_samples(sound_dir, cache_dir) if sid == 4)


# SB1's sound RAM ($0800 header: instrument table $2200, directory $2300 (DIR $23), SFX $89F0,
# SFX map $A03C, instrument map $A0BC, sample map $A13C). SFX n: sequence = word $89F2 +
# 2 * [$A03C + n]: 8B instrument, 86 vol L R, 89 ADSR2 ADSR1, 80 raw pitch, 8D key on, 91 wait
# (ticks, ~22 ms), 8E key off, 92 end; SFX 1 (accept) plays on voice 0, the map song on 1-7.
SB1_ACCEPT_SEQ = 0x8A14
SB1_ACCEPT_TICKS = 34


def _sb1_accept(image, sound_dir, cache_dir):
    """SB1's accept SFX (port 1 command 1) plays SB6's recording, so the map song goes on: a new
    instrument 6 (instrument table moved to $A200, record $A210 = instrument 4's with sample 8),
    the directory moved to $A300 with entry 8 = the recording at $A330; SFX 1 = one note."""
    brr, pitch = _accept_sample(sound_dir, cache_dir)
    base = 0x0800
    img = bytearray(image)

    def at(a):
        return a - base

    def put(a, b, expect=None):
        if expect is not None and bytes(img[at(a):at(a) + len(expect)]) != expect:
            raise BuildError(f"world map: SB1's sound RAM at ${a:04X} is not as expected")
        img[at(a):at(a) + len(b)] = b

    if len(img) > at(0xA200):
        raise BuildError("world map: SB1's sound RAM reaches $A200")
    put(0x0E09, bytes([0xF6, 0x00, 0xA2]), bytes([0xF6, 0x00, 0x22]))      # instrument table
    put(0x0E0E, bytes([0xF6, 0x01, 0xA2]), bytes([0xF6, 0x01, 0x22]))
    put(0x1FA6, bytes([0xE8, 0xA3]), bytes([0xE8, 0x23]))                  # DIR
    put(0xA0BC + 6, b"\x06", bytes([0xFF]))                                     # instrument 6
    put(0xA13C + 8, b"\x08", bytes([0xFF]))                                     # sample 8
    record = bytearray(img[at(0x227C):at(0x227C) + 16])
    record[12] = 8
    seq = bytes([0xF5, 0x07, 0x8B, 0x06, 0x86, 0x7F, 0x7F, 0x89, 0xE0, 0xFF, 0x80, pitch & 0xFF, pitch >> 8,
                 0x8D, 0x91, SB1_ACCEPT_TICKS, 0x8E, 0x91, 0x02, 0x92])
    put(SB1_ACCEPT_SEQ, seq, bytes.fromhex("F5 07 8B 04 86 7F 7F 89 94 DD"))
    img += bytes(at(0xA200) - len(img))
    table = bytes(img[at(0x2200):at(0x2200) + 12]) + struct.pack("<H", 0xA210)
    directory = bytes(img[at(0x2300):at(0x2300) + 32]) + struct.pack("<HH", 0xA330, 0xA330)
    img += table.ljust(16, b"\x00") + bytes(record)
    img += bytes(at(0xA300) - len(img)) + directory.ljust(0x30, b"\x00") + brr
    return bytes(img)


# SB2's sound RAM: SFX n (port 0 $41 + n) = word $2206 + 2 * n -> mask of SFX voices, a sequence pointer each (voice 0
# is not the map song's); D1 fixed length (0: a byte per note), DD instrument ($2A72 + 4 * n: sample, ADSR, spare),
# D8 pan, D6 volume, D2 octave, DA detune (added to the S-DSP pitch), note << 4 + length in ticks, D0 end. Per
# sample $5900 + 4 * n: pitch multiplier (0 = none), transpose, fine.
SB2_ACCEPT_SFX, SB2_ACCEPT_SEQ, SB2_ACCEPT_INST, SB2_ACCEPT_SAMPLE = 0x254C, 0x2551, 5, 0x13
SB2_ACCEPT_AT = 0xA9BC
SB2_PITCHES = (0x1023, 0x102F)         # low / high bytes of octave 5's pitches
SB2_PAN = 0x1048                       # voice volume = [SB2_PAN + pan] / [SB2_PAN + $1E - pan] * volume / 256
SB2_ACCEPT_PAN = 0x79                  # past the table (it is too quiet in the middle, $55): $EE / $EF
SB2_ACCEPT_VOL = 0x8A                  # -> voice volume $7F, as the stream driver plays the menu SFX


def _sb2_accept(image, sound_dir, cache_dir):
    """SB2's accept SFX (port 0 $52) plays SB6's recording on voice 0, so the map song goes on: one note of
    instrument 5 (used by that SFX alone), whose sample $13 is the recording at SB2_ACCEPT_AT."""
    brr, pitch = _accept_sample(sound_dir, cache_dir)
    img = bytearray(image)

    def put(a, b, expect):
        o = a - 0x0800
        if bytes(img[o:o + len(expect)]) != bytes(expect):
            raise BuildError(f"world map: SB2's sound RAM at ${a:04X} is not as expected")
        img[o:o + len(b)] = b

    if SB2_ACCEPT_AT + len(brr) > 0xBC80:
        raise BuildError("world map: SB2's accept recording reaches $BC80")
    lo, hi = (img[a - 0x0800:a - 0x0800 + 12] for a in SB2_PITCHES)
    octave, note, base = min(((o, n, (lo[n] | hi[n] << 8) >> (5 - o)) for o in range(1, 6) for n in range(12)),
                             key=lambda t: abs(t[2] - pitch))
    if abs(pitch - base) > 127:
        raise BuildError("world map: SB2's driver cannot play the accept recording's pitch")
    put(SB2_PAN + SB2_ACCEPT_PAN, [0xEE], [0xEE])
    put(SB2_PAN + (0x1E - SB2_ACCEPT_PAN & 0xFF), [0xEF], [0xEF])
    put(SB2_ACCEPT_SFX, struct.pack("<BH", 1, SB2_ACCEPT_SEQ), bytes.fromhex("03 51 25 73 25"))
    seq = bytes([0xD1, 0x00, 0xDD, SB2_ACCEPT_INST, 0xD8, SB2_ACCEPT_PAN, 0xD6, SB2_ACCEPT_VOL, 0xD2, octave,
                 0xDA, pitch - base & 0xFF, note + 1 << 4, 0xFF, 0xD0])
    put(SB2_ACCEPT_SEQ, seq, bytes.fromhex("D1 01 DD 05 D8 12 D6 64 DE 07 D2 04"))
    put(0x2A72 + 4 * SB2_ACCEPT_INST, bytes([SB2_ACCEPT_SAMPLE, 0xFF, 0xE0]), [SB2_ACCEPT_SAMPLE, 0x8F, 0xE0])
    put(0x5900 + 4 * SB2_ACCEPT_SAMPLE, bytes(4), bytes.fromhex("03 00 00 0A"))
    put(0x5800 + 4 * SB2_ACCEPT_SAMPLE, struct.pack("<HH", SB2_ACCEPT_AT, SB2_ACCEPT_AT),
        struct.pack("<HH", 0xE42A, 0xE445))
    for i in (0x0E, 0x0F):             # their samples are overwritten: the recording too (nothing plays them)
        struct.pack_into("<HH", img, 0x5000 + 4 * i, SB2_ACCEPT_AT, SB2_ACCEPT_AT)
    o = SB2_ACCEPT_AT - 0x0800
    img[o:o + len(brr)] = brr
    return bytes(img)


def _bgr(c):
    r, g, b = (round(int(v) * 31 / 255) for v in c[:3])
    return r | g << 5 | b << 10


def _list(blocks, tail=b""):
    return b"".join(struct.pack("<HH", len(d), a) + d for a, d in blocks) + b"\x00\x00" + tail


def _loader(segments, entry):
    """$0200: for each (ARAM address, triples) of segments, its triples on ports 1-3 (sequence on port 0
    from 0, echoed, running on across segments); one more handshake, then port 0 = 0, ports 2/3 out = 0,
    JMP entry (the driver starts with ports 0-3 = 0). The segment table follows the code."""
    code, fix = bytearray(), {}

    def emit(*b):
        code.extend(b)

    def branch(op, label):            # op + relative byte, filled below
        emit(op, 0)
        fix[len(code) - 1] = label

    labels = {}
    emit(0xCD, 0x00)                                  # MOV X,#0       sequence
    emit(0x8F, 0x00, 0x04, 0x8F, 0x00, 0x05)          # MOV $04/$05,#table (patched below)
    labels["seg"] = len(code)
    emit(0x8D, 0x00)                                  # MOV Y,#0
    for dp in range(4):                               # $00/$01 destination, $02/$03 triples
        emit(0xF7, 0x04, 0xC4, dp)                    # MOV A,[$04]+Y / MOV dp,A
        if dp < 3:
            emit(0xFC)                                # INC Y
    emit(0xE4, 0x04, 0x60, 0x88, 0x04, 0xC4, 0x04,    # $04/$05 += 4
         0xE4, 0x05, 0x88, 0x00, 0xC4, 0x05)
    emit(0xBA, 0x02)                                  # MOVW YA,$02
    branch(0xF0, "done")                              # BEQ done       (triples 0: end of the table)
    emit(0x8D, 0x00)                                  # MOV Y,#0
    labels["loop"] = len(code)
    emit(0x3E, 0xF4, 0xD0, 0xFC)                      # CMP X,$F4 / BNE
    for port in (0xF5, 0xF6, 0xF7):                   # MOV A,port / MOV [$00]+Y,A / INC Y / BNE / INC $01
        emit(0xE4, port, 0xD7, 0x00, 0xFC, 0xD0, 0x02, 0xAB, 0x01)
    emit(0xD8, 0xF4, 0x3D, 0x1A, 0x02)                # MOV $F4,X / INC X / DECW $02
    branch(0xD0, "loop")                              # BNE loop
    branch(0x2F, "seg")                               # BRA seg
    labels["done"] = len(code)
    emit(0x3E, 0xF4, 0xD0, 0xFC,                      # CMP X,$F4 / BNE   (final kick)
         0xD8, 0xF4,                                  # MOV $F4,X
         0xE4, 0xF4, 0xD0, 0xFC,                      # MOV A,$F4 / BNE   (port 0 = 0)
         0x8F, 0x00, 0xF6, 0x8F, 0x00, 0xF7,          # MOV $F6,#0 / MOV $F7,#0
         0x5F, entry & 0xFF, entry >> 8)              # JMP entry
    for at, label in fix.items():
        rel = labels[label] - (at + 1)
        if not -128 <= rel < 128:
            raise BuildError("world map: loader branch out of range")
        code[at] = rel & 0xFF
    table = LOADER_AT + len(code)
    code[3], code[6] = table & 0xFF, table >> 8
    code += b"".join(struct.pack("<HH", a, n) for a, n in segments) + bytes(4)
    if LOADER_AT + len(code) > 0x0400:
        raise BuildError("world map: loader + segment table too long")
    return bytes(code)


MIN_SHARED = 64          # shortest piece of a sound RAM image taken from data already in the ROM
_shared = []             # (ROM address, bytes) the drivers' parts read from other features' data (check_shared)


def _pieces(image, keep, dir_at, samples):
    """The kept ARAM ranges of a sound RAM image ($0800 on), cut at every sample start / end of the
    directory at dir_at (its first `samples` entries: so that a sample stored elsewhere in the ROM is found
    whole)."""
    end = 0x0800 + len(image)
    cuts, ends = set(), {}
    for i in range(samples):
        s = struct.unpack_from("<H", image, dir_at - 0x0800 + 4 * i)[0]
        if not 0x0800 <= s < end:
            continue
        e = s
        while e + 9 <= end and not image[e - 0x0800] & 1:
            e += 9
        ends[s] = min(e + 9, end)
        cuts |= {s, ends[s]}
    out = []
    for a, b in keep:
        b = ends[a] if b is None else min(b, end)     # None: the sample that starts there
        for c in sorted(x for x in cuts if a < x < b) + [b]:
            out.append((a, c))
            a = c
    return out


def _find_shared(rb, blob):
    """ROM address of blob inside data allocated so far (another feature's), or None."""
    if len(blob) < MIN_SHARED:
        return None
    for addr, size, _, label in rb.allocs:
        o = off(addr)
        i = bytes(rb.d[o:o + size]).find(blob)
        if i >= 0:
            return addr + i
    return None


def _sb2_bass(img):
    """The map song's bass, SB2's sample $09 (the "quau" the owner forbids, as in sb1_music.SB2_NATIVE), on sample $01 x 0.8:
    the instrument's sample and the volumes its tracks set while they play it."""
    from . import sb1_music as M
    w = lambda a: struct.unpack_from("<H", img, a - 0x0800)[0]
    p = w(w(0x2E00) + 2 * (DRIVERS[1]["song"] - 1))
    if img[p - 0x0800] != 0xFF or img[p + 17 - 0x0800] != 1:
        raise BuildError("world map: SB2's map song is not as expected")
    inst = p + 21                       # (after the tracks, 01 timebase, 02 size)
    quau = {k for k in range(img[p + 20 - 0x0800] // 4) if img[inst + 4 * k - 0x0800] == 9}
    for k in quau:
        img[inst + 4 * k - 0x0800] = 1
    vols, todo, seen = {}, [w(p + 1 + 2 * c) for c in range(8)], set()
    while todo:
        a, cur = todo.pop(), None
        if a in seen:
            continue
        seen.add(a)
        while True:
            b = img[a - 0x0800]
            if b < 0xD0:
                a += 1 if b & 7 else 2
                continue
            if b == 0xD6:
                cur = img[a + 1 - 0x0800]
            elif b == 0xD9:
                vols.setdefault(a + 1, set()).add(cur in quau)
            elif b == 0xDF:
                todo.append(w(a + 1))
            if b in (0xEC, 0xFF):
                break
            a += 1 + M.SB2_OPS[b]
    if not quau or any(len(v) > 1 for v in vols.values()):
        raise BuildError("world map: SB2's map song: its bass")
    for a, v in vols.items():
        if True in v:
            img[a - 0x0800] = round(img[a - 0x0800] * 0.8)
    return bytes(img)


def _segments(rb, drv, image, regs):
    """[(ROM address, ARAM address, triples)] uploading drv's KEEP ranges of image: pieces already in the
    ROM (SB1's samples in the World 1 songs, the accept recording) are read from there, the rest is
    allocated in regs. A segment's last triple may carry up to 2 bytes past its end: the segments go in
    ARAM order, so the next one writes over them (or they land in a part nothing reads)."""
    pieces = []                                   # [aram, aram end, ROM address or None]
    for a, b in _pieces(image, drv["keep"], drv["dir"], drv["samples"]):
        at = _find_shared(rb, image[a - 0x0800:b - 0x0800])
        if pieces and pieces[-1][1] == a and (at is None) == (pieces[-1][2] is None) and (
                at is None or pieces[-1][2] + (a - pieces[-1][0]) == at):
            pieces[-1][1] = b
        else:
            pieces.append([a, b, at])
    segs, own, shared = [], 0, 0
    for a, b, at in pieces:
        n = (b - a + 2) // 3
        if at is None:
            data = image[a - 0x0800:a - 0x0800 + 3 * n].ljust(3 * n, b"\x00")
            at = rb.alloc(regs, data, f"map music: {drv['name']} sound RAM ${a:04X}-${b - 1:04X}")
            own += len(data)
        else:
            _shared.append((at, image[a - 0x0800:b - 0x0800]))
            shared += b - a
        segs.append((at, a, n))
    return segs, own, shared


def check_shared(rb):
    """At the end of the build: the data the map drivers' parts read from other features is unchanged."""
    for at, blob in _shared:
        o = off(at)
        if bytes(rb.d[o:o + len(blob)]) != blob:
            raise BuildError(f"world map music: the shared data at ${at:06X} changed after world_map.sound")


def sound(rb, snd_dir, regions, cache_dir):
    """Driver table + upload data for asm/title_music.asm. regions: one list of regions per driver.
    Runs after sb1_music.apply (SB1's samples are found in its songs' data)."""
    stub = bytes([0x8F, 0x6C, 0xF2,      # MOV $F2,#$6C
                  0x8F, 0xE0, 0xF3,      # MOV $F3,#$E0: FLG soft reset, mute, no echo writes
                  0x8F, 0xB0, 0xF1,      # MOV $F1,#$B0: IPL ROM on, input ports cleared
                  0x5F, 0xC0, 0xFF])     # JMP $FFC0
    l_stub = _list([(STUB_AT, stub), (0x1041, bytes([0x5F, STUB_AT & 0xFF, STUB_AT >> 8]))],
                   struct.pack("<H", STUB_AT))
    stub_at = rb.alloc("bulk", l_stub, "map music: upload list = IPL stub at $1100 + JMP over Hudson's loader RET")
    entries, info = {}, {}
    drivers = list(zip(DRIVERS, regions))
    for drv, regs in drivers:          # SB1 first: SB2's list reads the accept recording in its parts
        with open(os.path.join(snd_dir, drv["image"]), "rb") as f:
            image = f.read()
        image = (_sb1_accept if drv["name"] == "SB1" else _sb2_accept)(image, snd_dir, cache_dir)
        if drv["name"] == "SB2":
            image = _sb2_bass(bytearray(image))
        segs, own, shared = _segments(rb, drv, image, regs)
        blocks = [(LOADER_AT, _loader([(a, n) for _, a, n in segs], drv["entry"]))]
        blocks += [(a, f if isinstance(f, bytes) else open(os.path.join(snd_dir, f), "rb").read())
                   for a, f in drv["extra"]]
        load = rb.alloc("bulk", _list(blocks, struct.pack("<H", LOADER_AT)),
                        f"map music: {drv['name']} upload list = loader at $0200"
                        + "".join(f" + ${a:04X}" for a, _ in drv["extra"]))
        parts = b"".join(struct.pack("<HBH", at & 0xFFFF, at >> 16, n) for at, _, n in segs) + bytes(5)
        p_at = rb.alloc("bulk", parts, f"map music: {drv['name']} parts (ROM address, triples)")
        e = load.to_bytes(3, "little") + p_at.to_bytes(3, "little")
        e += bytes([drv["ready"][0], drv["ready"][1], drv["song"], drv["echo"], drv["sfx"][0], drv["sfx"][1]])
        assert len(e) == DRV_ENTRY
        entries[drv["name"]] = e
        info[drv["name"]] = (drv["name"], len(image), sum(3 * n for *_, n in segs), own, shared, len(segs))
    names = [d["name"] for d, _ in drivers]
    t = rb.alloc("bulk", b"".join(entries[n] for n in names), "map music: driver table (asm/title_music.asm fd_table)")
    defs = {"FD": "1", "FD_TABLE": f"${t:06X}", "FD_STUB": f"${stub_at:06X}", "MAP_REQ": f"${MAP_REQ:02X}"}

    return {"defs": defs, "drivers": [info[n] for n in names]}


def _dist(c, d):
    return sum(((c >> s & 31) - (d >> s & 31)) ** 2 for s in (0, 5, 10))


def _fit(sets, cap=15, seeds=(), most=99):
    """Greedy packing of color sets into palettes of <= cap colors, starting from the seed
    palettes. A set that fits nowhere once `most` palettes exist goes to the palette sharing the
    most colors with it (its other colors are drawn with that palette's closest ones)."""
    pals = [set(p) for p in seeds]
    where = [None] * len(sets)
    for i in sorted(range(len(sets)), key=lambda k: -len(sets[k])):
        s = sets[i]
        best = None
        for p, have in enumerate(pals):
            u = len(have | s)
            if u <= cap and (best is None or u - len(have) < best[0]):
                best = (u - len(have), p)
        if best is not None:
            pals[best[1]] |= s
            where[i] = best[1]
        elif len(pals) < most:
            pals.append(set(s))
            where[i] = len(pals) - 1
        else:
            where[i] = max(range(len(pals)), key=lambda p: len(pals[p] & s))
    return pals, where


class Packer:
    """BG tiles of one zone: cells of color keys (BGR15, or LIGHT + n for a cycling color, -1 =
    transparent), packed into <= MAX_PALS palettes; tiles deduplicated with flips."""
    LIGHT = 0x10000

    def __init__(self, name):
        self.name = name
        self.cells = []           # (layer, tx, ty, keys 8x8)
        self.sets = []
        self.tiles = [bytes(32)]  # tile 0 = empty
        self.known = {}
        self.merged = 0

    def add_layer(self, layer, keys, rows):
        for ty in range(rows):
            for tx in range(32):
                k = keys[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                if (k < 0).all():
                    continue
                cols = set(k[k >= 0].tolist())
                while len(cols) > 15:     # overlapping sprites: the least used color -> the closest one
                    plain = [c for c in cols if c < self.LIGHT]
                    c = min(plain, key=lambda c: (k == c).sum())
                    d = min((d for d in plain if d != c), key=lambda d: _dist(c, d))
                    k[k == c] = d
                    cols.discard(c)
                    self.merged += 1
                self.cells.append((layer, tx, ty, k))
                self.sets.append(cols)

    def add_set(self, cols):
        self.sets.append(set(cols))
        return len(self.sets) - 1

    def fit(self, light_start=(), seeds=()):
        self.pals, self.where = _fit(self.sets, seeds=seeds, most=MAX_PALS if seeds else 99)
        if len(self.pals) > MAX_PALS:
            raise BuildError(f"world map {self.name}: {len(self.pals)} palettes needed, {MAX_PALS} free")
        self.order = [sorted(p) for p in self.pals]
        self.lookup = [{c: i + 1 for i, c in enumerate(p)} for p in self.order]
        self.approx = 0
        for (lay, tx, ty, k), p in zip(self.cells, self.where):    # colors left out: the closest one
            for c in set(k[k >= 0].tolist()) - set(self.order[p]):
                plain = [d for d in self.order[p] if d < self.LIGHT]
                k[k == c] = min(plain, key=lambda d: _dist(c if c < self.LIGHT else light_start[c - self.LIGHT], d))
                self.approx += 1
        self.colors = []
        for p in self.order:
            self.colors += [0] + [light_start[c - self.LIGHT] if c >= self.LIGHT else c for c in p] + [0] * (15 - len(p))
        return self

    def light_cgram(self, n):
        """CGRAM addresses of light n (it may sit in several palettes)."""
        return [16 * (FIRST_PAL + p) + 1 + i for p, pal in enumerate(self.order)
                for i, c in enumerate(pal) if c == self.LIGHT + n]

    def tile_word(self, idx, pal):
        a = np.array(idx, np.uint8)
        for flip, arr in ((0, a), (0x4000, a[:, ::-1]), (0x8000, a[::-1, :]), (0xC000, a[::-1, ::-1])):
            k = arr.tobytes()
            if k in self.known:
                return _vt(self.known[k]) | flip | pal << 10
        self.known[a.tobytes()] = len(self.tiles)
        self.tiles.append(encode_4bpp(a.tolist()))
        return _vt(len(self.tiles) - 1) | pal << 10

    def layer_map(self, layer, rows):
        words = [TILE_BASE] * (32 * rows)             # its tile 0 is blank
        for (lay, tx, ty, k), s in zip(self.cells, self.where):
            if lay != layer:
                continue
            p = s
            idx = [[self.lookup[p][int(k[y, x])] if k[y, x] >= 0 else 0 for x in range(8)] for y in range(8)]
            words[ty * 32 + tx] = self.tile_word(idx, FIRST_PAL + p)
        return words

    def check(self):
        if len(self.tiles) > MAX_TILES:
            raise BuildError(f"world map {self.name}: {len(self.tiles)} tiles, {MAX_TILES} free")


def _keys(rgba):
    """RGBA picture -> BGR15 keys (-1 where alpha = 0)."""
    a = rgba.astype(int)
    r, g, b = (np.round(a[:, :, i] * 31 / 255).astype(int) for i in range(3))
    k = r | g << 5 | b << 10
    k[a[:, :, 3] == 0] = -1
    return k


def build_zone1(asset_dir):
    fg = np.array(Image.open(os.path.join(asset_dir, "zone1_sb1.png")).convert("RGBA"))
    sign = np.array(Image.open(os.path.join(asset_dir, "start_sign.png")).convert("RGBA"))
    m = sign[:, :, 3] > 0
    fg[m] = sign[m]
    pic = np.zeros((ROWS * 8, 256, 4), np.uint8)       # screen line y = map line y + 1
    pic[1:225] = fg[:224]
    water = np.array(Image.open(os.path.join(asset_dir, "water.png")).convert("RGB"))
    nframes = water.shape[1] // 16
    pk = Packer("ZONE1")
    pk.add_layer(1, _keys(pic), ROWS)
    wset = pk.add_set({_bgr(water[y, x]) for y in range(16) for x in range(water.shape[1])})
    pk.fit()
    wpal = pk.where[wset]
    frames = []
    for f in range(nframes):
        blk = b""
        for oy, ox in ((0, 0), (0, 8), (8, 0), (8, 8)):
            blk += encode_4bpp([[pk.lookup[wpal][_bgr(water[oy + y, 16 * f + ox + x])] for x in range(8)]
                                for y in range(8)])
        frames.append(blk)
    pk.tiles += [frames[0][32 * k:32 * k + 32] for k in range(4)]
    bg1 = pk.layer_map(1, ROWS)
    bg2 = [(TILE_BASE + WATER_TILE + (tx & 1) + 2 * (ty & 1)) | (FIRST_PAL + wpal) << 10
           for ty in range(ROWS) for tx in range(32)]
    pk.check()
    preview = np.zeros((224, 256, 3), np.uint8)
    for y in range(224):
        for x in range(256):
            preview[y, x] = water[(y + 1) % 16, x % 16]
    p = pic[1:225]
    a = p[:, :, 3] > 0
    preview[a] = p[a][:, :3]
    return dict(pk=pk, arrs=[(32, ROWS, bg2), (32, ROWS, bg1)], frames=frames, preview=preview)


def build_zone2(asset_dir):
    ships = np.array(Image.open(os.path.join(asset_dir, "zone2_ships.png")).convert("RGBA"))
    lights = np.array(Image.open(os.path.join(asset_dir, "zone2_lights.png")).convert("L")).astype(int)
    stars = np.array(Image.open(os.path.join(asset_dir, "zone2_stars.png")).convert("RGBA"))
    opal = np.array(Image.open(os.path.join(asset_dir, "zone2_palettes.png")).convert("L")).astype(int)
    lj = json.load(open(os.path.join(asset_dir, "zone2_lights.json")))
    table = lj["lights"]
    keys = _keys(ships)
    keys[lights > 0] = Packer.LIGHT + lights[lights > 0] - 1
    skeys = _keys(stars)
    seeds = [set(keys[opal == p].tolist()) for p in range(1, 6) if (opal == p).any()] + [set(skeys.flatten().tolist())]
    pic = np.full((ROWS * 8, 256), -1, int)
    pic[1:225] = keys[:224]
    pk = Packer("ZONE2")
    pk.add_layer(1, pic, ROWS)
    pk.add_layer(2, skeys, 32)
    pk.fit([t[0] for t in table], seeds)
    bg1 = pk.layer_map(1, ROWS)
    bg2 = pk.layer_map(2, 32)
    pk.check()
    writes = [(a, n) for n in range(len(table)) for a in pk.light_cgram(n)]
    period = lj["period"]
    blob = b"".join(bytes([a]) + struct.pack("<H", table[n][f]) for f in range(period) for a, n in writes)
    preview = stars[:224, :, :3].copy()
    s = ships[:224]
    m = s[:, :, 3] > 0
    preview[m] = s[m][:, :3]
    preview = preview.copy()
    return dict(pk=pk, arrs=[(32, 32, bg2), (32, ROWS, bg1)], lights=blob, nwrites=len(writes), period=period,
                preview=preview)


# ZONE3 = SB6 Unity's WorldMap World 3 (tools/unity_w3map.py): the stars on BG2 (both screens of its 64 x 32 map, scrolled
# left to right by asm/world_map.asm), the planets as OBJ (16x16 sprites, tiles from Z3_TILE, OBJ palettes Z3_PALS on),
# animated (their frames sent by the NMI, one planet a frame) and floating as Unity's WorldMapFloatingSprite, and a
# passing star now and then (WorldMapPassingStars)
Z3_TILE = 0x100           # OBJ tiles $100-$17F (OBSEL 3: VRAM word $6000 + 16 x tile); the map's own are under $20
Z3_PALS = 2               # OBJ palettes 2-7 (the map uses 0 and 1)
Z3_SLOT = 40              # OAM slots 40-67 the planets, 68 the passing star (the map's objects use 0-12)
Z3_BLOCKS = {1: (0, 0), 3: (4, 0), 4: (8, 0), 5: (12, 0), 2: (0, 4), 6: (6, 4)}     # planet -> its tile block (col, row)
Z3_STAR = (12, 4)         # the passing star's 4 pictures: tiles $14C-$14F
Z3_PRIO = 0x20            # OBJ priority 2 (as the markers)


def _merge15(count):
    """{BGR15: pixels} -> 15 colors at most: the least used merged into the closest."""
    cols = dict(count)
    while len(cols) > 15:
        c = min(cols, key=cols.get)
        d = min((d for d in cols if d != c), key=lambda d: _dist(c, d))
        cols[d] += cols.pop(c)
    return sorted(cols)


def build_zone3(asset_dir):
    info = json.load(open(os.path.join(asset_dir, "zone3_map.json")))
    stars = np.array(Image.open(os.path.join(asset_dir, "zone3_stars.png")).convert("RGBA"))
    pic = np.zeros((ROWS * 8, 256, 4), np.uint8)       # screen line y = map line y + 1
    pic[1:225] = stars[:224]
    pic[225:, :, :] = stars[:ROWS * 8 - 225]
    pic[0] = stars[223]
    pk = Packer("ZONE3")
    pk.add_layer(2, _keys(pic), ROWS)
    pk.fit()
    bg2 = pk.layer_map(2, ROWS)
    pk.check()
    # the planets: one OBJ palette each (the passing star's colors in the one with room)
    planets = sorted(info["planets"], key=lambda p: p["stage"])
    starpic = np.array(Image.open(os.path.join(asset_dir, "zone3_star.png")).convert("RGBA"))
    star_cols = {_bgr(p) for p in starpic.reshape(-1, 4) if p[3]}
    obj = bytearray(32 * 128)                          # tiles $100-$17F (the frames shown first)
    pals, frames, recs, sprites, floats = [], [], [], [], []
    star_pal = None
    for k, p in enumerate(planets):
        strip = np.array(Image.open(os.path.join(asset_dir, f"zone3_planet{p['stage']}.png")).convert("RGBA"))
        count = {}
        for px in strip.reshape(-1, 4):
            if px[3]:
                count[_bgr(px)] = count.get(_bgr(px), 0) + 1
        cols = _merge15(count)
        if star_pal is None and len(cols) + len(star_cols - set(cols)) <= 15:
            cols = sorted(set(cols) | star_cols)
            star_pal = k
        pals.append(cols)
        lut = {}

        def index(px, cols=cols, lut=lut):
            if not px[3]:
                return 0
            c = _bgr(px)
            if c not in lut:
                lut[c] = 1 + cols.index(min(cols, key=lambda d: _dist(c, d)))
            return lut[c]
        w, h = p["w"], p["h"]
        tw = w // 8
        bc, br = Z3_BLOCKS[p["stage"]]
        nfr = strip.shape[1] // w
        fdata = []
        for f in range(nfr):
            blk = b""
            for r in range(4):                         # 4 tile rows (32 px; the picture bottom-aligned in it)
                for c in range(tw):
                    y0 = 8 * r - (32 - h)
                    tile = [[index(strip[y0 + y, w * f + 8 * c + x]) if 0 <= y0 + y < h else 0 for x in range(8)]
                            for y in range(8)]
                    blk += encode_4bpp(tile)
            fdata.append(blk)
        for r in range(4):                             # frame 0 in the archive
            for c in range(tw):
                t = (br + r) * 16 + bc + c
                obj[32 * t:32 * t + 32] = fdata[p["seq"][0]][32 * (r * tw + c):32 * (r * tw + c) + 32]
        frames.append(fdata)
        cx, cy = p["center"]
        x0, y0 = cx - w // 2, cy - 16
        attr = Z3_PRIO | (Z3_PALS + k) << 1 | 1
        for r in range(2):
            for c in range(tw // 2):
                sprites.append((x0 + 16 * c, y0 + 16 * r, (br + 2 * r) * 16 + bc + 2 * c, attr, k))
        period = round(60 * p["cycle"])
        phase = round(p["offset"] * period) % period
        floats.append(([int(round(p["amp"] * np.sin(2 * np.pi * f / period))) for f in range(period)], phase))
        recs.append(dict(vram=0x6000 + 16 * (Z3_TILE + br * 16 + bc), row=32 * tw, time=round(60 * p["time"]),
                         seq=p["seq"]))
    if star_pal is None:
        raise BuildError("world map ZONE3: no planet palette has room for the passing star's colors")
    for n in range(4):                                 # the passing star's 4 pictures (7 x 7 in 8 x 8 tiles)
        cols = pals[star_pal]
        tile = [[1 + cols.index(_bgr(starpic[y, 8 * n + x])) if starpic[y, 8 * n + x, 3] else 0 for x in range(8)]
                for y in range(8)]
        t = Z3_STAR[1] * 16 + Z3_STAR[0] + n
        obj[32 * t:32 * t + 32] = encode_4bpp(tile)
    colors = b"".join(struct.pack("<H", c) for cols in pals for c in [0] + cols + [0] * (15 - len(cols)))
    preview = pic[1:225, :, :3].copy()
    return dict(pk=pk, arrs=[(32, ROWS, bg2, 0, 0), (32, ROWS, bg2, 32, 0)], obj=bytes(obj), frames=frames,
                recs=recs, sprites=sprites, floats=floats, colors=colors, star_attr=Z3_PRIO | (Z3_PALS + star_pal) << 1 | 1,
                info=info, preview=preview)


def _z3_data(rb, z3, regions):
    """ZONE3's tables and frames for asm/world_map.asm (one bank): records (VRAM word, bytes a tile row, sequence,
    its length, frames a step), floats (table, period, phase), sprites (x, y, tile, attr, planet), OBJ colors,
    sequences (frame addresses), float tables, frames."""
    np_ = len(z3["recs"])
    head = 8 * np_ + 4 * np_ + 5 * len(z3["sprites"]) + len(z3["colors"])
    seqs = b""
    ftabs = b""
    fdata = b""
    seq_at, ft_at, frame_at = [], [], []
    for k, r in enumerate(z3["recs"]):
        frame_at.append([])
        for f in z3["frames"][k]:
            frame_at[k].append(len(fdata))
            fdata += f
    for k, r in enumerate(z3["recs"]):
        seq_at.append(len(seqs))
        seqs += b"".join(struct.pack("<H", 0) for _ in r["seq"])        # (filled below: frame addresses)
    for t, ph in z3["floats"]:
        ft_at.append(len(ftabs))
        ftabs += bytes(v & 0xFF for v in t)
    total = head + len(seqs) + len(ftabs) + len(fdata)
    from . import unpack
    at = unpack.wram(total)
    base = at & 0xFFFF
    s_base, f_base, d_base = base + head, base + head + len(seqs), base + head + len(seqs) + len(ftabs)
    blob = b""
    for k, r in enumerate(z3["recs"]):
        blob += struct.pack("<HHHBB", r["vram"], r["row"], s_base + seq_at[k], len(r["seq"]), r["time"])
    for k, (t, ph) in enumerate(z3["floats"]):
        blob += struct.pack("<HBB", f_base + ft_at[k], len(t), ph)
    for x, y, t, a, k in z3["sprites"]:
        blob += bytes([x, y, t, a, k])
    blob += z3["colors"]
    for k, r in enumerate(z3["recs"]):
        blob += b"".join(struct.pack("<H", d_base + frame_at[k][f]) for f in r["seq"])
    blob += ftabs + fdata
    assert len(blob) == total
    packed = unpack.store(rb, regions, blob, at, "world map ZONE3: the planets' records, sprites, colors, sequences, floats, "
                                                 "frames (asm/world_map.asm)")
    defs = {**unpack.defs("Z3P", packed), "Z3BANK": f"${at >> 16:02X}", "Z3REC": f"${base:04X}", "Z3FLT": f"${base + 8 * np_:04X}",
            "Z3SPR": f"${base + 12 * np_:04X}", "Z3COL": f"${base + 12 * np_ + 5 * len(z3['sprites']):04X}",
            "Z3NP": str(np_), "Z3NSPR": str(len(z3["sprites"])), "Z3SLOT": str(Z3_SLOT),
            "Z3STARTILE": f"${(Z3_STAR[1] * 16 + Z3_STAR[0]) & 0xFF:02X}", "Z3STARATTR": f"${z3['star_attr']:02X}",
            "Z3PAL": str(128 + 16 * Z3_PALS)}
    return at, defs


def apply(rb, asset_dir, out_dir, regions, map_music):
    from .title import arrangement, call, skip
    os.makedirs(out_dir, exist_ok=True)
    from . import world3
    z1, z2, z3 = build_zone1(asset_dir), build_zone2(asset_dir), build_zone3(asset_dir)
    Image.fromarray(np.concatenate([z1["preview"], z2["preview"], z3["preview"]], 1)).save(
        os.path.join(out_dir, "world_map_preview.png"))
    zones = [z1, z2, z3]

    arcs, pals, arrs, zarcs = [], [], [], []
    for n, z in enumerate(zones, 1):
        pk = z["pk"]
        ids = []
        rest = pk.tiles
        for first, cnt in TILE_RANGES:
            if not rest:
                break
            part, rest = rest[:cnt], rest[cnt:]
            at = rb.alloc(regions, lz.compress(b"".join(part)), f"world map ZONE{n}: BG tiles ${first:03X}-${first + len(part) - 1:03X} "
                                                                f"(LZ)")
            arcs.append(struct.pack("<HH", 16 * first, 32 * len(part)) + at.to_bytes(3, "little") + bytes([0x02]))
            ids.append(len(arcs))
        if n == 3:                                    # ZONE3's planets: OBJ tiles $100-$17F (frame 0 of each)
            at = rb.alloc(regions, lz.compress(z["obj"]), "world map ZONE3: OBJ tiles $100-$17F (the planets, the passing star; LZ)")
            arcs.append(struct.pack("<HH", 0x6000 + 16 * Z3_TILE, len(z["obj"])) + at.to_bytes(3, "little") + bytes([0x02]))
            ids.append(len(arcs))
        zarcs.append(ids)
        pals.append(struct.pack("<HH", 16 * FIRST_PAL, 16 * len(pk.order))
                    + b"".join(struct.pack("<H", c) for c in pk.colors))
        z["first_arr"] = len(arrs) + 1
        arrs += [arrangement(a[0], a[1], *(a[3:5] if len(a) > 3 else (0, 0)), a[2]) for a in z["arrs"]]
    arc_table = rb.alloc("e3_tables", b"".join(arcs), "set 1 archive table: world map tiles "
                         + ", ".join(f"ZONE{n + 1} {ids}" for n, ids in enumerate(zarcs)))

    # the table in bank $81, each zone's colors wherever bank $81 has room (SB5's freed palettes included)
    b81 = ["bank81", "free_81_z3"]
    at = [rb.alloc(b81, p, f"set 1 palette {i + 1}: world map ZONE{i + 1} BG colors") for i, p in enumerate(pals)]
    pal_table = rb.alloc("bank81", b"".join(struct.pack("<H", a & 0xFFFF) for a in at),
                         "set 1 palette table: 1 / 2 / 3 = world map ZONE1 / ZONE2 / ZONE3 (World 3 Hall) BG palettes")

    blob = bytearray(2 * len(arrs)) + b"".join(arrs)
    arr_table = rb.alloc(regions, bytes(blob), "set 1 arrangement table: 1 sea (BG2), 2 island (BG1), "
                                               "3 stars (BG2), 4 ships (BG1), 5 World 3 Hall (BG2), 6+ its portals (BG1)")
    pos = arr_table + 2 * len(arrs)
    for i, a in enumerate(arrs):
        blob[2 * i:2 * i + 2] = struct.pack("<H", pos & 0xFFFF)
        pos += len(a)
    if (arr_table & 0xFFFF) + len(blob) > 0x10000:
        raise BuildError("world map: arrangements cross a bank")
    o = off(arr_table)
    rb.d[o:o + len(blob)] = blob
    rb.patch(0xC01C96 + 2 * SET, b"\x00\x00", struct.pack("<H", arc_table & 0xFFFF), "archive set 1 -> $E3 table")
    rb.patch(0xC00379 + 2 * SET, b"\x00\x00", struct.pack("<H", pal_table & 0xFFFF), "palette set 1 -> $81 table")
    rb.patch(0xC08000 + 3 * SET, b"\x00\x00\x00", arr_table.to_bytes(3, "little"), "arrangement set 1 -> table")

    frames_at = rb.alloc(regions, b"".join(z1["frames"]), f"world map ZONE1: sea tile, {len(z1['frames'])} frames x 128 bytes")
    lights_at = rb.alloc(regions, z2["lights"], f"world map ZONE2: light colors, {z2['period']} frames x "
                                                f"{z2['nwrites']} CGRAM writes")
    for a, n in ((frames_at, len(b"".join(z1["frames"]))), (lights_at, len(z2["lights"]))):
        if (a & 0xFFFF) + n > 0x10000:
            raise BuildError("world map: animation data crosses a bank")

    common = bytes([0xFF, 0x1A, WMAP_OP]) + COMMON_ORIG + bytes([0x00])
    c_addr = rb.alloc("bulk", common, "world map: zone setup script (FF 1A F5, then SB5's lava, BG3, palette 0)")
    rb.patch(COMMON_AT, COMMON_ORIG, call(c_addr) + skip(13) + bytes(13), "world map: zone setup calls FF 1A F5 first")
    for n in (1, 2):
        at, orig, cycles = ZONES[n]
        script = bytes([0x26, SET] + [b for i in zarcs[n - 1] for b in (0x27, i)] + [0x2A, n,
                        0xFF, 0x8D, 2 * n - 1, SET, 0x02, 0x00, 0x00,
                        0xFF, 0x8D, 2 * n, SET, 0x01, 0x00, 0x00,
                        0x26, 0x03, 0x00])
        s_addr = rb.alloc("bulk", script, f"world map: ZONE{n} script (set 1 archives {zarcs[n - 1]}, palette {n}, arrangements "
                                          f"{2 * n - 1} BG2, {2 * n} BG1)")
        rb.patch(at, orig, call(s_addr) + skip(5) + bytes(5), f"world map: ZONE{n} loads its SB{n} map")
        rb.patch(cycles, CYCLES_ORIG, skip(4) + bytes(4), f"world map: ZONE{n} without the lava palette cycles")

    # ZONE3 = SB6 Unity's World 3 map: SB5's zone 3 lines from its island to the lava cycles ($C7:14FD-$C7:1539: island,
    # L arrow, label, its planets' objects, cycles) -> a call of ours; the marker blink ($C7:153A) and the rest stay
    hall = (bytes([0x26, SET] + [b for i in zarcs[2] for b in (0x27, i)] + [0x2A, 3,
                   0xFF, 0x8D, z3["first_arr"], SET, 0x02, 0x00, 0x00,
                   0xFF, 0x8D, z3["first_arr"] + 1, SET, 0x02, 0x00, 0x00,
                   0xFF, 0x91, 0x00, 0x00, 0x20, 0x20, 0x01])
            + bytes.fromhex("FF 8D 49 04 03 00 00 FF 8D 48 04 03 00 00") + world3.NO_R + bytes([0x26, 0x03, 0x00]))
    h_addr = rb.alloc("bulk", hall, "world map: ZONE3 = SB6 Unity's World 3 map (set 1 archives "
                                    f"{zarcs[2]}, palette 3, arrangements {z3['first_arr']} / {z3['first_arr'] + 1} BG2 (both "
                                    "screens), BG1 cleared; no R arrow)")
    old3 = bytes(rb.d[off(ZONE3_AT):off(ZONE3_AT) + ZONE3_LEN])
    if old3[:4] != bytes.fromhex("27 11 2A 12") or rb.d[off(ZONE3_AT) + ZONE3_LEN] != 0x2C:
        raise BuildError("world map: SB5's ZONE3 script is not where expected")
    rb.patch(ZONE3_AT, old3, call(h_addr) + skip(ZONE3_LEN - 6) + bytes(ZONE3_LEN - 6),
             "world map: ZONE3 = SB6 Unity's World 3 map (features/world_map.py build_zone3)")
    z3data, z3defs = _z3_data(rb, z3, regions)

    zt = bytearray()
    for zone in range(8):
        zt += bytes(ZONE_TABLE.get(zone, (0, 0, 0xC2)))
    from . import world1
    labels_at = rb.alloc([r for r in ("free_cd_st10", "bulk") if r in rb.regions], world1.mundo(rb), "world map: MUNDO (the label in Portuguese and Spanish)")
    region = rb.regions["bulk"]
    defines = {"LABELS": f"${labels_at:06X}", "ORG": f"${region.cursor:06X}", "FRAMES": f"${frames_at:06X}", "NFRAMES": str(len(z1["frames"])),
               "FTIME": str(FRAME_TIME), "WVRAM": f"${(TILE_BASE + WATER_TILE) * 16:04X}",
               "LIGHTS": f"${lights_at:06X}", "NLW": str(z2["nwrites"]), "LPERIOD": str(z2["period"]),
               "MAP_MUSIC": f"${map_music:06X}", "ZT": ",".join(f"${b:02X}" for b in zt), **z3defs,
               "W3SOAM": f"${world3.SYMS['w3s_oam']:06X}"}     # (3-1's crash pieces: asm/w3stage.asm, built before)
    runs, syms = asar.assemble_into(rb.d, ASM, defines)
    start, end = region.cursor, syms["end"]
    out = bytearray(rb.d)
    for o, d in runs:
        if not (off(start) <= o and o + len(d) <= off(end)):
            raise BuildError(f"world_map.asm wrote outside its section at file offset {o:06X}")
        out[o:o + len(d)] = d
    rb.alloc("bulk", bytes(out[off(start):off(end)]), "world map: animations and FF 1A F5 (asm/world_map.asm)")
    from . import sb1_enemies
    o = sb1_enemies.SYMS["clown_ext"]
    rb.patch(o, bytes.fromhex("22 59 14 C0"), bytes([0x22]) + syms["wmap_oam"].to_bytes(3, "little"),
             "main loop OAM hook (clown_oam, on the world map and 3-1 only): ZONE3's planets, 3-1's crash (wmap_oam)")
    return dict(wmap_nmi=syms["wmap_nmi"], wmap_op=syms["wmap_op"],
                zones=[(len(z["pk"].tiles), len(z["pk"].order)) for z in zones], frames=len(z1["frames"]),
                lights=z2["nwrites"])
