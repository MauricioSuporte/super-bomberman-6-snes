; Battle Mode's menus (tools/sb6/features/battle_menu.py has the overview and makes every table).
; Script op FF 1A FB n (pick_op): $10 set-up in forced blank, $11 the menus until they leave ($1037: 1 the title, 2 the
; character select, 3 the battle), $12 back from the character select, $13 BATTLE START blinks (sleeps), $14 the choices go
; to SB5's battle. bm_nmi (from pick_nmi) sends one piece a frame, only what changed.
; Layers: BG2 Unity's screen, BG1 the stages' miniatures, BG3 the texts; maps built in $7F.
asar 1.90
hirom
!c      = !CFG          ; the choices (features/battle_menu.py C_*)
!on     = !BMW+$00      ; $B6 = the menus are up
!scr    = !BMW+$01      ; screen
!cur    = !BMW+$02      ; row
!dirty  = !BMW+$03      ; to send: 1 BG3 map, 2 BG1 map, 4 miniatures, 8 / $10 BG2's two maps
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
!own    = !BMW+$1C      ; the creator's stage whose miniature is made
!ACT    = $7FF000       ; $C5 = the stage creator (asm/modes.asm op .item)
!save   = !CFG+$30      ; $12-$1B of the direct page while drawing
!BS     = $307FA0       ; battery: "BW", the stages won (24 bits), opened by the campaign (24 bits), a check
!n0     = !BMW+$16      ; the NMI's
!TXT    = $D000         ; BG3 map ($7F)
!MAP1   = $D800         ; BG1 map

org !BMENU
    jml bm_op
    jml bm_nmi
    jml bm_items
    jml bm_item
    jml bm_pads
    jml hand_over
    jml passed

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
+   cmp #$15
    bne +
    jmp won
+   jmp hand_over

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
    lda.w #!GFX_BANK            ; tiles + font, then the 20 maps
    ldx.w #!GFX_SRC
    ldy.w #!GFX_DST
    jsl !UNPACK
    rep #$30
    lda.w #$0000
    sta.l $002116
    lda.w #!GFX_DST
    sta.l $004362
    lda.w #!GFX_TILES
    jsr vram
    lda.w #$3000
    sta.l $002116
    lda.w #!GFX_DST+!GFX_TILES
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
    lda.w #!MAP_BANK
    ldx.w #!MAP_SRC
    ldy.w #!MAP_DST
    jsl !UNPACK
    rep #$30
    ldx.w #$0000                ; colors: CGRAM 0-63 and SB5's shadow
    sep #$20
    lda #$00
    sta.l $002121
-   lda.l !T_COLORS,x
    sta.l $002122
    sta.l $7E2910,x
    inx
    cpx.w #128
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
    jsl !CR_SCR                 ; the creator's shelf, a stage of it that is gone
    lda #$B6
    sta.l !on
    lda #30
    sta.l !swap
    lda #$00
    sta.l !pic
    sta.l !cnt+1
    jsr bg_dirty
    jsr draw
    ply
    plx
    plb
    plp
    rtl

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
    lda.l !swap                 ; Unity's two pictures
    dec a
    sta.l !swap
    bne +
    lda #30
    sta.l !swap
    lda.l !pic
    eor #$01
    sta.l !pic
    asl #2
    ora #$40
    sta.l $7E0369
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
    ldx #$04
    lda #$00
-   ora.l $000036,x
    dex
    bpl -
    sta.l !keys
    ldx #$04
    lda #$00
-   ora.l $00003B,x
    dex
    bpl -
    sta.l !dirs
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
    lda.b #!DATA>>16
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
    jsr bg_dirty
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
    jsr bg_dirty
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
bg_dirty:
    lda.l !dirty
    ora #$18
    sta.l !dirty
    rts

draw:
    phb
    php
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
    beq .novalue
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
    ldy.w #!T_OFF
+   lda $01,s
    clc
    adc.w #2*!VALUE_X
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
    sep #$20
    lda.l !dirty
    ora #$03
    sta.l !dirty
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

; the stage select: the stage's miniature, its neighbours cut by the screen's sides (the carousel) or its 5 layouts
stage_view:
    lda.l !c+!C_STAGE
    sta.l !w1
    ldy #$00                    ; the middle
    jsr mini
    lda.l !var
    bne .layouts
    lda #$02
    jsl !CR_NEAR
    sta.l !w1
    ldy #$01
    jsr mini
    lda #$01
    jsl !CR_NEAR
    sta.l !w1
    ldy #$02
    jsr mini
    bra .name
.layouts:
    rep #$10
    ldx.w #$0000
    ldy.w #$0000
-   phx
    phy
    rep #$20
    lda.l !T_LAYOUTS,x          ; string
    tay
    lda.l !T_LAYOUTS+2,x        ; cell
    tax
    sep #$20
    lda $01,s
    cmp.l !c+!C_LAYOUT
    bne +
    rep #$20
    lda.w #!ARROW
    sta.l $7F0000+!TXT-2,x
    sep #$20
    lda #!A_SEL
    bra ++
+   lda #!A_VALUE
++  jsr text
    ply
    plx
    inx
    inx
    inx
    inx
    iny
    cpy.w #$0005
    bcc -
.name:
    rep #$30
    lda.l !c+!C_STAGE
    and.w #$00FF
    asl a
    asl a
    tax
    lda.l !T_NAMES,x            ; string, cell
    tay
    lda.l !T_NAMES+2,x
    tax
    sep #$20
    lda #!A_SEL
    jsr text
    lda.l !dirty
    ora #$04
    sta.l !dirty
    sep #$10
    lda.l !c+!C_STAGE
    jsr is_open
    bcs ++
    rep #$30
    lda.l !c+!C_STAGE           ; a closed one: what opens it
    and.w #$00FF
    asl a
    asl a
    tax
    lda.l !T_LOCK-40,x
    tay
    lda.l !T_LOCK-38,x
    tax
    sep #$20
    lda #!A_VALUE
    jsr text
    sep #$10
    rts
++  lda.l !c+!C_STAGE           ; one of the creator's: what it is for
    cmp #24
    bcc +
    jsl !CR_KIND
    rep #$30
    and.w #$00FF
    asl a
    asl a
    tax
    lda.l !T_KNAMES,x
    tay
    lda.l !T_KNAMES+2,x
    tax
    sep #$20
    lda #!A_VALUE
    jsr text
    sep #$10
+   rts

; the miniature of stage !w1 in place Y (0 middle, 1 left, 2 right): its tiles / colors for the NMI, its map. M/X 8-bit
; ($12-$1B are on the stack here: SB5's NMI writes the pads to the direct page's $19-$1C)
mini:
    phd
    rep #$20
    tsc
    sec
    sbc.w #$0020
    tcs
    tcd
    sep #$20
    jsr .draw
    rep #$20
    tsc
    clc
    adc.w #$0020
    tcs
    sep #$20
    pld
    rts
.draw:
    phb
    tya
    sta.l !w2
    lda.l !w1
    sta.l !own                  ; (0, or the creator's stage it is)
    jsl !CR_THEME
    sta.l !w1
    cpx #$00
    bne +
    lda #$00
    sta.l !own
+   rep #$30
    lda.l !w1                   ; its layouts, opened at $7F:1000
    and.w #$00FF
    asl a
    tax
    lda.l !AT_SRC,x
    pha
    txa
    lsr a
    tax
    lda.l !AT_BANK,x
    and.w #$00FF
    plx
    ldy.w #$1000
    jsl !UNPACK
    sep #$20
    lda.l !own
    beq +
    jsl !CR_FILL
+   rep #$30
    lda.l !w1                   ; tiles and colors: !MINI bytes a stage
    and.w #$00FF
    sta $12
    asl #3
    sec
    sbc $12                     ; * 7
    asl #5                      ; * 224
    clc
    adc.w #!T_MINI&$FFFF
    tax
    lda.l !w2
    and.w #$00FF
    sta $12
    asl #3
    sec
    sbc $12
    asl #5
    clc
    adc.w #!MINIBUF
    tay
    lda.w #223
    phb
    mvn $7F,!T_MINI>>16
    plb
    lda.l !w2                   ; (SB5's CGRAM shadow too: its fades send it again)
    and.w #$00FF
    asl #5
    tax
    tya
    sec
    sbc.w #32
    tay
    lda.w #16
    sta $12
    sep #$20
    lda #$7F
    pha
    plb
    rep #$20
-   lda $0000,y
    sta.l $7E2910+128,x
    iny
    iny
    inx
    inx
    dec $12
    bne -
    lda.w #$1D10                ; the layout: the chosen one in the middle, the first at the sides
    sta $12
    lda.l !w2
    and.w #$00FF
    bne .laid
    lda.l !own
    and.w #$00FF
    bne .laid
    lda.l !c+!C_LAYOUT
    and.w #$00FF
    tax
    lda $12
-   dex
    bmi +
    clc
    adc.w #149
    bra -
+   sta $12
.laid:
    lda.l !w2                   ; attributes: palette 4 + place, first tile 1 + 6 * place
    and.w #$00FF
    asl a
    tax
    lda.l !T_MATTR,x
    sta.l !w3
    lda.l !T_MAT,x              ; its corner (signed column in the low byte, line in the high one)
    sta $14
    ldy $12
    lda.w #$0000                ; line
    sta $16
.line:
    lda.w #$0000                ; column
    sta $18
.col:
    lda $16                     ; the border
    beq .border
    cmp.w #12
    beq .border
    lda $18
    beq .border
    cmp.w #14
    beq .border
    lda $0000,y
    iny
    and.w #$00FF
    tax
    lda.l !T_KIND,x
    and.w #$00FF
    bra .put
.border:
    lda.w #$0004
.put:
    clc
    adc.l !w3
    pha
    lda $14                     ; the column on the screen
    and.w #$00FF
    cmp.w #$0080
    bcc +
    ora.w #$FF00
+   clc
    adc $18
    sec                         ; (inside the window: columns 2-29)
    sbc.w #$0002
    cmp.w #$001C
    bcs .cut
    adc.w #$0002
    asl a
    sta $1A
    lda $15
    and.w #$00FF
    clc
    adc $16
    xba
    lsr #2
    clc
    adc $1A
    tax
    pla
    sta.l $7F0000+!MAP1,x
    bra .on
.cut:
    pla
.on:
    inc $18
    lda $18
    cmp.w #15
    bcc .col
    inc $16
    lda $16
    cmp.w #13
    bcc .line
    lda.l !w2
    and.w #$00FF
    bne .done
    ldx.w #$0000                ; the starts (middle only)
.start:
    lda $0000,y
    and.w #$00FF
    phx
    pha
    and.w #$000F
    clc
    adc $14
    and.w #$00FF
    asl a
    sta $1A
    pla
    lsr #4
    sta $16
    lda $15
    and.w #$00FF
    clc
    adc $16
    xba
    lsr #2
    clc
    adc $1A
    tax
    lda.l !w3
    clc
    adc.w #$0005
    sta.l $7F0000+!MAP1,x
    plx
    iny
    inx
    cpx.w #$0005
    bcc .start
.done:
    sep #$30
    plb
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
    lda.l !dirty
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
    bcc .out
    cmp.w #243
    bcs .out
    lda.l !dirty
    ldx.w #$0000
-   lsr a
    bcs +
    inx
    bra -
+   phx
    lda.l !dirty                ; that bit off
    sep #$20
    lda.l T_BITS,x
    eor #$FF
    and.l !dirty
    sta.l !dirty
    rep #$20
    pla
    asl #3
    tax
    cpx.w #2*8
    beq .minis
    lda.l T_SEND,x
    sta $002116
    lda.l T_SEND+2,x
    cpx.w #3*8
    bcc +
    sta.l !n0                   ; BG2: the screen's picture
    lda.l !scr
    and.w #$00FF
    asl a
    tay
    lda.l !n0
-   dey
    bmi +
    clc
    adc.w #$0700
    bra -
+   sta $004302
    lda.w #$0700
    jsr nvram
.out:
    rep #$30
    plb
    ply
    plx
    sep #$20
    pla
    plp
    rtl
.minis:
    ldx.w #$0000
-   lda.l T_MSEND,x
    sta $002116
    lda.l T_MSEND+2,x
    sta $004302
    lda.w #192
    jsr nvram
    lda.l T_MSEND+2,x
    clc
    adc.w #192
    sta $004302
    lda.w #32
    sta $004305
    sep #$20
    lda.l T_MSEND+4,x
    sta $002121
    stz $4300
    lda #$22
    sta $4301
    lda #$01
    sta $420B
    rep #$20
    txa
    clc
    adc.w #6
    tax
    cpx.w #18
    bcc -
    bra .out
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
T_BITS:
    db 1,2,4,8,16
T_SEND:                         ; VRAM word, source; BG2: the picture's first map
    dw $4C00,!TXT,0,0
    dw $4800,!MAP1,0,0
    dw 0,0,0,0
    dw $4000,!MAP_DST,0,0
    dw $4400,!MAP_DST+$700,0,0
T_MSEND:                        ; tiles, source, CGRAM color, a miniature
    dw $2010,!MINIBUF,64
    dw $2010+16*6,!MINIBUF+224,80
    dw $2010+16*12,!MINIBUF+448,96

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
    lda.b #!DATA>>16
    pha
    plb
    lda #$B6
    sta.l !on
    rep #$10
    ldy.w #!T_START
    lda.l !cnt+1
    and #$10
    beq ++
    ldy.w #!T_START_OFF
++  ldx.w #64*!START_Y+2*!START_X
    lda #!A_VALUE
    jsr text
    sep #$10
    lda.l !dirty
    ora #$01
    sta.l !dirty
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

; $15, the score board (mode 5) once somebody has won the match ($7E:35C2 = the seat, or the team): a stage of Unity's won by a
; player, not a COM. Then SB5's scene (its script goes on there)
won:
    rep #$20
    lda.w #!SCENE
    sta $0A
    sep #$20
    lda.b #!SCENE>>16
    sta $0C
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
print "SYM end ", hex(end)
