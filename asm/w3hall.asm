; The World 3 Hall as a stage (tools/sb6/features/world3.py hall_record, stage !HALL): SB6 Unity's Stage_World3Hall with
; World3HallPortalSelectionController / StagePreIntroPlayersWalk. The four seats stand at Unity's spots (row 10; P3 / P4
; beside P1 / P2: asm/coop_e4.asm anchors), held; P1's pad chooses an open portal (left / right: the next open one, in
; Unity's clockwise order), A or Start: everyone walks there (x first, then y, as Unity's PlayPortalEntry: their pads),
; each seat gone into it (hidden), then the stage plays ($1031 = the portal's stage, $1D1E = 4: what op 0F does: items and
; Louies kept, as from one stage to the next). B: back to the world map ($631A = 1: asm/world3.asm w3_reset keeps the items).
;
; hall_start (world1.s op FF 1A F6 0F (15), the Hall's type 04 root): starts hall_task (the beams, then the selected one's cursor).
; hall_pads (JSL from world1's intro_pads: main loop, after the pad reader; M/X 8-bit): the input and the walk.
; hall_fix (A = stage, from world1's stage_last): the Hall is never the map's stage: !FOCUS instead.
; State $7F:FDE4-$7F:FDEB (docs/FREE_SPACE.md); !FOCUS is set by the map's START (asm/world3.asm w3_play) and a World 3
; stage's end (w3_exit), read at the Hall's start.

asar 1.90
hirom
org !ORG

!ST    = $7FFDE4            ; 0 waiting for the map, 1 choosing, 2 walking, 3 leaving, 4 a boss chosen: the portals close, the picture is held
!SEL   = $7FFDE5            ; the chosen portal (index in stages)
!T     = $7FFDE6            ; frames
!IN    = $7FFDE7            ; seats gone into the portal (bits)
!FOCUS = $7FFDE8            ; stage chosen at the start
!TGT   = $7FFDE9            ; the portal's cell (16 row + column)
!S0    = $7FFDEA            ; scratch
!S1    = $7FFDEB
!BT    = $7FFDEC            ; frames before the beams are drawn (their tiles: stage_anim's flames, one entry a frame)
!OFF   = $7FFDED            ; the displayed cursor, $FF none
!CM    = $7FE020            ; the chip's parts shown (bits: part n = stage 3-(n+1); 1-7's / 2-7's clown block, docs/FREE_SPACE.md)
!CLR   = $7FE021            ; parts of cleared stages
!RV    = $7FE022            ; $80 + the part revealed (a first clear), 0 none
!RVT   = $7FE023            ; its frames (word)
!CNEW  = $7FE025            ; (parts wanted; then the tile's index old / new, scratch word, slot, bit)
!CIO   = $7FE026
!CIN   = $7FE027
!CQ    = $7FE028
!CJ    = $7FE02A
!CB    = $7FE02C
!KEY   = $7FE02E
!REP   = $7FE02F
!CL    = (!CHIPBANK<<16)
!CWAIT = 20                 ; frames after the map before the parts are drawn (SB5 still loads the stage then)
!RVCELEB = 141              ; the reveal: the reverse celebration (w3celeb FRAMES), 6 blinks of 16 frames, the chimes
!RVBLINK = 96
!BIAS  = $40
!BWAIT = 22                 ; frames after the map before the beams are drawn (after the chip, and their tiles sent)
!CLOSE = 5                  ; frames between two portals closing
!WALKMAX = 250            ; (frames: the walk gives up, the stage starts)

hall_start:
    php
    sep #$30
    lda #$00
    sta.l !ST
    sta.l !KEY
    sta.l !REP
    sta.l !T
    sta.l !IN
    sta.l !BT
    lda #$FF
    sta.l !OFF
    jsr chip_start
    jsl !ANIMSTART              ; (the beams' tiles in BG1 $010-$07F, as a stage's flames: asm/stage_anim.asm)
    sep #$30
    jsl $C020A1
    dl hall_task
    db $60
    plp
    rtl

hall_task:
    php
    sep #$30
    lda.l $7E1031
    cmp #!HALL
    beq +
    jsl $C021CE
    plp
    rtl
+   lda.l !ST
    bne .on
    lda.l $7E1052               ; the map is in
    beq .out
    lda $1D50                   ; no enemy: SB5's clear task must not run
    clc
    adc #!BIAS
    sta $1D50
    phb                         ; the Hall's music at once (no start jingle, no wait: its record has no type 0E
    lda #$80                    ; script; group 0 id 6, as 3-1's 42 06 00; the sound API wants DB $80)
    pha
    plb
    lda #$00
    xba
    lda #$06
    jsl $C00CED
    sep #$30
    plb
    jsr first
    lda #$01
    sta.l !ST
.on:
    lda.l !ST
    cmp #$04
    bne +
    jsr closing
    plp
    rtl
+   jsr cursor
    jsr chip
    lda.l !BT
    cmp #!BWAIT
    beq .out
    cmp #!BWAIT-1
    bcc +
    lda.l $7FFBE7               ; (then only once asm/stage_anim.asm has sent the beams' tiles: !FLSIZE bytes)
    bne .out
    rep #$20
    lda.l $7FFBE3
    cmp.w #!FLSIZE
    sep #$20
    bcc .out
    lda #!BWAIT-1
+   inc a
    sta.l !BT
    cmp #!BWAIT
    bne .out
    jsr beams
.out:
    plp
    rtl

; every open portal's beam: its cells get the portals picture's metatiles (world3.hall_code: pofs = per portal the
; offset of its [cell, id] ... $FF list in pcells)
beams:
    lda #$00
    sta.l !S1
-   lda.l !S1
    tax
    lda.l stages,x
    jsl !LOCKED
    bcs +
    lda.l !S1
    ldy #$01
    jsr portal
+   lda.l !S1
    inc a
    sta.l !S1
    cmp #!NP-1
    bcc -
exit_label:
    lda #!NP-1
    ldy #$01
    bra portal

; Lists 0..6 are beams, 7 is EXIT, 8..16 are the nine selection overlays, 17 the label's "WORLD 3" (a portal chosen).
overlay:
    clc
    adc #!NP
portal:
    tax
    lda.l pofs,x
    tax
portal_draw:
    lda $9B
    pha
    rep #$20
    lda $99
    pha
    lda.w #!BEAMS
    sta $99
    sep #$20
    lda.b #!BEAMS>>16
    sta $9B
-   lda.l pcells,x
    cmp #$FF
    beq .end
    phx
    pha
    lda #!BLANK
    cpy #$02                    ; (2: nothing there, a portal closed)
    beq +
    cpy #$00
    bne .normal
    lda.l pcells+1,x
    inc a                       ; paired background for this overlay
    bra +
.normal:
    lda.l pcells+1,x
+   plx
    stx $AE
    phy
    pha
    lda #$01                    ; BG1 (the flames' layer over the BG2 field)
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    ply
    plx
    inx
    inx
    bra -
.end:
    lda $1B7C                   ; (the field's layer back, as SB5 leaves it)
    jsl $C007B8
    sep #$30
    rep #$20
    pla
    sta $99
    sep #$20
    pla
    sta $9B
    rts

; A boss's portal chosen (3-7, 3-8: fought here, in the Hall; Unity's World3HallStageSevenSequence): nobody walks, the portals
; close one by one, then asm/w3fight.asm holds the picture (!HOLD) while the fight loads.
closing:
    jsr chip
    lda.l !T
    inc a
    sta.l !T
    cmp #!CLOSE*(!NP+1)+1
    bcs .held
    ldx #$00                    ; every !CLOSE frames one list: the cursor's overlay and label, then each portal, EXIT
-   cmp.l closeat,x
    beq .one
    inx
    cpx #!NP+1
    bne -
    rts
.one:
    txa
    bne .portal
    lda.l !OFF
    bmi .no
    ldy #$00
    jsr overlay
    ldy #$02
    lda #!NP+!NP+1
    jsr portal
    lda #$FF
    sta.l !OFF
.no:
    rts
.portal:
    dec a
    ldy #$02
    jmp portal
.held:
    lda.l $7FF01C               ; (asm/w3fight.asm !HOLD)
    bne +
    inc a
    sta.l $7FF01C
    rts
+   bpl .no                     ; (the players' tiles being put aside)
    lda.l $7E1D1E
    and #$04
    bne .no
    lda.l !FOCUS
    sta.l $7E1031
    lda #$04
    sta.l $7E1D1E
    rts
closeat:
    !n = 1
    while !n < !CLOSE*(!NP+1)+1
    db !n
    !n #= !n+!CLOSE
    endif

; Move the cursor only on selection changes, from the drawing task.
cursor:
    lda.l !BT
    cmp #!BWAIT
    bne .no
    lda #$FF
    sta.l !S0                   ; the new selection
    lda.l !ST
    cmp #$01
    bne +
    lda.l !SEL
    sta.l !S0
+   lda.l !S0
    cmp.l !OFF
    beq .no
    lda.l !OFF
    bmi +
    cmp #!NP
    bne .erase
    jsr exit_label
    bra +
.erase:
    ldy #$00
    jsr overlay
+   lda.l !S0
    sta.l !OFF
    ldy #$00
    cmp #!NP                    ; (EXIT or nothing chosen: no label, as Unity's)
    bcs +
    iny
+   lda #!NP+1
    jsr overlay
    lda.l !S0
    bmi .no
    ldy #$01
    jsr overlay
.no:
    rts

; !SEL = !FOCUS's portal if it is open, else the first open one (X, A changed)
first:
    ldx #$00
-   lda.l stages,x
    cmp.l !FOCUS
    beq +
    inx
    cpx #!NP
    bne -
    ldx #$00
+   txa
    sta.l !S0
-   lda.l stages,x
    jsl !LOCKED
    bcc .ok
    inx
    cpx #!NP
    bne +
    ldx #$00
+   txa
    cmp.l !S0
    bne -
.ok:
    txa
    sta.l !SEL
    jmp target

; !TGT = the portal's cell; !FOCUS = its stage
target:
    lda.l !SEL
    cmp #!NP
    bne +
    rts                         ; EXIT keeps the previous stage focus
+   tax
    lda.l stages,x
    sta.l !FOCUS
    lda.l cells,x
    sta.l !TGT
    rts

; Unity neighbor tables: one row per direction (right, left, down, up).
; Use sequential navigation until the central chip becomes available.
step:
    lda.l stages+7
    jsl !LOCKED
    lda #$00
    bcs +
    lda #36
+   sta.l !S1
    lda.l !KEY
-   lsr a
    bcs +
    pha
    lda.l !S1
    clc
    adc #9
    sta.l !S1
    pla
    bra -
+   lda.l !SEL
    ldy #9
-   clc
    adc.l !S1
    tax
    lda.l neighbors,x
    cmp #!NP
    beq .ok
    tax
    lda.l stages,x
    jsl !LOCKED
    txa
    bcc .ok
    cpx #5
    bne +
    lda.l !SEL
    cmp #!NP
    bne +
    lda.l !KEY
    cmp #1
    bne +
    lda #4
    bra .ok
+   txa
    dey
    bne -
    rts
.ok:
    cmp.l !SEL
    beq +
    sta.l !SEL
    jsr target
    lda #$02                    ; the cursor's sound (group 2 id 1, as the menus')
    xba
    lda #$01
    jsl $C00CED
    sep #$30
+   rts

; carry set while the seats are held (states 0, 1, 3): world1's intro_pads turns them up and keeps them still (hold_up)
hall_pads:
    lda.l $7E1031
    cmp #!HALL
    beq +
    clc
    rtl
+   php
    sep #$30
    lda.l !ST
    cmp #$01
    beq .choose
    cmp #$02
    beq +
    jmp .hold
+   jsr walk
    plp
    clc
    rtl
.choose:
    lda.l !RV                   ; (a part being revealed: Unity's PresentationBlocked)
    beq +
    jmp .hold
+   lda $31                     ; held direction, independent of the cleared pad edges
    and #$0F
    tax
    lda.l directions,x
    cmp.l !KEY
    beq .same
    sta.l !KEY
    cmp #$00                    ; release must not call step
    beq .buttons
    lda #26
    bra .move
.same:
    cmp #$00
    beq .buttons
    lda.l !REP
    dec a
    sta.l !REP
    bne .buttons
    lda #12
.move:
    sta.l !REP
    jsr step
    bra .hold
.buttons:
    lda $36
    and #$81                    ; A / Start: the portal
    beq .back
    lda.l !SEL
    cmp #!NP
    beq .exit
    lda #$00
    sta.l !IN
    sta.l !T
    lda #$02
    sta.l !ST
    lda.l !FOCUS                ; 3-7 and 3-8 are fought here
    cmp #$31
    beq +
    cmp #$6C
    bne ++
+   lda #$04
    sta.l !ST
++
    lda #$02                    ; the menus' accept sound (group 2 id 4)
    xba
    lda #$04
    jsl $C00CED
    sep #$30
    bra .hold
.back:
    lda $36
    and #$08                    ; B: the world map (on the Hall, its stage !FOCUS)
    beq .hold
.exit:
    lda #$03
    sta.l !ST
    lda #$02
    xba
    lda #$03                    ; (the back sound)
    jsl $C00CED
    sep #$30
    lda #$01
    sta.l $7E631A
    lda #$03
    sta.l $7E1031
    lda #$04
    sta.l $7E1D1E
.hold:
    ldx #$04                    ; nobody moves or bombs (the rival slot too)
-   stz $2C,x
    stz $31,x
    stz $36,x
    stz $3B,x
    stz $40,x
    dex
    bpl -
    plp
    sec
    rtl

; every seat in the game walks to the portal's cell, column first, then row; there it is gone (hidden); all gone: the stage
walk:
    ldx #$03
.seat:
    stz $2C,x
    stz $36,x
    stz $31,x
    stz $3B,x
    stz $40,x
    lda.l $7E15A2,x             ; (not in the game)
    bmi .done
    lda.l $7E17FA,x
    bmi .done
    lda.l !IN
    and.l bits,x
    bne .gone
    lda.l $7E16AA,x             ; its cell
    and #$0F
    sta.l !S0
    lda.l !TGT
    and #$0F
    cmp.l !S0
    beq .col
    lda #$01                    ; right
    bcs +
    lda #$02                    ; left
+   bra .press
.col:
    lda.l $7E16AA,x
    and #$F0
    sta.l !S0
    lda.l !TGT
    and #$F0
    cmp.l !S0
    beq .there
    lda #$04                    ; down
    bcs .press
    lda #$08                    ; up
.press:
    sta $31,x
    sta $3B,x
    bra .done
.there:
    lda.l !IN
    ora.l bits,x
    sta.l !IN
.gone:
    jsr gone
.done:
    dex
    bpl .seat
    lda.l !T                    ; everyone gone (or a while gone by): the stage
    inc a
    sta.l !T
    cmp #!WALKMAX
    bcs .leave
    ldx #$03
-   lda.l $7E15A2,x
    bmi +
    lda.l $7E17FA,x
    bmi +
    lda.l !IN
    and.l bits,x
    beq .wait
+   dex
    bpl -
.leave:
    lda.l $7E1D1E
    and #$04
    bne .wait
    lda #$03
    sta.l !ST
    lda.l !FOCUS
    sta.l $7E1031
    lda #$04
    sta.l $7E1D1E
.wait:
    rts

; seat X hidden: its object's blink count odd (the OAM builder skips it), its Louie's too (keeps X)
gone:
    phx
    lda.l $7E1782,x
    pha
    txa
    clc
    adc.l $7E0128               ; (co-op: the seat's Louie object, as world1's mount_stand)
    sta.l !S1
    lda.l $7E17FA,x
    jsr hide
    pla
    bpl +
    lda.l !S1
    tax
    lda.l $7E17FA,x
    jsr hide
+   plx
    rts

; object A ($FF: none) not drawn (SB5's blink count $085F odd when its OAM builder runs: the object's update counts it
; down first, so $FE here)
hide:
    cmp #$FF
    beq +
    tax
    lda #$FE
    sta.l $7E085F,x
+   rts

; ---- the chip (world3.hall_chip) ----
chip_start:                     ; (M/X 8-bit) the cleared parts; a first clear's part to reveal (world3.PEND)
    lda #$00
    sta.l !CM
    sta.l !CLR
    sta.l !RV
    sta.l !RVT
    sta.l !RVT+1
    ldx #!NPARTS-1
-   phx
    lda.l stages,x
    clc
    adc #$03
    jsl $C20372
    plx
    bcc +
    lda.l !CLR
    ora.l pbits,x
    sta.l !CLR
+   dex
    bpl -
    lda.l !PENDA
    bpl +
    and #$07
    tax
    lda.l !CLR
    and.l pbits,x
    beq +
    txa
    ora #$80
    sta.l !RV
+   lda #$00
    sta.l !PENDA
    rts

chip:                           ; (M/X 8-bit, the task) the parts wanted now, drawn if they changed
    lda.l !BT
    cmp #!CWAIT
    bcs +
    rts
+   lda.l !CLR
    sta.l !CNEW
    lda.l !RV
    beq .sel
    rep #$20                    ; the reveal
    lda.l !RVT
    inc a
    sta.l !RVT
    cmp.w #1
    bne +
    sep #$30
    lda #$01                    ; reverse, round the chip
    ldx #!CHIPY
    ldy #128
    jsl !CELEB
    sep #$30
    rep #$20
    lda.l !RVT
+   cmp.w #!RVCELEB+!RVBLINK
    bcs .shown
    cmp.w #!RVCELEB
    bcc .hide
    sec
    sbc.w #!RVCELEB
    and.w #$0008                ; (blinks of 8 frames)
    beq .hide2
    sep #$30
    bra .draw
.hide:
.hide2:
    sep #$30
    lda.l !RV
    and #$07
    tax
    lda.l pbits,x
    eor #$FF
    and.l !CNEW
    sta.l !CNEW
    bra .draw
.shown:
    sep #$30
    lda #$00
    sta.l !RV
    lda.l $00018C               ; Unity's World3HallChipReveal: two chimes (features/portal_sfx.py CHIME, SFX $62 on
    bne +                       ; the Hall's song; sent by asm/game_sfx.asm gs_tick)
    lda #!CHIMECMD
    sta.l $00018C
+   bra .draw
.sel:
    lda.l !ST
    cmp #$04
    beq .draw
    lda.l !SEL                  ; the part under the cursor, not cleared yet, blinks
    cmp #!NPARTS
    bcs .draw
    tax
    lda $69
    and #$10
    beq .draw
    lda.l !CNEW
    ora.l pbits,x
    sta.l !CNEW
.draw:
    lda.l !CNEW
    cmp.l !CM
    beq +
    jsr chipdraw
    lda.l !CNEW
    sta.l !CM
+   rts

; the block's tiles whose picture differs between the parts !CM and !CNEW, into SB5's VRAM queue (M/X 8-bit)
chipdraw:
    rep #$30
    lda.w #$0000
    sta.l !CJ
    ldx.w #!CHIPREC
.slot:
    sep #$20
    lda #$00
    sta.l !CIO
    sta.l !CIN
    lda.l !CL,x                 ; parts touching this tile
    sta.l !CQ
    bne +
    jmp .next
+
    phx
    ldy.w #$0000
    lda #$01
    sta.l !CB
-   lda.l !CL+1,x               ; part number
    phx
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l pbits,x
    plx
    pha
    and.l !CM
    beq +
    lda.l !CB
    ora.l !CIO
    sta.l !CIO
+   pla
    and.l !CNEW
    beq +
    lda.l !CB
    ora.l !CIN
    sta.l !CIN
+   lda.l !CB
    asl a
    sta.l !CB
    inx
    iny
    tya
    cmp.l !CQ
    bne -
    plx
    lda.l !CIN
    cmp.l !CIO
    beq .next
    rep #$20                    ; picture CIN: its 32 bytes to the slot's VRAM word
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc.l !CL+5,x
    tay
    lda.l !CJ
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #!CHIPVRAM
    phx
    jsr cq
    plx
.next:
    rep #$30
    lda.l !CJ
    inc a
    sta.l !CJ
    txa
    clc
    adc.w #8
    tax
    lda.l !CJ
    cmp.w #!NS
    bcs +
    jmp .slot
+   sep #$30
    rts

cq:                             ; (M/X 16-bit) a VRAM queue entry: 32 bytes from Y (bank !CHIPBANK) to VRAM word A
    pha
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0020
    sta.l $7E8002,x
    pla
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    sta.l !CQ
    txa
    clc
    adc.w #6+$20
    and.w #$3FFF
    sta.l $7E0357
    phy
    plx
    lda.l !CQ
    tay
    lda.w #$001F
    phb
    db $54, $7E, !CHIPBANK      ; MVN $7E <- !CHIPBANK
    plb
    rts

; the chip's parts A (3-7 / 3-8 loaded from a black screen: Boss Rush, a retry; asm/w3fight.asm)
chip_show:
    php
    sep #$30
    sta.l !CNEW
    lda #$00
    sta.l !CM
    jsr chipdraw
    plp
    rtl

pbits:
    db $01, $02, $04, $08, $10, $20, $40, $80

hall_fix:
    cmp #!HALL
    bne +
    lda.l !FOCUS
+   rtl

directions:
    db 0,1,2,0,4,4,4,4,8,8,8,8,0,0,0,0
neighbors:
    ; zero-based 3-1..3-8, EXIT = 8. From EXIT, right tries 6..1.
    db 1,2,6,4,5,8,3,8,5
    db 8,0,1,6,3,4,2,8,0
    db 8,0,1,2,3,4,5,8,6
    db 1,2,3,4,5,6,8,8,0
    db 7,7,6,4,5,0,3,5,5
    db 5,0,1,6,7,7,2,0,0
    db 8,0,1,4,5,8,7,8,6
    db 1,2,8,8,3,4,8,6,7
bits:
    db $01, $02, $04, $08
stages:
    db !STAGES
cells:
    db !CELLS
pofs:
    db !POFS
pcells:
    db !PCELLS

print "SYM hall_start ", hex(hall_start)
print "SYM hall_pads ", hex(hall_pads)
print "SYM chip_show ", hex(chip_show)
print "SYM hall_fix ", hex(hall_fix)
print "SYM hall_beams ", hex(beams)
print "SYM hall_walk ", hex(walk)
print "SYM end ", hex(end)
end:
