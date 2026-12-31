; Items hidden in the soft blocks of a Normal Game stage (tools/sb6/features/stage_items.py).
;
; SB5 spreads each stage's list at $C4:E5C7 ([item, count, count with two players]..., 0) from $C5:3FEF, one item
; per JSR $40DE (a random soft block without an item, from cell $AE) while soft blocks are left ($0E1F). Stages
; in !TABLE ([stage, item..., 0]..., $FF) get exactly those items instead; Battle and every other stage keep SB5's.
; Entered with M 8-bit, X 16-bit, X = the stage's offset in SB5's list, DB = $84.

asar 1.90
hirom

org !C5

si_spread:
    lda $1D1A
    bit #$01
    bne .battle
    phx
    ldx #$0000
.find:
    lda.l si_table,x
    cmp #$FF
    beq .none
    cmp $102F
    beq .found
-   inx
    lda.l si_table,x
    bne -
    inx
    bra .find
.found:
    inx
    lda.l si_table,x
    beq .done
    phx
    phy
    sep #$10
    jsr $40DE
    rep #$10
    ply
    plx
    dec $0E1F
    bne .found
.done:
    plx
    jmp $404C
.battle:
    lda $1031
    cmp #$74                    ; an arena: the menus' amounts (asm/battle_menu.asm)
    bne .sb5
    jsl !BM_ITEMS
-   lda $0E1F                   ; (a few blocks stay empty: $40DE never ends once every block has an item)
    cmp #$05
    bcc +
    jsl !BM_ITEM
    cmp #$00
    beq +
    phx
    phy
    sep #$10
    jsr $40DE
    rep #$10
    ply
    plx
    dec $0E1F
    bne -
+   jmp $404C
.none:
    plx
.sb5:
    lda $1D1A                   ; (SB5's LDA $1D1A at $C5:3FEF)
    jmp $3FF2

; $C5:0404 (the clock task's start: was STZ $0E23 / STZ $0E20 / STZ $0E21; M 8-bit). A stop watch (World 1's
; clock item) still running when the stage before ended leaves $0E20 / $0E21 set: the new stage's enemies run
; SB5's frozen routine $C3:4C13 from their first frames ($0800,obj = 0 stops their script) and the zeroing here
; skipped the watch's last frame ($0E20 = 1: $0800,obj = 1), so 1-2's enemies walked on one picture until they
; died. Here every enemy object (actors 5 .. $198C, below the mounts' $0128) with $0800 = 0 gets 1 first.
si_clock:
    php
    sep #$30
    lda $0E20
    ora $0E21
    beq .zero
    ldx #$05
.loop:
    cpx $198C
    beq +
    bcs .zero
+   cpx $0128
    bcs .zero
    ldy $17FA,x
    cpy #$FF
    beq .next
    lda $0800,y
    bne .next
    lda #$01
    sta $0800,y
.next:
    inx
    bra .loop
.zero:
    stz $0E23
    stz $0E20
    stz $0E21
    plp
    rts

si_table:
    db !TABLE
end_c5:

print "SYM si_spread ", hex(si_spread)
print "SYM si_clock ", hex(si_clock)
print "SYM end_c5 ", hex(end_c5)
