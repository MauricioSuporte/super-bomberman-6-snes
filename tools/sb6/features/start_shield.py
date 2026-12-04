"""Start shield as long as a bomb's fuse.

SB5's stage start ($C4:2B0E, not in Battle: `$1D1A & 5`) gives each seat its shield: `$15A2` bit 2 (no flame
test, blinking) for `$170A` + 256 * `$1722` frames, counted down by `$C4:2E05` from the first frame the seats
can move. SB5 gives `$0168` = 360 frames: a seat could drop its first bomb, stand in its blast and walk on through
the soft blocks it opened. SB6 gives FUSE frames, a bomb's fuse (`$0EF6`, which `$C5:1AF6` copies to the bomb's
`$0E40`; `$96` measured in the Normal Game): a bomb dropped on the first frame goes off as the shield ends. The
shorter path at `$C4:2B22` (`$1BA3` bit 2: `$5A` = 90 frames) is left as it is. A seat joining with Start (SB5's
rejoin shield `$C4:28CF`, called by asm/coop_e4.asm after the spawn) got SB5's `$0168` over it: FUSE too.
"""

from ..rombuild import BuildError

FUSE = 0x96


def apply(rb):
    from . import world2
    if FUSE >> 8:
        raise BuildError("start shield: asm/world2.asm w26_shield sets the low byte only")
    rb.patch(0xC42B16, bytes.fromhex("A9 68 9D 0A 17 A9 01"),
             bytes([0x22]) + rb.le24(world2.SYMS["shield6"]) + bytes([0xEA, 0xA9, FUSE >> 8]),
             "start shield: a bomb's fuse ($170A / $1722); none in 2-6 (asm/world2.asm w26_shield)")
    rb.patch(0xC428DF, bytes.fromhex("A9 68 9D 0A 17 A9 01"),
             bytes([0xA9, FUSE & 0xFF, 0x9D, 0x0A, 0x17, 0xA9, FUSE >> 8]),
             "rejoin shield (Start): a bomb's fuse ($170A / $1722)")
    return dict(frames=FUSE)
