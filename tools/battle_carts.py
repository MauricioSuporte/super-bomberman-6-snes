"""Unity's mine carts (BattleMode9MinecartController + BattleArenaLayout) as data for tools/battle_gimmick_check.py: what each ride
and each push of the button must do, from the drawings of stages 9 and 12."""
STEP = {">": (1, 0), "v": (0, 1), "<": (-1, 0), "^": (0, -1)}


def cell(p):
    return (p[1] + 1) * 16 + p[0] + 1


def path9(rows, diverted):
    """CopyMinecartPath: cells from the station to a stop (or the station again)."""
    y = next(i for i, r in enumerate(rows) if "S" in r)
    at = (rows[y].index("S"), y)
    out = [at]
    for i in range(143):
        ch = rows[at[1]][at[0]]
        ch = {"L": "<", "R": ">", "U": "^"}.get(ch, ch) if not (diverted and ch in "LRU") else "v"
        dx, dy = STEP[">" if i == 0 else ch]
        at = (at[0] + dx, at[1] + dy)
        out.append(at)
        if rows[at[1]][at[0]] in "XS":
            return out
    raise ValueError("no stop")


class Cart9:
    def __init__(self, rows):
        self.rows, self.div, self.req, self.back = rows, False, False, False
        self.button = next((cell((r.index("B"), y)) for y, r in enumerate(rows) if "B" in r), None)

    def ride(self):
        p = path9(self.rows, self.div)
        opened = p[0] != p[-1]
        p = p[::-1] if self.back else p
        out = (p[-1][0] * 2 - p[-2][0], p[-1][1] * 2 - p[-2][1])
        self.back = self.back != opened
        if not self.back:
            self.div = self.req
        return dict(do="ride", path=[cell(c) for c in p], out=cell(out))

    def press(self):
        self.req = not self.req
        if not self.back:
            self.div = self.req
        return dict(do="press", cell=self.button)


TILE = {"d": (3, 4), "e": (4, 6), "g": (6, 5)}


def routes12(rows, diverted):
    """ReadPortalRoutes: [cells from a station to its tunnel], forks first."""
    out = []
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            step = {"A": (1, 0), "J": (-1, 0), "H": (0, -1), "I": (0, 1)}.get(ch)
            if not step:
                continue
            at, path, fork = (x, y), [(x, y)], False
            while True:
                at = (at[0] + step[0], at[1] + step[1])
                path.append(at)
                c = rows[at[1]][at[0]]
                t = TILE[c][diverted] if c in TILE else ord(c) - 65
                if t == 10:
                    break
                if t in (1, 2):
                    continue
                fork = c.islower()
                step = ((1, 0) if t in (3, 5) else (-1, 0)) if step[0] == 0 else ((0, -1) if t in (3, 4) else (0, 1))
            out.insert(0, path) if fork else out.append(path)
    return out


class Cart12:
    """variant 0 (the scene's own routes) and 1: no button, any other station; 2-4: the next one, three on when diverted."""
    SCENE = ((2, 3), (4, 8), (10, 7), (8, 2))

    def __init__(self, rows, variant):
        self.rows, self.variant, self.div, self.req, self.at = rows, variant, False, False, 0
        self.button = next((cell((r.index("!"), y)) for y, r in enumerate(rows) if "!" in r), None)

    def routes(self):
        r = routes12(self.rows, self.div)
        return sorted(r, key=lambda p: self.SCENE.index(p[0])) if self.variant == 0 else r

    def ride(self):
        r = self.routes()
        to = [k for k in range(4) if k != self.at] if self.button is None else [(self.at + (3 if self.div else 1)) % 4]
        ways = [dict(path=[cell(c) for c in r[self.at] + r[k][::-1]], out=cell((2 * r[k][0][0] - r[k][1][0], 2 * r[k][0][1] - r[k][1][1]))) for k in to]
        self.next = to
        return dict(do="ride", any=ways)

    def done(self, k):
        self.at, self.div = self.next[k], self.req

    def press(self):
        self.req = self.div = not self.req
        return dict(do="press", cell=self.button)


def plan(stage, lay, rows):
    """The steps of the test: rides and pushes. Stage 12's without a button is followed by the test itself (`free`)."""
    if stage == 9:
        c = Cart9(rows)
        if c.button is None:
            return [c.ride() for _ in range(2)]
        return [c.ride(), c.ride(), c.press(), c.ride(), c.press(), c.ride(), c.ride(), c.ride()]
    c = Cart12(rows, lay)
    if c.button is None:
        c = [Cart12(rows, lay).routes()][0]
        return [dict(do="routes", routes=[[cell(p) for p in r] for r in c])]
    out = []
    for k in "rrrrprrpr":
        if k == "p":
            out.append(c.press())
        else:
            s = c.ride()
            out.append(dict(do="ride", **s["any"][0]))
            c.done(0)
    return out
