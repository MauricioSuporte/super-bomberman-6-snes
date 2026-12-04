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

; The gate (JSL, world1's clear op on 2-1): as SB6 Unity's EndStageGate, !GATEWAIT frames, Exit Open (game_sfx's clip,
; loaded into the voices' ring meanwhile), !GATESTEP frames, Gate Opening (2-2's) with the half open tiles, !GATEMID frames, the open ones; then its bottom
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

!WTMP5 = !LIGHT+3             ; 2-5's light (w25_light) and gate: scratch (w2_gate's 2-5 path)
!LPREV = !LIGHT+1             ; a flame on the switch last frame
!LKEPT = !LIGHT+2             ; 1 once the task ran its first frame (the darkness on)

w2_gate:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE
    beq +
    cmp #!STAGE3
    beq +
    cmp #!STAGE4
    beq +
    cmp #!STAGE5
    beq +
    jmp .over
+   lda.l !GATETIME
    inc
    sta.l !GATETIME
    cmp #$01
    bne +
    lda #$03
    jsr gate_sound
    bra .end
+   cmp #!GATEWAIT
    bne +
    lda #$02                    ; unlocked: Exit Open
    jsr gate_sound
    bra .end
+   cmp #!GATEWAIT+!GATESTEP
    bne +
    pha
    lda #$04                    ; it opens: Gate Opening (2-2's)
    jsr gate_sound
    pla
+   pha
    lda.l $7E1031
    cmp #!STAGE4
    beq .four
    cmp #!STAGE5
    bne +
    jmp .five
+   pla
    cmp #!GATEWAIT+!GATESTEP
    bne +
    ldx #$00
    bra .draw
+   ldx #$06
    cmp #!GATEWAIT+!GATESTEP+!GATEMID
    beq .draw
    ldx #$0C                    ; (2-3's third picture)
    cmp #!GATEWAIT+!GATESTEP+2*!GATEMID
    bne .end
.draw:
    lda.l $7E1031
    cmp #!STAGE3
    bne +
    phx
    txa
    clc
    adc #$12                    ; 2-3's pictures: after 2-1's two and 2-2's one
    tax
    jsr gate_draw
    plx
    cpx #$0C
    bra ++
+   phx
    jsr gate_draw
    plx
    cpx #$06
++  bne .end
    lda #$00
    sta $1052+!GATECELL
.over:
    jsl $C021CE
.end:
    plb
    plp
    rtl
; 2-4: one cell, its pictures 1 .. 7 (7 open) every !GATE4STEP frames from the Gate Opening sound on
.four:
    pla
    sec
    sbc #!GATEWAIT+!GATESTEP
    bcc .end
    bit #!GATE4STEP-1
    bne .end
    lsr
    lsr
    inc                         ; (picture 0 = closed, in the map: 1 .. 7 from the sound on)
    cmp #$08
    bcs .end
    pha
    tax
    lda.l gate4_ids,x
    pha
    ldx #!GATECELL4
    stx $AE
    sta.l $7E2400,x
    sta.l $7E2500,x
    lda $1B7C
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    pla
    cmp #$07
    bne .end
    lda #$00
    sta $1052+!GATECELL4
    bra .over

; 2-5: the six cells, its pictures 1 .. !GATE5PICS (the last open) every !GATE5STEP frames from the Gate Opening sound on
; (Unity's EndStageGateAnimated: the stairs sink in 0.5 s)
.five:
    pla
    sec
    sbc #!GATEWAIT+!GATESTEP
    bcc .end5
    ldy #$00
-   cmp #!GATE5STEP
    bcc +
    sbc #!GATE5STEP
    iny
    bra -
+   cmp #$00
    bne .end5
    cpy #!GATE5PICS
    bcs .end5
    phy                         ; picture Y + 1 (0 = closed, in the map)
    tya
    asl
    sta.l !WTMP5
    asl
    clc
    adc.l !WTMP5
    adc #!GATE5OFF
    tax
    jsr gate_draw
    pla
    cmp #!GATE5PICS-1
    bne .end5
    lda #$00
    sta $1052+!GATECELL
    jsl $C021CE
.end5:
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

gate_cells:                     ; (the six cells once for each picture of gate_ids)
    db !GATECELLS
gate_ids:
    db !GATEIDS
gate4_ids:
    db !GATE4IDS

; 2-2's hatch (JSL, world1's clear op): as SB6 Unity's EndStageGateAnimated: !HWAIT frames, the unlocking sound (2-1's
; clip), !HSTEP frames, then portal_task (asm/world1.asm, !HREQ) makes the portal object, which is the hatch sliding away
; (features/portal.py HATCH_*) once an OBJ palette is free; !HLOAD frames later (its tiles are in VRAM) the open picture and
; the hatch's sound, !HPASS frames later the bottom middle cell is floor (the object marks it a portal at its end)
w2_hatch_start:
    php
    sep #$30
    lda #$00
    sta.l !GATETIME
    sta.l !HREQ
    sta.l !HMADE
    jsl $C020A1
    dl w2_hatch
    db $60
    plp
    rtl

w2_hatch:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE2
    bne .over
    lda.l !HMADE
    bne .slide
    lda.l !GATETIME
    cmp #!HWAIT+!HSTEP
    bcs .end                    ; (waits for portal_task)
    inc
    sta.l !GATETIME
    cmp #$01
    bne +
    lda #$03
    jsr gate_sound
    bra .end
+   cmp #!HWAIT
    bne +
    lda #$02
    jsr gate_sound
    bra .end
+   cmp #!HWAIT+!HSTEP
    bne .end
    lda #$01
    sta.l !HREQ
    bra .end
.slide:
    inc
    sta.l !HMADE
    cmp #!HLOAD+1
    bne +
    lda #$04
    jsr gate_sound
    ldx #$0C
    jsr gate_draw
    bra .end
+   cmp #!HLOAD+!HPASS+1
    bne .end
    lda #$00
    sta $1052+!GATECELL
.over:
    jsl $C021CE
.end:
    plb
    plp
    rtl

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

; $C0:3638 (the field's set-up, A / X 16-bit): the theme $1B7D's metatile and collision tables ($99 / $9C, bank $D0).
; SB5's ids 1-$2B have a word each at $D0:0000 / $D0:8000; !THEMEX (2-5, features/sb1_stages.py "sb6_2-5") is past them.
w2_theme:
    lda $1B7D
    and.w #$00FF
    cmp.w #!THEMEX
    beq .own
    dec
    asl
    tax
    lda $D00000,x
    sta $99
    lda $D08000,x
    sta $9C
    rtl
.own:
    lda.w #!THEMEMT
    sta $99
    lda.w #!THEMECT
    sta $9C
    rtl

; ---------------------------------------------------------------------------
; 2-5's light (features/world2.py SWITCH5; SB6 Unity's SwapGroundTileBlackoutHandler) with SB5's Battle stage 4 darkness
; (op FF 22 / FF 26 / FF 27 of its load script) without its spotlights. w25_light_start (world1's op FF 1A F6 10, stage
; start): dark (!LIGHT 0, as Unity's start) and a task that every frame toggles the light when a flame comes onto the
; switch cell ($1052 & 7 from 0): the switch's metatile (!SWLIT / !SWDARK, $7E:2400 / 2500, drawn as the gate's) and the
; darkness. Dark = the fixed color (!DKC each channel) subtracted from BG2 (the field), BG3 and the backdrop outside color
; window 1 (BG1, the flames' layer here, and every sprite stay lit); window 1 per line from HDMA channel 7 (as 1-7's
; darkness, asm/sb1_enemies.asm), a fixed table (w25_win): the HUD's lines (whole lines), its lives tab (its columns),
; then no window down to the bottom. The stage's set-up ($C0:322E) clears $033E / the color math of the next stage.
!SPSV = !LIGHT+$0C            ; $7F:EAB0: saved $0308, $0313-$0317
w25_light_start:
    php
    sep #$30
    lda #$00
    sta.l !LIGHT
    sta.l !LPREV
    sta.l !LKEPT
    jsl $C020A1
    dl w25_light
    db $60
    plp
    rtl

w25_light:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE5
    beq +
    jsl $C021CE                 ; (another stage: the task ends)
    bra .end
+   lda.l !LKEPT
    bne .run
    lda #$01
    sta.l !LKEPT
    jsr w25_dark                ; (dark at the start)
    bra .end
.run:
    lda $1052+!SWCELL
    and #$07
    beq +
    lda.l !LPREV
    bne .end
    lda #$01
    sta.l !LPREV
    lda.l !LIGHT
    eor #$01
    sta.l !LIGHT
    jsr w25_switch
    lda.l !LIGHT
    beq ++
    jsr w25_lit
    bra .end
++  jsr w25_dark
    bra .end
+   sta.l !LPREV
.end:
    plb
    plp
    rtl

; dark: the shadows kept, channel 7 on (window 1, w25_win), the color math; M/X 8-bit, DB $80
w25_dark:
    lda.w $0308
    sta.l !SPSV
    lda.w $0313
    sta.l !SPSV+1
    lda.w $0314
    sta.l !SPSV+2
    lda.w $0315
    sta.l !SPSV+3
    lda.w $0316
    sta.l !SPSV+4
    lda.w $0317
    sta.l !SPSV+5
    lda #$41                    ; HDMA 7: window 1 left / right per line, indirect (w25_win's pairs, this bank)
    sta.l $004370
    lda #$26
    sta.l $004371
    rep #$20
    lda.w #w25_win
    sta.l $004372
    sep #$20
    lda.b #w25_win>>16
    sta.l $004374
    sta.l $004377
    lda.l !SPSV
    and #$0F
    ora #$20                    ; color window: window 1
    sta.w $0308
    lda #$20                    ; no color math inside it; the fixed color
    sta.w $0313
    lda #$A6                    ; subtract, on BG2, BG3, the backdrop
    sta.w $0314
    lda #!DKC
    sta.w $0315
    sta.w $0316
    sta.w $0317
    lda.w $033E                 ; channel 7 on (SB5 reloads $0AEA from $033E)
    ora #$80
    sta.w $033E
    lda.w $0AEA
    ora #$80
    sta.w $0AEA
    rts

; lit: as before the dark; M/X 8-bit, DB $80
w25_lit:
    lda.l !SPSV
    sta.w $0308
    lda.l !SPSV+1
    sta.w $0313
    lda.l !SPSV+2
    sta.w $0314
    lda.l !SPSV+3
    sta.w $0315
    lda.l !SPSV+4
    sta.w $0316
    lda.l !SPSV+5
    sta.w $0317
    lda.w $033E
    and #$7F
    sta.w $033E
    lda.w $0AEA
    and #$7F
    sta.w $0AEA
    rts

; channel 7's table (indirect: lines, the pair's address) and its pairs (window 1 left, right)
w25_win:
    db !HUDL
    dw .hud
    db !TABL
    dw .tab
    db 127
    dw .none
    db 224-!TOP-127
    dw .none
    db 0
.hud:
    db $00, $FF
.tab:
    db !TABX0, !TABX1
.none:
    db $FF, $00

; the switch's metatile for !LIGHT; M/X 8-bit, DB $80
w25_switch:
    ldx #!SWCELL
    stx $AE
    lda #!SWDARK
    pha
    lda.l !LIGHT
    beq +
    pla
    lda #!SWLIT
    pha
+   pla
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
    rts

; JSL from $C1:5409 (SB5's fragile floor, op FF FB: LDA $C23C16,X, X = the cell's steps 1 cracked / 2 a hole; M/X 8-bit):
; theme !THEMEX (2-5) has its own metatiles
w25_crack:
    lda.l $7E1B7D
    cmp #!THEMEX
    beq +
    lda.l $C23C16,x
    rtl
+   lda.l w25_ids,x
    rtl
w25_ids:
    db 0, !CRACKID, !HOLEID

; FF FB's list pointers: SB5's 5 (zone 3), then 2-5's list (!FRAGILE_LIST)
w25_lists:
    db !FRAGPTRS
    dl w25_cells
w25_cells:
    db !FRAGCELLS, 0

end:
print "SYM w2_theme ", hex(w2_theme)
print "SYM w25_light_start ", hex(w25_light_start)
print "SYM w25_crack ", hex(w25_crack)
print "SYM w25_lists ", hex(w25_lists)
print "SYM w2_safe ", hex(w2_safe)
print "SYM w2_back ", hex(w2_back)
print "SYM w2_magnets_start ", hex(w2_magnets_start)
print "SYM w2_gate_start ", hex(w2_gate_start)
print "SYM w2_hatch_start ", hex(w2_hatch_start)
print "SYM end ", hex(end)
