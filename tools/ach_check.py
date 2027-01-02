#!/usr/bin/env python3
"""Achievements on the title in Mesen 2 headless (tools/mesen/ach_check.lua, features/achievements.py).

    python tools/ach_check.py          (also run by tools/qa_check.py, suite "ach")

From a blank achievements block in battery RAM (and a mark in SB5's save file 1): TinyBomber is locked in the
picker (dimmed, A refused, no animation); ACHIEVEMENTS opens its own scene (mode $0B, Unity's yellow background) and
B comes back to the title with the cursor on it; the cheat "kode" (up up down down left right left right B A) on
the title menu saves TinyBomber ($30:7F00), plays Unity's LifeUp.wav (the stream driver's aux sample on the SFX
voice) and slides the toast down from above the screen (TOAST_IN frames, 5 s, up in TOAST_OUT); the scene shows
it obtained, the picker takes TinyBomber; OPTIONS: DISCORD's QR code, RESET SAVE's box (CANCEL leaves everything,
RESET SAVE erases SB5's files and the achievements). The battery RAM goes back as it was.

Prints one "ok" / "FAIL" line per check; exit code 1 when one fails. Env: MESEN, SB6_ROM.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sb6.features import achievements as A  # noqa: E402
from sb6.features import title_music as TM  # noqa: E402

MESEN = os.environ.get("MESEN", "D:/sb6-tools/mesen/Mesen.exe")
ROM = os.environ.get("SB6_ROM", os.path.join(ROOT, "build", "Super Bomberman 6.sfc"))
LUA = os.path.join(ROOT, "tools", "mesen", "ach_check.lua")
OUT = os.path.join(ROOT, "build", "qa", "ach_check.txt")
SHOTS = os.path.join(ROOT, "build", "qa", "ach_")
SAVED = bytes([0x53, 0x42, 0x36, 0x41, 0x01, 0x00, (1 + 0x5A) & 0xFF, ~(1 + 0x5A) & 0xFF])


def mesen():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    env = dict(os.environ, SB6_OUT=OUT, SHOTS=SHOTS)
    try:
        subprocess.run([MESEN, "--testrunner", ROM, LUA], env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=600)
    except subprocess.TimeoutExpired:
        pass


def c8(c5):
    return (c5 << 3) | (c5 >> 2)


def color(cg, i):
    c = cg[2 * i] | cg[2 * i + 1] << 8
    return c8(c & 31), c8(c >> 5 & 31), c8(c >> 10 & 31)


def render_obj(oam, vram, cg, first, count):
    """RGBA 256x224 of OAM sprites first..first+count-1 (16x16 = small on the title: OBSEL $63), lowest index on top."""
    img = np.zeros((224, 256, 4), np.uint8)
    for k in reversed(range(first, first + count)):
        x, y, t, a = oam[4 * k:4 * k + 4]
        hi = oam[512 + k // 4] >> 2 * (k % 4) & 3
        if y >= 0xE0 or hi:
            continue
        name = t | (a & 1) << 8
        pal = a >> 1 & 7
        for q, (dx, dy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            n = (name + dx // 8 + 16 * (dy // 8)) & 0x1FF
            o = 2 * (0x6000 + 16 * n)
            d = vram[o:o + 32]
            for yy in range(8):
                for xx in range(8):
                    b = 7 - xx
                    v = (d[2 * yy] >> b & 1) | (d[2 * yy + 1] >> b & 1) << 1 | (d[16 + 2 * yy] >> b & 1) << 2 \
                        | (d[17 + 2 * yy] >> b & 1) << 3
                    px, py = x + dx + xx, y + dy + yy
                    if v and 0 <= px < 256 and 0 <= py < 224:
                        img[py, px] = color(cg, 128 + 16 * pal + v) + (255,)
    return img


def same(shot, want, tol=10):
    """Share of `want`'s opaque pixels the screenshot shows (each channel within tol)."""
    s = np.asarray(Image.open(shot).convert("RGB"), dtype=np.int32)
    m = want[..., 3] > 0
    if not m.any():
        return 0.0, 0
    d = np.abs(s[m] - want[m][:, :3].astype(np.int32)).max(axis=1)
    return float((d <= tol).mean()), int(m.sum())


def main():
    mesen()
    bad = 0

    def check(label, ok, detail=""):
        nonlocal bad
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} ach: {label}" + (f"  ({detail})" if detail else ""))

    if not os.path.exists(OUT):
        check("Mesen ran", False, f"no {OUT}")
        return 1
    lines = open(OUT).read().split("\n")
    marks = {}
    for ln in lines:
        p = ln.split()
        if p and p[0] == "K":
            marks.setdefault(" ".join(p[2:]), int(p[1]))
    errs = [ln for ln in lines if ln.startswith("E ")]
    check("the plan ran to its end", "done" in marks and not errs, "; ".join(errs) or "")
    if "done" not in marks:
        return 1

    def rec(kind, name):
        for ln in lines:
            p = ln.split()
            if len(p) >= 4 and p[0] == kind and p[2] == name:
                return bytes.fromhex(p[3])
        return None

    def menu_rec(name):
        nm = next((ln.split() for ln in lines if ln.startswith("N ") and ln.split()[2] == name), None)
        return nm[3:] if nm else None

    def screenshot(name):
        return SHOTS + name + ".png"

    def vram(name):
        path = SHOTS + name + ".vram"
        return open(path, "rb").read() if os.path.exists(path) else None

    # the title's BG3 text colors (the reset box is drawn in them)
    cg = rec("C", "title")
    want = A.BG3_CGRAM[1:]
    got = tuple(cg[2 * i] | cg[2 * i + 1] << 8 for i in (1, 2, 3)) if cg else None
    check("the title's BG3 colors 1-3 are the reset box's", got == want, f"{got} vs {want}")

    # battery RAM
    ms = [(int(p[1]), bytes.fromhex(p[2])) for p in (ln.split() for ln in lines) if p and p[0] == "M"]
    before = [b for f, b in ms if f < marks.get("konami", 0)]
    after = [b for f, b in ms if marks.get("toast shown", 1 << 30) < f < marks.get("reset box again", 0)]
    erased = [b for f, b in ms if f > marks.get("reset done", 1 << 30) + 1]
    check("battery RAM: no achievements before the code", before and all(b == bytes(8) for b in before))
    check("battery RAM: TinyBomber saved after it", after and all(b == SAVED for b in after),
          after[0].hex() if after else "")
    check("battery RAM: RESET SAVE erased the achievements", erased and all(b[4:6] == bytes(2) for b in erased),
          erased[-1].hex() if erased else "")
    sr = rec("S", "reset")
    check("battery RAM: RESET SAVE erased SB5's save file 1", sr is not None and 0x55 not in sr[0x30:0x70],
          sr[0x30:0x40].hex() if sr else "")

    # toast state rows: frame, tst, tim, toy, pend, flags, menu 1036, 1032, pan, jbusy
    ws = [(int(p[1]), [int(v, 16) if k in (3, 4) else int(v) for k, v in enumerate(p[2:])])
          for p in (ln.split() for ln in lines) if p and p[0] == "W"]
    k0 = marks["konami"]
    menus = {w[5] for f, w in ws if k0 <= f <= marks["toast shown"]}
    check("the code's last A accepts no menu item", menus == {0}, f"menus {sorted(menus)}")
    starts = {}
    for f, w in ws:
        if f >= k0 and w[0] not in starts:
            starts[w[0]] = f
    seq = [starts.get(s) for s in (1, 2, 3, 4)]
    end = next((f for f, w in ws if seq[3] and f > seq[3] and w[0] == 0), None)
    if None in seq or end is None:
        check("toast: loads, slides in, shows, slides out", False, f"{seq} {end}")
    else:
        t_in, t_hold, t_out = seq[2] - seq[1], seq[3] - seq[2], end - seq[3]
        ok = abs(t_in - A.TOAST_IN) <= 1 and abs(t_hold - A.TOAST_HOLD) <= 2 and abs(t_out - A.TOAST_OUT) <= 1
        check("toast: timing (in / shown / out frames)", ok, f"{t_in} / {t_hold} / {t_out}, loading {seq[1] - seq[0]}")
        check("toast: loads within 1 s", seq[1] - seq[0] <= 60, f"{seq[1] - seq[0]} frames")
        ys = [w[2] for f, w in ws if seq[1] <= f < seq[2] and w[0] == 2]
        mono = all(b2 >= a2 for a2, b2 in zip(ys, ys[1:]))
        check("toast: slides down from above the screen", bool(ys) and ys[0] <= A.TOAST_HIDE + 8 and mono
              and len(set(ys)) >= A.TOAST_IN // 2 and max(b2 - a2 for a2, b2 in zip(ys, ys[1:])) <= 8,
              f"Y offsets {ys}")
        oi = rec("Q", "toast_in")
        if oi:
            vis = [k for k in range(A.TOAST_OAM, A.TOAST_OAM + 36) if oi[4 * k + 1] < 0xE0 or oi[4 * k + 1] >= 0xF1]
            low = max((oi[4 * k + 1] + 16) % 256 for k in vis) if vis else 0
            check("toast: its first frame is still (mostly) above the screen", low <= A.TOAST_Y + A.TOAST_H // 3,
                  f"lowest sprite line {low}")

    # LifeUp: the SFX voice plays the aux sample (directory entry 1 + MAX_SRC) from the slide in on
    vs = [(int(p[1]), int(p[2], 16)) for p in (ln.split() for ln in lines) if p and p[0] == "V"]
    life = [f for f, s in vs if s == 1 + TM.MAX_SRC]
    info = TM.lifeup_sample(os.path.join(ROOT, "assets", "sound"), os.path.join(ROOT, "build", "cache"))
    if not life or seq[1] is None:
        check("LifeUp plays with the toast", False, "voice 0 never played it")
    else:
        check("LifeUp plays with the toast", abs(life[0] - seq[1]) <= 3 and len(life) >= info[3] - 6,
              f"from frame {life[0]} (toast in at {seq[1]}), {len(life)} frames of {info[3]}")

    # toast sprites (the build's), their tiles, the screen
    tiles, trecs, tpal, tidx = A.toast_base()
    recs = A.ICON_RECS + trecs
    big, _, bigpal = A.icon_data(A.CATALOG[0])
    prev = A.toast_preview(A.CATALOG[0], tidx, tpal, big, bigpal)
    tiles = {t: d for t, d in tiles.items() if not (A.T_ROW <= t - 0x100 >> 4 < A.T_ROW + A.T_ROWS and t & 15 < A.T_COLS)}
    for y in range(4):                    # (the texts' tiles are drawn by the game: checked on the screen)
        for x in range(4):
            tiles[0x180 + (y >> 1) * 4 + 16 * (y & 1) + x] = A.encode_4bpp(np.ascontiguousarray(big[8 * y:8 * y + 8, 8 * x:8 * x + 8]))
    oam = rec("Q", "toast")
    exp = [(A.TOAST_X + dx, A.TOAST_Y + dy, t, a) for dx, dy, t, a in recs]
    got = [tuple(oam[4 * k:4 * k + 4]) for k in range(A.TOAST_OAM, A.TOAST_OAM + len(exp))] if oam else []
    hi = [oam[512 + k // 4] >> 2 * (k % 4) & 3 for k in range(A.TOAST_OAM, A.TOAST_OAM + 36)] if oam else [1]
    check("toast: its sprites in OAM (16x16 = small)", got == exp and not any(hi),
          f"{sum(g != e for g, e in zip(got, exp))} differ, size bits {set(hi)}")
    vr = vram("toast")
    badt = [t for t, d in tiles.items() if not vr or vr[2 * (0x6000 + 16 * t):2 * (0x6000 + 16 * t) + 32] != d]
    check("toast: its tiles in VRAM", not badt, f"{len(badt)} wrong")
    if oam and vr and cg:
        img = render_obj(oam, vr, rec("C", "toast"), A.TOAST_OAM, 36)
        share, n = same(screenshot("toast"), img)
        check("toast: on the screen as in OAM / VRAM / CGRAM", share >= 0.99, f"{share:.3f} of {n} pixels")
        pv = np.zeros((224, 256, 4), np.uint8)
        pv[A.TOAST_Y:A.TOAST_Y + A.TOAST_H, A.TOAST_X:A.TOAST_X + A.TOAST_W] = np.asarray(prev)
        share, n = same(screenshot("toast"), pv, tol=24)
        check("toast: looks like Unity's (background, icon, texts)", share >= 0.97, f"{share:.3f} of {n} pixels")

    # the scene (mode $0B): the build's pictures (either background picture; the cursor may be on another frame)
    shot = A.scene_data()["shot"]
    shots = {(st, fr): shot(st, 0, fr) for st in (0, 1) for fr in (0, 1)}
    for st, name in enumerate(("locked", "unlocked")):
        if name not in marks:
            check(f"{name} scene opens", False)
            continue
        best = []
        for shot_name in (name, name + "_2"):
            best.append(max(same(screenshot(shot_name), np.asarray(shots[st, fr]), tol=12)[0]
                            for fr in (0, 1)))
        check(f"{name} scene on the screen (Unity's picture, both backgrounds)", min(best) >= 0.97,
              " / ".join(f"{b:.3f}" for b in best))
        u = next((ln.split() for ln in lines if ln.startswith("U ") and ln.split()[2] == name), None)
        uc = next((ln.split() for ln in lines if ln.startswith("U ") and ln.split()[2] == name + "_closed"), None)
        voices = sum(1 for k in range(7) if u and int(u[5][2 * k:2 * k + 2], 16) > 0)
        check(f"{name} scene: its Hudson song plays (no stream, voices sounding), the title's stream after",
              u is not None and u[3] == "00" and not 0x7000 <= int(u[4], 16) < 0x8000 and voices >= 2 and uc is not None
              and uc[3] == "01", f"{u[3:] if u else '-'} / {uc[3:] if uc else '-'}")
        nm = menu_rec(name + "_closed")
        check(f"{name} scene: B -> the title, cursor on GAME MODES", nm is not None and nm[:2] == ["00", "00"], f"{nm}")

    # the picker: TinyBomber locked, then free
    def pk(name):
        g = next((ln.split() for ln in lines if ln.startswith("G ") and ln.split()[2] == name), None)
        return [int(v, 16) for v in g[3:]] if g else None
    lk, lka, uk = pk("pick_locked"), pk("pick_locked_a"), pk("pick_unlocked_a")
    check("picker: TinyBomber locked (no cursor face, it stands still)",
          lk is not None and lk[2] == 2 and lk[1] == 0xFF and lk[4] == 1, f"{lk}")
    check("picker: A on TinyBomber refused", lka is not None and lka[0] == 0 and lka[5] == 4, f"{lka}")
    check("picker: TinyBomber taken once unlocked", "pick_unlocked save files" in marks, f"{uk}")
    if os.path.exists(screenshot("pick_locked")) and os.path.exists(screenshot("pick_unlocked")):
        from sb6.features import picker as PK
        tx, ty = PK.CELL_TX[2 % PK.GRID_COLS], PK.CELL_TY[2 // PK.GRID_COLS]
        lum = []
        for nme in ("pick_locked", "pick_unlocked"):
            im = np.asarray(Image.open(screenshot(nme)).convert("L"), dtype=np.float64)
            lum.append(im[8 * ty:8 * ty + 32, 8 * tx:8 * tx + 32].mean())
        check("picker: TinyBomber's portrait dimmed while locked", lum[0] < 0.75 * lum[1], f"{lum[0]:.0f} vs {lum[1]:.0f}")

    # OPTIONS: DISCORD, RESET SAVE
    check("DISCORD shows its QR code and closes on it", "qr" in marks and menu_rec("qr_closed") == ["03", "00", "02"],
          f"{menu_rec('qr_closed')}")
    for nme, v in (("pt", 1), ("en", 0)):
        check(f"LANGUAGE keeps its choice ({nme})", rec("L", nme) == bytes((v, 255 - v)), (rec("L", nme) or b"").hex())
    a, b = (np.asarray(Image.open(screenshot(n)).convert("L"), dtype=float) if os.path.exists(screenshot(n)) else None for n in ("options", "options_pt"))
    check("LANGUAGE: OPTIONS redrawn in Portuguese", a is not None and b is not None and (abs(a - b) > 60).sum() > 200, "")
    for stt, nme in ((0, "reset0"), (1, "reset1"), (2, "reset2")):
        if not os.path.exists(screenshot(nme)):
            check(f"RESET SAVE box {nme}", False, "no screenshot")
            continue
        idx = np.roll(A.reset_picture(stt), -1, axis=0)
        want = np.zeros((224, 256, 4), np.uint8)
        cols = A.bg3_colors()
        for v in (1, 2, 3):
            want[idx == v] = cols[v] + (255,)
        share, n = same(screenshot(nme), want, tol=12)
        check(f"RESET SAVE box ({('CANCEL', 'RESET SAVE', 'SAVE DATA ERASED')[stt]}) on the screen", share >= 0.99,
              f"{share:.3f} of {n} pixels")
    check("RESET SAVE: the title dimmed under the box", rec("R", "reset0") == bytes.fromhex("00E3000000"),
          (rec("R", "reset0") or b"").hex())
    check("RESET SAVE: CANCEL -> OPTIONS on RESET SAVE, color math back, nothing erased",
          menu_rec("reset_cancel") == ["03", "02", "02"] and rec("R", "reset_cancel") == rec("R", "title"),
          f"{menu_rec('reset_cancel')} {(rec('R', 'reset_cancel') or b'').hex()}")
    check("RESET SAVE: erased -> OPTIONS on RESET SAVE, color math back",
          menu_rec("reset_closed") == ["03", "02", "02"] and rec("R", "reset_closed") == rec("R", "title"),
          f"{menu_rec('reset_closed')} {(rec('R', 'reset_closed') or b'').hex()}")
    check("OPTIONS: B -> the title menu on OPTIONS", (menu_rec("options_closed") or [])[:2] == ["00", "02"],
          f"{menu_rec('options_closed')}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
