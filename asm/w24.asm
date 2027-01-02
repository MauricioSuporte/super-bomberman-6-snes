; 2-4 (tools/sb6/features/sb1_enemies.py KINDS "redmech", "munchie", "blocker"; features/world2.py): SB6 Unity's
; RedMechaBomb, MunchieJump, Blocker (as SB5 actors, simplified) and SB5's RoboDash, all hidden in soft blocks.
;
; Hidden enemies (Unity's EnemySpawnDestructibleTileHandler): the stage's `A2` roots make them at the start (their tiles and
; palettes load as any enemy's, $1D50 counts them) at a cell of the corridor; !HST = $80 there: not drawn (mapping $049F,obj 0 every frame: SB5's blink, $C3:4C13), no
; flame test, no contact ($15A2 bits 2, 3), their routine stops. hide_start (world1's op FF 1A F6 9) starts hide_task, which
; waits until SB5's random soft blocks are all in (their count unchanged for 8 frames), then puts each one in a soft block
; of its own with no item, 6 or more cells (across + down) from every corner (!HST $81). When the block is gone ($1052 bit
; $20 clear), !WAIT frames later it comes out ($83): drawn every other 4 frames, still no flames, no contact, for !SHIELD
; frames, while it walks.

asar 1.90
hirom
org !ORG

incsrc "w3defs.asm"

macro c3(addr)            ; JSR to a bank $C3 routine ending in RTS: it returns to the RTL at $C3:4B7A
    phk
    per ?back-1
    pea $4B79
    jml <addr>
?back:
endmacro

!WT    = $7FF730          ; (asm/sb1_enemies.asm's per-actor arrays, cleared at every stage's start)
!WTMP  = $7FF76A
!WNEAR = $7FF76F
!WSET  = $7FF700
!WSPD  = $7FF770          ; state: 0 walk, 1 RedMech's ability / Blocker's pause / 2-5's enemies energized / Gashin eating, 2 Gashin on its way onto a bomb
!WSEEN = $7FF788          ; RedMech: steps of 4 frames until its ability; Blocker: the way after its pause
!HST   = $7FEA00          ; per actor (24): 0 out, $80 hidden at its start, $81 in its block, $82 block gone, $83 shield
!HT    = $7FEA18          ; per actor: frames ($82, $83)
!HSOFT = $7FEA30          ; hide_task: soft blocks counted last frame, frames unchanged, cell drawn
!HSTILL = $7FEA31
!HCELL = $7FEA32
!HN    = $7FEA33          ; scratch
!HUSED = $7FEA34          ; 24: cells given
!HNUSED = $7FEA4C         ; how many
!HREADY = $7FEA4D         ; 1 once the soft blocks are all in (hide_task)
!HA    = $7FEA4E          ; per actor (24): RedMech's ability frames, Blocker's pause
!HMAP  = $7FEA66          ; per actor (24): its mapping's low byte when it was blanked (put back on the frames it shows)
!HRELAX = $7FEA7E         ; hide_cell: 1 = a block with an item will do (none left without)

; ---------------------------------------------------------------------------
; X = actor: C set = hidden (the routine stops here), C clear = it goes on. M, X 8-bit.
w24_hidden:
    lda.l !WSET,x
    cmp #$A5
    beq +
    lda #$A5                    ; first frame: hidden in 2-4, else out
    sta.l !WSET,x
    lda #$00
    sta.l !WSPD,x
    sta.l !WT,x
    sta.l !HST,x
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$0F
    clc
    adc #105                    ; RedMech: 7-8 s
    sta.l !WSEEN,x
    lda.l $7E1031
    cmp #!STAGE
    bne +
    lda #$80
    sta.l !HST,x
+   lda.l !HST,x
    bmi +
    clc
    rts
+   cmp #$83
    beq .shield
    lda $15A2,x
    ora #$0C
    sta $15A2,x
    jsr w24_blank
    lda.l !HST,x
    cmp #$80
    bne +
    lda.l !HREADY
    beq .stop
    jsr hide_one                ; into a block now
    bra .stop
+   cmp #$81
    bne .gone
    phx
    lda $16AA,x
    tax
    lda $1052,x
    plx
    and #$20
    bne .stop
    lda #$82
    sta.l !HST,x
    lda #!WAIT
    sta.l !HT,x
    bra .stop
.gone:
    cmp #$82
    bne .stop                   ; ($80: hide_task has not placed it yet)
    lda.l !HT,x
    dec
    sta.l !HT,x
    bne .stop
    lda #$83                    ; out
    sta.l !HST,x
    lda #!SHIELD
    sta.l !HT,x
    stz $164A,x
    %c3($C344AA)                ; on its cell's center
    clc
    rts
.stop:
    sec
    rts
.shield:
    lda $15A2,x
    ora #$0C
    sta $15A2,x
    lda.l !HT,x
    dec
    sta.l !HT,x
    beq .over
    clc                         ; (w24_end blanks it every other 4 frames)
    rts
.over:
    sta.l !HST,x
    jsr w24_unblank
    lda $15A2,x
    and #$F3
    sta $15A2,x
    clc
    rts

; SB5's RoboDash (type $0F's own routine after the hidden part)
w24_robo:
    jsr w24_hidden
    bcc +
    rtl
+   phx
    jsl $C34B5A
    sep #$30
    plx
    jmp w24_blink

; SB5's frame start of an enemy (as sb6_gurorin): stop-watch, contact, flames. C set: done for this frame (dead, frozen)
w24_head:
    lda $0E20
    ora $0E21
    beq +
    pla                         ; (this JSR's return)
    pla
    jml $C34C13                 ; stop-watch
+   stz $1FF2
    lda #$01
    sta.l !WNEAR
    %c3($C34B7B)                ; contact with the players, flames; the cell $16AA
    lda #$00                    ; (keeps C)
    sta.l !WNEAR
    rts

w24_end:
    ldy $17FA,x
    %c3($C34CFC)                ; sprite position, the cell's enemy bit
w24_blink:
    lda.l !HST,x
    cmp #$83
    bne +
    lda.l !HT,x                 ; shield: not drawn every other 4 frames
    and #$04
    beq ++
    jsr w24_blank
    rtl
++  jsr w24_unblank
+   rtl

; X = actor: its object not drawn this frame (the OAM builder skips mapping 0; SB5's animation writes it only when its
; picture changes: w24_unblank puts it back)
w24_blank:
    ldy $17FA,x
    bmi +
    lda $049F,y
    beq ++
    sta.l !HMAP,x
++  lda #$00                    ; (the high byte, its OAM priority, kept)
    sta $049F,y
+   rts

w24_unblank:
    ldy $17FA,x
    bmi +
    lda $049F,y
    bne +
    lda.l !HMAP,x
    sta $049F,y
+   rts

; A = animation (shown from its start unless it is already the one shown). Keeps X.
w24_show:
    ldy $17FA,x
    cmp $079F,y
    beq +
    phx
    phy
    jsl $C011EC
    sep #$30
    ply
    plx
+   rts

; A = the kind's first walking animation: the one of its way (right, down, left, up)
w24_wayanim:
    sta.l !WTMP
    lda $16C2,x                 ; (3-1's Flower and BusterSlime: one animation for the 4 ways, going on round a corner)
    cmp #!TW3
    bcs +
    cmp #!TFLOWER
    lda.l !WTMP
    bcs w24_show
+   lda $1632,x
    dec
    and #$03
    clc
    adc.l !WTMP
    bra w24_show

; One pixel every 2 frames on the way $1632 while $164A > 0 (a bomb put ahead in the first half of the way: back).
; C set: on a cell's center (the caller picks a way). A = the kind's first walking animation.
w24_step:
    sta.l !WTMP+1
    lda $164A,x
    bne +
    %c3($C344AA)
    sec
    rts
+   lda.l !WT,x
    inc
    sta.l !WT,x
    lda $16C2,x
    cmp #!TW3                   ; World 3's rooms from 3-3 on: 1/256ths of a pixel a frame (asm/w3en.asm)
    bcc .old
    lda.l !ESP,x
    bne +
    %ek(w3e_speed)
+   clc
    adc.l !EFR,x
    sta.l !EFR,x
    bcs ++
    jmp .done
.old:
    lda $16C2,x                 ; (frames a pixel: 2; 3-2's Rockun and Gashin 2, 3, 2, 3 = 1.5 cells a second, Grein 4)
    cmp #!AROCK
    bcc .two
    cmp #!AGREIN
    beq .four
    lda $164A,x
    and #$01
    ora #$02
    bra .many
.four:
    lda #$04
    bra .many
.two:
    lda #$02
.many:
    cmp.l !WT,x
    beq ++
    bcc ++
    jmp .done
++  lda #$00
    sta.l !WT,x
    dec $164A,x
    lda $164A,x
    cmp #$09
    bcc .move
    lda.l !WSPD,x
    cmp #$02                    ; (a Gashin on its way onto a bomb)
    beq .move
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcs .move
    lda $16C2,x                 ; a bomb put ahead of a Gashin: it goes on and eats it
    cmp #!AGASHIN
    bne +
    lda $1632,x
    jsr gas_bomb
    bne +
    lda #$02
    sta.l !WSPD,x
    lda #!AGAS+5
    jsr w24_wayanim
    bra .move
+   lda $1632,x                 ; back
    inc
    and #$03
    inc
    sta $1632,x
    lda #$10
    sec
    sbc $164A,x
    dec
    sta $164A,x
    lda.l !WTMP+1
    jsr w24_wayanim
    lda $164A,x
    beq .done
.move:
    lda $1632,x
    cmp #$01
    beq .right
    cmp #$02
    beq .down
    cmp #$03
    beq .left
    dec $1872,x
    bra .done
.right:
    inc $182A,x
    bra .done
.down:
    inc $1872,x
    bra .done
.left:
    dec $182A,x
.done:
    clc
    rts

; On a cell: straight on with 1 or 2 ways open, else a random open way (back only when shut in). C clear: none open.
; A = the kind's first walking animation.
w24_ways:
    pha
    %c3($C34610)                ; open ways -> $A5 bits 3-0 (right, down, left, up)
    lda #$00
    sta.l !WTMP
    lda $A5
    ldy #$04
-   lsr a
    bcc +
    pha
    lda.l !WTMP
    inc
    sta.l !WTMP
    pla
+   dey
    bne -
    lda.l !WTMP
    bne +
    pla
    clc
    rts
+   cmp #$03
    bcs .random
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .random
    lda $1632,x
    bra .take
.random:
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$03
    inc
    sta.l !WTMP
    lda #$08
    sta.l !WTMP+1
.try:
    lda.l !WTMP
    sta $1FEC
    %c3($C3456E)
    bcc .other
    lda.l !WTMP                 ; back: only after the 4 ways
    inc
    and #$03
    inc
    cmp $1632,x
    bne .ok
    lda.l !WTMP+1
    cmp #$05
    bcc .ok
.other:
    lda.l !WTMP
    and #$03
    inc
    sta.l !WTMP
    lda.l !WTMP+1
    dec
    sta.l !WTMP+1
    bne .try
    pla
    clc
    rts
.ok:
    lda.l !WTMP
.take:
    sta $1632,x
    pla
; A = the kind's first walking animation: a cell's way on $1632. C set
w24_go:
    pha
    lda #$10
    sta $164A,x
    lda #$00
    sta.l !WT,x
    pla
    jsr w24_wayanim
    sec
    rts

; ---------------------------------------------------------------------------
; RedMechaBomb (MechBombMovementController): walks (2 cells a second); every 7-8 s, on a cell, its ability: no flames
; for 4 s, Unity's 16 pictures of 0.25 s (land, armed, ...), at 2.5 s a pierce explosion of fire 5 on its cell (SB5's
; bomb enemy's, $C5:197A), then it walks again once its cell has no flame. 2 hits.
sb6_redmech:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !WSPD,x
    bne .ability
    lda $0069
    and #$03
    bne +
    lda.l !WSEEN,x
    beq +
    dec
    sta.l !WSEEN,x
+   lda #!ARED
    jsr w24_step
    bcc .end
    lda.l !WSEEN,x
    beq .start
    lda #!ARED
    jsr w24_ways
.end:
    jmp w24_end
.start:
    lda #$01
    sta.l !WSPD,x
    lda #$00
    sta.l !HA,x
    lda $15A2,x
    ora #$04
    sta $15A2,x
    lda #!ARED+4
    jsr w24_show
    bra .end
.ability:
    lda.l !HA,x
    cmp #$F0
    bcs .back
    inc
    sta.l !HA,x
    cmp #150
    bne .end
    lda $16AA,x                 ; boom
    sta $8A
    stx $8D
    lda #$10                    ; a pierce bomb's: through soft blocks (bomb type $0ECC)
    sta $AE
    lda #$05
    jsl $C5197A
    sep #$30
    bra .end
.back:
    phx
    lda $16AA,x
    tax
    lda $1052,x
    plx
    and #$07
    bne .end
    lda $15A2,x
    and #$FB
    sta $15A2,x
    lda #$00
    sta.l !WSPD,x
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$0F
    clc
    adc #105
    sta.l !WSEEN,x
    lda #!ARED
    jsr w24_wayanim
    bra .end

; ---------------------------------------------------------------------------
; MunchieJump (MunchieJumpEnemyMovementController): walks (2 cells a second); on a cell, a bomb in line up to 10 cells
; away with nothing between: it turns that way, and eats it from the cell next to it (SB5's $C5:189E). 1 hit.
sb6_munchie:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda #!AMUN
    jsr w24_step
    bcc .end
    jsr mu_sees
    bcc .walk
    sta $1632,x                 ; that way
    lda.l !WTMP                 ; next to it: eaten
    cmp #$01
    bne +
    lda.l !WTMP+1
    phx
    phy
    jsl $C5189E
    sep #$30
    ply
    plx
+   lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .walk
    lda #!AMUN
    jsr w24_go
    bra .end
.walk:
    lda #!AMUN
    jsr w24_ways
.end:
    jmp w24_end

; carry set: a bomb in line, A = its way, !WTMP = cells to it, !WTMP+1 = its cell
mu_sees:
    lda #$01
    sta.l !HN
.way:
    phx
    lda.l !HN
    tax
    lda.l $808CCC,x             ; SB5's cell steps
    sta $9F
    plx
    lda #$00
    sta.l !WTMP
    lda $16AA,x
.cell:
    clc
    adc $9F
    sta.l !WTMP+1
    lda.l !WTMP
    inc
    sta.l !WTMP
    cmp #$0B
    bcs .next
    phx
    lda.l !WTMP+1
    tax
    lda $1052,x
    plx
    bit #$40
    bne .seen
    and #$A8
    bne .next
    lda.l !WTMP+1
    bra .cell
.next:
    lda.l !HN
    inc
    sta.l !HN
    cmp #$05
    bcc .way
    clc
    rts
.seen:
    lda.l !HN
    sec
    rts

; ---------------------------------------------------------------------------
; Blocker (BlockerEnemyMovementController): straight on (1.75 cells a second: 2 here) until the way ahead is shut; then a
; random other open way, and before it turns a soft block on its own cell (SB5's $C0:4383: none on an item, a flame or a
; player there) and 30 frames still (Unity's turnPauseSeconds 0.5). 1 hit.
sb6_blocker:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !WSPD,x
    beq +
    jmp .pause
+   lda #!ABLK
    jsr w24_step
    bcc .end
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .turn
    lda #!ABLK
    jsr w24_go
.end:
    jmp w24_end
.turn:
    lda $1632,x                 ; another open way, from a random one
    sta.l !HN
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$03
    inc
    sta.l !WTMP
    lda #$04
    sta.l !WTMP+1
-   lda.l !WTMP
    cmp.l !HN
    beq +
    sta $1FEC
    %c3($C3456E)
    bcs .found
+   lda.l !WTMP
    and #$03
    inc
    sta.l !WTMP
    lda.l !WTMP+1
    dec
    sta.l !WTMP+1
    bne -
    bra .end                    ; shut in: again next frame
.found:
    lda.l !WTMP
    sta.l !WSEEN,x
    lda #$01
    sta.l !WSPD,x
    lda #30
    sta.l !HA,x
    jsr bl_drop
    bra .end
.pause:
    lda.l !HA,x
    dec
    sta.l !HA,x
    bne .end2
    lda #$00
    sta.l !WSPD,x
    lda.l !WSEEN,x
    sta $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .end2                   ; (shut meanwhile: picked again)
    lda #!ABLK
    jsr w24_go
.end2:
    jmp w24_end

; a soft block on the Blocker's cell when it is plain floor and no live player is on it
bl_drop:
    ldy #$03
-   lda $17FA,y
    bmi +
    lda $15A2,y
    bmi +
    lda $16AA,y
    cmp $16AA,x
    beq .no
+   dey
    bpl -
    phx
    lda $16AA,x
    tax
    lda $1052,x
    ora $1152,x
    plx                         ; (sets Z by X: test after it)
    and #$EF                    ; (bit 4 of $1152: the enemy itself)
    bne .no
    lda $16AA,x
    phx
    jsl $C04383
    sep #$30
    plx
.no:
    rts

; ---------------------------------------------------------------------------
; 3-2's enemies (SB6 Unity's Stage_3-2 room 3). 1 hit each.
; Rockun (RockunMovementController): walks 5 s, then, on a cell, shut as a rock: no flames for 2 s, 0.2 s more to rise.
sb6_rockun:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !WSPD,x
    bne .shut
    jsr w32_timer
    lda #!AROK
    jsr w24_step
    bcc .end
    lda.l !WSEEN,x
    beq .start
    lda #!AROK
    jsr w24_ways
.end:
    jmp w24_end
.start:
    jsr w32_stop
    lda #!AROK+4
    jsr w24_show
    bra .end
.shut:
    lda.l !HA,x
    inc
    sta.l !HA,x
    cmp #120
    bcc .end
    lda $15A2,x
    and #$FB
    sta $15A2,x
    lda.l !HA,x
    cmp #132
    bcc .end
    lda #$00
    sta.l !WSPD,x
    lda #75
    sta.l !WSEEN,x
    lda #!AROK
    jsr w24_wayanim
    bra .end

w32_timer:                      ; !WSEEN one less every 4 frames, to 0
    lda $0069
    and #$03
    bne +
    lda.l !WSEEN,x
    beq +
    dec
    sta.l !WSEEN,x
+   rts

w32_stop:                       ; the ability begins: still, no flames hurt it
    lda #$01
    sta.l !WSPD,x
    lda #$00
    sta.l !HA,x
    lda $15A2,x
    ora #$04
    sta $15A2,x
    rts

; Grein (GreinMovementController): walks (1 cell a second); every 5-10 s, on a cell, it stops and copies of itself come up out of
; flames on the open cells 1 and 2 away in the 4 ways (those 2 away 15 frames later), 2.5 s each; then it walks again. They hit
; the players only (Unity's hurt the enemies too: not here, the owner's call). Drawn by grein_oam from an OBJ page of their own (free
; pages are there all along 3-2), its tiles sent at the ability's start.
!KON   = $7FE120          ; (3-2 only: asm/w3stage.asm clears it) 0 none, 1 their tiles going, 2 shown
!KN    = $7FE121          ; how many (0-8)
!KF    = $7FE122          ; frame
!KA    = $7FE123          ; the Grein's actor
!KP    = $7FE124          ; their OBJ page
!KU    = $7FE125          ; tile pairs sent (16)
!KS    = $7FE126          ; scratch: cell, its first frame
!KS2   = $7FE127
!KV    = $7FE128          ; scratch (word)
!KW    = $7FE12A          ; scratch (word)
!KC    = $7FE130          ; 8 cells
!KD    = $7FE138          ; their first frames (0 / 15)
!KGONE = $7FFDB2          ; asm/w3stage.asm's cores gone
!KLEN  = 150

sb6_grein:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !WSPD,x
    bne .ability
    jsr w32_timer
    lda #!AGRE
    jsr gr_step
    bcc .end
    lda.l !WSEEN,x
    bne .walk
    jsr gr_copies
    bcs .end
    jsr gr_again
.walk:
    lda #!AGRE
    jsr gr_ways
.end:
    jmp w24_end
.ability:
    lda.l !KON
    beq .over                   ; (the room opens: they are gone)
    cmp #$01
    bne +
    jsr gr_send
    bra .end
+   lda.l !KF
    inc
    sta.l !KF
    cmp #!KLEN+15
    bcs .back
    jsr gr_touch
    bra .end
.back:
    jsr gr_free
.over:
    lda #$00
    sta.l !WSPD,x
    jsr gr_again
    bra .end

gr_again:                       ; the next time in 5-9 s
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$3F
    clc
    adc #75
    sta.l !WSEEN,x
    rts

gr_free:                        ; their page free again. Keeps X
    lda #$00
    sta.l !KON
    phx
    lda.l !KP
    tax
    lda #$FF
    sta.l $7E1D00,x
    plx
    rts

; the copies' cells and an OBJ page for them. C set: the ability begins; clear: no open cell around, or no page
gr_copies:
    lda.l !KON
    bne .no
    lda.l !KGONE
    cmp #$03
    beq .no
    lda #$00
    sta.l !KN
    ldy #$04
.way:
    lda $8CCC,y                 ; (SB5's cell steps, $80:8CCC: DB = $80)
    sta.l !WTMP
    lda $16AA,x
    clc
    adc.l !WTMP
    sta.l !KS
    lda #$00
    sta.l !KS2
    jsr gr_add
    bcc .next
    lda.l !KS
    clc
    adc.l !WTMP
    sta.l !KS
    lda #15
    sta.l !KS2
    jsr gr_add
.next:
    dey
    bne .way
    lda.l !KN
    beq .no
    phx
    ldx #$0F
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$05
    bcs -
    plx
.no:
    clc
    rts
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !KP
    plx
    txa
    sta.l !KA
    lda #$00
    sta.l !KF
    sta.l !KU
    lda #$01
    sta.l !KON
    sta.l !WSPD,x
    sec
    rts

gr_add:                         ; a copy on cell !KS unless a wall, a core or a soft block is there (C clear). Keeps X, Y
    phx
    lda.l !KS
    tax
    lda $1052,x
    bmi .shut
    and #$30
    cmp #$30
    beq .shut
    lda.l !KN
    tax
    inc
    sta.l !KN
    lda.l !KS
    sta.l !KC,x
    lda.l !KS2
    sta.l !KD,x
    plx
    sec
    rts
.shut:
    plx
    clc
    rts

gr_send:                        ; 4 of their 32 tiles a frame into SB5's VRAM queue, then they are shown. Keeps X
    phx
    jsr .pair
    jsr .pair
    plx
    lda.l !KU
    cmp #$10
    bcc +
    lda #$02
    sta.l !KON
+   rts
.pair:
    rep #$30
    lda.l !KP
    and.w #$00FF
    xba
    asl a                       ; page x $200
    ora.w #$6000
    sta.l !KV
    lda.l !KU
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a                       ; pair x $20
    pha
    clc
    adc.l !KV
    sta.l !KV
    pla
    asl a
    tax                         ; X = its bytes
    phb
    pea $7E7E
    plb
    plb
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.w #$0040
    sta.w $8002,y
    lda.l !KV
    sta.w $8004,y
    lda.w #$0020
    sta.l !KW
-   lda.l !KTILES,x
    sta.w $8006,y
    inx
    inx
    iny
    iny
    lda.l !KW
    dec a
    sta.l !KW
    bne -
    lda.w $0357
    clc
    adc.w #6+$40
    and.w #$3FFF
    sta.w $0357
    plb
    sep #$30
    lda.l !KU
    inc
    sta.l !KU
    rts

gr_touch:                       ; a seat on a copy's cell is hit, as by SB5's mine cart ($15A2 bit 6); one seat a frame. Keeps X
    phx
    lda $0069
    and #$03
    tay
    lda $17FA,y
    bmi .out
    lda $15A2,y
    and #$84                    ; (dead; its shield)
    bne .out
    lda $16AA,y
    sta.l !KS
    lda.l !KN
    tax
-   dex
    bmi .out
    lda.l !KC,x
    cmp.l !KS
    bne -
    lda.l !KF
    sec
    sbc.l !KD,x
    bcc -
    cmp #!KLEN
    bcs -
    lda $15A2,y
    ora #$40
    sta $15A2,y
.out:
    plx
    rts

; JSL after SB5's OAM builder, every main loop pass of 3-2 (asm/w3stage.asm w3s_oam): the copies' pieces, from the first
; entry the builder left free ($57 = how many are)
grein_oam:
    php
    sep #$30
    lda.l !KON
    bne +
    plp
    rtl
+   phb
    lda #$7E
    pha
    plb
    lda.l !KA
    tax
    lda.w $16C2,x
    cmp #!AGREIN
    bne .dead
    lda.w $15A2,x
    bpl +
.dead:
    jsr gr_free
    brl .out
+   lda.l !KON
    cmp #$02
    beq +
--  brl .out
+   ldy.w $17FA,x
    bmi --
    lda.w $06DF,y
    asl a
    ora #$20
    sta $C4                     ; attributes: its colors
    lda.l !KP
    asl a
    asl a
    asl a
    asl a
    asl a
    sta $C3                     ; their page's first tile
    bcc +
    inc $C4
+   lda #$80
    sec
    sbc $57
    beq --
    sta $B1                     ; the first entry
    stz $B2
    lsr a
    lsr a
    sta $B3                     ; its high bits' byte
    stz $B4
    lda $B1
    and #$03
    sta $AA                     ; entries of it taken: turned to its top, as the builder does
    ldx $B3
    lda.w $0ABF,x
    ldx $AA
    beq ++
-   cpx #$04
    beq ++
    asl a
    asl a
    inx
    bra -
++  sta $AE
    lda #$04
    sec
    sbc $AA
    sta $AA                     ; left in it
    lda.l !KN
    sta $A7
    rep #$30
    lda $B1
    asl a
    asl a
    tay
    sep #$20
.copy:
    dec $A7
    bpl +
    brl .done
+
    rep #$20
    lda $A7
    and.w #$00FF
    tax
    sep #$20
    lda.l !KF
    sec
    sbc.l !KD,x
    bcc .copy
    cmp #!KLEN
    bcs .copy
    sta $B1                     ; ($B2 = 0)
    lda.l !KC,x
    pha
    asl a
    asl a
    asl a
    asl a
    sta $B5
    pla
    and #$F0
    sec
    sbc #$04
    sta $B6
    ldx $B1
    lda.l !KSEQ,x
    sta $B1
    ldx $B1
    rep #$20
    lda.l !KPIC,x
    tax
    sep #$20
    lda.l !KPIC,x
    sta $A5
    lda $57
    cmp $A5
    bcc .done                   ; (no entry left)
    sbc $A5
    sta $57
.piece:
    rep #$20
    lda.l !KPIC+1,x
    clc
    adc $B5
    sta.w $08BF,y
    lda.l !KPIC+3,x
    clc
    adc $C3
    sta.w $08C1,y
    iny
    iny
    iny
    iny
    txa
    adc.w #$0005
    tax
    sep #$20
    lda.l !KPIC,x               ; (its size)
    lsr $AE
    lsr a
    ror $AE
    dec $AA
    bne +
    phx
    ldx $B3
    lda $AE
    sta.w $0ABF,x
    inc $B3
    lda #$04
    sta $AA
    plx
+   dec $A5
    bne .piece
    brl .copy
.done:
    lda $AA                     ; the last byte's entries down to their place
    cmp #$04
    beq .out
    ldx $B3
-   lsr $AE
    lsr $AE
    dec a
    bne -
    lda $AE
    sta.w $0ABF,x
.out:
    sep #$30
    plb
    plp
    rtl

; JSL (asm/w3stage.asm crash_start): the room opens: no copies any more, their page free for the crash
grein_off:
    php
    sep #$30
    lda.l !KON
    beq +
    jsr gr_free
+   plp
    rtl

; w24_step / w24_ways with one animation for the 4 ways
gr_step:
    jsr w24_step
    bra gr_show
gr_ways:
    jsr w24_ways
gr_show:
    php
    lda #!AGRE
    jsr w24_show
    plp
    rts

; Gashin (GashinMovementController): walks; a bomb on the cell next to it: it turns that way, its mouth shut, walks onto the
; bomb's cell and eats it there (SB5's $C5:189E: gone, given back): Unity's 6 pictures in 0.4 s, the last one 0.25 s more.
sb6_gashin:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !WSPD,x
    cmp #$01
    beq .eating
    lda #!AGAS
    jsr w24_step
    bcc .end
    lda #$00
.cell:                          ; on a cell: a bomb there
    sta.l !WSPD,x
    jsr gas_at
    beq .bomb
    ldy #$04                    ; next to it
-   tya
    jsr gas_bomb
    beq .go
    dey
    bne -
    lda #!AGAS
    jsr w24_ways
    bcs .end
    lda #!AGAS                  ; (shut in)
    jsr w24_wayanim
.end:
    jmp w24_end
.go:
    tya
    sta $1632,x
    lda #$10
    sta $164A,x
    lda #$02
    sta.l !WSPD,x
    lda #!AGAS+5
    jsr w24_wayanim
    bra .end
.bomb:
    lda $16AA,x
    phx
    phy
    jsl $C5189E
    sep #$30
    ply
    plx
    lda #$01
    sta.l !WSPD,x
    lda #$00
    sta.l !HA,x
    lda #!AGAS+4
    jsr w24_show
    bra .end
.eating:
    lda.l !HA,x
    inc
    sta.l !HA,x
    cmp #39
    bcc .end
    lda #$00
    bra .cell

; A = a way (1-4) from the Gashin X's cell: Z = a bomb on the cell there. Keeps X, Y.
gas_bomb:
    phy
    tay
    lda $8CCC,y
    clc
    adc $16AA,x
    ply
    bra gas_look
gas_at:
    lda $16AA,x
gas_look:
    phx
    tax
    lda $1052,x
    plx
    and #$C0
    cmp #$40
    rts

; ---------------------------------------------------------------------------
; 3-1's Flower and BusterSlime (Unity's JunctionTurningEnemyMovementController: 1.5 cells a second). 1 hit each.
sb6_flower:
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   jsr .anim
    jsr w24_step
    bcc .end
    jsr .anim
    jsr w24_ways
.end:
    jmp w24_end
.anim:
    lda $16C2,x
    cmp #!TSLIME
    beq +
    lda #!AFLO
    rts
+   lda #!ASLI
    rts

; 3-1's Frog (FrogEnemyMovementController): still 0.25 s, then a jump of 2 cells, 1.5 s, any open way, over whatever is
; there (no flames, no contact in the air); every 3 jumps its joke, 1.5 s. 1 hit. Its shadow: asm/w3stage.asm toad_oam.
; !WSPD 0 still, 1 in the air, 2 joking; !WT frames; !WSEEN jumps since its joke
!TOAD  = $7FEA7F                ; the Frog's actor
sb6_toad:
    jsr w24_hidden
    bcc +
    rtl
+   txa
    sta.l !TOAD
    jsr w24_head
    bcc +
    rtl
+   lda.l !WT,x
    inc
    sta.l !WT,x
    lda.l !WSPD,x
    beq .still
    dec
    bne +
    jmp .air
+
    lda.l !WT,x
    cmp #90
    bcc .end
    lda #$00
    sta.l !WSPD,x
    lda #14
    sta.l !WT,x
    lda #!ATOAD
    jsr w24_show
.end:
    jmp w24_end
.still:
    lda.l !WT,x
    cmp #15
    bcc .end
    lda #$00
    sta.l !WT,x
    lda.l !WSEEN,x
    cmp #$03
    bcc .leap
    lda #$00
    sta.l !WSEEN,x
    lda #$02
    sta.l !WSPD,x
    lda #!ATOAD+1
    jsr w24_show
    bra .end
.leap:
    phx
    jsl $C01DC4
    sep #$30
    plx
    and #$03
    inc
    sta.l !HN
    lda #$04
    sta.l !WTMP
.way:
    lda.l !HN
    tay
    lda $8CCC,y                 ; (SB5's cell steps, $80:8CCC: DB = $80)
    asl a
    clc
    adc $16AA,x
    cmp #$D0                    ; (off the map)
    bcs .next
    phx
    tax
    lda $1052,x
    plx
    and #$F0                    ; walls, bombs, soft blocks, cores
    beq .go
.next:
    lda.l !HN
    and #$03
    inc
    sta.l !HN
    lda.l !WTMP
    dec
    sta.l !WTMP
    bne .way
    bra .end
.go:
    lda.l !HN
    sta $1632,x
    lda #$01
    sta.l !WSPD,x
    lda.l !WSEEN,x
    inc
    sta.l !WSEEN,x
    lda $15A2,x
    ora #$0C
    sta $15A2,x
    lda #!ATOAD+2
    jsr w24_show
    jmp w24_end
.air:
    lda.l !WT,x
    phx
    tax
    lda.l toad_step,x
    sta.l !WTMP
    cpx.b #!TOADN/2+1
    bcc +
    txa
    eor #$FF
    sec
    adc #!TOADN
    tax
+   lda.l toad_high,x
    plx
    ldy $17FA,x
    bmi +
    sta $0680,y
+   lda.l !WTMP
    beq .on
    lda $1632,x
    dec
    beq .right
    dec
    beq .down
    dec
    beq .left
    dec $1872,x
    bra .on
.right:
    inc $182A,x
    bra .on
.down:
    inc $1872,x
    bra .on
.left:
    dec $182A,x
.on:
    lda.l !WT,x
    cmp #!TOADN
    bcc +
    lda #$00                    ; down
    sta.l !WSPD,x
    sta.l !WT,x
    lda $15A2,x
    and #$F3
    sta $15A2,x
    %c3($C344AA)
    lda #!ATOAD
    jsr w24_show
+   jmp w24_end
toad_step:
    db !TOADT
toad_high:
    db !TOADH

; ---------------------------------------------------------------------------
; JSL (world1's op FF 1A F6 9): the hiding task
hide_start:
    php
    sep #$30
    lda #$00
    sta.l !HREADY
    sta.l !HNUSED
    sta.l !HSOFT
    sta.l !HSTILL
    jsl $C020A1
    dl hide_task
    db $60
    plp
    rtl

hide_task:
    php
    sep #$30
    phb
    lda #$80
    pha
    plb
    lda.l $7E1031
    cmp #!STAGE
    bne .over
    lda #$00                    ; ours not yet run (the stage's intro): not drawn
    sta.l !HN
    ldx #$05
--  lda $16C2,x
    cmp #!ROBO
    beq +
    cmp #!AFIRST
    bcc .nx
    cmp #!AFIRST+3
    bcs .nx
+   lda $17FA,x
    bmi .nx
    lda.l !WSET,x
    cmp #$A5
    beq .nx                     ; (from its first frame its routine does)
    jsr w24_blank
    lda #$80                    ; and off the screen (SB5's animation may still draw a new picture before the OAM:
    sta $055F,y                 ; x = $0180; its routine's $C3:4CFC puts it back once it is out)
    lda #$01
    sta $0560,y
    lda #$01
    sta.l !HN
.nx:
    inx
    cpx #$18
    bne --
    lda.l !HREADY
    beq +
    lda.l !HN
    beq .over
    bra .end
+   ldx #$00
    ldy #$00
-   lda $1052,x
    cmp #$30
    bne +
    iny
+   inx
    cpx #$D0
    bne -
    tya
    beq .end
    cmp.l !HSOFT
    sta.l !HSOFT
    bne .moved
    lda.l !HSTILL
    inc
    sta.l !HSTILL
    cmp #$08
    bcc .end
    lda #$01
    sta.l !HREADY
    bra .end
.over:
    jsl $C021CE
.end:
    plb
    plp
    rtl
.moved:
    lda #$00
    sta.l !HSTILL
    bra .end

; X = an actor hidden at its start: into a soft block (else out where it is)
hide_one:
    phx
    jsl $C01DC4
    sep #$30
    plx
    sta.l !HCELL
    jsr hide_cell
    bcs .found
    lda #$82                    ; no block left: out now
    sta.l !HST,x
    lda #$01
    sta.l !HT,x
    rts
.found:
    pha
    lda $16AA,x                 ; its start cell: no enemy there any more
    %c3($C34B1E)
    pla
    sta $16AA,x
    pha
    asl
    asl
    asl
    asl
    sta $182A,x
    pla
    and #$F0
    sta $1872,x
    stz $1812,x
    stz $185A,x
    stz $164A,x
    lda #$81
    sta.l !HST,x
    rts

; C set, A = a soft block cell nobody has, no item, 6 or more cells from every corner (every cell once, 37 apart)
hide_cell:
    lda #$00
    sta.l !HRELAX
.pass:
    lda #$00
    sta.l !HN
.try:
    lda.l !HCELL
    clc
    adc #$25
    sta.l !HCELL
    tay
    lda $1052,y
    cmp #$30
    bne .no
    lda $145A,y
    beq +
    lda.l !HRELAX
    beq .no
+   tya                         ; |x - corner| + |y - corner| >= 6 for the nearest corner
    and #$0F
    sec
    sbc #$01
    sta $9F
    lda #$0D
    sec
    sbc $9F
    sec
    sbc #$01
    cmp $9F
    bcs +
    sta $9F
+   tya
    lsr
    lsr
    lsr
    lsr
    sec
    sbc #$01
    sta $9E
    lda #$0B
    sec
    sbc $9E
    sec
    sbc #$01
    cmp $9E
    bcs +
    sta $9E
+   lda $9E
    clc
    adc $9F
    cmp #!FAR
    bcc .no
    phx                         ; not given yet
    lda.l !HNUSED
    tax
    beq +
-   dex
    tya
    cmp.l !HUSED,x
    beq .taken
    cpx #$00
    bne -
+   lda.l !HNUSED
    tax
    tya
    sta.l !HUSED,x
    inx
    txa
    sta.l !HNUSED
    tya
    plx
    sec
    rts
.taken:
    plx
.no:
    lda.l !HN
    dec
    sta.l !HN
    beq +
    jmp .try
+   lda.l !HRELAX               ; none without an item: once more, items allowed
    bne +
    inc
    sta.l !HRELAX
    jmp .pass
+   clc
    rts

; ---------------------------------------------------------------------------
; 2-5 (features/sb1_enemies.py KINDS "pikarin", "kuragarin"; features/world2.py): SB6 Unity's Pikarin and Kuragarin
; (LightSensitiveEnemyMovementController) as SB5 actors (simplified), one routine. Both walk from cell to cell (straight on
; with 1-2 ways open, else a random one: w24_ways); they never go after a player (the owner's call: no Unity vision).
; Speed (Unity's 2 cells a second): half a pixel a frame; energized (Unity's "Charge" pictures, animations 4-7): twice that.
; The Kuragarin is energized while the stage is lit, the Pikarin while it is dark (!LIGHT: asm/world2.asm w25_light, the
; switch). 2 hits each. !WSPD,x = 1 while energized.
!KE    = $7FEAA8              ; scratch: energized, the kind's first animation
!KA    = $7FEAA9

sb6_pika:
    lda.l !LIGHT
    eor #$01                    ; energized in the dark
    ldy #!APIKA
    bra w25_light
sb6_kura:
    lda.l !LIGHT                ; energized while lit
    ldy #!AKURA
w25_light:
    and #$01
    sta.l !KE
    tya
    sta.l !KA
    jsr w24_hidden
    bcc +
    rtl
+   jsr w24_head
    bcc +
    rtl
+   lda.l !KE
    sta.l !WSPD,x
    beq +
    lda.l !KA
    clc
    adc #$04
    sta.l !KA
+   lda $164A,x
    beq +
    lda.l !KA                   ; (the light changed between two cells: its pictures now)
    jsr w24_wayanim
+   ldy #$02
    lda.l !WSPD,x
    beq +
    ldy #$04
+   lda.l !KA
    jsr w25_step
    bcc .end
    lda.l !KA
    jsr w24_ways
.end:
    jmp w24_end

; A = the kind's first walking animation, Y = speed (quarters of a pixel a frame) on the way $1632 while $164A > 0 (a bomb
; put ahead in the first half of the way: back, as w24_step). C set: on a cell's center (the caller picks a way)
w25_step:
    sta.l !WTMP+1
    lda $164A,x
    bne +
    %c3($C344AA)
    sec
    rts
+   tya
    clc
    adc.l !WT,x
    sta.l !WT,x
.px:
    lda.l !WT,x
    cmp #$04
    bcc .done
    sbc #$04
    sta.l !WT,x
    jsr w25_px
    lda $164A,x
    bne .px
.done:
    clc
    rts

; one pixel of w25_step (w24_step's)
w25_px:
    dec $164A,x
    lda $164A,x
    cmp #$09
    bcc .move
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcs .move
    lda $1632,x                 ; back
    inc
    and #$03
    inc
    sta $1632,x
    lda #$10
    sec
    sbc $164A,x
    dec
    sta $164A,x
    lda.l !WTMP+1
    jsr w24_wayanim
    lda $164A,x
    beq .done
.move:
    lda $1632,x
    cmp #$01
    beq .right
    cmp #$02
    beq .down
    cmp #$03
    beq .left
    dec $1872,x
    rts
.right:
    inc $182A,x
    rts
.down:
    inc $1872,x
    rts
.left:
    dec $182A,x
.done:
    rts

incsrc "w3en.asm"
incsrc "w3fx.asm"

end:

print "SYM sb6_pika ", hex(sb6_pika)
print "SYM sb6_kura ", hex(sb6_kura)
print "SYM sb6_redmech ", hex(sb6_redmech)
print "SYM sb6_munchie ", hex(sb6_munchie)
print "SYM sb6_blocker ", hex(sb6_blocker)
print "SYM w24_robo ", hex(w24_robo)
print "SYM sb6_rockun ", hex(sb6_rockun)
print "SYM sb6_grein ", hex(sb6_grein)
print "SYM grein_oam ", hex(grein_oam)
print "SYM grein_off ", hex(grein_off)
print "SYM sb6_toad ", hex(sb6_toad)
print "SYM sb6_flower ", hex(sb6_flower)
print "SYM sb6_gashin ", hex(sb6_gashin)
print "SYM hide_start ", hex(hide_start)
print "SYM sb6_w3e ", hex(sb6_w3e)
print "SYM st_fix ", hex(st_fix)
print "SYM w3_fx ", hex(fx_oam)
print "SYM end ", hex(end)
