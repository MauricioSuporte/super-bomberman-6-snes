; World map (tools/sb6/features/world_map.py): ZONE1 = Super Bomberman 1's
; map (its sea animation), ZONE2 = Super Bomberman 2's (scrolling stars,
; ship lights).
;
; wmap_op (FF 1A F5, through pick_op): run by the map's zone setup ($C7:1481, before the lava,
; every zone, also on L/R changes while the screen is dark). From the zone
; ($1036) table zt: the animation (!WZ), CGADSUB shadow $0314 (SB5's $C2
; darkens the lava on BG2; 0 on ZONE1/ZONE2), BG2 V scroll $0321 = 0, then
; the map music: asm/title_music.asm map_music, A = foreign driver (0 SB5's
; own map song, 1 SB1's, 2 SB2's).
;
; wmap_nmi (called by pick_nmi, forced blank), while the map is up: mode
; ($1031) 3 and task 9 running the map's script ($C7:1300-$C7:17FF); another
; mode turns it off (and puts BG2's V scroll back), a mode-3 screen with task
; 9 elsewhere (fades) only pauses it.
; * ZONE1: the sea (BG2) is one 16x16 tile everywhere (tiles $101-$104, VRAM
;   !WVRAM); the next of its !NFRAMES frames every !FTIME NMIs.
; * ZONE2: BG2 (stars, a 256-line picture) goes up one line every 2 frames;
;   the ship lights' CGRAM entries get their colors of the frame (!LPERIOD
;   frames, !NLW writes each: CGRAM address, color).
; * ZONE3 (SB6 Unity's World 3 map): the NMI sends one planet's new frame a
;   frame (z3_nmi); the main loop's OAM hook wmap_oam (chained before
;   asm/sb1_enemies.asm clown_oam, after SB5's builder) scrolls BG2's stars
;   ($031B), steps the planets' animations and floats, draws them (OAM slots
;   !Z3SLOT on) and the passing star, and puts their OBJ colors in SB5's CGRAM
;   copy once.
;
; State: !WZ ($0190: 0 off, 1 sea start, 2 sea, 3 stars start, 4 stars, 5 ZONE3
; start, 6 ZONE3), $7F:FB00-$7F:FB03, $7F:FD50-$7F:FD74 (docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!WZ    = $000190
!timer = $7FFB00
!frame = $7FFB01
!lf    = $7FFB02
!half  = $7FFB03
!Z3    = $7FFD50            ; ZONE3: +$00 float counters (6), +$06 float offsets (6), +$0C sequence steps (6),
!Z3FC  = !Z3                ;   +$12 frames to the next step (6), +$18 planets whose frame the NMI must send (bits),
!Z3FO  = !Z3+$06            ;   +$19 scroll step, +$1A star on, +$1B star y, +$1C star x (word), +$1E star tile,
!Z3SQ  = !Z3+$0C            ;   +$1F frames to the next star (word), +$21 colors set, +$22 scratch (word), +$24 NMI
!Z3TM  = !Z3+$12            ;   scratch
!Z3DIRTY = !Z3+$18
!Z3SCR = !Z3+$19
!Z3SON = !Z3+$1A
!Z3SY  = !Z3+$1B
!Z3SX  = !Z3+$1C
!Z3ST  = !Z3+$1E
!Z3SW  = !Z3+$1F
!Z3COLS = !Z3+$21
!Z3T   = !Z3+$22
!Z3N   = !Z3+$24
!Z3RB  = !Z3+$25            ;   (word) NMI: bytes a tile row
!Z3SE  = !Z3+$27            ;   (word) NMI: the sequence entry
!Z3END = $28
!Z3ON  = !Z3+$2A            ; its sprites are in the OAM (not cleared by z3_reset)

wmap_nmi:
    php
    sep #$30
    lda.l !WZ
    beq .out
    lda.l $7E1031
    cmp #$03
    bne .off
    lda.l $7E0CE0               ; task 9's script pointer (bank, high byte)
    beq .off                    ; (no task: left with B. The save files are mode 3 too: ZONE3 went on over them)
    cmp #$C7
    bne .out
    lda.l $7E0CB8
    cmp #$13
    bcc .out
    cmp #$18
    bcc .run
.out:
    plp
    rtl
.off:
    lda.l !WZ
    cmp #$03
    bcc +
    rep #$20
    lda #$0000
    sta.l $7E0321               ; BG2 V scroll back
    sta.l $7E031B               ; (and ZONE3's H scroll)
    sep #$20
+   lda #$00
    sta.l !WZ
    plp
    rtl
.run:
    lda.l !WZ
    cmp #$05
    bcc +
    jmp z3_nmi
+   cmp #$03
    bcc .sea
    jmp stars

.sea:
    cmp #$02
    beq +
    jsr label
    lda #$02
    sta.l !WZ
    lda #$00
    sta.l !frame
    lda #!FTIME
    sta.l !timer
    plp
    rtl
+   lda.l !timer
    dec a
    sta.l !timer
    beq +
    plp
    rtl
+   lda #!FTIME
    sta.l !timer
    lda.l !frame
    inc a
    cmp #!NFRAMES
    bcc +
    lda #$00
+   sta.l !frame
    rep #$20
    and #$00FF
    xba                         ; * 256
    lsr                         ; * 128
    clc
    adc.w #!FRAMES&$FFFF
    sta $4302
    lda.w #!WVRAM
    sta $2116
    lda #$0080
    sta $4305
    sep #$20
    lda #$80
    sta $2115
    lda #$01
    sta $4300
    lda #$18
    sta $4301
    lda.b #!FRAMES>>16
    sta $4304
    lda #$01
    sta $420B
    plp
    rtl

stars:
    cmp #$04
    beq +
    jsr label
    lda #$04
    sta.l !WZ
    lda #$00
    sta.l !lf
    sta.l !half
    plp
    rtl
+   lda.l !half                 ; half a line per frame
    eor #$01
    sta.l !half
    bne +
    rep #$20
    lda.l $7E0321
    inc a
    and #$00FF
    sta.l $7E0321
    sep #$20
+   lda.l !lf
    inc a
    cmp #!LPERIOD
    bcc +
    lda #$00
+   sta.l !lf
    rep #$30
    and #$00FF
    asl a
    tax
    lda.l lofs,x
    tax
    sep #$20
    ldy.w #!NLW
-   lda.l !LIGHTS,x
    sta $2121
    lda.l !LIGHTS+1,x
    sta $2122
    lda.l !LIGHTS+2,x
    sta $2122
    inx
    inx
    inx
    dey
    bne -
    plp
    rtl

; the map's first NMI, in another language: MUNDO over the label's WORLD (BG3 tiles 1-8, $11-$18)
label:
    jsl !MD_LANG
    cmp #$00
    beq .no
    lda #$80
    sta $2115
    lda #$01
    sta $4300
    lda #$18
    sta $4301
    lda.b #!LABELS>>16
    sta $4304
    rep #$20
    lda.w #!LABELS&$FFFF
    sta $4302
    lda.w #$5008
    jsr .row
    lda.w #$5088
    jsr .row
    sep #$20
.no:
    rts
.row:
    sta $2116
    lda.w #$0080
    sta $4305
    ldx #$01
    stx $420B
    rts

lofs:
!i = 0
while !i < !LPERIOD
    dw !i*!NLW*3
    !i #= !i+1
endif

; ---- FF 1A F5 (M/X 8-bit) --------------------------------------------------
wmap_op:
    php
    sep #$30
    lda.l $7E1036               ; zone
    and #$07
    sta.l $000192               ; scratch
    asl a
    clc
    adc.l $000192
    tax                         ; * 3
    lda.l zt,x
    sta.l !WZ
    lda.l zt+2,x
    sta.l $7E0314
    rep #$20
    lda #$0000
    sta.l $7E0321
    sta.l $7E031B               ; (ZONE3 scrolls BG2 sideways)
    sep #$20
    lda.l !WZ
    cmp #$05
    bne +
    jsr z3_reset
+   lda.l zt+1,x
    jsl !MAP_MUSIC
    plp
    rtl

; ---- ZONE3: SB6 Unity's World 3 map ---------------------------------------
; Tables (bank !Z3BANK, tools/sb6/features/world_map.py _z3_data): !Z3REC per planet [VRAM word, bytes a tile row,
; sequence (frame addresses), its length, frames a step]; !Z3FLT per planet [float table, its length, phase];
; !Z3SPR per 16x16 sprite [x, y, tile, attr, planet]; !Z3COL the planets' OBJ palettes.

z3_reset:                       ; (M/X 8-bit; X kept)
    phx                         ; (its data into $7F first: features/unpack.py)
    phb
    rep #$30
    lda.w #!Z3P_BANK
    ldx.w #!Z3P_SRC
    ldy.w #!Z3P_DST
    jsl !UNPACK
    sep #$30
    plb
    ldx #!Z3END
    lda #$00
-   sta.l !Z3,x
    dex
    bpl -
    ldx #$00                    ; planet
    ldy #$00                    ; its float record (x 4)
-   phx
    tyx
    lda.l (!Z3BANK<<16)|(!Z3FLT+3),x     ; phase
    plx
    sta.l !Z3FC,x
    lda #$01
    sta.l !Z3TM,x
    iny
    iny
    iny
    iny
    inx
    cpx #!Z3NP
    bne -
    lda #$78                    ; the first star 2 s in
    sta.l !Z3SW
    plx
    rts

; NMI (M/X 8-bit, from wmap_nmi; its php on the stack): one planet's new frame, 4 tile rows
z3_nmi:
    cmp #$06
    beq +
    jsr label
    lda #$06
    sta.l !WZ
    plp
    rtl
+   lda.l !Z3DIRTY
    bne +
    plp
    rtl
+   ldx #$00                    ; the lowest planet waiting
-   lsr a
    bcs +
    inx
    bra -
+   lda.l !Z3DIRTY
    and.l z3_clear,x
    sta.l !Z3DIRTY
    lda.l !Z3SQ,x               ; step x 2
    asl a
    sta.l !Z3SE
    lda #$00
    sta.l !Z3SE+1
    txa
    asl a
    asl a
    asl a
    tax                         ; its record
    rep #$20
    lda.l !Z3SE
    clc
    adc.l (!Z3BANK<<16)|(!Z3REC+4),x     ; + its sequence
    sta.l !Z3SE
    lda.l (!Z3BANK<<16)|(!Z3REC+0),x     ; VRAM word
    sta.l !Z3T
    lda.l (!Z3BANK<<16)|(!Z3REC+2),x     ; bytes a tile row
    sta.l !Z3RB
    rep #$10
    lda.l !Z3SE
    tax
    lda.l !Z3BANK<<16,x         ; the frame
    sta $4302
    sep #$20
    lda #$80
    sta $2115
    lda #$01
    sta $4300
    lda #$18
    sta $4301
    lda.b #!Z3BANK
    sta $4304
    ldy.w #$0004
-   rep #$20
    lda.l !Z3T
    sta $2116
    clc
    adc.w #$0100                ; (the next tile row: 16 tiles on)
    sta.l !Z3T
    lda.l !Z3RB
    sta $4305
    sep #$20
    lda #$01
    sta $420B                   ; ($4302 goes on where the last row ended)
    dey
    bne -
    plp
    rtl

z3_clear:
    db $FE,$FD,$FB,$F7,$EF,$DF,$BF,$7F

; ---- main loop, after SB5's OAM builder (asm/sb1_enemies.asm clown_oam's call on the map and 3-1) ----
wmap_oam:                       ; (JSL from asm/sb1_enemies.asm clown_oam after SB5's builder: mode 3 or 3-1 only)
    lda.l $7E1031
    cmp #$03
    beq +
    jml !W3SOAM                 ; 3-1's Bubble Chip crash (asm/w3stage.asm)
+   php
    sep #$30
    lda.l !WZ
    cmp #$06
    beq +
.gone:
    lda.l !Z3ON                 ; ZONE3 left (another zone, a stage): its sprites hidden once (SB5's builder leaves
    beq .out                    ; slots it does not use as they are)
    lda #$00
    sta.l !Z3ON
    rep #$10
    ldx.w #4*(!Z3SLOT+!Z3NSPR)
    lda #$E0
-   sta.l $7E08C0,x
    dex
    dex
    dex
    dex
    cpx.w #4*!Z3SLOT
    bcs -
    bra .out
+   lda #$01
    sta.l !Z3ON
    phb
    pea $7E7E
    plb
    plb
    jsr z3_colors
    jsr z3_scroll
    jsr z3_anim
    jsr z3_draw
    jsr z3_star
    plb
.out:
    plp
    rtl

z3_colors:                      ; once: the planets' OBJ palettes into SB5's CGRAM copy ($7E:2910), sent by its NMI
    lda.l !Z3COLS
    beq +
    rts
+   lda #$01
    sta.l !Z3COLS
    rep #$30
    ldx.w #6*32-2
-   lda.l (!Z3BANK<<16)|!Z3COL,x
    sta.w $2910+2*!Z3PAL,x
    dex
    dex
    bpl -
    sep #$30
    lda #$01
    sta.w $0351
    rts

z3_scroll:                      ; Unity's 5 units a second left to right: 4 px every 3 frames (1, 1, 2)
    lda.l !Z3SCR
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !Z3SCR
    tax
    rep #$20
    lda.w $031B
    dec a
    cpx #$00
    bne +
    dec a
+   and #$01FF
    sta.w $031B
    sep #$20
    rts

z3_anim:                        ; floats and animation steps of the planets
    ldx #!Z3NP-1
.p:
    txa                         ; float: its table at the counter
    asl a
    asl a
    tay
    phx
    tyx
    rep #$20
    lda.l (!Z3BANK<<16)|!Z3FLT,x
    sta.l !Z3T
    sep #$20
    lda.l (!Z3BANK<<16)|(!Z3FLT+2),x
    sta.l !Z3T+2
    plx
    lda.l !Z3FC,x
    inc a
    cmp.l !Z3T+2
    bcc +
    lda #$00
+   sta.l !Z3FC,x
    phx
    rep #$30
    and #$00FF
    clc
    adc.l !Z3T
    tax
    sep #$20
    lda.l !Z3BANK<<16,x
    sep #$10
    plx
    sta.l !Z3FO,x
    lda.l !Z3TM,x               ; animation
    dec a
    sta.l !Z3TM,x
    bne .next
    txa
    asl a
    asl a
    asl a
    tay
    phx
    tyx
    lda.l (!Z3BANK<<16)|(!Z3REC+7),x     ; frames a step
    sta.l !Z3T
    lda.l (!Z3BANK<<16)|(!Z3REC+6),x     ; sequence length
    sta.l !Z3T+1
    plx
    lda.l !Z3T
    sta.l !Z3TM,x
    lda.l !Z3SQ,x
    inc a
    cmp.l !Z3T+1
    bcc +
    lda #$00
+   sta.l !Z3SQ,x
    lda.l z3_clear,x
    eor #$FF
    ora.l !Z3DIRTY
    sta.l !Z3DIRTY
.next:
    dex
    bmi +
    jmp .p
+   rts

z3_draw:                        ; 16x16 sprites, OAM slots !Z3SLOT on (DB $7E)
    rep #$10
    ldx.w #0
    ldy.w #!Z3SLOT*4
.s:
    lda.l (!Z3BANK<<16)|(!Z3SPR+4),x     ; planet
    phx
    rep #$20
    and #$00FF
    tax
    sep #$20
    lda.l !Z3FO,x
    plx
    clc
    adc.l (!Z3BANK<<16)|(!Z3SPR+1),x
    sta.w $08C0,y               ; y
    lda.l (!Z3BANK<<16)|!Z3SPR,x
    sta.w $08BF,y               ; x
    lda.l (!Z3BANK<<16)|(!Z3SPR+2),x
    sta.w $08C1,y               ; tile
    lda.l (!Z3BANK<<16)|(!Z3SPR+3),x
    sta.w $08C2,y               ; attr
    iny
    iny
    iny
    iny
    inx
    inx
    inx
    inx
    inx
    cpx.w #5*!Z3NSPR
    bne .s
    ldx.w #(!Z3NSPR/4)-1        ; their high bits: 16x16, x < 256
    lda #$AA
-   sta.w $0ABF+(!Z3SLOT/4),x
    dex
    bpl -
    sep #$10
    rts

z3_star:                        ; Unity's WorldMapPassingStars: one star at a time, 2 px a frame, every 2-6 s
    lda.l !Z3SON
    bne .move
    rep #$20
    lda.l !Z3SW
    dec a
    sta.l !Z3SW
    sep #$20
    bne .hide
    jsl $C01DC4                 ; (random A)
    sep #$30
    and #$7F
    clc
    adc #$18
    sta.l !Z3SY
    jsl $C01DC4
    sep #$30
    and #$03
    clc
    adc #!Z3STARTILE
    sta.l !Z3ST
    jsl $C01DC4
    sep #$30
    rep #$20
    and #$00FF
    clc
    adc #$00B4                  ; 3 s + up to 4 s
    sta.l !Z3SW
    lda #$FFF8
    sta.l !Z3SX
    sep #$20
    lda #$01
    sta.l !Z3SON
.move:
    rep #$20
    lda.l !Z3SX
    clc
    adc #$0002
    sta.l !Z3SX
    cmp #$0100
    bcc .show
    cmp #$FFF8
    bcs .show
    sep #$20
    lda #$00
    sta.l !Z3SON
.hide:
    sep #$20
    lda #$E0
    sta.w $08C0+4*(!Z3SLOT+!Z3NSPR)
    rts
.show:
    sep #$20
    lda.l !Z3SX
    sta.w $08BF+4*(!Z3SLOT+!Z3NSPR)
    lda.l !Z3SY
    sta.w $08C0+4*(!Z3SLOT+!Z3NSPR)
    lda.l !Z3ST
    sta.w $08C1+4*(!Z3SLOT+!Z3NSPR)
    lda #!Z3STARATTR
    sta.w $08C2+4*(!Z3SLOT+!Z3NSPR)
    lda.l !Z3SX+1               ; x bit 8 (left of the screen), 8x8
    and #$01
    sta.w $0ABF+((!Z3SLOT+!Z3NSPR)/4)
    rts

zt:                             ; per zone 0-7: animation start, driver, CGADSUB
    db !ZT

print "SYM wmap_nmi ", hex(wmap_nmi)
print "SYM wmap_op ", hex(wmap_op)
print "SYM wmap_oam ", hex(wmap_oam)
print "SYM end ", hex(pc())
