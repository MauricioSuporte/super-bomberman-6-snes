; 3-1's players in the water (tools/sb6/features/w3water.py): SB6 Unity's World3WaterRippleTrail and
; PlayerWaterSubmersionEffect.
; w3w_tick (JSL from asm/w3stage.asm w3s_oam, after SB5's OAM builder, every main loop pass but paused ones):
; * wakes: a seat that leaves a cell of open, free water leaves a wake there (its open end behind the seat), on BG1 (3-1's
;   roof layer, see-through there) without its priority bit: over the BG2 field, under every sprite: 4 map words, !WN slots
;   of [VRAM address, word] x 4 in !WL that w3w_nmi sends whole after the rain's words (one
;   DMA of mode 4). A slot's picture changes every 6 passes (8 slots every 4th pass), !WSTEPS steps, the last one blank; a
;   slot off points at !DUMMY (a map row never shown).
; * the body under the water: the lower !WH lines of a seat's bomber = window 1 / 2 (HDMA 6, $2126-$2129): the sprites are
;   off the main screen there and on the subscreen, and BG2 (the water) is averaged with it: half water, half bomber, in
;   the sprite's own shape and whatever its palette. A window may be wider than a bomber: only sprites change in it.
;   The Frog on the ground (asm/w24.asm sb6_toad) the same way: its 3 lowest lines (!TLH), none in the air.
;   No water over a seat on a Louie, on a bomb / soft block, on the opened room's ladder, dead or out (Unity's rules).
; w3w_off (JSL): the windows given back (the exit's celebration uses them).
; State in $7F:E100-$7F:E5FF (the clown's block, not on World 3's stages; docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!ON   = $E100                   ; $A5: set up for this stage
!WIN  = $E101                   ; the windows are ours
!BUF  = $E102                   ; the table written next (0 / !TSZ)
!TK   = $E103                   ; the slot ticked next
!PH   = $E105                   ; pass: 0 / 2 the bodies, 1 the cells, 3 the wakes' steps
!WA   = $E106                   ; wakes on: the NMI sends their words
!NS   = $E104                   ; scratch
!PC   = $E108                   ; 4: each seat's cell ($FF none)
!WET  = $E160                   ; 4: the water is over it
!WCL  = $E164                   ; per wake slot: its cell
!PND  = $E170                   ; 4: the cell a seat left, its wake not drawn yet ($FF none)
!PTO  = $E174                   ; 4: the one it entered then
!PX   = $E178                   ; the seat's place
!PY   = $E179
!SY   = $E110                   ; 6 words: the bodies (4 seats, the Frog) in the water by their first line under it, then $FF
!SL   = $E11C                   ; their windows (left, right)
!LN   = $E128                   ; word: the table's line
!TY   = $E12A                   ; word: scratch
!TL   = $E12C                   ; word: window 2
!GI   = $E12E                   ; the group's first seat, its second
!GJ   = $E12F
!EN   = $E130                   ; word: end line
!SW   = $E132                   ; word
!SA   = $E134                   ; word
!WD   = $E140                   ; per wake slot: its step ($FF off)
!WDR  = $E150                   ;   its pictures' offset (direction)
!SN   = $E180                   ; 6 words: the line after their last one
!TE   = $E18C                   ; word: the last of the second's group
!BL   = $E18E                   ; `add`: left, width - 1, lines
!BW   = $E18F
!BH   = $E190
!TAB  = $E400                   ; 2 HDMA tables of !TSZ bytes (5 bodies apart: 13 entries of 5, the end)
!TSZ  = $60
!WL   = $E200                   ; the wakes' [address, word] lists
!STEP = $7FFDB1
!TOAD = $EA7F                   ; asm/w24.asm: the Frog's actor
!L    = !DB<<16

w3w_reset:                      ; (JSL at the stage's start)
    php
    sep #$30                    ; (the stage's set-up has the registers' shadows as it wants them)
    lda #$00
    sta.l $7F0000|!ON
    sta.l $7F0000|!WIN
    plp
    rtl

w3w_tick:
    php
    sep #$30
    phb
    lda #$7F
    pha
    plb
    lda.w !ON
    cmp #$A5
    beq +
    jsr setup
+   lda.l $7E1D1D
    bne .out
    lda.w !PH                   ; every second pass the bodies; the others the seats' cells or the wakes' steps
    inc a
    and #$03
    sta.w !PH
    lsr a
    bcc .body
    beq .cells
    lda.w !WA
    beq .out
    jsr steps
    bra .out
.cells:
    jsr cells
    bra .out
.body:
    lda.l !STEP                 ; (a seat on the exit: w3w_off)
    cmp #$04
    bcs .out
    lda.l $7FFDBB               ; (w3stage !RT: the screen lights up)
    bpl .out
    jsr body
.out:
    plb
    plp
    rtl

setup:
    lda #$A5
    sta.w !ON
    stz.w !WIN
    stz.w !BUF
    stz.w !TK
    stz.w !PH
    stz.w !WA
    ldx #$03
    lda #$FF
-   sta.w !PC,x
    sta.w !PND,x
    stz.w !WET,x
    dex
    bpl -
    ldx #$1F                    ; (the lists' high bytes 0)
-   stz.w !SY,x
    dex
    bpl -
    ldx #$0D
-   stz.w !SN,x
    dex
    bpl -
    ldx #!WN-1
    lda #$FF
-   sta.w !WD,x
    dex
    bpl -
    rep #$30
    ldx.w #16*!WN-4
-   lda.w #!DUMMY
    sta.w !WL,x
    lda.w #!BLANK
    sta.w !WL+2,x
    dex
    dex
    dex
    dex
    bpl -
    sep #$30
    rts

; ---- each seat's cell: the wake it leaves (once its body is off the cell: BG1 shows through the half sprites of `body`),
; the wakes it walks on (gone), whether the water is over it ----
cells:                          ; (M/X 8-bit, DB $7F)
    ldx #$03
.seat:
    lda.l $7E17FA,x
    ora.l $7E15A2,x
    bpl +
    brl .none
+   lda.l $7E182A,x             ; its place, its cell
    sta.w !PX
    clc
    adc #$08
    lsr a
    lsr a
    lsr a
    lsr a
    sta.w !TY
    lda.l $7E1872,x
    sta.w !PY
    clc
    adc #$08
    and #$F0
    ora.w !TY
    sta.w !TY
    lda.w !PC,x
    cmp.w !TY
    beq .same
    cmp #$FF
    beq .first
    pha                         ; a cell left
    lda.w !PND,x
    cmp #$FF
    beq +
    jsr emit                    ; (the one before still waited)
+   pla
    sta.w !PND,x
    lda.w !TY
    sta.w !PTO,x
.first:
    lda.w !TY
    sta.w !PC,x
.same:
    lda.w !PND,x
    cmp #$FF
    beq .over
    cmp.w !TY                   ; back on it: no wake
    beq .drop
    jsr far
    bcc .over
    jsr emit
.drop:
    lda #$FF
    sta.w !PND,x
.over:
    lda.w !WA                   ; the wakes its body comes over
    beq .wet
    ldy #!WN-1
.wake:
    lda.w !WD,y
    cmp #!WSTEPS-1              ; (blank, off)
    bcs +
    lda.w !WCL,y
    jsr far
    bcs +
    jsr kill
+   dey
    bpl .wake
.wet:
    phx
    txa                         ; riding?
    clc
    adc.l $7E0128
    tax
    lda.l $7E17FA,x
    bpl .dry
    ldx.w !TY                   ; its cell: free, or under the leaves
    cpx #!LAD0                  ; the pedestal's ladder
    beq .dry
    cpx #!LAD1
    beq .dry
    lda.l $7E1052,x
    and #$BF
    bne .dry
    plx
    lda #$01
    sta.w !WET,x
    bra .next
.dry:
    plx
    stz.w !WET,x
    bra .next
.none:
    lda #$FF
    sta.w !PC,x
    sta.w !PND,x
    stz.w !WET,x
.next:
    dex
    bmi +
    brl .seat
+   rts

far:                            ; A = a cell -> C set: the seat at !PX, !PY is wholly off it (X, Y kept)
    pha
    asl a
    asl a
    asl a
    asl a
    sec
    sbc.w !PX
    bcs +
    eor #$FF
    inc a
+   cmp #$10
    pla
    bcs +
    and #$F0
    sec
    sbc.w !PY
    bcs ++
    eor #$FF
    inc a
++  cmp #$10
+   rts

emit:                           ; the wake seat X left on !PND (X kept)
    lda.w !TY
    pha
    phx
    lda.w !PTO,x
    sta.w !TY
    lda.w !PND,x
    sta.w !TL
    tax
    lda.l !L|!WATER,x           ; open water, free
    beq +
    lda.l $7E1052,x
    bne +
    jsr spawn
+   plx
    pla
    sta.w !TY
    rts

kill:                           ; wake slot Y: blank now, off at its next step (X, Y kept)
    lda #!WSTEPS-1
    sta.w !WD,y
    phx
    tya
    asl a
    asl a
    asl a
    asl a
    tax
    rep #$20
    stz.w !WL+2,x
    stz.w !WL+6,x
    stz.w !WL+10,x
    stz.w !WL+14,x
    sep #$20
    plx
    rts

; ---- the wakes ----
steps:                          ; 8 slots every 4th pass
    lda #$08
-   pha
    jsr step
    pla
    dec a
    bne -
    rts

step:                           ; the next slot's step
    ldx.w !TK
    inx
    cpx #!WN
    bcc +
    ldx #$00
+   stx.w !TK
    lda.w !WD,x
    cmp #$FF
    beq .out
    inc a
    sta.w !WD,x
    cmp #!WSTEPS
    bcc .pic
    lda #$FF                    ; (its blank words were sent: off)
    sta.w !WD,x
    dec.w !WA
    jsr slot
    rep #$20                    ; (X/Y 16-bit: slot)
    lda.w #!DUMMY
    sta.w !WL,y
    sta.w !WL+4,y
    sta.w !WL+8,y
    sta.w !WL+12,y
.out:
    sep #$30
    rts
.pic:
    jsr slot
    jsr words
    sep #$30
    rts

; spawn: !TL = the cell left, !TY = the cell entered (M/X 8-bit)
spawn:
    ldx #!WN-1                  ; a free slot (none: no wake)
-   lda.w !WD,x
    cmp #$FF
    beq +
    dex
    bpl -
    rts
+   inc.w !WA
    stz.w !WD,x
    lda.w !TL
    sta.w !WCL,x
    lda.w !TY                   ; its way: down +16, up -16, right +1, left -1
    sec
    sbc.w !TL
    cmp #$01
    beq .right
    cmp #$FF
    beq .left
    cmp #$80
    bcc .down
    lda #2*!WDIR
    bra +
.down:
    lda #3*!WDIR
    bra +
.left:
    lda #1*!WDIR
    bra +
.right:
    lda #$00
+   sta.w !WDR,x
    jsr slot
    jsr words
    rep #$20
    lda.w !TL                   ; the cell's map address: !MAP0 + 64 x row + 2 x column
    and.w #$00F0
    asl a
    asl a
    sta.w !SA
    lda.w !TL
    and.w #$000F
    asl a
    clc
    adc.w !SA
    adc.w #!MAP0
    sta.w !WL,y
    inc a
    sta.w !WL+4,y
    clc
    adc.w #31
    sta.w !WL+8,y
    inc a
    sta.w !WL+12,y
    sep #$30
    rts

slot:                           ; X = slot -> Y (16-bit index: leaves X/Y 16-bit, M 8-bit) = its list's offset
    rep #$30
    txa
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    tay
    sep #$20
    rts

words:                          ; (M 8-bit, X/Y 16-bit) the 4 words of slot X's step
    lda.w !WDR,x
    sta.w !SW
    stz.w !SW+1
    lda.w !WD,x
    rep #$20
    and.w #$00FF
    tax
    lda.l !L|!STEPS,x
    and.w #$00FF
    clc
    adc.w !SW
    tax
    lda.l !L|!PICS,x
    sta.w !WL+2,y
    lda.l !L|!PICS+2,x
    sta.w !WL+6,y
    lda.l !L|!PICS+4,x
    sta.w !WL+10,y
    lda.l !L|!PICS+6,x
    sta.w !WL+14,y
    sep #$20
    rts

; ---- the bodies under the water ----
body:                           ; (M/X 8-bit, DB $7F)
    ldy #$00                    ; 2 x the seats in the water
    ldx #$03
.seat:
    lda.w !WET,x
    beq .next
    lda.l $7E182A,x
    clc
    adc #!WX
    sta.w !BL
    lda #!WW
    sta.w !BW
    lda #!WH
    sta.w !BH
    lda.l $7E1872,x
    clc
    adc #!WY
    jsr add
.next:
    dex
    bpl .seat
    jsr toad

    rep #$20                    ; (M 16-bit: a table entry = lines, then 2 words left | right << 8)
    lda.w #$00FF                ; (a line past any: the lists' end; high bytes 0: setup)
    sta.w !SY,y
    ldx.w !BUF                  ; X = the table
    ldy #$00
    lda.w #!TOP                 ; the HUD's lines: windows shut (hud_l21's window 2 on 21-30)
    sta.w !LN
    jsr shut
.group:
    lda.w !SY,y
    cmp.w #$00FF
    bne +
    jmp .end
+   cmp.w !LN
    beq .one
    bcc .late
    sbc.w !LN                   ; lines without a seat
    cmp.w #$0080
    bcc +
    sbc.w #$007F
    jsr shut
    lda.w #$007F
+   jsr shut
    lda.w !SY,y
    sta.w !LN
    bra .one
.late:                          ; (the last group covers its first lines)
    lda.w !SN,y
    cmp.w !LN
    beq +
    bcs .one
+   iny
    iny
    bra .group
.one:
    lda.w !SN,y
    sta.w !EN                   ; its end
    lda.w !SY+2,y
    cmp.w !EN
    bcc .two
    lda.w !EN                   ; one seat on its lines
    sec
    sbc.w !LN
    sta.w !TAB,x
    lda.w !SL,y
    sta.w !TAB+1,x
    lda.w #$00FF
    sta.w !TAB+3,x
    txa
    clc
    adc.w #$0005
    tax
    lda.w !EN
    sta.w !LN
    iny
    iny
    bra .group
.two:                           ; two or more: Y = the second's
    sty.w !GI
    iny
    iny
    sty.w !GJ
    sec
    sbc.w !LN
    beq +
    bcc +
    sta.w !TAB,x                ; the first alone
    lda.w !SL-2,y
    sta.w !TAB+1,x
    lda.w #$00FF
    sta.w !TAB+3,x
    txa
    clc
    adc.w #$0005
    tax
    lda.w !SY,y
    sta.w !LN
+   lda.w !SL,y
    sta.w !TL
    lda.w !SY,y
    clc
    adc.w #$0004
    sta.w !TY
    lda.w !SN,y
    sta.w !TE
.more:                          ; the next ones nearly on the second's lines: window 2 over them all
    iny
    iny
    lda.w !SY,y
    cmp.w !TY
    bcs .draw
    lda.w !SN,y
    cmp.w !TE
    bcc +
    sta.w !TE
+
    sep #$20
    lda.w !SL,y
    cmp.w !TL
    bcs +
    sta.w !TL
+   lda.w !SL+1,y
    cmp.w !TL+1
    bcc +
    sta.w !TL+1
+   rep #$20
    bra .more
.draw:
    phy
    ldy.w !GI
    lda.w !EN
    sec
    sbc.w !LN
    sta.w !TAB,x
    lda.w !SL,y
    sta.w !TAB+1,x
    lda.w !TL
    sta.w !TAB+3,x
    txa
    clc
    adc.w #$0005
    tax
    lda.w !EN
    sta.w !LN
    lda.w !TE
    sec
    sbc.w !LN
    beq +
    bcc +                       ; (the Frog's 3 lines over before the first's)
    sta.w !TAB,x                ; the second's last lines
    clc
    adc.w !LN
    sta.w !LN
    lda.w #$00FF
    sta.w !TAB+1,x
    lda.w !TL
    sta.w !TAB+3,x
    txa
    clc
    adc.w #$0005
    tax
+   ply
    jmp .group

.end:
    lda.w #$0001
    jsr shut
    sep #$20
    stz.w !TAB,x
    lda.w !BUF                  ; HDMA 6 reads it from the next frame's top on
    clc
    adc #!TAB&$FF
    sta.l $004362
    lda #!TAB>>8
    adc #$00
    sta.l $004363
    lda.w !BUF
    eor #!TSZ
    sta.w !BUF
    lda.w !WIN
    beq +
    rts
+   inc.w !WIN
    lda #$04                    ; mode 4: $2126-$2129
    sta.l $004360
    lda #$26
    sta.l $004361
    lda #$7F
    sta.l $004364
    lda #$AA                    ; OBJ and color window: windows 1 and 2
    sta.l $7E0308
    lda #$00
    sta.l $7E030E               ; (OR)
    sta.l $7E0315               ; (fixed color black)
    sta.l $7E0316
    sta.l $7E0317
    lda #$10                    ; subscreen: OBJ
    sta.l $7E0310
    lda #$12                    ; math inside the windows, with the subscreen
    sta.l $7E0313
    lda #$42                    ; BG2 (the field, the water): the average
    sta.l $7E0314
    lda.l $7E033E
    ora #$40
    sta.l $7E033E
    lda.l $7E0AEA
    ora #$40
    sta.l $7E0AEA
    rts

add:                            ; (M/X 8-bit) a body from line A, !BL / !BW / !BH; Y = 2 x those in the lists, + 2 (X kept)
    sty.w !NS
-   cpy #$00                    ; in the lists, by line
    beq +
    cmp.w !SY-2,y
    bcs +
    pha
    lda.w !SY-2,y
    sta.w !SY,y
    lda.w !SN-2,y
    sta.w !SN,y
    lda.w !SL-2,y
    sta.w !SL,y
    lda.w !SL-1,y
    sta.w !SL+1,y
    pla
    dey
    dey
    bra -
+   sta.w !SY,y
    clc
    adc.w !BH
    sta.w !SN,y
    lda.w !BL
    sta.w !SL,y
    clc
    adc.w !BW
    sta.w !SL+1,y
    ldy.w !NS
    iny
    iny
    rts

toad:                           ; (M/X 8-bit, Y as add's) the Frog on the ground: its lowest lines, where SB5 has just drawn it
    lda.w !TOAD
    cmp #24
    bcs .out
    tax
    lda.l $7E16C2,x
    cmp #!TOADT
    bne .out
    lda.l $7E17FA,x
    ora.l $7E15A2,x             ; (dead)
    bmi .out
    lda.l $7FF770,x             ; !WSPD: in the air
    cmp #$01
    beq .out
    lda.l $7E16AA,x             ; the pedestal's ladder
    cmp #!LAD0
    beq .out
    cmp #!LAD1
    beq .out
    lda.l $7E17FA,x
    tax
    lda.l $7E055F,x
    sec
    sbc #!TLX
    sta.w !BL
    lda #!TLW
    sta.w !BW
    lda #!TLH
    sta.w !BH
    rep #$20
    lda.l $7E2EEA,x             ; its picture: still = one piece, the joke's others (a line lower) more
    sta.b $B5
    sep #$20
    lda.l $7E2F4A,x
    sta.b $B7
    lda.b [$B5]
    cmp #$02                    ; (C: + 1)
    lda.l $7E05BF,x
    adc.l $7E067F,x
    sec
    sbc.l $7E0680,x
    sec
    sbc #!TLY
    jmp add
.out:
    rts

shut:                           ; (M 16-bit) A lines with both windows shut; Y kept
    sta.w !TAB,x
    lda.w #$00FF
    sta.w !TAB+1,x
    sta.w !TAB+3,x
    txa
    clc
    adc.w #$0005
    tax
    rts

w3w_off:
    php
    sep #$30
    lda.l $7F0000|!WIN
    beq +
    lda #$00
    sta.l $7F0000|!WIN
    sta.l $7E0308
    sta.l $7E0310
    sta.l $7E0313
    sta.l $7E0314
    lda.l $7E033E
    and #$BF
    sta.l $7E033E
    lda.l $7E0AEA
    and #$BF
    sta.l $7E0AEA
+   plp
    rtl

; NMI (JSL from w3s_rain, after the rain's words; M/X 8-bit, VMAIN $80)
w3w_nmi:
    lda.l $7F0000|!ON
    cmp #$A5
    bne +
    lda.l $7F0000|!WA
    beq +
    rep #$20
    lda.w #$1604
    sta $4300
    lda.w #!WL
    sta $4302
    lda.w #16*!WN
    sta $4305
    sep #$20
    lda #$7F
    sta $4304
    lda #$01
    sta $420B
+   rtl

print "SYM w3w_reset ", hex(w3w_reset)
print "SYM w3w_tick ", hex(w3w_tick)
print "SYM w3w_off ", hex(w3w_off)
print "SYM w3w_nmi ", hex(w3w_nmi)
print "SYM end ", hex(end)
end:
