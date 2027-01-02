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
    cmp #!STAGE6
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
+   cmp #!STAGE6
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
    lda.l $7E1031               ; 2-6: its own pictures (the same gate one row lower)
    cmp #!STAGE6
    bne +
    txa
    clc
    adc #!GATE6OFF-!GATE5OFF
    tax
+   jsr gate_draw
    pla
    cmp #!GATE5PICS-1
    bne .end5
    lda.l $7E1031
    cmp #!STAGE6
    bne +
    lda #$00
    sta $1052+!GATECELL6
    bra ++
+   lda #$00
    sta $1052+!GATECELL
++  jsl $C021CE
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
    bcs .own
    dec
    asl
    tax
    lda $D00000,x
    sta $99
    lda $D08000,x
    sta $9C
.done:
    rtl
.own:                           ; themes past SB5's: !THEMETAB = metatile words, then collision words, from !THEMEX
    cmp.w #!ARTHEME             ; (the arenas': asm/arena.asm)
    bne +
    jml !AR_THEME
+
    asl                         ; (2-5, 2-6: features/world2.py; 3-1: world3.THEME)
    tax
    lda.l !THEMETAB-2*!THEMEX,x
    sta $99
    lda.l !THEMETAB+2*!THEMEN-2*!THEMEX,x
    sta $9C
    txa
    cmp.w #2*!THEMEX6
    bne .done
    sep #$20                    ; 2-6's, every load of it (a round again too, maybe without a song upload): its start
    lda #$00                    ; and end from the beginning (w26_intro)
    sta.l $7FFB04                ; (!W26, !ESC: defined further down)
    sta.l $7FFB05
    rep #$20
    rtl

; ---------------------------------------------------------------------------
; 2-5's light (features/world2.py SWITCH5; SB6 Unity's SwapGroundTileBlackoutHandler) with SB5's Battle stage 4 darkness
; (op FF 22 / FF 26 / FF 27 of its load script) without its spotlights. w25_light_start (world1's op FF 1A F6 10, stage
; start): dark (!LIGHT 0, as Unity's start) and a task that every frame toggles the light when a flame comes onto the
; switch cell ($1052 & 7 from 0): the switch's metatile (!SWLIT / !SWDARK, $7E:2400 / 2500, drawn as the gate's) and the
; darkness. Dark = the fixed color (!DKC each channel) subtracted from BG2 (the field) and the backdrop outside color
; window 1 (BG1, the flames' layer here, BG3, the texts of the stage intro and the pause, and every sprite stay lit); window 1 per line from HDMA channel 7 (as 1-7's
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
    lda #$A2                    ; subtract, on BG2 and the backdrop (BG3 stays lit: the stage intro's STAGE 2-5
                                ; and the pause menu's text; SB5's pause has no panel here, HDMA 7 is ours)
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
; the same for the arenas (asm/arena.asm)
w25_darkl:
    phb
    lda #$80
    pha
    plb
    jsr w25_dark
    plb
    rtl
w25_litl:
    phb
    lda #$80
    pha
    plb
    jsr w25_lit
    plb
    rtl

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

; ---- 2-6's start (features/world2.py START6_*) -------------------------------------------------------------------
; !W26 = 0 from the stage load (asm/game_sfx.asm vs_reset), 1 at the start jingle's request (vs_ask), then + 1 a frame
; here up to !W26GO, then $FF. Unity's boss intro: the music right after the jingle (!W26MUSIC frames after its
; request; SB5's own request, the stage's type 0E script, is gone: features/sb1_music.py), the players and the
; Magnet Bomber held until !W26GO (1 s after the music), no start shield (w26_shield).
!W26 = $7FFB04
!ESC  = $7FFB05                 ; 0, 1 hit, 2 gate opening, 3 walking, 4 at the gate, 5 gone
!ET   = $7FFB06                 ; frames in the state (word)
!EDIR = $7FFB08                 ; its pad while it walks
!QH   = $7FFB09                 ; w26_bfs: queue head, tail, cell, distance
!QT   = $7FFB0A
!QC   = $7FFB0B
!QD   = $7FFB0C
!DIST = $7FEB00                 ; walking cells from the gate cell, by cell ($FF: no way)
!QUE  = $7FEE00

; JSL from asm/world1.asm intro_pads (main loop, after the pad reader; M / X 8-bit). Carry set: the four seats face
; up (world1's hold_up, as in 1-6) and the Magnet Bomber plays its idle (world1's boss_idle), from the stage's start to
; the end of the hold.
w26_intro:
    lda.l $7E1031
    cmp #!STAGE6
    beq +
    clc
    rtl
+   lda.l !ESC
    beq +
    jmp w26_escape
+   lda.l !W26
    cmp #$FF
    beq .free
    cmp #$00
    beq .face                   ; (before the jingle SB5 holds them itself)
    inc
    sta.l !W26
    cmp #!W26MUSIC
    bne +
    lda #$00                    ; the stage music (group 0 id 6, as the script's 42 06 00)
    xba
    lda #$06
    jsl $C00CED
+   lda.l !W26
    cmp #!W26GO
    bcc .hold
    lda #$FF
    sta.l !W26
.free:
    clc
    rtl
.hold:
    ldx #$04                    ; the four seats' pads and the Magnet Bomber's (its AI, run later in the frame, is
                                ; skipped meanwhile: w26_ai)
-   stz $2C,x
    stz $31,x
    stz $36,x
    stz $3B,x
    dex
    bpl -
.face:
    sec
    rtl

; ---- 2-6's end (Unity's BossEscapeOnLastLife; features/world2.py ESC6_*) --------------------------------------------
; The Magnet Bomber's last hit (w26_hit) does not kill it: !ESC = 1. From then on nobody can be hit (w26_guard), the
; players' pads are empty (here) and the boss's AI is skipped (w26_ai). !ESCDROP frames later, once no bomb is ticking
; and its cell has no flame or bomb, its magnet bomb item drops on its cell and $1D50 goes to 0: SB5's clear task runs
; the stage's clear script, whose door op opens the gate (w2_gate, its sounds) and makes the portal (2). !ESCGO frames
; after the gate cell is floor it walks there (3: w26_walk, a path from w26_bfs) and, at the cell's middle (4), is gone
; (w26_guard: SB5's object end); the players go on (5). Its death task (w26_dead) leaves $1D50 alone; on its way it takes
; no item and no portal (w26_cell).

w26_escape:
    phb
    lda #$80
    pha
    plb
    rep #$20
    lda.l !ET
    inc
    sta.l !ET
    sep #$20
    lda.l !ESC
    cmp #$01
    beq .hit
    cmp #$02
    beq .gate
    cmp #$03
    beq .walk
    cmp #$05
    bne .held
    plb                         ; gone: the players go on
    clc
    rtl
.walk:
    jsr w26_walk
    bra .held
.hit:
    rep #$20
    lda.l !ET
    cmp.w #!ESCDROP
    sep #$20
    bcc .held
    jsr w26_ticking
    bcs .held
    ldx $16AA+4                 ; its cell
    lda $1052,x
    and #$07
    bne .held
    lda $1152,x
    and #$10                    ; (a bomb; bit 3 = a bomber)
    bne .held
    stx $AE
    lda #!MAGITEM               ; its item, as SB5's rival_item ($C5:4557: A = item, $AE = cell)
    jsl $C54557
    sep #$30
    dec $1D50                   ; the stage is clear: the gate opens
    lda #$02
    bra .state
.gate:
    lda $1052+!GATECELL6
    bne .zero                   ; (not open yet)
    rep #$20
    lda.l !ET
    cmp.w #!ESCGO
    sep #$20
    bcc .held
    jsr w26_bfs
    lda #$03
.state:
    sta.l !ESC
.zero:
    lda #$00
    sta.l !ET
    sta.l !ET+1
.held:
    ldx #$03                    ; the four seats stand
-   stz $2C,x
    stz $31,x
    stz $36,x
    stz $3B,x
    dex
    bpl -
    plb
    clc
    rtl

; carry set: a bomb is ticking (a slot with a fuse other than a remote bomb's $FF)
w26_ticking:
    ldx #19
-   lda $0E40,x
    beq +
    cmp #$FF
    bne .yes
+   dex
    bpl -
    clc
    rts
.yes:
    sec
    rts

; its pad toward the gate cell: the neighbour cell nearest to it (!DIST, again every 32 frames: bombs go off); at the
; gate cell's middle: gone. No way for !ESCGIVEUP x 64 frames: gone where it stands.
w26_walk:
    lda.l !ET
    and #$1F
    bne +
    jsr w26_bfs
+   lda.l !ET+1
    cmp #!ESCGIVEUP/4
    bcs .gone
    ldx $16AA+4
    cpx #!GATECELL6
    bne .way
    lda $1872+4
    cmp #!GATEY6+2
    bcs .up
.gone:
    lda #$04
    sta.l !ESC
    lda #$00
    sta.l !EDIR
    rts
.up:
    lda #$08
    sta.l !EDIR
    rts
.way:
    txa
    sta.l !QC
    lda #$00
    sta.l !EDIR
    lda #$FF
    sta.l !QD
    lda.l !QC
    inc
    ldy #$01                    ; right
    jsr .look
    lda.l !QC
    dec
    ldy #$02                    ; left
    jsr .look
    lda.l !QC
    clc
    adc #$10
    ldy #$04                    ; down
    jsr .look
    lda.l !QC
    sec
    sbc #$10
    ldy #$08                    ; up
.look:
    tax
    lda.l !DIST,x
    cmp.l !QD
    bcs +
    sta.l !QD
    tya
    sta.l !EDIR
+   rts

; !DIST = walking cells to the gate cell (breadth first; walls, blocks, bombs in the way)
w26_bfs:
    ldx #$00
    lda #$FF
-   sta.l !DIST,x
    inx
    bne -
    lda #$00
    sta.l !DIST+!GATECELL6
    sta.l !QH
    lda #!GATECELL6
    sta.l !QUE
    lda #$01
    sta.l !QT
.next:
    lda.l !QH
    cmp.l !QT
    beq .done
    tax
    inc
    sta.l !QH
    lda.l !QUE,x
    sta.l !QC
    tax
    lda.l !DIST,x
    inc
    sta.l !QD
    lda.l !QC
    inc
    jsr .try
    lda.l !QC
    dec
    jsr .try
    lda.l !QC
    clc
    adc #$10
    jsr .try
    lda.l !QC
    sec
    sbc #$10
    jsr .try
    bra .next
.done:
    rts
.try:
    tax
    and #$0F
    beq .no
    cmp #$0F
    beq .no
    txa
    cmp #$10
    bcc .no
    cmp #$D0
    bcs .no
    lda.l !DIST,x
    cmp #$FF
    bne .no
    lda $1052,x
    and #$E8
    bne .no
    lda $1152,x
    and #$10                    ; (a bomb; bit 3 = a bomber)
    bne .no
    lda.l !QD
    sta.l !DIST,x
    lda.l !QT
    phx
    tax
    inc
    sta.l !QT
    pla
    sta.l !QUE,x
.no:
    rts

; from world2.py's AI gate ($C4:0152, seat 4's AI, $8D = 4; JSL): carry set = no AI this frame, its pad set here
w26_ai:
    lda.l $7E1031
    cmp #$31
    beq .fight
    cmp #!STAGE6
    bne .ai
    lda.l !ESC
    beq .start
    cmp #$05
    beq .ai
    cmp #$03
    bne .stand
    lda.l !EDIR
    bra .pad
.fight:                         ; 3-7: until its start is over (asm/w3fight.asm !FP)
    lda.l $7FF020
    beq .ai
    bra .stand
.start:
    lda.l !W26
    beq .ai
    cmp #$FF
    beq .ai
.stand:
    lda #$00
.pad:
    stz $30                     ; its pad ($2C / $31 / $36 / $3B + 4)
    sta $35
    stz $3A
    stz $3F
    sec
    rtl
.ai:
    clc
    rtl

; $C4:2D36 (a hit bomber without a vest, X = seat): was LDA $1662,X / BEQ death / DEC $1662,X. Carry set = it dies.
; 2-6's Magnet Bomber at its last hit: it flees (!ESC = 1) and blinks as after any hit.
w26_hit:
    lda $1662,x
    beq .last
    dec $1662,x
    clc
    rtl
.last:
    cpx #$04
    bne .die
    lda.l $7E1031
    cmp #!STAGE6
    bne .die
    lda.l !ESC
    bne .die
    lda #$01
    sta.l !ESC
    lda #$00
    sta.l !ET
    sta.l !ET+1
    clc
    rtl
.die:
    sec
    rtl

; $C4:2CF0 (a bomber's hit test, X = seat; DB $80): was LDA $15A2,X / BIT #$04 (set: no hit). While the Magnet
; Bomber flees nobody is hit; at the gate (4) it is gone: SB5's death state at its last frame ($C4:36D2 with $164A = 1:
; the object ends next frame), no death animation, no sound, its sprite hidden meanwhile.
w26_guard:
    lda.l $7E1031
    cmp #$31                    ; 3-7: the Pretty Bomber is down (asm/w3fight.asm !DF): nobody is hit any more
    bne +
    lda.l $7FF0A0
    bne .safe
    bra .sb5
+   cmp #!STAGE6
    bne .sb5
    lda.l !ESC
    beq .sb5
    cmp #$05
    beq .sb5
    cmp #$04
    bne .safe
    cpx #$04
    bne .safe
    lda #$05
    sta.l !ESC
    phy
    ldy $17FA,x
    lda #$01
    sta $085F,y                 ; (odd: the OAM builder skips it)
    ply
    sta $164A,x
    lda $15A2,x
    ora #$80
    sta $15A2,x
    lda #$C4
    sta $B0
    lda #$36
    xba
    lda #$D2
    jsl $C422B6
    pla                         ; out to SB5's SEC / RTS after a death ($C4:2D68)
    pla
    pla
    jml $C42D68
.safe:
    lda $15A2,x
    ora #$04
    bit #$04
    rtl
.sb5:
    lda $15A2,x
    bit #$04
    rtl

; $C4:2C45 (a bomber's new cell X, A = its $1152 without bit 3): was STA $1CCB / BIT #$40 (a portal; bit 7 an item).
; The fleeing Magnet Bomber takes neither.
w26_cell:
    pha
    lda $8D
    cmp #$04
    bne .keep
    lda.l $7E1031
    cmp #!STAGE6
    bne .keep
    lda.l !ESC
    beq .keep
    pla
    and #$3F
    pha
.keep:
    pla
    sta $1CCB
    bit #$40
    rtl

; $C4:3DB3 (a rival's death task, X = seat): was DEC $1D50 / JSR $3DED (its item). The Magnet Bomber that fled: neither
; (both came as the gate opened).
w26_dead:
    lda.l $7E1031
    cmp #!STAGE6
    bne +
    lda.l !ESC
    beq +
    rtl
+   dec $1D50
    pla                         ; JSR $3DED in bank $C4, back to $C4:3DB9 (BRA $3DD4)
    pla
    pla
    pea $3DB9-1
    jml $C43DED

; $C4:2B16 (SB5's start shield, X = seat, its $15A2 bit 2 just set; DB $80): was LDA #FUSE / STA $170A,X.
; 2-6: none (no blinking at its start; a seat joining later gets SB5's rejoin shield, $C4:28CF)
w26_shield:
    lda.l $7E1031
    cmp #!STAGE7                ; 2-7 (Unity's boss stages): no start shield either; a rejoin's stays ($C4:28CF)
    beq .none
    cmp #!STAGE8                ; 3-8 (the Freezer Venus) as 2-7
    beq .none
    cmp #$31                    ; 3-7 as well (Unity's fight in the Hall)
    beq .none
    cmp #!HALL3                 ; the World 3 Hall (nobody can be hit there, Unity's has none)
    beq .none
    cmp #!STAGE6
    beq +
    lda #!FUSE
    sta $170A,x
    rtl
.none:
    lda $15A2,x
    and #$FB
    sta $15A2,x
    stz $170A,x
    rtl
+   lda $15A2,x
    and #$FB
    sta $15A2,x
    stz $170A,x
    cpx #$04
    bne +
    ldy #$01                    ; the Magnet Bomber: SB5 just gave it its start pose ($C4:2AEC): its idle $15 again
    lda #$14                    ; at once (way 1 as SB5's $C4:3A5E), facing down (world1's boss_idle keeps it; the
    jsl $C43C24                 ; caller pulls Y back)
    lda #$02
    sta $1632,x
+   rtl

end:
print "SYM w26_intro ", hex(w26_intro)
print "SYM w26_shield ", hex(w26_shield)
print "SYM w26_ai ", hex(w26_ai)
print "SYM w26_hit ", hex(w26_hit)
print "SYM w26_guard ", hex(w26_guard)
print "SYM w26_cell ", hex(w26_cell)
print "SYM w26_dead ", hex(w26_dead)
print "SYM w2_theme ", hex(w2_theme)
print "SYM w25_darkl ", hex(w25_darkl)
print "SYM w25_litl ", hex(w25_litl)
print "SYM w25_light_start ", hex(w25_light_start)
print "SYM w25_crack ", hex(w25_crack)
print "SYM w25_lists ", hex(w25_lists)
print "SYM w2_safe ", hex(w2_safe)
print "SYM w2_back ", hex(w2_back)
print "SYM w2_magnets_start ", hex(w2_magnets_start)
print "SYM w2_gate_start ", hex(w2_gate_start)
print "SYM w2_hatch_start ", hex(w2_hatch_start)
print "SYM end ", hex(end)
