; SB5's OAM builder $C0:152E, its two loops made faster (tools/sb6/features/oam.py): same OAM shadow, high bits and
; counters, ~1/3 less time a sprite (with 4 players, their bombs and the enemies it is the main loop's biggest part).
;
; * oam_loop (JML at $C0:146A, M/X 8; back at $C0:14A3): the list of objects: blink, the object's place, colors, mapping (SB5's
;   $C0:152E), its pieces, its animation's timer (the fast way of $C0:1254: one tick, no new picture), SB5's order of
;   the kind $38 ones ($C0:1419).
; * oam_in: an object's pieces, all inside the screen, unrolled; oam_new: pieces [x, y, tile, attributes] (7 bytes) cut at the screen's edges.
; * oam_same: an object whose pieces and first OAM entry are last frame's: only x / y again.
; DB = the mapping's bank (WRAM mirrored below $2000), D = 0.
;
; SB5's variables: $54 high-bits byte ($0ABF +), $56 entries left in it, $57 entries left, $58 OAM offset ($08BF +),
; $5A attribute mask, $A5 the object, $AA pieces, $B5 / $B7 its place, $BD its mapping, $C3 its tiles, $C7 its colors.
; $AE (the builder's own scratch) = the high-bits byte being filled.

asar 1.90
hirom
org !ORG

!MOST = 16
!RTL  = $152D                 ; (an RTL of bank $C0: SB5's JSR routines called from here come back through it)

macro c0(addr)
    phk
    per ?back-1
    pea !RTL-1
    jml $C00000|<addr>
?back:
endmacro

oam_loop:
    jsl !STFIX                  ; (World 3's streamed enemies: asm/w3en.asm st_fix)
    ldy $049B
    jmp .test
.blink:
    dec a
    sta $085F,y
    bit #$01
    beq .shown
.hidden:
    lda #$FF
    tyx
    sta $7E2F4B,x
    jmp .drawn
.obj:
    lda $085F,y
    bne .blink
.shown:
    lda $049F,y
    beq .hidden
    sty $A5
    stz $A6
    tyx
    lda $05BF,x
    clc
    adc $067F,x
    sec
    sbc $0680,x
    sta $B7
    lda $05C0,x
    sbc #$00
    sta $B8
    stz $C6
    lda $06DF,x
    asl a
    sta $C7
    lda $04A0,x
    sta $A7
    and #$30
    tsb $C7
    bit $A7
    bvs .c6
    lda $03D4
    bra +
.c6:
    lda #$C6
+   sta $5A
    and #$30
    trb $C7
    rep #$20
    lda $055F,x
    sta $B5
    lda $073F,x
    sta $C3
    lda $7E2EEA,x
    sta $BD
    sep #$20
    lda $7E2F4A,x
    pha
    plb
    lda ($BD)
    beq .hidden                  ; no pieces: avoid wrapping the clipping loop to 256 and overwriting tasks
    sta $AA
    cmp $57
    bcs .drawn
    lda $A7
    bpl .new
    lda $57
    cmp $7E2F4B,x
    sta $7E2F4B,x
    bne .new
    jmp oam_same
.new:
    jmp oam_new
.pieces:                      ; (from them, M 8, X 16)
    sep #$10
    ldy $A5
.drawn:
    lda $1D1D                   ; (the pause)
    bne .still
    ldx $07A0,y                 ; its picture's frames left (0: the next picture, $FF: for ever)
    beq .slow
    inx
    beq .still
    lda $0800,y                 ; ticks a frame
    beq .still
    dec a
    bne .slow
    lda $079F,y
    beq .still
    dex
    dex
    txa
    sta $07A0,y
.still:
    lda $03D7,y
    cmp #$38
    beq .sort
    ldx $043B,y
    txy
.test:
    cpy #$60
    bcs +
    jmp .obj
+   jml $C014A3
.slow:
    %c0($1254)
    bra .still
.sort:
    lda $043B,y
    pha
    %c0($1419)
    ply
    bra .test

; (an object far enough from the screen's edges, at most !MOST pieces: no piece of it can be cut, all x < 256)
oam_in:
    rep #$30
    lda $AA
    and.w #$00FF
    asl a
    tax
    lda.l .ytab-2,x             ; its mapping's last !MOST pieces end with its own
    clc
    adc $BD
    pha
    lda.l .high-2,x
    pha
    lda.l .entry-2,x
    ldx $58
    ldy $BD
    stz $B0                     ; $B1 = colors << 8, $B3 = mask << 8
    stz $B2
    pha
    sep #$20
    lda $C7
    sta $B2
    lda $5A
    sta $B4
    rep #$20
    rts                         ; -> .w<pieces>
macro whole(n)
.w<n>:
    lda $0001+7*(<n>-1),y
    clc
    adc $B5
    sta $08BF+4*(<n>-1),x
    lda $0003+7*(<n>-1),y
    clc
    adc $B7
    sta $08C0+4*(<n>-1),x
    lda $0005+7*(<n>-1),y
    clc
    adc $C3
    and.w #$01FF
    sta $08C1+4*(<n>-1),x
    lda $0006+7*(<n>-1),y
    and $B3
    clc                         ; (a tile offset may be negative)
    adc $B1
    ora $08C1+4*(<n>-1),x
    sta $08C1+4*(<n>-1),x
endmacro
    %whole(16)
    %whole(15)
    %whole(14)
    %whole(13)
    %whole(12)
    %whole(11)
    %whole(10)
    %whole(9)
    %whole(8)
    %whole(7)
    %whole(6)
    %whole(5)
    %whole(4)
    %whole(3)
    %whole(2)
    %whole(1)
    lda $AA
    and.w #$00FF
    asl a
    asl a
    adc $58
    sta $58
    sep #$20
    lda $57
    sec
    sbc $AA
    sta $57
    ldx $54
    lda $0ABF,x
    sta $AE
    plx                         ; the high bits: entered at its first piece
    ply
    phx
    ldx $54
    rts                         ; -> .h<pieces>
macro size(n)
.h<n>:
    lsr $AE
    lda $0007+7*(16-<n>),y
    lsr a
    ror $AE
    dec $56
    bne +
    jsr .byte
+
endmacro
    %size(16)
    %size(15)
    %size(14)
    %size(13)
    %size(12)
    %size(11)
    %size(10)
    %size(9)
    %size(8)
    %size(7)
    %size(6)
    %size(5)
    %size(4)
    %size(3)
    %size(2)
    %size(1)
    lda $AE
    sta $0ABF,x
    stx $54
    jmp oam_loop_pieces
.byte:
    lda $AE
    sta $0ABF,x
    inx
    lda $0ABF,x
    sta $AE
    lda #$04
    sta $56
    rts
.entry:
    dw .w1-1,.w2-1,.w3-1,.w4-1,.w5-1,.w6-1,.w7-1,.w8-1
    dw .w9-1,.w10-1,.w11-1,.w12-1,.w13-1,.w14-1,.w15-1,.w16-1
.high:
    dw .h1-1,.h2-1,.h3-1,.h4-1,.h5-1,.h6-1,.h7-1,.h8-1
    dw .h9-1,.h10-1,.h11-1,.h12-1,.h13-1,.h14-1,.h15-1,.h16-1
.ytab:
    dw -105,-98,-91,-84,-77,-70,-63,-56,-49,-42,-35,-28,-21,-14,-7,0

oam_new:
    lda $B6
    ora $B8
    bne .cut
    lda $B5                     ; (the field's cells; pieces start at most 32 left, 31 right and 44 up of it; under the
    sec                         ;   screen's end they are hidden as they are)
    sbc #32
    cmp #193
    bcs .cut
    lda $B7
    sec
    sbc #44
    cmp #165
    bcs .cut
    lda $AA
    beq .cut
    cmp #!MOST+1
    bcs .cut
    rep #$20                    ; (pictures that draw nothing: one piece far away, x $4000 or -250)
    ldy #$01
    lda ($BD),y
    clc
    adc $B5
    cmp.w #$0100
    sep #$20
    bcs .cut
    jmp oam_in
.cut:
    rep #$10
    ldx $54
    lda $0ABF,x
    sta $AE
    ldx $58
    rep #$20
    ldy $BD
.piece:
    lda $0003,y
    clc
    adc $B7
    sta $B3
    adc.w #$000F
    cmp.w #$00F0
    bcs .off
    lda $0001,y
    adc $B5
    sta $B1
    adc.w #$000F
    cmp #$0110
    bcs .off
    lda $B1
    sta $08BF,x
    lda $B3
    sta $08C0,x
    lda $0005,y
    adc $C3
    and #$01FF
    sta $08C1,x
    sep #$20
    lda $0007,y
    and $5A
    clc
    adc $C7
    ora $08C2,x
    sta $08C2,x
    lsr $B2
    ror $AE
    lda $0007,y
    lsr a
    ror $AE
    inx
    inx
    inx
    inx
    dec $57
    dec $56
    beq .full
.next:
    dec $AA
    beq .done
    rep #$20
    tya
    clc
    adc.w #$0007
    tay
    bra .piece
.full:
    phx
    ldx $54
    lda $AE
    sta $0ABF,x
    inx
    stx $54
    lda $0ABF,x
    sta $AE
    lda #$04
    sta $56
    plx
    bra .next
.off:
    sep #$20
    phx
    ldx $A5
    lda #$FF
    sta $7E2F4B,x
    plx
    bra .next
.done:
    stx $58
    ldx $54
    lda $AE
    sta $0ABF,x
    jmp oam_loop_pieces

oam_same:
    ldx $54                     ; the high bits stay: the bytes turned 2 bits an entry
    ldy $AA
    lda $0ABF,x
.bits:
    lsr a
    bcc +
    ora #$80
+   lsr a
    bcc +
    ora #$80
+   dec $56
    bne +
    sta $0ABF,x
    inx
    lda #$04
    sta $56
    lda $0ABF,x
+   dey
    bne .bits
    sta $0ABF,x
    stx $54
    rep #$30
    ldx $58
    ldy $BD
    lda $AA
    and.w #$00FF
    cmp.w #!MOST+1
    bcs .many
    phx
    asl a
    tax
    lda.l .entry-2,x
    plx
    pha
    sep #$20
    rts                         ; -> .p<pieces>
.many:
    sep #$20
    lda $AA
    pha
-   lda $0001,y
    clc
    adc $B5
    sta $08BF,x
    lda $0003,y
    clc
    adc $B7
    sta $08C0,x
    rep #$20
    tya
    clc
    adc.w #$0007
    tay
    inx
    inx
    inx
    inx
    sep #$20
    dec $AA
    bne -
    pla
    sta $AA
    brl .end
macro piece(n)
.p<n>:
    lda $0001+7*(<n>-1),y
    clc
    adc $B5
    sta $08BF+4*(<n>-1),x
    lda $0003+7*(<n>-1),y
    clc
    adc $B7
    sta $08C0+4*(<n>-1),x
endmacro
    %piece(16)
    %piece(15)
    %piece(14)
    %piece(13)
    %piece(12)
    %piece(11)
    %piece(10)
    %piece(9)
    %piece(8)
    %piece(7)
    %piece(6)
    %piece(5)
    %piece(4)
    %piece(3)
    %piece(2)
    %piece(1)
.end:
    lda $57
    sec
    sbc $AA
    sta $57
    rep #$20
    lda $AA
    and.w #$00FF
    asl a
    asl a
    adc $58
    sta $58
    sep #$20
    jmp oam_loop_pieces
.entry:
    dw .p1-1,.p2-1,.p3-1,.p4-1,.p5-1,.p6-1,.p7-1,.p8-1
    dw .p9-1,.p10-1,.p11-1,.p12-1,.p13-1,.p14-1,.p15-1,.p16-1
end:

print "SYM oam_loop ", hex(oam_loop)
print "SYM end ", hex(end)
