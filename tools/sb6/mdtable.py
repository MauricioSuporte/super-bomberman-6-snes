"""Fixed entry points of asm/modes.asm (difficulties, Boss Rush): a table of JMLs at CODE, so every module can call them
whatever the build order. asar.assemble_into defines them (MD_<NAME>) for every source."""
CODE, CODE_END = 0xD20000, 0xD21500      # region `modes` (SB5's padding at the start of bank $D2)
CODE2, CODE2_END = 0xD21800, 0xD22200    # region `endless`: the same source's second half, same bank
NAMES = ("init op slot_load lives defeat alive seat revived died frame enemy actor rival_hits mask_hits venus_hits hard "
         "clear save hud_lives hud_out erase pause_exit br_test stage gameover clown_cap no_save "
         "round room roomsoft").split()
ENTRY = {n: CODE + 4 * i for i, n in enumerate(NAMES)}
_SHORT = dict(rival_hits="RIVAL", mask_hits="MASK", venus_hits="VENUS", hud_lives="HUDLIVES", hud_out="HUDOUT",
              pause_exit="PAUSE", br_test="BR", slot_load="LOAD")
DEFS = {"MD_" + _SHORT.get(n, n.upper()): f"${a:06X}" for n, a in ENTRY.items()}
DEFS["EN_RD"] = "$7FFCEA"               # an Endless round's number, 3 digits (13 = none): asm/modes.asm !RD
UNPACK = 0xD21500                       # asm/unpack.asm (region `unpack`): pack.py's data -> bank $7F, screen loads only
UNPACK_BASE = 0x1000                    # $7F:1000-$DFFF is free on every screen and stage (docs/FREE_SPACE.md)
UNPACK_END = 0xE000
DEFS["UNPACK"] = f"${UNPACK:06X}"
DEFS["UNPACKS"] = f"${UNPACK + 4:06X}"
DEFS["UNPACKH"] = f"${UNPACK + 8:06X}"
