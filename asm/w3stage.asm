; World 3's stages (tools/sb6/features/world3.py stage_code): SB6 Unity's end of a World 3 room. Its CoreMechanisms, not
; its enemies, end the stage (CoreMechanismsDestructible.AllCoreMechanismsDestroyed): then
; World3GateOpenedSequenceController (1 s, the bubble gone, the pedestal's middle a ladder, an invisible portal there).
;
; w3s_start (world1's op FF 1A F6 14, the stage's type 04 root): starts w3s_task.
; w3s_task: once the map is in ($7E:1052, the corner a wall) $1D50 (enemies alive, SB5's clear task ends the stage at 0)
;   gets !BIAS more: the enemies alone never clear it. Every frame: a core's cell ($30 = a soft block, from the theme's
;   collision table) that is not $30 any more is burning: its map ids ($7E:2400 / $2500, the cell drawn again after the
;   burning) and the cell above (its picture is 24 high) become the water's (!W1 / !W1T ...), the cell above drawn now.
;   Both gone: the portal's sound, $1D50 = 0 (SB5's clear task runs the stage's clear script: world1's door queue,
;   which calls w3s_open).
; w3s_open (JSL from world1's .queue on a World 3 stage): starts w3s_seq: !WAIT frames, then the one-shot picture of the
;   stage's animation !OPENK (asm/stage_anim.asm: no bubble, the ladder), the cells whose roof changed drawn with their
;   own ids (sb1_stages roof_after), the ladder cells floor ($1052 = 0: world1's portal_task makes the invisible portal on
;   the door cell then), and the Bubble Chip's crash starts (crash_start).
; The crash (Unity's World3GateOpenedSequenceController; tables from tools/sb6/features/world3.py crash_data): its
;   piece's 4 tiles go into a free OBJ page (SB5's page owners $1D00, marked $7E: static) through SB5's VRAM queue;
;   w3s_oam (JSL from asm/world_map.asm wmap_oam, after SB5's OAM builder, every main loop pass) draws OAM slots
;   !SLOT on: the ring of !CRRING pieces !CRHOLD frames, their blink, then the crash sound (voice ring clip 5:
;   features/voice_sfx.py GATE_SOUND; loaded into the ring as the pieces show) and the !CRN thrown pieces along their
;   paths, the last !CRBLINK frames blinking; then the page is free again.
; w3s_rain (NMI, first in the chain of $C0:F41D): the rain on BG3 (features/w3rain.py: tiles, then per frame the map words
;   that change, sent by one DMA of mode 4 = [address, word] into $2116-$2119, and its ripples, drawn on free cells only).
;   w3s_task starts it as the screen lights up; until the fight starts ($0AEE: "STAGE 3-1" is on BG3) the words on that
;   text, last in each frame's list, are not sent; the pause clears it, then it goes on round the
;   menu's panel (w3s_rainp, from asm/pause.asm's NMI part, after the menu's rows: whole lines); a forced blank (the stage being left) or another mode ends it.
; Assembled once per stage (world3.stage_code): 3-1 (!KIND = 0: rain, wakes, water), then 3-2 (!KIND = 1, !STAGE its own
;   tables); the hooks point at 3-2's, whose entries go on to 3-1's (!P*) on any other stage. 3-2's own (SB6 Unity's
;   Stage_3-2 room 1): w3s_rain = its lava (lava) and the heat's clock; w3s_heat (NMI, $C0:F438, SB5's HDMA enable): the
;   field's BG1 / BG2 scrolled -1 / 0 / 1 pixel per line by HDMA channels 3 / 4 (tables world3.heat_tables; from line
;   !HTOP on: the HUD's lines and their IRQs stay out); cart_obj / cart_tick (SB5's mine cart task, $C5:5F35 / $C5:5DB8): its
;   tiles and colors, the way out of the screen's bottom and in at its top, the jump over the lava; w3s_leap: the volcanoes'
;   flame leaps between cells in one column (SB5's own, FF F7, are diagonal).
; State: $7F:FDB1 step, $7F:FDB2 cores gone (bits), $7F:FDB3 frames, $7F:FDB4 crash on, $7F:FDB5 its OBJ page,
; $7F:FDB6 its frames (word), $7F:FDB8 scratch (word), $7F:FDF8 count (word) (docs/FREE_SPACE.md).

asar 1.90
hirom
org !ORG

!STEP = $7FFDB1
!GONE = $7FFDB2
!T    = $7FFDB3
!BIAS = $40
!WAIT = 60
!PIC  = $7FFBC8               ; asm/stage_anim.asm: each animation's picture
!CST  = $7FFDB4
!CPG  = $7FFDB5
!CF   = $7FFDB6
!VRW  = $7FFDB8
!CNT  = $7FFDF8               ; (word: qent)
!RT   = $7FFDBB               ; 0, then $FF once the roof is drawn
!RQ   = $7FFDBC               ; (w3s_flame: quadrants left, word)
!PB   = $7FFDE1               ; (word) sheet $23's tile base - $E0 (pbase)
!DT   = $7FFDBE               ; a core's death (SB5's enemy death puff): frames shown, core 0 / core 1 (0 = none)
!PEND = !PENDA                ; world3.PEND
!DSLOT = 120                  ; its OAM slots (2 a core)
!PUFFL = !PUFF
!BU   = $7FFDF0               ; the Bubble Chip's bob (bobtick): picture wanted (u + pad, $80 = no bubble, $40 = gone; $FF none yet)
!BC   = $7FFDF1               ;   its next column to send (!FW: all sent)
!BT   = $7FFDF2               ;   frame in its cycle
!BN   = $7FFDF3               ;   (scratch)
!BQ   = $7FFDF4               ;   (scratch word)
!BV   = $7FFDF6               ;   (scratch word)
!RN   = $7FFDFA               ; the rain: 0 off, 1 its tiles to send, 2 on, 3-5 paused: the menu not drawn, drawn, the rain round it (w3s_rainp)
!RF   = $7FFDFB               ; (word) its frame x 10
!RS   = $7FFDEE               ; its frame's words sent: 0 all, 1 those off the start's text, 2 off the pause's panel
!LP   = $7FE108               ; 3-2: the lava's picture
!HC   = $7FE109               ;   the heat's frames in a step
!HT   = $7FE10A               ;   (word) its table ($C0-$FF bank !HBANK)
!LT   = $7FE110               ;   the leaps: frames to the next (word)
!LW   = $7FE112               ;   which and its way
!LN   = $7FE113               ;   its frame + 1 (0 none)
!LQ   = $7FE114               ;   (scratch word)
!LK   = $7FE116               ;   SB5's object that keeps their tiles + 1
!RO   = $7FE11D               ;   the cart's last rolling sound ($0069 then: cart_tick)
!XS   = $7FE1B0               ; 3-4 / 3-5's sand / snow (!WX): its chunks sent (!XN = all)
!XR   = $7FE1B1               ;   frames before the map is sent again (after a pause)
!XH   = $7FE1B2               ;   (word) BG3 H scroll . 1/256
!XV   = $7FE1B4               ;   (word) its V phase . 1/256 (0 - !XPER)
!XT   = $7FE1B6               ;   its HDMA 3 table (12 bytes)
!WC   = $7FE107               ; the water: its frame (48 a round), scratch
!WC2  = $7FE10C
; 3-5's igloo roofs (asm/w3gim.asm iglu_tick)
!IGS = $7FE1C2                  ; 0 at rest, 1 its tiles going, 2 jumping
!IGW = $7FE1C3                  ; which igloo
!IGP = $7FE1C4                  ; its OBJ page
!IGU = $7FE1C5                  ; tile pairs sent (8)
!IGF = $7FE1C6                  ; (word) its frame
!IGQ = $7FE1C8                  ; (word) scratch
!IGE = $7FE1CA                  ; (word) scratch
; its snowball (asm/w3gim.asm sb_*)
!SBS = $7FE1CC                  ; 0 its two soft blocks to put, 1 at rest, 2 rolls, 3 gone
!SBM = $7FE1CD                  ; the cells of its row it made burn (bit 0 column 10, bit 1 column 11)
!SBY = $7FE1CE                  ; (word, 1/256) its middle: 16 x row
!SBA = $7FE1D0                  ; its OBJ palette x 2 (attributes)
!IGO = 124                      ; OAM entries !IGO-!IGO+3
!RE   = $7FFDFD               ; (word) the end of its frame's ripples
!SLOT = 112                   ; OAM slots !SLOT .. !SLOT+7 (the clown's / Sun Mask's range: not on this stage)
!CRL  = !CRBANK<<16

w3s_start:
    php
    sep #$30
if !CHAIN
    lda.l $7E1031
    cmp #!STAGE
    beq +
    plp
    jml !PSTART
+
endif
    lda #$00
    sta.l !STEP
    sta.l !GONE
    sta.l !CST
    sta.l !RT
    sta.l !DT
    sta.l !DT+1
    sta.l !PEND
    sta.l !RN
    sta.l !WC
if !KIND
    sta.l !LP
    sta.l !HC
if !HEAT
    rep #$20
    lda.w #!HTAB
    sta.l !HT
    sep #$20
endif
endif
if !KIND == 2
    jsr gim_start               ; (the stage's gimmicks: asm/w3gim.asm)
endif
if !KIND == 1
    sta.l $7FE120               ; (a Grein's copies: asm/w24.asm !KON)
    ldx #$0E
-   sta.l !LT,x
    dex
    bpl -
    lda #$01
    sta.l !LT+1                 ; (the first leap ~5 s after the start)
    ldx #$00                    ; the rails ($1BB2: SB5's mine cart follows them): [cell, ways]
-   lda.l rails,x
    cmp #$FF
    beq +
    phx
    pha
    lda.l rails+1,x
    plx
    sta.l $7E1BB2,x
    plx
    inx
    inx
    bra -
+   jsl $C020A1
    dl w3s_leap
    db $60
    sep #$30
elseif !KIND == 0
    jsl !WRESET                 ; (asm/w3water.asm)
endif
    lda #!STAGE+3               ; not cleared yet: its exit's celebration, the Hall's chip part reveal (world3.PEND)
    jsl $C20372
    bcs +
    lda #$80
    sta.l !PEND
+   lda #$FF
    sta.l !BU
    lda #$00
    sta.l !BT
    lda #!FW
    sta.l !BC
    jsl $C020A1
    dl w3s_task
    db $60                      ; (skipped: $C020A1 returns one byte past the dl)
    plp
    rtl

; ---- the Bubble Chip's bob (bobtick; Unity's BubbleChipFloatBobber: round(2 sin(2 pi t / 1.6 s)) pixels up): its BG1 tiles
; (sb1_stages roof_float: FW columns of FH tiles from VRAM word !FVRAM) rewritten from its picture (world3: per column
; planes 0-1 then 2-3 of every pixel row, !FPAD rows over and under) when the offset or the bubble changes, 2 columns a
; frame, once the roof is drawn; the bubble gone once the room opens (!STEP >= 2)
bobtick:                        ; (M/X 8-bit; every frame from w3s_task, then from w3s_seq: SB5 ends the tasks at the clear)
    lda.l !RT
    bpl .out
    lda.l !BT
    inc a
    cmp #96
    bcc +
    lda #$00
+   sta.l !BT
    tax
    lda.l bobt,x
    sta.l !BN
    lda.l !STEP                 ; (a seat on the exit: the chip gone, $40)
    cmp #$04
    bcc ++
    lda #$40
    bra +++
++  cmp #$02
    lda #$00
    bcc +
    lda #$80
+   ora.l !BN
+++ cmp.l !BU
    beq +
    sta.l !BU
    lda #$00
    sta.l !BC
+   lda.l !BC
    cmp #!FW
    bcs .out
    jsr bcol
    lda.l !BC
    inc a
    sta.l !BC
    cmp #!FW
    bcs .out
    jsr bcol
    lda.l !BC
    inc a
    sta.l !BC
.out:
    rts

bcol:                           ; (M/X 8-bit) A = column: its FH tiles, picture !BU, into SB5's VRAM queue
    rep #$30
    and.w #$00FF
    asl a
    tax
    lda.l vcols,x
    sta.l !BV
    lda.l scols,x
    sta.l !BQ
    lda.l !BU
    bit.w #$0040
    beq ++
    lda.w #!FZERO
    sta.l !BQ
    bra +++
++  bit.w #$0080
    beq +
    lda.l !BQ
    clc
    adc.w #!FSTATE
    sta.l !BQ
+   lda.l !BU
    and.w #$0007
    asl a
    clc
    adc.l !BQ
    sta.l !BQ
+++ lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #32*!FH
    sta.l $7E8002,x
    lda.l !BV
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    tay
    txa
    clc
    adc.w #6+32*!FH
    and.w #$3FFF
    sta.l $7E0357
    lda.l !BQ
    tax
    sep #$20
    lda #!FH
    sta.l !BN
    rep #$20
    phb
-   lda.w #15                   ; a tile: its rows' planes 0-1, then 2-3
    db $54, $7E, !FBANK         ; MVN $7E <- !FBANK
    txa
    clc
    adc.w #!FROWB-16
    tax
    lda.w #15
    db $54, $7E, !FBANK
    txa
    sec
    sbc.w #!FROWB
    tax
    sep #$20
    lda.l !BN
    dec a
    sta.l !BN
    rep #$20
    bne -
    plb
    sep #$30
    rts

vcols:
    dw !VCOLS
scols:
    dw !SCOLS
bobt:
    db !BOBT

w3s_task:
    php
    sep #$30
    lda.l $7E1031
    cmp #!STAGE
    beq +
    jsl $C021CE                 ; the stage is over
    plp
    rtl
+   lda.l !STEP
    bne .watch
    lda.l $7E1052               ; the map is in
    bne +
    brl .out
+   lda $1D50
    clc
    adc #!BIAS
    sta $1D50
if !KIND == 2
    jsr gim_map                 ; (asm/w3gim.asm)
endif
    lda #$01
    sta.l !STEP
    brl .out
.watch:
    jsr bobtick
    lda.l !RT                   ; the roof on BG1 (its own pixels over the sprites and the flames) as the screen starts
    bmi +                       ; to light up (INIDISP shadow $0300 off forced blank: SB5 is done loading the stage then)
    lda.l $7E0300
    bmi +
    lda #$FF
    sta.l !RT
    ldx #$00
    jsr roofs
if !KIND == 0
    lda #$02                    ; the flames on the field's own layer (BG2) under it: SB5's $0F61 = layer, $1D1A bit 1
    sta.l $7E0F61               ; off = a cell's flame gone draws the field's metatile ($C5:1F71)
    lda.l $7E1D1A
    and #$FD
    sta.l $7E1D1A
endif
+
    lda.l !RN                   ; the rain, from the moment the screen starts to light up
    bne +
    lda.l $7E0300
    bmi +
    lda #$00
    sta.l !RF
    sta.l !RF+1
    lda #$01+!CHAIN               ; (3-2 on: no tiles to send)
    sta.l !RN
+
    ldx #$00                    ; core 0
    jsr core
    ldx #$01
    jsr core
    lda.l !GONE
    cmp #$03
    bne .out
    lda #$00                    ; both gone: SB5's portal sound (PKIND 0: clip 5 is the crash's on this stage)
    sta.l !PKIND
    lda #$02
    xba
    lda #$33
    jsl $C00CED
    sep #$30
    stz $1D50                   ; the stage is clear
    jsl $C021CE
.out:
    plp
    rtl

; X = core: gone yet? (M/X 8-bit)
core:
    lda.l !GONE
    and.l bit,x
    beq +
    rts
+   phx
    lda.l cell,x
    tax
    lda.l $7E1052,x
    plx
    cmp #$30
    bne +
    rts
+
    lda.l !GONE
    ora.l bit,x
    sta.l !GONE
    lda.l !DT                   ; its death: an enemy's (w3s_death: a task of its own, as SB5 holds the main loop's
    ora.l !DT+1                 ; sprites once the stage is clear)
    bne +
    phx
    jsl $C020A1
    dl w3s_death
    db $60
    sep #$30
    plx
+   lda #$01
    sta.l !DT,x
    lda.l $00018C               ; SB1's enemy death sound (asm/game_sfx.asm gs_enemy's way)
    bne +
    lda #!CMDENEMY
    sta.l $00018C
+
    phx
    lda.l water,x
    pha
    lda.l cell,x
    tax
    pla
    sta.l $7E2400,x             ; (drawn by SB5 when the burning ends)
    sta.l $7E2500,x
    plx
    phx
    lda.l watert,x
    pha
    lda.l top,x
    tax
    stx $AE
    pla
    pha
    sta.l $7E2400,x
    sta.l $7E2500,x
    lda $1B7C
    jsl $C007B8
    lda #$00
    xba
    pla
    jsl $C0420A
    sep #$30
    plx
.done:
    rts

; ---- a core's death: SB5's enemy death puff (world3.puff_data: its tiles in the static bomb sheet, OBJ palette 0), 2 OAM
; slots a core from !DSLOT, drawn every frame by this task until both are over
w3s_death:
    php
    sep #$30
    lda.l $7E1031
    cmp #!STAGE
    bne .end
    phb
    pea $7E7E
    plb
    plb
    lda #$00
    sta.l !RQ                   ; (the slots' high bits)
    jsr pbase
    ldx #$00
    jsr puff
    ldx #$01
    jsr puff
    lda.l !RQ
    sta.w $0ABF+(!DSLOT/4)
    plb
    lda.l !DT
    ora.l !DT+1
    bne .out
.end:
    jsl $C021CE
.out:
    plp
    rtl

pbase:                          ; (M/X 8-bit) !PB = sheet $23's tile base - $E0 (the puff's tiles move with it: SB5
    ldx #$1F                    ; loads it where the stage leaves room, $C0 on 3-1; $C0:1F03's table $7E:30AA / $30EA)
-   lda.l $7E30EA,x
    cmp #$23
    beq +
    dex
    bpl -
    lda #$00
    sta.l !PB
    sta.l !PB+1
    rts
+   rep #$20
    lda.l $7E30AA,x             ; its page p: VRAM $6000 | (p << 5 & $1E00) | (p << 4 & $F0) ($C0:1AD7)
    and #$00FF
    pha
    asl a
    and #$01E0
    sta.l !PB
    pla
    and #$000F
    ora.l !PB
    sec
    sbc #$00E0
    sta.l !PB
    sep #$20
    rts

puff:                           ; (M/X 8-bit, DB $7E) X = core
    txa
    asl a
    asl a
    asl a
    tay                         ; Y = its OAM slots' offset
    lda.l !DT,x
    bne +
    jmp .off
+   inc a
    cmp #!PUFFN+1
    bcc +
    lda #$00
+   sta.l !DT,x
    bne +
    jmp .off
+   sta.l !RQ+1
    lda.l dpos,x
    sta.l !VRW
    lda.l dpos+2,x
    sta.l !VRW+1
    phx
    ldx #$00
-   lda.l !PUFFL,x              ; the frame's record
    cmp.l !RQ+1
    bcs +
    txa
    clc
    adc #10
    tax
    bra -
+   lda.l !PUFFL+2,x
    clc
    adc.l !VRW
    sta.w $08BF+4*!DSLOT,y
    lda.l !PUFFL+3,x
    clc
    adc.l !VRW+1
    sta.w $08C0+4*!DSLOT,y
    rep #$20                    ; tile (9 bits) + attribute, moved to sheet $23's tile base
    lda.l !PUFFL+4,x
    clc
    adc.l !PB
    sta.w $08C1+4*!DSLOT,y
    sep #$20
    lda.l !PUFFL+6,x
    clc
    adc.l !VRW
    sta.w $08BF+4*!DSLOT+4,y
    lda.l !PUFFL+7,x
    clc
    adc.l !VRW+1
    sta.w $08C0+4*!DSLOT+4,y
    rep #$20
    lda.l !PUFFL+8,x
    clc
    adc.l !PB
    sta.w $08C1+4*!DSLOT+4,y
    sep #$20
    lda.l !PUFFL+1,x            ; sizes; piece 1 off?
    bpl +
    pha
    lda #$E0
    sta.w $08C0+4*!DSLOT+4,y
    pla
    and #$7F
+   plx
    cpx #$00
    beq +
    asl a
    asl a
    asl a
    asl a
+   ora.l !RQ
    sta.l !RQ
    rts
.off:
    lda #$E0
    sta.w $08C0+4*!DSLOT,y
    sta.w $08C0+4*!DSLOT+4,y
    rts

dpos:
    db !D0X, !D1X
    db !D0Y, !D1Y

bit:
    db $01, $02
cell:
    db !C0, !C1
top:
    db !C0T, !C1T
water:
    db !W0, !W1
watert:
    db !W0T, !W1T

w3s_open:
    php
    sep #$30
if !CHAIN
    lda.l $7E1031
    cmp #!STAGE
    beq +
    plp
    jml !POPEN
+
endif
    lda #$00
    sta.l !T
    jsl $C020A1
    dl w3s_seq
    db $60
    plp
    rtl

w3s_seq:
    php
    sep #$30
    lda.l $7E1031
    cmp #!STAGE
    bne .end
if !STAGE == $30
    ; Native SB5 actors decrement $1D50 even after the two cores have
    ; cleared it. Keep zero during the opening and the door wait.
    lda #$00
    sta.l $7E1D50
endif
    jsr bobtick
    lda.l !STEP
    cmp #$04                    ; a seat on the exit: on until the chip's columns are blank
    bcc ++
    lda.l !BC
    cmp #!FW
    bcc .out
    bra .end
++  cmp #$03
    bne +
    jmp exitw
+   lda.l !T
    inc a
    sta.l !T
    cmp #!WAIT
    beq +
    brl .out
+   lda #$81                    ; the room opened (asm/stage_anim.asm sends it)
    sta.l !PIC+!OPENK
    lda #$02
    sta.l !STEP                 ; (the roof's cells now: roofmap2, dense bit 1)
    ldx.b #after-roof
    jsr roofs
++  ldy #$00
-   tyx
    lda.l ladder,x
    cmp #$FF
    beq +++
    tax
    lda #$00
    sta.l $7E1052,x
    iny
    bra -
+++ jsr crash_start
    lda #$03                    ; (then the exit is watched: exitw)
    sta.l !STEP
    bra .out
.end:
    jsl $C021CE
.out:
    plp
    rtl

; a seat on the exit (SB5's $1CC8 = seat | $80, world1's op 2): the first clear's celebration round the chip (Unity's
; World3EndStagePortalEnemyCleanup: World3EndStageCelebrationEffect); the crash, if still on, is over then (its slots
; and page are the stars')
exitw:
    lda.l $7E1CC8
    bpl .out
if !KIND == 0
    jsl !WOFF                   ; (the windows are the celebration's)
endif
    lda.l !PEND
    bpl .end
    lda.l !CST
    beq +
    lda #$00
    sta.l !CST
    phb
    pea $7E7E
    plb
    plb
    jsr hide
    plb
    lda.l !CPG
    tax
    lda #$FF
    sta.l $7E1D00,x
+   lda #$00                    ; forward, round the chip
    ldx #!CHIPY
    ldy #!CHIPX
    jsl !CELEB
.end:
    lda #$04                    ; (w3s_seq blanks the chip, then ends)
    sta.l !STEP
.out:
    plp
    rtl

; the roof's [cell, metatile] list from roof+X to its $FF drawn on BG1 (metatile 0: see-through), as SB5 draws a cell
roofs:
    lda #$01                    ; BG1 (the flames' layer over the BG2 field)
    jsl $C007B8
    sep #$30
-   lda.l roof,x
    cmp #$FF
    beq +
    sta $AE
    phx
    lda #$00
    xba
    lda.l roof+1,x
    jsl $C0420A
    sep #$30
    plx
    inx
    inx
    bra -
+   lda $1B7C                   ; (the field's layer back, as SB5 leaves it)
    jsl $C007B8
    sep #$30
    rts

; JSL from $C5:1F68 (a flame gone from cell $AE where the flames have their own layer; SB5 draws metatile 0, see-through,
; there; M/X 8-bit): A = the roof's metatile of that cell on this stage (0 elsewhere), B = 0. Keeps X.
w3s_none:
if !CHAIN
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    lda #$00
    xba
    lda #$00
    rtl
.room:
endif
    cmp #!STAGE
    beq +
    jml !PNONE
+
endif
    lda #$00
    xba
    lda.l $7E1031
    cmp #!STAGE
    bne .zero
    phx
    ldx $AE
if !IGLU
    jsr iglu_cell
    bcc +
    lda.l !IGE
    tax
    lda.l igc0+2,x
    plx
    rtl
+
endif
    lda.l !STEP
    cmp #$02                    ; (2-4: opened)
    bcs +
    lda.l roofmap,x
    plx
    rtl
+   lda.l roofmap2,x
    plx
    rtl
.zero:
    lda #$00
    rtl

; JSL from explosions.SKIP_CODE ($C5:1F28's check, X = cell, M/X 8-bit): carry set = no flame drawn in the cell: on this
; stage a cell all under the roof (its four quadrants keep the roof: quads); keeps X
w3s_dense:
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    clc
    rtl
.room:
endif
    cmp #!STAGE
if !CHAIN
    beq +
    jml !PDENSE
+
else
    bne .no
endif
    jsr quads
    cmp #$0F
    beq +
.no:
    clc
    rtl
+   sec
    rtl

; A = the quadrants of cell X (8-bit) that keep the roof over a flame (bits 0-3: TL TR BL BR), before / after the room opens
quads:
if !IGLU
    jsr iglu_cell               ; (an igloo's roof away: asm/w3gim.asm)
    bcc +
    phx
    lda.l !IGE
    tax
    lda.l igc0+3,x
    plx
    ora #$00
    rts
+
endif
    lda.l !STEP
    cmp #$02                    ; (2-4: opened)
    bcs +
    lda.l quadt,x
    and #$0F
    rts
+   lda.l quadt,x
    lsr a
    lsr a
    lsr a
    lsr a
    rts

; $C5:1F77 (M/X 8-bit, $AE = cell, A = metatile or flame word): SB5's JSL $C0420A (the cell's 4 words queued); on this stage
; the quadrants of a cell under the roof then keep its roof's words ([$99]: the theme's metatiles) over the flame
w3s_flame:
if !CHAIN
    pha
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    pla
    jml $C0420A
.room:
endif
    cmp #!STAGE
    beq +
    pla
    jml !PFLAME
+   pla
endif
    jsl $C0420A
    lda.l $7E1031
    cmp #!STAGE
    beq +
    rtl
+
    phx
    ldx $AE
    jsr quads
    bne +
    plx
    rtl
+   sta.l !RQ
if !IGLU
    jsr iglu_cell
    bcc +
    lda.l !IGE
    tax
    lda.l igc0+2,x
    bra ++
+
endif
    lda.l !STEP
    cmp #$02                    ; (2-4: opened)
    bcs +
    lda.l roofmap,x
    bra ++
+   lda.l roofmap2,x
++  rep #$30
    and #$00FF
    asl a
    asl a
    asl a
    tay                         ; Y = the roof metatile's words
    lda $AE
    and #$00FF
    asl a
    tax
    lda.l $7F0E00,x             ; X = the cell's queue entry (SB5's $C0:420A put it there)
    tax
    lda.l !RQ
    lsr a
    sta.l !RQ
    bcc +
    lda [$99],y
    sta.l $7F0600,x
+   iny
    iny
    lda.l !RQ
    lsr a
    sta.l !RQ
    bcc +
    lda [$99],y
    sta.l $7F0800,x
+   iny
    iny
    lda.l !RQ
    lsr a
    sta.l !RQ
    bcc +
    lda [$99],y
    sta.l $7F0A00,x
+   iny
    iny
    lda.l !RQ
    lsr a
    bcc +
    lda [$99],y
    sta.l $7F0C00,x
+   sep #$30
    plx
    rtl

; ---- the Bubble Chip's crash ----
crash_start:                    ; (M/X 8-bit) a free OBJ page for the piece, its tiles queued
if !KIND == 1
    jsl !GREOFF                 ; (a Grein's copies are on one: asm/w24.asm)
endif
if !KIND == 2 && !ELEC
    jsr elec_off                ; (3-6's electricity: over, its page given back, asm/w3gim.asm)
endif
    ldx #$0F
-   lda.l $7E1D00,x
    cmp #$FF
    beq +
    dex
    cpx #$05
    bcs -
    rts                         ; (none: no pieces)
+   lda #$7E
    sta.l $7E1D00,x
    txa
    sta.l !CPG
    lda #$01
    sta.l !CST
    rep #$30
    lda.w #$0000
    sta.l !CF
    txa
    and.w #$00FF
    xba
    asl a                       ; page x $200
    clc
    adc.w #$6000
    sta.l !VRW
    ldy.w #$0000
    jsr qent                    ; its first tile row (TL TR)
    lda.l !VRW
    clc
    adc.w #$0100
    sta.l !VRW
    ldy.w #$0040
    jsr qent                    ; the second (BL BR)
    sep #$30
    rts

qent:                           ; (M/X 16-bit) SB5's VRAM queue: 64 bytes of tiles from offset Y to !VRW
    phb
    pea $7E7E
    plb
    plb
    tyx                         ; X = source, Y = the entry
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.w #$0040
    sta.w $8002,y
    lda.l !VRW
    sta.w $8004,y
    lda.w #$0020
    sta.l !CNT
-   lda.l !CRL|!CRTILES,x
    sta.w $8006,y
    inx
    inx
    iny
    iny
    lda.l !CNT
    dec a
    sta.l !CNT
    bne -
    lda.w $0357
    clc
    adc.w #6+$40
    and.w #$3FFF
    sta.w $0357
    plb
    rts

; JSL every main loop pass (asm/world_map.asm wmap_oam, after SB5's OAM builder)
w3s_oam:
    php
    sep #$30
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    plp
    rtl
.room:
endif
    cmp #!STAGE
if !CHAIN
    beq +
    plp
    jml !POAM
+
endif
if !KIND == 1
    jsl !GREOAM                 ; a Grein's copies (asm/w24.asm)
    jsr leap_oam                ; the volcanoes' flames
elseif !KIND == 2
    jsr gim_oam                 ; (the stage's gimmicks)
    jsl !W3FX                   ; the enemies' shots (asm/w3fx.asm)
else
    bne +
    jsl !WTICK                  ; the seats in the water (asm/w3water.asm)
    jsr toad_oam                ; the Frog's shadow
endif
+
    lda.l !CST
    beq +
    lda.l $7E1031
    cmp #!STAGE
    bne +
    phb
    pea $7E7E
    plb
    plb
    jsr crash_tick
    plb
+   plp
    rtl

if !KIND == 0
; (after SB5's OAM builder; M/X 8-bit) the shadow of the Frog in the air (asm/w24.asm sb6_toad), on the ground, after the last
; entry used: an 8 x 8 sprite and the same mirrored, in its tiles and colors
toad_oam:
    phb
    lda #$7E
    pha
    plb
    lda.l $7FEA7F               ; its actor
    cmp #24
    bcs .out
    tax
    lda.w $16C2,x
    cmp #!TOADT
    bne .out
    lda.l $7FF770,x             ; !WSPD: in the air
    cmp #$01
    bne .out
    ldy.w $17FA,x
    bmi .out
    lda.w $182A,x
    clc
    adc #!SHX
    sta $B5
    lda.w $1872,x
    clc
    adc #!SHY
    sta $B6
    lda.w $06DF,y               ; its colors
    asl a
    ora #$20
    sta $C4
    stz $C3
    rep #$20
    tya
    and.w #$00FF
    tay
    lda.w $073F,y               ; its first tile
    and.w #$01FF
    ora $C3
    clc
    adc.w #!SHTILE
    sta $C3
    sep #$20
    jsr .half
    lda $B5
    clc
    adc #$08
    sta $B5
    lda $C4
    ora #$40
    sta $C4
    jsr .half
.out:
    plb
    rts
.half:
    lda $57
    beq .full
    lda #$80
    sec
    sbc $57
    dec $57
    sta $B3
    stz $B4
    rep #$30
    lda $B3
    asl a
    asl a
    tay
    lda $B5
    sta.w $08BF,y
    lda $C3
    sta.w $08C1,y
    sep #$30
    lda $B3
    lsr a
    lsr a
    tay
    lda $B3
    and #$03
    tax
    lda.l .mask,x
    and.w $0ABF,y
    sta.w $0ABF,y
.full:
    rts
.mask:
    db $FC,$F3,$CF,$3F
endif

crash_tick:                     ; (M/X 8-bit, DB $7E)
    lda.w $1031
    cmp #!STAGE
    beq +
    lda #$00                    ; the stage is over: SB5 sets its pages up again
    sta.l !CST
    jmp hide
+   rep #$30
    lda.l !CF
    inc a
    sta.l !CF
    cmp.w #2
    bne +
    sep #$30
    lda #$03                    ; the crash sound into the voice ring (asm/game_sfx.asm vs_gate)
    jsr sound
    rep #$30
    lda.l !CF
+   cmp.w #!CRHOLD
    bcs +
    lda.w #$0001
    jmp ring
+   cmp.w #!CRHOLD+!CRBLINK
    bcs +
    sec
    sbc.w #!CRHOLD
    tax
    lda.l !CRL|!CRBLINKT,x
    and.w #$00FF
    jmp ring
+   bne +
    sep #$30
    lda #$02                    ; the crash sound (clip 5)
    jsr sound
    rep #$30
    lda.l !CF
+   sec
    sbc.w #!CRHOLD+!CRBLINK
    cmp.w #!CRFRAMES
    bcc +
    sep #$30
    lda #$00
    sta.l !CST
    jsr hide
    lda.l !CPG
    tax
    lda #$FF                    ; its page free again
    sta.l $7E1D00,x
    rts
+   jmp thrown

sound:                          ; (M/X 8-bit) A = world1's PKIND for group 2 $33 (SB5's sound call wants DB $80)
    sta.l !PKIND
    phb
    lda #$80
    pha
    plb
    lda #$02
    xba
    lda #$33
    jsl $C00CED
    sep #$30
    plb
    lda #$00
    sta.l !PKIND
    rts

hide:                           ; (M/X 8-bit)
    ldx #4*7
    lda #$E0
-   sta.l $7E08C0+4*!SLOT,x
    dex
    dex
    dex
    dex
    bpl -
    rts

tileno:                         ; (M/X 8-bit) A = the piece's tile low byte, !VRW+1 = its name select bit
    lda.l !CPG
    asl a
    asl a
    asl a
    asl a
    asl a                       ; page x 32 (carry: tiles $100 on)
    pha
    lda #$00
    rol a
    sta.l !VRW+1
    pla
    rts

ring:                           ; (M/X 16-bit) A = 1: the ring shown, 0 hidden
    sep #$30
    cmp #$00
    bne +
    jsr hide
    rts
+   jsr tileno
    sta.l !VRW
    ldx #$00                    ; table
    ldy #$00                    ; OAM
-   lda.l !CRL|!CRRINGT,x
    clc
    adc #!CRX-8
    sta.w $08BF+4*!SLOT,y
    lda.l !CRL|!CRRINGT+1,x
    clc
    adc #!CRY-8
    sta.w $08C0+4*!SLOT,y
    lda.l !VRW
    sta.w $08C1+4*!SLOT,y
    lda.l !CRL|!CRRINGT+2,x
    ora.l !VRW+1
    sta.w $08C2+4*!SLOT,y
    inx
    inx
    inx
    iny
    iny
    iny
    iny
    cpy #4*!CRRING
    bne -
    lda #$E0                    ; (the slots left)
-   sta.w $08C0+4*!SLOT,y
    iny
    iny
    iny
    iny
    cpy #4*8
    bne -
    jsr high
    rts

high:                           ; their high bits: 16 x 16, x < 256
    lda #$AA
    sta.l $7E0ABF+(!SLOT/4)
    sta.l $7E0ABF+(!SLOT/4)+1
    rts

thrown:                         ; (M/X 16-bit) A = frame
    cmp.w #!CRFRAMES-!CRBLINK
    bcc +
    pha
    sec
    sbc.w #!CRFRAMES-!CRBLINK
    tax
    lda.l !CRL|!CRBLINKT,x
    and.w #$00FF
    bne ++
    pla
    sep #$30
    jsr hide
    rts
++  pla
+   asl a
    asl a
    asl a
    asl a                       ; x 16 (8 pieces x dx dy)
    tax
    sep #$20
    jsr tileno
    sta.l !VRW
    ldy.w #$0000
-   lda.l !CRL|!CRPATH,x
    clc
    adc #!CRX-8
    sta.w $08BF+4*!SLOT,y
    lda.l !CRL|!CRPATH+1,x      ; (its top over the HUD, line < 24: hidden; dy signed)
    bmi .up
    clc
    adc #!CRY-8
    bra .top
.up:
    clc
    adc #!CRY-8
    bcc .hid
.top:
    cmp #24
    bcs ++
.hid:
    lda #$E0
++  sta.w $08C0+4*!SLOT,y
    lda.l !VRW
    sta.w $08C1+4*!SLOT,y
    phx
    tya
    lsr a
    lsr a
    rep #$20
    and.w #$00FF
    tax
    sep #$20
    lda.l !CRL|!CRATTR,x
    ora.l !VRW+1
    sta.w $08C2+4*!SLOT,y
    plx
    inx
    inx
    iny
    iny
    iny
    iny
    cpy.w #4*!CRN
    bne -
    sep #$30
    jsr high
    rts

if !KIND
; ---- 3-2's lava and heat (NMI, every frame of the stage, the pause's too) ----
w3s_rain:
    php
    sep #$30
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    plp
    jml !RNEXT
.room:
endif
    cmp #!STAGE
    beq +
    plp
    jml !PRAIN
+   lda.l !RN
    beq .next
    lda.l $7E0300               ; (INIDISP's shadow)
    bpl +
    lda #$00
    sta.l !RN
    bra .next
+
if !WX
    jsr wx_nmi                  ; the sand / snow layer's data, its scroll
if !IGLU
    jsr iglu_nmi
endif
endif
if !HEAT
    lda.l !HC                   ; the heat's wave: a line down every !HSTEP frames
    inc a
    cmp #!HSTEP
    bcc +
    rep #$20
    lda.l !HT
    clc
    adc.w #!HLEN
    cmp.w #!HTAB+!HLEN*!HN
    bcc ++
    lda.w #!HTAB
++  sta.l !HT
    sep #$20
    lda #$00
+   sta.l !HC
endif
    lda.l $7E1D1D               ; (paused: the menu's first NMIs need the whole VBlank, as on 3-1)
    beq .run
    lda.l !RN
    cmp #$05
    bcs .lava
    cmp #$02
    bne .next
    lda #$03
    sta.l !RN
    bra .next
.run:
    lda #$02
    sta.l !RN
.lava:
    jsr lava
.next:
    plp
    jml !RNEXT

if !WX
; ---- 3-4's sand / 3-5's snow (features/w3weather.py): BG3 map rows 28-55 under the HUD, shown by HDMA 3 (w3s_heat) ----
wx_nmi:                         ; (NMI, M/X 8-bit) a chunk of its tiles / map a frame, then its scroll moves on
    lda.l $7E1D1D               ; paused: SB5's resume clears BG3 rows 3-31: the map again, 20 frames after it
    beq +
    lda #20
    sta.l !XR
    lda.l !XS
    cmp #!XMAP0
    bcc ++
    lda #!XMAP0
    sta.l !XS
++  rts
+   lda.l !XR
    beq +
    dec a
    sta.l !XR
    rts
+   lda.l !XS
    cmp #!XN
    bcs .move
    asl a
    tax
    rep #$20
    lda.l xsrc,x
    sta $4302
    lda.l xvr,x
    sta $2116
    lda.l xsz,x
    sta $4305
    lda.w #$1801
    sta $4300
    sep #$20
    lda #!XBANK
    sta $4304
    lda #$80
    sta $2115
    lda #$01
    sta $420B
    lda.l !XS
    inc a
    sta.l !XS
    rts
.move:
    rep #$20
    lda.l !XH
    clc
    adc.w #!XHS
    sta.l !XH
    lda.l !XV
    sec
    sbc.w #!XVS
    bpl +
    clc
    adc.w #256*!XPER
+   sta.l !XV
    sep #$20
    rts
xsrc:
    dw !XSRC
xvr:
    dw !XVR
xsz:
    dw !XSZ
endif

w3s_rainp:                      ; (JSL from asm/pause.asm pause_nmi, the menu's rows sent)
    lda.l $7E1031
    cmp #!STAGE
    beq +
    jml !PRAINP
+   lda.l !RN
    cmp #$03
    bcc +
    cmp #$05
    bcs +
    inc a
    sta.l !RN
+   rtl

lava:                           ; (M/X 8-bit) animation 0 (sb1_stages; hold !LHOLD): a picture in 4 parts, one a frame
    lda.l !WC
    inc a
    cmp #!LHOLD
    bcc +
    lda.l !LP
    inc a
    cmp #!LPICS
    bcc ++
    lda #$00
++  sta.l !LP
    lda #$00
+   sta.l !WC
    cmp #$04
    bcs .out
    asl a
    tay                         ; Y = part x 2
    lda.l !LP
    asl a
    asl a
    asl a
    sta.l !WC2
    tya
    ora.l !WC2
    tax
    lda #$80
    sta $2115
    lda #!WBANK
    sta $4304
    rep #$20
    lda.l wsrc,x
    sta $4302
    lda.w #$1801
    sta $4300
    tyx
    lda.l wvr,x
    sta $2116
    lda.l wsz,x
    sta $4305
    sep #$20
    lda #$01
    sta $420B
.out:
    rts
wsrc:
    dw !WSRC
wvr:
    dw !WVR
wsz:
    dw !WSZ

w3s_heat:                       ; (JSL in the NMI for SB5's LDA $0AEA / STA $420C; M 8-bit, DB $80)
    lda.l $7E1031
if !LAST
    ; Only the six core rooms use these hooks. Skip the chain on every other stage.
    cmp #$2B
    bcc .outside
    cmp #!STAGE
    bcc .room
    beq .room
.outside:
    lda.l $7E0AEA
    sta $420C
    rtl
.room:
endif
    cmp #!STAGE
if !PHEAT
    beq +
    jml !PHEAT                  ; (the copy before's)
+
else
    bne .no
endif
if !HEAT
    lda.l !RN
    cmp #$02
    bcc .no
    lda $4212                   ; (past the VBlank: HDMA must not start in the middle of the screen)
    bpl .no
    lda #$02                    ; [lines, scroll low, high] -> BG2HOFS (channel 3), BG1HOFS (4)
    sta $4330
    sta $4340
    lda #$0F
    sta $4331
    lda #$0D
    sta $4341
    lda #!HBANK
    sta $4334
    sta $4344
    rep #$20
    lda.l !HT
    sta $4332
    sta $4342
    sep #$20
    lda.l $7E0AEA
    ora #$18
    sta $420C
    rtl
endif
if !WX
    lda.l !XS                   ; the layer: all sent, the fight on, not paused
    cmp #!XN
    bcc .no
    lda.l !XR
    bne .no
    lda.l $7E1D1D
    bne .no
    lda.l !RN
    cmp #$02
    bcc .no
    lda.l $7E0AEE               ; (0: the start's "STAGE 3-n" on BG3's rows 14-15)
    and #$7F
    beq .no
    lda $4212
    bpl .no
    rep #$20                    ; [40 lines: the HUD's line 0 (H 0, V $FFFC)] [1: H, V from line 40] [end]
    lda.w #$0028
    sta.l !XT
    lda.w #$FC00
    sta.l !XT+2
    lda.w #$01FF
    sta.l !XT+4
    lda.l !XH
    xba
    and.w #$00FF
    sta.l !XT+6
    lda.l !XV
    xba
    and.w #$00FF
    clc
    adc.w #!XBASE
    sta.l !XT+8
    lda.w #$0000
    sta.l !XT+10
    lda.w #!XT
    sta $4332
    sep #$20
    lda #$03                    ; (BG3HOFS twice, BG3VOFS twice)
    sta $4330
    lda #$11
    sta $4331
    lda.b #!XT>>16
    sta $4334
    lda.l $7E0AEA
    ora #$08
    sta $420C
    rtl
endif
.no:
    lda.l $7E0AEA
    sta $420C
    rtl
endif

if !KIND == 1
; ---- 3-2's mine cart: SB5's task $C5:5D06 on the rails of `rails` ----
cart_obj:                       ; (JSL at $C5:5F35, Y = its object; M/X 8-bit) its tiles, colors, animations
    lda $102F
    cmp #$74                    ; (the arenas' cart: the last two slots)
    beq +
    cmp #!STAGE
    bne .stock
+   lda #$07                    ; (an SB6 enemy sheet's: object type 7)
    sta $04FF,y
    lda #$08
    sta $0AE7
    lda #!CARTARC
    jsl $C01F03
    lda $102F
    cmp #$74
    beq +
    lda #$38                    ; (the enemies' slots: theirs is the same palette; P3 / P4 and the Louies keep 5-7)
    bra ++
+   lda #$FE
++  sta $0348
    lda #!CARTPAL
    jsl $C01F23
    lda #!CARTANIM
    sta $1CB2
    rtl
.stock:
    lda #$30
    jsl $C01F03
    lda #$C0
    sta $0348
    lda #$2E
    jsl $C01F23
    lda #$25
    sta $1CB2
    rtl

cart_hits:                      ; (JSL at $C4:4289, each frame of a ride, X = the rider) SB5's: who is within 8 pixels of it is
;                                 hit ($15A2 bit 6); on 3-2 every other frame (2 pixels a frame)
    phx
    lda $102F
    cmp #!STAGE
    bne +
    lda $0069
    lsr a
    bcs .out
+   lda $182A,x
    sta $B1
    lda $1872,x
    sta $B2
    stx $A1
    ldx #$17
.one:
    lda $15A2,x
    and #$84
    bne .next
    cpx $A1
    beq .next
    lda $182A,x
    clc
    adc #$08
    cmp $B1
    bcc .next
    lda $182A,x
    sec
    sbc #$08
    cmp $B1
    beq +
    bcs .next
+   lda $1872,x
    clc
    adc #$08
    cmp $B2
    bcc .next
    lda $1872,x
    sec
    sbc #$08
    cmp $B2
    beq +
    bcs .next
+   cpx $1CBF
    bcs +
    lda $15A2,x
    bit #$04
    bne .next
+   lda $15A2,x
    ora #$40
    sta $15A2,x
.next:
    dex
    bpl .one
.out:
    plx
    rtl

cart_go:                        ; (JSL at $C5:5F7C: a ride starts)
    lda $102F
    cmp #$74
    beq +
    lda #$02
    xba
    lda #$5B
    jml $C00CED
+   jsl !AR_RIDE
    lda #$02
    xba
    lda #$23                    ; (SB5's Louie jump)
    jml $C00CED

cart_end:                       ; (JSL at $C5:6010: it is over)
    lda $102F
    cmp #$74
    beq +
    lda #$02
    xba
    lda #$5A
    jml $C00CED
+   jml !AR_STOP

cart_burn:                      ; (JSL at $C4:4219, X = the rider's cell, a soft block's ($1052 bit 5)) on 3-2 it burns as in a blast ($C5:441D:
;                                 its 5 pictures, then its item or the floor; C = all done here), else SB5's: gone at once, a puff
    lda $102F
    cmp #$74
    beq +
    cmp #!STAGE
    bne .stock
+   lda $1052,x
    and #$10                    ; (it burns already)
    beq +
    txa
    jsl $C5441D
+   sec
    rtl

.stock:
    txa
    jsl $C04352
    lda #$00
    sta $145A,x
    clc
    rtl

cart_roll:                      ; (JSL at $C5:5FE3, twice a cell of its way) SB5's rolling sound $59; 3-2's is cart_tick's
    lda $102F
    cmp #$74
    beq .no
    cmp #!STAGE
    beq .no
    lda #$02
    xba
    lda #$59
    jsl $C00CED
.no:
    rtl

cart_tick:                      ; (JSL at $C5:5DB8, every frame of a ride; X = its task, M/X 8-bit)
    lda $0CAF,x
    sta $0D4F,x
    lda $102F
    cmp #!STAGE
    beq +
    cmp #$74
    bne ++
    jml !AR_CART
++  rtl
+   phx
    lda $0CD7,x                 ; its way (1 right, 2 down, 3 left, 4 up)
    pha
    ldy $0CFF,x                 ; the rider
    ldx $17FA,y                 ; its object
    lda $055F,x
    cmp #!WRAPX
    bne .jump
    lda 1,s
    cmp #$02
    beq .down
    cmp #$04
    bne .jump
    lda $05BF,x                 ; up at row 0 (before SB5 looks for a rail over it) -> row 12
    cmp #!ROW0+5
    bcs .jump
    adc #192
    sta $05BF,x
    lda $16AA,y
    clc
    adc #$C0
    sta $16AA,y
    jmp .out
.down:
    lda $05BF,x                 ; down at row 12 -> row 0
    cmp #!ROW0+192
    bcc .jump
    sbc #192
    sta $05BF,x
    lda $16AA,y
    sec
    sbc #$C0
    sta $16AA,y
    bra .out
.jump:                          ; over the lava: 80 pixels (40 frames), up to 32 high (Unity's stage32JumpHeightTiles 2)
    lda $05BF,x
    cmp #!JUMPY
    bne .ground
    lda $055F,x
    sec
    sbc #!JUMPX
    cmp #81
    bcs .ground
    txy
    tax
    lda.l jumpt,x
    sta $0680,y
    lda $0069                   ; (Unity's: no rolling sound in the air, at once on the rails again)
    sec
    sbc #!ROLLT
    sta.l !RO
    cpx #$02
    beq .from
    cpx #78
    bne .out
    lda 1,s
    cmp #$03
    beq .sound
    bra .out
.from:
    lda 1,s
    cmp #$01
    bne .out
.sound:
    lda #$02
    xba
    lda #$23                    ; (SB5's Louie jump)
    jsl $C00CED
    sep #$30
    bra .out
.ground:
    lda $0680,x
    beq +
    stz $0680,x
+   lda $0069                   ; the rolling sound ($59, one request = ROLL_REPS strokes of it, portal_sfx.py): asked again before its
    sec                         ; end, a request each !ROLLT frames (each waits for the busy driver: ~1/4 of a frame with 4 players)
    sbc.l !RO
    cmp #!ROLLT
    bcc .out
    lda $0069
    sta.l !RO
    lda #$02
    xba
    lda #$59
    jsl $C00CED
    sep #$30
.out:
    pla
    plx
    rtl
jumpt:
    db !JUMPT
rails:
    db !RAILS
    db $FF

; ---- the volcanoes' flame leaps (Unity's Stage32VulcanFlameLeap: no hit, only seen): one at a time, (4, 8) - (6, 6) or (12, 6) -
; (12, 8), either way, 4 flames 0.1 s apart, 1.2 s each, the next 0.5-4.8 s after it. leap_oam draws them from a table
; (world3.leap_table: per way and frame [x, y, tile, flips | size bit]); SB5's leap object (kind $0C), made once and never drawn,
; keeps their tiles and colors loaded
w3s_leap:
    sep #$30
    lda.l $7E1031
    cmp #!STAGE
    beq +
    jsl $C021CE
    rtl
+   phx
    lda.l !LK
    bne .ready
    lda #$18
    sta $1995
    lda #$0C
    jsl $C2267D
    sep #$30
    bcs .out                    ; (no room: again next frame)
    tax
    lda $199A,x
    tay
    inc a
    sta.l !LK
    dec $1997                   ; SB5's leap over ($C2:27D6), its object ours
    lda #$80
    sta $19CA,x
    lda #$18
    sta $19B2,x
    lda #$00
    sta $049F,y
    lda #$FF                    ; (its picture for ever)
    sta $07A0,y
    bra .out
.ready:
    lda.l !LN
    beq .wait
    inc a
    sta.l !LN
    cmp #!LEAPN+18+1
    bcc .out
    lda #$00
    sta.l !LN
    jsl $C01DC4
    sep #$30
    sta.l !LQ
    lda #$00
    sta.l !LQ+1
    rep #$20
    lda.l !LQ
    clc
    adc.w #30
    sta.l !LT
    sep #$20
    bra .out
.wait:
    rep #$20
    lda.l !LT
    dec a
    sta.l !LT
    sep #$20
    bne .out
    jsl $C01DC4
    sep #$30
    and #$03
    sta.l !LW
    lda #$01
    sta.l !LN
.out:
    plx
    rtl

leap_oam:                       ; (after SB5's OAM builder; M/X 8-bit) the flames' entries, after the last one used
    lda.l !LN
    bne +
    rts
+   phb
    lda #$7E
    pha
    plb
    lda.l !LK
    dec a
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
    sta $C3                     ; their first tile, colors
    lda.l !LW                   ; its way's table
    and.w #$0003
    xba
    asl a
    asl a                       ; x 1024
    sta $B5
    sep #$20
    lda #$04
    sta $A7
    lda.l !LN
    dec a
    sta $B1
    stz $B2
.flame:
    lda $57
    beq .done
    lda $B1
    cmp #!LEAPN
    bcs .next                   ; (over)
    lda #$80
    sec
    sbc $57
    dec $57
    sta $B3                     ; the entry
    stz $B4
    rep #$30
    lda $B3
    asl a
    asl a
    tay
    lda $B1
    asl a
    asl a
    adc $B5
    tax
    lda.l leapt,x
    sta.w $08BF,y
    lda.l leapt+2,x
    and.w #$C0FF
    adc $C3
    sta.w $08C1,y
    sep #$20
    lda.l leapt+3,x
    and #$01                    ; its size
    sep #$10
    asl a
    sta $AE
    lda $B3
    lsr a
    lsr a
    tay
    lda $B3
    and #$03
    tax
    lda.l .mask,x
    and.w $0ABF,y
    sta.w $0ABF,y
    lda $AE
    beq .next
    lda.l .big,x
    ora.w $0ABF,y
    sta.w $0ABF,y
.next:
    lda $B1
    sec
    sbc #6
    bcc .done                   ; (the next flames: not yet)
    sta $B1
    dec $A7
    bne .flame
.done:
    plb
    rts
.mask:
    db $FC,$F3,$CF,$3F
.big:
    db $02,$08,$20,$80
leapt:
    incbin "!LEAPT"
endif

if !KIND == 0
; ---- the rain (NMI; DB a bank with the PPU's registers) ----
w3s_rain:
    php
    sep #$30
    lda.l !RN
    beq .next
    lda.l $7E1031
    cmp #!STAGE
    bne .stop
    lda.l $7E0300               ; (INIDISP's shadow)
    bmi .stop
    lda.l !RN
    cmp #$01
    beq .first
    cmp #$03                    ; (the pause's frames too, once its menu is drawn: that needs the whole VBlank)
    beq .first
    cmp #$04
    beq .first
    cmp #$05
    beq +
    lda.l $7E1D1D
    bne .first
+   jsr sea
.first:
    lda.l $7E1D1D
    bne .pause
    lda.l !RN
    cmp #$01
    beq .tiles
    lda.l $7E0AEE               ; the fight on: every word, else those off the start's text
    and #$7F
    beq +
    lda #$00
    bra ++
+   lda #$01
++  jsr rain
    jsl !WNMI                   ; the seats' wakes (asm/w3water.asm), over it
    lda #$02
    bra .set
.stop:
    jsl !WOFF
    lda #$00
.set:
    sta.l !RN
.next:
    plp
    jml !RNEXT
.tiles:
    rep #$20
    lda.w #$1801
    sta $4300
    lda.w #!RCHR
    sta $4302
    lda.w #!RCHRN
    sta $4305
    lda.w #!RCHRV
    sta $2116
    sep #$20
    lda #!RBANK
    sta $4304
    lda #$80
    sta $2115
    lda #$01
    sta $420B
    rep #$20                    ; the wakes' (asm/w3water.asm: BG1)
    lda.w #!WCHR
    sta $4302
    lda.w #!WCHRN
    sta $4305
    lda.w #!WCHRV
    sta $2116
    sep #$20
    lda #!WCBANK
    sta $4304
    lda #$01
    sta $420B
    lda #$02
    bra .set
.pause:
    lda.l !RN
    cmp #$02
    bne .next
    rep #$20                    ; PAUSE!'s rows blank before SB5's VRAM queue (after this) writes it; the menu writes the
    lda.w #$4000+32*14+4          ; panel's others but 3 (w3s_rainp: this VBlank has no time left); round the panel the
    jsr blank                   ; paused rain takes its own drops away
    lda.w #$4000+32*15+4
    jsr blank
    sep #$20
    lda #$03
    bra .set

blank:                          ; (M 16-bit, kept) BG3 map from A: word 0 (tile 0), 24 times
    sta $2116
    lda.w #$1809                ; (fixed source)
    sta $4300
    lda.w #rzero
    sta $4302
    lda.w #$0030
    sta $4305
    sep #$20
    lda.b #rzero>>16
    sta $4304
    lda #$80
    sta $2115
    lda #$01
    sta $420B
    rep #$20
    rts

w3s_rainp:                      ; (JSL from asm/pause.asm pause_nmi, the menu's rows sent; M/X 8-bit) the paused rain
    lda.l !RN
    cmp #$03
    bcc +
    lda.l $7E1031
    cmp #!STAGE
    bne +
    lda $4212                   ; (no VBlank left: next NMI)
    bpl +
    lda.l !RN
    cmp #$05
    bcs ++
    inc a
    sta.l !RN
    cmp #$04                    ; (the menu's first NMI: it ends at line ~255 without us)
    beq +
    rep #$20
    lda.w #$4000+32*10+4        ; the panel's rows the menu does not write, inside its sides
    jsr blank
    lda.w #$4000+32*13+4
    jsr blank
    lda.w #$4000+32*16+4
    jsr blank
    sep #$20
    bra +
++
    lda #$02
    jsr rain
+   rtl

; the field's water (sb1_stages' animation 0, hold 0 in stage_anim's table): 8 frames a picture, each sent straight from
; ROM in 4 parts, one a frame; by the NMI, so it moves on while the stage is paused
sea:                            ; (M/X 8-bit)
    lda.l !WC
    inc a
    cmp #!WPASS
    bcc +
    lda #$00
+   sta.l !WC
    and #$07
    cmp #$04
    bcs .out
    asl a
    tay                         ; Y = part x 2
    lda.l !WC                   ; X = (picture x 4 + part) x 2
    and #$F8
    sta.l !WC2
    tya
    ora.l !WC2
    tax
    lda #$80
    sta $2115
    lda #!WBANK
    sta $4304
    rep #$20
    lda.l wsrc,x
    sta $4302
    lda.w #$1801
    sta $4300
    tyx
    lda.l wvr,x
    sta $2116
    lda.l wsz,x
    sta $4305
    sep #$20
    lda #$01
    sta $420B
.out:
    rts
wsrc:
    dw !WSRC
wvr:
    dw !WVR
wsz:
    dw !WSZ

rain:                           ; (M/X 8-bit; leaves them 8-bit) A = !RS
    sta.l !RS
    lda #$80
    sta $2115
    lda #!RBANK
    sta $4304
    rep #$30
    lda.l !RF
    tax
    clc
    adc.w #10
    cmp.w #10*!RLOOP
    bcc +
    lda.w #$0000
+   sta.l !RF
    lda.w #$1604                ; A -> $2116, $2117, $2118, $2119
    sta $4300
    lda.l !RBANK<<16|!RTAB,x
    sta $4302
    lda.l !RBANK<<16|!RTAB+6,x
    tay                         ; Y = its ripples
    lda.l !RBANK<<16|!RTAB+10,x ; (their end: the next frame's entries)
    sta.l !RE
    lda.l !RS
    and.w #$00FF
    beq .all
    cmp.w #$0001
    beq .text
    lda.l !RBANK<<16|!RTAB+8,x
    sta.l !RE
    lda.l !RBANK<<16|!RTAB+2,x
    bra .send
.text:
    lda.l !RBANK<<16|!RTAB+4,x
    bra .send
.all:
    tya
.send:
    sec
    sbc.l !RBANK<<16|!RTAB,x
    beq +
    sta $4305
    sep #$20
    lda #$01
    sta $420B
    rep #$20
+   tyx
-   txa
    cmp.l !RE
    bcs +
    lda.l !RBANK<<16|$0004,x    ; its cell: free?
    tay
    lda $1052,y
    and.w #$00FF
    bne ++
    lda.l !RBANK<<16,x
    sta $2116
    lda.l !RBANK<<16|$0002,x
    sta $2118
++  txa
    clc
    adc.w #6
    tax
    bra -
+   sep #$30
    rts

rzero:
    db $00
endif

if !KIND == 2
incsrc "w3gim.asm"              ; 3-3 on: their gimmicks (gim_start, gim_oam, per !STAGE)
endif

roof:                           ; [cell, roof metatile] ... $FF: drawn on BG1 when the map is in
    db !ROOF
    db $FF
after:                          ; then the cells whose roof changes when the room opens (0: none any more)
    db !AFTER
    db $FF
roofmap:                        ; by cell: its roof metatile (0 none), before / after the room opens
    db !ROOFMAP
roofmap2:
    db !ROOFMAP2
quadt:                          ; by cell: its quadrants keeping the roof over a flame, before (bits 0-3) / after the room opens
    db !QUADS
ladder:
    db !LADDER
    db $FF

print "SYM w3s_start ", hex(w3s_start)
print "SYM w3s_rain ", hex(w3s_rain)
print "SYM w3s_rainp ", hex(w3s_rainp)
print "SYM w3s_open ", hex(w3s_open)
print "SYM w3s_oam ", hex(w3s_oam)
print "SYM w3s_none ", hex(w3s_none)
print "SYM w3s_dense ", hex(w3s_dense)
print "SYM w3s_flame ", hex(w3s_flame)
if !KIND
print "SYM w3s_heat ", hex(w3s_heat)
endif
if !KIND == 2
if !PUSH
print "SYM gim_pads ", hex(gim_pads)
print "SYM gim_old ", hex(gim_old)
endif
endif
if !KIND == 1
print "SYM cart_obj ", hex(cart_obj)
print "SYM cart_tick ", hex(cart_tick)
print "SYM cart_roll ", hex(cart_roll)
print "SYM cart_hits ", hex(cart_hits)
print "SYM cart_burn ", hex(cart_burn)
print "SYM cart_go ", hex(cart_go)
print "SYM cart_end ", hex(cart_end)
endif
print "SYM end ", hex(end)
end:
