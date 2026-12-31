; SB1 enemies with their own routines (tools/sb6/features/sb1_enemies.py). SB1 3-6's chameleons (1-3)
; are asm/chameleon.asm.

asar 1.90
hirom
org !ORG

macro c3(addr)            ; JSR to a bank $C3 routine ending in RTS: it returns to the RTL at $C3:4B7A
    phk
    per ?back-1
    pea $4B79
    jml <addr>
?back:
endmacro

; ---------------------------------------------------------------------------
; World 1's 1-7 boss = SB1 2-8's clown mask, run by SB1's own rules and tables
; (SB1 $C7:3CDA-$C7:4129, docs/ROM_MAP.md "SB1 2-8's clown"). SB1 coordinates
; -> SB5's: x - 16, y as they are (the face's center = SB1 obj y - 32).
;   intro: players held (world1's intro_pads reads !CHOLD) and turned up, !CWAIT frames, the field
;     darkens step by step (SB1 subtracts its BG2 on the subscreen: field - (20, 22, 10), with a hole
;     around the face; here the fixed color on BG1 / BG3 / the backdrop outside an HDMA window, the
;     players' OBJ palettes dimmed alike), 128 frames, the face appears in its light (SB1 animation
;     $3A58, the eye glint), lights back on.
;   fight (SB1 $3DBC): it accelerates toward the nearest live player, 1/256 px a frame per frame on
;     each axis up to 1/4 px a frame (doubled while it cries, state $0C), over everything, the center
;     kept in x 47-192, y 48-160; a flame on one of the 5 x 5 cells around its center is a hit (!CHP
;     hits; SB1: 18), a player within 16 px of its center dies. Hit (SB1 $3EF1): !HITT = 96 frames stunned
;     (no move, as SB1; hit while it cries and runs, state $0C: picture D, the hurt face, meanwhile),
;     !INVT = 192 frames no flame counts (twice SB1's), blinking with its white silhouette 4 frames in 8
;     meanwhile, 8 shots out in 8 directions (SB1 $C7:412A:
;     15/16 px a frame straight, 10/16 diagonal; a player within 8 px dies; gone off the screen), and
;     its expression goes on by SB1's state tables ($C7:425C animation, next, after a hit). Below half
;     its hits it keeps SB1's red flash colors.
;   death (SB1 $3FF8): players held, 385 frames of white flashes with an explosion every 4 frames 0-63
;     px around it (SB1 $C6:31D7), then it sinks into the floor ($3BF9, every frame shown); the body is
;     not killed (no SB5 enemy death, no door): SB5's stage end as after 1-6 (clown_win: win pose,
;     music) and !CEND frames later the next stage !CNEXT.
; Drawn on BG2 below the HUD (SB5's stage IRQ $C0:F08D sets BG2's map $0369
; at line 21, TM $030F and the scroll $031B / $0321 at line 23): two buffers,
; tiles $340-$37F (VRAM $3400, BG1's unused lower screen) + map $4800 and
; tiles $380-$3BF (VRAM $3800: the upper screen of BG2's HUD map, whose rows
; above line 21 come from its lower screen $3C00, the HUD's) + map $4C00; a new picture goes into the buffer not shown through SB5's VRAM
; queue ($7E:8000, write $0357 / read $0355) and is shown once the NMI sent
; it (an alternation between two pictures costs nothing after that). Picture
; table at !CTAB (features/sb1_enemies.py clown_bg): per picture its left
; half, decoded by loadpic (the right one is its mirror); !CPAL: BG palettes !CPAL1 / !CPAL2 colors 1-15, normal
; then red. Its body is an enemy (type !CLOWN_TYPE) with an empty picture
; placed on the center (SB5's cell bit, its death and the stage's exit); its
; OBJ tiles and palette are the shots' and explosions', drawn by clown_oam
; (OAM slots 104-127, after SB5's builder). clown_start (JSL, world1's op 5)
; sets it up and starts clown_task (BG2 on / off, stage over).
!CB    = $7FE000
!CPH   = !CB+$00          ; phase: 0 wait, 1 dark, 2 appears, 3 fight, 4 hit, 5 dying, 6 sinking, 7 sunk,
                          ; 9 gone (clown_task: the stage's end)
!CTIM  = !CB+$01          ; frames left (word)
!CST   = !CB+$03          ; SB1 state ($31: 0, 4 ... $34)
!CAP   = !CB+$04          ; animation entry (word, this bank)
!CAF   = !CB+$06          ; its frames left
!CWANT = !CB+$07          ; picture to show (0-22)
!CHITS = !CB+$08          ; hits left
!CXP   = !CB+$0A          ; center x, y (words: pixel . 1/256)
!CYP   = !CB+$0C
!CVX   = !CB+$0E          ; speeds (1/256 px a frame)
!CVY   = !CB+$10
!CSHOW = !CB+$12          ; BG2 buffer shown (0 / 1)
!CPIC  = !CB+$13          ; picture in buffer 0 / 1 ($FF none)
!CPEND = !CB+$15          ; buffer + 1 being sent (0 none)
!CQEND = !CB+$16          ; the queue's write pointer after its entries (word)
!CFL   = !CB+$18          ; colors in CGRAM: 0 normal, 1 red
!CHOLD = !CB+$19          ; $A5: players' pads held (asm/world1.asm intro_pads)
!CVIS  = !CB+$1A          ; BG2 on
!CKILL = !CB+$1B          ; $A5: clown_hit lets SB5 kill the body
!CTB   = !CB+$1C          ; the body's OBJ tile base ($073F, word)
!CSL   = !CB+$1E          ; its palette slot ($06DF)
!CON   = !CB+$1F          ; $A5: clown_oam draws
!CT0   = !CB+$20          ; scratch words
!CT1   = !CB+$22
!CT2   = !CB+$24
!CT3   = !CB+$26
!CKM   = !CB+$28          ; seats to kill this frame (bits)
!CRAD  = !CB+$29          ; touch: distance, x, y
!CTX   = !CB+$2A
!CTY   = !CB+$2B
!CEXT  = !CB+$2C          ; dying: frames (explosion every 4, sound every 16)
!CACT  = !CB+$2D          ; the body's actor
!CQV   = !CB+$32          ; queue: VRAM, bytes left (words)
!CQL   = !CB+$34
!CQN   = !CB+$36          ; (dimpal: scratch)
!CMAP  = $7FE500          ; loadpic: the left half's 8 x 15 map words
!CMR   = $7FE5F0          ;   its row (bytes in !CMAP), cell, row list, cell list, tiles so far, queue entry, its
!CMC   = $7FE5F2          ;   end (words)
!CML   = $7FE5F4
!CMP   = $7FE5F6
!CMS   = $7FE5F8
!CMH   = $7FE5FA
!CMX   = $7FE5FC
!SHX   = !CB+$40          ; 8 shots: x, y (words, pixel . 1/256), speeds
!SHY   = !CB+$50
!SHVX  = !CB+$60
!SHVY  = !CB+$70
!SHA   = !CB+$80          ; 0 none, else animation step + 1 (1-8)
!EXX   = !CB+$88          ; 4 explosions: x, y (words), age (0 none, 1-13)
!EXY   = !CB+$90
!EXA   = !CB+$98
!OX    = !CB+$A0          ; clown_oam: screen x, y, field x, y, tile, flips, OAM offset, name, index
!OY    = !CB+$A2
!OFX   = !CB+$A4
!OFY   = !CB+$A6
!OTL   = !CB+$A8
!OFL   = !CB+$AA
!OSL   = !CB+$AC
!ONM   = !CB+$AE
!OI    = !CB+$B0
!CWH   = !CB+$2E          ; 1: the white silhouette of the picture is shown (blink after a hit)
!HITT  = 96                ; frames stunned after a hit (SB1's)
!INVT  = 192               ; frames invulnerable after a hit, blinking (twice SB1's stun)
!CINV  = !CB+$3C          ; invulnerable frames left (inv_tick)
!CHURT = !CB+$3D          ; 1: hit while running (state $0C): the stun shows picture D
!PIC_D = 3                ; picture D, the hurt face (sb1_2-8_clown_frames.png column 3)
!CSHW  = !CB+$2F          ; picture pic_tick shows (!CWANT or its white one)
!CFUP  = !CB+$38          ; seats turned up by world1's start_up (!CLOWNHOLD + $1F there)
!CDL   = !CB+$39          ; darkness: level now, level wanted (0-!CDMAX), 1 = on
!CDT   = !CB+$3A
!CDON  = !CB+$3B
!CDSV  = !CB+$B2          ; saved $0308, $0313, $0314, $0315-$0317 (6 bytes)
!CSAVE = $7FE100          ; CGRAM OBJ palettes while dark (256 bytes)
!CHT   = $7FE200          ; HDMA table of window 1 (the light around the clown)
!CDIM  = $7FE400          ; the OBJ palettes as dimmed (256 bytes): a color SB5 rewrote is taken as new
!CWAIT = 180              ; frames from the stage's start to the dark (SB1: 224 from its creation)
!CHP   = 8                ; hits (SB1: 18)
!CEND  = 450              ; frames from the end of the sinking to the next stage (SB5's boss victory: 433)
!CDMAX = 24               ; darkness steps (SB1: about 24 frames down, 8 up)
!CRX   = 44               ; the light: half width / height around the face's center
!CRY   = 52
!CHUDL = 24               ; screen lines of the HUD (no darkness; features/hud.py: HUD lines 0-22 on lines 1-23)
!CTABL = 8                ; then lines of the HUD's lives tab: window = its columns (hud.TAB_X, TAB_W)
!CTOP  = (!CHUDL+!CTABL)    ; first line the field may be dark
!CKIND = !CB+$3E          ; 0 the clown (1-7), 1 the Sun Mask (2-7: sun_*)
!COXV  = !CB+$D8          ; the picture's point placed on the center (words: the clown's !COX / !COY, the sun's)
!COYV  = !CB+$DA
!OPRI  = !CB+$D5          ; spr: OAM priority bits ($30; the sun's eyes $20: behind its face, over the field)
!SATK  = !CB+$B8          ; the Sun Mask (sun_*): frames to its next wink / kiss (word)
!SNXT  = !CB+$BA          ;   1: a kiss next
!SPOSE = !CB+$BB          ;   frames its wink / kiss face stays (it stands still)
!SANG  = !CB+$BC          ;   angry: frames left (word)
!SDIR  = !CB+$BE          ;   its eyes' direction (0 right, counterclockwise)
!SEYE  = !CB+$BF          ;   1: its hurt eyes
!HX    = !CB+$C0          ;   its heart: x, y (words, pixel . 1/256), 0 none / 1 flying / 2-17 breaking, life (word)
!HY    = !CB+$C2
!HA    = !CB+$C4
!HT    = !CB+$C6
!SAF   = !CB+$C8          ;   angry: animation frames
!SAST  = !CB+$E0          ;   angry: state (0 still, 1 circle, 2 chase, 3 still), its frames left (word), the chase's
!SAT   = !CB+$E1          ;   way (word, 1/256 of a turn . 1/256), frames to its next aim, the angle wanted, its target
!SAAN  = !CB+$E3          ;   seat, the circle's center x / y (px words), how far round (word), its start angle, the
!SART  = !CB+$E5          ;   target's distance, scratch
!SADS  = !CB+$E6
!SATG  = !CB+$E7
!SACX  = !CB+$E8
!SACY  = !CB+$EA
!SATH  = !CB+$EC
!SAA0  = !CB+$EE
!SADI  = !CB+$EF
!SATMP = !CB+$F0
!SBK   = !CB+$F1          ;   intro: frames its closed face (the blink) was on the screen
!SBC   = !CB+$F2          ;   frames to its next look for bombs it touches (0-2)
!SROT  = !CB+$F3          ;   NMIs left with OBJ priority rotation from its OAM entries (sun_nmi)
!SAPP  = !CB+$F4          ;   1 = sun_nmi sets the next two with the OAM it sends
!SSC   = !CB+$F5          ;   BG2SC ($0369) for its face's buffer on the screen
!SVIS  = !CB+$F6          ;   BG2 on ($030F bit 1)
!VST   = !CB+$E0          ; 3-8's Freezer Venus (!CKIND = 2, v_*; the angry Sun Mask's bytes): 0 flying, 1 casting, 2 after its attack
!VAT   = !CB+$E3          ;   attack index: tornado, ice, invocations
!VDOLL = !CB+$E4          ; invocation volley active
!VDAGE = !CB+$E5          ; walk then jump then charge
!VHARD = !CB+$E6          ; L+R held during the entrance (world1 intro_pads)
!VQUEEN = !CB+$E7         ; second form, below half HP on Hard
!VDX   = !CB+$E8          ;   where it flies (x, y words: pixel . 1/256)
!VDY   = !CB+$EA
!VFRAD = !CB+$F7          ; flames: half the side of the square looked at (0 = $20, the clown's and the Sun Mask's)
!VSDA  = !CB+$F8          ; the Sun Mask's / Freezer Venus's pictures: their data (word in bank !VSDB)
!VSDB  = !CB+$FA
!VFOFF = !CB+$FB          ; flames, touch: px above the center (3-8's Freezer Venus floats !VBODY px over its shadow)
!SJW   = !CB+$CA          ;   hidden: frames since sun_start (word; its descent waits for the start jingle's end)
!MSTEP = !CB+$CC          ;   its end: the Magnet Bomber's death step, frames left of it, picture ($FF none), 1 = on
!MFR   = !CB+$CD
!MPIC  = !CB+$CE
!MON   = !CB+$CF
!SWIN  = !CB+$D0          ;   1: HDMA 7 window 1 hides BG2 where its face would wrap (coming down); saved $0306, $0311
!SWSV  = !CB+$D1
!CBUF0 = $3400            ; VRAM: buffer tiles, maps (BG2SC values), first tile
!CBUF1 = $3800
!CSC0  = $48
!CSC1  = $4C
!CHUDSC = $3A

clown_start:
    php
    rep #$30
    lda.w #$0000
    ldx.w #$00FE
-   sta.l !CB,x
    dex
    dex
    bpl -
    sep #$30
    lda #$FF
    sta.l !CPIC
    sta.l !CPIC+1
    lda #!CHP
    jsl !MD_MASK                ; (HARD: more)
    sta.l !CHITS
    lda #!CWAIT
    sta.l !CTIM
    lda #$78                    ; SB1's start: obj ($88, $5E)
    sta.l !CXP+1
    lda #$3E
    sta.l !CYP+1
    lda #$A5
    sta.l !CHOLD
    sta.l !CON
    lda #!CSC0
    sta.l $7E0369
    rep #$30
    lda.w #!COX
    sta.l !COXV
    lda.w #!COY
    sta.l !COYV
    ldx.w #$4800                ; both maps blank
    ldy.w #$1000
    jsr qzero
    sep #$30
    jsl $C020A1
    dl clown_task
    db $60                      ; skipped ($C020A1 returns past the dl)
    plp
    rtl

clown_task:
    php
    sep #$30
    lda.l $7E1031
    cmp #!CSTAGE
    beq +
    cmp #!SSTAGE
    beq +
    cmp #!VSTAGE
    beq +
    jsl clown_stop
    jsl $C021CE                 ; stage over: end the task
    plp
    rtl
+   lda.l !CPH
    cmp #$09
    bne .shown
    rep #$20                    ; the clown is gone: as SB1 (128 frames, then the next stage); SB5's clear
    lda.l !CTIM                 ; task does not run in this boss stage ($C5:3A2D: flag 6 of $7E:2900)
    dec a
    sta.l !CTIM
    sep #$20
    bne .shown
    lda.l $7E1D1E               ; what op 0F does ($C2:0C20; as world1's exit_task)
    and #$04
    bne .shown
    lda.l $7E1031
    cmp #!VSTAGE
    bne +
    lda #!VNEXT                 ; 3-8: the credits (mode 7, asm/credits.asm)
    bra ++
+   cmp #!SSTAGE
    beq +
    lda #!CNEXT
    bra ++
+   jsl !W3ENTER                ; 2-7: World 3 open, the world map on the World 3 Hall (asm/world3.asm w3_enter: A = 3)
++  sta.l $7E1031
    lda #$04
    sta.l $7E1D1E
.shown:
    lda.l !CKIND                ; (the sun: sun_nmi sets BG2 on / off with its eyes' OAM)
    bne .own
    lda.l !CVIS
    beq .hide
    lda.l $7E030F
    ora #$02
    bra +
.hide:
    lda.l $7E030F
    and #$FD
+   sta.l $7E030F
.own:
    plp
    rtl

; stage over: BG2 back to the HUD's background
clown_stop:
    php
    sep #$20
    jsr dark_off
    sep #$20
    lda #!CHUDSC                ; BG2's HUD map back; BG2 stays off on the field while the stage fades
    sta.l $7E0369               ; out (its upper screen $3800 holds buffer 1's tiles: garbage on the
    lda #$00                    ; screen); the next stage sets TM ($030F) itself
    sta.l !CON
    sta.l !CHOLD
    sta.l !CKILL
    plp
    rtl

; flame test of the body (world1's knight_hit, X = actor, Y = its cell): only when the clown is over
clown_hit:
    lda.l !CKILL
    cmp #$A5
    beq +
    clc
    rtl
+   sec
    rtl

; SB5's boss music (id $0F: set $35 + song $0E) through the sound API, as SB5's scripts load it (op 42,
; its hooks): $C5:02AB's sound $22 is then its command 3, SB5's boss victory ("major victory"); the
; stage's SB1 list has only ZONE1's jingles (no room for this one's 15 KB of samples). ~1 s of upload, at
; the stage's end (nothing moves); its command 1 is replaced by the victory a frame later. M/X 8-bit.
victory_load:
    php
    phb
    phd
    pea $0000
    pld
    sep #$30
    phx
    phy
    lda #$00
    xba
    lda #$0F
    jsl $C00CED
    sep #$30
    ply
    plx
    pld
    plb
    plp
    rts

; ---- the body's actor routine (X = actor, Y = object, M/X 8-bit, DB = $80) ----
clown:
    lda $073F,y
    sta.l !CTB
    lda $0740,y
    sta.l !CTB+1
    lda $06DF,y
    sta.l !CSL
    txa
    sta.l !CACT
    lda.l !CKIND
    beq +
    jmp sun_body
+   jsr dark_tick
    lda.l !CPH
    cmp #$08
    bcc +
    rtl                         ; gone: the body stays, invisible and harmless, until the stage ends
+   lda #$00
    sta.l !CKM
    lda.l !CPH
    asl a
    tax
    jsr (.phases,x)
    jsr shots
    jsr booms
    lda.l !CKM
    beq +
    jsr killseats
+   jsr place
    jsr pic_tick
    rtl
.phases:
    dw ph_wait, ph_dark, ph_appear, ph_fight, ph_hit, ph_dying, ph_sink, ph_sunk

; the end (the clown sunk): no SB5 death for the body (its sound, its burst; SB5's clear and the door
; never come: $1D50 keeps it); SB5's stage end as after 1-6's Golden Bomber (players' win pose, win
; music), the next stage !CEND frames later (clown_task)
clown_win:
    sep #$30
    jml $C502AB                 ; sets $1D1E bit 0, type 0A script, sound $22; ends this task

ph_wait:
    jsr tick
    bne +
    jsr dark_on
    lda #128
    sta.l !CTIM
    lda #$01
    sta.l !CPH
+   rts

ph_dark:
    jsr tick
    bne +
    lda #$01                    ; the light around the face (SB1: a hole in its BG2 darkness)
    jsr hdma_build
    lda #$01
    sta.l !CVIS
    lda #$04
    jsr anim_set
    lda #$02
    sta.l !CPH
+   rts

ph_appear:
    jsr anim_step
    bcc +
    lda #$00                    ; lights back on, step by step (dark_tick)
    sta.l !CDT
    lda #$00
    sta.l !CHOLD
    lda #$24
    jsr anim_set
    lda #$03
    sta.l !CPH
+   rts

ph_fight:
    jsr chase
    jsr inv_tick
    lda.l !CINV                 ; invulnerable after a hit: no flame counts
    bne +
    jsr flames
    bcs .hit
+   jsr touch_boss
    jsr anim_step
    bcc .rts
    lda.l !CST
    cmp #$0C
    bne +
    jsr stop
+   lda.l !CST
    lsr a
    lsr a
    tax
    lda.l st_next,x
    jsr anim_set
.rts:
    rts
.hit:
    lda.l !CHITS
    dec a
    sta.l !CHITS
    beq .death
    jsr hp_pal
    lda #!HITT                  ; stunned (ph_hit), then fighting again, invulnerable and blinking until !INVT
    sta.l !CTIM
    lda #$00
    sta.l !CTIM+1
    lda #!INVT
    sta.l !CINV
    lda #$00
    sta.l !CHURT
    lda.l !CST
    cmp #$0C                    ; crying, running at twice the speed: stunned with the hurt face (D)
    bne +
    lda #$01
    sta.l !CHURT
+   lda.l !CST
    lsr a
    lsr a
    tax
    lda.l st_hit,x
    jsr anim_set
    jsr spawn_shots
    lda #$04
    sta.l !CPH
    rts
.death:
    jsr hp_pal
    lda #$A5
    sta.l !CHOLD
    rep #$20
    lda.w #385
    sta.l !CTIM
    sep #$20
    lda #$00
    sta.l !CEXT
    lda #$20
    jsr anim_set
    lda #$05
    sta.l !CPH
    rts

; invulnerable frames (!CINV) after a hit: its white silhouette (SB1 flashed red: the owner wants white) 4 frames
; in 8 (the two pictures sit in the two BG2 buffers: a blink is a BG2SC swap); the last frame: the picture again
inv_tick:
    lda.l !CINV
    beq .rts
    dec a
    sta.l !CINV
    beq .off
    lsr a
    lsr a
    and #$01
.off:
    sta.l !CWH
.rts:
    rts

ph_hit:
    jsr inv_tick
    jsr touch_boss
    jsr anim_step
    lda.l !CHURT
    beq +
    lda #!PIC_D                 ; (its white silhouette blinks as N's: white_of)
    sta.l !CWANT
+   jsr tick
    bne +
    lda #$00
    sta.l !CHURT
    jsr stop
    lda.l !CST
    lsr a
    lsr a
    tax
    lda.l st_next,x
    jsr anim_set
    lda #$03
    sta.l !CPH
+   rts

ph_dying:
    jsr tick
    beq .sink
    jsr anim_step
    lda.l !CEXT
    inc a
    sta.l !CEXT
    and #$03
    bne +
    jsr spawn_boom
+   lda.l !CEXT
    and #$0F
    bne +
    jsr boom_sound
+   rts
.sink:
    lda #$34
    jsr anim_set
    jsr boom_sound
    lda #$06
    sta.l !CPH
    rts

ph_sink:
    lda.l !CPEND                ; each frame of the sinking stays until it was on the screen (a picture
    bne +                       ; takes a few frames through the VRAM queue: the last ones were skipped)
    lda.l !CSHOW
    tax
    lda.l !CPIC,x
    cmp.l !CWANT
    bne +
    jsr anim_step
    bcc +
    lda #$00
    sta.l !CVIS
    lda #$10
    sta.l !CTIM
    lda #$07
    sta.l !CPH
+   rts

ph_sunk:
    jsr tick
    bne +
    lda #$00                    ; nothing left on the screen
    ldx #$07
-   sta.l !SHA,x
    dex
    bpl -
    ldx #$03
-   sta.l !EXA,x
    dex
    bpl -
    sta.l !CON
    sta.l !CHOLD
    rep #$20                    ; a word: !CEND is over 255
    lda.w #!CEND
    sta.l !CTIM
    sep #$20
    lda #$09
    sta.l !CPH
    jsr victory_load            ; here, not in clown_win: an upload inside a task crashed (its stack)
    jsl $C020A1                 ; SB5's stage end in a task of its own
    dl clown_win
    db $60
+   rts

; !CTIM - 1 (word); Z = it reached 0 (M 8-bit)
tick:
    rep #$20
    lda.l !CTIM
    dec a
    sta.l !CTIM
    sep #$20
    rts

stop:
    rep #$20
    lda.w #$0000
    sta.l !CVX
    sta.l !CVY
    sep #$20
    rts

boom_sound:
    phx
    phy
    lda #$02                    ; group 2 id $0C: SB5's explosion
    xba
    lda #$0C
    jsl $C00CED
    sep #$30
    ply
    plx
    rts

; ---- SB1's expressions: state A ($31) -> its animation ----
anim_set:
    sta.l !CST
    lsr a
    tax
    rep #$20
    lda.l st_anim,x
    sta.l !CAP
    sep #$20
anim_load:
    phb
    phk
    plb
    rep #$30
    lda.l !CAP
    tax
    sep #$20
    lda.w $0000,x
    sta.l !CWANT
    lda.w $0001,x
    sta.l !CAF
    sep #$30
    plb
    rts

; one frame of the animation: C = it ended (then it starts again)
anim_step:
    lda.l !CAF
    dec a
    sta.l !CAF
    bne .go
    rep #$20
    lda.l !CAP
    clc
    adc.w #$0002
    sta.l !CAP
    sep #$20
    jsr anim_load
    lda.l !CWANT
    cmp #$FF
    bne .go
    lda.l !CST
    jsr anim_set
    sec
    rts
.go:
    clc
    rts

; SB1's tables ($C7:425C animation, $C7:425E next, $C7:428E after a hit), per state / 4; pictures: 0 N,
; 1 O (mouth open), 2 I (eye glint), 3 D, 4 E, 5 F (crying), 6 G, 7-10 white N, D, E, G, 11-22 sinking
st_anim:
    dw a_n, a_intro, a_def, a_f, a_g, a_nw, a_dw, a_ew, a_gw, a_no, a_n, a_n, a_n, a_sink
st_next:
    db $00, $04, $0C, $24, $00, $08, $08, $08, $10, $24, $14, $18, $00, $34
st_hit:
    db $00, $04, $2C, $2C, $00, $08, $08, $08, $10, $28, $14, $18, $00, $34
a_n:
    db 0, 255, $FF
a_intro:
    db 0, 16, 0, 6, 2, 6, 0, 4, 2, 4, 0, 4, 2, 4, 2, 6, 0, 6, 2, 10, 0, 44, $FF
a_def:
    db 3, 10, 4, 7, 5, 13, $FF
a_f:
    db 5, 128, $FF
a_g:
    db 6, 255, $FF
a_nw:
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db 0, 3, 7, 3
    db $FF
a_dw:
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db 3, 3, 8, 3
    db $FF
a_ew:
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db 4, 3, 9, 3
    db $FF
a_gw:
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db 6, 3, 10, 3
    db $FF
a_no:
    db 0, 28, 1, 22, $FF
a_sink:
    db 6, 13, 11, 4, 12, 4, 13, 3, 14, 3, 15, 2, 16, 2, 17, 2, 18, 2, 19, 2, 20, 2, 21, 2, 22, 1, $FF

; ---- SB1 $3DBC: toward the nearest live player ----
chase:
    jsr target
    cpy #$FF
    bne +
    rts
+   lda $182A,y
    clc
    adc #$08
    sta.l !CT0
    lda $1872,y
    clc
    adc #$08
    sta.l !CT0+1
    ldx #$00                    ; x: + when the player's x >= its own
    lda.l !CT0
    cmp.l !CXP+1
    jsr axis
    ldx #$02                    ; y: + when its own y < the player's
    lda.l !CYP+1
    cmp.l !CT0+1
    rol a
    eor #$01
    lsr a
    ; (falls through)

; one axis (X = 0 x, 2 y; C = toward +): speed +- 1 a frame up to +- $40 (doubled in state $0C), position
; kept in SB1's box
axis:
    rep #$20
    lda.w #$0001
    bcs +
    lda.w #$FFFF
+   sta.l !CT1
    bmi +
    lda.w #$0040
    bra ++
+   lda.w #$FFC0
++  jsl !MD_CLOWN_CAP               ; (hard bosses: 1.5 times)
    sta.l !CT2
    sep #$20
    lda.l !CST
    cmp #$0C
    rep #$20
    bne +
    lda.l !CT1
    asl a
    sta.l !CT1
    lda.l !CT2
    asl a
    sta.l !CT2
+   lda.l !CVX,x
    cmp.l !CT2
    beq +
    clc
    adc.l !CT1
    sta.l !CVX,x
+   clc
    adc.l !CXP,x
    cmp.l .lo,x
    bcs +
    lda.l .lo,x
    bra ++
+   cmp.l .hi,x
    bcc ++
    lda.l .hi,x
++  sta.l !CXP,x
    sep #$20
    rts
.lo:
    dw $2F00, $3000
.hi:
    dw $C000, $A000

; nearest live player (seats 0-3) -> Y, $FF = none
target:
    ldy #$FF
    lda #$FF
    sta.l !CT3+1
    ldx #$00
-   jsr alive
    bcc .next
    lda $182A,x
    clc
    adc #$08
    sec
    sbc.l !CXP+1
    bcs +
    eor #$FF
    inc a
+   sta.l !CT3
    lda $1872,x
    clc
    adc #$08
    sec
    sbc.l !CYP+1
    bcs +
    eor #$FF
    inc a
+   clc
    adc.l !CT3
    bcs .next
    cmp.l !CT3+1
    bcs .next
    sta.l !CT3+1
    txy
.next:
    inx
    cpx #$04
    bcc -
    rts

; seat X alive -> C (keeps X)
alive:
    lda $17FA,x                 ; a bomber object
    cmp #$60
    bcs .no
    phy
    tay
    lda $04FF,y
    ply
    cmp #$10
    bcc .no
    cmp #$1A
    bcs .no
    sec
    rts
.no:
    clc
    rts

; SB1 $C6:370B with $2020: a flame on a cell within 32 px of the center (5 x 5 cells) -> C
flames:
    lda.l !VFRAD                ; (3-8's Freezer Venus: its own cell, !VFR)
    bne +
    lda #$20
+   sta.l !CT3
    lda.l !CXP+1
    sec
    sbc.l !CT3
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT0
    lda.l !CXP+1
    clc
    adc.l !CT3
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT0+1
    lda.l !CYP+1
    sec
    sbc.l !VFOFF                ; (3-8: its body, above its shadow)
    sec
    sbc.l !CT3
    and #$F0
    sta.l !CT1
    lda.l !CYP+1
    sec
    sbc.l !VFOFF
    clc
    adc.l !CT3
    and #$F0
    sta.l !CT1+1
    ; Most checks span exactly five columns. Fold the five flags into
    ; one test per row, retaining the variable-width path for Venus.
    lda.l !CT0+1
    sec
    sbc.l !CT0
    cmp #$04
    bne .row
    lda.l !CT1
.wide:
    ora.l !CT0
    tax
    lda $1052,x
    ora $1053,x
    ora $1054,x
    ora $1055,x
    ora $1056,x
    bit #$04
    bne .hit
    txa
    and #$F0
    cmp.l !CT1+1
    beq .none
    clc
    adc #$10
    bra .wide
.row:
    lda.l !CT0
    sta.l !CT2
.col:
    lda.l !CT1
    ora.l !CT2
    tax
    lda $1052,x
    and #$04
    bne .hit
    lda.l !CT2
    cmp.l !CT0+1
    beq .down
    inc a
    sta.l !CT2
    bra .col
.down:
    lda.l !CT1
    cmp.l !CT1+1
    beq .none
    clc
    adc #$10
    sta.l !CT1
    bra .row
.none:
    clc
    rts
.hit:
    sec
    rts

; SB1 $C6:353D with $1010: a player within 16 px of the center
touch_boss:
    lda.l !CXP+1
    sta.l !CTX
    lda.l !CYP+1
    sta.l !CTY
    lda #$10
    sta.l !CRAD
    ; (falls through)

; live seats whose center is closer than !CRAD on both axes to (!CTX, !CTY) -> !CKM
touch:
    ldx #$00
-   lda $182A,x                 ; reject misses before looking up the seat object
    clc
    adc #$08
    sec
    sbc.l !CTX
    bcs +
    eor #$FF
    inc a
+   cmp.l !CRAD
    bcs .next
    lda $1872,x
    clc
    adc #$08
    sec
    sbc.l !CTY
    bcs +
    eor #$FF
    inc a
+   cmp.l !CRAD
    bcs .next
    jsr alive
    bcc .next
    lda.l !CKM
    ora.l bits,x
    sta.l !CKM
.next:
    inx
    cpx #$04
    bcc -
    rts
bits:
    db $01, $02, $04, $08

; SB5's contact test $C3:47C9 (seat distances in co-op's $0110 arrays: < 8 px kills) for the seats in !CKM
killseats:
    ldx #$03
-   lda.l !CKM
    and.l bits,x
    beq +
    lda #$00
    bra ++
+   lda #$FF
++  sta $0110,x
    sta $0114,x
    sta $0118,x
    sta $011C,x
    dex
    bpl -
    lda.l !CACT
    tax
    ldy $17FA,x
    %c3($C347C9)
    rts

; the body on the center (SB5's position, cell bit), BG2 scrolled so that the picture's (!COX, !COY) is there
place:
    lda.l !CACT
    tax
    lda.l !CXP+1
    sec
    sbc #$08
    sta $182A,x
    jsr cy_body
    sec
    sbc #$08
    sta $1872,x
    jsr cy_body
    and #$F0
    sta.l !CT0
    lda.l !CXP+1
    lsr a
    lsr a
    lsr a
    lsr a
    ora.l !CT0
    sta $16AA,x
    lda #$02
    sta $1632,x
    ldy $17FA,x
    %c3($C34CFC)                ; sprite position, the cell's enemy bit
    rep #$20
    lda.l !CXP
    xba
    and.w #$00FF
    sec
    sbc.l !COXV
    eor.w #$FFFF
    inc a
    clc
    adc $0319                   ; BG1 H scroll
    sta $031B
    lda.l !CYP
    xba
    and.w #$00FF
    cmp.w #$00C0                ; (the sun coming down: above the field)
    bcc +
    ora.w #$FF00
+   sec
    sbc.l !COYV
    eor.w #$FFFF
    inc a
    clc
    adc $031F                   ; BG1 V scroll
    sta $0321
    sep #$30
    rts

; the body's y: the center's, the field's top while the center is above it (the sun coming down)
cy_body:
    lda.l !CYP+1
    cmp #$C0
    bcc +
    lda #$10
+   rts

; ---- the pictures ----
; the wanted picture: shown from the buffer holding it, else sent into the other one (shown once sent)
pic_tick:
    lda.l !CWANT
    sta.l !CSHW
    lda.l !CINV                 ; invulnerable: SB1's own white flash after the stun (states $14 / $18: N and
    beq +                       ;   white N in turns) would add to the blink (white 9 frames in 14): its
    lda.l !CWANT                ;   pictures 7-10 show as N D E G, only the fixed blink below whitens
    cmp #7
    bcc +
    cmp #11
    bcs +
    tax
    lda.l normal_of-7,x
    sta.l !CWANT
    sta.l !CSHW
+   lda.l !CWH
    beq +
    lda.l !CWANT
    cmp #!CPICS
    bcs +
    tax
    lda.l white_of,x
    sta.l !CSHW
+   lda.l !CPEND
    beq .idle
    rep #$20
    lda.l $7E0357               ; bytes still queued
    sec
    sbc.l $7E0355
    and.w #$3FFF
    sta.l !CT0
    lda.l !CQEND
    sec
    sbc.l $7E0355
    and.w #$3FFF
    beq .sent
    cmp.l !CT0
    bcc .wait
    beq .wait
.sent:
    sep #$30
    lda.l !CPEND
    dec a
    tax
    lda #$00
    sta.l !CPEND
    lda.l !CSHW
    cmp.l !CPIC,x
    bne .idle
    txa
    sta.l !CSHOW
    jsr setsc
    rts
.wait:
    sep #$30
    rts
.idle:
    lda.l !CKIND                ; the sun: no new upload until sun_nmi has shown the last buffer switch (the
    beq +                       ; hidden buffer would still be on the screen)
    lda.l !SAPP
    bne .rts
+   lda.l !CSHOW
    tax
    lda.l !CSHW
    cmp #!CPICS
    bcs .rts
    cmp.l !CPIC,x
    beq .rts
    txa
    eor #$01
    tax
    lda.l !CSHW
    cmp.l !CPIC,x
    bne .load
    txa
    sta.l !CSHOW
    jsr setsc
.rts:
    rts
.load:
    sta.l !CPIC,x
    txa
    inc a
    sta.l !CPEND
    dec a
    sta.l !CT3
    jsr loadpic
    rts

setsc:
    lda.l !CKIND                ; the sun: sun_oam sets it, with its eyes and BG2 on / off, at one place of the frame
    beq setsc_now
    rts
setsc_now:
    lda.l !CSHOW
    beq +
    lda #!CSC1
    bra ++
+   lda #!CSC0
++  sta.l $7E0369
    rts

; picture !CSHW into buffer !CT3: its left half's tiles decoded straight into VRAM queue entries (8 tiles each),
; its 8 x 15 cells into !CMAP, then the map (the right half = the left one mirrored) with that buffer's tile
; numbers. Data: features/sb1_enemies.py clown_bg. Pictures !CSINK+ = face !CFACE n - !CSINK + 1 rows lower.
loadpic:
    lda.l !CKIND
    beq +
    jmp sun_loadpic
+   lda.l !CSHW
    cmp #!CSINK
    bcs +
    print "SYM clown_packets ", hex(pc())
    jsl $FFFFFF                 ; linked after the last large allocations
    rts
+   phb
    pea.w (!CBANK<<8)|!CBANK
    plb
    plb
    rep #$30
    ldy.w #0
    lda.l !CSHW
    and.w #$00FF
    cmp.w #!CSINK
    bcc +
    sbc.w #!CSINK-1
    tay
    lda.w #!CFLOOR*16
    sta.l !CQL
    lda.w #!CFACE
    bra ++
+   pha
    lda.w #240
    sta.l !CQL
    pla
++  asl a
    tax
    tya
    asl a
    asl a
    asl a
    asl a
    sta.l !CMR                  ; first map row (bytes)
    lda.l !CTAB,x
    sta.l !CML
    clc
    adc.w #15
    sta.l !CMP
    lda.w #0
    sta.l !CMS
    ldx.w #$00EE
-   sta.l !CMAP,x
    dex
    dex
    bpl -
    lda.l !CT3
    and.w #$00FF
    beq +
    lda.w #!CBUF1/16|(!CPAL1<<10)|$2000
    ldx.w #!CBUF1
    bra ++
+   lda.w #!CBUF0/16|(!CPAL1<<10)|$2000
    ldx.w #!CBUF0
++  sta.l !CT0
    txa
    sta.l !CQV
.row:
    lda.l !CMR
    cmp.l !CQL                  ; (the sinking ones end at the floor)
    bcc +
    jmp .sent
+   lda.l !CML
    tay
    inc a
    sta.l !CML
    lda.w $0000,y
    and.w #$00FF
    asl a
    clc
    adc.l !CMR
    sta.l !CMC
    lda.l !CMR
    clc
    adc.w #16
    sta.l !CMR
.cell:
    lda.l !CMC
    cmp.l !CMR
    bcs .row
    lda.l !CMP
    tay
    inc a
    inc a
    sta.l !CMP
    lda.w $0000,y
    sta.l !CT1
    xba
    lsr a
    lsr a
    lsr a
    and.w #$001E
    tax
    cpx.w #2*14
    bcs .ref
    phx
    lda.l !CMS                  ; a new tile
    and.w #$0007
    bne +
    jsr qopen
+   lda.l !CT1
    and.w #$07FF
    asl a
    asl a
    asl a
    clc
    adc.w #!CTILES
    tay
    plx
    jsr (decode,x)
    lda.l !CMX
    clc
    adc.w #32
    sta.l !CMX
    lda.l !CMS
    pha
    inc a
    sta.l !CMS
    and.w #$0007
    bne +
    jsr qclose
+   pla
    jsr cattr
    jsr cput
    jmp .cell
.ref:
    phx
    lda.l !CT1
    and.w #$007F
    cmp.w #$007F
    bne +
    lda.w #0
    bra ++
+   jsr cattr
++  plx
    cpx.w #2*15
    beq .fill
    jsr cput
    jmp .cell
.fill:
    jsr cput
    txa
    cmp.l !CMR
    bcc +
    jmp .row
+   lda.l !CMAP-2,x
    bra .fill
.sent:
    lda.l !CMS
    and.w #$0007
    beq +
    jsr qclose
+   lda.l !CT3
    and.w #$00FF
    beq +
    lda.w #$4C00
    bra ++
+   lda.w #$4800
++  sta.l !CQV
    jsr qmap
    plb
    lda.l $7E0357
    sta.l !CQEND
    sep #$30
    rts

; map word A into the cell !CMC; X = the next cell
cput:
    pha
    lda.l !CMC
    tax
    pla
    sta.l !CMAP,x
    inx
    inx
    txa
    sta.l !CMC
    rts

; tile number A -> its map word (the buffer's first tile, the palette of the cell word !CT1)
cattr:
    clc
    adc.l !CT0
    pha
    lda.l !CT1
    and.w #$0800
    beq +
    pla
    clc
    adc.w #(!CPAL2-!CPAL1)<<10
    rts
+   pla
    rts

; a VRAM queue entry opened at !CQV / closed (its bytes end at !CMX); M/X 16-bit
qopen:
    lda.l $7E0357
    tax
    sta.l !CMH
    lda.w #$0084
    sta.l $7E8000,x
    lda.l !CQV
    sta.l $7E8004,x
    txa
    clc
    adc.w #6
    sta.l !CMX
    rts
qclose:
    lda.l !CMH
    tax
    lda.l !CMX
    sec
    sbc.l !CMH
    sec
    sbc.w #6
    sta.l $7E8002,x
    lsr a
    clc
    adc.l !CQV
    sta.l !CQV
    lda.l !CMX
    and.w #$3FFF
    sta.l $7E0357
    rts

; a tile's 32 bytes from Y (this bank) to $7E8000 + !CMX, by its format * 2 in X (clown_bg CONST)
decode:
    dw d_full, d_two, d_two, d_two, d_two, d_three, d_three, d_mask
d_full:
    jsr d_pair
!i = 16
while !i < 32
    lda.w !i,y
    sta.l $7E8000+!i,x
!i #= !i+2
endif
    rts
d_two:                          ; planes 2, 3 the same on every pixel
    lda.l d_const-2,x
    pha
    jsr d_pair
    pla
!i = 16
while !i < 32
    sta.l $7E8000+!i,x
!i #= !i+2
endif
    rts
d_three:                        ; plane 3 the same
    lda.l d_const-2,x
    sta.l !CT2
    jsr d_pair
!i = 0
while !i < 8
    lda.w 16+!i,y
    and.w #$00FF
    ora.l !CT2
    sta.l $7E8010+!i+!i,x
!i #= !i+1
endif
    rts
d_pair:                         ; planes 0, 1; X = !CMX
    lda.l !CMX
    tax
!i = 0
while !i < 16
    lda.w !i,y
    sta.l $7E8000+!i,x
!i #= !i+2
endif
    rts
d_mask:                         ; every plane the same (color 15)
    lda.l !CMX
    tax
!i = 0
while !i < 8
    lda.w !i,y
    and.w #$00FF
    sta.l !CT2
    xba
    ora.l !CT2
    sta.l $7E8000+!i+!i,x
    sta.l $7E8010+!i+!i,x
!i #= !i+1
endif
    rts
d_const:
    dw $0000, $00FF, $FF00, $FFFF, $0000, $FF00

; queue Y zero bytes to VRAM word X (entries of 256 bytes); M/X 16-bit
qzero:
    txa
    sta.l !CQV
    tya
    sta.l !CQL
-   lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0100
    sta.l $7E8002,x
    lda.l !CQV
    sta.l $7E8004,x
    ldy.w #$0080
    lda.w #$0000
--  sta.l $7E8006,x
    inx
    inx
    dey
    bne --
    txa
    clc
    adc.w #6
    and.w #$3FFF
    sta.l $7E0357
    lda.l !CQV
    clc
    adc.w #$0080
    sta.l !CQV
    lda.l !CQL
    sec
    sbc.w #$0100
    sta.l !CQL
    bne -
    rts

; queue !CMAP (8 x 15 cells) mirrored into the 16 x 15 left part of the 32 x 32 map at VRAM !CQV (one entry per
; row; the rest of the map stays blank); M/X 16-bit, DB = $7E after it
qmap:
    pea.w $7E7E
    plb
    plb
    ldx.w #0
.row:
    lda.w $0357
    tay
    lda.w #$0084
    sta.w $8000,y
    lda.w #32
    sta.w $8002,y
    lda.l !CQV
    sta.w $8004,y
    clc
    adc.w #32
    sta.l !CQV
!i = 0
while !i < 16
    lda.l !CMAP+!i,x
    sta.w $8006+!i,y
    eor.w #$4000                ; (blank = 0: tile 0, blank, flipped)
    sta.w $8024-!i,y
!i #= !i+2
endif
    tya
    clc
    adc.w #38
    and.w #$3FFF
    sta.w $0357
    txa
    clc
    adc.w #16
    tax
    cpx.w #240
    beq +
    jmp .row
+   rts

; ---- colors ----
; A = 0 the clown's colors, 1 SB1's red flash (BG palettes !CPAL1 / !CPAL2, sent at the next NMI)
setpal:
    cmp.l !CFL
    beq .rts
    sta.l !CFL
    phb
    pea $7E7E
    plb
    plb
    rep #$30
    and.w #$00FF
    beq +
    lda.w #60
+   tax
    ldy.w #$0000
    lda.l !CKIND
    and.w #$00FF
    beq +
    cmp.w #$0002
    bne .sun
    jmp .ven
+
-   lda.l !CPAL,x
    sta.w $2910+32*!CPAL1+2,y
    lda.l !CPAL+30,x
    sta.w $2910+32*!CPAL2+2,y
    inx
    inx
    iny
    iny
    cpy.w #30
    bne -
.done:
    sep #$30
    lda #$01
    sta.w $0351                 ; whole CGRAM at the next NMI
    plb
.rts:
    rts
.sun:
    lda.l !SLONG+!SCOLS,x
    sta.w $2910+32*!CPAL1+2,y
    lda.l !SLONG+!SCOLS+30,x
    sta.w $2910+32*!CPAL2+2,y
    inx
    inx
    iny
    iny
    cpy.w #30
    bne .sun
    bra .done
.ven:                           ; (3-8's Freezer Venus: its 15 colors, palette !CPAL1 only)
    lda.l !VQUEEN
    and.w #$00FF
    beq +
    lda.l !QLONG+!SCOLS,x
    bra ++
+   lda.l !VLONG+!SCOLS,x
++
    sta.w $2910+32*!CPAL1+2,y
    inx
    inx
    iny
    iny
    cpy.w #30
    bne .ven
    jmp .done

; below half its hits: SB1's red flash colors for good (setpal 1), else its own
hp_pal:
    lda.l !CKIND
    beq +
    lda.l !CHITS
    cmp #!SHP/2
    bra ++
+   lda.l !CHITS
    cmp #!CHP/2
++  lda #$00
    bcs +
    inc a
+   jmp setpal

; the white silhouette of a picture (N D E G -> 7 8 9 10; the others have none)
white_of:
    db 7, 1, 2, 8, 9, 5, 10, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22
normal_of:                      ; white N D E G -> N D E G
    db 0, 3, 4, 6

; ---- the dark (SB1: its BG2 subtracted on the subscreen, with a hole around the face) ----
; the fixed color subtracted from BG1, BG3 and the backdrop below the HUD (color math, CGWSEL / CGADSUB
; shadows), except inside window 1 (HDMA channel 7: the light around the face); OBJ palettes dimmed in
; CGRAM by the same amounts (color math on OBJ only reaches palettes 4-7). !CDL steps to !CDT: +1 a
; frame down, -3 up; back at 0 everything is put back.
dark_on:
    phb
    pea $7E7E
    plb
    plb
    rep #$30
    ldx.w #$00FE
-   lda.w $2A10,x
    sta.l !CSAVE,x
    sta.l !CDIM,x
    dex
    dex
    bpl -
    sep #$30
    lda.w $0308
    sta.l !CDSV
    lda.w $0313
    sta.l !CDSV+1
    lda.w $0314
    sta.l !CDSV+2
    lda.w $0315
    sta.l !CDSV+3
    lda.w $0316
    sta.l !CDSV+4
    lda.w $0317
    sta.l !CDSV+5
    plb
    lda #$00
    jsr hdma_build
    lda #$01                    ; HDMA 7: window 1 left / right per line
    sta.l $004370
    lda #$26
    sta.l $004371
    lda.b #!CHT
    sta.l $004372
    lda.b #!CHT>>8
    sta.l $004373
    lda.b #!CHT>>16
    sta.l $004374
    lda.l !CDSV
    and #$0F
    ora #$20                    ; color window: window 1
    sta.l $7E0308
    lda #$20                    ; no color math inside it; the fixed color
    sta.l $7E0313
    lda #$A5                    ; subtract, on BG1, BG3, the backdrop
    sta.l $7E0314
    lda #$00
    sta.l $7E0315
    sta.l $7E0316
    sta.l $7E0317
    sta.l !CDL
    lda #!CDMAX
    sta.l !CDT
    lda #$01
    sta.l !CDON
    lda.l $7E033E               ; channel 7 on (SB5 reloads $0AEA from $033E)
    ora #$80
    sta.l $7E033E
    lda.l $7E0AEA
    ora #$80
    sta.l $7E0AEA
    rts

dark_tick:
    lda.l !CDON
    beq .rts
    jsr obj_watch
    lda.l !CDL
    cmp.l !CDT
    beq .rts
    bcc .up
    sec
    sbc #$03
    bpl +
    lda #$00
+   cmp.l !CDT
    bcs .set
    lda.l !CDT
    bra .set
.up:
    inc a
.set:
    sta.l !CDL
    jsr dark_apply
    lda.l !CDL
    bne .rts
    jsr dark_off
.rts:
    rts

dark_apply:
    lda.l !CDL
    tax
    lda.l dk_r,x
    sta.l $7E0315
    lda.l dk_g,x
    sta.l $7E0316
    lda.l dk_b,x
    sta.l $7E0317
    txa
    beq obj_dim
    cmp.l !CDT
    beq obj_dim
    and #$01                    ; OBJ colors every other step (the whole CGRAM is sent)
    beq obj_dim
    rts

; the OBJ palettes = !CSAVE dimmed by level !CDL (also kept in !CDIM)
obj_dim:
    phb
    pea $7E7E
    plb
    plb
    rep #$30
    lda.l !CDL
    and.w #$00FF
    tax
    lda.l dk_r,x
    and.w #$00FF
    sta.l !CT0
    lda.l dk_g,x
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l !CT1
    lda.l dk_b,x
    and.w #$00FF
    xba
    asl a
    asl a
    sta.l !CT2
    ldx.w #$00FE
-   lda.l !CSAVE,x
    sta.w $2A10,x
    dex
    dex
    bpl -
    ldx.w #$0100
-   jsr dimpal
    cpx.w #$0200
    bne -
    ldx.w #$00FE
-   lda.w $2A10,x
    sta.l !CDIM,x
    dex
    dex
    bpl -
    sep #$30
    lda #$01
    sta.w $0351                 ; whole CGRAM at the next NMI
    plb
    rts

; OBJ colors SB5 wrote while dark (a bomber's blink restore $C1:0035 every frame at the start, a palette
; loaded): the new color is the one to dim, the palettes dimmed again
obj_watch:
    rep #$30
    lda.w #$0000
    sta.l !CT3
    ldx.w #$00FE
-   lda.l $7E2A10,x
    cmp.l !CDIM,x
    beq +
    sta.l !CSAVE,x
    lda.w #$0001
    sta.l !CT3
+   dex
    dex
    bpl -
    lda.l !CT3
    sep #$30
    beq +
    jmp obj_dim
+   rts

; everything as before the dark (also clown_stop's)
dark_off:
    lda.l !CDON
    beq .rts
    lda #$00
    sta.l !CDON
    lda.l !CDSV
    sta.l $7E0308
    lda.l !CDSV+1
    sta.l $7E0313
    lda.l !CDSV+2
    sta.l $7E0314
    lda.l !CDSV+3
    sta.l $7E0315
    lda.l !CDSV+4
    sta.l $7E0316
    lda.l !CDSV+5
    sta.l $7E0317
    lda.l $7E033E
    and #$7F
    sta.l $7E033E
    lda.l $7E0AEA
    and #$7F
    sta.l $7E0AEA
    rep #$30
    ldx.w #$00FE
-   lda.l !CSAVE,x
    sta.l $7E2A10,x
    dex
    dex
    bpl -
    sep #$30
    lda #$01
    sta.l $7E0351
.rts:
    rts

; the fixed color by level (SB1: -(20, 22, 10) at full dark)
dk_r:
    db 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 8, 9, 10, 11, 12, 12, 13, 14, 15, 16, 17, 18, 18, 19, 20
dk_g:
    db 0, 1, 2, 3, 4, 5, 6, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 16, 17, 18, 19, 20, 21, 22
dk_b:
    db 0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 5, 5, 5, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10
; half width of the light per line from its center
oval:
    db 44, 44, 44, 44, 44, 44, 44, 44, 43, 43, 43, 43, 43, 43, 42, 42, 42, 42, 41, 41, 41, 40, 40, 39, 39, 39, 38, 38, 37, 37, 36, 35, 35, 34, 33, 33, 32, 31, 30, 29, 28, 27, 26, 25, 23, 22, 21, 19, 17, 15, 12, 9, 0

; !CHT: the HUD's lines without darkness (window = the whole line), the lives tab's lines (window = its columns),
; then the field: no window (all dark)
; or, A = 1, the oval around the face's screen position (window = the light). M/X 8-bit, DB = $80.
hdma_build:
    sta.l !CT3
    rep #$10
    ldx.w #$0000
    lda #!CHUDL
    sta.l !CHT,x
    lda #$00
    sta.l !CHT+1,x
    lda #$FF
    sta.l !CHT+2,x
    inx
    inx
    inx
    lda #!CTABL
    sta.l !CHT,x
    lda #116
    sta.l !CHT+1,x
    lda #139
    sta.l !CHT+2,x
    inx
    inx
    inx
    lda.l !CT3
    bne .hole
    lda #224-!CTOP
    jsr .gap
    jmp .end
.hole:
    rep #$20
    lda.l !CXP                  ; screen x = field x - BG1 H scroll
    xba
    and.w #$00FF
    sec
    sbc $0319
    and.w #$00FF
    sta.l !CT0
    jsr .cy
    sec
    sbc.w #!CRY                 ; first line of the light
    bmi +
    cmp.w #!CTOP
    bcs ++
+   lda.w #!CTOP
++  sta.l !CT1                  ; line
    sep #$20
    sec
    sbc #!CTOP
    jsr .gap
.line:
    lda.l !CT1
    cmp #224
    bcs .end
    rep #$20                    ; dy = |line - center y|
    lda.l !CT1
    and.w #$00FF
    sta.l !CT2
    jsr .cy
    sec
    sbc.l !CT2
    bpl +
    eor.w #$FFFF
    inc a
+   cmp.w #!CRY+1
    sep #$20
    bcs .rest
    phx
    tax
    lda.l oval,x
    plx
    sta.l !CT2
    lda #$01
    sta.l !CHT,x
    lda.l !CT0
    sec
    sbc.l !CT2
    bcs +
    lda #$00
+   sta.l !CHT+1,x
    lda.l !CT0
    clc
    adc.l !CT2
    bcc +
    lda #$FF
+   sta.l !CHT+2,x
    inx
    inx
    inx
    lda.l !CT1
    inc a
    sta.l !CT1
    bra .line
.rest:                          ; below the light
    lda #224
    sec
    sbc.l !CT1
    beq .end
    bcc .end
    jsr .gap
.end:
    lda #$00
    sta.l !CHT,x
    sep #$30
    rts
; the face's screen line (M 16-bit)
.cy:
    lda.l !CYP
    xba
    and.w #$00FF
    sec
    sbc $031F
    and.w #$00FF
    rts
; A lines without window (entries of up to 127 lines)
.gap:
    beq .gr
    cmp #128
    bcc +
    pha
    lda #127
    jsr .gap1
    pla
    sec
    sbc #127
    bra .gap
+   jsr .gap1
.gr:
    rts
.gap1:
    sta.l !CHT,x
    lda #$FF
    sta.l !CHT+1,x
    lda #$00
    sta.l !CHT+2,x
    inx
    inx
    inx
    rts

; 16 colors at CGRAM shadow offset X - (!CT0, !CT1, !CT2), each channel down to 0; M/X 16-bit, DB = $7E
dimpal:
    lda.w #16
    sta.l !CT3
-   lda.w $2910,x
    and.w #$001F
    sec
    sbc.l !CT0
    bpl +
    lda.w #$0000
+   sta.l !CQN
    lda.w $2910,x
    and.w #$03E0
    sec
    sbc.l !CT1
    bpl +
    lda.w #$0000
+   ora.l !CQN
    sta.l !CQN
    lda.w $2910,x
    and.w #$7C00
    sec
    sbc.l !CT2
    bpl +
    lda.w #$0000
+   ora.l !CQN
    sta.w $2910,x
    inx
    inx
    lda.l !CT3
    dec a
    sta.l !CT3
    bne -
    rts

; ---- shots (SB1 $C7:412A / $4158) and explosions (SB1 $C6:31D7) ----
spawn_shots:
    rep #$30
    ldx.w #14
-   lda.l !CXP
    clc
    adc.l shot_dx,x
    sta.l !SHX,x
    lda.l !CYP
    clc
    adc.l shot_dy,x
    sta.l !SHY,x
    lda.l shot_vx,x
    sta.l !SHVX,x
    lda.l shot_vy,x
    sta.l !SHVY,x
    dex
    dex
    bpl -
    sep #$30
    ldx #$07
    lda #$01
-   sta.l !SHA,x
    dex
    bpl -
    rts
shot_dx:                        ; SB1 $C7:423C (from the center), $C7:421C
    dw 0<<8, 29<<8, 40<<8, 29<<8, 0<<8, -29<<8, -40<<8, -29<<8
shot_dy:
    dw -48<<8, -35<<8, -8<<8, 19<<8, 32<<8, 19<<8, -8<<8, -35<<8
shot_vx:
    dw $0000, $00A0, $00F0, $00A0, $0000, -$A0, -$F0, -$A0
shot_vy:
    dw -$F0, -$A0, $0000, $00A0, $00F0, $00A0, $0000, -$A0

; every frame: the shots fly (gone off the screen), a player within 8 px of one dies
shots:
    ldx #$07
.l: lda.l !SHA,x
    bne +
    jmp .next
+
    inc a
    cmp #$09
    bcc +
    lda #$01
+   sta.l !SHA,x
    phx
    txa
    asl a
    tax
    rep #$20
    lda.l !SHX,x
    clc
    adc.l !SHVX,x
    sta.l !SHX,x
    lda.l !SHY,x
    clc
    adc.l !SHVY,x
    sta.l !SHY,x
    sep #$20
    lda.l !SHX+1,x
    cmp #$04
    bcc .off
    cmp #$FC
    bcs .off
    sta.l !CTX
    lda.l !SHY+1,x
    cmp #$D4
    bcs .off
    sta.l !CTY
    lda.l !CKIND                ; 3-8's ice: gone on a hard block (Unity's: off the floor)
    cmp #$02
    bne +
    lda.l !CTY
    and #$F0
    sta.l !CT0
    lda.l !CTX
    lsr a
    lsr a
    lsr a
    lsr a
    ora.l !CT0
    tay
    lda $1052,y
    bmi .off
    lda.l !VDOLL
    beq +
    lda $1052,y
    bit #$04
    bne .off
+
    jsr shot_touch
    plx
    bra .next
.off:
    plx
    lda #$00
    sta.l !SHA,x
.next:
    dex
    bmi +
    jmp .l
+   rts

; Same exclusive 8px radius as touch, unrolled for the eight-shot bursts.
; Carry after subtraction distinguishes misses on either side without
; taking an absolute value. A negative difference must be -7 .. -1.
shot_touch:
    !seat = 0
    while !seat < 4
        lda.w $182A+!seat
        clc
        adc #$08
        sec
        sbc.l !CTX
        bcc +
        cmp #$08
        bcs +++
        bra ++
+       cmp #$F9
        bcc +++
++      lda.w $1872+!seat
        clc
        adc #$08
        sec
        sbc.l !CTY
        bcc +
        cmp #$08
        bcs +++
        bra ++
+       cmp #$F9
        bcc +++
++      ldx #!seat
        jsr alive
        bcc +++
        lda.l !CKM
        ora.b #1<<!seat
        sta.l !CKM
+++
        !seat #= !seat+1
    endif
    rts

; explosions: 13 frames each
booms:
    ldx #$03
-   lda.l !EXA,x
    beq +
    inc a
    cmp #14
    bcc ++
    lda #$00
++  sta.l !EXA,x
+   dex
    bpl -
    rts

; a new one 0-63 px from the center on each axis (SB1 $C6:32C8: random & $3F, bit 0 clear = minus)
spawn_boom:
    ldx #$03
-   lda.l !EXA,x
    beq +
    dex
    bpl -
    rts
+   lda #$01
    sta.l !EXA,x
    txa
    asl a
    sta.l !CT2
    jsr rnd_off
    sta.l !CT1
    lda.l !CXP+1
    and.w #$00FF
    clc
    adc.l !CT1
    pha
    jsr rnd_off
    sta.l !CT1
    lda.l !CYP+1
    and.w #$00FF
    clc
    adc.l !CT1
    pha
    sep #$30
    lda.l !CT2
    tax
    rep #$20
    pla
    sta.l !EXY,x
    pla
    sta.l !EXX,x
    sep #$30
    rts

; A = +- (random & $3F), minus when its bit 0 is clear (M left 16-bit, X/Y lost)
rnd_off:
    sep #$30
    jsl $C01DC4
    sep #$30
    and #$3F
    sta.l !CT0
    lda #$00
    sta.l !CT0+1
    rep #$20
    lda.l !CT0
    bit.w #$0001
    bne +
    eor.w #$FFFF
    inc a
+   rts

; ---- OAM: after SB5's builder ($C0:0B5D) ----
clown_oam:
    jsl $C01459
    jsl !AR_OAM                 ; the arenas' tractors (asm/arena.asm)
    php
    sep #$30
    lda.l $7E1031
    cmp #!CSTAGE
    beq +
    cmp #!SSTAGE
    beq +
    cmp #!VSTAGE
    beq +
    cmp #$03                    ; the world map (ZONE3's planets) and 3-1 (its Bubble Chip's crash): asm/world_map.asm
    beq .ext                    ; wmap_oam (this JSL's address is patched by tools/sb6/features/world_map.py)
    sec                         ; (World 3's stages, world3.STAGES)
    sbc #!W3STAGE
    cmp #$08
    bcc .ext
    brl .out
.ext:
    print "SYM clown_ext ", hex(pc())
    jsl $C01459                 ; (placeholder: SB5's builder again until patched)
    brl .out
+   lda.l !CON
    cmp #$A5
    beq +
    brl .out
+   phb
    pea $7E7E
    plb
    plb
    rep #$30
    lda.w #$E000                ; slots 104-127: hidden, 16x16
    !slot = 104
    while !slot < 128
        sta.w $08BF+(!slot*4)
        !slot #= !slot+1
    endif
    sep #$30
    rep #$20
    lda.w #$AAAA
    sta.w $0ABF+26
    sta.w $0ABF+28
    sta.w $0ABF+30
    lda.w #104*4
    sta.l !OSL
    sep #$20
    lda #$30
    sta.l !OPRI
    lda.l !CKIND
    beq +
    jsr sun_oam                 ; (the sun's eyes and heart first: in front of its stars)
+   lda #$07
    sta.l !OI
.shot:
    lda.l !OI
    tax
    lda.l !SHA,x
    beq .nshot
    tax
    lda.l !CKIND
    cmp #$02
    bne .ordinary
    lda.l !VDOLL
    bne +
    lda #$00                   ; ice cell 3 is reserved for the crown
    bra .pic
+
    lda.l !VDAGE
    and #$08
    lsr a
    lsr a
    ora #$2C                    ; invocation frames 14/15
    bra .pic
.ordinary:
    lda.l shot_pic-1,x
.pic:
    sta.l !OTL
    lda #$00
    sta.l !OTL+1
    sta.l !OFL
    lda.l !OI
    asl a
    tax
    rep #$20
    lda.l !SHX,x
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFX
    lda.l !SHY,x
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFY
    sep #$20
    jsr spr
.nshot:
    lda.l !OI
    dec a
    sta.l !OI
    bpl .shot
    lda #$03
    sta.l !OI
.boom:
    lda.l !OI
    tax
    lda.l !EXA,x
    beq .nboom
    tax
    lda.l boom_pic-1,x
    sta.l !OTL
    lda #$00
    sta.l !OTL+1
    lda.l !OI
    asl a
    tax
    rep #$20
    lda.l !EXX,x
    sec
    sbc.w #16
    sta.l !OFX
    lda.l !EXY,x
    sec
    sbc.w #16
    sta.l !OFY
    sep #$20
    lda #$00
    jsr spr4
    rep #$20
    lda.l !OFX
    clc
    adc.w #16
    sta.l !OFX
    sep #$20
    lda #$40
    jsr spr4
    rep #$20
    lda.l !OFY
    clc
    adc.w #16
    sta.l !OFY
    sep #$20
    lda #$C0
    jsr spr4
    rep #$20
    lda.l !OFX
    sec
    sbc.w #16
    sta.l !OFX
    sep #$20
    lda #$80
    jsr spr4
.nboom:
    lda.l !OI
    dec a
    sta.l !OI
    bmi +
    brl .boom
+   plb
.out:
    plp
    rtl

spr4:
    sta.l !OFL
    ; (falls through)

; a 16x16 sprite: field (!OFX, !OFY) top left, tile !OTL of the body's page, flips !OFL; M/X 8-bit, DB = $7E
spr:
    rep #$30
    lda.l !OSL
    cmp.w #128*4
    bcc +
    brl .skip
+   tax
    lda.l !OFX
    sec
    sbc.w $0319
    sta.l !OX
    clc
    adc.w #16
    cmp.w #256+16
    bcc +
    brl .skip
+
    lda.l !OFY
    sec
    sbc.w $031F
    dec a
    sta.l !OY
    clc
    adc.w #16
    cmp.w #224+16
    bcc +
    brl .skip
+
    lda.l !CTB
    clc
    adc.l !OTL
    sta.l !ONM
    sep #$20
    lda.l !OX
    sta.w $08BF,x
    lda.l !OY
    sta.w $08C0,x
    lda.l !ONM
    sta.w $08C1,x
    lda.l !CSL
    asl a
    ora.l !OPRI
    ora.l !OFL
    sta.l !CT3
    lda.l !ONM+1
    and #$01
    ora.l !CT3
    sta.w $08C2,x
    lda.l !OX+1
    and #$01
    beq +
    rep #$20
    txa
    lsr a
    lsr a
    and.w #$0003
    sta.l !CT3
    txa
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda.l !CT3
    tax
    sep #$20
    lda.l hbit,x
    ora.w $0ABF,y
    sta.w $0ABF,y
+   rep #$20
    lda.l !OSL
    clc
    adc.w #4
    sta.l !OSL
.skip:
    sep #$30
    rts
hbit:
    db $01, $04, $10, $40
shot_pic:                       ; SB1 $3C2E: pictures 0, 1, 2, 3 for 3, 1, 3, 1 frames (tiles 2 * picture)
    db 0, 0, 0, 2, 4, 4, 4, 6
boom_pic:                       ; SB1 $C6:2F23: pictures 4-8 for 5, 4, 2, 1, 1 frames
    db 8, 8, 8, 8, 8, 10, 10, 10, 10, 12, 12, 14, 32

; ---- 2-7's boss: SB6 Unity's Sun Mask (SunMaskBoss.cs), the clown's engine with !CKIND = 1 ----
; Its faces on BG2 (features/sunmask.py: 7 pictures of 8 x 8 tiles flipped and shared, a 12 x 12 map each, sent
; by sun_loadpic into the clown's buffers), its eyes 2 OBJ of priority 2 behind the face (its BG2 tiles have
; priority 1: they show through the eye holes), its stars the clown's shots, its heart one OBJ. Phases (!CPH):
; 0 hidden, 1 it comes down from behind the HUD, 2 intro (eyes look down, spin), 3 fight (a diagonal bounce,
; every !SEVERY frames a wink: 8 stars, or a kiss: a heart flying after the nearest player; a flame on the heart
; makes it angry: `angry`), 4 hurt, 5 dying (explosions), 6 blinking out, 7 gone
; (the clown's ph_sunk: the win, the next stage !SNEXT). Players' pads held (!CHOLD) in 0-2 and 5-7.
sun_start:
    jsl clown_start
    php
    sep #$30
    lda.l $7E1031
    cmp #!VSTAGE
    bne .sun
    lda #$02                    ; 3-8: the Freezer Venus
    sta.l !CKIND
    lda #!VHP
    jsl !MD_VENUS
    sta.l !CHITS
    lda #!VFR
    sta.l !VFRAD
    lda #!VBODY
    sta.l !VFOFF
    lda #!VBANK
    sta.l !VSDB
    rep #$20
    lda.w #!VDATA
    sta.l !VSDA
    lda.w #!SX0<<8
    sta.l !VDX
    lda.w #!SY0<<8
    sta.l !VDY
    sep #$20
    bra .both
.sun:
    lda #$01
    sta.l !CKIND
    lda #!SHP
    jsl !MD_MASK
    sta.l !CHITS
    lda #!SBANK
    sta.l !VSDB
    rep #$20
    lda.w #!SDATA
    sta.l !VSDA
    sep #$20
.both:
    lda #!SJINGLE               ; (its descent: SJINGLE frames after the start jingle's request, sp_wait)
    sta.l !CTIM
    lda #$00
    sta.l !CTIM+1
    sta.l !CWANT
    sta.l !SNXT
    sta.l !HA
    sta.l !SJW
    sta.l !SJW+1
    sta.l !MON
    sta.l !SWIN
    sta.l !SBK
    sta.l !SBC
    sta.l !SAPP
    sta.l $7FFB04               ; (asm/game_sfx.asm vs_ask sets it at the start jingle's request)
    lda #$FF                    ; (setpal loads its colors when it shows)
    sta.l !CFL
    lda #!SX0
    sta.l !CXP+1
    lda #!SYTOP
    sta.l !CYP+1
    lda #$06
    sta.l !SDIR
    rep #$20
    lda.w #!SOX
    sta.l !COXV
    lda.w #!SOY
    sta.l !COYV
    lda.l !CKIND
    and.w #$00FF
    cmp.w #$0002
    bne +
    lda.w #!VOX
    sta.l !COXV
    lda.w #!VOY
    sta.l !COYV
+   lda.w #!SEVERY
    sta.l !SATK
    lda.w #$0000
    sta.l !SANG
    sep #$20
    plp
    rtl

sun_body:
    lda.l !CPH
    cmp #$09
    bcc +
    rtl
+   lda #$00
    sta.l !CKM
    lda.l !CPH
    asl a
    tax
    lda.l !CKIND
    cmp #$02
    beq +
    jsr (.phases,x)
    bra ++
+   jsr (.vphases,x)
++  lda.l !CKIND
    cmp #$02
    bne +
    jsr v_doll_tick
+   jsr shots
    jsr booms
    jsr heart
    lda.l !CKM
    beq +
    jsr killseats
+   jsr place
    jsr sun_blink
    jsr pic_tick
    jsr sun_win
    rtl
.phases:
    dw sp_wait, sp_down, sp_intro, sp_fight, sp_hurt, sp_dying, sp_blink, sp_magnet, ph_sunk
.vphases:                       ; 3-8's Freezer Venus: its fight, no Magnet Bomber at its end
    dw sp_wait, sp_down, sp_intro, vp_fight, sp_hurt, sp_dying, vp_blink, sp_magnet, ph_sunk

; hidden until the start jingle is over: !SJINGLE frames after its request (SB5 asks for the music then; Unity's boss
; comes down once its intro jingle has played), or !SJMAX frames after sun_start without one
sp_wait:
    rep #$20
    lda.l !SJW
    inc a
    sta.l !SJW
    cmp.w #!SJMAX
    sep #$20
    bcs .go
    lda.l $7FFB04
    beq .rts
    jsr tick
    bne .rts
.go:
    lda #$00
    jsr setpal
    lda #!SDOWNT
    sta.l !CTIM
    lda #$00
    sta.l !CTIM+1
    lda #$01
    sta.l !CVIS
    sta.l !CPH
    jsr swin_on
.rts:
    rts

; !SDOWNT frames from !SYTOP (above the field, behind the HUD) to !SY0
sp_down:
    rep #$20
    lda.l !CYP
    clc
    adc.w #!SDOWN
    sta.l !CYP
    sep #$20
    jsr tick
    bne +
    rep #$20
    lda.w #!SY0<<8
    sta.l !CYP
    sep #$20
    lda #!SINTRO
    sta.l !CTIM
    lda #$02
    sta.l !CPH
    jsr swin_off
+   rts

; still: the eyes look down, then turn round once (counterclockwise), then the fight
sp_intro:
    jsr tick
    beq .go
    cmp #!SSPIN
    bcs .rts
    cmp #!SSPIN-64
    bcc .down
    sta.l !CT0                  ; one turn from down, 8 frames a direction
    lda #!SSPIN-1+48
    sec
    sbc.l !CT0
    lsr a
    lsr a
    lsr a
    and #$07
    sta.l !SDIR
.rts:
    rts
.down:
    lda #$06
    sta.l !SDIR
    lda.l !CTIM                 ; then a blink of both eyes (Unity's Closed.png): its closed face !SBLKN frames on the
    cmp #!SBLINK                ; screen, then open again before the fight
    bcs .rts
    lda.l !SBK
    cmp #!SBLKN
    bcs .open
    lda #!PCLOSED
    sta.l !CWANT
    lda.l !CSHOW
    tax
    lda.l !CPIC,x
    cmp #!PCLOSED
    bne .rts
    lda.l !SBK
    inc a
    sta.l !SBK
    rts
.open:
    lda #!PWALK
    sta.l !CWANT
    rts
.go:
    lda #!PWALK
    sta.l !CWANT
    lda #$00
    sta.l !CHOLD
    rep #$20
    lda.w #!SVXY
    sta.l !CVX
    sta.l !CVY
    sep #$20
    lda #$03
    sta.l !CPH
    rts

sp_fight:
    jsr sun_inv
    lda.l !SBC                  ; refresh gaze once per three ticks, away from the bomb scan
    bne +
    jsr sun_look
+   lda.l !CINV                 ; invulnerable after a hit: no flame counts
    bne +
    jsr flames
    bcs .hit
+   jsr sun_touch
    rep #$20
    lda.l !SANG                 ; (angry: its own states, !SANG back to 0 at their end)
    sep #$20
    beq .calm
    jmp angry
.calm:
    sep #$20
    lda.l !SPOSE                ; a wink / kiss: still for a while (Unity's winkHoldDuration)
    beq .walk
    dec a
    sta.l !SPOSE
    bne .rts
    lda #!PWALK
    sta.l !CWANT
    rts
.walk:
    jsr bounce
    rep #$20
    lda.l !SATK
    dec a
    sta.l !SATK
    sep #$20
    bne .rts
    rep #$20
    lda.w #!SEVERY
    sta.l !SATK
    sep #$20
    lda #!SHOLD
    sta.l !SPOSE
    lda.l !SNXT                 ; a wink, a kiss, in turns
    bne .kiss
    inc a
    sta.l !SNXT
    lda #!PWINK
    sta.l !CWANT
    jmp sun_stars
.kiss:
    lda #$00
    sta.l !SNXT
    lda #!PKISS
    sta.l !CWANT
    jmp sun_heart
.rts:
    rts
.hit:
    lda #$00                    ; (an angry one stays angry: the flame that broke its heart often hurts it next)
    sta.l !SPOSE
    lda.l !CHITS
    dec a
    sta.l !CHITS
    beq .death
    jsr hp_pal
    lda #!SINV
    sta.l !CINV
    rep #$20                    ; angry: it goes on (Unity: only its invulnerable blink), no hurt stop
    lda.l !SANG
    sep #$20
    beq +
    jmp angry
+   lda #!SHURT
    sta.l !CTIM
    lda #$00
    sta.l !CTIM+1
    lda #!PHURT
    sta.l !CWANT
    lda #$01
    sta.l !SEYE
    lda #$04
    sta.l !CPH
    rts
.death:
    jsr hp_pal
    lda #$A5
    sta.l !CHOLD
    lda #$00
    sta.l !CINV
    sta.l !CEXT
    rep #$20
    lda.w #!SDIE
    sta.l !CTIM
    sep #$20
    lda #!PHURT
    sta.l !CWANT
    lda #$06                    ; its death eyes from the fatal hit on, looking down (sun_eyes)
    sta.l !SDIR
    lda #$00
    sta.l !SEYE
    lda #$01
    sta.l !CVIS
    lda #$05
    sta.l !CPH
    rts

; hurt: still with its damaged face and eyes (Unity's hurtStopDuration), blinking
sp_hurt:
    jsr sun_inv
    jsr k_touch
    jsr tick
    bne +
    lda #$00
    sta.l !SEYE
    lda #!PWALK
    sta.l !CWANT
    lda #$03
    sta.l !CPH
    lda.l !CKIND                ; 3-8: after a hit, to a new place (its timer is spent: no wait / cast left half done)
    cmp #$02
    bne +
    lda #$00
    sta.l !VST
    jsr v_form
    jsr v_dest
+   rts

sp_dying:
    jsr tick
    beq .out
    lda.l !CEXT
    inc a
    sta.l !CEXT
    and #$03
    bne +
    jsr spawn_boom
+   lda.l !CEXT
    and #$0F
    bne +
    jsr boom_sound
+   rts
.out:
    lda #!SOUT
    sta.l !CTIM
    lda #$06
    sta.l !CPH
    rts

sp_blink:
    jsr tick
    beq .gone
    and #$04
    beq +
    lda #$01
+   sta.l !CVIS
    rts
.gone:
    lda #$00
    sta.l !CVIS
    sta.l !HA
    sta.l !MON
    lda #$07
    sta.l !CPH
    rts

; its end (Unity's EndStageAfterMagnetRunner): the Magnet Bomber where it died, its death steps (features/sunmask.py
; magnet(): !MAGS [picture, frames]), then !MAGW frames more (2 s of its death + 1 s), then ph_sunk (16 frames, the win)
sp_magnet:
    lda.l !MON
    bne .run
    jsr mag_load                ; its tiles into the page of the stars / heart / eyes, its colors into their palette
    lda #$00
    ldx #$07
-   sta.l !SHA,x
    dex
    bpl -
    ldx #$03
-   sta.l !EXA,x
    dex
    bpl -
    sta.l !MSTEP
    lda #$FF
    sta.l !MPIC
    lda #$01
    sta.l !MON
    lda #$08                    ; (the VRAM queue sends them meanwhile)
    sta.l !MFR
    rts
.run:
    lda.l !MFR
    beq .wait
    dec a
    sta.l !MFR
    bne .rts
    lda.l !MSTEP
    asl a
    tax
    lda.l !MAGS+1,x
    beq .over
    sta.l !MFR
    lda.l !MAGS,x
    sta.l !MPIC
    lda.l !MSTEP
    inc a
    sta.l !MSTEP
    rts
.over:
    lda #$FF
    sta.l !MPIC
    rep #$20
    lda.w #!MAGW-16
    sta.l !CTIM
    sep #$20
    rts
.wait:
    jsr tick
    bne .rts
    lda #$10
    sta.l !CTIM
    lda #$08
    sta.l !CPH
.rts:
    rts

; 64 tiles (!MAGT) at the body's OBJ tiles (VRAM $6000 + 16 x !CTB) through SB5's VRAM queue, 8 entries of 8 tiles;
; its 15 colors (!MAGC) into the body's OBJ palette (CGRAM copy, all sent at the next NMI)
mag_load:
    phb
    pea.w ((!MAGT>>16)<<8)|(!MAGT>>16)
    plb
    plb
    rep #$30
    lda.l !CTB
    and.w #$01FF
    asl a
    asl a
    asl a
    asl a
    clc
    adc.w #$6000
    sta.l !CT0
    ldy.w #$0000
.ent:
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #$0100
    sta.l $7E8002,x
    lda.l !CT0
    sta.l $7E8004,x
    clc
    adc.w #$0080
    sta.l !CT0
    txa
    clc
    adc.w #6
    tax
.copy:
    lda.w !MAGT&$FFFF,y
    sta.l $7E8000,x
    inx
    inx
    iny
    iny
    tya
    and.w #$00FF
    bne .copy
    txa
    and.w #$3FFF
    sta.l $7E0357
    cpy.w #$0800
    bcc .ent
    lda.l !CSL
    and.w #$0007
    asl a
    asl a
    asl a
    asl a
    asl a
    tax
    ldy.w #$0000
-   lda.w !MAGC&$FFFF,y
    sta.l $7E2A12,x
    inx
    inx
    iny
    iny
    cpy.w #30
    bcc -
    sep #$30
    lda #$01
    sta.l $7E0351
    plb
    rts

; OAM: the Magnet Bomber's picture !MPIC (32 x 32: 16x16 OBJ at tiles 4 p, 4 p + 2, 4 p + 32, 4 p + 34) on the center
sun_moam:
    lda.l !CPH
    cmp #$07
    bne +
    lda.l !MPIC
    cmp #$04
    bcc ++
+   rts
++
    lda #$30
    sta.l !OPRI
    lda #$00
    sta.l !OFL
    sta.l !OTL+1
    ldx #$00
.one:
    phx
    lda.l !MPIC                 ; (spr uses !CT3)
    asl a
    asl a
    clc
    adc.l .tl,x
    sta.l !OTL
    rep #$20
    lda.l !CXP
    xba
    and.w #$00FF
    sec
    sbc.w #16
    sta.l !OFX
    lda.l !CYP
    xba
    and.w #$00FF
    sec
    sbc.w #16
    sta.l !OFY
    sep #$20
    lda.l .dx,x
    clc
    adc.l !OFX
    sta.l !OFX
    lda.l !OFX+1
    adc #$00
    sta.l !OFX+1
    lda.l .dy,x
    clc
    adc.l !OFY
    sta.l !OFY
    lda.l !OFY+1
    adc #$00
    sta.l !OFY+1
    jsr spr
    plx
    inx
    cpx #$04
    bne .one
.rts:
    rts
.tl:
    db 0, 2, 32, 34
.dx:
    db 0, 16, 0, 16
.dy:
    db 0, 0, 16, 16

; coming down (!SWIN): BG2 in window 1 on the main screen, HDMA 7 sets window 1 per line (!CHT, rebuilt every frame
; from the BG2 scroll $0321): lines 21-23 (the HUD's, BG2 the face's map there) and, while the face's top part would
; wrap to the bottom of the screen (its top line t = -$0321 over 160), lines t-223
swin_on:
    lda.l $7E0306
    sta.l !SWSV
    ora #$20                    ; W12SEL: BG2 window 1 on
    sta.l $7E0306
    lda.l $7E0311
    sta.l !SWSV+1
    ora #$02                    ; TMW: BG2
    sta.l $7E0311
    lda #$01
    sta.l !SWIN
    jsr sun_win
    lda #$01                    ; HDMA 7: window 1 left / right per line
    sta.l $004370
    lda #$26
    sta.l $004371
    lda.b #!CHT
    sta.l $004372
    lda.b #!CHT>>8
    sta.l $004373
    lda.b #!CHT>>16
    sta.l $004374
    lda.l $7E033E               ; channel 7 on (SB5 reloads $0AEA from $033E)
    ora #$80
    sta.l $7E033E
    lda.l $7E0AEA
    ora #$80
    sta.l $7E0AEA
    rts

swin_off:
    lda.l !SWIN
    beq .rts
    lda #$00
    sta.l !SWIN
    lda.l !SWSV
    sta.l $7E0306
    lda.l !SWSV+1
    sta.l $7E0311
    lda.l $7E033E
    and #$7F
    sta.l $7E033E
    lda.l $7E0AEA
    and #$7F
    sta.l $7E0AEA
.rts:
    rts

sun_win:
    lda.l !SWIN
    bne +
    rts
+   ldx #$00
    lda #21
    ldy #$00
    jsr .emit
    lda #3
    ldy #$01
    jsr .emit
    lda.l $7E0321
    eor #$FF
    inc a
    cmp #161
    bcc .flat
    cmp #224
    bcs .flat
    sta.l !CT0
    sec
    sbc #24
    ldy #$00
    jsr .emit
    lda #224
    sec
    sbc.l !CT0
    ldy #$01
    jsr .emit
    bra .end
.flat:
    lda #200
    ldy #$00
    jsr .emit
.end:
    lda #$00
    sta.l !CHT,x
    rts
.emit:                          ; A lines (0: none), Y 0 no window / 1 the whole line
    cmp #$00
    beq .r
    cmp #128
    bcc .one
    sec
    sbc #127
    pha
    lda #127
    jsr .one
    pla
    bra .emit
.one:
    sta.l !CHT,x
    inx
    lda #$FF
    cpy #$00
    beq +
    lda #$00
+   sta.l !CHT,x
    inx
    eor #$FF
    sta.l !CHT,x
    inx
.r:
    rts

; fight / hurt: BG2 off 4 frames in 8 while invulnerable
sun_blink:
    lda.l !CPH
    cmp #$03
    bcc .rts
    cmp #$05
    bcs .rts
    lda.l !CINV
    and #$04
    eor #$04
    beq +
    lda #$01
+   sta.l !CVIS
.rts:
    rts

; SB5's OAM DMA in the NMI ($C0:1528, after it): while the Sun Mask is drawn, OBJ priority rotation from OAM entry
; 104 (OSL: its heart, eyes, explosions). A bomber's OBJ (entries 0-103, priority 2) over its heart (priority 3) would
; win the OBJ pixel and then go behind its face's priority-1 tiles: its heart under its face. Real hardware's
; $2103 bit 7 (the first OBJ = $2102 / 2), written after the DMA; SB5 writes 0 / 0 before the next one.
sun_nmi:
    lda #$01
    sta.l $00420B
    lda.l !CKIND                ; (every other stage: one test; !CKIND = 1 only on 2-7)
    bne +
    rtl
+   lda.l !SAPP                 ; its face's buffer and BG2 on / off with the OAM just sent (sun_oam)
    beq ++
    lda.l !SSC
    sta.l $7E0369
    lda.l $7E030F
    and #$FD
    sta.l $7E030F
    lda.l !SVIS
    beq +
    lda.l $7E030F
    ora #$02
    sta.l $7E030F
+   lda #$00
    sta.l !SAPP
++  lda.l !SROT
    beq +
    dec a
    sta.l !SROT
    lda #$D0
    sta.l $002102
    lda #$80
    sta.l $002103
+   rtl

; ---- 3-8's boss: SB6 Unity's Freezer Venus (FreezerVenusBoss.cs), !CKIND = 2: 2-7's engine, its pictures (features/sunmask.py
; VENUS: idle, hurt, ice, tornado, their casts, opening, closed in the Sun Mask's picture numbers), its center = its shadow (the
; ground point: its flames, its touch). Unity's fight: it flies to a place (both axes at once, then the longer one), there it casts,
; in turns, its tornado (after the nearest player, 6 s; a flame ends it: the heart's code) or its ice (a fan of 6 round down, gone
; on a hard block: the stars' code), then flies to the next place: above the nearest player when one is above it, else 2-5
; columns away, 4 times out of 5 in the upper half. The third attack calls four dolls down the open lanes.
; Hard: retire active projectiles, invalidate both BG2 pose caches,
; switch the picture bank and restore the queen's own colors.
v_form:
    lda.l !VHARD
    beq .out
    lda.l !VQUEEN
    bne .out
    lda.l !CHITS
    cmp #7
    bcs .out
    lda #1
    sta.l !VQUEEN
    lda #0
    sta.l !HA
    sta.l !VAT
    sta.l !VDOLL
    ldx #7
-   sta.l !SHA,x
    dex
    bpl -
    rep #$20
    lda.w #$FFFF
    sta.l !CPIC
    lda.w #!QLONG&$FFFF
    sta.l !VSDA
    sep #$20
    lda.b #!QLONG>>16
    sta.l !VSDB
    lda #$FF
    sta.l !CFL
    lda #0
    jsr setpal
.out:
    rts

vp_fight:
    jsr sun_inv
    lda.l !CINV
    bne +
    jsr flames
    bcc +
    jmp sp_fight_hit
+   jsr v_touch
    lda.l !VST
    bne +
    jmp vp_move
+   cmp #$01
    beq vp_cast
    jsr tick                    ; 2: after its attack
    bne +
    lda #!PWALK
    sta.l !CWANT
    jsr v_dest
    lda #$00
    sta.l !VST
+   rts

vp_cast:
    jsr tick
    beq +
    rts
+   lda.l !VQUEEN
    beq .venus
    lda.l !VAT
    beq .ice
    lda #!PKISS
    sta.l !CWANT
    jsr sun_heart
    rep #$20
    lda.w #108
    sta.l !HT
    lda.w #96
    bra .next
.venus:
    lda.l !VAT
    cmp #$02
    beq .dolls
    cmp #$00
    bne .ice
    lda #!PKISS                 ; its tornado (Cast4), at its ground point, the heart's slot
    sta.l !CWANT
    jsr sun_heart
    rep #$20
    lda.w #!VTWAIT
    bra .next
.dolls:
    lda #!PWINK
    sta.l !CWANT
    jsr v_dolls
    rep #$20
    lda.w #90
    bra .next
.ice:
    lda #!PWINK                 ; its ice (DollCast4)
    sta.l !CWANT
    lda #$00
    sta.l !VDOLL
    jsr v_ice
    rep #$20
    lda.w #!VIWAIT
.next:
    sta.l !CTIM
    sep #$20
    lda.l !VAT
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !VAT
    lda #$02
    sta.l !VST
.rts:
    rts

vp_move:
    ldx #$00
    jsr .axis
    ldx #$02
    jsr .axis
    rep #$20
    lda.l !CXP
    cmp.l !VDX
    bne .no
    lda.l !CYP
    cmp.l !VDY
    bne .no
    sep #$20
    lda.l !VAT                  ; there: its cast
    bne .ice
    lda #!PANGRY                ; (picture 4: Cast0)
    sta.l !CWANT
    rep #$20
    lda.w #!VTCAST
    bra .go
.ice:
    lda #!PANGRY+1              ; (picture 5: DollCast2)
    sta.l !CWANT
    rep #$20
    lda.w #!VICAST
.go:
    sta.l !CTIM
    sep #$20
    lda #$01
    sta.l !VST
    rts
.no:
    sep #$20
    rts
.axis:                          ; X = 0 x, 2 y: !VSPD toward it, not past it
    rep #$20
    lda.l !VDX,x
    sec
    sbc.l !CXP,x
    beq .done
    bpl .plus
    cmp.w #-!VSPD
    bcs .snap
    lda.l !CXP,x
    sec
    sbc.w #!VSPD
    bra .set
.plus:
    cmp.w #!VSPD
    bcc .snap
    lda.l !CXP,x
    clc
    adc.w #!VSPD
    bra .set
.snap:
    lda.l !VDX,x
.set:
    sta.l !CXP,x
.done:
    sep #$20
    rts

; its next place (!VDX, !VDY): the nearest seat's cell when that seat is above it (Unity's TryChasePlayerAbove), else a
; column 2-5 away (inside 1-13) and a row of 1-4 (about 4 times out of 5: Unity's upper half) or 1-11; a pillar's cell
; (even, even) -> the row below
v_dest:
    jsr target
    cpy #$FF
    beq .free
    lda $1872,y
    clc
    adc #$08
    cmp.l !CYP+1
    bcs .free
    lda $182A,y                 ; (the seat's cell)
    clc
    adc #$08
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT2
    lda $1872,y
    clc
    adc #$08
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT2+1
    jmp .set
.free:
    jsl $C01DC4
    sep #$30
    sta.l !CT3
    and #$03
    clc
    adc #$02                    ; 2-5 columns
    sta.l !CT2
    lda.l !CXP+1
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT2+1                ; (its column now)
    lda.l !CT3
    bmi .left
    lda.l !CT2+1                ; right, else left
    clc
    adc.l !CT2
    cmp #14
    bcc .col
    lda.l !CT2+1
    sec
    sbc.l !CT2
    bra .col
.left:
    lda.l !CT2+1                ; left, else right
    sec
    sbc.l !CT2
    beq +
    bpl .col
+   lda.l !CT2+1
    clc
    adc.l !CT2
.col:
    cmp #$01
    bcs +
    lda #$01
+   cmp #14
    bcc +
    lda #13
+   sta.l !CT2
    jsl $C01DC4
    sep #$30
    sta.l !CT3
    and #$0F
    cmp #$0D                    ; 13-15 of 16: the whole field
    bcs .all
    lda.l !CT3
    lsr a
    lsr a
    lsr a
    lsr a
    and #$03
    clc
    adc #!VROW0                 ; rows 5-8 (its picture rises 84 px over its ground point: higher, the HUD hides it)
    bra .row
.all:
    lda.l !CT3
    lsr a
    lsr a
    lsr a
    lsr a
    cmp #11
    bcc +
    sbc #$05
+   clc
    adc #$01                    ; 1-11
.row:
    sta.l !CT2+1
.set:
    lda.l !CT2+1                ; (no higher than row !VROW0: a seat up there is chased from below)
    cmp #!VROW0
    bcs +
    lda #!VROW0
    sta.l !CT2+1
+   lda.l !CT2                  ; (a pillar: the row below)
    ora.l !CT2+1
    lsr a
    bcs +
    lda.l !CT2+1
    inc a
    sta.l !CT2+1
+   lda.l !CT2
    asl a
    asl a
    asl a
    asl a
    clc
    adc #$08
    sta.l !VDX+1
    lda.l !CT2+1
    cmp #12
    bcc +
    lda #11
+   asl a
    asl a
    asl a
    asl a
    clc
    adc #$08
    sta.l !VDY+1
    lda #$00
    sta.l !VDX
    sta.l !VDY
    rts

 ; Four closest odd columns (continuous corridors), ties toward the left.
v_dolls:
    lda #$01
    sta.l !VDOLL
    lda #$00
    sta.l !VDAGE
    ldx #$07
-   sta.l !SHA,x
    dex
    bpl -
    lda.l !CXP+1
    dec a
    and #$E0
    sec
    sbc #$30
    bpl +
    lda #$10
+   cmp #$71
    bcc +
    lda #$70
+   sta.l !CT0
    ldx #$06
-   lda.l !CT0
    sta.l !SHX+1,x
    clc
    adc #$20
    sta.l !CT0
    lda.l !CYP+1
    sta.l !SHY+1,x
    rep #$20
    lda.w #$0000
    sta.l !SHVX,x
    lda.w #150                  ; 2.2 cells/s
    sta.l !SHVY,x
    sep #$20
    lda #$00
    sta.l !SHX,x
    sta.l !SHY,x
    dex
    dex
    bpl -
    lda #$01
    ldx #$03
-   sta.l !SHA,x
    dex
    bpl -
    rts

v_doll_tick:
    lda.l !VDOLL
    beq .out
    lda.l !VDAGE
    inc a
    sta.l !VDAGE
    cmp #28
    beq .jump
    cmp #40
    bne .out
    rep #$20
    lda.w #451                  ; charge at triple speed after 0.2 s
    bra .set
.jump:
    rep #$20
    lda.w #0
.set:
    sta.l !SHVY
    sta.l !SHVY+2
    sta.l !SHVY+4
    sta.l !SHVY+6
    sep #$20
.out:
    rts

; its ice: 6 at its ground point (Unity's fan, -65 .. 65 degrees round down)
v_ice:
    rep #$30
    ldx.w #10
-   lda.l !CXP
    sta.l !SHX,x
    lda.l !CYP
    sta.l !SHY,x
    lda.l .vx,x
    sta.l !SHVX,x
    lda.l .vy,x
    sta.l !SHVY,x
    dex
    dex
    bpl -
    sep #$30
    ldx #$05
    lda #$01
-   sta.l !SHA,x
    dex
    bpl -
    lda #$00
    sta.l !SHA+6
    sta.l !SHA+7
    rts
.vx:
    dw !VIVX
.vy:
    dw !VIVY

; its touch (a box of 2 x !VRAD at its ground point) -> !CKM; the Sun Mask's own (sun_touch) on 2-7
k_touch:
    lda.l !CKIND
    cmp #$02
    beq v_touch
    jmp sun_touch
v_touch:
    lda.l !CXP+1
    sta.l !CTX
    lda.l !CYP+1
    sec
    sbc #!VBODY
    sta.l !CTY
    lda #!VRAD
    sta.l !CRAD
    jmp touch

; blinking out, then its end (ph_sunk) at once: no Magnet Bomber
vp_blink:
    jsr tick
    beq .gone
    and #$04
    beq +
    lda #$01
+   sta.l !CVIS
    rts
.gone:
    lda #$00
    sta.l !CVIS
    sta.l !HA
    sta.l !MON
    lda #$10
    sta.l !CTIM
    lda #$00
    sta.l !CTIM+1
    lda #$08
    sta.l !CPH
    rts

; its tornado (from sun_hoam, DB = $7E, M/X 8-bit): two 16 x 16 halves (cells 9 / 10 and 12 / 13: its two pictures; 11 its end)
v_hoam:
    lda.l !VQUEEN
    beq .twister
    lda #$06
    sta.l !CT3
    lda #$00
    sta.l !CT3+1
    bra .draw
.twister:
    lda.l !HA
    cmp #$01
    beq +
    lda #!THEART+4
    sta.l !CT3
    lda #$00
    sta.l !CT3+1                ; (no upper half)
    bra ++
+   lda.l !HT
    and #$04
    lsr a
    clc
    adc #!THEART
    sta.l !CT3
    clc
    adc #$06
    sta.l !CT3+1
++
.draw:
    lda #$00
    sta.l !OTL+1
    sta.l !OFL
    lda.l !CT3
    sta.l !OTL
    rep #$20
    lda.l !HX
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFX
    lda.l !HY
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFY
    sep #$20
    jsr spr
    lda.l !CT3+1
    beq .rts
    sta.l !OTL
    rep #$20
    lda.l !OFY
    sec
    sbc.w #16
    sta.l !OFY
    sep #$20
    jsr spr
.rts:
    rts

sun_inv:
    lda.l !CINV
    beq +
    dec a
    sta.l !CINV
+   rts

; a live seat whose center is under !SRAD px from its center dies (Unity's CircleCollider2D, radius 2 units), and a
; bomb at rest or rolling under !SBRAD px from it is gone, given back to its owner (Unity's destroyBombsOnTouch: SB5's
; $C5:189E, a bomb on a cell taken away without its fire), every 3rd frame
sun_touch:
    ldx #$00
.seat:
    lda $182A,x
    clc
    adc #$08
    sec
    sbc.l !CXP+1
    jsr dabs
    cmp #!SRAD
    bcs .next
    sta.l !CT1
    lda $1872,x
    clc
    adc #$08
    sec
    sbc.l !CYP+1
    jsr dabs
    cmp #!SRAD
    bcs .next
    sta.l !CT1+1
    jsr alive
    bcc .next
    jsr dist2
    cmp.w #!SRAD*!SRAD
    sep #$20
    bcs .next
    lda.l !CKM
    ora.l bits,x
    sta.l !CKM
.next:
    inx
    cpx #$04
    bcc .seat
    lda.l !SBC
    inc a
    cmp #$03
    bcc +
    lda #$00
+   sta.l !SBC
    beq +
    rts
+   ldx #$13
.bomb:
    lda $0E40,x
    beq .nb
    lda $0E90,x
    bit #$E8
    bne .nb
    lda $0E7C,x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #$08
    sec
    sbc.l !CXP+1
    jsr dabs
    cmp #!SBRAD
    bcs .nb
    sta.l !CT1
    lda $0E7C,x
    and #$F0
    clc
    adc #$08
    sec
    sbc.l !CYP+1
    jsr dabs
    cmp #!SBRAD
    bcs .nb
    sta.l !CT1+1
    jsr dist2
    cmp.w #!SBRAD*!SBRAD
    sep #$20
    bcs .nb
    phx
    lda $0E7C,x
    jsl $C5189E
    plx
.nb:
    dex
    bpl .bomb
    rts

; A - B (8-bit, carry from the SBC) -> its size
dabs:
    bcs +
    eor #$FF
    inc a
+   rts

; !CT1 / !CT1+1 = |dx| / |dy| -> A (M 16-bit on return) = dx^2 + dy^2 (the multiplier)
dist2:
    lda.l !CT1
    sta.l $004202
    sta.l $004203
    nop
    nop
    nop
    nop
    rep #$20
    lda.l $004216
    sta.l !CT2
    sep #$20
    lda.l !CT1+1
    sta.l $004202
    sta.l $004203
    nop
    nop
    nop
    nop
    rep #$20
    lda.l $004216
    clc
    adc.l !CT2
    rts

; diagonal, turned back at the box's sides (SunMaskMovement: ForceDiagonal, a bounce)
bounce:
    ldx #$00
    jsr .axis
    ldx #$02
.axis:
    rep #$20
    lda.l !CXP,x
    clc
    adc.l !CVX,x
    cmp.l sun_lo,x
    bcs +
    lda.l sun_lo,x
    bra .back
+   cmp.l sun_hi,x
    bcc .set
    lda.l sun_hi,x
.back:
    pha
    lda.l !CVX,x
    eor.w #$FFFF
    inc a
    sta.l !CVX,x
    pla
.set:
    sta.l !CXP,x
    sep #$20
    rts
sun_lo:
    dw !SXLO<<8, !SYLO<<8
sun_hi:
    dw !SXHI<<8, !SYHI<<8

; angry (its heart was burnt), Unity's AngryRoutine: !SAST 0 still !SFRZ frames, 1 a clockwise circle of !SARAD px
; from where it is, toward its target (!SACIRC frames), 2 after it !SACHT frames (aim taken every !SARET frames, turning
; at most !SATMIN + 4 x distance 1/256 of a turn a frame, !SAVNEAR + 5/8 x distance 1/256 px a frame (at least !SAVMIN):
; slower than a walking bomber when near), 3 still !SASTOP frames (its walking face for the last half); then its bounce.
; Target: the nearest seat when it gets angry (!SATG); it gone, the chase ends.
angry:
    lda.l !SAST
    cmp #$03
    bne .face
    lda.l !SAT
    cmp #!SASTOP/2
    bcs .face
    lda #!PWALK
    sta.l !CWANT
    bra .state
.face:
    lda.l !CWANT                ; its 3 angry faces in turns, the next one wanted once the last is on the screen
    cmp #!PANGRY                ; (a face takes 4 frames into the hidden BG2 buffer: 4 frames each; Unity: 0.05 s)
    bcc .first
    lda.l !CSHOW
    tax
    lda.l !CPIC,x
    cmp.l !CWANT
    bne .state
    inc a
    cmp #!PANGRY+3
    bcc +
.first:
    lda #!PANGRY
+   sta.l !CWANT
.state:
    lda.l !SAST
    asl a
    tax
    jmp (.st,x)
.st:
    dw .still, .circle, .chase, .stop

.still:
    jsr .dec
    bne .rts
    lda.l !SATG
    tay
    jsr alive_y
    bcs +
    jmp .tostop
+
    jsr aim
    sta.l !SAA0
    clc                         ; center = here - !SARAD toward it
    adc #$80
    jsr .ofs                    ; !CT0 / !CT1 = !SARAD (cos, sin) of A
    rep #$20
    lda.l !CXP+1
    and.w #$00FF
    clc
    adc.l !CT0
    sta.l !SACX
    lda.l !CYP+1
    and.w #$00FF
    clc
    adc.l !CT1
    sta.l !SACY
    lda.w #$0000
    sta.l !SATH
    lda.w #!SACIRC
    sta.l !SAT
    sep #$20
    lda #$01
    sta.l !SAST
.rts:
    rts
.tostop:
    rep #$20
    lda.w #!SASTOP
    sta.l !SAT
    sep #$20
    lda #$03
    sta.l !SAST
    rts

.circle:
    rep #$20
    lda.l !SATH
    clc
    adc.w #!SACSTEP
    sta.l !SATH
    sep #$20
    xba
    clc
    adc.l !SAA0
    jsr .ofs
    rep #$20
    lda.l !SACX
    clc
    adc.l !CT0
    xba
    and.w #$FF00
    ldx #$00
    jsr .clamp
    lda.l !SACY
    clc
    adc.l !CT1
    xba
    and.w #$FF00
    ldx #$02
    jsr .clamp
    sep #$20
    jsr .dec
    bne .rts
    lda.l !SATG
    tay
    jsr alive_y
    bcs +
    jmp .tostop
+
    jsr aim
    sta.l !SADS
    sta.l !SAAN+1
    lda #$00
    sta.l !SAAN
    sta.l !SART
    rep #$20
    lda.w #!SACHT
    sta.l !SAT
    sep #$20
    lda #$02
    sta.l !SAST
    rts

.chase:
    lda.l !SATG
    tay
    jsr alive_y
    bcs +
    jmp .tostop
+
    lda.l !SART
    dec a
    bpl +
    jsr aim
    sta.l !SADS
    lda #!SARET-1
+   sta.l !SART
    lda.l !SADI                 ; distance (px), up to 112 (Unity's 7 units)
    cmp #112
    bcc +
    lda #112
+   sta.l !CT2
    rep #$20                    ; turn: !SATMIN + 4 d (1/256 of 1/256 of a turn)
    and.w #$00FF
    asl a
    asl a
    clc
    adc.w #!SATMIN
    sta.l !CT3
    lda.l !SADS-1               ; (high byte: the angle wanted)
    and.w #$FF00
    sec
    sbc.l !SAAN
    bmi .left
    cmp.l !CT3
    bcc +
    lda.l !CT3
    bra +
.left:
    eor.w #$FFFF
    inc a
    cmp.l !CT3
    bcc ++
    lda.l !CT3
++  eor.w #$FFFF
    inc a
+   clc
    adc.l !SAAN
    sta.l !SAAN
    lda.l !CT2                  ; speed: !SAVNEAR + 5/8 d, at least !SAVMIN
    and.w #$00FF
    sta.l !CT0
    asl a
    asl a
    adc.l !CT0
    lsr a
    lsr a
    lsr a
    clc
    adc.w #!SAVNEAR
    cmp.w #!SAVMIN
    bcs +
    lda.w #!SAVMIN
+   sep #$20
    sta.l !CT2
    lda.l !SAAN+1
    clc
    adc #$40
    jsr mulsin
    clc
    adc.l !CXP
    ldx #$00
    jsr .wall
    sep #$20
    lda.l !SAAN+1
    jsr mulsin
    clc
    adc.l !CYP
    ldx #$02
    jsr .wall
    sep #$20
    jsr .dec
    bne +
    jmp .tostop
+   rts

.stop:
    jsr .dec
    bne +
    rep #$20
    lda.w #$0000
    sta.l !SANG
    sep #$20
    lda #!PWALK
    sta.l !CWANT
+   rts

; frames left - 1 (word) -> Z
.dec:
    rep #$20
    lda.l !SAT
    dec a
    sta.l !SAT
    sep #$20
    rts

; A (M 16-bit) = new x / y (X = 0 / 2): kept in its box
.clamp:
    cmp.l sun_lo,x
    bcs +
    lda.l sun_lo,x
+   cmp.l sun_hi,x
    bcc +
    lda.l sun_hi,x
+   sta.l !CXP,x
    rts

; A (M 16-bit) = new x / y (X = 0 / 2): off its box it comes back in, its way mirrored (Unity's ResolveAngryChaseBounds)
.wall:
    cmp.l sun_lo,x
    bcs +
    lda.l sun_lo,x
    bra .mirror
+   cmp.l sun_hi,x
    bcc .ok
    lda.l sun_hi,x
.mirror:
    sta.l !CXP,x
    sep #$20
    lda #$00                    ; x: 128 - angle; y: - angle
    cpx #$00
    bne +
    lda #$80
+   sec
    sbc.l !SAAN+1
    sta.l !SAAN+1
    lda #$00
    cpx #$00
    bne +
    lda #$80
+   sec
    sbc.l !SADS
    sta.l !SADS
    rts
.ok:
    sta.l !CXP,x
    rts

; A = angle -> !CT0 / !CT1 = !SARAD cos / sin (pixels, words)
.ofs:
    pha
    clc
    adc #$40
    jsr mulsin_r
    sta.l !CT0
    sep #$20
    pla
    jsr mulsin_r
    sta.l !CT1
    sep #$20
    rts

; A (8-bit) = angle, !CT2 = factor (mulsin_r: !SARAD) -> A (M 16-bit on return) = factor sin(angle) / 128, signed
; (the multiplier $4202: only the main loop uses it)
mulsin:
    tax
    lda.l !CT2
    bra +
mulsin_r:
    tax
    lda #!SARAD
+   sta.l $004202
    lda.l sintab,x
    ldx #$00
    cmp #$00
    bpl +
    eor #$FF
    inc a
    ldx #$01
+   sta.l $004203
    rep #$20                    ; (8 cycles)
    nop
    nop
    nop
    lda.l $004216
    asl a
    xba
    and.w #$00FF
    cpx #$01
    bne +
    eor.w #$FFFF
    inc a
+   rts

; seat Y alive -> C (keeps X, Y)
alive_y:
    phx
    tyx
    jsr alive
    plx
    rts

; Y = seat -> A = the angle toward it (0 right, 64 down), !SADI = its distance (px, about max + min / 2, up to 255)
aim:
    lda $182A,y
    clc
    adc #$08
    sta.l !CT0
    lda #$00
    rol a
    sta.l !CT0+1
    lda $1872,y
    clc
    adc #$08
    sta.l !CT1
    lda #$00
    rol a
    sta.l !CT1+1
    rep #$20
    lda.l !CXP
    xba
    and.w #$00FF
    sta.l !CT2
    lda.l !CT0
    sec
    sbc.l !CT2
    sta.l !CT0                  ; dx
    lda.l !CYP
    xba
    and.w #$00FF
    sta.l !CT2
    lda.l !CT1
    sec
    sbc.l !CT2
    sta.l !CT1                  ; dy
    jsr .abs
    lsr a
    sta.l !CT3                  ; |dy| / 2
    lda.l !CT0
    jsr .abs
    lsr a
    sta.l !CT2                  ; |dx| / 2
    sep #$20
    lda #$00
    sta.l !SATMP
    rep #$20
    lda.l !CT2
    cmp.l !CT3
    bcc +
    beq +
    pha                         ; |dx| > |dy|: min in !CT2, max in !CT3
    lda.l !CT3
    sta.l !CT2
    pla
    sta.l !CT3
    sep #$20
    lda #$01
    sta.l !SATMP
    rep #$20
+   lda.l !CT3
    asl a
    clc
    adc.l !CT2
    cmp.w #$0100
    bcc +
    lda.w #$00FF
+   sep #$20
    sta.l !SADI
    lda.l !CT3
    bne +
    lda #$40                    ; on it
    rts
+   rep #$20
    lda.l !CT2                  ; min * 32 / max (the divider $4204)
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l $004204
    sep #$20
    lda.l !CT3
    sta.l $004206
    nop                         ; (16 cycles)
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    lda.l $004214
    tax
    lda.l atantab,x
    sta.l !CT2
    lda.l !SATMP                ; |dx| > |dy|: that angle, else 64 - it
    bne +
    lda #$40
    sec
    sbc.l !CT2
    sta.l !CT2
+   lda.l !CT0+1                ; dx < 0: 128 - a
    bpl +
    lda #$80
    sec
    sbc.l !CT2
    sta.l !CT2
+   lda.l !CT1+1                ; dy < 0: - a
    bpl +
    lda #$00
    sec
    sbc.l !CT2
    rts
+   lda.l !CT2
    rts
.abs:
    bpl +
    eor.w #$FFFF
    inc a
+   rts

sintab:                         ; 127 sin(2 pi i / 256): angle 0 right, 64 down (screen y)
    db 0, 3, 6, 9, 12, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46
    db 49, 51, 54, 57, 60, 63, 65, 68, 71, 73, 76, 78, 81, 83, 85, 88
    db 90, 92, 94, 96, 98, 100, 102, 104, 106, 107, 109, 111, 112, 113, 115, 116
    db 117, 118, 120, 121, 122, 122, 123, 124, 125, 125, 126, 126, 126, 127, 127, 127
    db 127, 127, 127, 127, 126, 126, 126, 125, 125, 124, 123, 122, 122, 121, 120, 118
    db 117, 116, 115, 113, 112, 111, 109, 107, 106, 104, 102, 100, 98, 96, 94, 92
    db 90, 88, 85, 83, 81, 78, 76, 73, 71, 68, 65, 63, 60, 57, 54, 51
    db 49, 46, 43, 40, 37, 34, 31, 28, 25, 22, 19, 16, 12, 9, 6, 3
    db 0, -3, -6, -9, -12, -16, -19, -22, -25, -28, -31, -34, -37, -40, -43, -46
    db -49, -51, -54, -57, -60, -63, -65, -68, -71, -73, -76, -78, -81, -83, -85, -88
    db -90, -92, -94, -96, -98, -100, -102, -104, -106, -107, -109, -111, -112, -113, -115, -116
    db -117, -118, -120, -121, -122, -122, -123, -124, -125, -125, -126, -126, -126, -127, -127, -127
    db -127, -127, -127, -127, -126, -126, -126, -125, -125, -124, -123, -122, -122, -121, -120, -118
    db -117, -116, -115, -113, -112, -111, -109, -107, -106, -104, -102, -100, -98, -96, -94, -92
    db -90, -88, -85, -83, -81, -78, -76, -73, -71, -68, -65, -63, -60, -57, -54, -51
    db -49, -46, -43, -40, -37, -34, -31, -28, -25, -22, -19, -16, -12, -9, -6, -3
atantab:                        ; 256 / (2 pi) atan(i / 32), i = 0-32
    db 0, 1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 25, 26, 27, 28, 29, 29, 30, 31, 31, 32

; the eyes toward the nearest live player, in 8 directions (0 right, then counterclockwise)
sun_look:
    jsr target
    cpy #$FF
    bne +
    rts
+   lda $182A,y
    clc
    adc #$08
    sta.l !CT0
    lda #$00
    rol a
    sta.l !CT0+1
    lda $1872,y
    clc
    adc #$08
    sta.l !CT1
    lda #$00
    rol a
    sta.l !CT1+1
    rep #$20
    lda.l !CXP
    xba
    and.w #$00FF
    sta.l !CT2
    lda.l !CT0
    sec
    sbc.l !CT2
    sta.l !CT0                  ; dx
    lda.l !CYP
    xba
    and.w #$00FF
    sta.l !CT2
    lda.l !CT1
    sec
    sbc.l !CT2
    sta.l !CT1                  ; dy
    bpl +
    eor.w #$FFFF
    inc a
+   sta.l !CT3                  ; |dy|
    lda.l !CT0
    bpl +
    eor.w #$FFFF
    inc a
+   sta.l !CT2                  ; |dx|
    lda.l !CT3
    asl a
    cmp.l !CT2
    bcs .notx
    ldx #$00                    ; |dx| > 2 |dy|: right / left
    lda.l !CT0
    bpl .set
    ldx #$04
    bra .set
.notx:
    lda.l !CT2
    asl a
    cmp.l !CT3
    bcs .diag
    ldx #$02                    ; |dy| > 2 |dx|: up / down
    lda.l !CT1
    bmi .set
    ldx #$06
    bra .set
.diag:
    lda.l !CT0
    bmi .left
    ldx #$01
    lda.l !CT1
    bmi .set
    ldx #$07
    bra .set
.left:
    ldx #$03
    lda.l !CT1
    bmi .set
    ldx #$05
.set:
    sep #$20
    txa
    sta.l !SDIR
    rts

; the wink: 8 stars from !SSTAR px around its center (Unity's StarDirs, starSpeed 6 units / s)
sun_stars:
    rep #$30
    ldx.w #14
-   lda.l !CXP
    clc
    adc.l .dx,x
    sta.l !SHX,x
    lda.l !CYP
    clc
    adc.l .dy,x
    sta.l !SHY,x
    lda.l .vx,x
    sta.l !SHVX,x
    lda.l .vy,x
    sta.l !SHVY,x
    dex
    dex
    bpl -
    sep #$30
    ldx #$07
    lda #$01
-   sta.l !SHA,x
    dex
    bpl -
    rts
.dx:
    dw !SSTAR<<8, !SSTARD<<8, 0, -!SSTARD<<8, -!SSTAR<<8, -!SSTARD<<8, 0, !SSTARD<<8
.dy:
    dw 0, -!SSTARD<<8, -!SSTAR<<8, -!SSTARD<<8, 0, !SSTARD<<8, !SSTAR<<8, !SSTARD<<8
.vx:
    dw !SV, !SVD, 0, -!SVD, -!SV, -!SVD, 0, !SVD
.vy:
    dw 0, -!SVD, -!SV, -!SVD, 0, !SVD, !SV, !SVD

; the kiss: a heart at its center, !SHLIFE frames
sun_heart:
    rep #$20
    lda.l !CXP
    sta.l !HX
    lda.l !CYP
    clc
    adc.w #!SHDY<<8
    sta.l !HY
    lda.w #!SHLIFE
    sta.l !HT
    sep #$20
    lda #$01
    sta.l !HA
    rts

; every frame: the heart flies after the nearest player (harmless: Unity's ignorePlayerLayer); a flame on its
; cell breaks it (!HA 2-17: its breaking picture) and makes the boss angry; its life over, it is gone
heart:
    lda.l !HA
    bne +
    rts
+   cmp #$01
    beq .fly
    inc a
    cmp #18
    bcc +
    lda #$00
+   sta.l !HA
    rts
.fly:
    rep #$20
    lda.l !HT
    dec a
    sta.l !HT
    sep #$20
    bne +
    lda #$00
    sta.l !HA
    rts
+   lda.l !CKIND                ; 3-8's tornado: it kills (Unity's FreezerVenusProjectile)
    cmp #$02
    bne +
    lda.l !HX+1
    sta.l !CTX
    lda.l !HY+1
    sta.l !CTY
    lda #!VRAD
    sta.l !CRAD
    jsr touch
+   lda.l !HY+1
    cmp #$D0
    bcs .move
    ldx #$03                    ; a flame on a cell under any corner of its 16 x 16 (Unity: its collider in an explosion)
.corner:
    lda.l !HY+1
    clc
    adc.l .cy,x
    and #$F0
    sta.l !CT0
    lda.l !HX+1
    clc
    adc.l .cx,x
    lsr a
    lsr a
    lsr a
    lsr a
    ora.l !CT0
    phx
    tax
    lda $1052,x
    plx
    and #$04
    bne .burnt
    dex
    bpl .corner
    bra .move
.burnt:
    lda #$02
    sta.l !HA
    lda.l !CKIND                ; (3-8's tornado: only gone)
    cmp #$02
    bne +
    rts
+   lda.l !CPH                  ; angry in its fight, also when the same flame hurt it (hurt, then angry)
    cmp #$03
    beq ++
    cmp #$04
    bne +
++  jsr target                  ; its target: the nearest seat (Unity: the bomb's owner)
    cpy #$FF
    beq +
    tya
    sta.l !SATG
    lda #$01
    sta.l !SANG
    lda #$00
    sta.l !SANG+1
    sta.l !SPOSE
    sta.l !SAF
    sta.l !SAST
    lda.b #!SFRZ
    sta.l !SAT
    lda #$00
    sta.l !SAT+1
+   rts
.move:
    jsr target
    cpy #$FF
    beq .rts
    lda $182A,y
    clc
    adc #$08
    ldx #$00
    jsr .sign
    sta.l !CT0
    lda $1872,y
    clc
    adc #$08
    ldx #$02
    jsr .sign
    sta.l !CT0+1
    ldx #$00                    ; (diagonal: each axis / sqrt 2)
    lda.l !CT0
    beq +
    lda.l !CT0+1
    beq +
    ldx #$02
+   lda.l !CKIND                ; (3-8's tornado: its own speed)
    cmp #$02
    bne +
    inx
    inx
    inx
    inx
+   rep #$20
    lda.l .speed,x
    sta.l !CT1
    sep #$20
    ldx #$00
    lda.l !CT0
    jsr .axis
    ldx #$02
    lda.l !CT0+1
.axis:                          ; A = 0 stay, 1 +, 2 -
    beq .rts
    cmp #$02
    rep #$20
    lda.l !CT1
    bcc +
    eor.w #$FFFF
    inc a
+   clc
    adc.l !HX,x
    sta.l !HX,x
    sep #$20
.rts:
    rts
.sign:                          ; A = the player's coordinate (X = 0 x, 2 y) -> 0 here, 1 more, 2 less
    cmp.l !HX+1,x
    beq .zero
    lda #$01
    bcs +
    inc a
+   rts
.zero:
    lda #$00
    rts
.speed:
    dw !SHV, !SHVD, !VTV, !VTVD
.cx:
    db -6, 6, -6, 6
.cy:
    db -6, -6, 6, 6

; OAM (from clown_oam, DB = $7E, M/X 8-bit): its eyes behind the face, its heart
sun_oam:
    lda #$02                    ; (sun_nmi: its OBJ first)
    sta.l !SROT
    jsr sun_hoam                ; (OAM order: its heart over its eyes)
    jsr sun_moam
    lda.l !CKIND                ; (3-8's Freezer Venus: no eyes)
    cmp #$02
    beq +
    jsr sun_eyes
+
    lda.l !CPH                  ; then its BG2 buffer and BG2 on / off from the same state as the eyes, for sun_nmi
    cmp #$08                    ; to set in the NMI that sends this OAM (SB5's line IRQ sends $0369 / $030F every
    bcs .rts                    ; frame, its NMI the OAM only after a whole main loop: set here, a lag frame showed
    lda.l !CSHOW                ; the face without its eyes or the eyes alone)
    beq +
    lda #!CSC1
    bra ++
+   lda #!CSC0
++  sta.l !SSC
    lda.l !CVIS
    sta.l !SVIS
    lda #$01
    sta.l !SAPP
.rts:
    rts

sun_eyes:
    lda.l !CVIS                 ; with its face, always (phases 1-6; the HUD's lines hide both)
    bne +
    rts
+   lda.l !CPH
    beq .none
    cmp #$07
    bcc +
.none:
    rts
+   lda #$20
    sta.l !OPRI
    lda #$00
    sta.l !OTL+1
    ldx #$06                    ; its fatal hit on: its death eyes, looking down
    lda.l !CPH
    cmp #$05
    bcs .dir
    lda.l !CSHOW                ; the damaged eyes with the damaged face on the screen (not before its upload is over)
    tax
    lda.l !CPIC,x
    cmp #!PHURT
    bne +
    lda #!TEYEHURT
    sta.l !OTL
    lda #$00
    sta.l !OFL
    lda #$40
    bra ++
+   lda.l !SDIR
    and #$07
    tax
.dir:
    lda.l .tile,x
    sta.l !OTL
    lda.l .flip,x
    sta.l !OFL
    lda #$00
++  sta.l !CT3+1                ; the right eye's flip (the hurt eye is mirrored)
    rep #$20
    lda.l !CXP
    xba
    and.w #$00FF
    sec
    sbc.w #!SEYEX+8
    sta.l !OFX
    lda.l !OTL                  ; (the damaged eye is wider apart: its holes)
    and.w #$00FF
    cmp.w #!TEYEHURT
    bne +
    lda.l !OFX
    sec
    sbc.w #!SEYEXH-!SEYEX
    sta.l !OFX
+   lda.l !CYP
    xba
    and.w #$00FF
    cmp.w #$00C0                ; (above the field, coming down)
    bcc +
    ora.w #$FF00
+   sec
    sbc.w #!SEYEY+8
    sta.l !OFY
    sep #$20
    lda.l !CSHOW                ; the face on screen: its eye holes are !SEYEUP higher on the angry ones (Unity's
    tax                         ; angryEyesYOffset), !SEYEUPH on the damaged one
    lda.l !CPIC,x
    ldx #!SEYEUPH
    cmp #!PHURT
    beq +
    ldx #!SEYEUP
    cmp #!PANGRY
    bcc ++
    cmp #!PANGRY+3
    bcs ++
+   txa                         ; (!CT3+1 holds the right eye's flip)
    sta.l !CT2
    lda #$00
    sta.l !CT2+1
    rep #$20
    lda.l !OFY
    sec
    sbc.l !CT2
    sta.l !OFY
    sep #$20
++  jsr spr
    rep #$20
    lda.l !OTL
    and.w #$00FF
    cmp.w #!TEYEHURT
    lda.w #2*!SEYEX
    bcc +
    lda.w #2*!SEYEXH
+   clc
    adc.l !OFX
    sta.l !OFX
    sep #$20
    lda.l !OFL
    eor.l !CT3+1
    sta.l !OFL
    jsr spr
    lda #$30
    sta.l !OPRI
    rts
.tile:                          ; 0 right, 1 up right, 2 up, 3 up left, 4 left, 5 down left, 6 down, 7 down right
    db !TEYE+2, !TEYE, !TEYE+4, !TEYE, !TEYE+2, !TEYE, !TEYE+4, !TEYE
.flip:
    db $40, $40, $00, $00, $00, $80, $80, $C0

sun_hoam:
    lda.l !HA
    beq .rts
    lda.l !CKIND
    cmp #$02
    bne .heart
    jmp v_hoam
.heart:
    lda.l !HA
    cmp #$01
    beq +
    lda #!THEART+4              ; breaking
    bra ++
+   lda.l !HT
    and #$08
    lsr a
    lsr a
    clc
    adc #!THEART
++  sta.l !OTL
    lda #$00
    sta.l !OTL+1
    sta.l !OFL
    rep #$20
    lda.l !HX
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFX
    lda.l !HY
    xba
    and.w #$00FF
    sec
    sbc.w #8
    sta.l !OFY
    sep #$20
    jsr spr
.rts:
    rts

; picture !CSHW into buffer !CT3 (features/sunmask.py): its tiles in queue entries of 8, then its 12 rows of map
; words (+ the buffer's first tile); the rest of the 32 x 32 map stays blank (clown_start). M/X 8-bit.
sun_loadpic:
    phb
    lda.l !VSDB                 ; (the Sun Mask's or the Freezer Venus's pictures)
    pha
    plb
    rep #$30
    lda.l !CT3
    and.w #$00FF
    beq +
    lda.w #!CBUF1
    bra ++
+   lda.w #!CBUF0
++  sta.l !CQV
    lsr a
    lsr a
    lsr a
    lsr a
    sta.l !CT0                  ; the buffer's first tile
    lda.l !CSHW
    and.w #$00FF
    asl a
    clc
    adc.l !VSDA
    tax
    lda.w $0000,x
    clc
    adc.l !VSDA
    tay
    lda.w $0000,y
    and.w #$00FF
    sta.l !CMS                  ; tiles left
    iny
    tya
    sta.l !CMP                  ; -> its tile offsets
.ent:
    lda.l !CMS
    bne +
    jmp .map
+   cmp.w #8
    bcc +
    lda.w #8
+   sta.l !CMC
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.l !CQV
    sta.l $7E8004,x
    lda.l !CMC
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.l $7E8002,x
    lsr a
    clc
    adc.l !CQV
    sta.l !CQV
    txa
    clc
    adc.w #6
    tax
.tile:
    lda.l !CMP
    tay
    inc a
    inc a
    sta.l !CMP
    lda.w $0000,y
    clc
    adc.l !VSDA
    tay
!i = 0
while !i < 32
    lda.w !i,y
    sta.l $7E8000+!i,x
!i #= !i+2
endif
    txa
    clc
    adc.w #32
    tax
    lda.l !CMS
    dec a
    sta.l !CMS
    lda.l !CMC
    dec a
    sta.l !CMC
    beq +
    jmp .tile
+   txa
    and.w #$3FFF
    sta.l $7E0357
    jmp .ent
.map:
    lda.l !CT3
    and.w #$00FF
    beq +
    lda.w #$4C00
    bra ++
+   lda.w #$4800
++  sta.l !CQV
    lda.w #12
    sta.l !CMR
    lda.l !CMP
    tay
.row:
    lda.l $7E0357
    tax
    lda.w #$0084
    sta.l $7E8000,x
    lda.w #24
    sta.l $7E8002,x
    lda.l !CQV
    sta.l $7E8004,x
    clc
    adc.w #32
    sta.l !CQV
!i = 0
while !i < 24
    lda.w !i,y
    beq +
    clc
    adc.l !CT0
+   sta.l $7E8006+!i,x
!i #= !i+2
endif
    tya
    clc
    adc.w #24
    tay
    txa
    clc
    adc.w #30
    and.w #$3FFF
    sta.l $7E0357
    lda.l !CMR
    dec a
    sta.l !CMR
    beq +
    jmp .row
+   plb
    lda.l $7E0357
    sta.l !CQEND
    sep #$30
    rts

print "SYM sun_start ", hex(sun_start)
print "SYM sun_nmi ", hex(sun_nmi)

print "SYM clown_hold ", hex(!CHOLD)
print "SYM clown_killseats ", hex(killseats)

; ---------------------------------------------------------------------------
; SB1 2-1's enemies in World 1's 1-2, moved as SB1 moves them (SB1 ROM, objects $1000+$40*n; docs/ROM_MAP.md
; "SB1's 2-1 enemies"): sb1_spring / sb1_pot / sb1_face are the actor routines of their records (types 02,
; 03, 06; called through JML [$A5], X = actor, Y = object, M/X 8-bit, DB = $80, RTL). Every frame: SB5's
; contact and flame step ($C3:4B7B, as SB5's walker $C3:4B5A), then SB1's brain and step, then SB5's sprite
; position and cell bit ($C3:4CFC). SB1's coordinates are SB5's + 8 (cell centers), its directions 0 up,
; 1 right, 2 down, 3 left (SB5's facing: 4, 1, 2, 3). SB1's step ($C6:360E): 1/2 px a frame (speed 0 of
; $C6:36BB), first 1 px toward the center of the column (row) when going up or down (sideways); a step
; that ends within 16 px of another enemy is taken back, and then 1 time in 4 (a random direction equal to
; its own) or when the way on is shut it turns around. A cell shuts the way ($C6:1562-$15CE: the next cell
; once the center is reached) when its $1052 has the kind's bits: SB5's enemy mask $E8 for SB1's $E0
; (walls, soft blocks, bombs), $C8 for the pot's $A0 (it goes through soft blocks). Animations restart at
; every new direction after a step (SB1 $C6:2814).
;   spring head ($C6:3947): straight on; at a wall, across toward the nearest live player (|dx| + |dy|,
;     $C6:39C0) when that way is open and the player is not in line, else a quarter turn clockwise;
;   pot ($C6:37B0): every 16-79 frames, on a cell's center, a random direction; at a wall a random one;
;   clown face ($C6:3774): at a wall turns around, every 3-6th wall a quarter turn clockwise instead.
; SB1 4-4's UFO and bomb robot and SB1 4-2's horned robot in World 1's 1-4 (types $35, $36, $04):
;   UFO ($C6:74C5, brain $C6:383A): on every cell's center (every other frame there, $21) and at a wall, across
;     toward the nearest live player when that way is open and the player is not in line, else straight on,
;     a quarter turn clockwise when that is shut;
;   bomb robot ($C6:5FDE): the clown face's brain at speed 2 (1.5 px a frame, $21 = $40);
;   horned robot ($C6:5A34, brain $C6:3ADF): a live player within 12 px across and 80 px along its way, or
;     along the other axis (that one first when going up / down), not behind it and that way open: it turns
;     that way, stops on the cell's center for 32 frames (its animation turns) and then runs at speed 1 (1 px
;     a frame) while the player stays in sight; nobody in sight -> straight on, at a wall the clown face's
;     turn ($C6:3807).
; Speeds ($C6:36BB): 0 = 1/2 px, 1 = 1 px, 2 = 1 1/2 px a frame.
!WSET  = $7FF700          ; per actor (24 bytes each): $A5 once set up
!WDIR  = $7FF718          ; SB1 direction
!WT    = $7FF730          ; SB1's $21: the pot's turn timer, the face's walls left
!WLAST = $7FF748          ; SB1's $22: direction of the animation shown ($FF: none yet)
!WKIND = $7FF760          ; scratch: 0 spring, 1 pot, 2 face
!WMASK = $7FF761          ; scratch: $1052 bits that shut the way
!WSAV  = $7FF762          ; scratch: x sub, x, y sub, y before a step
!WNEW  = $7FF766          ; scratch: direction tried
!WBEST = $7FF767          ; scratch: nearest seat
!WDIST = $7FF768          ; scratch: its distance (word)
!WTMP  = $7FF76A          ; scratch (word)
!WSX   = $7FF76C          ; scratch: own x, y, actor
!WSY   = $7FF76D
!WSELF = $7FF76E
!WNEAR = $7FF76F          ; 1 while $C3:4B7B runs for one of these: co-op's c3_near skips far seats
!WSPD  = $7FF770          ; per actor: SB1's $19 speed (0-2)
!WSEEN = $7FF788          ; per actor: horned robot, frames seeing a player on a center (SB1's $30)
!WADX  = $7FF7A0          ; scratch: |dx|, |dy| to a seat, player at or right of / below it
!WADY  = $7FF7A1
!WSGX  = $7FF7A2
!WSGY  = $7FF7A3
!WSEAT = $7FF7A4          ; scratch: seat looked at
!WLX   = $7FF7AE          ; $0069 (main loop passes) when !WLIST was built
!WLV   = $7FF7AF          ; $A5: !WLIST built
!WLIST = $7FF7B0          ; enemy actors this frame, $FF-terminated (24 at most + 1)


; 3-1's fly (Unity's FlyMovimentController = the ghost's: over the soft blocks, not over walls, bombs or the cores, which are
; no Destructibles): SB5's walker with the soft blocks' bit ($20) out of its cell mask $167A, but with a core right ahead
sb6_fly:
    lda $1632,x                 ; facing: 1 right, 2 down, 3 left, 4 up
    and #$07
    phx
    tax
    lda.l .ahead,x
    plx
    clc
    adc $16AA,x
    cmp #!CORE0
    beq .core
    cmp #!CORE1
    beq .core
    lda $167A,x
    and #$DF
    bra +
.core:
    lda $167A,x
    ora #$20
+   sta $167A,x
    jml $C34B5A
.ahead:
    db $00,$01,$10,$FF,$F0,$00,$00,$00

sb1_spring:
    lda #$00
    bra sb1w
sb1_pot:
    lda #$01
    bra sb1w
sb1_face:
    lda #$02
    bra sb1w
sb1_ufo:
    lda #$03
    bra sb1w
sb1_bot:
    lda #$04
    bra sb1w
sb1_horn:
    lda #$05
sb1w:
    sta.l !WKIND
    lda $0E20
    ora $0E21
    beq +
    jml $C34C13                 ; stop-watch: SB5's frozen enemy (contact and flames only), as $C5:4319
+   stz $1FF2
    lda #$01
    sta.l !WNEAR
    %c3($C34B7B)                ; contact with the players, flames
    lda #$00                    ; (keeps C)
    sta.l !WNEAR
    bcc +
    rtl                         ; dead
+   lda.l !WSET,x
    cmp #$A5
    beq +
    jsr wsetup
+   lda.l !WKIND
    beq .spring
    cmp #$01
    beq .pot
    cmp #$03
    beq .ufo
    cmp #$05
    beq .horn
    jsr face                    ; clown face, bomb robot
    bra .done
.horn:
    jsr horn
    bra .done
.ufo:
    jsr ufo
    bra .done
.pot:
    jsr pot
    bra .done
.spring:
    jsr spring
.done:
    lda.l !WDIR,x               ; SB5's facing
    bne +
    lda #$04
+   sta $1632,x
    %c3($C34CFC)                ; sprite position, the cell's enemy bit
    rtl

; first frame: SB1's start (every enemy facing down, its animation from the start; $21 = $40 for the pot and
; the bomb robot, 1 for the UFO, else 3; $22 = $FF; speed 2 for the bomb robot, else 0), whole pixels
wsetup:
    lda #$A5
    sta.l !WSET,x
    lda #$02
    sta.l !WDIR,x
    lda #$FF
    sta.l !WLAST,x
    lda #$00
    sta.l !WSPD,x
    sta.l !WSEEN,x
    phx
    lda.l !WKIND
    tax
    lda.l .t21,x
    plx
    sta.l !WT,x
    lda.l !WKIND
    cmp #$04
    bne +
    lda #$02
    sta.l !WSPD,x
+   stz $1812,x
    stz $185A,x
    lda #$02
    jmp anim
.t21:
    db $03, $40, $03, $01, $40, $03

spring:
    lda #$E8
    sta.l !WMASK
    lda.l !WDIR,x
    jsr blocked
    bne .wall
    jsr step
    bcs +
    jsr show
+   rts
.wall:
    jsr nearest
    bcc .turn
    lda.l !WDIR,x
    lsr a
    bcs .across
    lda $182A,y                 ; going up / down: right or left toward the player
    cmp $182A,x
    beq .turn
    lda #$01
    bcs .try
    lda #$03
    bra .try
.across:
    lda $1872,y                 ; going right / left: down or up
    cmp $1872,x
    beq .turn
    lda #$02
    bcs .try
    lda #$00
.try:
    sta.l !WNEW
    jsr blocked
    bne .turn
    lda.l !WNEW
    sta.l !WDIR,x
    rts
.turn:
    lda.l !WDIR,x
    inc a
    and #$03
    sta.l !WDIR,x
    rts

pot:
    lda #$C8
    sta.l !WMASK
    lda.l !WT,x
    dec a
    sta.l !WT,x
    bne .go
    inc a
    sta.l !WT,x
    lda $182A,x                 ; only on a cell's center
    ora $1872,x
    and #$0F
    bne .go
    jsl $C01DC4
    and #$3F
    clc
    adc #$10
    sta.l !WT,x
    jsl $C01DC4
    and #$03
    sta.l !WDIR,x
.go:
    lda.l !WDIR,x
    jsr blocked
    beq +
    jsl $C01DC4
    and #$03
    sta.l !WDIR,x
    rts
+   jsr step
    bcs +
    jsr show
+   rts

face:
    lda #$E8
    sta.l !WMASK
    lda.l !WDIR,x
    jsr blocked
    beq facego
; at a wall (SB1 $C6:3807): $21 - 1; not 0 = turn around, 0 = quarter turn clockwise and $21 = 3-6
facewall:
    lda.l !WT,x
    dec a
    sta.l !WT,x
    bne .back
    lda.l !WDIR,x
    inc a
    and #$03
    sta.l !WDIR,x
    jsl $C01DC4
    and #$03
    clc
    adc #$03
    sta.l !WT,x
    rts
.back:
    lda.l !WDIR,x
    eor #$02
    sta.l !WDIR,x
    rts
facego:
    jsr step
    bcs +
    jsr show
+   rts

;   UFO (SB1 $C6:383A)
ufo:
    lda #$E8
    sta.l !WMASK
    lda $182A,x                 ; on a cell's center: choose
    ora $1872,x
    and #$0F
    beq .choose
    lda.l !WDIR,x
    jsr blocked
    bne .choose
.go:
    jsr step
    bcs +
    jsr show
+   rts
.choose:
    jsr nearest                 ; (Y = seat or $FF)
    lda.l !WT,x                 ; first frame there: straight on
    bne .turn
    inc a
    sta.l !WT,x
    lda.l !WDIR,x
    jsr blocked
    beq .go
    rts
.turn:
    lda #$00
    sta.l !WT,x
    cpy #$FF
    beq .straight
    lda.l !WDIR,x
    lsr a
    bcs .across
    lda $182A,y                 ; going up / down: right or left toward the player
    cmp $182A,x
    beq .straight
    lda #$01
    bcs .try
    lda #$03
    bra .try
.across:
    lda $1872,y                 ; going right / left: down or up
    cmp $1872,x
    beq .straight
    lda #$02
    bcs .try
    lda #$00
.try:
    sta.l !WNEW
    jsr blocked
    bne .straight
    lda.l !WNEW
    sta.l !WDIR,x
    bra .go
.straight:
    lda.l !WDIR,x
    jsr blocked
    beq .go
    lda.l !WDIR,x
    inc a
    and #$03
    sta.l !WDIR,x
    rts

;   horned robot (SB1 $C6:3ADF)
horn:
    lda #$E8
    sta.l !WMASK
    jsr sees
    bcc .seen
    lda #$00
    sta.l !WSEEN,x
    lda.l !WDIR,x
    jsr blocked
    beq .go
    jmp facewall
.go:
    jsr step
    bcs +
    jsr show
+   rts
.seen:
    lda.l !WDIR,x               ; on the center across its way?
    lsr a
    bcs .row
    lda $182A,x
    bra .mid
.row:
    lda $1872,x
.mid:
    and #$0F
    bne .go
    lda.l !WSEEN,x
    inc a
    sta.l !WSEEN,x
    cmp #$20
    beq .run
    jmp show                    ; waiting: only the new way's animation
.run:
    dec a
    sta.l !WSEEN,x
    lda #$01
    sta.l !WSPD,x
    jsr step
    lda #$00                    ; (keeps C)
    sta.l !WSPD,x
    bcs +
    jsr show
+   rts

; carry clear: a live player in the horned robot's sight, its way turned toward the first one (SB1 $C6:3B64,
; P1 then P2; here every seat)
sees:
    ldy #$00
.loop:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $182A,y                 ; (quick: |dx| and |dy| < 80, one of them < 12)
    sec
    sbc $182A,x
    bcs +
    eor #$FF
    inc a
+   cmp #$50
    bcs .next
    sta.l !WADX
    lda $1872,y
    sec
    sbc $1872,x
    bcs +
    eor #$FF
    inc a
+   cmp #$50
    bcs .next
    cmp #$0C
    bcc .in
    lda.l !WADX
    cmp #$0C
    bcs .next
.in:
    tya
    sta.l !WSEAT
    jsr look
    bcc .yes
    lda.l !WSEAT
    tay
.next:
    iny
    cpy #$05
    bcc .loop
    sec
.yes:
    rts

; Y = seat: within 80 px along and 12 px across the axis it goes on, else the other axis: toward the player
; unless that is behind it or shut (carry set), else that way taken (carry clear); Y lost
look:
    lda #$01
    sta.l !WSGX
    sta.l !WSGY
    lda $182A,y
    sec
    sbc $182A,x
    bcs +
    eor #$FF
    inc a
    pha
    lda #$00
    sta.l !WSGX
    pla
+   sta.l !WADX
    lda $1872,y
    sec
    sbc $1872,x
    bcs +
    eor #$FF
    inc a
    pha
    lda #$00
    sta.l !WSGY
    pla
+   sta.l !WADY
    lda.l !WDIR,x
    lsr a
    bcc .vert
    jsr hband
    bcc .h
    jsr vband
    bcc .v
    rts
.vert:
    jsr vband
    bcc .v
    jsr hband
    bcc .h
    rts
.h:
    lda.l !WSGX                 ; right / left
    beq +
    lda #$01
    bra .try
+   lda #$03
    bra .try
.v:
    lda.l !WSGY                 ; down / up
    beq +
    lda #$02
    bra .try
+   lda #$00
.try:
    sta.l !WNEW
    eor #$02
    cmp.l !WDIR,x
    beq .no
    lda.l !WNEW
    jsr blocked
    bne .no
    lda.l !WNEW
    sta.l !WDIR,x
    clc
    rts
.no:
    sec
    rts

; carry clear: |dx| < 80 and |dy| < 12 (hband), |dx| < 12 and |dy| < 80 (vband)
hband:
    lda.l !WADX
    cmp #$50
    bcs +
    lda.l !WADY
    cmp #$0C
+   rts
vband:
    lda.l !WADX
    cmp #$0C
    bcs +
    lda.l !WADY
    cmp #$50
+   rts

; after a step: a direction other than the animation's -> its animation from the start
show:
    lda.l !WDIR,x
    cmp.l !WLAST,x
    beq +
    sta.l !WLAST,x
    jsr anim
+   rts

; A = direction: the kind's animation of that facing, from its first frame
anim:
    cmp #$00
    bne +
    lda #$04
+   dec a
    sta.l !WTMP
    phx
    lda.l !WKIND
    tax
    lda.l .base,x
    plx
    clc
    adc.l !WTMP
    ldy $17FA,x
    phx
    phy
    jsl $C011EC
    sep #$30
    ply
    plx
    rts
.base:
    db !ASPRING, !APOT, !AFACE, !AUFO, !ABOT, !AHORN

; A = direction: A = the bits of !WMASK in the cell SB1 tests that way (Z set: open); Y lost
blocked:
    cmp #$01
    beq .r
    cmp #$02
    beq .d
    cmp #$03
    beq .l
    lda $1872,x                 ; up: row of y - 1, column of x + 8
    dec a
    and #$F0
    sta.l !WTMP
    lda $182A,x
    clc
    adc #$08
    bra .col
.d:
    lda $1872,x                 ; down: row of y + 16
    clc
    adc #$10
    and #$F0
    sta.l !WTMP
    lda $182A,x
    clc
    adc #$08
    bra .col
.r:
    lda $1872,x                 ; right: column of x + 16, row of y + 8
    clc
    adc #$08
    and #$F0
    sta.l !WTMP
    lda $182A,x
    clc
    adc #$10
    bra .col
.l:
    lda $1872,x                 ; left: column of x - 1
    clc
    adc #$08
    and #$F0
    sta.l !WTMP
    lda $182A,x
    dec a
.col:
    lsr a
    lsr a
    lsr a
    lsr a
    ora.l !WTMP
    tay
    lda $1052,y
    and.l !WMASK
    rts

; SB1's step ($C6:360E, speed !WSPD: (speed + 1) / 2 px): carry set when it was taken back (another enemy
; within 16 px)
step:
    lda.l !WSPD,x               ; !WTMP = sub-pixels, !WTMP+1 = pixels of the step
    inc a
    lsr a
    sta.l !WTMP+1
    lda #$00
    ror a
    sta.l !WTMP
    lda $1812,x
    sta.l !WSAV
    lda $182A,x
    sta.l !WSAV+1
    lda $185A,x
    sta.l !WSAV+2
    lda $1872,x
    sta.l !WSAV+3
    lda.l !WDIR,x
    lsr a
    bcs .side
    lda $182A,x                 ; up / down: 1 px toward the column's center
    and #$0F
    beq +
    cmp #$08
    bcs .xin
    dec $182A,x
    bra +
.xin:
    inc $182A,x
+   lda.l !WDIR,x
    bne .down
    lda $185A,x
    sec
    sbc.l !WTMP
    sta $185A,x
    lda $1872,x
    sbc.l !WTMP+1
    sta $1872,x
    bra .moved
.down:
    lda $185A,x
    clc
    adc.l !WTMP
    sta $185A,x
    lda $1872,x
    adc.l !WTMP+1
    sta $1872,x
    bra .moved
.side:
    lda $1872,x                 ; right / left: 1 px toward the row's center
    and #$0F
    beq +
    cmp #$08
    bcs .yin
    dec $1872,x
    bra +
.yin:
    inc $1872,x
+   lda.l !WDIR,x
    cmp #$01
    bne .left
    lda $1812,x
    clc
    adc.l !WTMP
    sta $1812,x
    lda $182A,x
    adc.l !WTMP+1
    sta $182A,x
    bra .moved
.left:
    lda $1812,x
    sec
    sbc.l !WTMP
    sta $1812,x
    lda $182A,x
    sbc.l !WTMP+1
    sta $182A,x
.moved:
    jsr touching
    bcs .back
    rts
.back:
    lda.l !WSAV
    sta $1812,x
    lda.l !WSAV+1
    sta $182A,x
    lda.l !WSAV+2
    sta $185A,x
    lda.l !WSAV+3
    sta $1872,x
    jsl $C01DC4
    and #$03
    cmp.l !WDIR,x
    beq .rev
    lda.l !WDIR,x
    jsr blocked
    beq .stay
.rev:
    lda.l !WDIR,x
    eor #$02
    sta.l !WDIR,x
.stay:
    sec
    rts

; carry set: another live enemy (actors 5 to $198C with an enemy type) within 16 px both ways. The enemies'
; actors are listed once a main loop pass (!WLIST, rebuilt when $0069 changes), so each step looks at the
; enemies only, not at every actor.
touching:
    lda.l !WLV                  ; (0 after the stage start's clear: no list yet)
    cmp #$A5
    bne +
    lda $0069                   ; main loop passes ($C0:0B3E)
    cmp.l !WLX
    beq ++
+   jsr wlist
++  lda $182A,x                 ; !WSX / !WSY = own x / y - 15: another's - that = d + 15, within 16 px
    sec                         ; both ways <=> below 31 (positions never differ by 241+)
    sbc #$0F
    sta.l !WSX
    lda $1872,x
    sec
    sbc #$0F
    sta.l !WSY
    txa
    sta.l !WSELF
    phx
    ldx #$00
.loop:
    lda.l !WLIST,x
    bmi .none
    inx
    tay
    lda $17FA,y
    bmi .loop
    lda $182A,y
    sec
    sbc.l !WSX
    cmp #$1F
    bcs .loop
    lda $1872,y
    sec
    sbc.l !WSY
    cmp #$1F
    bcs .loop
    tya
    cmp.l !WSELF
    beq .loop
    lda $15A2,y
    bmi .loop
    plx
    sec
    rts
.none:
    plx
    clc
    rts

; !WLIST = the active actors 5 to $198C with an enemy type ($16C2), then $FF
wlist:
    phx
    ldx #$00
    ldy #$05
.loop:
    lda $17FA,y
    bmi .next
    lda $16C2,y
    beq .next
    tya
    sta.l !WLIST,x
    inx
.next:
    cpy $198C
    iny
    bcc .loop
    lda #$FF
    sta.l !WLIST,x
    lda $0069
    sta.l !WLX
    lda #$A5
    sta.l !WLV
    plx
    rts

; Y = the live player nearest (|dx| + |dy|; the lowest seat on a tie), carry clear when none
nearest:
    lda #$FF
    sta.l !WBEST
    sta.l !WDIST
    sta.l !WDIST+1
    ldy #$00
.loop:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $182A,y
    sec
    sbc $182A,x
    bcs +
    eor #$FF
    inc a
+   sta.l !WTMP
    lda #$00
    sta.l !WTMP+1
    lda $1872,y
    sec
    sbc $1872,x
    bcs +
    eor #$FF
    inc a
+   rep #$20
    and #$00FF
    clc
    adc.l !WTMP
    cmp.l !WDIST
    bcs +
    sta.l !WDIST
    sep #$20
    tya
    sta.l !WBEST
+   sep #$20
.next:
    iny
    cpy #$05
    bcc .loop
    lda.l !WBEST
    tay
    cmp #$FF
    beq +
    sec
    rts
+   clc
    rts

; ---------------------------------------------------------------------------
; 2-2: SB6 Unity's Gurorin (GurorinMovementController) with SB5's own cell tests: the joke (its animation: 30 frames,
; 30 held, 30), then it rolls a random open way at 10 cells a second (3, 3, 2 pixels: a cell in 6 frames) until a cell
; with 3 ways or more, one or none, or the way ahead shut. A bomb put in the cell ahead sends it back to the last one.
; !WSPD: 1 rolling; !WT: joke frames; $164A: pixels left to the next cell.
!JOKE = 90
sb6_gurorin:
    lda $0E20
    ora $0E21
    beq +
    jml $C34C13                 ; stop-watch
+   stz $1FF2
    lda #$01
    sta.l !WNEAR
    %c3($C34B7B)                ; contact with the players, flames; the cell $16AA
    lda #$00                    ; (keeps C)
    sta.l !WNEAR
    bcc +
    rtl                         ; dead
+   lda.l !WSET,x
    cmp #$A5
    beq +
    lda #$A5
    sta.l !WSET,x
    jsr gu_stop
+   lda.l !WSPD,x
    beq +
    jmp .roll
+   lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #!JOKE
    bcs +
    jmp .done
+   phy
    jsl $C01DC4                 ; a random way, then the next ones
    sep #$30
    ply
    and #$03
    inc
    sta.l !WTMP
    lda #$04
    sta.l !WTMP+1
.try:
    lda.l !WTMP
    sta $1FEC
    %c3($C3456E)
    bcs .way
    lda.l !WTMP
    and #$03
    inc
    sta.l !WTMP
    lda.l !WTMP+1
    dec
    sta.l !WTMP+1
    bne .try
    jsr gu_stop                 ; shut in: the joke again
    jmp .done
.way:
    lda.l !WTMP
    sta $1632,x
    lda #$01
    sta.l !WSPD,x
    lda #$10
    sta $164A,x
    jsr gu_anim
    jmp .move
.roll:
    lda $164A,x
    beq .cell
    cmp #$09                    ; first half of the way: the cell ahead may have got a bomb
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
    sta $164A,x
    jsr gu_anim
    bra .move
.cell:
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
    cmp #$02
    bne .stop
    lda $1632,x
    sta $1FEC
    %c3($C3456E)
    bcc .stop
    lda #$10
    sta $164A,x
    bra .move
.stop:
    jsr gu_stop
    bra .done
.move:
    lda $164A,x
    cmp #$0A
    beq .two
    cmp #$02
    beq .two
    lda #$03
    cmp $164A,x                 ; (never past the cell)
    bcc .step
    lda $164A,x
    bra .step
.two:
    lda #$02
.step:
    sta.l !WTMP
    lda $164A,x
    sec
    sbc.l !WTMP
    sta $164A,x
    lda $1632,x
    cmp #$01
    beq .right
    cmp #$02
    beq .down
    cmp #$03
    beq .left
    lda $1872,x
    sec
    sbc.l !WTMP
    sta $1872,x
    bra .done
.right:
    lda $182A,x
    clc
    adc.l !WTMP
    sta $182A,x
    bra .done
.down:
    lda $1872,x
    clc
    adc.l !WTMP
    sta $1872,x
    bra .done
.left:
    lda $182A,x
    sec
    sbc.l !WTMP
    sta $182A,x
.done:
    ldy $17FA,x
    %c3($C34CFC)                ; sprite position, the cell's enemy bit
    rtl

; the joke from its start, on the cell's center
gu_stop:
    lda #$00
    sta.l !WSPD,x
    sta.l !WT,x
    stz $164A,x
    %c3($C344AA)
    lda $1632,x                 ; facing right: mirrored
    cmp #$01
    beq +
    lda #!AGUR
    bra gu_show
+   lda #!AGUR+3
    bra gu_show
; rolling (Unity's one picture, mirrored to the right)
gu_anim:
    lda $1632,x
    cmp #$01
    beq +
    lda #!AGUR+1
    bra gu_show
+   lda #!AGUR+2
gu_show:
    ldy $17FA,x
    phx
    phy
    jsl $C011EC
    sep #$30
    ply
    plx
    rts

; ---------------------------------------------------------------------------
; 2-3: SB6 Unity's PoyoTank and PoyoMole (simplified), one routine: an enemy with 2 hits; the first one throws the Poyo out of
; its mount (asm/poyo.asm leaves the mount on that cell) to a random free cell, where it walks on foot and dies of the next.
; They walk a pixel every !PSTEP frames (tank 3 = 1.25 cells a second, mole and Poyo 2 = 2), at every cell straight on or,
; with 3 ways or more, a random one (back only when shut in).
;   tank: on a cell, a player in line up to 10 cells away with nothing between: it turns there, 7 frames later fires
;     (po_shot, a rolling bomb), 15 more held, then 5 s without;
;   mole: after 10 s walking, on a cell, digs (1 s), sinks (30 frames), is away 1 s, comes out at a random free cell more than
;     3 away (30 frames).
; !WSPD state; !WT frames; !WSEEN cooldown (steps of 4 frames).
!PJX   = $7FE770         ; per actor: jump step x low, high, y low, high (24 bytes each)
!PJY   = $7FE7A0
!PPEND = $7FE72C
!PKIND = $7FE744
!PANY  = $7FE75E
!PSCR  = $7FE76C         ; asm/poyo.asm !SCR: owner of a shot; +1 cell found
!PTANK = 0               ; states
!PFIRE = 1
!PDIG  = 2
!PSINK = 3
!PAWAY = 4
!PRISE = 5
!PJUMP = 6
!PPOYO = 7
sb6_poyo:
    lda.l !WSET,x
    cmp #$A5
    beq +
    lda #$A5
    sta.l !WSET,x
    lda #$00
    sta.l !WSPD,x
    sta.l !WT,x
    lda #$96                    ; 150 x 4 frames before the first dig / 10 s; the tank: !PCOOL below
    sta.l !WSEEN,x
    lda $16C2,x
    cmp #!TANK_TYPE
    bne +
    lda #$14
    sta.l !WSEEN,x
+   lda $0E20
    ora $0E21
    beq ++
    lda.l !WSPD,x               ; stop-watch: the frozen enemy, but not in the air or under the ground
    cmp #!PAWAY
    beq ++
    cmp #!PJUMP
    beq ++
    jml $C34C13
++  stz $1FF2
    lda.l !WSPD,x
    cmp #!PAWAY
    beq .away
    cmp #!PJUMP
    beq .jump
    lda #$01
    sta.l !WNEAR
    %c3($C34B7B)                ; contact with the players, flames; the cell $16AA
    lda #$00                    ; (keeps C)
    sta.l !WNEAR
    bcc +
    rtl                         ; dead
+   lda.l !WSPD,x
    cmp #!PPOYO
    beq .go
    lda $1662,x                 ; the first hit
    cmp #$01
    bne .go
    jsr po_thrown
    jmp .pos
.away:
    jmp .awayj
.jump:
    jmp .jumpj
.go:
    lda $0069
    and #$03
    bne +
    lda.l !WSEEN,x
    beq +
    dec
    sta.l !WSEEN,x
+   lda.l !WSPD,x
    beq .walk
    cmp #!PPOYO
    beq .walk
    cmp #!PFIRE
    beq .fire
    cmp #!PDIG
    beq .dig
    cmp #!PSINK
    bne +
    jmp .sink
+    lda.l !WT,x                 ; out of the ground
    inc
    sta.l !WT,x
    cmp #30
    bcc .done
    lda #!PTANK
    sta.l !WSPD,x
    lda #$96
    sta.l !WSEEN,x
    lda #$00
    sta.l !WT,x
    jsr po_anim
.done:
    ldy $17FA,x
.pos:
    ldy $17FA,x
    %c3($C34CFC)                ; sprite position, the cell's enemy bit
    rtl
.walk:
    jmp po_walk
.fire:
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #7
    beq .shoot
    cmp #22
    bcc .done
    lda #!PTANK
    sta.l !WSPD,x
    lda #75                     ; 5 s
    sta.l !WSEEN,x
    lda #$00
    sta.l !WT,x
    ldy $17FA,x
    lda #$01
    sta $0800,y
    bra .done
.shoot:
    lda #$04
    sta.l !PSCR
    lda $1632,x
    jsl !POSHOT
    bra .done
.dig:
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #60
    bcc .done
    lda #!PSINK
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    lda #!APMOLE+5
    jsr gu_show
    bra .done
.sink:
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #30
    bcc .done
    lda #!PAWAY
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    jsr po_gone
    lda #!APTANK+8              ; nothing drawn
    jsr gu_show
    rtl
; under the ground: no contact, no flames, not on any cell
.awayj:
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #60
    bcc .rtl
    lda #59
    sta.l !WT,x
    jsl !PORND                  ; a free cell -> !PSCR+1 (else next frame again)
    bcs .rtl
    lda.l !PSCR+1
    jsr po_clear
    bcs .rtl
    lda.l !PSCR+1
    sta $16AA,x
    pha
    and #$0F
    asl
    asl
    asl
    asl
    sta $182A,x
    pla
    and #$F0
    sta $1872,x
    stz $164A,x
    jsr po_back
    lda #!PRISE
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    lda #!APMOLE+6
    jsr gu_show
    ldy $17FA,x
    %c3($C34416)
.rtl:
    rtl
; in the air: 32 steps to the cell found, an arc of 40 pixels ($0680 = height)
.jumpj:
    lda.l !PJX,x
    clc
    adc $1812,x
    sta $1812,x
    lda.l !PJX+24,x
    adc $182A,x
    sta $182A,x
    lda.l !PJY,x
    clc
    adc $185A,x
    sta $185A,x
    lda.l !PJY+24,x
    adc $1872,x
    sta $1872,x
    lda.l !WT,x
    phx
    tax
    lda.l po_arc,x
    plx
    ldy $17FA,x
    sta $0680,y
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #32
    bcc .air
    lda #$00                    ; down: on foot from here
    sta $0680,y
    lda #!PPOYO
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    stz $164A,x
    %c3($C344AA)
    jsr po_back
    jsr po_anim
.air:
    ldy $17FA,x
    %c3($C34416)
    rtl

; the enemy leaves the cells: its bit there, no hits
po_gone:
    lda $16AA,x
    %c3($C34B1E)
    lda $15A2,x
    ora #$44
    sta $15A2,x
    rts
po_back:
    lda $15A2,x
    and #$BB
    sta $15A2,x
    rts

; A = cell: carry set when a player is there or beside it (not seen coming out)
po_clear:
    sta.l !WTMP
    ldy #$03
-   lda $17FA,y
    bmi .next
    lda $16AA,y
    sec
    sbc.l !WTMP
    beq .near
    cmp #$01
    beq .near
    cmp #$FF
    beq .near
    cmp #$10
    beq .near
    cmp #$F0
    beq .near
.next:
    dey
    bpl -
    clc
    rts
.near:
    sec
    rts

; cell !PSCR+1: A = cells across + down to the nearest live player ($7F none). Keeps X
po_dist:
    lda #$7F
    sta.l !WTMP
    ldy #$03
.seat:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $16AA,y
    and #$0F
    sta $9F
    lda.l !PSCR+1
    and #$0F
    sec
    sbc $9F
    bcs +
    eor #$FF
    inc
+   pha
    lda $16AA,y
    and #$F0
    sta $9F
    lda.l !PSCR+1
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
    sta $9F
    pla
    clc
    adc $9F
    cmp.l !WTMP
    bcs .next
    sta.l !WTMP
.next:
    dey
    bpl .seat
    lda.l !WTMP
    rts

; first hit: the mount stays on this cell, the Poyo flies to a random one, !PFAR cells or more from every player (or
; the farthest one drawn)
!PFAR = 5
po_thrown:
    lda $16AA,x
    sta.l !PPEND,x
    lda #$08
    sta.l !PKIND,x
    lda $16C2,x
    cmp #!TANK_TYPE
    beq +
    lda #$07
    sta.l !PKIND,x
+   lda #$01
    sta.l !PANY
    jsl $C01DC4                 ; (SB5 repeats itself in a few draws: one draw, another start for each enemy)
    sep #$30
    sta.l !WTMP+1
    txa
    asl
    asl
    asl
    asl
    asl
    asl
    adc.l !WTMP+1
    sta.l !PSCR+1
    lda #$00                    ; 256 cells
    sta.l !WTMP+1
    lda #$00                    ; (here until the throw: !PJX the best distance, !PJY its cell)
    sta.l !PJX,x
    lda $16AA,x                 ; no cell: straight up
    sta.l !PJY,x
.try:
    lda.l !PSCR+1               ; (every cell once, 37 apart; only the arena: rows 1-11, columns 1-13)
    clc
    adc #$25
    sta.l !PSCR+1
    cmp #$10
    bcc .no
    cmp #$C0
    bcs .no
    and #$0F
    beq .no
    cmp #$0E
    bcs .no
    jsl !POOK
    bcs .no
    jsr po_dist
    cmp #!PFAR
    bcs .found
    cmp.l !PJX,x
    bcc .no
    sta.l !PJX,x
    lda.l !PSCR+1
    sta.l !PJY,x
.no:
    lda.l !WTMP+1
    dec
    sta.l !WTMP+1
    bne .try
    lda.l !PJY,x
    sta.l !PSCR+1
.found:
    %c3($C344AA)
    lda.l !PSCR+1               ; (cell - here) x 8 a frame in 1/256 pixels: 32 frames
    asl
    asl
    asl
    asl
    sec
    sbc $182A,x
    jsr po_step8
    sta.l !PJX,x
    lda.l !WTMP+1
    sta.l !PJX+24,x
    lda.l !PSCR+1
    and #$F0
    sec
    sbc $1872,x
    jsr po_step8
    sta.l !PJY,x
    lda.l !WTMP+1
    sta.l !PJY+24,x
    jsr po_gone
    lda #!PJUMP
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    ldy $17FA,x
    lda #$01
    sta $0800,y
    lda #!APTANK+5
    jmp gu_show

; A = pixels with the carry of the subtraction (clear = negative) -> x 8: A low, !WTMP+1 high
po_step8:
    sta.l !WTMP
    lda #$00
    sbc #$00
    sta.l !WTMP+1
    rep #$20
    lda.l !WTMP
    asl
    asl
    asl
    sta.l !WTMP
    sep #$20
    lda.l !WTMP
    rts

; the animation of its state and way
po_anim:
    lda $1632,x
    dec
    and #$03
    sta.l !WTMP
    lda.l !WSPD,x
    cmp #!PPOYO
    beq .poyo
    lda $16C2,x
    cmp #!TANK_TYPE
    beq .tank
    lda #!APMOLE
    bra .show
.poyo:
    lda #!APTANK+4
    bra .show
.tank:
    lda #!APTANK
.show:
    clc
    adc.l !WTMP
    ldy $17FA,x
    cmp $079F,y
    beq .rts
    jmp gu_show
.rts:
    rts

po_walk:
    lda $164A,x
    bne .on
    jmp .cell
.on:
    lda.l !WT,x
    inc
    sta.l !WT,x
    cmp #$02
    bcc .done
    lda.l !WSPD,x
    bne .step
    lda $16C2,x
    cmp #!TANK_TYPE
    bne .step
    lda.l !WT,x
    cmp #$03
    bcc .done
.step:
    lda #$00
    sta.l !WT,x
    dec $164A,x
    lda $164A,x
    cmp #$09                    ; first half of the way: the cell ahead may have got a bomb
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
    jsr po_anim
    lda $164A,x
    bne .move
    bra .done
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
    ldy $17FA,x
    %c3($C34CFC)
    rtl
.cell:
    %c3($C344AA)
    lda.l !WSPD,x
    bne .ways
    lda.l !WSEEN,x
    bne .ways
    lda $16C2,x
    cmp #!TANK_TYPE
    beq .look
    lda #!PDIG                  ; the mole's 10 s are over
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    lda #$02
    xba
    lda #$35
    jsl $C00CED
    lda #!APMOLE+4
    jsr gu_show
    bra .done
.look:
    jsr po_sees
    bcc .ways
    sta $1632,x
    jsr po_anim
    ldy $17FA,x
    lda #$00
    sta $0800,y
    lda #!PFIRE
    sta.l !WSPD,x
    lda #$00
    sta.l !WT,x
    bra .done
.ways:
    %c3($C34610)                ; open ways -> $A5 bits 3-0 (right, down, left, up)
    lda #$00
    sta.l !WTMP
    lda $A5
    sta.l !WTMP+1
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
    jmp .done
+   cmp #$03
    bcs .random
    lda $1632,x                 ; 1 or 2 ways: straight on when open
    beq .random
    sta $1FEC
    %c3($C3456E)
    bcc .random
    lda $1632,x
    bra .take
.random:
    phy
    jsl $C01DC4
    sep #$30
    ply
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
    jmp .done
.ok:
    lda.l !WTMP
.take:
    sta $1632,x
    lda #$10
    sta $164A,x
    lda #$00
    sta.l !WT,x
    jsr po_anim
    jmp .done

; a live player in line with the tank, up to 10 cells, nothing between: carry set, A = the way
po_sees:
    ldy #$03
.seat:
    lda $17FA,y
    bmi .next
    lda $15A2,y
    bmi .next
    lda $16AA,y
    eor $16AA,x
    beq .next
    bit #$F0
    beq .row
    bit #$0F
    beq .col
.next:
    dey
    bpl .seat
    clc
    rts
.row:
    lda $16AA,y
    sec
    sbc $16AA,x
    bcs .right
    eor #$FF
    inc
    sta.l !WTMP
    lda #$03
    bra .clear
.right:
    sta.l !WTMP
    lda #$01
    bra .clear
.col:
    lda $16AA,y
    sec
    sbc $16AA,x
    bcs .down
    eor #$FF
    inc
    lsr
    lsr
    lsr
    lsr
    sta.l !WTMP
    lda #$04
    bra .clear
.down:
    lsr
    lsr
    lsr
    lsr
    sta.l !WTMP
    lda #$02
.clear:
    sta.l !WTMP+1
    lda.l !WTMP
    cmp #$0B
    bcs .next
    phx
    lda.l !WTMP+1
    tax
    lda.l $808CCC,x             ; SB5's cell steps
    sta $9F
    plx
    phx
    lda $16AA,x
.walkcell:
    clc
    adc $9F
    tax
    lda.l !WTMP
    dec
    sta.l !WTMP
    beq .seen
    lda $1052,x
    and #$E8
    bne .shut
    txa
    bra .walkcell
.seen:
    plx
    lda.l !WTMP+1
    sec
    rts
.shut:
    plx
    jmp .next

; height of the throw: 40 pixels, 32 frames
po_arc:
    db 1,6,10,14,18,21,24,27,30,32,34,36,37,38,39,40,40,40,39,38,37,36,34,32,30,27,24,21,18,14,10,5

end:

print "SYM sb6_poyo ", hex(sb6_poyo)
print "SYM sb6_fly ", hex(sb6_fly)
print "SYM sb6_gurorin ", hex(sb6_gurorin)
print "SYM clown ", hex(clown)
print "SYM clown_start ", hex(clown_start)
print "SYM clown_oam ", hex(clown_oam)
print "SYM clown_hit ", hex(clown_hit)
print "SYM sb1_spring ", hex(sb1_spring)
print "SYM sb1_pot ", hex(sb1_pot)
print "SYM sb1_face ", hex(sb1_face)
print "SYM sb1_ufo ", hex(sb1_ufo)
print "SYM sb1_bot ", hex(sb1_bot)
print "SYM sb1_horn ", hex(sb1_horn)
print "SYM end ", hex(end)
