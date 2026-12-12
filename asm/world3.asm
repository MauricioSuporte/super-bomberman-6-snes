; World 3 (tools/sb6/features/world3.py): the World 3 Hall = ZONE3 of the world map, as SB6 Unity's
; Stage_World3Hall (World3HallPortalSelectionController / World3HallPortal): 3-1 .. 3-5 can be chosen in any order once
; World 3 is open (2-7 cleared), 3-6 once all five are cleared, 3-7 once 3-6 is, 3-8 (the chip) once 3-7 is. A stage
; not made yet (world3.MADE) stays closed. The map's own rules (SB5: the zone's first stage, the last one played, or
; cleared) hold for every other zone.
;
; w3_locked (A = stage, M/X 8-bit): C set = a World 3 stage that cannot be chosen now; X, Y kept.
; w3_mark ($C2:0EF6, the marker op $18's TXA / CLC / ADC #3, X = the entry's stage): a closed stage gets no marker.
; w3_pick ($C2:0FD3, op $19 found the entry under the cursor, $BB = its stage, $BC = its label): a closed one is "none"
;   (no label, nothing to play): C set; else SB5's own label change, C clear.
; w3_play (FF 1A F6 0C, through world1's w1_op; the map's START test, $C7:12A8): flag = the stage under the cursor
;   ($1038) is 1-1 (SB5's test it replaces) or an open World 3 stage; the script then goes on with SB5's other tests.
; w3_exit (FF 1A F6 0D, a World 3 stage's exit script, before 0F 03): the Normal Game menu opens on the world map
;   ($631A = 1, as the pause's RETURN TO WORLD MAP), on the Hall (the map's zone is the one listing $1046).
; w3_enter (2-7's end, asm/sb1_enemies.asm): A = 3 (the world map, $631A = 1), 2-7 cleared (World 3 open) and
;   !W3FLAG = $A5: world1's stage_last then makes 3-1 the map's stage ($1046), so the map opens on the Hall.
; State: !W3FLAG (docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!W3FLAG = $7FFDB0
!FOCUS = $7FFDE8                    ; asm/w3hall.asm's

w3_locked:
    phx
    ldx #$07
-   cmp.l stages,x
    beq .w3
    dex
    bpl -
    plx
    clc
    rtl
.w3:
    pha
    lda.l made,x
    beq .closed
    lda #!OPENBIT                   ; World 3 open: 2-7 cleared
    jsl $C20372
    bcc .closed
    cpx #$05
    bcc .open                       ; 3-1 .. 3-5
    bne .after
    ldx #$04                        ; 3-6: 3-1 .. 3-5 cleared
-   lda.l stages,x
    clc
    adc #$03
    jsl $C20372
    bcc .closed
    dex
    bpl -
    bra .open
.after:
    lda.l stages-1,x                ; 3-7 / 3-8: the one before cleared
    clc
    adc #$03
    jsl $C20372
    bcc .closed
.open:
    pla
    plx
    clc
    rtl
.closed:
    pla
    plx
    sec
    rtl

w3_mark:
    txa
    jsl w3_locked
    bcs .none
    txa
    clc
    adc #$03
    rtl
.none:
    pla                             ; (our return address: on with the next entry)
    pla
    pla
    jml $C20EDE

w3_pick:
    lda $BB
    jsl w3_locked
    bcc .open
    lda #$00
    rtl                             ; (C set: the caller's "none")
.open:
    lda $BB
    cmp $1049
    beq +
    sta $1049
    lda $BC
    jsl $C50DA7
+   clc
    rtl

w3_play:
    lda.l $7E1038
    cmp #$0D
    beq .yes
    ldx #$07
-   cmp.l stages,x
    beq .w3
    dex
    bpl -
    cmp.l $7E4DB2                   ; SB5's own test (script `5D 38 10 88 B2 4D`): reached up to $4DB2
    beq .yes
    bcc .yes
    bra .no
.w3:
    jsl w3_locked
    bcs .no
    sta.l !FOCUS                    ; an open World 3 stage: the Hall, with it chosen (asm/w3hall.asm)
    lda #!HALL
    sta.l $7E1038
    bra .yes
.no:
    lda #$00
    bra +
.yes:
    lda #$01
+   jsl $C174D1
    rtl

w3_exit:
    lda.l $7E102F                   ; back in the Hall, this stage chosen
    sta.l !FOCUS
    rtl

w3_enter:
    lda #!OPENBIT
    jsl $C2033A                     ; 2-7 cleared: World 3 open
    lda #$A5
    sta.l !W3FLAG
    lda #$01
    sta.l $7E631A
    lda #$03
    rtl

; Script op FF 6F (SB5's player reset $C4:286F, run by every way into the world map: $C7:0B6D): coming back from a
; stage ($7E:631A = 1: a World 3 stage's end, the pause's RETURN TO WORLD MAP) the seats keep their items and the
; lives, as SB6 Unity's PlayerPersistentStats (the owner's call): fire $17CA, bombs $4EBD, speed $15D2 / $15EA,
; abilities $4ED5 / $167A, hearts $1662 (4 seats each), lives $1D23, saved in !KEEP around the reset.
!KEEP = $7FFDC4
w3_reset:
    php
    sep #$30
    lda.l $7E631A
    bne +
    plp
    jml $C4286F
+   ldx #$03
-   lda.l $7E17CA,x
    sta.l !KEEP,x
    lda.l $7E4EBD,x
    sta.l !KEEP+4,x
    lda.l $7E15D2,x
    sta.l !KEEP+8,x
    lda.l $7E15EA,x
    sta.l !KEEP+12,x
    lda.l $7E4ED5,x
    sta.l !KEEP+16,x
    lda.l $7E167A,x
    sta.l !KEEP+20,x
    lda.l $7E1662,x
    sta.l !KEEP+24,x
    dex
    bpl -
    lda.l $7E1D23
    sta.l !KEEP+28
    plp
    jsl $C4286F
    php
    sep #$30
    ldx #$03
-   lda.l !KEEP,x
    sta.l $7E17CA,x
    lda.l !KEEP+4,x
    sta.l $7E4EBD,x
    lda.l !KEEP+8,x
    sta.l $7E15D2,x
    lda.l !KEEP+12,x
    sta.l $7E15EA,x
    lda.l !KEEP+16,x
    sta.l $7E4ED5,x
    lda.l !KEEP+20,x
    sta.l $7E167A,x
    lda.l !KEEP+24,x
    sta.l $7E1662,x
    dex
    bpl -
    lda.l !KEEP+28
    sta.l $7E1D23
    plp
    rtl

stages:
    db !STAGES
made:
    db !MADE

print "SYM w3_locked ", hex(w3_locked)
print "SYM w3_mark ", hex(w3_mark)
print "SYM w3_pick ", hex(w3_pick)
print "SYM w3_play ", hex(w3_play)
print "SYM w3_exit ", hex(w3_exit)
print "SYM w3_enter ", hex(w3_enter)
print "SYM w3_reset ", hex(w3_reset)
print "SYM end ", hex(end)
end:
