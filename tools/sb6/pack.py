"""SB6's own compression for data unpacked while a screen loads (asm/unpack.asm): LZ4's block format with a 16-bit offset,
any match of 4 bytes or more in the same bank; ends with a token without a match (offset 0). SB5's format (sb6/lz.py) only copies from
2-64 bytes back; this one is about a third smaller on tiles and several times faster to unpack (MVN)."""

from . import memo

MIN = 4


def compress(data):
    return _compress(bytes(data))


@memo.disk()
def _compress(data):
    n = len(data)
    if not 0 < n <= 0x10000:
        raise ValueError(f"pack: {n} bytes")
    # longest match at each position (hash chains), then an optimal parse from the end
    last, prev, best = {}, [-1] * n, [(0, 0)] * n
    for i in range(n - MIN + 1):
        k = data[i:i + MIN]
        j = last.get(k, -1)
        prev[i] = j
        last[k] = i
        bl, bo, tries = 0, 0, 0
        while j >= 0 and tries < 96:
            m = MIN
            lim = n - i
            if bl < lim and data[j + bl] == data[i + bl]:
                while m < lim and data[j + m] == data[i + m]:
                    m += 1
                if m > bl:
                    bl, bo = m, i - j
            j = prev[j]
            tries += 1
        best[i] = (bl, bo)
    ext = lambda v: 0 if v < 15 else 1 + (v - 15) // 255
    INF = 1 << 30
    # cost[i]: bytes to encode data[i:] starting a new token; lit[i]: ... with literals before it (approximated: 1 a literal)
    cost = [INF] * (n + 1)
    pick = [None] * (n + 1)
    cost[n] = 0
    for i in range(n - 1, -1, -1):
        c, p = cost[i + 1] + 1, (1, 0)
        bl, bo = best[i]
        if bl >= MIN:
            for m in ({bl} | set(range(MIN, min(bl, MIN + 20)))):
                v = cost[i + m] + 3 + ext(m - MIN)
                if v < c:
                    c, p = v, (m, bo)
        cost[i], pick[i] = c, p
    out = bytearray()

    def token(lits, m, o):
        a, b = len(lits), (m - MIN if m else 0)
        out.append(min(a, 15) << 4 | min(b, 15))
        if a >= 15:
            v = a - 15
            while v >= 255:
                out.append(255)
                v -= 255
            out.append(v)
        out.extend(lits)
        out.extend((o & 0xFF, o >> 8))
        if m and b >= 15:
            v = b - 15
            while v >= 255:
                out.append(255)
                v -= 255
            out.append(v)
    i = start = 0
    while i < n:
        m, o = pick[i]
        if o == 0:
            i += 1
            continue
        token(data[start:i], m, o)
        i += m
        start = i
    token(data[start:n], 0, 0)
    if decompress(bytes(out)) != data:
        raise ValueError("pack: the data does not come back")
    return bytes(out)


def decompress(src):
    out, i = bytearray(), 0
    while True:
        t = src[i]
        i += 1
        a, b = t >> 4, t & 15
        if a == 15:
            while True:
                v = src[i]
                i += 1
                a += v
                if v != 255:
                    break
        out += src[i:i + a]
        i += a
        o = src[i] | src[i + 1] << 8
        i += 2
        if not o:
            return bytes(out)
        if b == 15:
            while True:
                v = src[i]
                i += 1
                b += v
                if v != 255:
                    break
        for _ in range(b + MIN):
            out.append(out[-o])
