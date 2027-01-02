; The shots of World 3's room enemies (asm/w3en.asm): no objects (an OBJ page is never sure with 4 players and Louies), 8
; places, moved and drawn by fx_oam after SB5's OAM builder, from tiles and colors of the stage's enemy sheets. Pictures:
; sb1_enemies W3_FX (!FXWEB ...: a word each in $7F, w3_blocks).

macro slot()
    lda.l !FI
    tax
endmacro

macro pic(list)                 ; draws the picture A of a list at $B5 / $B6
    asl a
    tax
    rep #$20
    lda.l <list>,x
    jsr fx_put
endmacro

; A = kind, X = the actor shooting: C set, A = the place; its way = the actor's. Keeps X
fx_new:
    pha
    phx
    ldx #$07
-   lda.l !FK,x
    beq +
    dex
    bpl -
    plx
    pla
    clc
    rts
+   txa
    sta.l !FI
    plx
    ldy $17FA,x
    lda #$00
    cpy #$FF
    beq +
    lda $06DF,y
+   asl a
    ora #$20
    ora.l !SBH,x
    pha
    lda.l !SBL,x
    pha
    lda $1872,x
    pha
    lda $182A,x
    pha
    lda $1632,x
    pha
    txa
    pha
    %slot()
    pla
    sta.l !FO,x
    pla
    sta.l !FW,x
    pla
    sta.l !FXX,x
    pla
    sta.l !FYY,x
    pla
    sta.l !FBL,x
    pla
    sta.l !FBH,x
    pla
    sta.l !FK,x
    lda #$00
    sta.l !FT,x
    sta.l !FS,x
    sta.l !FN,x
    lda.l !FO,x
    tax
    lda.l !FI
    sec
    rts

; JSL every main loop pass of 3-3 to 3-6 (asm/w3stage.asm w3s_oam), after SB5's OAM builder
fx_oam:
    php
    sep #$30
    lda.l !EFX
    bne +
    ldx #$07
-   sta.l !FK,x
    dex
    bpl -
    inc
    sta.l !EFX
    plp
    rtl
+   phb
    lda #$80
    pha
    plb
    ldx #$01
    lda $1D1D
    ora $0E20
    ora $0E21
    beq +
    dex
+   txa
    sta.l !FRUN
    ldx #$07
.slot:
    lda.l !FK,x
    beq .next
    txa
    sta.l !FI
    lda.l !FXX,x
    sta $B5
    lda.l !FYY,x
    sec
    sbc #$04
    sta $B6
    lda.l !FBL,x
    sta $C3
    lda.l !FBH,x
    sta $C4
    lda.l !FRUN
    beq +
    lda.l !FT,x
    inc
    sta.l !FT,x
+   lda.l !FK,x
    asl a
    tax
    jsr (fx_kinds-2,x)
    sep #$30
    %slot()
.next:
    dex
    bpl .slot
    plb
    plp
    rtl
fx_kinds:
    dw fx_web, fx_star, fx_spear, fx_rocket, fx_snow, fx_ball, fx_fire, fx_shadow, fx_minis, fx_blast

fx_free:
    %slot()
    lda #$00
    sta.l !FK,x
    rts

fx_step:                        ; $B5 / $B6 a cell on. X = place, kept
    phx
    lda.l !FW,x
    tax
    lda $B5
    clc
    adc.l fx_dx,x
    sta $B5
    lda $B6
    clc
    adc.l fx_dy,x
    sta $B6
    plx
    rts
fx_dx: db 0,$10,0,$F0,0
fx_dy: db 0,0,$10,0,$F0

fx_cell:                        ; A = !FC = the cell of $B5 / $B6
    lda $B5
    clc
    adc #$08
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !FC
    lda $B6
    clc
    adc #$0C
    and #$F0
    ora.l !FC
    sta.l !FC
    rts

fx_owner:                       ; X = whose it is. C set: dead
    %slot()
    lda.l !FO,x
    tax
    lda $17FA,x
    bmi +
    lda $15A2,x
    bmi +
    clc
    rts
+   sec
    rts

fx_hit:                         ; A = pixels: the seats (alive, no shield) less than that from $B5 / $B6, each axis, are hit. C set: one was
    sta $A7
    lda #$00
    sta.l !FH
    lda $B6
    clc
    adc #$04
    sta $A8
    ldy #$03
.seat:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    and #$84
    bne .next
    lda $182A,y
    sec
    sbc $B5
    bcs +
    eor #$FF
    inc
+   cmp $A7
    bcs .next
    lda $1872,y
    sec
    sbc $A8
    bcs +
    eor #$FF
    inc
+   cmp $A7
    bcs .next
    lda $15A2,y
    ora #$40
    sta $15A2,y
    lda #$01
    sta.l !FH
.next:
    dey
    bpl .seat
    lda.l !FH
    lsr a
    rts

fx_bomb:                        ; the bomb on the cell !FC goes off
    ldy #$13
-   lda $0E40,y
    beq +
    lda $0E7C,y
    cmp.l !FC
    bne +
    lda #$01
    sta $0E40,y
+   dey
    bpl -
    rts

; A place flying at 5 cells a second from the next cell on. C set: it ran into !FC ($A7 = what is there)
fx_fly:
    %slot()
    lda.l !FRUN
    bne +
    clc
    rts
+   lda.l !FN,x
    bne +
    inc
    sta.l !FN,x
    lda #$10
    bra .go
+   lda.l !FS,x
    clc
    adc #$55
    sta.l !FS,x
    lda #$01
    adc #$00
.go:
    sta $A5
    lda.l !FW,x
    dec
    beq .right
    dec
    beq .down
    dec
    beq .left
    lda $B6
    sec
    sbc $A5
    bra .y
.down:
    lda $B6
    clc
    adc $A5
.y:
    sta $B6
    clc
    adc #$04
    sta.l !FYY,x
    bra .at
.right:
    lda $B5
    clc
    adc $A5
    bra .x
.left:
    lda $B5
    sec
    sbc $A5
.x:
    sta $B5
    sta.l !FXX,x
.at:
    jsr fx_cell
    tax
    lda $1052,x
    sta $A7
    and #$F0
    beq +
    sec
    rts
+   clc
    rts

; Despider: 4 cells of web one after the other (0.5 s), 3 s each, then, on the 5th cell, a big one that opens, 4 s. Over walls too
fx_web:
    %slot()
    lda.l !FRUN                 ; (!FT in pairs of frames)
    beq +
    lda.l !FS,x
    eor #$01
    sta.l !FS,x
    beq +
    lda.l !FT,x
    dec
    sta.l !FT,x
+   lda.l !FN,x
    bne +
    jsr .reach
+   lda.l !FT,x
    cmp #180
    bcc +
    jmp fx_free
+   stz $A5
.seg:
    %slot()
    jsr fx_step
    inc $A5
    lda $A5
    dec
    sta $A7
    asl a
    asl a
    asl a
    asl a
    sec
    sbc $A7
    sta $A7
    lda.l !FT,x
    sec
    sbc $A7
    bcc .out                    ; (not yet, nor the next ones)
    sta $A7
    lda $A5
    cmp.l !FN,x
    bcs .last
    lda $A7
    cmp #90
    bcs .seg
    lsr a
    lsr a
    and #$01
    pha
    lda.l !FW,x
    tax
    pla
    clc
    adc.l .first,x
    %pic(!FXWEB)
    lda $0069                   ; (who is on it: every other frame)
    lsr a
    bcs .seg
    jsr fx_cell
    jsr w3e_hit
    bra .seg
.last:
    lda $A7
    cmp #120
    bcs .out
    ldx #$03
-   cmp.l .open,x
    bcs +
    dex
    bne -
+   phx
    txa
    %pic(!FXWEBO)
    plx
    lda #11
    cpx #$02
    bcc +
    lda #23
+   jsr fx_hit
.out:
    rts
.reach:                         ; the cells it has, up to 5, inside the field
    lda #$00
-   inc
    sta.l !FN,x
    cmp #$05
    bcs +
    jsr fx_step
    jsr fx_step
    jsr fx_cell
    and #$0F
    beq +
    cmp #$0E
    bcs +
    lda.l !FC
    cmp #$10
    bcc +
    cmp #$C0
    bcs +
    lda.l !FW,x                 ; (one back)
    dec
    eor #$02
    inc
    sta.l !FW,x
    jsr fx_step
    lda.l !FW,x
    dec
    eor #$02
    inc
    sta.l !FW,x
    lda.l !FN,x
    bra -
+   lda.l !FXX,x
    sta $B5
    lda.l !FYY,x
    sec
    sbc #$04
    sta $B6
    rts
.first: db 0,6,2,4,0
.open:  db 0,8,15,23

fx_star:                        ; IceTower: as far as a wall, a block, a bomb or a seat
    jsr fx_fly
    bcs .gone
    lda #$09
    jsr fx_hit
    bcs .gone
    %slot()
    lda.l !FT,x
    lsr a
    and #$03
    %pic(!FXSTAR)
    rts
.gone:
    jmp fx_free

fx_spear:                       ; FishMan: the same; blinks 27 frames where it stops
    %slot()
    lda.l !FN,x
    cmp #$02
    beq .blink
    jsr fx_fly
    bcs .stop
    lda #$09
    jsr fx_hit
    bcc .draw
.stop:
    %slot()
    lda #$02
    sta.l !FN,x
    lda #$00
    sta.l !FT,x
    bra .draw
.blink:
    lda.l !FT,x
    cmp #27
    bcc +
    jmp fx_free
+   and #$04
    bne .out
.draw:
    %slot()
    jsr fx_way
    %pic(!FXSPEAR)
.out:
    rts
fx_way:                         ; A = 0 up, 1 down, 2 left, 3 right
    lda.l !FW,x
    tax
    lda.l .ways,x
    rts
.ways: db 0,3,1,2,0

fx_rocket:                      ; Gurun: a bomb goes off, a soft block burns; its explosion where it stops
    jsr fx_fly
    bcs .stop
    lda #$09
    jsr fx_hit
    bcs .blast
    %slot()
    lda.l !FT,x
    lsr a
    lsr a
    lsr a
    and #$03
    cmp #$03
    bne +
    lda #$01
+   sta $A5
    jsr fx_way
    sta $A7
    asl a
    adc $A7
    adc $A5
    %pic(!FXROCKET)
    rts
.stop:
    lda $A7
    bmi .blast
    bit #$40
    beq +
    jsr fx_bomb
    bra .blast
+   and #$30
    cmp #$30                    ; (not one that burns already)
    bne .blast
    lda.l !FC
    jsl $C5441D
    sep #$30
.blast:
    %slot()
    lda #$0A
    sta.l !FK,x
    lda #$00
    sta.l !FT,x
    rts
fx_blast:
    %slot()
    lda.l !FT,x
    ldy #$00
-   cmp #$03
    bcc +
    sbc #$03
    iny
    bra -
+   cpy #$08
    bcc +
    jmp fx_free
+   tya
    %pic(!FXBLAST)
    rts

fx_snow:                        ; Pengo: a heap growing on the cell ahead (then w3e_drop's soft block)
    jsr fx_owner
    bcs .gone
    lda.l !WSPD,x
    cmp #$01
    bne .gone
    %slot()
    jsr fx_step
    lda.l !FT,x
    ldy #$00
-   cmp #$07
    bcc +
    sbc #$07
    iny
    bra -
+   cpy #$06
    bcs .gone
    tya
    %pic(!FXSNOW)
    rts
.gone:
    jmp fx_free

fx_ball:                        ; Pygmin: !FN cells out and back, 12 frames a cell, its chain behind
    jsr fx_owner
    bcc +
    jmp fx_free
+
    lda.l !WSPD,x
    cmp #$03
    bne .gone
    %slot()
    lda.l !FT,x
    ldy #$01
-   cmp #$0C
    bcc +
    sbc #$0C
    iny
    bra -
+   tya                         ; (1 .. 2n - 1)
    cmp.l !FN,x
    bcc .out
    beq .out
    lda.l !FN,x
    asl a
    sty $A5
    sec
    sbc $A5
    beq .gone
    bcc .gone
.out:
    sta $A5                     ; cells it is out
    stz $A7
.chain:
    lda $A7
    cmp $A5
    beq .ball
    pha
    jsr fx_way
    pha
    tax
    lda $B5                     ; (Unity's links: half a cell back from the ball)
    pha
    clc
    adc.l .dx,x
    sta $B5
    pla
    plx
    pha
    txa
    %pic(!FXCHAIN)
    pla
    sta $B5
    pla
    inc
    sta $A7
    %slot()
    jsr fx_step
    jsr fx_cell
    jsr w3e_hit
    bra .chain
.ball:
    lda #$00
    %pic(!FXBALL)
    rts
.gone:
    jmp fx_free
.dx: db 0,0,$F8,$0A

fx_fire:                        ; Faroh: 2 s of flames out of its mouth, 2 cells far, wherever it walks
    jsr fx_owner
    bcs .gone2
    lda $182A,x
    sta $B9
    lda $1872,x
    sec
    sbc #$04
    sta $BA
    lda $1632,x
    pha
    %slot()
    pla
    sta.l !FW,x
    lda.l !FT,x
    cmp #120
    bcc +
.gone2:
    jmp fx_free
+
    lda #$02
    sta $BB
.flame:
    %slot()
    lda $BB
    asl a
    asl a
    asl a
    clc
    adc.l !FT,x
-   cmp #$18
    bcc +
    sbc #$18
    bra -
+   sta $BC                     ; its frame: 7 pixels + 1 1/3 a frame
    lsr a
    lsr a
    clc
    adc $BC
    adc #$07
    sta $A5
    lda.l !FW,x
    dec
    beq .right
    dec
    beq .down
    dec
    beq .left
    lda $BA
    sec
    sbc $A5
    bra .y
.down:
    lda $BA
    clc
    adc $A5
.y:
    sta $B6
    lda $B9
    sta $B5
    bra .at
.right:
    lda $B9
    clc
    adc $A5
    bra .x
.left:
    lda $B9
    sec
    sbc $A5
.x:
    sta $B5
    lda $BA
    sta $B6
.at:
    jsr fx_cell
    tax
    lda $1052,x
    bit #$40
    beq +
    jsr fx_bomb
    bra .next
+   and #$B0
    bne .next
    lda #$07
    jsr fx_hit
    lda $BC
    lsr a
    lsr a
    %pic(!FXFIRE)
.next:
    dec $BB
    bmi +
    jmp .flame
+   rts

fx_shadow:                      ; the Korobokkuru's, on the ground while it is in the air
    jsr fx_owner
    bcs .gone
    lda.l !WSPD,x
    cmp #$03
    bne .gone
    lda $182A,x
    sta $B5
    lda $1872,x
    sec
    sbc #$04
    sta $B6
    ldy $17FA,x
    lda $0680,y
    cmp #$0C
    lda #$00
    rol a
    %pic(!FXSHADOW)
    rts
.gone:
    jmp fx_free

fx_minis:                       ; a dead IceTower's cell, 0.5 s later: 4 small ones, a way each
    %slot()
    lda.l !FT,x
    cmp #30
    bcs +
    rts
+   lda $1D50                   ; (the room open: its count stays)
    pha
    lda #$04
    sta.l !SS+2
.one:
    %slot()
    lda.l !FXX,x
    lsr a
    lsr a
    lsr a
    lsr a
    sta $1D28
    lda.l !FYY,x
    lsr a
    lsr a
    lsr a
    lsr a
    sta $1D2A
    lda #!TICE
    jsl $C3044C
    sep #$30
    bcs .no
    tax
    sta.l !EX
    lda #!KMINI
    sta.l !EK
    jsr w3e_init
    lda #$01
    sta.l !EM,x
    lda.l !SS+2
    sta.l !EA,x
    sta $1632,x
    lda #$08
    sta.l !EV,x
    jsr w3e_safe
    %ek(w3e_walk)
    jsr w24_show
.no:
    lda.l !SS+2
    dec
    sta.l !SS+2
    bne .one
    pla
    sta $A5
    lda.l $7FFDB1
    beq +
    lda $A5
    sta $1D50
+   jmp fx_free

; M 16-bit: A = a picture in $7F ([pieces, (dx, dy, tile, flips, size) ...]) at $B5 / $B6, tiles and colors $C3: after the last
; entry used. M, X 8-bit after
fx_put:
    rep #$10
    tax
    sep #$20
    lda.l $7F0000,x
    sta $AA
    inx
    lda #$80                    ; Y = the first free entry's bytes
    sec
    sbc $57
    rep #$20
    and #$00FF
    asl a
    asl a
    tay
    lsr a
    lsr a
    lsr a
    lsr a
    sta $B3                     ; its byte of sizes
    sep #$20
.piece:
    lda $57
    beq .full
    dec $57
    rep #$20
    lda.l $7F0002,x
    clc
    adc $C3
    sta $08C1,y
    sep #$20
    lda.l $7F0000,x
    clc
    adc $B5
    sta $08BF,y
    lda.l $7F0001,x
    clc
    adc $B6
    sta $08C0,y
    lda.l $7F0004,x
    lsr a
    lda #$00
    xba
    tya
    and #$0C
    bcc +
    ora #$10
+   lsr a
    lsr a
    stx $B1
    tax
    phy
    ldy $B3
    lda $0ABF,y
    and.l fx_mask,x
    ora.l fx_size,x
    sta $0ABF,y
    cpx #$0003                  ; (the 4th of a byte: the next one)
    beq +
    cpx #$0007
    bne ++
+   inc $B3
++  ply
    iny
    iny
    iny
    iny
    ldx $B1
    inx
    inx
    inx
    inx
    inx
    dec $AA
    bne .piece
.full:
    sep #$30
    rts
fx_mask: db $FC,$F3,$CF,$3F,$FC,$F3,$CF,$3F
fx_size: db 0,0,0,0,2,8,$20,$80
