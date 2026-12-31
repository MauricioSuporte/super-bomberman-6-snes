"""SB5's own Battle stages (modes $75-$A7; mode $74's record is the arenas': features/arena.py): what only their scripts name - records
and scripts, maps, themes' metatiles / collisions, set 4 archives and palettes - as OLD_DATA rows (features/arena.py), read from the base ROM.
usage: python tools/battle_old_data.py BASE_ROM BUILT_ROM"""
import sys
import zlib

sys.path.insert(0, __file__.replace("\\", "/").rsplit("/", 1)[0])
from sb6 import lz  # noqa: E402

BATTLE = range(0x75, 0xA8)


def main():
    base, new = (open(p, "rb").read()[-0x400000 if False else 0:] for p in sys.argv[1:3])
    base = base[len(base) % 1024:]
    off = lambda a: a & 0x3FFFFF
    b = lambda d, a: d[off(a)]
    w = lambda d, a: b(d, a) | b(d, a + 1) << 8
    l3 = lambda d, a: w(d, a) | b(d, a + 2) << 16

    def oplen(a):
        op = b(base, a)
        if op == 0xFF:
            return 2 + b(base, 0xC209D8 + b(base, a + 1) - 1)
        if op == 0xFE:
            return 2 + b(base, 0xC20AD7 + b(base, a + 1) - 1)
        return 1 if op == 0 else 1 + b(base, 0xC20AF5 + op - 1)

    def walk(d, m):
        """(names, spans) of a mode: its script ops, the bytes of its record and scripts."""
        names, spans = set(), []
        r = l3(d, 0xC60000 + 3 * (m - 1))
        if r < 0xC00000:
            return names, spans
        a = roots = l3(d, r)
        while b(d, a) and a - roots < 256:
            s = start = l3(d, a + 1)
            while b(d, s) and s - start < 600:
                n = oplen(s) if d is base else oplen_new(s)
                names.add((b(d, s), bytes(d[off(s) + 1:off(s) + n])))
                s += n
            spans.append((start, s + 1))
            a += 4
        spans += [(roots, a + 1), (r, r + 3)]
        return names, spans

    def oplen_new(a):
        op = b(new, a)
        if op == 0xFF:
            return 2 + b(new, 0xC209D8 + b(new, a + 1) - 1)
        if op == 0xFE:
            return 2 + b(new, 0xC20AD7 + b(new, a + 1) - 1)
        return 1 if op == 0 else 1 + b(new, 0xC20AF5 + op - 1)

    gone_n, gone_s, kept_n, kept_s = set(), [], set(), []
    for m in range(1, 0xA9):
        if m in BATTLE:
            n, s = walk(base, m)
            gone_n |= n
            gone_s += s
        else:
            for d in (base, new):
                n, s = walk(d, m)
                kept_n |= n
                kept_s += s
    use = lambda names, op, k: {x[k] for o, x in names if o == op and len(x) > k}
    rows = []

    def row(tag, a, n, what):
        rows.append((a, n, tag, what))
    kept_maps = use(kept_n, 0x0A, 0) | use(kept_n, 0x0C, 0)
    maps = (use(gone_n, 0x0A, 0) | use(gone_n, 0x0C, 0)) - kept_maps
    kept_themes, themes = use(kept_n, 0x0A, 1), use(gone_n, 0x0A, 1)
    themes = {t for t in themes - kept_themes}
    print("themes", [hex(t) for t in sorted(themes)], "maps", [hex(m) for m in sorted(maps)])
    ptr = {m: l3(base, l3(base, 0xD0A000 + 3 * (m - 1))) for m in range(1, 0xE0)}
    live = {ptr[m] for m in ptr if m not in maps}
    for m in sorted(maps):
        if ptr[m] in live or l3(new, l3(new, 0xD0A000 + 3 * (m - 1))) != ptr[m]:
            continue
        used = lz.decompress(bytes(base[off(ptr[m]):off(ptr[m]) + 0x800]), 208)[1]
        row(f"map{m:02x}", ptr[m], used, f"Battle map ${m:02X}")
    tab4 = 0xE30000 | w(base, 0xC01C9E)
    for i in sorted(use(gone_n, 0x27, 0) - use(kept_n, 0x27, 0)):
        e = tab4 + 8 * (i - 1)
        src, size = l3(base, e + 4), w(base, e + 2)
        row(f"arc{i:02x}", src, lz.decompress(bytes(base[off(src):off(src) + 0x4000]), size)[1], f"Battle stage tiles (set 4 archive ${i:02X})")
    order = sorted({w(base, 0xD00000 + 2 * t) for t in range(0x2B)}), sorted({w(base, 0xD08000 + 2 * t) for t in range(0x2B)})
    for t in sorted(themes):
        for k, (tab, words) in enumerate(((0xD00000, order[0]), (0xD08000, order[1]))):
            a = w(base, tab + 2 * (t - 1))
            nxt = [v for v in words if v > a]
            if nxt and w(new, tab + 2 * (t - 1)) == a:
                row(f"{'theme' if k == 0 else 'coll'}{t:02x}", 0xD00000 | a, nxt[0] - a, f"theme ${t:02X} {'metatiles' if k == 0 else 'collision'}")
    cover = bytearray(0x10000)
    for s, e in gone_s:
        if s >> 16 == 0xC6:
            cover[s & 0xFFFF:e & 0xFFFF] = b"\1" * (e - s)
    for s, e in kept_s:
        if s >> 16 == 0xC6:
            cover[s & 0xFFFF:e & 0xFFFF] = bytes(e - s)
    i = 0
    while i < 0x10000:
        if cover[i]:
            j = i
            while j < 0x10000 and cover[j]:
                j += 1
            row(f"rec{i:04x}", 0xC60000 | i, j - i, "Battle stage records and scripts")
            i = j
        else:
            i += 1
    rows.sort()
    out = []
    for a, n, tag, what in rows:                        # (neighbours merged)
        if out and out[-1][0] + out[-1][1] == a and out[-1][0] >> 16 == a >> 16:
            p = out[-1]
            out[-1] = (p[0], p[1] + n, p[2], p[3] if what in p[3] else p[3] + ", " + what)
        else:
            out.append((a, n, tag, what))
    total = 0
    for a, n, tag, what in out:
        same = base[off(a):off(a) + n] == new[off(a):off(a) + n]
        total += n
        print(f'    ("free_bt_{tag}", 0x{a:06X}, {n}, 0x{zlib.crc32(base[off(a):off(a) + n]):08X}, "freed SB5 {what}"),' + ("" if same else "   # CHANGED"))
    print(total)


if __name__ == "__main__":
    main()
