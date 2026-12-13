"""Title music: the SB6 fan game's title track, streamed as BRR.

SB5's sound driver (Hudson) plays sequenced songs; the SB6 track only exists
as a recording, so the title streams it instead:

  * The recording is resampled to 16 kHz mono and BRR-encoded (9 bytes per
    16 samples, ~9 KB/s) into whole banks from $E5 on, in 162-byte chunks
    (18 BRR blocks = 18 ms) that never cross a bank.
  * When the game asks for the title music (sound API $C0:0CED, group 0 id 2)
    the CPU uploads asm/spc/stream.asm to ARAM $7000 (SB5's title song area)
    plus the first chunks, and the main loop sends 1-2 chunks per frame.
  * Any other non-SFX sound request first restarts Hudson's driver at $0800
    with an empty IPL upload (as $C0:0E31 does after a set load), then runs
    normally, so leaving the title restores the original game audio.
  * The title intro has its own short stream (the pan's sound and the four
    character drops, mixed on the intro's timeline) before the music.

Menu SFX (cursor move, accept, back: sound API group 2, ids 1, 4, 3) are the
SB6 fan game's recordings, in every menu:

  * three BRR samples live in ARAM $B900-$DCFF with directory entries
    $39-$3B, uploaded when the title stream starts or when a song that leaves
    that area alone is loaded (`song_table`: its samples end below $B900 and
    its echo buffer starts at $DD00 or above);
  * with them in place, Hudson's definitions of the three SFX (common set 1,
    ARAM $45B0...) are overwritten with "instrument, one long note"; a song
    that needs the area puts SB5's definitions back (the old beeps);
  * the stream driver plays the same samples from its own scripts.
"""
import hashlib
import os
import struct

import numpy as np

from .. import asar, brr
from ..romlib import off

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM_CPU = os.path.join(ROOT, "asm", "title_music.asm")
ASM_SPC = os.path.join(ROOT, "asm", "spc", "stream.asm")

RATE = 12000              # pitch $0600
PALETTE_SFX = 0x1E        # group-2 id of the picker's color change sound
# The Normal Game's save file music (40 s; its character selection plays it too) streams at 12 kHz like the
# title, in the banks after it.
SAVE_RATE = RATE
SAVE_SET, SAVE_MODE = 0x1C, 3  # sound API group 4 id $1C, sent when mode 3 (Normal menu) starts
# Battle Mode menus (mode 4, the same set request): Unity's Battle Mode Menu.wav instead of SB5's music id $13
# (song 18); SB5's fanfare of a battle's start (id $24 = song 18's command 2) is Unity's Battle Mode Start.wav, a
# recording of that fanfare.
BATTLE_MODE, BATTLE_MUSIC, BATTLE_START = 4, 0x13, 0x24
LAST_AUDIO_BANK = 0xEB    # banks first_bank..$EB are streamed audio (the title, then the menus' music)
# Recordings that repeat a phrase (phrase_pcm): (WAV samples a phrase, phrases, chunks a phrase). A chunk plays
# the BRR of the same place in an earlier part when that, decoded from the real history, stays within the
# tolerance x the chunk's own BRR noise (reuse_chunks).
# The title music (assets/title/title_music.wav, 44.3 s): 6 phrases of 4 bars, 325661 samples each (the file
# is 3 samples longer), at 308 chunks a phrase (+0.1 %, ~2 cents). Phrases 1-4 alike (-6..-11 dB), 5 apart,
# 6 like 5 (-5 dB): at 8 x (the owner's choice after listening, 2026-11-28) 13 % of it is shared, the stream
# 29.7 dB from the unshared one (at 4 x: 7 %, 33.2 dB).
TITLE_PHRASE = (325661, 6, 308)
TITLE_BARS = 4
TITLE_REUSE_TOL = 8.0
# The save file music (assets/sound/save_menu_music.wav, 40.0 s): 6 phrases of 294000 samples (exactly the
# file), A A B B' A A (A's -16..-22 dB apart, the last one -36..-40 dB from an earlier one), at 278 chunks a
# phrase (+0.08 %, ~1.4 cents); shared by half phrases (139 chunks: 278 has no 4 whole bars). At 4 x 61 % of it
# is shared, 263 -> 103 KB (2026-11-28; 8 x: 62 %).
SAVE_PHRASE = (294000, 6, 278)
SAVE_PARTS = 2
SAVE_REUSE_TOL = 4.0
# The Battle menus' music (assets/sound/battle_menu_music.wav, 35.6 s): the same 12 bars twice (784000 samples;
# only the file's first 10 ms differ, so the second time is taken: it loops into itself), at 744 chunks (62 a bar,
# +0.4 %, 8 cents, so that whole bars can be shared). At 8 x (as the title) 38 % of it is shared, 120 -> 75 KB
# (2026-11-29; 4 x: 21 %, 95 KB).
BATTLE_PHRASE = (784000, 1, 744)
BATTLE_SKIP = 784000
BATTLE_BARS = 12
BATTLE_REUSE_TOL = 8.0
CHUNK = 162               # bytes: 18 BRR blocks
CHUNK_SAMPLES = 18 * 16
ARAM_BASE = 0x7000        # driver page; ring right after it
SFX_BASE = 0xB900         # SB6 menu SFX samples (ARAM), up to the echo buffer
SFX_END = 0xDD00          # echo buffer of a song with EDL 4
RING_LIMIT = SFX_BASE     # the ring stays below them (SB5's title song area ends at $CFDF)
MAX_SRC, MAX_SLOTS = 4, 8 # SFX samples / scripts the driver holds
PREFILL = 8               # chunks uploaded with the driver (144 ms)
PEAK = 0.89               # -1 dBFS before BRR
VOL, MVOL = 0x70, 0x60     # MVOL as Hudson uses on the SB5 title; one voice carries the whole mix
# Frames from the end of the driver upload (op FF 1A FB in the title's load
# script) to the first frame of the pan, measured in Mesen (tools note in
# docs/ROM_MAP.md); the prefill's 8 silent chunks are part of that wait.
PAN_LEAD_FRAMES = 14
PAN_REGION = "title_fc"   # one bank for the pan sound's chunks
# Menu SFX: Hudson group-2 id, recording, seconds kept, (octave, note) of the
# one note Hudson plays and the S-DSP pitch it gives with the tuning entry of
# SB5's own SFX sample (read from voice 0 in Mesen); the recording is
# resampled to that pitch, so each sound has its own rate (11.9 / 10 / 7.9 kHz).
MENU_SFX = [
    (1, "menu_move.wav", 0.20, (2, 7)),
    (4, "menu_confirm.wav", 0.70, (2, 4)),
    (3, "menu_back.wav", 0.72, (1, 12)),
    # the character picker's color change (Unity Sounds/Skin/change.wav): only
    # sent by asm/picker.asm while the save music streams, so it has no Hudson
    # definition (id $1E stays SB5's own when Hudson's driver plays)
    (PALETTE_SFX, "menu_palette.wav", 0.13, (2, 4)),
]
STREAM_ONLY = {PALETTE_SFX}
SFX_ALIAS = {2: 3}         # while streaming: SB5's refusal (the Battle menus) plays the back sound, as the picker does
SFX_PITCH = {(2, 7): 0x05E9, (2, 4): 0x04FA, (1, 12): 0x03F3}
# The achievements' unlock sound (Unity's Sounds/LifeUp.wav, features/achievements.py): only while a menu
# streams. Sent on demand as the driver's aux sample (command 30) into ARAM AUX_BASE-AUX_END, the echo buffer
# of Hudson's songs (echo writes are off while streaming; the driver zeroes it on release; a song's samples
# there are lost, so $03CD = $FF after it), played on the SFX voice from slot LIFEUP_SLOT.
LIFEUP_WAV = "lifeup.wav"
AUX_WRAM = 0x7FFDC0       # asm/title_music.asm: aux chunks left, command sent, data offset (word)
LIFEUP_RATE = 9000        # 1.55 s -> 49 chunks: <= 8 KB
AUX_BASE, AUX_END = 0xDD00, 0xFD00
SFX_SRCN = 0x39           # directory entries $39-$3B ($FDE4, tuning $FEE4): no set or song uses them
# directory entry of each menu SFX sample: $39-$3B, then $3E ($3C/$3D are game_sfx.py's)
SFX_DIRS = (0x39, 0x3A, 0x3B, 0x3E)
SFX_INST = 28             # instruments 28-30 ($4540): after the world sets' 4-27
SFX_TICK_MS = 16.0        # Hudson's SFX tick
FRAME_MS = 1000 / 60.0988
SFX_VOL, SFX_PAN = 0x4F, 0x0F
STREAM_SFX_VOL = 0x7F     # the same samples on the stream driver's voice 0
SET_TABLE, SONG_TABLE = 0x85F69B, 0xDAC2E0
SAMPLE_PTRS, SAMPLE_SIZES = 0xDAD042, 0xDAD1BF
N_SONGS = 33
RTL_C0 = 0xC01170         # an RTL in bank $C0 (to call its JSR routines)
HUDSON_LOADER = 0xDF2B3A  # ROM image of ARAM $0FF0 (Hudson's loader); $1041 = RET
BANK_LIMIT = 0x10000 - CHUNK  # the feeder moves to the next bank past this offset


def read_wav(path):
    """(rate, mono float samples in -1..1); PCM or float WAV."""
    import warnings
    from scipy.io import wavfile
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rate, x = wavfile.read(path)
    scale = 1.0 if x.dtype.kind == "f" else float(1 << (8 * x.dtype.itemsize - 1))
    x = x.astype(np.float64) / scale
    if x.ndim > 1:
        x = x.mean(1)
    return rate, x


def resampled(x, rate, to):
    from fractions import Fraction
    from scipy.signal import resample_poly
    fr = Fraction(to / rate).limit_denominator(2000)
    return resample_poly(x, fr.numerator, fr.denominator)


def to_pcm(y):
    y = y * (PEAK * 32767 / max(1e-9, np.abs(y).max()))
    return np.rint(y).astype(np.int64)


def load_pcm(path):
    rate, x = read_wav(path)
    y = resampled(x, rate, RATE)
    return to_pcm(y[:len(y) // CHUNK_SAMPLES * CHUNK_SAMPLES])


def loop_pcm(wav, rate):
    """A looping recording at `rate`, stretched (FFT resampling, which treats
    the signal as periodic: the loop point stays seamless) to a whole number
    of chunks; float samples, not normalized."""
    from scipy.signal import resample
    r, x = read_wav(wav)
    n = max(1, round(len(x) * rate / r / CHUNK_SAMPLES)) * CHUNK_SAMPLES
    return resample(x, n)


def phrase_pcm(wav, rate, phrase, skip=0, slack=0.002):
    """A recording that repeats a phrase: cut to `count` phrases of `period` WAV samples, stretched (FFT
    resampling: the loop point stays seamless) to `chunks` chunks a phrase (its length within `slack`); float
    samples. The first `skip` WAV samples are left out."""
    from scipy.signal import resample
    period, count, chunks = phrase
    r, x = read_wav(wav)
    x = x[skip:]
    if len(x) < period * count or abs(period * count * rate / r / CHUNK_SAMPLES / (count * chunks) - 1) > slack:
        raise RuntimeError(f"{wav}: not {count} phrases of {period} samples ({chunks} chunks each)")
    return resample(x[:period * count], count * chunks * CHUNK_SAMPLES)


def reuse_chunks(pcm, data, bar, tol, cache_dir, name):
    """Stream chunks that sound like the same place `bar`, 2 x bar ... chunks earlier share its BRR.
    pcm / data = the recording and its BRR (brr.encode). Each chunk in order: the earlier ones' stored BRR is
    decoded from the history the S-DSP really has there; the closest is played if its squared error is at
    most tol x the chunk's own BRR error, else the chunk is stored (its own bytes while the history is the
    one it was encoded from, else encoded again from the real history: the stream always decodes as
    planned). -> (stored chunks' bytes, playlist = stored index per chunk)."""
    h = hashlib.sha1(np.asarray(pcm, dtype=np.int64).tobytes() + data)
    h.update(repr((bar, tol, CHUNK_SAMPLES)).encode() + open(brr.__file__, "rb").read())
    cache = os.path.join(cache_dir, f"{name}_reuse_{h.hexdigest()[:16]}.npz")
    if os.path.isfile(cache):
        z = np.load(cache)
        return z["store"].tobytes(), [int(i) for i in z["play"]]
    n = len(data) // CHUNK
    pcm = np.asarray(pcm, dtype=np.int64)
    ref = brr.decode(data)
    own = [float(((ref[j * CHUNK_SAMPLES:(j + 1) * CHUNK_SAMPLES] - pcm[j * CHUNK_SAMPLES:(j + 1) * CHUNK_SAMPLES])
                  ** 2).sum()) for j in range(n)]
    store, play, p1, p2, as_encoded = [], [], 0, 0, True
    for j in range(n):
        want = pcm[j * CHUNK_SAMPLES:(j + 1) * CHUNK_SAMPLES]
        best = None
        for i in range(j - bar, -1, -bar):
            out, q1, q2 = brr.decode_state(store[play[i]], p1, p2)
            e = float(((out - want) ** 2).sum())
            if best is None or e < best[0]:
                best = (e, play[i], q1, q2)
        # (a floor for near-silent chunks: an error of 1/32 LSB of the 16-bit range a sample)
        if best and best[0] <= tol * own[j] + 1e3 * CHUNK_SAMPLES:
            play.append(best[1])
            p1, p2, as_encoded = best[2], best[3], False
            continue
        chunk = data[j * CHUNK:(j + 1) * CHUNK] if as_encoded else brr.encode(want, False, p1, p2)
        _, p1, p2 = brr.decode_state(chunk, p1, p2)
        store.append(chunk)
        play.append(len(store) - 1)
    # (the loop: chunk 0 is stored as encoded, its first block with filter 0, so any history before it is fine)
    os.makedirs(cache_dir, exist_ok=True)
    np.savez(cache, store=np.frombuffer(b"".join(store), dtype=np.uint8), play=np.array(play, dtype=np.int32))
    return b"".join(store), play


def playlist_segments(segs, play):
    """Stored chunks placed in `segs` [(bank, lo, hi)] -> the segments that play them in `play` order."""
    where = [(b, o) for b, lo, hi in segs for o in range(lo, hi, CHUNK)]
    out = []
    for k in play:
        b, o = where[k]
        if out and out[-1][0] == b and out[-1][2] == o:
            out[-1][2] = o + CHUNK
        else:
            out.append([b, o, o + CHUNK])
    return [tuple(s) for s in out]


def rms(pcm):
    return float(np.sqrt(np.mean(np.asarray(pcm, dtype=np.float64) ** 2)))


def encoded_pcm(pcm, cache_dir, name):
    h = hashlib.sha1(pcm.tobytes())
    h.update(open(brr.__file__, "rb").read())
    cache = os.path.join(cache_dir, f"{name}_{h.hexdigest()[:16]}.brr")
    if os.path.isfile(cache):
        with open(cache, "rb") as fh:
            return fh.read()
    data = brr.encode(pcm)
    os.makedirs(cache_dir, exist_ok=True)
    with open(cache, "wb") as fh:
        fh.write(data)
    return data


def intro_stream(pan_wav, drop_wav, drop_frames, cache_dir):
    """The title intro's sounds as one chunk run: PAN_LEAD_FRAMES of silence
    (the stream starts while the screen is still black), the pan's sound with
    the character drops mixed in at their frames (counted from the first frame
    of the pan), and one silent chunk that the feeder repeats until the music
    replaces the stream."""
    rate, x = read_wav(pan_wav)
    mix = resampled(x, rate, RATE)
    if drop_frames:
        rate, x = read_wav(drop_wav)
        d = resampled(x, rate, RATE)
        last = round(max(drop_frames) * RATE / 60.0988) + len(d)
        mix = np.concatenate([mix, np.zeros(max(0, last - len(mix)))])
        for f in drop_frames:
            o = round(f * RATE / 60.0988)
            mix[o:o + len(d)] += d
    fade = RATE // 50
    mix[-fade:] *= np.linspace(1, 0, fade)
    pcm = to_pcm(mix)
    lead = max(0, round(PAN_LEAD_FRAMES * RATE / 60.0988) - PREFILL * CHUNK_SAMPLES)
    total = (lead + len(pcm) + CHUNK_SAMPLES - 1) // CHUNK_SAMPLES * CHUNK_SAMPLES + CHUNK_SAMPLES
    out = np.zeros(total, dtype=np.int64)
    out[lead:lead + len(pcm)] = pcm
    return encoded_pcm(out, cache_dir, "title_intro")


def fanfare_pcm(wav, rate):
    """A one-shot recording: its silent end dropped, the last 20 ms faded, padded to whole chunks; float samples."""
    r, x = read_wav(wav)
    loud = np.flatnonzero(np.abs(x) > 0.003 * np.abs(x).max())
    y = resampled(x[:loud[-1] + 1], r, rate)
    fade = rate // 50
    y[-fade:] *= np.linspace(1, 0, fade)
    return np.concatenate([y, np.zeros(-len(y) % CHUNK_SAMPLES)])


def menu_samples(sound_dir, cache_dir):
    """[(id, BRR bytes ending in an END block, pitch, octave, note, ticks)]."""
    out = []
    for sid, name, seconds, key in MENU_SFX:
        pitch = SFX_PITCH[key]
        rate, x = read_wav(os.path.join(sound_dir, name))
        loud = np.flatnonzero(np.abs(x) > 0.003 * np.abs(x).max())
        x = x[loud[0]:loud[0] + round(seconds * rate)]
        to = pitch * 32000 / 4096
        y = resampled(x, rate, to)
        fade = min(len(y), round(to * 0.06))
        y[-fade:] *= np.linspace(1, 0, fade) ** 2
        y = np.concatenate([y, np.zeros(-len(y) % 16)])
        data = bytearray(encoded_pcm(to_pcm(y), cache_dir, f"sfx_{sid}"))
        data[-9] |= 1                       # END without loop: the voice stops by itself
        ticks = int(np.ceil(len(y) / to * 1000 / SFX_TICK_MS)) + 2
        if ticks > 255:
            raise ValueError(f"{name}: too long for one SFX note")
        out.append((sid, bytes(data), pitch, key[0], key[1], ticks))
    return out


def _blocks(rom, addr):
    """Hudson upload list at a ROM address: [(ARAM address, data)]."""
    out = []
    while True:
        ln, dest = struct.unpack_from("<HH", rom, off(addr))
        if ln == 0:
            return out
        out.append((dest, bytes(rom[off(addr) + 4:off(addr) + 4 + ln])))
        addr += 4 + ln


def _list(blocks, tail=b""):
    return b"".join(struct.pack("<HH", len(d), a) + d for a, d in blocks) + b"\x00\x00" + tail


def song_table(rom):
    """One byte per song: 1 = the SB6 menu SFX samples survive while it plays
    (its samples end below SFX_BASE and its header sets an echo delay <= 4,
    so the echo buffer starts at $DD00 or above); 2 = its own samples cover
    the SFX tables ($4400-$46FF: the boot jingle, loaded before any set), so
    SB5's definitions must not be written back over them."""
    safe = bytearray(N_SONGS + 1)
    for song in range(N_SONGS):
        rec = 0xDA0000 | struct.unpack_from("<H", rom, off(SONG_TABLE + 2 * song))[0]
        end, a = struct.unpack_from("<H", rom, off(rec + 2))[0], rec + 4
        start = end
        while rom[off(a)] != 0xFF:
            end += struct.unpack_from("<H", rom, off(SAMPLE_SIZES + 2 * rom[off(a)]))[0]
            a += 1
        if start < 0x4700 and end > 0x4400:
            safe[song] = 2
            continue
        t = off(SET_TABLE + 3 * (0x27 + song))
        p = int.from_bytes(rom[t:t + 3], "little")
        if p >> 16 < 0xC0:
            continue
        seqs = [b for b in _blocks(rom, p) if b[0] == 0x3000]
        if not seqs:
            continue
        base, data = seqs[0]
        # header ops (driver $1398): 00 end, 01 mask + track pointers, 02 n, 03 n + 4n, 04 n + 4n,
        # 05/06/09 n + 2n, 07 echo (0 + volumes, EDL, feedback, FIR, flags; else defaults: EDL 1), 08 n
        i, edl = struct.unpack_from("<H", data, 2)[0] - base, None
        try:
            while data[i]:
                op, n = data[i], data[i + 1]
                if op == 1:
                    i += 2 + 2 * bin(n).count("1")
                elif op in (2, 8):
                    i += 2
                elif op in (3, 4):
                    i += 2 + 4 * n
                elif op in (5, 6, 9):
                    i += 2 + 2 * n
                elif op == 7:
                    edl = data[i + 4] & 15 if n == 0 else 1
                    i += 8 if n == 0 else 2
                else:
                    raise IndexError
        except IndexError:
            continue
        if edl is not None and edl <= 4 and end <= SFX_BASE:
            safe[song] = 1
    return bytes(safe)


def menu_sfx_lists(rom, samples):
    """Hudson upload lists: the samples with their directory and tuning
    entries, the SB6 definitions of the three SFX, SB5's own definitions."""
    set1 = _blocks(rom, int.from_bytes(rom[off(SET_TABLE + 3):off(SET_TABLE + 6)], "little"))
    by_addr = {a: d for a, d in set1}
    table, inst, _ = struct.unpack("<HHH", by_addr[0x4400])
    ptrs = [p for p, in struct.iter_unpack("<H", by_addr[table]) if p]
    seq_base, seq = next((a, d) for a, d in set1 if a <= ptrs[0] < a + len(d))
    if inst + 4 * (SFX_INST + len(samples)) > 0x4550 or by_addr[0xFE80][:4] != bytes.fromhex("04 0C 00 CE"):
        raise RuntimeError("Hudson's common SFX set is not laid out as expected")
    tuning = by_addr[0xFE80][:4]
    blob, dirs, new, orig, instruments = bytearray(), [], [], [], bytearray()
    for k, (sid, data, pitch, octave, note, ticks) in enumerate(samples):
        start = SFX_BASE + len(blob)
        blob += data
        dirs.append((0xFD00 + 4 * SFX_DIRS[k], struct.pack("<HH", start, start)))
        dirs.append((0xFE00 + 4 * SFX_DIRS[k], tuning))
        if sid in STREAM_ONLY:
            continue
        instruments += bytes([SFX_DIRS[k], 0xFF, 0xE0, 0xA0])
        p = ptrs[sid - 1]
        room = min([q for q in ptrs if q > p] + [seq_base + len(seq)]) - p
        d = bytes([0x01, (p + 3) & 0xFF, (p + 3) >> 8,       # one track on SFX channel 0
                   0xD1, 0x00,                               # explicit note lengths
                   0xDD, SFX_INST + k, 0xD2, octave, 0xD8, SFX_PAN, 0xD6, SFX_VOL,
                   note << 4, ticks, 0xD0])
        if len(d) > room:
            raise RuntimeError("SFX definition does not fit over SB5's")
        new.append((p, d))
        orig.append((p, seq[p - seq_base:p - seq_base + len(d)]))
    if SFX_BASE + len(blob) > SFX_END:
        raise RuntimeError(f"menu SFX samples: {len(blob)} bytes, {SFX_END - SFX_BASE} fit")
    l_samples = _list([(SFX_BASE, bytes(blob))] + dirs)
    l_new = _list([(inst + 4 * SFX_INST, bytes(instruments))] + new)
    return l_samples, l_new, _list(orig), len(blob)


def chunk_positions(first_bank, count):
    """(bank, offset) of chunks 0..count (count = the position after the last)."""
    pos, bank, o = [], first_bank, 0
    for _ in range(count + 1):
        pos.append((bank, o))
        o += CHUNK
        if o > BANK_LIMIT:
            bank, o = bank + 1, 0
    return pos


def lifeup_sample(sound_dir, cache_dir):
    """The unlock sound as the driver's aux sample: (BRR padded to whole chunks, chunks, pitch, frames)."""
    rate, x = read_wav(os.path.join(sound_dir, LIFEUP_WAV))
    loud = np.flatnonzero(np.abs(x) > 0.003 * np.abs(x).max())
    y = resampled(x[loud[0]:loud[-1] + 1], rate, LIFEUP_RATE)
    fade = round(LIFEUP_RATE * 0.03)
    y[-fade:] *= np.linspace(1, 0, fade)
    y = np.concatenate([y, np.zeros(-len(y) % 16)])
    data = bytearray(encoded_pcm(to_pcm(y), cache_dir, "lifeup"))
    data[-9] |= 1                           # END without loop
    data += bytes(-len(data) % CHUNK)       # whole chunks (blocks after END are never read)
    if AUX_BASE + len(data) > AUX_END:
        raise ValueError(f"{LIFEUP_WAV}: {len(data)} bytes, {AUX_END - AUX_BASE} fit in the aux area")
    return bytes(data), len(data) // CHUNK, round(LIFEUP_RATE * 4096 / 32000), int(np.ceil(len(y) / LIFEUP_RATE * 60.0988))


def sfx_tables(samples, cache_dir, aux=None):
    """Builds the driver's SFX scripts and the CPU's id -> slot table.

    Script format (asm/spc/stream.asm): pairs (DSP reg, value); $FE n = wait
    n * 4 ms; $FF = end. A script keys voice 0 off, waits, then sets the
    sample (an index in the driver's directory, copied from Hudson's entry),
    ADSR, pitch and volume and keys it on; the sample ends by itself.
    aux = (pitch, frames) of the aux sample (directory entry 1 + MAX_SRC): one
    more script after the menu SFX (slot len(samples) + 1, no id: sent by
    the driver's own code)."""
    if len(samples) > min(MAX_SLOTS, MAX_SRC) or len(samples) + (aux is not None) > MAX_SLOTS:
        raise ValueError("too many SFX")
    srcs, scripts = [], []

    def script(src, pitch):
        return bytes([0x5C, 0x01, 0xFE, 0x02,
                      0x04, src, 0x05, 0xFF, 0x06, 0xE0, 0x02, pitch & 0xFF, 0x03, pitch >> 8,
                      0x00, STREAM_SFX_VOL, 0x01, STREAM_SFX_VOL, 0x5C, 0x00, 0x4C, 0x01,
                      0xFE, 0x02, 0xFF])
    for k, (sid, _, pitch, _, _, _) in enumerate(samples):
        srcs.append(SFX_DIRS[k])
        scripts.append(script(k + 1, pitch))
    if aux is not None:
        scripts.append(script(1 + MAX_SRC, aux[0]))
    ids = [smp[0] for smp in samples]
    head = bytes([len(srcs)]) + bytes(srcs).ljust(MAX_SRC, b"\x00")
    offsets, pos = bytearray(), len(head) + 2 * MAX_SLOTS
    for sc in scripts:
        offsets += pos.to_bytes(2, "little")
        pos += len(sc)
    blob = head + bytes(offsets).ljust(2 * MAX_SLOTS, b"\x00") + b"".join(scripts)
    slots = bytearray(32)
    for k, sid in enumerate(ids):
        slots[sid] = k + 1
    for sid, as_id in SFX_ALIAS.items():
        slots[sid] = slots[as_id]
    os.makedirs(cache_dir, exist_ok=True)
    bin_path = os.path.join(cache_dir, "title_sfx_scripts.bin")
    slot_path = os.path.join(cache_dir, "title_sfx_slots.bin")
    with open(bin_path, "wb") as fh:
        fh.write(blob)
    with open(slot_path, "wb") as fh:
        fh.write(bytes(slots))
    # frames each slot plays (release waits for the last SFX sent): its ticks of SFX_TICK_MS
    lens = [0] + [int(np.ceil(smp[5] * SFX_TICK_MS / FRAME_MS)) for smp in samples]
    if aux is not None:
        lens.append(aux[1] + 2)
    return bin_path, slot_path, ids, lens


def _h(v, digits):
    return f"${v:0{digits}X}"


def place_chunks(rb, regions, data, label):
    """Allocates whole chunks of `data` in the regions, in order, never across
    a bank; returns the segments [(bank, first offset, end offset)]."""
    segs, done = [], 0
    for name in regions:
        if done == len(data):
            break
        r = rb.regions[name]
        o = r.cursor & 0xFFFF
        room = (min(r.end, (r.cursor & ~0xFFFF) + 0xFFFF) - r.cursor) // CHUNK
        k = min(room, (len(data) - done) // CHUNK)
        if k <= 0:
            continue
        addr = rb.alloc(name, data[done:done + k * CHUNK], f"{label}: BRR chunks {done // CHUNK}-{done // CHUNK + k - 1}")
        segs.append((addr >> 16, o, o + k * CHUNK))
        done += k * CHUNK
    if done != len(data):
        raise RuntimeError(f"{label}: {len(data) - done} bytes do not fit in {regions}")
    return segs


def segment_table(tracks):
    """tracks = [(segments, loop index)] -> (bytes, offset of each track)."""
    out, starts = bytearray(), []
    for segs, loop in tracks:
        first = len(out)
        starts.append(first)
        for b, lo, hi in segs:
            assert b and 0 <= lo < hi <= 0xFFFF and (hi - lo) % CHUNK == 0
            out += struct.pack("<BHH", b, lo, hi)
        out += struct.pack("<BHH", 0, first + 5 * loop, 0)
    return bytes(out), starts


def apply(rb, wav, sound_dir, cache_dir, game_sfx, first_bank=0xE5, drop_frames=(), save_wav=None,
          save_regions=(), sb1=None, battle_wav=None, start_wav=None):
    """sound_dir holds title_pan.wav, title_drop.wav and the menu SFX;
    drop_frames = frames of the intro (from the pan's first) where a wave of
    characters starts to fall; game_sfx = the symbols of asm/game_sfx.asm
    (in-game SFX, called from the hooks here); save_wav = the save file menu
    music, streamed at SAVE_RATE in save_regions (after the title's own
    banks), as loud (RMS) as the title music; battle_wav / start_wav = the
    Battle Mode menus' music and the fanfare of a battle's start, as loud."""
    # Hudson's loader (uploaded at boot) must hold the RET the driver hooks.
    o = off(HUDSON_LOADER)
    if rb.d[o + 3:o + 9] != bytes.fromhex("8F AA F4 8F BB F5") or rb.d[o + 0x51:o + 0x54] != bytes.fromhex("6F CD 01"):
        raise RuntimeError("Hudson loader not where expected (ARAM $0FF0 image)")
    if rb.d[off(RTL_C0)] != 0x6B:
        raise RuntimeError("no RTL where the bank $C0 calls expect it")
    samples = menu_samples(sound_dir, cache_dir)
    l_samples, l_new, l_orig, sample_bytes = menu_sfx_lists(rb.d, samples)
    safe = song_table(rb.d)
    # the title music: its chunks that repeat an earlier bar shared (reuse_chunks)
    title_pcm = to_pcm(phrase_pcm(wav, RATE, TITLE_PHRASE))
    stream, title_play = reuse_chunks(title_pcm, encoded_pcm(title_pcm, cache_dir, "title_music"),
                                      TITLE_PHRASE[2] // TITLE_BARS, TITLE_REUSE_TOL, cache_dir, "title_music")
    n = len(title_play)
    stored = len(stream) // CHUNK
    pos = chunk_positions(first_bank, stored)

    # Stream data: one region per bank, filled up to the last whole chunk.
    banks = sorted({b for b, _ in pos[:stored]})
    stored_segs = []
    for b in banks:
        rb.add_region(f"audio_{b:02X}", b << 16, (b + 1) << 16,
                      "streamed BRR audio (title music)")
        idx = [i for i in range(stored) if pos[i][0] == b]
        data = stream[idx[0] * CHUNK:(idx[-1] + 1) * CHUNK]
        addr = rb.alloc(f"audio_{b:02X}", data, f"title music BRR chunks {idx[0]}-{idx[-1]} (stored once)")
        assert addr == b << 16 | pos[idx[0]][1]
        stored_segs.append((b, pos[idx[0]][1], pos[idx[-1]][1] + CHUNK))
    title_segs = playlist_segments(stored_segs, title_play)
    # the banks after the title's, up to LAST_AUDIO_BANK: the menus' music
    spare = [b for b in range(banks[-1] + 1, LAST_AUDIO_BANK + 1)]
    for b in spare:
        rb.add_region(f"audio_{b:02X}", b << 16, (b + 1) << 16, "streamed BRR audio (menu music)")

    # Save file menu music: same loudness (RMS) as the title music, through
    # the S-DSP volumes (the samples are normalized to the same peak).
    title_rms = rms(load_pcm(wav))

    def menu_track(samples, name):
        pcm = to_pcm(samples)
        menu_track.pcm = pcm
        gain = title_rms / rms(pcm)
        level = VOL * MVOL * gain
        mvol = min(0x7F, max(MVOL, round(level / VOL)))
        vol = min(0x7F, round(level / mvol))
        return encoded_pcm(pcm, cache_dir, name), vol, mvol, len(pcm) / SAVE_RATE, gain

    save_vol, save_mvol, save_segs, save_seconds, save_gain = VOL, MVOL, [], 0.0, 1.0
    if save_wav:
        save, save_vol, save_mvol, save_seconds, save_gain = menu_track(
            phrase_pcm(save_wav, SAVE_RATE, SAVE_PHRASE), "save_music")
        save_store, save_play = reuse_chunks(menu_track.pcm, save, SAVE_PHRASE[2] // SAVE_PARTS, SAVE_REUSE_TOL,
                                             cache_dir, "save_music")
    battle, battle_vol, battle_mvol, battle_seconds, _ = menu_track(
        phrase_pcm(battle_wav, RATE, BATTLE_PHRASE, BATTLE_SKIP, 0.005), "battle_music")
    battle_store, battle_play = reuse_chunks(menu_track.pcm, battle, BATTLE_PHRASE[2] // BATTLE_BARS,
                                             BATTLE_REUSE_TOL, cache_dir, "battle_music")
    start, start_vol, start_mvol, start_seconds, _ = menu_track(fanfare_pcm(start_wav, RATE), "battle_start")
    # Driver image uploaded to ARAM $7000: driver pages + first chunks. The
    # driver is sized first (asar pass with a large area), then the ring
    # takes every whole chunk up to the end of the title song area.
    lifeup, lifeup_chunks, lifeup_pitch, lifeup_frames = lifeup_sample(sound_dir, cache_dir)
    sfx_bin, sfx_slots, sfx_ids, sfx_lens = sfx_tables(samples, cache_dir, aux=(lifeup_pitch, lifeup_frames))
    lifeup_slot = len(samples) + 1
    def rate_defs(rate, vol, mvol):
        return dict(PITCH=_h(round(rate * 4096 / 32000), 4), TIMER0=round(8000 * CHUNK_SAMPLES / rate),
                    VOL=_h(vol, 2), MVOL=_h(mvol, 2))

    spc_defs = dict(BASE=_h(ARAM_BASE, 4), PREFILL=PREFILL, SFX_BIN=sfx_bin.replace("\\", "/"),
                    AUX=_h(AUX_BASE, 4), AUX_END=_h(AUX_END, 4))
    _, syms = asar.assemble_blob(ASM_SPC, 0x2000, dict(spc_defs, DRIVER_SIZE="$1000", CHUNKS=1,
                                                       **rate_defs(RATE, VOL, MVOL)))
    driver_size = (syms["end"] - ARAM_BASE + 0xFF) & ~0xFF
    ring_chunks = (RING_LIMIT - ARAM_BASE - driver_size) // CHUNK
    spc_defs.update(DRIVER_SIZE=_h(driver_size, 4), CHUNKS=ring_chunks)
    driver, _ = asar.assemble_blob(ASM_SPC, driver_size, dict(spc_defs, **rate_defs(RATE, VOL, MVOL)))
    # The prefill is silence: the stream that follows is the music or the intro's pan sound.
    silent = brr.encode(np.zeros(CHUNK_SAMPLES, dtype=np.int64))
    blob = driver + silent * PREFILL
    pan = intro_stream(os.path.join(sound_dir, "title_pan.wav"), os.path.join(sound_dir, "title_drop.wav"),
                       list(drop_frames), cache_dir)
    if pan[-CHUNK:] != silent:
        raise RuntimeError("the intro sounds must end in a silent chunk")
    pan_addr = rb.alloc(PAN_REGION, pan, "title intro: pan + character drop sounds, BRR chunks (the last one is silence)")
    if pan_addr & 0xFFFF or len(pan) > 0xFFFF:
        raise RuntimeError("the intro sounds must start their bank and fit in it")
    pan_segs = [(pan_addr >> 16, 0, len(pan) - CHUNK), (pan_addr >> 16, len(pan) - CHUNK, len(pan))]
    audio = [f"audio_{b:02X}" for b in [banks[-1]] + spare]
    if save_wav:
        save_stored = place_chunks(rb, audio + list(save_regions), save_store, "save file menu music (stored once)")
        save_segs = playlist_segments(save_stored, save_play)
    battle_stored = place_chunks(rb, audio + list(save_regions), battle_store, "Battle Mode menu music (stored once)")
    battle_segs = playlist_segments(battle_stored, battle_play)
    # the fanfare ends in the pan sound's silent chunk, repeated
    start_segs = place_chunks(rb, audio + list(save_regions), start, "Battle Mode start fanfare") + pan_segs[1:]
    segs_bin, seg_starts = segment_table([(pan_segs, 1), (title_segs, 0), (save_segs or title_segs, 0),
                                          (battle_segs, 0), (start_segs, len(start_segs) - 1)])
    segs_path = os.path.join(cache_dir, "stream_segs.bin")
    with open(segs_path, "wb") as fh:
        fh.write(segs_bin)
    entry = syms["entry"]                  # after the directory (the loader's RET jumps here)
    jmp_entry = (0x1041, bytes([0x5F, entry & 0xFF, entry >> 8]))
    l_stream = _list([(ARAM_BASE, blob), jmp_entry], struct.pack("<H", entry))
    blob_addr = rb.alloc(audio + list(save_regions), l_stream, "title music: upload list = SPC stream driver + prefill (ARAM $7000), "
                         "JMP entry over the loader's RET")
    lifeup_addr = rb.alloc(audio + list(save_regions), lifeup,
                           f"achievements: unlock sound (Unity's LifeUp.wav, {LIFEUP_RATE} Hz BRR, the stream "
                           f"driver's aux sample: {lifeup_chunks} chunks to ARAM ${AUX_BASE:04X})")
    samples_addr = rb.alloc(["music_ff", "bulk"], l_samples, "menu SFX: upload list = 3 BRR samples (ARAM $B900), directory "
                            "and tuning entries $39-$3B")
    new_addr = rb.alloc("bulk", l_new, "menu SFX: upload list = instruments 28-30 and SB6 definitions of SFX 1, 4, 3")
    orig_addr = rb.alloc("bulk", l_orig, "menu SFX: upload list = SB5's definitions of SFX 1, 4, 3")
    safe_addr = rb.alloc("bulk", safe, "menu SFX: songs that leave the samples alone (1 byte each, then 0)")

    # CPU code.
    region = rb.regions["bulk"]
    code_addr = region.cursor
    cpu_defs = dict(CODE=_h(code_addr, 6), CODE_END=_h(region.end, 6),
                    ENTRY=_h(entry, 4), L_STREAM=_h(blob_addr, 6), L_SAMPLES=_h(samples_addr, 6),
                    L_NEW=_h(new_addr, 6), L_ORIG=_h(orig_addr, 6), SFX_SAFE=_h(safe_addr, 6),
                    NSONGS=N_SONGS, SONG_TABLE=_h(SONG_TABLE, 6), RTL_C0=_h(RTL_C0, 6),
                    SEGS=segs_path.replace("\\", "/"),
                    SEG_PRE=_h(seg_starts[0], 4), SEG_TITLE=_h(seg_starts[1], 4), SEG_SAVE=_h(seg_starts[2], 4),
                    SEG_BATTLE=_h(seg_starts[3], 4), SEG_START=_h(seg_starts[4], 4),
                    BATTLE_MODE=_h(BATTLE_MODE, 2), BATTLE_MUSIC=_h(BATTLE_MUSIC, 2),
                    BATTLE_START=_h(BATTLE_START, 2),
                    SAVE_SET=_h(SAVE_SET if save_wav else 0xFF, 2), SAVE_MODE=_h(SAVE_MODE, 2),
                    SFX_SLOTS=sfx_slots.replace("\\", "/"),
                    LIFEUP_DATA=_h(lifeup_addr, 6), LIFEUP_CHUNKS=lifeup_chunks, LIFEUP_SLOT=lifeup_slot,
                    AUXW=_h(AUX_WRAM, 6),
                    SFX_LENS=",".join(str(n) for n in sfx_lens), SFX_MAXLEN=max(sfx_lens),
                    TRACK_VOLS=",".join(_h(v, 2) for v in (VOL, MVOL, VOL, MVOL, save_vol, save_mvol, battle_vol,
                                                             battle_mvol, start_vol, start_mvol)),
                    **((sb1 or {}).get("defs") or {"FD": "0"}),
                    **{f"GS_{k.upper()}": _h(game_sfx[f"gs_{k}"], 6) for k in ("sound", "tick", "set", "song")})
    runs, syms = asar.assemble_into(rb.d, ASM_CPU, cpu_defs)
    lo, hi = off(code_addr), off(syms["end"])
    for o, data in runs:
        if o < lo or o + len(data) > hi:
            raise RuntimeError(f"title_music.asm wrote outside its allocation at file offset {o:06X}")
    code = bytearray(rb.d[lo:hi])
    for o, data in runs:
        code[o - lo:o - lo + len(data)] = data
    if rb.alloc("bulk", bytes(code), "title music: CPU hooks, uploader, feeder") != code_addr:
        raise RuntimeError("code allocation moved")

    def jml(a):
        return bytes([0x5C, a & 0xFF, a >> 8 & 0xFF, a >> 16])

    rb.patch(0xC00CED, bytes.fromhex("85 9F EB C9 10"), jml(syms["sound_hook"]) + b"\xEA",
             "sound API: title music stream hook")
    rb.patch(0xC00B2C, bytes.fromhex("AD BF 03 D0 04"), jml(syms["loop_hook"]) + b"\xEA",
             "main loop: title music feeder")

    def jsl(a):
        return bytes([0x22, a & 0xFF, a >> 8 & 0xFF, a >> 16])

    rb.patch(0xC00E58, bytes.fromhex("20 62 0F 20 35 0F"), jsl(syms["set_hook"]) + b"\xEA\xEA",
             "sample set upload: SB6 menu SFX definitions again after it")
    rb.patch(0xC00E9C, bytes.fromhex("5A DA 0A AA A9 DA"), jml(syms["sb1m_song"]) + bytes([0xEA, 0xEA]),
             "song upload: World 1's 1-1 loads SB1's music instead of SB5's ZONE1 samples (sb1m_song)")
    rb.patch(0xC00F0A, bytes.fromhex("20 35 0F 9C D1 03"), jsl(syms["song_hook"]) + b"\xEA\xEA",
             "song upload: SB6 menu SFX samples and definitions when the song leaves them room")
    seconds = n * CHUNK_SAMPLES / RATE
    return dict(seconds=seconds, bytes=len(stream), banks=banks, code=len(code), driver=len(driver),
                ring=ring_chunks, sfx=sfx_ids, pre_start=syms["pre_start"], pan=len(pan),
                sfx_bytes=sample_bytes, safe=[i for i in range(N_SONGS) if safe[i] == 1],
                save_seconds=save_seconds, save_segs=save_segs, save_gain=save_gain,
                save_vol=(save_vol, save_mvol),
                battle=dict(seconds=battle_seconds, stored=len(battle_store), played=len(battle),
                            chunks=battle_stored, vol=(battle_vol, battle_mvol), start=len(start),
                            start_seconds=start_seconds),
                map_music=syms.get("map_music", 0), lifeup=syms["lifeup"],
                lifeup_info=dict(chunks=lifeup_chunks, bytes=len(lifeup), rate=LIFEUP_RATE, frames=lifeup_frames,
                                 slot=lifeup_slot))


# SB5's title song (music id 2 = set $28, its sequence, + song 1). The title scripts still loaded it with
# FF A0 02 ($C0:1171: set and song upload) before the stream replaced it; free_old() turns those lines into
# a skip (45 01: the operand byte is jumped over), so nothing reads it: the stream start sets $03CD = $FF
# and $03CE keeps naming the set that really is in ARAM. Samples 4, 5, 9, $0A belong to song 1 alone;
# its other samples are shared and stay. The table entries (set $28, song record, sample pointers) stay.
TITLE_SONG_LOADS = (0xC717B8, 0xC6FCFF)   # mode 2 title (also after Options), intro path
# SB5's Battle menu song (music id $13 = set $39 + song 18; id $24 = its command 2, the fanfare): only the mode 4
# menu's loader asked for it (the Sound Test, which could, is freed). Samples 100, 102 belong to song 18 alone.
BATTLE_SONG_LOADS = (0xC6813C,)
OLD_DATA = [
    ("free_d8", 0xD8FB02, 1258, 0x584888D6, "freed SB5 title song sequence (sound set $28 upload list)"),
    ("free_da", 0xDAC512, 116, 0x5AEE4F85, "freed SB5 title song upload list (song 1: directory / tuning)"),
    ("free_db_a", 0xDB43FA, 4005, 0x7D028EB7, "freed SB5 title song samples 4, 5"),
    ("free_db_b", 0xDB66EC, 7605, 0x1642C593, "freed SB5 title song samples 9, $0A"),
    ("free_d9_battle", 0xD9941F, 1405, 0x5FE2AC9D, "freed SB5 Battle menu song sequence (sound set $39 upload list)"),
    ("free_da_battle", 0xDACBCE, 124, 0x837A9F0D, "freed SB5 Battle menu song upload list (song 18)"),
    ("free_de_battle1", 0xDE5DE0, 5256, 0x7C96AD71, "freed SB5 Battle menu song sample 100"),
    ("free_de_battle2", 0xDE7EBF, 2979, 0x98728F73, "freed SB5 Battle menu song sample 102"),
]


def free_old(rb):
    """After apply() (and game_sfx, whose song / set tables read the lists): the title no longer loads
    SB5's title song; its data is filled with $FF and declared as free regions."""
    for a in TITLE_SONG_LOADS:
        rb.patch(a, bytes.fromhex("FF A0 02"), bytes.fromhex("45 01"), "title: no SB5 title song upload (stream)")
    for a in BATTLE_SONG_LOADS:
        rb.patch(a, bytes.fromhex("FF A0 13"), bytes.fromhex("45 01"), "Battle menus: no SB5 song upload (stream)")
    for name, start, size, crc, purpose in OLD_DATA:
        rb.free_old(name, start, size, crc, purpose)
