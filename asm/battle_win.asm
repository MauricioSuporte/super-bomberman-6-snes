; The end of a Battle round (tools/sb6/features/battle_win.py has the overview): mode 5's handler 2 (op $16: forced blank, tiles, table),
; handler 6 ($17: the seats' bombers, off the screen) and task 8 ($18, a frame at a time). $1037 after it: 1 the match is over, 0 the next round.
; bw_draw (JSL from the arena's end): a draw leads here too.
; State $7F:E000 (the clown's block: no stage runs), its sprites $7F:E100; the graphics are opened in $7F:1000-$DFFF.
asar 1.90
hirom

!W     = $7FE000
!PH    = !W+$00         ; 0 the board, 1 the victory, 2 the draw
!T     = !W+$02         ; (word) its frame
!S     = !W+$04         ; (word, signed) the scroll
!LAST  = !W+$06         ; the NMI count
!WIN   = !W+$07         ; 1 = the match is won
!N     = !W+$08         ; rows
!ROW   = !W+$0A         ; the seats, top to bottom (5)
!OUT   = !W+$0F         ; 1 = leaving
!KEY   = !W+$10
!TOP   = !W+$12         ; (word) the first row's line
!LEFT  = !W+$14         ; (word) the table's left edge
!COLS  = !W+$16         ; trophies a row
!FR    = !W+$17         ; the new trophy's picture, $FF not yet
!I     = !W+$18         ; scratch (words)
!J     = !W+$1A
!K     = !W+$1C
!L     = !W+$1E
!DX    = !W+$20
!DY    = !W+$22
!SRC   = !W+$24         ; (long)
!VS    = !W+$28         ; (word) the letters' next 256 bytes; on the board +1 = the jingle has been asked for
!QX    = !W+$2A         ; (word) the VRAM queue's
!PO    = !W+$2C         ; the bombers' pose: 0 none, 1 walking, 2 there
!STEP  = !W+$2D         ; frames since the last pass
!CNT   = !W+$30         ; 16: frames to a column's next picture
!SEQ   = !W+$40         ; 16: its place in the wave (words)
!TG    = !W+$60         ; (words) where each seat goes
!SD    = !W+$6A         ; 0 from the left, 1 from the right
!TC    = !W+$78         ; the title's colors
!NS    = !W+$7A         ; (word) sprites in the list * 6
!LIST  = $7FE100        ; x, y, tile and attributes (words)
!CFGS  = !CFG+!C_SEAT
!WINNER = $7E35C2
!WINS  = $7E35BD
!TEAMS = !CFG+!C_MATCH
!SND   = $C00CED
!VO    = !W+$35         ; the winner's voice (the draw's music) has been asked for
!SONGK = $7FEF8F        ; the song mode 5 loads (sb1_music.STAGES keys)
!K_BOARD = $D6
!K_WIN = $D7
!K_DRAW = $D8

org !ORG
bw_op:
    cmp #$16
    bne +
    jmp setup
+   cmp #$17
    bne +
    jmp seats
+   jmp run

; A Battle round over with $1D1E & $22: to mode 5 as a draw. Carry: not the Normal Game's (SB5's test there)
bw_draw:
    lda.l $7E1031
    cmp #$74
    bne .not
    lda #$FF
    sta.l !WINNER
    lda #$05
    sta.l $7E1031
    lda #$04
    sta.l $7E1D1E
    sec
    rtl
.not:
    lda.l $7E102F
    cmp #$0D
    bcc +
    cmp #$74
    rtl
+   sec
    rtl

; ---- set-up ----------------------------------------------------------------
macro open(name)
    rep #$30
    lda.w #!<name>_BANK
    ldx.w #!<name>_SRC
    ldy.w #!<name>_DST
    jsl !UNPACK
    rep #$30
endmacro
macro send(src, len, to)                ; $7F:src to VRAM, M/X 16-bit
    lda.w #<to>
    sta.l $002116
    lda.w #<src>
    sta.l $004362
    lda.w #<len>
    jsr dma
endmacro

setup:
    php
    phb
    phx
    phy
    sep #$30
    lda #$80
    sta.l $7E0300
    sta.l $002100
    lda #$09
    sta.l $7E0302
    sta.l $002105
    lda #$03
    sta.l $7E0301
    sta.l $002101
    lda #$42                    ; BG1 map $4000, BG2 $4800, 32 x 64; tiles $0000
    sta.l $7E0368
    sta.l $002107
    lda #$4A
    sta.l $7E0369
    sta.l $002108
    lda #$00
    sta.l $00210B
    ldx #$0C
-   sta.l $7E0306,x
    dex
    bpl -
    ldx #$04
-   sta.l $7E0313,x
    dex
    bpl -
    lda #$00
    ldx #$7E
-   sta.l !W,x
    dex
    bpl -
    lda #$FF
    sta.l !FR
    lda.l $7E0068
    sta.l !LAST
    rep #$30
    lda.w #$0000
    sta.l $7E0319
    sta.l $7E031B
    lda.w #$FF1F                ; (-224 - 1)
    sta.l $7E031F
    sta.l $7E0321
    lda.w #$0000                ; the maps, the first tile: empty
    sta.l $002116
    sep #$20
    lda #$80
    sta.l $002115
    lda #$09
    sta.l $004360
    lda #$18
    sta.l $004361
    lda.b #zero>>16
    sta.l $004364
    rep #$20
    lda.w #$4000
    sta.l $002116
    lda.w #zero
    sta.l $004362
    lda.w #$2000
    sta.l $004365
    sep #$20
    lda #$40
    sta.l $00420B
    lda.l !WINNER
    cmp #$FF
    bne .board
    lda #$02
    sta.l !PH
    jsr set_draw
    sep #$30
    lda #!K_DRAW
    jsr load_song
    bra .done
.board:
    jsr set_board
    sep #$30
    lda #!K_BOARD
    jsr load_song
.done:
    sep #$30
    lda #$01
    sta.l $7E0351
    ply
    plx
    plb
    plp
    rtl
zero: dw $0000

dma:                            ; A bytes, channel 6; M/X 16-bit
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

; Y colors * 2 from the table at X (this bank) to CGRAM's copy and CGRAM from the color A. M/X 16-bit
colors:
    sta.l !I
    sep #$20
    sta.l $002121
    rep #$20
    asl a
    sta.l !J
    tya
    sta.l !K
    phb
    phk
    plb
-   lda $0000,x
    phx
    pha
    lda.l !J
    tax
    pla
    sta.l $7E2910,x
    sep #$20
    sta.l $002122
    xba
    sta.l $002122
    rep #$20
    lda.l !J
    inc #2
    sta.l !J
    plx
    inx
    inx
    lda.l !K
    dec #2
    sta.l !K
    bne -
    plb
    rts

set_draw:
    rep #$30
    %open(DBG)
    %open(DSPR)
    %send(!DBG_DST, !DBG_TILES, $0000)
    %send(!DBG_DST+!DBG_TILES, !DBG_LEN-!DBG_TILES, $4000)
    %send(!DSPR_DST, !DSPR_LEN, $7000)
    lda.w #$0000
    ldx.w #dpal
    ldy.w #32
    jsr colors
    lda.w #$00F0
    ldx.w #wpal
    ldy.w #32
    jsr colors
    lda.w #$FFFF
    sta.l $7E031F
    sep #$30
    lda #$11
    sta.l $7E030F
    rts

set_board:
    rep #$30
    %open(BG0)
    %open(BG1)
    %open(SMAP)
    %open(BOARD)
    %open(VICT)
    %send(!BG0_DST, !BG_LEN, $0000)
    %send(!SMAP_DST, !SMAP_LEN, $4380)         ; (row 28)
    %send(!BOARD_DST, !BOARD_LEN, $7000)
    lda.w #$0000
    ldx.w #pals
    ldy.w #256
    jsr colors
    lda.w #$0080
    ldx.w #tpals
    ldy.w #32
    jsr colors
    lda.w #$00E0
    ldx.w #tropal
    ldy.w #32
    jsr colors
    lda.w #$00F0
    ldx.w #vpal
    ldy.w #32
    jsr colors
    ldx.w #$001E                ; the wave: a column after the other
    lda.w #$0000
-   sta.l !SEQ,x
    dex
    dex
    bpl -
    sep #$30
    ldx #$0F
-   lda.l coldelay,x
    sta.l !CNT,x
    dex
    bpl -
    lda #$12
    sta.l $7E030F
    ; the winner's count; is the match over?
    lda.l !WINNER
    tax
    lda.l !WINS,x
    inc a
    sta.l !WINS,x
    dec a
    cmp.l $7E6259
    bcc +
    lda #$01
    sta.l !WIN
    lda #$01                    ; (SB5's flag of a match played)
    sta.l $7E35B2
+   lda.l $7E6259
    inc a
    cmp #$06
    bcc +
    lda #$05
+   sta.l !COLS
    ; the rows: the seats taking part, the teams one after the other
    lda #$00
    sta.l !N
    lda.l !TEAMS
    beq .plain
    lda #$00
    jsr rows
    lda #$01
    jsr rows
    bra .rows
.plain:
    lda #$FF
    jsr rows
.rows:
    lda.l !N
    asl a
    tax
    rep #$20
    lda.l topat,x
    sta.l !TOP
    sep #$20
    lda.l !COLS                 ; (6 - its trophies) * 16
    eor #$FF
    clc
    adc #$07
    asl #4
    sta.l !LEFT
    lda #$00
    sta.l !LEFT+1
    jsr table
    jsr heads
    jmp list

; the seats of team A ($FF: everyone) in !ROW
rows:
    sta.l !I
    ldy #$00
-   tyx
    lda.l !CFGS,x
    cmp #$02
    bcs .no
    lda.l !I
    bmi +
    lda.l !CFG+!C_TEAM,x
    cmp.l !I
    bne .no
+   lda.l !N
    tax
    tya
    sta.l !ROW,x
    lda.l !N
    inc a
    sta.l !N
.no:
    iny
    cpy #$05
    bne -
    rts

; the table in VRAM: BG2 map, the first row on tile row 8 * ceil(top / 8)
table:
    rep #$30
    phb
    phk
    plb
    lda.l !N
    and.w #$00FF
    asl a
    tax
    lda.w rowat,x               ; tile row
    asl #5
    clc
    adc.w #$4800
    sta.l !J                    ; where the table's first tile row is
    lda.l !LEFT
    lsr #3
    dec a
    clc
    adc.l !J
    sta.l !J                    ; (its left line's column)
    sec
    sbc.w #$0020
    sta.l $002116
    lda.w topw                  ; the line over it
    sta.l $002118
    jsr width
-   lda.w topw+2
    sta.l $002118
    dex
    bne -
    lda.l !N                    ; the rows of 8 pixels: 3.5 a row
    and.w #$00FF
    sta.l !K
    asl #3
    sec
    sbc.l !K
    lsr a
    sta.l !K
    lda.w #$0000
    sta.l !I
.line:
    lda.l !J
    sta.l $002116
    clc
    adc.w #$0020
    sta.l !J
    lda.l !I
.mod:
    cmp.w #7
    bcc +
    sbc.w #7
    bra .mod
+   asl a
    tax
    lda.w leftw,x
    sta.l $002118
    txa
    asl #2
    sta.l !L                    ; (4 words a line)
    jsr cols
--  lda.l !L
    tax
    ldy.w #$0004
-   lda.w cell4,x
    sta.l $002118
    inx
    inx
    dey
    bne -
    lda.l !DX
    dec a
    sta.l !DX
    bne --
    lda.l !I
    inc a
    sta.l !I
    cmp.l !K
    bne .line
    lda.l !N                    ; an odd number of rows ends in the middle of a tile
    and.w #$0001
    beq .labels
    lda.l !J
    sta.l $002116
    lda.w endw
    sta.l $002118
    jsr cols
--  ldx.w #$0000
-   lda.w endw+2,x
    sta.l $002118
    inx
    inx
    cpx.w #$0008
    bne -
    lda.l !DX
    dec a
    sta.l !DX
    bne --
.labels:                        ; "1P"..
    lda.w #$0000
    sta.l !I
.label:
    lda.l !I                    ; row i: tile row 7 * (i / 2), + 1 or + 4
    lsr a
    sta.l !K
    asl #3
    sec
    sbc.l !K
    sta.l !K
    lda.l !I
    and.w #$0001
    beq +
    lda.w #$0003
+   sec
    adc.l !K
    sta.l !K
    lda.l !N
    and.w #$00FF
    asl a
    tax
    lda.w rowat,x
    clc
    adc.l !K
    asl #5
    adc.w #$4801
    sta.l !K
    lda.l !LEFT
    lsr #3
    clc
    adc.l !K
    sta.l !K
    lda.l !I
    tax
    lda.l !ROW,x
    and.w #$00FF
    asl #2
    sta.l !L                    ; 4 words a letter: two lines for an even row, two for an odd one
    lda.l !I
    and.w #$0001
    asl a
    ora.l !L
    asl a
    sta.l !L
    lda.l !I
    and.w #$0001
    asl #2
    clc
    adc.w #40
    sta.l !DY
    lda.l !K
    sta.l $002116
    lda.l !L
    tax
    lda.w labelw,x
    sta.l $002118
    lda.l !DY
    tax
    lda.w labelw,x
    sta.l $002118
    lda.l !K
    clc
    adc.w #$0020
    sta.l $002116
    lda.l !L
    tax
    lda.w labelw+2,x
    sta.l $002118
    lda.l !DY
    tax
    lda.w labelw+2,x
    sta.l $002118
    lda.l !I
    inc a
    sta.l !I
    sep #$20
    cmp.l !N
    rep #$20
    beq +
    jmp .label
+   plb
    sep #$30
    rts
cols:                           ; !DX = the table's columns
    lda.l !COLS
    and.w #$00FF
    inc #2
    sta.l !DX
    rts
width:                          ; X = its tiles
    jsr cols
    asl #2
    tax
    rts

; the rows' heads, the winners' happy
heads:
    sep #$30
    ldx #$00
.one:
    txa
    sta.l !I
    lda.l !ROW,x
    tax
    lda.l $7E16C2,x
    and #$0F
    tax
    lda.l charat,x
    asl a
    tax
    rep #$20
    lda.l headlo,x
    sta.l !SRC
    sep #$20
    txa
    lsr a
    tax
    lda.l headbk,x
    sta.l !SRC+2
    lda.l !I
    tax
    lda.l !ROW,x
    jsr winner
    bcc +
    rep #$20
    lda.l !SRC
    clc
    adc.w #512
    sta.l !SRC
    sep #$20
+   lda.l !I
    asl a
    tax
    rep #$20
    lda.l headt,x
    and.w #$00FF
    asl #4
    clc
    adc.w #$7000
    sta.l !J
    jsr .half
    lda.l !SRC
    clc
    adc.w #64
    sta.l !SRC
    lda.l !J
    clc
    adc.w #$0100
    sta.l !J
    jsr .half
    sep #$20
    lda.l !I
    inc a
    tax
    cmp.l !N
    beq +
    jmp .one
+   rts
.half:
    lda.l !J
    sta.l $002116
    lda.l !SRC
    sta.l $004362
    lda.w #64
    sta.l $004365
    sep #$20
    lda.l !SRC+2
    sta.l $004364
    lda #$01
    sta.l $004360
    lda #$40
    sta.l $00420B
    rep #$20
    rts

; carry: seat A is a winner (M/X 8-bit)
winner:
    jsr side
    cmp.l !WINNER
    beq +
    clc
+   rts
side:                           ; seat A -> A = what the wins are counted for: itself or its team
    pha
    lda.l !TEAMS
    beq +
    plx
    lda.l !CFG+!C_TEAM,x
    rts
+   pla
    rts

; the board's sprites: title, heads, trophies (M/X 8-bit)
list:
    phb
    phk
    plb
    rep #$30
    ldx.w #$0000
-   lda.w title,x
    sta.l !LIST,x
    inx
    inx
    cpx.w #!NTITLE*6
    bne -
    txa
    sta.l !NS
    lda.w #$0000
    sta.l !I
.row:
    lda.l !I                    ; its line
    asl #3
    sec
    sbc.l !I
    asl #2
    clc
    adc.l !TOP
    sta.l !DY
    lda.l !I
    tax
    lda.l !ROW,x
    and.w #$00FF
    tax
    lda.l $7E17FA,x             ; its head, in its bomber's colors
    and.w #$00FF
    tax
    lda.l $7E06DF,x
    and.w #$0007
    xba
    asl a
    ora.w #$3000
    sta.l !L
    lda.l !I
    asl a
    tax
    lda.w headt,x
    ora.l !L
    sta.l !L
    lda.l !NS
    tax
    lda.l !LEFT
    clc
    adc.w #40
    sta.l !LIST,x
    lda.l !DY
    clc
    adc.w #9
    sta.l !LIST+2,x
    lda.l !L
    sta.l !LIST+4,x
    txa
    clc
    adc.w #6
    sta.l !NS
    lda.l !I                    ; its trophies
    tax
    sep #$30
    lda.l !ROW,x
    pha
    jsr side
    tax
    lda.l !WINS,x
    sta.l !K
    lda #$00
    sta.l !K+1
    plx
    txa
    jsr winner
    lda #$00
    rol a
    sta.l !L                    ; 1: the last one is new
    lda #$00
    sta.l !J
    sta.l !J+1
.trophy:
    lda.l !J
    cmp.l !K
    bcs .next
    cmp.l !COLS
    bcs .next
    inc a
    cmp.l !K
    bne .old
    lda.l !L
    beq .old
    lda.l !FR
    bmi .next
    bra +
.old:
    lda #12
+   rep #$30
    and.w #$00FF
    asl #3
    jsr trophy
    sep #$30
    lda.l !J
    inc a
    sta.l !J
    bra .trophy
.next:
    rep #$30
    lda.l !I
    inc a
    sta.l !I
    sep #$20
    cmp.l !N
    rep #$20
    beq +
    jmp .row
+   plb
    sep #$30
    rts

; picture A (bytes) of a trophy in column !J, line !DY. M/X 16-bit, DB = this bank
trophy:
    tay
    lda.l !J
    asl #5
    clc
    adc.l !LEFT
    adc.w #67
    sta.l !DX
    lda.l !NS
    tax
    lda.w #$0003
    jsr .pair
    lda.w #$0013
    jsr .pair
    txa
    sta.l !NS
    rts
.pair:
    clc
    adc.l !DY
    sta.l !SRC
    lda.l !DX
    jsr .piece
    lda.l !DX
    clc
    adc.w #16
.piece:
    sta.l !LIST,x
    lda.l !SRC
    sta.l !LIST+2,x
    lda.w trophies,y
    sta.l !LIST+4,x
    iny
    iny
    cmp.w #$FFFF
    beq +
    txa
    clc
    adc.w #6
    tax
+   rts

; ---- the seats' bombers, off the screen --------------------------------------
seats:
    lda.l !PH
    cmp #$02
    bne +
    rtl
+   phx
    phy
    ldx #$00
.one:
    lda.l !CFGS,x
    cmp #$02
    bcs .next
    txa
    sta.l !I
    lda #$80
    sta $1D28
    lda #$F0
    sta $1D2A
    txa
    jsl $C42B3A
    lda.l !I
    tax
    lda.l $7E17FA,x
    tax
    lda #$01                    ; (to the right of the screen)
    sta $0560,x
    lda.l !I
    tax
    lda.l $7E625F,x
    jsl $C43BDE
    lda.l !I
    tax
    lda.l $7E6264,x
    jsl $C43BBD
    lda.l !I
    tax
    ldy #$02
    lda #$45
    jsl $C43C24
    lda.l !I
    tax
.next:
    inx
    cpx #$05
    bne .one
    ldx #$08                    ; the board's pictures: pages 8-15
    lda #$7E
-   sta $1D00,x
    inx
    cpx #$10
    bne -
    jsr list                    ; (their palettes are known now)
    ply
    plx
    rtl

; ---- a frame -------------------------------------------------------------------
run:
    sep #$30
    lda.l $7E0068
    sec
    sbc.l !LAST
    beq .sleep
    cmp #$04
    bcc +
    lda #$03
+   sta.l !STEP
    lda.l $7E0068
    sta.l !LAST
    lda.l !STEP
    rep #$20
    and.w #$00FF
    clc
    adc.l !T
    sta.l !T
    sep #$20
    lda #$00                    ; A / START of any seat
    ldx #$04
-   ora $36,x
    stz $36,x
    dex
    bpl -
    and #$81
    sta.l !KEY
    phb
    phk
    plb
    lda.l !PH
    bne +
    jsr board
    bra ++
+   cmp #$01
    bne +
    jsr victory
    bra ++
+   jsr draw
++  plb
    lda.l !OUT
    beq .sleep
    rtl
.sleep:                         ; (asm/battle_menu.asm sleep, op $18)
    ldx $73
    rep #$20
    lda $0A
    sec
    sbc.w #$0004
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
    sbc.w #$0003
    tcs
    sep #$30
    rtl

; The song of key A goes to the sound RAM (Hudson's upload, a few frames) and waits for `play_song`: SB6's songs are music id 6
; (set $2C + song 5, asm/title_music.asm sb1m_song). M/X 8-bit
load_song:
    sta.l !SONGK
    phb
    phd
    pea $0000
    pld
    lda #$10                    ; (what plays stops first)
    xba
    lda #$01
    jsr sound
    lda #$80
    pha
    plb
    lda #$2C
    sta $03CE
    lda #$05
    sta $03CD
    phk                         ; its RTS lands on the RTL at $C0:47CF, which comes back here
    per .back-1
    pea $47CE
    jml $C00E9C
.back:
    sep #$30
    pld
    plb
    rts
play_song:
    lda #$00
    xba
    lda #$06
sound:                          ; B = group, A = id
    phb
    pha
    lda #$80
    pha
    plb
    pla
    jsl !SND
    plb
    rts

; M/X 8-bit, DB = this bank, here and below
board:
    rep #$30
    lda.l !T
    cmp.w #!NSLIDE
    bcc +
    lda.w #!NSLIDE
+   tax
    lda.w slide,x
    and.w #$00FF
    eor.w #$FFFF
    inc a
    sta.l !S
    sep #$30
    lda.l !VS+1                 ; (the jingle, once)
    bne +
    lda.l !T
    cmp #!NSLIDE
    bcc +
    lda #$01
    sta.l !VS+1
    jsr play_song
+   rep #$20
    lda.l !T
    cmp.w #!REVEAL
    bcc .show
    sbc.w #!REVEAL
    cmp.w #78
    bcc +
    lda.w #77
+   sta.l $004204
    sep #$20
    lda #$06
    sta.l $004206
    nop #8
    lda.l $004214
    cmp.l !FR
    beq .show
    sta.l !FR
    jsr list
.show:
    sep #$30
    jsr title_colors
    jsr scrolls
    lda #100
    jsr sprites
    lda.l !KEY
    bne .end
    rep #$20
    lda.l !T
    cmp.w #!BOARDEND
    sep #$20
    bcs .end
    rts
.end:
    lda.l !WIN
    bne +
    lda #$00
    jmp leave
+   lda #12
    sta.l !FR
    jsr list
    lda #$01
    sta.l !PH
    jsl !WON
    lda #!K_WIN                 ; its music (the upload stops everything for a moment)
    jsr load_song
    jsr play_song
    lda #$00
    sta.l !VO
    lda.l $7E0068
    sta.l !LAST
    jsr places
    rep #$20
    lda.w #$0000
    sta.l !T
    sta.l !VS
    sep #$20
    lda #$13
    sta.l $7E030F
    rts

leave:                          ; A = $1037
    sta.l $7E1037
    lda #$01
    sta.l !OUT
    rts

; the title's letters change colors every 6 frames
title_colors:
    lda.l !T
    sta.l $004204
    lda.l !T+1
    sta.l $004205
    lda #$06
    sta.l $004206
    nop #8
    lda.l $004214
    and #$03
    cmp.l !TC
    beq .same
    sta.l !TC
    rep #$30
    and.w #$0003
    asl #5
    tay
    ldx.w #$0100
-   lda.w tpals,y
    sta.l $7E2910,x
    iny
    iny
    inx
    inx
    cpx.w #$0120
    bne -
    sep #$30
    lda #$01
    sta.l $7E0351
.same:
    rts

; the layers' scrolls from !S: BG2's first row is on a tile, the table is not
scrolls:
    rep #$30
    lda.l !N
    and.w #$00FF
    asl a
    tax
    lda.l !S
    dec a
    sta.l $7E031F
    clc
    adc.w offat,x
    sta.l $7E0321
    sep #$30
    rts

; the list's sprites, scrolled, in the last A entries of the OAM; the others of those hidden. !DX, !DY = 0
sprites:
    rep #$30
    and.w #$00FF
    sta.l !K
    lda.w #$0000
    sta.l !DX
    sta.l !DY
    jsr high
    ldy.w #508
    ldx.w #$0000
-   jsr sprite
    inx #6
    txa
    cmp.l !NS
    bne -
    jsr hide
    sep #$30
    rts
high:                           ; the last !K entries: 16 x 16
    phb
    pea $7E7E
    plb
    plb
    lda.l !K
    lsr #2
    tay
    ldx.w #$001F
    sep #$20
    lda #$AA
-   sta $0ABF,x
    dex
    dey
    bne -
    rep #$20
    plb
    rts
; entry X of the list to OAM entry Y (bytes), Y goes down
sprite:
    lda.l !LIST+2,x
    sec
    sbc.l !S
    clc
    adc.l !DY
    dec a
    cmp.w #224
    bcc +
    cmp.w #$FFF1
    bcs +
    rts
+   sta.l !I
    lda.l !LIST+4,x
    sta.l !J
    lda.l !LIST,x
    clc
    adc.l !DX
    cmp.w #$0100
    bcc +
    cmp.w #$0120
    bcs .no
    sta.l !L                    ; (to the right of column 255)
    phx
    tya
    lsr #2
    pha
    and.w #$0003
    tax
    lda.l bits,x
    and.w #$00FF
    sta.l !SRC
    pla
    lsr #2
    tax
    sep #$20
    lda.l $7E0ABF,x
    ora.l !SRC
    sta.l $7E0ABF,x
    rep #$20
    plx
    lda.l !L
+   phx
    tyx
    sep #$20
    sta.l $7E08BF,x
    lda.l !I
    sta.l $7E08C0,x
    rep #$20
    lda.l !J
    sta.l $7E08C1,x
    plx
    dey #4
.no:
    rts
hide:                           ; the rest of the last !K
    lda.l !K
    asl #2
    eor.w #$FFFF
    clc
    adc.w #509                  ; 512 - 4 K - 4
    sta.l !I
-   tya
    bmi +
    cmp.l !I
    beq +
    tyx
    sep #$20
    lda #$F0
    sta.l $7E08C0,x
    rep #$20
    dey #4
    bra -
+   rts
bits: db $01,$04,$10,$40

; ---- the victory -----------------------------------------------------------------
; where each bomber goes: the winners around the middle, 32 apart, the others at the sides (Unity: 110 from the middle, then 78)
places:
    lda #$00
    sta.l !I                    ; winners
    ldy #$04
-   tyx
    lda.l !CFGS,x
    cmp #$02
    bcs +
    tya
    jsr winner
    bcc +
    lda.l !I
    inc a
    sta.l !I
+   dey
    bpl -
    lda.l !I
    dec a
    asl #4
    eor #$FF
    inc a
    clc
    adc #$80
    sta.l !J                    ; the first winner's place
    lda #$00
    sta.l !K                    ; losers
    ldy #$00
.one:
    tyx
    lda.l !CFGS,x
    cmp #$02
    bcs .next
    tya
    asl a
    sta.l !L
    tya
    jsr winner
    bcc .loser
    lda.l !J
    pha
    clc
    adc #$20
    sta.l !J
    pla
    bra .set
.loser:
    lda.l !K
    tax
    inc a
    sta.l !K
    lda.w losers,x
.set:
    pha
    lda.l !L
    tax
    pla
    sta.l !TG,x
    cmp #$80
    lda #$00
    rol a
    sta.l !SD,x                 ; 1 = comes from the right
    lda #$00
    sta.l !TG+1,x
    lda.l !L
    lsr a
    tax
    lda.l !SD,x
.next:
    iny
    cpy #$05
    bne .one
    rts
losers: db 18,238,50,206

; seat X: animation A, way Y
pose:
    phb
    pha
    lda #$80
    pha
    plb
    pla
    jsl $C43C24
    plb
    rts

victory:
    rep #$30
    lda.l !T
    cmp.w #!NSCROLL
    bcc +
    lda.w #!NSCROLL
+   tax
    lda.w scroll,x
    and.w #$00FF
    sta.l !S
    sep #$30
    jsr scrolls
    jsr wave
    jsr letters_up
    rep #$30
    lda.l !T
    cmp.w #!NSCROLL
    bcs +
    sep #$30
    lda #100
    jsr sprites                 ; (the board goes up)
    jmp .keys
+   sbc.w #!NSCROLL
    sta.l !DX
    sep #$30
    jsr walkers
    rep #$30
    lda.l !T
    sec
    sbc.w #!NSCROLL+!NWALK
    bcs +
    lda.w #$0000
    sta.l !NS
    lda.w #64
    sta.l !K
    ldy.w #508
    jsr hide
    sep #$30
    jmp .keys
+   cmp.w #!NDROP
    bcc +
    lda.w #!NDROP
+   tax
    lda.w dropx,x
    and.w #$00FF
    sta.l !DX
    lda.w dropy,x
    and.w #$00FF
    eor.w #$FFFF
    inc a
    sta.l !DY
    lda.w #64
    sta.l !K
    lda.w #$0000
    sta.l !S
    jsr high
    ldy.w #508
    ldx.w #$0000
-   lda.w text,x                ; (drawn from the list as the board)
    sta.l !LIST,x
    lda.w text+2,x
    sta.l !LIST+2,x
    lda.w text+4,x
    sta.l !LIST+4,x
    jsr sprite
    inx #6
    cpx.w #!NTEXT*6
    bne -
    jsr hide
    sep #$30
.keys:
    lda.l !VO                   ; 1 s in, one of SB5's nine winner's voices ($80:8765 ids 5-13), as Unity picks it: by stage and winner
    bne ++
    rep #$20
    lda.l !T
    cmp.w #60
    sep #$20
    bcc ++
    lda #$01
    sta.l !VO
    lda.l !CFG+!C_STAGE
    clc
    adc.l !WINNER
-   cmp #9
    bcc +
    sbc #9
    bra -
+   clc
    adc #5
    pha
    lda #$03
    xba
    pla
    jsr sound
++  lda.l !KEY
    bne .end
    rep #$20
    lda.l !T
    cmp.w #!WINEND
    sep #$20
    bcs .end
    rts
.end:
    lda #!S_STAGE               ; (back to the STAGE SELECT: asm/battle_menu.asm !scr, !cur, !var)
    sta.l !BMW+$01
    lda #$00
    sta.l !BMW+$02
    sta.l !BMW+$06
    lda #$01
    jmp leave

; the letters of VICTORY! in place of the board's pictures, once it is gone: 2 x 256 bytes a frame
letters_up:
    rep #$30
    lda.l !T
    cmp.w #!NSCROLL+2
    bcc .out
    lda.l !VS
    cmp.w #!VICT_LEN
    bcs .out
    jsr .block
    lda.l !VS
    cmp.w #!VICT_LEN
    bcs .out
    jsr .block
.out:
    sep #$30
    rts
.block:
    pha
    lsr a
    clc
    adc.w #$7000
    sta.l !J
    lda.w #$0100
    sta.l !K
    lda.w #$0080
    jsr entry
    ply
    tya
    clc
    adc.w #$0100
    sta.l !VS
    tyx
    ldy.w #$0080
-   phx
    lda.l $7F0000+!VICT_DST,x
    plx
    jsr word
    inx
    inx
    dey
    bne -
    jmp close

; an entry of SB5's VRAM queue: A = $0080 (to the right) or $0081 (down), !J the address, !K bytes; then `word`s, then `close`
; (the NMI sees it only then). M/X 16-bit, X / Y kept
entry:
    ora.w #$0004
    pha
    lda.l $7E0357
    sta.l !QX
    pla
    jsr word
    lda.l !K
    jsr word
    lda.l !J
word:
    phx
    pha
    lda.l !QX
    tax
    pla
    sta.l $7E8000,x
    inx
    inx
    txa
    sta.l !QX
    plx
    rts
close:
    lda.l !QX
    and.w #$3FFF
    sta.l $7E0357
    rts

; the bombers' way in, !DX = frames since it began (M/X 8-bit)
walkers:
    lda.l !DX+1
    bne .there
    lda.l !DX
    cmp #!NWALK
    bcs .there
    lda.l !PO
    bne .move
    inc a
    sta.l !PO
    ldx #$04                    ; they walk
.w1:
    lda.l !CFGS,x
    cmp #$02
    bcs .w2
    phx
    txa
    asl a
    tax
    lda.l !SD,x
    plx
    asl a
    inc a
    tay
    lda #$00
    jsr pose
.w2:
    dex
    bpl .w1
    bra .move
.there:
    lda.l !PO
    cmp #$02
    beq .move
    lda #$02
    sta.l !PO
    ldx #$04                    ; victory ($20), defeat ($21)
.w3:
    lda.l !CFGS,x
    cmp #$02
    bcs .w4
    txa
    jsr winner
    lda #$1F
    bcs ++
    inc a
++  ldy #$01
    jsr pose
.w4:
    dex
    bpl .w3
.move:
    rep #$30
    lda.l !DX
    cmp.w #!NWALK
    bcc +
    lda.w #!NWALK
+   tax
    lda.w walk,x
    sep #$30
    sta.l !I
    ldx #$04
.one:
    lda.l !CFGS,x
    cmp #$02
    bcc +
    jmp .next
+   phx
    txa
    asl a
    tax
    lda.l !SD,x
    sta.l !L
    bne .right
    lda.l !TG,x                 ; from -32
    clc
    adc #$20
    bra +
.right:
    lda #$20                    ; from 288
    sec
    sbc.l !TG,x
+   sta.l $004202
    lda.l !I
    sta.l $004203
    nop #4
    rep #$20
    lda.l $004216
    asl a
    xba
    and.w #$00FF
    sta.l !J
    sep #$20
    lda.l !L
    bne .back
    rep #$20
    lda.l !J
    sec
    sbc.w #$0020
    bra +
.back:
    rep #$20
    lda.w #$0120
    sec
    sbc.l !J
+   sta.l !J
    sep #$20
    plx
    phx
    lda.l $7E17FA,x
    tax
    lda.l !J
    sta.l $7E055F,x
    lda.l !J+1
    sta.l $7E0560,x
    lda #!FEET
    sta.l $7E05BF,x
    lda #$00
    sta.l $7E05C0,x
    plx
.next:
    dex
    bmi +
    jmp .one
+   rts

; the crowd: each column takes its next picture every 12 frames, later than the one on its left
wave:
    lda.l !STEP
.again:
    pha
    ldx #$0F
-   lda.l !CNT,x
    dec a
    sta.l !CNT,x
    bne +
    lda #12
    sta.l !CNT,x
    phx
    jsr column
    plx
+   dex
    bpl -
    pla
    dec a
    bne .again
    rts
column:
    txa
    asl a
    tax
    rep #$30
    and.w #$00FF
    tax
    lda.l !SEQ,x
    inc a
    cmp.w #13
    bcc +
    lda.w #$0000
+   sta.l !SEQ,x
    asl a
    tay
    lda.w stepat,y
    clc
    adc.w colat,x
    tay
    txa
    adc.w #$4380
    sta.l !J
    lda.w #40
    sta.l !K
    jsr .strip
    lda.l !J
    inc a
    sta.l !J
    tya
    clc
    adc.w #$0004
    tay
    jsr .strip
    sep #$30
    rts
.strip:                         ; 20 words down: 9 x the picture, then the lowest one
    lda.w #$0081
    jsr entry
    ldx.w #9
-   lda.w colw,y
    jsr word
    lda.w colw+2,y
    jsr word
    dex
    bne -
    lda.w colw+8,y
    jsr word
    lda.w colw+10,y
    jsr word
    jmp close

; ---- a draw: the letters fall one after the other ------------------------------------
draw:
    sep #$30
    lda.l !VO
    bne +
    lda #$01
    sta.l !VO
    jsr play_song
+   rep #$30
    lda.w #$0000
    sta.l !S
    sta.l !DX
    sta.l !I
    lda.w #64
    sta.l !K
    jsr high
    ldy.w #508
    ldx.w #$0000
    stx $9F                     ; (scratch: the letter)
.letter:
    lda.l !T                    ; frames since it began to fall
    sec
    sbc.w #30
    phx
    ldx $9F
    beq +
-   sec
    sbc.w #!NFALL
    dex
    bne -
+   ora.w #$0000
    bmi .hidden
    cmp.w #!NFALL
    bcc +
    lda.w #!NFALL
+   tax
    lda.w fall,x
    and.w #$00FF
    eor.w #$FFFF
    inc a
    bra +
.hidden:
    lda.w #$0200
+   sta.l !DY
    ldx $9F
    lda.w letn,x
    and.w #$00FF
    sta $A1
    plx
-   lda.w letters,x
    sta.l !LIST,x
    lda.w letters+2,x
    sta.l !LIST+2,x
    lda.w letters+4,x
    sta.l !LIST+4,x
    jsr sprite
    inx #6
    dec $A1
    bne -
    inc $9F
    lda $9F
    cmp.w #$0004
    bne .letter
    jsr hide
    sep #$30
    lda.l !KEY
    bne .end
    rep #$20
    lda.l !T
    cmp.w #30+4*!NFALL+180
    sep #$20
    bcs .end
    rts
.end:
    lda #$00
    jmp leave

; ---- tables --------------------------------------------------------------------------------
pals: dw !PALS
dpal: dw !DPAL
tpals: dw !TPALS
tropal: dw !TROPAL
vpal: dw !VPAL
wpal: dw !WPAL
title: dw !TITLE
trophies: dw !TROPHY
headt: dw !HEADT
text: dw !TEXT
letters: dw !LETTERS
letn: db !LETN
slide: db !SLIDE
scroll: db !SCROLL
walk: db !WALK
dropx: db !DROPX
dropy: db !DROPY
fall: db !FALL
colw: dw !COLW
colat: dw !COLAT
stepat: dw !STEPAT
coldelay: db !COLDELAY
cell4: dw !CELL4
leftw: dw !LEFTW
topw: dw !TOPW
endw: dw !ENDW
labelw: dw !LABELW
headlo: dw !HEADLO
headbk: db !HEADBK
charat: db !CHARAT
topat: dw 124,110,96,82,68,54           ; by the rows: the first one's line, its tile row, what the layer is higher
rowat: dw 16,14,12,11,9,7
offat: dw 4,2,0,6,4,2
end:
print "SYM bw_op ", hex(bw_op)
print "SYM bw_draw ", hex(bw_draw)
print "SYM end ", hex(end)
