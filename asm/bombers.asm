; Player bomber sprites rebuilt from the pose sheets of assets/bombers
; (tools/sb6/features/bombers.py, tools/sb6/bomber.py).
;
; $C0:1289 resolves the sprite mapping of an object from its type
; ($C0:16CC + 3*type -> word table). Character n is type $10 + n, and its
; tiles are loaded by seat ($80:BB66 + 2*character), so the new piece layout
; is given only to the objects that are a seat's bomber ($17FA + seat) of
; that character ($16C2 + seat): cut-scene bombers keep the cartridge's
; table. !CHARMAP / !CHARANIM: one long per character, bank 0 = stock.
;
; Entry: M/X 8-bit, Y = object, $5B-$5D = stock table (long), X free.
; Replaces `LDA $049F,Y / DEC A` at $C0:12A4.

asar 1.90
hirom

; Streamed poses (bomber_stream / stream_nmi). An animation whose poses do not
; fit one 1 KB strip together has a block per pose (<= 16 tiles, 8 columns x 2
; rows of a strip, tools/sb6/bomber.py convert). The bomber's 32-tile page is used as two
; halves: a new pose is DMA'd into the half not shown and $073F (tile base of
; the object) moves to it. The DMA runs in the NMI right before the stock
; strip queue ($C0:F41D), in the same vblank as the OAM built with the new
; $073F. !CHARSTREAM: per character [offset16 in bank $E4, mapping count];
; at that offset, per mapping id: [source16, animation, columns | bank - $EC
; << 4] (0 columns = not streamed, bit 0: stream_one). State per seat at $7F:FE00 (docs/FREE_SPACE.md).
!SB      = $7FFE00
; Pending DMAs are kept per half (slot = 2 * seat + half): while walking the
; stock code reloads the page every frame, so the half still shown may need
; its pose again in the same NMI as the other half's new one.
!SLAST   = !SB+$00      ; 5: mapping in the page (0 = none)
!SPEND   = !SB+$06      ; 10 slots: $A5 = DMA pending
!SEXP    = !SB+$10      ; 5 words: $073F we set (another value: the stock code reloaded the page)
!SENT    = !SB+$1A      ; 10 words: table entry (offset in $E4) of the pending pose
!SVRAM   = !SB+$2E      ; 10 words: VRAM word address of the half
!SINIT   = !SB+$42      ; $5AA5 once cleared (stream_clear, from the title)
!SSEAT   = !SB+$44      ; scratch from here
!SCNT    = !SB+$45
!SOFF    = !SB+$46
!SM      = !SB+$48
!SENTRY  = !SB+$4A
!SPT     = !SB+$4C
!SVB     = !SB+$4E
!SCUR    = !SB+$50
!SVT     = !SB+$52
!SLEN    = !SB+$54
!SH      = !SB+$56
!SSTK    = !SB+$58      ; 5 words: the stock $073F before our first streamed pose
!SLANIM  = !SB+$62      ; 5: animation of the pose in SLAST

org !E4
; Carry set and X = 3 * character when object Y is a seat's bomber whose
; type matches the seat's character. Clobbers A, X.
bomber_ours:
    LDA $04FF,Y
    CMP #$10
    BCC .no
    CMP #$1A
    BCS .no
    TYA
    LDX #$04
-   CMP $17FA,X
    BEQ .seat
    DEX
    BPL -
.no
    CLC
    RTS
.seat
    TXA
    STA.l !SSEAT
    LDA $04FF,Y
    SEC
    SBC #$10
    CMP $16C2,X
    BNE .no
    CPX #$04
    BCS .rival
    CMP #!XBASE                     ; a character past SB5's ten (features/bombers.py EXTRA_CHARS): [!XSEAT + seat] = 3 * its index
    BNE .char
    LDA.l !XSEAT,X
    BEQ .nine
    TAX
    SEC
    RTS
.nine
    LDA #!XBASE
    BRA .char
.rival
if !BOSSCH
    ; seat 4: the rival of !BOSSST as character !BOSSRIV: the boss character's tables
                                    ; (features/bombers.py BOSS_CHARS)
    CMP #!BOSSRIV
    BNE .char
    LDA.l $7E1031
    CMP #!BOSSST
    BNE .notboss
    LDX.b #3*!BOSSCH
    SEC
    RTS
.notboss
if !BOSSCH2
    CMP #!BOSSST2                   ; 3-7 / 3-8: the Pretty Bomber (character 11)
    BEQ +
    CMP #!BOSSST3
    BNE .notboss2
+   LDX.b #3*!BOSSCH2
    SEC
    RTS
.notboss2
endif
    LDA #!BOSSRIV
endif
.char
    ASL A
    CLC
    ADC $16C2,X
    TAX
    SEC
    RTS

bomber_map:
if !ENMAP != 0
    JSR enemy_map
    BCS .stock0
endif
    JSR bomber_ours
    BCS +
.stock0
    JMP .stock
+
    PHX
    JSR bomber_stream
    PLX
    LDA.l !CHARMAP+2,X
    BEQ .stock
    STA $5D
    REP #$20
    LDA.l !CHARMAP,X
    STA $5B
    SEP #$20
    LDA $079F,Y                     ; the mine cart poses ($23-$26) on a Tank / a Mole (asm/poyo.asm): higher
    SEC
    SBC #$23
    CMP #$04
    BCS .stock
    PHX
    PHA
    LDA.l !SSEAT
    TAX
    LDA $1782,X
    BPL .low
    TXA
    CLC
    ADC $0128
    TAX
    LDA $16C2,X
    CMP #$07
    BCC .low
    CMP #$09
    BCS .low
    CMP #$08
    BCS .tank
    LDA.l !SSEAT                    ; a Mole digging: lower while it drills, then hidden
    TAX
    LDA.l !MDIG,X
    BEQ .mole
    CMP #!DIGSINK+1
    BCS .drill
    PLA
    PLX
    LDA #3*!NRIDE
    BRA .ride
.drill
    PLA
    PLX
    CLC
    ADC #2*!NRIDE
    BRA .sum
.tank
    PLA
    PLX
    CLC
    ADC #!NRIDE
    BRA .sum
.mole
    PLA
    PLX
.sum
    CLC
    ADC.l .four,X                   ; (X = 3 * character)
.ride
    PHA
    REP #$20
    LDA.w #!RIDEMAP
    STA $5B
    SEP #$20
    LDA.b #!RIDEMAP>>16
    STA $5D
    PLA
    RTL
.low
    PLA
    PLX
.stock
    LDA $049F,Y
    DEC A
    RTL
.four
    db !RIDEOF

if !XLIFT
; Replaces `LDA $16C2,X : TAX : LDA $C5242C,X` at $C5:240F (M/X 8-bit, X = seat): height of the lifted bomb
lift_height:
    LDA $16C2,X
    CMP #!XBASE
    BNE .stock
    LDA.l !XSEAT,X
    BEQ .nine
    LDA #!XLIFT
    RTL
.nine
    LDA #!XBASE
.stock
    TAX
    LDA.l $C5242C,X
    RTL
endif

; Mapping of seat bomber Y just resolved (X = 3 * character, seat in !SSEAT):
; a streamed pose goes to the other half of the page. M/X 8-bit; keeps Y.
bomber_stream:
    LDA.l !CHARSTREAM+2,X
    BNE +
    RTS
+
    STA.l !SCNT
    LDA.l !CHARSTREAM,X
    STA.l !SOFF
    LDA.l !CHARSTREAM+1,X
    STA.l !SOFF+1
    TYX
    LDA.l $7E049F,X
    STA.l !SM
    BEQ .forget
    DEC A
    CMP.l !SCNT
    BCS .forget
    REP #$30
    AND #$00FF
    ASL A
    ASL A
    CLC
    ADC.l !SOFF
    STA.l !SENTRY
    TAX
    SEP #$20
    LDA.l $E40003,X
    AND #$0F                        ; columns
    BEQ .nostr
    LDA.l $E40002,X                 ; its animation
    SEP #$10
    TYX
    CMP.l $7E079F,X
    BEQ .str
    RTS                             ; another animation's pose: an id the script loop
.nostr                              ; resolves for one call ($C0:1289), ignored
    SEP #$10
.forget                             ; not a streamed pose: undo ours
    LDA.l !SSEAT
    TAX
    LDA.l !SLAST,X
    BEQ .rts
    PHX
    TYX
    LDA.l $7E079F,X
    PLX
    CMP.l !SLANIM,X
    BEQ .rts                        ; same streamed animation: a one-call id of its loop
    LDA #$00
    STA.l !SLAST,X
    TXA
    ASL A
    TAX                             ; seat * 2: its two slots / its words
    LDA #$00
    STA.l !SPEND,X                  ; no DMA into the stock strip
    STA.l !SPEND+1,X
    REP #$20
    PHX
    TYX
    LDA.l $7E073F,X
    PLX
    CMP.l !SEXP,X
    BNE +                           ; the stock code reloaded the page since
    LDA.l !SSTK,X
    TYX
    STA.l $7E073F,X                 ; its tile base back
+   SEP #$20
.rts
    RTS
.str
    TYA                             ; page of the object
    LDX #$0F
-   CMP.l $7E1D00,X
    BEQ .page
    DEX
    BPL -
    BRA .forget
.page
    REP #$20
    TXA
    AND #$00FF
    ASL A
    ASL A
    ASL A
    ASL A
    ASL A
    STA.l !SPT                      ; first tile of the page
    ASL A
    ASL A
    ASL A
    ASL A
    CLC
    ADC #$6000
    STA.l !SVB                      ; its VRAM word address
    TYX
    LDA.l $7E073F,X
    STA.l !SCUR
    SEP #$20
    LDA.l !SSEAT
    ASL A
    TAX
    REP #$20
    LDA.l !SCUR
    CMP.l !SEXP,X
    BNE .fresh                      ; the stock code reloaded the page
    SEP #$20
    LDA.l !SSEAT
    TAX
    LDA.l !SM
    CMP.l !SLAST,X
    BNE +
    RTS                             ; same pose, same page
+   TXA
    ASL A
    TAX
    REP #$20
    LDA.l !SCUR
    SEC
    SBC.l !SPT
    CMP #$0008
    BEQ .a                          ; B shown: next in A
.fresh
    LDA.l !SCUR
    STA.l !SSTK,X                   ; its value, for .forget
.b
    LDA #$0008
    BRA .set
.a
    LDA #$0000
.set
    STA.l !SH                       ; 0 / 8: half
    CLC
    ADC.l !SPT
    STA.l !SEXP,X
    STA.l !SCUR
    LDA.l !SH
    ASL A
    ASL A
    ASL A
    ASL A
    CLC
    ADC.l !SVB
    STA.l !SVT                      ; VRAM of the half
    LDA.l !SH
    LSR A
    LSR A
    STA.l !SH                       ; 0 / 2
    TXA
    ASL A
    CLC
    ADC.l !SH
    TAX                             ; slot * 2
    LDA.l !SVT
    STA.l !SVRAM,X
    LDA.l !SENTRY
    STA.l !SENT,X
    TXA
    LSR A
    TAX                             ; slot
    SEP #$20
    LDA #$A5
    STA.l !SPEND,X
    TYX
    LDA.l !SCUR
    STA.l $7E073F,X
    LDA.l !SCUR+1
    STA.l $7E0740,X
    LDA.l !SSEAT
    TAX
    LDA.l !SM
    STA.l !SLAST,X
    PHX
    TYX
    LDA.l $7E079F,X
    PLX
    STA.l !SLANIM,X
    RTS
; NMI, replaces `JSL $C56AAF` at $C0:F41D: the pending poses to VRAM.
stream_nmi:
    PHP
    PHB
    SEP #$20
    REP #$10
    LDA #$00
    PHA
    PLB
    REP #$20
    LDA.l !SINIT
    CMP #$5AA5
    BNE .out
    LDX #$0000
-   JSR stream_one
    INX
    CPX #$000A
    BCC -
.out
    PLB
    PLP
    JML $C56AAF

; Slot X (16-bit): its pending pose, rows 0 and 1. Keeps X.
stream_one:
    SEP #$20
    LDA.l !SPEND,X
    CMP #$A5
    BEQ +
    RTS
+   LDA #$00
    STA.l !SPEND,X
    REP #$20
    PHX
    TXA
    ASL A
    TAX
    LDA.l !SVRAM,X
    STA.l !SVT
    AND #$E000
    CMP #$6000                      ; OBJ pages only
    BEQ +
    JMP .skip
+
    LDA.l !SENT,X
    TAX
    SEP #$20
    LDA.l $E40003,X
    AND #$0E                        ; columns
    BEQ .skip
    CMP #$09
    BCS .skip
    REP #$20
    AND #$00FF
    ASL A
    ASL A
    ASL A
    ASL A
    ASL A
    STA.l !SLEN                     ; bytes of one row
    STA $4305
    LDA.l $E40000,X
    STA $4302
    LDA.l !SVT
    STA $2116
    SEP #$20
    LDA.l $E40003,X
    LSR A
    LSR A
    LSR A
    LSR A
    CLC
    ADC #$EC                        ; source bank $EC-$FB
    STA $4304
    LDA #$80
    STA $2115
    LDA #$01
    STA $4300
    LDA #$18
    STA $4301
    LDA #$01
    STA $420B
    LDA.l $E40003,X
    LSR A                           ; row 1: 16 tiles further in VRAM; the source goes on (bit 0), or
    REP #$20                        ; is 16 tiles further too (columns of a strip)
    BCS +
    LDA.l $E40000,X
    CLC
    ADC #$0200
    STA $4302
+   LDA.l !SVT
    CLC
    ADC #$0100
    STA $2116
    LDA.l !SLEN
    STA $4305
    SEP #$20
    LDA #$01
    STA $420B
.skip
    REP #$20
    PLX
    RTS

; Forgets the streamed poses (from the title, asm/picker.asm pick_tick).
stream_clear:
    PHP
    REP #$30
    PHX
    LDX #$0040
    LDA #$0000
-   STA.l !SB,X
    DEX
    DEX
    BPL -
    LDA #$5AA5
    STA.l !SINIT
    PLX
    PLP
    RTL

if !ENMAP != 0
; SB1 enemies (features/sb1_enemies.py): type 7 objects with mapping ids from !ENMAPFIRST / animations
; from !ENANIMFIRST read new tables (bank !ENMAP / !ENANIM; the bases are moved down so that the stock
; index 2 * (id - 1) lands on their first entry; objects with animations from !ENANIM2 / 3 / 4 use the
; mapping table of page 1 / 2 / 3, same ids). Carry set = done. Y = object; keeps X, Y.
enemy_map:
    LDA $04FF,Y
    CMP #$07
    BEQ .type7
    JMP .egg
.type7
if !LOCN != 0
; World 3's room stages from 3-3 (features/sb1_enemies.py LOCAL): an animation from !ENANIMFIRST is one of the stage's own
; kinds, its mapping (from 1) in the stage's own table (!LOCTAB: 6 bytes a stage from !LOCST, bank 0 = none)
    LDA $049F,Y
    BEQ .glob
    LDA $079F,Y
    CMP #!ENANIMFIRST
    BCC .glob
    LDA.l $7E1031
    SEC
    SBC #!LOCST
    CMP #!LOCN
    BCS .glob
    PHX
    PHP
    JSR enemy_loc
    LDA.l !LOCTAB,X
    BEQ .none
    STA $5D
    REP #$20
    LDA.l !LOCTAB+1,X
    STA $5B
    PLP
    PLX
    SEC
    RTS
.none
    PLP
    PLX
.glob
endif
    LDA $049F,Y
    CMP #!ENMAPFIRST
    BCS +
    CLC
    RTS
+
    LDA $079F,Y                 ; animations from !ENANIM8 / 7 / 6 / 5 / 4 / 3 / 2: the other tables (same ids)
    CMP #!ENANIM8
    BCS .eight
    CMP #!ENANIM7
    BCS .seven
    CMP #!ENANIM6
    BCS .six
    CMP #!ENANIM5
    BCS .five
    CMP #!ENANIM4
    BCS .four
    CMP #!ENANIM3
    BCS .three
    CMP #!ENANIM2
    BCS .two
    LDA #!ENMAP
    STA $5D
    REP #$20
    LDA #!ENMAPBASE
    STA $5B
    SEP #$20
    SEC
    RTS
