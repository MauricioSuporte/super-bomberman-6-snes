; The stage creator (tools/sb6/features/creator.py: overview, tables). Unity's StageEditorController on a pad.
; Script ops FF 1A EE n (from asm/battle_menu.asm bm_op): $40 flag: go straight to the workbench (back from its test), $41 the
; workbench's set-up in forced blank, $42 its maps, $43 the workbench until it leaves ($1037: 4 load the theme again, 5 / 6 play the
; draft as a Normal Game / Battle stage, 7 the shelf), $44 / $45 the draft goes to a battle / to 1-2.
; The shelf (the stages kept) is drawn by asm/battle_menu.asm: its carousel shows stage numbers 24 + slot (cr_near, cr_ok ...).
; State and stages: battery RAM $30:6480 (docs/FREE_SPACE.md); a stage = a made room (asm/arena.asm `room`) + its 5 starts.
asar 1.90
hirom
!SW     = $6480                 ; (DB = $30) state
!sig    = !SW+0                 ; word $5AC5
!slot   = !SW+2                 ; the slot on the workbench (1-)
!cx     = !SW+3
!cy     = !SW+4
!fam    = !SW+5                 ; brush: family, variant
!var    = !SW+6
!mir    = !SW+7                 ; 1 left-right, 2 up-down
!menu   = !SW+8                 ; 1 = the menu is open
!mrow   = !SW+9
!htop   = !SW+$0A               ; undo: ring of !HN pages at $7F:6000
!hcnt   = !SW+$0B
!chg    = !SW+$0C               ; 1 = not saved
!msgt   = !SW+$0D               ; a message: its frames left, its number
!msg    = !SW+$0E
!test   = !SW+$0F               ; what is played: 1 from the shelf, 2 from the workbench
!blink  = !SW+$10
!lay    = !SW+$11               ; the menu's template
!prev   = !SW+$12               ; words: pads
!held   = !SW+$14
!new    = !SW+$16
!rep    = !SW+$18
!dirs   = !SW+$19               ; directions of this frame (raw: 8 up, 4 down, 2 left, 1 right)
!rnd    = !SW+$1A               ; 1 = the theme being loaded brings a made room
!ask    = !SW+$1B               ; 1 = EXIT was refused once
!set    = !SW+$1D
!shown  = !SW+$1C               ; the menu's theme
!w0     = !SW+$20               ; words, scratch
!w1     = !SW+$22
!w2     = !SW+$24
!w3     = !SW+$26
!px     = !SW+$28               ; the cell being painted
!py     = !SW+$29
!pid    = !SW+$2A               ; its id
!kind3  = !SW+$2B
!m      = !SW+$2C
!at     = !SW+$2E               ; word: a text's attribute (high byte), its first tile
!sp     = !SW+$30
!dp     = !SW+$32
!n0     = !SW+$34
!n1     = !SW+$36
!save   = !SW+$38
!D      = $6500                 ; the draft (slot 0); slot n at $6500 + 256 * n
!DKIND  = !D+1                  ; 0 battle, 1 normal
!DTHEME = !D+2
!DHEAD  = !D+3                  ; $0F64, G_* flags, the sky
!DSOFT  = !D+6
!DFOES  = !D+7
!DCAST  = !D+13
!DNF    = !D+14
!DC     = !D+16                 ; 143 cells
!DST    = !D+159                ; 5 starts (y * 16 + x on the map)
!TXT    = $D000
!MAP1   = $D800
!HN     = 32
!on     = !BMW+$1A              ; $B6 = the workbench is on the screen
!dirty  = !BMW+$1B              ; for the NMI: 1 texts, 2 field
!act    = $7FF000
!cst    = !CFG+!C_STAGE
!scr    = !BMW+$01
!cur    = !BMW+$02
!BLOB   = $1000
!MSG_LEN = 90

org !CR_CODE
    jml cr_op
    jml cr_nmi
    jml cr_scr
    jml cr_near
    jml cr_ok
    jml cr_theme
    jml cr_fill
    jml cr_kind
    jml cr_accept
    jml cr_hand

macro in()                      ; M 8, X 16, DB $30; everything kept
    php
    phb
    rep #$30
    phx
    phy
    pea $3030
    plb
    plb
    sep #$20
endmacro
macro out()
    rep #$30
    ply
    plx
    plb
    plp
endmacro

cr_op:                          ; A = the op, M/X 8-bit
    cmp #$40
    bne +
    jmp op_test
+   cmp #$41
    bne +
    jmp op_setup
+   cmp #$42
    bne +
    jmp op_maps
+   cmp #$43
    bne +
    jmp op_loop
+   cmp #$44
    bne +
    jmp op_battle
+   jmp op_normal

boot:                           ; the state and the slots, the first time. M 8, X 16, DB $30
    ldx !sig
    cpx.w #$5AC5
    beq .out
    ldx.w #$007E
    lda #$00
-   sta !SW,x
    dex
    bpl -
    ldx.w #$0000
-   sta !D,x
    rep #$20
    txa
    clc
    adc.w #$0100
    tax
    sep #$20
    lda #$00
    cpx.w #256*(!NS+1)
    bcc -
    ldx.w #$5AC5
    stx !sig
    inc !slot
.out:
    rts

op_test:
    %in()
    jsr boot
    lda !test
    stz !test
    cmp #$02
    bne .no
    lda.l !act
    cmp #$C5
    bne .no
    %out()
    lda #$01
    bra +
.no:
    %out()
    lda #$00
+   jsl $C174D1
    rtl

; ---- the shelf -----------------------------------------------------------------
; the Battle menus are being set up (M/X 8-bit): the screen to open
cr_scr:
    %in()
    jsr boot
    lda.l !act
    cmp #$C5
    bne .battle
    lda #!S_STAGE               ; (back from the workbench too: the stage it was)
    sta.l !scr
    lda #$00
    sta.l !cur
    sta.l !BMW+$06
    lda.l !cst
    cmp #24
    bcs +
    lda !slot
    clc
    adc #23
    sta.l !cst
+   bra .out
.battle:
    lda.l !cst
    jsr battle_ok
    bcs +
    lda #$00
    sta.l !cst
+   lda.l !scr
    cmp #!S_SLOT
    bcc .out
    lda #$00
    sta.l !scr
.out:
    %out()
    rtl

page:                           ; A = a stage number (24-) -> X = its slot's page
    sec
    sbc #23
    xba
    lda #$00
    rep #$20
    tax
    sep #$20
    rts

battle_ok:                      ; C set: the Battle menus can offer stage A
    cmp #24
    bcs +
    sec
    rts
+   cmp #24+!NS
    bcs .no
    jsr page
    lda !D,x
    cmp #$B6
    bne .no
    lda !DKIND,x
    bne .no
    sec
    rts
.no:
    clc
    rts

; A = 1 the next stage, 2 the one before (M/X 8-bit) -> A
cr_near:
    %in()
    sta !w3
    lda.l !cst
    sta !w2
.step:
    lda !w3
    lsr a
    bcc .back
    lda !w2
    inc a
    cmp #24+!NS
    bcc .set
    lda.l !act
    cmp #$C5
    beq .first
    lda #$00
    bra .set
