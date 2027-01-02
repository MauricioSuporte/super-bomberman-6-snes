; Unpacks tools/sb6/pack.py's data into bank $7F while a screen loads (main loop only, never from an NMI / IRQ).
; JSL unpack: M/X 16-bit, A = source bank, X = source, Y = destination in $7F. A / X / Y lost, DB / D kept.
; Copies run with MVN (7 cycles a byte); the literals' MVN has the data's bank, so it sits in WRAM (!STUB).
asar 1.90
hirom
!STUB = $7FFC94                 ; MVN $7F,bank : RTL
!OFFS = $7FFC98                 ; word
!LEN  = $7FFC9A                 ; word

org !UNPACK
    jml unpack
    jml stage_unpack
    jml hud_unpack

; the stage's init (asm/modes.asm `stage`): the stage's data. Every register kept.
stage_unpack:
    php
    rep #$30
    pha
    phx
    phy
    sep #$20
    ldx.w #$0000                ; (the HUD's records: no mode is $FF)
stage_unpack_rec:
    lda.l rows,x
    beq stage_unpack_end
    cmp.l $7E1031
    bne stage_unpack_next
    phx
    jsr one
    plx
stage_unpack_next:
    inx #6
    bra stage_unpack_rec
stage_unpack_end:
    rep #$30
    ply
    plx
    pla
    plp
    rtl

; asm/hud.asm hud_load, before the stage's init: the HUD's data. Every register kept.
hud_unpack:
    php
    rep #$30
    pha
    phx
    phy
    ldx.w #$0000
    sep #$20
-   phx                         ; (one or more)
    jsr one
    plx
    inx #6
    lda.l rows,x
    cmp #$FF
    beq -
    brl stage_unpack_end

; record X; X 16-bit, M 8-bit out
one:
    rep #$20
    lda.l rows+4,x
    tay
    lda.l rows+1,x
    and #$00FF
    pha
    lda.l rows+2,x
    tax
    pla
    jsl unpack
    sep #$20
    rts
rows:                           ; [stage ($FF: the HUD's, the first ones), bank, source, destination] ... 0
    !ROWS
    db 0

unpack:
    phb
    pha
    sep #$20
    lda #$54
    sta.l !STUB
    lda #$7F
    sta.l !STUB+1
    lda $01,s
    sta.l !STUB+2
    lda #$6B
    sta.l !STUB+3
    lda $01,s
    pha
    plb                         ; DB = the data
    rep #$20
    pla
.token:
    lda $0000,x
    inx
    and #$00FF
    pha
    lsr #4
    jsr .ext
    beq .nolit
    dec a
    phb
    jsl !STUB
    plb
.nolit:
    lda $0000,x
    inx
    inx
    sta.l !OFFS
    cmp #$0000
    beq .done
    pla
    and #$000F
    jsr .ext
    clc
    adc #$0003                  ; pack.MIN - 1
    sta.l !LEN
    phx
    tya
    sec
    sbc.l !OFFS
    tax
    lda.l !LEN
    phb
    db $54, $7F, $7F            ; MVN $7F,$7F
    plb
    plx
    bra .token
.done:
    pla
    plb
    rtl

; A = 0-15 -> the whole count (Z set when 0)
.ext:
    cmp #$000F
    bne ++
-   sta.l !LEN
    lda $0000,x
    inx
    and #$00FF
    pha
    clc
    adc.l !LEN
    sta.l !LEN
    pla
    cmp #$00FF
    beq +
    lda.l !LEN
    rts
+   lda.l !LEN
    bra -
++  cmp #$0000
    rts
unpack_end:
print "SYM end ", hex(unpack_end)
