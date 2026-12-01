; SB6 Unity's PoyoTank / PoyoMole and their mounts (tools/sb6/features/poyo.py), simplified. The enemies' own routine is
; sb6_poyo (asm/sb1_enemies.asm); here: the tank shot, the mount left on the map, the two mounts (characters 7 Mole,
; 8 Tank of SB5's mount tables; object type 7, 4 ways + the burnt one).
;
; * Shot: a fire 1 bomb in the cell ahead, kicked that way by SB5's own kick; !SHOT makes it explode where it stops
;   (mg_rest, asm/magnet.asm). Owned by the seat, or by seat 4 (nobody) when an enemy fires.
; * Mount on the map: an actor and an item $15 like an egg's (picked up, burnt and moved by SB5's code), shown as the empty
;   mount (!DROP); whoever takes it gets that mount (louie_hatch, asm/louies.asm). It waits for the flames to go and for
;   Louie colors (louie_mount_ok).
; * Y on the Tank: the shot, then 10 s without one, shown in red (its tiles redrawn with palette 0's reds: features/poyo.py
;   `red`). Y on the Mole: SB6 Unity's dig (!DIG_T), out at a random free cell more than 3 cells away.
; * A mount lost turns into the enemies' death puff.

asar 1.90
hirom

!PO     = $7FE700       ; docs/FREE_SPACE.md
!SHOT   = !PO+$00       ; 20: bomb slot is a tank shot (cleared by mg_alloc)
!DROP   = !PO+$14       ; 24: actor is a mount left on the map
!PEND   = !PO+$2C       ; 24: cell where that enemy's mount has to appear (0 none)
!PKIND  = !PO+$44       ; 24: its character
!LASTC  = !PO+$5C       ; cell, character of the mount just taken
!LASTK  = !PO+$5D
!PANY   = !PO+$5E       ; a !PEND waits
!TCD    = !PO+$60       ; 4 seats: tank shots, units of 4 frames
!MDIG   = !PO+$64       ; 4 seats: frames of digging left
!SET4   = !PO+$68       ; 4 seats: $15A2 bit 2 set by us
!SCR    = !PO+$6C       ; 4 scratch
!LIVE   = !PO+$5F       ; frames po_tick still looks at every seat (our mounts, cooldowns)
                        ; +$70: jump steps of sb6_poyo (96 bytes)
!RED    = !PO+$D0       ; 4 seats: the Tank was asked to show its red walks (cooling down)
!SIZE   = $D4

!MOLE = 7
!TANK = 8
!DIG_T = 180                    ; frames of a dig: the drill (60, SB6 Unity's 1 s), sinking (30), dust (30), under the
!DIG_SINK = 120                 ; ground (30), out (30); hidden and invincible from !DIG_SINK on
!DIG_DUST = 90
!DIG_OUT = 30
!AN_RED = 5                     ; animations after the 4 walks and the burnt one: the Tank's red walks
!AN_DRILL = 5                   ; the Mole's
!AN_SINK = 6
!AN_DUST = 7
!AN_RISE = 8
!OURS = $40                     ; po_base: + that = an animation asked for by this file

org !C4

; A = offset of the animation, X = mount ($C4:5481, was CLC / ADC $1692,X): our mounts have 4 walks and the burnt one
po_base:
    pha
    lda $16C2,x
    cmp #!MOLE
    beq .own
    cmp #!TANK
    beq .own
    pla
    clc
    adc $1692,x
    rts
.own:
    lda $01,s
    cmp #!OURS
    bcs .asked
    phx                         ; a Mole digging: SB5's requests are dropped
    txa
    sec
    sbc $0128
    tax
    lda #$00
    cpx #$04
    bcs +
    lda.l !MDIG,x
+   plx
    cmp #$00
    beq +
    lda $16C2,x
    cmp #!MOLE
    bne +
    pla
    pla                         ; (our return address: back to $C4:547F's caller)
    pla
    jmp $548E
+   pla
    cmp #$05                    ; burnt
    beq .burn
    cmp #$12                    ; stage clear (facing kept at 1: the one down)
    beq .down
    cmp #$13
    beq .down
    lda #$00
    bra .add
.burn:
    lda #$04
    bra .add
.down:
    lda #$01
.add:
    clc
    adc $1692,x
    pha
    lda $16C2,x
    cmp #!TANK
    bne +
    phx
    txa
    sec
    sbc $0128
    tax
    lda #$00
    cpx #$04
    bcs ++
    lda.l !RED,x
++  plx
    cmp #$00
    beq +
    pla
    clc
    adc #!AN_RED
    rts
+   pla
    rts
.asked:
    pla
    sec
    sbc #!OURS
    clc
    adc $1692,x
    rts

; $C4:54C0 (X = mount): Z set when it goes in front of its rider (SB5: facing down; ours never)
po_front:
    lda $16C2,x
    cmp #!MOLE
    bcc .louie
    cmp #!TANK+1
    bcs .louie
    ora #$00                    ; (not zero)
    rts
.louie:
    lda $1632,x
    cmp #$02
+   rts

; $C4:50B8 (the egg of a cell): Z set when actor X is an egg or a mount left on the map
po_isegg:
    lda $16C2,x
    cmp #$09
    beq +
    lda.l !DROP,x
    eor #$01
+   rts

; $C4:50CE (X = the egg taken or burnt; was TXA / JSR $4FAB)
po_taken:
    lda #$FF
    sta.l !LASTK
    lda.l !DROP,x
    beq +
    lda $16C2,x
    sta.l !LASTK
    lda $16AA,x
    sta.l !LASTC
    lda #$00
    sta.l !DROP,x
    lda $04,s                   ; taken ($C5:4681) or burnt?
    cmp #$84
    bne .burnt
    lda $05,s
    cmp #$46
    bne .burnt
+   txa
    jmp $4FAB
.burnt:
    lda #$FF
    sta.l !LASTK
                                ; the puff; $C4:4FF1 ends it (and takes 1 off $1D38, as our caller will)
    inc $1D38
    phy
    ldy $17FA,x
    jsr puff
    lda #$C4
    sta $B0
    lda #$4F
    xba
    lda #$F1
    jsl $C422BF
    ply
    rts

; actor X, object Y: SB5's enemy death puff (row 0 of $80:B930: palette $58, sheet $23, animation 6 of type 0)
puff:
    phx
    lda #$30
    sta $164A,x
    tya                         ; its tile page and the tiles on their way
    jsl $C56A31
    tya
    jsl $C56A47
    lda #$FF                    ; (the Louie palette stays to the others)
    sta $06DF,y
    stz $0AE7
    lda #$20
    sta $04A0,y
    lda #$00
    sta $04FF,y
    lda #$01
    sta $0348
    lda #$58
    jsl $C01F2C
    lda #$23
    jsl $C01F03
    lda #$06
    jsl $C011EC
    lda #$01
    sta $0800,y
    plx
    rts

; $C4:4FDA (mount X lost, Y = its object; was LDA #5 / JSR $5468 / LDA #1 / STA $0800,Y): burnt, ours the puff
po_burn:
    lda $16C2,x
    cmp #!MOLE
    bcc .louie
    cmp #!TANK+1
    bcs .louie
    jmp puff
.louie:
    lda #$05
    jsr $5468
    lda #$01
    sta $0800,y
    rts

; $C4:5140 (an egg moved to actor X, Y = its object): its colors
po_moved:
    lda $16C2,x
    cmp #$09
    beq .egg
    phx
    ldx #$17                    ; the actor it came from has no object any more
-   lda $17FA,x
    bpl +
    lda #$00
    sta.l !DROP,x
+   dex
    bpl -
    plx
    lda #$01
    sta.l !DROP,x
    lda #!MPAL
    jmp $53EB
.egg:
    lda #!EGGPAL
    jmp $53EB

; JSL from $C4:5160: the cry of the mount hatched ($9F): SB5's $28 + n, none for ours
po_cry:
    lda $9F
    cmp #!MOLE
    bcs +
    lda #$02
    xba
    lda $9F
    clc
    adc #$28
    jsl $C00CED
+   rtl

; JSL from $C5:4122 (X = cell of the item taken): its sound, none for a mount left on the map
po_item:
    lda $145A,x
    cmp #$15
    bne .play
    phy
    ldy #$17
-   phx
    tyx
    lda.l !DROP,x
    plx
    cmp #$01
    bne +
    lda $17FA,y
    bmi +
    txa
    cmp $16AA,y
    beq .mount
+   dey
    bpl -
    ply
.play:
    lda #$02
    xba
    lda #$1F
    jsl $C00CED
    rtl
.mount:
    ply
    rtl

; JSL from $C4:51B3 (X = the rider hit): SB5's sound of a Louie lost, ours for a Tank / a Mole
po_hurt:
    phy
    txa
    clc
    adc $0128
    tay
    lda $16C2,y
    ply
    cmp #!MOLE
    bcs +
    lda #$02
    xba
    lda #$22
    jsl $C00CED
    rtl
+   lda #$22
    xba
    lda #!SFX_HURT
    jsl !GSPOYO
    rtl

; $C4:436A (A = the rider's idle animation, X = seat): SB5's is one way only; the mine cart poses keep the facing
po_idle:
    cmp #$22
    beq +
    jmp $3A5E
+   jmp $3A77

; X = cell, !SCR+2 = character: a mount left there. Carry set: not now. Keeps X, Y.
po_drop:
    phy
    phx
    ldx #$0F                    ; an OBJ page for it
-   lda $1D00,x
    cmp #$FF
    beq +
    dex
    bpl -
    jmp .fail
+   jsl !MOUNTOK
    bcc +
    jmp .fail
+   plx
    phx
    stx $1D3A
    lda $0128
    clc
    adc $1CBF
    tax
-   dex
    lda $17FA,x
    bmi +
    cpx $0128
    bne -
    jmp .fail
+   stx $A5
    rep #$20
    lda #$50A5
    sta $AE
    sep #$20
    lda #$C4
    sta $B0
    jsl $C42256
    tax
    bcs .fail
    inc $1D38
    sec
    sbc $0128
    sta $16DA,x
    lda.l !SCR+2
    sta $16C2,x
    lda #$02
    sta $1632,x
    lda #$01
    sta.l !DROP,x
    ldy $17FA,x
    lda #$A7
    sta $04A0,y
    lda #$07
    sta $04FF,y
    lda #!MPAL
    jsr $53EB
    phx
    lda $16C2,x
    tax
    lda.l $80C3ED,x
    plx
    sta $1692,x
    ldy $17FA,x
    jsr $5427
    ldy $17FA,x
    lda #$00
    sta $0800,y
    lda $1D3A
    sta $16AA,x
    and #$0F
    sta $1D28
    lda $1D3A
    lsr
    lsr
    lsr
    lsr
    sta $1D2A
    jsl $C56C26
    plx
    phx
    lda #$15
    sta $145A,x
    lda #$10
    sta $1052,x
    lda $1152,x
    and #$40
    ora #$80
    sta $1152,x
    plx
    ply
    clc
    rts
.fail:
    plx
    ply
    sec
    rts

; after the pad reader (JSL from $C0:0B54, every frame): stage start, pending mounts, the mounts' Y
po_tick:
    jsl !PADS
    php
    sep #$30
    phx
    phy
    phb
    lda #$80
    pha
    plb
    lda $012E
    beq .run
    lda $0154
    cmp #$02
    bcs .run
    ldx #!SIZE-1
    lda #$00
-   sta.l !PO,x
    dex
    cpx #$FF
    bne -
    plb
    ply
    plx
    plp
    rtl
.run:
    lda $1D1D                   ; (paused)
    beq .play
    plb
    ply
    plx
    plp
    rtl
.play:
    lda $0069                   ; one seat a frame: has it one of our mounts, or something to count down? The loop below
    and #$03                    ; only runs then (!LIVE frames from the last yes)
    tax
    clc
    adc $0128
    tay
    lda $17FA,y
    bmi ++
    lda $16C2,y
    cmp #!MOLE
    bcc ++
    cmp #!TANK+1
    bcc +
++  lda.l !TCD,x
    ora.l !MDIG,x
    bne +
    lda.l !LIVE
    beq .idle
    dec
    sta.l !LIVE
    bra ++
+   lda #$05
    sta.l !LIVE
++  ldx #$03
.seat:
    lda.l !TCD,x
    beq +
    lda $0069
    and #$03
    bne +
    lda.l !TCD,x
    dec
    sta.l !TCD,x
+   lda.l !MDIG,x
    beq +
    jsr dig
+   jsr red
    txa                         ; the rider in front (a mount made at the stage start is put there before its rider is)
    asl
    asl
    eor $0069
    and #$0F
    bne +
    jsr front
+
    lda $1782,x                 ; riders of ours: the mine cart poses are held (count $FF), and SB5 lets nobody walk or
    bpl +                       ; bomb on a held pose
    ldy $17FA,x
    bmi +
    lda $079F,y
    sec
    sbc #$23
    cmp #$04
    bcs +
    lda $07A0,y
    bmi ++
    cmp #$10
    bcs +
++  lda #$7F
    sta $07A0,y
+   dex
    bpl .seat
.idle:
    lda $1031                   ; 2-3: a mount left on a spring (as any item) takes its bit off the cell: back once free
    cmp #!STAGE
    bne .nospr
    lda $0069
    and #$07
    bne .nospr
    ldx #$00
.spr:
    lda.l !SPRINGS,x
    beq .nospr
    phx
    tax
    lda $1152,x
    bmi +
    ora #$20
    sta $1152,x
+   plx
    inx
    bra .spr
.nospr:
    lda.l !PANY
    beq .out
    lda $0069
    and #$07
    bne .out
    lda #$00
    sta.l !PANY
    ldx #$17
.pend:
    lda.l !PEND,x
    beq .next
    lda #$01
    sta.l !PANY
    lda.l !PKIND,x
    sta.l !SCR+2
    phx
    lda.l !PEND,x
    tax
    lda $1052,x                 ; flames, a bomb, an item there: later
    bne .later
    jsr po_drop
    plx
    bcs .next
    lda #$00
    sta.l !PEND,x
    bra .next
.later:
    plx
.next:
    dex
    cpx #$05
    bcs .pend
.out:
    plb
    ply
    plx
    plp
    rtl

;  seat X's Tank while it cools down: the red walks are asked for, and its palette is the one of the walk on the screen (the
; tiles come some frames after the request)
red:
    lda $17FA,x
    bmi .none
    lda $1782,x
    bpl .none
    txa
    clc
    adc $0128
    tay
    lda $16C2,y
    cmp #!TANK
    bne .none
    lda $17FA,y
    bmi .none
    lda.l !TCD,x
    beq +
    lda #$01
+   cmp.l !RED,x
    beq .same
    sta.l !RED,x
    phx
    tyx
    ldy $17FA,x
    lda $0800,y
    pha
    lda #$00
    jsr $547F
    pla
    sta $0800,y
    plx
    rts
.same:
    phx
    tyx
    ldy $17FA,x
    lda $079F,y
    sec
    sbc $1692,x
    cmp #!AN_RED+4
    bcs +
    cmp #!AN_RED
    bcs .red
    lda $06DF,y
    bne +
    lda #!MPAL
    jsr $53EB
    plx
    rts
.red:
    lda #$00
    sta $06DF,y
+   plx
    rts
.none:
    lda #$00
    sta.l !RED,x
    rts

; seat X's Tank / Mole goes behind it. Keeps X.
front:
    lda $17FA,x
    bmi .no
    lda $1782,x
    bpl .no
    phx
    txa
    clc
    adc $0128
    tax
    lda $17FA,x
    bmi +
    lda $16C2,x
    cmp #!MOLE
    bcc +
    cmp #!TANK+1
    bcs +
    jsr $54B4
+   plx
.no:
    rts

; seat X's Mole plays its animation A (!AN_*). Keeps X.
mole_anim:
    phx
    pha
    txa
    clc
    adc $0128
    tax
    pla
    clc
    adc #!OURS
    jsr $5468                   ; (one way only)
    plx
    rts

; seat X's mapping is resolved again (asm/bombers.asm bomber_map: the rider lower / hidden). Keeps X.
remap:
    ldy $17FA,x
    bmi +
    phx
    jsl $C01289
    tyx
    lda #$FF                    ; (else the drawer moves the sprites of the last mapping)
    sta.l $7E2F4B,x
    plx
+   rts

; seat X digs
dig:
    jsr on_mole
    bcs +
    jmp .off
+   stz $31,x
    stz $36,x
    stz $3B,x
    lda.l !MDIG,x
    cmp #!DIG_SINK+1
    bcs .drill
    lda $15A2,x                 ; SB5's vest timer at least 2, $15A2 bit 2
    and #$04
    bne +
    lda $15A2,x
    ora #$04
    sta $15A2,x
    lda #$01
    sta.l !SET4,x
+   lda $170A,x
    cmp #$02
    bcs +
    lda #$02
    sta $170A,x
+
.drill:
    lda.l !MDIG,x
    cmp #!DIG_SINK+8            ; the rider faces down (SB5 may ask for another way in the frame of Y)
    bcc +
    and #$03
    bne +
    ldy $17FA,x
    lda $079F,y
    cmp #$24
    beq +
    lda #$02
    sta $1632,x
    lda $179A,x
    inc
    jsr $3A1F
+   lda.l !MDIG,x
    dec
    sta.l !MDIG,x
    beq .up
    cmp #!DIG_SINK
    beq .sink
    cmp #!DIG_DUST
    beq .dust
    cmp #!DIG_OUT
    bne +
    jsr out
    lda.l !MDIG,x
    cmp #!DIG_OUT
    bne +
    lda #!AN_RISE
    jmp mole_anim
+   rts
.sink:
    jsr remap
    lda #!AN_SINK
    jmp mole_anim
.dust:
    lda #!AN_DUST
    jmp mole_anim
.up:
    lda #$100-!OURS                 ; (the walk)
    jsr mole_anim
.off:
    lda #$00
    sta.l !MDIG,x
    jsr remap
    lda.l !SET4,x
    beq +
    lda #$00
    sta.l !SET4,x
    lda $15A2,x
    and #$FB
    sta $15A2,x
+   rts

; seat X comes out at a random free cell more than 3 away (none in 16 tries: next frame again)
out:
    lda #$10
    sta.l !SCR
.try:
    jsr rnd_cell                ; -> !SCR+1 = cell
    bcs .no
    phx
    lda.l !SCR+1
    tax
    lda $1152,x                 ; (an enemy there or beside it)
    ora $1151,x
    ora $1153,x
    ora $1142,x
    ora $1162,x
    plx
    and #$10
    bne .no
    ldy $17FA,x                 ; (a bomber's place is its object's, on the screen)
    lda.l !SCR+1
    sta $16AA,x
    and #$0F
    asl
    asl
    asl
    asl
    sta.l !SCR+2
    lda #$00
    sta.l !SCR+3
    rep #$20
    lda.l !SCR+2
    sec
    sbc $1D3B
    sep #$20
    sta $055F,y
    xba
    sta $0560,y
    lda.l !SCR+1
    and #$F0
    sta.l !SCR+2
    rep #$20
    lda.l !SCR+2
    sec
    sbc $1D3D
    sep #$20
    sta $05BF,y
    xba
    sta $05C0,y
    rts
.no:
    lda.l !SCR
    dec
    sta.l !SCR
    bne .try
    lda #!DIG_OUT+1
    sta.l !MDIG,x
    rts

; carry set when seat X rides a Mole alive
on_mole:
    lda $1782,x
    bpl .no
    lda $17FA,x
    bmi .no
    lda $15A2,x
    and #$C0
    bne .no
    txa
    clc
    adc $0128
    tay
    lda $16C2,y
    cmp #!MOLE
    bne .no
    lda $17FA,y
    bmi .no
    sec
    rts
.no:
    clc
    rts

; a random cell -> !SCR+1; carry set: not free, or 3 cells or fewer from actor X. Keeps X, Y.
rnd_cell:
    phy
    phx
    lda #$0A
    jsl $C01DEB
    sep #$30
    inc
    asl
    asl
    asl
    asl
    sta.l !SCR+1
    lda #$0C
    jsl $C01DEB
    sep #$30
    inc
    ora.l !SCR+1
    sta.l !SCR+1
    bra cell_ok_in
; the same for the cell !SCR+1
cell_ok:
    phy
    phx
cell_ok_in:
    lda.l !SCR+1
    tax
    lda $1052,x
    bne .no
    lda $1152,x                 ; (nor a spring: it would jump at once)
    and #$20
    bne .no
    plx
    phx
    lda.l !SCR+1
    and #$0F
    sta.l !SCR+3
    lda $16AA,x
    and #$0F
    sec
    sbc.l !SCR+3
    bpl +
    eor #$FF
    inc
+   sta.l !SCR+3
    lda.l !SCR+1
    and #$F0
    sta $9F
    lda $16AA,x
    and #$F0
    sec
    sbc $9F
    bcs +
    eor #$FF
    inc
+   lsr
    lsr
    lsr
    lsr
    clc
    adc.l !SCR+3
    cmp #$04
    bcc .no
    plx
    ply
    clc
    rts
.no:
    plx
    ply
    sec
    rts
po_rnd:                         ; the same for sb6_poyo (JSL)
    jsr rnd_cell
    rtl
po_ok:
    jsr cell_ok
    rtl

; Y on a Mole / a Tank (SB5's ability table $C4:551B, $8D = the rider, DB = $80)
po_mole:
    ldx $8D
    cpx #$04
    bcs .rts
    lda.l !MDIG,x
    bne .rts
    lda #!DIG_T
    sta.l !MDIG,x
    lda #$02                    ; facing down, the rider too
    sta $1632,x
    lda #$01
    clc
    adc $179A,x
    jsr $3A1F
    ldx $8D
    lda #!AN_DRILL
    jsr mole_anim
    lda #$38                    ; (where our sounds cannot be: SB5's punch)
    xba
    lda #!SFX_DRILL
    jsl !GSPOYO
.rts:
    rts
po_tank:
    ldx $8D
    cpx #$04
    bcs .rts
    lda.l !TCD,x
    bne .rts
    txa
    sta.l !SCR
    lda $1632,x
    jsl !SHOTFIRE
    bcs .rts
    ldx $8D
    lda #150
    sta.l !TCD,x
.rts:
    rts
end_c4:
print "SYM po_base ", hex(po_base)
print "SYM po_front ", hex(po_front)
print "SYM po_isegg ", hex(po_isegg)
print "SYM po_burn ", hex(po_burn)
print "SYM po_taken ", hex(po_taken)
print "SYM po_moved ", hex(po_moved)
print "SYM po_item ", hex(po_item)
print "SYM po_hurt ", hex(po_hurt)
print "SYM po_idle ", hex(po_idle)
print "SYM po_cry ", hex(po_cry)
print "SYM po_tick ", hex(po_tick)
print "SYM po_rnd ", hex(po_rnd)
print "SYM po_ok ", hex(po_ok)
print "SYM po_mole ", hex(po_mole)
print "SYM po_tank ", hex(po_tank)
print "SYM end_c4 ", hex(end_c4)

org !C5
; A = direction 1-4, X = actor, !SCR = the owner: a shot leaves for the cell ahead. Carry set: it cannot. Keeps X, Y.
po_shot:
    phy
    phx
    sta $B2
    tay
    lda $16AA,x
    tyx
    clc
    adc.l $808CCC,x
    pha
    clc
    adc.l $808CCC,x
    pha
    lda $02,s
    tax
    lda $1052,x                 ; (two free cells: its fire would reach the shooter)
    plx
    ora $1052,x
    and #$F8
    beq +
    pla
    plx
    ply
    sec
    rtl
+   pla
    ldx $8A
    phx
    ldx $8D
    phx
    sta $8A
    and #$0F
    sta $1D28
    lda $8A
    lsr
    lsr
    lsr
    lsr
    sta $1D2A
    lda #$96
    sta $0EF6
    lda.l !SCR
    sta $8D
    lda $B2                     ; (the allocator may use it)
    pha
    lda #$01
    jsl $C51A68
    bcs .no
    tax
    pla
    sta $B2
    lda #$01
    sta.l !SHOT,x
    phx
    ldx $8D
    inc $1752,x
    plx
    stz $0ECC,x
    jsr po_kick
    ldy $0E2C,x
    lda #$07                    ; drawn as a tank shot: a type 7 animation (features/poyo.py shot)
    sta $04FF,y
#po_shotanim:
    lda #$00
    jsl $C011EC
    sep #$30
    clc
    bra .out
.no:
    pla
    sec
.out:
    plx
    stx $8D
    plx
    stx $8A
    plx
    ply
    rtl

; SB5's kick of bomb X toward way $B2 (asm/magnet.asm mg_kick)
po_kick:
    lda $0E90,x
    and #$E0
    ora #$10
    ora $B2
    sta $0E90,x
    lda #$10
    sta $0F38,x
    lda #$02
    sta $0F4C,x
    lda $0EE0,x
    and #$FE
    sta $0EE0,x
    lda #$07
    xba
    lda #!SFX_SHOT
    jsl !GSPOYO
    rts
end_c5:
print "SYM po_shotanim ", hex(po_shotanim)
print "SYM po_shot ", hex(po_shot)
print "SYM end_c5 ", hex(end_c5)
