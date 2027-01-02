; 3-8's boss: SB6 Unity's Freezer Venus (FreezerVenusBoss / Intro / Projectile.cs) and her second form Queen Oyobee
; (QueenOyobee*.cs). Part of asm/sb1_enemies.asm (incsrc): 1-7's / 2-7's block (!CB), !CKIND = 2; data: features/venus.py.
; Numbers are Unity's (1 unit = 16 px, 60 frames a second). Her ground point (!CXP, !CYP) is where she is hit and where she
; touches: 14 x 8 px at her feet, as Unity's collider.
;
;   entrance  asleep she comes down from above the screen to row 4 (one way, never a jump: the fight goes on from there),
;             a yellow light from her crown takes the Pretty Bomber, her eyes open;
;   fight     she flies to the cell of a player above her (row 3 at least), else 2-5 cells away, and there: the tornado,
;             the ice, the invocations, in turns. A hit: 51 frames of blinking, nothing interrupted.
;     tornado 2.5 s of cast, then cell by cell along the free cells after the nearest player (never into a wall, a pillar,
;             a soft block or a bomb: it turns back), 6 s; a flame or a player ends it;
;     ice     1.1 s of cast, six shards fanned down, over the pillars, gone off the floor;
;     dolls   lights on her hands and on the four cells, a step, a hop on the spot, the charge; a flame burns one, a wall
;             or a bomb (kicked on) ends it;
;   queen     HARD / HARDCORE (or L + R held in the entrance): below half her hits she changes (2.2 s), an ice wave freezes
;             everybody, then snow (it freezes) and her crown along a path shown first.
;   death     6 s of explosions, then 1-7's end -> the credits.
; Nothing can hurt that is not drawn: venus_oam draws the same slots the tests read, last in OAM (its comment).
;
; DB = $7F in every routine here (M / X 8-bit at their start and end unless noted): 16-bit names are this bank's.

!L     = $7F0000
!vPH   = $E000
!vTIM  = $E001            ; (word)
!vWANT = $E007
!vHITS = $E008
!vX    = $E00A            ; (words, pixel . 1/256)
!vY    = $E00C
!vSHOW = $E012
!vPIC  = $E013
!vPEND = $E015
!vQEND = $E016
!vHOLD = $E019
!vVIS  = $E01A
!vTB   = $E01C
!vSL   = $E01E
!vKM   = $E028
!vINV  = $E03C
!vHARD = $E0E6
!vQUEEN = $E0E7

!v     = $E100
!vST   = !v+$00           ; fight: 0 choose, 1 fly, 2 tornado cast, 3 wait (!vT), 4 ice cast, 5 invocations, 6 snow cast,
                          ; 7 crown shown, 8 crown out
!vAT   = !v+$01           ; attack index (0-2; the queen: 0-14)
!vSEQ  = !v+$02           ; animation entry (word), its frames left (0 = held at its end), the next picture ($FF none)
!vSQT  = !v+$04
!vNXT  = !v+$05
!vDX   = !v+$06           ; where she flies (words, pixel . 1/256)
!vDY   = !v+$08
!vCH   = !v+$0A           ; chases in a row
!vT    = !v+$0B           ; frames (wait / step)
!vHP0  = !v+$0C           ; hits at the start of the fight
!vSETW = !v+$0D           ; OBJ set wanted, in VRAM, being queued (1-4), its next chunk
!vSETL = !v+$0E
!vSETC = !v+$0F
!vEND  = !v+$10           ; end of our OAM entries last frame (word)
!vOSL  = !v+$12
!vA1   = !v+$14           ; OAM tile + attribute words of her sheet / of the sets
!vA2   = !v+$16
!vOFX  = !v+$18           ; (words: a sprite's top left, field pixels)
!vOFY  = !v+$1A
!vFRM  = !v+$1C
!vIT   = !v+$1E           ; entrance / change / death: frames (word)
!vT0   = !v+$20           ; scratch words
!vT1   = !v+$22
!vT2   = !v+$24
!vT3   = !v+$26
!vT4   = !v+$28
!vT5   = !v+$2A
!vT6   = !v+$2C
!vT7   = !v+$2E
!vI    = !v+$30
!vJ    = !v+$31
!vOX   = !v+$32           ; (word)
!vTX   = !v+$34           ; a point, its radius, for the tests
!vTY   = !v+$35
!vTR   = !v+$36
!vHF   = !v+$37           ; 1: v_hit hit someone
!vMR   = !v+$E0+6+28      ; (word before !CHT: unused)
!sA    = !v+$38           ; the seats: alive, x, y (centers)
!sX    = !v+$3C
!sY    = !v+$40
!tS    = !v+$44           ; tornado: 0 none, 1 flies, 2 turns, 3 ends; cell, way, step, frames (pause / end), life (word), x, y
!tC    = !v+$45
!tD    = !v+$46
!tF    = !v+$47
!tP    = !v+$48
!tL    = !v+$49
!tX    = !v+$4B
!tY    = !v+$4C
!tN    = !v+$4D           ;   next cell, scratch: best score, best way, target cell x / y
!tB    = !v+$4E
!tW    = !v+$4F
!tGX   = !v+$50
!tGY   = !v+$51
!rX    = !v+$52           ;   its trail: 3 x, y, age
!rY    = !v+$55
!rA    = !v+$58
!hA    = !v+$5B           ; lights on her hands: age
!cXR   = !v+$5C           ; the ice wave: radius (word, pixel . 1/256; 0 none), seats it reached
!wM    = !v+$5E
!cS    = !v+$5F           ; crown: 1 = out
!iX    = !v+$60           ; ice: 6 x x, y, speeds (words), age (0 none)
!iY    = !v+$6C
!iVX   = !v+$78
!iVY   = !v+$84
!iA    = !v+$90
!dX    = !v+$A0           ; dolls: 4 x x, y (words), state, frames, last cell looked at
!dY    = !v+$A4
!dS    = !v+$AC           ;   1 lights, 2 a step, 3 hop, 4 charge, 5 burnt, 6 its puff, 7 lights out
!dT    = !v+$B0
!bX    = !v+$B4           ; death: 4 explosions: x, y, age
!bY    = !v+$B8
!bA    = !v+$BC
!fZ    = !v+$C0           ; seats: frames frozen, frames nobody freezes it again, OBJ palette tinted ($FF none)
!fP    = !v+$C4
!fS    = !v+$C8
!cX    = !v+$CC           ; crown: x, y, speeds (words, pixel . 1/16), steps left, segment
!cY    = !v+$CE
!cVX   = !v+$D0
!cVY   = !v+$D2
!cN    = !v+$D4
!cG    = !v+$D5
!cM    = !v+$D6           ;   segments in all, dots
!dN    = !v+$D7
!bL    = !v+$D8           ; the light: lines, half width at its end (word, pixel . 1/256), on
!bW    = !v+$DA
!bON   = !v+$DC
!pY    = !v+$DD           ; the Pretty Bomber: y ($FF gone)
!vINI  = !v+$DE
!bAC   = !v+$DF           ; death: blink accumulator
!bSV   = !v+$E0           ; saved $0308, $0313-$0317
!wX    = !v+$E6           ; path: 7 x, y (words): to !v+$101
!wY    = !v+$F4
!kD    = $EB00            ; path's dots: 32 x, y + 40
!kE    = $EB20
!fC    = $EB40            ; the frozen seats' colors (4 x 32)
!snX   = $EE00            ; snow: 10 x (words) x, y + 40 (pixel . 1/256), speeds, state, age, delay, angle, cell, seat, frames
!snY   = $EE18
!snVX  = $EE30
!snVY  = $EE48
!snS   = $EE60
!snA   = $EE61
!snD   = $EE78
!snG   = $EE79
!snC   = $EE90
!snT   = $EE91
!snL   = $EEA8
!SNN   = 20               ; (10 flakes x 2)
!vHT   = $E400            ; the tile (address) in each slot of buffer 0 / 1 (96 words each), then each one's 12 rows
!vHR   = $E580

!VROW  = 72               ; the row she comes down to (row 4's center)
!VPRY  = 104              ; the Pretty Bomber's (row 6)

macro seq(n)
    lda.b #<n>
    jsr v_seq
endmacro

; from sun_start (JSL chain of world1's op 11; M/X 8-bit, any DB): the clown's and the common start are done
venus_start:
    phb
    lda #$7F
    pha
    plb
    ldx #$00
-   stz $E100,x
    stz $EB00,x
    stz $EE00,x
    stz $E400,x
    stz $E500,x
    inx
    bne -
    lda #$F8                    ; above the screen
    sta !vY+1
    stz !vY
    lda #$FF
    ldx #$03
-   sta !fS,x
    dex
    bpl -
    lda #$00
    jsr v_seq
    lda.b #!VPRY
    sta !pY
    lda !vHITS                  ; HARD / HARDCORE (modes.asm venus_hits): the queen comes
    cmp.b #!VHP+1
    bcc +
    lda #$01
    sta !vHARD
+   plb
    rts

; the body's actor routine (from `clown`: X = actor, Y = object, DB = $80; RTL)
venus_body:
    lda.l !CPH
    cmp #$09
    bcc +
    rtl
+   cmp #$08
    bne +
    jsr ph_sunk
    rtl
+   phb
    lda #$7F
    pha
    plb
    stz !vKM
    inc !vFRM
    jsr v_seats
    lda !vPH
    asl a
    tax
    jsr (.ph,x)
    jsr v_freeze
    jsr v_anim
    jsr v_pic
    jsr v_set
    plb
    lda.l !CKM
    beq +
    jsr killseats
+   jsr v_place
    jsr sun_win
    rtl
.ph:
    dw v_wait, v_down, v_intro, v_fight, v_trans, v_dying, v_out, v_out

; the body (an invisible enemy) with her, BG2 scrolled so that her picture's ground point is there (DB = $80). No $C3:4CFC:
; its cell bit stayed behind on every cell she had crossed.
v_place:
    lda.l !CACT
    tax
    lda.l !CXP+1
    sec
    sbc #$08
    sta $182A,x
    jsr cy_body
    sec
    sbc #$08
    sta $1872,x
    lda.l !CSHOW                ; the queen's pictures have their own ground point
    tax
    lda.l !CPIC,x
    cmp.b #!VQ0
    rep #$20
    bcc .venus
    and.w #$00FF
    cmp.w #!VTRANS
    bcs .venus
    lda.w #!VQX
    sta.l !COXV
    sep #$20                    ; she floats 2 px
    lda.l !L|!vFRM
    asl a
    asl a
    tax
    lda.l sintab,x
    clc
    adc #$80
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a                       ; 0-3
    clc
    adc.b #!VQY-2
    rep #$20
    and.w #$00FF
    bra .y
.venus:
    lda.w #!VCX
    sta.l !COXV
    lda.w #!VCY
.y:
    sta.l !COYV
    lda.l !CXP
    xba
    and.w #$00FF
    eor.w #$FFFF
    sec
    adc.l !COXV
    clc
    adc $0319
    sta $031B
    lda.l !CYP
    xba
    and.w #$00FF
    cmp.w #$00C8                ; (above the field)
    bcc +
    ora.w #$FF00
+   eor.w #$FFFF
    sec
    adc.l !COYV
    clc
    adc $031F
    sta $0321
    sep #$30
    rts

; ---- helpers ----
v_rnd:
    phb
    lda #$80
    pha
    plb
    jsl $C01DC4
    sep #$30
    plb
    rts

; A = a sound of 3-8's own (sb1_music.FIGHT_SFX: $62 tornado, $63 ice, $64 invocations)
v_cmd:
    sta.l $7E018C               ; (game_sfx: sent at the next pass)
    rts

; A = a group 2 sound (X, Y kept)
v_snd:
    phx
    phy
    phb
    pha
    lda #$80
    pha
    plb
    lda #$02
    xba
    pla
    jsl $C00CED
    sep #$30
    plb
    ply
    plx
    rts

; the live seats' centers
v_seats:
    ldx #$03
.seat:
    stz !sA,x
    lda.l $7E17FA,x
    cmp #$60
    bcs .next
    phx
    tax
    lda.l $7E04FF,x
    plx
    cmp #$10
    bcc .next
    cmp #$1A
    bcs .next
    lda.l $7E182A,x
    clc
    adc #$08
    sta !sX,x
    lda.l $7E1872,x
    clc
    adc #$08
    sta !sY,x
    lda #$01
    sta !sA,x
.next:
    dex
    bpl .seat
    rts

bits_v:
    db $01, $02, $04, $08

; live seats whose center is closer than !vTR on both axes to (!vTX, !vTY) (and not in the square's corners: Unity's are
; circles) -> !vKM, !vHF
v_hit:
    stz !vHF
    ldx #$03
.seat:
    lda !sA,x
    beq .next
    lda !sX,x
    sec
    sbc !vTX
    bcs +
    eor #$FF
    inc a
+   cmp !vTR
    bcs .next
    sta !vT7
    lda !sY,x
    sec
    sbc !vTY
    bcs +
    eor #$FF
    inc a
+   cmp !vTR
    bcs .next
    adc !vT7
    sta !vT7
    lda !vTR
    lsr a
    clc
    adc !vTR
    cmp !vT7
    bcc .next
    lda.l bits_v,x
    ora !vKM
    sta !vKM
    lda #$01
    sta !vHF
.next:
    dex
    bpl .seat
    rts

; the cell of (!vTX, !vTY) -> X, A = its $1052
v_cell:
    lda !vTX
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT7
    lda !vTY
    and #$F0
    ora !vT7
    tax
    lda.l $7E1052,x
    rts

; a bomb on cell A -> carry, X = its slot (Y kept)
v_bomb:
    sta !vT7
    ldx #$13
-   lda.l $7E0E40,x
    beq +
    lda.l $7E0E7C,x
    cmp !vT7
    beq .yes
+   dex
    bpl -
    clc
    rts
.yes:
    sec
    rts

; nearest live seat to (!vTX, !vTY) -> Y ($FF none), !vT6 = its distance (|dx| + |dy|, 255 at most)
v_near:
    ldy #$FF
    lda #$FF
    sta !vT6
    ldx #$03
.seat:
    lda !sA,x
    beq .next
    lda !sX,x
    sec
    sbc !vTX
    bcs +
    eor #$FF
    inc a
+   sta !vT7
    lda !sY,x
    sec
    sbc !vTY
    bcs +
    eor #$FF
    inc a
+   clc
    adc !vT7
    bcc +
    lda #$FE
+   cmp !vT6
    bcs .next
    sta !vT6
    txy
.next:
    dex
    bpl .seat
    rts

; cell A walkable (no wall, pillar, soft block) -> Z = 1 (X = the cell)
v_free:
    tax
    lda.l $7E1052,x
    and #$A0
    rts

; ---- her pictures ----
; animation A (v_seqs)
v_seq:
    asl a
    tax
    rep #$20
    lda.l v_seqs,x
    sta !vSEQ
    sep #$20
v_seqload:
    rep #$10
    ldx !vSEQ
-   lda.l v_seqs&$FF0000,x
    cmp #$FF                    ; loop: dw to
    bne +
    rep #$20
    lda.l (v_seqs&$FF0000)+1,x
    tax
    stx !vSEQ
    sep #$20
    bra -
+   cmp #$FE                    ; held
    bne +
    stz !vSQT
    lda #$FF
    sta !vNXT
    sep #$10
    rts
+   sta !vWANT
    lda.l (v_seqs&$FF0000)+1,x
    sta !vSQT
    lda.l (v_seqs&$FF0000)+2,x  ; the next one goes to the other buffer meanwhile
    cmp #$FF
    bne +
    rep #$20
    lda.l (v_seqs&$FF0000)+3,x
    tax
    sep #$20
    lda.l v_seqs&$FF0000,x
+   cmp #$FE
    bne +
    lda #$FF
+   sta !vNXT
    sep #$10
    rts

v_anim:
    lda !vSQT
    beq .rts
    dec !vSQT
    bne .rts
    rep #$20
    inc !vSEQ
    inc !vSEQ
    sep #$20
    jmp v_seqload
.rts:
    rts

!Q = !VQ0
v_seqs:
    dw .closed, .idle, .torn, .ice, .doll, .hurt, .open, .die, .trans, .qidle, .qice, .qlift, .qless, .qhurt, .qback
.closed:
    db 0, 15, 1, 15, 2, 15, 1, 15, $FF
    dw .closed
.idle:                          ; Opening3 / Opening4, 0.2 s
    db 6, 12, 7, 12, $FF
    dw .idle
.torn:                          ; 2.5 s: Unity's five parts
    db 8, 3, 7, 3, 8, 3, 7, 3, 8, 3, 7, 3
    db 8, 6, 9, 6, 8, 6, 9, 6, 8, 6, 9, 6, 8, 6, 9, 6, 8, 6, 9, 6
    db 10, 3, 11, 3, 10, 3, 11, 3, 10, 3, 11, 3, 10, 3, 11, 3, 10, 3, 11, 3
    db 11, 3, 8, 3, 11, 3, 8, 3, 11, 3, 8, 3, 11, 3, 8, 3, 11, 3, 8, 3
    db 12, 12, $FE
.ice:                           ; 1.1 s, ten steps
    db 17, 7, 18, 6, 19, 7, 20, 13, 19, 6, 18, 7, 19, 7, 20, 6, 19, 7, $FE
.doll:
    db 15, 5, 16, 4, $FE
.hurt:                          ; 0.45 s
    db 13, 8, 14, 8, 13, 8, 14, 3, $FF
    dw .idle
.open:
    db 3, 18, 0, 18, 3, 18, 4, 18, 5, 18, 6, 18, 7, 30, $FF
    dw .idle
.die:
    db 14, 250, $FF
    dw .die
.trans:                         ; she and her shape in the light
    db 14, 5, !VTRANS, 5, $FF
    dw .trans
.qidle:
    db !Q, 12, !Q+1, 12, !Q+2, 12, !Q+3, 12, $FF
    dw .qidle
.qice:                          ; 0.52 s: the scepter shaken
    db !Q+6, 4, !Q+7, 4, !Q+8, 4, !Q+9, 4, !Q+10, 5, !Q+11, 5, !Q+6, 5, $FE
.qlift:                         ; 0.72 s: lifted twice
    db !Q+6, 5, !Q+12, 6, !Q+6, 10, !Q+6, 5, !Q+12, 6, !Q+6, 11, $FE
.qless:
    db !Q+4, 12, !Q+5, 12, $FF
    dw .qless
.qhurt:
    db !Q+13, 27, $FF
    dw .qidle
.qback:
    db !Q, 8, $FF
    dw .qidle

; the wanted picture: shown from the buffer that holds it, else sent into the hidden one; with nothing to send, the
; animation's next one is sent there ahead
v_pic:
    lda !vPEND
    beq .idle
    rep #$20
    lda.l $7E0357               ; bytes still queued
    sec
    sbc.l $7E0355
    and.w #$3FFF
    sta !vT0
    lda !vQEND
    sec
    sbc.l $7E0355
    and.w #$3FFF
    beq .sent
    cmp !vT0
    bcc .wait
    beq .wait
.sent:
    sep #$20
    stz !vPEND
    bra .idle
.wait:
    sep #$20
.rts:
    rts
.idle:
    lda.l !SAPP                 ; (the last switch is not on the screen yet: the other buffer still is)
    bne .rts
    ldx !vSHOW
    lda !vWANT
    cmp !vPIC,x
    beq .ahead
    pha
    txa
    eor #$01
    tax
    pla
    cmp !vPIC,x
    bne .load
    stx !vSHOW
    rts
.ahead:
    lda !vNXT
    cmp #$FF
    beq .rts
    pha
    txa
    eor #$01
    tax
    pla
    cmp !vPIC,x
    beq .rts
.load:                          ; picture A into buffer X
    sta !vPIC,x
    pha
    txa
    inc a
    sta !vPEND
    dec a
    sta !vT0                    ; !vT0: the buffer's first word in !vHT
    stz !vT0+1
    rep #$30
    beq +
    lda.w #192
    sta !vT0
    lda.w #!VEXT1-64*16         ; !vT1 / !vT2: VRAM of slot 0 / (slot 64 - 64), !vT3 / !vT4: their tiles, !vT5: the map
    sta !vT2
    lda.w #(!VEXT1/16)-64
    sta !vT4
    lda.w #!CBUF1
    sta !vT1
    lda.w #!CBUF1/16
    sta !vT3
    lda.w #$4C00
    bra ++
+   lda.w #!VEXT0-64*16
    sta !vT2
    lda.w #(!VEXT0/16)-64
    sta !vT4
    lda.w #!CBUF0
    sta !vT1
    lda.w #!CBUF0/16
    sta !vT3
    lda.w #$4800
++  sta !vT5
    sep #$20
    pla
    rep #$20
    and.w #$00FF
    asl a
    tax
    ldy !VPT,x
    lda $0000,y
    sta !vI                     ; (word: !vJ too) tiles left
    iny
    iny
    stz !vT6                    ; !vT6: VRAM address that goes on the open entry (0 none), !vT7: its bytes
    stz !vT7
.tile:
    lda $0000,y                 ; slot x 2
    clc
    adc !vT0
    tax
    lda $0002,y
    cmp !vHT,x
    bne .send
    jmp .next
.send:
    sta !vHT,x
    lda $0000,y
    asl a
    asl a
    asl a                       ; slot x 16 words
    cmp.w #64*16
    bcs +
    adc !vT1
    bra ++
+   clc
    adc !vT2
++  cmp !vT6
    bne .new
    lda !vT7
    cmp.w #$0100
    bcc .more
    lda !vT6
.new:
    pha
    jsr .close
    lda.l $7E0357
    tax
    pla
    sta.l $7E8004,x
    sta !vT6
    lda.w #$0084
    sta.l $7E8000,x
.more:
    phy
    lda $0002,y
    pha
    lda.l $7E0357
    clc
    adc !vT7
    clc
    adc.w #$8006
    tay
    plx
    lda.w #31
    phb
    db $54, $7E, $7F            ; MVN: $7F -> $7E
    plb
    ply
    lda !vT7
    clc
    adc.w #32
    sta !vT7
    lda !vT6
    clc
    adc.w #16
    sta !vT6
.next:
    iny
    iny
    iny
    iny
    dec !vI
    beq +
    jmp .tile
+   jsr .close
    lda !vT0                    ; (192 -> 24)
    lsr a
    lsr a
    lsr a
    sta !vT0
    clc
    adc.w #24
    sta !vT7
.row:
    ldx !vT0
    lda $0000,y
    cmp !vHR,x
    bne .far774
    jmp .same
.far774:
    sta !vHR,x
    phy
    tay
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #24
    sta.l $7E8002,x
    lda !vT5
    sta.l $7E8004,x
!i = 0
while !i < 24
    lda.w !i,y
    beq ++
    bit.w #$0040
    bne +
    clc
    adc !vT3
    bra ++
+   clc
    adc !vT4
++  sta.l $7E8006+!i,x
!i #= !i+2
endif
    txa
    clc
    adc.w #30
    and.w #$3FFF
    sta.l $7E0357
    ply
.same:
    iny
    iny
    lda !vT5
    clc
    adc.w #32
    sta !vT5
    lda !vT0
    inc a
    inc a
    sta !vT0
    cmp !vT7
    beq +
    jmp .row
+   lda.l $7E0357
    sta !vQEND
    sep #$30
    rts
.close:                         ; the open entry is complete: its length, the queue's end
    lda !vT7
    beq +
    lda.l $7E0357
    tax
    lda !vT7
    sta.l $7E8002,x
    clc
    adc.w #6
    clc
    adc.l $7E0357
    and.w #$3FFF
    sta.l $7E0357
    stz !vT7
+   rts

; BG colors A (0 hers, 1 red, 2 the queen's, 3 white): palettes !CPAL1, !VPALB
v_bgpal:
    sta !vT0
    asl a
    asl a
    asl a
    asl a
    sec
    sbc !vT0                    ; x 15
    asl a
    asl a                       ; x 60
    tax
    ldy #$00
    rep #$20
-   lda !VBGP,x
    phx
    tyx
    sta.l $7E2910+32*!CPAL1+2,x
    plx
    lda !VBGP+30,x
    phx
    tyx
    sta.l $7E2910+32*!VPALB+2,x
    plx
    inx
    inx
    iny
    iny
    cpy #30
    bne -
    sep #$20
    lda #$01
    sta.l $7E0351
    rts

; OBJ colors A (set - 1; 4 = white)
v_objpal:
    sta !vT0
    asl a
    asl a
    asl a
    asl a
    sec
    sbc !vT0
    asl a                       ; x 30
    tay
    lda !vSL
    asl a
    asl a
    asl a
    asl a
    asl a
    tax
    lda #15
    sta !vT1
    rep #$20
-   lda !VOBJP,y
    cpy #120
    bcc +
    lda.w #$7FFF
+   sta.l $7E2A12,x
    inx
    inx
    iny
    iny
    sep #$20
    dec !vT1
    rep #$20
    bne -
    sep #$20
    lda #$01
    sta.l $7E0351
    rts

; the OBJ set !vSETW into VRAM $7800 (tiles $180-$1DF), 2 entries of 256 bytes a frame
v_set:
    lda !vSETW
    cmp !vSETL
    beq .rts
    stz !vSETL
    dec a
    tay
    jsr .chunk
    lda !vSETL
    bne .rts
    jsr .chunk
.rts:
    rts
.chunk:
    tya
    tax
    lda !vSETC
    cmp.l .n,x
    bcc +
    rep #$20                    ; all queued: in VRAM once the queue is empty
    lda.l $7E0355
    cmp.l $7E0357
    sep #$20
    bne ++
    lda !vSETW
    sta !vSETL
    stz !vSETC
++  rts
+   tya
    asl a
    tax
    phy
    rep #$30
    lda.l .at,x
    sta !vT1
    lda !vSETC
    and.w #$00FF
    xba
    clc
    adc !vT1
    sta !vT1                    ; source
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0100
    sta.l $7E8002,x
    lda !vSETC
    and.w #$00FF
    xba
    lsr a
    clc
    adc.w #$7800
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    tay
    ldx !vT1
    lda.w #$00FF
    phb
    db $54, $7E, !VSETB
    plb
    lda.l $7E0357
    clc
    adc.w #$0106
    and.w #$3FFF
    sta.l $7E0357
    sep #$30
    inc !vSETC
    ply
    rts
.n:
    db !VSETN
.at:
    dw !VSETA

; A = the set wanted
v_setask:
    sta !vSETW
    stz !vSETC
    stz !vSETL
    rts

; ---- the entrance ----
!RISE   = 30
v_wait:
    lda !vINI
    bne +
    stz !vIT
    stz !vIT+1
    inc !vINI                   ; her pages: kept out of the bombers' pool (asm/coop_e4.asm lend_pages)
    lda #$7E
    sta.l $7E1D0C
    sta.l $7E1D0D
    sta.l $7E1D0E
    lda #$0E                    ; (the highest static page, coop.asm !objmax: page 15 is lent to the Louies)
    sta.l $7E0153
    lda #$02
    jsr v_setask
    lda #$01
    jsr v_objpal
    lda #$00
    jsr v_bgpal
+   lda !vIT                    ; (the Pretty Bomber coming up already)
    bne .go
    rep #$20
    lda.l !SJW
    inc a
    sta.l !SJW
    cmp.w #!SJMAX
    sep #$20
    bcs .go
    lda.l $7FFB04
    beq .rts
    jsr tick
    bne .rts
.go:
    lda !vPEND                  ; (her picture is there)
    bne .rts
    lda !vSETL
    cmp #$02
    bne .rts
    inc !vIT                    ; first the Pretty Bomber out of the floor (o_rise; Unity: 0.5 s each the ellipse, her, its end, 0.15 s)
    lda !vIT
    cmp #$01
    bne +
    lda #$01                    ; (the colors again: the falling blocks' took the slot, asm/w3fight.asm lend)
    jmp v_objpal
+   cmp #!RISE
    bne +
    lda #$61                    ; (w3fight.py MAGIC_SFX)
    sta.l $7E018C
+   cmp.b #3*!RISE+9
    bcc .rts
    lda #$01
    sta !vVIS
    sta !vPH
    rep #$20
    lda.w #81
    sta !vTIM
    sep #$20
    jsr swin_on
.rts:
    rts

; 81 frames (1.35 s), 80 px down
v_down:
    rep #$20
    lda !vY
    clc
    adc.w #$00FD
    sta !vY
    sep #$20
    jsr tick
    bne .rts
    rep #$20
    lda.w #!VROW<<8
    sta !vY
    stz !vIT
    sep #$20
    lda #$02
    sta !vPH
    jsr swin_off
.rts:
    rts

!BTOP   = !VROW+18-42           ; the crown's line, lines down to the Pretty Bomber's feet
!BLINES = !VPRY-!VROW+42+6
!I0 = 12                        ; the light opens
!I1 = !I0+26                    ;   its ray is down: wider
!I2 = !I1+78                    ; the Pretty Bomber goes up in it
!I3 = !I2+90                    ; it closes
!I4 = !I3+104                   ; her eyes
!I5 = !I4+138                   ; the fight
v_intro:
    rep #$20
    inc !vIT
    lda !vIT
    cmp.w #!I0
    bcs +
.rts:
    sep #$20
    rts
+   beq .on
    cmp.w #!I1
    bcc .ray
    cmp.w #!I2
    bcc .wide
    cmp.w #!I3
    bcc .up
    beq .gone
    cmp.w #!I4
    bcc .narrow
    bne .far1085
    jmp .eyes
.far1085:
    cmp.w #!I5
    bcc .rts
    sep #$20
    stz !vHOLD                  ; the fight
    lda !vHITS
    sta !vHP0
    stz !vST
    stz !vAT
    stz !vCH
    lda #$03
    sta !vPH
    rts
.on:
    sep #$20
    lda #$02
    sta !bL
    rep #$20
    lda.w #$0180
    sta !bW
    jmp v_lighton
.ray:
    sep #$20
    lda !bL
    clc
    adc #$03
    cmp.b #!BLINES
    bcc +
    lda.b #!BLINES
+   sta !bL
    jmp v_light
.wide:
    lda !bW
    clc
    adc.w #$0050
    sta !bW
    jmp v_light
.up:                            ; 60 px up in 90 frames; then a white shape, blinking
    sbc.w #!I2-1
    sep #$20
    cmp #45
    bne +
    lda #$04
    jsr v_objpal
    lda !vIT
+   lda !vFRM
    and #$03
    beq +
    dec !pY
+   rts
.gone:
    sep #$20
    lda #$FF
    sta !pY
    rts
.narrow:
    lda !bW
    sec
    sbc.w #$003C
    bpl +
    lda.w #$0000
+   sta !bW
    jmp v_light
.eyes:
    sep #$20
    jsr v_lightoff
    lda #$01
    jsr v_setask
    lda #$00
    jsr v_objpal
    %seq(6)
    rts

; ---- the light: the fixed color added inside window 1, its edges by HDMA 7 (!CHT) ----
v_lighton:
    sep #$30
    ldx #$04
-   lda.l $7E0313,x
    sta !bSV+1,x
    dex
    bpl -
    lda.l $7E0308
    sta !bSV
    lda #$01
    sta !bON
    jsr v_light
    lda #$01
    sta.l $004370
    lda #$26
    sta.l $004371
    lda.b #!CHT
    sta.l $004372
    lda.b #!CHT>>8
    sta.l $004373
    lda.b #!CHT>>16
    sta.l $004374
    lda.l $7E033E
    ora #$80
    sta.l $7E033E
    lda.l $7E0AEA
    ora #$80
    sta.l $7E0AEA
    lda !bSV
    and #$0F
    ora #$20                    ; color window: window 1
    sta.l $7E0308
    lda #$10                    ; color math inside it only
    sta.l $7E0313
    lda #$37                    ; add, on BG1-3, OBJ, the backdrop
    sta.l $7E0314
    lda #18
    sta.l $7E0315
    lda #15
    sta.l $7E0316
    lda #3
    sta.l $7E0317
    rts

v_lightoff:
    lda !bON
    beq .rts
    stz !bON
    ldx #$04
-   lda !bSV+1,x
    sta.l $7E0313,x
    dex
    bpl -
    lda !bSV
    sta.l $7E0308
    lda.l $7E033E
    and #$7F
    sta.l $7E033E
    lda.l $7E0AEA
    and #$7F
    sta.l $7E0AEA
.rts:
    rts

; !CHT: !bL lines from !BTOP, 0 -> !bW wide at the last one of !BLINES (M any, X 8 at the end)
v_light:
    rep #$20
    lda !bW
    sta.l $004204
    sep #$20
    lda.b #!BLINES
    sta.l $004206
    lda !vX+1                   ; its column on the screen (8 cycles and more go by)
    sec
    sbc.l $7E0319
    sta !vT0
    lda #$80
    sta !vT1
    stz !vT1+1
    nop
    nop
    rep #$30
    lda.l $004214
    sta !vT2                    ; a line's step
    ldx.w #3
    ldy.w #!CHT
    sep #$20
    lda.b #!BTOP
    sta $0000,y
    lda #$01
    sta $0001,y
    dec a
    sta $0002,y
    iny
    iny
    iny
    lda !bL
    sta !vT3
.line:
    lda #$01
    sta $0000,y
    rep #$20
    lda !vT1
    clc
    adc !vT2
    sta !vT1
    sep #$20
    lda !vT0
    sec
    sbc !vT1+1
    sta $0001,y
    lda !vT0
    clc
    adc !vT1+1
    sta $0002,y
    iny
    iny
    iny
    dec !vT3
    bne .line
    lda #100
    sta $0000,y
    lda #$01
    sta $0001,y
    dec a
    sta $0002,y
    sta $0003,y
    sep #$10
    rts

; ---- the fight ----
v_fight:
    jsr v_hurt
    lda !vPH
    cmp #$03
    beq +
    rts
+   lda !vX+1                   ; her touch
    sta !vTX
    lda !vY+1
    sta !vTY
    jsr v_feet
    jsr v_torn
    jsr v_ices
    jsr v_dolls2
    jsr v_snow
    jsr v_crown
    jsr v_wave
    lda !vST
    asl a
    tax
    jmp (.st,x)
.st:
    dw v_choose, v_fly, v_casttorn, v_pause, v_castice, v_castdoll, v_castsnow, v_crownshow, v_crownout

; a seat under 10 px across and 7 px up / down from her ground point
v_feet:
    ldx #$03
.seat:
    lda !sA,x
    beq .next
    lda !sX,x
    sec
    sbc !vTX
    bcs +
    eor #$FF
    inc a
+   cmp #10
    bcs .next
    lda !sY,x
    sec
    sbc !vTY
    bcs +
    eor #$FF
    inc a
+   cmp #7
    bcs .next
    lda.l bits_v,x
    ora !vKM
    sta !vKM
.next:
    dex
    bpl .seat
    rts

; a flame on a cell under her feet (14 x 8 px)
v_hurt:
    lda !vINV
    beq .test
    dec !vINV
    lda !vINV                   ; blinking (0.08 s)
    beq +
    and #$04
    eor #$04
    beq ++
+   lda #$01
++  sta !vVIS
    rts
.test:
    lda #$01
    sta !vVIS
    ldy #$03
-   tyx
    lda !vX+1
    clc
    adc.l .cx,x
    sta !vTX
    lda !vY+1
    clc
    adc.l .cy,x
    sta !vTY
    jsr v_cell
    and #$04
    bne .hit
    dey
    bpl -
    rts
.hit:
    dec !vHITS
    bne +
    jmp v_death
+   lda #51
    sta !vINV
    lda !vHITS                  ; below half her hits: red, or the queen
    asl a
    cmp !vHP0
    bcs .pic
    lda !vHARD
    beq .red
    lda !vQUEEN
    bne .pic
    jmp v_change
.red:
    lda #$01
    jsr v_bgpal
.pic:
    lda !vST                    ; her hurt face only while she does nothing
    cmp #$01
    beq +
    cmp #$03
    bne .rts
+   lda !vQUEEN
    bne +
    %seq(5)
    rts
+   %seq(13)
.rts:
    rts
.cx:
    db -6, 6, -6, 6
.cy:
    db -3, -3, 3, 3

v_idle:
    lda !vQUEEN
    bne +
    lda #$01
    jmp v_seq
+   lda #$09
    jmp v_seq

; 3: !vT frames
v_pause:
    dec !vT
    bne +
    stz !vST
    stz !vCH
+   rts

; where to
v_choose:
    lda !vX+1
    sta !vTX
    lda !vY+1                   ; a seat above her body: to its cell (row 3 at least: the HUD)
    sta !vTY
    jsr v_above
    bcs .go
    jsr v_random
    bcs .go
    rts                         ; (again next frame)
.go:
    lda #$01
    sta !vST
    jmp v_idlekeep

; her flying picture, unless her hurt face is on
v_idlekeep:
    lda !vSQT
    bne +
    jmp v_idle
+   rts

; the nearest seat above her -> carry, !vDX / !vDY its cell, if she is not there
v_above:
    ldy #$FF
    lda #$FF
    sta !vT6
    ldx #$03
.seat:
    lda !sA,x
    beq .next
    lda !vTY
    sec
    sbc #28
    bcc .next
    cmp !sY,x
    bcc .next
    lda !sX,x
    sec
    sbc !vTX
    bcs +
    eor #$FF
    inc a
+   cmp !vT6
    bcs .next
    sta !vT6
    txy
.next:
    dex
    bpl .seat
    cpy #$FF
    beq .no
    tyx
    lda !sX,x
    and #$F0
    ora #$08
    sta !vT0
    lda !sY,x
    and #$F0
    cmp #$30
    bcs +
    lda #$30
+   ora #$08
    sta !vT0+1
    cmp !vTY
    bne .yes
    lda !vT0
    cmp !vTX
    beq .no
.yes:
    lda !vT0
    sta !vDX+1
    lda !vT0+1
    sta !vDY+1
    stz !vDX
    stz !vDY
    sec
    rts
.no:
    clc
    rts

; a free cell 2-5 cells away, 4 times out of 5 in rows 3-6; before the ice the nearest to a player of those tried
v_random:
    lda !vX+1
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT0                    ; her cell
    lda !vY+1
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT0+1
    lda #$FF
    sta !vT2                    ; best score
    lda #16
    sta !vI
.try:
    jsr v_rnd
    sta !vT1
    and #$0F
    bne .far1535
    jmp .no
.far1535:
    cmp #$0E
    bcc .far1537
    jmp .no
.far1537:
    sta !vTX                    ; column
    jsr v_rnd
    cmp #205
    bcs .all
    lsr a
    lsr a
    and #$03
    clc
    adc #$03                    ; 3-6
    bra +
.all:
    and #$0F
    cmp #$03
    bcs .far1551
    jmp .no
.far1551:
    cmp #$0C
    bcs .no
+   sta !vTY
    ora !vTX                    ; (a pillar: both even)
    lsr a
    bcc .no
    lda !vTX
    sec
    sbc !vT0
    bcs +
    eor #$FF
    inc a
+   sta !vT3
    lda !vTY
    sec
    sbc !vT0+1
    bcs +
    eor #$FF
    inc a
+   cmp !vT3
    bcs +
    lda !vT3
+   cmp #$02
    bcc .no
    cmp #$06
    bcs .no
    lda !vTX
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sta !vTX
    lda !vTY
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sta !vTY
    stz !vT6
    lda !vAT
    cmp #$01
    bne +
    jsr v_near
+   lda !vT6
    cmp !vT2
    bcs .no
    sta !vT2
    lda !vTX
    sta !vDX+1
    lda !vTY
    sta !vDY+1
    stz !vDX
    stz !vDY
    lda !vAT
    cmp #$01
    bne .ok
.no:
    dec !vI
    beq .far1612
    jmp .try
.far1612:
    lda !vT2
    cmp #$FF
    beq +
.ok:
    sec
    rts
+   clc
    rts

; 1: straight to it, diagonally first; each axis at 2.1 units a second / its diagonal part
v_fly:
    jsr v_idlekeep
    lda !vQUEEN
    bne +
    lda !vHARD
    beq ++
    lda #$04
    bra ++
+   lda #$08
++  tay
    rep #$20
    lda !vX
    cmp !vDX
    beq +
    lda !vY
    cmp !vDY
    beq +
    iny
    iny
+   tyx
    lda.l .speed,x
    sta !vT0
    ldx #$00
    jsr .axis
    ldx #$02
    jsr .axis
    lda !vX
    cmp !vDX
    bne .rts
    lda !vY
    cmp !vDY
    bne .rts
    sep #$20
    lda !vX+1                   ; there; a player above her again: on (Unity: until she is there), 3 times at most
    sta !vTX
    lda !vY+1
    sta !vTY
    inc !vCH
    lda !vCH
    cmp #$04
    bcs +
    jsr v_above
    bcs .rts
+   jmp v_attack
.rts:
    sep #$20
    rts
.axis:
    lda !vDX,x
    sec
    sbc !vX,x
    beq .done
    bcc .less
    cmp !vT0
    bcc .snap
    lda !vX,x
    adc !vT0
    sec
    sbc.w #$0001
    bra .set
.less:
    eor.w #$FFFF
    inc a
    cmp !vT0
    bcc .snap
    lda !vX,x
    sec
    sbc !vT0
    bra .set
.snap:
    lda !vDX,x
.set:
    sta !vX,x
.done:
    rts
.speed:                         ; straight, diagonal: normal, HARD (x 1.5), the queen (x 1.4 more)
    dw $008F, $0065, $00D7, $0098, $012D, $00D5

; there: the next attack
v_attack:
    stz !vCH
    lda !vQUEEN
    bne .queen
    lda !vAT
    beq .torn
    cmp #$01
    beq .ice
    lda #$05                    ; the invocations
    sta !vST
    stz !vT
    %seq(4)
    jmp v_atnext
.torn:
    lda #$02
    sta !vST
    %seq(2)
    jmp v_atnext
.ice:
    lda #$04
    sta !vST
    %seq(3)
    jmp v_atnext
.queen:
    lda !vAT
-   sec
    sbc #$03
    bcs -
    cmp #$FD
    bne .crown
    lda #$06
    sta !vST
    %seq(10)
    jmp v_atnext
.crown:
    jsr v_path
    lda #$07
    sta !vST
    %seq(11)
    ; (falls through)
v_atnext:
    inc !vAT
    ldx #$03
    lda !vQUEEN
    beq +
    ldx #15
+   stx !vT0
    lda !vAT
    cmp !vT0
    bcc +
    stz !vAT
+   rts

; ---- the tornado ----
v_casttorn:
    lda !vSQT
    bne .rts
    lda !vX+1
    sta !tX
    lsr a
    lsr a
    lsr a
    lsr a
    sta !tC
    lda !vY+1
    sta !tY
    and #$F0
    ora !tC
    sta !tC
    rep #$20
    lda.w #360                  ; 6 s
    sta !tL
    sep #$20
    lda #$01
    sta !tS
    sta !tD                     ; (down first)
    jsr t_choose
    lda #$62
    jsr v_cmd
    lda #150                    ; 2.5 s
    sta !vT
    lda #$03
    sta !vST
    jmp v_idle
.rts:
    rts

t_dcell:
    db 1, 16, -1, -16
t_dx:                           ; 16 px in 12 frames (5 cells a second)
    db 0, 1, 3, 4, 5, 7, 8, 9, 11, 12, 13, 15, 16

v_torn:
    ldx #$02                    ; its trail: 18 frames each
-   lda !rA,x
    beq +
    inc a
    cmp #19
    bcc ++
    lda #$00
++  sta !rA,x
+   dex
    bpl -
    lda !tS
    bne +
    rts
+   cmp #$03
    bne .lives
    dec !tP
    bne .rts
    stz !tS
.rts:
    rts
.lives:
    rep #$20
    dec !tL
    sep #$20
    beq .end
    lda !tX
    sta !vTX
    lda !tY
    sta !vTY
    jsr v_cell                  ; a flame on it
    and #$04
    bne .end
    lda #$08
    sta !vTR
    jsr v_hit
    lda !vHF
    bne .end
    lda !tS
    cmp #$02
    bne .moves
    dec !tP
    bne .rts
    jmp t_choose2
.end:
    lda #$03
    sta !tS
    lda #30                     ; its lights (5 x 0.1 s)
    sta !tP
    rts
.moves:
    inc !tF
    lda !tF
    cmp #12
    bcc .on
    ldx #$02                    ; a cell left: its trail there
-   lda !rA,x
    beq +
    dex
    bpl -
    inx
+   lda !tC
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sta !rX,x
    lda !tC
    and #$F0
    ora #$08
    sta !rY,x
    lda #$01
    sta !rA,x
    lda !tN
    sta !tC
    jsr t_place0
    jmp t_choose
.on:
    cmp #$07                    ; (0.6 of the way) a bomb in the cell ahead: back
    bne +
    lda !tN
    jsr v_bomb
    bcc +
    lda !tC
    pha
    lda !tN
    sta !tC
    pla
    sta !tN
    lda !tD
    eor #$02
    sta !tD
    lda #12-7
    sta !tF
+   jmp t_place

t_place0:
    stz !tF
t_place:                        ; x, y from its cell, way and step
    lda !tC
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sta !tX
    lda !tC
    and #$F0
    ora #$08
    sta !tY
    ldx !tF
    lda.l t_dx,x
    sta !vT0
    lda !tD
    lsr a
    bcs .y
    lsr a                       ; (0 right, 2 left)
    bcs .left
    lda !tX
    adc !vT0
    sta !tX
    rts
.left:
    lda !tX
    sbc !vT0
    sta !tX
    rts
.y: lsr a                       ; (1 down, 3 up)
    bcs .up
    lda !tY
    adc !vT0
    sta !tY
    rts
.up:
    lda !tY
    sbc !vT0
    sta !tY
    rts

; on a cell's center: the way whose crossing is nearest to its target along the free cells (crossings = odd column and row:
; all four ways are open there, so |dx| + |dy| is the walk); a turn: 9 frames still
t_choose2:
    jsr t_best
    bcs +
    lda #$02                    ; (shut in: waits)
    sta !tS
    lda #$09
    sta !tP
    rts
+   lda !tW
    sta !tD
    bra t_go
t_choose:
    jsr t_best
    bcc .wait
    lda !tW
    cmp !tD
    beq t_go
.wait:
    lda #$02
    sta !tS
    lda #$09
    sta !tP
    rts
t_go:
    lda !tW
    tax
    lda.l t_dcell,x
    clc
    adc !tC
    sta !tN
    stz !tF
    lda #$01
    sta !tS
    rts

; best way -> !tW, carry clear: none open
t_best:
    jsr t_place0
    lda !tX
    sta !vTX
    lda !tY
    sta !vTY
    jsr v_near
    cpy #$FF
    bne +
    clc
    rts
+   lda !sX,y
    lsr a
    lsr a
    lsr a
    lsr a
    sta !tGX
    lda !sY,y
    lsr a
    lsr a
    lsr a
    lsr a
    sta !tGY
    lda #$FF
    sta !tB
    lda !tD                     ; (its own way first: kept when equal)
    sta !vI
    lda #$04
    sta !vJ
.way:
    lda !vI
    and #$03
    sta !vI
    tax
    lda.l t_dcell,x
    clc
    adc !tC
    sta !vT0
    jsr v_free
    beq .far2009
    jmp .next
.far2009:
    lda !vT0
    jsr v_bomb
    bcc .far2012
    jmp .next
.far2012:
    lda !vT0                    ; the target's own cell: 0
    and #$0F
    sta !vT1
    cmp !tGX
    bne +
    lda !vT0
    lsr a
    lsr a
    lsr a
    lsr a
    cmp !tGY
    bne +
    lda #$00
    bra .score
+   lda !vT0                    ; a corridor: the crossing after it
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT1+1
    and !vT1
    lsr a
    bcs +
    ldx !vI
    lda.l t_dcell,x
    clc
    adc !vT0
    pha
    and #$0F
    sta !vT1
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT1+1
+   lda !vT1
    sec
    sbc !tGX
    bcs +
    eor #$FF
    inc a
+   sta !vT2
    lda !vT1+1
    sec
    sbc !tGY
    bcs +
    eor #$FF
    inc a
+   clc
    adc !vT2
    clc
    adc #$02
.score:
    sta !vT2
    lda !vI                     ; back where it comes from: only if it must
    eor !tD
    cmp #$02
    bne +
    lda !vT2
    beq +
    clc
    adc #$03
    sta !vT2
+   lda !vT2
    cmp !tB
    bcs .next
    sta !tB
    lda !vI
    sta !tW
.next:
    inc !vI
    dec !vJ
    beq +
    jmp .way
+   lda !tB
    cmp #$FF
    beq +
    sec
    rts
+   clc
    rts

; ---- the ice ----
v_castice:
    lda !vSQT
    bne .rts
    ldx #10
    rep #$20
-   lda !vX
    sta !iX,x
    lda !vY
    sta !iY,x
    lda.l .vx,x
    sta !iVX,x
    lda.l .vy,x
    sta !iVY,x
    dex
    dex
    bpl -
    sep #$20
    ldx #$05
    lda #$01
-   sta !iA,x
    dex
    bpl -
    rep #$20                    ; DollCast4 0.94 s, DollCast0
    lda.w #v_after
    sta !vSEQ
    sep #$20
    jsr v_seqload
    lda #66
    sta !vT
    lda #$03
    sta !vST
    lda #$63
    jmp v_cmd
.rts:
    rts
.vx:                            ; 7.6 units a second, -65 .. 65 degrees round down
    dw -470, -326, -117, 117, 326, 470
.vy:
    dw 219, 403, 505, 505, 403, 219
v_after:
    db 21, 56, 17, 10, $FF
    dw v_seqs_idle

v_ices:
    ldx #$05
.one:
    lda !iA,x
    beq .next
    inc a
    bne +
    lda #$C1                    ; (60 frames a turn)
+   sta !iA,x
    stx !vI
    txa
    asl a
    tax
    rep #$20
    lda !iX,x
    clc
    adc !iVX,x
    sta !iX,x
    lda !iY,x
    clc
    adc !iVY,x
    sta !iY,x
    sep #$20
    lda !iX+1,x
    sta !vTX
    lda !iY+1,x
    sta !vTY
    ldx !vI
    lda !vTX                    ; off the floor: gone
    cmp #$10
    bcc .gone
    cmp #$E0
    bcs .gone
    lda !vTY
    cmp #$C0
    bcs .gone
    lda #$08
    sta !vTR
    jsr v_hit
    ldx !vI
    bra .next
.gone:
    stz !iA,x
.next:
    dex
    bpl .one
    rts

; ---- the invocations ----
v_castdoll:
    inc !vT
    lda !vT
    cmp #9
    beq .hands
    cmp #21
    beq .cells
    cmp #66
    bne .rts
    stz !vST
    jmp v_idle
.hands:
    lda #$01
    sta !hA
.rts:
    rts
.cells:                         ; the four odd columns nearest to her, on her row
    lda !vX+1
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    bcs +
    asl a
    sec
    sbc #$03
    bra ++
+   asl a
    inc a
    sec
    sbc #$04
++  cmp #$80
    bcs .left
    cmp #$01
    bcs +
.left:
    lda #$01
+   cmp #$08
    bcc +
    lda #$07
+   asl a
    asl a
    asl a
    asl a
    ora #$08
    ldx #$00
-   sta !dX,x
    clc
    adc #$20
    pha
    txa
    asl a
    tay
    lda #$00
    sta !dY,y
    lda !vY+1
    sta !dY+1,y
    lda #$01
    sta !dS,x
    stz !dT,x
    pla
    inx
    cpx #$04
    bcc -
    lda #$64
    jmp v_cmd

v_dolls2:
    lda !hA
    beq +
    inc !hA
    cmp #12
    bcc +
    stz !hA
+   ldx #$03
.one:
    lda !dS,x
    bne +
    jmp .next
+   stx !vI
    inc !dT,x
    asl a
    tax
    jsr (.st-2,x)
    ldx !vI
.next:
    dex
    bmi +
    jmp .one
+   rts
.st:
    dw .lights, .walk, .hop, .rush, .burnt, .puff, .out
.lights:
    ldx !vI
    lda !dT,x
    cmp #18
    bcc .rts
.state:
    stz !dT,x
    inc !dS,x
.rts:
    rts
.walk:
    rep #$20                    ; 2.2 units a second, one cell
    lda.w #$0096
    jsr .down
    ldx !vI
    lda !dS,x
    cmp #$02
    bne .rts
    lda !dT,x
    cmp #27
    bcs .state
    rts
.hop:
    ldx !vI
    jsr .tests
    ldx !vI
    lda !dS,x
    cmp #$03
    bne .rts
    lda !dT,x
    cmp #12
    bcs .state
    rts
.rush:
    rep #$20                    ; 6.6
    lda.w #$01C3
.down:                          ; (M 16-bit) A down, then its tests
    sta !vT0
    sep #$20
    lda !vI
    asl a
    tax
    rep #$20
    lda !dY,x
    clc
    adc !vT0
    sta !dY,x
    sep #$20
    ldx !vI
.tests:
    lda !dX,x
    sta !vTX
    txa
    asl a
    tay
    lda !dY+1,y
    sta !vTY
    jsr v_cell
    bmi .wall
    and #$24
    beq +
    and #$04
    bne .fire
    bra .wall
+   lda #$08
    sta !vTR
    jsr v_hit
    lda !vTY                    ; the cell its feet come to
    clc
    adc #$08
    sta !vTY
    jsr v_cell
    sta !vT0
    and #$A0
    bne .wall
    txa
    jsr v_bomb
    bcc .rts2
    jsr v_kick                  ; a bomb: kicked on, and it is gone
.wall:
    ldx !vI
    lda #$07
    sta !dS,x
    stz !dT,x
.rts2:
    rts
.fire:
    ldx !vI
    lda #$05
    sta !dS,x
    stz !dT,x
    lda #$33                    ; SB5's enemy death
    jmp v_snd
.burnt:
    ldx !vI
    lda !dT,x
    cmp #30
    bcc .rts2
    jmp .state
.puff:
    ldx !vI
    lda !dT,x
    cmp #30
    bcc .rts2
    stz !dS,x
    rts
.out:
    ldx !vI
    lda !dT,x
    cmp #30
    bcc .rts2
    stz !dS,x
    rts

; bomb X at rest: SB5's kick ($C5:22E6) down
v_kick:
    lda.l $7E0E90,x
    and #$1F
    bne .rts
    lda.l $7E0E90,x
    and #$E0
    bne .rts
    ora #$12
    sta.l $7E0E90,x
    lda #$10
    sta.l $7E0F38,x
    lda #$02
    sta.l $7E0F4C,x
    lda.l $7E0EE0,x
    and #$FE
    sta.l $7E0EE0,x
    lda #$07
    jmp v_snd
.rts:
    rts

v_clear:                        ; every projectile gone
    stz !tS
    stz !hA
    stz !cS
    stz !dN
    stz !cXR
    stz !cXR+1
    ldx #$05
-   stz !iA,x
    dex
    bpl -
    ldx #$03
-   stz !dS,x
    dex
    bpl -
    ldx #$02
-   stz !rA,x
    dex
    bpl -
    ldx.b #!SNN-2
-   stz !snS,x
    dex
    dex
    bpl -
    rts

; ---- the queen: the change (phase 4) ----
v_change:
    jsr v_clear
    stz !vINV
    lda #$01
    sta !vVIS
    lda #$04
    sta !vPH
    rep #$20
    stz !vIT
    sep #$20
    lda #$03
    jsr v_setask
    lda #$02
    jsr v_objpal
    lda #$00
    jsr v_bgpal
    lda #$0C
    jsr v_snd
    %seq(8)
    rts

v_trans:
    rep #$20
    inc !vIT
    lda !vIT
    sep #$20
    cmp #132                    ; 2.2 s
    bcc .rts
    bne +
    stz !vVIS
    %seq(9)
    rts
+   cmp #135
    bcc .rts
    bne +
    lda #$02
    jmp v_bgpal
+   ldx !vSHOW                  ; her new picture is there
    lda !vPIC,x
    cmp.b #!VQ0
    bcc .rts
    cmp.b #!VTRANS
    bcs .rts
    lda #$01
    sta !vVIS
    sta !vQUEEN
    lda #180                    ; 3 s
    sta !vINV
    stz !vAT
    stz !wM
    rep #$20
    lda.w #$0400                ; the ice wave
    sta !cXR
    sep #$20
    lda #$03
    sta !vPH
    sta !vST
    lda #60
    sta !vT
    lda #$0C
    jmp v_snd
.rts:
    rts

; the wave: 11 units a second; a seat it reaches is frozen 3.2 s
v_wave:
    lda !cXR+1
    beq .rts
    rep #$20
    lda !cXR
    clc
    adc.w #$02EF
    sta !cXR
    sep #$20
    bcc +
    stz !cXR
    stz !cXR+1
    rts
+   ldx #$03
.seat:
    lda !sA,x
    beq .next
    lda.l bits_v,x
    and !wM
    bne .next
    lda !sX,x
    sec
    sbc !vX+1
    bcs +
    eor #$FF
    inc a
+   sta !vT0
    lda !sY,x
    sec
    sbc !vY+1
    bcs +
    eor #$FF
    inc a
+   cmp !vT0                    ; max + min / 2
    bcs +
    pha
    lda !vT0
    sta !vT1
    pla
    sta !vT0
    lda !vT1
+   lsr !vT0
    clc
    adc !vT0
    bcs .next
    cmp !cXR+1
    bcs .next
    lda.l bits_v,x
    ora !wM
    sta !wM
    lda #192
    jsr v_ice1
.next:
    dex
    bpl .seat
.rts:
    rts

; seat X frozen A frames (not again within 1.5 s): its pads are empty (ven_pads), its colors bluish
v_ice1:
    sta !vT7
    lda !fZ,x
    ora !fP,x
    bne .rts
    lda !vT7
    sta !fZ,x
    clc
    adc #90
    bcc +
    lda #$FF
+   sta !fP,x
    phx
    lda.l $7E17FA,x
    tax
    lda.l $7E06DF,x             ; its palette slot; one already blue (shared): left
    plx
    and #$07
    sta !vT6
    ldy #$03
-   lda !fS,y
    cmp !vT6
    beq .rts
    dey
    bpl -
    lda !vT6
    sta !fS,x
    phx
    txa
    jsr .at
-   lda.l $7E2A10,x
    sta !fC,y
    and.w #$7BDE                ; half its color + half a pale blue
    lsr a
    clc
    adc.w #(15<<10)|(12<<5)|4
    sta.l $7E2A10,x
    inx
    inx
    iny
    iny
    dec !vT4
    bne -
    sep #$20
    lda #$01
    sta.l $7E0351
    plx
.rts:
    rts
.at:                            ; seat A, slot !vT6 -> Y in !fC, X in the OBJ colors, 16 words (M 16-bit)
    asl a
    asl a
    asl a
    asl a
    asl a
    tay
    lda !vT6
    asl a
    asl a
    asl a
    asl a
    asl a
    tax
    rep #$20
    lda.w #16
    sta !vT4
    rts

v_freeze:
    ldx #$03
.seat:
    lda !fP,x
    beq +
    dec !fP,x
+   lda !fZ,x
    beq .next
    dec !fZ,x
    beq .thaw
    lda !sA,x                   ; (dead: its colors back)
    bne .next
    stz !fZ,x
.thaw:
    lda !fS,x
    bmi .next
    sta !vT6
    lda #$FF
    sta !fS,x
    phx
    txa
    jsr v_ice1_at
-   lda !fC,y
    sta.l $7E2A10,x
    inx
    inx
    iny
    iny
    dec !vT4
    bne -
    sep #$20
    lda #$01
    sta.l $7E0351
    plx
.next:
    dex
    bpl .seat
    rts

; JSL from asm/world1.asm intro_pads (main loop, after the pad reader; M/X 8-bit, D = 0): a frozen seat's pads
ven_pads:
    lda.l $7E1031
    cmp.b #!VSTAGE
    bne .rts
    lda.l !CKIND
    cmp #$02
    bne .rts
    ldx #$03
-   lda.l !L|!fZ,x
    beq +
    stz $2C,x
    stz $31,x
    stz $36,x
    stz $3B,x
+   dex
    bpl -
.rts:
    rtl

; ---- the queen's snow: 6 to the floor (7 s there), 4 after the players; a touch freezes 2 s ----
v_castsnow:
    lda !vSQT
    beq +
    rts
+   stz !vI
.one:
    ldx !vI
    lda #$01
    sta !snS,x
    stz !snA,x
    txa
    lsr a
    sta !vT0                    ; i
    cmp #$06
    bcs .after
    tax
    lda.l .gdelay,x
    ldy !vI
    sta !snD,y
    lda.l .gangle,x
    sta !snG,y
    sta !vT5
    lda.l .gdist,x
    sta !vT5+1
    jsr .spot                   ; its cell: round her, one a sector
    ldx !vI
    sta !snC,x
    rep #$20
    lda.w #420
    sta !snL,x
    sep #$20
    bra .next
.after:
    sbc #$06
    tax
    lda.l .pdelay,x
    ldy !vI
    sta !snD,y
    lda.l .pangle,x
    sta !snG,y
    txa                         ; its seat: the live ones in turns
    and #$03
    tax
-   lda !sA,x
    bne +
    dex
    bpl -
    ldx #$00
+   txa
    sta !snT,y
.next:
    inc !vI
    inc !vI
    lda !vI
    cmp.b #!SNN
    bcc .one
    lda #29                     ; 0.3 + 0.18 s
    sta !vT
    lda #$03
    sta !vST
    jmp v_idle
.gdelay:
    db 27, 34, 40, 47, 53, 60
.gangle:
    db 21, 64, 107, 149, 192, 235
.gdist:
    db 48, 59, 70, 82, 93, 104
.pdelay:
    db 27, 48, 70, 92
.pangle:
    db 0, 64, 128, 192
.spot:                          ; angle !vT5, distance !vT5+1 round her -> A = a free cell, none of the earlier ones'
    lda !vT5+1
    sta.l !CT2
    lda !vT5
    clc
    adc #$40
    jsr mulsin
    sta !vT1
    sep #$20
    lda !vT5+1
    sta.l !CT2
    lda !vT5
    jsr mulsin
    sta !vT2
    lda !vX+1
    and.w #$00FF
    clc
    adc !vT1
    sta !vT1
    lda !vY+1
    and.w #$00FF
    clc
    adc !vT2
    sta !vT2
    sep #$20
    jsr v_snap
-   ldx #$00
--  cpx !vI
    bcs .ok
    lda !snC,x
    cmp !vT3
    beq .taken
    inx
    inx
    bra --
.ok:
    lda !vT3
    rts
.taken:                         ; two columns on
    lda !vT3
    and #$0F
    cmp #$0C
    bcs +
    lda !vT3
    clc
    adc #$02
    bra ++
+   lda !vT3
    sec
    sbc #$0A
++  sta !vT3
    bra -

; (!vT1, !vT2) signed words, field pixels -> !vT3 = the nearest floor cell, (!vT1, !vT2) its center (words)
v_snap:
    rep #$20
    lda !vT1
    bmi +
    lsr a
    lsr a
    lsr a
    lsr a
    cmp.w #14
    bcc ++
    lda.w #13
    bra +++
++  cmp.w #$0000
    bne +++
+   lda.w #$0001
+++ sta !vT1
    lda !vT2
    bmi +
    lsr a
    lsr a
    lsr a
    lsr a
    cmp.w #12
    bcc ++
    lda.w #11
    bra +++
++  cmp.w #$0000
    bne +++
+   lda.w #$0001
+++ sta !vT2
    ora !vT1                    ; a pillar: the column after it
    lsr a
    bcs +
    inc !vT1
+   lda !vT2
    asl a
    asl a
    asl a
    asl a
    sta !vT2
    ora !vT1
    sta !vT3
    lda !vT2
    ora.w #$0008
    sta !vT2
    lda !vT1
    asl a
    asl a
    asl a
    asl a
    ora.w #$0008
    sta !vT1
    sep #$20
    rts

v_snow:
    ldx.b #!SNN-2
.one:
    lda !snS,x
    beq .next
    stx !vI
    inc !snA,x
    asl a
    tax
    jsr (.st-2,x)
    ldx !vI
.next:
    dex
    dex
    bpl .one
    rts
.st:
    dw .orbit, .fall, .after, .lies, .ends
.orbit:                         ; 2.5 units round her, 200 degrees a second, 0.45 s + its delay: harmless
    ldx !vI
    lda !vFRM
    and #$01
    clc
    adc #$02
    clc
    adc !snG,x
    sta !snG,x
    sta !vT0
    lda #40
    sta.l !CT2
    lda !vT0
    clc
    adc #$40
    jsr mulsin
    sta !vT1
    lda !vX+1
    and.w #$00FF
    clc
    adc !vT1
    bpl +
    lda.w #$0000
+   cmp.w #$0100
    bcc +
    lda.w #$00FF
+   xba
    ldx !vI
    sta !snX,x
    sep #$20
    lda #40
    sta.l !CT2
    lda !vT0
    jsr mulsin
    sta !vT1
    lda !vY+1
    and.w #$00FF
    clc
    adc !vT1
    clc
    adc.w #40-36
    bpl +
    lda.w #$0000
+   xba
    ldx !vI
    sta !snY,x
    sep #$20
    lda !snA,x
    cmp !snD,x
    bcc .rts
    stz !snA,x
    cpx #12
    bcs +
    lda #$02                    ; to its cell
    sta !snS,x
    bra .aimcell
+   lda #$03                    ; straight at its seat
    sta !snS,x
    ldy !snT,x
    lda !sX,y
    sta !vT1
    lda !sY,y
    sta !vT2
    jsr .angle
    ldx !vI
    sta !snG,x
    jmp .speed3
.rts:
    rts
.aimcell:                       ; 1.6 + 0.13 i units a second
    lda !snC,x
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sta !vT1
    lda !snC,x
    and #$F0
    ora #$08
    sta !vT2
    jsr .angle
    sta !vT0
    lda !vI
    lsr a
    tax
    lda.l .gspeed,x
    sta !vT3
    stz !vT3+1                  ; (x 1)
    jmp .set
.gspeed:
    db 109, 118, 127, 136, 145, 154
.fall:
    jsr .move
    lda !snC,x                  ; on its cell
    asl a
    asl a
    asl a
    asl a
    ora #$08
    sec
    sbc !snX+1,x
    inc a
    inc a
    cmp #$05
    bcs +
    lda !snC,x
    and #$F0
    ora #$08
    clc
    adc #40
    sec
    sbc !snY+1,x
    inc a
    inc a
    cmp #$05
    bcs +
    lda #$04
    sta !snS,x
    jmp .touch
+   lda !snA,x
    and #$0F
    bne +
    jsr .aimcell
+   jmp .touch
.lies:
    ldx !vI
    rep #$20
    dec !snL,x
    sep #$20
    bne .touch
.end:
    ldx !vI
    lda #$05
    sta !snS,x
    stz !snA,x
    rts
.after:                         ; 4.5 units a second, 20 degrees a second toward it while it is within 55 degrees
    jsr .move
    bcs .end
    lda !snA,x
    and #$03
    bne .touch
    ldy !snT,x
    lda !sA,y
    beq .touch
    lda !sX,y
    sta !vT1
    lda !sY,y
    sta !vT2
    jsr .angle
    ldx !vI
    sec
    sbc !snG,x
    clc
    adc #39
    cmp #79
    bcs .touch
    cmp #39
    beq .touch
    bcc +
    inc !snG,x
    bra ++
+   dec !snG,x
++  jsr .speed3
.touch:
    ldx !vI
    lda !snX+1,x
    sta !vTX
    lda !snY+1,x
    sec
    sbc #40
    bcc .no                     ; (over the field's top)
    sta !vTY
    lda #$07                    ; radius 0.22 units, on the floor 0.38, + the player's
    ldy !snS,x
    cpy #$04
    bne +
    lda #$09
+   sta !vTR
    lda !vKM
    pha
    stz !vKM
    jsr v_hit
    lda !vKM
    beq +
    ldx #$03
-   lda.l bits_v,x
    and !vKM
    beq ++
    lda #120
    jsr v_ice1
++  dex
    bpl -
    jsr .end
+   pla
    sta !vKM
.no:
    rts
.ends:
    ldx !vI
    lda !snA,x
    cmp #30
    bcc .no
    stz !snS,x
    rts
.move:                          ; carry: off the floor (its first 40 frames may be over the field's edge)
    ldx !vI
    rep #$20
    lda !snX,x
    clc
    adc !snVX,x
    sta !snX,x
    lda !snY,x
    clc
    adc !snVY,x
    sta !snY,x
    sep #$20
    lda !snA,x
    cmp #40
    bcs +
    clc
    rts
+   lda !snX+1,x
    cmp #$10
    bcc .off
    cmp #$E0
    bcs .off
    lda !snY+1,x
    cmp #$C0+40
    rts
.off:
    sec
    rts
.speed3:                        ; 1.2 px a frame along !snG
    lda !snG,x
    sta !vT0
    lda #154
    sta !vT3
    lda #$01
    sta !vT3+1                  ; (x 2)
.set:                           ; speed !vT3 / 256 (x 2) along !vT0
    lda !vT3
    sta.l !CT2
    lda !vT0
    clc
    adc #$40
    jsr mulsin
    jsr .twice
    ldx !vI
    sta !snVX,x
    sep #$20
    lda !vT3
    sta.l !CT2
    lda !vT0
    jsr mulsin
    jsr .twice
    ldx !vI
    sta !snVY,x
    sep #$20
    rts
.twice:
    sep #$20
    pha
    lda !vT3+1
    lsr a
    pla
    rep #$20
    bcc +
    asl a
+   rts
.angle:                         ; from flake !vI to (!vT1, !vT2) (bytes, field) -> A
    ldx !vI
    lda !snX+1,x
    sta !vT4
    lda !snY+1,x
    sta !vT5
    stz !vT1+1
    stz !vT2+1
    stz !vT4+1
    stz !vT5+1
    rep #$20
    lda !vT1
    sec
    sbc !vT4
    sta.l !CT0
    lda !vT2
    clc
    adc.w #40
    sec
    sbc !vT5
    sta.l !CT1
    jmp aim_d

; ---- the queen's crown: a path from her head and back, shown 0.72 s, then 19 units a second along it ----
; its pattern: points at kd x the way to the nearest player + ks x 2.5 units aside (x 1.41: Unity's ExpandCrownPath)
v_path:
    lda !vX+1
    sta !vTX
    lda !vY+1
    sta !vTY
    jsr v_near
    cpy #$FF
    bne +
    ldy #$00
+   rep #$20
    lda !vX+1
    and.w #$00FF
    sta !wX
    lda !vY+1
    and.w #$00FF
    sec
    sbc.w #78
    sta !wY
    lda !sX,y
    and.w #$00FF
    sec
    sbc !wX
    sta !vT4
    sta.l !CT0
    lda !sY,y
    and.w #$00FF
    sec
    sbc !wY
    sta !vT5
    sta.l !CT1
    lda.l !CT1                  ; (N for .abs)
    jsr aim_d
    clc
    adc #$40                    ; aside
    sta !vT0
    lda !vAT
    lsr a
    bcc +
    lda !vT0
    clc
    adc #$80
    sta !vT0
+   lda #57
    sta.l !CT2
    lda !vT0
    clc
    adc #$40
    jsr mulsin
    sta !vT6                    ; aside x, y
    sep #$20
    lda #57
    sta.l !CT2
    lda !vT0
    jsr mulsin
    sta !cX                     ; (scratch: the crown is not out)
    lda !vT4
    jsr .x14
    sta !vT4
    lda !vT5
    jsr .x14
    sta !vT5
    sep #$20
    lda !vAT
-   cmp #$05
    bcc +
    sbc #$05
    bra -
+   asl a
    asl a
    asl a
    asl a
    sta !vJ                     ; pattern x 16
    lda #$02
    sta !vI                     ; point x 2
.point:
    ldx !vJ
    lda.l .pat,x
    cmp #$80
    bne +
    jmp .done
+   sta !vT7                    ; kd (halves)
    lda.l .pat+1,x
    sta !vT7+1                  ; ks
    inx
    inx
    stx !vJ
    rep #$20
    lda !vT4
    jsr .kd
    sta !vT1
    lda !vT6
    jsr .ks
    clc
    adc !vT1
    clc
    adc !wX
    sta !vT1
    lda !vT5
    jsr .kd
    sta !vT2
    lda !cX
    jsr .ks
    clc
    adc !vT2
    clc
    adc !wY
    sta !vT2
    sep #$20
    jsr v_snap
    ldx !vI
    rep #$20
    lda !vT1
    sta !wX,x
    lda !vT2
    sta !wY,x
    sep #$20
    inx
    inx
    stx !vI
    jmp .point
.done:
    ldx !vI                     ; and back
    rep #$20
    lda !wX
    sta !wX,x
    lda !wY
    sta !wY,x
    sep #$20
    txa
    lsr a
    sta !cM                     ; segments
    stz !cG                     ; its dots: every 5th step
    stz !dN
.seg:
    jsr c_seg
.dots:
    lda !dN
    cmp #32
    bcs .full
    tax
    rep #$20
    lda !cX
    lsr a
    lsr a
    lsr a
    lsr a
    sep #$20
    sta !kD,x
    rep #$20
    lda !cY
    clc
    adc.w #40*16
    lsr a
    lsr a
    lsr a
    lsr a
    sep #$20
    sta !kE,x
    inc !dN
    lda !cN
    cmp #$06
    bcc .nseg
    sbc #$05
    sta !cN
    rep #$20
    lda !cVX
    asl a
    asl a
    clc
    adc !cVX
    clc
    adc !cX
    sta !cX
    lda !cVY
    asl a
    asl a
    clc
    adc !cVY
    clc
    adc !cY
    sta !cY
    sep #$20
    bra .dots
.nseg:
    inc !cG
    lda !cG
    cmp !cM
    bcc .seg
.full:
    rts
.x14:                           ; A (signed word) x 1.41 (1 + 1/4 + 1/8 + 1/32)
    sta !vT7
    jsr .half
    jsr .half
    sta !vT1
    jsr .half
    pha
    clc
    adc !vT1
    sta !vT1
    pla
    jsr .half
    jsr .half
    clc
    adc !vT1
    clc
    adc !vT7
    rts
.half:
    cmp.w #$8000
    ror a
    rts
.kd:                            ; A x 0, 1/2, 1
    pha
    lda !vT7
    and.w #$00FF
    beq .zero
    dec a
    beq .h
    pla
    rts
.h: pla
    bra .half
.ks:                            ; A x 0, 1, -1 (2)
    pha
    lda !vT7+1
    and.w #$00FF
    beq .zero
    dec a
    beq +
    pla
    eor.w #$FFFF
    inc a
    rts
+   pla
    rts
.zero:
    pla
    lda.w #$0000
    rts
.pat:                           ; kd, ks (16 bytes each)
    db 2,1, 2,2, $80,0,0,0,0,0,0,0,0,0,0,0
    db 1,1, 2,0, 1,2, $80,0,0,0,0,0,0,0,0,0
    db 2,0, 2,1, 0,1, $80,0,0,0,0,0,0,0,0,0
    db 2,1, 1,0, 2,2, $80,0,0,0,0,0,0,0,0,0
    db 0,1, 2,2, 2,1, 0,2, $80,0,0,0,0,0,0,0

; segment !cG: !cX / !cY at its start, its speeds (5 px a frame), its steps !cN
c_seg:
    lda !cG
    asl a
    tax
    rep #$20
    lda !wX,x
    asl a
    asl a
    asl a
    asl a
    sta !cX
    lda !wY,x
    asl a
    asl a
    asl a
    asl a
    sta !cY
    lda !wX+2,x
    sec
    sbc !wX,x
    sta !vT0
    bpl +
    eor.w #$FFFF
    inc a
+   sta !vT2
    lda !wY+2,x
    sec
    sbc !wY,x
    sta !vT1
    bpl +
    eor.w #$FFFF
    inc a
+   cmp !vT2                    ; A = max, !vT2 = min
    bcs +
    pha
    lda !vT2
    sta !vT3
    pla
    sta !vT2
    lda !vT3
+   sta !vT3
    lda !vT2
    lsr a
    lsr a
    lsr a
    sta !vT2
    asl a
    clc
    adc !vT2                    ; + 3/8 min
    clc
    adc !vT3
    sta !vT3                    ; x 13 / 64
    asl a
    clc
    adc !vT3
    asl a
    asl a
    clc
    adc !vT3
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    bne +
    inc a
+   sep #$20
    sta !cN
    rep #$20
    lda !vT0
    jsr .div
    sta !cVX
    lda !vT1
    jsr .div
    sta !cVY
    sep #$20
    rts
.div:                           ; A (signed) x 16 / !cN
    php
    bpl +
    eor.w #$FFFF
    inc a
+   asl a
    asl a
    asl a
    asl a
    sta.l $004204
    sep #$20
    lda !cN
    sta.l $004206
    rep #$20
    nop
    nop
    nop
    nop
    nop
    nop
    lda.l $004214
    plp
    bpl +
    eor.w #$FFFF
    inc a
+   rep #$20
    rts

v_crownshow:
    lda !vSQT
    bne .rts
    stz !cG
    jsr c_seg
    lda #$01
    sta !cS
    lda #$08
    sta !vST
    %seq(12)
.rts:
    rts

v_crown:
    lda !cS
    beq .rts
    dec !cN
    bne .step
    inc !cG
    lda !cG
    cmp !cM
    bcs .home
    jsr c_seg
    bra .test
.home:
    stz !cS
.rts:
    rts
.step:
    rep #$20
    lda !cX
    clc
    adc !cVX
    sta !cX
    lda !cY
    clc
    adc !cVY
    sta !cY
    sep #$20
.test:
    rep #$20
    lda !cY
    bmi .rts2
    lsr a
    lsr a
    lsr a
    lsr a
    sep #$20
    sta !vTY
    rep #$20
    lda !cX
    lsr a
    lsr a
    lsr a
    lsr a
    sep #$20
    sta !vTX
    lda #10                     ; 0.45 units + the player's
    sta !vTR
    jmp v_hit
.rts2:
    sep #$20
    rts

v_crownout:
    lda !cS
    bne .rts
    stz !dN
    lda #11
    sta !vT
    lda #$03
    sta !vST
    %seq(14)
.rts:
    rts

; ---- her death (phase 5): 6 s ----
v_death:
    jsr v_clear
    lda #$A5
    sta !vHOLD
    stz !vINV
    stz !bAC
    rep #$20
    stz !vIT
    sep #$20
    lda #$05
    sta !vPH
    lda #$04
    jsr v_setask
    lda #$03
    jsr v_objpal
    ldx #$03                    ; nobody stays frozen
    lda #$01
-   ldy !fZ,x
    beq +
    sta !fZ,x
+   dex
    bpl -
    lda !vQUEEN
    bne +
    %seq(7)
    rts
+   lda.b #13
    jsr v_seq
    lda #$00                    ; (held)
    sta !vSQT
    rts

v_dying:
    jsr v_booms
    rep #$20
    inc !vIT
    lda !vIT
    cmp.w #360
    bcs .over
    sta.l $004204
    sep #$20
    lda #$09                    ; an explosion every 0.15 s
    sta.l $004206
    lda !vIT                    ; (the divider: 16 cycles)
    lsr a
    lsr a
    lsr a
    clc
    adc #$08
    clc
    adc !bAC                    ; she blinks faster and faster (2 -> 10 a second)
    sta !bAC
    stz !vVIS
    cmp #190
    bcs +
    inc !vVIS
+   lda.l $004216
    bne .rts2
    jsr v_boom
.rts2:
    lda !vIT                    ; its sound as 1-7's clown's: every 16 frames, and one as she goes
    and #$0F
    bne .rts
    lda #$0C
    jmp v_snd
.over:
    sep #$20
    lda #$0C
    jsr v_snd
    stz !vVIS
    lda #30
    sta !vT
    lda #$06
    sta !vPH
.rts:
    rts

; 6: the last explosions, then 1-7's end (ph_sunk: the win, the next stage)
v_out:
    jsr v_booms
    dec !vT
    bne +
    rep #$20
    lda.w #$0010
    sta !vTIM
    sep #$20
    lda #$08
    sta !vPH
+   rts

v_booms:
    ldx #$03
-   lda !bA,x
    beq +
    inc a
    cmp #31
    bcc ++
    lda #$00
++  sta !bA,x
+   dex
    bpl -
    rts

v_boom:                         ; a new one within 17 px of her body
    ldx #$03
-   lda !bA,x
    beq +
    dex
    bpl -
    rts
+   phx
    jsr v_rnd
    plx
    pha
    and #$1F
    clc
    adc !vX+1
    sec
    sbc #16
    sta !bX,x
    pla
    lsr a
    lsr a
    lsr a
    clc
    adc !vY+1
    sec
    sbc #28+16
    bcs +
    lda #$00
+   sta !bY,x
    lda #$01
    sta !bA,x
    rts

; ---- OAM (from clown_oam, M/X 8-bit; PHP'd there) ----
; After SB5's entries, as many as it takes, without 2-7's priority rotation: a line has room for 34 tiles and the PPU
; fetches them from its LAST object to its first: the first ones are dropped. Rotated to the front (until 2027-01), her
; ice and tornado lost up to 11 of their 16 lines beside the seats and their bombs (and still killed).
venus_oam:
    phb
    lda #$7F
    pha
    plb
    rep #$30
    lda.l $7E0058
    and.w #$01FC
    sta !vOSL
    lda !vSL
    and.w #$0007
    xba
    asl a
    ora.w #$3000
    sta !vT0
    ora.w #$0180
    sta !vA2
    lda !vTB
    and.w #$01FF
    ora !vT0
    sta !vA1
    sep #$30
    lda !vPH
    asl a
    tax
    jsr (.ph,x)
    rep #$30                    ; hide what is left of last frame's
    ldx !vOSL
-   cpx !vEND
    bcs +
    lda.w #$E000
    sta.l $7E08BF,x
    inx
    inx
    inx
    inx
    bra -
+   lda !vOSL
    sta !vEND
    sep #$30
    lda !vPH                    ; (sun_nmi: the buffer and BG2 on / off with this OAM)
    cmp #$08
    bcs +
    lda !vSHOW
    beq ++
    lda #!CSC1
    bra +++
++  lda #!CSC0
+++ sta.l !SSC
    lda !vVIS
    sta.l !SVIS
    lda #$01
    sta.l !SAPP
+   plb
    rts
.ph:
    dw o_pretty, o_pretty, o_pretty, o_fight, o_ring, o_booms, o_booms, o_none, o_none, o_none

o_none:
    rts

; 16x16 sprite at (!vOFX, !vOFY), cell A (8-bit) of her sheet / of the set / the same with flips !vT5+1 ($40 / $80).
; M/X 8-bit.
o_sheet:
    jsr o_cell
    clc
    adc !vA1
    bra o_spr
o_set:
    jsr o_cell
    clc
    adc !vA2
o_spr:                          ; (M 16-bit) A = tile + attributes
    ora !vT5                    ; (its low byte is 0)
    sta !vT7
    rep #$10
    ldx !vOSL
    cpx.w #128*4
    bcc .far3841
    jmp .out
.far3841:
    lda !vOFX
    sec
    sbc.l $7E0319
    sta !vOX
    clc
    adc.w #16
    cmp.w #256+16
    bcs .out
    lda !vOFY
    sec
    sbc.l $7E031F
    dec a
    sta !vT6
    clc
    adc.w #16
    cmp.w #224+16
    bcs .out
    lda !vT6
    xba
    and.w #$FF00
    sta !vT6
    lda !vOX
    and.w #$00FF
    ora !vT6
    sta.l $7E08BF,x
    lda !vT7
    sta.l $7E08C1,x
    txa
    clc
    adc.w #$0004
    sta !vOSL
    txa
    lsr a
    lsr a
    pha
    lsr a
    lsr a
    sta !vT6                    ; its byte of high bits
    pla
    and.w #$0003
    tax
    sep #$20
    lda !vOX+1
    and #$01
    beq +
    lda.l .hi,x
+   ora.l .big,x
    sta !vT7
    lda.l .keep,x
    ldx !vT6
    and.l $7E0ABF,x
    ora !vT7
    sta.l $7E0ABF,x
.out:
    sep #$30
    rts
.hi:
    db $01, $04, $10, $40
.big:
    db $02, $08, $20, $80
.keep:
    db $FC, $F3, $CF, $3F

o_cell:                         ; cell A -> A (M 16-bit) its tile: 32 x (cell / 8) + 2 x (cell & 7)
    pha
    and #$F8
    asl a
    asl a
    sta !vT7
    pla
    and #$07
    asl a
    ora !vT7
    rep #$20
    and.w #$00FF
    rts

o_noflip:
    stz !vT5
    stz !vT5+1
    rts

; (!vTX, !vTY) - 8 -> !vOFX, !vOFY
o_at8:
    rep #$20
    lda !vTX
    and.w #$00FF
    sec
    sbc.w #$0008
    sta !vOFX
    lda !vTY
    and.w #$00FF
    sec
    sbc.w #$0008
    sta !vOFY
    sep #$20
    rts

; 32 x 32 at (!vOFX, !vOFY): cells !vT4 + 0-3 of the set (TL TR BL BR)
o_four:                         ; (!vT4 a multiple of 4: one row of the sheet)
    rep #$30                    ; wholly on the screen (nearly always): all four at once
    ldx !vOSL
    cpx.w #125*4
    bcc +
    jmp .slow
+    lda !vOFX
    sec
    sbc.l $7E0319
    cmp.w #240
    bcc +
    jmp .slow
+    sta !vOX
    lda !vOFY
    sec
    sbc.l $7E031F
    dec a
    cmp.w #208
    bcc +
    jmp .slow
+    xba
    ora !vOX
    sta.l $7E08BF,x
    clc
    adc.w #16
    sta.l $7E08C3,x
    adc.w #$1000-16
    sta.l $7E08C7,x
    adc.w #16
    sta.l $7E08CB,x
    sep #$20
    lda !vT4
    jsr o_cell
    clc
    adc !vA2
    sta.l $7E08C1,x
    inc a
    inc a
    sta.l $7E08C5,x
    inc a
    inc a
    sta.l $7E08C9,x
    inc a
    inc a
    sta.l $7E08CD,x
    txa
    clc
    adc.w #16
    sta !vOSL
    txa
    lsr a
    lsr a
    lsr a
    lsr a
    sta !vT6                    ; its byte of high bits
    txa
    lsr a
    and.w #$0006
    tax
    lda.l .big4,x
    sta !vT1
    lda.l .keep4,x
    ldx !vT6
    and.l $7E0ABF,x
    ora !vT1
    sta.l $7E0ABF,x
    sep #$30
    rts
.big4:
    dw $00AA, $02A8, $0AA0, $2A80
.keep4:
    dw $FF00, $FC03, $F00F, $C03F
.slow:
    sep #$30
    lda !vT4
    jsr o_set
    jsr o_right
    lda !vT4
    inc a
    jsr o_set
    jsr o_downleft
    lda !vT4
    inc a
    inc a
    jsr o_set
    jsr o_right
    lda !vT4
    clc
    adc #$03
    jmp o_set
o_right:
    rep #$20
    lda !vOFX
    clc
    adc.w #16
    sta !vOFX
    sep #$20
    rts
o_downleft:
    rep #$20
    lda !vOFX
    sec
    sbc.w #16
    sta !vOFX
    lda !vOFY
    clc
    adc.w #16
    sta !vOFY
    sep #$20
    rts

; the entrance: the Pretty Bomber, her shadow on the floor
o_pretty:
    jsr o_noflip
    lda !vSETL
    cmp #$02
    beq +
    rts
+   lda !vPH
    bne +
    jmp o_rise
+
    lda !pY
    cmp #$FF
    beq .shadow
    cmp.b #!VPRY                ; (going up: blinking)
    beq +
    lda !vFRM
    and #$04
    bne .rts
+   rep #$20
    lda.w #!SX0-16
    sta !vOFX
    lda !pY
    and.w #$00FF
    sec
    sbc.w #16
    sta !vOFY
    sep #$20
    stz !vT4
    jsr o_four
.shadow:
    lda !vPH
    cmp #$01
    bne .rts
    lda !vTIM                   ; 81 -> 0: 4 sizes
    lsr a
    lsr a
    cmp #$15
    bcs .rts
    eor #$FF
    clc
    adc #$15
    lsr a
    lsr a
    cmp #$04
    bcc +
    lda #$03
+   clc
    adc #$04
    sta !vT4
    rep #$20
    lda.w #!SX0-16
    sta !vOFX
    lda.w #!VROW-7
    sta !vOFY
    sep #$20
    lda !vT4
    jsr o_set
    jsr o_right
    lda #$40
    sta !vT5+1
    lda !vT4
    jsr o_set
    stz !vT5+1
.rts:
    rts

; she comes up (PrettyBomberMagicEffect; features/venus.py rise_cells): the set's cells 8-13 her top 8 / 12 / 16 lines, 16-19 20 lines,
; 14-15, 20-23 the ellipse, growing; behind her
o_rise:
    lda !vIT
    bne +
    rts
+   sec
    sbc #!RISE
    bcc .ring
    rep #$20
    pha
    lda.w #!SX0-16
    sta !vOFX
    lda.w #!VPRY
    sta !vOFY
    pla
    sep #$20
    cmp #15
    bcs .tall
    ldx #$08
    cmp #5
    bcc +
    ldx #$0A
    cmp #10
    bcc +
    ldx #$0C
+   stx !vT4
    txa
    jsr o_set
    jsr o_right
    lda !vT4
    inc a
    jsr o_set
    bra .ring
.tall:
    ldx #$10
    cmp #23
    bcc +
    ldx #$00
+   stx !vT4
    rep #$20
    lda !vOFY
    sec
    sbc.w #16
    sta !vOFY
    sep #$20
    jsr o_four
.ring:
    sep #$30
    lda !vIT
    cmp.b #3*!RISE
    bcs .rts
    cmp.b #2*!RISE              ; (closing: as growing, backwards)
    bcc +
    eor #$FF
    clc
    adc.b #3*!RISE+1
+   ldx #$0E
    cmp #10
    bcc +
    ldx #$14
    cmp #20
    bcc +
    ldx #$16
+   stx !vT4
    rep #$20
    lda.w #!SX0-16
    sta !vOFX
    lda.w #!VPRY
    sta !vOFY
    sep #$20
    lda !vT4
    jsr o_set
    jsr o_right
    lda !vT4
    inc a
    jmp o_set
.rts:
    rts

; the fight
o_fight:
    jsr o_noflip
    lda !vQUEEN
    beq +
    jmp o_queen
+   lda !tS                     ; the tornado: 20 x 32, 8 px over its point
    beq .trail
    ldx !tX
    stx !vTX
    ldx !tY
    stx !vTY
    cmp #$03
    bne +
    lda #30
    sec
    sbc !tP
    jsr o_light
    bra .trail
+   jsr o_at8
    lda !vFRM                   ; 10 a second
    jsr o_third
    asl a
    clc
    adc #$03
    sta !vT4                    ; its lower half, then the upper one
    jsr o_sheet
    jsr o_up16
    lda !vT4
    dec a
    jsr o_sheet
.trail:
    ldy #$02
.tr:
    lda !rA,y
    beq +
    dec a
    jsr o_sixth                 ; Tornado2, 1, 0
    eor #$FF
    clc
    adc #$0B
    sta !vT4
    lda !rX,y
    sta !vTX
    lda !rY,y
    sta !vTY
    jsr o_at8
    lda !vT4
    phy
    jsr o_sheet
    ply
+   dey
    bpl .tr
    ldy #$05                    ; the ice, a quarter turn every 0.25 s
.ice:
    lda !iA,y
    beq .nice
    tyx
    txa
    asl a
    tax
    lda !iX+1,x
    sta !vTX
    lda !iY+1,x
    sta !vTY
    phy
    jsr o_at8
    ply
    lda !iA,y
    ldx #$FF
-   inx
    sec
    sbc #15
    bcs -
    txa
    and #$02
    beq +
    lda #$C0
+   sta !vT5+1
    txa
    and #$01
    phy
    jsr o_sheet
    ply
.nice:
    dey
    bpl .ice
    stz !vT5+1
    lda !hA                     ; the lights on her hands
    beq .dolls
    lda !vX+1
    sec
    sbc #24
    sta !vTX
    lda !vY+1
    sec
    sbc #31
    sta !vTY
    lda !hA
    jsr o_light
    lda !vX+1
    clc
    adc #24
    sta !vTX
    lda !hA
    jsr o_light
.dolls:
    lda !vSETL
    cmp #$01
    bne .rts
    ldy #$03
.doll:
    lda !dS,y
    beq +
    phy
    jsr o_doll
    ply
+   dey
    bpl .doll
.rts:
    rts

; A = frames -> Summon_1-5 (6 each) on (!vTX, !vTY)
o_light:
    jsr o_sixth
    cmp #$05
    bcs +
    adc #11
    pha
    jsr o_at8
    pla
    jmp o_sheet
+   rts

o_sixth:                        ; A / 6
    ldx #$FF
-   inx
    sec
    sbc #$06
    bcs -
    txa
    rts
o_third:                        ; (A / 6) mod 3
    jsr o_sixth
-   cmp #$03
    bcc +
    sbc #$03
    bra -
+   rts

o_up16:
    rep #$20
    lda !vOFY
    sec
    sbc.w #16
    sta !vOFY
    sep #$20
    rts

; doll Y: 16 x 32, its point 8 px over its feet
o_doll:
    lda !dX,y
    sta !vTX
    tya
    asl a
    tax
    lda !dY+1,x
    sta !vTY
    lda !dT,y
    ldx !dS,y
    cpx #$01
    beq .light
    cpx #$07
    bne +
.light:
    jmp o_light
+   sta !vT4
    jsr o_at8
    cpx #$02
    bne +
    lda !vT4                    ; a step: 1, 2, 1, 3
    jsr o_sixth
    and #$03
    tax
    lda.l .walk,x
    bra .pic
+   cpx #$03
    bne +
    ldx !vT4                    ; the hop: 4, 5, 6, 7, 8, 7, 6, 5, 4, 10, 11, 12
    cpx #12
    bcc ++
    ldx #11
++  lda.l .hop,x
    bra .pic
+   cpx #$05
    beq .burnt
    cpx #$06
    beq .puff
    lda #11                     ; 12
.pic:                           ; picture A (its number - 1)
    tax
    lda.l .low,x
    phx
    jsr o_set
    jsr o_up16
    plx
    phx
    lda.l .up,x
    jsr o_set
    plx
    cpx #$09                    ; 10 / 11: the sparks beside it
    bcc .rts
    cpx #$0B
    bcs .rts
    txa
    clc
    adc #15-9
    sta !vT4
    rep #$20
    lda !vOFY
    clc
    adc.w #16
    sta !vOFY
    lda !vOFX
    sec
    sbc.w #8
    sta !vOFX
    sep #$20
    lda !vT4
    jsr o_set
    jsr o_right
    lda #$40
    sta !vT5+1
    lda !vT4
    jsr o_set
    stz !vT5+1
.rts:
    rts
.burnt:
    lda #$08
    bra .pic
.puff:                          ; 6 pictures, 5 frames each
    lda !vT4
    ldx #$FF
-   inx
    sec
    sbc #$05
    bcs -
    cpx #$06
    bcs .rts
    txa
    clc
    adc #17
    jmp o_set
.walk:
    db 0, 1, 0, 2
.hop:
    db 3, 4, 5, 6, 7, 6, 5, 4, 3, 9, 10, 11
.up:                            ; cells by picture 1-12 (tools/venus_assets.py `sets`)
    db 0, 0, 0, 0, 5, 7, 9, 7, 11, 13, 13, 13
.low:
    db 1, 2, 3, 4, 6, 8, 10, 8, 12, 14, 14, 14

; the change: 16 lights turning 3 units round her
o_ring:
    jsr o_noflip
    lda !vIT
    cmp #132
    bcs .rts
    lsr a
    lsr a
    lsr a
    cmp #$10
    bcc +
    lda #$0F
+   sta !vJ
.one:
    lda !vJ
    asl a
    asl a
    asl a
    asl a
    clc
    adc !vFRM
    sta !vI
    lda #48
    jsr o_polar
    lda #11
    jsr o_sheet
    dec !vJ
    bpl .one
.rts:
    rts

; radius A, angle !vI round her ground point -> !vOFX, !vOFY of a 16 x 16
o_polar:
    sta !vT4
    sta.l !CT2
    lda !vI
    clc
    adc #$40
    jsr mulsin
    sta !vOFX
    lda !vX+1
    and.w #$00FF
    clc
    adc !vOFX
    sec
    sbc.w #$0008
    sta !vOFX
    sep #$20
    lda !vT4
    sta.l !CT2
    lda !vI
    jsr mulsin
    sta !vOFY
    lda !vY+1
    and.w #$00FF
    clc
    adc !vOFY
    sec
    sbc.w #$0008
    sta !vOFY
    sep #$20
    rts

o_queen:
    lda !vSETL
    cmp #$03
    beq +
    rts
+   lda !cS                     ; the crown, 32 x 32, 12 a second
    beq .snow
    rep #$20
    lda !cX
    jsr .px
    sta !vOFX
    lda !cY
    jsr .px
    sta !vOFY
    sep #$20
    lda !vFRM
    ldx #$FF
-   inx
    sec
    sbc #$05
    bcs -
    txa
-   cmp #$03
    bcc +
    sbc #$03
    bra -
+   asl a
    asl a
    clc
    adc #$08
    sta !vT4
    jsr o_four
.snow:
    ldy.b #!SNN-2
.one:
    lda !snS,y
    beq .next
    sty !vI
    cmp #$05
    beq .ends
    rep #$20
    lda !snX+1,y
    and.w #$00FF
    sec
    sbc.w #16
    sta !vOFX
    lda !snY+1,y
    and.w #$00FF
    sec
    sbc.w #40+16
    sta !vOFY
    sep #$20
    lda !vFRM                   ; 8 a second
    lsr a
    and #$04
    sta !vT4
    jsr o_four
    bra .back
.ends:
    lda !snX+1,y
    sta !vTX
    lda !snY+1,y
    sec
    sbc #40
    sta !vTY
    lda !snA,y
    jsr o_at8
    ldy !vI
    lda !snA,y                  ; 4 pictures in 30 frames
    lsr a
    lsr a
    lsr a
    clc
    adc #20
    jsr o_set
.back:
    ldy !vI
.next:
    dey
    dey
    bpl .one
    lda !cXR+1                  ; the wave: 16 sparkles
    beq .dots
    lda #$0F
    sta !vJ
-   lda !vJ
    asl a
    asl a
    asl a
    asl a
    sta !vI
    lda !cXR+1
    jsr o_polar
    lda #20
    jsr o_set
    dec !vJ
    bpl -
.dots:
    lda !dN                     ; the crown's path
    beq .rts
    dec a
    lsr a                       ; (every other one each frame: 20 to 32 sprites are too many for four seats on Louies)
    asl a
    sta !vT1
    lda !vFRM
    and #$01
    ora !vT1
    tay
    cpy !dN
    bcc .dot
    dey
    dey
    bmi .rts
.dot:
    sty !vI
    lda !kD,y
    sta !vTX
    rep #$20
    lda !vTX
    and.w #$00FF
    sec
    sbc.w #8
    sta !vOFX
    lda !kE,y
    and.w #$00FF
    sec
    sbc.w #40+8
    sta !vOFY
    sep #$20
    lda #11
    jsr o_sheet
    ldy !vI
    dey
    dey
    bpl .dot
.rts:
    rts
.px:                            ; (1/16 px, M 16-bit) -> px - 16
    clc
    adc.w #$1000
    lsr a
    lsr a
    lsr a
    lsr a
    sec
    sbc.w #$0100+16
    rts

; the death: Unity's ten pictures, 3 frames each
o_booms:
    jsr o_noflip
    lda !vSETL
    cmp #$04
    beq .far4508
    jmp .rts
.far4508:
    ldy #$03
.one:
    lda !bA,y
    bne .far4512
    jmp .next
.far4512:
    phy
    dec a
    ldx #$FF
-   inx
    sec
    sbc #$03
    bcs -
    lda !bX,y
    sta !vTX
    lda !bY,y
    sta !vTY
    jsr o_at8
    cpx #$02
    bcc .small
    cpx #$06
    bcc .quarters
    cpx #$08
    bcc .small
    txa                         ; 8, 9: two halves
    asl a
    sec
    sbc #$08
    sta !vT4
    jsr .left8
    lda !vT4
    jsr o_set
    jsr o_right
    lda !vT4
    inc a
    jsr o_set
    bra .back
.small:
    txa
    jsr o_set
    bra .back
.quarters:
    stx !vT4
    jsr .left8
    rep #$20
    lda !vOFY
    sec
    sbc.w #8
    sta !vOFY
    sep #$20
    lda !vT4
    jsr o_set
    jsr o_right
    lda #$40
    sta !vT5+1
    lda !vT4
    jsr o_set
    jsr o_downleft
    lda #$80
    sta !vT5+1
    lda !vT4
    jsr o_set
    jsr o_right
    lda #$C0
    sta !vT5+1
    lda !vT4
    jsr o_set
    stz !vT5+1
.back:
    ply
.next:
    dey
    bmi .far4579
    jmp .one
.far4579:
.rts:
    rts
.left8:
    rep #$20
    lda !vOFX
    sec
    sbc.w #8
    sta !vOFX
    sep #$20
    rts

print "SYM ven_pads ", hex(ven_pads)
