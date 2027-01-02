#!/usr/bin/env python3
"""Super Bomberman 3 (J)'s songs for SB6: its Hudson driver is nearly SB5's, so a song is played from SB3's own sequence
and samples (features/sb1_music.py NATIVE). Steps and pitfalls: .claude/skills/sb6-sb3-music/SKILL.md.

    python tools/sb3_song.py capture [ID ...]     every music id (default 1-35) played in Mesen -> build/sb3/<id>.*
    python tools/sb3_song.py find FILE.mid|.wav   the captured ids that sound like it, best first
    python tools/sb3_song.py extract ID NAME      the whole song: assets/sound/sb3_NAME.bin + build/sb3/NAME.wav
    python tools/sb3_song.py info NAME            instruments, samples (size, rate played at, what a lower rate cuts), ops

`sb4` as the first argument: Super Bomberman 4 (J)'s songs (ids 0-25, build/sb4, assets/sound/sb4_NAME.bin).
"""
import collections
import glob
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
GAME = "sb4" if sys.argv[1:2] == ["sb4"] else "sb3"
if GAME == "sb4":
    del sys.argv[1]
ROM, REQUEST, IDS = {"sb3": ("Super Bomberman 3*.smc", "0xC007A1", range(1, 36)),          # the game's music request (A = id)
                     "sb4": ("Super Bomberman 4 (Japan).sfc", "0xC00394", range(26))}[GAME]
OUT = os.path.join(ROOT, "build", GAME)
MESEN = os.environ.get("MESEN", "D:/sb6-tools/mesen/Mesen.exe")
IMAGE = (0x0800, 63488)               # what sb1_music reads of the sound RAM
HZ = 2048000


def play(song, name, frames):
    rom = glob.glob(os.path.join(ROOT, ROM))[0]
    env = dict(os.environ, SB3_OUT=os.path.join(OUT, name), SB3_ID=str(song), SB3_FRAMES=str(frames), SB3_REQ=REQUEST)
    subprocess.run([MESEN, "--testrunner", rom, os.path.join(ROOT, "tools", "mesen", "sb3_song.lua")], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)


def path(name, ext):
    return os.path.join(OUT, f"{name}.{ext}")


def notes(name):
    """[(seconds, voice, sample, S-DSP pitch)] of a capture."""
    reg, out, t0 = {}, [], 0
    for line in open(path(name, "txt")):
        x = line.split()
        if x[0] == "START":
            t0 = int(x[1])
        elif x[0] == "W":
            r, v = int(x[2], 16), int(x[3], 16)
            reg[r] = v
            if r == 0x4C:
                out += [((int(x[1]) - t0) / HZ, i, reg.get(16 * i + 4, 0), reg.get(16 * i + 2, 0) | (reg.get(16 * i + 3, 0) & 63) << 8)
                        for i in range(8) if v >> i & 1]
    return out


def wav(name, seconds):
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "spc_render.py"), path(name, "txt"), path(name, "aram"), path(name, "dsp"),
                    path(name, "wav"), "--voices", "all", "--echo", "--seconds", str(seconds)], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)       # (an id that plays nothing renders no WAV: find skips it)


def captured():
    return sorted((os.path.splitext(os.path.basename(f))[0] for f in glob.glob(path("*", "aram"))
                   if os.path.basename(f)[0].isdigit()), key=int)


def find_midi(ref):
    """Longest run of equal pitch steps between a MIDI track's top line and a voice (runs of under 4 different steps in 6 ignored)."""
    import midi_song
    lines = []
    for tr in midi_song.read_midi(ref)[1]:
        top = collections.OrderedDict()
        for s, n, *_ in sorted(tr):
            top[s] = max(top.get(s, 0), n)
        q = list(top.values())
        lines.append([b - a for a, b in zip(q, q[1:])])

    def run(a, b):
        at, best = collections.defaultdict(list), 0
        for j in range(len(b) - 5):
            at[tuple(b[j:j + 6])].append(j)
        for i in range(len(a) - 5):
            k = tuple(a[i:i + 6])
            for j in at.get(k, ()) if len(set(k)) >= 4 else ():
                n = 6
                while i + n < len(a) and j + n < len(b) and a[i + n] == b[j + n]:
                    n += 1
                best = max(best, n)
        return best
    res = []
    for name in captured():
        by = collections.defaultdict(list)
        for _, v, _, p in notes(name):
            if p:
                by[v].append(12 * math.log2(p))
        res.append((max([run([round(b - a) for a, b in zip(q, q[1:])], m) for q in by.values() for m in lines] or [0]), int(name)))
    return res


def find_wav(ref):
    """Mean cosine of the chroma of 8 s of the song against the best place of the recording."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    R, H, N = 16000, 1600, 4096
    f = np.fft.rfftfreq(N, 1 / R)
    ok = (f > 80) & (f < 3000)
    pc = np.round(12 * np.log2(f[ok] / 440)).astype(int) % 12

    def chroma(file):
        x, r = sf.read(file)
        x = x.mean(1) if x.ndim > 1 else x
        x = resample_poly(x, R, r)
        c = np.array([np.bincount(pc, np.sqrt(abs(np.fft.rfft(x[i:i + N] * np.hanning(N)))[ok]), 12) for i in range(0, len(x) - N, H)])
        c -= c.mean(1, keepdims=True)
        return c / (np.linalg.norm(c, axis=1, keepdims=True) + 1e-9)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda n: wav(n, 38), [n for n in captured() if not os.path.exists(path(n, "wav"))]))
    u, res = chroma(ref), []
    for name in captured():
        if not os.path.exists(path(name, "wav")):
            continue
        q, best = chroma(path(name, "wav")), 0
        for a in range(0, len(q) - 80, 60):
            best = max([best] + [float((q[a:a + 80] * u[o:o + 80]).sum(1).mean()) for o in range(0, len(u) - 80)])
        res.append((round(best, 3), int(name)))
    return res


def head_of(aram):
    """The song's header: the first entry of the list the sequence area starts with."""
    at = aram[0x4000] | aram[0x4001] << 8
    return aram[at] | aram[at + 1] << 8


def info(name):
    import numpy as np
    from sb6 import brr
    from sb6.features import sb1_music as M
    image = open(os.path.join(ROOT, "assets", "sound", f"{GAME}_{name}.bin"), "rb").read()
    aram = bytes(IMAGE[0]) + image + bytes(0x10000 - sum(IMAGE))
    head = head_of(aram)
    song = M.sb3_song(image, head, {0: 1.0})               # (an op it does not know stops here)
    smp = M.sb1_samples(image, sorted({i[0] for i in song["inst"]}), 0xFD00, {})
    used = {p[0] for p in song["perc"]}
    for t in [*song["tracks"].values(), *song["subs"]]:
        p = 0
        while p < len(t):
            if t[p] < 0xD0:
                p += 1 if t[p] & 7 else 2
                continue
            if t[p] == 0xD6:
                used.add(t[p + 1])
            p += 1 + M.OPS[t[p]]
    used = {song["inst"][i][0] for i in used if i < len(song["inst"])}
    top = collections.defaultdict(int)
    if os.path.exists(path(name, "txt")):
        for _, _, s, p in notes(name):
            top[s] = max(top[s], p)
    print(f"{name}: head ${head:04X}, sequence {sum(map(len, song['tracks'].values())) + sum(map(len, song['subs']))} bytes, "
          f"{len(song['subs'])} subroutines, tempo {song['tempo']}")
    for s, (data, loop) in smp.items():
        x = np.array(brr.decode(data), dtype=float)
        e = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
        cut = {q: round(10 * math.log10(e[int(q * len(e)):].sum() / (e.sum() + 1e-9) + 1e-9)) for q in (.3, .5, .6, .8)}
        print(f"  ${s:02X} {len(data):6} bytes {'loop ' if data[-9] & 2 else 'once '} highest pitch {top[s] / 4096:.2f} x 32 kHz"
              f"  dB cut at a rate of {cut}{'' if s in used else '  UNUSED (NATIVE unused=)'}")
    print(f"  total {sum(len(d) for d, _ in smp.values())} bytes (a stage with voices and a gate: ~19000 fit)")


def main():
    cmd, args = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    os.makedirs(OUT, exist_ok=True)
    if cmd == "capture":
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda i: play(i, str(i), 2400), [int(a) for a in args] or IDS))
        print("captured:", " ".join(captured()))
    elif cmd == "find":
        res = find_midi(args[0]) if args[0].lower().endswith(".mid") else find_wav(args[0])
        print("  ".join(f"id {i}: {v}" for v, i in sorted(res, reverse=True)[:8]))
    elif cmd == "extract":
        play(int(args[0]), args[1], 6600)
        aram = open(path(args[1], "aram"), "rb").read()
        open(os.path.join(ROOT, "assets", "sound", f"{GAME}_{args[1]}.bin"), "wb").write(aram[IMAGE[0]:sum(IMAGE)])
        wav(args[1], 105)
        info(args[1])
    elif cmd == "info":
        info(args[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
