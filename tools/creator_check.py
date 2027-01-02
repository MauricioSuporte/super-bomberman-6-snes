"""The stage creator in Mesen (tools/mesen/creator_check.lua plays the pad): python tools/creator_check.py [case ...]

battle   the empty shelf, a battle stage: walls, belts that turn by themselves, a portal pair, mirrored painting, undo, a moved start; refused:
         a wall on a start, a stage with a shut-in start; saved, tested (the battle's cells = the drawing, its start), back on the workbench
normal   a Normal Game stage: another theme, enemies placed / refused, the corners kept free, played to its exit, back on the workbench
random   5 random rooms, each one passes the check and is played
themes   every theme: its five layouts pass the check
select   a kept battle stage is offered by Battle Mode's STAGE SELECT after the 24 (its name, its cells in the battle); COPY, ERASE
Env: MESEN, SB6_ROM, JOBS (4), CREATOR_OUT (build/creator)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sb6.features import arena, battle_menu, creator, gimmicks as gm  # noqa: E402

MESEN = os.environ.get("MESEN", "D:/sb6-tools/mesen/Mesen.exe")
ROM = os.environ.get("SB6_ROM", os.path.join(ROOT, "build", "Super Bomberman 6.sfc"))
OUT = os.environ.get("CREATOR_OUT", os.path.join(ROOT, "build", "creator"))
FAM = {n: i for i, (n, *_) in enumerate(creator.FAMILIES)}
ROW = {n: i for i, n in enumerate(creator.MENU)}
MSG = {n: i for i, n in enumerate(creator.MESSAGES)}
DRAFT, SW, CELLS = 0x306500, 0x306480, 0x306510
EDIT = f"until {0x7FEFAA:06X} FF B6 900 bench\nwait 30\n"        # !on: the workbench is on the screen
NEW = "key a\nwait 40\n%skey a\n" + EDIT
FIELD = "until 7E0300 FF 0F 1200 field\nwait 90\nget mode 7E1031 1\n"


def paint(x, y, name=None, var=0):
    return (f"brush {FAM[name]} {var}\n" if name else "") + f"go {x} {y}\nkey a\n"


def draft(tag):
    return f"get {tag} {DRAFT:06X} 164\n"


def map_(tag):
    return f"get {tag} 7E2500 208\n"


def run(name, plan):
    os.makedirs(OUT, exist_ok=True)
    o = os.path.join(OUT, name)
    with open(o + ".plan", "w") as f:
        f.write(plan)
    env = dict(os.environ, SB6_OUT=o, PLAN=o + ".plan")
    subprocess.run([MESEN, "--testrunner", ROM, os.path.join(ROOT, "tools", "mesen", "creator_check.lua")], env=env, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=200)
    got, notes = {}, []
    for line in open(o + ".txt"):
        k, _, v = line.strip().partition(" ")
        if k in ("until", "LATE", "TIMEOUT", "done", "what?"):
            notes.append(line.strip())
        else:
            got[k] = bytes.fromhex(v)
    return got, notes


def shown(cells):
    """The draft's 143 cells as the engine draws them (shadows under the walls) -> {(x, y): id}."""
    g = {}
    for i, n in enumerate(cells):
        x, y = i % 13, i // 13
        up = cells[i - 13] if y else None
        if n in (1, 7):
            n = {arena.WALL: (5, 8), arena.WALL2: (6, 9)}.get(up, (1, 7))[n == 7]
        g[x, y] = n
    return g


def same(cells, field):
    """The field's map = the drawing (SB5's soft blocks, id 2, only on bare ground)."""
    bad = []
    for (x, y), n in shown(cells).items():
        f = field[16 * (y + 1) + x + 1]
        if f != n and not (n in (1, 5, 6) and f == 2):
            if y == 0 and n in (1, 7) or n in (1, 5, 6, 7, 8, 9) and f in (1, 5, 6, 7, 8, 9):
                continue                    # (the border's shadow; a shadow gone with its block)
            bad.append((x, y, n, f))
    return bad


CASES = {}


def case(f):
    CASES[f.__name__] = f
    return f


@case
def battle():
    b = lambda n: gm.ID[n]
    p = NEW % ""
    p += "side %d 4\n" % ROW["THEME"] + f"menu {ROW['THEME']}\nwait 20\n" + EDIT           # CONVEYOR BELT II
    p += "".join(paint(x, 4, "BELT", 0) for x in (3, 4, 5)) + paint(6, 4, "BELT", 3) + paint(6, 5, "BELT", 3) + "get belts %06X 143\n" % CELLS
    p += paint(6, 7, "WALL") + "get wall %06X 143\n" % CELLS + "key y\nget undone %06X 143\n" % CELLS
    p += paint(0, 0, "WALL") + f"get msg {SW + 13:06X} 2\nget corner {CELLS:06X} 1\n"
    p += f"side {ROW['MIRROR']} 3\nkey b\n" + paint(4, 1, "WALL") + "get mirror %06X 143\n" % CELLS + f"side {ROW['MIRROR']} 1\nkey b\n"
    p += paint(2, 2, "START", 0) + f"get starts {DRAFT + 159:06X} 5\n"
    p += "".join(paint(x, y, "WALL") for x, y in ((1, 0), (0, 1))) + paint(0, 0, "START", 0) + f"menu {ROW['TEST']}\nwait 10\nget shut {SW + 13:06X} 2\nshot shut\nkey b\n"
    p += "go 1 0\nkey b\ngo 0 1\nkey b\n" + f"menu {ROW['SAVE']}\nwait 10\n" + draft("kept") + f"get slot {DRAFT + 256:06X} 164\nshot bench\n"
    p += f"menu {ROW['TEST']}\nwait 60\n" + FIELD + map_("field") + "get ar 7FEF80 16\nshot field\nkey start\nwait 40\nkey down\nkey a\nwait 20\nkey down\nkey a\nwait 60\n" + EDIT + draft("back")
    got, notes = run("battle", p)
    yield "belts turn by themselves", [got["belts"][13 * 4 + x] for x in (3, 4, 5, 6)] + [got["belts"][13 * 5 + 6]] == [b("belt0")] * 3 + [b("belt5"), b("belt3")], ""
    yield "a wall, undone with Y", got["wall"][97] == 3 and got["undone"][97] == 1, ""
    yield "no wall on a start (told)", got["msg"][0] and got["msg"][1] == MSG["START"] and got["corner"][0] == 1, got["msg"].hex()
    yield "mirrored painting", all(got["mirror"][13 * y + x] == 3 for x in (4, 8) for y in (1, 9)), ""
    yield "a start moved", got["starts"][0] == 0x33, got["starts"].hex()
    yield "a shut-in start is refused", got["shut"][1] in (MSG["SHUT"], MSG["COVER"]) and got["shut"][0] > 0, got["shut"].hex()
    yield "SAVE keeps it in its slot", got["kept"] == got["slot"] and got["slot"][0] == 0xB6, ""
    yield "TEST plays a battle on it", got["mode"][0] == arena.MODE and not same(got["kept"][16:159], got["field"]), str(same(got["kept"][16:159], got["field"])[:6])
    yield "back on the workbench", got["back"] == got["kept"] and notes[-1] == "done", "; ".join(notes[-3:])


def _passage(way, steps, name):
    p = NEW % "" + paint(*way) + draft("kept") + f"menu {ROW['TEST']}\nwait 60\n" + FIELD + map_("field") + "get out 7E1122 48\nwait 300\n"
    p += "poke 7E17CA 04\npoke 7E4EBD 05\npoke 7E167A 40\npoke 7E4ED5 02\n" + steps      # (fire 4, 5 bombs, the kick)
    got, notes = run(name, p)
    return got, lambda w: [v[2] for k, v in got.items() if k.startswith(w + ".")], notes


@case
def passage():
    """A way out of a side and in by the other (Unity's StageEdgePassages): on foot, a kicked bomb, fire, shut at sudden death."""
    eyes = lambda cells: "".join(f"watch c{c:02X} 7E{0x1052 + c:04X}\n" for c in cells)
    walk = lambda x, y, k, n: f"at 0 {x} {y}\nwait 6\ntrail {n} 1\nhold {k} 50\ntrail {n} 0\n"
    got, _, _ = _passage((6, 3, "PASSAGE", 1), "vest 1\n" + walk(7, 1, "up", "u") + walk(7, 11, "down", "d"), "passage_v")

    def steps(g, n):
        s = [v[0] for k, v in g.items() if k.startswith(n) and k[len(n):].isdigit()]
        return [c for i, c in enumerate(s) if not i or c != s[i - 1]]
    yield "both ends are painted", got["kept"][16 + 6] == got["kept"][16 + 136] == gm.ID["pass"], ""
    yield "the border is open there", got["field"][7] == got["field"][0xC7] == gm.ID["passB"], ""
    yield "nothing goes past it", all(b & 0x80 for b in got["out"][:16]) and all(b & 0x80 for b in got["out"][32:48]), got["out"].hex()
    yield "out at the top, in at the bottom", steps(got, "u")[:4] == [0x17, 0x07, 0xC7, 0xB7], bytes(steps(got, "u")).hex()
    yield "out at the bottom, in at the top", steps(got, "d")[:4] == [0xB7, 0xC7, 0x07, 0x17], bytes(steps(got, "d")).hex()
    got, seen, _ = _passage((4, 4, "PASSAGE", 0), "vest 1\n" + walk(1, 5, "left", "l") + walk(13, 5, "right", "r")
                            + eyes((0x51, 0x50, 0x5E, 0x5D, 0x5C)) + "at 0 1 5\nwait 6\nkey a\nwait 4\nat 0 2 5\nwait 10\nhold left 24\nhold down 2\nwait 250\nunwatch\n"
                            + "at 0 1 5\nwait 6\n" + eyes((0x50, 0x5E, 0x5D)).replace("watch c", "watch f") + "key a\nwait 6\nat 0 7 1\nwait 260\n", "passage_h")
    yield "out on the left, in on the right", steps(got, "l")[:4] == [0x51, 0x50, 0x5E, 0x5D], bytes(steps(got, "l")).hex()
    yield "out on the right, in on the left", steps(got, "r")[:4] == [0x5D, 0x5E, 0x50, 0x51], bytes(steps(got, "r")).hex()
    yield "a kicked bomb rolls through", all(0x50 in seen(f"c{c:02X}") for c in (0x51, 0x50, 0x5E, 0x5D)), str({c: seen(f"c{c:02X}") for c in (0x50, 0x5E, 0x5D)})
    yield "fire goes through, as far as it reaches", all(any(v & 7 and not v & 0x80 for v in seen(f"f{c:02X}")) for c in (0x50, 0x5E, 0x5D)), ""
    # (1:02 left: hurry at 1:00)
    got, seen, notes = _passage((4, 5, "PASSAGE", 0), "at 0 0 6\npoke 7E0E1E 01\npoke 7E0E1D 02\n" + eyes((0x60, 0x6E, 0x6D)) + "watch dead 7E15A2\n"
                                "until 7E15A2 80 80 1500 dead\nwait 4\n" + map_("shut"), "passage_s")
    yield "sudden death shuts both ends", got["shut"][0x60] == arena.border()[0x60] and got["shut"][0x6E] == arena.border()[0x6E], f"{got['shut'][0x60]:02X}"
    yield "who is out there dies", any(v & 0x80 for v in seen("dead")) and seen("c6D")[-1] & 0x80 and "LATE" not in " ".join(notes), "; ".join(notes[-2:])


@case
def normal():
    p = NEW % "key down\n"
    p += f"side {ROW['THEME']} 21\nmenu {ROW['THEME']}\nwait 20\n" + EDIT + f"side {ROW['FOES']} 2\nkey b\n"
    p += paint(0, 0, "WALL") + f"get keep {SW + 13:06X} 2\n" + paint(12, 4, "ENEMY") + paint(2, 0, "ENEMY") + paint(3, 0) + draft("foes")
    p += f"menu {ROW['TEST']}\nwait 10\nget near {SW + 13:06X} 2\nkey b\ngo 3 0\nkey b\ngo 12 4\nkey b\n"
    p += paint(6, 8, "ENEMY") + paint(4, 3, "THIN ICE") + draft("kept") + f"menu {ROW['TEST']}\nwait 60\n" + FIELD + map_("field")
    p += "get left 7E1D50 1\nshot field\nwait 400\n" + "fall\nwait 60\n" * 6 + "wait 200\nexit\nwait 60\n" + EDIT + draft("back") + "shot back\n"
    got, notes = run("normal", p)
    k = got["kept"]
    yield "the corners stay free (told)", got["keep"][1] == MSG["KEEP"] and k[16] == 1, got["keep"].hex()
    yield "enemies placed, none on a corner's way", got["foes"][14] == 6 and 0x13 not in got["foes"][7:13], got["foes"][7:15].hex()
    yield "an enemy next to a start is refused", got["near"][1] == MSG["NEAR"], got["near"].hex()
    yield "TEST plays it on the Normal Game's rules", got["mode"][0] == arena.CARRIER and not same(k[16:159], got["field"]), str(same(k[16:159], got["field"])[:6])
    yield "its enemies are there", got["left"][0] == k[14] == 5, f"{got['left'][0]} of {k[14]}"
    yield "through the exit, back on the workbench", got["back"][:4] + got["back"][5:] == k[:4] + k[5:] and got["back"][4] & 0x80 and notes[-1] == "done", "; ".join(notes[-3:])


@case
def random():
    one = f"menu {ROW['RANDOM']}\nwait 20\n" + EDIT
    p = NEW % "key down\n"
    for k in range(5):
        p += one + draft(f"kept{k}") + f"shot room{k}\nmenu {ROW['TEST']}\nwait 60\nget msg{k} {SW + 13:06X} 1\n" + FIELD.replace("mode", f"mode{k}")
        p += map_(f"field{k}") + "key start\nwait 40\nkey down\nkey a\nwait 20\nkey down\nkey a\nwait 60\n" + EDIT
    got, notes = run("random", p)
    for k in range(5):
        d = got[f"kept{k}"]
        yield f"room {k} (theme {d[2] + 1}) is played as drawn", got[f"mode{k}"][0] == arena.CARRIER and not same(d[16:159], got[f"field{k}"]), \
            f"mode {got[f'mode{k}'].hex()} {same(d[16:159], got[f'field{k}'])[:5]}"
    yield "no two alike", len({got[f"kept{k}"] for k in range(5)}) == 5 and notes[-1] == "done", "; ".join(notes[-2:])


def _themes(lo):
    p = NEW % ""
    for t in range(lo, lo + 6):
        p += f"side {ROW['THEME']} {lo if t == lo else 1}\nmenu {ROW['THEME']}\nwait 20\n" + (EDIT if t else "")
        for k in range(5):
            p += f"menu {ROW['LAYOUT']}\nwait 12\nget t{t}l{k} {CELLS:06X} 148\nside {ROW['LAYOUT']} 1\nkey b\n"
        p += f"shot theme{t + 1}\n"
    got, notes = run(f"themes{lo}", p)
    for t in range(lo, lo + 6):
        want = [arena.cells(t + 1, rows) for rows in arena.layouts()[t + 1]]
        straight = {gm.ID["powder1"]: gm.ID["powder0"], gm.ID["powder3"]: gm.ID["powder2"]}      # (the same lines, drawn the other way round)
        bad = [k + 1 for k in range(5) if got.get(f"t{t}l{k}") != bytes(straight.get(c, c) for c in want[k][0]) + want[k][1]]
        yield f"theme {t + 1}: its layouts on the workbench", not bad, f"layouts {bad}"
    yield f"themes {lo + 1}-{lo + 6}: done", notes[-1] == "done", notes[-1]


for _lo in range(0, 24, 6):
    CASES[f"themes{_lo}"] = lambda lo=_lo: _themes(lo)


@case
def select():
    p = NEW % "" + paint(4, 3, "WALL") + f"menu {ROW['SAVE']}\nwait 10\n" + draft("kept") + f"menu {ROW['EXIT']}\nwait 30\nuntil 7E0300 FF 0F 900 shelf\nwait 30\nshot shelf\n"
    p += "key a\nwait 20\nshot menu\nkey down\nkey down\nkey a\nwait 30\n" + f"get copy {DRAFT + 512:06X} 164\nshot copied\n"
    p += "key a\nwait 20\nkey down\nkey down\nkey down\nkey a\nwait 20\nkey down\nkey a\nwait 30\n" + f"get gone {DRAFT + 512:06X} 1\nget first {DRAFT + 256:06X} 1\n"
    p += "key b\nwait 30\nuntil 7E1031 FF 02 900 title\nwait 700\n"
    # Battle Mode: straight to its stage select with the stage before the first (left from stage 1: the kept one)
    p += "key a\nwait 120\nkey down\nkey a\nwait 200\nuntil 7E1031 FF 04 600 battle\nwait 60\nget act 7FF000 1\n"
    p += f"press a 7FEF91 {battle_menu.S['STAGE']:X}\nshot select\nkey right\nkey left\nkey left\nwait 30\nget stage 7FEFC2 1\nshot stage\nkey a\nwait 40\nkey a\nwait 60\n" + FIELD + map_("field")
    got, notes = run("select", p)
    yield "COPY, then ERASE the copy", got["copy"] == got["kept"] and got["gone"][0] == 0 and got["first"][0] == 0xB6, ""
    yield "STAGE SELECT offers it after the 24", got["act"][0] == 0 and got["stage"][0] == 24, f"{got['act'].hex()} {got['stage'].hex()}"
    yield "the battle is played on it", got["mode"][0] == arena.MODE and not same(got["kept"][16:159], got["field"]), "; ".join(notes[-3:])


def main():
    want = [c for c in CASES if not sys.argv[1:] or any(c.startswith(a) for a in sys.argv[1:])]
    fails = 0

    def one(c):
        try:
            return [(c, *r) for r in CASES[c]()]
        except Exception as e:                  # (a log cut short: what is missing)
            return [(c, "ran to its end", False, f"{type(e).__name__} {e}")]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as ex:
        for rows in ex.map(one, want):
            for c, what, ok, why in rows:
                fails += not ok
                print(("ok   " if ok else "FAIL ") + f"{c}: {what}" + ("" if ok else f"  [{why}]"), flush=True)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
