#!/usr/bin/env python3
"""Super Bomberman 2 (USA)'s songs for SB6: its driver is an older build of SB5's Hudson driver, so a song is played from
SB2's own sequences and samples (features/sb1_music.py SB2_NATIVE; docs/ROM_MAP.md "Super Bomberman 2's sound driver").

    python tools/sb2_song.py capture [ID ...]     every song (default: all) played in Mesen -> build/sb2/<id>.*
    python tools/sb2_song.py find FILE.mid|.wav   the captured ids that sound like it, best first
    python tools/sb2_song.py extract ID NAME      assets/sound/sb2_NAME_seq.bin (its set's sequences) + build/sb2/NAME.wav
                                                  (112 s of SB2's own sound) + the samples it plays

ID = 10 x sound set (1-14, the 12-byte lists at $C3:A24F: driver + samples, SFX, sequences) + song in it (1-3: the port 0
command). Known: 121 "Boss" (2-6), 131 "Boss Machine" (2-7). The sets are read from the ROM, no need to play the game.
"""
import collections
import glob
import os
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sb3_song as S  # noqa: E402

S.OUT = OUT = os.path.join(ROOT, "build", "sb2")
SETS, SEQ = 0xC3A24F, 0x2E00
_all = S.captured
S.captured = lambda: [n for n in _all() if os.path.exists(S.path(n, "txt"))]        # (a jingle: Mesen stops at the silence, no log)


def rom():
    return open(glob.glob(os.path.join(ROOT, "Super Bomberman 2 (USA)*"))[0], "rb").read()


def image(d, n):
    """-> (sound RAM with sound set n, [(from, to)] of its last list: the sequences)."""
    m, seq = bytearray(0x10000), []
    for k in (0, n):                # (set 0: the driver too)
        for e in range(3):
            p = int.from_bytes(d[(SETS + 12 * k + 3 * e) & 0xFFFFF:][:3], "little") & 0xFFFFF
            seq = []
            while True:
                size, a = struct.unpack_from("<HH", d, p)
                p += 4
                if not size:
                    break
                m[a:a + size] = d[p:p + size]
                seq.append((a, a + size))
                p += size
    return m, seq


def play(ident, name, frames):
    m, _ = image(rom(), ident // 10)
    m[0xF0:0x100] = bytes([0, 0x30]) + bytes(14)
    dsp = bytearray(128)
    dsp[0x6C] = 0x60
    head = bytearray(0x100)
    head[:0x24] = b"SNES-SPC700 Sound File Data v0.30\x1A\x1A\x1B"
    head[0x26], head[0x2B] = 0x08, 0xEF                 # PC $0800, SP $EF
    for ext, data in (("aram", m), ("dsp", dsp), ("spc", bytes(head) + bytes(m) + bytes(dsp) + bytes(128))):
        open(S.path(name, ext), "wb").write(data)
    env = dict(os.environ, SPC_OUT=os.path.join(OUT, name), SPC_FRAMES=str(frames), SPC_CMD=str(ident % 10))
    subprocess.run([S.MESEN, "--testrunner", S.path(name, "spc"), os.path.join(ROOT, "tools", "mesen", "spc_log.lua")], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)


def songs(d):
    for n in range(1, 15):
        m, _ = image(d, n)
        first = struct.unpack_from("<H", m, struct.unpack_from("<H", m, SEQ)[0])[0]       # (the list of songs ends at the first one)
        yield from (10 * n + k for k in range(1, (first - struct.unpack_from("<H", m, SEQ)[0]) // 2 + 1))


def main():
    cmd, args = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    os.makedirs(OUT, exist_ok=True)
    if cmd == "capture":
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda i: play(i, str(i), 2400), [int(a) for a in args] or list(songs(rom()))))
        print("captured:", " ".join(S.captured()))
    elif cmd == "find":
        res = S.find_midi(args[0]) if args[0].lower().endswith(".mid") else S.find_wav(args[0])
        print("  ".join(f"id {i}: {v}" for v, i in sorted(res, reverse=True)[:8]))
    elif cmd == "extract":
        ident, name = int(args[0]), args[1]
        m, ((a, b),) = image(rom(), ident // 10)
        open(os.path.join(ROOT, "assets", "sound", f"sb2_{name}_seq.bin"), "wb").write(m[a:b])
        play(ident, name, 6900)                         # (Mesen stops a .spc at 2 minutes)
        S.wav(name, 112)
        use = collections.Counter(s for _, _, s, _ in S.notes(name))
        print(f"{name}: sequences ${a:04X}-${b:04X}, notes per sample: " + ", ".join(f"${s:02X} {n}" for s, n in sorted(use.items())))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
