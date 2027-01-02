; The title's attract demo (tools/sb6/features/demo.py): 32 s without a pad, one of SB6's stages played by four COMs, in turn a stage
; of Worlds 1 to 3 (Normal Game's HUD) and a stage and layout of Battle Mode. Characters and colors at random, locked ones too.
; SB5's (one bomber, 16 of its own stages) began at the same place, $C5:6EF3, and ended by a task of stage 1-1's script.
asar 1.90
hirom

!D     = $7FF0A8        ; $D1 chosen, $D2 on, $D3 leaving; anything else: no demo (RAM's first contents included)
!CNT   = !D+1           ; (word) frames left
!R     = !D+3           ; (word) random
!T     = !D+5           ; scratch
!S_CNT = !D+6           ; what is put back at the end: $0129, $7E:625B, the difficulty, SB5's flags 0-7, the character select's, Battle's choices
!S_COM = !D+7
!S_DIF = !D+8
!S_FLG = !D+9
!S_PK  = !D+10          ; 13 bytes
!S_CFG = !D+23          ; CFGN bytes ($7F:F0A8-$F0E9)
!SEED  = $307F62        ; battery: a word counted up by every demo (the console always starts the same way)
!PK1   = $7FFF01        ; asm/picker.asm !on, !char, !col
!FLAGS = $7E2900        ; flag 5: no save, no clear when the stage ends; flag 6: SB5's own demo (1-1's script: one bomber)

org !ORG

; $C5:6EF3, M/X 8-bit: everything for the mode in $1031 (the mode change follows)
dm_start:
    phb
    phx
    phy
    lda.l $7E0129
    sta.l !S_CNT
    lda.l $7E625B
    sta.l !S_COM
    lda.l !DIFF
    sta.l !S_DIF
    lda.l !FLAGS
    sta.l !S_FLG
    ldx #12
-   lda.l !PK1,x
    sta.l !S_PK,x
    dex
    bpl -
    ldx #!CFGN-1
-   lda.l !CFG,x
    sta.l !S_CFG,x
    dex
    bpl -
    rep #$20
    lda.l !SEED
    inc a
    sta.l !SEED
    eor.l $7E0068
    sta.l !R
    sep #$20
    lda #$FF
    ldx #$03
-   sta.l !PK1+1,x
    dex
    bpl -
    ldx #$03
.seat:
    lda #!NCELL                 ; a character nobody has
    jsr pick
    inc a
    ldy #$04
    phx
    ldx #$03
-   cmp.l !PK1+1,x
    beq .again
    dex
    bpl -
    plx
    sta.l !PK1+1,x
    phx
    tax
    lda.l chcol-1,x
    plx
    jsr pick
    sta.l !PK1+7,x
    dex
    bpl .seat
    bra .seats
.again:
    plx
    bra .seat
.seats:
    lda #$01                    ; (5P: out)
    sta.l !PK1+5
    lda #$04
    sta.l !PK1+11
    sta.l $7E0129
    lda #$01
    sta.l !PK1
    lda.l !FLAGS
    and #$9F
    sta.l !FLAGS
    lda #$00
    sta.l $7E631A
    sta.l $7FFDB0
    lda.l !SEED
    lsr a
    bcs .normal
    ldx #!CFGN-1                ; Battle: SB6's own rules, four COMs
-   lda.l !T_DEFAULT,x
    sta.l !CFG,x
    dex
    bpl -
    lda #$01
    sta.l !CFG+!C_SEAT
    lda #24
    jsr pick
    sta.l !CFG+!C_STAGE
    lda #5
    jsr pick
    sta.l !CFG+!C_LAYOUT
    jsl !BM_HAND
    lda #$74
    bra .set
.normal:
    lda #$01
    sta.l !DIFF
    lda #$03                    ; (the COMs: HARD)
    sta.l $7E625B
    lda #$7E                    ; SB5's reset of the players (asm/coop.asm c4_tail: four of them)
    pha
    plb
    jsl $C4286F
    lda #!NSTAGE
    jsr pick
    tax
    lda.l stages,x
.set:
    sta.l $7E1031
    lda #$D1
    sta.l !D
    ply
    plx
    plb
    rtl

pick:                           ; A = 0 .. A - 1 at random. M/X 8-bit, X kept
    sta.l !T
    phx
    rep #$20
    lda.l !R                    ; R = 5 R + $3619, its high byte modulo A
    asl a
    asl a
    clc
    adc.l !R
    clc
    adc.w #$3619
    sta.l !R
    sep #$20
    xba
-   cmp.l !T
    bcc +
    sbc.l !T
    bra -
+   plx
    rts

; $C4:2A6B (every bomber about to appear, A = its seat, DB for WRAM, M/X 8-bit): a player's seat is a COM's
dm_seat:
    sta $8D
    tax
    lda.l !D
    cmp #$D2
    bne .stock
    cpx #$04
    bcs .stock
    lda.l $7E15A2,x
    bit #$01
    beq .stock
    eor #$03
    sta.l $7E15A2,x
    cpx #$00
    bne .stock
    lda.l $7E1031
    cmp #$74
    beq .stock
    lda $8D                     ; the first one: what SB5's Battle and its own demo ($C5:6D9F) start for the COMs: their state, the task
    pha                         ; that maps the danger
    phx
    phy
    jsl $C4003F
    jsl $C020A1
    dw $007B
    db $C4,$60                  ; (its bank, its priority: skipped on the way back)
    ply
    plx
    pla
    sta $8D
.stock:
    lda.l $7E15A2,x
    rtl

; $C0:313F (every change of mode): the demo's stage opens, then whatever comes next is the title
dm_gate:
    php
    sep #$30
    lda.l !D
    cmp #$D1
    beq .open
    cmp #$D2
    beq .close
    cmp #$D3
    beq .close
    plp
    jml !GATE
.open:
    lda #$D2
    sta.l !D
    rep #$20
    lda.w #1920
    sta.l !CNT
    plp
    jml $C030F9
.close:
    phx
    lda #$00
    sta.l !D
    lda #$02
    sta.l $7E1031
    lda #$00
    sta.l $7E1D1E
    lda.l !S_CNT
    sta.l $7E0129
    lda.l !S_COM
    sta.l $7E625B
    lda.l !S_DIF
    sta.l !DIFF
    lda.l !S_FLG
    sta.l !FLAGS
    ldx #12
-   lda.l !S_PK,x
    sta.l !PK1,x
    dex
    bpl -
    ldx #!CFGN-1
-   lda.l !S_CFG,x
    sta.l !CFG,x
    dex
    bpl -
    plx
    plp
    jml $C030F9

; every frame, before the game's tasks: a new button, or its time is over: the title
dm_tick:
    php
    sep #$30
    lda.l !D
    cmp #$D2
    beq .on
    cmp #$D3
    beq .leave
    cmp #$D1
    beq .out
    lda #$00
    sta.l !D
.out:
    plp
    jml !TICK
.on:
    phx
    lda #$00
    ldx #$04
-   ora.l $7E0036,x
    dex
    bpl -
    sta.l !T
    lda #$00                    ; the pads do nothing else
    ldx #$0E
-   sta.l $7E0031,x
    dex
    bpl -
    plx
    lda.l $7E0300
    cmp #$0F
    bne .out
    lda.l !T
    bne .leave
    lda.l !CNT+1                ; (not before the stage has started: SB5 reads the flag for its clock too)
    cmp #$06
    bcs +
    lda.l !FLAGS
    ora #$20
    sta.l !FLAGS
+   rep #$20
    lda.l !CNT
    dec a
    sta.l !CNT
    sep #$20
    bne .out
.leave:
    lda.l !FLAGS
    ora #$20
    sta.l !FLAGS
    lda #$D3
    sta.l !D
    lda #$02
    sta.l $7E1031
    lda.l $7E1D1E
    ora #$04
    sta.l $7E1D1E
    bra .out

chcol:
    db !CHCOL
stages:
    db !STAGES
end:
print "SYM dm_start ", hex(dm_start)
print "SYM dm_seat ", hex(dm_seat)
print "SYM dm_gate ", hex(dm_gate)
print "SYM dm_tick ", hex(dm_tick)
print "SYM end ", hex(end)
