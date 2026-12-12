#!/usr/bin/env python3
"""Clears or sets stage clear flags in a battery save (.srm) of Super Bomberman 6 (SB5's save files).

    python tools/save_edit.py SAVE.srm --clear 3-1 [--set 2-7] [--out OUT.srm]

SB5's SRAM ($30:6000 = file offset 0): three save files of 19 bytes at $6032 / $6045 / $6058 = the 16 bytes of the stage
clear flags $7E:2900-$290F (bit n = stage n - 3: $C2:0372), then a byte ($FF = empty), the stage ($1046) and $6258;
$6030 = the 16-bit sum of those 57 bytes ($C0:4958 checks it). Every used file is changed. Without --out the save is
rewritten in place after a copy to SAVE.srm.bak. Close the emulator first: it writes its own copy back when the game
is closed.
"""
import argparse
import os
import shutil

STAGES = {"2-7": 0x6A, "3-1": 0x2B, "3-2": 0x2C, "3-3": 0x2D, "3-4": 0x2E, "3-5": 0x2F, "3-6": 0x30, "3-7": 0x31,
          "3-8": 0x32}
FILES = (0x32, 0x45, 0x58)
SIZE = 19


def bit(stage):
    n = (STAGES[stage] if stage in STAGES else int(stage, 16)) + 3
    return n // 8, 1 << (n % 8)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("save")
    ap.add_argument("--clear", action="append", default=[], help="stage whose clear flag goes off (3-1, or a hex id)")
    ap.add_argument("--set", action="append", default=[], help="stage whose clear flag goes on")
    ap.add_argument("--out")
    a = ap.parse_args()
    d = bytearray(open(a.save, "rb").read())
    if sum(d[0x32:0x32 + 3 * SIZE]) & 0xFFFF != d[0x30] | d[0x31] << 8:
        raise SystemExit("the save's checksum is wrong: not an SB6 save?")
    for f in FILES:
        if d[f + 16] == 0xFF:
            continue
        for s in a.clear:
            o, m = bit(s)
            d[f + o] &= ~m & 0xFF
        for s in a.set:
            o, m = bit(s)
            d[f + o] |= m
        print(f"file {FILES.index(f) + 1}: stage ${d[f + 17]:02X}, flags {bytes(d[f:f + 16]).hex(' ')}")
    s = sum(d[0x32:0x32 + 3 * SIZE]) & 0xFFFF
    d[0x30], d[0x31] = s & 0xFF, s >> 8
    out = a.out or a.save
    if not a.out:
        shutil.copyfile(a.save, a.save + ".bak")
    open(out, "wb").write(bytes(d))
    print(f"wrote {os.path.abspath(out)}")


if __name__ == "__main__":
    main()
