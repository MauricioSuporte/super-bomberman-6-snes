; World 3's end-stage celebration (tools/sb6/features/w3celeb.py: SB6 Unity's World3EndStageCelebrationEffect, 2.35 s):
; two translucent cyan triangles = color math (add the fixed color) inside window 1, its left / right per pair of lines
; from HDMA channel 7 (a WRAM table per 2 frames: the lines over the triangles' top, then their ROM body), and ten stars
; = 16 x 16 OBJ pieces in a free OBJ page, OAM slots !SLOT-!SLOT+9.
; celeb_go (JSL, M/X 8-bit): A = 0 forward (a stage's exit), 1 reverse (the Hall's chip); X = the centre's screen y,
;   Y = its x (<= 128: the bodies are for 128, 3-1's; moved left while copied; lines over the HUD's end !TOP left out).
;   Starts celeb_task, which plays it and gives everything back (shadows $0308 / $0313-$0317, HDMA 7, the page, the slots)
;   at its end or when the stage changes.
; State $7F:E000-$7F:E00F, HDMA tables $7F:E200 / $7F:E300 (1-7's / 2-7's clown block: never on World 3's stages,
; docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!CL    = (!CBANK<<16)
!CE    = $7FE000              ; on
!CMODE = $7FE001              ; 0 forward, 1 reverse
!CT    = $7FE002              ; frames
!CY    = $7FE003              ; the centre's y
!CPG   = $7FE004              ; the stars' OBJ page ($FF none)
!CSV   = $7FE005              ; saved $0308, $0313-$0317 (6)
!CBUF  = $7FE00B              ; the HDMA buffer written next (0 / 1)
!CST   = $7FE00C              ; the stage
!CQ    = $7FE00D              ; scratch (word)
!CK    = $7FE00F              ; step (frames / !STEP)
!CX    = $7FE012              ; the centre's x
!CSH   = $7FE013              ; 128 - it
!CSK   = $7FE014              ; (word) lines of the body left to skip
!CLN   = $7FE016              ; (its entry's lines)
!TOP   = 24
!BUF0  = $E200
!BUF1  = $E300

celeb_go:
    php
    sep #$30
    pha
    lda.l !CE
    beq +
    pla
    plp
    rtl
+   pla
    sta.l !CMODE
    txa
    sta.l !CY
    tya
    sta.l !CX
    lda #$80
    sec
    sbc.l !CX
    sta.l !CSH
    lda #$00
    sta.l !CT
    sta.l !CK
    sta.l !CBUF
    lda.l $7E1031
    sta.l !CST
    lda #$FF
    sta.l !CPG
    jsr page
    phb
    pea $7E7E
    plb
    plb
    lda.w $0308
    sta.l !CSV
    lda.w $0313
    sta.l !CSV+1
    lda.w $0314
    sta.l !CSV+2
    lda.w $0315
    sta.l !CSV+3
    lda.w $0316
    sta.l !CSV+4
    lda.w $0317
    sta.l !CSV+5
    jsr build
    lda #$01                    ; HDMA 7: window 1 left / right ($2126 / $2127), direct, table in bank $7F
    sta.l $004370
    lda #$26
    sta.l $004371
    lda #$7F
    sta.l $004374
    lda.w $0308
    and #$0F
    ora #$20                    ; color window: window 1
    sta.w $0308
    lda #$10                    ; color math only inside it
    sta.w $0313
    lda #$33                    ; add the fixed color on BG1, BG2, OBJ and the backdrop (BG3: the HUD, the pause's text)
    sta.w $0314
    jsr colors
    lda.w $033E                 ; channel 7 on (SB5 reloads $0AEA from $033E)
    ora #$80
    sta.w $033E
    lda.w $0AEA
    ora #$80
    sta.w $0AEA
    jsr oam
    plb
    lda #$01
    sta.l !CE
    jsl $C020A1
    dl celeb_task
    db $60
    plp
    rtl

celeb_task:
    php
    sep #$30
    phb
    pea $7E7E
    plb
    plb
    lda.l $7E1031
    cmp.l !CST
    bne .stop
    lda.l !CT
    inc a
    sta.l !CT
    cmp #!FRAMES
    bcs .stop
    lsr a                       ; (!STEP = 2)
    sta.l !CK
    bcs +
    jsr build
    jsr colors
+   lda.l !CPG                  ; (no page yet: the Hall frees its pages a while after its load)
    cmp #$FF
    bne +
    jsr page
+   jsr oam
    plb
    plp
    rtl
.stop:
    jsr stop
    plb
    jsl $C021CE
    plp
    rtl

page:                           ; (M/X 8-bit) a free OBJ page for the stars (SB5's owners $1D00: $7E = static), its tiles
    ldx #$0F
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$05
    bcs -
    rts                         ; (none now)
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !CPG
    jsr qtiles
    rts

; A = the triangles' step (8-bit): !CK forward, !N-1-!CK in reverse
kk:
    lda.l !CMODE
    bne +
    lda.l !CK
    rts
+   lda #!N-1
    sec
    sbc.l !CK
    rts

; the next HDMA table (M/X 8-bit, DB $7E): the lines over the triangles (window off), their body; A1T = it
build:
    phb
    rep #$30
    lda.l !CBUF
    and.w #$00FF
    beq +
    lda.w #!BUF1
    bra ++
+   lda.w #!BUF0
++  sta.l !CQ
    tay
    sep #$20
    pea $7F7F
    plb
    plb
    jsr kk
    rep #$20
    and.w #$00FF
    tax
    lda.l !CL+!TOPS,x           ; (signed: over the centre)
    and.w #$00FF
    cmp.w #$0080
    bcc +
    ora.w #$FF00
+   pha
    lda.l !CY
    and.w #$00FF
    clc
    adc 1,s
    sta 1,s
    lda.w #$0000
    sta.l !CSK
    lda.w #!TOP                 ; over the HUD's end: that many lines of the body skipped
    sec
    sbc 1,s
    bmi +
    sta.l !CSK
    lda.w #!TOP
    sta 1,s
+   pla
    sep #$20
-   cmp #$80
    bcc +
    pha
    lda #$7F
    jsr hdr
    pla
    sec
    sbc #$7F
    bra -
+   cmp #$00
    beq +
    jsr hdr
+   rep #$20
    txa
    asl a
    tax
    lda.l !CL+!OFFS,x
    clc
    adc.w #!BASE
    tax
    sep #$20
.entry:
    lda.l !CL,x                 ; [lines, left, right] ... 0
    beq .last
    sta.l !CLN
    lda.l !CSK
    beq .whole
    sec
    sbc.l !CLN
    bcc .part
    sta.l !CSK                  ; (all of it over the HUD's end)
    inx
    inx
    inx
    bra .entry
.part:
    eor #$FF
    inc a
    sta.l !CLN
    lda #$00
    sta.l !CSK
.whole:
    lda.l !CLN
    sta.w $0000,y
    inx
    iny
    lda.l !CL,x
    cmp #$FF                    ; (window off)
    beq +
    sec
    sbc.l !CSH
    bcs +
    lda #$00
+   sta.w $0000,y
    inx
    iny
    lda.l !CL,x
    beq +
    sec
    sbc.l !CSH
    bcs +
    lda #$00
+   sta.w $0000,y
    inx
    iny
    bra .entry
.last:
    sta.w $0000,y
    rep #$20
    lda.l !CQ
    sta.l $004372
    sep #$30
    lda.l !CBUF
    eor #$01
    sta.l !CBUF
    plb
    rts

hdr:                            ; (M 8-bit, X/Y 16-bit, DB $7F) [A lines, window off]
    sta.w $0000,y
    iny
    lda #$FF
    sta.w $0000,y
    iny
    lda #$00
    sta.w $0000,y
    iny
    rts

colors:                         ; (M/X 8-bit, DB $7E) the fixed color of this step
    jsr kk
    sta.l !CQ
    asl a
    clc
    adc.l !CQ
    tax
    lda.l !CL+!COLS,x
    sta.w $0315
    lda.l !CL+!COLS+1,x
    sta.w $0316
    lda.l !CL+!COLS+2,x
    sta.w $0317
    rts

; the stars (M/X 8-bit, DB $7E): OAM slots !SLOT on
oam:
    lda.l !CPG
    cmp #$FF
    bne +
    rts
+   asl a
    asl a
    asl a
    asl a
    asl a                       ; page x 32 (carry: tiles $100 on)
    sta.l !CQ
    lda #$30                    ; priority 3 (over the bombers' BG, as Unity's order), palette 0
    adc #$00
    sta.l !CQ+1
    rep #$30
    lda.l !CK
    and.w #$00FF
    sta.l $7FE010               ; (x 30: x 32 - x 2)
    asl a
    asl a
    asl a
    asl a
    asl a
    sec
    sbc.l $7FE010
    sec
    sbc.l $7FE010
    clc
    adc.w #!STARF
    tax
    lda.l !CMODE
    and.w #$00FF
    beq +
    txa
    clc
    adc.w #!STARR-!STARF
    tax
+   ldy.w #$0000
    sep #$20
-   lda.l !CL+2,x               ; kind
    bne +
    lda #$E0
    sta.w $08C0+4*!SLOT,y
    bra ++
+   dec a
    asl a
    clc
    adc.l !CQ
    sta.w $08C1+4*!SLOT,y
    lda.l !CQ+1
    sta.w $08C2+4*!SLOT,y
    lda.l !CL,x
    clc
    adc.l !CX
    sta.w $08BF+4*!SLOT,y
    lda.l !CL+1,x
    clc
    adc.l !CY
    sta.w $08C0+4*!SLOT,y
++  inx
    inx
    inx
    iny
    iny
    iny
    iny
    cpy.w #4*10
    bne -
    lda #$AA                    ; 16 x 16, x < 256 (slots 112-123)
    sta.w $0ABF+(!SLOT/4)
    sta.w $0ABF+(!SLOT/4)+1
    sta.w $0ABF+(!SLOT/4)+2
    sep #$30
    rts

stop:                           ; (M/X 8-bit, DB $7E)
    lda.l !CSV
    sta.w $0308
    lda.l !CSV+1
    sta.w $0313
    lda.l !CSV+2
    sta.w $0314
    lda.l !CSV+3
    sta.w $0315
    lda.l !CSV+4
    sta.w $0316
    lda.l !CSV+5
    sta.w $0317
    lda.w $033E
    and #$7F
    sta.w $033E
    lda.w $0AEA
    and #$7F
    sta.w $0AEA
    ldx #4*9
    lda #$E0
-   sta.w $08C0+4*!SLOT,x
    dex
    dex
    dex
    dex
    bpl -
    lda.l !CPG
    cmp #$FF
    beq +
    tax
    lda #$FF                    ; the page free again
    sta.l $7E1D00,x
+   lda #$00
    sta.l !CE
    rts

; the stars' tiles into page !CPG (M/X 8-bit): top row (small TL TR, big TL TR), bottom row, through SB5's VRAM queue
qtiles:
    rep #$30
    lda.l !CPG
    and.w #$00FF
    xba
    asl a                       ; page x $200
    clc
    adc.w #$6000
    pha
    ldy.w #!STILES
    jsr dq
    pla
    clc
    adc.w #$0100
    ldy.w #!STILES+128
    jsr dq
    sep #$30
    rts

dq:                             ; (M/X 16-bit) a VRAM queue entry: 128 bytes from Y (bank !CBANK) to VRAM word A
    pha
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0080
    sta.l $7E8002,x
    pla
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    sta.l !CQ
    txa
    clc
    adc.w #6+$80
    and.w #$3FFF
    sta.l $7E0357
    phy
    plx
    lda.l !CQ
    tay
    lda.w #$007F
    phb
    db $54, $7E, !CBANK         ; MVN $7E <- !CBANK
    plb
    rts

end:
print "SYM celeb_go ", hex(celeb_go)
print "SYM end ", hex(end)
