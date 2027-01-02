; World 3's stages from 3-3 on (asm/w3stage.asm, !KIND = 2, included once per stage): their gimmicks, chosen by the
; defines of tools/sb6/features/world3.py ROOM3 (gim_defs). gim_start: from w3s_start (M/X 8-bit); gim_map: once the map is
; in (w3s_task); gim_oam: every main loop
; pass after SB5's OAM builder, on this stage only (M/X 8-bit, P pushed by w3s_oam).
;
; !CONV: SB5's conveyors (its pyramid / factory stages' FF 80 n, $C5:5C9D: $1BB2[cell] = way 1 right, 2 down, 3 left, 4 up,
;   $0F64 = 1, $8F = $2813) on our own cells: 3-4's quicksand (Unity's BattleMode5ConveyorController, one speed).

!PSD = $7FE140                  ; 4: the way forced (pad bits: 1 right, 2 left, 4 down, 8 up; 0 none)
!PSN = $7FE144                  ; 4: cells left ($FF: until shut)
!PSC = $7FE148                  ; 4: the seat's cell last frame
!PSX = $7FE14C                  ; 4: its x + y last frame (stuck: the same)
!PST = $7FE150                  ; 4: frames stuck
!PSK = $7FE155                  ; (scratch) its cell

gim_start:                      ; (also the enemies' arrays, asm/w3en.asm: $7F:E160-$7F:E1AF, the sand / snow's and the igloos', to $E1CB)
    lda #$00
    tax
-   sta.l !PSD,x
    inx
    cpx #$91
    bne -
    rts

gim_map:                        ; (from w3s_task, once the map is in: SB5 builds $1052 / $1152 / $1BB2 before)
if !GEYS
    ldx #$00                    ; 3-3's geysers: SB5's springs ($1152 bit $20: $C5:616C throws a bomber stepping on one)
-   lda.l geys,x
    cmp #$FF
    beq +
    phx
    tax
    lda.l $7E1152,x
    ora #$20
    sta.l $7E1152,x
    plx
    inx
    bra -
+   jsl $C56164                 ; (SB5's FF 83: the springs' task, $C5:616C, every seat: asm/coop.asm)
    sep #$30
endif
if !CONV
    ldx #$00
-   lda.l conv,x
    cmp #$FF
    beq +
    phx
    pha
    lda.l conv+1,x
    plx
    sta.l $7E1BB2,x
    plx
    inx
    inx
    bra -
+   lda #$01
    sta.l $7E0F64
    rep #$20
    lda.w #$2813
    sta $8F
    sep #$20
endif
    rts

gim_oam:
if !IGLU
    jsr iglu_tick
endif
if !ELEC
    jsr elec_tick
endif
    rts

if !ELEC
; ---- 3-6's electricity (Unity's Stage36RoomOneElectricityController; tools/sb6/features/world3.py elec_defs): one pair of
; conductors at a time, 3-7 s apart: its 8 OBJ tile pairs into a free OBJ page (2 a frame), both conductors lit every other
; 6 frames for 60 frames, then the lightning (2 pictures, 6 frames each) 120 frames on the cell between them, every seat there
; hit ($15A2 bit 6, as SB5's mine cart); OAM 124 (lightning), 125-126 (conductors), OBJ palette 0; the page freed after
!ELS = $7FE1C2                  ; 0 to arm, 4 waiting, 1 its tiles going, 2 blinking, 3 lightning
!ELW = $7FE1C3                  ; which pair
!ELP = $7FE1C4                  ; its OBJ page
!ELU = $7FE1C5                  ; tile pairs sent (8)
!ELF = $7FE1C6                  ; (word) frames
!ELQ = $7FE1C8                  ; (word) scratch
!ELE = $7FE1CA                  ; (word) scratch
!ELO = 124

elec_tick:                      ; (M/X 8-bit, DB any)
    lda.l $7E1D1D
    bne .out
    lda.l !STEP
    beq .out
    lda.l !ELS
    beq .arm
    cmp #$05
    beq .out                    ; (5: over, the room open)
    cmp #$04
    beq .wait
    cmp #$01
    beq .send
    jmp el_show
.out:
    rts
.arm:
    jsl $C01DC4                 ; 180 + 0-255 frames
    rep #$20
    and.w #$00FF
    clc
    adc.w #180
    sta.l !ELF
    sep #$20
    lda #$04
    sta.l !ELS
    rts
.wait:
    rep #$20
    lda.l !ELF
    dec a
    sta.l !ELF
    sep #$20
    bne .out
    ldx #$0F                    ; a free OBJ page (none: try again next frame)
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$05
    bcs -
    rep #$20
    lda.w #$0001
    sta.l !ELF
    sep #$20
    rts
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !ELP
    if !GEYS == 0
    jsl $C01DC4
    and #$03
    cmp #!ELN
    bcc +
    sbc #!ELN
+   sta.l !ELW
    endif
    lda #$00
    sta.l !ELU
    lda #$01
    sta.l !ELS
    rts
.send:
    jsr el_pair
    jsr el_pair
    lda.l !ELU
    cmp #$08
    bcc +
    rep #$20
    lda.w #$0000
    sta.l !ELF
    sep #$20
    lda #$02
    sta.l !ELS
+   rts

el_pair:                        ; tile pair !ELU of its 8 into SB5's VRAM queue (as ig_pair)
    rep #$30
    lda.l !ELP
    and.w #$00FF
    xba
    asl a
    ora.w #$6000
    sta.l !ELQ
    lda.l !ELU
    and.w #$00FF
    cmp.w #$0004
    bcc +
    adc.w #$0003
+   asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !ELQ
    sta.l !ELQ
    lda.l !ELU
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    tax
    phb
    pea $7E7E
    plb
    plb
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.w #$0040
    sta.w $8002,y
    lda.l !ELQ
    sta.w $8004,y
    lda.w #$0020
    sta.l !ELQ
-   lda.l (!ELBANK<<16)+!ELTILES,x
    sta.w $8006,y
    inx
    inx
    iny
    iny
    lda.l !ELQ
    dec a
    sta.l !ELQ
    bne -
    lda.w $0357
    clc
    adc.w #6+$40
    and.w #$3FFF
    sta.w $0357
    plb
    sep #$30
    lda.l !ELU
    inc a
    sta.l !ELU
    rts

if !GEYS
    incsrc "ocean.asm"
else
el_show:                        ; states 2 (60 frames: the conductors lit every other 6) and 3 (120: the lightning, seats hit)
    rep #$20
    lda.l !ELF
    inc a
    sta.l !ELF
    sep #$20
    lda.l !ELS
    cmp #$02
    beq .blink
    lda.l !ELF
    cmp #120
    bcs +
    jmp .bolt
+   lda #$00                    ; over: its page free, the sprites gone, armed again
    sta.l !ELS
    lda.l !ELP
    tax
    lda #$FF
    sta.l $7E1D00,x
    jmp el_hide
.blink:
    lda.l !ELF
    cmp #60
    bcc +
    lda #$03                    ; the lightning (silent: SB5's barrier sound, group 2 $62, is not in this stage's sound RAM, and
    sta.l !ELS                  ; asking for it hung the SPC)
    lda #$00
    sta.l !ELF
    jmp el_hide
+   lda.l !ELF                  ; (frames 0-5 lit, 6-11 not, ...)
    ldx #$00
-   cmp #12
    bcc +
    sbc #12
    bra -
+   cmp #6
    bcc +
    jmp el_hide
+   lda #$04                    ; tile 4 of the page: the lit conductor
    jsr el_base
    lda.l !ELW
    asl a
    adc.l !ELW
    tax                         ; elx: [lightning x, left x, right x] a pair
    lda.l elx+1,x
    sta.l $7E08BF+4*(!ELO+1)
    lda.l elx+2,x
    sta.l $7E08BF+4*(!ELO+2)
    lda.l !ELW
    tax
    lda.l ely,x
    sta.l $7E08C0+4*(!ELO+1)
    sta.l $7E08C0+4*(!ELO+2)
    lda.l !ELE
    sta.l $7E08C1+4*(!ELO+1)
    sta.l $7E08C1+4*(!ELO+2)
    lda.l !ELE+1
    sta.l $7E08C2+4*(!ELO+1)
    sta.l $7E08C2+4*(!ELO+2)
    lda #$E0
    sta.l $7E08C0+4*!ELO
    lda #$2A
    sta.l $7E0ABF+(!ELO/4)
    rts
.bolt:
    lda.l !ELW                  ; every seat on its cell hit
    tax
    lda.l elhit,x
    sta.l !ELQ
    ldx #$03
-   lda.l $7E17FA,x
    bmi +
    lda.l $7E15A2,x
    and #$84                    ; (dead; its shield)
    bne +
    lda.l $7E16AA,x
    cmp.l !ELQ
    bne +
    lda.l $7E15A2,x
    ora #$40
    sta.l $7E15A2,x
+   dex
    bpl -
    lda.l !ELF                  ; picture 1 (tile 0) or 2 (tile 2), 6 frames each
    ldx #$00
-   cmp #12
    bcc +
    sbc #12
    bra -
+   cmp #6
    lda #$00
    bcc +
    lda #$02
+   jsr el_base
    lda.l !ELW
    asl a
    adc.l !ELW
    tax
    lda.l elx,x
    sta.l $7E08BF+4*!ELO
    lda.l !ELW
    tax
    lda.l ely,x
    sta.l $7E08C0+4*!ELO
    lda.l !ELE
    sta.l $7E08C1+4*!ELO
    lda.l !ELE+1
    sta.l $7E08C2+4*!ELO
    lda #$E0
    sta.l $7E08C0+4*(!ELO+1)
    sta.l $7E08C0+4*(!ELO+2)
    lda #$2A
    sta.l $7E0ABF+(!ELO/4)
    rts

endif

el_base:                        ; A = tile in the page -> !ELE = its tile number (low), !ELE+1 = attributes (priority 3, palette 0)
    sta.l !ELQ
    lda.l !ELP
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !ELQ
    sta.l !ELE
    lda.l !ELP                  ; (tile bit 8: pages 8-15)
    lsr a
    lsr a
    lsr a
    and #$01
    ora #$30                    ; (priority 3: over a soft block's / the panels' high BG tiles)
    sta.l !ELE+1
    rts

elec_off:                       ; (M/X 8-bit) the Bubble Chip's crash: no more lightning, its OBJ page (if it holds one) free
    lda.l !ELS
    cmp #$01
    bcc +
    cmp #$04
    bcs +
    lda.l !ELP
    tax
    lda #$FF
    sta.l $7E1D00,x
+   lda #$05
    sta.l !ELS
el_hide:
    lda #$E0
    sta.l $7E08C0+4*!ELO
    sta.l $7E08C0+4*(!ELO+1)
    sta.l $7E08C0+4*(!ELO+2)
if !GEYS                        ; (3-3's fish and bubbles: OAM 120-127)
    sta.l $7E08C0+4*120
    sta.l $7E08C0+4*121
    sta.l $7E08C0+4*122
    sta.l $7E08C0+4*123
    sta.l $7E08C0+4*127
endif
    rts

if !GEYS == 0
elhit:  db !ELHIT
elx:    db !ELX
ely:    db !ELY
endif
endif

if !IGLU
; ---- 3-5's igloo roofs (Unity's IgluRoofController): a bomb going off on !IGT's cell (its centre flame, $1052 & 7 = 7) makes
; that igloo's roof jump 8 cells up and back (2 s), then bounce 1 (0.7 s), its landing sound (SFX $61) between the two: its BG1
; cells left with the walls' tops alone (Unity's TopIglu, order 10; kept so by quads / w3s_none: iglu_cell), an OBJ copy (16 tiles in a free OBJ page, OBJ palette 0) drawn in OAM 124-127, first
; of all (iglu_nmi: Unity's order 11, over the bombers); one roof at a time
; (state: !IG* at the top of asm/w3stage.asm)

iglu_tick:                      ; (M/X 8-bit, DB any)
    lda.l $7E1D1D
    bne .out
    lda.l !STEP
    beq .out
    lda.l !IGS
    beq .idle
    cmp #$01
    bne +
    jmp .send
+   lda.l !IGW
    cmp #$02
    beq +
    jmp iglu_fly
+   jmp sb_roll
.out:
    rts
.idle:
    lda.l !SBS
    cmp #$01
    beq .rest
    bcs .roofs
    lda #$3A                    ; (the scatter is over: the two blocks that hold the ball)
    jsr sb_block
    lda #$3B
    jsr sb_block
    lda #$01
    sta.l !SBS
    bra .roofs
.rest:                          ; none of them left: it rolls, as soon as an OBJ page is free
    lda.l $7E1052+$3A
    ora.l $7E1052+$3B
    and #$30
    bne .roofs
    ldx #$00                    ; the IceTower's and the Pengo's colors, if an OBJ palette still has them (else palette 0)
-   rep #$20
    lda.l $7E2A10+2*!SBN1,x
    cmp.w #!SBC1
    bne +
    lda.l $7E2A10+2*!SBN2,x
    cmp.w #!SBC2
    beq ++
+   sep #$20
    txa
    clc
    adc #$20
    tax
    bne -
++  sep #$20
    txa                         ; (32 x the palette)
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !SBA
    ldy #$02
    bra .go
.roofs:
    ldy #$01
-   tyx
    lda.l igt,x
    tax
    lda.l $7E1052,x
    and #$07
    cmp #$07
    beq .go
    dey
    bpl -
    rts
.go:
    tya
    sta.l !IGW
    ldx #$0F
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$05
    bcs -
    rts
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !IGP
    lda #$00
    sta.l !IGU
    lda #$01
    sta.l !IGS
    rts
.send:
    jsr ig_pair
    jsr ig_pair
    lda.l !IGU
    cmp #$08
    bcc +
    lda #$01                    ; all sent: the BG1 roof away, the OBJ one shown
    jsr ig_draw
    rep #$20
    lda.w #$0000
    sta.l !IGF
    sep #$20
    lda #$02
    sta.l !IGS
+   rts

ig_pair:                        ; tile pair !IGU of its 8 into SB5's VRAM queue (top row: tiles 2j, 2j+1; bottom: 16 + 2(j-4))
    rep #$30
    lda.l !IGP
    and.w #$00FF
    xba
    asl a
    ora.w #$6000
    sta.l !IGQ
    lda.l !IGU
    and.w #$00FF
    cmp.w #$0004
    bcc +
    adc.w #$0003
+   asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !IGQ
    sta.l !IGQ
    lda.l !IGW
    and.w #$00FF
    cmp.w #$0002
    bcc +
    lda.l !SBA
    and.w #$00FF
    cmp.w #$0001
    lda.w #$0002                ; (the ball in palette 0's colors: the set after)
    adc.w #$0000
    eor.w #$0001
+   xba
    asl a
    sta.l !IGE
    lda.l !IGU
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !IGE
    tax
    phb
    pea $7E7E
    plb
    plb
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.w #$0040
    sta.w $8002,y
    lda.l !IGQ
    sta.w $8004,y
    lda.w #$0020
    sta.l !IGQ
-   lda.l (!IGBANK<<16)+!IGTILES,x
    sta.w $8006,y
    inx
    inx
    iny
    iny
    lda.l !IGQ
    dec a
    sta.l !IGQ
    bne -
    lda.w $0357
    clc
    adc.w #6+$40
    and.w #$3FFF
    sta.w $0357
    plb
    sep #$30
    lda.l !IGU
    inc a
    sta.l !IGU
    rts

sb_block:                       ; A = cell: a soft block there
    phb
    pea $8080
    plb
    plb
    tax
    lda $1052,x
    cmp #$30
    beq +
    txa
    inc $0E1F
    jsl $C04383
    sep #$30
+   plb
    rts

; 3-5's snowball (Unity's SnowBallTrap): once the two soft blocks under it are gone it rolls down between columns 10 and 11, 4 cells a
; second, over everything; the floor cells it is on burn meanwhile (a flame's $1052 bit 2, as SB5's own snowball, $C1:52EE): who
; stands there is hit; the core in its way breaks. OBJ: 2 pictures of its left half, mirrored
sb_roll:
    phb
    pea $8080
    plb
    plb
    lda.l !SBS
    cmp #$02
    beq +
    lda #$02
    sta.l !SBS
    rep #$20
    lda.w #$2000
    sta.l !SBY
    sep #$20
+   jsr sb_cool
    rep #$20
    lda.l !SBY
    clc
    adc.w #$0111
    sta.l !SBY
    sep #$20
    lda.l !SBY+1
    cmp #220
    bcc +
    lda #$03                    ; out of the room
    sta.l !SBS
    lda #$00
    sta.l !IGS
    lda.l !IGP
    tax
    lda #$FF
    sta $1D00,x
    lda #$E0
    sta.l $7E08C0+4*!IGO
    sta.l $7E08C4+4*!IGO
    sta.l $7E08C8+4*!IGO
    sta.l $7E08CC+4*!IGO
    plb
    rts
+   clc
    adc #$08
    and #$F0
    cmp #$D0
    bcs .cold
    ora #$0A
    tax
    lda #$00
    sta.l !SBM
    lda $1052,x
    bne +
    lda #$04
    sta $1052,x
    lda #$01
    sta.l !SBM
+   lda $1053,x
    bne +
    lda #$04
    sta $1053,x
    lda.l !SBM
    ora #$02
    sta.l !SBM
+   phx
    ldy #$03                    ; who it meets (Unity's box: 14 x 12 px)
-   lda $182A,y
    sec
    sbc #!SBXM
    bcs +
    eor #$FF
    inc a
+   cmp #14
    bcs ++
    lda $1872,y
    sec
    sbc.l !SBY+1
    bcs +
    eor #$FF
    inc a
+   cmp #12
    bcs ++
    lda $15A2,y
    bit #$84                    ; (dead; its shield)
    bne ++
    ora #$40                    ; hit (SB5's mine cart's way: $C4:2CDA)
    sta $15A2,y
++  dey
    bpl -
    plx
    inx
    cpx #!SBCORE
    bne .cold
    lda $1052,x
    cmp #$30
    bne .cold
    txa
    jsl $C5441D                 ; (SB5's burning soft block: w3s_task sees the core gone)
    sep #$30
.cold:
    lda.l !IGF                  ; its rolling sound (3-2's mine cart's, portal_sfx.ROLL)
    bne +
    lda #$02
    xba
    lda #$59
    jsl $C00CED
    sep #$30
+   lda.l !IGF
    inc a
    cmp #!SBROLL
    bcc +
    lda #$00
+   sta.l !IGF
    lda.l !IGF+1                ; its picture: 6 frames each
    inc a
    cmp #12
    bcc +
    lda #$00
+   sta.l !IGF+1
    ldy #$00
    cmp #$06
    bcc +
    ldy #$04
+   sty $9F
    lda.l !IGP
    asl a
    asl a
    asl a
    asl a
    asl a
    ora $9F
    sta.l $7E08C1+4*!IGO
    sta.l $7E08C5+4*!IGO
    inc a
    inc a
    sta.l $7E08C9+4*!IGO
    sta.l $7E08CD+4*!IGO
    lda.l !IGP
    lsr a
    lsr a
    lsr a
    ora #$20
    ora.l !SBA
    sta.l $7E08C2+4*!IGO
    sta.l $7E08CA+4*!IGO
    ora #$40
    sta.l $7E08C6+4*!IGO
    sta.l $7E08CE+4*!IGO
    lda #!SBX
    sta.l $7E08BF+4*!IGO
    sta.l $7E08C7+4*!IGO
    clc
    adc #$10
    sta.l $7E08C3+4*!IGO
    sta.l $7E08CB+4*!IGO
    lda.l !SBY+1
    clc
    adc #!SBDY
    sta.l $7E08C0+4*!IGO
    sta.l $7E08C4+4*!IGO
    clc
    adc #$10
    sta.l $7E08C8+4*!IGO
    sta.l $7E08CC+4*!IGO
    lda #$AA
    sta.l $7E0ABF+(!IGO/4)
    plb
    rts

sb_cool:                        ; the cells it made burn: floor again (DB $80)
    lda.l !SBY+1
    clc
    adc #$08
    and #$F0
    ora #$0A
    tax
    lda.l !SBM
    lsr a
    bcc +
    pha
    lda $1052,x
    cmp #$04
    bne ++
    stz $1052,x
++  pla
+   lsr a
    bcc +
    lda $1053,x
    cmp #$04
    bne +
    stz $1053,x
+   lda #$00
    sta.l !SBM
    rts

ig_draw:                        ; igloo !IGW's cells on BG1: A = 0 with their roof, 1 without it
    sta.l !IGE
    lda #$01
    jsl $C007B8
    sep #$30
    ldx #$00
    lda.l !IGW
    beq .list
    ldx #igc1-igc0
    cmp #$01
    beq .list
    ldx #igc2-igc0
.list:
    lda.l igc0,x
    cmp #$FF
    beq +
    sta $AE
    phx
    lda.l !IGE
    beq ++
    inx
++  lda #$00
    xba
    lda.l igc0+1,x
    jsl $C0420A
    sep #$30
    plx
    inx
    inx
    inx
    inx
    bra .list
+   lda.l $7E1B7C
    jsl $C007B8
    sep #$30
    rts

iglu_fly:
    rep #$30
    lda.l !IGF
    inc a
    sta.l !IGF
    cmp.w #!IGN
    bcc .draw
    sep #$30
    lda #$00                    ; at rest: the BG1 roof back, its page free, the OBJ one gone
    jsr ig_draw
    lda #$00
    sta.l !IGS
    lda.l !IGP
    tax
    lda #$FF
    sta.l $7E1D00,x
    lda #$E0
    sta.l $7E08C0+4*!IGO
    sta.l $7E08C4+4*!IGO
    sta.l $7E08C8+4*!IGO
    sta.l $7E08CC+4*!IGO
    rts
.draw:
    tax
    sep #$20
    cpx.w #!IGLAND              ; down from the jump: Unity's landing sound, as the bounce starts
    bne +
    lda #$61
    sta.l $00018C               ; (game_sfx's !gs_pend)
+   lda.l (!IGBANK<<16)+!IGHGT,x
    sta.l !IGQ                  ; its height
    sep #$30
    lda.l !IGW
    tax
    lda.l igx,x
    sta.l !IGQ+1
    lda.l igy,x
    sec
    sbc.l !IGQ
    sta.l !IGE                  ; y
    lda.l !IGP
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l !IGE+1                ; its first tile
    lda #$00
    rol a
    ora #$20
    sta.l !IGQ                  ; attributes: priority 2, palette 0, tile bit 8
    ldx #$00
-   lda.l !IGQ+1                ; sprite x of 4: (16 (x & 1), 16 (x >> 1))
    clc
    adc.l igdx,x
    sta.l $7E08BF+4*!IGO,x
    lda.l !IGE
    clc
    adc.l igdy,x
    sta.l $7E08C0+4*!IGO,x
    lda.l !IGE+1
    clc
    adc.l igdt,x
    sta.l $7E08C1+4*!IGO,x
    lda.l !IGQ
    sta.l $7E08C2+4*!IGO,x
    inx
    inx
    inx
    inx
    cpx #$10
    bne -
    lda #$AA                    ; (all 4 big, x < 256)
    sta.l $7E0ABF+(!IGO/4)
    rts
igdx:
    db 0,0,0,0,16,0,0,0,0,0,0,0,16
igdy:
    db 0,0,0,0,0,0,0,0,16,0,0,0,16
igdt:
    db 0,0,0,0,2,0,0,0,4,0,0,0,6

iglu_nmi:                       ; (NMI after SB5's OAM DMA, M/X 8-bit) a roof in the air: its OBJ first ($2103 bit 7: the first OBJ = $2102 / 2)
    lda.l !IGS
    cmp #$02
    bne +
    lda #2*!IGO
    sta $2102
    lda #$80
    sta $2103
+   rts

iglu_cell:                      ; X = cell (8-bit): C set when it is a cell of the igloo whose roof jumps, !IGE = its entry in igc0. Keeps A, X, Y
    pha
    lda.l !SBS                  ; (the snowball, once it has left its place)
    cmp #$02
    bcc ++
    phx
    txa
    sta.l !IGE+1
    ldx #igc2-igc0
    jsr .find
    bcs .found
    plx
++  lda.l !IGS
    cmp #$02
    bne .no
    lda.l !IGW
    cmp #$02
    beq .no
    phx
    pha
    txa
    sta.l !IGE+1
    ldx #$00
    pla
    beq +
    ldx #igc1-igc0
+   jsr .find
    bcs .found
    plx
.no:
    pla
    clc
    rts
.found:
    txa
    sta.l !IGE
    plx
    pla
    sec
    rts
.find:                          ; the list at X: C set when it has cell !IGE+1, X = its entry
-   lda.l igc0,x
    cmp #$FF
    beq +
    cmp.l !IGE+1
    beq ++
    inx
    inx
    inx
    inx
    bra -
+   clc
++  rts                         ; (CMP left C set)

igt:
    db !IGT
igx:
    db !IGX
igy:
    db !IGY
igc0:                           ; [cell, its roof metatile, the same without the igloo's roof, the quadrants of that over a flame] .. $FF
    db !IGC0
igc1:
    db !IGC1
igc2:                           ; the snowball's
    db !IGC2
endif

if !PUSH
; ---- 3-3's water pushers (Unity's WaterCycleCurrent): a seat stepping onto one of !PUSHL's cells walks on in its way, its pad
; held that way (nothing else: Unity locks the input), until the cell ahead is shut and it stands centred, or it is stuck;
; entered against or across the current: 3 cells at most (againstCurrentDistanceTiles)

gim_pads:                       ; (JSL chained at $C0:0B54, after the pad reader)
    php
    sep #$30
    lda.l $7E1031
    cmp #!STAGE
    beq +
    plp
if !PPADS
    jml !PPADS                  ; (another stage: the copy before's)
else
    jml gim_old                 ; (or the hook that was there)
endif
+   plp
    jsl gim_old                 ; (the others' work on the pads first)
    php
    sep #$30
    lda.l $7E1D1D               ; (paused)
    bne .out
    lda.l !STEP                 ; (the map in)
    beq .out
    ldx #$03
-   jsr push
    dex
    bpl -
.out:
    plp
    rtl

gim_old:
    jml $C04733                 ; (world3.pad_hook: the pad hook's target before ours)

push:                           ; X = seat (kept)
    lda.l $7E17FA,x
    cmp #$18
    bcs .off
    lda.l $7E15A2,x             ; (dead; these arrays go by actor = the seat, not by its object)
    bmi .off
    lda.l $7E1782,x             ; (in the air: a geyser's)
    and #$02
    bne .off
    lda.l $7E16AA,x
    sta.l !PSK
    lda.l $7E182A,x
    clc
    adc.l $7E1872,x
    cmp.l !PSX,x                ; stuck?
    sta.l !PSX,x
    bne +
    lda.l !PST,x
    inc a
    bra ++
+   lda #$00
++  sta.l !PST,x
    lda.l !PSD,x
    bne .on
    lda.l !PSK                  ; not pushed: onto a pusher's cell?
    cmp.l !PSC,x
    beq .keep
    jsr pcell
    beq .keep
    sta.l !PSD,x
    jsr current_sound
    lda $31,x                   ; entered with the current (its way held): until shut, else 3 cells
    and #$0F
    cmp.l !PSD,x
    beq +
    lda #$03
    bra ++
+   lda #$FF
++  sta.l !PSN,x
    lda #$00
    sta.l !PST,x
    bra .force
.keep:
    lda.l !PSK
    sta.l !PSC,x
    rts
.off:
    lda #$00
    sta.l !PSD,x
    lda #$FF
    sta.l !PSC,x
    rts
.on:
    lda.l !PSK
    cmp.l !PSC,x
    beq +
    sta.l !PSC,x
    lda.l !PSN,x
    cmp #$FF
    beq +
    dec a
    sta.l !PSN,x
+   lda.l !PST,x                ; stuck 4 frames: over
    cmp #$04
    bcs .stop
    jsr centred
    bne .force
    lda.l !PSN,x
    beq .stop
    jsr ahead                   ; (A = the cell ahead's $1052)
    and #$E0
    beq .force
.stop:
    lda #$00
    sta.l !PSD,x
    rts
.force:
    lda.l !PSD,x
    sta $31,x                   ; held way, nothing new, no button
    stz $3B,x
    stz $40,x
    stz $2C,x
    stz $36,x
    rts

current_sound:
    lda.l $00018C               ; queue a Hudson command, not a group-2 ID
    bne +
    lda #$61
    sta.l $00018C
+   rts

pcell:                          ; A = cell: its pusher's way (Z set: none); keeps X
    phx
    ldx #$00
-   cmp.l pushl,x
    beq +
    pha
    lda.l pushl,x
    cmp #$FF
    beq .none
    pla
    inx
    inx
    bra -
.none:
    pla
    plx
    lda #$00
    rts
+   lda.l pushl+1,x
    plx
    cmp #$00
    rts

centred:                        ; Z set when the seat stands in the middle of its cell, along its way; keeps X
    lda.l !PSD,x
    and #$03
    beq +
    lda.l $7E182A,x             ; (right / left: x)
    bra ++
+   lda.l $7E1872,x
++  and #$0F
    rts

ahead:                          ; A = $1052 of the cell after the seat's in its way; keeps X
    phx
    lda.l !PSD,x
    ldx #$03
-   lsr a
    bcs +
    dex
    bne -
+   lda.l !PSK                  ; (X: 3 right, 2 left, 1 down, 0 up)
    clc
    adc.l .step,x
    tax
    lda.l $7E1052,x
    plx
    rts
.step:
    db $F0, $10, $FF, $01

pushl:                          ; [cell, way] .. $FF
    db !PUSHL
    db $FF
endif

if !GEYS
geys:
    db !GEYSL
    db $FF
endif
if !CONV
conv:                           ; [cell, way] .. $FF
    db !CONVL
    db $FF
endif
