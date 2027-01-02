; Battle Mode's HUD (tools/sb6/features/battle_hud.py has the overview and builds the tables).
;
; * bh_pre, bh_load (JSL at $C5:117C, a round's HUD, M/X 8, DB any): the slots (!VIS: each seat in the battle from left to right)
;   before SB5 makes the head objects ($C5:1264, each with its own tiles 2 * slot); after them the panel tiles (a set a team color), the map, the
;   clock, the colors; !BON = $A5: the IRQ shows our rows.
; * bh_head (JSL at $C5:129B): a head object's tiles and place.
; * bh_tick (from asm/battle_round.asm br_pads, every frame of a battle, M/X 8): one seat a frame: its portrait and its 9 items
;   against what is shown; the colors when a palette load put SB5's back.
; * bh_clock (JSL at $C5:0C3E, every second): the clock.
; State: $7F:FB40-$7F:FBAB (the Normal Game HUD's, asm/hud.asm), $7F:EC00-$7F:EC7F a head being made.

asar 1.90
hirom
org !ORG

!BON  = $7FFB41         ; $A5 shown
!N    = $7FFB42         ; slots
!NT5  = $7FFB43         ; (N - 2) * 5
!TURN = $7FFB44
!VIS  = $7FFB45         ; 5: a seat's slot, $FF none
!EXPR = $7FFB4A         ; 5: the expression shown
!SETS = $7FFB4F         ; $01 teams
!CACHE = $7FFB50        ; 5 x 9 codes shown
!REC  = $7FFB80         ; 9 codes
!T0   = $7FFB8A
!T1   = $7FFB8C
!T2   = $7FFB8E
!T3   = $7FFB90
!SEAT = $7FFB92
!SLOT = $7FFB93
!SET  = $7FFB94         ; (word) first tile of the seat's set
!VR   = $7FFB96         ; (word)
!LEN  = $7FFB98         ; (word)
!SRC  = $7FFB9A         ; (long)
!CNT  = $7FFB9E         ; (word)
!INKW = $7FFBA0
!INKD = $7FFBA1
!PHASE = $7FFBA2
!BUF  = $7FEC00

bh_pre:
    php
    rep #$30
    phx
    phy
    phb
    pea $7E7E
    plb
    plb
    sep #$30
    lda #$00
    sta.l !N
    sta.l !TURN
    sta.l !SETS
    ldx #$00                    ; the slots
.seat:
    lda #$FF
    sta.l !VIS,x
    sta.l !EXPR,x
    lda.w $17FA,x
    bmi +
    lda.l !N
    sta.l !VIS,x
    inc a
    sta.l !N
+   inx
    cpx #$05
    bcc .seat
    lda.l !N
    cmp #$02
    bcs +
    lda #$02
+   sec
    sbc #$02
    sta.l !T0
    asl a
    asl a
    clc
    adc.l !T0
    sta.l !NT5
    ldx #$2C
    lda #$FF
-   sta.l !CACHE,x
    dex
    bpl -
    lda.w $625D
    and #$01
    sta.l !SETS
    rep #$30
    plb
    ply
    plx
    plp
    rtl

bh_load:
    php
    rep #$30
    phx
    phy
    phb
    pea $7E7E
    plb
    plb
    ; the tiles: as they are, then (teams) with each team's color for the green ones
    rep #$30
    lda.w #!TILE0*16
    sta.l !VR
    lda.w #!GFX&$FFFF
    sta.l !SRC
    lda.w #!GFX>>16
    sta.l !SRC+2
    lda.w #!NT*32
    jsr send
    lda.l !SETS
    and.w #$0001
    beq +
    lda.w #0
    jsr recolor
    lda.w #1
    jsr recolor
+   lda.w #$5000                ; the clock's (BG3)
    sta.l !VR
    lda.w #!GFX3&$FFFF
    sta.l !SRC
    lda.w #!GFX3>>16
    sta.l !SRC+2
    lda.w #!GFX3N
    jsr send
    jsr map
    jsr colors
    sep #$30
    jsr clock
    lda #$A5
    sta.l !BON
    ldx #$04                    ; every seat now
-   phx
    txa
    sta.l !SEAT
    jsr seat
    plx
    dex
    bpl -
    rep #$30
    plb
    ply
    plx
    plp
    rtl

; A = team 0 / 1: the panel's tiles again with its color, after the sets before it; M/X 16
recolor:
    sta.l !T3
    tax
    lda.l teamc,x
    and.w #$00FF
    sta.l !T2                   ; the entry
    lda.l !T3
    inc a
    tax
    lda.w #!TILE0*16
-   clc
    adc.w #!NT*16
    dex
    bne -
    sta.l !VR
    lda.w #0
    sta.l !CNT                  ; tile's offset
.tile:
    jsr open32
    lda.l !CNT
    tax
    lda.w #8
    sta.l !T1
.row:
    lda.l !GFX,x
    ora.l !GFX+16,x
    xba
    eor.w #$FFFF
    and.l !GFX,x
    and.l !GFX+16,x
    and.w #$00FF                ; the row's green pixels (entry 5: planes 0 and 2, not 1 or 3)
    sta.l !T0
    lda.l !T2
    jsr planes
    sta.w $8000,y
    lda.l !GFX,x
    eor.l !T0                   ; (plane 0 off there, plane 1 is)
    ora.w $8000,y
    sta.w $8000,y
    lda.l !T2
    lsr a
    lsr a
    jsr planes
    sta.w $8010,y
    lda.l !GFX+16,x
    eor.l !T0
    ora.w $8010,y
    sta.w $8010,y
    inx
    inx
    iny
    iny
    lda.l !T1
    dec a
    sta.l !T1
    beq +
    jmp .row
+   jsr close
    lda.l !VR
    clc
    adc.w #16
    sta.l !VR
    lda.l !CNT
    clc
    adc.w #32
    sta.l !CNT
    cmp.w #!NT*32
    bcs +
    jmp .tile
+   rts

; A = color bits 0-1: -> the mask !T0 in the low / high byte where they are set
planes:
    lsr a
    bcc .no0
    lsr a
    bcc .low
    lda.l !T0
    xba
    ora.l !T0
    rts
.low:
    lda.l !T0
    rts
.no0:
    lsr a
    bcc .none
    lda.l !T0
    xba
    rts
.none:
    lda.w #0
    rts

; an entry of 32 bytes for VRAM !VR in SB5's queue: Y = its data's offset (from $8000); `close` once they are written (the NMI
; may come meanwhile); M/X 16
open32:
    lda.w #32
open:                           ; A = bytes
    sta.l !LEN
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.l !LEN
    sta.w $8002,y
    lda.l !VR
    sta.w $8004,y
    tya
    clc
    adc.w #6
    tay
    rts
close:
    lda.w $0357
    clc
    adc.w #6
    adc.l !LEN
    and.w #$3FFF
    sta.w $0357
    rts

; A = bytes from !SRC (long) to VRAM !VR, in entries of up to 256; M/X 16, DB $7E
send:
    sta.l !CNT
.next:
    lda.l !CNT
    cmp.w #$0100
    bcc +
    lda.w #$0100
+   jsr open
    phd
    sep #$20
    lda.l !SRC+2
    pha
    rep #$20
    lda.l !SRC
    pha
    tsc                         ; (the pointer on the stack)
    inc a
    tcd
    tyx
    lda.l !LEN
    lsr a
    sta.l !T1
    ldy.w #0
-   lda [$00],y
    sta.l $7E8000,x
    inx
    inx
    iny
    iny
    lda.l !T1
    dec a
    sta.l !T1
    bne -
    pla
    sep #$20
    pla
    rep #$20
    pld
    jsr close
    lda.l !SRC
    clc
    adc.l !LEN
    sta.l !SRC
    lda.l !LEN
    lsr a
    clc
    adc.l !VR
    sta.l !VR
    lda.l !CNT
    sec
    sbc.l !LEN
    sta.l !CNT
    bne .next
    rts

; the panel's 3 rows, each slot's columns in its team's set; M/X 16
map:
    lda.w #$3C00
    sta.l !VR
    lda.w #192
    jsr open
    lda.l !N                    ; (N - 2) * 192
    and.w #$00FF
    cmp.w #2
    bcs +
    lda.w #2
+   sec
    sbc.w #2
    pha
    asl a                       ; * 64 + * 128
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l !T0
    asl a
    clc
    adc.l !T0
    tax                         ; map
    pla
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l !T3                   ; * 32: the columns' slots
    lda.w #96
    sta.l !T1
    lda.w #0
    sta.l !T2                   ; column
.cell:
    phx
    lda.l !T2
    clc
    adc.l !T3
    tax
    lda.l slotof,x
    and.w #$00FF
    jsr slotset
    plx
    lda.l !MAPS,x
    clc
    adc.l !SET
    ora.w #$2000
    sta.w $8000,y
    inx
    inx
    iny
    iny
    lda.l !T2
    inc a
    and.w #$001F
    sta.l !T2
    lda.l !T1
    dec a
    sta.l !T1
    bne .cell
    jmp close

; A = slot: !SET = its tiles' first; M/X 16, keeps Y
slotset:
    sta.l !T0
    lda.w #!TILE0
    sta.l !SET
    lda.l !SETS
    and.w #$0001
    beq .out
    sep #$20                    ; its seat
    ldx.w #4
-   lda.l !VIS,x
    cmp.l !T0
    beq +
    dex
    bpl -
    bra .none
+   lda.w $6269,x               ; (bit 7: the other team)
    rep #$20
    bmi +
    lda.w #!TILE0+!NT
    bra ++
+   lda.w #!TILE0+!NT+!NT
++  sta.l !SET
.out:
    rts
.none:
    rep #$20
    rts

colors:                         ; the HUD's entries in the CGRAM copy, sent by SB5's NMI
    php
    rep #$30
    ldx.w #!PALN-2
-   lda.l pali,x
    phx
    pha
    lda.l palv,x
    plx
    sta.w $2910,x
    plx
    dex
    dex
    bpl -
    sep #$20
    lda #$01
    sta.w $0351
    plp
    rts

; $C5:129B, `LDA $C21470,X : PLX : JSL $C011EC` (M/X 8; X = character, Y = the head's object, $8D = seat): its tiles are its own
bh_head:
    ldx $8D
    jsr slot_of
    asl a
    clc
    adc $073F,y
    sta $073F,y
    lda $0740,y
    adc #$00
    sta $0740,y
    jsr slot_of
    clc
    adc.l !NT5
    tax
    lda.l hx,x
    sta $1D36
    lda #$14
    jsl $C011EC
    rtl
slot_of:                        ; X = seat -> A = its slot; the seats before it that play
    phx
    lda #$00
    sta.l !T0
-   dex
    bmi +
    lda.l $7E17FA,x
    bmi -
    lda.l !T0
    inc a
    sta.l !T0
    bra -
+   plx
    lda.l !T0
    rts

; every frame of a battle; M/X 8
bh_tick:
    lda.l !BON
    cmp #$A5
    bne .out
    phb
    lda #$7E
    pha
    plb
    lda.l !TURN
    inc a
    cmp #$05
    bcc +
    lda #$00
+   sta.l !TURN
    sta.l !SEAT
    bne +
    lda.w $2910+14              ; (the yellow)
    cmp.b #!YLO
    beq +
    jsr colors
+   jsr seat
    plb
.out:
    rtl

; seat !SEAT: M/X 8, DB $7E
seat:
    lda.l !SEAT
    tax
    lda.l !VIS,x
    bpl +
    rts
+   sta.l !SLOT
    jsr face
    lda.l !SEAT
    tax
    jsr record
    ; its record against the one shown
    lda.l !SEAT
    asl a
    asl a
    asl a
    clc
    adc.l !SEAT
    tax
    ldy #$00
    lda #$00
    sta.l !T0
    phb
    lda #$7F
    pha
    plb
-   lda.w !REC&$FFFF,y
    cmp.w !CACHE&$FFFF,x
    beq +
    sta.w !CACHE&$FFFF,x
    lda #$01
    sta.w !T0&$FFFF
+   inx
    iny
    cpy #$09
    bcc -
    plb
    lda.l !T0
    bne items
    rts

; the 3 x 3 words of slot !SLOT
items:
    lda.l !SLOT
    clc
    adc.l !NT5
    tax
    lda.l sx,x
    rep #$30
    and.w #$00FF
    ora.w #$3C00
    sta.l !VR
    lda.l !SLOT
    and.w #$00FF
    jsr slotset
    lda.w #0
    sta.l !T2                   ; cell
.row:
    lda.w #6
    jsr open
    lda.w #3
    sta.l !T1
.cell:
    lda.l !T2
    tax
    lda.l !REC,x
    and.w #$00FF
    asl a
    sta.l !T0
    lda.l cellat,x
    and.w #$00FF
    clc
    adc.l !T0
    tax
    lda.l cellw,x
    clc
    adc.l !SET
    ora.w #$2000
    sta.w $8000,y
    iny
    iny
    lda.l !T2
    inc a
    sta.l !T2
    lda.l !T1
    dec a
    sta.l !T1
    bne .cell
    jsr close
    lda.l !VR
    clc
    adc.w #32
    sta.l !VR
    lda.l !T2
    cmp.w #9
    bcc .row
    sep #$30
    rts

; seat X's codes: 0 none; row 2 = bombs, fire (10 = full), speed, the last code of each = out; M/X 8
record:
    phx
    ldx #$08
    lda #$00
-   sta.l !REC,x
    dex
    bpl -
    plx
    lda.w $17FA,x
    bmi .dead
    lda.w $15A2,x
    bpl .in
.dead:
    lda #$05                    ; (row 1's last codes: no strip under them)
    sta.l !REC+3
    lda #$02
    sta.l !REC+4
    lda #$0A
    sta.l !REC+5
    sta.l !REC+6
    sta.l !REC+8
    inc a
    sta.l !REC+7
    rts
.in:
    lda.w $4ED5,x
    sta.l !T0
    and #$02                    ; kick, else bomb pass
    beq +
    lda #$01
    bra ++
+   lda.w $167A,x
    and #$40
    bne +
    lda #$02
++  sta.l !REC
+   lda.l !T0
    and #$08
    beq +
    lda #$01
    sta.l !REC+1
+   lda.l !T0
    and #$04
    beq +
    lda #$01
    sta.l !REC+2
+   ldy #$01                    ; the bomb: remote, pierce, search, magnet
    lda.l !T0
    bit #$01
    bne .bomb
    iny
    bit #$10
    bne .bomb
    iny
    bit #$40
    bne .bomb
    iny
    bit #$20
    bne .bomb
    ldy #$00
.bomb:
    tya
    sta.l !REC+3
    lda.w $167A,x
    and #$20
    bne +
    lda #$01
    sta.l !REC+4
+   lda.w $1662,x
    bpl +
    lda #$00
+   cmp #$0A
    bcc +
    lda #$09
+   sta.l !REC+5
    lda.w $4EBD,x
    cmp #$0A
    bcc +
    lda #$09
+   sta.l !REC+6
    lda.w $17CA,x
    cmp #$08
    bcc +
    lda #$0A
+   sta.l !REC+7
    lda.w $15EA,x               ; speed: as asm/hud.asm build_rec
    xba
    lda.w $15D2,x
    rep #$20
    cmp.w #$00E0
    bcs +
    lda.w #$00E0
+   sec
    sbc.w #$00C0
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    cmp.w #10
    bcc +
    lda.w #9
+   sep #$20
    sta.l !REC+8
    rts

; the seat's portrait: its expression, drawn with the matches won when it changed; M/X 8
face:
    lda.l !SEAT
    tax
    lda #$01
    sta.l !T0
    lda.w $17FA,x
    bmi .got
    tay
    lda.w $15A2,x
    bmi .got
    lda #$00
    sta.l !T0
    lda.w $079F,y
    cmp #$21                    ; cornered
    bne +
    lda #$03
    sta.l !T0
+   cmp #$20                    ; the winner's
    bne .got
    lda #$04
    sta.l !T0
.got:
    lda.l !T0
    cmp.l !EXPR,x
    bne +
    rts
+   sta.l !EXPR,x
    jsr inks
    lda.l !SEAT
    tax
    lda.w $16C2,x               ; the character's heads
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
    lda.l !T0
    xba
    lda #$00
    rep #$30
    lsr a                       ; * 128
    clc
    adc.l !SRC
    sta.l !SRC
    phd
    sep #$20
    lda.l !SRC+2
    pha
    rep #$20
    lda.l !SRC
    pha
    tsc
    inc a
    tcd
    ldy.w #126
    ldx.w #126
-   lda [$00],y
    sta.l !BUF,x
    dex
    dex
    dey
    dey
    bpl -
    pla
    sep #$20
    pla
    pld
    lda.l !SEAT                 ; the matches won: the seat's, or its team's
    rep #$20
    and.w #$00FF
    tax
    lda.w #0
    sep #$20
    lda.l !SETS
    beq +
    lda.w $6269,x
    asl a
    lda #$00
    rol a
    tax
+   lda.w $35BD,x
    cmp #$0A
    bcc +
    lda #$09
+   rep #$20
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    tax                         ; its masks (8 white, 8 dark)
    ldy.w #0
    sep #$20
    phb
    lda #$7F
    pha
    plb
.line:
    lda.l digits,x
    ora.l digits+8,x
    eor #$FF
    sta.w !T1&$FFFF
    lda.l digits,x
    sta.w !T2&$FFFF
    lda.l digits+8,x
    sta.w !T3&$FFFF
    lda.w !INKW&$FFFF           ; planes 0-3
    sta.w !T0&$FFFF
    lda.w !INKD&$FFFF
    sta.w !T0+1&$FFFF
    jsr plane
    ora.w !BUF+96&$FFFF,y
    sta.w !BUF+96&$FFFF,y
    iny
    jsr plane
    ora.w !BUF+96&$FFFF,y
    sta.w !BUF+96&$FFFF,y
    rep #$20
    tya
    clc
    adc.w #15
    tay
    sep #$20
    jsr plane
    ora.w !BUF+96&$FFFF,y
    sta.w !BUF+96&$FFFF,y
    iny
    jsr plane
    ora.w !BUF+96&$FFFF,y
    sta.w !BUF+96&$FFFF,y
    rep #$20
    tya
    sec
    sbc.w #15
    tay
    sep #$20
    inx
    cpy.w #16
    bcc .line
    plb
    rep #$20
    lda.l !SEAT                 ; its object's tiles
    and.w #$00FF
    tax
    lda.w $35C5,x
    and.w #$00FF
    tax
    lda.w $073F,x
    and.w #$01FF
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #$6000
    sta.l !VR
    lda.w #!BUF&$FFFF
    sta.l !SRC
    lda.w #$007F
    sta.l !SRC+2
    lda.w #64
    jsr send
    lda.l !VR
    clc
    adc.w #$00E0                ; (the row of tiles under it)
    sta.l !VR
    lda.w #64
    jsr send
    sep #$30
    rts

; the number's white and black: the lightest and the darkest color of the seat's palette; M/X 8
inks:
    lda.w $35C5,x
    tax
    lda.w $06DF,x               ; its OBJ palette
    and #$07
    asl a
    asl a
    asl a
    asl a
    asl a
    rep #$30
    and.w #$00E0
    ora.w #$0100
    tax
    lda.w #0
    sta.l !T1                   ; the lightest so far
    dec a
    sta.l !T2                   ; the darkest
    lda.w #1
    sta.l !CNT
.color:
    inx
    inx
    lda.w $2910,x
    and.w #$001F
    sta.l !T3
    lda.w $2910,x
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    pha
    and.w #$001F
    clc
    adc.l !T3
    sta.l !T3
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    and.w #$001F
    clc
    adc.l !T3
    cmp.l !T1
    bcc +
    sta.l !T1
    pha
    sep #$20
    lda.l !CNT
    sta.l !INKW
    rep #$20
    pla
+   cmp.l !T2
    bcs +
    sta.l !T2
    sep #$20
    lda.l !CNT
    sta.l !INKD
    rep #$20
+   lda.l !CNT
    inc a
    sta.l !CNT
    cmp.w #16
    bcc .color
    sep #$30
    rts

; a plane's byte: the digit's pixels off the head's (kept in the buffer), its inks' bits; !T0 / !T0+1 shift right; M 8, X 16, DB $7F
plane:
    lda.w !BUF+96&$FFFF,y
    and.w !T1&$FFFF
    sta.w !BUF+96&$FFFF,y
    stz.w !PHASE&$FFFF
    lsr.w !T0&$FFFF
    bcc +
    lda.w !T2&$FFFF
    sta.w !PHASE&$FFFF
+   lsr.w !T0+1&$FFFF
    bcc +
    lda.w !T3&$FFFF
    ora.w !PHASE&$FFFF
    sta.w !PHASE&$FFFF
+   lda.w !PHASE&$FFFF
    rts

; $C5:0C3E: SB5's clock print
bh_clock:
    php
    rep #$30
    phx
    phy
    phb
    sep #$30
    lda #$7E
    pha
    plb
    jsr clock
    rep #$30
    plb
    ply
    plx
    plp
    rtl

; the tab: 6 cells in BG3's rows 3 and 4; M/X 8, DB $7E. Symbols: 0 / 1 the sides, 2-11 the digits, 12 / 13 the colon / none, 14-15 no limit
clock:
    lda #$00
    sta.l !REC
    lda #$01
    sta.l !REC+5
    lda.w $625C                 ; no time limit
    cmp #$05
    bcs .none
    lda.w $0E1E
    cmp #$0A
    bcs .none
    adc #$02
    sta.l !REC+1
    ldx #$02
    lda.w $0E1D
    cmp #$3C
    bcc +
    lda #$00
+   pha
-   cmp #$0A
    bcc +
    sbc #$0A
    inx
    bra -
+   adc #$02
    sta.l !REC+4
    txa
    sta.l !REC+3
    pla
    lsr a
    lda #$0C
    bcc +
    inc a
+   sta.l !REC+2
    bra .draw
.none:
    lda #$0D
    sta.l !REC+1
    sta.l !REC+4
    inc a
    sta.l !REC+2
    inc a
    sta.l !REC+3
.draw:
    rep #$30
    lda.w #$406D
    sta.l !VR
    lda.w #1
    jsr .line
    lda.w #$408D
    sta.l !VR
    lda.w #2
    jsr .line
    sep #$30
    rts
.line:
    sta.l !T0
    lda.w #12
    jsr open
    ldx.w #0
-   lda.l !REC,x
    and.w #$00FF
    asl a
    clc
    adc.l !T0
    ora.w #$2400                ; palette 1, over the sprites
    sta.w $8000,y
    iny
    iny
    inx
    cpx.w #6
    bcc -
    jmp close

; stage IRQ of a battle, line 0 ($C0:F140, D = $2100, M/X 8): the HUD lines' scrolls
bh_irq:
    lda.l !BON
    cmp #$A5
    bne .stock
    lda #$C8                    ; BG3: rows nobody writes
    sta $12
    stz $12
    lda #$FF                    ; BG2 255: the map's second half from line 1
    sta $10
    stz $10
    lda #$03                    ; 3 pixels (the slots' place)
    sta $0F
    stz $0F
-   lda #$FC
    sta $0E
    stz $0E
    rtl
.stock:
    lda #$FC
    sta $12
    lda #$FF
    sta $12
    stz $10
    lda #$01
    sta $10
    bra -

slotof: db !SLOTOF
cellat: db !CELLAT
cellw:  dw !CELLW
sx:     db !SX
hx:     db !HX
digits: db !DIGITS
headlo: dw !HEADLO
headbk: db !HEADBK
charat: db !CHARAT
pali:   dw !PALI
palv:   dw !PALV
teamc:  db !TEAMC

end:
print "SYM end ", hex(end)
print "SYM bh_load ", hex(bh_load)
print "SYM bh_pre ", hex(bh_pre)
print "SYM bh_head ", hex(bh_head)
print "SYM bh_tick ", hex(bh_tick)
print "SYM bh_clock ", hex(bh_clock)
print "SYM bh_irq ", hex(bh_irq)
