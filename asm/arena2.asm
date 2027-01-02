; The arenas' second part (included by arena.asm, another bank: its own JSRs; arena.asm's routines through f_*): what falls on the
; field and everything it draws with sprites.
; !ST: 16 things, 4 bytes each: +0 the cell it comes from, +1 the one it falls onto, +2 what (0 a rocket, 1 a bomb, 2 a rock, 3 a
; volcano's eyes), +3 its age (1/30 s, 0 = free)
!STN    = $40
!BOMBMARK = 60                  ; Unity: the mark 2 s, the bomb comes down, its fuse (2 s) already burning
!BOMBFALL = 72
!ROCKMARK = 45                  ; 3 s in the air, the mark under it from the middle on
!ROCKEND = 90
!FIRSTBOMB = 600

; ---- the creator's passages (SB6 Unity's StageEdgePassages): the border open at both ends of a row or a column. Who stands in one and
; pushes outward comes out of the other, so do rolling bombs; a blast that reaches one goes on from the other with what is left of its
; range (nobody's, as the mechanisms'). Sudden death: the first block in front of either end shuts both, and who is still in one dies.
!PSN    = $7F34D0               ; how many openings (16 at most)
!PSC    = $7F34D1               ; (16) their cells
!PSO    = $7F34E1               ; (16) the other end
!PSW    = $7F34F1               ; (16) the way out (1 right, 2 down, 3 left, 4 up)
!PSS    = $7F3501               ; (16) 1 = shut
!PSF    = $7F3511               ; (20) the bomb slot's blast has been looked at
ps_init:
    ldx #$53
    lda #$00
-   sta.l !PSN,x
    dex
    bpl -
    ldx #$00
    ldy #$00
.cell:
    lda $2500,y
    cmp #!P_PASSB
    bne .next
    tya
    sta.l !PSC,x
    and #$0F
    beq .left
    cmp #$0E
    beq .right
    tya
    cmp #$10
    bcc .up
    sec
    sbc #$C0
    pha
    lda #$02
    bra .got
.up:
    clc
    adc #$C0
    pha
    lda #$04
    bra .got
.left:
    tya
    clc
    adc #$0E
    pha
    lda #$03
    bra .got
.right:
    tya
    sec
    sbc #$0E
    pha
    lda #$01
.got:
    sta.l !PSW,x
    pla
    sta.l !PSO,x
    inx
    cpx #$10
    bcs +
.next:
    iny
    cpy #$D0
    bcc .cell
+   txa
    sta.l !PSN
    rts

ps_in:                          ; way 1-4: the next cell inside
    db $00,$FF,$F0,$01,$10
ps_out:                         ; ... and the one outside
    db $00,$01,$10,$FF,$F0
ps_pad:                         ; ... the pad's bit
    db $00,$01,$04,$02,$08

ps_find:                        ; A = a cell -> C set, X = its opening
    pha
    lda.l !PSN
    tax
    pla
-   dex
    bmi +
    cmp.l !PSC,x
    bne -
    sec
    rts
+   clc
    rts

st_pass:                        ; (JSL, gm_task: every frame; M/X 8-bit, DB $7E)
    lda.l !PSN
    bne +
    rtl
+   jsr .shut
    jsr .seats
    jsr .bombs
    jsr .fire
    rtl

.shut:                          ; one opening a frame: a block in front of it?
    lda $69
    and #$0F
    cmp.l !PSN
    bcs .kill
    tax
    lda.l !PSS,x
    bne .kill
    lda.l !PSC,x
    sta.l !GT
    phx
    lda.l !PSW,x
    tax
    lda.l !GT
    clc
    adc.l ps_in,x
    tay
    plx
    lda $1052,y
    bpl .kill
    lda.l !PSO,x
    pha
    jsr .wall
    pla
    jsr ps_find
    bcc .kill
    jsr .wall
.kill:                          ; (until it is over: somebody may blink)
    ldy #$04
-   lda $15A2,y
    bmi +
    lda $16AA,y
    jsr ps_find
    bcc +
    lda.l !PSS,x
    beq +
    lda #$00
    sta $1662,y
    lda $15A2,y
    ora #$40
    sta $15A2,y
+   dey
    bpl -
    rts
.wall:                          ; the opening X is the border again
    lda #$01
    sta.l !PSS,x
    lda.l !PSC,x
    sta $AE
    phx
    tax
    jsl $C5189E                 ; (a bomb left in it is gone)
    sep #$30
    ldx $AE
    lda.l !T_BORDER,x
    jsl f_put
    ldx $AE
    lda #$80
    sta $1052,x
    plx
    rts

.seats:
    ldy #$04
.seat:
    lda $15A2,y
    bmi .noseat
    and #$04
    beq +
    lda $170A,y                 ; (a shield or a vest goes through; a dash, a flight do not)
    cmp #$03
    bcc .noseat
+   lda $1782,y
    and #$02
    bne .noseat
    lda $16AA,y
    jsr ps_find
    bcc .noseat
    lda.l !PSS,x
    bne .noseat
    phx
    lda.l !PSW,x
    tax
    lda $0031,y
    and #$0F
    cmp.l ps_pad,x
    bne .stay
    phy                         ; at the middle of the cell
    lda $17FA,y
    tay
    lda $055F,y
    clc
    adc $1D3B
    and #$0F
    bne +
    lda $05BF,y
    clc
    adc $1D3D
    and #$0F
+   cmp #$00
    bne +
    ply
    plx
    lda.l !PSO,x
    phy
    plx
    tay
    phx
    jsl f_move
    ply
    bra .noseat
+   ply
.stay:
    plx
.noseat:
    dey
    bpl .seat
    rts

.bombs:
    ldy #$13
.bomb:
    lda $0E40,y
    beq .nobomb
    lda $0E90,y
    bit #$E8
    bne .nobomb
    and #$17
    beq .nobomb
    sta.l !GT
    lda $0F38,y
    cmp #$05
    bcs .nobomb
    lda $0E7C,y
    jsr ps_find
    bcc .nobomb
    lda.l !PSS,x
    bne .nobomb
    lda.l !PSW,x
    ora #$10
    cmp.l !GT
    bne .nobomb
    phy
    lda.l !PSO,x
    sta $A6
    lda #$00
    sta $0E90,y
    sta $0F38,y
    lda $0E7C,y
    jsl $C524CA                 ; SB5's: the bomb of the cell A goes to the cell $A6
    sep #$30
    ply
    bcs .nobomb
    lda.l !GT                   ; ... and rolls on
    sta $0E90,y
    lda #$10
    sta $0F38,y
    lda #$02
    sta $0F4C,y
.nobomb:
    dey
    bpl .bomb
    rts

.fire:                          ; the blasts just begun ($0EFC: 32 frames down): does an arm end in an opening?
    ldy #$13
.blast:
    lda $0EFC,y
    cmp #$1C
    bcc .old
    cmp #$21
    bcs .old
    tyx
    lda.l !PSF,x
    bne .noblast
    lda #$01
    sta.l !PSF,x
    lda.l !PSN
    tax
-   dex
    bmi .noblast
    lda.l !PSS,x
    bne -
    phx
    jsr .arm
    plx
    bra -
.old:
    tyx
    lda #$00
    sta.l !PSF,x
.noblast:
    dey
    bpl .blast
    rts
.arm:                           ; the blast Y, the opening X
    lda.l !PSC,x
    sta.l !GT+1
    lda.l !PSO,x
    sta $AE
    lda.l !PSW,x
    tax
    lda #$00
    sta.l !GT+2                 ; (steps)
    lda $0E7C,y
    cmp.l !GT+1
    bne .step
    lda $0E68,y                 ; (our own blast does not go back)
    cmp #!NOBODY
    beq .no
    bra .reach
.step:
    cmp.l !GT+1
    beq .far
    clc
    adc.l ps_out,x
    pha
    lda.l !GT+2
    inc a
    sta.l !GT+2
    cmp #$0F
    pla
    bcc .step
.no:
    rts
.far:                           ; the arm of that way is long enough?
    dex
    beq .r
    dex
    beq .d
    dex
    beq .l
    lda $0F4C,y
    bra +
.r: lda $0F10,y
    bra +
.d: lda $0F24,y
    bra +
.l: lda $0F38,y
+   and #$7F
    cmp.l !GT+2
    bcc .no
.reach:
    lda $0E54,y                 ; what is left of its range
    sec
    sbc.l !GT+2
    beq .no
    bcc .no
    dec a
    pha
    lda $0ECC,y
    and #$10
    sta.l !GT+3
    pla
    phy
    jsl f_bomb
    bcs .taken
    ldx $0EF7
    lda $0ECC,x
    ora.l !GT+3
    sta $0ECC,x
    ply
    rts
.taken:                         ; a bomb there: it goes off
    ldx #$13
-   lda $0E40,x
    beq +
    lda $0E7C,x
    cmp $AE
    bne +
    lda #$01
    sta $0E40,x
+   dex
    bpl -
    ply
    rts

st_init:                        ; (gm_start: the field is drawn; M/X 8-bit, DB $7E)
    ldx #$D0
    lda #$00
-   dex
    sta.l !ST,x
    bne -
    sta.l !GSKY
    sta.l !GSKY+1
    jsr ps_init
    ldx #$00                    ; the springs, 16 at most
    ldy #$11
-   lda $2500,y
    cmp #!P_SPRING
    beq +
    cmp #!P_GEYS
    bne ++
+   tya
    sta.l !SPRS,x
    inx
    cpx #$10
    bcs +
++  iny
    cpy #$C0
    bcc -
+
    ldx #$BF                    ; portals?
-   lda $2500,x
    sec
    sbc #!P_PORTAL
    cmp #$03
    bcc +
    dex
    bne -
    bra ++
+   lda #$01
    sta.l !PORTS
++
    lda.l $7F0000+!GHEAD+1
    bit #!G_SHOCK
    beq +
    jsr st_poles
+   lda.l !AR
    tax
    lda.l .sheets,x
    sta.l !SNKIND
    lda.l !OVR
    cmp #$B6
    beq .made
    lda.l !AR
    beq .no
    dec a
    beq .falls                  ; 2
    cmp #$08                    ; 10 and 11: their fourth layout
    beq +
    cmp #$09
    bne .rockets
+   lda.l !AR+1
    cmp #$03
    bne .none
.falls:
    rep #$20
    lda.w #!FIRSTBOMB
    sta.l !GSKY
    sep #$20
    rtl
.rockets:
    lda.l !SNKIND
    cmp #$01
    bne .no
    lda.l !AR                   ; 23 and 24: the layouts with rocket blocks
    cmp #!SNOWSTAGE
    beq .no
    bcc .no
    sbc #!SNOWSTAGE+1
    tax
    lda.l !AR+1
    cmp.l .layouts,x
    bcs .no
.none:
    lda #$FF
    sta.l !SNKIND
.no:
    rtl
.made:                          ; (a made stage: nothing falls by itself)
    lda.l !SNKIND
    cmp #$02
    bne .no
    lda.l !AR
    cmp #!VOLCSTAGE
    bne .none
    rtl
.sheets:                        ; the sprites a stage's mechanisms need: 0 the tractors', 1 the snow's, 2 what falls
    db $FF,$02,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$02,$02,$FF,$FF,$FF,$FF,$FF,$00,$FF,$02,$FF,$FF,$01,$01,$01
.layouts:                       ; (23: from the third, 24: the fifth)
    db $02,$04

; every frame (gm_task; M/X 8-bit, DB $7E)
st_run:
    lda.l !SPRS                 ; a spring a frame gets its bit back (the match's start and items clear $1152)
    beq +
    lda $69
    and #$0F
    tax
    lda.l !SPRS,x
    beq +
    tay
    lda $2500,y
    cmp #!P_SPRING
    beq ++
    cmp #!P_GEYS
    bne +
++  lda $1152,y
    bmi +
    ora #$20
    sta $1152,y
+
    lda.l !AR                   ; the canopies (stage 8): 4 cells a frame get the walls that are really under them (a redrawn cell has
    cmp #!BUSHSTAGE             ; its metatile's)
    bne +
    jsr st_roofs
+   lda.l !PORTS
    beq +
    jsr st_bombs
+
    rep #$20
    lda.l !GSKY
    beq .no
    dec a
    sta.l !GSKY
    bne .no
    lda.w #2*!BOMBFALL+98       ; (the next one as soon as it has burst)
    sta.l !GSKY
    sep #$20
    jsr .salvo
.no:
    sep #$20
    lda $69
    lsr a
    bcs .out
    ldx #!STN-4
.one:
    lda.l !ST+3,x
    beq .next
    inc a
    sta.l !ST+3,x
    pha
    phx
    lda.l !ST+2,x
    tax
    lda.l .ends,x
    plx
    cmp $01,s
    beq .lands
    pla
.next:
    dex
    dex
    dex
    dex
    bpl .one
.out:
    rtl
.lands:
    pla
    lda #$00
    sta.l !ST+3,x
    lda.l !ST+1,x
    sta $AE
    phx
    lda.l !ST+2,x
    cmp #$03
    beq .gone
    cmp #$01
    beq .bomb
    jsr st_hit
    bra .gone
.bomb:
    lda #96
    sta $0EF6
    lda #$01
    jsl f_bomb2
.gone:
    plx
    bra .next
.ends:
    db !SEND,!BOMBFALL,!ROCKEND,54
.salvo:                         ; a cell without a block; the three of 10 and 11 go by Unity's SalvoTarget
    lda #24
-   jsr st_try
    bcc +
    rts
+   lda $1052,x
    and #$30
    beq +
    lda.l !GT
    bra -
+   stx $AE
    lda #$01
    jsr st_new
    lda.l !AR
    cmp #$01
    beq .ret
    lda $AE                     ; x 0-12, y 0-10
    and #$0F
    dec a
    sta.l !GT+4
    lda $AE
    lsr #4
    dec a
    sta.l !GT+5
    clc
    adc.l !GT+4
    and #$01
    clc
    adc #$03
    sta.l !GT+6                 ; (the rows between)
    clc
    adc.l !GT+5
    xba
    lda.l !GT+4
    clc
    adc #$04
    jsr .flank
    lda.l !GT+5
    clc
    adc #$0B
    sec
    sbc.l !GT+6
    xba
    lda.l !GT+4
    clc
    adc #$09
.flank:                         ; A = x, B = y
-   cmp #$0D
    bcc +
    sbc #$0D
    bra -
+   sta.l !GT+2
    xba
-   cmp #$0B
    bcc +
    sbc #$0B
    bra -
+   sta.l !GT+3
    and.l !GT+2
    lsr a
    lda.l !GT+3
    adc #$01
    asl #4
    sec
    adc.l !GT+2
    sta $AE
    lda #$01
    jmp st_new
.ret:
    rts

st_try:                         ; st_cell up to A times
    sta.l !GT
-   jsr st_cell
    bcc +
    lda.l !GT
    dec a
    sta.l !GT
    bne -
+   rts

; X = a random cell of the field without a wall, a hole or a bomb; carry set: not this time
st_cell:
    jsl $C01DC4
    sep #$30
    tax
    and #$0F
    beq .no
    cmp #$0E
    bcs .no
    cpx #$11
    bcc .no
    cpx #$BE
    bcs .no
    lda $1052,x
    bit #$80
    bne .no
    bit #$30
    bne +
    bit #$40
    bne .no
+   clc
    rts
.no:
    sec
    rts

; a new thing A that falls onto the cell $AE, its age 1 (from the cell !GT+7). X kept
st_new:
    phx
    sta.l !GT+1
    ldx #!STN-4
-   lda.l !ST+3,x
    beq +
    dex
    dex
    dex
    dex
    bpl -
    plx
    rts
+   lda.l !GT+7
    sta.l !ST,x
    lda $AE
    sta.l !ST+1,x
    lda.l !GT+1
    sta.l !ST+2,x
    lda #$01
    sta.l !ST+3,x
    plx
    rts

; $C4:3E5F (JSL, X = the seat; SB5's spring flight, its speed just set): Unity's springs. Stage 4's throw him off the screen onto any
; cell up to 3 steps away; the geysers (20) and the springboards go 4 cells the way he holds (none: back onto themselves), round the
; field's edges. !LEAP: +0 each seat's flight (0 SB5's, 1 off the screen, 48 frames, 2 an arc of 3 cells, 45), +5 where it ends
ar_fly:
    pla
    pla
    pla
    cpx #$05
    bcs .out
    lda.l !GMODE                ; (elsewhere !LEAP is the stage's unpacked block: 3-3)
    beq .out
    cmp.w $1031
    bne .out
    lda #$00
    sta.l !LEAP,x
    phy
    ldy $16AA,x
    phx
    tyx
    lda.l $7E2500,x
    plx
    cmp #!P_SPRING
    beq .spring
    cmp #!P_GEYS
    beq .geyser
    ply
.out:
    lda #$2F
    jml $C43EB6
.spring:
    lda.l !AR
    cmp #!SPRSTAGE
    bne .geyser
    lda.l !OVR
    cmp #$B6
    beq .geyser
    jsr st_land
    bra .high
.geyser:
    tya                         ; (the cell it throws from)
    sta.l !GT+2
    phx
    lda $31,x
    and #$0F
    tax
    lda.l .steps,x
    plx
    clc
    adc.l !GT+2
    sta.l !GT+2
    lda $31,x
    bit #$03
    bne .row
    and #$0C
    beq .same
    cmp #$04
    beq .down
    lda.l !GT+2                 ; past the upper / lower edge: the other one
    cmp #$10
    bcc .lowest
    cmp #$C0
    bcc .low
    bra .lowest
.same:
    lda.l !GT+2
    bra .low
.down:
    lda.l !GT+2
    cmp #$C0
    bcc .low
    and #$0F
    ora #$10
    bra .high
.lowest:
    and #$0F
    ora #$B0
    bra .high
.row:
    lda.l !GT+2
    eor $16AA,x
    and #$F0
    bne .around
    lda.l !GT+2
    and #$0F
    beq .around
    cmp #$0E
    bcs .around
    bra .same
.around:                        ; 13 columns
    lda $31,x
    lsr a
    lda.l !GT+2
    bcs +
    adc #$0D
    bra .high
+   sbc #$0D
.high:
    xba
    lda #$01
    bra .go
.low:
    xba
    lda #$02
.go:                            ; A = the flight, B = its end
    sta.l !LEAP,x
    xba
    sta.l !LEAP+5,x
    and #$0F
    sta.l !GT+2
    lda $16AA,x
    and #$0F
    sta.l !GT+3
    jsr .speed
    lda.l !GT+4
    sta.l $7E4E2D,x
    lda.l !GT+5
    sta.l $7E4E15,x
    lda.l !LEAP+5,x
    lsr #4
    sta.l !GT+2
    lda $16AA,x
    lsr #4
    sta.l !GT+3
    jsr .speed
    lda.l !GT+4
    sta.l $7E4E5D,x
    lda.l !GT+5
    sta.l $7E4E45,x
    ply
    lda #$00
    jml $C43EB6
.speed:                         ; from !GT+3 to !GT+2 cells: !GT+4 = 1/256 pixels a frame
    phx
    lda.l !LEAP,x
    dec a
    beq +
    lda #26
+   sta.l !GT+6
    lda.l !GT+2
    sec
    sbc.l !GT+3
    php
    bcs +
    eor #$FF
    inc a
+   asl a
    clc
    adc.l !GT+6
    tax
    rep #$20
    lda.l .speeds,x
    plp
    bcs +                       ; (PLP: M as it was, 8-bit; the word's two bytes stay in A, B)
    rep #$20
    eor #$FFFF
    inc a
+   rep #$20
    sta.l !GT+4
    sep #$20
    plx
    rts
.speeds:
    dw 0,85,171,256,341,427,512,597,683,768,853,939,1024
    dw 0,91,182,273,364,455,546,637,728,819,910,1001,1092
.steps:                         ; (the pad: 1 right, 2 left, 4 down, 8 up)
    db $00,$04,$FC,$00,$40,$04,$FC,$00,$C0,$04,$FC,$00,$00,$00,$00,$00

; A = a cell up to 3 free steps from the seat X, picked at random (Y = its own cell; X kept)
st_land:
    phx
    tya
    sta.l !LQ
    lda #$01
    sta.l !GT+4                 ; how many found
    lda #$00
    sta.l !GT+5                 ; the one looked from
    lda #$03
    sta.l !GT+6
.ring:
    lda.l !GT+4
    sta.l !GT+7                 ; (this ring's end)
.from:
    ldy #$03
.way:
    tyx
    lda.l .ways,x
    pha
    lda.l !GT+5
    tax
    pla
    clc
    adc.l !LQ,x
    tax
    lda.l $7E1052,x
    and #$F8
    bne .no
    lda.l $7E1152,x
    and #$10
    bne .no
    txa
    sta.l !GT+3
    lda.l !GT+4
    tax
-   dex                         ; known already?
    bmi .new
    lda.l !LQ,x
    cmp.l !GT+3
    bne -
.no:
    dey
    bpl .way
    lda.l !GT+5
    inc a
    sta.l !GT+5
    cmp.l !GT+7
    bcc .from
    lda.l !GT+6
    dec a
    sta.l !GT+6
    bne .ring
    bra .pick
.new:
    lda.l !GT+4
    cmp #$20
    bcs .no
    tax
    inc a
    sta.l !GT+4
    lda.l !GT+3
    sta.l !LQ,x
    bra .no
.pick:
    jsl $C01DC4
    sep #$30
    and #$1F
-   cmp.l !GT+4
    bcc +
    sbc.l !GT+4
    bra -
+   cmp #$00                    ; (its own cell only if there is no other)
    bne +
    lda.l !GT+4
    dec a
+   tax
    lda.l !LQ,x
    plx
    rts
.ways:
    db $01,$FF,$10,$F0

; $C4:3F27 (JSL, every frame of a flight; X = the seat, DB $80): its next height (0 = it lands)
ar_hop:
    inc $164A,x
    cpx #$05
    bcs .stock
    lda.l !GMODE
    beq .stock
    cmp.w $1031
    bne .stock
    lda.l !LEAP,x
    beq .stock
    phx
    dec a
    beq +
    lda #48
+   clc
    adc $164A,x
    tax
    lda.l .heights-1,x
    plx
    cmp #$00
    beq .ends
    rtl
.stock:
    ldy $164A,x
    lda.w $BA2E,y
    rtl
.ends:                          ; just on its cell
    sta.l !LEAP,x
    phx
    lda.l !LEAP+5,x
    pha
    and #$0F
    sta $1D28
    pla
    lsr #4
    sta $1D2A
    ldy $17FA,x
    jsl $C56C26
    sep #$30
    plx
    lda #$00
    rtl
.heights:
    db 42,84,126,168,210,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250
    db 250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,250,210,168,126,84,42,0
    db 4,8,12,16,19,22,25,28,31,33,35,38,39,41,43,44,45,46,47,47,48,48,48,48,47,47,46,45,44,43,41,39,38,35,33,31,28,25,22,19,16,12,8,4,0

; $C5:1E13 (JSL in an arm of a blast, M/X 8-bit): Y = its range; 0 = no arm at all (SB5's loop would go on to the next wall)
ar_arm:
    lda $0F60
    and #$7F
    tay
    beq +
    rtl
+   pla
    pla
    pla
    jml $C51E72

; fire on the cell $AE only: a soft block burns (SB5's $C5:441D), else a blast of range 0
st_hit:
    ldx $AE
    lda $1052,x
    bit #$20
    beq +
    bit #$10
    beq .out
    txa
    jsl $C5441D
    sep #$30
.out:
    rts
+   lda #$00
    jsl f_bomb
    rts

st_penguin:                     ; (JSL) a penguin, any, shoots: two rockets of theirs at most
    ldx #!STN-4
    ldy #$00
-   lda.l !ST+3,x
    beq +
    iny
+   dex
    dex
    dex
    dex
    bpl -
    cpy #$02
    bcs .no
    jsl $C01DC4
    sep #$30
    tax
    ldy #$C0
-   dex
    cpx #$C0
    bcc +
    ldx #$BF
+   lda $2500,x
    cmp #!P_PENG
    beq .from
    dey
    bne -
.no:
    rtl
.from:
    txa
    sta.l !GT+7
    lda #$10
    jsr st_try
    bcs .no
    stx $AE
    lda #$00
    jsr st_new
    rtl

; the boiler's bomb: at rest on the cell A (A = $FF: on any socket). Carry clear: there, $AE its cell
st_laid:
    sta.l !GT
    ldy #$13
-   lda $0E40,y
    beq +
    lda $0E90,y
    and #$F0
    bne +
    ldx $0E7C,y
    txa
    cmp.l !GT
    beq .yes
    lda.l !GT
    inc a
    bne +
    lda $2500,x
    cmp #!P_SOCKET
    beq .yes
+   dey
    bpl -
    sec
    rtl
.yes:
    stx $AE
    clc
    rtl

; the thin ice: who steps onto it cracks it, who steps onto a cracked one sinks it when he leaves. !SINK: each seat's sinking cell
st_sink:                        ; (JSL, X = the seat that leaves the cell !GT; $AE kept)
    lda.l !SINK,x
    cmp.l !GT
    bne .out
    lda #$00
    sta.l !SINK,x
    lda.l !GT
    ldy #$04                    ; (not under somebody's feet: he sinks it then)
-   cmp $16AA,y
    beq .other
    dey
    bpl -
    tay
    lda $2500,y
    cmp #!P_ICE+1
    bne .out
    lda $1052,y
    bit #$98
    bne .out
    lda #$20
    sta $1052,y
    lda $AE
    pha
    sty $AE
    lda #!P_ICE+2
    jsl f_put
    pla
    sta $AE
.out:
    rtl
.other:
    tyx
    sta.l !SINK,x
    rtl

st_crack:                       ; (JSL, X = the seat on the ice $AE)
    ldy $AE
    lda $2500,y
    cmp #!P_ICE+2
    beq +
    cmp #!P_ICE+1
    bne .whole
    tya
    sta.l !SINK,x
+   rtl
.whole:
    lda #!P_ICE+1
    jsl f_put
    lda #!SFX_CLICK
    jsl f_sfx
    rtl

; Y = the portal after the cell $AE among those of the kind !GT (Unity: clockwise), not taken (carry clear); carry set: none
st_exit:
    lda #$00
    sta.l !GT+1                 ; their number
    sta.l !GT+2
-   lda.l !GT+2
    cmp.l !GN
    bcs +
    tax
    inc a
    sta.l !GT+2
    lda.l !GCELL,x
    tay
    lda $2500,y
    tax
    lda.l $7F0000+!T_EFF,x
    cmp.l !GT
    bne -
    lda.l !GT+1
    cmp #$08
    bcs +
    tax
    inc a
    sta.l !GT+1
    tya
    sta.l !PL,x
    bra -
+   lda.l !GT+1
    cmp #$04
    bne +
    lda.l !PL+2                 ; (they are in reading order)
    xba
    lda.l !PL+3
    sta.l !PL+2
    xba
    sta.l !PL+3
+   ldx #$00
-   lda.l !PL,x
    cmp $AE
    beq +
    inx
    txa
    cmp.l !GT+1
    bcc -
.none:
    sec
    rtl
+   lda.l !GT+1
    sta.l !GT+2
.next:
    inx
    txa
    cmp.l !GT+1
    bcc +
    ldx #$00
+   lda.l !GT+2
    dec a
    sta.l !GT+2
    beq .none
    lda.l !PL,x
    tay
    lda $1052,y
    and #$F8
    bne .next
    clc
    rtl

st_roofs:
    lda $69
    asl a
    asl a
    ldy #$04
-   pha
    tax
    cpx #$C0
    bcs .next
    lda $2500,x
    cmp #!P_BUSH
    bcc .next
    cmp #!P_BUSH+18
    bcs .next
    txa
    bit #$11
    beq .pillar
    lda $1052,x
    bpl .next
    and #$7F
    sta $1052,x
    bra .next
.pillar:
    lda $1052,x
    ora #!WALLED
    sta $1052,x
.next:
    pla
    inc a
    dey
    bne -
    rts

; the bombs that lie or roll onto a portal: out of the next one, thrown 3 cells toward the one after it (Unity's)
st_bombs:
    ldx #$13
-   lda $0E40,x
    beq .next
    lda $0E90,x
    and #$E8
    bne .next
    ldy $0E7C,x
    lda $2500,y
    sec
    sbc #!P_PORTAL
    cmp #$03
    bcs .next
    sta.l !GT
    lda $0F38,x                 ; (rolling: near the middle of the cell)
    cmp #$05
    bcs .next
    phx
    jsr .through
    plx
.next:
    dex
    bpl -
    rts
.through:
    lda #$00
    sta $0E90,x
    sta $0F38,x
    lda.l !GT
    clc
    adc #!E_PORTAL
    sta.l !GT
    sty $AE
    tya
    sta.l !GT+3
    jsl st_exit
    bcc +
    rts
+
    sty $AE
    tya
    sta.l !GT+4
    jsl st_exit
    bcc +
    lda.l !GT+3                 ; (two of them: back toward the first)
    tay
+   tya
    sta.l !GT+5
    lda $AE
    sta $A6
    lda.l !GT+3
    jsl $C524CA                 ; SB5's: the bomb of the cell A goes to the cell $A6
    sep #$30
    bcc +
    rts
+
    lda.l !GT+5                 ; which way: the longer side
    and #$0F
    sta.l !GT+6
    lda.l !GT+4
    and #$0F
    ldy #$03
    sec
    sbc.l !GT+6                 ; (> 0: to the left)
    bcs +
    eor #$FF
    inc a
    ldy #$01
+   sta.l !GT+6
    lda.l !GT+5
    lsr #4
    sta.l !GT+7
    lda.l !GT+4
    lsr #4
    ldx #$04
    sec
    sbc.l !GT+7
    bcs +
    eor #$FF
    inc a
    ldx #$02
+   cmp.l !GT+6
    beq +
    bcc +
    txa
    tay
+   sty $A5
    lda.l !GT+4
    jsl $C52500                 ; the boxing glove's throw
    lda #!SFX_PORTAL
    jsl f_sfx
.out:
    sep #$30
    rts

; the shocks (Unity's StageHazards): each pair of poles by itself: 5-10 s, then every 8-14 s, its balls blink for a second, then 2 s of current.
; !SK: 12 of them, 4 bytes: +0 cell (0 none), +1 its metatile, +2 0 at rest / 1 warning / 2 on, +3 its time (1/15 s); a quarter of them a frame
!SKS    = $30
st_poles:                       ; (st_init) the pairs there are; at rest their cells are floor
    ldy #$11
    ldx #$00
.cell:
    lda $2500,y
    cmp #!P_SHOCK
    beq +
    cmp #!P_SHOCK+1
    bne .next
+   cpx #!SKS
    bcs .next
    sta.l !SK+1,x
    tya
    sta.l !SK,x
    sta $AE
    phx
    phy
    jsl $C01DC4
    sep #$30
    ply
    plx
    and #$3F
    clc
    adc #75
    sta.l !SK+3,x
    phx
    phy
    lda #!GROUND
    jsl f_put
    ply
    plx
    inx
    inx
    inx
    inx
.next:
    iny
    cpy #$C0
    bcc .cell
    rts

st_shock:                       ; (JSL, every frame)
    lda.l !SK
    bne +
    rtl
+   lda $69
    and #$03
    asl a
    asl a
    tax
.one:
    lda.l !SK,x
    bne +
    jmp .hurt
+   sta $AE
    lda.l !SK+3,x
    dec a
    sta.l !SK+3,x
    beq .turn
    lda.l !SK+2,x
    cmp #$01
    bne .next
    lda.l !SK+3,x               ; the balls: 3 on, 3 off
    jsr .balls
    bra .next
.turn:
    lda.l !SK+2,x
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !SK+2,x
    cmp #$01
    beq .warn
    bcs .on
    jsl $C01DC4                 ; (at rest: 8-14 s less the 3 of the warning and the current)
    sep #$30
    and #$3F
    clc
    adc #75
    bra .rest
.warn:
    lda #15
    sta.l !SK+3,x
    bra .next
.rest:
    sta.l !SK+3,x
    lda #!GROUND
    bra .draw
.on:
    lda #30
    sta.l !SK+3,x
    lda #$00
    jsr .balls
    phx
    lda #!SFX_SHOCK
    jsl f_sfx
    plx
    lda.l !SK,x
    sta $AE
    lda.l !SK+1,x
.draw:
    phx
    jsl f_put
    plx
.next:
    txa
    clc
    adc #$10
    tax
    cpx #!SKS
    bcs .hurt
    jmp .one
.hurt:
    lda $69                     ; the current's color
    bit #$01
    bne .seats
    and #$04
    beq +
    ldx #$02
    bra ++
+   ldx #$00
++  lda.l .colors,x
    sta.l !GCOL+14
    lda.l .colors+1,x
    sta.l !GCOL+15
    lda #$01
    sta.l !GPAL
.seats:
    ldy #$04
-   ldx $16AA,y
    lda $2500,x
    cmp #!P_SHOCK
    beq +
    cmp #!P_SHOCK+1
    bne ++
+   lda $15A2,y
    bmi ++
    ora #$40
    sta $15A2,y
++  dey
    bpl -
    rtl
.colors:
    dw !SHOCK1,!SHOCK2
.balls:                         ; the two poles beside the cell $AE: bit 1 of A = lit. X kept
    phx
    and #$02
    beq +
    lda #!P_POLEL
    bra ++
+   lda #!P_POLE
++  sta.l !GT
    lda.l !SK+1,x
    cmp #!P_SHOCK
    beq +
    lda #$10
    bra ++
+   lda #$01
++  sta.l !GT+1
    lda $AE
    pha
    clc
    adc.l !GT+1
    jsr .ball
    lda $01,s
    sec
    sbc.l !GT+1
    jsr .ball
    pla
    sta $AE
    plx
    rts
.ball:
    sta $AE
    tax
    lda $2500,x
    cmp.l !GT
    beq +
    cmp #!P_POLE
    beq ++
    cmp #!P_POLEL
    beq ++
+   rts
++  lda.l !GT
    jsl f_put
    rts

st_eyes:                        ; (JSL) the volcano on the cell $AE wakes
    lda $AE
    sta.l !GT+7
    lda #$03
    jsr st_new
    rtl

st_rock:                        ; (JSL) a rock out of the volcano on the cell $AE
    lda $AE
    sta.l !GT+7
    lda #$10
    jsr st_try
    bcc +
    rtl
+   stx $AE
    lda #$02
    jsr st_new
    rtl

st_rocket:                      ; (JSL) the rocket of the block on the cell $AE, on its way already (Unity: up for a second, down at the sixth)
    lda $AE
    sta.l !GT+7
    lda #$20
    jsr st_try
    bcc +
    rtl
+   stx $AE
    lda #$00
    jsr st_new
    lda #$1E
    ldx #!STN-4                 ; (its age: 1 s later than a penguin's)
-   lda.l !ST+3,x
    cmp #$01
    bne +
    lda.l !ST+2,x
    bne +
    lda #$1E
    sta.l !ST+3,x
+   dex
    dex
    dex
    dex
    bpl -
    rtl

; after SB5's OAM builder, every frame (asm/sb1_enemies.asm clown_oam): the tractors and their bombs after its last entry
ar_oam:
    php
    sep #$30
    lda.l $7E1031
    cmp #$74
    bne .out
    lda.l !GMODE
    cmp #$74
    bne .out
    lda.l !TOBJ+1
    beq .out
    phb
    phd
    lda #$7E
    pha
    plb
    pea $0000
    pld
    jsr .draw
    pld
    plb
.out:
    plp
    rtl
.draw:
    lda.l !TOBJ                 ; their tiles' first, their colors
    tax
    lda.w $06DF,x
    asl a
    ora #$20
    xba
    lda #$00
    rep #$20
    sta $C3
    lda.w $073F,x
    and.w #$01FF
    ora $C3
    sta $C3
    sep #$20
    lda.l !SNKIND
    beq +
    jmp .snow
+   ldx #$08
.one:
    lda.l !GM+4,x
    bne .next
    phx
    lda.l !GM,x
    asl #4
    sta $B5                     ; x of the 32 x 48 picture
    lda.l !GM+1,x
    sta $B1                     ; its bombs
    lda.l !GM+3,x
    sta $B3                     ; its lower edge
    lsr a
    and #$01
    sta $A7                     ; the picture (it shakes: 1 pixel up)
    ldx #$05
.piece:
    lda.l tr_dy,x
    clc
    adc $B3
    bcc .hidden                 ; (above the field)
    sec
    sbc $A7
    cmp #216
    bcs .hidden
    adc #!TROW
    sta $B6
    lda.l tr_dx,x
    clc
    adc $B5
    sta $B7
    lda $A7
    beq +
    lda #$06
+   stx $B8
    clc
    adc $B8
    phx
    tax
    lda.l tr_tiles,x
    jsr ar_oam_draw_put
    plx
.hidden:
    dex
    bpl .piece
    lda $B5                     ; the bombs before it
    clc
    adc #$08
    sta $B7
-   lda $B1
    beq .done
    dec $B1
    lda $B3
    cmp #184
    bcs .done
    adc #!TROW
    sta $B6
    lda $B3
    clc
    adc #$10
    sta $B3
    lda #$2C
    jsr ar_oam_draw_put
    bra -
.done:
    plx
.next:
    txa
    sec
    sbc #$08
    tax
    bcc +
    jmp .one
+   rts
.snow:
    jmp snow_oam
ar_oam_draw_put:
.put:                           ; a 16 x 16 sprite: tile A of the page at $B7, $B6
    ldy $57
    beq .full
    pha
    lda #$80
    sec
    sbc $57
    dec $57
    pha
    asl a
    rep #$10
    pha
    lda #$00
    rol a
    xba
    pla
    asl a
    xba
    rol a
    xba
    tay
    lda $B7
    sta.w $08BF,y
    lda $B6
    sta.w $08C0,y
    lda $02,s
    rep #$20
    and.w #$00FF
    clc
    adc $C3
    sta.w $08C1,y
    sep #$30
    pla
    pha
    lsr #2
    tay
    pla
    and #$03
    tax
    lda.l tr_mask,x
    and.w $0ABF,y
    ora.l tr_big,x
    sta.w $0ABF,y
    pla
.full:
    rts
tr_dx:
    db 0,16,0,16,0,16
tr_dy:                            ; (48 pixels, the last one the lower edge)
    db -48,-48,-32,-32,-16,-16
tr_tiles:
    db $00,$02,$04,$06,$08,$0A
    db $20,$22,$24,$26,$28,$2A
tr_mask:
    db $FC,$F3,$CF,$3F
tr_big:
    db $02,$08,$20,$80

; the snow's balls, then whatever falls (!ST)
snow_oam:
    lda.l !AR
    cmp #!SNOWSTAGE
    bne .falls
    ldx #$04
.ball:
    lda.l !GM,x
    beq .nextb
    asl #4
    sta $B7
    lda.l !GM+1,x
    cmp #$02
    beq .rolls
    bcs .nextb
    lda #!TROW                  ; (at rest only its foot shows, under the clock)
    sta $B6
    lda #$0E
    ldy #$2E
    jsr .pair
    bra .nextb
.rolls:
    lda.l !GM+3,x               ; its upper half, its lower half
    and #$08
    lsr a
    sta $B5                     ; (its picture)
    lda.l !GM+3,x
    clc
    adc.b #(!TROW-48)&$FF
    bcc +                       ; (above the field)
    cmp #!TROW-2
    bcc +
    cmp #224
    bcs +
    sta $B6
    lda $B5
    tay
    iny
    iny
    jsr .pair
+   lda.l !GM+3,x
    sec
    sbc.b #32-!TROW
    cmp #!TROW-2
    bcc .nextb
    cmp #224
    bcs .nextb
    sta $B6
    lda $B5
    ora #$20
    tay
    iny
    iny
    jsr .pair
.nextb:
    dex
    dex
    dex
    dex
    bpl .ball
.falls:
    ldx #!STN-4
.shot:
    lda.l !ST+3,x
    beq .nexts
    lda.l !ST+2,x
    beq .rocketk
    phx
    asl a
    tay
    lda.l !ST+3,x
    jsr .others
    plx
    bra .nexts
.rocketk:
    lda.l !ST+3,x
    cmp #60
    bcs .cross
    ldy #$08                    ; it stands on the penguin's head 1 s, then goes up
    cmp #30
    bcc +
    sbc #30
    phx
    tax
    lda.l .rise,x
    plx
    tay
+   lda.l !ST,x
    jsr .place
    lda #$08
    jsr .rocket
    bra .nexts
.cross:
    lda.l !ST+1,x
    ldy #$00                    ; (the cell itself)
    jsr .place
    clc
    adc #$10
    sta $B6
    lda.l !ST+3,x
    ldy #$0C
    cmp #172
    bcc +
    bit #$02
    beq +
    ldy #$2C
+   tya
    phx
    jsr ar_oam_draw_put
    plx
    lda.l !ST+3,x
    cmp #180
    bcc .nexts
    lda #!SEND
    sec
    sbc.l !ST+3,x
    sta $B5
    asl a
    adc $B5
    asl a                       ; 6 pixels a step
    tay
    lda.l !ST+1,x
    jsr .place
    lda #$0A
    jsr .rocket
.nexts:
    dex
    dex
    dex
    dex
    bmi +
    jmp .shot
+   rts
.others:                        ; Y = 2 the bombs, 4 the volcanoes' rocks, 6 their eyes; A = its age
    cpy #$04
    beq .rock
    cpy #$06
    bne +
    jmp .eyes
+    cmp #!BOMBMARK              ; the mark blinks, then the bomb comes down
    bcs +
    and #$02
    beq .noth
    lda #$08
    bra .mark
+   sbc #!BOMBFALL
    eor #$FF                    ; 16 pixels a step
    inc a
    asl #4
    tay
    lda.l !ST+1,x
    jsr .place
    lda $B6
    beq .noth
    clc
    adc #$10
    sta $B6
    lda #$0A
    jmp ar_oam_draw_put
.mark:                          ; the tile A on the cell it falls onto
    pha
    lda.l !ST+1,x
    ldy #$00
    jsr .place
    clc
    adc #$10
    sta $B6
    pla
    jmp ar_oam_draw_put
.noth:
    rts
.rock:                          ; up out of the crater, off the screen, then the mark, then down, upside down
    sta $B5
    cmp #!ROCKMARK
    bcs .down
    cmp #$10
    bcs .noth
    jsr .far
    tay
    lda.l !ST,x
    jsr .place
    lda $B5
    jsr .look
    jmp .rocket
.down:
    and #$04
    lsr a
    ora #$04
    phx
    jsr .mark
    plx
    lda #!ROCKEND
    sec
    sbc $B5
    cmp #$10
    bcs .noth
    jsr .far
    tay
    lda.l !ST+1,x
    jsr .place
    lda $C4
    ora #$80
    sta $C4
    lda $B5
    jsr .look
    ora #$20
    jsr .rocket
    lda $C4
    and #$7F
    sta $C4
    rts
.look:
    and #$02
    rts
.far:
    phx
    tax
    lda.l .heights,x
    plx
    rts
.eyes:                          ; 32 x 12 on the mountain's face
    lsr #2
    phx
    tax
    lda.l .blinks,x
    pha
    lda $02,s
    tax
    lda.l !ST,x
    ldy #$00
    jsr .place
    clc
    adc #$18
    sta $B6
    lda $B7
    sec
    sbc #$08
    sta $B7
    pla
    plx
    tay
    iny
    iny
    jmp .pair
.blinks:
    db $0C,$24,$28,$2C,$28,$24,$0C,$24,$28,$2C,$28,$24,$0C,$0C
.heights:
    db 0,14,28,41,54,67,80,92,104,115,126,137,148,158,168,178
.place:                         ; the cell A, Y pixels over its upper neighbour -> $B7, $B6 (0 = above the field)
    pha
    asl #4
    clc
    adc #$08
    sta $B7
    pla
    and #$F0
    sec
    sbc.b #32-!TROW
    sty $B6
    sec
    sbc $B6
    bcs +
    lda #$00
+   sta $B6
    rts
.rocket:                        ; its tile A, 16 x 32, $B6 its upper half
    ldy $B6
    beq ++
    cpy #!TROW-2
    bcc +
    pha
    phx
    jsr ar_oam_draw_put
    plx
    pla
+   pha
    lda $B6
    clc
    adc #$10
    sta $B6
    pla
    eor #$20
    phx
    jsr ar_oam_draw_put
    plx
++  rts
.pair:                          ; two sprites side by side: tiles A, Y
    phx
    phy
    jsr ar_oam_draw_put
    lda $B7
    clc
    adc #$10
    sta $B7
    pla
    jsr ar_oam_draw_put
    lda $B7
    sec
    sbc #$10
    sta $B7
    plx
    rts
.rise:
    db !SNOWRISE

