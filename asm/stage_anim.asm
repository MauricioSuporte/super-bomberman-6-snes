; Animated stage tiles (tools/sb6/features/sb1_stages.py `anim` / `soft_anim`):
; World 1's 1-7 (SB1 4-8's arena) has an electric fence that SB1 animates by
; sending a second picture of its tiles every 2 frames; 1-4 (SB1 4-4) the
; soft block's bumpers, 5 pictures of 3 frames; 1-5 (SB1 6-4) the hard
; blocks' red light (off, lit, lit: 16 frames each); 1-6 (SB1 World 5) the
; crowd, 3 animations of 2 pictures (16, 24, 19 frames). The build gives a stage's
; animated tiles one block of BG slots and writes every picture of that
; block one after the other in ROM (a stage's in one bank, up to 6 banks: mvnb), with a row of
; !TABLE: [stage, frames each picture stays, pictures, VRAM word (word),
; block bytes (word), first picture (long), flames' VRAM word (word), their
; bytes (word, 0 = none), their source (word, the row's bank)] ... $FF. The
; flames (tiles $010-$07F: SB5's see-through set for BG1, drawn over the
; floor cell in the arenas) are sent once when the task starts, one entry a frame.
; anim_start (JSL, from world1's op FF 1A F6 5 / 6 in the stage's type 04
; script) finds the stage's row and starts a task that every "frames held"
; frames copies the next picture into SB5's VRAM queue (entries at
; $7E:8000 + write offset $0357: mode word $0084, size, VRAM address, data;
; the NMI sends them while there is vblank left, $C0:04E0), in entries of at
; most 256 bytes. It ends when the stage is over ($1031).
; A row whose frames held is 0 sends a picture only when asked: !PIC of its animation = picture | $80 (3-1's
; room opened, asm/world3.asm).
; A stage can have several rows in a row (1-6's crowd: blocks of their own
; pace), run one after the other every frame, each with its own counter.
; State: $7F:FBC0-$7F:FBC7 frame counter and $7F:FBC8-$7F:FBCF picture of
; each animation, $7F:FBDA-$7F:FBE1 scratch, $7F:FBE2 the stage's first row
; offset (0: the rows copied to !RT), $7F:FBE3 flame bytes sent (word), $7F:FBE5-$7F:FBE6 row / animation
; being run, $7F:FBE7 frames before the flames are sent.

asar 1.90
hirom
org !ORG

!CNT   = $7FFBC0              ; 8 bytes: frame counter of each animation of the stage
!PIC   = $7FFBC8              ; 8 bytes: its picture
!CUR   = $7FFBE5              ; the row being run
!K     = $7FFBE6              ; its animation number
!FWAIT = $7FFBE7              ; frames before the flames are sent
!FDELAY = 60
!SRC   = $7FFBDA              ; word: source offset (bank !SRCB)
!SRCB  = $7FFDE3              ; its bank (the row's)
!VR    = $7FFBDC              ; word: VRAM word address
!LEFT  = $7FFBDE              ; word: bytes left
!N     = $7FFBE0              ; word: bytes in this entry
!ROW   = $7FFBE2
!FOFF  = $7FFBE3              ; word: flame bytes sent
!ROWSZ = 16
!PART  = $0100
!RT    = $7FEF00              ; the stage's rows (copied by anim_start: !TABLE is past 256 bytes), then $FF
!RTROWS = 4

anim_start:
    php
    sep #$20                    ; (the table is past 256 bytes: a 16-bit index here, the stage's rows copied to !RT)
    rep #$10
    ldx #$0000
-   lda.l !TABLE,x
    cmp #$FF
    bne +
    brl .none
+   cmp.l $7E1031
    beq .found
    rep #$20
    txa
    clc
    adc.w #!ROWSZ
    tax
    sep #$20
    bra -
.found:
    phb
    lda #$7F
    pha
    plb
    ldy #$0000
.row:
    lda.l !TABLE,x
    cmp.l $7E1031
    bne .end
    lda #!ROWSZ
    sta.l !N
-   lda.l !TABLE,x
    sta.w !RT&$FFFF,y
    inx
    iny
    lda.l !N
    dec a
    sta.l !N
    bne -
    cpy.w #!ROWSZ*!RTROWS
    bcc .row
.end:
    lda #$FF
    sta.w !RT&$FFFF,y
    plb
    sep #$30
    lda #$00
    sta.l !ROW
    lda #$00
    ldx #$0F                    ; every animation's counter and picture
-   sta.l !CNT,x
    dex
    bpl -
    sta.l !FOFF
    sta.l !FOFF+1
    lda #!FDELAY                ; (see flames)
    sta.l !FWAIT
    lda.l $7E1031               ; the World 3 Hall: its portals' beams (these tiles) at once; SB5 writes $010-$01F
    cmp #!FASTST                ; there before its map is in, and the task waits for the map
    bne +
    lda #!FDELAYF
    sta.l !FWAIT
+   jsl $C020A1
    dl anim_task
    db $60                      ; skipped ($C020A1 returns past the dl)
.none:
    plp
    rtl

anim_task:
    php
    sep #$30
    lda.l !ROW
    tax
    lda.l $7E1031
    cmp.l !RT,x
    beq +
    jsl $C021CE                 ; stage over: end the task
    plp
    rtl
+   jsr flames
    sep #$30
    phb
    lda #$7F
    pha
    plb
    lda.l !ROW
    sta.l !CUR
    lda #$00
    sta.l !K
.row:                           ; the stage's rows, one animation each
    lda.l !CUR
    tax
    lda.l !RT,x
    cmp.l $7E1031
    beq +
    jmp .out
+   lda.l !K
    tay
    lda.l !RT+1,x
    bne .timed
    lda.w !PIC&$FFFF,y          ; frames held 0: a picture sent only when asked (picture | $80 in !PIC, by
    bpl .skip                   ; asm/world3.asm: 3-1's room opened)
    and #$7F
    sta.w !PIC&$FFFF,y
    tay
    bra .send
.skip:
    lda #$00
    bra .keep
.timed:
    lda.w !CNT&$FFFF,y          ; (data bank $7F)
    inc a
    cmp.l !RT+1,x
    bcc .keep
    lda.w !PIC&$FFFF,y          ; next picture
    inc a
    cmp.l !RT+2,x
    bcc +
    lda #$00
+   sta.w !PIC&$FFFF,y
    tay
.send:
    rep #$20
    lda.l !RT+7,x            ; first picture + picture * size
-   cpy #$00
    beq +
    clc
    adc.l !RT+5,x
    dey
    bra -
+   sta.l !SRC
    sep #$20
    lda.l !RT+9,x               ; (its bank: mvnb)
    sta.l !SRCB
    rep #$20
    lda.l !RT+3,x
    sta.l !VR
    lda.l !RT+5,x
    sta.l !LEFT
    rep #$10
-   jsr part
    lda.l !LEFT
    bne -
    sep #$30
    lda.l !K
    tay
    lda #$00
.keep:
    sta.w !CNT&$FFFF,y
    lda.l !K
    inc a
    sta.l !K
    lda.l !CUR
    clc
    adc #!ROWSZ
    sta.l !CUR
    jmp .row
.out:
    plb
    plp
    rtl

; the stage's flame tiles, !PART bytes a frame until all are sent (X = row offset, 8-bit), from
; !FDELAY frames after the task's start: SB5's stage set-up ($C5:140D, unless $1D1A bit 1) rewrites
; the flames' end tiles $010-$01F some 25-35 frames after the type 04 script (CPU writes at
; $C5:14EF), mixing them with SB5's floor tile ($7E:35D3): over the ones sent before, the SB1
; floors' tiles showed as dots at the flames' ends (1-4, 1-6, 1-7)
flames:
    lda.l !FWAIT
    beq +
    dec a
    sta.l !FWAIT
    rts
+   rep #$20
    lda.l !FOFF
    cmp.l !RT+12,x
    bcs .done
    clc
    adc.l !RT+14,x
    sta.l !SRC
    sep #$20
    lda.l !RT+9,x               ; (the flames follow the stage's pictures, same bank)
    sta.l !SRCB
    rep #$20
    lda.l !FOFF
    lsr a
    clc
    adc.l !RT+10,x
    sta.l !VR
    lda.l !RT+12,x
    sec
    sbc.l !FOFF
    cmp.w #!PART
    bcc +
    lda.w #!PART
+   sta.l !LEFT
    clc
    adc.l !FOFF
    sta.l !FOFF
    rep #$10
    jsr part
.done:
    rts

; MVN $7E <- bank !SRCB (one of the build's !NB banks); M/X 16-bit, A = bytes - 1, X source, Y destination
mvnb:
    pha
    sep #$20
    lda.l !SRCB
if !NB > 1
    cmp #!BANK1
    beq .b1
endif
if !NB > 2
    cmp #!BANK2
    beq .b2
endif
if !NB > 3
    cmp #!BANK3
    beq .b3
endif
if !NB > 4
    cmp #!BANK4
    beq .b4
endif
if !NB > 5
    cmp #!BANK5
    beq .b5
endif
    rep #$20
    pla
    db $54, $7E, !BANK0
    rts
if !NB > 1
.b1:
    rep #$20
    pla
    db $54, $7E, !BANK1
    rts
endif
if !NB > 2
.b2:
    rep #$20
    pla
    db $54, $7E, !BANK2
    rts
endif
if !NB > 3
.b3:
    rep #$20
    pla
    db $54, $7E, !BANK3
    rts
endif
if !NB > 4
.b4:
    rep #$20
    pla
    db $54, $7E, !BANK4
    rts
endif
if !NB > 5
.b5:
    rep #$20
    pla
    db $54, $7E, !BANK5
    rts
endif

; one queue entry: min(left, !PART) bytes from !SRC (bank !SRCB) to VRAM word !VR; M/X 16-bit
part:
    lda.l !LEFT
    cmp.w #!PART
    bcc +
    lda.w #!PART
+   sta.l !N
    lda.l $7E0357
    tax
    lda.w #$0084                ; word writes, VMAIN $80
    sta.l $7E8000,x
    lda.l !N
    sta.l $7E8002,x
    lda.l !VR
    sta.l $7E8004,x
    txa
    clc
    adc.w #$8006
    tay                         ; destination (bank $7E)
    lda.l !SRC
    tax
    lda.l !N
    dec a
    phb
    jsr mvnb
    plb
    lda.l $7E0357
    clc
    adc.w #6
    adc.l !N
    and.w #$3FFF
    sta.l $7E0357
    lda.l !SRC
    clc
    adc.l !N
    sta.l !SRC
    lda.l !N
    lsr a
    clc
    adc.l !VR
    sta.l !VR
    lda.l !LEFT
    sec
    sbc.l !N
    sta.l !LEFT
    rts

print "SYM anim_start ", hex(anim_start)
print "SYM end ", hex(pc())
