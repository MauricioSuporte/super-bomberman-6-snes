; 3-3, after SB5 finishes OAM. Reuse 3-6's page loader and release it before
; the chip animation. Inspect eight collision cells per update, one full pass
; in 26 ticks. $7F:E400 is otherwise the clown palette / 3-1 wake table.
!OCC = $7FE400
!OBT = $7FE1B0
!OBX = $7FE1B1
!OBY = $7FE1B2
!ORD = $7FE1B3
el_show:
    rep #$20
    lda.l !ELF
    inc a
    sta.l !ELF
    sep #$20
    lda.l !ELW
    tax
    ldy #$08
.scan:
    lda.l $7E1052,x
    cmp #$30
    beq .save
    lda.l !OCC,x
    cmp #$30
    bne .empty
    lda.l !ORD
    beq .empty
    txa
    and #$F0
    clc
    adc #20
    sta.l !OBY
    txa
    asl a
    asl a
    asl a
    asl a
    clc
    adc #8
    sta.l !OBX
    lda #40
    sta.l !OBT
.empty:
    lda #$00
.save:
    sta.l !OCC,x
    inx
    dey
    bne .scan
    cpx #$D0
    bcc +
    ldx #$00
    lda #$01
    sta.l !ORD
+   txa
    sta.l !ELW
    lda $57
    cmp #$08
    bcs +
    rts
+   lda #$AA
    sta.l $7E0ADD
    sta.l $7E0ADE
    lda.l !OBT
    beq .school
    dec a
    sta.l !OBT
    lda.l !OBY
    cmp #44
    bcc .school
    dec a
    sta.l !OBY
    sta.l $7E08C0+4*126
    clc
    adc #7
    sta.l $7E08C0+4*127
    lda.l !OBX
    sta.l $7E08BF+4*126
    clc
    adc #6
    sta.l $7E08BF+4*127
    lda #4
    jsr el_base
    rep #$20
    lda.l !ELE
    sta.l $7E08C1+4*126
    sta.l $7E08C1+4*127
    sep #$20
.school:
    ; SB5 retains unused OAM entries. Hide the school even between passes.
    ldx #20
    lda #$E0
.hide:
    sta.l $7E08C0+4*120,x
    dex
    dex
    dex
    dex
    bpl .hide
    lda.l !ELF+1
    and #$03
    bne .out
    lda #$00
    jsr el_base
    ; The tail travels past 255 pixels. Clip before narrowing to OAM X.
    rep #$20
    lda.l !ELF
    and #$00FF
    asl a
    asl a
    sta.l !ELQ
    sep #$20
    lda.l !ELF+1
    and #$04
    beq +
    lda.l !ELE+1
    ora #$40
    sta.l !ELE+1
+   ldx #20
.loop:
    rep #$20
    lda.l !ELQ
    sec
    sbc.l .offset,x
    cmp #$00F0
    sep #$20
    bcs .next
    pha
    lsr a
    lsr a
    eor #$FF
    sec
    adc.l .depth,x
    sta.l $7E08C0+4*120,x
    lda.l !ELE+1
    bit #$40
    beq +
    pla
    eor #$FF
    sec
    sbc #$0F
    bra ++
+   pla
++  sta.l $7E08BF+4*120,x
    txa
    and #$04
    lsr a
    ora.l !ELE
    sta.l $7E08C1+4*120,x
    lda.l !ELE+1
    sta.l $7E08C2+4*120,x
.next:
    dex
    dex
    dex
    dex
    bpl .loop
.out:
    rts
.offset:
    db 0,0,0,0, 19,0,0,0, 23,0,0,0, 41,0,0,0, 55,0,0,0, 61,0
.depth:
    db 147,0,0,0, 126,0,0,0, 168,0,0,0, 150,0,0,0, 118,0,0,0, 181
