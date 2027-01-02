; The credits after 3-8 (tools/sb6/features/credits.py has the overview): mode 7's handler 2 (setup, forced blank) and task
; (the roll), through the achievements' op FF 1A FE n (asm/achievements.asm ach_op: n >= $30 comes here); cr_nmi (JSL from
; pick_nmi, asm/picker.asm) sends the row that comes in at the bottom.
;
; cr_op  $30: the picture on BG1 (chr 0, map !BGMAP), BG3 (chr $5000, map $4000 32 x 32, cleared), its letters, colors, the roll's start
;        $31: the roll (task 8, sleeps a frame at a time): every !ROLL frames 1 px up; each row of 8 px written as it comes in;
;             at !STOP it holds !HOLD frames or until a press, then returns (the script fades out to the title)
;
; WRAM !WRAM (the clown's block, free outside the stages): +$00 $5AA5 = on, +$02 V scroll (word, signed: virtual line at the
; top of the screen), +$04 frames to the next px, +$06 next virtual row to write (word), +$08 1 = the row buffer waits for the
; NMI, +$0A its VRAM word address, +$0C frames held (word), +$0E the NMI count at the last tick, +$20 the row (64 bytes).

asar 1.90
hirom

!sig  = !WRAM+$00
!scy  = !WRAM+$02
!sub  = !WRAM+$04
!nxt  = !WRAM+$06
!pend = !WRAM+$08
!dst  = !WRAM+$0A
!held = !WRAM+$0C
!last = !WRAM+$0E
!nach = !WRAM+$10             ; achievements obtained x 2 (word)
!diff = !WRAM+$12             ; difficulty x 2 (word)
!tab  = !WRAM+$14             ; the language's rows in $7F (word)
!buf  = !WRAM+$20
!MAP  = $4000
!CHR  = $5000

org !CODE

; A = the op's number (ach_op has taken it), M/X 8-bit
cr_op:
    cmp #$30
    bne +
    jmp cr_setup
+   cmp #$31
    bne +
    jmp cr_roll
+   rtl

cr_setup:
    php
    sep #$30
    lda #$80
    sta.l $7E0300                   ; forced blank (the fade-in sets it)
    sta.l $002100
    lda #$09                        ; mode 1, BG3 over everything
    sta.l $7E0302
    sta.l $002105
    ldx #$0C                        ; windows, TM / TS, color math off: $0306-$0312
    lda #$00
-   sta.l $7E0306,x
    dex
    bpl -
    lda #$05                        ; BG1 the picture, BG3 the text
    sta.l $7E030F
    lda #$00
    sta.l $7E0313
    sta.l $7E0314
    sta.l $7E0315
    sta.l $7E0316
    sta.l $7E0317
    sta.l $00210B                   ; BG1 chr 0
    lda #(!BGMAP>>8)
    sta.l $7E0368
    sta.l $002107
    lda #(!MAP>>8)                  ; BG3 map $4000 32 x 32 (SB5's NMI writes $036A every frame), chr $5000
    sta.l $7E036A
    sta.l $002109
    lda #(!CHR>>12)
    sta.l $00210C
    lda #$80
    sta.l $002115
    phb
    rep #$30                        ; its data into $7F:1000
    lda.w #!CP0_BANK
    ldx.w #!CP0_SRC
    ldy.w #!CP0_DST
    jsl !UNPACK
    rep #$30
    lda.w #!CP1_BANK
    ldx.w #!CP1_SRC
    ldy.w #!CP1_DST
    jsl !UNPACK
    rep #$30
    lda.w #!CP2_BANK
    ldx.w #!CP2_SRC
    ldy.w #!CP2_DST
    jsl !UNPACK
    rep #$30
    plb
    lda.w #$0000                    ; the picture's tiles, its map, the letters
    ldx.w #!PTILES&$FFFF
    ldy.w #!NPTILES
    jsr .dma
    lda.w #!BGMAP
    ldx.w #!PMAP&$FFFF
    ldy.w #$0800
    jsr .dma
    lda.w #!CHR
    ldx.w #!TILES&$FFFF
    ldy.w #!NTILES
    jsr .dma
    lda.w #!MAP                     ; the text's map blank (a fixed zero word)
    sta.l $002116
    lda.w #zero
    sta.l $004362
    lda.w #$0800
    sta.l $004365
    sep #$20
    lda.b #zero>>16
    sta.l $004364
    lda #$09
    sta.l $004360
    lda #$40                        ; (channel 6: the NMI uses 0)
    sta.l $00420B
    lda #$00                        ; colors: into SB5's CGRAM copy and CGRAM
    sta.l $002121
    rep #$10
    ldx.w #$0000
-   lda.l !PALS,x
    sta.l $7E2910,x
    sta.l $002122
    inx
    cpx.w #256
    bne -
    rep #$20                        ; what its final message shows: how many achievements, in which language
    lda.w #$0000
    sta.l !nach
    lda.l $7FFE68                   ; (the entries from 16 on: asm/achievements.asm !D2)
    and.w #(1<<(!TOTAL-16))-1
    jsr .bits
    lda.l $7FFD82
    jsr .bits
    bra +++
.bits:
-   lsr a
    bcc +
    pha
    lda.l !nach
    inc a
    inc a
    sta.l !nach
    pla
+   bne -
    rts
+++
    lda.l $7FFCA2
    and.w #$0003
    asl a
    sta.l !diff
    sep #$30
    jsl !MD_LANG
    asl a
    tax
    rep #$20
    lda.l !LANGS,x
    sta.l !tab
    lda.w #$FFFF                    ; (screen line 1 = the picture's line 0)
    sta.l $7E031F
    lda.w #$0000
    sta.l $7E0319
    sep #$20
    lda #$01
    sta.l $7E0351
    rep #$20
    lda.w #-224                     ; virtual line 0 at the bottom of the screen
    sta.l !scy
    sta.l $7E0323
    lda.w #$0000
    sta.l $7E031D
    sta.l !nxt
    sta.l !held
    sta.l !pend
    lda.w #$5AA5
    sta.l !sig
    sep #$20
    lda #!ROLL
    sta.l !sub
    lda.l $7E0068
    sta.l !last
    plp
    rtl
.dma:                               ; A = VRAM word address, X = $7F address, Y = bytes
    sta.l $002116
    txa
    sta.l $004362
    tya
    sta.l $004365
    sep #$20
    lda #$7F
    sta.l $004364
    lda #$01
    sta.l $004360
    lda #$18
    sta.l $004361
    lda #$40
    sta.l $00420B
    rep #$20
    rts
zero:
    dw $0000

; task 8: the roll; returns once it is over
cr_roll:
    lda.l $7E0068                   ; frames since the last tick (the main loop may run at 30 Hz)
    sec
    sbc.l !last
    beq .wait
    cmp #$05
    bcc +
    lda #$04
+   tay
    lda.l $7E0068
    sta.l !last
-   phy
    jsr step
    ply
    bcs .over
    dey
    bne -
.wait:
    jsr row                         ; the next row, when the NMI took the last one
    jmp again
.over:
    lda #$00                        ; (the fade-out keeps the last picture)
    sta.l !pend
    rtl

; one frame: C = the roll is over
step:
    rep #$20
    lda.l !scy
    cmp.w #!STOP
    sep #$20
    bmi .roll
    rep #$20                        ; held: until !HOLD frames or a press
    lda.l !held
    inc a
    sta.l !held
    cmp.w #!HOLD
    sep #$20
    bcs .done
    lda.l !held+1
    bne +
    lda.l !held
    cmp #30                         ; (not the presses of the roll's last half second)
    bcc .go
+   lda #$00
    ldx #$03                        ; (the seats' new presses, $36-$39)
-   ora.l $000036,x
    dex
    bpl -
    cmp #$00                        ; DEX changed Z, test the accumulated pad bits
    bne .done
.go:
    clc
    rts
.done:
    sec
    rts
.roll:
    lda.l !sub
    dec a
    sta.l !sub
    bne .go
    lda #!ROLL
    sta.l !sub
    rep #$20
    lda.l !scy
    inc a
    sta.l !scy
    sta.l $7E0323
    sep #$20
    clc
    rts

; the row that comes in next (virtual row !nxt, when 8 !nxt <= scroll + 232) into the buffer for the NMI
row:
    lda.l !pend
    bne .rts
    rep #$30
    lda.l !nxt
    asl a
    asl a
    asl a
    sec
    sbc.w #232
    sec
    sbc.l !scy
    bmi .make
    beq .make
    sep #$30
.rts:
    rts
.make:
    ldx.w #62                       ; blank
    lda.w #$0000
-   sta.l !buf,x
    dex
    dex
    bpl -
    lda.l !nxt
    cmp.w #!NROWS
    bcs .put
    asl a
    asl a
    clc
    adc.l !tab
    tax
    lda.l $7F0002,x
    pha
    lda.l $7F0000,x                 ; 0: its 64 bytes; 1, 2: a table of them by achievements / by difficulty
    beq .plain
    dec a
    beq .ach
    lda.l !diff
    bra +
.ach:
    lda.l !nach
+   clc
    adc $01,s
    tax
    lda.l $7F0000,x
    sta $01,s
.plain:
    plx
    ldy.w #$0000
-   lda.l $7F0000,x
    phx
    tyx
    sta.l !buf,x
    plx
    inx
    inx
    iny
    iny
    cpy.w #64
    bne -
.put:
    lda.l !nxt                      ; its map row: virtual row mod 32
    and.w #$001F
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #!MAP
    sta.l !dst
    lda.l !nxt
    inc a
    sta.l !nxt
    sep #$30
    lda #$01
    sta.l !pend
    rts

; sleep a frame, the op run again (asm/achievements.asm again)
again:
    ldx $73
    rep #$20
    lda $0A
    sec
    sbc #$0004
    sep #$20
    sta.l $7E0C87,x
    xba
    sta.l $7E0CAF,x
    lda $0C
    sta.l $7E0CD7,x
    lda #$11
    sta.l $7E0BBF,x
    lda #$02
    sta.l $7E0BE7,x
    lda #$C2
    sta.l $7E0C0F,x
    rep #$20
    lda $75
    sec
    sbc #$0003
    tcs
    sep #$30
    rtl

; NMI (JSL from pick_nmi): the row waiting, in mode !MODE only
cr_nmi:
    php
    sep #$20
    lda.l !pend
    beq .out
    lda.l $7E1031
    cmp #!MODE
    bne .out
    rep #$20
    lda.l !sig
    cmp.w #$5AA5
    bne .out
    lda.l !dst
    sta.l $002116
    lda.w #!buf
    sta.l $004302
    lda.w #64
    sta.l $004305
    sep #$20
    lda #$80
    sta.l $002115
    lda.b #!buf>>16
    sta.l $004304
    lda #$01
    sta.l $004300
    lda #$18
    sta.l $004301
    lda #$01
    sta.l $00420B
    lda #$00
    sta.l !pend
.out:
    plp
    rtl

print "SYM cr_op ", hex(cr_op)
print "SYM cr_nmi ", hex(cr_nmi)
end:
print "SYM end ", hex(end)