.two
    LDA #!ENMAP2
    STA $5D
    REP #$20
    LDA #!ENMAPBASE2
    STA $5B
    SEP #$20
    SEC
    RTS
.eight
    LDA #!ENMAP8
    STA $5D
    REP #$20
    LDA #!ENMAPBASE8
    STA $5B
    SEP #$20
    SEC
    RTS
.seven
    LDA #!ENMAP7
    STA $5D
    REP #$20
    LDA #!ENMAPBASE7
    STA $5B
    SEP #$20
    SEC
    RTS
.six
    LDA #!ENMAP6
    STA $5D
    REP #$20
    LDA #!ENMAPBASE6
    STA $5B
    SEP #$20
    SEC
    RTS
.five
    LDA #!ENMAP5
    STA $5D
    REP #$20
    LDA #!ENMAPBASE5
    STA $5B
    SEP #$20
    SEC
    RTS
.four
    LDA #!ENMAP4
    STA $5D
    REP #$20
    LDA #!ENMAPBASE4
    STA $5B
    SEP #$20
    SEC
    RTS
.three
    LDA #!ENMAP3
    STA $5D
    REP #$20
    LDA #!ENMAPBASE3
    STA $5B
    SEP #$20
    SEC
    RTS
; the stage egg (features/eggs.py): type 0 in animation !EGGANIM reads its own mappings (ids 1-8)
.egg
if !EGGANIM != 0
    CMP #$00
    BNE .portal
    LDA $079F,Y
    CMP #!EGGANIM
    BNE .no
    LDA #!EGGMAP
    STA $5D
    REP #$20
    LDA #!EGGMAPBASE
    STA $5B
    SEP #$20
    SEC
    RTS
endif
; World 1's exit portal (features/portal.py): type 6 in animation !PORTALANIM / +1 reads its own mappings
.portal
if !PORTALANIM != 0
    LDA $04FF,Y
    CMP #$06
    BNE .no
    LDA $079F,Y
    SEC
    SBC #!PORTALANIM
    CMP #$05
    BCS .no
    LDA #!PORTALMAP
    STA $5D
    REP #$20
    LDA #!PORTALMAPBASE
    STA $5B
    SEP #$20
    SEC
    RTS
endif
.no
    CLC
    RTS

if !LOCN != 0
enemy_loc:                      ; A = stage - !LOCST -> X = its !LOCTAB offset; M 8-bit, X 16-bit after (the caller's PLP puts them back)
    REP #$30
    AND #$00FF
    ASL
    PHA
    ASL
    CLC
    ADC 1,S
    TAX
    PLA
    SEP #$20
    RTS
endif

; (bomber_anim: the table's bank is at 3,S under this call's return address)
enemy_anim:
    LDA $04FF,Y
    CMP #$07
    BNE .egg
    LDA $079F,Y
    CMP #!ENANIMFIRST
    BCC .no
if !LOCN != 0
    LDA.l $7E1031               ; (a stage's own kinds: enemy_map)
    SEC
    SBC #!LOCST
    CMP #!LOCN
    BCS .glob
    PHX
    PHP
    JSR enemy_loc
    LDA.l !LOCTAB+3,X
    BEQ .none
    REP #$20
    LDA.l !LOCTAB+4,X
    STA $5B
    SEP #$20
    LDA.l !LOCTAB+3,X
    PLP
    PLX
    STA 3,S
    SEC
    RTS
.none
    PLP
    PLX
.glob
endif
    LDA #!ENANIM
    STA 3,S
    REP #$20
    LDA #!ENANIMBASE
    STA $5B
    SEP #$20
    SEC
    RTS
.egg
if !EGGANIM != 0
    CMP #$00
    BNE .portal
    LDA $079F,Y
    CMP #!EGGANIM
    BNE .no
    LDA #!EGGANIMB
    STA 3,S
    REP #$20
    LDA #!EGGANIMBASE
    STA $5B
    SEP #$20
    SEC
    RTS
endif
.portal
if !PORTALANIM != 0
    LDA $04FF,Y
    CMP #$06
    BNE .no
    LDA $079F,Y
    SEC
    SBC #!PORTALANIM
    CMP #$05
    BCS .no
    LDA #!PORTALANIMB
    STA 3,S
    REP #$20
    LDA #!PORTALANIMBASE
    STA $5B
    SEP #$20
    SEC
    RTS
endif
.no
    CLC
    RTS
endif

; Animation scripts ($C0:11F8, table $C0:171D + 3*type). The same bombers
; get the scripts of assets/bombers/*_anims.txt. Replaces
; `LDA $C0171F,X` (table bank) at $C0:120E; $5B = table address, already set.
bomber_anim:
    LDA $C0171F,X
    PHA
if !ENMAP != 0
    JSR enemy_anim
    BCS +
endif
    JSR bomber_ours
    BCC +
    LDA.l !CHARANIM+2,X
    BEQ +
    STA 1,S
    REP #$20
    LDA.l !CHARANIM,X
    STA $5B
    SEP #$20
+   PLA
    RTL

; Script step ($C0:1254): a pair with 0 frames restarts the script. For the
; bomber types $10-$19 the pair's first byte is the offset to restart at (0
; in every stock script of those types). Replaces `CMP #$00 / BNE / STA $07FF,Y` at $C0:126A; returns Z set
; when the script restarted ($C0:11F8 is then called again).
; A = frames just loaded, Y = object, $049F,Y = first byte of the pair.
bomber_loop:
    CMP #$00
    BNE .done
    LDA $04FF,Y
    CMP #$10
    BCC .zero
    CMP #$1A
    BCS .zero
    LDA $049F,Y
    BRA .set
.zero
    LDA #$00
.set
    STA $07FF,Y
    LDA #$00
.done
    RTL

; Bomber colors ($C4:37B0, A = palette id of set 0, pushed): the cartridge
; loads 9 colors (0-8); the palettes rebuilt from the sheets (ids 1 to
; !PALS, id 0 counts as 1, and the ids replaced through !XLAT) have 16.
; Replaces `LDA #$09 / STA $AB` at $C4:37C1; the id is at 4,S.
bomber_palcount:
    LDA 4,S
    CMP.b #!OWNID                   ; (own palettes, below)
    BCS .all
    CMP.b #!PALS+1
    BCC .all
    CMP #$51
    BCS .nine
    PHP
    REP #$30
    PHX
    AND #$00FF
    TAX
    LDA.l !XLAT-1,X
    PLX
    PLP
    CMP #$00
    BNE .all
.nine
    LDA #$09
    BRA +
.all
    LDA #$10
+   STA $AB
    RTL

; Palette lookup ($C0:01DE: A = id, set $0AE7 -> [$A8] = palette, bank $81).
; Ids !OWNID + n of set 0 (the cartridge's end at $59) are the bomber palettes of BombermanPallete.png
; (column n + 1), table !PALTAB (words, data in the table's bank). The other
; characters' palettes follow them in the table: !XLAT (byte per id 1-$50,
; 0 = stock) is the table entry + 1 that replaces a stock id. Ids !SEATID +
; seat (0-3) are the entry !SEATID - !OWNID + the byte in !SEATIDX + seat (picker: colors past $FB). Replaces
; `LDA #$81 / STA $AA / REP #$30` at $C0:01FA; Y = id - 1, X free.
;
; Set 3 ids 14 (Normal menu, in mode 3) and 70 (Battle's picker, while the
; Normal Game's picker runs: $7F:FF00 = 1) become entry 0 of !BGTAB, the
; menu's palette with a blue background (tools/sb6/features/menu_bg.py;
; 0 = not built).
pal_lookup:
    LDA #$81
    STA $AA
    LDA $0AE7
if !W1PAL                           ; set 4 ids $F0+: World 1's own stage palettes (features/sb1_stages.py ext)
    CMP #$04
    BNE .notw1
    CPY.b #!ARID-1                  ; the arenas' (asm/arena.asm)
    BNE +
    JML !AR_PAL
+   CPY #$DF
    BCC .notw1
    REP #$20
    LDA.w #(!W1PAL-2*$EF)&$FFFF
    CPY #$EF
    BCS .w1hi
    LDA.w #(!W1PAL-2*$CF)&$FFFF     ; ids $E0-$EF: entries 16-31 (features/sb1_stages.py next_id)
.w1hi
    STA $A8
    SEP #$20
    LDA.b #!W1PAL>>16
    STA $AA
if !LOCN != 0
    BRA .done30
else
    REP #$30
    RTL
endif
.notw1
endif
if !LOCN != 0                       ; set 8 ids !LPAL / + 1 on a stage with kinds of its own (features/sb1_enemies.py LOCAL):
    CMP #$08                        ; that stage's colors (!LPALTAB: its table's base, a word a stage from !LOCST, 0 = none)
    BNE .notloc
    CPY.b #!LPAL-1
    BCC .notloc
    CPY.b #!LPAL+2
    BCS .notloc
    LDA.l $7E1031
    CMP #$74                        ; (a Battle arena's tractors, snow, rocks: asm/arena2.asm ar_oam)
    BNE ++
    LDA.b #!TRACPAL>>16
    STA $AA
    REP #$20
    LDA.w #(!TRACPAL-2*(!LPAL-1))&$FFFF
    STA $A8
    BRA .done30
++  CPY.b #!LPAL+1
    BCS .notloc
    SEC
    SBC #!LOCST
    CMP #!LOCN
    BCS .loc8
    ASL
    TAX
    REP #$20
    LDA.l !LPALTAB,X
    BEQ .loc16
    STA $A8
    SEP #$20
    LDA.b #!LPALTAB>>16
    STA $AA
.done30
    REP #$30
    RTL
.loc16
    SEP #$20
.loc8
    LDA #$08
.notloc
endif
if !BGTAB
    CMP #$03
    BNE .notset3
    CPY #14-1
    BNE .pick
    LDA.l $7E1031
    CMP #$03
    BNE +
    BRA .bgpal
.pick
    CPY #70-1
    BNE +
    LDA.l $7FFF00
    CMP #$01
    BNE +
.bgpal
    LDY #$00
    REP #$20
    LDA.w #!BGTAB
    STA $A8
    SEP #$20
    LDA.b #!BGTAB>>16
    STA $AA
    BRA +
.notset3
endif
    CMP #$00
    BNE +
    CPY.b #!OWNID-1
    BCS .own
    CPY #$50
    BCS +
    TYX
    LDA.l !XLAT,X
    BEQ +
    DEC A
    BRA .tab
.own
    CPY.b #!SEATID-1
    BCS .seat
    TYA
    SEC
    SBC.b #!OWNID-1
.tab
    TAY
    REP #$20
    LDA.w #!PALTAB
    STA $A8
    SEP #$20
    LDA.b #!PALTAB>>16
    STA $AA
+   REP #$30
    RTL
.seat                               ; ids !SEATID + seat: the entry the picker chose for that seat
    TYA
    SEC
    SBC.b #!SEATID-1
    TAX
    LDA.l !SEATIDX,X
    REP #$30                        ; (counted from the first entry without an id; past 255: a 16-bit index)
    AND #$00FF
    CLC
    ADC.w #!SEATID-!OWNID
    TAY
    LDA.w #!PALTAB
    STA $A8
    SEP #$20
    LDA.b #!PALTAB>>16
    STA $AA
    REP #$30
    RTL

print "SYM end_e4 ", hex(pc())
print "SYM bomber_palcount ", hex(bomber_palcount)
print "SYM pal_lookup ", hex(pal_lookup)
if !XLIFT
print "SYM lift_height ", hex(lift_height)
endif
print "SYM bomber_map ", hex(bomber_map)
print "SYM bomber_anim ", hex(bomber_anim)
print "SYM bomber_loop ", hex(bomber_loop)
print "SYM stream_nmi ", hex(stream_nmi)
print "SYM stream_clear ", hex(stream_clear)
