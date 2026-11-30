; World 2 (tools/sb6/features/world2.py): 2-1's bomb enemy and magnets.
;
; Bomb enemy = SB5's 1-3 enemy (type 02's record in type $0B's slot): it walks, now and then becomes a bomb
; ($C3:0F09-$0FC6, animations $0A, 9), explodes, stays hidden until its flames are gone, comes back (animation $0B).
; SB5 only makes it immune ($15A2 bit 2: no flame test at $C3:4BB2) once the bomb is there; w2_safe (JSL from
; $C3:0F1E, X = actor) does it from the transformation's start, and w2_back ends it once it is back (SB5 ended it at
; $C3:0FB8, its flames' last frame: it burnt itself).
;
; Magnets (!COUNT cells w2_cells): each faces a way (!SMDIR, 0 right 1 down 2 left 3 up; asm/magnet.asm sm_pull only
; pulls bombs on that side). w2_magnets_start (JSL, world1's op FF 1A F6 8) starts a task that turns a magnet a
; quarter clockwise each time a flame reaches it ($1052 & 7, as SB5's own arrow floors at $C1:5503) and redraws its
; metatile (!FIRST + way). It ends with the stage.

asar 1.90
hirom

!SMLATCH = !SMDIR+!COUNT     ; frames until a flame turns it again
!HOLD    = 40

org !C5

w2_safe:
    lda $15A2,x
    ora #$04
    sta $15A2,x
    lda #$00                    ; SB5's
    sta $164A,x
    rtl

; JSL from $C3:0FE0 (back: its animation $0B is over): vulnerable again
w2_back:
    lda $15A2,x
    and #$FB
    sta $15A2,x
    lda #$02                    ; SB5's
    sta $1EDD,x
    rtl

; The gate (JSL, world1's clear op on 2-1): as SB6 Unity's EndStageGate, !GATEWAIT frames, its sound (game_sfx's clip,
; loaded into the voices' ring meanwhile) with the half open tiles, !GATEMID frames, the open ones; then its bottom
; middle cell !GATECELL is floor (asm/world1.asm portal_task puts the undrawn portal there)
w2_gate_start:
    php
    sep #$30
    lda #$00
    sta.l !GATETIME
    jsl $C020A1
    dl w2_gate
    db $60
    plp
    rtl

w2_gate:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE
    bne .over
    lda.l !GATETIME
    inc
    sta.l !GATETIME
    cmp #$01
    bne +
    lda #$03
    jsr gate_sound
    bra .end
+   cmp #!GATEWAIT
    bne +
    lda #$02
    jsr gate_sound
    ldx #$00
    jsr gate_draw
    bra .end
+   cmp #!GATEWAIT+!GATEMID
    bne .end
    ldx #$06
    jsr gate_draw
    lda #$00
    sta $1052+!GATECELL
.over:
    jsl $C021CE
.end:
    plb
    plp
    rtl

; A = the request game_sfx's gs_sound reads with group 2 $33 (PKIND)
gate_sound:
    sta.l $7FFB14
    lda #$02
    xba
    lda #$33
    jsl $C00CED
    sep #$30
    lda #$00
    sta.l $7FFB14
    rts

; the gate's six cells = the six metatiles at gate_ids + X
gate_draw:
    ldy #$06
-   phy
    phx
    lda.l gate_ids,x
    pha
    lda.l gate_cells,x
    tax
    stx $AE
    pla
    pha
    sta.l $7E2400,x
    sta.l $7E2500,x
    lda $1B7C
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    plx
    ply
    inx
    dey
    bne -
    rts

gate_cells:
    db !GATECELLS,!GATECELLS
gate_ids:
    db !GATEIDS

w2_magnets_start:
    php
    sep #$30
    ldx #!COUNT-1
-   lda.l w2_ways,x
    sta.l !SMDIR,x
    lda #$00
    sta.l !SMLATCH,x
    dex
    bpl -
    jsl $C020A1
    dl w2_magnets
    db $60                      ; skipped ($C020A1 returns past the dl)
    plp
    rtl

w2_magnets:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE
    beq +
    jsl $C021CE                 ; stage over: end the task
    bra .end
+   ldx #!COUNT-1
.magnet:
    phx
    lda.l w2_cells,x
    tax
    lda $1052,x
    bit #$07
    beq .off
    and #$F8                    ; (SB5 leaves the mark, $83, on a hard block for good)
    sta $1052,x
    plx
    lda.l !SMLATCH,x
    pha
    lda #!HOLD
    sta.l !SMLATCH,x
    pla
    bne .next                   ; (still the same explosion)
    lda.l !SMDIR,x
    inc
    and #$03
    sta.l !SMDIR,x
    jsr draw
    bra .next
.off:
    plx
    lda.l !SMLATCH,x
    beq .next
    dec
    sta.l !SMLATCH,x
.next:
    dex
    bpl .magnet
.end:
    plb
    plp
    rtl

; magnet X's metatile on the field (and in SB5's maps, so that it stays)
draw:
    phx
    lda.l !SMDIR,x
    clc
    adc #!FIRST
    pha
    lda.l w2_cells,x
    sta $AE
    tax
    pla
    pha
    sta.l $7E2400,x
    sta.l $7E2500,x
    lda $1B7C
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    plx
    rts

w2_cells:
    db !CELLS
w2_ways:
    db !WAYS

end:
print "SYM w2_safe ", hex(w2_safe)
print "SYM w2_back ", hex(w2_back)
print "SYM w2_magnets_start ", hex(w2_magnets_start)
print "SYM w2_gate_start ", hex(w2_gate_start)
print "SYM end ", hex(end)
