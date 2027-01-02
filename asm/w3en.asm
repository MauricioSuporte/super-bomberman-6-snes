; World 3's room stages from 3-3 on (tools/sb6/features/sb1_enemies.py LOCAL_KINDS): one routine for all their kinds, sb6_w3e,
; assembled inside asm/w24.asm (its walk: w24_step / w24_ways). Unity's controllers, one of each kind a stage; their shots
; (webs, stars, rockets ...) = asm/w3fx.asm. Numbers a kind: the tables at the end, indexed by type - !TW3 (the IceTower's small
; ones: !KMINI). Animations: 4 walking ones (right, down, left, up) from w3e_walk, then each kind's own (LOCAL_KINDS).
;
; !WSPD 0 walk, else the ability's part (2 = on the move without w24_step's look at a bomb ahead: dive, roll, flight);
; w3e_cell: a kind on a cell's centre (C set: it chose), w3e_part: every frame of an ability. !WSEEN 4-frame steps to its next
; ability, !EV a second counter of 4-frame steps, !ET frames in the part.

macro anim(n)                   ; its animation n, one for the 4 ways
    lda.b #<n>
    jsr w3e_anim
endmacro

macro ways(n)                   ; its animation n + way
    lda.b #<n>
    jsr w3e_ways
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
+   txa
    sta.l !EX
    lda $16C2,x
    sec
    sbc #!TW3
    sta.l !EK
    lda.l !EON,x
    bne +
    lda #$00
    sta.l !EM,x
    jsr w3e_init
+   lda.l !EM,x
    beq +
    lda #!KMINI
    sta.l !EK
+   jsr st_tick
    jsr w24_head
    bcc .live
    jsr w3e_died
    rtl
.live:
    lda $0069
    and #$03
    bne +
    lda.l !WSEEN,x
    beq ++
    dec
    sta.l !WSEEN,x
++  lda.l !EV,x
    beq +
    dec
    sta.l !EV,x
+   lda.l !WSPD,x
    bne .part
    %ek(w3e_walk)
    jsr w24_step
    bcc .end
    lda.l !EK
    asl a
    tax
    jsr (w3e_cell,x)
    bcs .end
    %ek(w3e_walk)
    jsr w24_ways
.end:
    jmp w24_end
.part:
    lda.l !ET,x
    inc
    beq +
    sta.l !ET,x
+   lda.l !EK
    asl a
    tax
    jsr (w3e_part,x)
    jmp w24_end

w3e_init:                       ; X = a new actor (!EK its kind, !EM): its counters, its sheet's first tile. Keeps X
    lda #$01
    sta.l !EON,x
    lda #$00
    sta.l !WSPD,x
    sta.l !ET,x
    sta.l !EA,x
    sta.l !ESP,x
    sta.l !EFR,x
    sta.l !SPIC,x
    sta.l !SHLF,x
    dec
    sta.l !SCOL,x
    %ek(w3e_p0)
    sta.l !WSEEN,x
    lda #90                     ; (Gurun: 6 s on the ground)
    sta.l !EV,x
    lda.l !EK
    cmp #!KICE
    bne +
    lda #120                    ; (IceTower: 8 s on the snow)
    sta.l !EV,x
+   lda.b #!W3EMPTY>>16         ; nothing drawn before its first pose
    sta.l !SPB,x
    lda.b #!W3EMPTY>>8
    sta.l !SPH,x
    lda.b #!W3EMPTY
    sta.l !SPL,x
    ldy $17FA,x
    bmi +
    lda $073F,y
    sta.l !SBL,x
    lda $0740,y
    and #$01
    sta.l !SBH,x
+   rts

; ---- helpers (X = actor kept, M / X 8-bit)
w3e_anim:
    sta.l !EAN
    %ek(w3e_walk)
    clc
    adc.l !EAN
    jmp w24_show
w3e_ways:
    sta.l !EAN
    %ek(w3e_walk)
    clc
    adc.l !EAN
    jmp w24_wayanim
w3e_state:                      ; A = the part that begins
    sta.l !WSPD,x
    lda #$00
    sta.l !ET,x
    rts

w3e_rest:                       ; back to its walk: hittable, its next ability `wait` away
    %ek(w3e_p)
    sta.l !WSEEN,x
w3e_back:
    lda #$00
    sta.l !WSPD,x
    lda $15A2,x
    and #$F3
    sta $15A2,x
    %ways(0)
    rts

w3e_safe:                       ; no flames, no contact
    lda $15A2,x
    ora #$0C
    sta $15A2,x
    rts

w3e_more:                       ; A = a mask: that many 4-frame steps more before its ability
    sta.l !EC
    phx
    jsl $C01DC4
    sep #$30
    plx
    and.l !EC
    clc
    adc.l !WSEEN,x
    sta.l !WSEEN,x
    rts

w3e_rnd:
    phx
    jsl $C01DC4
    sep #$30
    plx
    cmp #$00
    rts

; The nearest live seat: !EW = pixels to it across / down, !SS = its way across (1 / 3), !SS+1 = down / up (2 / 4). C clear: none
w3e_near:
    lda #$FF
    sta.l !SS+2
    ldy #$03
.seat:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $182A,y
    sec
    sbc $182A,x
    bcs +
    eor #$FF
    inc
+   sta.l !SS+3
    lsr a
    sta.l !SS+4
    lda $1872,y
    sec
    sbc $1872,x
    bcs +
    eor #$FF
    inc
+   pha
    lsr a
    clc
    adc.l !SS+4
    cmp.l !SS+2
    bcs .far
    sta.l !SS+2
    pla
    sta.l !EW+1
    lda.l !SS+3
    sta.l !EW
    lda $182A,y
    cmp $182A,x
    lda #$01
    bcs +
    lda #$03
+   sta.l !SS
    lda $1872,y
    cmp $1872,x
    lda #$02
    bcs +
    lda #$04
+   sta.l !SS+1
    bra .next
.far:
    pla
.next:
    dey
    bpl .seat
    lda.l !SS+2
    cmp #$FF
    beq .none
    sec
    rts
.none:
    clc
    rts

w3e_toward:                     ; A = the way to the nearest seat (the longer axis). C clear: nobody
    jsr w3e_near
    bcc +
    lda.l !EW
    cmp.l !EW+1
    lda.l !SS
    bcs +
    lda.l !SS+1
    sec
+   rts

; A = walking animations: toward the nearest seat, the longer axis first, the other one if it is shut (Unity's path search, a
; step at a time). C clear: neither (w24_ways then)
w3e_chase:
    sta.l !EAN
    jsr w3e_near
    bcs w3e_chase2
    rts
w3e_chase2:                     ; (!EW, !SS set)
    lda.l !EW
    cmp.l !EW+1
    bcc .down
    jsr .across
    bcs .go
    jsr .along
    bcs .go
.no:
    clc
    rts
.down:
    jsr .along
    bcs .go
    jsr .across
    bcc .no
.go:
    lda $1FEC
    sta $1632,x
    lda.l !EAN
    jmp w24_go
.across:
    lda.l !EW
    cmp #$08
    bcc .shut
    lda.l !SS
    bra .try
.along:
    lda.l !EW+1
    cmp #$08
    bcc .shut
    lda.l !SS+1
.try:
    sta $1FEC
    dec                         ; (back only every other time: not to and fro before a shut way)
    eor #$02
    inc
    cmp $1632,x
    bne +
    jsr w3e_rnd
    bmi .shut
+   %c3($C3456E)
    rts
.shut:
    clc
    rts

; A = cells at most: a seat in one of the 4 lanes with nothing between: C set, $1FEC = its way, !EC+1 cells away
w3e_sight:
    sta.l !EC
    ldy #$03
.seat:
    lda $17FA,y
    ora $15A2,y                 ; (no object; dead)
    bmi .next
    lda $16AA,y
    eor $16AA,x
    beq .next
    bit #$F0
    beq .across
    bit #$0F
    bne .next
    lda $16AA,y
    sec
    sbc $16AA,x
    bcs +
    eor #$FF
    inc
    pha
    lda #$04
    bra ++
+   pha
    lda #$02
++  sta $1FEC
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    bra .far
.across:
    lda $16AA,y
    sec
    sbc $16AA,x
    bcs +
    eor #$FF
    inc
    pha
    lda #$03
    bra ++
+   pha
    lda #$01
++  sta $1FEC
    pla
.far:
    sta.l !EC+1
    dec
    cmp.l !EC
    bcs .next
    phx
    phy
    pha
    ldy $1FEC
    lda $16AA,x
    tax
    pla
-   dec
    bmi .seen
    pha
    txa
    clc
    adc $8CCC,y                 ; (SB5's cell steps, $80:8CCC: DB = $80)
    tax
    lda $1052,x
    and #$F0
    beq +
    pla
    ply
    plx
    bra .next
+   pla
    bra -
.seen:
    ply
    plx
    sec
    rts
.next:
    dey
    bmi +
    jmp .seat
+   clc
    rts

; A bomb in one of the 4 lanes, up to 10 cells away, nothing between: C set, $1FEC = its way, !EC+1 cells away
w3e_bomb:
    ldy #$04
.way:
    lda #$00
    sta.l !EC+1
    phx
    lda $16AA,x
    tax
-   lda.l !EC+1
    inc
    sta.l !EC+1
    cmp #$0B
    bcs +
    txa
    clc
    adc $8CCC,y
    tax
    lda $1052,x
    and #$F0
    beq -
    and #$C0
    cmp #$40
    bne +
    plx
    sty $1FEC
    sec
    rts
+   plx
    dey
    bne .way
    clc
    rts

w3e_ahead:                      ; A = a way: the cell there from X's
    phy
    tay
    lda $8CCC,y
    ply
    clc
    adc $16AA,x
    rts

w3e_drop:                       ; A = cell: a soft block there, on plain floor only, nobody on it. Keeps X
    sta.l !EC
    ldy #$03
-   lda $17FA,y
    bmi +
    lda $15A2,y
    bmi +
    lda $16AA,y
    cmp.l !EC
    beq .no
+   dey
    bpl -
    phx
    lda.l !EC
    tax
    lda $1052,x
    ora $1152,x
    bne ++
    txa
    jsl $C04383
    sep #$30
++  plx
.no:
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

w3e_died:                       ; its last frame: an IceTower leaves its 4 small ones, 0.5 s later (not when the exit's cleanup kills it)
    lda.l !EK
    cmp #!KICE
    bne +
    lda $15A2,x
    bpl +
    lda.l $7E1CC8
    bmi +
    lda #$09
    jsr fx_new
+   rts

; ---- the kinds on a cell's centre (the actor in !EX). C set: its way / ability chosen
macro actor()
    lda.l !EX
    tax
endmacro

c_goga:                         ; (Goga) a bomb in line: under; else after the players
    %actor()
    lda.l !WSEEN,x
    bne +
    jsr w3e_bomb
    bcs c_dive
+   %ek(w3e_walk)
    jmp w3e_chase
c_sandi:
    %actor()
    lda.l !WSEEN,x
    bne c_none
    jsr w3e_bomb
    bcc c_none
c_dive:
    lda #$01
    jsr w3e_state
    %anim(4)
    sec
    rts
c_none:
    clc
    rts

p_dive:                         ; 1 going under, 2 under (8 s, !EV), 3 coming up (Goga, Sandi, IceTower)
    %actor()
    lda.l !WSPD,x
    cmp #$02
    beq .under
    %ek(w3e_l1)
    cmp.l !ET,x
    bcc +
    rts
+   lda.l !WSPD,x
    cmp #$03
    beq .up
    lda #$02
    jsr w3e_state
    jsr w3e_safe
    lda #120
    sta.l !EV,x
    %ways(5)
    rts
.up:
    lda.l !EK
    cmp #!KICE
    beq .ice
    jmp w3e_rest
.ice:
    lda #120
    sta.l !EV,x
    jsr w3e_back
    jsr w3e_rnd                 ; (35 %: still for 2 s)
    cmp #90
    bcs +
    lda #$05
    jsr w3e_state
    %anim(10)
+   rts
.under:
    %ek(w3e_walk)
    clc
    adc #$05
    jsr w24_step
    bcc .on
    lda.l !EV,x
    bne .go
    lda #$03
    jsr w3e_state
    %anim(9)
.on:
    rts
.go:
    lda.l !EK
    bne .wander
    lda #$05
    clc
    adc.l w3e_walk
    jsr w3e_chase
    bcs .on
.wander:
    %ek(w3e_walk)
    clc
    adc #$05
    jmp w24_ways

c_biiron:
    %actor()
    lda.l !WSEEN,x
    bne .none
    jsr w3e_hopway              ; a free cell 2 away, its way first
    bcc .none
    lda #$01
    jsr w3e_state
    jsr w3e_safe
    %ways(4)
    sec
    rts
.none:
    clc
    rts
p_biiron:
    %actor()
    lda.l !ET,x
    phx
    tax
    lda.l hop_high,x
    sta.l !EC+1
    lda.l hop_step,x
    sta.l !EC
    plx
    jsr w3e_leap
    lda.l !ET,x
    cmp.b #!HOPN
    bcc +
    jsr w3e_land
    jsr w3e_rest
    lda #$2F
    jmp w3e_more
+   rts

w3e_leap:                       ; !EC pixels on its way, !EC+1 high
    ldy $17FA,x
    bmi +
    lda.l !EC+1
    sta $0680,y
+   lda.l !EC
    beq .out
    tay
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
.out:
    rts
w3e_land:                       ; down, on the cell's centre
    ldy $17FA,x
    bmi +
    lda #$00
    sta $0680,y
+   %c3($C344AA)
    rts

; C set: a way with a free cell 2 away (no wall, bomb, soft block or core there), its own first, then the others; $1632 = it.
w3e_hopway:
    lda $1632,x
    sta.l !EC
    lda #$04
    sta.l !EC+1
.way:
    lda.l !EC
    jsr w3e_two
    bcs .go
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
    rts
w3e_two:                        ; A = a way: C set if the cell 2 away is free
    phy
    tay
    lda $8CCC,y
    ply
    asl a
    clc
    adc $16AA,x
    cmp #$D0                    ; (off the map)
    bcs .no
    phx
    tax
    lda $1052,x
    plx
    and #$F0
    bne .no
    sec
    rts
.no:
    clc
    rts

c_isogin:
    %actor()
    lda.l !WSEEN,x
    bne .none
    jsr w3e_toward
    bcc .none
    sta $1632,x
    lda #$01
    jsr w3e_state
    %ways(4)
    sec
    rts
.none:
    clc
    rts
p_isogin:
    %actor()
    lda.l !ET,x                 ; the cell ahead, while its long pictures show (Unity's sequence positions 2-6 of 9)
    cmp #60
    bcc +
    jmp w3e_rest
+   cmp #14
    bcc .end
    cmp #49
    bcs .end
    lda $1632,x
    jsr w3e_ahead
    jsr w3e_hit
.end:
    rts

c_fish:
    %actor()
    lda.l !WSEEN,x
    bne .none
    lda #$08
    jsr w3e_sight
    bcc .none
    lda $1FEC
    sta $1632,x
    lda #$01
    jsr w3e_state
    %ways(4)
    sec
    rts
.none:
    clc
    rts
p_fish:
    %actor()
    lda.l !ET,x
    cmp #30
    bcc +
    lda #$03
    jsr fx_new
    jmp w3e_rest
+   rts

c_jelly:
    %actor()
    lda.l !WSEEN,x
    bne .none
    lda #$01
    jsr w3e_state
    sec
    rts
.none:
    clc
    rts
p_jelly:                        ; 1 still 0.5 s, 3 its shock, 5 s: the 4 cells round it, no flame hurts it
    %actor()
    lda.l !WSPD,x
    cmp #$03
    beq .shock
    lda.l !ET,x
    cmp #30
    bcc .end
    lda #$03
    jsr w3e_state
    lda #75
    sta.l !EV,x
    lda $15A2,x
    ora #$04
    sta $15A2,x
    %anim(4)
.end:
    rts
.shock:
    lda.l !EV,x
    bne +
    jmp w3e_rest
+   lda $0069                   ; (a cell a frame)
    and #$03
    inc
    jsr w3e_ahead
    jmp w3e_hit

c_spider:
    %actor()
    lda.l !WSEEN,x
    bne .none
    jsr w3e_toward
    bcc .none
    dec                         ; its back to them
    eor #$02
    inc
    sta.l !EA,x
    lda #$01
    jsr w3e_state
    sec
    rts
.none:
    clc
    rts
p_spider:                       ; 1 turning (0.15 s a step), then 0.5 s, its web; 3 still 3 s
    %actor()
    lda.l !WSPD,x
    cmp #$03
    beq .wait
    lda $1632,x
    cmp.l !EA,x
    beq .aim
    lda.l !ET,x
    cmp #$09
    bcc .end
    lda #$00
    sta.l !ET,x
    lda $1632,x
    and #$03
    inc
    sta $1632,x
    %ways(0)
.end:
    rts
.aim:
    lda.l !ET,x
    cmp #30
    bcc .end
    lda #$01
    jsr fx_new
    bcc +
    phx
    tax
    lda.l !FW,x                 ; (out of its back)
    dec
    eor #$02
    inc
    sta.l !FW,x
    plx
+   lda #$03
    jmp w3e_state
.wait:
    lda.l !ET,x
    cmp #180
    bcc .end
    jsr w3e_rest
    lda #$1F
    jmp w3e_more

c_faroh:
    %actor()
    lda.l !WSEEN,x
    bne .walk
    lda #$01
    jsr w3e_state
    sec
    rts
.walk:
    jsr w3e_near
    bcc .out
    lda.l !EW                   ; 2 cells or less: away from them for 4 s
    clc
    adc.l !EW+1
    bcs +
    cmp #37
    bcs +
    lda #60
    sta.l !EV,x
+   lda.l !EV,x
    beq .chase
    cmp #61
    bcs .chase
    lda.l !SS
    dec
    eor #$02
    inc
    sta.l !SS
    lda.l !SS+1
    dec
    eor #$02
    inc
    sta.l !SS+1
    lda #$FF                    ; (both ways worth it)
    sta.l !EW
    sta.l !EW+1
.chase:
    lda.l w3e_walk+7
    sta.l !EAN
    jmp w3e_chase2
.out:
    clc
    rts
p_faroh:                        ; 0.5 s still, then 2 s of fire ahead of it while it walks
    %actor()
    lda.l !ET,x
    cmp #30
    bcc +
    lda #$07
    jsr fx_new
    jsr w3e_rest
    lda #30
    clc
    adc.l !WSEEN,x
    sta.l !WSEEN,x
    lda #$1F
    jmp w3e_more
+   rts

c_crawler:
    %actor()
    lda.l !WSEEN,x
    bne .none
    lda #$01
    jsr w3e_state
    %ways(4)
    sec
    rts
.none:
    clc
    rts
p_crawler:                      ; 1 getting ready, 2 rolling 2-4 s: no flame hurts it
    %actor()
    lda.l !WSPD,x
    cmp #$02
    beq .roll
    lda.l !ET,x
    cmp #30
    bcc .on
    lda #$02
    jsr w3e_state
    lda $15A2,x
    ora #$04
    sta $15A2,x
    jsr w3e_rnd
    and #$1F
    clc
    adc #30
    sta.l !EV,x
    %ways(8)
.on:
    rts
.roll:
    %ek(w3e_walk)
    clc
    adc #$08
    jsr w24_step
    bcc .on
    lda.l !EV,x
    bne +
    jsr w3e_rest
    lda #$1F
    jmp w3e_more
+   %ek(w3e_walk)
    clc
    adc #$08
    jmp w24_ways

c_ice:
    %actor()
    lda.l !EV,x
    bne +
    jmp c_dive
+   lda.l !WSEEN,x
    bne .none
    lda #$08
    jsr w3e_sight
    bcc .none
    lda $1FEC
    sta $1632,x
    lda #$04
    jsr w3e_state
    %anim(10)
    sec
    rts
.none:
    clc
    rts
p_ice:                          ; 1-3 p_dive, 4 taking aim 0.5 s, 5 still 2 s
    %actor()
    lda.l !WSPD,x
    cmp #$04
    bcs +
    jmp p_dive
+   bne .wait
    lda.l !ET,x
    cmp #30
    bcc .on
    lda #$02
    jsr fx_new
    jmp w3e_rest
.wait:
    lda.l !ET,x
    cmp #120
    bcc .on
    jmp w3e_back
.on:
    rts

c_mini:                         ; an IceTower's small one: off on its own way first, hittable from its next cell on
    %actor()
    lda.l !EV,x
    bne +
    lda $15A2,x
    and #$F3
    sta $15A2,x
+   lda.l !EA,x
    beq c_mini_no
    sta $1FEC
    lda #$00
    sta.l !EA,x
    %c3($C3456E)
    bcc c_mini_no
    lda $1FEC
    sta $1632,x
    %ek(w3e_walk)
    jmp w24_go
c_mini_no:
    clc
p_none:
    rts

c_pengo:
    %actor()
    jsr w3e_bomb
    bcc .none
    lda.l !EC+1
    cmp #$02
    bcc .none
    lda $1FEC
    sta.l !EA,x
    jsr w3e_ahead
    phx
    tax
    lda $1152,x
    plx
    and #$10                    ; (an enemy there)
    bne .none
    lda.l !EA,x
    sta $1632,x
    lda $1662,x
    sta.l !EHP,x
    lda #$01
    jsr w3e_state
    %ways(4)
    lda #$05
    jsr fx_new
    sec
    rts
.none:
    clc
    rts
p_pengo:                        ; 0.7 s, then the snow on the cell ahead is a soft block (not if it was hit meanwhile)
    %actor()
    lda.l !ET,x
    cmp #42
    bcc .on
    lda $1662,x
    cmp.l !EHP,x
    bne +
    lda.l !EA,x
    jsr w3e_ahead
    jsr w3e_drop
+   jmp w3e_back
.on:
    rts

; Korobokkuru: pictures of its walk up and down only. A way across = a jump over a cell (from the 4 ways, at random, as
; Unity's junctions; straight on with 1 or 2 ways open)
c_korob:
    %actor()
    lda $1632,x
    and #$01
    bne .pick                   ; (it came by a jump)
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .pick
    jsr w3e_rnd                 ; straight on, 2 times of 3; else it looks for another way
    cmp #170
    bcs .pick
    lda $1632,x
    bra .walk
.pick:
    jsr w3e_rnd
    and #$03
    inc
    sta.l !SS
    lda #$04
    sta.l !SS+1
.try:
    lda.l !SS
    bit #$01
    bne .across
    sta $1FEC
    %c3($C3456E)
    bcc .next
    lda.l !SS
.walk:
    sta $1632,x
    lda.l w3e_walk+11
    jmp w24_go
.across:
    jsr w3e_two
    bcc .next
    lda.l !SS
    sta $1632,x
    lda #$01
    jsr w3e_state
    %anim(4)
    sec
    rts
.next:
    lda.l !SS
    and #$03
    inc
    sta.l !SS
    lda.l !SS+1
    dec
    sta.l !SS+1
    bne .try
    jsr w3e_hopway              ; shut in: a jump any way
    bcc .still
    lda #$01
    jsr w3e_state
    %anim(4)
.still:
    sec
    rts
p_korob:                        ; 1 changing 0.2 s, 3 jumping 0.8 s, 4 landed 0.2 s, 5 changing back 0.2 s
    %actor()
    lda.l !WSPD,x
    cmp #$03
    beq .air
    lda.l !ET,x
    cmp #12
    bcc .on
    lda.l !WSPD,x
    cmp #$04
    beq .again
    cmp #$05
    beq .walk
.jump:
    lda $1632,x                 ; (still free?)
    jsr w3e_two
    bcc .over
    lda #$03
    jsr w3e_state
    lda $15A2,x                 ; (no flame hurts it in the air, but who touches it is hit, as in Unity)
    ora #$04
    sta $15A2,x
    lda #$08
    jsr fx_new
    %anim(5)
.on:
    rts
.again:                         ; 65 %: another jump, across
    jsr w3e_rnd
    cmp #166
    bcs .over
    jsr w3e_rnd
    and #$02                    ; (1 or 3: across only, the owner's call; Unity draws from the 4)
    inc
    sta $1632,x
    jsr w3e_two
    bcs .jump
.over:
    lda #$05
    jsr w3e_state
    %anim(7)
    rts
.walk:
    jmp w3e_back
.air:
    lda.l !ET,x
    phx
    tax
    lda.l kor_high,x
    sta.l !EC+1
    lda.l kor_step,x
    sta.l !EC
    plx
    jsr w3e_leap
    lda.l !ET,x
    cmp.b #!KORN
    bcc .on
    jsr w3e_land
    lda $15A2,x
    and #$F3
    sta $15A2,x
    lda #$04
    jsr w3e_state
    %anim(6)
    rts

c_pygmin:
    %actor()
    lda.l !WSEEN,x
    bne .none
    jsr w3e_toward
    bcc .none
    sta $1632,x
    lda #$01
    jsr w3e_state
    %ways(4)
    sec
    rts
.none:
    clc
    rts
p_pygmin:                       ; 0.5 s, its ball out to 3 cells and back (0.2 s a cell: !EA steps), then it walks
    %actor()
    lda.l !WSPD,x
    cmp #$03
    beq .wait
    lda.l !ET,x
    cmp #30
    bcc .on
    jsr .reach
    sta.l !EA,x
    cmp #$00
    beq .over
    lda #$06
    jsr fx_new
    bcc .over
    phx
    tax
    lda.l !EC+1
    sta.l !FN,x
    plx
    lda #$03
    jmp w3e_state
.wait:                          ; (2n - 1) x 12 frames and a few
    lda.l !EA,x
    asl a
    dec
    sta.l !EC
    asl a
    clc
    adc.l !EC
    asl a
    asl a
    cmp.l !ET,x
    bcs .on
.over:
    jsr w3e_rest
    lda #$3F
    jmp w3e_more
.on:
    rts
.reach:                         ; A = !EC+1 = open cells ahead, 3 at most
    lda #$00
    sta.l !EC+1
    ldy $1632,x
    phx
    lda $16AA,x
    tax
-   txa
    clc
    adc $8CCC,y
    tax
    lda $1052,x
    and #$F0
    bne +
    lda.l !EC+1
    inc
    sta.l !EC+1
    cmp #$03
    bcc -
+   plx
    lda.l !EC+1
    rts

c_mecha:
    %actor()
    lda.l !WSEEN,x
    bne .none
    lda #$01
    jsr w3e_state
    lda $15A2,x
    ora #$04
    sta $15A2,x
    %anim(4)
    sec
    rts
.none:
    clc
    rts
p_mecha:                        ; still 2 s, no flame hurts it; at 1.5 s it explodes: fire 5 in the 4 ways (as 2-4's RedMech, $C5:197A)
    %actor()
    lda.l !ET,x
    cmp #90
    bne +
    lda $16AA,x
    sta $8A
    stx $8D
    stz $AE
    lda #$05
    jsl $C5197A
    sep #$30
    rts
+   cmp #120
    bcc .on
    phx
    lda $16AA,x
    tax
    lda $1052,x
    plx
    and #$07
    bne .on
    jsr w3e_rest
    lda #$1F
    jmp w3e_more
.on:
    rts

c_gurun:
    %actor()
    lda.l !EV,x
    bne +
    lda #$01                    ; 6 s on the ground: it takes off
    jsr w3e_state
    jsr w3e_safe
    %anim(4)
    sec
    rts
+   lda.l !WSEEN,x
    bne .chase
    lda #$0C
    jsr w3e_sight
    bcc .chase
    lda $1FEC
    sta.l !EA,x
    lda #$04
    jsr w3e_state
    %anim(6)
    sec
    rts
.chase:
    lda.l w3e_walk+14
    jmp w3e_chase
p_gurun:                        ; 1 taking off, 2 flying 5 s over the soft blocks, 3 landing, 4 getting its rocket out, 5 shooting, 6 its rocket back in
    %actor()
    lda.l !WSPD,x
    cmp #$02
    bne +
    jmp .fly
+
    phx
    tax
    lda.l gur_len-1,x
    plx
    cmp.l !ET,x
    bcs .on
    lda.l !WSPD,x
    dec
    beq .up
    dec
    dec
    beq .down
    dec
    beq .shoot
    dec
    beq .rocket
    lda #90
    sta.l !EV,x
    jmp w3e_rest
.up:
    lda #$02
    jsr w3e_state
    lda #75
    sta.l !EV,x
    lda #$88                    ; (what shuts its way: walls only)
    sta $167A,x
    %ways(9)
.on:
    rts
.down:
    lda $15A2,x
    and #$F3
    sta $15A2,x
    jsr w3e_toward
    bcs +
    lda $1632,x
+   sta.l !EA,x
    lda #$04
    jsr w3e_state
    %anim(6)
    rts
.shoot:
    lda #$05
    jsr w3e_state
    %anim(7)
    rts
.rocket:
    lda.l !EA,x
    sta $1632,x
    lda #$04
    jsr fx_new
    lda #$06
    jsr w3e_state
    %anim(8)
    rts
.fly:
    lda.l w3e_walk+14
    clc
    adc #$09
    jsr w24_step
    bcs +
.on2:
    rts
+
    lda.l !EV,x
    bne .go
    phx
    lda $16AA,x
    tax
    lda $1052,x
    plx
    and #$F0
    bne .go
    lda #$E8
    sta $167A,x
    lda #$03
    jsr w3e_state
    %anim(5)
    rts
.go:
    lda.l w3e_walk+14
    clc
    adc #$09
    jsr w3e_chase
    bcs .on2
    lda.l w3e_walk+14
    clc
    adc #$09
    jmp w24_ways
gur_len:                        ; (frames of its parts 1, 3-6)
    db 65,0,65,64,36,64

c_machinda:                     ; after the nearest seat, twice as fast in line with it or next to it
    %actor()
    jsr w3e_near
    bcc .none
    lda #$00
    sta.l !ESP,x
    lda.l !EW
    cmp #$04
    bcc .fast
    lda.l !EW+1
    cmp #$04
    bcc .fast
    clc
    adc.l !EW
    bcs .go
    cmp #20
    bcs .go
.fast:
    lda #137
    sta.l !ESP,x
.go:
    lda.l w3e_walk+15
    sta.l !EAN
    jmp w3e_chase2
.none:
    clc
    rts

c_dash:                         ; after the nearest seat; one in line: full speed for 5 s
    %actor()
    lda #$0D
    jsr w3e_sight
    bcc +
    lda #75
    sta.l !EV,x
    lda #$01
    sta.l !EA,x
+   lda.l !EV,x
    bne +
    lda #$00
    sta.l !EA,x
+   lda.l !EA,x
    beq +
    lda #$FF
    sta.l !ESP,x
    lda #$04
    bra ++
+   sta.l !ESP,x
++  clc
    adc.l w3e_walk+16
    pha
    jsr w3e_chase
    bcs .took
    pla
    jsr w24_ways
    sec
    rts
.took:
    pla
    sec
    rts

; ---------------------------------------------------------------------------
; Streamed kinds (LOCAL_KINDS `stream`): SB5's animation names a pose ($049F,obj) as soon as it is its turn; here it stays the last
; one until the new one's tiles are in the half of its place not shown (2 columns x 2 rows a frame through SB5's VRAM queue,
; $7E:8000), then both change at once: the pieces' address ($7E:2EEA / $2F4A,obj) and the first tile ($073F,obj). Keeps X
st_tick:
    %ek(w3e_half)
    cmp #$00                    ; (the flags are X's)
    bne +
.rts:
    rts
+   sta.l !SS+6                 ; columns of a half
    %ek(w3e_tile)
    sta.l !SS+7                 ; its place's first tile in the sheet
    ldy $17FA,x
    bmi .rts
    lda.l !SCOL,x
    cmp #$FF
    bne +
    jmp .idle
+
    cmp #$FE
    beq .wait
    jsr st_send
    jmp .old
.wait:
    lda.l !SQH,x
    xba
    lda.l !SQL,x
    rep #$20
    sta.l !SS
    lda $0355
    cmp $0357
    beq +
    sec
    sbc.l !SS
    and.w #$3FFF
    cmp.w #$2000
    bcc +
    sep #$20
    jmp .old
+   sep #$20
    lda #$FF
    sta.l !SCOL,x
    lda.l !SHLF,x
    eor #$01
    sta.l !SHLF,x
    lsr a
    lda #$00
    bcc +
    lda.l !SS+6
+   clc
    adc.l !SS+7
    clc
    adc.l !SBL,x
    sta $073F,y
    lda.l !SBH,x
    adc #$00
    sta $0740,y
    jsr st_entry
    lda.l $7F0003,x
    pha
    lda.l $7F0004,x
    pha
    lda.l $7F0005,x
    sep #$10
    xba
    lda.l !EX
    tax
    xba
    sta.l !SPH,x
    pla
    sta.l !SPL,x
    pla
    sta.l !SPB,x
    jmp .old
.out:
    rts
.idle:
    lda $049F,y
    beq .out                    ; (not drawn)
    sec
    phx
    pha
    lda.l !EK
    tax
    pla
    sbc.l w3e_map,x
    plx
    inc
    cmp.l !SPIC,x
    beq .out
    sta.l !SPIC,x
    lda #$00
    sta.l !SCOL,x
    jsr st_send
.old:                           ; the pose shown, whatever SB5 wrote
    phx
    lda.l !SPB,x
    pha
    lda.l !SPL,x
    pha
    lda.l !SPH,x
    tyx
    sta.l $7E2EEB,x
    pla
    sta.l $7E2EEA,x
    pla
    sta.l $7E2F4A,x
    lda #$FF
    sta.l $7E2F4B,x
    plx
    rts

; (JSL from asm/oam.asm oam_loop, every stage, M/X 8-bit, DB any) SB5's animations step while it draws and write the next pose's own
; pieces; on a pass whose st_tick does not run they met the old pose's tiles for a frame: the shown ones again before the drawing
st_fix:
    lda.l $7E1031
    sec
    sbc #$2D
    cmp #$04
    bcs .rts
    lda.l $7E198C               ; (the last actor + 1)
    cmp #$18
    bcc +
    lda #$18
+   tax
.actor:
    dex
    cpx #$05
    bcc .rts
    lda.l !SPIC,x
    beq .actor
    lda.l !EON,x
    beq .actor
    lda.l $7E15A2,x             ; (dying: the puff's pieces)
    bmi .actor
    lda.l $7E16C2,x
    sec
    sbc #!TW3
    cmp #!KMINI
    bcs .actor
    lda.l !EM,x
    bne .actor
    lda.l $7E17FA,x
    bmi .actor
    phx
    phy
    tay
    lda.l !SPB,x
    pha
    lda.l !SPH,x
    pha
    lda.l !SPL,x
    tyx
    cmp.l $7E2EEA,x
    bne .put
    lda $01,s
    cmp.l $7E2EEB,x
    beq .same
    lda.l $7E2EEA,x
.put:
    sta.l $7E2EEA,x
    pla
    sta.l $7E2EEB,x
    pla
    sta.l $7E2F4A,x
    ply
    plx
    bra .actor
.same:
    pla
    pla
    ply
    plx
    bra .actor
.rts:
    rtl

st_entry:                       ; X 16-bit = its pose's entry in $7F (w3_blocks: tiles, columns, pieces' bank, pieces)
    lda.l !SPIC,x
    dec
    rep #$30
    and.w #$00FF
    asl a
    asl a
    asl a
    pha
    lda.l !EK
    and.w #$00FF
    asl a
    tax
    pla
    clc
    adc.l w3e_stab,x
    tax
    sep #$20
    rts

st_send:                        ; the next 2 columns; one enemy a pass
    lda $0069
    cmp.l !SPASS
    bne +
    rts
+   sta.l !SPASS
    phy
    lda.l !SHLF,x               ; the other half's column -> the tile -> the VRAM word
    lsr a
    lda #$00
    bcs +
    lda.l !SS+6
+   clc
    adc.l !SS+7
    clc
    adc.l !SCOL,x
    clc
    adc.l !SBL,x
    sta.l !SS
    lda.l !SBH,x
    adc #$00
    sta.l !SS+1
    lda.l !SCOL,x
    sta.l !SS+4
    lda #$00
    sta.l !SS+5
    jsr st_entry
    lda.l $7F0002,x
    pha
    rep #$20
    lda.l !SS
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #$6000
    sta.l !SS
    lda.l !SS+4                 ; (a column: 64 bytes)
    xba
    lsr a
    lsr a
    clc
    adc.l $7F0000,x
    tax
    jsr .row
    lda.l !SS
    clc
    adc.w #$0100
    sta.l !SS
    jsr .row
    lda $0357
    sta.l !SS+2
    sep #$30
    lda.l !EX
    tax
    lda.l !SS+2
    sta.l !SQL,x
    lda.l !SS+3
    sta.l !SQH,x
    lda.l !SCOL,x
    inc
    inc
    sta.l !SCOL,x
    pla
    cmp.l !SCOL,x
    beq +
    bcs ++
+   lda #$FE
    sta.l !SCOL,x
++  ply
    rts
.row:                           ; 2 tiles from $7F:X (M, X 16-bit) to the VRAM word !SS
    phb
    ldy $0357
    lda.l !SS
    pea $7E7E
    plb
    plb
    sta.w $8004,y
    lda.w #$0084
    sta.w $8000,y
    lda.w #$0040
    sta.w $8002,y
    tya
    clc
    adc.w #$8006
    tay
    lda.w #$003F
    db $54,$7E,$7F              ; (mvn $7F -> $7E)
    lda.w $0357
    clc
    adc.w #6+$40
    and.w #$3FFF
    sta.w $0357
    plb
    rts

w3e_cell:
    dw c_goga, c_biiron, c_isogin, c_fish, c_jelly, c_sandi, c_spider, c_faroh, c_crawler, c_ice, c_pengo, c_korob, c_pygmin
    dw c_mecha, c_gurun, c_machinda, c_dash, c_mini
w3e_part:
    dw p_dive, p_biiron, p_isogin, p_fish, p_jelly, p_dive, p_spider, p_faroh, p_crawler, p_ice, p_pengo, p_korob, p_pygmin
    dw p_mecha, p_gurun, p_none, p_none, p_none
w3e_p0:   db !W3EP0
w3e_p:    db !W3EP
w3e_l1:   db !W3EL1
w3e_speed: db !W3ESP
w3e_walk: db !W3EWALK
w3e_half: db !W3EHALF
w3e_map:  db !W3EMAP
w3e_tile: db !W3ETILE
w3e_stab: dw !W3ESTAB
hop_step: db !HOPT
hop_high: db !HOPH
kor_step: db !KORT
kor_high: db !KORH
