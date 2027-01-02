; Search bombs in the air: their shadow on the ground (tools/sb6/features/search_shadow.py; Unity's SearchBomb.cs
; GroundShadow: always under the bomb, at ground height while it is thrown, none while it is carried).
; JSL from $C0:0B5D (main loop, after SB5's OAM builder and the older hooks): $57 = OAM entries free. A search bomb =
; a bomb slot in use (fuse $0E40, not carried: $0E90 bit 6) whose object shows type 0 animation 5. The shadow = SB5's
; quarter shadow tile drawn four times (14 x 8 pixels) after the last entry used, so behind every other sprite.
asar 1.90
hirom
org !ORG

sh_oam:
    jsl !OAM
    php
    sep #$30
    lda.l $7E0ECC               ; no search bomb out: nothing (the type stays in a slot after its bomb)
!i = 1
while !i < 20
    ora.l $7E0ECC+!i
    !i #= !i+1
endif
    and #$40
    bne +
    plp
    rtl
+   phb
    lda #$7E
    pha
    plb
    ldx #19
.slot:
    lda.w $0E40,x
    beq .next
    lda.w $0ECC,x
    and #$40
    beq .next
    lda.w $0E90,x
    and #$40
    bne .next
    ldy.w $0E2C,x
    lda.w $079F,y
    cmp #$05                    ; (its owner's first bomb only, SB5's rule)
    bne .next
    lda.w $04FF,y
    bne .next
    lda.w $0560,y               ; off the screen's sides (a thrown bomb wraps round)
    bne .next
    lda.w $055F,y
    cmp #$08
    bcc .next
    cmp #$F9
    bcs .next
    lda.w $05C0,y
    bne .next
    lda.w $05BF,y
    cmp #$10
    bcc .next
    cmp #$D8
    bcs .next
    lda $57
    cmp #$08
    bcc .out
    phx
    jsr draw
    plx
.next:
    dex
    bpl .slot
.out:
    plb
    plp
    rtl

; object Y's shadow (DB $7E, M/X 8): 4 entries
draw:
    lda.w $055F,y
    sta $B5
    lda.w $05BF,y
    sta $B6
    lda.w $06DF,y               ; its colors and first tile
    asl a
    ora #$20
    sta $C4
    stz $C3
    rep #$20
    lda.w $073F,y
    and.w #$01FF
    ora $C3
    clc
    adc.w #!TILE
    sta $C3
    sep #$20
    lda #$03
    sta $B8
.piece:
    lda #$80
    sec
    sbc $57
    dec $57
    sta $B3
    ldx $B8
    rep #$10
    rep #$20
    and.w #$00FF
    asl a
    asl a
    tay
    sep #$20
    lda $B5
    clc
    adc.l .dx,x
    sta.w $08BF,y
    lda $B6
    clc
    adc.l .dy,x
    sta.w $08C0,y
    lda $C3
    sta.w $08C1,y
    lda $C4
    ora.l .flip,x
    sta.w $08C2,y
    sep #$10
    lda $B3                     ; 8 x 8, x < 256: both high bits clear
    lsr a
    lsr a
    tay
    lda $B3
    and #$03
    tax
    lda.w $0ABF,y
    and.l .mask,x
    sta.w $0ABF,y
    dec $B8
    bpl .piece
    rts
.dx:
    db $F9,$FF,$F9,$FF
.dy:
    db $FD,$FD,$03,$03
.flip:
    db $00,$40,$80,$C0
.mask:
    db $FC,$F3,$CF,$3F
end:
print "SYM sh_oam ", hex(sh_oam)
print "SYM end ", hex(end)
