; Difficulties of the Normal Game (EASY / NORMAL / HARD / HARDCORE) and the Boss Rush, as SB6 Unity's
; (GameManager, BossRushSession, StageUnlockProgress). tools/sb6/features/modes.py builds the menu's pictures and
; holds the entry table's addresses (ENTRY): the other modules call us through it.
;
; Rules: EASY    lives do not run out, a dead seat comes back at once (never a defeat)
;        NORMAL  lives do not run out; a dead seat is back at the next stage / when everybody died
;        HARD    3 lives for the party (one per defeat, or for a dead seat's Start), then GAME OVER with continue;
;                enemies 1.5 times as fast with one hit more, bosses with more hits
;        HARDCORE the same enemies; a dead seat is out for good, a defeat ends the game and erases its file
; Boss Rush: 1-6, 1-7, 2-6, 2-7, 3-7, 3-8 in a row, loadout by difficulty, the time counted; a dead seat is out of the run
; (all of them dead: the stage again); best 3 times per difficulty in battery RAM.
; Endless (EndlessRun, EndlessRooms): one stage after the other until everybody falls; the second half of this file.
;
; WRAM !W ($7F:FCA0-$7F:FCFF), battery RAM !S ($30:7F10-$30:7F5E), !X ($30:7F60-$30:7F94): docs/FREE_SPACE.md

asar 1.90
hirom

!W      = $7FFCA0
!sig    = !W+$00        ; word: $5AA5 = valid
!DIFF   = !W+$02        ; 0 EASY, 1 NORMAL, 2 HARD, 3 HARDCORE
!BR     = !W+$03        ; Boss Rush: 0 off, 1 chosen on the title / its menu, 2 running, 3 its end (the menu shows the result)
!BRD    = !W+$04        ; its difficulty (EASY, NORMAL, HARD, NIGHTMARE)
!HBOSS  = !W+$05        ; 1 = hard bosses
!FILE   = !W+$06        ; New Game's file
!JOINED = !W+$07        ; seats that take part (bits), dead or not
!DEADM  = !W+$08        ; seats that died in this stage
!TIME   = !W+$09        ; 3 bytes: the run's frames
!LAST   = !W+$0C        ; $68 at the last count
!RANK   = !W+$0D        ; the last run's place (1-3, 0 none)
!TOG    = !W+$0E        ; toggles every stage frame
!SCR    = !W+$0F        ; menu: 0 difficulties, 1 Boss Rush
!OFF    = !W+$10        ; word: bytes of its tiles sent
!STEP   = !W+$12        ; menu: 0 tiles, 1 map, 2 done
!P      = !W+$13        ; 3 bytes scratch pointer
!Q      = !W+$16        ; word scratch
!R      = !W+$18        ; word scratch
!T      = !W+$1A        ; word scratch
!V      = !W+$1C        ; word scratch
!DIG    = !W+$1E        ; 6 digits
!MARK   = !W+$24        ; 24 bytes: per actor, the bank of an enemy's own routine (run twice every other frame), 0 none
!SEATS  = !W+$3C        ; a Boss Rush's seats at its start
!RUNL   = !W+$3D        ; the last run's list (2 * difficulty + hard bosses)

; Endless
!EN     = !W+$40        ; 1 = the run / menu of !BR is the Endless mode's
!ROUND  = !W+$41        ; word: rounds cleared (the round being played - 1)
!SEED   = !W+$43        ; word: the run's shuffles
!EASY   = !W+$45        ; 1 = a dead seat comes back in the next round, 0 = only after a boss
!FRAC   = !W+$46        ; the enemies' pace over 1 (/ 256)
!XLIFE  = !W+$47        ; their extra hits
!ACC    = !W+$48        ; + !FRAC every stage frame: which actors step twice in it
!NEWREC = !W+$49        ; 1 = this run passed its record
!RD     = !W+$4A        ; 3 bytes: the round's number, digits (13 = none)
!EHB    = !W+$4D        ; 1 = hard bosses
!NEXT   = !W+$4E        ; the first round's stage
!VAR    = !W+$4F        ; the page: bit 0 no run kept, bit 1 one player
!LN     = !W+$50        ; word scratch
!DN     = !W+$52        ; word scratch
!COOL   = !W+$54        ; stage frames without second steps left (a frame was late: the screen is busy)
!ROOM   = !W+$55        ; word: the round's room (its record in !ROOMS' bank), 0 = the stage as it is
!RMOVED = !W+$57        ; bit n = its enemy n is at its new place already
!DK     = !MARK         ; 16 bytes: the shuffled stages (between two stages: no actor runs)

!S      = $307F10
!SDIFF  = !S+$02        ; 3 bytes: each file's difficulty
!STIMES = !S+$05        ; [difficulty][hard bosses][place]: 3 bytes (frames, 0 = none)
!SCHK   = !S+$4D        ; sum of +$00-$4C, its complement

!X      = $307F60       ; Endless: "EN"
!XREC   = !X+$02        ; alone: rounds (word), frames (3 bytes); with friends: the same
!XKEPT  = !X+$0C        ; 1 = a run is kept: the start of the round it had reached
!XROUND = !X+$0D        ; word
!XSEED  = !X+$0F        ; word
!XEASY  = !X+$11
!XSEATS = !X+$12
!XALIVE = !X+$13
!XTIME  = !X+$14        ; 3 bytes
!XINV   = !X+$17        ; 28 bytes: fire, bombs, speed (2), abilities (2), hearts of the 4 seats
!XCHK   = !X+$33        ; sum of +$00-$32, its complement

!COOLN  = 30            ; stage frames without second steps after a late one
!HLINE  = 40            ; scanline (0-223) after which HARD's enemies take no second step in a pass
!pmask  = $7E012C
!coopst = $7E012E
!roster = $7E012A
!count  = $7E0129

org !CODE
table:
    jml init                    ; 00
    jml op                      ; 04
    jml slot_load               ; 08
    jml lives                   ; 0C
    jml defeat                  ; 10
    jml alive                   ; 14
    jml seat                    ; 18
    jml revived                 ; 1C
    jml died                    ; 20
    jml frame                   ; 24
    jml enemy                   ; 28
    jml actor                   ; 2C
    jml rival_hits              ; 30
    jml mask_hits               ; 34
    jml venus_hits              ; 38
    jml hard                    ; 3C
    jml clear                   ; 40
    jml save                    ; 44
    jml hud_lives               ; 48
    jml hud_out                 ; 4C
    jml erase                   ; 50
    jml pause_exit              ; 54
    jml br_test                 ; 58
    jml stage                   ; 5C
    jml gameover                ; 60
    jml clown_cap               ; 64
    jml no_save                 ; 68
    jml round                   ; 6C
    jml room                    ; 70
    jml roomsoft                ; 74

; M/X 8-bit, X / Y kept: the variables and the battery RAM valid
init:
    php
    rep #$20
    lda.l !sig
    cmp #$5AA5
    beq .ok
    sep #$30
    phx
    ldx #$5F
    lda #$00
-   sta.l !W,x
    dex
    bpl -
    inc a
    sta.l !DIFF                 ; NORMAL
    sta.l !BRD
    jsr check
    beq +
    jsr format
+   jsr echeck
    beq +
    jsr eformat
+   plx
    rep #$20
    lda #$5AA5
    sta.l !sig
.ok:
    plp
    rtl

; Z set: the battery RAM block is good
check:
    lda.l !S
    cmp #$4D
    bne +
    lda.l !S+1
    cmp #$44
    bne +
    jsr sum
    cmp.l !SCHK
    bne +
    eor #$FF
    cmp.l !SCHK+1
+   rts

sum:
    ldx #$4C
    lda #$5A
-   clc
    adc.l !S,x
    dex
    bpl -
    rts

seal:
    jsr sum
    sta.l !SCHK
    eor #$FF
    sta.l !SCHK+1
    rts

format:
    ldx #$4C
    lda #$00
-   sta.l !S,x
    dex
    bpl -
    lda #$4D
    sta.l !S
    lda #$44
    sta.l !S+1
    lda #$01
    sta.l !SDIFF
    sta.l !SDIFF+1
    sta.l !SDIFF+2
    jmp seal

; RESET SAVE
erase:
    phx
    jsr format
    jsr eformat
    lda #$01
    sta.l !DIFF
    plx
    rtl

; $C0:49AA (a file loaded: LDA [$0D] / ASL / TAY): its difficulty
slot_load:
    jsl init
    lda [$0D]
    pha
    phx
    and #$03
    tax
    cpx #$03
    bcs +
    lda.l !SDIFF,x
    cmp #$04
    bcc ++
+   lda #$01
++  sta.l !DIFF
    lda #$00
    sta.l !BR
    jsr stock_lives
    sta.l $7E1D23
    plx
    pla
    asl a
    tay
    rtl

; the player reset ($C4:28B4 c4_tail): A = the chosen seats' bits -> A = those that take part; the lives
lives:
    php
    sep #$30
    phx
    sta.l !JOINED
    jsl init
    lda.l $7E631A               ; back from a stage to the map: HARDCORE's dead stay out
    beq .new
    lda.l !BR
    bne .new
    lda.l !DIFF
    cmp #$03
    bne .new
    lda.l !pmask
    beq .new
    and.l !JOINED
    beq .new
    sta.l !JOINED
.new:
    lda #$00
    sta.l !DEADM
    jsr stock_lives
    sta.l $7E1D23
    plx
    lda.l !JOINED
    plp
    rtl

stock_lives0:
    lda #$00                    ; (New Game: no Boss Rush)
    sta.l !BR
stock_lives:
    lda.l !BR
    bne .none
    lda.l !DIFF
    tax
    lda.l .n,x
    rts
.none:
    lda #$00
    rts
.n: db 9, 9, 3, 0

; $C5:3B1C (everybody died, the file saved): N set = GAME OVER. M/X 8-bit.
defeat:
    lda #$00
    sta.l !DEADM
    lda.l !BR
    beq .normal
    lda.l !EN
    beq +
    jmp edefeat
