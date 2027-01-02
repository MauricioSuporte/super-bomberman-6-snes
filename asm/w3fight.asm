; 3-7 ($31) and 3-8 ($6C) are fought in the World 3 Hall (Unity's World3HallStageSevenSequence / FreezerVenusArena):
; the Hall's picture stays on the screen while the fight's stage loads (tools/sb6/features/w3fight.py).
;
; !HOLD (zero after reset): 0 off; 1 the Hall asks for it (asm/w3hall.asm closing); the NMI then puts the sprites shown aside,
; in OBJ tiles no stage load writes (3: VRAM -> WRAM, 4-9: WRAM -> VRAM, then the sprites drawn from there), $80 = held:
; no fade, no forced blank, CGRAM and OAM left alone, the field's tiles (the same: sb1_stages "family") not sent again, the
; others through SB5's VRAM queue. The stage's own fade-in ends it (hold_in).

asar 1.90
hirom
org !ORG

!HOLD = $7FF01C               ; (not under $0200: the stack comes down to $0180 in the Battle menus)
!OB   = $7F1000                 ; the OAM shown (544 bytes), then the tiles put aside from !TB (6 rows of 8 cells, $400 each)
!TB   = $7F1400
!HN   = $7FF010                 ; next 16x16 cell (from 0), next 8x8 quarter (from 191 down), OAM entry being put aside (word)
!HQ   = $7FF011
!HI   = $7FF012
!HD   = $7FF014                 ; its cell, scratch (words)
!HV   = $7FF016
!HS   = $7FF018

; the fight's start (below)
!FP   = $7FF020
!FT   = $7FF022                 ; (word)
!NX   = $7FF024                 ; next block to fall, first one still in the air (words)
!FI   = $7FF026
!MUS  = $7FF028                 ; $A5: the song asked here, SB5's own request to be dropped (asm/game_sfx.asm)
!PG   = $7FF029                 ; the OBJ page lent, 0 none
!T0   = $7FF02A                 ; scratch words
!T1   = $7FF02C
!T2   = $7FF02E
!CG   = $7FF030                 ; OBJ palette 3 kept (32 bytes)
!CV   = $7FF050                 ; the blocks' $1052 (64)
!BN   = $7FF090                 ; this stage's tables: blocks, first entry, dance, its frames (words)
!B0   = $7FF092
!DA   = $7FF094
!AG   = $7FF098                 ; the block being drawn: age, x, y (words)
!DX   = $7FF09A                 ; the dance now: dx, dy (words), pad
!DY   = $7FF09C
!DP   = $7FF09E
; 3-7's end (Unity's PrettyBomberDefeatSequence, `defeat`)
!DF   = $7FF0A0                 ; 0 none, 1 down: the magic, 2 her item, 3 on the field, 4 the last second, 5 the victory asked, 9 over
!DT   = $7FF0A2                 ; (word) its frames
!DC   = $7FF0A4                 ; her cell
!DN   = $7FF0A5                 ; how far she has sunk: index of magic_dy, $FF not yet
!LY   = $7FF0A6                 ; her magic's line (the OAM y nothing of her is drawn under)
!PAL3 = $7E2A70                 ; CGRAM shadow of OBJ palette 3: no one's in 3-7, the Venus's heart's in 3-8, not drawn yet
!OFX  = 8                       ; OAM x = 16 column + 8
!DROP0 = 21                     ; Unity's BeforeDropDelay 0.35 s
!FALL = 45
!SHAKE = 12
!END0 = !DROP0+180+12           ; all down, the dance over
!GROW = 30                      ; 3-7: the Pretty Bomber's magic ellipse grows, she comes up, it closes, 1 s
!END7 = !END0+150

; $C0:F403, NMI: SB5's CGRAM upload; held: neither it nor the OAM's
hold_nmi:
    lda.l !HOLD
    bne +
    jml $C00244
+   cmp #$80
    beq .skip
    phb
    phk
    plb
    jsr park
    plb
.skip:
    lda $01,s                   ; (past the OAM upload's JSL)
    clc
    adc #$04
    sta $01,s
    rtl

park:                           ; (M/X 8-bit, DB = this bank: registers long)
    pha
    lda #$00                    ; no new strip into the tiles being read (the Hall is over)
    sta.l $7E1B95
    pla
    cmp #$03
    bcs .tiles
    lda #$00                    ; the OAM shown -> !OB
    sta.l $002102
    sta.l $002103
    lda #$80                    ; (B -> A, one register)
    sta.l $004300
    lda #$38
    sta.l $004301
    rep #$20
    lda.w #!OB
    sta.l $004302
    lda.w #$0220
    sta.l $004305
    lda.w #$0000
    sta.l !HI
    sep #$20
    lda.b #!OB>>16
    sta.l $004304
    lda #$01
    sta.l $00420B
    lda #$00
    sta.l !HN
    lda #191
    sta.l !HQ
    lda #$03
    sta.l !HOLD
    rts
.tiles:
    beq .read
    jmp write
.read:
    rep #$10
    ldy.w #!PARKN               ; that many sprites a frame
.one:
    rep #$20
    lda.l !HI
    cmp.w #$0200
    bcs .done
    tax
    sep #$20
    lda.l !OB+1,x
    cmp #$E0
    bcs .next
    phx                         ; its two bits in the high table: x bit 8, size
    rep #$20
    txa
    lsr a
    lsr a
    pha
    lsr a
    lsr a
    tax
    sep #$20
    lda.l !OB+$200,x
    sta.l !HS
    rep #$20
    pla
    and.w #$0003
    tax
    sep #$20
    lda.l !HS
-   dex
    bmi +
    lsr a
    lsr a
    bra -
+   plx
    lsr a
    bcc +
    pha
    lda.l !OB,x                 ; (x = -256: SB5's hidden ones)
    beq .hid
    pla
+   lsr a
    jsr aside
    dey
    bne .next
    jsr .step
    sep #$10
    rts
.hid:
    pla
    lda #$F0
    sta.l !OB+1,x
.next:
    jsr .step
    bra .one
.done:
    sep #$30
    lda #$04
    sta.l !HOLD
    rts
.step:
    rep #$20
    lda.l !HI
    clc
    adc.w #$0004
    sta.l !HI
    tax
    sep #$20
    rts

; sprite X (carry: 16x16): its tiles into !TB, its tile number changed (M 8-bit, X/Y 16-bit; keeps X, Y)
aside:
    phy
    php
    rep #$20
    lda.l !OB+2,x               ; its tile -> VRAM word $6000 + 16 * tile (9 bits)
    and.w #$01FF
    asl a
    asl a
    asl a
    asl a
    ora.w #$6000
    sta.l !HV
    lda.w #$0000
    plp
    sep #$20
    bcc .small
    lda.l !HN
    cmp #$30
    bcc ++
    jmp .full
++  pha
    inc a
    sta.l !HN
    pla
    asl a
    asl a
    sec
    bra +
.small:
    lda.l !HQ
    pha
    dec a
    sta.l !HQ
    pla
    clc
+   php
    rep #$20
    and.w #$00FF                ; quarter q: cell q >> 2 = row, column; its tile = the row's + 2 * column + (q & 1) + 16 * (q >> 1 & 1)
    sta.l !HD
    lsr a
    lsr a
    and.w #$0007
    asl a
    sta.l !HS
    lda.l !HD
    and.w #$0001
    ora.l !HS
    sta.l !HS
    lda.l !HD
    and.w #$0002
    asl a
    asl a
    asl a
    ora.l !HS
    sta.l !HS                   ; tile in the row
    lda.l !HD
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    asl a
    phx
    tax
    lda.w rows,x                ; the row's first tile
    clc
    adc.l !HS
    sta.l !HD
    txa                         ; its place in !TB: $400 a row, 32 a tile
    xba
    asl a                       ; (x = 2 * row)
    sta.l !HV+4
    lda.l !HS
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !HV+4
    adc.w #!TB
    sta.l !HS
    plx
    lda.l !OB+2,x
    and.w #$FE00
    ora.l !HD
    sta.l !OB+2,x
    plp
    sep #$20
    lda #$80
    sta.l $002115
    lda #$81                    ; B -> A, two registers
    sta.l $004300
    lda #$39
    sta.l $004301
    lda.b #!TB>>16
    sta.l $004304
    rep #$20
    bcs .big
    lda.w #$0020
    jsr .dma
    bra .end
.big:
    lda.w #$0040
    jsr .dma
    lda.l !HV
    clc
    adc.w #$0100
    sta.l !HV
    lda.l !HS
    clc
    adc.w #$0200
    sta.l !HS
    lda.w #$0040
    jsr .dma
.end:
    sep #$20
    ply
    rts
.full:
    sep #$20
    lda #$F0
    sta.l !OB+1,x
    ply
    rts
.dma:
    sta.l $004305
    lda.l !HV
    sta.l $002116
    lda.l $002139               ; (the prefetch)
    lda.l !HS
    sta.l $004302
    sep #$20
    lda #$01
    sta.l $00420B
    rep #$20
    rts

write:                          ; row (!HOLD - 4) of !TB, two a frame; after the last, the OAM
    sec
    sbc #$04
    asl a
    tax
    jsr .row
    inx
    inx
    jsr .row
    lda.l !HOLD
    inc a
    inc a
    cmp #$0A
    bcc +
    lda #$00
    sta.l $002102
    sta.l $002103
    sta.l $004300
    lda #$04
    sta.l $004301
    rep #$20
    lda.w #!OB
    sta.l $004302
    lda.w #$0220
    sta.l $004305
    sep #$20
    lda.b #!OB>>16
    sta.l $004304
    lda #$01
    sta.l $00420B
    lda #$80
+   sta.l !HOLD
    rts
.row:
    lda #$80
    sta.l $002115
    lda #$01
    sta.l $004300
    lda #$18
    sta.l $004301
    lda.b #!TB>>16
    sta.l $004304
    rep #$20
    lda.w rows,x
    asl a
    asl a
    asl a
    asl a
    ora.w #$6000
    sta.l $002116
    txa
    xba
    asl a
    clc
    adc.w #!TB
    sta.l $004302
    lda.w #$0400
    sta.l $004305
    sep #$20
    lda #$01
    sta.l $00420B
    rts
rows:                           ; OBJ tiles a stage load does not write (2 rows of 8x8 tiles each = 8 cells)
    dw $00C0, $0140, $0180, $01A0, $01C0, $01E0

; $C0:0642: forced blank
hold_blank:
    lda.l !HOLD
    bne +
    lda #$80
    sta.w $0300
+   rtl

; $C1:084B, the fade-out task: A = the brightness (0: it ends)
hold_out:
    lda.l !HOLD
    beq +
    lda #$00
    rtl
+   lda.w $0300
    and #$0F
    rtl

; $C1:0838, the fade-in task's start: held, the new stage shows at once
hold_in:
    jsr fight_start
    lda.l !HOLD
    bne +
    stz.w $0300
    rtl
+   lda #$00
    sta.l !HOLD
    lda #$0F
    sta.w $0300
    pla
    pla
    pla
    jml $C10866

; $C0:31C9: a mode's PPU registers set up again, blank. Carry = held: kept (the fight's are the Hall's)
hold_mode:
    lda #$00
    sta.l !DF
    sta.l !FP
    sta.l !MUS
    lda.w $1031
    cmp #$31
    beq .fight
    cmp #$6C
    bne .mode
.fight:
    lda #$01
    sta.l !FP
.mode:
    lda.l !HOLD
    beq +
    lda #$01
    jsl $C007B8
    sep #$31
    rtl
+   clc
    rtl
hold_mode2:                     ; (SB5's own, moved from $C0:31D0)
    stz.w $0372
    stz.w $0305
    stz.w $0318
    stz.w $0303
    stz.w $031D
    stz.w $031E
    stz.w $0323
    stz.w $0324
    rtl

; $C5:39D3: the maps cleared
hold_clear:
    lda.l !HOLD
    bne +
    jml $C0064C
+   jml $C00607

; $C0:1B86, the LZ decoder's output to VRAM word $AE, $AB bytes ($C0:30F6 = the next byte): held: the field's tiles
; ($1000-$5FFF) are there, the others go through the queue, $400 bytes a frame
hold_lz:
    lda.l !HOLD
    bne .held
    lda.w $0300
    bmi +
    jml $C01B8B
+   jml $C01BC6
.held:
    phx
    lda $AE
    pha
    lda $AF
    pha
    cmp #$10
    bcc .chunk
    cmp #$60
    bcs .chunk
-   jsl $C030F6                 ; (read, not sent)
    rep #$20
    dec $AB
    sep #$20
    bne -
    bra .end
.chunk:
    jsl $C00607
    jsl $C00478
    rep #$20
    lda $AB
    cmp.w #$0400
    bcc +
    lda.w #$0400
+   sta.l !HS
    lsr a
    clc
    adc $AE
    sta $AE
    lda $AB
    sec
    sbc.l !HS
    sta $AB
    sep #$20
-   jsl $C030F6
    pha
    jsl $C030F6
    xba
    pla
    rep #$30
    ldx.w $035B
    sta.l $7E8000,x
    inx                         ; (past the ring's end, as SB5's: the DMA is one piece)
    inx
    stx.w $035B
    lda.l !HS
    dec a
    dec a
    sta.l !HS
    sep #$30
    bne -
    jsl $C004AC
    lda $AB
    ora $AC
    bne .chunk
.end:
    pla
    sta $AF
    pla
    sta $AE
    lda #$FF
    sta $AC
    plx
    jml $C01BC0


; ---- the fight's start (Unity's World3HallStageSevenSequence) ----
; !FP: 0 none, 1 loading, 2 on. !FT counts main-loop passes from the first lit frame. Every block is in $1052 / $7E:2400 as SB5's
; load left it, but the Hall's floor is what it drew (map_draw); pass 1 takes them out of $1052, each comes back as it lands.
; the fight's stage is in the VRAM: its first lit frame is next (M/X 8-bit, a task; keeps nothing)
fight_start:
    lda.l !FP
    bne +
    rts
+   lda #$00
    sta.l !PG
    rep #$20
    lda.w #$0000
    sta.l !FT
    sta.l !NX
    sta.l !FI
    lda.w #!N7
    sta.l !BN
    lda.w #0
    sta.l !B0
    sta.l !DA
    sep #$20
    lda.w $1031
    cmp #$31
    beq +
    rep #$20
    lda.w #!N8
    sta.l !BN
    lda.w #!N7
    sta.l !B0
    lda.w #3*180
    sta.l !DA
    sep #$20
+   lda.l !HOLD                 ; from a black screen: the chip's parts
    bne .held
    lda.w $1031
    cmp #$31
    beq +
    lda #$7F
    bra ++
+   lda #$3F
++  jsl !CHIPSHOW
    jsl $C00607
.held:
    phb                         ; (the sound API wants DB $80)
    lda #$80
    pha
    plb
    lda #$00
    xba
    lda #$06
    jsl $C00CED
    sep #$30
    plb
    lda #$A5
    sta.l !MUS
    lda #$02
    sta.l !FP
    rts

; (pass 2, DB $7E) the falling blocks' OBJ page and palette
lend:
    sep #$30
    lda #$00                    ; an OBJ page no one has ($1D00: $FF), the last ones first
    sta.l !PG
    ldx #$0F
-   lda.w $1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$0D
    bcs -
    rts
+   lda #$7E
    sta.w $1D00,x
    txa
    sta.l !PG
    rep #$30
    ldx.w #!TILES&$FFFF
    jsr page_put
    sep #$30
    ldx #$1E
    rep #$20
-   lda.l !PAL3,x
    sta.l !CG,x
    lda.l pal_blocks,x
    sta.l !PAL3,x
    dex
    dex
    bpl -
    sep #$20
    lda #$01
    sta.w $0351
    rts

page_put:                       ; (M/X 16-bit) $400 bytes from X (this bank) to the lent page, through SB5's VRAM queue
    phx
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0400
    sta.l $7E8002,x
    lda.l !PG
    and.w #$00FF
    xba
    asl a
    ora.w #$6000                ; ($6000 + $200 * page)
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    tay
    txa
    clc
    adc.w #$0406
    and.w #$3FFF
    sta.l $7E0357
    plx
    lda.w #$03FF
    phb
    db $54, $7E, !TILES>>16     ; MVN $7E <- the tiles' bank
    plb
    rts

; $C0:357B, SB5's whole-map draw: 3-7 / 3-8 show the Hall's floor, the blocks come later
map_draw:
    lda.l !FP
    cmp #$01
    beq +
.sb5:
    phy
    phx
    lda.w $1B7E
    jml $C03580
+   lda $95
    pha
    lda $94
    pha
    lda $93
    pha
    lda.b #!FLOOR
    sta $93
    lda.b #!FLOOR>>8
    sta $94
    lda.b #!FLOOR>>16
    sta $95
    jsl .sb5
    pla
    sta $93
    pla
    sta $94
    pla
    sta $95
    rtl

; from world1's intro_pads (main loop, after the pad reader, M/X 8-bit): carry = the start is on, A = 1 / Z clear: stand facing up
fight_pads:
    lda.l !FP
    bne +
    clc
    rtl
+   ldx #$04
-   stz $2C,x
    stz $31,x
    stz $36,x
    stz $3B,x
    stz $40,x
    dex
    bpl -
    lda.w $1031                 ; the Pretty Bomber is not there yet
    cmp #$31
    bne .two
    rep #$20
    lda.l !FT
    cmp.w #!END0+!GROW
    sep #$20
    bcs .two
    lda.l $7E17FA+4
    bmi .two
    tax
    lda #$FE
    sta.l $7E085F,x
.two:
    lda.l !FP
    cmp #$02
    beq +
    lda #$01
    sec
    rtl
+   jsr dance_now
    lda.l !DP
    bmi .up
    ldx #$03
-   sta $31,x
    sta $3B,x
    dex
    bpl -
    lda #$00
    sec
    rtl
.up:
    lda #$01
    sec
    rtl

; !DX / !DY / !DP for !FT (M/X 8-bit)
dance_now:
    rep #$30
    lda.l !FT
    sec
    sbc.w #!DROP0
    bcs +
    lda.w #$0000
+   cmp.w #180
    bcc +
    lda.w #179
+   sta.l !DX
    asl a
    clc
    adc.l !DX
    adc.l !DA
    tax
    lda.l dance,x
    and.w #$00FF
    cmp.w #$0080
    bcc +
    ora.w #$FF00
+   sta.l !DX
    lda.l dance+1,x
    and.w #$00FF
    sta.l !DY
    lda.l dance+2,x
    sep #$30
    sta.l !DP
    rts

; JSL from $C0:0B5D (main loop, the OAM builder and the older hooks): the seats' places, then the blocks after the last sprite
fight_oam:
    lda.l !FP
    bne +
    lda.l !DF
    beq .old
    jsl !OAM
    jmp defeat
.old:
    jml !OAM
+   php
    sep #$30
    phb
    lda #$7E
    pha
    plb
    jsr seats
    plb
    jsl !OAM
    sep #$30
    phb
    lda #$7E
    pha
    plb
    lda.l !FP
    cmp #$02
    bne .out
    rep #$20
    lda.l !FT
    inc a
    sta.l !FT
    cmp.w #$0001
    bne +
    jsr blocks_out
    bra ++
+   sep #$20                    ; (SB5 shares the pages out some 24 passes after the picture is lit)
    lda.l !PG
    bne ++
    jsr lend
++  sep #$30
    jsr blocks
    sep #$30
    lda.w $1031
    cmp #$31
    bne .venus
    rep #$20
    lda.l !FT
    cmp.w #!END0
    bcc .out
    cmp.w #!END7
    bcs .over
    jsr magic
    bra .out
.venus:
    rep #$20
    lda.l !FT
    cmp.w #!END0-!SJINGLE       ; 3-8: the Venus comes down when everything is (her wait counts from $7F:FB04)
    bne +
    sep #$20
    lda #$01
    sta.l $7FFB04
    rep #$20
+   lda.l !FT
    cmp.w #!END0
    bcc .out
.over:
    jsr fight_over
.out:
    plb
    plp
    rtl

fight_over:
    sep #$30
    lda #$00
    sta.l !FP
    lda.l !PG
    beq .rts
    tax
    lda.w $1D00,x
    cmp #$7E
    bne +
    lda #$FF
    sta.w $1D00,x
+   rep #$20                    ; palette 3, unless somebody has written it since
    ldx #$1E
-   lda.l !PAL3,x
    cmp.l pal_last,x
    bne +
    dex
    dex
    bpl -
    ldx #$1E
-   lda.l !CG,x
    sta.l !PAL3,x
    dex
    dex
    bpl -
    sep #$20
    lda #$01
    sta.w $0351
+   sep #$20
.rts:
    rts

; the seats stand / dance where Unity's do: their spawn cell + the dance (DB $7E, M/X 8-bit)
seats:
    jsr dance_now
    ldx #$03
.seat:
    lda.w $15A2,x
    ora.w $17FA,x
    bpl +
    jmp .next
+   lda.w $17FA,x
    tay
    stz $B5
    stz $B6
    lda.w $4E8D,x
    sta $B7
    stz $B8
    lda.w $4EA5,x
    sta $B9
    stz $BA
    rep #$20
    lda.l !DX
    cpx #$02                    ; (P3 / P4: not into the soft blocks beside them)
    bcc .go
    beq +
    cmp.w #$0000
    bmi .go
    bra .zero
+   cmp.w #$0000
    bpl .go
.zero:
    lda.w #$0000
.go:
    sta $B5
    lda $B7
    asl a
    asl a
    asl a
    asl a
    clc
    adc $B5
    sec
    sbc.w $1D3B
    sta $B7
    lda $B9
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !DY
    sec
    sbc.w $1D3D
    sta $B9
    lda $B7
    sec
    sbc.w $055F,y
    sta $B5                     ; how far it is moved: its Louie as well
    lda $B7
    sta.w $055F,y
    lda $B9
    pha
    sec
    sbc.w $05BF,y
    sta $B7
    pla
    sta.w $05BF,y
    sep #$20
    lda.w $1782,x
    bpl .next
    txa
    clc
    adc.w $0128
    phx
    tax
    lda.w $17FA,x
    plx
    cmp #$FF
    beq .next
    tay
    rep #$20
    lda.w $055F,y
    clc
    adc $B5
    sta.w $055F,y
    lda.w $05BF,y
    clc
    adc $B7
    sta.w $05BF,y
    sep #$20
.next:
    dex
    bmi +
    jmp .seat
+   rts

blocks_out:                     ; (pass 1; DB $7E) the blocks out of the collision map
    rep #$30
    lda.w #$0000
    sta.l !T0
.one:
    lda.l !T0
    clc
    adc.l !B0
    tax
    lda.l ecell,x
    and.w #$00FF
    tay
    lda.l !T0
    tax
    sep #$20
    lda.w $1052,y
    sta.l !CV,x
    lda #$00
    sta.w $1052,y
    rep #$20
    inx
    txa
    sta.l !T0
    cmp.l !BN
    bcc .one
    rts

; the blocks in the air and the ones just down (DB $7E)
blocks:
    rep #$30
    lda.w $1031                 ; 3-8's ten diagonals land every 15 frames, 3-7's twenty every 7: a thud between two of them
    and.w #$00FF                ; gives both the same sound
    cmp.w #$006C
    bne .new
    lda.l !FT
    sec
    sbc.w #!DROP0+!FALL+8
    cmp.w #9*15
    bcs .new
-   sec
    sbc.w #15
    bcs -
    cmp.w #-15
    bne .new
    sep #$20
    lda.l $7E018C
    bne +
    lda #!THUD
    sta.l $7E018C
+   rep #$20
.new:
    lda.l !NX
    cmp.l !BN
    bcs .draw
    clc
    adc.l !B0
    tax
    lda.l etime,x
    and.w #$00FF
    cmp.l !FT
    bcs .draw
    lda.l !NX
    inc a
    sta.l !NX
    bra .new
.draw:
    lda.l !FI
.each:
    cmp.l !NX
    bcc +
    sep #$30
    rts
+   sta.l !T0
    clc
    adc.l !B0
    tax
    lda.l etime,x
    and.w #$00FF
    sta.l !T1
    lda.l !FT
    clc
    sbc.l !T1                   ; its age (0 on its first pass)
    sta.l !AG
    cmp.w #!FALL+!SHAKE
    bcc .on
    lda.l !T0                   ; over (they start in order)
    inc a
    sta.l !FI
    bra .skip
.on:
    lda.l ecell,x
    and.w #$00FF
    sta.l !T1
    lda.l !AG
    cmp.w #!FALL
    bne +
    phx
    jsr land
    plx
+   jsr one
.skip:
    rep #$30
    lda.l !T0
    inc a
    bra .each

land:                           ; block !T0, cell !T1 (M/X 16): in the maps and on the field
    lda.l !T0
    tax
    lda.l !T1
    tay
    sep #$20
    lda.l !CV,x
    sta.w $1052,y
    lda.w $2400,y
    pha
    sep #$10
    tya
    sta $AE
    lda.w $1B7C
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    lda $69                     ; (one thud a frame)
    cmp.l !T2
    beq +
    sta.l !T2
    lda.l $7E018C
    bne +
    lda #!THUD
    sta.l $7E018C
+   rep #$30
    rts

one:                            ; its sprites: X = entry (M/X 16)
    lda.l !PG
    and.w #$00FF
    bne +
    rts
+   asl a
    asl a
    asl a
    asl a
    asl a                       ; the page's first tile
    ora.w #$2600                ; (priority 2, palette 3)
    sta $C3
    lda.l ekind,x
    and.w #$0002                ; (0 hard, 2 soft: tiles 0 / 2)
    sta $B9
    lda.l !T1
    and.w #$000F
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #!OFX
    sta $B5                     ; x
    lda.l !T1
    and.w #$00F0
    clc
    adc.w #!OFY
    sta $B7                     ; y on the ground
    lda.l !AG
    cmp.w #!FALL
    bcc .fall
    bit.w #$0002                ; down: Unity's shake, a pixel each way
    bne +
    inc $B5
    bra .block
+   dec $B5
    bra .block
.fall:
    lda.l !T1                   ; its height: 45 bytes a row
    and.w #$00F0
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda.l rowy,x
    and.w #$00FF
    sta $BB
    lda.w #$0000
-   dex
    bmi +
    clc
    adc.w #!FALL
    bra -
+   clc
    adc.l !AG
    tax
    lda.l ytab,x
    and.w #$00FF
    cmp.w #$00F0
    beq .shadow
    pha
    lda $B7
    sta $BD
    pla
    sta $B7
    lda $B9
    jsr spr
    lda $BD
    sta $B7
.shadow:
    lda.l !AG                   ; under it, growing
    ldx.w #4
    cmp.w #15
    bcc +
    inx
    inx
    cmp.w #30
    bcc +
    inx
    inx
+   txa
    jmp spr
.block:
    lda $B9
    jmp spr

; a 16 x 16 sprite at $B5, $B7: tile A of the page (attributes in $C3); M/X 16-bit, DB $7E; keeps X
spr:
    ora $C3
    sta $C1
    phx
    sep #$20
    lda $57
    cmp #$02
    bcc .no
    lda #$80
    sec
    sbc $57
    dec $57
    rep #$20
    and.w #$00FF
    pha
    asl a
    asl a
    tay
    sep #$20
    lda $B5
    sta.w $08BF,y
    lda $B7
    sta.w $08C0,y
    rep #$20
    lda $C1
    sta.w $08C1,y
    pla
    pha
    lsr a
    lsr a
    tay
    pla
    and.w #$0003
    tax
    sep #$20
    lda.w $0ABF,y
    and.l .mask,x
    ora.l .size,x
    sta.w $0ABF,y
.no:
    rep #$20
    plx
    rts
.mask:
    db $FC,$F3,$CF,$3F
.size:
    db $02,$08,$20,$80

; 3-7: Unity's PrettyBomberMagicEffect at the boss's cell (M 16, X 8, DB $7E)
magic:
    rep #$30
    lda.l !FT
    sec
    sbc.w #!END0
    sta.l !T1
    cmp.w #3                    ; (the last block off the screen)
    bcc .rts2
    bne .shown
    lda.w #$0000                ; the page: its pictures now, the palette
    sep #$20
    lda.l !PG
    beq +
    rep #$30
    ldx.w #!TILES2&$FFFF
    jsr page_put
+   rep #$30
    ldx.w #$001E
-   lda.l pal_last,x
    sta.l !PAL3,x
    dex
    dex
    bpl -
    sep #$20
    lda #$01
    sta.w $0351
    rep #$20
.rts2:
    rts
.shown:
    cmp.w #!GROW
    bne +
    sep #$30                    ; she is there
    lda.w $17FA+4
    bmi ++
    tax
    stz.w $085F,x
++  lda #!MAGICSFX
    sta.w $018C
    rep #$30
+   lda.l !T1
    cmp.w #5
    bcc .rts                    ; (its tiles on their way)
    cmp.w #3*!GROW
    bcs .rts
    tax
    sep #$20
    lda.l magic_pic,x
    rep #$20
    and.w #$00FF
    pha
    lda.l !T1
    cmp.w #!GROW
    bcc +
    cmp.w #2*!GROW
    bcs +
    jsr rise
+   sep #$20
    lda.l !PG
    beq .none
    rep #$20
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    ora.w #$2600
    sta $C3
    lda.w #!MAGICX
    sta $B5
    lda.w #!MAGICY
    sta $B7
    pla
    pha
    jsr spr
    lda.w #!MAGICX+16
    sta $B5
    pla
    inc a
    inc a
    jmp spr
.none:
    rep #$20
    pla
.rts:
    rts

rise:                           ; her sprites come up out of it: moved down, the ones under its line not drawn
    sep #$30
    lda.w $17FA+4
    bmi .no
    tay
    lda.w $06DF,y               ; (her colors: slot << 1)
    asl a
    and #$0E
    sta $BB
    rep #$10
    ldx.w #$0000
-   lda.w $08C2,x
    and #$0E
    cmp $BB
    bne .next
    lda.w $08C0,x
    cmp #$E0
    bcs .next
    phx
    rep #$20
    lda.l !T1
    tax
    sep #$20
    lda.l magic_dy-!GROW,x
    plx
    clc
    adc.w $08C0,x
    cmp #!MAGICF
    bcc +
    lda #$F0
+   sta.w $08C0,x
.next:
    inx
    inx
    inx
    inx
    cpx.w #$0200
    bne -
.no:
    rep #$30
    rts

; $C4:36D2 (JML): the death task's frames, X = the seat (M/X 8-bit). 3-7's Pretty Bomber: her pose on the floor (the 5th) stays
; until `defeat` is through.
die_hold:
    cpx #$04
    bne .sb5
    lda.l $7E1031
    cmp #$31
    bne .sb5
    lda.l !DF
    beq .fall
    cmp #$09
    beq .over
    jml $C43733
.over:
    jml $C436D7
.fall:
    lda $164A,x
    cmp #!LIE
    bne .sb5
    phy
    ldy $17FA,x
    bmi +
    lda #$FF
    sta $07A0,y                 ; that picture for ever
+   ply
    lda #$01
    sta.l !DF
    lda #$00
    sta.l !DT
    sta.l !DT+1
    sta.l !PG
    dec a
    sta.l !DN
    jml $C43733
.sb5:
    dec $164A,x
    beq +
    jml $C43733
+   jml $C436D7

; after the OAM builder (main loop): Unity's end of 3-7. Nobody is hit meanwhile (asm/world2.asm w26_guard).
defeat:
    php
    sep #$30
    phb
    phd
    lda #$7E
    pha
    plb
    pea $0000
    pld
    lda.w $1031
    cmp #$31
    bne .off
    lda.w $1D1D                 ; (the pause)
    bne .out
    lda.w $1D1E                 ; (a game over)
    and #$06
    bne .out
    rep #$20
    lda.l !DT
    inc a
    sta.l !DT
    sep #$20
    lda.l !DF
    cmp #$01
    bne +
    jsr .magic
    bra .out
+   cmp #$02
    bne +
    jmp .item
+   cmp #$03
    bne +
    jmp .wait
+   cmp #$04
    bne +
    jmp .last
+   cmp #$09
    beq .out
    jmp .end
.off:
    lda #$00
    sta.l !DF
.out:
    sep #$30
    pld
    plb
    plp
    rtl

.magic:
    rep #$20
    lda.l !DT
    cmp.w #!LAY
    bcs +
    sep #$20
    rts
+   sep #$20
    bne .shown
    ldx #$0F                    ; an OBJ page no one has, its pictures in her own colors
-   lda.w $1D00,x
    cmp #$FF
    beq .page
    dex
    bne -
    bra .cell
.page:
    lda #$7E
    sta.w $1D00,x
    txa
    sta.l !PG
    rep #$30
    ldx.w #!TILES3&$FFFF
    jsr page_put
    sep #$30
.cell:
    lda.w $16AA+4
    sta.l !DC
    and #$F0
    clc
    adc #!OFY+10
    sta.l !LY
    lda #!MAGICSFX
    sta.w $018C
    rts
.shown:
    rep #$20
    lda.l !DT
    sec
    sbc.w #!LAY+4
    sep #$20
    bcs +
    rts
+   sta.l !T0                   ; 0.. : grows 30, 30, she sinks 30
    cmp #90
    bcc +
    lda #$02
    sta.l !DF
    lda #$00
    sta.l !DT
    sta.l !DT+1
    lda.l !PG
    beq .gone
    tax
    lda #$FF
    sta.w $1D00,x
    lda #$00
    sta.l !PG
.gone:
    lda.w $17FA+4               ; nothing of her any more
    bmi ++
    tax
    lda #$FE                    ; (the builder takes 1 off: odd = not drawn)
    sta.w $085F,x
++  rts
+   ldx #$00                    ; the picture
    cmp #30
    bcs +
    tax
    bra ++
+   and #$07
    clc
    adc #30
    tax
++  lda.l magic_pic,x
    pha
    lda.l !T0
    cmp #60
    bcc +
    sbc #60                     ; magic_dy backwards
    eor #$FF
    sec
    adc #29
    sta.l !DN
    jsr sink
+   lda.l !PG
    bne +
    pla
    rts
+   rep #$30
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    ora.w #$2000
    sta $C3
    lda.w $17FA+4               ; her colors
    and.w #$00FF
    tax
    lda.w $06DF,x
    and.w #$0007
    xba
    asl a
    ora $C3
    sta $C3
    lda.l !DC
    and.w #$000F
    asl a
    asl a
    asl a
    asl a
    sta $B5
    lda.l !LY
    and.w #$00FF
    sec
    sbc.w #5
    sta $B7
    sep #$20
    pla
    rep #$20
    and.w #$00FF
    pha
    jsr spr
    lda $B5
    clc
    adc.w #16
    sta $B5
    pla
    inc a
    inc a
    jsr spr
    sep #$30
    rts

.item:                          ; her search bomb on her cell
    jsr .gone
    lda.l !DC
    sta $AE
    phb
    lda #$80
    pha
    plb
    lda #!SEARCH
    jsl $C54557
    sep #$30
    plb
    lda #$03
    bra .next

.wait:                          ; 3 s at most while it is there
    jsr .gone
    rep #$20
    lda.l !DT
    cmp.w #180
    sep #$20
    bcs +
    lda.l !DC
    tax
    lda.w $1152,x
    bmi .rts
+   lda #$04
.next:
    sta.l !DF
    lda #$00
    sta.l !DT
    sta.l !DT+1
.rts:
    jmp .out

.last:
    jsr .gone
    lda.l !DT
    cmp #60
    bcc .rts
    phb                         ; SB5's boss victory (asm/world1.asm victory_load)
    lda #$80
    pha
    plb
    lda #$00
    xba
    lda #$0F
    jsl $C00CED
    sep #$30
    jsl $C020A1                 ; SB5's stage end in a task of its own
    dl win
    db $60
    sep #$30
    plb
    lda #$09
    bra .next
.end:
    jmp .out

win:
    sep #$30
    jml $C502AB

; her sprites under her magic's line not drawn, the rest magic_dy[!DN] lower (`rise`'s loop; M/X 8-bit, DB $7E)
sink:
    lda.w $17FA+4
    bmi .no
    tay
    lda.w $06DF,y
    asl a
    and #$0E
    sta $BB
    lda.l !DN
    tax
    lda.l magic_dy,x
    sta $BD
    lda.l !LY
    sta $BE
    rep #$10
    ldx.w #$0000
-   lda.w $08C2,x
    and #$0E
    cmp $BB
    bne .next
    lda.w $08C0,x
    cmp #$E0
    bcs .next
    clc
    adc $BD
    cmp $BE
    bcc +
    lda #$F0
+   sta.w $08C0,x
.next:
    inx
    inx
    inx
    inx
    cpx.w #$0200
    bne -
    sep #$10
.no:
    rts

; $C4:01A4 (JSL, A = the frame clock, X = seat; M/X 8-bit, DB $80): zero = that computer player thinks this frame: one
; frame in 8 each; 3-7's Pretty Bomber one in 4, always after the nearest player (SB5's AI changes its target by turns)
think:
    cpx #$04
    bne .sb5
    pha
    lda.l $7E1031
    cmp #$31
    beq .pretty
    pla
