; Battle's REVENGE carts (SB6 Unity's; tools/sb6/features/battle_cart.py): bc_oam (from asm/arena.asm's ar_oam vector: after SB5's
; OAM builder, the head of who rides is an object of SB5's) adds the cart of each seat that is out and shows the head animation
; (!HEAD + way). Its tiles: a free OBJ page ($1D00 = $FF, marked $7E), taken when the first one comes, given back when the arena ends
; (SB5 clears the list). State $7F:F010 (docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!PG = $7FF010           ; its page (0 none), only right while !OK
!OK = $7FF011           ; the page is this one + $A5's complement: see .page
!AT = $7FF012           ; (word) tiles' first and attributes
!PX = $7FF014           ; (word)

bc_oam:
    php
    sep #$30
    lda.l $7E1031
    cmp #$74
    bne .out
    lda.l $7E1D1A
    lsr a
    bcc .out
    phb
    phd
    lda #$7E
    pha
    plb
    pea $0000
    pld
    stz $C5                     ; anyone riding?
    ldx #$04
.seat:
    lda.w $15A2,x
    bpl .next
    lda.w $17FA,x
    cmp #$FF
    beq .next
    tay
    lda.w $179A,x               ; (animation + the seat's first one, $1692)
    sec
    sbc.w $1692,x
    cmp #!HEAD
    bne .next
    inc $C5
    jsr .page
    beq .next
    phx
    jsr .cart
    plx
.next:
    dex
    bpl .seat
    lda $C5
    bne +
    lda.l !PG                   ; nobody any more: the page is free again
    beq +
    tax
    lda.w $1D00,x
    cmp #$7E
    bne ++
    lda.l !OK
    cmp #$A5
    bne ++
    lda #$FF
    sta.w $1D00,x
++  lda #$00
    sta.l !PG
    sta.l !OK
+   pld
    plb
.out:
    plp
    jml !NEXT

; the page with its tiles -> Z clear = there is one (X, Y kept)
.page:
    lda.l !OK
    cmp #$A5
    bne .find
    phx
    lda.l !PG
    tax
    lda.w $1D00,x
    plx
    cmp #$7E
    bne .find
    lda #$01
    rts
.find:
    phx
    phy
    ldx #$0F
-   lda.w $1D00,x
    cmp #$FF
    beq .take
    dex
    bne -
    ply
    plx
    lda #$00
    sta.l !OK
    rts
.take:
    lda #$7E
    sta.w $1D00,x
    txa
    sta.l !PG
    lda #$A5
    sta.l !OK
    rep #$30
    lda.l !PG
    and.w #$000F
    asl #5
    ora.w #$3000                ; priority 3, palette 0
    sta.l !AT
    lda.l !PG
    and.w #$000F
    xba
    asl a
    ora.w #$6000
    sta.l !PX
    ldy.w #!TILES&$FFFF
    phb
-   lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0100
    sta.l $7E8002,x
    lda.l !PX
    sta.l $7E8004,x
    clc
    adc.w #$0080
    sta.l !PX
    txa
    clc
    adc.w #$8006
    tyx
    tay
    lda.w #$00FF
    db $54, $7E, !TILES>>16     ; MVN $7E <- the tiles' bank
    txy
    lda.l $7E0357
    clc
    adc.w #$0106
    and.w #$3FFF
    sta.l $7E0357
    cpy.w #(!TILES&$FFFF)+$0400
    bcc -
    plb
    sep #$30
    ply
    plx
    lda #$01
    rts

; seat X, its object Y
.cart:
    lda.w $1632,x
    dec a
    and #$03
    tax
    lda.l heads,x
    sta $C6
    stz $C7
    rep #$20
    lda.w $055F,y
    sta $B5                     ; x (16-bit: it comes from outside the screen)
    lda.w $05BF,y
    sta $B7
    lda.l !AT
    sta $C3
    sep #$20
    lda $69                     ; its flame: 3 pictures, 6 frames each
-   sec
    sbc #18
    bcs -
    adc #18
    ldy #$00
-   sec
    sbc #6
    bcc +
    iny
    bra -
+   tyx
    lda.l flames,x
    sta $C8
    ldx $C6
.piece:
    lda.l pieces,x
    cmp #$80
    beq .done
    lda $57
    beq .done
    lda.l pieces,x
    jsr .signed
    clc
    adc $B5
    sta $B9                     ; x
    cmp.w #$0100
    bcc +
    cmp.w #$FFF1
    bcs +
    sep #$20
    bra .skip
+   sep #$20
    lda.l pieces+1,x
    jsr .signed
    clc
    adc $B7
    sta $BB
    cmp.w #$00E0
    bcc +
    cmp.w #$FFF1
    bcs +
    sep #$20
    bra .skip
+   sep #$20
    lda.l pieces+3,x
    sta $BD
    and #$04
    beq +
    lda $C8
    bra ++
+   lda.l pieces+2,x
++  sta $BE
    phx
    jsr .put
    plx
.skip:
    inx
    inx
    inx
    inx
    bra .piece
.done:
    rts
.signed:                        ; A -> 16-bit A
    rep #$20
    and.w #$00FF
    cmp.w #$0080
    bcc +
    ora.w #$FF00
+   rts

; a sprite at $B9, $BB: tile $BE, $BD bit 0 = 16x16, bit 1 = turned (asm/arena2.asm ar_oam_draw_put)
.put:
    lda #$80
    sec
    sbc $57
    dec $57
    pha
    rep #$30
    and.w #$00FF
    asl a
    asl a
    tay
    sep #$20
    lda $B9
    sta.w $08BF,y
    lda $BB
    sta.w $08C0,y
    lda $BD
    and #$02
    beq +
    lda #$40
+   xba
    lda $BE
    rep #$20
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
    lda.l masks,x
    and.w $0ABF,y
    sta.w $0ABF,y
    lda $BD
    lsr a
    bcc +
    lda.l bigs,x
    ora.w $0ABF,y
    sta.w $0ABF,y
+   lda $BA
    beq +
    lda.l lefts,x
    ora.w $0ABF,y
    sta.w $0ABF,y
+   rts

masks:  db $FC,$F3,$CF,$3F
bigs:   db $02,$08,$20,$80
lefts:  db $01,$04,$10,$40
flames: db $0C,$0D,$1C
heads:  db !HEADS
pieces: db !PIECES

print "SYM bc_oam ", hex(bc_oam)
print "SYM end ", hex(end)
end:
