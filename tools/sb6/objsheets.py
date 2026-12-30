"""Relocated OBJ sheet table (`$85:E22D`, read only by `$C5:6B77`).

The cartridge's table has no room for new sheets, so the features that add
dynamic sprite tiles (bombers, Louies) register them here; `finish()` writes
one copy of the table with the new entries and points the loader at it.
Sheet ids are bytes; a tile page is 1 KB at `source + row * $200`.

Once the loader reads the copy, the cartridge's table (291 entries; a copy of the archive entries
of `$E3:BE60`, the first 106 identical) has no reader left: `finish()` frees it (region
`free_c5_sheets`, addressable as `$85:E22D` too, i.e. usable for data that must sit in `$80-$BF`).
Build-time readers (`bomberman_sprites`, `bomber.BomberRom` on the base ROM) run before that.
"""
from .romlib import off

SHEET_TABLE = 0x85E22D
COPIED_SHEETS = 96           # stock ids kept (bombers use 1-20, Louies $15-$22)
STOCK_TABLE = ("free_c5_sheets", 0xC5E22D, 291 * 8, 0x25FD61ED,
               "freed stock OBJ sheet table ($85:E22D; the loader reads the copy in the OBJ banks)")
OBJ = ["obj_f0", "obj_f1", "obj_f2", "obj_f6", "obj_f7", "obj_f8", "obj_f9", "stream_ee", "stream_ed", "stream_ef"]
PLAIN = ["free_e9", "free_ea"]   # below the streamed poses' banks ($EC-$FB, bombers._stream_table): the sheets of everything else


class ObjSheets:
    def __init__(self, rb):
        self.rb = rb
        self.regions = PLAIN + OBJ      # (features/bombers.py: OBJ + PLAIN)
        self.entries = bytearray(rb.d[off(SHEET_TABLE):off(SHEET_TABLE) + 8 * COPIED_SHEETS])

    @property
    def next_id(self):
        return len(self.entries) // 8 + 1

    def add(self, blob, label):
        """Stores raw 4bpp tiles and returns the new sheet id."""
        sheet = self.next_id
        if sheet > 0xFF:
            raise ValueError("OBJ sheet ids are bytes")
        addr = self.rb.alloc(self.regions, blob, label, align=0x400)
        self.entries += bytes([0, 0, len(blob) & 0xFF, len(blob) >> 8 & 0xFF,
                               addr & 0xFF, addr >> 8 & 0xFF, addr >> 16, 0x85])
        return sheet

    def alias(self, sheet):
        """Another id of a sheet already stored."""
        new = self.next_id
        if new > 0xFF:
            raise ValueError("OBJ sheet ids are bytes")
        self.entries += self.entries[8 * (sheet - 1):8 * sheet]
        return new

    def finish(self):
        if len(self.entries) == 8 * COPIED_SHEETS:
            return
        rb = self.rb
        table = rb.alloc(self.regions, bytes(self.entries), "OBJ sheet table (copy of $85:E22D + new sheets)")
        rb.patch(0xC56B86, bytes.fromhex("A9 85"), bytes([0xA9, table >> 16]), "OBJ sheet table bank")
        rb.patch(0xC56B8C, bytes.fromhex("A9 2D E2"), bytes([0xA9, table & 0xFF, table >> 8 & 0xFF]),
                 "OBJ sheet table address")
        rb.free_old(*STOCK_TABLE)   # $C5:6B8C was its only reader
