; World 3's room stages from 3-3 on (tools/sb6/features/sb1_enemies.py LOCAL_KINDS): one routine for all their kinds, sb6_w3e,
; assembled inside asm/w24.asm (its walk: w24_step / w24_ways, 1.5 cells a second). Each kind's numbers come from tables
; indexed by type - !TW3 (sb1_enemies `abil`): its ability (0 none, 1 dive, 2 hop, 3 strike, 4 shock), 4-frame steps to its
; first use and between uses, the frames of its parts. Its animations: 4 walking ones (right, down, left, up) from w3e_walk,
; then the ability's: dive = going under, under water (4 ways), coming up; hop = the jump's 4 ways; strike = its 4 ways;
; shock = one.
;
; !WSPD 0 walk, 1 the ability's first part, 2 under water (dive), 3 coming up (dive); !WT frames in the part (word: !ET);
; !WSEEN 4-frame steps to the next use (w32_timer).

!EON  = $7FE160                 ; per actor (24): 1 once its first wait is set
!ET   = $7FE178                 ; per actor (24, words: 48 bytes): frames in the part
!EK   = $7FE1A8                 ; the kind (type - !TW3)
!EC   = $7FE1A9                 ; scratch: a cell

macro ek(tab)                   ; A = tab[kind]. Keeps X, Y
    phx
    lda.l !EK
    tax
    lda.l <tab>,x
    plx
endmacro

sb6_w3e:
    jsr w24_hidden
    bcc +
    rtl
+   lda.l $7E1CC8               ; the exit reached: flames and contact back on, so that Unity's EnemyCleanup kills it too
    bpl +                       ; (asm/world1.asm knight_hit, from w24_head's flame test)
    lda.l $7FFDB1
    cmp #$04
    bcc +
    lda $15A2,x
    and #$F3
    sta $15A2,x
+   jsr w24_head
    bcc +
    rtl
+   lda $16C2,x
    sec
    sbc #!TW3
    sta.l !EK
    lda.l !EON,x
    bne +
    inc
    sta.l !EON,x
    %ek(w3e_p0)
    sta.l !WSEEN,x
    lda #$00
    sta.l !WSPD,x
+   lda.l !WSPD,x
    beq .walk
    jmp w3e_part
.walk:
    jsr w32_timer
    %ek(w3e_walk)
    jsr w24_step
    bcc .end
    lda.l !WSEEN,x
    bne .on
    %ek(w3e_ab)
    beq .on
    jmp w3e_use
.on:
    lda $16C2,x
    cmp #$5E
    beq .aim
    cmp #$55
    bne .wander
.aim:
    jsr w3e_line
    bcs .end
.wander:
    %ek(w3e_walk)
    jsr w24_ways
.end:
    jmp w24_end

; On a junction, Dash pursues a lined-up player for up to five seconds
; after losing sight. Faroh backs off when approached within two tiles.
; Consult the same live obstacle test as the regular walk before turning.
w3e_line:
    ldy #3
.look:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $16AA,y
    eor $16AA,x
    beq .next
    bit #$F0
    beq .across
    bit #$0F
    bne .next
    lda $1872,y
    sec
    sbc $1872,x
    bcc .up
    pha
    lda #2
    bra .way
.up:
    eor #$FF
    inc
    pha
    lda #4
    bra .way
.next:
    dey
    bpl .look
    clc
    rts
.across:
    lda $182A,y
    sec
    sbc $182A,x
    bcc .left
    pha
    lda #1
    bra .way
.left:
    eor #$FF
    inc
    pha
    lda #3
.way:
    sta $1FEC
    lda $16C2,x
    cmp #$55
    beq .retreat
    pla
    lda #75
    sta.l !WSEEN,x
    bra .try
.retreat:
    pla
    cmp #33
    bcs .next
    lda $1FEC
    dec
    eor #2
    inc
    sta $1FEC
.try:
    %c3($C3456E)
    bcc .out
    lda $1FEC
    sta $1632,x
    %ek(w3e_walk)
    jmp w24_go
.out:
    rts

w3e_again:                      ; its next use: !WSEEN steps away, walking
    %ek(w3e_p)
    sta.l !WSEEN,x
    lda #$00
    sta.l !WSPD,x
    lda $15A2,x
    and #$F3
    sta $15A2,x
    %ek(w3e_walk)
    jsr w24_wayanim
    jmp w24_end

w3e_use:                        ; on a cell's centre, its wait over: A = its ability
    cmp #$02
    bne .go
    jsr w3e_hopway              ; (a hop: a free cell 2 away, its way first)
    bcs .go
    lda #$08                    ; (none: walk on, look again 32 frames later)
    sta.l !WSEEN,x
    %ek(w3e_walk)
    jsr w24_ways
    jmp w24_end
.go:
    lda #$01
    sta.l !WSPD,x
    lda #$00
    sta.l !ET,x
    sta.l !ET+24,x
    %ek(w3e_ab)
    cmp #$04
    beq .one
    cmp #$02
    bne .ways
    lda $15A2,x                 ; in the air: no flames, no contact
    ora #$0C
    sta $15A2,x
.ways:
    %ek(w3e_walk)
    clc
    adc #$04
    jsr w24_wayanim
    jmp w24_end
.one:
    %ek(w3e_walk)
    clc
    adc #$04
    jsr w24_show
    jmp w24_end

w3e_part:
    lda.l !ET,x                 ; one more frame (word)
    inc
    sta.l !ET,x
    bne +
    lda.l !ET+24,x
    inc
    sta.l !ET+24,x
+   lda.l !WSPD,x
    cmp #$02
    bne +
    jmp w3e_under
+   cmp #$03
    bne +
    jmp w3e_up
+   %ek(w3e_ab)
    cmp #$02
    bne +
    jmp w3e_air
+   pha
    jsr w3e_long                ; C set: the part is over
    pla
    bcc +
    cmp #$01
    bne .back
    lda #$02                    ; dive: under water, invulnerable, no contact (w3e_fl: $0C; a Crawler's roll $04, it still hurts)
    sta.l !WSPD,x
    %ek(w3e_fl)
    ora $15A2,x
    sta $15A2,x
    %ek(w3e_l2)
    sta.l !WSEEN,x
    %ek(w3e_walk)
    clc
    adc #$05
    jsr w24_wayanim
    jmp w24_end
.back:
    jmp w3e_again
+   cmp #$03
    beq .strike
    cmp #$04
    bne .end
    lda $16AA,x                 ; shock: the 4 cells round it
    inc
    jsr w3e_hit
    lda $16AA,x
    dec
    jsr w3e_hit
    lda $16AA,x
    clc
    adc #$10
    jsr w3e_hit
    lda $16AA,x
    sec
    sbc #$10
    jsr w3e_hit
.end:
    jmp w24_end
.strike:
    lda.l !ET,x                 ; the cell ahead, while its long pictures show (Unity's sequence positions 2-6 of 9)
    cmp #14
    bcc .end
    cmp #49
    bcs .end
    phx
    lda $1632,x
    tay
    lda $8CCC,y                 ; (SB5's cell steps, $80:8CCC: DB = $80)
    plx
    clc
    adc $16AA,x
    jsr w3e_hit
    bra .end

w3e_long:                       ; C set: !ET >= the part's frames (w3e_l1h / w3e_l1, a word)
    %ek(w3e_l1h)
    sta.l !EC
    lda.l !ET+24,x
    cmp.l !EC
    bne +
    %ek(w3e_l1)
    sta.l !EC
    lda.l !ET,x
    cmp.l !EC
+   rts

w3e_under:                      ; dive, under water: walks on until !WSEEN is over, then comes up on a cell's centre
    jsr w32_timer
    %ek(w3e_walk)
    clc
    adc #$05
    jsr w24_step
    bcc .end
    lda.l !WSEEN,x
    beq .up
    %ek(w3e_walk)
    clc
    adc #$05
    jsr w24_ways
.end:
    jmp w24_end
.up:
    lda #$03
    sta.l !WSPD,x
    lda #$00
    sta.l !ET,x
    sta.l !ET+24,x
    %ek(w3e_walk)
    clc
    adc #$09
    jsr w24_show
    bra .end

w3e_up:                         ; dive, coming up: hittable again at its end (Unity's)
    %ek(w3e_l3)
    sta.l !EC
    lda.l !ET,x
    cmp.l !EC
    bcc +
    jmp w3e_again
+   jmp w24_end

w3e_air:                        ; hop: 32 pixels in !HOPN frames (hop_step), up and down (hop_high)
    lda.l !ET,x
    cmp.b #!HOPN+1
    bcc +
    lda.b #!HOPN
+   phx
    tax
    lda.l hop_high,x
    sta.l !EC
    lda.l hop_step,x
    plx
    ldy $17FA,x
    bmi +
    pha
    lda.l !EC
    sta $0680,y
    pla
+   tay
    beq .on
-   lda $1632,x
    dec
    beq .right
    dec
    beq .down
    dec
    beq .left
    dec $1872,x
    bra .next
.right:
    inc $182A,x
    bra .next
.down:
    inc $1872,x
    bra .next
.left:
    dec $182A,x
.next:
    dey
    bne -
.on:
    lda.l !ET,x
    cmp.b #!HOPN
    bcc +
    ldy $17FA,x                 ; down
    bmi ++
    lda #$00
    sta $0680,y
++  %c3($C344AA)
    jmp w3e_again
+   jmp w24_end

; C set: a way with a free cell 2 away (no wall, bomb, soft block or core there), its own first, then the others; $1632 = it.
w3e_hopway:
    lda $1632,x
    sta.l !EC
    lda #$04
    sta.l !EC+1
.way:
    lda.l !EC
    phx
    tay
    lda $8CCC,y
    plx
    asl a
    clc
    adc $16AA,x
    cmp #$D0                    ; (off the map)
    bcs .next
    phx
    tax
    lda $1052,x
    plx
    and #$F0
    beq .go
.next:
    lda.l !EC
    and #$03
    inc
    sta.l !EC
    lda.l !EC+1
    dec
    sta.l !EC+1
    bne .way
    clc
    rts
.go:
    lda.l !EC
    sta $1632,x
    sec
    rts

w3e_hit:                        ; A = cell: every seat there (alive, no shield) is hit, as by SB5's mine cart ($15A2 bit 6). Keeps X
    sta.l !EC
    ldy #$03
-   lda $17FA,y
    bmi +
    lda $15A2,y
    and #$84                    ; (dead; its shield)
    bne +
    lda $16AA,y
    cmp.l !EC
    bne +
    lda $15A2,y
    ora #$40
    sta $15A2,y
+   dey
    bpl -
    rts

w3e_ab:   db !W3EAB
w3e_p0:   db !W3EP0
w3e_p:    db !W3EP
w3e_l1:   db !W3EL1
w3e_l1h:  db !W3EL1H
w3e_l2:   db !W3EL2
w3e_l3:   db !W3EL3
w3e_fl:   db !W3EFL
w3e_walk: db !W3EWALK
hop_step: db !HOPT
hop_high: db !HOPH