+   lda.l !JOINED
    pha
    jsl $C4286F                 ; (SB5's player reset, then the loadout again)
    pla
    sta.l !JOINED
    sta.l !pmask
    jsr loadout
    lda #$00
    rtl
.normal:
    lda.l !DIFF
    cmp #$03
    beq .hardcore
    cmp #$02
    beq .hard
    lda #$09
    bra .again
.hard:
    lda.l $7E1D23
    beq .over
    bmi .over
    dec a
.again:
    sta.l $7E1D23
    lda.l !JOINED
    sta.l !pmask
    lda #$00
    rtl
.hardcore:
    lda.l $7E6257
    phb
    phx
    phy
    jsl $C049EB                 ; SB5's own file erase
    ply
    plx
    plb
.over:
    lda #$FF
    rtl

; $C5:027B: A = seats left (0 = defeat); never on EASY
alive:
    jsl $C502F2
    cmp #$00
    bne +
    lda.l !coopst
    beq ++
    lda.l !BR
    bne ++
    lda.l !DIFF
    bne ++
    lda #$01
+   rtl
++  lda #$00
    rtl

; e4_frame, X = a seat out of the stage (M/X 8-bit): C set = it comes in now
seat:
    lda.l !BR
    bne .no
    lda.l !DIFF
    cmp #$03
    beq .no
    cmp #$02
    beq .start
    lda.l !JOINED
    and.l bits,x
    beq .start                  ; never played: with Start
    lda.l !DIFF
    bne .no
    lda.l !DEADM
    and.l bits,x
    beq .no
    sec
    rtl
.start:
    lda.l $7E1D23
    beq .no
    bmi .no
    lda.l $7E002C,x
    lsr a
    rtl
.no:
    clc
    rtl

; A = the seat e4_frame just brought in
revived:
    phx
    tax
    lda.l !JOINED
    ora.l bits,x
    sta.l !JOINED
    lda.l bits,x
    eor #$FF
    and.l !DEADM
    sta.l !DEADM
    lda.l !DIFF
    cmp #$02
    bcs +
    lda #$09
    sta.l $7E1D23
+   plx
    rtl

; c4_death, X = the seat
died:
    lda.l !DEADM
    ora.l bits,x
    sta.l !DEADM
    rtl

bits: db 1, 2, 4, 8

; e4_frame, once a stage frame before its end: the run's time. A = 1: EASY (goes on with nobody alive)
frame:
    lda.l !BR
    bne .on
    lda.l !DIFF                 ; EASY / NORMAL: nothing to count
    bne +
    inc a
    rtl
+   cmp #$02
    bcs .on
    lda #$00
    rtl
.on:
    lda.l !TOG
    eor #$01
    sta.l !TOG
    lda.l $7E0068
    pha
    sec
    sbc.l !LAST
    sta.l !Q
    pla
    sta.l !LAST
    lda.l !Q                    ; a late frame: no second steps for a while
    cmp #$02
    bcc +
    lda #!COOLN+1
    bra ++
+   lda.l !COOL
    beq +++
++  dec a
    sta.l !COOL
+++
    lda.l !ACC
    clc
    adc.l !FRAC
    sta.l !ACC
    lda.l !BR
    cmp #$02
    bne .out
    lda.l !TIME+2               ; (99:59 at most: 359936 frames = $57E00)
    cmp #$05
    bcc +
    lda.l !TIME+1
    cmp #$7E
    bcs .out
+   lda.l !Q
    cmp #$14
    bcs .out                    ; (a load, a pause)
    clc
    adc.l !TIME
    sta.l !TIME
    lda.l !TIME+1
    adc #$00
    sta.l !TIME+1
    lda.l !TIME+2
    adc #$00
    sta.l !TIME+2
.out:
    lda #$00
    rtl

; C set = HARD / HARDCORE enemies. A lost
hard:
    lda.l !BR
    bne +
    lda.l !DIFF
    cmp #$02
    rtl
+   clc
    rtl

; C set = hard bosses
hard_boss:
    lda.l !BR
    bne +
    lda.l !DIFF
    cmp #$02
    rts
+   lda.l !EN
    bne +
    lda.l !HBOSS
    lsr a
    rts
+   lda.l !EHB                  ; (Endless: from round 30 on)
    lsr a
    rts

; a stage starts ($C4:29CE): no enemy marked yet. A, X, Y, P kept
stage:
    jsl !UNPACKS                ; the stage's packed data into $7F (features/unpack.py)
    php
    sep #$30
    pha
    phx
    ldx #$17
    lda #$00
-   sta.l !MARK,x
    dex
    bpl -
    plx
    pla
    plp
    rtl

; $C3:04F3 (an enemy made, X = its actor, DB $7E, M/X 8-bit: LDA $1D4F / STA $1662,X)
enemy:
    lda.l !BR
    beq +
    lda.l !EN
    beq +
    jmp eenemy
+   jsl hard
    bcs .hard
    lda #$00
    sta.l !MARK,x
    lda $1D4F
    sta $1662,x
    rtl
.hard:
    lda $1D4F
    inc a
    sta $1662,x
    lda $1D4C
    cmp #$C3
    beq .stock
    sta.l !MARK,x
    rtl
.stock:
    lda #$00
    sta.l !MARK,x
    lda $15EA,x                 ; speed x 1.5
    lsr a
    pha
    lda $15D2,x
    ror a
    clc
    adc $15D2,x
    sta $15D2,x
    pla
    adc $15EA,x
    sta $15EA,x
    rtl

; $C4:223F (JSL $C4224F: the routine [$A5] of actor X, Y = its object; DB $80)
actor:
    jsl $C4224F
    ldx $8D
    lda.l !MARK,x
    beq .out
    cmp $158A,x
    bne .out
    lda.l !COOL
    bne .out
    lda.l !BR
    beq +
    txa                         ; Endless: !FRAC / 256 of the frames, the actors in 4 groups
    lsr a
    ror a
    ror a
    and #$C0
    clc
    adc.l !ACC
    cmp.l !FRAC
    bcs .out
    bra .step
+   txa                         ; (every other frame, the odd actors on one, the even ones on the other: all at once
    eor.l !TOG                  ; took 1-2 to 39 fps with 4 players)
    lsr a
    bcc .out
.step:
    lda.l $7E0068               ; ... and only while the pass is on time (4 players bombing: the actors' work alone may
    cmp.l $7E006A               ; pass the frame's end): in its first frame, before line !HLINE
    bne .out
    lda.l $00213F
    lda.l $002137
    lda.l $00213D
    cmp #!HLINE
    bcc .on
    cmp #225                    ; (lines 225-261: the pass has just begun)
    bcs .on
    lda.l $00213D
    lsr a
    bcc .out
.on:
    lda $15A2,x
    bmi .out
    ldy $17FA,x
    bmi .out
    sty $52
    lda $155A,x
    sta $A5
    lda $1572,x
    sta $A6
    lda $158A,x
    sta $A7
    jsl $C4224F
.out:
    rtl

; A = a boss bomber's hearts
rival_hits:
    pha
    jsr hard_boss
    pla
    adc #$00
    rtl

; A = the clown's / the Sun Mask's hits
mask_hits:
    pha
    jsr hard_boss
    pla
    bcc +
    inc a
    inc a
+   rtl

; A = Freezer Venus' hits: HARD + 3, HARDCORE + 1 (over NORMAL's own + 1)
venus_hits:
    pha
    jsr hard_boss
    pla
    bcc +
    inc a
    pha
    lda.l !BR
    bne ++
    lda.l !DIFF
    cmp #$03
    beq +++
++  pla
    inc a
    inc a
+   rtl
+++ pla
    rtl

; the clown's top speed, A = + / - $40 (16-bit, X kept): hard bosses 1.5 times
clown_cap:
    php
    rep #$20
    pha
    sep #$20
    jsr hard_boss
    rep #$20
    pla
    bcc +
    pha
    asl a                       ; sign -> C
    lda $01,s
    ror a
    clc
    adc $01,s
    sta $01,s
    pla
+   plp
    rtl

; HUD: A = the lives' picture (10 = without end)
hud_lives:
    lda.l !BR
    beq +
    lda.l !EN                   ; (Endless: a fallen seat has no life to come back with)
    beq .inf
    lda #$00
    rtl
+
    lda.l !DIFF
    cmp #$02
    bcc .inf
    lda.l $7E1D23
    bpl +
    lda #$00
+   cmp #10
    bcc +
    lda #9
+   rtl
.inf:
    lda #10
    rtl

; HUD, X = a seat out of the stage, on its blink: A = 0 nothing, 1 PUSH START, 2 GAME OVER
hud_out:
    lda.l !BR
    beq +
    lda.l !EN                   ; Endless: it comes back in a later round
    bne .none
    lda.l !SEATS                ; a Boss Rush: GAME OVER for the seats it lost
    and.l bits,x
    beq .none
    bra .over
+
    lda.l !DIFF
    cmp #$02
    bcs .lives
    lda.l !JOINED
    and.l bits,x
    bne .none
    lda #$01
    rtl
.none:
    lda #$00
    rtl
.lives:
    lda.l $7E1D23
    beq .over
    lda #$01
    rtl
.over:
    lda #$02
    rtl

; the pause's way to the world map: A = $7E:631A's value (a Boss Rush goes back to its menu)
pause_exit:
    lda.l !BR
    beq +
    lda #$01
    sta.l !BR
    sta.l $7E0198               ; (the characters stay chosen: its menu opens, B there goes to them)
    lda #$00
    sta.l $7E0197
    rtl
+   lda #$01
    rtl

; $C5:3AE6 / $C5:3B18 (JSL $C048CC, A = the file)
save:
    pha
    lda.l !BR
    bne +
    pla
    jml $C048CC
+   pla
    rtl

; $C0:48D6, in SB5's save itself: Z clear = nothing is saved. After HARDCORE's GAME OVER (mode 8, then 9) its script
; saves once more: the file stays erased. M 8-bit, X / Y kept
no_save:
    lda.l $7E6274
    and #$80
    bne .end
    lda.l $7E1031
    cmp #$08
    beq +
    cmp #$09
    bne .yes
+   lda.l !DIFF
    cmp #$03
    bne .yes
    lda #$01
.end:
    rtl
.yes:
    lda #$00
    rtl

; $C5:3ADC, first thing (asm/world1.asm stage_last): a stage left through its exit. DB $7E, M/X 8-bit
clear:
    lda.l $7E1D1A               ; not cleared (the pause's ways out)
    and #$40
    beq .out
    lda.l $7E1031
    cmp #$69                    ; 1-6's next duel
    beq .out
    cmp #$6B
    bne .end
.out:
    rtl
.end:
    phx
    phy
    lda #$00
    sta.l !DEADM
    lda.l !BR
    beq .normal
    jmp .rush
.normal:
    lda.l !DIFF
    cmp #$03
    beq +
    lda.l !JOINED
    sta.l !pmask
+   lda.l $7E102F
    cmp #!CLEAR16
    beq .s16
    cmp #!STAGE38
    bne .ret
    lda #!A_MINER               ; the campaign's end: Miner Bomber and the Boss Rush
    jsl !UNLOCK
    lda #!A_BOSSRUSH
    jsl !UNLOCK
    lda.l !DIFF
    cmp #$02
    bcc .ret
    lda #!A_KAMIKAZE            ; on HARD or HARDCORE: Kamikaze Bomber, HARDCORE and the hard bosses
    jsl !UNLOCK
    lda #!A_HARDCORE
    jsl !UNLOCK
    lda #!A_HARDBOSS
    jsl !UNLOCK
    lda.l !DIFF
    cmp #$03
    bcc .ret
    lda #!A_COSSACK
    bra .un
.s16:
    lda.l !DIFF
    cmp #$02
    bcc .ret
    lda #!A_MECHA
.un:
    jsl !UNLOCK
.ret:
    ply
    plx
    rtl
.rush:
    lda.l !pmask
    sta.l !JOINED
    lda #$00
    sta.l $7FFDB0               ; (2-7's end would open the World 3 Hall)
    sta.l $7E631A
    lda.l !EN
    beq +
    jmp eclear
+
    ldx #$00
-   lda.l rush,x
    beq .last
    inx
    cmp.l $7E102F
    beq +
    cmp #$67                    ; (1-6's last duel is stage $6B)
    bne -
    lda.l $7E102F
    cmp #$6B
    bne -
+   lda.l rush,x
    beq .last
    sta.l $7E1031
    bra .ret
.last:
    lda #$03
    sta.l $7E1031
    sta.l !BR
    lda #$01                    ; (PICKED: B in the menu goes to the character selection)
    sta.l $7E0198
    lda #$00
    sta.l $7E0197
    jsr record
    lda.l !BRD
    beq .easy
    cmp #$02
    bcc .toret
    lda #!A_NIGHTMARE           ; HARD (or NIGHTMARE): NIGHTMARE
    jsl !UNLOCK
    lda.l !BRD
    cmp #$02
    bne .night
    lda.l !TIME+2               ; HARD within 10 minutes: Bookworm Bomber (36000 frames = $8CA0)
    bne .toret
    lda.l !TIME+1
    cmp #$8C
    bcc .book
    bne .toret
    lda.l !TIME
    cmp #$A1
    bcc .book
.toret:
    jmp .ret
.book:
    lda #!A_BOOKWORM
    bra +
.night:
    lda #!A_BIGBOMBER
    bra +
.easy:
    lda #!A_GRAMPA
+   jmp .un

rush: db !RUSH, 0

; X = offset of [!BRD][!HBOSS] in !STIMES (18 bytes a difficulty, 9 a list)
times_at:
    lda.l !BRD
    asl a
    ora.l !HBOSS
    sta.l !Q
    asl a
    asl a
    asl a
    clc
    adc.l !Q
    tax
    rts

; the run's time into its list, !RANK
record:
    jsr times_at
    lda.l !Q
    sta.l !RUNL
    lda #$01
    sta.l !RANK
.look:
    lda.l !STIMES,x
    ora.l !STIMES+1,x
    ora.l !STIMES+2,x
    beq .here
    lda.l !TIME
    cmp.l !STIMES,x
    lda.l !TIME+1
    sbc.l !STIMES+1,x
    lda.l !TIME+2
    sbc.l !STIMES+2,x
    bcc .here
    inx
    inx
    inx
    lda.l !RANK
    inc a
    sta.l !RANK
    cmp #$04
    bcc .look
    lda #$00
    sta.l !RANK
    rts
.here:
    lda.l !TIME                 ; insert: the others move down
    sta.l !DIG
    lda.l !TIME+1
    sta.l !DIG+1
    lda.l !TIME+2
    sta.l !DIG+2
    lda.l !RANK
    sta.l !Q
-   ldy #$03
--  lda.l !STIMES,x
    pha
    phx
    tya
    eor #$FF
    clc
    adc #$04                    ; 3 - Y
    tax
    lda.l !DIG,x
    sta.l !T
    lda $02,s
    sta.l !DIG,x
    plx
    pla
    lda.l !T
    sta.l !STIMES,x
    inx
    dey
    bne --
    lda.l !Q
    inc a
    sta.l !Q
    cmp #$04
    bcc -
    jmp seal

; ---- menu -----------------------------------------------------------------------------
; op FF 1A F3 n (through pick_op; M/X 8-bit): $01 New Game's file kept, $10 / $20 the difficulty / Boss Rush page
; (sleeps until its pictures are sent; $1032 = the item), $11 its input ($1037 = 0 moved, 1 accepted, 2 back),
; $12 New Game with the difficulty, $22 the Boss Rush starts, $30 script flag = the Boss Rush was chosen,
; (or an Endless run: the same screens, !EN), $24 its first stage instead of the Boss Rush's,
; $31 the title starts (Boss Rush off, NORMAL), $33 flag = the Boss Rush is open, $34 b (a filler byte) flag = GAME MODES'
; item starts a Normal Game (0), the Endless mode (2) or a Boss Rush (3), $35 b GAME OVER's first item: END on HARDCORE
op:
    lda [$0A]
    pha
    rep #$20
    inc $0A
    sep #$20
    jsl init
    pla
    cmp #$01
    bne +
    jmp .file
+
    cmp #$10
    bne +
    jmp .open0
+
    cmp #$20
    bne +
    jmp .open1
+
    cmp #$11
    bne +
    jmp input
+   cmp #$12
    bne +
    jmp newgame
+   cmp #$22
    bne +
    jmp rush_start
+   cmp #$24
    bne +
    jmp first
+   cmp #$30
    beq .rushq
    cmp #$31
    beq .roff
    cmp #$34
    beq .item
    cmp #$35
    beq .over
    jsr rush_open               ; $33
    bra .flag
.item:
    jsr filler
    lda.l $7E1032
    cmp #$01
    beq .battle
    cmp #$02
    beq .endless
    lsr a                       ; 0 -> 0, 3 -> 1
    sta.l !BR
    lda #$00
    bra ++
.endless:
    lda #$01
    sta.l !BR
++  sta.l !EN
    lda #$01
    bra .flag
.battle:
    lda #$00
    sta.l !BR
    bra .flag
.over:
    jsr filler
    jsr only_end
    lda #$00
    rol a
    sta.l $7E1032
    rtl
.rushq:
    lda.l !BR
    beq .flag
    lda #$01
.flag:
    jsl $C174D1
    rtl
.roff:
    lda #$01
    sta.l !DIFF
    lda.l $7E0199               ; (back from the character selection: the players menu, the same mode)
    cmp #$01
    beq +
    lda #$00
    sta.l !BR
+   rtl
.file:
    lda.l $7E1032
    sta.l !FILE
    rtl
.open0:
    lda #$00
    bra open
.open1:
    lda.l !EN
    inc a
open:
    sta.l !SCR
    lda.l !STEP
    bne .sending
    lda #$01
    sta.l !STEP
    lda #$00
    sta.l !OFF
    sta.l !OFF+1
    phb
    rep #$30
    lda.w #!WIN_BANK            ; the windows' data into $7F (features/unpack.py)
    ldx.w #!WIN_SRC
    ldy.w #!WIN_DST
    jsl !UNPACK
    sep #$30
    plb
    lda.l !SCR
    beq +
    cmp #$02
    bne ++
    jsr eopen
    bra +++
++  lda.l !BRD                  ; the Boss Rush: the last difficulty (NORMAL first)
    bra +++
+   lda #$01
+++ sta.l $7E1032
.sending:
    jsr busy
    bcs .later
    lda.l !STEP
    cmp #$02
    beq .map
    jsr tiles
    bcc .later
    lda #$02
    sta.l !STEP
.later:
    jmp again
.map:
    jsr page
    jsr hint
    lda #$00
    sta.l !STEP
    rtl

; the filler byte after an op's operand
filler:
    rep #$20
    inc $0A
    sep #$20
    rts

; C set: GAME OVER of HARDCORE, only END is left
only_end:
    lda.l !BR
    bne +
    lda.l !DIFF
    cmp #$03
    rts
+   clc
    rts

; FF 1A F2: GAME OVER's up / down ($C6:E949, $C6:E95D `5D 32 10`): the accumulator = the item; on HARDCORE always the one
; that takes them to END
gameover:
    jsl init
    jsr only_end
    bcc +
    lda #$00
    sta.l $7E1032
+   lda.l $7E1032
    jsl $C174D1
    rtl

; A = 1: the Boss Rush is open (the campaign cleared once)
rush_open:
    lda.l !AFLAGS+!B_BOSSRUSH
    and #!M_BOSSRUSH
    beq +
    lda #$01
+   rts

; C set: item X of the page is locked
locked:
    lda.l !SCR
    cmp #$02
    bne +
    jmp elocked
+   cpx #$03
    bne .no
    lda.l !SCR
    bne .rush
    lda.l !AFLAGS+!B_HARDCORE
    and #!M_HARDCORE
    bra +
.rush:
    lda.l !AFLAGS+!B_NIGHTMARE
    and #!M_NIGHTMARE
+   beq .yes
.no:
    clc
    rts
.yes:
    sec
    rts

; C set = SB5's VRAM queue is not empty
busy:
    rep #$20
    lda.l $7E0355
    cmp.l $7E0357
    sep #$20
    clc
    beq +
    sec
+   rts

; one 1 KB part of the page's tiles; C set = all sent
tiles:
    php
    rep #$30
    phb
    pea $7E7E
    plb
    plb
    lda.l !SCR
    and #$00FF
    asl a
    asl a
    tax
    lda.l .src,x
    clc
    adc.l !OFF
    sta.l !P
    lda.l .n,x
    sec
    sbc.l !OFF
    cmp #$0400
    bcc +
    lda #$0400
+   sta.l !T                    ; bytes now
    lda.l !OFF
    lsr a
    clc
    adc #!TILEV
    sta.l !V
    lda.l !P
    jsr send
    lda.l !OFF
    clc
    adc.l !T
    sta.l !OFF
    cmp.l .n,x
    plb
    bcs .all
    plp
    clc
    rts
.all:
    plp
    sec
    rts
.src: dw !TILES0, 0, !TILES1, 0, !TILES2, 0
.n:   dw !NTILES0, 0, !NTILES1, 0, !NTILES2, 0

; A = source (offset in the data's bank), !T = bytes, !V = VRAM word. M/X 16, DB $7E, X kept
send:
    phx
    tax
    lda.l !T
    sta.l !R
.next:
    lda.l !R
    beq .done
    cmp #$0100
    bcc +
    lda #$0100
+   sta.l !Q
    ldy $0357
    lda #$0084
    sta $8000,y
    lda.l !Q
    sta $8002,y
    lda.l !V
    sta $8004,y
    lda.l !Q
    lsr a
-   pha
    lda.l !DATA,x
    sta $8006,y
    inx
    inx
    iny
    iny
    pla
    dec a
    bne -
    lda $0357
    clc
    adc #$0006
    adc.l !Q
    and #$3FFF
    sta $0357
    lda.l !Q
    lsr a
    clc
    adc.l !V
    sta.l !V
    lda.l !R
    sec
    sbc.l !Q
    sta.l !R
    bra .next
.done:
    plx
    rts

; the page's map (rows !ROW0 on), open or with its last item locked
page:
    lda.l !SCR
    cmp #$02
    bne +
    lda.l !VAR                  ; (Endless: 4 maps)
    clc
    adc #$04
    asl a
    bra ++
+   ldx #$03
    jsr locked
    lda #$00
    rol a
    asl a
    ora.l !SCR
    rol a                       ; (C = 0) word index: [SCR | locked << 1]
++  php
    rep #$30
    and #$00FF
    phb
    pea $7E7E
    plb
    plb
    tax
    lda #!MAPBYTES
    sta.l !T
    lda #!MAPV
    sta.l !V
    lda.l .maps,x
    jsr send
    plb
    plp
    rts
.maps: dw !MAP00, !MAP10, !MAP01, !MAP11, !MAP20, !MAP21, !MAP22, !MAP23

; the item's hint (4 rows), the Boss Rush's times and hard bosses
hint:
    lda.l !SCR
    cmp #$02
    bne +
    jmp ehint
+   lda.l $7E1032
    tax
    jsr locked
    bcc +
    ldx #$04
+   lda.l !SCR
    beq +
    txa
    clc
    adc #$05
    tax
+   txa
    asl a
    php
    rep #$30
    and #$00FF
    phb
    pea $7E7E
    plb
    plb
    tax
    lda.l !SCR
    lsr a
    lda #!HINTBYTES0
    bcc +
    lda #!HINTBYTES1
+   sta.l !T
    lda #!HINTV
    sta.l !V
    lda.l .hints,x
    jsr send
    plb
    plp
    lda.l !SCR
    bne times
    rts
.hints: dw !HINTS

; the best times of the item (mm:ss.cc), rows !TIMEV + 64 a line; HARD BOSSES yes / no
times:
    lda.l $7E1032
    sta.l !BRD
    jsr times_at
    lda #$00
    sta.l !Q+1                  ; line
.line:
    phx
    lda.l !STIMES,x
    sta.l !DIG
    lda.l !STIMES+1,x
    sta.l !DIG+1
    lda.l !STIMES+2,x
    sta.l !DIG+2
    jsr digits                  ; -> 8 characters in !W+$24.. ($7F:FCC4: !MARK, no stage runs)
    lda.l !Q+1
    jsr put_time
    plx
    inx
    inx
    inx
    lda.l !Q+1
    inc a
    sta.l !Q+1
    cmp #$03
    bcc .line
    lda.l !AFLAGS+!B_HARDBOSS
    and #!M_HARDBOSS
    bne +
    lda #$00
    sta.l !HBOSS
    rts
+   lda.l !HBOSS
    asl a
    php
    rep #$30
    and #$00FF
    phb
    pea $7E7E
    plb
    plb
    tax
    lda #!HBBYTES
    sta.l !T
    lda #!HBV
    sta.l !V
    lda.l .hb,x
    jsr send
    plb
    plp
    rts
.hb: dw !HB0, !HB1

!HILITE = !MARK+8               ; word
!CH = !MARK                     ; 8 characters: 0-9 digits, 10 ":", 11 ".", 12 "-"
; !DIG = frames (3 bytes) -> !CH "mm:ss.cc"
digits:
    lda.l !DIG
    ora.l !DIG+1
    ora.l !DIG+2
    bne .some
    ldx #$07
-   lda.l .none,x
    sta.l !CH,x
    dex
    bpl -
    rts
.none: db 12, 12, 10, 12, 12, 11, 12, 12
.some:
    php
    lda #10
    sta.l !CH+2
    inc a
    sta.l !CH+5
    lda #$00
    sta.l !CH
    sta.l !CH+1
    sta.l !CH+3
    sta.l !CH+4
    sta.l !CH+6
    sta.l !CH+7
    ldx #$00                    ; 10 min, 1 min, 10 s, 1 s by subtraction
    ldy #$00
.unit:
    rep #$20
.sub:
    lda.l !DIG
    sec
    sbc.l .lo,x
    sta.l !T
    lda.l !DIG+2
    and #$00FF
    sbc.l .hi,x
    bcc .less
    sep #$20
    sta.l !DIG+2
    rep #$20
    lda.l !T
    sta.l !DIG
    sep #$20
    phx
    tyx
    lda.l .pos,x
    tax
    lda.l !CH,x
    inc a
    cmp #10
    bcc +
    lda #9
+   sta.l !CH,x
    plx
    rep #$20
    bra .sub
.less:
    sep #$20
    inx
    inx
    iny
    cpy #$04
    bcc .unit
    lda.l !DIG                  ; the frames left (0-59) -> hundredths (x 5 / 3)
    sta.l !T
    asl a
    asl a
    clc
    adc.l !T                    ; (at most 295)
    php
    ldx #$00
    plp
    bcc +
    ldx #$55                    ; 256 = 85 x 3 + 1
    inc a
+   sec
-   cmp #$03
    bcc +
    sbc #$03
    inx
    bra -
+   txa
    ldx #$00
-   cmp #10
    bcc +
    sbc #10
    inx
    bra -
+   sta.l !CH+7
    txa
    sta.l !CH+6
    plp
    rts
.lo: dw 36000, 3600, 600, 60
.hi: dw 0, 0, 0, 0
.pos: db 0, 1, 3, 4

; A = line: its 8 characters, 2 tiles high, at !TIMEV + 64 * line
put_time:
    php
    pha
    rep #$20
    lda #$0000
    sta.l !HILITE
    sep #$20
    lda.l !BRD                  ; the last run's own time in the title's colors
    asl a
    ora.l !HBOSS
    cmp.l !RUNL
    bne +
    lda $01,s
    inc a
    cmp.l !RANK
    bne +
    lda #$18
    sta.l !HILITE+1
+   pla
    phb
    rep #$30
    and #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc #!TIMEV
    sta.l !V
    pea $7E7E
    plb
    plb
    lda #$0000
    jsr .row
    lda.l !V
    clc
    adc #$0020
    sta.l !V
    lda #$0002
    jsr .row
    plb
    plp
    rts
.row:
    sta.l !T                    ; 0 the top tiles, 2 the bottom ones
    ldy $0357
    lda #$0084
    sta $8000,y
    lda #$0010
    sta $8002,y
    lda.l !V
    sta $8004,y
    ldx #$0000
-   lda.l !CH,x
    and #$00FF
    asl a
    asl a
    phx
    clc
    adc.l !T
    tax
    lda.l !FONTMAP,x
    plx
    eor.l !HILITE
    sta $8006,y
    iny
    iny
    inx
    cpx #$0008
    bcc -
    lda $0357
    clc
    adc #$0016
    and #$3FFF
    sta $0357
    rts

; $1037 = 0 moved, 1 accepted, 2 back; sleeps until then
input:
    jsr busy
    bcs .wait
    lda #$00
    ldx #$04
-   ora.l $00003B,x             ; new directions: 8 up, 4 down, 2 left, 1 right
    dex
    bpl -
    sta.l !Q
    lda #$00
    ldx #$04
-   ora.l $000036,x             ; new buttons
    dex
    bpl -
    sta.l !R
    lda #$00
    ldx #$04
-   sta.l $00003B,x
    sta.l $000040,x
    sta.l $000036,x
    dex
    bpl -
    lda.l !R
    bit #$08
    bne .back
    and #$81
    bne .accept
    lda.l !Q
    and #$0C
    bne .move
    lda.l !SCR
    cmp #$01
    bne .wait
    lda.l !Q
    and #$03
    bne .side
    lda.l !R
    and #$30                    ; L / R
    bne .side
.wait:
    jmp again
.back:
    lda #$03
    jsr sfx
    lda #$02
    sta.l $7E1037
    rtl
.accept:
    lda.l $7E1032
    tax
    jsr locked
    bcs .wait
    lda #$04
    jsr sfx
    lda #$01
    sta.l $7E1037
    rtl
.move:
    ldx #$01
    and #$04
    bne +
    ldx #$03
+   lda.l !SCR
    cmp #$02
    bne +
    jsr emove
    bra .moved
+   txa
    clc
    adc.l $7E1032
    and #$03
    sta.l $7E1032
.moved:
    lda #$01
    jsr sfx
    jsr hint
    lda #$00
    sta.l $7E1037
    rtl
.side:
    lda.l !AFLAGS+!B_HARDBOSS
    and #!M_HARDBOSS
    beq .wait
    lda.l !HBOSS
    eor #$01
    sta.l !HBOSS
    bra .moved

sfx:
    phb
    pha
    lda #$80                        ; (WRAM and the S-SMP's ports)
    pha
    plb
    lda #$02
    xba
    pla
    jsl $C00CED
    plb
    rts

; the task sleeps a frame and runs this op (4 bytes) again
again:
    ldx $73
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

; New Game: the file's difficulty (SB5's own writes of $C7:10E8-$C7:1104)
newgame:
    lda.l $7E1032
    sta.l !DIFF
    lda.l !FILE
    sta.l $7E6257
    tax
    lda.l !DIFF
    sta.l !SDIFF,x
    jsr seal
    jsr stock_lives0
    sta.l $7E1D23
    lda #$00
    sta.l $7E6258
    sta.l !BR
    lda #$0D
    sta.l $7E1046
    lda #$03
    sta.l $7E1037
    lda #$01
    sta.l $7E35B2
    lda.l $7E103A
    inc a
    sta.l $7E103A
    rtl

; the Boss Rush starts: the loadout, the time (after SB5's player reset FF 6F)
rush_start:
    lda.l !EN
    beq +
    jmp estart
+   lda.l $7E1032
    sta.l !BRD
    lda #$02
    sta.l !BR
    lda #$00
    sta.l !TIME
    sta.l !TIME+1
    sta.l !TIME+2
    sta.l !RANK
    sta.l $7E6258
    lda.l !JOINED
    sta.l !SEATS
    lda #$01
    sta.l $7E35B2
    jsr loadout
    rtl

; hearts, bombs, fire and speed of the four seats by !BRD
loadout:
    phx
    lda.l !BRD
    tax
    lda.l .hearts,x
    sta.l !Q
    lda.l .bombs,x
    sta.l !Q+1
    lda.l .fire,x
    sta.l !R
    lda.l .speed,x
    sta.l !R+1
    lda.l .speedhi,x
    sta.l !T
    ldx #$03
-   lda.l !Q
    sta.l $7E1662,x
    lda.l !Q+1
    sta.l $7E4EBD,x
    lda.l !R
    sta.l $7E17CA,x
    lda.l !R+1
    sta.l $7E15D2,x
    lda.l !T
    sta.l $7E15EA,x
    dex
    bpl -
    plx
    rts
.hearts:  db 4, 3, 0, 0
.bombs:   db 4, 3, 2, 1
.fire:    db 4, 3, 2, 1
.speed:   db $40, $20, $00, $E0
.speedhi: db 1, 1, 1, 0

; flag for the scripts / the title: A = 1 when a Boss Rush runs
br_test:
    lda.l !BR
    rtl

print "SYM end ", hex(end)
end:

; ---- Endless ----------------------------------------------------------------------------
; SB6 Unity's rules (EndlessRun / EndlessRooms / QuickDirector.WhoStaysOut), its rooms = the campaign's stages with their own
; enemies and way out: rounds 1-9 World 1's and 2's (no stage twice), then all 16 as shuffled cards; every tenth a boss, in the
; campaign's order. The enemies' pace grows 2 % a round (1.75 at most), one hit more every 40 rounds; hard bosses from round 30.
; A seat that fell sits out until a boss is beaten (EASY: one round); everybody down = the end. The items stay.
; Battery RAM: the best runs alone / with friends (rounds, then the shorter time), written at every round won, and the run itself
; at the start of each round (leaving through the pause or switching off keeps it; the end erases it).
org !CODE2

esum:
    ldx #$32
    lda #$5A
-   clc
    adc.l !X,x
    dex
    bpl -
    rts

; Z set: its block is good
echeck:
    lda.l !X
    cmp #$45
    bne +
    lda.l !X+1
    cmp #$4E
    bne +
    jsr esum
    cmp.l !XCHK
    bne +
    eor #$FF
    cmp.l !XCHK+1
+   rts

eformat:
    ldx #$32
    lda #$00
-   sta.l !X,x
    dex
    bpl -
    lda #$45
    sta.l !X
    lda #$4E
    sta.l !X+1
eseal:
    jsr esum
    sta.l !XCHK
    eor #$FF
    sta.l !XCHK+1
    rts

; !MD_ROUND: C set = an Endless round is on, its number's digits in !RD
round:
    lda.l !EN
    beq +
    lda.l !BR
    cmp #$02
    beq ++
+   clc
++  rtl                         ; (CMP left C set)

; A = !ROUND / 10 (0-255), !DN = the rest
div10:
    php
    rep #$20
    lda.l !ROUND
    ldx #$FF
-   inx
    sec
    sbc.w #10
    bcs -
    adc.w #10
    sta.l !DN
    plp
    txa
    rts

; the round's pace, hits, bosses and digits
esetup:
    php
    rep #$20
    lda.l !ROUND
    cmp.w #39
    bcc +
    lda.w #39
+   sta.l !T
    asl a
    asl a
    clc
    adc.l !T
    cmp.w #192
    bcc +
    lda.w #192
+   sep #$20
    sta.l !FRAC
    rep #$20
    ldx #$00
    lda.l !ROUND
-   sec
    sbc.w #40
    bcc +
    inx
    cpx #$03
    bcc -
+   lda.l !ROUND
    cmp.w #29
    sep #$20
    lda #$00
    rol a
    sta.l !EHB
    txa
    sta.l !XLIFE
    rep #$20
    lda.l !ROUND
    inc a
    sta.l !T
    sep #$20
    jsr num3
    lda.l !CH+5
    sta.l !RD
    lda.l !CH+6
    sta.l !RD+1
    lda.l !CH+7
    sta.l !RD+2
    plp
    rts

; !T (word) -> !CH: 3 digits at the right, 13 = blank
num3:
    php
    ldx #$07
    lda #$0D
-   sta.l !CH,x
    dex
    bpl -
    rep #$20
    lda.l !T
    cmp.w #1000
    bcc +
    lda.w #999
+   ldx #$00
-   cmp.w #100
    bcc +
    sbc.w #100
    inx
    bra -
+   sep #$20
    pha
    txa
    beq +
    sta.l !CH+5
+   ldx #$00
    pla
-   cmp #10
    bcc +
    sbc #10
    inx
    bra -
+   sta.l !CH+7
    txa
    bne +
    lda.l !CH+5
    cmp #$0D
    beq ++
    lda #$00
+   sta.l !CH+6
++  plp
    rts

; A = the stage of round !ROUND (0 the first)
epick:
    jsr div10
    sta.l !Q
    lda.l !DN
    cmp #$09
    bne .stage
    lda.l !Q                    ; a boss
-   cmp #$06
    bcc +
    sbc #$06
    bra -
+   tax
    lda.l .boss,x
    rts
.stage:
    php
    rep #$20
    lda.l !Q                    ; the stages before it: round - bosses
    and.w #$00FF
    sta.l !T
    lda.l !ROUND
    sec
    sbc.l !T
    ldx #$00                    ; deck 0: Worlds 1 and 2
    cmp.w #$0009
    bcc +
    sbc.w #$0009
-   inx                         ; decks 1..: all 16
    cmp.w #$0010
    bcc +
    sbc.w #$0010
    bra -
+   sta.l !DN                   ; the card
    txa
    and.w #$00FF
    sta.l !LN                   ; the deck
.shuffle:
    lda.l !SEED
    sta.l !T
    lda.l !LN
    inc a
    tax
-   lda.l !T                    ; the deck's own numbers
    clc
    adc.w #$9E37
    sta.l !T
    jsr .rnd
    dex
    bne -
    sep #$20
    ldx #$0F
-   lda.l .cards,x
    sta.l !DK,x
    dex
    bpl -
    ldx #$0F
    lda.l !LN
    bne .next
    ldx #$09
.next:                          ; card X <-> a card of 0..X
    rep #$20
    jsr .rnd
    sep #$20
    txa
    sta.l !Q
    lda.l !T+1
-   cmp.l !Q
    beq +
    bcc +
    sbc.l !Q
    dec a
    bra -
+   phx
    pha
    lda.l !DK,x
    sta.l !Q+1
    pla
    tax
    lda.l !DK,x
    pha
    lda.l !Q+1
    sta.l !DK,x
    pla
    plx
    sta.l !DK,x
    dex
    bne .next
    lda.l !DN
    tax
    lda.l !DK,x
    cpx #$00                    ; a deck's first card is not the stage just played
    bne +
    cmp.l $7E102F
    bne +
    rep #$20
    lda.l !SEED
    inc a
    sta.l !SEED
    brl .shuffle
+   plp
    rts
.rnd:                           ; !T = !T * 1285 + $3619. M 16
    lda.l !T
    xba
    and.w #$FF00
    clc
    adc.l !T
    sta.l !R
    asl a
    asl a
    clc
    adc.l !R
    clc
    adc.w #$3619
    sta.l !T
    rts
.cards: db !CARDS
.boss:  db !BOSSES

; the run's rounds and time against its record (alone / with friends)
ecount:
    ldx #$00
    lda.l !SEATS
    beq +
-   lsr a                       ; seats: more than one?
    bcc -
    beq +
    ldx #$05
+   php
    rep #$20
    lda.l !ROUND
    cmp.l !XREC,x
    bcc .out
    beq .time
    sep #$20
    lda #$01
    sta.l !NEWREC
    bra .put
.time:
    sep #$20
    lda.l !TIME
    cmp.l !XREC+2,x
    lda.l !TIME+1
    sbc.l !XREC+3,x
    lda.l !TIME+2
    sbc.l !XREC+4,x
    bcs .out
.put:
    rep #$20
    lda.l !ROUND
    sta.l !XREC,x
    lda.l !TIME
    sta.l !XREC+2,x
    sep #$20
    lda.l !TIME+2
    sta.l !XREC+4,x
    jsr eseal
.out:
    plp
    rts

; round 30 won: Bonsaber Bomber
eunlock:
    rep #$20
    lda.l !ROUND
    cmp.w #30
    sep #$20
    bcc +
    lda #!A_BONSABER
    jsl !UNLOCK
+   rts

; the run into battery RAM, at the start of round !ROUND
ekeep:
    ldx #$04                    ; round, seed, easy
-   lda.l !ROUND,x
    sta.l !XROUND,x
    dex
    bpl -
    lda.l !SEATS
    sta.l !XSEATS
    lda.l !JOINED
    sta.l !XALIVE
    ldx #$02
-   lda.l !TIME,x
    sta.l !XTIME,x
    dex
    bpl -
    ldx #$03
-   lda.l $7E17CA,x
    sta.l !XINV,x
    lda.l $7E4EBD,x
    sta.l !XINV+4,x
    lda.l $7E15D2,x
    sta.l !XINV+8,x
    lda.l $7E15EA,x
    sta.l !XINV+12,x
    lda.l $7E4ED5,x
    sta.l !XINV+16,x
    lda.l $7E167A,x
    sta.l !XINV+20,x
    lda.l $7E1662,x
    sta.l !XINV+24,x
    dex
    bpl -
    lda #$01
    sta.l !XKEPT
    jmp eseal

; op $22: the run starts (new, or the kept one)
estart:
    lda #$02
    sta.l !BR
    lda #$00
    sta.l !RANK
    sta.l !NEWREC
    sta.l !ACC
    sta.l $7E6258
    lda #$01
    sta.l $7E35B2
    lda.l !JOINED
    sta.l !SEATS
    lda.l $7E1032
    beq .kept
    dec a
    sta.l !EASY
    lda #$00
    sta.l !ROUND
    sta.l !ROUND+1
    sta.l !TIME
    sta.l !TIME+1
    sta.l !TIME+2
    lda.l $7E0068
    eor.l !SEED
    sta.l !SEED
    lda.l $7E0069
    eor.l !SEED+1
    sta.l !SEED+1
    bra .go
.kept:
    ldx #$04
-   lda.l !XROUND,x
    sta.l !ROUND,x
    dex
    bpl -
    ldx #$02
-   lda.l !XTIME,x
    sta.l !TIME,x
    dex
    bpl -
    ldx #$03
-   lda.l !XINV,x
    sta.l $7E17CA,x
    lda.l !XINV+4,x
    sta.l $7E4EBD,x
    lda.l !XINV+8,x
    sta.l $7E15D2,x
    lda.l !XINV+12,x
    sta.l $7E15EA,x
    lda.l !XINV+16,x
    sta.l $7E4ED5,x
    lda.l !XINV+20,x
    sta.l $7E167A,x
    lda.l !XINV+24,x
    sta.l $7E1662,x
    dex
    bpl -
    lda.l !XALIVE               ; who had fallen still sits out
    and.l !SEATS
    beq .go
    sta.l !JOINED
.go:
    lda.l !JOINED
    sta.l !pmask
    jsr esetup
    jsr epick
    sta.l !NEXT
    jsr ekeep
    rtl

; op $24, after SB5's stage op
first:
    lda.l !EN
    beq +
    lda.l !NEXT
    sta.l $7E1031
+   rtl

; a round is won (from `clear`; X / Y pushed there)
eclear:
    rep #$20
    lda.l !ROUND
    cmp.w #999
    bcs +
    inc a
    sta.l !ROUND
+   sep #$20
    jsr ecount
    jsr eunlock
    jsr div10
    lda.l !EASY                 ; who comes back
    bne .all
    lda.l !DN
    bne .alive
.all:
    lda.l !SEATS
    sta.l !pmask
.alive:
    lda.l !pmask
    beq .all
    sta.l !JOINED
    jsr esetup
    jsr epick
    sta.l $7E1031
    jsr ekeep
    ply
    plx
    rtl

; everybody fell (from `defeat`): the end, its menu shows the result
edefeat:
    phx
    lda.l $7E1D50               ; (the round was already won: it counts)
    bne +
    rep #$20
    lda.l !ROUND
    inc a
    sta.l !ROUND
    sep #$20
    jsr ecount
    jsr eunlock
+   lda #$00
    sta.l !XKEPT
    jsr eseal
    lda #$03
    sta.l $7E1031
    sta.l !BR
    lda.l !SEATS
    sta.l !JOINED
    sta.l !pmask
    lda #$01
    sta.l $7E0198
    lda #$00
    sta.l $7E0197
    sta.l $7E631A
    plx
    lda #$00
    rtl

; an enemy made (from `enemy`): its hits and pace
; $C2:0C01 / $C2:0C1B (JSL $C0357B, the stage's map [$93] on the screen; M/X 8-bit): an Endless round's room (features/rooms.py) changes the
; map first. Record: soft blocks (0 = the stage's), n, n x [enemy's cell, new cell], m, m x [cell, metatile]
room:
    phx
    phy
    lda $94                     ; (the field's map is the one opened at $7E:2500; the other layer's goes to $2600)
    cmp #$25
    bne .draw
    lda #$00
    sta.l !ROOM
    sta.l !ROOM+1
    sta.l !RMOVED
    lda.l !EN
    beq .draw
    lda.l !BR
    cmp #$02
    bne .draw
    ldx #$0F
-   lda.l epick_cards,x
    cmp.l $7E1031
    beq .card
    dex
    bpl -
.draw:
    ply
    plx
    jml $C0357B
.card:
    phb
    lda.b #!ROOMS>>16
    pha
    plb
    txa
    asl a
    tay
    asl a
    asl a
    asl a
    clc
    adc.l !SEED                 ; which one: the seed, the stage, + 1 a round (the same again in a run gone on with)
    eor.l !SEED+1
    clc
    adc.l !ROUND
    rep #$10
    ldx.w !ROOMS,y
    beq .none
    sta.l !T
    lda.w $0000,x               ; (how many)
    sta.l !T+1
    lda.l !T
-   cmp.l !T+1
    bcc +
    sbc.l !T+1
    bra -
+   phx
    rep #$20
    and.w #$00FF
    asl a
    sec                         ; (+ 1: after the count)
    adc $01,s
    tax
    lda.w $0000,x
    sta.l !ROOM
    plx
    tax
    lda.w $0001,x
    and.w #$00FF
    asl a
    sta.l !T
    txa
    clc
    adc.l !T
    tax                         ; X + 2 = m
    sep #$20
    lda.w $0002,x
    beq .none
    sta.l !T
    lda #$00
    xba                         ; (B = 0 for TAY)
-   lda.w $0003,x
    tay
    lda.w $0004,x
    sta [$93],y
    inx
    inx
    lda.l !T
    dec a
    sta.l !T
    bne -
.none:
    sep #$30
    plb
    brl .draw

; e4_reserve ($C5:0171, before the soft blocks are scattered; M/X 8-bit): the room's number of them
roomsoft:
    phx
    rep #$30
    lda.l !ROOM
    beq +
    tax
    lda.l !RB,x
    and.w #$00FF
    beq +
    sep #$20
    sta.l $7E0E1F
+   sep #$30
    plx
    rtl

; an enemy of the stage's script about to be placed at $1D28 / $1D2A: its place in the room. X, Y kept
roomfoe:
    phx
    phy
    lda $1D2A
    asl a
    asl a
    asl a
    asl a
    ora $1D28
    sta.l !T
    rep #$10
    lda.l !ROOM
    ora.l !ROOM+1
    beq .out
    rep #$20
    lda.l !ROOM
    tax
    sep #$20
    lda.l !RB1,x
    beq .out
    sta.l !T+1
    lda #$01
    sta.l !Q
-   lda.l !RB2,x
    cmp.l !T
    bne +
    lda.l !RMOVED
    and.l !Q
    beq .here
+   inx
    inx
    lda.l !Q
    asl a
    sta.l !Q
    lda.l !T+1
    dec a
    sta.l !T+1
    bne -
.out:
    sep #$10
    ply
    plx
    rts
.here:
    lda.l !RMOVED
    ora.l !Q
    sta.l !RMOVED
    lda.l !RB3,x
    pha
    and #$0F
    sta $1D28
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    sta $1D2A
    bra .out

eenemy:
    jsr roomfoe
    lda $1D4F
    clc
    adc.l !XLIFE
    sta $1662,x
    lda.l !FRAC
    beq .none
    lda $1D4C
    cmp #$C3
    beq .stock
    sta.l !MARK,x
    rtl
.none:
    lda #$00
    sta.l !MARK,x
    rtl
.stock:
    lda #$00
    sta.l !MARK,x
    phy
    lda $15D2,x
    sta.l !T
    lda $15EA,x
    sta.l !T+1
    lda.l !FRAC
    sta.l !Q
    lda #$00
    sta.l !R
    sta.l !R+1
    ldy #$08
-   rep #$20                    ; + speed * !FRAC / 256
    lda.l !T
    lsr a
    sta.l !T
    sep #$20
    lda.l !Q
    asl a
    sta.l !Q
    bcc +
    rep #$20
    lda.l !R
    clc
    adc.l !T
    sta.l !R
    sep #$20
+   dey
    bne -
    ply
    lda $15D2,x
    clc
    adc.l !R
    sta $15D2,x
    lda $15EA,x
    adc.l !R+1
    sta $15EA,x
    rtl

; ---- its page (items 0 Continue, 1 Normal, 2 Easy)
; -> A = the first item, !VAR
eopen:
    lda.l !XKEPT
    eor #$01
    sta.l !VAR
    lda.l !count                ; (the title's players menu)
    cmp #$02
    bcs +
    lda.l !VAR
    ora #$02
    sta.l !VAR
+   lda.l !VAR
    and #$01
    rts

; C set: item X cannot be chosen
elocked:
    lda.l !VAR
    cpx #$01
    beq .no
    bcc .kept
    and #$02
    bra +
.kept:
    and #$01
+   beq .no
    sec
    rts
.no:
    clc
    rts

; X = +1 / +3 (up)
emove:
    lda.l !BR                   ; (the result is over)
    cmp #$03
    bne +
    lda #$01
    sta.l !BR
+   txa
    cmp #$03
    bne +
    lda #$02
+   clc
    adc.l $7E1032
    cmp #$03
    bcc +
    sbc #$03
+   sta.l $7E1032
    rts

; the records, the item's two lines (or the last run's result) with their number
ehint:
    lda.l !BR
    cmp #$03
    bne .item
    lda #$09
    clc
    adc.l !NEWREC
    bra .show
.item:
    lda.l $7E1032
    bne +
    lda.l !VAR                  ; Continue: 0 / 3
    and #$01
    beq .show
    lda #$03
    bra .show
+   cmp #$02
    beq .easy
    lda.l !VAR                  ; Normal: 1 / 5 a run would be lost / 7, 8 alone
    tax
    lda.l .normal,x
    bra .show
.easy:
    lda.l !VAR
    tax
    lda.l .easys,x
.show:
    pha
    php
    rep #$30
    phb
    pea $7E7E
    plb
    plb
    lda.w #!LINEROWS
    sta.l !T
    lda.w #!HINTV
    sta.l !V
    lda.w #!BLANKROWS
    jsr send                    ; (the old text goes before its tiles)
    plb
    plp
    lda $01,s
    asl a
    tax
    lda.l .lines,x
    phx
    ldx #$00
    jsr line
    plx
    lda.l .lines+1,x
    ldx #$01
    jsr line
    pla
    cmp #$00
    bne +
    rep #$20                    ; the kept run's round
    lda.l !XROUND
    inc a
    sta.l !T
    lda.w #!HINTV+64+!NUMCOL
    sta.l !V
    sep #$20
    jsr num3
    jsr put8
    bra .records
+   cmp #$09
    bcc .records
    rep #$20
    lda.l !ROUND
    sta.l !T
    lda.w #!HINTV+!NUMCOL
    sta.l !V
    sep #$20
    jsr num3
    jsr put8
    ldx #$02
-   lda.l !TIME,x
    sta.l !DIG,x
    dex
    bpl -
    jsr digits
    rep #$20
    lda.w #!HINTV+64+!NUMCOL
    sta.l !V
    sep #$20
    jsr put8
.records:
    ldx #$00
    jsr record2
    ldx #$05
    jmp record2
.normal: db 5, 1, 8, 7
.easys:  db 6, 2, 4, 4
.lines:  db !LINES

; X = 0 / 5: a record's rounds and time, "-" when none
record2:
    phx
    rep #$20
    lda.l !XREC,x
    sta.l !T
    lda.w #!RECV
    cpx #$00
    beq +
    clc
    adc.w #128
+   sta.l !V
    sta.l !LN
    sep #$20
    jsr num3
    lda.l !T
    ora.l !T+1
    bne +
    lda #$0C
    sta.l !CH+7
+   jsr put8
    plx
    lda.l !XREC+2,x
    sta.l !DIG
    lda.l !XREC+3,x
    sta.l !DIG+1
    lda.l !XREC+4,x
    sta.l !DIG+2
    jsr digits
    rep #$20
    lda.l !LN
    clc
    adc.w #64
    sta.l !V
    sep #$20
    ; (on)

; !CH -> 8 characters, 2 tiles high, at !V
put8:
    php
    phb
    rep #$30
    lda.w #$0000
    sta.l !HILITE
    pea $7E7E
    plb
    plb
    lda.w #!FONT2
    jsr put_time_row
    lda.l !V
    clc
    adc.w #$0020
    sta.l !V
    lda.w #!FONT2+2
    jsr put_time_row
    plb
    plp
    rts

; line A of the texts (0 = none) at the hint's line X: its tiles, then its map
line:
    cmp #$00
    bne +
    rts
+   php
    phb
    dec a
    rep #$30
    and.w #$00FF
    asl a                       ; 6 bytes a line: tiles, bytes, map
    sta.l !LN
    asl a
    clc
    adc.l !LN
    sta.l !LN
    txa
    and.w #$00FF
    sta.l !DN
    pea $7E7E
    plb
    plb
    lda.l !LN
    tax
    lda.l .tab+2,x
    sta.l !T
    lda.l !DN
    beq +
    lda.w #!SLOTV2-!SLOTV1
+   clc
    adc.w #!SLOTV1
    sta.l !V
    lda.l .tab,x
    jsr send
    lda.w #!LINEROWS/2
    sta.l !T
    lda.l !DN
    beq +
    lda.w #64
+   clc
    adc.w #!HINTV
    sta.l !V
    lda.l .tab+4,x
    jsr send
    plb
    plp
    rts
.tab: dw !LINETAB

print "SYM end2 ", hex(end2)
end2:
