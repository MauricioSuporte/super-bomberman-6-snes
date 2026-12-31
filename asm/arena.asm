; Arenas (tools/sb6/features/arena.py): one stage of the engine draws every battle stage of SB6 Unity.
; !AR (docs/FREE_SPACE.md): +0 stage - 1, +1 its layout (0-4), +4 scratch (word), +6 the mode whose mechanisms run (0 none).
; The stage's blob (packed, features/unpack.py) opened at !BLOB while it loads:
;   metatiles (8 bytes an id), !BLOB+$800 collisions (a byte an id), !T_WAY / !T_BIT / !T_EFF (a byte an id), !GHEAD, !LAYOUTS 5 layouts of !LSIZE bytes:
;   143 cells (metatile ids), 5 starts (y * 16 + x), the soft blocks.
asar 1.90
hirom
!GMODE  = !AR+6
!OVR    = !AR+8                 ; $B6 = the carrier stage (1-2) is played in a made room (the stage creator)
!CAST   = !AR+9                 ; its enemies (T_CASTS)
!ROOMN  = !AR+$A                ; (word) which room (features/arena_rooms.py)
!FLIP   = !AR+$C                ; 1 left-right, 2 up-down
!FOES   = !AR+$D                ; how many enemies
!SPN    = !AR+$E                ; enemies made so far
!SONGK  = !AR+$F                ; the battle's song: $D0-$D3 SB2's and SB3's (sb1_music.STAGES), $D4 / $D5 SB5's
!RBUF   = !BLOB+$3000           ; ($7F) 8 rooms opened
!RH     = $7F0000+!BLOB+$2100   ; the room's head
!G      = $7F0000+!BLOB+$2000
!T_WAY  = !BLOB+$900            ; ($1BB2: the cell's way / arrow)
!T_BIT  = !BLOB+$A00            ; ($1152: bits set)
!T_COL  = !BLOB+$B00            ; ($1052: bits set once the soft blocks are in)
!T_EFF  = !BLOB+$C00            ; what it does (E_*)
!GHEAD  = !BLOB+$D00            ; +0 $0F64 (0, 1 belts, 2 arrows), +1 G_* flags, +2 the first bomb from the sky (s / 2)
!LAYOUTS = !BLOB+$D10
org !ARENA
    jml ar_arc
    jml ar_pal
    jml ar_theme
    jml ar_grid
    jml ar_op
    jml ar_soft
    jml gm_nmi
    jml ar_new
    jml ar_foe
    jml $000000                 ; (free)
    jml ar_open
    jml ar_cart
    jml ar_ride
    jml ar_stop
    jml ar_left
    jml ar_rope
    jml ar_oam
; the tractors' / the snow's tiles: set 8's entries of the ids $40 / $41 (asm/world1.asm arc_entry), the words of their colors
; ($3F / $40: asm/bombers.asm)
    db !TRACENTRY
    db !SNOWENTRY
    dw trac_pal,snow_pal
trac_pal:
    dw !TRACCOLORS
snow_pal:
    dw !SNOWCOLORS

; asm/world1.asm arc_entry, id !ARID of set 4 (M/X 8-bit, Y = id - 1): [$C6] + 8 * (id - 1) = the theme's entry. M 16-bit out
ar_arc:
    lda.b #!T_ARC>>16
    sta $C8
    rep #$20
    lda.l !AR
    and.w #$00FF
    asl #3
    clc
    adc.w #(!T_ARC-8*(!ARID-1))&$FFFF
    sta $C6
    rtl

; asm/bombers.asm pal_lookup, the same id (M 8-bit): $A8 / $AA + 2 * (id - 1) = the word of its colors. M/X 16-bit out
ar_pal:
    lda.b #!T_PAL>>16
    sta $AA
    rep #$20
    lda.l !AR
    and.w #$00FF
    asl a
    clc
    adc.w #(!T_PAL-2*(!ARID-1))&$FFFF
    sta $A8
    rep #$30
    rtl

; asm/world2.asm w2_theme, theme !ARTHEME (M/X 16-bit): opens the blob; $99-$9B its metatiles, $9C-$9E its collisions
ar_theme:
    phx
    phy
    jsr open
    lda.w #!BLOB
    sta $99
    lda.w #!BLOB+$800
    sta $9C
    sep #$20
    lda #$00                    ; (no mechanism runs until ar_op 1)
    sta.l !GMODE
    lda #$7F
    sta $9B
    sta $9E
    rep #$20
    ply
    plx
    rtl

ar_open:                        ; the same for the stage creator (asm/creator.asm)
    jsr open
    rtl

open:                           ; the stage's blob into $7F. M/X 16-bit in and out; A, X, Y lost
    lda.l !AR
    and.w #$00FF
    asl a
    tax
    lda.l !T_SRC,x
    pha
    txa
    lsr a
    tax
    lda.l !T_BANK,x
    and.w #$00FF
    plx
    ldy.w #!BLOB
    jsl !UNPACK
    rep #$30
    lda.l !OVR
    and.w #$00FF
    cmp.w #$00B6
    beq room
    rts

; a made room in place of the stage's first layout (M/X 16-bit): its block opened, its head at !RH, its cells turned (!FLIP)
room:
    lda.l !ROOMN
    cmp.w #$FF00
    bcc .made
    phb                         ; a stage of the creator (asm/creator.asm): its page in battery RAM as the first room of a block
    and.w #$00FF
    xba
    clc
    adc.w #$6500
    tax
    ldy.w #!RBUF
    lda.w #165
    mvn $7F,$30
    lda.w #$0000
    jmp .opened
.made:
    lsr #3
    asl a
    tax
    lda.l !T_RSRC,x
    pha
    txa
    lsr a
    tax
    lda.l !T_RBANK,x
    and.w #$00FF
    plx
    ldy.w #!RBUF
    jsl !UNPACK
    rep #$30
    phb
    lda.l !ROOMN
    and.w #$0007
.opened:
    pea $7F7F
    plb
    plb
    xba
    lsr a
    sta.l !G                    ; (x 128)
    lsr #2
    clc
    adc.l !G
    adc.w #!RBUF                ; + x 32
    tax
    ldy.w #$0000
-   lda.w $0000,x
    sta.w !BLOB+$2100,y
    inx
    inx
    iny
    iny
    cpy.w #$0010
    bcc -
    sep #$20
    lda.w !BLOB+$2103
    sta.w !GHEAD
    lda.w !BLOB+$2104
    sta.w !GHEAD+1
    lda.w !BLOB+$2105
    sta.w !GHEAD+2
    ldy.w #!LAYOUTS             ; the cells, turned: from the row / the end of the row
    lda.l !FLIP
    bit #$02
    beq +
    rep #$20
    txa
    clc
    adc.w #13*10
    tax
    sep #$20
+   lda #11
    sta.w !BLOB+$2110
.row:
    phx
    lda.l !FLIP
    lsr a
    bcc +
    rep #$20
    txa
    clc
    adc.w #12
    tax
    sep #$20
+   lda #13
    sta.w !BLOB+$2111
.cell:
    lda.w $0000,x
    jsr turn
    sta.w $0000,y
    iny
    lda.l !FLIP
    lsr a
    bcs +
    inx
    bra ++
+   dex
++  dec.w !BLOB+$2111
    bne .cell
    plx
    rep #$20
    lda.l !FLIP
    and.w #$0002
    beq +
    txa
    sec
    sbc.w #13
    bra ++
+   txa
    clc
    adc.w #13
++  tax
    sep #$20
    dec.w !BLOB+$2110
    bne .row
    ldx.w #$0000
-   lda.l .starts,x
    sta.w $0000,y
    iny
    inx
    cpx.w #$0005
    bcc -
    lda.w !BLOB+$2106
    sta.w $0000,y
    lda.l !ROOMN+1              ; (the creator's: its own starts, after its cells)
    cmp #$FF
    bne ++
    ldx.w #$0004
-   lda.w !RBUF+159,x
    sta.w !LAYOUTS+143,x
    dex
    bpl -
++  ldx.w #$0005                ; its enemies' places
-   lda.w !BLOB+$2107,x
    jsr spot
    sta.w !BLOB+$2107,x
    dex
    bpl -
    plb
    rep #$30
    rts
.starts:
    db $11,$1D,$B1,$BD,$67

turn:                           ; an id turned as !FLIP says (M 8, X 16; X kept)
    phx
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !FLIP
    lsr a
    bcc +
    lda.l !T_LR,x
    bra ++
+   txa
++  pha
    lda.l !FLIP
    bit #$02
    beq +
    lda #$00
    xba
    pla
    tax
    lda.l !T_UD,x
    plx
    rts
+   pla
    plx
    rts

spot:                           ; a cell (y * 16 + x) turned
    pha
    lda.l !FLIP
    lsr a
    bcc +
    lda $01,s
    and #$F0
    sta.w !BLOB+$2112
    lda $01,s
    and #$0F
    eor #$FF
    sec
    adc #14
    ora.w !BLOB+$2112
    sta $01,s
+   lda.l !FLIP
    bit #$02
    beq +
    lda $01,s
    and #$0F
    sta.w !BLOB+$2112
    lda $01,s
    and #$F0
    eor #$FF
    sec
    adc #$C0
    ora.w !BLOB+$2112
    sta $01,s
+   pla
    rts

; a new room (JSL, M/X 8-bit): !AR+4 = a seed (word), A = how many enemies, X = how many of the casts may come (hardest last).
; Never the theme just played.
ar_new:
    phb
    phk
    plb
    sta.l !FOES
    phx
    lda.l !AR
    pha
.shape:
    rep #$30
    jsr rnd
    jsr rnd
    and.w #$01FF
    cmp.w #!ROOMS
    bcc +
    sbc.w #!ROOMS
+   sta.l !ROOMN
    sta.l !G+2
    asl a
    adc.l !G+2
    sta.l !G+8                  ; its themes' bits
    jsr rnd
    sep #$30
    and #$03
    sta.l !FLIP
    lda.l !AR+5
    and #$1F
    cmp #24
    bcc +
    sbc #24
+   sta.l !AR
    lda #30                     ; (tries: then the same theme again)
    sta.l !SPN
.theme:
    lda.l !AR
    clc
    adc #7                      ; (all 24 in turn, no neighbour favoured)
    cmp #24
    bcc +
    sbc #24
+   sta.l !AR
    lda.l !SPN
    dec a
    bne +++
    bra .bit
+++
    sta.l !SPN
    lda.l !AR
    cmp $01,s
    beq .theme
.bit:
    lda.l !AR
    lsr #3
    rep #$30
    and.w #$0003
    clc
    adc.l !G+8
    tax
    sep #$20
    lda.l !T_RMASK,x
    sta.l !G+4
    rep #$20
    lda.l !AR
    and.w #$0007
    tax
    sep #$20
    lda.l .bits,x
    and.l !G+4
    sep #$30
    bne +
    jmp .theme
+   pla
    rep #$30
    jsr rnd
    sep #$30
    lda.l !AR+5
    sta.l !CAST
    plx
    txa                         ; the cast: one of the first X, the easier half no more once there are 8
    lsr a
    cmp #$04
    bcs +
    lda #$00
+   pha
    txa
    sec
    sbc $01,s
    tax
-   txa
    cmp.l !CAST
    beq +
    bcs .set
+   sta.l !G+4
    lda.l !CAST
    sec
    sbc.l !G+4
    sta.l !CAST
    bra -
.set:
    pla
    clc
    adc.l !CAST
    sta.l !CAST
    lda #$00
    sta.l !SPN
    sta.l !AR+1
    lda #$B6
    sta.l !OVR
    plb
    rtl
.bits:
    db $01,$02,$04,$08,$10,$20,$40,$80

rnd:                            ; !AR+4 = the next number (M 16-bit)
    lda.l !AR+4
    xba
    and.w #$FF00
    clc
    adc.l !AR+4
    sta.l !G+6
    asl a
    asl a
    adc.l !G+6
    adc.w #$3619
    sta.l !AR+4
    rts

; an enemy of the carrier stage about to be made (asm/coop.asm e4_spawn, A = its type, M/X 8-bit): the room's own instead
; (its place too, $1D28 / $1D2A). Carry set: none
ar_foe:
    pha
    lda.l $7E1031
    cmp #$74
    bne +
    jmp .castle
+   lda.l !OVR
    cmp #$B6
    bne .stock
    lda.l $7E1031
    cmp #!CARRIER
    bne .stock
    lda.l !SPN
    cmp.l !FOES
    bcc +
    pla
    sec
    rtl
+   phx
    phy
    tax
    inc a
    sta.l !SPN
    lda.l !RH+7,x
    pha
    and #$0F
    sta.l $7E1D28
    pla
    lsr #4
    sta.l $7E1D2A
    txa
    sta.l !G+4
    lda.l !CAST
    asl #3
    ora.l !G+4
    tax
    lda.l !T_CASTS,x
    ply
    plx
    sta $01,s
.stock:
    pla
    clc
    rtl
.castle:                        ; a battle stage: only the last one has enemies (4 of T_FOES: cell, type)
    lda.l !AR
    cmp #$17
    bne .none
    phx
    lda.l !AR+1
    asl #2
    clc
    adc.l !SPN
    asl a
    tax
    lda.l !SPN
    inc a
    and #$03
    sta.l !SPN
    lda.l !T_FOES,x
    pha
    and #$0F
    sta.l $7E1D28
    pla
    lsr #4
    sta.l $7E1D2A
    lda.l !T_FOES+1,x
    plx
    cmp #$00
    beq .none
    sta $01,s
    pla
    clc
    rtl
.none:
    pla
    sec
    rtl

layout:                         ; A = the layout's address in the bank $7F. M/X 16-bit; X lost
    lda.l !AR+1
    and.w #$00FF
    tax
    lda.w #!LAYOUTS
-   dex
    bmi +
    clc
    adc.w #!LSIZE
    bra -
+   rts

; asm/modes.asm room, the field's map about to be drawn (M/X 8-bit): $7E:2500 = the border and the layout's cells;
; the ground under a wall gets its shadow (ids + 4 / + 5: arena.py FOOT ...).
ar_grid:
    php
    phb
    rep #$30
    phx
    phy
    jsr layout
    tay                         ; Y = the layout
    sep #$20
    lda #$7F
    pha
    plb
    ldx.w #$0000
-   lda.l !T_BORDER,x
    sta.l $7E2500,x
    inx
    cpx.w #208
    bcc -
    ldx.w #$0011
.cell:
    lda $0000,y
    iny
    sta.l $7E2500,x
    cmp #!GROUND
    beq .ground
    cmp #!KEPT
    bne .next
    jsr .above
    bcc .next
    adc #!KEPT+1-!FOOT-1        ; (carry set)
    bra .set
.ground:
    jsr .above
    bcc .next
.set:
    sta.l $7E2500,x
.next:
    inx
    txa
    and #$0F
    cmp #14
    bcc .cell
    inx
    inx
    inx
    cpx.w #$00C0
    bcc .cell
    rep #$30
    ply
    plx
    plb
    plp
    rtl
.above:                         ; carry set, A = the shadow id if the cell over X is a wall
    lda.l $7E2500-16,x
    cmp #!WALL
    beq +
    cmp #!WALL2
    beq ++
    clc
    rts
+   lda #!FOOT
    sec
    rts
++  lda #!FOOT2
    sec
    rts

; FF 1A EF n (pick_op: M/X 8-bit, [$0A] = n): 0 the soft blocks to scatter ($0E1F), 1 the seats' starts. The stage's
; scripts run 01 (opens the blob), 02 (its map), 04 (the starts: the map is drawn, no unpacking here).
ar_op:
    lda [$0A]
    pha
    rep #$20
    inc $0A
    sep #$20
    pla
    bne +
    brl .soft
+   cmp #$01
    bne +
    brl .starts
; the carrier stage's scripts: 2 (its type 01) opens the room, 3 (type 02) the theme's script instead of its own,
; 4 (type 0E, the start) its mechanisms
+   cmp #$05
    beq .song
    cmp #$06
    bne +
    brl .play
+   pha
    lda.l !OVR
    cmp #$B6
    bne .own
    lda.l $7E1031
    cmp #!CARRIER
    bne .own
    pla
    cmp #$03
    beq .theme
    bcs .begin
    lda #$00
    sta.l !SPN
    phx
    phy
    rep #$30
    jsr open
    sep #$30
    ply
    plx
    rtl
.own:
    pla
    rtl
; 5 (the arenas' type 01): the song the players asked for (0 = any), loaded; 6 (type 07): played
.song:
    lda.l !CFG
    cmp #$B6
    beq +
    lda #$D4                    ; (no Battle menu before it)
    bra .set
+   lda.l !CFG+!C_MUSIC
    bne ++
    lda.l $000069               ; (when the players got here)
    and #$07
    cmp #$06
    bcc +
    sbc #$06
+   inc a
++  clc
    adc #$CF
.set:
    sta.l !SONGK
    lda #$00
    bra .go
.play:
    lda #$18
.go:                            ; A = 0 / 24 -> the script of S_SONG that does it
    phx
    pha
    lda.l !SONGK
    sec
    sbc #$D3
    bcs +
    lda #$00
+   asl a
    asl a
    asl a
    clc
    adc $01,s
    clc
    adc.b #!S_SONG
    sta $0A
    lda.b #!S_SONG>>8
    adc #$00
    sta $0B
    lda.b #!S_SONG>>16
    sta $0C
    pla
    plx
    rtl
.theme:
    rep #$20
    lda.w #!SCRIPT2
    sta $0A
    sep #$20
    lda.b #!SCRIPT2>>16
    sta $0C
    rtl
.begin:
    jmp gm_start
.soft:
    phx
    phy
    rep #$30
    jsr open
    jsr layout
    tax
    sep #$20
    lda.l $7F0000+143+5,x
    sep #$10
    sta $0E1F
    ply
    plx
    rtl
.starts:
    phx
    ldx #$00
.seat:
    phx
    rep #$30
    jsr layout
    sta.l !AR+4
    lda $01,s
    and.w #$00FF
    clc
    adc.l !AR+4
    tax
    sep #$20
    lda.l $7F0000+143,x
    sep #$10
    pha
    and #$0F
    sta $1D28
    pla
    lsr #4
    sta $1D2A
    lda $01,s
    jsl $C42A69
    plx
    inx
    cpx #$05
    bcc .seat
    plx
    jmp gm_start

; $C5:0171 (asm/coop.asm c5_reserve, M/X 8-bit), the cells round the starts just reserved: SB5's scatter never ends if $0E1F is
; more than the cells left ($7E:2700 & $F0 = 0)
ar_soft:
    lda.l $7E1031
    cmp #$74
    beq +
    cmp #!CARRIER
    bne .out
    lda.l !OVR
    cmp #$B6
    bne .out
    lda.l !RH+6
    sta.l $7E0E1F
+
    phx
    phy
    ldx #$00
    ldy #$00
-   lda.l $7E2700,x
    bit #$F0
    bne +
    iny
+   inx
    bne -
    tya
    cmp.l $7E0E1F
    bcs +
    sta.l $7E0E1F
+   ply
    plx
.out:
    rtl

; the scatter's end ($C5:01AD: PLA / STA $0E1F, the number asked for): in an arena / a made room the soft blocks really there (items are
; hidden in $0E1F of them: more than there are = SB5 looks for one forever)
ar_left:                        ; (JSL; the number asked for is under the return address)
    lda.l $7E1031
    cmp #$74
    beq +
    cmp #!CARRIER
    bne .asked
    lda.l !OVR
    cmp #$B6
    bne .asked
+   ldy #$00
    ldx #$00
-   lda.l $7E2400,x
    cmp #$02
    bne +
    iny
+   inx
    bne -
    tya
    sta $04,s
.asked:
    lda $04,s
    sta.l $7E0E1F
    lda $03,s
    sta $04,s
    lda $02,s
    sta $03,s
    lda $01,s
    sta $02,s
    pla
    rtl

; ---- the mechanisms ---------------------------------------------------------
; A mechanism = metatile ids (features/arena.py PIECES) whose bytes in !T_WAY / !T_BIT / !T_COL feed SB5's own engine (belts,
; arrows, springs) and whose !T_EFF byte is served here. State after the blob ($7F, free while a stage runs):
!GN     = !G+$00                ; cells with an effect
!GI     = !G+$01                ; next one looked at for a flame
!GPAL   = !G+$02                ; 1 = the 8 colors at !GCOL to send (NMI)
!GDIR   = !G+$03                ; belts: 0 as drawn, 1 reversed
!GFAST  = !G+$04                ; belts: 1 fast
!GSTEP  = !G+$05                ; belts: picture (0-4)
!GWAIT  = !G+$06                ; belts: frames to the next one
!GPOW   = !G+$07                ; powder: frames it burns on
!GDARK  = !G+$08                ; lights: 1 dark
!GSH    = !G+$09                ; shocks: 0 waiting, 1 warning, 2 on
!GSHT   = !G+$0A                ; (word) frames of it left
!GSKY   = !G+$0C                ; (word) frames to the next bomb from the sky
!GSLOT  = !G+$0E                ; power ground: the bomb looked at
!GLAST  = !G+$10                ; 5: the seats' cells last frame
!GMN    = !G+$0F                ; machines (volcanoes, boilers, pyramids: up to 4)
!GLEN   = !G+$15                ; the boiler's fuse: its cells (!GPATH)
!GRI    = !G+$16                ; mushrooms: the next cell looked at
!GRS    = !G+$F8                ; the rails: the station's cell, its ways, frames a ride still counts, 1 = the button waits for its end,
                                ; the tunnel cell the cart came out of
!GT     = !G+$18                ; scratch, 8 bytes
!GCOL   = !G+$20                ; 8 colors: BG palette 7, entries 1-8
!GCELL  = !G+$40                ; the cells, up to 80
!GLIT   = !G+$90                ; 1 = burning since the last look
!GM     = !G+$E0                ; 8 bytes a machine: +0 kind (0 volcano, 1 boiler, 2 pyramid), +1 its middle cell, +2 state, +3 worm: its
                                ; cell, +4 (word) frames to its next step, +6 the metatile under the worm
!GPATH  = $7F3200               ; the fuse, cell by cell (32)
!GROW   = $7F3300               ; a byte a cell: 0 never a soft block, $FF one stands there, else looks until it grows back

gm_start:                       ; (from ar_op 1, M/X 8-bit, the map drawn, the soft blocks in)
    phx
    phy
    phb
    lda #$7E
    pha
    plb
    ldx #$1F
    lda #$00
-   sta.l !G,x
    dex
    bpl -
    ldx #$4F
-   sta.l !GLIT,x
    dex
    bpl -
    ldx #$1F
    lda #$00
-   sta.l !GM,x
    dex
    bpl -
    ldx #$04
    lda #$FF
-   sta.l !GLAST,x
    dex
    bpl -
    rep #$10
    ldx.w #$0010
.cell:
    phx
    lda $2500,x
    sta.l !GT
    lda #$00
    sta.l !GT+1
    rep #$20
    lda.l !GT
    tax
    sep #$20
    lda.l $7F0000+!T_EFF,x
    sta.l !GT+2
    lda.l $7F0000+!T_BIT,x
    sta.l !GT+3
    lda.l $7F0000+!T_COL,x
    sta.l !GT+4
    lda.l $7F0000+!T_WAY,x
    plx
    cmp #$00
    beq +
    sta $1BB2,x
+   lda $1152,x
    ora.l !GT+3
    sta $1152,x
    lda.l !GT+4
    beq +
    sta $1052,x
+   lda.l !GT+2
    beq .next
    cmp #!E_CELLS               ; (effects past it need no cell list)
    bcs .next
    phx
    txa
    pha
    rep #$20
    lda.l !GN
    and.w #$00FF
    tax
    sep #$20
    pla
    cpx.w #80
    bcs +
    sta.l !GCELL,x
    txa
    inc a
    sta.l !GN
+   plx
.next:
    inx
    cpx.w #$00C0
    bcc .cell
    sep #$10
    lda.l $7F0000+!GHEAD
    sta $0F64
    rep #$20
    lda.w #$2813
    sta $8F
    lda.w #!SHOCK_FIRST
    sta.l !GSHT
    lda.l $7F0000+!GHEAD+2
    and.w #$00FF
    asl #5
    sta.l !GSKY
    sep #$20
    ldx #$0F
-   lda.l gm_colors,x
    sta.l !GCOL,x
    dex
    bpl -
    lda.l $7F0000+!T_SHOCKC     ; (the shocks' color at rest: the floor's)
    sta.l !GCOL+14
    lda.l $7F0000+!T_SHOCKC+1
    sta.l !GCOL+15
    lda.l $7F0000+!GHEAD+1
    bit #!G_SPRINGS
    beq +
    jsl $C56164                 ; SB5's springs' task
    sep #$30
+   lda.l $7F0000+!GHEAD+1
    bit #!G_LIGHTS
    beq +
    lda #$01
    sta.l !GDARK
    jsl !W25DARK
    sep #$30
+   ldx #$1F
    lda #$00
-   sta.l !GM,x
    dex
    bpl -
    jsr gm_find
    jsr gm_rails
    jsr gm_traced
    lda $1031
    sta.l !GMODE
    plb
    ply
    plx
    lda.l $7F0000+!GHEAD+1
    beq +
    jsl $C020A1                 ; our task, every frame
    dl gm_task
    db $60
+   rtl

gm_colors:
    dw !BELT0,!BELT1,!BELT2,!BELT3,!BELT4,!POW0,!POW1,0

gm_task:
    php
    sep #$30
    phb
    lda #$7E
    pha
    plb
    lda $1031
    cmp.l !GMODE
    beq +
    jsl $C021CE                 ; (another stage: the task ends)
    bra .out
+   phx
    phy
    lda $AE
    pha
    jsr gm_flames
    jsr gm_seats
    jsr gm_rope
    jsr gm_tractors
    jsr gm_snow
    jsr gm_powder
    jsr gm_belts
    jsr gm_shock
    jsr gm_sky
    jsr gm_ground
    jsr gm_machines
    jsr gm_grow
    jsr gm_switch
    pla
    sta $AE
    ply
    plx
.out:
    plb
    plp
    rtl

; 8 of the listed cells a frame: a flame that comes onto one works it once
gm_flames:
    lda.l !GN
    bne +
    rts
+   lda #$08
    sta.l !GT+7
.look:
    lda.l !GI
    tax
    lda.l !GCELL,x
    tay
    lda $1052,y
    and #$07
    beq .off
    lda.l !GLIT,x
    bne .step
    lda #$01
    sta.l !GLIT,x
    phx
    sty $AE
    jsr gm_eff
    jsr gm_lit
    plx
    bra .step
.off:
    sta.l !GLIT,x
.step:
    inx
    txa
    cmp.l !GN
    bcc +
    lda #$00
+   sta.l !GI
    lda.l !GT+7
    dec a
    sta.l !GT+7
    bne .look
    rts

gm_sfx:                         ; A = a sound of group 2 (SB5's request reads its registers through DB). A, X, Y lost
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
    rts

gm_eff:                         ; A = what the cell Y does (its id's !T_EFF); X lost
    lda $2500,y
    tax
    lda.l $7F0000+!T_EFF,x
    rts

gm_lit:                         ; a flame on the cell $AE, its effect in A
    cmp #!E_POWDER
    bne +
    lda.l !GLEN                 ; (a boiler's fuse burns when the boiler wants)
    bne .no
    lda.l !GPOW
    bne .no
    lda #!POWDER
    sta.l !GPOW
.no:
    rts
+   cmp #!E_SPIN
    bne +
    ldx $AE                     ; a turning arrow: a quarter clockwise
    lda $2500,x
    sec
    sbc #!P_SPIN
    inc a
    and #$03
    clc
    adc #!P_SPIN
    jmp gm_put
+   cmp #!E_MAGNET
    bne +
    ldx $AE
    lda $2500,x
    sec
    sbc #!P_MAGNET
    inc a
    and #$03
    clc
    adc #!P_MAGNET
    jmp gm_put
+   cmp #!E_LIGHT
    beq .light
    cmp #!E_DYN
    beq .dynamite
    cmp #!E_PUSH
    beq gm_slide
    rts
.light:
    lda.l !GDARK
    eor #$01
    sta.l !GDARK
    beq +
    jsl !W25DARK
    lda #!P_LIGHT+1
    bra ++
+   jsl !W25LIT
    lda #!P_LIGHT
++  sep #$30                    ; every switch shows the room's light
    sta.l !GT
    lda.l !GN
    tax
-   dex
    cpx #$FF
    beq .no
    lda.l !GCELL,x
    sta $AE
    phx
    lda.l !GT
    jsr gm_put
    plx
    bra -
.dynamite:
    ldx $AE
    stz $1052,x
    lda #!GROUND
    jsr gm_put
    lda #!DYNFIRE
    jmp gm_bomb

; a push block (from gm_lit, its place in the list saved over the return address): a cell away from the fire
gm_slide:
    ldx #$0C
.way:
    phx
    lda $AE
    sec
    sbc.l gm_ways,x
    tay
    lda $1052,y
    and #$07
    beq .no
    lda $AE
    clc
    adc.l gm_ways,x
    tay
    lda $1052,y
    bne .no
    lda $1152,y
    and #$38
    bne .no
    lda $2500,y
    cmp #!GROUND
    beq .go
    cmp #!KEPT
    beq .go
.no:
    plx
    dex
    dex
    dex
    dex
    bpl .way
    rts
.go:
    plx
    phy
    ldx $AE
    stz $1052,x
    lda #!GROUND
    jsr gm_put
    pla
    sta $AE
    tax
    lda #!WALLED
    sta $1052,x
    lda $03,s
    tax
    lda $AE
    sta.l !GCELL,x
    lda #!P_PUSH
    jmp gm_put

; the cell $AE becomes the metatile A (its way too). A, X, Y lost
gm_put:
    pha
    tax
    lda.l $7F0000+!T_WAY,x
    ldx $AE
    sta $1BB2,x
    pla
    sta $2400,x
    sta $2500,x
    pha
    lda $1B7C
    jsl $C007B8
    sep #$30
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    rts

; a bomb of nobody on the cell $AE, off at once, A = its range (SB5's allocator: poyo.asm's call)
gm_bomb:
    pha
    lda #$02
    sta $0EF6
    pla
gm_bomb2:                       ; ($0EF6 = its fuse)
    pha
    lda $AE
    sta $8A
    and #$0F
    sta $1D28
    lda $AE
    lsr #4
    sta $1D2A
    lda $8D
    pha
    lda $B2
    pha
    lda #!NOBODY
    sta $8D
    lda $03,s                   ; (the range)
    phb
    pha
    lda #$80
    pha
    plb
    pla
    jsl $C51A68
    sep #$30
    plb
    bcs +
    ldx #!NOBODY
    inc $1752,x
+   pla
    sta $B2
    pla
    sta $8D
    pla
    rts

; the seats: what they step onto
gm_seats:
    ldx #$04
.seat:
    lda $15A2,x
    bmi .skip
    lda $1782,x
    bit #$02
    beq +
.skip:
    jmp .next
+
    lda $16AA,x
    tay
    lda.l !GLAST,x
    sta.l !GT
    tya
    cmp.l !GT
    beq .still
    sta.l !GLAST,x
    phx
    sty $AE
    lda.l !GT
    cmp #$FF
    beq +
    tay
    jsr gm_eff
    cmp #!E_ICE
    bne +
    lda $AE
    pha
    lda.l !GT
    sta $AE
    jsr gm_crack
    pla
    sta $AE
+   ldy $AE
    jsr gm_eff
    plx
    cmp #!E_PORTAL
    bcc .next
    cmp #!E_PORTAL+3
    bcc .portal
    cmp #!E_REV
    beq .reverse
    cmp #!E_RAILB
    bne +
    lda.l !GRS+3
    eor #$01
    sta.l !GRS+3
    bra .click
+
    cmp #!E_FAST
    bne .next
    lda.l !GFAST
    eor #$01
    sta.l !GFAST
    bra .click
.reverse:
    lda.l !GDIR
    eor #$01
    sta.l !GDIR
    phx
    jsr gm_turn
    plx
.click:
    phx
    lda #!SFX_CLICK
    jsr gm_sfx
    plx
    bra .next
.still:
    lda.l !GFAST
    beq .next
    lda $1BB2,y
    and #$07
    beq .next
    phx
    jsr gm_push
    plx
.next:
    dex
    bmi +
    jmp .seat
+   rts
.portal:
    phx
    sta.l !GT
    jsr gm_exit
    plx
    bcs .next
    tya
    sta.l !GLAST,x
    phx
    jsr gm_move
    lda #!SFX_PORTAL
    jsr gm_sfx
    plx
    bra .next

; Y = the next portal of the kind !GT after the cell $AE, not taken (carry clear); carry set: none
gm_exit:
    lda.l !GN
    tax
-   dex                         ; X = this portal's place in the list
    bmi .none
    lda.l !GCELL,x
    cmp $AE
    bne -
    lda.l !GN
    sta.l !GT+1
.next:
    inx
    txa
    cmp.l !GN
    bcc +
    ldx #$00
+   lda.l !GT+1
    dec a
    sta.l !GT+1
    beq .none
    lda.l !GCELL,x
    tay
    phx
    jsr gm_eff
    plx
    cmp.l !GT
    bne .next
    lda $1052,y
    and #$F8
    bne .next
    clc
    rts
.none:
    sec
    rts

; the seat X at the middle of the cell Y
gm_move:
    tya
    sta $16AA,x
    and #$0F
    sta $1D28
    tya
    lsr #4
    sta $1D2A
    ldy $17FA,x
    jsl $C56C26
    sep #$30
    rts

; the fast belts: the seat X on the belt Y goes one more pixel its way every other frame, up to the cell's middle if the next
; one is taken
gm_push:
    lda $69
    lsr a
    bcs .out
    lda $1BB2,y
    and #$07
    asl a
    asl a
    sta.l !GT
    tya
    phx
    tyx
    lda.l !GT
    phx
    tax
    pla
    clc
    adc.l gm_ways-4,x           ; the next cell
    tay
    lda.l gm_ways-3,x
    sta.l !GT+1
    lda.l gm_ways-2,x
    sta.l !GT+2
    plx
    lda $1052,y
    and #$E8
    bne .out
    ldy $17FA,x
    lda.l !GT+1
    beq +
    bmi .left
    lda $055F,y
    inc a
    sta $055F,y
    bne .out
    lda $0560,y
    inc a
    sta $0560,y
    bra .out
.left:
    lda $055F,y
    sec
    sbc #$01
    sta $055F,y
    bcs .out
    lda $0560,y
    dec a
    sta $0560,y
    bra .out
+   lda $05BF,y
    clc
    adc.l !GT+2
    sta $05BF,y
.out:
    rts
gm_ways:                        ; way 1-4: the next cell, x, y (y: never past a page on the field)
    db $01,$01,$00,0
    db $10,$00,$01,0
    db $FF,$FF,$00,0
    db $F0,$00,$FF,0

; the floor that breaks: each time a seat leaves it, one picture further; the last is a hole (nobody walks there)
gm_crack:
    ldx $AE
    lda $1052,x
    and #$F8
    bne .out
    lda $2500,x
    cmp #!P_ICE+2
    bcs .out
    inc a
    pha
    cmp #!P_ICE+2
    bne +
    lda #$20
    sta $1052,x
+   pla
    jmp gm_put
.out:
    rts

; every belt the other way: right <-> left, down <-> up
gm_turn:
    ldx #$11
.cell:
    lda $2500,x
    cmp #!P_BELT
    bcc .next
    cmp #!P_BELT+12
    bcs .next
    phx
    tax
    lda.l !GDIR
    beq +
    lda.l gm_back-!P_BELT,x
    bra ++
+   lda.l $7F0000+!T_WAY,x
++  plx
    sta $1BB2,x
.next:
    inx
    cpx #$C0
    bcc .cell
    rts
gm_back:                        ; the ways reversed: right, up, left, down, then the corners (a turn sends to where it came from)
    db !BACK

gm_belts:
    lda.l $7F0000+!GHEAD+1
    bit #!G_BELTS
    beq .out
    lda.l !GWAIT
    beq +
    dec a
    sta.l !GWAIT
.out:
    rts
+   lda #!BELTSLOW
    pha
    lda.l !GFAST
    beq +
    pla
    lda #!BELTFAST
    pha
+   pla
    sta.l !GWAIT
    lda.l !GDIR
    bne +
    lda.l !GSTEP                ; as drawn: the pattern moves on, entry n shows color n - step
    dec a
    bpl ++
    lda #$04
    bra ++
+   lda.l !GSTEP
    inc a
    cmp #$05
    bcc ++
    lda #$00
++  sta.l !GSTEP
    asl a
    tay                         ; Y = the color of entry 1
    ldx #$00
-   phx
    tyx
    lda.l gm_colors,x
    xba
    lda.l gm_colors+1,x
    plx
    sta.l !GCOL+1,x
    xba
    sta.l !GCOL,x
    iny
    iny
    cpy #$0A
    bcc +
    ldy #$00
+   inx
    inx
    cpx #$0A
    bcc -
    lda #$01
    sta.l !GPAL
    rts

; Gin Gin Deathmatch's rope (Unity's BattleMode11ImpulseRopeController): a seat that pushes the field's edge for a quarter of a
; second stretches it (SB5's spring, $C4:4989: it teeters) and flies 8 cells to the other side. !GM = each seat's frames of
; pushing, +5 = the way it will fly, 0 = no rope (this stage has no machine)
!ROPE = 10
gm_rope:
    lda.l !AR
    cmp #!ROPE
    beq +
    rts
+   ldx #$04
.seat:
    lda $15A2,x
    and #$84
    bne .let
    lda $1782,x
    and #$02
    bne .let
    lda $16AA,x
    sta.l !GT
    ldy #$01                    ; the edge it stands at: its way out, the pad's bit
    and #$0F
    cmp #13
    beq .right
    cmp #1
    beq .left
.lines:
    lda.l !GT
    and #$F0
    cmp #$B0
    beq .down
    cmp #$10
    bne .let
    lda $31,x
    and #$0F
    cmp #$08
    bne .let
    lda #$02
    bra .push
.down:
    lda $31,x
    and #$0F
    cmp #$04
    bne .let
    lda #$04
    bra .push
.right:
    lda $31,x
    and #$0F
    cmp #$01
    bne .lines
    lda #$03
    bra .push
.left:
    lda $31,x
    and #$0F
    cmp #$02
    bne .lines
    lda #$01
.push:                          ; A = the way it will fly
    pha
    lda.l !GM,x
    inc a
    sta.l !GM,x
    cmp #15
    pla
    bcc .next
    sta.l !GM+5,x
    phx
    jsl $C44989
    sep #$30
    plx
    bcc .let
    lda #$00                    ; (it cannot now)
    sta.l !GM+5,x
.let:
    lda #$00
    sta.l !GM,x
.next:
    dex
    bmi .none
    jmp .seat
.none:
    rts

; Tractor Field (Unity's BattleMode17TractorController): two tractors come down the even columns, a cell a second, and push the
; bombs they meet before them (up to 11, given back to their owners); they hurt nobody. A route at !GM (8 bytes each): +0 its
; column, +1 its bombs, +2 / +3 its lower edge under the field's top (1/256, pixels), +4 frames to its start; !TOBJ the object
; whose tiles / colors they use, + 1 = 1
!TRACSTAGE = 16
!TOBJ   = !GM+$10
!SNOWSTAGE = 21
!SNEXT  = !GM+$14               ; 1/30 s to the next shot
!SNKIND = !GM+$12               ; 0 tractors, 1 snow
!TROW   = 24                    ; the screen's line of the field's top
gm_traced:                      ; (what they draw shows in a battle only: none in the Normal Game's made rooms)
    lda $1031
    cmp #$74
    beq +
    rts
+   lda.l !AR
    cmp #!TRACSTAGE
    beq +
    cmp #!SNOWSTAGE
    beq .snow
    rts
.snow:                          ; the snowballs' columns, the first rocket 5 s later
    lda.l !AR+1
    asl a
    tax
    lda.l .balls,x
    sta.l !GM
    lda.l .balls+1,x
    sta.l !GM+4
    lda #22
    sta.l !GM+3
    sta.l !GM+7
    lda #150
    sta.l !SNEXT
    lda.l !OVR                  ; (a stage of the creator: only the penguins it has)
    cmp #$B6
    bne ++
    lda #$00
    sta.l !GM
    sta.l !GM+4
++  lda #$01
    bra .obj
+   lda.l !OVR
    cmp #$B6
    bne +
    rts
+   lda.l !AR+1                 ; the first columns (Unity's, by layout)
    asl a
    tax
    lda.l .first,x
    sta.l !GM
    lda.l .first+1,x
    sta.l !GM+8
    lda #$01
    sta.l !GM+4
    lda #40
    sta.l !GM+12
    lda #$00
.obj:
    sta.l !SNKIND
    lda #$48                    ; the object that holds their tiles and colors (it draws nothing)
    jsl $C012C3
    sep #$30
    bcs .none
    tay
    sta.l !TOBJ
    lda #$07
    sta $04FF,y
    lda #$08
    sta $0AE7
    phy
    lda.l !SNKIND
    clc
    adc #$40
    jsl $C01F03
    sep #$30
    ply
    bcs .none
    lda #$FE
    sta $0348
    phy
    lda.l !SNKIND
    clc
    adc #$3F
    jsl $C01F23
    sep #$30
    ply
    bcs .none
    lda #$F0
    sta $05BF,y
    lda #$01
    sta.l !TOBJ+1
.none:
    rts
.first:
    db 3,11,5,9,1,13,3,9,5,11
.balls:
    db !SNOWBALLS

gm_tractors:
    lda.l !TOBJ+1
    beq +
    lda.l !SNKIND
    beq ++
+   rts
++  ldx #$08
.one:
    lda.l !GM+4,x
    beq .goes
    dec a
    sta.l !GM+4,x
    bra .next
.goes:
    lda.l !GM+2,x
    clc
    adc #$44                    ; 16 pixels a second
    sta.l !GM+2,x
    bcc .next
    lda.l !GM+3,x
    inc a
    sta.l !GM+3,x
    cmp #244
    bcc .collect
    jsr .again
    bra .next
.collect:
    lda.l !GM+1,x
    cmp #11
    bcs .next
    asl #4
    clc
    adc.l !GM+3,x               ; its front, the last bomb's lower edge
    bcs .next
    and #$F0
    cmp #$B0
    bcs .next
    adc #$10                    ; (the field's first row is 1)
    ora.l !GM,x
    sta $AE
    phx
    ldx #$13
-   lda $0E40,x
    beq +
    lda $0E7C,x
    cmp $AE
    bne +
    lda $0E90,x
    and #$E8                    ; (not one in somebody's hands or in the air: SB5's $C5:189E would leave it)
    beq .got
+   dex
    bpl -
    plx
    bra .next
.got:
    lda $AE
    jsl $C5189E                 ; SB5's: the bomb is gone, its owner can lay another
    sep #$30
    plx
    lda.l !GM+1,x
    inc a
    sta.l !GM+1,x
    bra .collect
.next:
    txa
    sec
    sbc #$08
    tax
    bcc +
    jmp .one
+   rts
.again:                         ; another column: neither this one nor the other's, up to 0.85 s later
    lda #$00
    sta.l !GM+1,x
    sta.l !GM+2,x
    sta.l !GM+3,x
    phx
    jsl $C01DC4
    sep #$30
    plx
    pha
    and #$1F
    clc
    adc #$01
    sta.l !GM+4,x
    pla
    lsr #5
-   cmp #$07
    bcc +
    lda #$00
+   asl a
    inc a                       ; 1, 3 ... 13
    cmp.l !GM
    beq +
    cmp.l !GM+8
    beq +
    sta.l !GM,x
    rts
+   lsr a
    inc a
    bra -

; Snow stage (Unity's StageHazards): snowballs over the upper wall that roll down their column (4 cells a second, over everything)
; once the soft block under them is gone and hurt whoever they meet; penguins that shoot a rocket every 3-5 s: up, a cross on
; the floor for 5 s, down, its fire on that cell. !GM / !GM+4 a ball: its column (0 none), 0 / 4 / 1 = a block under it / 2 rolls /
; 3 gone, y (1/256, pixels: its middle under the field's top + 32); !GM+8 / +$C a shot: from, onto (cells), its age (1/30 s, 0 none)
!SEND   = 210                   ; a shot's end
gm_snow:
    lda.l !AR
    cmp #!SNOWSTAGE
    bne ++
    lda $1031
    cmp #$74
    beq +
++  rts
+   ldx #$04
.ball:
    lda.l !GM,x
    beq +
    lda.l !GM+1,x
    cmp #$03
    bne ++
+   jmp .nextb
++  cmp #$02
    beq .rolls
    tay
    phx
    lda.l !GM,x
    tax
    lda $1062,x                 ; (the field's first row)
    plx
    cpy #$00
    bne .held
    and #$F0
    cmp #$30
    beq +
    lda.l !SNEXT                ; (the soft blocks are scattered some 30 frames after the first call: then the field is cleared)
    cmp #126
    bcs .nextb
    phx                         ; (it always rests on a block)
    lda.l !GM,x
    clc
    adc #$10
    inc $0E1F
    jsl $C04383
    sep #$30
    plx
    lda #$04                    ; (it stands there some frames later)
    bra ++
+   lda #$01
++  sta.l !GM+1,x
    bra .nextb
.held:
    and #$30
    bne .stands
    cpy #$04
    beq .nextb
    lda #$02
    sta.l !GM+1,x
    bra .nextb
.stands:
    lda #$01
    sta.l !GM+1,x
    bra .nextb
.rolls:
    lda.l !GM+2,x
    clc
    adc #$11
    sta.l !GM+2,x
    lda.l !GM+3,x
    adc #$01
    sta.l !GM+3,x
    cmp #224
    bcc +
    lda #$03
    sta.l !GM+1,x
    bra .nextb
+   jsr .hurt
.nextb:
    dex
    dex
    dex
    dex
    bmi +
    jmp .ball
+   lda $69
    lsr a
    bcc +
    rts
+   lda.l !SNEXT
    dec a
    sta.l !SNEXT
    bne .shots
    jsl $C01DC4                 ; 3-5 s to the next
    sep #$30
    and #$3F
    clc
    adc #90
    sta.l !SNEXT
    ldx #$08
    lda.l !GM+$0B
    beq .new
    ldx #$0C
    lda.l !GM+$0F
    bne .shots
.new:
    jsr .shoot
.shots:
    ldx #$0C
.shot:
    lda.l !GM+3,x
    beq .nexts
    inc a
    cmp #!SEND
    bcc +
    phx
    lda.l !GM+1,x
    sta $AE
    lda #$00
    jsr gm_bomb
    plx
    lda #$00
+   sta.l !GM+3,x
.nexts:
    dex
    dex
    dex
    dex
    cpx #$08
    bcs .shot
    rts
.shoot:                         ; X = the shot: from a penguin, onto a cell without a wall
    jsl $C01DC4
    sep #$30
    tay
    lda #$C0
    sta.l !GT
-   dey
    cpy #$C0
    bcc +
    ldy #$BF
+   lda $2500,y
    cmp #!P_PENG
    beq .from
    lda.l !GT
    dec a
    sta.l !GT
    bne -
    rts
.from:
    tya
    sta.l !GM,x
    lda #$10
    sta.l !GT
.try:
    phx
    jsl $C01DC4
    sep #$30
    plx
    tay
    cpy #$11
    bcc .again
    cpy #$BF
    bcs .again
    lda $1052,y
    and #$FC
    bne .again
    tya
    sta.l !GM+1,x
    lda #$01
    sta.l !GM+3,x
    rts
.again:
    lda.l !GT
    dec a
    sta.l !GT
    bne .try
    rts
.hurt:                          ; X = the ball
    ldy #$04
-   lda.l !GM,x
    asl #4
    sec
    sbc $182A,y
    bcs +
    eor #$FF
    inc a
+   cmp #14
    bcs .safe
    lda $1872,y
    clc
    adc #24
    sec
    sbc.l !GM+3,x
    bcs +
    eor #$FF
    inc a
+   cmp #12
    bcs .safe
    lda $15A2,y
    bmi .safe
    ora #$40
    sta $15A2,y
.safe:
    dey
    bpl -
    rts

; after SB5's OAM builder, every frame (asm/sb1_enemies.asm clown_oam): the tractors and their bombs after its last entry
ar_oam:
    php
    sep #$30
    lda.l $7E1031
    cmp #$74
    bne .out
    lda.l !GMODE
    cmp #$74
    bne .out
    lda.l !TOBJ+1
    beq .out
    lda.l !AR
    cmp #!TRACSTAGE
    beq +
    cmp #!SNOWSTAGE
    bne .out
+   phb
    phd
    lda #$7E
    pha
    plb
    pea $0000
    pld
    jsr .draw
    pld
    plb
.out:
    plp
    rtl
.draw:
    lda.l !TOBJ                 ; their tiles' first, their colors
    tax
    lda.w $06DF,x
    asl a
    ora #$20
    xba
    lda #$00
    rep #$20
    sta $C3
    lda.w $073F,x
    and.w #$01FF
    ora $C3
    sta $C3
    sep #$20
    lda.l !SNKIND
    beq +
    jmp .snow
+   ldx #$08
.one:
    lda.l !GM+4,x
    bne .next
    phx
    lda.l !GM,x
    asl #4
    sta $B5                     ; x of the 32 x 48 picture
    lda.l !GM+1,x
    sta $B1                     ; its bombs
    lda.l !GM+3,x
    sta $B3                     ; its lower edge
    lsr a
    and #$01
    sta $A7                     ; the picture (it shakes: 1 pixel up)
    ldx #$05
.piece:
    lda.l tr_dy,x
    clc
    adc $B3
    bcc .hidden                 ; (above the field)
    sec
    sbc $A7
    cmp #216
    bcs .hidden
    adc #!TROW
    sta $B6
    lda.l tr_dx,x
    clc
    adc $B5
    sta $B7
    lda $A7
    beq +
    lda #$06
+   stx $B8
    clc
    adc $B8
    phx
    tax
    lda.l tr_tiles,x
    jsr ar_oam_draw_put
    plx
.hidden:
    dex
    bpl .piece
    lda $B5                     ; the bombs before it
    clc
    adc #$08
    sta $B7
-   lda $B1
    beq .done
    dec $B1
    lda $B3
    cmp #184
    bcs .done
    adc #!TROW
    sta $B6
    lda $B3
    clc
    adc #$10
    sta $B3
    lda #$2C
    jsr ar_oam_draw_put
    bra -
.done:
    plx
.next:
    txa
    sec
    sbc #$08
    tax
    bcc +
    jmp .one
+   rts
.snow:
    jmp snow_oam
ar_oam_draw_put:
.put:                           ; a 16 x 16 sprite: tile A of the page at $B7, $B6
    ldy $57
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
    lda.l tr_mask,x
    and.w $0ABF,y
    ora.l tr_big,x
    sta.w $0ABF,y
    pla
.full:
    rts
tr_dx:
    db 0,16,0,16,0,16
tr_dy:                            ; (48 pixels, the last one the lower edge)
    db -48,-48,-32,-32,-16,-16
tr_tiles:
    db $00,$02,$04,$06,$08,$0A
    db $20,$22,$24,$26,$28,$2A
tr_mask:
    db $FC,$F3,$CF,$3F
tr_big:
    db $02,$08,$20,$80

; the snow: two balls, two shots
snow_oam:
    ldx #$04
.ball:
    lda.l !GM,x
    beq .nextb
    asl #4
    sta $B7
    lda.l !GM+1,x
    cmp #$02
    beq .rolls
    bcs .nextb
    lda #!TROW                  ; (at rest only its foot shows, under the clock)
    sta $B6
    lda #$0E
    ldy #$2E
    jsr .pair
    bra .nextb
.rolls:
    lda.l !GM+3,x               ; its upper half, its lower half
    and #$08
    lsr a
    sta $B5                     ; (its picture)
    lda.l !GM+3,x
    clc
    adc.b #(!TROW-48)&$FF
    bcc +                       ; (above the field)
    cmp #!TROW-2
    bcc +
    cmp #224
    bcs +
    sta $B6
    lda $B5
    tay
    iny
    iny
    jsr .pair
+   lda.l !GM+3,x
    sec
    sbc.b #32-!TROW
    cmp #!TROW-2
    bcc .nextb
    cmp #224
    bcs .nextb
    sta $B6
    lda $B5
    ora #$20
    tay
    iny
    iny
    jsr .pair
.nextb:
    dex
    dex
    dex
    dex
    bpl .ball
    ldx #$0C
.shot:
    lda.l !GM+3,x
    beq .nexts
    cmp #60
    bcs .cross
    ldy #$08                    ; it stands on the penguin's head 1 s, then goes up
    cmp #30
    bcc +
    sbc #30
    phx
    tax
    lda.l .rise,x
    plx
    tay
+   lda.l !GM,x
    jsr .place
    lda #$08
    jsr .rocket
    bra .nexts
.cross:
    lda.l !GM+1,x
    ldy #$00                    ; (the cell itself)
    jsr .place
    clc
    adc #$10
    sta $B6
    lda.l !GM+3,x
    ldy #$0C
    cmp #172
    bcc +
    bit #$02
    beq +
    ldy #$2C
+   tya
    phx
    jsr ar_oam_draw_put
    plx
    lda.l !GM+3,x
    cmp #180
    bcc .nexts
    lda #!SEND
    sec
    sbc.l !GM+3,x
    sta $B5
    asl a
    adc $B5
    asl a                       ; 6 pixels a step
    tay
    lda.l !GM+1,x
    jsr .place
    lda #$0A
    jsr .rocket
.nexts:
    dex
    dex
    dex
    dex
    cpx #$08
    bcs .shot
    rts
.place:                         ; the cell A, Y pixels over its upper neighbour -> $B7, $B6 (0 = above the field)
    pha
    asl #4
    clc
    adc #$08
    sta $B7
    pla
    and #$F0
    sec
    sbc.b #32-!TROW
    sty $B6
    sec
    sbc $B6
    bcs +
    lda #$00
+   sta $B6
    rts
.rocket:                        ; its tile A, 16 x 32, $B6 its upper half
    ldy $B6
    beq ++
    cpy #!TROW-2
    bcc +
    pha
    phx
    jsr ar_oam_draw_put
    plx
    pla
+   pha
    lda $B6
    clc
    adc #$10
    sta $B6
    pla
    ora #$20
    phx
    jsr ar_oam_draw_put
    plx
++  rts
.pair:                          ; two sprites side by side: tiles A, Y
    phx
    phy
    jsr ar_oam_draw_put
    lda $B7
    clc
    adc #$10
    sta $B7
    pla
    jsr ar_oam_draw_put
    lda $B7
    sec
    sbc #$10
    sta $B7
    plx
    rts
.rise:
    db !SNOWRISE

; $C4:4A2D (JSL, X = the seat; DB as SB5's spring): how far it flies ($1D14 / 8 cells): SB5's rule, 8 cells off a rope
ar_rope:
    lda.l !AR
    cmp #!ROPE
    bne .stock
    lda.l $7E1031
    cmp.l !GMODE
    bne .stock
    lda.l !GM+5,x
    beq .stock
    sta $1632,x                 ; (it leaned on the rope: the other way now)
    lda #$00
    sta.l !GM+5,x
    lda #!ROPEFAR
    bra .set
.stock:
    lda $1D14,x
    cmp #$28
    bcc .out
    lda #$27
.set:
    sta $1D14,x
.out:
    rtl

; the powder: all of it burns at once (Unity's trail), every cell a blast for !POWDER frames
gm_powder:
    lda.l !GPOW
    bne +
    rts
+   dec a
    sta.l !GPOW
    pha
    lsr #2                      ; its colors: fire, two pictures
    and #$01
    asl #2
    tax
    lda $01,s
    bne +
    ldx #$08
+   lda.l gm_fire,x
    sta.l !GCOL+10
    lda.l gm_fire+1,x
    sta.l !GCOL+11
    lda.l gm_fire+2,x
    sta.l !GCOL+12
    lda.l gm_fire+3,x
    sta.l !GCOL+13
    lda #$01
    sta.l !GPAL
    pla
    pha
    and #$03
    bne .out
    lda.l !GN
    tax
.cell:
    dex
    bmi .out
    lda.l !GCELL,x
    tay
    phx
    jsr gm_eff
    plx
    cmp #!E_POWDER
    bne .cell
    lda $01,s
    beq .end
    lda $1052,y
    bit #$B8
    bne .cell
    ora #$07
    sta $1052,y
    bra .cell
.end:
    lda $1052,y
    and #$F8
    sta $1052,y
    lda #$01
    sta.l !GLIT,x
    bra .cell
.out:
    pla
    rts
gm_fire:
    dw !FIRE0,!FIRE1,!FIRE1,!FIRE2,!POW0,!POW1

; the shocks (Unity's electric arena): a wait, a warning (their color blinks), then the current for !SHOCK_ON frames
gm_shock:
    lda.l $7F0000+!GHEAD+1
    bit #!G_SHOCK
    bne +
    rts
+   rep #$20
    lda.l !GSHT
    dec a
    sta.l !GSHT
    sep #$20
    bne .run
    lda.l !GSH
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !GSH
    asl a
    tax
    rep #$20
    lda.l gm_times,x
    sta.l !GSHT
    sep #$20
    cpx #$04
    bne .run
    lda #!SFX_SHOCK
    jsr gm_sfx
.run:
    lda.l !GSH
    beq .rest
    cmp #$01
    beq .warn
    lda $69
    lsr a
    lsr a
    bcs .dim
    bra .bright
.warn:
    lda.l !GSHT
    bit #$08
    beq .rest
.dim:
    rep #$20
    lda.w #!SHOCK1
    bra .show
.bright:
    rep #$20
    lda.w #!SHOCK2
    bra .show
.rest:
    rep #$20
    lda.l $7F0000+!T_SHOCKC
.show:
    cmp.l !GCOL+14
    beq +
    sta.l !GCOL+14
    sep #$20
    lda #$01
    sta.l !GPAL
+   sep #$20
    lda.l !GSH
    cmp #$02
    bne .out
    ldx #$04
-   ldy $16AA,x
    phx
    jsr gm_eff
    plx
    cmp #!E_SHOCK
    bne +
    lda $15A2,x
    bmi +
    ora #$40
    sta $15A2,x
+   dex
    bpl -
.out:
    rts
gm_times:
    dw !SHOCK_REST,!SHOCK_WARN,!SHOCK_ON

; bombs from the sky onto a random free cell (Unity's Bomb Zone and volcanoes)
gm_sky:
    lda.l $7F0000+!GHEAD+2
    beq gm_fall_out
    rep #$20
    lda.l !GSKY
    dec a
    sta.l !GSKY
    sep #$20
    bne gm_fall_out
    rep #$20
    lda.w #!SKYWAIT
    sta.l !GSKY
    sep #$20
    lda #$90                    ; (its fuse)
    sta.l !GT+1
    lda #!SKYFIRE
    sta.l !GT+2
gm_fall:                        ; a bomb onto a random free cell: !GT+1 = its fuse, !GT+2 = its range
    lda #$10                    ; tries
    sta.l !GT
.try:
    jsl $C01DC4
    sep #$30
    tax
    cpx #$11
    bcc .again
    cpx #$BF
    bcs .again
    lda $1052,x
    and #$FC
    bne .again
    lda $1152,x
    bit #$18
    bne .again
    stx $AE
    lda.l !GT+1
    sta $0EF6
    lda.l !GT+2
    jmp gm_bomb2
.again:
    lda.l !GT
    dec a
    sta.l !GT
    bne .try
.out:
    rts

; the power ground: a bomb on it gets the longest fire (one bomb slot looked at a frame)
gm_ground:
    lda.l $7F0000+!GHEAD+1
    bit #!G_POWER
    beq .out
    lda.l !GSLOT
    inc a
    cmp #$14
    bcc +
    lda #$00
+   sta.l !GSLOT
    tax
    lda $0E40,x
    beq .out
    lda $0E7C,x
    tay
    phx
    jsr gm_eff
    plx
    cmp #!E_POWER
    bne .out
    lda #$0A
    sta $0E54,x
.out:
    rts

; ---- the machines: Unity's volcanoes (stage 19), boilers (18) and pyramids (21) ----
gm_find:                        ; (gm_start: the map is drawn; M/X 8-bit)
    lda #$00                    ; the magnets' cells (asm/magnet.asm sm_pull)
    sta.l !MCELLS
    ldy #$11
-   lda $2500,y
    cmp #!P_MAGNET
    bcc +
    cmp #!P_MAGNET+4
    bcs +
    lda.l !MCELLS
    cmp #$0C
    bcs +
    inc a
    sta.l !MCELLS
    tax
    tya
    sta.l !MCELLS,x
+   iny
    cpy #$C0
    bcc -
    ldy #$11
.cell:
    ldx #$00
    lda $2500,y
    cmp #!P_VOLC
    beq .got
    inx
    cmp #!P_BOIL
    beq .got
    inx
    cmp #!P_PYR
    beq .got
.next:
    iny
    cpy #$C0
    bcc .cell
    rts
.got:
    phx
    lda.l !GMN
    cmp #$04
    bcs .full
    pha
    inc a
    sta.l !GMN
    pla
    asl #3
    tax
    pla
    sta.l !GM,x
    pha
    tya
    sta.l !GM+1,x
    lda $01,s
    cmp #$01
    beq .boiler
    rep #$20
    txa                         ; one after the other
    and.w #$00FF
    asl #4
    clc
    adc.w #360
    sta.l !GM+4,x
    sep #$20
.full:
    pla
    bra .next
.boiler:
    lda.l !GLEN                 ; the first boiler runs the fuse (its other end is the other one's)
    bne .full
    lda #$FF
    sta.l !GM+4,x
    phy
    jsr gm_fuse
    ply
    bra .full

; the fuse from an end next to a boiler to the other end -> !GPATH, !GLEN
gm_fuse:
    ldy #$11
.look:
    jsr .is
    bne .no
    lda #$00                    ; its neighbours: fuse cells (low half), boiler cells (high)
    sta.l !GT
    ldx #$0C
.near:
    phy
    tya
    clc
    adc.l gm_ways,x
    tay
    lda $2500,y
    cmp #!P_BOIL0
    bcc +
    cmp #!P_BOIL0+9
    bcs +
    lda.l !GT
    ora #$80
    sta.l !GT
+   jsr .is
    bne +
    lda.l !GT
    inc a
    sta.l !GT
+   ply
    dex
    dex
    dex
    dex
    bpl .near
    lda.l !GT
    cmp #$81
    beq .walk
.no:
    iny
    cpy #$C0
    bcc .look
    rts
.walk:
    lda.l !GLEN
    tax
    tya
    sta.l !GPATH,x
    inx
    txa
    sta.l !GLEN
    cmp #$20
    bcs .end
    ldx #$0C
.step:
    phy
    tya
    clc
    adc.l gm_ways,x
    tay
    jsr .is
    bne .not
    phx                         ; not walked yet?
    lda.l !GLEN
    tax
-   dex
    bmi .new
    tya
    cmp.l !GPATH,x
    bne -
    plx
.not:
    ply
    dex
    dex
    dex
    dex
    bpl .step
.end:
    rts
.new:
    plx
    pla                         ; (the old cell; Y = the new one)
    bra .walk
.is:                            ; Z set: the cell Y is a fuse
    lda $2500,y
    sec
    sbc #!P_FUSE
    cmp #$06
    bcs +
    lda #$00
    rts
+   lda #$01
    rts

gm_machines:
    lda.l !GMN
    bne +
    rts
+   ldx #$00
.one:
    lda.l !GM,x
    cmp #$02
    bne +
    lda.l !GM+2,x
    cmp #$02
    bcc +
    jsr gm_bite                 ; (its head is out)
+   rep #$20
    lda.l !GM+4,x
    dec a
    sta.l !GM+4,x
    sep #$20
    bne .next
    phx
    txa
    sta.l !GT+6
    lda.l !GM,x
    asl a
    tax
    jsr (.kinds,x)
    sep #$30
    plx
.next:
    txa
    clc
    adc #$08
    tax
    lsr #3
    cmp.l !GMN
    bcc .one
    rts
.kinds:
    dw gm_volcano,gm_boiler,gm_worm

; every 8-10 s: the mountain wakes for 1.8 s, then 5 rocks fly out within a second; each lies 1.5 s on its cell and bursts
gm_volcano:
    lda.l !GT+6
    tax
    lda.l !GM+2,x
    bne .rock
    lda #$05
    sta.l !GM+2,x
    lda #108
    jsr gm_wait
    lda #!SFX_SHOCK
    jmp gm_sfx
.rock:
    dec a
    sta.l !GM+2,x
    bne +
    jsl $C01DC4
    sep #$30
    and #$7F
    rep #$20
    and.w #$00FF
    clc
    adc.w #480
    pha
    sep #$20
    lda.l !GT+6
    tax
    rep #$20
    pla
    sta.l !GM+4,x
    sep #$20
    bra ++
+   lda #15
    jsr gm_wait
++  lda #90
    sta.l !GT+1
    lda #$01
    sta.l !GT+2
    jmp gm_fall

gm_wait:                        ; A = frames to the machine's next step (its offset in !GT+6)
    pha
    lda.l !GT+6
    tax
    pla
    sta.l !GM+4,x
    lda #$00
    sta.l !GM+5,x
    rts

; every 5 s: the alarm for 1 s, 1.3 s later the fuse burns from one boiler to the other, a cell every 4 frames, each one for half a second
gm_boiler:
    lda.l !GT+6
    tax
    lda.l !GM+2,x
    bne .run
    inc a
    sta.l !GM+2,x
    lda.l !GLEN
    beq .off
    lda #138
    jsr gm_wait
    lda #!SFX_SHOCK
    jmp gm_sfx
.off:
    lda #$00
    sta.l !GM+5,x
    dec a
    sta.l !GM+4,x
    rts
.run:
    pha
    inc a
    sta.l !GM+2,x
    lda #$04
    jsr gm_wait
    lda $01,s
    and #$01                    ; its colors
    asl #2
    jsr gm_powcol
    pla
    pha
    dec a                       ; the cell the fire reaches
    cmp.l !GLEN
    bcs +
    tax
    lda.l !GPATH,x
    tax
    lda $1052,x
    bit #$B8
    bne +
    ora #$07
    sta $1052,x
+   pla
    sec
    sbc #$09                    ; the one it leaves
    bcc .out
    tax
    pha
    lda.l !GPATH,x
    tax
    lda $1052,x
    and #$F8
    sta $1052,x
    pla
    inc a
    cmp.l !GLEN
    bcc .out
    lda.l !GT+6                 ; all of it burned
    tax
    lda #$00
    sta.l !GM+2,x
    rep #$20
    lda.w #300
    sta.l !GM+4,x
    sep #$20
    lda #$08
    jmp gm_powcol
.out:
    rts

gm_powcol:                      ; the powder's two colors: A = 0 / 4 fire, 8 at rest
    tax
    lda.l gm_fire,x
    sta.l !GCOL+10
    lda.l gm_fire+1,x
    sta.l !GCOL+11
    lda.l gm_fire+2,x
    sta.l !GCOL+12
    lda.l gm_fire+3,x
    sta.l !GCOL+13
    lda #$01
    sta.l !GPAL
    rts

; every 6 s a pyramid's worm goes for a seat beside the pyramid: its eyes for a second, then its head for half a second
gm_worm:
    lda.l !GT+6
    tax
    lda.l !GM+2,x
    beq .hunt
    cmp #$01
    beq .out
    lda.l !GM+3,x               ; back into the sand
    sta $AE
    lda #$00
    sta.l !GM+2,x
    lda.l !GM+6,x
    jsr gm_put
    lda.l !GT+6
    tax
    rep #$20
    lda.w #270
    sta.l !GM+4,x
    sep #$20
    rts
.out:
    inc a
    sta.l !GM+2,x
    lda.l !GM+3,x
    sta $AE
    lda #30
    jsr gm_wait
    lda #!P_WORM+1
    jsr gm_put
    lda #!SFX_SHOCK
    jmp gm_sfx
.hunt:
    ldy #$04
.seat:
    lda $15A2,y
    bmi .no
    lda $16AA,y
    sec
    sbc.l !GM+1,x
    phx
    ldx #$0B
-   cmp.l .ring,x
    beq .found
    dex
    bpl -
    plx
.no:
    dey
    bpl .seat
    lda #15                     ; nobody near: it looks again
    jmp gm_wait
.found:
    plx
    lda $16AA,y
    sta $AE
    sta.l !GM+3,x
    tay
    lda $1052,y
    and #$F8
    bne .busy
    lda $2500,y
    sta.l !GM+6,x
    lda #$01
    sta.l !GM+2,x
    lda #60
    jsr gm_wait
    lda #!P_WORM
    jsr gm_put
    lda #!SFX_CLICK
    jmp gm_sfx
.busy:
    lda #15
    jmp gm_wait
.ring:                          ; the cells around the 3 x 3 stones, but the corners
    db $DF,$E0,$E1,$1F,$20,$21,$EE,$FE,$0E,$F2,$02,$12

gm_bite:                        ; whoever stands on the worm's cell (X = the machine, kept)
    ldy #$04
-   lda $16AA,y
    cmp.l !GM+3,x
    bne +
    lda $15A2,y
    bmi +
    ora #$40
    sta $15A2,y
+   dey
    bpl -
    rts

; ---- the mine cart (stages 9 and 12): SB5's Battle stage cart ($C5:5CE0 makes it, its task follows $1BB2) on Unity's rails ----
gm_rails:                       ; (gm_start) the ends' ways, the cart on its station
    lda.l $7F0000+!GHEAD+1
    bit #!G_RAILS
    bne +
    rts
+   lda #$00
    ldx #$07
-   sta.l !GRS,x
    dex
    bpl -
    ldy #$11
.cell:
    lda $2500,y
    cmp #!P_RAIL
    beq .end
    cmp #!P_RAIL+7
    bcc .next
    cmp #!P_RAILK+1
    bcs .next
.end:
    lda #$00
    sta.l !GT
    ldx #$0C
.near:                          ; a rail beside it that joins it
    phy
    tya
    clc
    adc.l gm_ways,x
    tay
    lda $2500,y
    cmp #!P_RAIL
    bcc +
    lda $1BB2,y
    and.l .back,x
    beq +
    lda.l !GT
    ora.l .back+1,x
    sta.l !GT
+   ply
    dex
    dex
    dex
    dex
    bpl .near
    lda.l !GT
    sta $1BB2,y
    lda $2500,y
    cmp #!P_RAIL
    bne .next
    lda.l !GRS
    bne .next
    tya
    sta.l !GRS
    lda $1BB2,y
    sta.l !GRS+1
.next:
    iny
    cpy #$C0
    bcc .cell
    lda.l !GRS
    beq .out
    tay                         ; its x, y, way for $C5:5CE0 ([$0D])
    and #$0F
    sta.l !GT
    tya
    lsr #4
    sta.l !GT+1
    lda #$01                    ; (1 right, 2 down, 3 left, 4 up: the lowest of its ways)
    pha
    lda.l !GRS+1
-   lsr a
    bcs +
    pha
    lda $02,s
    inc a
    sta $02,s
    pla
    bne -
+   pla
    sta.l !GT+2
    lda $0D
    pha
    lda $0E
    pha
    lda $0F
    pha
    lda.b #!GT
    sta $0D
    lda.b #!GT>>8
    sta $0E
    lda.b #!GT>>16
    sta $0F
    ldy #$01
    jsl $C55CE0
    sep #$30
    pla
    sta $0F
    pla
    sta $0E
    pla
    sta $0D
.out:
    rts
.back:                          ; (gm_ways' order: the bit it must have, the bit this one gets)
    db 4,1,0,0
    db 8,2,0,0
    db 1,4,0,0
    db 2,8

ar_ride:                        ; (JSL, asm/w3stage.asm cart_go: a ride starts; X = the cart's task, Y = the rider) round a loop always the same way
    lda #$40
    sta.l !GRS+2
    lda #$00
    sta.l !GRS+4
    lda.l !GRS+1
    cmp #$05
    bne .out
    phx
    pha
    lda.l !GRS
    tax
    pla
    sta $1BB2,x
    plx
    lda #$01
    sta $0CD7,x
    sta $0D27,x
    sta $17B2,y
.out:
    rtl

ar_stop:                        ; (the ride is over)
    lda #$00
    sta.l !GRS+2
    rtl

ar_cart:                        ; (JSL, cart_tick: every frame of a ride; X = its task)
    phx
    phy
    lda #$08
    sta.l !GRS+2
    ldy $0CFF,x                 ; the rider
    lda $16AA,y
    cmp.l !GRS
    beq .out
    pha                         ; off the station: a loop's lets it in, not through
    lda.l !GRS+1
    cmp #$05
    bne +
    lda.l !GRS
    tax
    lda #$04
    sta $1BB2,x
+   plx                         ; its cell a tunnel?
    lda.l $7E2500,x
    cmp #!P_RAILK
    bne .off
    txa
    cmp.l !GRS+4
    beq .out
    lda $182A,y
    inc a
    and #$0C
    bne .out
    lda $1872,y
    inc a
    and #$0C
    bne .out
-   inx                         ; out of the next one
    cpx #$C0
    bcc +
    ldx #$11
+   lda.l $7E2500,x
    cmp #!P_RAILK
    bne -
    txa
    sta.l !GRS+4
    lda $1BB2,x                 ; its way out
    ldx #$00
-   inx
    lsr a
    bcc -
    txa
    sta.l !GT
    lda $02,s
    tax
    lda.l !GT
    sta $0CD7,x
    sta $0D27,x
    lda.l !GRS+4
    sta $0D4F,x                 ; (its last cell: no turn to look up on it)
    pha
    tyx
    ply
    jsr gm_move
    lda #!SFX_PORTAL
    jsr gm_sfx
    bra .out
.off:
    lda #$00
    sta.l !GRS+4
.out:
    ply
    plx
    rtl

gm_switch:                      ; the button: every switch the other way, never during a ride
    lda.l $7F0000+!GHEAD+1
    bit #!G_RAILS
    beq .out
    lda.l !GRS+2
    beq +
    dec a
    sta.l !GRS+2
.out:
    rts
+   lda.l !GRS+3
    beq .out
    lda #$00
    sta.l !GRS+3
    ldy #$11
.cell:
    lda $2500,y
    cmp #!P_RAILB
    bcc .next
    cmp #!P_LAST
    bcs .next
    sec
    sbc #!P_RAILB
    eor #$01
    clc
    adc #!P_RAILB
    sty $AE
    phy
    jsr gm_put
    ply
.next:
    iny
    cpy #$C0
    bcc .cell
    rts

; Hopping Maze: a mushroom grows back 7 to 13 s after it was destroyed (4 cells a frame), never on somebody, a bomb or an item
gm_grow:
    lda.l !AR
    cmp #$0F
    beq +
    rts
+   lda.l !GRI
    bne .turn
    ldx #$BF                    ; the first time: where the soft blocks are (they come after gm_start)
-   lda $1052,x
    and #$F0
    cmp #$30
    bne +
    lda #$FF
    sta.l !GRI
    bra ++
+   lda #$00
++  sta.l !GROW,x
    dex
    bne -
    rts
.turn:
    lda #$04
    sta.l !GT+7
.cell:
    lda.l !GRI
    inc a
    cmp #$C0
    bcs ++
    cmp #$11
    bcs +
++  lda #$11
+   sta.l !GRI
    tax
    lda.l !GROW,x
    beq .next
    inc a
    beq .stands
    dec a
    dec a
    beq .now
    sta.l !GROW,x
    bra .next
.stands:
    lda $1052,x
    bit #$30
    bne .next
    jsl $C01DC4
    sep #$30
    and #$07
    clc
    adc #$09
    pha
    lda.l !GRI
    tax
    pla
    sta.l !GROW,x
    bra .next
.now:
    lda $1052,x
    bne .next                   ; (looked at again 48 frames later)
    lda $1152,x
    bne .next
    ldy #$04
    txa
-   cmp $16AA,y
    beq .next
    dey
    bpl -
    lda #$FF
    sta.l !GROW,x
    inc $0E1F
    txa
    jsl $C04383                 ; (SB5's: a soft block on the cell A)
    sep #$30
.next:
    lda.l !GT+7
    dec a
    sta.l !GT+7
    bne .cell
    rts

; NMI (JSL from asm/picker.asm pick_nmi; M/X 8-bit, DB $00): the mechanisms' colors
gm_nmi:
    lda.l !GMODE
    beq .out
    cmp.w $1031
    bne .out
    lda.l !GPAL
    beq .out
    lda #$00
    sta.l !GPAL
    lda #$71
    sta.w $2121
    ldx #$00
-   lda.l !GCOL,x
    sta.w $2122
    inx
    cpx #$10
    bcc -
.out:
    rtl


end:
print "SYM end ", hex(end)

print "SYM ar_left ", hex(ar_left)
print "SYM ar_oam ", hex(ar_oam)
print "SYM ar_rope ", hex(ar_rope)
