"""The stage creator (GAME MODES -> STAGE CREATOR): SB6 Unity's editor inside the SNES's limits. Code: asm/creator.asm.

A shelf of 12 stages in battery RAM (the Battle menus' carousel with their miniatures: EDIT, PLAY, COPY, ERASE), for the Battle Mode
(5 movable starts; they come after the 24 stages in its STAGE SELECT) or the Normal Game (up to 6 enemies of one of 12 groups, the exit in the
middle). The workbench shows the stage as the game draws it, in any of the 24 themes: a brush of every piece the theme carries (L / R, X
turns it), A paints, B erases, Y undoes, SELECT takes the piece under the cursor, START opens the menu (test, save, theme, soft blocks,
enemies, the theme's own layouts, a random room of the generator, mirrored painting, clear). Powder and belts join by themselves.
A stage is checked before it is played: everybody can meet, every start has a place to hide from its first bomb, no enemy next to a start.
"""
import os
import struct

from .. import asar, texts
from ..mdtable import CR_CODE, CR_END
from ..rombuild import BuildError
from ..romlib import off
from . import arena, arena_rooms, battle_menu, gimmicks as gm, unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASM = os.path.join(ROOT, "asm", "creator.asm")
W, H = arena.W, arena.H
SLOTS = 12
K_ONE, K_BIG, K_START, K_FOE, K_PASS = range(5)
GLYPHS = battle_menu.GLYPHS + ","
four = lambda n: [f"{n}{i}" for i in range(4)]
# the brushes: name, kind, the pieces X goes through (their names, or the ids of the common cells)
FAMILIES = [("WALL", K_ONE, [arena.WALL]), ("OTHER WALL", K_ONE, [arena.WALL2]), ("SOFT BLOCK", K_ONE, [arena.SOFT]), ("GROUND", K_ONE, [arena.GROUND]),
            ("NO SOFT BLOCKS", K_ONE, [arena.KEPT]), ("START", K_START, [arena.GROUND] * 5), ("ENEMY", K_FOE, [arena.GROUND]),
            ("BELT", K_ONE, four("belt")), ("BELT TURNER", K_ONE, ["reverse"]), ("BELT SPEED", K_ONE, ["fast"]), ("SPRING", K_ONE, ["spring"]),
            ("PORTAL", K_ONE, ["portal0", "portal1", "portal2"]), ("ARROW", K_ONE, four("arrow")), ("TURNING ARROW", K_ONE, four("spin")),
            ("OPEN BUSH", K_BIG, ["bushOpen0"]), ("BUSH", K_BIG, ["bushClosed0"]), ("IGLOO", K_BIG, ["igloo0"]), ("LIGHT SWITCH", K_ONE, ["dark"]),
            ("POWDER", K_ONE, ["powder0"]), ("MAGNET", K_ONE, four("magnet")), ("DYNAMITE", K_ONE, ["dynamite"]), ("EXPLOSIVE", K_ONE, ["explosive"]),
            ("POWER FLOOR", K_ONE, ["power"]), ("GRATE", K_ONE, ["grate"]), ("THIN ICE", K_ONE, ["ice0"]), ("GEYSER", K_ONE, ["geyser"]),
            ("QUICKSAND", K_ONE, four("sand")), ("ELECTRIC", K_ONE, ["shockH", "shockV"]), ("POLE", K_ONE, ["pole"]),
            ("VOLCANO", K_BIG, ["volcano0"]), ("BOILER", K_BIG, ["boiler0"]), ("CORAL", K_BIG, ["coral0"]), ("PYRAMID", K_BIG, ["pyramid0"]),
            ("CURRENT", K_ONE, four("current")), ("WHEEL", K_ONE, ["wheel0", "wheel1"]), ("TORCH", K_ONE, ["torch"]), ("PENGUIN", K_ONE, ["penguin"]),
            ("CRATE", K_ONE, ["push"]), ("PASSAGE", K_PASS, ["pass"] * 2)]
MENU = ["TEST", "SAVE", "THEME", "SOFT", "FOES", "LAYOUT", "RANDOM", "MIRROR", "CLEAR", "EXIT"]
MESSAGES = dict(ROOM="NO ROOM FOR IT HERE", KEEP="THIS PLACE STAYS FREE", START="SOMEBODY STARTS HERE", FOES="6 ENEMIES AT MOST",
                UNDO="NOTHING TO UNDO", SAVED="STAGE SAVED", UNSAVED="NOT SAVED! EXIT AGAIN?", NOFOE="PLACE AN ENEMY FIRST",
                NEAR="AN ENEMY IS TOO NEAR 1P-4P", SHUT="SOMEBODY IS SHUT IN", COVER="A START HAS NO COVER")
CASTS = ["BALLOMS", "BALLOMS AND CO", "POTS, CLOWNS", "ROBOTS", "MUNCHIES", "HOPPERS", "UFOS, HORNS", "SPRINGS, POTS", "PIKARINS", "RED MECHS",
         "HORNS, UFOS", "MIXED"]
MIRRORS = ["OFF", "LEFT-RIGHT", "UP-DOWN", "BOTH"]
# the same lists in Portuguese and Spanish (the menu's names: 8 letters at most, its values 15, a line 27)
OTHER = {
    "FAM": (["PAREDE", "OUTRA PAREDE", "BLOCO MACIO", "CHÃO", "SEM BLOCO MACIO", "INÍCIO", "INIMIGO", "ESTEIRA", "INVERTE ESTEIRA", "ACELERA ESTEIRA",
             "MOLA", "PORTAL", "SETA", "SETA GIRATÓRIA", "MOITA ABERTA", "MOITA", "IGLU", "INTERRUPTOR DE LUZ", "PÓLVORA", "ÍMÃ", "DINAMITE", "EXPLOSIVO",
             "PISO DE FORÇA", "GRADE", "GELO FINO", "GÊISER", "AREIA MOVEDIÇA", "ELÉTRICO", "POSTE", "VULCÃO", "CALDEIRA", "CORAL", "PIRÂMIDE", "CORRENTEZA",
             "RODA", "TOCHA", "PINGUIM", "CAIXOTE", "PASSAGEM"],
            ["PARED", "OTRA PARED", "BLOQUE BLANDO", "SUELO", "SIN BLOQUES", "INICIO", "ENEMIGO", "CINTA", "INVIERTE CINTA", "ACELERA CINTA",
             "RESORTE", "PORTAL", "FLECHA", "FLECHA GIRATORIA", "ARBUSTO ABIERTO", "ARBUSTO", "IGLÚ", "INTERRUPTOR DE LUZ", "PÓLVORA", "IMÁN", "DINAMITA",
             "EXPLOSIVO", "SUELO DE FUERZA", "REJILLA", "HIELO FINO", "GÉISER", "ARENA MOVEDIZA", "ELÉCTRICO", "POSTE", "VOLCÁN", "CALDERA", "CORAL",
             "PIRÁMIDE", "CORRIENTE", "RUEDA", "ANTORCHA", "PINGÜINO", "CAJA", "PASO"]),
    "MENU": (["TESTAR", "SALVAR", "TEMA", "BLOCOS", "INIMIGOS", "MODELO", "SORTEAR", "ESPELHO", "LIMPAR", "SAIR"],
             ["PROBAR", "GUARDAR", "TEMA", "BLOQUES", "ENEMIGOS", "MODELO", "AZAR", "ESPEJO", "LIMPIAR", "SALIR"]),
    "MSG": (["NÃO CABE AQUI", "ESTE LUGAR FICA LIVRE", "ALGUÉM COMEÇA AQUI", "NO MÁXIMO 6 INIMIGOS", "NADA PARA DESFAZER", "FASE SALVA",
             "NÃO SALVOU! SAIR MESMO?", "COLOQUE UM INIMIGO ANTES", "INIMIGO PERTO DE 1P-4P", "ALGUÉM ESTÁ PRESO", "UM INÍCIO SEM ABRIGO"],
            ["NO CABE AQUÍ", "ESTE LUGAR QUEDA LIBRE", "ALGUIEN EMPIEZA AQUÍ", "6 ENEMIGOS COMO MÁXIMO", "NADA QUE DESHACER", "FASE GUARDADA",
             "¡SIN GUARDAR! ¿SALIR?", "PON UN ENEMIGO ANTES", "ENEMIGO CERCA DE 1P-4P", "ALGUIEN ESTÁ ENCERRADO", "UN INICIO SIN REFUGIO"]),
    "CAST": (["BALLOMS", "BALLOMS E CIA", "POTES, PALHAÇOS", "ROBÔS", "MUNCHIES", "SALTADORES", "OVNIS, CHIFRES", "MOLAS, POTES", "PIKARINS", "RED MECHS",
              "CHIFRES, OVNIS", "MISTURADO"],
             ["BALLOMS", "BALLOMS Y CÍA", "POTES, PAYASOS", "ROBOTS", "MUNCHIES", "SALTARINES", "OVNIS, CUERNOS", "RESORTES, POTES", "PIKARINS", "RED MECHS",
              "CUERNOS, OVNIS", "MEZCLA"]),
    "MIR": (["NÃO", "LADO A LADO", "CIMA-BAIXO", "AMBOS"], ["NO", "LADO A LADO", "ARRIBA-ABAJO", "AMBOS"]),
    "HELP": (["LR PEÇA A PÕE B TIRA X GIRA"], ["LR PIEZA A PON B QUITA X GIR"]),
}
WIDEST = dict(FAM=24, MENU=8, MSG=27, CAST=15, MIR=15, HELP=28)
BOXY = 4
STATE, PAGES = 0x306480, 0x306500           # battery RAM


def tables():
    """[(name, bytes)] and the strings, in the order of their numbers."""
    pid = lambda n: n if isinstance(n, int) else gm.ID[n]
    strings, at = [], {}

    def group(name, items):
        at[name] = len(strings)
        strings.extend(items)
    group("FAM", [n for n, *_ in FAMILIES])
    group("MENU", MENU)
    group("MSG", list(MESSAGES.values()))
    group("THEME", [n.replace("CONVEYOR ", "")[:16].strip() for n in battle_menu.NAMES])
    group("CAST", CASTS)
    group("MIR", MIRRORS)
    group("HELP", ["LR PIECE A PUT B DEL X TURN"])
    group("P", ["P"])
    group("EXIT", ["EX"])
    group("FOE", ["E"])
    group("NONE", ["-"])
    if len(CASTS) != len(arena.CASTS) or len(strings) > 250:
        raise BuildError("creator: its lists do not match the arenas'")
    fams = bytearray()
    famof, varof = bytearray(b"\xFF" * 256), bytearray(256)
    for f, (_, kind, ids) in enumerate(FAMILIES):
        ids = [pid(n) for n in ids]
        shown = (ids + [ids[0]] * 4)[:4]
        fams += bytes([kind, len(ids)] + shown + [at["FAM"] + f, 0])
        if kind in (K_ONE, K_BIG, K_PASS):
            for v, i in enumerate(ids):
                for k in range(9 if kind == K_BIG else 1):
                    famof[i + k], varof[i + k] = f, v
    names = [n for n, *_ in FAMILIES]
    solid, part, auto, flag, mode = (bytearray(256) for _ in range(5))
    solid[0], solid[arena.WALL], solid[arena.WALL2], solid[arena.SOFT] = 1, 1, 1, 2
    for n, i in gm.ID.items():
        p = gm.PIECES[i - gm.FIRST]
        solid[i] = 1 if p.col in (gm.WALLED, gm.GRATE) else 0
        flag[i] = p.flag | (0x80 if p.eff else 0)
        mode[i] = 0 if p.flag & gm.G_RAILS else 1 if p.way and p.flag & gm.G_BELTS else 2 if p.way else 0
        if n.rstrip("0123456789") in ("bushOpen", "bushClosed", "igloo", "volcano", "boiler", "coral", "pyramid"):
            part[i] = int(n[-1]) + 1
    for k in range(8):
        auto[gm.ID[f"powder{k}"]] = 1
        famof[gm.ID[f"powder{k}"]] = names.index("POWDER")
    out_way = {gm.RIGHT: 0, gm.UP: 1, gm.LEFT: 2, gm.DOWN: 3}
    for k in range(12):
        i = gm.ID[f"belt{k}"]
        d = out_way[gm.PIECES[i - gm.FIRST].way]
        auto[i], famof[i], varof[i] = 2 + d, names.index("BELT"), d
    # a cell's neighbours: left, below, right, above (whose belts go right, up, left, down into it)
    nb = bytearray()
    for y in range(H):
        for x in range(W):
            for dx, dy in ((-1, 0), (0, 1), (1, 0), (0, -1)):
                a, b = x + dx, y + dy
                nb.append(W * b + a if 0 <= a < W and 0 <= b < H else 0xFF)
    join = bytearray()
    for m in range(16):             # 1 left, 2 below, 4 right, 8 above
        s = {c for c, b in zip("LDRU", (1, 2, 4, 8)) if m & b}
        if len(s) == 1:
            s |= {{"L": "R", "R": "L", "U": "D", "D": "U"}[next(iter(s))]}
        k = arena_rooms.JOIN.get(frozenset(s), 0 if s & {"L", "R"} or not s else 2)
        join.append(gm.ID[f"powder{k}"])
    bend = bytearray()
    for e in ">^<v":
        for d in ">^<v":
            bend.append(gm.ID[f"belt{gm._CORNER.get((e, d), gm._STRAIGHT[d])}"])
    cells = [(x, y) for y in range(H) for x in range(W)]
    mapof = bytes((y + 1) * 16 + x + 1 for x, y in cells)
    cellof = bytearray(256)
    for i, m in enumerate(mapof):
        cellof[m] = i
    # the corners' first cells and the exit's: 1 ground, 7 ground without soft blocks
    keep = bytes(0 if c not in arena_rooms.KEEP else 7 if c in arena_rooms.MIDDLE else 1 for c in cells)
    grid = bytes(arena.WALL if x & 1 and y & 1 else arena.GROUND for x, y in cells)
    pdx = bytes((i % 3 - 1 + 13 * (i // 3 - 1)) & 0xFF for i in range(9))
    lr, ud = arena_rooms.mirrors()
    return [("T_FAMS", bytes(fams)), ("T_FAMOF", famof), ("T_VAROF", varof), ("T_SOLID", solid), ("T_PART", part), ("T_AUTO", auto),
            ("T_FLAG", flag), ("T_MODE", mode), ("T_NB", nb), ("T_JOIN", join), ("T_BEND", bend), ("T_MAPOF", mapof), ("T_CELLOF", cellof),
            ("T_KEEP", keep), ("T_GRID", grid), ("T_PDX", pdx), ("T_LR", lr), ("T_UD", ud)], strings, at


def data(base):
    out, defs = bytearray(), {}
    tabs, strings, at = tables()
    for name, b in tabs:
        defs[name] = f"${base + len(out):06X}"
        out += b
    words, seen = [], {}
    strings = list(strings)
    for k in range(len(texts.LANGS) - 1):           # (every language's whole list one after another)
        mine = strings[:at["NONE"] + 1]
        for name, lists in OTHER.items():
            first = at[name]
            size = min([v for v in at.values() if v > first]) - first
            if len(lists[k]) != size or max(len(s) for s in lists[k]) > WIDEST[name]:
                raise BuildError(f"creator: {name} in {texts.LANGS[k + 1]}: {size} texts of {WIDEST[name]} letters at most")
            mine[first:first + size] = lists[k]
        strings += mine
    for s in strings:
        if s in seen:
            words.append(seen[s])
            continue
        seen[s] = base + len(out) & 0xFFFF
        words.append(base + len(out) & 0xFFFF)
        if any(ch not in GLYPHS for ch in s):
            raise BuildError(f"creator: no letter for {s!r}")
        out += bytes(GLYPHS.index(ch) for ch in s) + b"\xFF"
    defs["T_STR"] = f"${base + len(out):06X}"
    out += struct.pack(f"<{len(words)}H", *words)
    defs["NSTR"] = str(at["NONE"] + 1)
    defs.update({f"STR_{k}": str(v) for k, v in at.items() if k != "FAM"})
    return bytes(out), defs


def letters():
    """The Battle menus' letters, the same on a dark box (color 2), the cursor's corner."""
    ft = battle_menu.font(GLYPHS)
    boxed = bytearray()
    for i in range(0, len(ft), 2):
        a, b = ft[i], ft[i + 1]             # color 1 the letter, 3 its shadow -> the shadow and the ground: 2
        letter = a & ~b & 0xFF
        boxed += bytes((letter, ~letter & 0xFF))
    corner = bytes(v for r in (0xFF, 0xFF, 0xC0, 0xC0, 0xC0, 0x00, 0x00, 0x00) for v in (r, 0))
    return ft + bytes(boxed) + corner


def script(jump):
    """The workbench's part of mode 4's task: jump(n) = the bytes of a jump to the Battle menus' set-up from offset n."""
    op = lambda n: bytes([0xFF, 0x1A, battle_menu.OP, n])
    out = op(0x41) + bytes([0x26, 0x04, 0x2A, arena.ARC, 0x27, arena.ARC]) + op(0x42) + bytes.fromhex("FD 0E 06 00 00 FD 07") + op(0x43) + bytes.fromhex("FD 08")
    out += battle_menu.test(4, b"\x44" + (-(len(out) + 7 + 3) & 0xFFFF).to_bytes(2, "little")) + plays()
    return out + jump(len(out))


def plays():
    """What is left with 5 / 6: the draft on 1-2 as a Normal Game stage / in a battle."""
    op = lambda n: bytes([0xFF, 0x1A, battle_menu.OP, n])
    return battle_menu.test(5, op(0x45) + bytes([0x0F, arena.CARRIER, 0x00])) + battle_menu.test(6, op(0x44) + bytes([0x0F, arena.MODE, 0x00]))


def apply(rb, syms):
    """`syms`: arena.apply's (T_LR ... are made again here, one bank)."""
    regs = lambda n: sorted((r for r in rb.regions if r.startswith(("pad_", "free_c", "free_e", "sb1_f4", "title_f", "stream_"))
                             and rb.regions[r].cursor >> 16 >= 0xC6 and rb.regions[r].free() >= n), key=lambda r: rb.regions[r].free())
    probe, _ = data(0xD00000)
    region = next(r for r in regs(len(probe)) if (rb.regions[r].cursor & 0xFFFF) + len(probe) <= 0x10000)
    base = rb.regions[region].cursor
    blob, defs = data(base)
    if rb.alloc(region, blob, "stage creator: pieces, texts") != base:
        raise BuildError("creator: the tables moved")
    ft = letters()
    gfx = unpack.store(rb, regs(1000), ft, 0xB000, "stage creator: letters")
    c15 = battle_menu._c15
    colors = []
    for c in battle_menu.TEXT:
        colors += [c15((16, 24, 64)) if not colors else 0, c15(c), c15((24, 32, 72)), c15((8, 8, 16))]
    colors += [0] * (32 - len(colors))
    col = rb.alloc(regs(64), struct.pack("<32H", *colors), "stage creator: colors")
    defs.update(unpack.defs("GFX", gfx))
    defs.update({f"M_{k}": str(i) for i, k in enumerate(MESSAGES)})
    defs.update({f"S_{k}": str(battle_menu.S[k]) for k in ("STAGE", "SLOT", "NEW", "ERASE")})
    n = len(GLYPHS)
    defs.update(DATA0=f"${base & 0xFF0000:06X}", GFX_FONT=str(len(ft)), T_COLORS=f"${col:06X}", NFAM=str(len(FAMILIES)), NS=str(SLOTS), MROWS=str(len(MENU)),
                K_BIG=str(K_BIG), K_START=str(K_START), K_PASS=str(K_PASS), P_PASS=str(gm.ID["pass"]), K_FOE=str(K_FOE), CASTS=str(len(CASTS)), BOXY=str(BOXY), GN=str(n), G_CORNER=str(2 * n),
                G_ARROW=str(GLYPHS.index(">")), DIGIT0=str(GLYPHS.index("0")), C_STAGE=str(battle_menu.C["STAGE"]), MW="$7FFCA0",
                A_LABEL=f"${battle_menu.A_LABEL:02X}", A_VALUE=f"${battle_menu.A_VALUE:02X}", A_SEL=f"${battle_menu.A_SEL:02X}")
    runs, syms = asar.assemble_into(rb.d, ASM, defs)
    code = bytearray(rb.d[off(CR_CODE):off(syms["end"])])
    for o, x in runs:
        if o < off(CR_CODE) or o + len(x) > off(syms["end"]):
            raise BuildError("creator.asm wrote outside its section")
        code[o - off(CR_CODE):o - off(CR_CODE) + len(x)] = x
    if rb.alloc("creator", bytes(code), "the stage creator (asm/creator.asm)") != CR_CODE:
        raise BuildError("creator.asm moved")
    return dict(code=len(code), tables=len(blob), families=len(FAMILIES))