.first:
    lda #24
    bra .set
.back:
    lda.l !act
    cmp #$C5
    bne +
    lda !w2
    cmp #24
    bne ++
    lda #24+!NS
    sta !w2
    bra ++
+   lda !w2
    bne ++
    lda #24+!NS
    sta !w2
++  lda !w2
    dec a
.set:
    sta !w2
    lda.l !act
    cmp #$C5
    beq .got
    lda !w2
    jsr battle_ok
    bcc .step
.got:
    %out()
    lda.l $300000+!w2
    rtl

; A on the shelf -> A = the screen to open
cr_ok:
    %in()
    lda.l !cst
    jsr page
    lda !D,x
    cmp #$B6
    beq +
    lda #!S_NEW
    bra ++
+   lda #!S_SLOT
++  sta !w2
    %out()
    lda.l $300000+!w2
    rtl

; A = a stage number -> A = its theme, X = 1 if it is one of the slots'
cr_theme:
    cmp #24
    bcs +
    ldx #$00
    rtl
+   %in()
    jsr page
    lda !D,x
    cmp #$B6
    bne .none
    lda !DTHEME,x
    bra ++
.none:
    lda #$00
++  sta !w2
    %out()
    lda.l $300000+!w2
    ldx #$01
    rtl

; A = a stage number: its cells and starts to $7F:3100 (asm/battle_menu.asm `cells`; M/X any)
cr_fill:
    %in()
    jsr page
    ldy.w #148
    lda !D,x
    cmp #$B6
    beq .copy
    ldx.w #$0000                ; an empty slot: bare ground
    lda #$01
-   sta.l $7F3100,x
    inx
    dey
    bne -
    lda #$11
    ldx.w #$0004
-   sta.l $7F3100+143,x
    dex
    bpl -
    bra .out
.copy:
    rep #$20
    stx !w0
    ldy.w #$0000
-   phy
    tya
    clc
    adc !w0
    tax
    lda !DC,x
    plx
    phx
    sta.l $7F3100,x
    ply
    iny
    iny
    cpy.w #148
    bcc -
.out:
    %out()
    rtl

; A = a stage number -> A = 0 a battle stage, 1 a normal one, 2 an empty slot (M/X 8-bit)
cr_kind:
    %in()
    jsr page
    lda !D,x
    cmp #$B6
    bne +
    lda !DKIND,x
    bra ++
+   lda #$02
++  sta !w2
    %out()
    lda.l $300000+!w2
    rtl

; A in the shelf's screens (A = the screen) -> A = the screen to open, or $80 + what the menus leave with
cr_accept:
    %in()
    sta !w3
    lda.l !cst
    sec
    sbc #23
    sta !slot
    lda !w3
    cmp #!S_NEW
    beq .new
    cmp #!S_ERASE
    beq .erase
    lda.l !cur
    beq .edit
    cmp #$01
    beq .play
    cmp #$02
    beq .copy
    lda #!S_ERASE
    jmp .out
.erase:
    lda.l !cur
    beq +
    lda.l !cst
    jsr page
    stz !D,x
    lda #!S_STAGE
    jmp .out
+   lda #!S_SLOT
    jmp .out
.new:
    jsr blank
    lda.l !cur
    sta !DKIND
    jsr keep
    lda #$01
    sta !chg
    bra .bench
.edit:
    jsr load
    stz !chg
.bench:
    stz !test
    stz !rnd
    jsr fresh
    lda #$84
    bra .out
.play:
    jsr load
    stz !chg
    jsr fresh
    jsr check
    bcs .bench2                 ; (something is wrong: the workbench tells it)
    lda #$01
    sta !test
    lda !DKIND
    beq +
    lda #$85
    bra .out
+   lda #$86
    bra .out
.bench2:
    stz !rnd
    lda #$84
    bra .out
.copy:
    ldx.w #$0100                ; the first empty slot
    ldy.w #$0001
-   lda !D,x
    cmp #$B6
    bne .into
    rep #$20
    txa
    clc
    adc.w #$0100
    tax
    sep #$20
    iny
    cpy.w #!NS+1
    bcc -
    lda #!S_SLOT                ; (none left)
    bra .out
.into:
    phx
    jsr load
    lda $02,s                   ; (the page's high byte = the slot)
    sta !slot
    plx
    jsr store
    lda !slot
    clc
    adc #23
    sta.l !cst
    lda #!S_STAGE
.out:
    sta !w2
    %out()
    lda.l $300000+!w2
    rtl

fresh:                          ; the workbench as new
    stz !hcnt
    stz !htop
    stz !menu
    stz !mrow
    stz !msgt
    stz !mir
    stz !fam
    stz !var
    stz !lay
    stz !ask
    lda #$06
    sta !cx
    dec a
    sta !cy
    rts

load:                           ; slot !slot -> the draft
    lda !slot
    xba
    lda #$00
    rep #$20
    tax
    ldy.w #$0000
-   lda !D,x
    sta !D,y
    inx
    inx
    iny
    iny
    cpy.w #166
    bcc -
    sep #$20
    rts

store:                          ; the draft -> the page X
    ldy.w #$0000
    rep #$20
-   lda !D,y
    sta !D,x
    inx
    inx
    iny
    iny
    cpy.w #166
    bcc -
    sep #$20
    rts

blank:                          ; a new draft: the classic grid
    ldx.w #165
-   stz !D,x
    dex
    bpl -
    lda #$B6
    sta !D
    lda #40
    sta !DSOFT
    lda #$04
    sta !DNF
    ldx.w #$0005
-   lda.l foes0,x
    sta !DFOES,x
    dex
    bpl -
grid:                           ; only its cells and starts
    ldx.w #142
-   lda.l !T_GRID,x
    sta !DC,x
    dex
    bpl -
corners:
    ldx.w #$0004
-   lda.l .starts,x
    sta !DST,x
    dex
    bpl -
    rts
.starts:
    db $11,$1D,$B1,$BD,$67
foes0:
    db $55,$59,$75,$79,$57,$77
keep:                           ; a normal stage: its corners and the exit's place free, its starts in the corners
    lda !DKIND
    beq .out
    jsr corners
    ldx.w #142
-   lda.l !T_KEEP,x
    beq +
    sta !DC,x
+   dex
    bpl -
.out:
    rts

; ---- the workbench's set-up ----------------------------------------------------
op_setup:
    lda.l $7E0AE7               ; the graphics set of the menus (op $26 takes the stages' one meanwhile)
    sta.l $300000+!set
    lda #$00
    sta.l !on
    sta.l !BMW
    lda #$80
    sta.l $7E0300
    sta.l $002100
    lda #$09                    ; mode 1, BG3 over everything
    sta.l $7E0302
    sta.l $002105
    lda #$48                    ; BG1 (the field) map $4800, tiles 0; BG3 map $4C00, tiles $3000
    sta.l $7E0368
    sta.l $002107
    lda #$4C
    sta.l $7E036A
    sta.l $002109
    lda #$00
    sta.l $00210B
    lda #$03
    sta.l $00210C
    %in()
    ldx.w #$000C
    lda #$00
-   sta.l $7E0306,x
    dex
    bpl -
    lda #$05
    sta.l $7E030F
    ldx.w #$0004
    lda #$00
-   sta.l $7E0313,x
    dex
    bpl -
    lda !rnd                    ; the theme (and a made room, asm/arena.asm ar_new)
    beq .own
    lda !DTHEME
    sta.l !AR
    lda.l $7E0068
    ora #$01
    sta.l !AR+4
    lda.l $7E0069
    sta.l !AR+5
    sep #$10
    ldx #$0C
    lda #$06
    jsl !AR_NEW
    rep #$10
    lda.l !AR
    sta !DTHEME
    sta !shown
    bra .open
.own:
    lda !DTHEME
    sta !shown
    sta.l !AR
    lda #$00
    sta.l !AR+8
.open:
    rep #$30
    lda.w #$0000
    sta.l $7E0319
    sta.l $7E031B
    sta.l $7E031D
    lda.w #$03FF
    sta.l $7E031F
    sta.l $7E0321
    sta.l $7E0323
    jsl !AR_OPEN
    rep #$30
    lda.w #!GFX_BANK            ; the letters
    ldx.w #!GFX_SRC
    ldy.w #!GFX_DST
    jsl !UNPACK
    rep #$30
    lda.w #$0000
    sta.l $002116
    sep #$20
    lda #$80
    sta.l $002115
    rep #$20
    ldx.w #$0010                ; tile 0: empty
    lda.w #$0000
-   sta.l $002118
    dex
    bne -
    lda.w #$3000
    sta.l $002116
    lda.w #!GFX_DST
    sta.l $004302
    lda.w #!GFX_FONT
    sta.l $004305
    sep #$20
    lda #$7F
    sta.l $004304
    lda #$01
    sta.l $004300
    lda #$18
    sta.l $004301
    lda #$01
    sta.l $00420B
    lda #$00                    ; colors 0-31
    sta.l $002121
    ldx.w #$0000
-   lda.l !T_COLORS,x
    sta.l $002122
    sta.l $7E2910,x
    inx
    cpx.w #64
    bcc -
    lda !rnd
    beq .out
    stz !rnd
    jsr from_room
    lda #$01
    sta !chg
.out:
    %out()
    rtl

; the room asm/arena.asm made (its first layout, its head at blob + $2100) -> the draft
from_room:
    ldx.w #142
-   lda.l $7F0000+!BLOB+$D10,x
    sta !DC,x
    dex
    bpl -
    ldx.w #$0004
-   lda.l $7F0000+!BLOB+$D10+143,x
    sta !DST,x
    dex
    bpl -
    ldx.w #$0009
-   lda.l $7F0000+!BLOB+$2103,x ; +3 mode, flags, sky, soft blocks, 6 enemies
    sta !DHEAD,x
    dex
    bpl -
    lda.l !AR+9
    sta !DCAST
    lda #$06
    sta !DNF
    jmp keep

op_maps:
    %in()
    lda !set
    sta.l $7E0AE7
    rep #$20                    ; the two lines over the field
    ldx.w #$007E
    lda.w #$0000
-   sta.l $7F0000+!MAP1,x
    dex
    dex
    bpl -
    sep #$20
    jsr field
    jsr texts
    lda #$B6
    sta.l !on
    %out()
    rtl

; ---- a frame of the workbench --------------------------------------------------
op_loop:
    %in()
    lda #$00
    sta.l $7E1037
    jsr pads
    lda !msgt
    beq +
    dec !msgt
    bne +
    jsr texts
+   inc !blink
    lda !blink
    and #$0F
    bne +
    jsr texts
+   lda !menu
    beq +
    jsr menu_keys
    bra ++
+   jsr paint_keys
++  lda.l $7E1037
    beq .again
    lda #$00
    sta.l !on
    %out()
    rtl
.again:
    %out()
    ldx $73                     ; the task comes back to this op next frame (asm/battle_menu.asm sleep)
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

pads:                           ; both pads, raw: BYsS UDLR AXLR
    rep #$20
    lda !held
    sta !prev
    lda.l $000019
    ora.l $00001B
    sta !held
    lda !prev
    eor.w #$FFFF
    and !held
    sta !new
    sep #$20
    lda !held+1
    and #$0F
    sta !dirs
    beq .none
    lda !new+1
    and #$0F
    beq +
    lda #14
    sta !rep
    rts
+   dec !rep
    beq +
    stz !dirs
    rts
+   lda #$04
    sta !rep
.none:
    rts

snd:                            ; A = a sound of group 2
    php
    phb
    sep #$30
    pha
    lda #$80
    pha
    plb
    lda #$02
    xba
    pla
    jsl $C00CED
    plb
    plp
    rts

say:                            ; A = a message
    sta !msg
    lda #!MSG_LEN
    sta !msgt
    lda #$03
    jsr snd
    jmp texts

paint_keys:
    lda !dirs
    beq .still
    lsr a
    bcc +
    inc !cx
+   lsr a
    bcc +
    dec !cx
+   lsr a
    bcc +
    inc !cy
+   lsr a
    bcc +
    dec !cy
+   lda !cx
    bpl +
    lda #12
+   cmp #13
    bcc +
    lda #$00
+   sta !cx
    lda !cy
    bpl +
    lda #10
+   cmp #11
    bcc +
    lda #$00
+   sta !cy
    stz !blink
    lda !held                   ; painting on the way
    bmi .dab
    lda !held+1
    bmi .rub
    jmp texts
.dab:
    jmp paint
.rub:
    jmp erase
.still:
    lda !new                    ; A X L R
    bmi .a
    bit #$40
    bne .x
    bit #$10
    bne .r
    bit #$20
    bne .l
    lda !new+1                  ; B Y select start
    bmi .b
    bit #$40
    bne .y
    bit #$20
    bne .pick
    bit #$10
    bne .start
    rts
.a:
    jsr push
    lda #$01
    jsr snd
    jmp paint
.b:
    jsr push
    lda #$01
    jsr snd
    jmp erase
.x:                             ; turn the piece
    jsr famrec
    lda !var
    inc a
    cmp.l !T_FAMS+1,x
    bcc +
    lda #$00
+   sta !var
    bra .piece
.r:
    lda !fam
    inc a
    cmp #!NFAM
    bcc +
    lda #$00
+   sta !fam
    jsr there
    bcc .r
    bra .other
.l:
    lda !fam
    dec a
    bpl +
    lda #!NFAM-1
+   sta !fam
    jsr there
    bcc .l
.other:
    stz !var
.piece:
    lda #$01
    jsr snd
    jsr brush
    jmp texts
.y:
    jmp undo
.start:
    lda #$01
    sta !menu
    stz !ask
    lda #$04
    jsr snd
    jmp texts
.pick:                          ; the piece under the cursor
    lda !cx
    sta !px
    lda !cy
    sta !py
    jsr cell
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_FAMOF,x
    cmp #$FF
    beq +
    sta !fam
    lda.l !T_VAROF,x
    sta !var
    bra .piece
+   rts

famrec:                         ; X = the record of the brush's family
    lda !fam
    rep #$20
    and.w #$00FF
    asl #3
    tax
    sep #$20
    rts

there:                          ; C set: the family can be painted here (this theme has its pictures)
    jsr famrec
    lda.l !T_FAMS,x
    cmp #!K_START
    bne +
    lda !DKIND
    beq .yes
    bra .no
+   cmp #!K_FOE
    bne +
    lda !DKIND
    bne .yes
    bra .no
+   lda.l !T_FAMS+2,x
    jsr has
    rts
.yes:
    sec
    rts
.no:
    clc
    rts

has:                            ; C set: the theme has the metatile A
    rep #$30
    and.w #$00FF
    asl #3
    tax
    lda.l $7F0000+!BLOB,x
    beq .no
    cpx.w #8*4                  ; the other wall: only if it is another picture
    bne .yes
    cmp.l $7F0000+!BLOB+8*3
    bne .yes
    lda.l $7F0000+!BLOB+8*4+2
    cmp.l $7F0000+!BLOB+8*3+2
    bne .yes
    lda.l $7F0000+!BLOB+8*4+4
    cmp.l $7F0000+!BLOB+8*3+4
    beq .no
.yes:
    sep #$20
    sec
    rts
.no:
    sep #$20
    clc
    rts

; ---- painting --------------------------------------------------------------------
cell:                           ; X = the number of the cell !px, !py
    lda !py
    rep #$20
    and.w #$00FF
    sta !n0
    asl a
    adc !n0
    asl #2
    adc !n0                     ; x 13
    sta !n0
    lda !px
    and.w #$00FF
    adc !n0
    tax
    sep #$20
    rts

onmap:                          ; A = the cell !px, !py as y * 16 + x of the map
    lda !py
    inc a
    asl #4
    sec
    adc !px
    rts

erase:
    lda #$01
    sta !pid
    stz !kind3
    jsr foe_off
    bcc strokes
    jmp done
paint:
    jsr famrec
    lda.l !T_FAMS,x
    cmp #!K_START
    bne +
    jmp start
+   cmp #!K_FOE
    bne +
    jmp foe
+   sta !kind3
    lda !var
    rep #$20
    and.w #$00FF
    sta !n0
    txa
    clc
    adc !n0
    tax
    sep #$20
    lda.l !T_FAMS+2,x
    sta !pid
strokes:                        ; the cell and its mirrored ones
    lda #$03
    sta !m
.one:
    lda !m
    and !mir
    cmp !m
    bne .next
    lda !cx
    sta !px
    lda !cy
    sta !py
    lda !pid
    pha
    lda !m
    lsr a
    bcc +
    lda #12
    sec
    sbc !px
    cmp !px
    beq .skip
    sta !px
    lda !pid
    jsr lr
    sta !pid
+   lda !m
    and #$02
    beq +
    lda #10
    sec
    sbc !py
    cmp !py
    beq .skip
    sta !py
    lda !pid
    jsr ud
    sta !pid
+   jsr place
.skip:
    pla
    sta !pid
.next:
    dec !m
    bpl .one
done:
    jsr pairs
    jsr join
    lda #$01
    sta !chg
    jsr field
    jmp texts

pairs:                          ; a passage without its other end is the ground
    ldx.w #130
-   lda !DC,x
    cmp !DC+12,x
    beq +
    cmp #!P_PASS
    bne ++
    lda #$01
    sta !DC,x
++  lda !DC+12,x
    cmp #!P_PASS
    bne +
    lda #$01
    sta !DC+12,x
+   rep #$20
    txa
    sec
    sbc.w #13
    tax
    sep #$20
    bpl -
    ldx.w #11
-   lda !DC,x
    cmp !DC+130,x
    beq +
    cmp #!P_PASS
    bne ++
    lda #$01
    sta !DC,x
++  lda !DC+130,x
    cmp #!P_PASS
    bne +
    lda #$01
    sta !DC+130,x
+   dex
    bne -
    rts

lr: ; (a 3 x 3 piece keeps its first part: it is placed from there)
    pha
    lda !kind3
    cmp #!K_BIG
    beq +
    pla
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_LR,x
    rts
+   pla
    rts
ud:
    pha
    lda !kind3
    cmp #!K_BIG
    beq +
    pla
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_UD,x
    rts
+   pla
    rts

place:                          ; the piece !pid on !px, !py
    lda !kind3
    cmp #!K_BIG
    beq .big
    cmp #!K_PASS
    beq .passage
    jsr cell
    lda !pid
    jsr may
    bcs .out
    jsr cell
    lda !pid
    jmp put
.out:
    rts
.passage:                       ; (features/gimmicks.py "pass") 1 across, 2 up and down: both ends, 8 at most
    ldx.w #142
    ldy.w #$0000
-   lda !DC,x
    cmp #!P_PASS
    bne +
    iny
+   dex
    bpl -
    cpy.w #16
    bcs .room
    lda !var
    bne .updown
    stz !px
    jsr .end
    bcs .out
    lda #12
    sta !px
    jmp .end
.updown:
    lda !px                     ; (a corner's goes across)
    beq .room
    cmp #12
    beq .room
    stz !py
    jsr .end
    bcs .out
    lda #10
    sta !py
.end:
    jsr cell
    lda !pid
    jsr may
    bcs .out
    jsr cell
    lda !pid
    jsr put
    clc
    rts
.big:
    lda !px                     ; 3 x 3: inside the field, on nobody's place
    beq .room
    cmp #12
    beq .room
    lda !py
    beq .room
    cmp #10
    beq .room
    jsr cell
    stx !w0
    ldy.w #$0008
-   jsr part
    lda #$03
    phy
    jsr may
    ply
    bcs .out
    dey
    bpl -
    ldy.w #$0008
-   jsr part
    tya
    clc
    adc !pid
    phy
    jsr put
    ply
    dey
    bpl -
    rts
.room:
    lda #!M_ROOM
    jmp say

part:                           ; X = the cell of part Y of the 3 x 3 piece round the cell !w0
    phy
    tyx
    lda.l !T_PDX,x
    sta !n0
    lda #$00
    bit !n0
    bpl +
    dec a
+   sta !n0+1
    rep #$20
    lda !w0
    clc
    adc !n0
    tax
    sep #$20
    ply
    rts

may:                            ; C set: the id A cannot stand on the cell X (told)
    sta !n1
    rep #$20
    and.w #$00FF
    phx
    tax
    sep #$20
    lda.l !T_SOLID,x
    sta !n1+1
    plx
    lda !DKIND
    beq .battle
    lda.l !T_KEEP,x
    beq .ok
    lda !n1                     ; (the ways round the corners and the exit: only the ground)
    cmp #$01
    beq .no2
    cmp #$07
    beq .no2
    lda #!M_KEEP
    bra .no
.battle:
    lda !n1+1
    beq .ok
    jsr startat
    bcc .ok
    lda #!M_START
.no:
    jsr say
.no2:
    sec
    rts
.ok:
    clc
    rts

startat:                        ; C set, Y = the start on the cell X
    lda.l !T_MAPOF,x
    ldy.w #$0004
-   cmp !DST,y
    beq +
    dey
    bpl -
    clc
    rts
+   sec
    rts

put:                            ; the id A into the cell X: what stood there goes whole
    pha
    phx
    lda !DC,x
    jsr partof
    beq .clear
    dec a                       ; its middle
    sta !w2
    rep #$20
    and.w #$00FF
    stx !w3
    tax
    sep #$20
    lda.l !T_PDX,x
    sta !n0
    lda #$00
    bit !n0
    bpl +
    dec a
+   sta !n0+1
    rep #$20
    lda !w3
    sec
    sbc !n0
    ldx !w0
    phx
    sta !w0
    ldx !w3
    sep #$20
    lda !DC,x                   ; its first part's id
    sec
    sbc !w2
    sta !w2
    ldy.w #$0008
-   jsr part
    cpx.w #143
    bcs +
    tya
    clc
    adc !w2
    cmp !DC,x
    bne +
    lda #$01
    sta !DC,x
+   dey
    bpl -
    plx
    stx !w0
.clear:
    plx
    pla
    sta !DC,x
    rep #$20                    ; nobody stands in a wall
    and.w #$00FF
    phx
    tax
    sep #$20
    lda.l !T_SOLID,x
    plx
    cmp #$00
    beq +
    lda.l !T_MAPOF,x
    jsr foe_gone
+   rts

partof:                         ; A = an id -> its place in a 3 x 3 piece (1-9), 0 none (Z). X kept
    phx
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_PART,x
    plx
    cmp #$00
    rts

foe_off:                        ; the enemy under the cursor away: C set if there was one
    lda !DKIND
    bne +
    clc
    rts
+
    lda !cx
    sta !px
    lda !cy
    sta !py
    jsr onmap
foe_gone:                       ; the enemy on the map's cell A away. X kept
    phx
    sta !n1
    ldy.w #$0000
-   tya
    cmp !DNF
    bcs .none
    lda !DFOES,y
    cmp !n1
    beq .got
    iny
    bra -
.got:
    dec !DNF                    ; the last one takes its place
    lda !DNF
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda !DFOES,x
    sta !DFOES,y
    plx
    sec
    rts
.none:
    plx
    clc
    rts

here:                           ; X = the cursor's cell
    lda !cx
    sta !px
    lda !cy
    sta !py
    jmp cell

bare:                           ; the cell X becomes ground if it is solid
    lda !DC,x
    rep #$20
    and.w #$00FF
    phx
    tax
    sep #$20
    lda.l !T_SOLID,x
    plx
    cmp #$00
    beq +
    lda #$01
    jmp put
+   rts

start:                          ; a start: who stands there goes to its old place
    jsr here
    jsr bare
    lda !var
    rep #$20
    and.w #$00FF
    sta !w1
    sep #$20
    ldx !w1
    lda !DST,x
    sta !w2
    jsr here
    jsr startat
    bcc +
    lda !w2
    sta !DST,y
+   lda.l !T_MAPOF,x
    ldx !w1
    sta !DST,x
    jmp done

foe:
    jsr here
    lda.l !T_KEEP,x
    beq +
    lda #!M_KEEP
    jmp say
+   jsr onmap
    jsr foe_gone
    lda !DNF
    cmp #$06
    bcc +
    lda #!M_FOES
    jmp say
+   jsr here
    jsr bare
    lda !DNF
    rep #$20
    and.w #$00FF
    tay
    sep #$20
    jsr onmap
    sta !DFOES,y
    inc !DNF
    jmp done

; powder and belts take the shape their neighbours ask for
join:
    ldx.w #142
.cell:
    phx
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_AUTO,x
    bne +
    jmp .next
+   sta !w2
    rep #$20
    lda $01,s
    asl #2
    tax                         ; X = its neighbours: left, below, right, above
    sep #$20
    lda !w2
    cmp #$01
    bne .belt
    stz !w3
    ldy.w #$0004
-   lda.l !T_NB,x
    jsr auto
    cmp #$01                    ; C set = something; powder?
    beq +
    clc
    bra ++
+   sec
++  ror !w3
    inx
    dey
    bne -
    lda !w3
    lsr #4
    rep #$20
    and.w #$000F
    tax
    sep #$20
    lda.l !T_JOIN,x
    bra .set
.belt:
    sec
    sbc #$02
    sta !w2                     ; the way it goes (0 right, 1 up, 2 left, 3 down)
    rep #$20
    and.w #$0003
    sta !n0
    phx
    txa
    clc
    adc !n0
    tax
    sep #$20
    lda.l !T_NB,x               ; one straight behind it wins
    plx
    jsr auto
    sec
    sbc #$02
    cmp !w2
    beq .straight
    ldy.w #$0000
-   lda.l !T_NB,x
    jsr auto
    sec
    sbc #$02
    sta !w3
    tya
    cmp !w3
    beq .bend
.no:
    inx
    iny
    cpy.w #$0004
    bcc -
.straight:
    lda !w2
    sta !w3
.bend:
    lda !w3                     ; 4 * the way it comes + the way it goes
    asl #2
    ora !w2
    rep #$20
    and.w #$000F
    tax
    sep #$20
    lda.l !T_BEND,x
.set:
    plx
    sta !DC,x
    phx
.next:
    plx
    dex
    bmi +
    jmp .cell
+   rts

auto:                           ; A = a cell ($FF none) -> its !T_AUTO. X, Y kept
    cmp #$FF
    beq .none
    phx
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_AUTO,x
    plx
    rts
.none:
    lda #$00
    rts

; ---- undo ------------------------------------------------------------------------
hpage:                          ; X = the page !htop of the ring
    lda !htop
    and #!HN-1
    xba
    lda #$00
    rep #$20
    tax
    sep #$20
    rts
push:
    jsr hpage
    ldy.w #$0000
    rep #$20
-   lda !D,y
    sta.l $7F6000,x
    inx
    inx
    iny
    iny
    cpy.w #166
    bcc -
    sep #$20
    inc !htop
    lda !hcnt
    cmp #!HN
    bcs +
    inc !hcnt
+   rts
undo:
    lda !hcnt
    bne +
    lda #!M_UNDO
    jmp say
+   dec !hcnt
    dec !htop
    jsr hpage
    lda !DTHEME
    pha
    ldy.w #$0000
    rep #$20
-   lda.l $7F6000,x
    sta !D,y
    inx
    inx
    iny
    iny
    cpy.w #166
    bcc -
    sep #$20
    lda #$03
    jsr snd
    pla
    cmp !DTHEME
    beq +
    lda #$04
    sta.l $7E1037
    rts
+   jsr field
    jmp texts

; ---- the menu --------------------------------------------------------------------
menu_keys:
    lda !dirs
    bit #$0C
    beq .side
    bit #$08
    bne .up
    lda !mrow
    inc a
    cmp #!MROWS
    bcc +
    lda #$00
    bra +
.up:
    lda !mrow
    dec a
    bpl +
    lda #!MROWS-1
+   sta !mrow
    stz !ask
    lda #$01
    jsr snd
    jmp texts
.side:
    and #$03
    beq .button
    sta !w3                     ; 1 right, 2 left
    lda !mrow
    rep #$20
    and.w #$00FF
    asl a
    tax
    sep #$20
    jsr (.turn,x)
    lda #$01
    jsr snd
    jmp texts
.button:
    lda !new+1
    bmi .close
    and #$10
    bne .ok
    lda !new
    bmi .ok
    rts
.close:
    stz !menu
    lda #$03
    jsr snd
    jmp texts
.ok:
    lda !mrow
    rep #$20
    and.w #$00FF
    asl a
    tax
    sep #$20
    jmp (.go,x)
.turn:
    dw t_none,t_none,t_theme,t_soft,t_cast,t_lay,t_none,t_mir,t_none,t_none
.go:
    dw g_test,g_save,g_theme,g_none,g_none,g_lay,g_random,g_none,g_clear,g_exit

t_none:
g_none:
    rts
range:                          ; A one step in !w3's way inside 0 .. !w2 - 1
    pha
    lda !w3
    lsr a
    pla
    bcc +
    inc a
    cmp !w2
    bcc ++
    lda #$00
++  rts
+   dec a
    bpl +
    lda !w2
    dec a
+   rts
t_theme:
    lda #24
    sta !w2
    lda.l $300000+!shown
    jsr range
    sta.l $300000+!shown
    rts
t_soft:
    jsr push
    lda #81
    sta !w2
    lda !DSOFT
    jsr range
    sta !DSOFT
    lda #$01
    sta !chg
    rts
t_cast:
    lda #!CASTS
    sta !w2
    lda !DCAST
    jsr range
    sta !DCAST
    lda #$01
    sta !chg
    rts
t_lay:
    lda #$05
    sta !w2
    lda !lay
    jsr range
    sta !lay
    rts
t_mir:
    lda #$04
    sta !w2
    lda !mir
    jsr range
    sta !mir
    rts

g_ok:
    stz !menu
    lda #$04
    jmp snd
g_test:
    jsr check
    bcs +
    jsr g_ok
    lda #$02
    sta !test
    lda !DKIND
    eor #$01
    clc
    adc #$05                    ; 5 normal, 6 battle
    sta.l $7E1037
+   rts
g_save:
    jsr head
    lda !slot
    xba
    lda #$00
    rep #$20
    tax
    sep #$20
    jsr store
    stz !chg
    jsr g_ok
    lda #!M_SAVED
    sta !msg
    lda #!MSG_LEN
    sta !msgt
    jmp texts
g_theme:                        ; the field in another theme: what it does not have becomes a wall / the ground
    lda.l $300000+!shown
    cmp !DTHEME
    beq +
    jsr push
    lda.l $300000+!shown
    sta !DTHEME
    lda #$01
    sta !chg
    jsr g_ok
    lda #$04
    sta.l $7E1037
+   rts
g_lay:                          ; one of the theme's own five layouts
    jsr push
    ldx.w #!BLOB+$D10
    lda !lay
    beq +
    sta !w2
-   rep #$20
    txa
    clc
    adc.w #149
    tax
    sep #$20
    dec !w2
    bne -
+   ldy.w #$0000
-   lda.l $7F0000,x
    sta !DC,y
    inx
    iny
    cpy.w #143
    bcc -
    ldy.w #$0000
-   lda.l $7F0000,x
    sta !DST,y
    inx
    iny
    cpy.w #$0005
    bcc -
    lda.l $7F0000,x
    sta !DSOFT
    lda.l $7F0000+!BLOB+$D02
    sta !DHEAD+2
    jsr keep
    jsr foes_ok
    jsr g_ok
    jmp done
g_random:
    jsr push
    lda #$01
    sta !rnd
    jsr g_ok
    lda #$04
    sta.l $7E1037
    rts
g_clear:
    jsr push
    jsr grid
    stz !DHEAD+2
    jsr keep
    jsr foes_ok
    jsr g_ok
    jmp done
g_exit:
    lda !chg
    beq +
    lda !ask
    bne +
    inc !ask
    lda #!M_UNSAVED
    jmp say
+   jsr g_ok
    lda #$07
    sta.l $7E1037
    rts

foes_ok:                        ; the enemies whose place is a wall now are gone
    ldx.w #142
-   lda !DC,x
    rep #$20
    and.w #$00FF
    phx
    tax
    sep #$20
    lda.l !T_SOLID,x
    plx
    cmp #$00
    beq +
    lda.l !T_MAPOF,x
    jsr foe_gone
+   dex
    bpl -
    rts

lack:                           ; pieces this theme does not have: a wall or the ground
    ldx.w #142
-   phx
    lda !DC,x
    jsr has
    bcs +
    plx
    phx
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_SOLID,x
    plx
    phx
    cmp #$01
    lda #$01
    bcc ++
    lda #$03
++  sta !DC,x
+   plx
    dex
    bpl -
    rts

; what the engine has to run ($0F64, the G_* flags): features/gimmicks.py head
head:
    stz !DHEAD
    stz !DHEAD+1
    ldx.w #142
-   phx
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_FLAG,x
    ora !DHEAD+1
    sta !DHEAD+1
    lda.l !T_MODE,x
    beq +
    cmp #$01
    beq ++
    lda !DHEAD
    bne +
    lda #$02
++  sta !DHEAD
+   plx
    dex
    bpl -
    lda !DHEAD+2
    beq +
    lda !DHEAD+1
    ora #$80
    sta !DHEAD+1
+   rts

; ---- can it be played? C set: no (told) ------------------------------------------
check:
    jsr head
    lda !DKIND
    beq +
    lda !DNF
    bne +
    lda #!M_NOFOE
    bra .no
+   stz !m                      ; every start in turn
.start:
    lda !m
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda !DST,x
    jsr walk
    ldx.w #$0000                ; the others can be reached
-   lda !DST,x
    jsr far
    cmp #$FF
    beq .shut
    inx
    cpx.w #$0005
    bcc -
    lda !DKIND
    beq .cover
    ldy.w #$0000                ; the enemies too, none next to a start
-   tya
    cmp !DNF
    bcs .cover
    lda !DFOES,y
    phy
    jsr far
    ply
    cmp #$FF
    beq .shut
    iny
    cmp #$05
    bcs -
    lda !m
    cmp #$04                    ; (the fifth place is nobody's in the Normal Game)
    beq -
    lda #!M_NEAR
    bra .no
.shut:
    lda #!M_SHUT
.no:
    jsr say
    sec
    rts
.cover:                         ; a place out of its first bomb's lines
    ldx.w #142
-   lda.l $7FA000,x
    cmp #$05
    bcs +
    lda.l !T_MAPOF,x
    eor !w3
    sta !n0
    and #$0F
    beq +
    lda !n0
    and #$F0
    bne .safe
+   dex
    bpl -
    lda #!M_COVER
    bra .no
.safe:
    inc !m
    lda !m
    cmp #$05
    bcs +
    jmp .start
+   clc
    rts

far:                            ; A = a place on the map -> its steps ($FF never). X kept
    phx
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_CELLOF,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l $7FA000,x
    plx
    cmp #$00
    rts

walk:                           ; the steps from the place A (!w3) to every cell: $7F:A000, through soft blocks (a fixed one: + 16)
    sta !w3
    ldx.w #142
    lda #$FF
-   sta.l $7FA000,x
    dex
    bpl -
    lda !w3
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_CELLOF,x
    sta.l $7FA100
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda #$00
    sta.l $7FA000,x
    ldx.w #$0000                ; the queue: read, end
    ldy.w #$0001
    sty !w0
.next:
    cpx !w0
    bcs .out
    phx
    lda.l $7FA100,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l $7FA000,x
    inc a
    sta !w2
    rep #$20
    txa
    asl #2
    tax
    sep #$20
    ldy.w #$0004
.way:
    phx
    lda.l !T_NB,x
    cmp #$FF
    beq .no
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l $7FA000,x
    cmp #$FF
    bne .no
    phx
    lda !DC,x
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !T_SOLID,x
    plx
    cmp #$01
    beq .no
    cmp #$02
    lda !w2
    bcc +
    ora #$10
+   sta.l $7FA000,x
    txa
    ldx !w0
    sta.l $7FA100,x
    inx
    stx !w0
.no:
    plx
    inx
    dey
    bne .way
    plx
    inx
    bra .next
.out:
    rts

; ---- to the field ----------------------------------------------------------------
cr_hand:                        ; stage A (24-) goes to a battle (asm/battle_menu.asm hand_over): the draft while it is tested
    %in()
    jsr page
    lda !test
    beq +
    ldx.w #$0000
+   jsr room
    %out()
    rtl

room:                           ; the slot at page X for asm/arena.asm
    lda !DTHEME,x
    sta.l !AR
    lda !DCAST,x
    sta.l !AR+9
    lda !DNF,x
    sta.l !AR+$D
    lda #$00
    sta.l !AR+1
    sta.l !AR+6
    sta.l !AR+$C
    sta.l !AR+$E
    lda #$FF
    sta.l !AR+$B
    rep #$20
    txa
    xba
    sep #$20
    sta.l !AR+$A
    lda #$B6
    sta.l !AR+8
    rts

op_battle:
    %in()
    lda !slot
    clc
    adc #23
    sta.l !cst
    %out()
    jsl !BM_HAND
    lda #$01                    ; one win is enough here
    sta.l $7E6259
    rtl

op_normal:
    %in()
    jsr clean
    ldx.w #$0000
    jsr room
    phb                         ; SB5's player reset: a new game's things
    lda #$7E
    pha
    plb
    sep #$30
    jsl $C4286F
    rep #$10
    sep #$20
    plb
    lda #$01
    sta.l !MW+$07
    sta.l !MW+$3C
    sta.l $7E012C
    lda #$02                    ; a run of asm/modes.asm that comes back to us (!EN)
    sta.l !MW+$03
    sta.l !MW+$40
    lda #$00
    sta.l !MW+$0D
    sta.l !MW+$46
    sta.l !MW+$47
    sta.l !MW+$48
    sta.l !MW+$49
    sta.l !MW+$4D
    sta.l !MW+$42
    sta.l $7E6258
    sta.l $7FF001
    lda !slot                   ; ROUND n (13: no digit)
    dec a
    sta.l !MW+$41
    inc a
    ldx.w #$0D0D
    cmp #10
    bcc +
    sbc #10
    ldx.w #$010D
+   sta.l !MW+$4C
    rep #$20
    txa
    sta.l !MW+$4A
    sep #$20
    lda #$01
    sta.l $7E35B2
    %out()
    rtl

clean:                          ; tile 0 empty again: SB5's stages count on it
    lda #$80
    sta.l $002100
    sta.l $002115
    rep #$20
    lda.w #$0000
    sta.l $002116
    ldx.w #$0010
-   sta.l $002118
    dex
    bne -
    sep #$20
    rts

; ---- drawing ---------------------------------------------------------------------
field:
    jsr lack
    ldx.w #147                  ; the draft as the blob's sixth layout, drawn as the game does
-   lda !DC,x
    sta.l $7F0000+!BLOB+$D10+5*149,x
    dex
    bpl -
    lda #$05
    sta.l !AR+1
    jsl !AR_GRID
    lda #$00
    sta.l !AR+1
    rep #$30
    ldx.w #$0000                ; 208 metatiles
    ldy.w #$0080                ; (map row 2)
.cell:
    phx
    lda.l $7E2500,x
    and.w #$00FF
    asl #3
    tax
    lda.l $7F0000+!BLOB,x
    sta !n0
    lda.l $7F0000+!BLOB+2,x
    sta !n1
    lda.l $7F0000+!BLOB+4,x
    sta !w2
    lda.l $7F0000+!BLOB+6,x
    tyx
    sta.l $7F0000+!MAP1+66,x
    lda !w2
    sta.l $7F0000+!MAP1+64,x
    lda !n1
    sta.l $7F0000+!MAP1+2,x
    lda !n0
    sta.l $7F0000+!MAP1,x
    iny
    iny
    iny
    iny
    tya
    and.w #$003F
    bne +
    tya
    clc
    adc.w #64
    tay
+   plx
    inx
    cpx.w #208
    bcc .cell
    sep #$20
brush:                          ; the brush's picture in the first two lines
    jsr famrec
    lda.l !T_FAMS,x
    cmp #!K_START
    bcc +
    lda #$01                    ; (a start, an enemy: the ground)
    bra ++
+   cmp #!K_BIG
    bne +
    lda.l !T_FAMS+2,x           ; (a big piece: its middle)
    clc
    adc #$04
    bra ++
+   lda !var
    rep #$20
    and.w #$00FF
    sta !n0
    txa
    clc
    adc !n0
    tax
    sep #$20
    lda.l !T_FAMS+2,x
++  rep #$20
    and.w #$00FF
    asl #3
    tax
    lda.l $7F0000+!BLOB,x
    sta.l $7F0000+!MAP1+2
    lda.l $7F0000+!BLOB+2,x
    sta.l $7F0000+!MAP1+4
    lda.l $7F0000+!BLOB+4,x
    sta.l $7F0000+!MAP1+66
    lda.l $7F0000+!BLOB+6,x
    sta.l $7F0000+!MAP1+68
    sep #$20
    lda.l !dirty
    ora #$02
    sta.l !dirty
    rts

string:                         ; the string A at !dp, attributes !at
    pha
    jsl !MD_LANG
    rep #$20
    and.w #$00FF
    tax                         ; (Y kept, X = the language)
    lda $01,s
    and.w #$00FF
    asl a
-   dex
    bmi +
    clc
    adc.w #2*!NSTR
    bra -
+   tax
    lda.l !T_STR,x
    tax
    sep #$20
    pla
-   lda.l !DATA0,x
    cmp #$FF
    beq +
    phx
    ldx !dp
    clc
    adc !at
    sta.l $7F0000+!TXT,x
    lda !at+1
    sta.l $7F0000+!TXT+1,x
    inx
    inx
    stx !dp
    plx
    inx
    bra -
+   rts

digit:                          ; the number A (0-99) at !dp
    ldy.w #$0000
-   cmp #10
    bcc +
    sbc #10
    iny
    bra -
+   pha
    tya
    beq +
    jsr .one
+   pla
.one:
    ldx !dp
    clc
    adc #!DIGIT0
    adc !at
    sta.l $7F0000+!TXT,x
    lda !at+1
    sta.l $7F0000+!TXT+1,x
    inx
    inx
    stx !dp
    rts

texts:
    rep #$30
    ldx.w #$06FE
    lda.w #$0000
-   sta.l $7F0000+!TXT,x
    dex
    dex
    bpl -
    sep #$20
    lda !msgt                   ; first line: the piece, or a message
    beq +
    lda.b #!A_SEL
    ldx.w #2*4
    stx !dp
    stz !at
    sta !at+1
    lda !msg
    clc
    adc.b #!STR_MSG
    jsr string
    bra ++
+   ldx.w #2*4
    stx !dp
    stz !at
    lda.b #!A_LABEL
    sta !at+1
    jsr famrec
    lda.l !T_FAMS+6,x
    jsr string
    jsr famrec
    lda.l !T_FAMS+1,x           ; which of its ways
    cmp #$02
    bcc ++
    ldx !dp
    inx
    inx
    stx !dp
    lda !var
    inc a
    jsr digit
++  ldx.w #64+2*4               ; second line: soft blocks, enemies
    stx !dp
    lda.b #!A_VALUE
    sta !at+1
    lda.b #!STR_HELP
    jsr string
    lda.b #!GN                  ; (letters on a dark box from here on)
    sta !at
    jsr marks
    lda !menu
    beq +
    jsr menu
+   lda.l !dirty
    ora #$01
    sta.l !dirty
    rts

spot:                           ; !dp = the text cell of the map's place A
    pha
    and #$F0                    ; y * 16 -> line 2 * y + 2
    rep #$20
    and.w #$00FF
    asl #3                      ; y * 128
    clc
    adc.w #128
    sta !dp
    sep #$20
    pla
    rep #$20
    and.w #$000F
    asl #2
    clc
    adc !dp
    sta !dp
    sep #$20
    rts

marks:
    lda !DKIND
    bne .foes
    ldx.w #$0000                ; the starts: 1P ...
-   phx
    lda !DST,x
    jsr spot
    lda.b #!A_SEL
    sta !at+1
    lda $01,s
    inc a
    jsr digit
    lda.b #!STR_P
    jsr string
    plx
    inx
    cpx.w #$0005
    bcc -
    bra .cursor
.foes:
    lda #$67                    ; the exit
    jsr spot
    lda.b #!A_SEL
    sta !at+1
    lda.b #!STR_EXIT
    jsr string
    ldx.w #$0000
-   txa
    cmp !DNF
    bcs .cursor
    phx
    lda !DFOES,x
    jsr spot
    lda.b #!A_VALUE
    sta !at+1
    lda.b #!STR_FOE
    jsr string
    plx
    phx
    txa
    inc a
    jsr digit
    plx
    inx
    bra -
.cursor:
    lda !menu
    bne .out
    lda !blink                  ; its corners, blinking
    and #$10
    bne .out
    lda !cx
    sta !px
    lda !cy
    sta !py
    jsr onmap
    jsr spot
    rep #$20
    ldx !dp
    lda.w #(!A_SEL<<8)|!G_CORNER
    sta.l $7F0000+!TXT,x
    ora.w #$4000
    sta.l $7F0000+!TXT+2,x
    ora.w #$8000
    sta.l $7F0000+!TXT+66,x
    and.w #$BFFF
    sta.l $7F0000+!TXT+64,x
    sep #$20
.out:
    rts

menu:
    rep #$20                    ; the box
    ldx.w #64*!BOXY+2*3
    ldy.w #2*!MROWS+1
.line:
    phx
    lda.w #26
    sta !w0
    lda.w #(!A_LABEL<<8)|!GN
-   sta.l $7F0000+!TXT,x
    inx
    inx
    dec !w0
    bne -
    pla
    clc
    adc.w #64
    tax
    dey
    bne .line
    sep #$20
    stz !m
.row:
    lda !m
    rep #$20
    and.w #$00FF
    xba
    lsr a                       ; x 128
    clc
    adc.w #64*(!BOXY+1)+2*5
    sta !dp
    sta !w1
    sep #$20
    lda.b #!A_LABEL
    pha
    lda !m
    cmp !mrow
    bne +
    pla
    ldx !dp
    lda.b #!G_ARROW+!GN
    sta.l $7F0000+!TXT-4,x
    lda.b #!A_SEL
    sta.l $7F0000+!TXT-3,x
    pha
+   pla
    sta !at+1
    lda !m
    clc
    adc.b #!STR_MENU
    jsr string
    rep #$20
    lda !w1
    clc
    adc.w #2*9
    sta !dp
    lda !m
    and.w #$00FF
    asl a
    tax
    sep #$20
    jsr (.value,x)
    inc !m
    lda !m
    cmp #!MROWS
    bcc .row
    rts
.value:
    dw .none,.none,.theme,.soft,.cast,.lay,.none,.mir,.none,.none
.none:
    rts
.theme:
    lda.l $300000+!shown
    clc
    adc.b #!STR_THEME
    jmp string
.soft:
    lda !DSOFT
    jmp digit
.cast:
    lda !DKIND
    bne +
    lda.b #!STR_NONE
    jmp string
+   lda !DCAST
    clc
    adc.b #!STR_CAST
    jmp string
.lay:
    lda !lay
    inc a
    jmp digit
.mir:
    lda !mir
    clc
    adc.b #!STR_MIR
    jmp string

; ---- the NMI (M/X any, everything kept) ------------------------------------------
cr_nmi:
    php
    sep #$20
    pha
    lda.l !on
    cmp #$B6
    beq +
-   pla
    plp
    rtl
+   lda.l !dirty
    beq -
    rep #$30
    phx
    phy
    phb
    pea $8080
    plb
    plb
    sep #$20
    lda $00213F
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
    lsr a
    bcc +
    lda.w #$00FE
    ldx.w #$4C00
    ldy.w #!TXT
    bra .map
+   lsr a
    bcc .out
    lda.w #$00FD
    ldx.w #$4800
    ldy.w #!MAP1
.map:
    sep #$20
    and.l !dirty
    sta.l !dirty
    lda #$80
    sta $2115
    lda #$01
    sta $4300
    lda #$18
    sta $4301
    lda #$7F
    sta $4304
    rep #$20
    stx $2116
    sty $4302
    lda.w #$0700
    sta $4305
    sep #$20
    lda #$01
    sta $420B
.out:
    rep #$30
    plb
    ply
    plx
    sep #$20
    pla
    plp
    rtl
end:
print "SYM end ", hex(end)
