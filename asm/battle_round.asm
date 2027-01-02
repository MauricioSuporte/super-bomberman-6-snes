; The start of a Battle round (SB6 Unity's BattleRoundEntrance; tools/sb6/features/battle_round.py):
; * br_pads (JSL from asm/world1.asm round_call: main loop, after the pad reader; M/X 8-bit): once the arena's picture is up
;   everything stops ($1D1D, SB5's pause: no task of the stage runs, the clock neither; the pads are empty), the screen 20 %
;   darker. Unity's fanfare (voice ring clip 0, asm/game_sfx.asm) with 3, 2, 1 in the middle, then "start" (clip 5); at the
;   fanfare's end the round and its music go (the type 07 script's request waits: asm/arena.asm .play).
; * pictures: the number, and over each human player a "1P".. cursor that comes from
;   its HUD portrait in !CTRAVEL frames, then goes up and down 2 pixels (sway) until the round starts.
; Their 32 tiles are in a free OBJ page ($1D00 = $FF, marked $7E meanwhile), OBJ palette 0 (the bombs').
; State: $7F:F002-$7F:F00F (docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!ST  = $7FF002          ; 0 the round is on (or none), 1 the countdown
!T   = $7FF003          ; (word) its frame
!PG  = $7FF005          ; its OBJ page (0 = none free: no pictures)
!AT  = $7FF006          ; (word) their tiles' first and attributes, as in the OAM
!X   = $7FF008          ; scratch
!Y   = $7FF009
!SX  = $7FF00A
!SY  = $7FF00B
!PX  = $7FF00C          ; (word)
!ARM = $7FF00E          ; $A5: a round is about to start (set while the screen is off)
!LEFT = $7FF00F         ; OAM entries SB5's sprites left ($57)
!SONGK = $7FEF8F        ; asm/arena.asm
!VS  = $7FFBE8          ; asm/game_sfx.asm: $A5 the song has its voices
!VSWANT = $7FFBF4
!VSWAIT = $7FFBF5
!VSPLAY = $7FFBEF
!HUDFACE = $7FFB4A      ; asm/battle_hud.asm !EXPR

br_pads:
    lda.l $7E1031
    cmp #$74
    beq +
    lda #$00
    sta.l !ST
    sta.l !ARM
    clc
    rtl
+   lda.l $7E1D1A           ; (a battle)
    lsr a
    bcc .out
    jsl !BHTICK             ; its HUD (asm/battle_hud.asm)
    lda.l !ST
    bne .count
    lda.l $000300
    bpl +
    lda #$A5                ; the screen is off: the next time it is fully on the round starts
    sta.l !ARM
    bra .out
+   cmp #$0F
    bne .out
    lda.l !ARM
    cmp #$A5
    bne .out
    jsr begin
.count:
    rep #$20
    lda.l !T
    inc a
    sta.l !T
    cmp.w #!VOICEAT
    bne +
    sep #$20
    lda #$05
    jsr voice
    rep #$20
+   cmp.w #!TOTAL
    sep #$20
    bcs .go
    lda #$01                ; (held)
    sta.l $7E1D1D
    ldx #$04                ; nobody's pad
    lda #$00
-   sta.l $00002C,x
    sta.l $000031,x
    sta.l $000036,x
    sta.l $00003B,x
    dex
    bpl -
    jsr pictures
.out:
    clc
    rtl
.go:
    lda #$00
    sta.l !ST
    sta.l $7E1D1D
    lda #$0F
    sta.l $000300
    lda.l !PG
    beq +
    tax
    lda #$FF
    sta.l $7E1D00,x
+   lda.l !SONGK            ; the round's music (asm/arena.asm S_SONG's ids)
    sec
    sbc #$D3
    bcs +
    lda #$00
+   tax
    lda #$00
    xba
    lda.l songs,x
    jsl $C00CED
    clc
    rtl
songs: db $06,$14,$15

; the first frame: an OBJ page no one has, the tiles into it
begin:
    lda #$00
    sta.l !ARM
    sta.l !T
    sta.l !T+1
    sta.l !PG
    inc a
    sta.l !ST
    lda #$FF                ; the portraits again: the seats' colors are in
    ldx #$04
-   sta.l !HUDFACE,x
    dex
    bpl -
    lda.l $000057
    sta.l !LEFT
    lda #$0C                ; 20 % darker
    sta.l $000300
    ldx #$0F
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    bne -
    bra .voice
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !PG
    rep #$30
    and.w #$000F            ; tile $20 * page (bit 8: the second half), OBJ palette 0, priority 3
    asl #5
    ora.w #$3000
    sta.l !AT
    lda.l !PG
    and.w #$00FF
    xba
    asl a
    ora.w #$6000            ; ($6000 + $200 * page)
    sta.l !PX
    ldy.w #!TILES&$FFFF
    phb
-   lda.l $7E0357           ; 4 entries of 256 bytes (the write place moves once each is whole: the NMI may come meanwhile)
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
    db $54, $7E, !TILES>>16 ; MVN $7E <- the tiles' bank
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
.voice:
    lda #$00
voice:                      ; A = the ring's clip, now
    pha
    lda.l !VS
    cmp #$A5
    bne +
    lda $01,s
    sta.l !VSWANT
    lda #180
    sta.l !VSWAIT
    lda.l !VSPLAY
    cmp #$02
    bne +
    lda #$00
    sta.l !VSPLAY
+   pla
    rts

; the sprites, after the ones SB5's builder made before everything stopped (it does not run meanwhile, the OAM goes on being sent)
pictures:
    lda.l !PG
    beq .out
    phb
    phd
    lda #$7E
    pha
    plb
    pea $0000
    pld
    lda.l !LEFT
    sta $57
    jsr draw
    pld
    plb
    lda #$01                ; (the NMI sends it: SB5 sets this after its builder)
    sta.l $0003D3
.out:
    rts

draw:
    lda.l !AT               ; (DP $C3: asm/arena2.asm ar_oam's scratch)
    sta $C3
    lda.l !AT+1
    sta $C4
    rep #$20                ; the number: 3, 2, 1, each a third of the time
    lda.l !T
    ldx #$00
-   cmp.w #!BEAT
    bcc +
    sbc.w #!BEAT
    inx
    bra -
+   sep #$20
    cpx #$03
    bcc +
    ldx #$02
+   txa
    asl a
    asl a
    sta $B5                 ; its tiles: 4 x 2 (16 x 32)
    lda #120
    sta $B7
    lda #100
    sta $B6
    lda $B5
    jsr big
    lda #116
    sta $B6
    lda $B5
    inc a
    inc a
    jsr big
    ldx #$04
.seat:
    lda.w $15A2,x           ; a human player in the round (bit 0; bit 7: out)
    bmi .next
    lsr a
    bcc .next
    phx
    jsr cursor
    plx
.next:
    dex
    bpl .seat
    rts

; the seat X's cursor: from its portrait to 20 pixels over the player's middle
cursor:
    stx $B8
    lda.w $182A,x           ; (the field's x, y + its place on the screen)
    clc
    adc #!OFX
    sta.l !X
    lda.w $1872,x
    clc
    adc #!OFY
    sta.l !Y
    lda.l !T+1
    bne .there
    lda.l !T
    cmp #!CTRAVEL
    bcs .there
    lda.w $35C5,x           ; its portrait (asm/battle_hud.asm)
    tay
    lda.w $055F,y           ; the way still to go: (portrait - there) * (256 - 256 T / !CTRAVEL) / 256
    sta.l !SX
    lda.b #!PORTY
    sta.l !SY
    lda.l !T
    tax
    lda.l way,x
    sta.l $004202
    pha
    lda.l !SX
    sec
    sbc.l !X
    jsr part
    clc
    adc.l !X
    sta.l !X
    pla
    sta.l $004202
    lda.l !SY
    sec
    sbc.l !Y
    jsr part
    clc
    adc.l !Y
    sta.l !Y
    bra .put
.there:
    lda.l !T                ; up and down (a turn: 63 frames)
-   cmp #63
    bcc +
    sbc #63
    bra -
+   tax
    lda.l sway,x
    sta $B9
    lda.l !Y
    sec
    sbc $B9
    sta.l !Y
.put:
    lda.l !X                ; "P", its number, the arrow
    sta $B7
    lda.l !Y
    sta $B6
    lda #$0C
    jsr small
    lda.l !X
    clc
    adc #$06
    sta $B7
    ldx $B8
    lda.l numt,x
    jsr small
    lda.l !X
    clc
    adc #$04
    sta $B7
    lda.l !Y
    clc
    adc #$08
    sta $B6
    lda #$1E
    jmp small

; A = a signed difference (C clear: below 0), $4202 set: -> A = its part
part:
    bcs .pos
    eor #$FF
    inc a
    sta.l $004203
    nop #4
    lda.l $004217
    eor #$FF
    inc a
    rts
.pos:
    sta.l $004203
    nop #4
    lda.l $004217
    rts

big:                        ; a 16 x 16 piece, tile A of the page, at $B7, $B6
    ldy #$02
    bra +
small:                      ; 8 x 8
    ldy #$00
+   sty $BA
    ldy $57                 ; (SB5's OAM entries left)
    beq .full
    pha
    lda #$80
    sec
    sbc $57
    dec $57
    pha
    asl a
    rep #$10
    pha
    lda #$00
    rol a
    xba
    pla
    asl a
    xba
    rol a
    xba
    tay
    lda $B7
    sta.w $08BF,y
    lda $B6
    sta.w $08C0,y
    lda $02,s
    rep #$20
    and.w #$00FF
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
    lda.l mask,x
    and.w $0ABF,y
    pha
    lda $BA
    beq +
    lda.l size,x
+   ora $01,s
    sta.w $0ABF,y
    pla
    pla
.full:
    rts
mask: db $FC,$F3,$CF,$3F
size: db $02,$08,$20,$80
way:  db !WAY
numt: db 13,14,15,28,29         ; the numbers' tiles ($0C the "P", $1E the arrow)
sway: db !SWAY

end:
print "SYM end ", hex(end)
print "SYM br_pads ", hex(br_pads)
