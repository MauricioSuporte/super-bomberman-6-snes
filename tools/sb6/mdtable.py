"""Fixed entry points of asm/modes.asm (difficulties, Boss Rush): a table of JMLs at CODE, so every module can call them
whatever the build order. asar.assemble_into defines them (MD_<NAME>) for every source."""
CODE, CODE_END = 0xD20000, 0xD21500      # region `modes` (SB5's padding at the start of bank $D2)
NAMES = ("init op slot_load lives defeat alive seat revived died frame enemy actor rival_hits mask_hits venus_hits hard "
         "clear save hud_lives hud_out erase pause_exit br_test stage gameover clown_cap no_save "
         "round room clock lang").split()
ENTRY = {n: CODE + 4 * i for i, n in enumerate(NAMES)}
_SHORT = dict(rival_hits="RIVAL", mask_hits="MASK", venus_hits="VENUS", hud_lives="HUDLIVES", hud_out="HUDOUT",
              pause_exit="PAUSE", br_test="BR", slot_load="LOAD")
DEFS = {"MD_" + _SHORT.get(n, n.upper()): f"${a:06X}" for n, a in ENTRY.items()}
DEFS["EN_RD"] = "$7FFCEA"               # a creator stage's number, 3 digits (13 = none): asm/creator.asm
UNPACK = 0xD21500                       # asm/unpack.asm (region `unpack`): pack.py's data -> bank $7F, screen loads only
UNPACK_BASE = 0x1000                    # $7F:1000-$DFFF is free on every screen and stage (docs/FREE_SPACE.md)
UNPACK_END = 0xE000
DEFS["UNPACK"] = f"${UNPACK:06X}"
DEFS["UNPACKS"] = f"${UNPACK + 4:06X}"
DEFS["UNPACKH"] = f"${UNPACK + 8:06X}"
ARENA, ARENA_END = 0xD22200, 0xD24000   # region `arena`: asm/arena.asm, its JMLs first
ARENA_ID, ARENA_THEME = 0xDF, 0x3F      # its set 4 archive / palette id, its theme id
AR_MAGNETS = 0x7F3240                   # an arena's magnets: how many, their cells (asm/arena.asm, asm/magnet.asm)
AR = 0x7FEF80                           # its state (docs/FREE_SPACE.md)
DEFS.update({"AR_" + n: f"${ARENA + 4 * i:06X}" for i, n in enumerate("ARC PAL THEME GRID OP SOFT NMI NEW FOE BOMB OPEN CART RIDE STOP LEFT ROPE OAM".split())})
DEFS.update(TRACARC=f"${ARENA + 0x44:06X}", TRACPAL=f"${ARENA + 0x5C:06X}")       # the tractors' / the snow's archive entries, their colors' words
BMENU, BMENU_END = 0xEBD400, 0xEC0000    # region `bmenu`: asm/battle_menu.asm, its JMLs first
DEFS.update({"BM_" + n: f"${BMENU + 4 * i:06X}" for i, n in enumerate("OP NMI ITEMS ITEM PADS HAND PASS VEC OPENS".split())})
DEFS.update(BMENU=f"${BMENU:06X}", BMW="$7FEF90", CFG="$7FEFB0")          # state, choices (docs/FREE_SPACE.md)
CR_CODE, CR_END = ARENA_END, 0xD26A00   # region `creator`: asm/creator.asm, its JMLs first
DEFS.update({"CR_" + n: f"${CR_CODE + 4 * i:06X}" for i, n in enumerate("OP NMI SCR NEAR OK THEME FILL KIND ACCEPT HAND".split())})
DEFS["CR_CODE"] = f"${CR_CODE:06X}"
DEFS.update(ARENA=f"${ARENA:06X}", ARID=f"${ARENA_ID:02X}", ARTHEME=f"${ARENA_THEME:02X}", AR=f"${AR:06X}")
