"""The Tank / Mole mounts' sounds as Hudson SFX (asm/game_sfx.asm gs_poyo), SB6 Unity's recordings, on every stage:

  * drill (Y on a Mole): Sounds/SB5 Drill.wav (assets/sound/poyo_drill.wav): LOOPS of its 22 ms strokes, looped;
  * hurt (a Tank / Mole lost by its rider): Sounds/SB2 Boss Damage.mp3 (assets/sound/poyo_hurt.wav), in two pieces
    (the first one's last block loops into the second, as game_sfx's cornered sound);
  * shot (the tanks): the hurt sample SHOT_STEPS semitones lower, no bytes of its own.

They live in ARAM nothing of Hudson's driver or of the stages' songs and sets uses (AREAS, docs/FREE_SPACE.md "ARAM"),
uploaded with game_sfx's R (a set that writes there sends them again). SFX commands $5D, $65, $66: SB5's tables name none
of them; instruments 22-23, directory / tuning entries $22-$23: no stage set or song uses them.
"""
import math
import os
import struct

import numpy as np

from ..rombuild import BuildError
from . import title_music as tm

STAGE = 0x24
SHOT, DRILL, HURT = 0x5D, 0x65, 0x66
CHANNEL = {SHOT: 0x04, DRILL: 0x08, HURT: 0x04}
PRIO = {SHOT: 0x0B, DRILL: 0x11, HURT: 0x1D}
INST = {"drill": 22, "hurt": 23}
SRC = {"drill": 0x22, "hurt": 0x23}
GAIN = {"drill": 0.75, "hurt": 0.85}
NOTE, SHOT_STEPS = 32, 6
BASE_MULT, SFX_PITCH24 = 0x040C, 1011.0
CACHE = os.path.join(tm.ROOT, "build", "cache")
VARS, WAVE, TAIL = 0x0490, 0x5450, 0x5848       # the three areas
AREAS = [(VARS, 0x0678), (WAVE, 0x5600), (TAIL, 0x5900)]
SEQ = 17                                        # bytes of a sequence
STROKE, LOOPS, DRILL_BLOCKS = 0.022, 6, 48      # the drill's loop: 6 strokes
DRILL_FROM, DRILL_S = 0.10, 0.85                # seconds: where the loop is cut, how long it plays
HURT_A, HURT_B = (0x0678 - VARS - 3 * SEQ) // 9, (0x5900 - TAIL) // 9
HURT_S = 0.28


def rate(name):
    return DRILL_BLOCKS * 16 / (STROKE * LOOPS) if name == "drill" else (HURT_A + HURT_B) * 16 / HURT_S


def mult(name):
    return round(BASE_MULT * (rate(name) * 4096 / 32000) / (SFX_PITCH24 * 2 ** ((NOTE - 24) / 12)))


def sample(sound_dir, name):
    r, x = tm.read_wav(os.path.join(sound_dir, f"poyo_{name}.wav"))
    x = x.astype(np.float64)
    loud = np.flatnonzero(np.abs(x) > 0.02 * np.abs(x).max())
    x = x[loud[0]:loud[-1] + 1]
    to = rate(name)
    if name == "drill":                         # one loop, its end faded into what comes before its start
        n, cross = round(r * STROKE * LOOPS), round(r * 0.008)
        a = round(r * DRILL_FROM)
        w = np.linspace(0, 1, cross)
        y = x[a:a + n].copy()
        y[-cross:] = y[-cross:] * np.sqrt(1 - w) + x[a - cross:a] * np.sqrt(w)
        y = tm.resampled(np.tile(y, 3), r, to)[DRILL_BLOCKS * 16:2 * DRILL_BLOCKS * 16]
    else:
        y = tm.resampled(x[:round(r * HURT_S)], r, to)[:(HURT_A + HURT_B) * 16]
        y = np.concatenate([y, np.zeros((HURT_A + HURT_B) * 16 - len(y))])
        fade = round(to * 0.03)
        y[-fade:] *= np.linspace(1, 0, fade)
    y = np.rint(y * (GAIN[name] * 32767 / np.abs(y).max())).astype(np.int64)
    d = bytearray(tm.encoded_pcm(y, CACHE, f"poyo_{name}"))
    d[-9] = (d[-9] & 0xFC) | (3 if name == "drill" else 1)
    if name == "hurt":
        d[9 * HURT_A - 9] |= 3
    return bytes(d)


def sequence(cmd, addr):
    name = "drill" if cmd == DRILL else "hurt"
    down = SHOT_STEPS if cmd == SHOT else 0
    secs = DRILL_S if cmd == DRILL else HURT_S * 2 ** (down / 12)
    n = NOTE - down
    o, k = (n // 12, n % 12) if n % 12 else (n // 12 - 1, 12)
    ticks = int(math.ceil(secs * 1000 / tm.SFX_TICK_MS)) + 1
    return bytes([CHANNEL[cmd], (addr + 3) & 0xFF, (addr + 3) >> 8, 0xD1, 0x00, 0xDD, INST[name], 0xD8, 0x0F, 0xD6, 0x4F,
                  0xE4, 0xD2, o, k << 4, ticks, 0xD0])


def place(sound_dir):
    """(upload blocks, entries of the tables: sent after every set / song upload)."""
    entries, seqs = [], b""
    for i, cmd in enumerate((SHOT, DRILL, HURT)):
        seqs += sequence(cmd, VARS + SEQ * i)
        entries += [(0x4410 + 2 * (cmd - 0x21), struct.pack("<H", VARS + SEQ * i)), (0x4550 + (cmd - 0x21), bytes([PRIO[cmd]]))]
    hurt, drill = sample(sound_dir, "hurt"), sample(sound_dir, "drill")
    a, b = hurt[:9 * HURT_A], hurt[9 * HURT_A:]
    at = {"drill": (WAVE, WAVE), "hurt": (VARS + len(seqs), TAIL)}
    for name in INST:
        entries += [(0x44D0 + 4 * INST[name], bytes([SRC[name], 0xFF, 0xE0, 0x9E])),
                    (0xFD00 + 4 * SRC[name], struct.pack("<HH", *at[name])),
                    (0xFE00 + 4 * SRC[name], struct.pack(">H", mult(name)) + bytes([0x00, 0xCE]))]
    blocks = [(VARS, seqs + a), (WAVE, drill), (TAIL, b)]
    for (lo, d), (l, h) in zip(blocks, AREAS):
        if lo != l or lo + len(d) > h:
            raise BuildError(f"mount sounds: {lo:04X}-{lo + len(d):04X} does not fit")
    return blocks, entries
