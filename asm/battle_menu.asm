; Battle Mode's menus (tools/sb6/features/battle_menu.py has the overview and makes every table).
; Script op FF 1A FB n (pick_op): $10 set-up in forced blank, $11 the menus until they leave ($1037: 1 the title, 2 the
; character select, 3 the battle), $12 back from the character select, $13 BATTLE START blinks (sleeps), $14 the choices go
; to SB5's battle. What changes is queued (`push`, `queue`) and sent by bm_nmi (from pick_nmi), !BUDGET bytes a frame; the pads
; wait for it. Layers: BG2 Unity's screen (tools/sb6/menubg.py: its two pictures are only other colors; a new title goes to the
; tiles and the map not shown), BG1 the stages' pictures (features/battle_minis.py), BG3 the texts; maps built in $7F, where the
; texts and titles of the language are opened too.
asar 1.90
hirom
!c      = !CFG          ; the choices (features/battle_menu.py C_*)
!on     = !BMW+$00      ; $B6 = the menus are up
!scr    = !BMW+$01      ; screen
!cur    = !BMW+$02      ; row
!swap   = !BMW+$04      ; frames to the next background picture
!pic    = !BMW+$05      ; picture shown (0 / 1)
!var    = !BMW+$06      ; stage select: 1 = choosing the layout
!keys   = !BMW+$07      ; new buttons, any seat
!dirs   = !BMW+$08      ; new directions
!w0     = !BMW+$0A      ; words, scratch
!w1     = !BMW+$0C
!w2     = !BMW+$0E
!w3     = !BMW+$10
!row    = !BMW+$12
!cnt    = !BMW+$14
!pk     = !BMW+$13      ; 1 = the character select runs for Battle (asm/picker.asm)
!ino    = !BMW+$18      ; the item being hidden, how many of it left (bm_item)
!ileft  = !BMW+$19
!ACT    = $7FF000       ; $C5 = the stage creator (asm/modes.asm op .item)
!save   = !CFG+$30      ; $12-$1B of the direct page while drawing
!BS     = $307FA0       ; battery: "BW", the stages won (24 bits), opened by the campaign (24 bits), a check
!n0     = !BMW+$16      ; the NMI's
!TXT    = $D000         ; BG3 map ($7F)
!MAP1   = $D800         ; BG1 map
!Q      = !STATE+$00    ; 16 jobs: word destination, word source ($7F), word bytes, kind (0 VRAM, 1 CGRAM, 2 the BG2 map, 3 the layers)
!qh     = !STATE+$80    ; the next one to send, the next free one
!qt     = !STATE+$81
!ld     = !STATE+$82    ; the pictures in VRAM: a stage, + $80 its variants, $FF none
!tt     = !STATE+$83    ; the title shown
!tp     = !STATE+$84    ; its place (0 / 1: tiles and map)
!k0     = !STATE+$85    ; presses waiting for the queue
!k1     = !STATE+$86
!j0     = !STATE+$88    ; words, scratch
!j1     = !STATE+$8A
!j2     = !STATE+$8C
!BUDGET = 1800

org !BMENU
    jml bm_op
    jml bm_nmi
    jml bm_items
    jml bm_item
    jml bm_pads
    jml hand_over
    jml passed
bw_vec:
    jml hand_over               ; $16-$18: the end of a round (asm/battle_win.asm, set by its features module)
    jml opens

bm_op:
    lda [$0A]
    pha
    rep #$20
    inc $0A
    sep #$20
    pla
    cmp #$20
    bcc ++
    jml !CR_OP                  ; the stage creator's (asm/creator.asm)
++  cmp #$10
    bne +
    jmp setup
+   cmp #$11
    bne +
    jmp loop
+   cmp #$12
    bne +
    jmp picked
+   cmp #$13
    bne +
    jmp blink
+   cmp #$16
    bcs bw_vec
    jmp hand_over

; ---- set-up ---------------------------------------------------------------
setup:
    lda #$00
    sta.l !on
    sta.l !pk
    php
    phb
    phx
    phy
    lda #$80
    sta.l $7E0300
    sta.l $002100
    lda #$09                    ; mode 1, BG3 over everything
    sta.l $7E0302
    sta.l $002105
    lda #$63
    sta.l $7E0301
    sta.l $002101
    lda #$48                    ; BG1 map $4800, BG2 $4000, BG3 $4C00
    sta.l $7E0368
    sta.l $002107
    lda #$40
    sta.l $7E0369
    sta.l $002108
    lda #$4C
    sta.l $7E036A
    sta.l $002109
    lda #$02                    ; tiles: BG1 $2000, BG2 $0000, BG3 $3000
    sta.l $00210B
    lda #$03
    sta.l $00210C
    ldx #$0C
    lda #$00
-   sta.l $7E0306,x
    dex
    bpl -
    lda #$07
    sta.l $7E030F
    lda #$00
    ldx #$04
-   sta.l $7E0313,x
    dex
    bpl -
    rep #$20
    lda.w #$0000
    sta.l $7E0319
    sta.l $7E031B
    sta.l $7E031D
    lda.w #$03FF
    sta.l $7E031F
    sta.l $7E0321
    sta.l $7E0323
    rep #$30
    lda.w #!T_GFX&$FFFF         ; the screens' tiles, the letters
    ldx.w #$0000
    ldy.w #!TTL
    jsr opened
    lda.w #$0000
    sta.l $002116
    lda.w #!TTL
    sta.l $004362
    lda.w #!GFX_TILES
    jsr vram
    lda.w #$3000
    sta.l $002116
    lda.w #!TTL+!GFX_TILES
    sta.l $004362
    lda.w #!GFX_FONT
    jsr vram
    lda.w #$2000                ; BG1's tile 0: empty
    sta.l $002116
    ldx.w #$0010
    lda.w #$0000
-   sta.l $002118
    dex
    bne -
    lda.w #!T_BAS&$FFFF         ; their maps and colors
    ldx.w #$0000
    ldy.w #!BASE
    jsr opened
    sep #$30
    jsl !MD_LANG                ; the language's titles and texts
    asl #3
    rep #$30
    and.w #$00FF
    pha
    tax
    ldy.w #!TTL
    lda.w #!T_LANG&$FFFF
    jsr opened
    pla
    clc
    adc.w #$0004
    tax
    ldy.w #!T_SCREENS&$FFFF
    lda.w #!T_LANG&$FFFF
    jsr opened
    ldx.w #$0000                ; the letters' colors: CGRAM 0-15 and SB5's shadow
    sep #$20
    lda #$00
    sta.l $002121
-   lda.l !T_COLORS,x
    sta.l $002122
    sta.l $7E2910,x
    inx
    cpx.w #32
    bcc -
    sep #$10
    lda.l !c
    cmp #$B6
    beq .kept
    ldx #!CFGN-1                ; the first time: Unity's defaults
-   lda.l !T_DEFAULT,x
    sta.l !c,x
    dex
    bpl -
.kept:
    lda #$00
    sta.l !qh
    sta.l !qt
    sta.l !k0
    sta.l !k1
    sta.l !tp
    sta.l !pic
    lda #$FF
    sta.l !ld
    sta.l !tt
    jsl !CR_SCR                 ; the creator's shelf, a stage of it that is gone
    lda #$B6
    sta.l !on
    lda #!SWAP
    sta.l !swap
    lda #$00
    sta.l !cnt+1
    jsr looks
    jsr draw
    ply
    plx
    plb
    plp
    rtl

; the data of entry X (bytes) of the table at A (bank !T_LANG's) opened at $7F:Y. M/X 16-bit
opened:
    phy
    sta.l !j0
    txa
    clc
    adc.l !j0
    tax
    lda.l !T_LANG&$FF0000,x
    sta.l !j0
    lda.l (!T_LANG&$FF0000)+2,x
    xba
    and.w #$00FF                ; (the table entry of its next piece, 0 none: battle_menu.PIECE)
    asl a
    asl a
    pha
    lda.l (!T_LANG&$FF0000)+2,x
    and.w #$00FF
    pha
    lda.l !j0
    tax
    pla
    jsl !UNPACK
    rep #$30
    plx
    pla
    cpx.w #$0000
    bne +
    rts
+   clc
    adc.w #$2000
    tay
    lda.w #!T_GFX&$FFFF
    bra opened

vram:                           ; A = bytes from $7F (channel 6), M/X 16-bit
    sta.l $004365
    sep #$20
    lda #$7F
    sta.l $004364
    lda #$80
    sta.l $002115
    lda #$01
    sta.l $004360
    lda #$18
    sta.l $004361
    lda #$40
    sta.l $00420B
    rep #$20
    rts

; ---- a frame of the menus -------------------------------------------------
loop:
    phb
    lda.l !swap                 ; Unity's two pictures: other colors
    beq +
    dec a
    sta.l !swap
    bra ++
+   jsr empty
    bcc ++
    lda #!SWAP
    sta.l !swap
    lda.l !pic
    eor #$01
    sta.l !pic
    jsr looks
++  jsr empty
    bcs +
    jsr latch                   ; (something is still on its way to the screen)
    jmp .again
+   jsr pads
    lda.l !dirs
    ora.l !keys
    bne +
    jmp .again
+   lda.l !scr
    cmp #!S_STAGE
    bne +
    jmp stage_keys
+   lda.l !dirs
    bit #$0C
    beq .side
    jsr rows
    lda.l !dirs
    bit #$08
    bne .up
    lda.l !cur
    inc a
    cmp.l !cnt
    bcc .moved
    lda #$00
    bra .moved
.up:
    lda.l !cur
    dec a
    bpl .moved
    lda.l !cnt
    dec a
.moved:
    sta.l !cur
    bra .redraw
.side:
    lda.l !dirs                 ; left / right, L / R: the row's value
    and #$03
    bne .turn
    lda.l !keys
    and #$30
    beq .button
    lsr #4                      ; (R $10 -> 1 right, L $20 -> 2 left)
.turn:
    sta.l !w3
    jsr turn
    bcc .again
.redraw:
    lda #!SFX_MOVE
    jsr sfx
    jsr draw
    bra .again
.button:
    lda.l !keys
    bit #$08
    bne .back
    bit #$81
    beq .again
    jsr accept
    bra .left
.back:
    lda #!SFX_BACK
    jsr sfx
    jsr back
.left:                          ; carry set: the menus leave ($1037 set)
    bcs .out
    jsr draw
.again:
    plb
    jmp sleep
.out:
    plb
    rtl

; the task comes back to this op next frame (asm/achievements.asm again)
sleep:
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

pads:                           ; new presses of every seat, taken
    jsr latch
    lda.l !k0
    sta.l !keys
    lda.l !k1
    sta.l !dirs
    lda #$00
    sta.l !k0
    sta.l !k1
    rts
latch:
    ldx #$04
    lda.l !k0
-   ora.l $000036,x
    dex
    bpl -
    sta.l !k0
    ldx #$04
    lda.l !k1
-   ora.l $00003B,x
    dex
    bpl -
    sta.l !k1
    ldx #$04
    lda #$00
-   sta.l $000036,x
    sta.l $00003B,x
    dex
    bpl -
    rts

sfx:                            ; A = id of group 2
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
    plb
    ply
    plx
    rts

; the screen's record: !w0 its rows' address, !cnt how many. DB = the tables' bank after
rows:
    lda #$7F
    pha
    plb
    lda.l !scr
    asl #3
    tax
    rep #$20
    lda.l !T_SCREENS,x
    sta.l !w0
    sep #$20
    lda.l !T_SCREENS+2,x
    sta.l !cnt
    rts

; X (16-bit) = the record of row A (8-bit in; M 8-bit, X 16-bit out)
record:
    rep #$30
    and.w #$00FF
    asl #3
    clc
    adc.l !w0
    tax
    sep #$20
    rts

; the row's value one step in !w3's direction (1 up, 2 down). Carry clear: the row has no values
turn:
    jsr rows
    lda.l !cur
    jsr record
    lda $0003,x                 ; how many values
    bne +
    sep #$10
    clc
    rts
+   sta.l !w1
    lda $0006,x                 ; the lowest
    sta.l !w2
    lda $0002,x                 ; its place in the choices
    sep #$10
    tax
    lda.l !c,x
    sec
    sbc.l !w2
    sta.l !w1+1
    lda.l !w3
    cmp #$01
    bne .down
    lda.l !w1+1
    inc a
    cmp.l !w1
    bcc .set
    lda #$00
    bra .set
.down:
    lda.l !w1+1
    dec a
    bpl .set
    lda.l !w1
    dec a
.set:
    clc
    adc.l !w2
    sta.l !c,x
    sec
    rts

; A / START. Carry set: the menus leave
accept:
    lda.l !scr
    cmp #!S_SLOT
    bcc +
    lda #!SFX_OK
    jsr sfx
    lda.l !scr
    jsl !CR_ACCEPT              ; the creator's screens: the next one, or $80 + how the menus leave
    bmi ++
    jmp goto_scr
++  and #$7F
    jmp .leave
+   cmp #$00
    beq .match
    cmp #!S_PLAYERS
    beq .players
    cmp #!S_SETTINGS
    beq .settings
    cmp #!S_HANDICAP
    bcc +
    jmp .sub
+   lda #!SFX_OK                ; team -> rules -> stage
    jsr sfx
    lda.l !scr
    cmp #!S_TEAM
    bne +
    lda #!S_RULES
    bra .go
+   lda #!S_STAGE
.go:
    sta.l !scr
    lda #$00
    sta.l !cur
    sta.l !var
    clc
    rts
.match:
    lda #!SFX_OK
    jsr sfx
    lda.l !cur
    sta.l !c+!C_MATCH
    lda #!S_PLAYERS
    jmp .go
.players:
    ldx #$04                    ; two bombers at least
    ldy #$00
-   lda.l !c+!C_SEAT,x
    cmp #$02
    beq +
    iny
+   dex
    bpl -
    cpy #$02
    bcs +
    lda #!SFX_BACK
    jsr sfx
    clc
    rts
+   lda #!SFX_OK
    jsr sfx
    jsr count
    lda #$02
    bra .leave
.settings:
    lda #!SFX_OK
    jsr sfx
    lda.l !cur
    cmp #!ROW_START
    beq .start
    jsr rows                    ; a row that opens a screen
    lda.l !cur
    jsr record
    lda $0007,x
    sep #$10
    jmp .go
.start:
    lda #$03
.leave:
    sta.l $7E1037
    lda #$00
    sta.l !on
    sec
    rts
.sub:
    lda #!SFX_OK
    jsr sfx
    bra to_settings

back:                           ; B: one step back. Carry set: the menus leave
    lda.l !scr
    cmp #!S_SLOT
    bcc +
    lda #!S_STAGE
    jmp goto_scr
+   cmp #$00
    beq .title
    cmp #!S_PLAYERS
    beq .match
    cmp #!S_HANDICAP
    bcs to_settings
    cmp #!S_SETTINGS
    beq .stage
    cmp #!S_STAGE
    beq .rules
    cmp #!S_TEAM
    beq .picker
    lda.l !c+!C_MATCH           ; the rules: the teams of a tag match, else the characters
    beq .picker
    lda #!S_TEAM
    bra .go
.rules:
    lda #!S_RULES
    bra .go
.stage:
    lda #!S_STAGE
    jsr .go
    lda #$01                    ; (Unity: the layouts stay open)
    sta.l !var
    clc
    rts
.match:
    lda #$00
.go:
    jmp goto_scr
.picker:
    lda #$02
    bra .leave
.title:
    lda #$01
.leave:
    sta.l $7E1037
    lda #$00
    sta.l !on
    sec
    rts
to_settings:
    lda.l !scr
    pha
    lda #!S_SETTINGS
    jsr goto_scr
    pla
    sec
    sbc #!S_HANDICAP
    sta.l !cur
    clc
    rts
count:                          ; the character select's seats: up to the last one taking part (4 at most)
    ldx #$03
-   lda.l !c+!C_SEAT,x
    cmp #$02
    bne +
    dex
    bpl -
+   inx
    txa
    sta.l $7E0129
    lda #$01                    ; (PICKREQ: 2 = with the last choices)
    sta.l $7E0197
    sta.l !pk
    rts

; $12: the character select has ended ($0199 = 1: with B)
picked:
    lda #$00
    sta.l !pk
    lda.l $7E0199
    beq +
    lda #!S_PLAYERS
    bra .to
+   lda.l !c+!C_MATCH
    beq +
    lda #!S_TEAM
    bra .to
+   lda #!S_RULES
.to:
    sta.l !scr
    lda #$00
    sta.l !cur
    sta.l !var
    rtl

goto_scr:
    sta.l !scr
    cmp #$00                    ; (SINGLE / TAG: the hand on the one chosen)
    bne +
    lda.l !c+!C_MATCH
    bra ++
+   lda #$00
++    sta.l !cur
    sta.l !var
    clc
    rts

; ---- the stage select -----------------------------------------------------
stage_keys:
    lda.l !keys
    bit #$08
    beq +
    jmp .back
+   bit #$81
    bne .ok
    lda.l !dirs
    bit #$05                    ; right / down, R: the next one
    bne .next
    bit #$0A
    bne .prev
    lda.l !keys
    bit #$10
    bne .next
    bit #$20
    bne .prev
    jmp .again
.next:
    lda.l !var
    bne +
    lda #$01                    ; (the creator's stages come after the 24)
    jsl !CR_NEAR
    bra .stage
+   lda.l !c+!C_LAYOUT
    inc a
    cmp #$05
    bcc .layout
    lda #$00
    bra .layout
.prev:
    lda.l !var
    bne +
    lda #$02
    jsl !CR_NEAR
    bra .stage
+   lda.l !c+!C_LAYOUT
    dec a
    bpl .layout
    lda #$04
.layout:
    sta.l !c+!C_LAYOUT
    bra .moved
.stage:
    sta.l !c+!C_STAGE
    lda #$00
    sta.l !c+!C_LAYOUT
.moved:
    lda #!SFX_MOVE
    jsr sfx
    bra .draw
.ok:
    lda #!SFX_OK
    jsr sfx
    lda.l !ACT
    cmp #$C5
    bne ++
    jsl !CR_OK                  ; the creator's shelf: what to do with this one
    jsr goto_scr
    bra .draw
++  lda.l !c+!C_STAGE
    jsr is_open
    bcs ++
    lda #!SFX_BACK              ; not opened yet
    jsr sfx
    jmp .again
++  lda.l !c+!C_STAGE
    cmp #24
    bcs +
    lda.l !var
    bne +
    lda #$01
    sta.l !var
    bra .draw
+   lda #!S_SETTINGS
    jsr goto_scr
    lda #!ROW_START
    sta.l !cur
    bra .draw
.back:
    lda #!SFX_BACK
    jsr sfx
    lda.l !ACT
    cmp #$C5
    bne ++
    lda #$00                    ; the shelf: the title
    sta.l !scr
    sta.l !on
    lda #$01
    sta.l $7E1037
    plb
    rtl
++  lda.l !var
    beq +
    lda #$00
    sta.l !var
    bra .draw
+   jsr back
.draw:
    jsr draw
.again:
    plb
    jmp sleep

; ---- drawing (into $7F, the NMI sends it) ---------------------------------
empty:                          ; carry set: everything has been sent
    lda.l !qh
    cmp.l !qt
    beq +
    clc
    rts
+   sec
    rts

; a job: A = its kind | 16 * (the next free one) ... called with M/X 16-bit: X destination, Y source, A bytes, kind in !j2
push:
    php
    rep #$30
    sta.l !j0
    txa
    sta.l !j1
    lda.l !qt
    and.w #$000F
    asl #3
    tax
    lda.l !j1
    sta.l !Q,x
    tya
    sta.l !Q+2,x
    lda.l !j0
    sta.l !Q+4,x
    sep #$20
    lda.l !j2
    sta.l !Q+6,x
    lda.l !qt
    inc a
    and #$0F
    sta.l !qt
    plp
    rts

; A (16-bit) bytes of tiles from $7F:Y to VRAM X, in pieces
pieces:
-   cmp.w #1793
    bcc +
    pha
    phx
    phy
    lda.w #1792
    jsr push
    pla
    clc
    adc.w #1792
    tay
    pla
    clc
    adc.w #896
    tax
    pla
    sec
    sbc.w #1792
    bra -
+   jmp push

kind:                           ; the next jobs' kind: A (8-bit)
    sta.l !j2
    rts

; the screen's two pictures: the colors of picture !pic (the stage creator's are blue), to CGRAM 16-63 and SB5's shadow. M/X 8-bit
looks:
    phb
    lda #$7F
    pha
    plb
    lda #$01
    jsr kind
    lda.l !ACT
    cmp #$C5
    beq +
    lda #$00
    bra ++
+   lda #$02
++  clc
    adc.l !pic
    rep #$30
    and.w #$00FF
    asl #5
    sta.l !j1
    asl a
    clc
    adc.l !j1                   ; * 96
    adc.w #!BASE+2*1792
    tay
    phy
    ldx.w #$0000
-   lda $0000,y
    sta.l $7E2910+32,x
    iny
    iny
    inx
    inx
    cpx.w #96
    bcc -
    ply
    ldx.w #16
    lda.w #96
    jsr push
    sep #$30
    plb
    rts

; the title of the screen, when it is another one: its tiles to the place not shown, the map with them. M/X 8-bit
title:
    lda.l !ACT
    cmp #$C5
    bne +
    lda #!T_CREATOR
    bra .have
+   lda.l !scr
    cmp #!S_STAGE
    bne +
    lda.l !var
    beq +
    lda #!T_VARIANT
    bra .have
+   lda.l !scr
    asl a
    tax
    lda.l !T_TITLE,x
.have:
    cmp.l !tt
    bne +
    rts
+   sta.l !tt
    lda.l !tp
    eor #$01
    sta.l !tp
    lda #$00
    jsr kind
    phb
    lda #$7F
    pha
    plb
    lda.l !scr                  ; which screen it is on
    asl a
    tax
    lda.l !T_TITLE+1,x
    rep #$30
    and.w #$00FF
    beq +
    lda.w #1792
+   clc
    adc.w #!BASE
    tax
    ldy.w #!BGMAP
    lda.w #1791
    mvn $7F,$7F
    lda.l !tt
    and.w #$00FF
    asl #3
    clc
    adc.w #!TTL
    tay                         ; its record
    lda.l !tp
    and.w #$00FF
    beq +
    lda.w #!TTILES
+   clc
    adc.w #!TFIRST
    sta.l !w0                   ; its first tile
    lda $0000,y
    clc
    adc.w #!TTL
    sta.l !w1                   ; its rows
    lda $0006,y
    asl a
    clc
    adc.w #!BGMAP
    sta.l !w2
    phy
    ldx.w #128
-   lda.l !w1
    tay
    inc a
    inc a
    sta.l !w1
    lda $0000,y
    bit.w #$2000
    beq +
    and.w #$DFFF
    clc
    adc.l !w0
+   pha
    lda.l !w2
    tay
    inc a
    inc a
    sta.l !w2
    pla
    sta $0000,y
    dex
    bne -
    ply
    lda.l !w0                   ; the tiles, the map, then it is shown
    asl #4
    tax
    lda $0002,y
    clc
    adc.w #!TTL
    pha
    lda $0004,y
    ply
    jsr pieces
    lda.l !tp
    and.w #$00FF
    xba
    asl #2
    clc
    adc.w #$4000
    tax
    ldy.w #!BGMAP
    lda.w #1792
    jsr push
    sep #$30
    plb
    rts
shown:                          ; the title's map shown with the texts
    lda #$02
    jsr kind
    lda.l !tp
    asl #2
    ora #$40
    rep #$30
    and.w #$00FF
    tax
    lda.w #$0000
    tay
    jsr push
    sep #$30
    rts

draw:
    phb
    php
    sep #$30
    jsr title
    rep #$30
    ldx.w #$0008
-   lda $12,x
    sta.l !save,x
    dex
    dex
    bpl -
    ldx.w #$06FE                ; both maps empty (BG3 tile 0, BG1 tile 0 = see-through)
    lda.w #$0000
-   sta.l $7F0000+!TXT,x
    sta.l $7F0000+!MAP1,x
    dex
    dex
    bpl -
    sep #$30
    lda #$00
    jsr kind
    jsr rows
    lda.l !scr
    cmp #!S_STAGE
    bne +
    jmp .stage
+   lda #$00
    sta.l !row
.row:
    lda.l !row
    cmp.l !cnt
    bcc +
    jmp .send
+   jsr place                   ; X = the row's first map cell (label)
    phx
    lda.l !row
    sep #$10
    jsr record
    ldy $0000,x                 ; its label
    lda $0003,x
    sta.l !w1
    lda $0002,x
    sta.l !w1+1
    lda $0006,x
    sta.l !w2
    phx
    rep #$20                    ; (the cell under the record on the stack)
    lda $03,s
    tax
    sep #$20
    lda.l !row
    cmp.l !cur
    bne +
    lda #!A_SEL
    bra ++
+   lda #!A_LABEL
++  jsr text
    plx
    lda.l !w1
    bne +
    jmp .novalue
+
    ldy $0004,x                 ; its values: words
    lda.l !w1+1
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !c,x
    sec
    sbc.l !w2
    rep #$20
    and.w #$00FF
    asl a
    sty $12
    clc
    adc $12
    tax
    ldy $0000,x
    lda.l !scr                  ; the teams: a seat that is out has none
    and.w #$00FF
    cmp.w #!S_TEAM
    bne +
    lda.l !row
    and.w #$00FF
    tax
    lda.l !c+!C_SEAT,x
    and.w #$00FF
    cmp.w #$0002
    bne +
    lda.l !T_STRS+4
    tay
+   lda.l !scr                  ; the values' column
    and.w #$00FF
    asl #3
    tax
    lda.l !T_SCREENS+7,x
    and.w #$00FF
    asl a
    sta.l !w3
    lda $01,s
    clc
    adc.l !w3
    tax
    sep #$20
    lda.l !row
    cmp.l !cur
    bne +
    lda #!A_SEL
    bra ++
+   lda #!A_VALUE
++  jsr text
.novalue:
    rep #$10
    lda.l !row                  ; the arrow
    cmp.l !cur
    bne +
    plx
    phx
    rep #$20
    lda.w #!ARROW
    sta.l $7F0000+!TXT-4,x
    sep #$20
+   plx
    sep #$10
    lda.l !row
    inc a
    sta.l !row
    jmp .row
.stage:
    jsr stage_view
.send:
    sep #$30
    lda #$00
    jsr kind
    rep #$30
    ldx.w #$4800
    ldy.w #!MAP1
    lda.w #$0700
    jsr push
    ldx.w #$4C00
    ldy.w #!TXT
    lda.w #$0700
    jsr push
    sep #$30
    jsr shown
    lda.l !scr                  ; the pictures of the stages again
    cmp #!S_STAGE
    bne +
    lda #$07
    jsr layers
+
    rep #$30
    ldx.w #$0008
-   lda.l !save,x
    sta $12,x
    dex
    dex
    bpl -
    plp
    plb
    rts

; X (16-bit) = the map offset of row !row's label; M 8-bit
place:
    lda.l !scr
    asl #3
    rep #$30
    and.w #$00FF
    tax
    lda.l !T_SCREENS+3,x        ; first line, lines a row
    sta.l !w3
    lda.l !T_SCREENS+5,x
    and.w #$00FF
    sta.l !w2
    lda.l !row
    and.w #$00FF
    tay
    lda.l !w3
    and.w #$00FF
-   dey
    bmi +
    clc
    adc.l !w2+0
    bra -
+   xba                         ; line * 64
    lsr #2
    sta.l !w2
    lda.l !T_SCREENS+6,x
    and.w #$00FF
    asl a
    clc
    adc.l !w2
    tax
    sep #$20
    rts

; the string at Y (tiles, $FF ends) to the BG3 map at X, attributes A. M 8-bit, X 16-bit
text:
    sta.l !w3+1
-   lda $0000,y
    cmp #$FF
    beq +
    sta.l $7F0000+!TXT,x
    lda.l !w3+1
    sta.l $7F0000+!TXT+1,x
    inx
    inx
    iny
    bra -
+   rts

; the layers: A = the main screen's ($212C)
layers:
    pha
    lda #$03
    jsr kind
    pla
    rep #$30
    and.w #$00FF
    tax
    lda.w #$0000
    tay
    jsr push
    sep #$30
    rts

; a text of a table of [string, cell]: the record at $7F:X (16-bit), attributes A (8-bit). M 8-bit, X 16-bit, DB = $7F
entry:
    pha
    ldy $0000,x
    rep #$20
    lda $0002,x
    tax
    sep #$20
    pla
    jmp text

; the carousel: the stage's picture, its neighbours' small ones; or a stage's variants: their map and names. M/X 8-bit, DB = $7F
stage_view:
    jsr pictures
    lda.l !var
    beq +
    jmp variants
+   lda.l !c+!C_STAGE
    cmp #24
    bcc .ours
    jmp made
.ours:
    rep #$30
    ldx.w #$0000                ; the picture: 14 x 14 words
    lda.w #!MID_AT
    sta $12
.line:
    lda.w #14
    sta $14
    lda $12
    tay
-   lda.l $7F1002,x
    sta !MAP1,y
    iny
    iny
    inx
    inx
    dec $14
    bne -
    lda $12
    clc
    adc.w #64
    sta $12
    cpx.w #2*14*14
    bcc .line
    lda.l !c+!C_STAGE           ; BATTLE STAGE n
    and.w #$00FF
    asl #2
    adc.w #!T_TITLES&$FFFF
    tax
    sep #$20
    lda #!A_LABEL
    jsr entry
    jsr checked
    bra sides
made:                           ; a stage of the creator: its map, what it is for
    rep #$30
    lda.w #!CMAP_AT
    sta $12
    ldx.w #$0000
    jsr icons
    sep #$30
    jsl !CR_KIND
    rep #$30
    and.w #$00FF
    asl #2
    adc.w #!T_KNAMES&$FFFF
    tax
    sep #$20
    lda #!A_VALUE
    jsr entry
sides:
    rep #$30
    lda.w #!SIDE0_AT
    ldx.w #!SIDE|5<<10
    jsr thumb
    lda.w #!SIDE1_AT
    ldx.w #!SIDE+25|6<<10
    jsr thumb
    lda.l !c+!C_STAGE           ; its name
    and.w #$00FF
    asl #2
    adc.w #!T_NAMES&$FFFF
    tax
    sep #$20
    lda #!A_SEL
    jsr entry
    sep #$10
    lda.l !c+!C_STAGE
    jsr is_open
    bcs +
    rep #$30                    ; a closed one: what opens it
    lda.l !c+!C_STAGE
    and.w #$00FF
    asl #3
    adc.w #!T_LOCK-80&$FFFF
    tax
    phx
    sep #$20
    lda #!A_VALUE
    jsr entry
    plx
    inx
    inx
    inx
    inx
    lda #!A_VALUE
    jsr entry
    sep #$10
+   rts

checked:                        ; the mark of a stage won, after the text at X. M 8-bit, X 16-bit
    phx
    sep #$10
    jsr bs_check
    lda.l !c+!C_STAGE
    jsr s_bit
    rep #$10
    plx
    cmp #$00
    beq +
    rep #$20
    lda.w #!CHECK
    sta !TXT+2,x
    sep #$20
+   rts

; a small picture: 5 x 5 tiles from word X at cell A. M/X 16-bit
thumb:
    sta $12
    lda.w #5
    sta $14
--  lda.w #5
    sta $16
    lda $12
    tay
-   txa
    sta !MAP1,y
    inx
    iny
    iny
    dec $16
    bne -
    lda $12
    clc
    adc.w #64
    sta $12
    dec $14
    bne --
    rts

; the icons of the 15 x 13 ids at !MAPS + X, from cell $12. M/X 16-bit
icons:
    lda.w #13
    sta $14
.line:
    lda.w #15
    sta $16
    lda $12
    tay
-   phx
    lda !MAPS,x
    and.w #$00FF
    tax
    lda.l !T_ICON,x
    bit.w #$0080
    beq +
    and.w #$007F
    ora.w #7<<10
    bra ++
+   and.w #$007F
    ora.w #4<<10
++  sta !MAP1,y
    plx
    inx
    iny
    iny
    dec $16
    bne -
    lda $12
    clc
    adc.w #64
    sta $12
    dec $14
    bne .line
    rts

variants:
    rep #$30
    lda.w #!THUMB_AT
    ldx.w #!SIDE|5<<10
    jsr thumb
    lda.w #!MAP_AT              ; the map of the one chosen
    sta $12
    lda.l !c+!C_LAYOUT
    and.w #$00FF
    sta $14
    asl #6
    sta $16
    asl a
    clc
    adc $16                     ; * 192
    adc $14
    adc $14
    adc $14
    tax
    jsr icons
    lda.l !c+!C_STAGE           ; which stage
    and.w #$00FF
    asl #2
    pha
    tax
    ldy.w !T_TITLES&$FFFF,x
    ldx.w #64*5+2*8
    sep #$20
    lda #!A_LABEL
    jsr text
    jsr checked
    rep #$20
    plx
    ldy.w !T_NAMES&$FFFF,x
    ldx.w #64*7+2*8
    sep #$20
    lda #!A_VALUE
    jsr text
    rep #$20                    ; the five names
    lda.l !c+!C_STAGE
    and.w #$00FF
    sta $14
    asl #2
    adc $14
    asl #2
    adc.w #!T_VNAMES&$FFFF
    tax
    lda.w #$0000
-   pha
    phx
    sep #$20
    cmp.l !c+!C_LAYOUT
    bne +
    rep #$20
    lda $0002,x
    tay
    lda.w #!ARROW
    sta !TXT-2,y
    sep #$20
    lda #!A_SEL
    bra ++
+   lda #!A_LABEL
++  jsr entry
    rep #$20
    pla
    clc
    adc.w #$0004
    tax
    pla
    inc a
    cmp.w #$0005
    bcc -
    sep #$30
    rts

; what the view needs in VRAM, when it is not there: opened at $7F:1000, queued, the pictures hidden meanwhile. M/X 8-bit
pictures:
    lda.l !var
    beq +
    lda #$80
+   ora.l !c+!C_STAGE
    cmp.l !ld
    bne +
    rts
+   pha
    sta.l !ld
    pla
    lda #$06
    jsr layers
    lda #$00
    jsr kind
    lda.l !var
    bne .variants
    lda.l !c+!C_STAGE
    cmp #24
    bcs .made
    inc a                       ; the big picture
    rep #$30
    and.w #$00FF
    asl #2
    tax
    lda.w #!T_PICS&$FFFF
    ldy.w #$1000
    jsr opened
    ldx.w #$2000+16*!MID
    ldy.w #$1000+2+2*196+32
    lda.l $7F1000
    jsr pieces
    ldy.w #$1000+2+2*196
    ldx.w #64
    jsr colors
    sep #$30
    bra .sides
.made:
    jsr iconset
    jsr cells
.sides:
    lda #$02
    jsl !CR_NEAR
    ldy #$00
    jsr small
    lda #$01
    jsl !CR_NEAR
    ldy #$01
    jmp small
.variants:
    jsr iconset
    lda.l !c+!C_STAGE
    rep #$30
    and.w #$00FF
    asl #2
    tax
    lda.w #!T_VMAP&$FFFF
    ldy.w #!MAPS
    jsr opened
    sep #$30
    lda.l !c+!C_STAGE
    ldy #$00
    jmp small

iconset:
    rep #$30
    ldx.w #$0000
    lda.w #!T_PICS&$FFFF
    ldy.w #$1000
    jsr opened
    ldx.w #$2000+16*!MID
    ldy.w #$1040
    lda.w #!ICONS_LEN
    jsr pieces
    ldy.w #$1000
    ldx.w #64
    jsr colors
    ldy.w #$1020
    ldx.w #112
    jsr colors
    sep #$30
    rts

; 16 colors from $7F:Y to CGRAM X, and SB5's shadow (its fades send it again). M/X 16-bit, DB = $7F
colors:
    phx
    phy
    txa
    asl a
    tax
    lda.w #16
    sta $12
-   lda $0000,y
    sta.l $7E2910,x
    iny
    iny
    inx
    inx
    dec $12
    bne -
    ply
    plx
    sep #$20
    lda #$01
    jsr kind
    rep #$20
    lda.w #32
    jsr push
    sep #$20
    lda #$00
    jsr kind
    rep #$20
    rts

; the small picture of stage A in place Y (0 / 1). M/X 8-bit
small:
    cmp #24                     ; (the creator's stages share one)
    bcc +
    lda #$FF
+   inc a
    sty $14
    stz $15
    rep #$30
    and.w #$00FF
    asl #2
    tax
    lda $14
    beq +
    lda.w #$0340
+   clc
    adc.w #$2900
    sta $16
    tay
    lda.w #!T_SMALL&$FFFF
    jsr opened
    lda $16
    clc
    adc.w #32
    tay
    ldx.w #$2000+16*!SIDE
    lda $14
    beq +
    ldx.w #$2000+16*(!SIDE+25)
+   lda.w #800
    jsr push
    lda $16
    tay
    ldx.w #80
    lda $14
    beq +
    ldx.w #96
+   jsr colors
    sep #$30
    rts

cells:                          ; the ids of the creator's stage, its border and its starts
    rep #$30
    ldx.w #$00C2
    lda.w #!ID_RIM|!ID_RIM<<8
-   sta !MAPS+1,x
    dex
    dex
    bpl -
    sep #$30
    lda.l !c+!C_STAGE
    jsl !CR_FILL                ; (143 cells, 5 starts at !MAPS + $100)
    rep #$30
    ldx.w #$0000
    ldy.w #16
--  lda.w #13
    sta $12
-   sep #$20
    lda !MAPS+$100,x
    sta !MAPS,y
    rep #$20
    inx
    iny
    dec $12
    bne -
    iny
    iny
    cpx.w #143
    bcc --
    ldx.w #$0004
-   lda !MAPS+$100+143,x        ; line * 16 + column
    and.w #$00FF
    sta $12
    lsr #4
    sta $14
    lda $12                     ; -> line * 15 + column
    sec
    sbc $14
    tay
    sep #$20
    lda #!ID_START
    sta !MAPS,y
    rep #$20
    dex
    bpl -
    sep #$30
    rts

; ---- the NMI (M/X any, everything kept) -----------------------------------
bm_nmi:
    php
    sep #$20
    pha
    lda.l !on
    cmp #$B6
    beq +
    pla
    plp
    rtl
+   rep #$30
    phx
    phy
    phb
    pea $8080
    plb
    plb
    sep #$20
    lda.l !qh
    cmp.l !qt
    bne +
    jmp .out
+   lda $00213F
    lda $002137
    lda $00213D
    xba
    lda $00213D
    and #$01
    xba
    rep #$20
    cmp.w #225
    bcs +
-   jmp .out
+   cmp.w #243
    bcs -
    lda.w #!BUDGET
    sta.l !n0
.job:
    lda.l !qh
    and.w #$000F
    asl #3
    tax
    lda.l !n0
    sec
    sbc.l !Q+4,x
    bcs +
    jmp .out
+
    sbc.w #64                   ; (what a job costs besides)
    bcs +
    lda.w #$0000
+   sta.l !n0
    lda.l !Q+2,x
    sta $004302
    lda.l !Q+6,x
    and.w #$00FF
    beq .vram
    cmp.w #$0001
    beq .cgram
    cmp.w #$0002
    beq .map
    sep #$20
    lda.l !Q,x                  ; the layers
    sta.l $7E030F
    sta $00212C
    bra .next
.map:
    sep #$20
    lda.l !Q,x
    sta.l $7E0369
    sta $002108
    bra .next
.cgram:
    lda.l !Q+4,x
    sta $004305
    sep #$20
    lda.l !Q,x
    sta $002121
    stz $4300
    lda #$22
    sta $4301
    lda #$7F
    sta $4304
    lda #$01
    sta $420B
    bra .next
.vram:
    lda.l !Q,x
    sta $002116
    lda.l !Q+4,x
    jsr nvram
.next:
    sep #$20
    lda.l !qh
    inc a
    and #$0F
    sta.l !qh
    cmp.l !qt
    rep #$20
    beq .out
    jmp .job
.out:
    rep #$30
    plb
    ply
    plx
    sep #$20
    pla
    plp
    rtl
nvram:                          ; A bytes of $7F to VRAM (channel 0)
    sta $004305
    sep #$20
    lda #$7F
    sta $004304
    lda #$80
    sta $002115
    lda #$01
    sta $004300
    lda #$18
    sta $004301
    lda #$01
    sta $00420B
    rep #$20
    rts
; ---- $13: BATTLE START blinks for !BLINK frames ----------------------------
blink:
    lda.l !cnt+1
    inc a
    sta.l !cnt+1
    cmp #!BLINK
    bcs .end
    and #$0F
    bne +
    phb
    lda #$7F
    pha
    plb
    lda #$B6
    sta.l !on
    rep #$10
    ldx.w #$0000
    lda.l !cnt+1
    and #$10
    beq ++
    ldx.w #$0002
++  rep #$20
    lda.l !T_STRS,x
    tay
    sep #$20
    ldx.w #64*!START_Y+2*!START_X
    lda #!A_VALUE
    jsr text
    sep #$10
    lda #$00
    jsr kind
    rep #$30
    ldx.w #$4C00
    ldy.w #!TXT
    lda.w #$0700
    jsr push
    sep #$30
    plb
+   jmp sleep
.end:
    lda #$00
    sta.l !cnt+1
    sta.l !on
    rtl

; ---- $14: the choices -> SB5's battle ($7E:6259-$6273) and the arena -------
hand_over:
    phx
    lda #$80                    ; tile 0 empty again (SB5's stages count on it: BG1's map is full of it)
    sta.l $002100
    sta.l $002115
    rep #$20
    lda.w #$0000
    sta.l $002116
    ldx #$10
-   sta.l $002118
    dex
    bne -
    sep #$20
    lda.l !c+!C_STAGE
    cmp #24
    bcc +
    jsl !CR_HAND                ; one of the creator's
    bra ++
+   sta.l !AR
    lda.l !c+!C_LAYOUT
    sta.l !AR+1
    lda #$00
    sta.l !AR+8
++
    lda.l !c+!C_WINS
    sta.l $7E6259
    lda #$01                    ; SB5's stage number: 10 = everybody starts with everything (Unity's stages 10 and 11)
    sta.l $7E625A
    lda.l !c+!C_STAGE
    cmp #$09
    beq +
    cmp #$0A
    bne ++
+   lda #$0A
    sta.l $7E625A
++  lda.l !c+!C_COM
    inc a
    sta.l $7E625B
    lda.l !c+!C_TIME
    sta.l $7E625C
    lda.l !c+!C_SUDDEN          ; $02 on, $04 which one at random
    tax
    lda.l T_SUDDEN,x
    ora.l !c+!C_MATCH           ; $01 teams
    sta.l !w0
    lda.l !c+!C_REVENGE         ; $08 the ones out throw bombs, $10 they come back
    tax
    lda.l T_REVENGE,x
    ora.l !w0
    sta.l !w0
    lda.l !c+!C_SHUFFLE
    beq +
    lda #$20
+   ora.l !w0
    sta.l $7E625D
    lda #$00
    sta.l $7E625E
    ldx #$04
.seat:
    lda.l !c+!C_HANDICAP,x      ; hits a seat takes more
    sta.l $7E626E,x
    beq +
    lda #$01
    sta.l $7E625E
+   lda.l !c+!C_SEAT,x          ; 1 a player, 2 COM, 0 out
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !w0
    beq +
    lda.l !c+!C_MATCH
    beq +
    lda.l !c+!C_TEAM,x
    beq +
    lda #$80
+   ora.l !w0
    sta.l $7E6269,x
    dex
    bpl .seat
    lda #$74
    sta.l $7E1037
    plx
    rtl
T_SUDDEN:
    db $00,$02,$04
T_REVENGE:
    db $00,$08,$10

; ---- the items to hide (asm/stage_items.asm, M 8-bit, X 16-bit): bm_items first, then A = the next one's id, 0 = no more
bm_items:
    lda #$FF
    sta.l !ino
    lda #$00
    sta.l !ileft
    rtl
bm_item:
    phx
    rep #$20
-   lda.l !ino
    and.w #$00FF
    tax
    sep #$20
    lda.l !ileft
    bne .one
    txa
    inc a
    cmp #!NITEM
    bcs .none
    sta.l !ino
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !c+!C_ITEM,x
    sta.l !ileft
    rep #$20
    bra -
.one:
    dec a
    sta.l !ileft
    lda.l !T_ITEMS,x
    plx
    cmp #$00
    rtl
.none:
    plx
    lda #$00
    rtl

; ---- the character select (asm/picker.asm logic, X = the seat choosing, M/X 8-bit): a COM's character is chosen with 1P's pad,
; a seat out of the match takes the first one at once
bm_pads:
    lda.l !pk
    beq .out
    lda.l !c+!C_SEAT,x
    beq .out
    cmp #$01
    bne .off
    lda.l $000036
    sta.l $000036,x
    lda.l $00003B
    sta.l $00003B,x
    lda.l $000040
    sta.l $000040,x
    bra .out
.off:
    lda #$80
    sta.l $000036,x
    lda #$00
    sta.l $000040,x
.out:
    rtl

; ---- what opens the stages (Unity's BattleStageUnlocks) --------------------
bs_check:                       ; the save, made new when it is not ours (M/X 8-bit; A, X lost)
    lda.l !BS
    cmp #$42
    bne .new
    lda.l !BS+1
    cmp #$57
    bne .new
    jsr bs_sum
    cmp.l !BS+8
    beq bs_ok
.new:
    lda #$42
    sta.l !BS
    lda #$57
    sta.l !BS+1
    lda #$00
    ldx #$05
-   sta.l !BS+2,x
    dex
    bpl -
bs_seal:
    jsr bs_sum
    sta.l !BS+8
bs_ok:
    rts
bs_sum:
    lda #$5A
    ldx #$05
-   eor.l !BS+2,x
    dex
    bpl -
    rts

; A = a stage (0-23), + 24 = the campaign's: its bit. A, X, Y lost
s_bit:
    pha
    lsr #3
    tax
    pla
    and #$07
    tay
    lda.l !BS+2,x
-   dey
    bmi +
    lsr a
    bra -
+   and #$01
    rts
s_set:
    pha
    lsr #3
    tax
    pla
    and #$07
    tay
    lda #$01
-   dey
    bmi +
    asl a
    bra -
+   ora.l !BS+2,x
    sta.l !BS+2,x
    jmp bs_seal

; carry set: the stage A is open. M/X 8-bit, X / Y kept
is_open:
    cmp #10
    bcs +
.yes0:
    sec
    rts
+   cmp #24
    bcs .yes0
    phx
    phy
    pha
    jsr bs_check
    lda $01,s
    jsr s_bit                   ; (won: open for good)
    bne .yes
    lda $01,s
    tax
    lda.l .how-10,x
    beq .campaign
    cmp #$0A
    beq .ten
    cmp #$0C
    beq .two
    pha                         ; so many stages won
    lda #$00
    pha
    lda #23
-   pha
    jsr s_bit
    clc
    adc $02,s
    sta $02,s
    pla
    dec a
    bpl -
    pla
    cmp $01,s                   ; (carry: enough)
    pla
    bra .out
.campaign:
    lda $01,s
    clc
    adc #24
    jsr s_bit
    bne .yes
    bra .no
.ten:
    lda #9
    jsr s_bit
    bne .yes
    bra .no
.two:
    lda #6
    jsr s_bit
    beq .no
    lda #8
    jsr s_bit
    bne .yes
.no:
    clc
    bra .out
.yes:
    sec
.out:
    pla
    ply
    plx
    rts
.how:                           ; stages 11-24: $0A the 10th won, $0C the 7th and the 9th, 0 the campaign, n stages won
    db $0A,$0C,$01,$00,$00,$02,$03,$00,$00,$00,$00,$00,$00,$05

; !BM_OPENS (asm/achievements.asm; M/X 8-bit): A (16 bits) = bit n: stage 11 + n is open. X, Y lost; M, X 8-bit after
opens:
    lda #$00
    pha
    pha
    lda #23
-   pha
    jsr is_open                 ; (carry: open)
    lda $02,s
    rol a
    sta $02,s
    lda $03,s
    rol a
    sta $03,s
    pla
    dec a
    cmp #10
    bcs -
    pla
    xba
    pla
    xba
    rtl

; $15, the score board (mode 5) once somebody has won the match ($7E:35C2 = the seat, or the team): a stage of Unity's won by a
; player, not a COM. Then SB5's scene (its script goes on there)
won:                            ; (JSL, M/X 8-bit)
    phx
    phy
    lda.l !AR+8
    cmp #$B6
    beq .out
    lda.l !AR
    cmp #24
    bcs .out
    lda.l $7E35C2
    cmp #$05
    bcs .out
    tax
    lda.l !c+!C_MATCH
    beq .single
    txa
    sta.l !w1
    ldx #$04
-   lda.l !c+!C_TEAM,x
    cmp.l !w1
    bne +
    lda.l !c+!C_SEAT,x
    beq .yes
+   dex
    bpl -
    bra .out
.single:
    lda.l !c+!C_SEAT,x
    bne .out
.yes:
    jsr bs_check
    lda.l !AR
    jsr s_set
.out:
    ply
    plx
    rtl

; a stage of the campaign cleared (asm/modes.asm clear): A = its mode. X / Y kept
passed:
    phx
    phy
    ldx #$0E
-   cmp.l .list,x
    beq +
    dex
    dex
    bpl -
    bra .out
+   lda.l .list+1,x
    pha
    jsr bs_check
    pla
    clc
    adc #24
    jsr s_set
.out:
    ply
    plx
    rtl
.list:                          ; 2-1, 2-5, 2-2, 3-2 to 3-6: mode, the stage it opens
    db $1C,13,$25,14,$23,17,$2C,18,$2D,19,$2E,20,$2F,21,$30,22

end:
print "SYM won ", hex(won)
print "SYM bw_vec ", hex(bw_vec)
print "SYM end ", hex(end)