.sb5:
    and #$07
    sta $9F
    cpx $9F
    rtl
.pretty:
    phy
    lda #$FF                    ; always after the nearest player (SB5's AI changes its target by turns)
    sta $9F
    ldx #$03
-   lda $15A2,x
    bmi .next
    lda $182A,x
    sec
    sbc $182A+4
    bcs +
    eor #$FF
    inc a
+   sta $AE
    lda $1872,x
    sec
    sbc $1872+4
    bcs +
    eor #$FF
    inc a
+   clc
    adc $AE
    bcc +
    lda #$FE
+   cmp $9F
    bcs .next
    sta $9F
    txa
    sta $0FD9+4
.next:
    dex
    bpl -
    ply
    ldx #$04
    lda $1003+4                 ; and every 2nd thought (SB5's AI: every 4th) looks for a bomb to drop, the others walk
    ora #$02
    sta $1003+4
    pla
    and #$03
    rtl

; $C5:02CE (JSL): carry = the boss victory (sound $22): SB5's stages $67-$70 and 3-7
boss_win:
    lda $102F
    cmp #$31
    beq .yes
    cmp #$67
    bcc .no
    cmp #$71
    bcs .no
.yes:
    sec
    rtl
.no:
    clc
    rtl

incsrc !TABLES

print "SYM die_hold ", hex(die_hold)
print "SYM think ", hex(think)
print "SYM boss_win ", hex(boss_win)

print "SYM hold_nmi ", hex(hold_nmi)
print "SYM hold_blank ", hex(hold_blank)
print "SYM hold_out ", hex(hold_out)
print "SYM hold_in ", hex(hold_in)
print "SYM hold_mode ", hex(hold_mode)
print "SYM hold_mode2 ", hex(hold_mode2)
print "SYM hold_clear ", hex(hold_clear)
print "SYM hold_lz ", hex(hold_lz)
print "SYM map_draw ", hex(map_draw)
print "SYM fight_pads ", hex(fight_pads)
print "SYM fight_oam ", hex(fight_oam)
print "SYM end ", hex(end)
end:
