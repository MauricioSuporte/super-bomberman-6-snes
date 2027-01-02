"""World 1's portal sound (asm/world1.asm portal_task): candidate 2 of build/sb1sfx/compose.py ("Eco de sino"),
Super Bomberman 1's bell (its sample $06, as SB1's SFX $01 / $0E / $02 use it: SB1 pitch $1000, ADSR DD 94, GAIN 9E)
playing a fifth (0 for 3 ticks, +7 for 9 ticks) four times, quieter each time as SB1's echo ($01: S-DSP volume
$7E, $4F, $2C, $18).

Hudson SFX CMD ($62: SB5 points $61-$66 at a dummy; $61 is the crowd's). The bell is already in ARAM in every
stage that has the portal (1-1 to 1-5 play SB1 songs that use sample $06, features/sb1_music.py uploads it), so the
sound costs no sample bytes: its track goes in each of those songs' upload lists (sb1_music.build, `portal`), and
a list per stage (`entries`: SFX pointer, instrument INST, directory entry SRC = that stage's bell, tuning) is sent
by asm/game_sfx.asm after every set or song upload while the stage is one of them (game_sfx's PORTAL table,
filled by sb1_music.apply); on 2-2 ($23) the same SFX is its hatch's sound (HATCH); the priority goes in game_sfx's own patch list (the stage SFX sets rewrite it).
"""
import struct

from ..rombuild import BuildError

from . import sb1_music

CMD = 0x62
INST = 30                   # instrument entry no set writes (only whole-ARAM uploads; resent after each)
SRC = 0x3B                  # directory entry no set writes (same)
CHANNEL = 0x04              # SB1's enemy death's SFX channel (no enemy is left when the portal comes)
PRIO = 0x06
PAN = 0x0F
ADSR = (0xDD, 0x94, 0x9E)   # SB1's bell SFX
BELL = 0x06                 # SB1 sample (assets/sound/sb1_stage_*.bin)
SB1_PITCH = 0x1000          # the bell's pitch in SB1's SFX
NOTE0 = 48                  # Hudson note that plays SB1_PITCH (tuning MULT)
SFX_PITCH24, BASE_MULT = 1011.0, 0x040C   # SFX note 24 with tuning "04 0C 00 CE" (game_sfx.hudson_pitch)
MULT = round(BASE_MULT * SB1_PITCH / (SFX_PITCH24 * 2 ** ((NOTE0 - 24) / 12)))
HATCH_STAGES = (0x1C, 0x23, 0x24, 0x27, 0x25, 0x26) # 2-1, 2-3, 2-4, 2-5, 2-6 (their gates open), 2-2: one sequence and tone in the ROM for their songs
# the World 3 Hall's chip reveal (asm/w3hall.asm): SB6 Unity's Sounds/World3HallChipReveal.wav = two chimes 0.4 s apart
# (each a B5 strike ringing on at B6, the second at 40 %): the hatch's sine (no song sample) with SB1's bell envelope
CHIME_STAGES = (0x33,)
CHIME = [(83, 2, 0x7E), (95, 23, None), (83, 2, 0x32), (95, 23, None)]    # (MIDI note, ticks, S-DSP volume; None: tied)
STAGES = (0x0D, 0x11, 0x18, 0x10, 0x17) + HATCH_STAGES + CHIME_STAGES
# 2-5's fragile floor (SB5's FF FB, features/world2.py FRAGILE5) asks for group 2 $60 = Hudson SFX $68, which is the
# crack only in zone 3's SFX set (3-11's ice: pointer $567B there); zone 2's set, loaded with 2-5, has another sound
# there (pointer $5648, asked for by nothing else in 2-5, nothing else points into its first bytes). With these entries
# (sent with the stage's portal ones) 2-5's ARAM gets zone 3's: its sequence (CRACK_ROM, in the set's data in bank $D8;
# instrument 1, sample $2C and its tuning are the same in both sets) at CRACK_AT, the pointer, zone 3's priority.
CRACK_STAGES, CRACK_CMD, CRACK_AT, CRACK_PRIO = (0x25,), 0x68, 0x5648, 0x06
CRACK_ROM, CRACK_LEN = 0xD8E4A5, 26
CRACK_SEQ = bytes.fromhex("d1 01 dd 0c d2 05 d8 0f d6 3c e3 11 c1 11 62 dc 14 d6 32 e0 02 c5 d6 19 e1 d0")
# 3-2's mine cart rolls (group 2 $59 = Hudson SFX $6B, asm/w3stage.asm cart_tick): SB5's sound is 4 strokes of 4 ticks (64 ms), asked
# again and again; SB6 Unity loops a 0.2 s clip of it without a gap ("Driving minecrat.wav": 3 strokes, high, low and soft, high).
# In 3-2's ARAM those 3 strokes (Hudson note, volume), ROLL_REPS times in one request, over SB5's bytes (the zone's SFX set, asked for
# by nothing else there); cart_tick asks again every ROLL_FRAMES frames (3 loops: in step), so it never stops on the rails
ROLL_STAGES, ROLL_AT, ROLL_ROM = (0x2C, 0x2F), 0x56B0, 0xD8E20A
ROLL_OLD = bytes.fromhex("04b356d101dd15d80fd64fe3d202e00250d502d7f1e1d71ee00280d502d7fbe1d0")
ROLL, ROLL_REPS, ROLL_FRAMES = ((8, 0x4F), (5, 0x40), (8, 0x4A)), 5, 35
# 2-1's gate and 2-2's hatch (asm/world2.asm): SB6 Unity's Sounds/Gate Opening.wav is a sine playing chromatic notes of 16.7 ms (measured:
# zero crossings), louder up to 0.4 s and quieter from 1.2 s on. Here: a 64-sample sine (36 bytes of BRR, looped), one
# key-on, then a tied note every HATCH_STEP ticks (16 ms), the middle trill a loop (E0 n ... E1): MIDI note of each
# step
HATCH = [58, 58, 58, 57, 58, 59, 60, 59, 60, 61, 61, 62, 63, 64, 63, 63, 65, 66, 65, 66, 67, 68, 67, 68, 62, 63, 62,
         63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63,
         62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 62, 63, 61, 62, 60, 61, 59, 60, 58, 59, 57,
         58, 56, 57, 55, 56, 55, 54, 54, 53, 53, 52, 52, 50, 51, 49, 50, 48, 49, 47, 48, 46, 47, 45, 46, 44, 45, 43,
         44, 42]
HATCH_STEP = 1
HATCH_NOTE0 = 36                        # Hudson note that plays HATCH[0] (tuning hatch_mult)
# (semitones, ticks) of one figure, and SB1's S-DSP volume of each repeat
FIGURE = [(0, 3), (7, 9)]
ECHO_VOLS = [0x7E, 0x4F, 0x2C, 0x18]


def hudson_vol(dsp):
    """Hudson volume (centered pan) whose S-DSP level is closest to SB1's, scaled so $7E = the loudest."""
    top = sb1_music.VOL[0x4F]
    want = dsp / 0x7E * top
    return min(range(0x50), key=lambda v: abs(sb1_music.VOL[v] - want))


def _note(n):
    return (n // 12, n % 12) if n % 12 else (n // 12 - 1, 12)


def sequence(addr):
    """Hudson SFX at ARAM addr: [channel mask, track pointer], then the track."""
    t = bytearray([0xD1, 0x00, 0xDD, INST, 0xD8, PAN])
    octave = None
    for dsp in ECHO_VOLS:
        t += bytes([0xD6, hudson_vol(dsp)])
        for semis, ticks in FIGURE:
            o, k = _note(NOTE0 + semis)
            if o != octave:
                t += bytes([0xD2, o])
                octave = o
            t += bytes([k << 4, ticks])
    t.append(0xD0)
    return bytes([CHANNEL, (addr + 3) & 0xFF, (addr + 3) >> 8]) + bytes(t)


def tone():
    """One period of a sine: 64 samples, looped, filter 0 everywhere (nothing depends on what was played before)."""
    import math
    out = bytearray()
    for b in range(4):
        x = [round(7.49 * math.sin(2 * math.pi * (16 * b + i + 0.5) / 64)) for i in range(16)]
        out += bytes([0xB0 | (3 if b == 3 else 0)])          # (scale 2^11 / 2: 7 = $3800)
        out += bytes((x[i] & 15) << 4 | x[i + 1] & 15 for i in range(0, 16, 2))
    return bytes(out)


def hatch_pitch(note):
    return round(0x1000 * 440 * 2 ** ((note - 69) / 12) * 64 / 32000)


def hatch_vol(k):
    """Hudson volume of step k: the recording's (RMS 3300 -> 4600 at 0.4 s, from 1.2 s on down to 1400 at 1.85 s)."""
    t = k * HATCH_STEP * 0.016
    rms = 3300 + 1300 * min(1, t / 0.4) if t < 1.2 else 4600 - 3200 * (t - 1.2) / 0.65
    return hudson_vol(rms / 4600 * 0x58)


def hatch_sequence(addr):
    """Notes of one tick (default length 1: one byte each), all tied (D5): the driver keys off instead of on a one-tick
    note that no tie follows ($2F33)."""
    t = bytearray([0xD1, HATCH_STEP, 0xDD, INST, 0xD8, PAN])
    vol, octave = None, None

    def step(k):
        nonlocal vol, octave
        if k:
            t.append(0xD5)
        if hatch_vol(k) != vol:
            vol = hatch_vol(k)
            t.extend([0xD6, vol])
        o, n = _note(HATCH[k] - HATCH[0] + HATCH_NOTE0)
        if o != octave:
            t.extend([0xD2, o] if octave is None or abs(o - octave) != 1 else [0xD3 if o > octave else 0xD4])
            octave = o
        t.append(n << 4)

    k = 0
    while k < len(HATCH):
        n = 0                                 # the same two steps at the same volume, n times
        while k and HATCH[k + 2 * n:k + 2 * n + 2] == HATCH[k:k + 2] and k + 2 * n + 2 < len(HATCH) and                 hatch_vol(k + 2 * n + 1) == hatch_vol(k):
            n += 1
        if n > 2:
            step(k)                           # (sets the volume and the octave, then the loop only repeats)
            step(k + 1)
            if _note(HATCH[k] - HATCH[0] + HATCH_NOTE0)[0] == octave:
                t += bytes([0xE0, n - 1])
                step(k)
                step(k + 1)
                t.append(0xE1)
                k += 2 * n
            else:
                k += 2
            continue
        step(k)
        k += 1
    t.append(0xD0)
    return bytes([CHANNEL, (addr + 3) & 0xFF, (addr + 3) >> 8]) + bytes(t)


def chime_sequence(addr):
    """CHIME on the hatch's tone and tuning: explicit lengths, a tied note changes the pitch without a key-on."""
    t = bytearray([0xD1, 0x00, 0xDD, INST, 0xD8, PAN])
    octave = None
    for note, ticks, vol in CHIME:
        if vol is None:
            t.append(0xD5)
        else:
            t += bytes([0xD6, hudson_vol(vol)])
        o, n = _note(note - HATCH[0] + HATCH_NOTE0)
        if o != octave:
            t += bytes([0xD2, o])
            octave = o
        t += bytes([n << 4, ticks])
    t.append(0xD0)
    return bytes([CHANNEL, (addr + 3) & 0xFF, (addr + 3) >> 8]) + bytes(t)


def hatch_mult():
    """Tuning with which the key-on's note (octave 2 note 12 = 36) plays HATCH[0] (HATCH_NOTE0)."""
    return round(BASE_MULT * hatch_pitch(HATCH[0]) / (SFX_PITCH24 * 2))


def crack_entries(rb):
    """2-5's fragile floor: zone 3's crack as its SFX $68 (CRACK_*)."""
    from ..romlib import off as _off
    if bytes(rb.d[_off(CRACK_ROM):_off(CRACK_ROM) + CRACK_LEN]) != CRACK_SEQ:
        raise BuildError("portal sound: zone 3's crack SFX is not at CRACK_ROM")
    return [(0x4410 + 2 * (CRACK_CMD - 0x21), struct.pack("<H", CRACK_AT)),
            (CRACK_AT, bytes([0x01]) + struct.pack("<H", CRACK_AT + 3) + CRACK_SEQ),
            (0x4550 + (CRACK_CMD - 0x21), bytes([CRACK_PRIO]))]


def entries(seq_addr, bell_dir, stage=0):
    """Upload list blocks of one stage: bell_dir = the bell's directory entry there (start, loop)."""
    return [(0x4410 + 2 * (CMD - 0x21), struct.pack("<H", seq_addr)),
            (0x44D0 + 4 * INST, bytes([SRC]) + bytes((0xFF, 0xE0, 0x9E) if stage in HATCH_STAGES else ADSR)),
            (0xFD00 + 4 * SRC, bytes(bell_dir)),
            (0xFE00 + 4 * SRC, struct.pack(">H", hatch_mult() if stage in HATCH_STAGES + CHIME_STAGES else MULT)
             + bytes([0x00, 0xCE]))]


def roll_entries(rb):
    """3-2's mine cart: its rolling sound a loop (ROLL_*), in place of SB5's."""
    from ..romlib import off as _off
    if bytes(rb.d[_off(ROLL_ROM):_off(ROLL_ROM) + len(ROLL_OLD)]) != ROLL_OLD:
        raise BuildError("mine cart: SB5's rolling sound is not at ROLL_ROM")
    t = bytearray.fromhex("D1 01 DD 15 D8 0F E3 D2 02") + bytes([0xE0, ROLL_REPS])
    for note, vol in ROLL:
        t += bytes([0xD6, vol, note << 4, 0xD5, 0x02])
    t += bytes([0xE1, 0xD0])
    if len(t) + 3 > len(ROLL_OLD):
        raise BuildError("mine cart: the rolling loop is longer than SB5's sound")
    return [(ROLL_AT, bytes([0x04]) + struct.pack("<H", ROLL_AT + 3) + bytes(t))]


def prio():
    return (0x4550 + (CMD - 0x21), bytes([PRIO]))
