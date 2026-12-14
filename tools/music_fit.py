#!/usr/bin/env python3
"""Fits a stage song (tools/midi_song.py TABLE entry) to a reference recording (SB6 Unity's WAV) and checks the
result as the game plays it. Method and lessons: docs/MUSIC_FIT.md (2-6, w26m, was made this way).

    python tools/music_fit.py loop  REF.wav [MIN MAX]           loop length of the reference (s) -> row for the TABLE
    python tools/music_fit.py fit   NAME REF.wav [--row MS]     NNLS L / R gain per track line (relative, 1 = as now)
    python tools/music_fit.py search NAME REF.wav [--row MS]    best sample per instrument group, then the gains
    python tools/music_fit.py preview NAME OUT.wav [--row MS]   quick render of the TABLE (numpy, no driver)
    python tools/music_fit.py rec   STAGE OUT.wav [FRAMES]      record the built ROM's stage music in Mesen (music voices)
    python tools/music_fit.py eval  REF.wav REC.wav...          tempo / spectral distance / envelope correlation vs REF

The quick render plays the TABLE's notes with the BRR samples of assets/sound/sb2_world_map.bin (directory $5800),
the ADSR / release GAIN of its `inst`, linear interpolation, no echo: good for comparing choices, not for the owner's
ears (that is `rec`, after tools/build.py). Driver-agnostic: for another driver (SB3 / SB4 / SB1 images) only
`SampleBank` (where the samples are) and the note list (`notes_of`) change.
"""
import argparse
import copy
import glob
import math
import os
import struct
import subprocess
import sys
import wave

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import midi_song as M  # noqa: E402

RATE = 32000
PERIODS = [0, 2048, 1536, 1280, 1024, 768, 640, 512, 384, 320, 256, 192, 160, 128, 96, 80,
           64, 48, 40, 32, 24, 20, 16, 12, 10, 8, 6, 5, 4, 3, 2, 1]
HOP = 0.05
NB = 40
EDGES = np.geomspace(60, 8000, NB + 1)         # above 8 kHz the interpolations differ too much to compare


# ---------------------------------------------------------------------------------------------------------
# samples and the quick render

class SampleBank:
    """BRR samples of an ARAM image: directory `dirn`, image loaded at `base`"""

    def __init__(self, path=os.path.join(ROOT, "assets", "sound", "sb2_world_map.bin"), base=0x0800, dirn=0x5800):
        img = open(path, "rb").read()
        self.aram = bytearray(0x10000)
        self.aram[base:base + len(img)] = img
        self.dirn, self.cache = dirn, {}

    def pcm(self, s):
        """-> (samples, loop index or None)"""
        if s in self.cache:
            return self.cache[s]
        a = self.aram
        st, lp = struct.unpack_from("<HH", a, self.dirn + 4 * s)
        out, p1, p2, p, loop_i = [], 0, 0, st, None
        while True:
            if p + 9 > 0x10000 or len(out) > 0x40000:
                raise ValueError(f"sample {s:02X}: no end block")
            if p == lp:
                loop_i = len(out)
            h = a[p]
            sh, flt = h >> 4, h >> 2 & 3
            for i in range(16):
                b = a[p + 1 + i // 2]
                n = (b >> 4) if i % 2 == 0 else (b & 15)
                n = n - 16 if n >= 8 else n
                v = (n << sh) >> 1 if sh <= 12 else (-2048 if n < 0 else 0)
                if flt == 1:
                    v += p1 + (-p1 >> 4)
                elif flt == 2:
                    v += 2 * p1 + ((-3 * p1) >> 5) - p2 + (p2 >> 4)
                elif flt == 3:
                    v += 2 * p1 + ((-13 * p1) >> 6) - p2 + ((3 * p2) >> 4)
                v = max(-32768, min(32767, v))
                v = ((v * 2 + 32768) % 65536 - 32768) // 2
                out.append(v)
                p2, p1 = p1, v
            if h & 1:
                break
            p += 9
        self.cache[s] = (np.array(out, float) * 2, loop_i if h & 2 else None)
        return self.cache[s]

    def period(self, s):
        """samples a cycle at pitch $1000 (autocorrelation of the loop; octave errors possible: search tries +-12)"""
        try:
            x, loop = self.pcm(s)
        except ValueError:
            return None
        if loop is None or len(x) - loop < 16:
            return None
        ln = len(x) - loop
        seg = np.tile(x[loop:], 8192 // ln + 1)[:8192]
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
        ac /= ac[0] + 1e-9
        # the loop holds a whole number of cycles: the shortest loop / k still repeating the wave (corr > 0.8)
        return float(min([ln // k for k in range(1, 17) if ln % k == 0 and ln // k >= 8 and ac[ln // k] > 0.8] or [ln]))


BANK = SampleBank()


def env_curve(a1, a2, rel, hold, tail):
    """S-DSP ADSR for `hold` samples, then the release GAIN (exponential decrease) for `tail`, 0..1"""
    e = np.zeros(hold + tail)
    ar = (a1 & 15) * 2 + 1
    att = min(hold, 1 if ar == 31 else int(PERIODS[ar] * 0x7FF / 32))
    if att:
        e[:att] = np.linspace(0, 1, att + 1)[1:]
    dr, sl = PERIODS[(a1 >> 4 & 7) * 2 + 16], ((a2 >> 5) + 1) / 8
    sr = PERIODS[a2 & 31] if a2 & 31 else 0
    t = np.arange(hold - att)
    td = 256 * dr * math.log(1 / sl)
    e[att:hold] = np.where(t < td, np.exp(-t / (256 * dr)), sl * (np.exp(-(t - td) / (256 * sr)) if sr else 1))
    e[hold:] = (e[hold - 1] if hold else 0) * np.exp(-np.arange(tail) / (256 * PERIODS[rel & 31]))
    return e


def notes_of(m):
    """TABLE entry -> [(unit, length, entry, pitch, vol L, vol R, track line, MIDI note)] (convert_table's notes)"""
    path = os.path.join(ROOT, "assets", m["midi"])
    div, tracks, _ = M.read_midi(path)
    lev, progs = M.midi_levels(path), M.midi_programs(path)
    b0, b1, b2 = m["beats"]
    out = []
    for prio, (key, srcn, per, tr, gl, gr) in enumerate(m["tracks"]):
        k, drum, prog = (key + (None,))[:3] if isinstance(key, tuple) else (key, None, None)
        for t, n, d in tracks[k]:
            if not b0 * div <= t < b2 * div or drum is not None and n != drum:
                continue
            if prog is not None and M.program_at(progs[k], t) not in (prog if isinstance(prog, tuple) else (prog,)):
                continue
            u, du = round((t - b0 * div) * 96 / div), max(8, round(d * 96 / div))
            pitch = round(0x1000 * (tr if per is None else 440 * 2 ** ((n + tr - 69) / 12) * per / 32000))
            v = round(lev[k][(t, n)] * 8) / 8 or 1 / 8
            vl, vr = (max(1, min(0x7F, round(g * m["level"] * v))) for g in (gl, gr))
            over = [x for x in out if x[0] < u + du and u < x[0] + x[1]]
            for q in sorted({u, *(x[0] for x in over if u < x[0] < u + du)}):
                if sum(1 for x in over if x[0] <= q < x[0] + x[1]) >= 8:
                    du = q - u if q - u >= 8 else 0
                    break
            if du:
                out.append((u, du, srcn, pitch, vl, vr, prio, n))
    return out


def render(m, notes=None, stems=False, tail_s=0.3, bank=BANK):
    """-> stereo array (n, 2) at 32 kHz, or {track line: array}"""
    notes = notes_of(m) if notes is None else notes
    us = m["row"] / 24 / 1000 * RATE
    end = int((m["beats"][2] - m["beats"][0]) * 96 * us) + RATE
    res = {}
    for u, du, e, pitch, vl, vr, prio, *_ in notes:
        a1, a2, *al = m["inst"][e]
        x, loop = bank.pcm(al[0] if al else e)
        start = int(u * us)
        hold, n = max(1, int(du * us)), min(int(du * us) + int(tail_s * RATE), end - start)
        if n <= 0:
            continue
        idx = np.arange(n) * (pitch / 4096.0)
        if loop is None:
            ok = idx < len(x) - 1
        else:
            idx = np.where(idx >= loop, loop + (idx - loop) % (len(x) - loop), idx)
            ok = np.ones(n, bool)
        i0 = np.minimum(idx.astype(int), len(x) - 1)
        i1 = np.where(i0 + 1 < len(x), i0 + 1, loop if loop is not None else len(x) - 1)
        fr = idx - np.floor(idx)
        y = (x[i0] * (1 - fr) + x[i1] * fr) * ok * env_curve(a1, a2, m["release"], min(hold, n), max(0, n - hold))[:n]
        buf = res.setdefault(prio if stems else 0, np.zeros((end, 2)))
        buf[start:start + n, 0] += y * vl / 128
        buf[start:start + n, 1] += y * vr / 128
    return res if stems else res.get(0, np.zeros((end, 2)))


# ---------------------------------------------------------------------------------------------------------
# audio features

def read_wav(p):
    w = wave.open(p)
    r, n = w.getframerate(), w.getnchannels()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, n).astype(float) / 32768
    return (np.repeat(x, 2, 1) if n == 1 else x), r


def write_wav(path, x, rate=RATE):
    y = np.clip(x / (np.abs(x).max() + 1e-9) * 29000, -32767, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(y.tobytes())


def spec(x, r, hop=HOP, N=4096):
    """power in NB log-spaced bands (60 Hz - 8 kHz), one row a hop"""
    mono = x.mean(1) if x.ndim > 1 else x
    h, fr = int(r * hop), np.fft.rfftfreq(N, 1 / r)
    bi = np.digitize(fr, EDGES) - 1
    nfr = max(0, (len(mono) - N) // h)
    P = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(mono, N)[::h][:nfr] * np.hanning(N), axis=1)) ** 2
    return np.stack([P[:, bi == b].sum(1) for b in range(NB)], 1)


def novelty(x, r):
    return np.diff(np.log(spec(x, r, hop=0.01, N=2048) + 1e-6), axis=0).clip(0)


def loop_length(ref, lo=30, hi=200):
    x, r = read_wav(ref)
    o = np.diff(np.log(spec(x, r, hop=0.005, N=2048) + 1e-9), axis=0).clip(0).sum(1)
    return 0.005 * max(range(int(lo / 0.005), min(int(hi / 0.005), len(o) // 2)),
                       key=lambda l: np.dot(o[:len(o) - l], o[l:]) / (len(o) - l))


# ---------------------------------------------------------------------------------------------------------
# NNLS fit

class Fit:
    """reference features (intro + one loop, both channels, smoothed over 4 hops) and the weighted NNLS"""

    def __init__(self, m, ref):
        from scipy.optimize import nnls
        self.nnls, self.m = nnls, m
        x, r = read_wav(ref)
        t_end = (m["beats"][2] - m["beats"][0]) * 4 * m["row"] / 1000
        self.U = self.feats(x[:int(t_end * r)], r)
        self.nf = min(len(self.U[0]), int(t_end / HOP) - 2)
        self.U = [u[:self.nf] for u in self.U]

    @staticmethod
    def feats(x, r):
        k = np.ones(4) / 4
        return [np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 0, spec(x[:, c], r)) for c in range(2)]

    def stems(self, m, notes=None, lines=None):
        notes = notes_of(m) if notes is None else notes
        st = render(m, notes=[n for n in notes if lines is None or n[6] in lines], stems=True)
        return {k: [f[:self.nf] for f in self.feats(v / 32768, RATE)] for k, v in st.items()}

    def solve(self, SF):
        """-> ({line: [w L, w R]} power gains, residual): relative error (weights 1 / (ref + 0.3 x band mean))"""
        keys, W, res = sorted(SF), {}, 0
        for c in range(2):
            wt = (1 / (self.U[c] + 0.3 * self.U[c].mean(0))).ravel()
            w, r = self.nnls(np.stack([SF[k][c].ravel() * wt for k in keys], 1), self.U[c].ravel() * wt)
            res += r ** 2
            for k, v in zip(keys, w):
                W.setdefault(k, [0, 0])[c] = v
        return W, res

    def fixed_error(self, m):
        """the residual with the TABLE's own gains (one common scale): what the owner will hear"""
        SF, r = self.stems(m), 0
        for c in range(2):
            wt = (1 / (self.U[c] + 0.3 * self.U[c].mean(0))).ravel()
            a, b = sum(SF[k][c] for k in SF).ravel() * wt, self.U[c].ravel() * wt
            r += ((a @ b / (a @ a) * a - b) ** 2).sum()
        return r

    def apply_gains(self, m, lo=0.4, hi=2.5):
        """the fitted gains (amplitude, relative to the median, clamped lo..hi), loudness of the render kept"""
        W, _ = self.solve(self.stems(m))
        amp = {k: (math.sqrt(W[k][0]), math.sqrt(W[k][1])) for k in W}
        ref = float(np.median([a for k in amp for a in amp[k] if a > 0]))
        m2 = copy.deepcopy(m)
        m2["tracks"] = [(k, e, p, t, gl * min(hi, max(lo, amp.get(i, (ref, ref))[0] / ref)),
                         gr * min(hi, max(lo, amp.get(i, (ref, ref))[1] / ref)))
                        for i, (k, e, p, t, gl, gr) in enumerate(m["tracks"])]
        s = math.sqrt((render(m) ** 2).mean() / (render(m2) ** 2).mean())
        m2["tracks"] = [(k, e, p, t, round(gl * s, 4), round(gr * s, 4)) for k, e, p, t, gl, gr in m2["tracks"]]
        return m2

    def search(self, m, samples=None, rounds=2, min_gain=0.01):
        """greedy: per instrument group (track lines with the same (entry, period, transpose)), every sample with a
        period, at -12 / 0 / +12 -> the one with the lowest residual, if it beats the current one by min_gain (1 %:
        smaller wins are noise); -> (TABLE with the choices, log lines). A ranking for the ears, not a verdict."""
        m = copy.deepcopy(m)
        per_of = {s: BANK.period(s) for s in (samples or range(0x20))}
        per_of = {s: p for s, p in per_of.items() if p}
        groups = {}
        for i, (key, e, per, tr, gl, gr) in enumerate(m["tracks"]):
            if per is not None:
                groups.setdefault((e, per, tr), []).append(i)
        notes = notes_of(m)
        SF = self.stems(m, notes)
        best = self.solve(SF)[1]
        log, pick = [f"start residual {best:.0f}"], {}
        for rnd in range(rounds):
            for g, lines in groups.items():
                e0, per0, tr0 = g
                res = []
                for s, per in per_of.items():
                    m["inst"].setdefault(0x100 + s, (m["inst"][e0][0], m["inst"][e0][1], s))
                    for o in (-12, 0, 12):
                        cand, bad = [], False
                        for n in notes:
                            if n[6] in lines:
                                p = round(0x1000 * 440 * 2 ** ((n[7] + tr0 + o - 69) / 12) * per / 32000)
                                bad |= p > 0x3FFF
                                n = (n[0], n[1], 0x100 + s, p, n[4], n[5], n[6], n[7])
                            cand.append(n)
                        if bad:
                            continue
                        sf = dict(SF)
                        sf.update(self.stems(m, cand, set(lines)))
                        res.append((self.solve(sf)[1], s, per, o, cand, sf))
                res.sort(key=lambda x: x[0])
                log.append(f"{rnd} group {e0:02X}/{per0}/{tr0} lines {lines}: " +
                           " ".join("%02X%+d:%.0f" % (s, o, r) for r, s, _, o, *_ in res[:6]))
                if res and res[0][0] < best * (1 - min_gain):
                    best, s, per, o, notes, SF = res[0]
                    pick[g] = (s, per, tr0 + o)
        for (e0, per0, tr0), (s, per, tr) in pick.items():
            m["tracks"] = [(k, s, per, tr, gl, gr) if (e, p, t) == (e0, per0, tr0) else (k, e, p, t, gl, gr)
                           for k, e, p, t, gl, gr in m["tracks"]]
            m["inst"][s] = m["inst"][e0][:2]
        m["inst"] = {k: v for k, v in m["inst"].items() if k < 0x100}
        log.append("picks " + ", ".join(f"{e:02X}/{p}/{t} -> {s:02X} ({pp}, {tt:+d})" for (e, p, t), (s, pp, tt) in pick.items()))
        return m, log


# ---------------------------------------------------------------------------------------------------------
# the game's own playback

def record(stage, out, frames=4900, start=300):
    """Mesen: the stage's 4-player fixture, S-DSP log from `start` (the ARAM dump of frame 1 is from before the song
    upload), key-ons of directory entries >= $20 (voices, SFX) dropped, rendered with echo by tools/spc_render.py.
    stage "map1" - "map3": a world's map (1-1's fixture, pause -> world map, R; its song from `start` frames after)"""
    from qa import engine, suites
    from qa.engine import Scenario
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        if str(stage).startswith("map"):
            p = 430
            m = p + 270
            steps = [[p - 10, "poke", 0x290D, 0xFF], [p, "pad", 0, "start", 3], [p + 40, "pad", 0, "down", 3],
                     [p + 60, "pad", 0, "start", 3], [p + 80, "pad", 0, "down", 3], [p + 100, "pad", 0, "start", 3],
                     *([m + 300 + 200 * k, "pad", 0, "r", 4] for k in range(int(stage[3]) - 1)), [m + 700 + start, "dsplog"]]
            sc = Scenario("rec", m + 700 + start + frames, steps=steps)
            fx = suites.stage_fx(0x0D)
        else:
            sc = Scenario("rec", frames, steps=[[start, "dsplog"]], invincible=True)
            fx = suites.voice_fx(stage)
        logs, _ = engine.run(fx, [sc], tag="musicfit")
        lg = logs["rec"]
        aram = sorted(glob.glob("build/qa/musicfit*aram.bin"), key=os.path.getmtime)[-1]
        dsp = sorted(glob.glob("build/qa/musicfit*dsp.bin"), key=os.path.getmtime)[-1]
        d0 = open(dsp, "rb").read()
        src, lines = [d0[v * 16 + 4] for v in range(8)], []
        for _, c, r, v in lg.dsp:
            if r & 0x0F == 4 and r < 0x80:
                src[r >> 4] = v
            if r == 0x4C:
                v = sum(1 << i for i in range(8) if v >> i & 1 and src[i] < 0x20)
            lines.append(f"W {c} {r:02X} {v:02X}")
        logp = os.path.abspath(out) + ".log"
        open(logp, "w").write(f"START {lg.dsp_start}\n" + "\n".join(lines) + "\n")
        subprocess.run([sys.executable, "tools/spc_render.py", logp, aram, dsp, os.path.abspath(os.path.join(cwd, out)),
                        "--voices", "all", "--from", str(lg.dsp_start), "--echo"], check=True)
    finally:
        os.chdir(cwd)


def evaluate(ref, rec, lead=2.6):
    """tempo vs ref (%), spectral distance (dB, per frame, band shares weighted by the ref's), envelope correlation,
    band balance (8 groups 60 Hz - 8 kHz, dB): rec's music starts `lead` s in (rec() from frame 300)"""
    ux, ur = read_wav(ref)
    x, r = read_wav(rec)
    NU, A, pts = novelty(ux, ur), novelty(x, r), []
    for t in range(5, 66, 5):
        a0 = int((t + lead) * 100)
        if a0 + 400 > len(A):
            break
        lo = max(0, t * 100 - 150)
        best = max(range(lo, lo + 300), key=lambda o: np.sum(A[a0:a0 + 400] * NU[o:o + 400]))
        pts.append((best / 100, a0 / 100))
    pts = np.array(pts)
    k = np.polyfit(pts[:, 0], pts[:, 1], 1)
    good = np.abs(np.polyval(k, pts[:, 0]) - pts[:, 1]) < 0.3
    k = np.polyfit(pts[good, 0], pts[good, 1], 1)
    SA, SU = spec(x, r), spec(ux, ur)
    fu = np.arange(20, min(1300, len(SU)))
    idx = np.round(np.polyval(k, fu * HOP) / HOP).astype(int)
    ok = idx < len(SA)
    a, b = SA[idx[ok]], SU[fu[ok]]
    la, lb = (10 * np.log10(v / v.sum(1, keepdims=True) + 1e-12) for v in (a, b))
    w = b / b.sum(1, keepdims=True)
    dist = float(np.sum(np.abs(la - lb).clip(0, 30) * w) / w.sum())
    cc = float(np.corrcoef(np.log(a.sum(1)), np.log(b.sum(1)))[0, 1])
    ba, bb = a.mean(0), b.mean(0)
    d = 10 * np.log10(ba / ba.sum()) - 10 * np.log10(bb / bb.sum())
    return (1 / k[0] - 1) * 100, dist, cc, [float(d[i:i + 5].mean()) for i in range(0, NB, 5)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("loop", "fit", "search", "preview", "rec", "eval"))
    ap.add_argument("args", nargs="*")
    ap.add_argument("--row", type=float, help="ms a row for the fit (the reference's tempo), not the TABLE's")
    a = ap.parse_args()
    if a.cmd == "loop":
        lo, hi = (float(v) for v in a.args[1:3]) if len(a.args) > 2 else (30, 200)
        print(f"loop {loop_length(a.args[0], lo, hi):.2f} s")
        return
    if a.cmd == "rec":
        record(a.args[0] if a.args[0].startswith("map") else int(a.args[0], 16), a.args[1], *(int(v) for v in a.args[2:4]))
        return
    if a.cmd == "eval":
        for p in a.args[1:]:
            t, dist, cc, bands = evaluate(a.args[0], p)
            print(f"{p}: tempo {t:+.2f} %, spectral distance {dist:.2f} dB, envelope corr {cc:.3f}, bands " +
                  " ".join("%+.1f" % v for v in bands))
        return
    m = copy.deepcopy(M.TABLE[a.args[0]])
    if a.row:
        m["row"] = a.row
    if a.cmd == "preview":
        write_wav(a.args[1], render(m))
        return
    f = Fit(m, a.args[1])
    if a.cmd == "search":
        m, log = f.search(m)
        print("\n".join(log))
    W, r = f.solve(f.stems(m))
    print(f"fixed-gain error {f.fixed_error(m):.0f}, free-gain residual {r:.0f}")
    for i, t in enumerate(m["tracks"]):
        print(i, t[0], "%02X" % t[1], "power w L %.3f R %.3f" % tuple(W.get(i, [0, 0])))
    m2 = f.apply_gains(m)
    print(f"with the fitted gains: fixed-gain error {f.fixed_error(m2):.0f}")
    for t in m2["tracks"]:
        print("   ", t)


if __name__ == "__main__":
    main()
