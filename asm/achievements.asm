; SB6's achievements (tools/sb6/features/achievements.py has the overview).
;
; ach_pads  (JSL chained at $C0:0B54, after the pad reader): the cheat "kode" on the idle title unlocks
;           TinyBomber (Unity's GlobalUnlockController): saved in battery RAM, its toast queued.
; ach_tick  (JSL from e4_tick, asm/coop_e4.asm, after the tasks and SB5's OAM builder): the toast (Unity's
;           UnlockToastPresenter: in, 5 s, out), the scene's cursor, the title cursor hidden under the reset box.
; ach_nmi   (JSL from pick_nmi, asm/picker.asm): the graphics jobs (512-byte DMA pieces while the V counter is
;           225-249), the toast's OBJ palettes, the scene's background picture (BG2SC).
; ach_op    (script op FF 1A FE n, through pick_op):
;           $10 the scene's setup (mode $0B handler 2, forced blank: VRAM, CGRAM, PPU registers),
;           $11 the scene until B (task 8; sleeps a frame at a time),
;           $20 the reset box: open (its BG3 tiles, the title dimmed, $1032 = 0 CANCEL), $21 sleep until its
;           tiles are in VRAM, $22 its input (sleeps until a press: $1037 = 0 moved, 1 RESET SAVE, 2 leave),
;           $23 erase (SB5's battery RAM init + the achievements), $24 close.
;
; WRAM $7F:FD80-$7F:FDBF (docs/FREE_SPACE.md), valid once !sig = $5AA5 (set on the first frame: the flags
; are read from battery RAM then). Battery RAM !SRAM: "SB6A", flags (word), check (lo + hi + $5A), ~check.

asar 1.90
hirom

!sig    = !WRAM+$00     ; word: $5AA5 = valid
!flags  = !WRAM+$02     ; word: achievements obtained (bit n = entry n)
!step   = !WRAM+$04     ; konami: tokens matched
!tst    = !WRAM+$05     ; toast: 0 off, 1 loading, 2 in, 3 shown, 4 out
!tim    = !WRAM+$06     ; word: frames in the toast's state
!pend   = !WRAM+$08     ; word: toasts waiting
!tent   = !WRAM+$0A     ; the toast's entry
!jbusy  = !WRAM+$0B     ; 1 = the NMI runs the job list
!joff   = !WRAM+$0C     ; word: current job (offset in T_JOBS)
!jdone  = !WRAM+$0E     ; word: its bytes sent
!cgp    = !WRAM+$10     ; bit 0: the toast's palettes for CGRAM
!pan    = !WRAM+$11     ; 1 = the reset box is up (the title's cursor hidden)
!cmsave = !WRAM+$12     ; 5 bytes: $0313-$0317 (color math shadows) while the box is up
!toy    = !WRAM+$17     ; the toast's Y offset (signed)
!tmp    = !WRAM+$1A     ; word
!cnt    = !WRAM+$1C
!popen  = !WRAM+$1D     ; 1 = the box changed color math (restored on close)
!last   = !WRAM+$1E     ; the NMI count ($68) at the last tick
!dn     = !WRAM+$1F     ; frames to step this tick (the title's main loop runs at 30 or 60 Hz)
!scn    = !WRAM+$20     ; 1 = the scene is set up (mode !SCENE)
!swp    = !WRAM+$21     ; frames to the next background picture
!bg2sc  = !WRAM+$22     ; BG2SC of the picture shown
!curt   = !WRAM+$23     ; frames to the cursor's next step
!curi   = !WRAM+$24     ; its step in the sequence
!scst   = !WRAM+$25     ; the scene's state (0 locked, 1 all obtained)
!sfade  = !WRAM+$26     ; 1 = the scene is fading out (every sprite hidden until the screen is black)

!TSIG   = $7FFD00       ; asm/title_anim.asm: $5AA5, state (4 idle), logo landed
!TSTATE = $7FFD02
!TDONE  = $7FFD04
!OAM    = $08BF         ; SB5's OAM shadow (DBR $7E)
!OAMHI  = $0ABF
!CGSH   = $2910         ; SB5's CGRAM shadow (DBR $7E)
!MODAL  = $04           ; $1036 of a menu that takes no input (QR code, the reset box)

org !CODE

; ---------------------------------------------------------------------------
; M/X 8-bit. The variables valid (first call: the flags from battery RAM).
init:
    rep #$20
    lda.l !sig
    cmp #$5AA5
    sep #$20
    beq .ok
    ldx #$3F
    lda #$00
-   sta.l !WRAM,x
    dex
    bpl -
    jsr rd_sram
    rep #$20
    lda #$5AA5
    sta.l !sig
    sep #$20
.ok:
    rts

rd_sram:
    lda.l !SRAM
    cmp #$53                        ; "SB6A"
    bne .bad
    lda.l !SRAM+1
    cmp #$42
    bne .bad
    lda.l !SRAM+2
    cmp #$36
    bne .bad
    lda.l !SRAM+3
    cmp #$41
    bne .bad
    lda.l !SRAM+4
    clc
    adc.l !SRAM+5
    clc
    adc #$5A
    cmp.l !SRAM+6
    bne .bad
    eor #$FF
    cmp.l !SRAM+7
    bne .bad
    lda.l !SRAM+4
    sta.l !flags
    lda.l !SRAM+5
    sta.l !flags+1
    rts
.bad:
    lda #$00
    sta.l !flags
    sta.l !flags+1
    rts

wr_sram:
    lda #$53
    sta.l !SRAM
    lda #$42
    sta.l !SRAM+1
    lda #$36
    sta.l !SRAM+2
    lda #$41
    sta.l !SRAM+3
    lda.l !flags
    sta.l !SRAM+4
    lda.l !flags+1
    sta.l !SRAM+5
    lda.l !flags
    clc
    adc.l !flags+1
    clc
    adc #$5A
    sta.l !SRAM+6
    eor #$FF
    sta.l !SRAM+7
    rts

; C set = the idle title (mode 2, the animated title idle, its logo landed, a menu that takes input).
title_idle:
    lda.l $7E1031
    cmp #$02
    bne .no
    rep #$20
    lda.l !TSIG
    cmp #$5AA5
    sep #$20
    bne .no
    lda.l !TSTATE
    cmp #$04
    bne .no
    lda.l !TDONE
    cmp #$01
    bne .no
    lda.l $7E1036
    cmp #!MODAL
    beq .no
    sec
    rts
.no:
    clc
    rts

; X = entry: obtained, saved, its toast queued.
unlock:
    rep #$20
    txa
    and #$00FF
    asl
    tax
    lda.l !T_BITS,x
    sta.l !tmp
    ora.l !flags
    sta.l !flags
    lda.l !pend
    ora.l !tmp
    sta.l !pend
    sep #$20
    jsr wr_sram
    rts

; A = SFX id (group 2: 1 move, 3 back, 4 accept). M/X 8-bit.
sfx:
    phx
    phy
    phb
    pha
    lda #$7E
    pha
    plb
    lda #$02
    xba
    pla
    jsl $C00CED
    plb
    ply
    plx
    rts

; ---------------------------------------------------------------------------
ach_pads:
    jsl !PADS_NEXT
    php
    rep #$30
    pha
    phx
    phy
    sep #$30
    jsr init
    jsr title_idle
    bcs +
    brl .out
+   lda.l !flags                    ; TinyBomber (entry 0) not yet obtained
    lsr
    bcc +
    brl .out
+
    lda #$00                        ; new presses of every seat
    ldx #$04
-   ora.l $00003B,x
    dex
    bpl -
    sta.l !tmp
    lda #$00
    ldx #$04
-   ora.l $000036,x
    dex
    bpl -
    sta.l !tmp+1
    ldy #$00                        ; Unity's order: up, down, left, right, B, A
    lda.l !tmp
    bit #$08
    bne .tok
    iny
    bit #$04
    bne .tok
    iny
    bit #$02
    bne .tok
    iny
    bit #$01
    bne .tok
    iny
    lda.l !tmp+1
    bit #$08
    bne .tok
    iny
    bit #$80
    bne .tok
    bra .out
.tok:
    tya
    sta.l !tmp
    lda.l !step
    tax
    lda.l !T_KONAMI,x
    cmp.l !tmp
    beq .next
    lda.l !tmp                      ; wrong: start again (at 1 when it is the first token)
    beq +
    lda #$00
    bra ++
+   lda #$01
++  sta.l !step
    bra .out
.next:
    inx
    txa
    sta.l !step
    cmp #10
    bcc .out
    lda #$00
    sta.l !step
    ldx #$00
    jsr unlock
    ldx #$04                        ; the last A accepts no menu item
-   lda.l $000036,x
    and #$7F
    sta.l $000036,x
    dex
    bpl -
.out:
    rep #$30
    ply
    plx
    pla
    plp
    rtl

; ---------------------------------------------------------------------------
; A (16-bit) = job list offset in T_JOBS: the NMI sends it.
start_jobs:
    sep #$20
    pha
    lda #$00
    sta.l !jbusy
    pla
    rep #$20
    sta.l !joff
    lda #$0000
    sta.l !jdone
    sep #$20
    lda #$01
    sta.l !jbusy
    rts

; ---------------------------------------------------------------------------
ach_tick:
    php
    rep #$30
    pha
    phx
    phy
    phb
    sep #$30
    lda #$7E
    pha
    plb
    rep #$20
    lda.l !sig
    cmp #$5AA5
    sep #$20
    bne .out
    lda.l $000068                   ; video frames since the last tick (1-4): Unity's timings
    sec
    sbc.l !last
    bne +
    lda #$01
+   cmp #$05
    bcc +
    lda #$04
+   sta.l !dn
    lda.l $000068
    sta.l !last
    lda.l $7E1031
    cmp #!SCENE
    beq .scene
    lda.l !scn                      ; the scene is over: its HDMA and color math off
    beq +
    jsr scene_off
    lda #$01
    sta.l !sfade
+   lda #$00
    sta.l !scn
    lda.l !sfade                    ; its fade-out: SB5's title cursor object hops on B
    beq .toast                      ; (its gears in OAM 0): no sprite until the screen is black
    jsr hide_all
.toast:
-   jsr toast
    lda.l !dn
    dec a
    sta.l !dn
    bne -
    lda.l !pan                      ; the reset box: no title cursor over it
    beq .out
    lda #$E0
    sta.w !OAM+1
    bra .out
.scene:
    lda.l !scn
    beq .out
    jsr scene_tick
.out:
    rep #$30
    plb
    ply
    plx
    pla
    plp
    rtl

; Every sprite of SB5's OAM shadow off while the scene fades out; done once the screen is black.
hide_all:
    lda.l $7E0300
    bpl +
    lda #$00
    sta.l !sfade
    rts
+   rep #$10
    ldx #$0000
    lda #$E0
-   sta.w !OAM+1,x
    inx
    inx
    inx
    inx
    cpx #$0200
    bne -
    sep #$10
    rts

; SB5's random animated cells ($C1:6DB6 spawns up to 2 tasks $C1:6E11, each redrawing a cell's metatile
; through $C0:420A for 9 steps): still running from the title, they wrote into the scene's second picture
; (VRAM $3000-$33FF). Mode !SCENE: none spawned, the ones running wait (they go on back on the title).
cells_spawn:                        ; replaces LDA $1BA2 / CMP #$02 (carry set: none spawned)
    lda.l $7E1031
    cmp #!SCENE
    beq +
    lda $1BA2
    cmp #$02
    rtl
+   sec
    rtl
cells_step:                         ; replaces INC $0CAF,X / LDA $0CAF,X (A != 8: this step does nothing)
    lda.l $7E1031
    cmp #!SCENE
    beq +
    inc $0CAF,x
    lda $0CAF,x
    rtl
+   lda #$00
    rtl

; The scene's HDMA channels off, its color window / math too (unless the title has set its own).
scene_off:
    lda.l $7E033E
    and #$FF^((1<<!HWIN)|(1<<!HMATH))
    sta.l $7E033E
    lda.l $7E0AEA
    and #$FF^((1<<!HWIN)|(1<<!HMATH))
    sta.l $7E0AEA
    lda.l $7E0313
    cmp #$10
    bne +
    lda #$00
    sta.l $7E0313
    lda.l $7E0308
    and #$CF
    sta.l $7E0308
+   rts

toast:
    lda.l !tst
    beq +
    brl .run
+   rep #$20
    lda.l !pend
    sep #$20
    bne +
    rts
+   jsr title_idle                  ; only on the idle title, nothing over it
    bcs +
    rts
+   lda.l !jbusy
    beq +
    rts
+   ldx #$00                        ; the first entry waiting
    rep #$20
    lda.l !pend
-   lsr
    bcs +
    inx
    bra -
+   txa
    sep #$20
    sta.l !tent
    rep #$20
    asl
    tax
    lda.l !T_BITS,x
    eor #$FFFF
    and.l !pend
    sta.l !pend
    lda.l !T_TOAST_JOBS,x
    jsr start_jobs
    rep #$30                        ; its palettes (6, 7) to SB5's CGRAM shadow
    lda.l !tent
    and #$00FF
    asl
    asl
    asl
    asl
    asl
    asl
    tax
    ldy #$0000
-   lda.l !T_TOAST_PALS,x
    sta.w !CGSH+2*(128+16*6),y
    inx
    inx
    iny
    iny
    cpy.w #64
    bcc -
    sep #$30
    lda.l !cgp
    ora #$01
    sta.l !cgp
    jsl !LIFEUP                     ; Unity's LifeUp.wav (asm/title_music.asm)
    lda #$01
    sta.l !tst
    lda #$00
    sta.l !tim
    sta.l !tim+1
    rts

.run:
    jsr title_idle
    bcs +
    rep #$20                        ; the title is gone: shown again next time
    lda.l !tent
    and #$00FF
    asl
    tax
    lda.l !T_BITS,x
    ora.l !pend
    sta.l !pend
    sep #$20
    brl .off
+   lda.l !tst
    cmp #$01
    bne .s2
    lda.l !tim                      ; loading: tiles in VRAM, the sound in ARAM (or 1 s)
    inc a
    sta.l !tim
    cmp #60
    bcs +
    lda.l !jbusy
    bne .wait
    lda.l !AUXN
    bne .wait
+   lda #$02
    sta.l !tst
    lda #$00
    sta.l !tim
.wait:
    rts
.s2:
    cmp #$02
    bne .s3
    lda.l !tim
    tax
    lda.l !T_EASE_IN,x
    sta.l !toy
    inx
    txa
    sta.l !tim
    cmp #!TOAST_IN
    bcc .draw
    lda #$03
    sta.l !tst
    lda #$00
    sta.l !tim
    bra .draw
.s3:
    cmp #$03
    bne .s4
    lda #$00
    sta.l !toy
    rep #$20
    lda.l !tim
    inc a
    sta.l !tim
    cmp.w #!TOAST_HOLD
    sep #$20
    bcc .draw
    lda #$04
    sta.l !tst
    lda #$00
    sta.l !tim
    sta.l !tim+1
    bra .draw
.s4:
    lda.l !tim
    tax
    lda.l !T_EASE_OUT,x
    sta.l !toy
    inx
    txa
    sta.l !tim
    cmp #!TOAST_OUT
    bcc .draw
.off:
    lda #$00
    sta.l !tst
    jmp hide_toast
.draw:
    jmp draw_toast

; The toast's 36 sprites (OAM !TOAST_OAMI on, DBR $7E): Y = TOAST_Y + dy + !toy, hidden above -15.
draw_toast:
    rep #$30
    lda.l !tent
    and #$00FF
    asl
    asl
    asl
    asl
    sta.l !tmp
    asl
    asl
    asl
    clc
    adc.l !tmp                      ; * 144
    tax
    ldy.w #4*!TOAST_OAMI
    sep #$20
    lda #36
    sta.l !cnt
.one:
    lda.l !T_TOAST_OAM+3,x
    beq .hid
    lda.l !T_TOAST_OAM+1,x
    clc
    adc #!TOAST_Y
    clc
    adc.l !toy
    cmp #$80
    bcc +
    cmp #$F1
    bcc .hid
+   sta.w !OAM+1,y
    lda.l !T_TOAST_OAM,x
    clc
    adc #!TOAST_X
    sta.w !OAM,y
    lda.l !T_TOAST_OAM+2,x
    sta.w !OAM+2,y
    lda.l !T_TOAST_OAM+3,x
    sta.w !OAM+3,y
    bra .nx
.hid:
    lda #$E0
    sta.w !OAM+1,y
.nx:
    inx
    inx
    inx
    inx
    iny
    iny
    iny
    iny
    lda.l !cnt
    dec a
    sta.l !cnt
    bne .one
    ldx.w #!TOAST_OAMI/4            ; X < 256
    lda #$00                        ; small = 16x16 (OBSEL $63 on the title)
-   sta.w !OAMHI,x
    inx
    cpx.w #(!TOAST_OAMI+36)/4
    bcc -
    sep #$30
    rts

hide_toast:
    rep #$30
    ldy.w #4*!TOAST_OAMI
    sep #$20
    lda #$E0
-   sta.w !OAM+1,y
    iny
    iny
    iny
    iny
    cpy.w #4*(!TOAST_OAMI+36)
    bcc -
    sep #$30
    rts

; ---------------------------------------------------------------------------
; The scene, each tick (DBR $7E): the cursor's sequence, both cursors (OAM !SC_OAM..+3), the background's
; next picture for the NMI.
scene_tick:
-   lda.l !curt
    dec a
    sta.l !curt
    bne +
    lda #!CURF
    sta.l !curt
    lda.l !curi
    inc a
    cmp #!CURN
    bcc ++
    lda #$00
++  sta.l !curi
+   lda.l !swp
    dec a
    sta.l !swp
    bne +
    lda #!SWAP
    sta.l !swp
    lda.l !bg2sc
    eor #!BG2SCA^!BG2SCB
    sta.l !bg2sc
+   lda.l !dn
    dec a
    sta.l !dn
    bne -
    lda.l !curi                     ; tiles of the step: top, bottom
    asl a
    tax
    lda.l !T_CURSOR_SEQ,x
    sta.w !OAM+4*!SC_OAM+2
    sta.w !OAM+4*!SC_OAM+10
    lda.l !T_CURSOR_SEQ+1,x
    sta.w !OAM+4*!SC_OAM+6
    sta.w !OAM+4*!SC_OAM+14
    lda #!CURLX
    sta.w !OAM+4*!SC_OAM
    sta.w !OAM+4*!SC_OAM+4
    lda #!CURRX
    sta.w !OAM+4*!SC_OAM+8
    sta.w !OAM+4*!SC_OAM+12
    lda #!CURY
    sta.w !OAM+4*!SC_OAM+1
    sta.w !OAM+4*!SC_OAM+9
    lda #!CURYB
    sta.w !OAM+4*!SC_OAM+5
    sta.w !OAM+4*!SC_OAM+13
    lda #$30|(!CURPAL<<1)           ; priority 3, its OBJ palette (not 0: SB5's title cursor object loads its colors there)
    sta.w !OAM+4*!SC_OAM+3
    sta.w !OAM+4*!SC_OAM+7
    lda #$70|(!CURPAL<<1)           ; the right one mirrored
    sta.w !OAM+4*!SC_OAM+11
    sta.w !OAM+4*!SC_OAM+15
    lda #$00                        ; small (16x16), X < 256
    sta.w !OAMHI+!SC_OAM/4
    rts

; ---------------------------------------------------------------------------
; NMI (after SB5's and the title's parts).
ach_nmi:
    php
    rep #$30
    pha
    phx
    phy
    phb
    sep #$20
    lda #$00
    pha
    plb
    rep #$20
    lda.l !sig
    cmp #$5AA5
    beq +
    brl .out
+   sep #$20
    lda.l !scn                      ; the scene: its background picture
    beq +
    lda.l $7E1031
    cmp #!SCENE
    bne +
    lda.l !bg2sc
    sta $2108
+   lda.l !cgp
    ora.l !jbusy
    bne .piece
    brl .out
.piece:
    sep #$20
    lda $213F                       ; V counter: only inside vblank, with room left
    lda $2137
    lda $213D
    xba
    lda $213D
    and #$01
    xba
    rep #$30
    cmp.w #225
    bcs +
    brl .out
+   cmp.w #250
    bcc +
    brl .out
+   sep #$20
    lda.l !cgp
    beq .job
    lsr
    bcc +
    lda #128+16*6                   ; the toast's palettes: OBJ 6-7
    sta $2121
    rep #$20
    lda.l !tent
    and #$00FF
    asl
    asl
    asl
    asl
    asl
    asl
    clc
    adc.w #!T_TOAST_PALS
    sta $4302
    lda.w #64
    sta $4305
    sep #$20
    lda.b #!T_TOAST_PALS>>16
    sta $4304
    stz $4300
    lda #$22
    sta $4301
    lda #$01
    sta $420B
+   lda #$00
    sta.l !cgp
    brl .piece
.job:
    lda.l !jbusy
    bne +
    brl .out
+   rep #$30
    lda.l !joff
    tax
    lda.l !T_JOBS+5,x               ; size 0: the list is done
    bne +
    sep #$20
    lda #$00
    sta.l !jbusy
    brl .out
+   sec
    sbc.l !jdone
    cmp.w #512
    bcc +
    lda.w #512
+   sta $4305
    sta.l !tmp
    lda.l !jdone
    lsr
    clc
    adc.l !T_JOBS+3,x
    sta $2116
    lda.l !T_JOBS,x
    clc
    adc.l !jdone
    sta $4302
    sep #$20
    lda.l !T_JOBS+2,x
    sta $4304
    lda #$80
    sta $2115
    lda #$01
    sta $4300
    lda #$18
    sta $4301
    lda #$01
    sta $420B
    rep #$20
    lda.l !jdone
    clc
    adc.l !tmp
    sta.l !jdone
    cmp.l !T_JOBS+5,x
    bcc +
    txa                             ; the next job
    clc
    adc.w #7
    sta.l !joff
    lda #$0000
    sta.l !jdone
+   brl .piece
.out:
    rep #$30
    plb
    ply
    plx
    pla
    plp
    rtl

; ---------------------------------------------------------------------------
; FF 1A FE n (from pick_op: M/X 8-bit, [$0A] = n, $73 = the task).
ach_op:
    lda [$0A]
    pha
    rep #$20
    inc $0A
    sep #$20
    jsr init
    pla
if !CRED_OP
    cmp #$30                        ; $30-: the credits (asm/credits.asm)
    bcc +
    jml !CRED_OP
+
endif
    cmp #$10
    bne +
    jmp scene_setup
+   cmp #$11
    bne +
    jmp scene_loop
+   cmp #$20
    bne +
    jmp reset_open
+   cmp #$21
    bne +
    jmp reset_wait
+   cmp #$22
    bne +
    jmp reset_input
+   cmp #$23
    bne +
    jmp reset_erase
+   cmp #$24
    bne +
    jmp reset_close
+   rtl

; ---- the scene ----------------------------------------------------------------
; Handler 2 of mode !SCENE, the screen black: forced blank kept by the INIDISP shadow until the fade-in.
scene_setup:
    php
    sep #$30
    lda #$80
    sta.l $7E0300                   ; INIDISP shadow: forced blank (the fade-in sets it)
    sta.l $002100
    lda #$01                        ; mode 1
    sta.l $7E0302
    sta.l $002105
    lda #$63                        ; OBJ 16x16 / 32x32 at $6000 (as the title)
    sta.l $7E0301
    sta.l $002101
    lda #!BG1SC
    sta.l $7E0368
    sta.l $002107
    lda #!BG2SCA
    sta.l $7E0369
    sta.l $002108
    sta.l !bg2sc
    lda #!NBA
    sta.l $00210B
    ldx #$0C                        ; windows, TM / TS, color math off: $0306-$0312
    lda #$00
-   sta.l $7E0306,x
    dex
    bpl -
    lda #$13                        ; BG1, BG2, OBJ
    sta.l $7E030F
    lda #$00
    sta.l $7E0313
    sta.l $7E0314
    sta.l $7E0315
    sta.l $7E0316
    sta.l $7E0317
    rep #$20                        ; V scroll -1 (screen line 1 = map line 0, as the sprites' Y)
    lda #$03FF
    sta.l $7E031F
    sta.l $7E0321
    lda #$0000
    sta.l $7E0319
    sta.l $7E031B
    sep #$20
    rep #$30                        ; the DMA list (channel 6: the NMI uses 0)
    ldx #$0000
.dma:
    lda.l !T_SCENE_DMA+5,x
    beq .maps
    sta.l $004365
    lda.l !T_SCENE_DMA+3,x
    sta.l $002116
    lda.l !T_SCENE_DMA,x
    sta.l $004362
    sep #$20
    lda.l !T_SCENE_DMA+2,x
    sta.l $004364
    jsr dma6
    rep #$20
    txa
    clc
    adc.w #7
    tax
    bra .dma
.maps:
    lda.l !flags                    ; the panels: locked / all obtained
    and.w #!FULL
    cmp.w #!FULL
    sep #$20
    lda #$00
    bcc +
    lda #$01
+   sta.l !scst
    rep #$20
    and #$0001
    asl a
    tax
    lda.l !T_SCENE_FGMAP,x
    sta.l $004362
    lda.w #!BG1MAP
    sta.l $002116
    lda.w #$0800
    sta.l $004365
    sep #$20
    lda.b #!FGBANK
    sta.l $004364
    jsr dma6
    lda #$00                        ; colors: BG 0-127 and OBJ palette 0
    sta.l $002121
    rep #$20
    lda.w #!T_SCENE_PALS
    sta.l $004362
    lda.w #$0100
    sta.l $004365
    sep #$20
    lda.b #!T_SCENE_PALS>>16
    sta.l $004364
    lda #$00
    sta.l $004360
    lda #$22
    sta.l $004361
    lda #$40
    sta.l $00420B
    lda #$80+16*!CURPAL
    sta.l $002121
    rep #$20
    lda.w #!T_SCENE_PALS+$100
    sta.l $004362
    lda.w #$0020
    sta.l $004365
    sep #$20
    lda #$40
    sta.l $00420B
    rep #$30                        ; and SB5's CGRAM shadow
    ldx #$0000
-   lda.l !T_SCENE_PALS,x
    sta.l $7E0000+!CGSH,x
    inx
    inx
    cpx.w #$0100
    bcc -
    ldx #$0000
-   lda.l !T_SCENE_PALS+$100,x
    sta.l $7E0000+!CGSH+$100+32*!CURPAL,x
    inx
    inx
    cpx.w #$0020
    bcc -
    sep #$30
    lda #$20                        ; the panels' see-through fills: color window = window 1 (left / right per line:
    sta.l $7E0308                   ; HDMA !HWIN), color math inside it on BG2 with the fixed color (CGADSUB and
    lda #$10                        ; COLDATA per line: HDMA !HMATH)
    sta.l $7E0313
    lda #$00
    sta.l $7E0314
    lda #$01                        ; WH0 / WH1
    sta.l $004300+16*!HWIN
    lda #$26
    sta.l $004301+16*!HWIN
    lda #$03                        ; CGADSUB x 2, COLDATA x 2
    sta.l $004300+16*!HMATH
    lda #$31
    sta.l $004301+16*!HMATH
    rep #$20
    lda.w #!T_SCENE_HWIN
    sta.l $004302+16*!HWIN
    lda.w #!T_SCENE_HMATH
    sta.l $004302+16*!HMATH
    sep #$20
    lda.b #!T_SCENE_HWIN>>16
    sta.l $004304+16*!HWIN
    sta.l $004304+16*!HMATH
    lda.l $7E033E                   ; on (SB5 reloads $0AEA from $033E)
    ora #(1<<!HWIN)|(1<<!HMATH)
    sta.l $7E033E
    lda.l $7E0AEA
    ora #(1<<!HWIN)|(1<<!HMATH)
    sta.l $7E0AEA
    lda #!SWAP
    sta.l !swp
    lda #!CURF
    sta.l !curt
    lda #$00
    sta.l !curi
    lda #$01
    sta.l !scn
    plp
    rtl

; VRAM DMA on channel 6 (source / size / address set), M 8-bit.
dma6:
    lda #$80
    sta.l $002115
    lda #$01
    sta.l $004360
    lda #$18
    sta.l $004361
    lda #$40
    sta.l $00420B
    rts

; Task 8: the scene until B (Unity: up / down move through the list; one entry for now).
scene_loop:
    lda #$00
    ldx #$04
-   ora.l $000036,x
    dex
    bpl -
    and #$08
    bne +
    jmp again
+   rtl

; ---- RESET SAVE ----------------------------------------------------------------
reset_open:
    rep #$30
    lda.w #!RESET_JOBS
    jsr start_jobs
    sep #$30
    lda.l !popen                    ; the title dimmed: BG1, BG2 and the backdrop halved
    bne +
    ldx #$04
-   lda.l $7E0313,x
    sta.l !cmsave,x
    dex
    bpl -
    lda #$01
    sta.l !popen
+   lda #$00
    sta.l $7E0313
    sta.l $7E0315
    sta.l $7E0316
    sta.l $7E0317
    lda #$E3
    sta.l $7E0314
    lda #$01
    sta.l !pan
    lda #$00
    sta.l $7E1032                   ; Unity: CANCEL first
    sta.l $7E1037
    rtl

reset_wait:
    lda.l !jbusy
    beq +
    jmp again
+   rtl

; $1032 = CANCEL (0) / RESET SAVE (1); $1037 = 0 moved, 1 erase, 2 leave.
reset_input:
    lda #$00
    ldx #$04
-   ora.l $00003B,x                 ; arrows, new presses: down 4, up 8 (as ach_pads)
    dex
    bpl -
    and #$0C
    beq .ab
    lda #$00                        ; consumed (the pad reader keeps them until a script op reads them)
    ldx #$04
-   sta.l $00003B,x
    sta.l $000040,x
    dex
    bpl -
    lda.l $7E1032
    eor #$01
    sta.l $7E1032
    lda #$00
    sta.l $7E1037
    lda #$01
    jsr sfx
    rtl
.ab:
    lda #$00
    ldx #$04
-   ora.l $000036,x
    dex
    bpl -
    bit #$08                        ; B: leave
    bne .leave
    and #$81                        ; A / Start
    bne +
    jmp again
+   jsr eat_ab
    lda.l $7E1032
    beq .leave
    lda #$01
    sta.l $7E1037
    lda #$04
    jsr sfx
    rtl
.leave:
    jsr eat_ab
    lda #$02
    sta.l $7E1037
    lda #$03
    jsr sfx
    rtl

eat_ab:
    lda #$00
    ldx #$04
-   sta.l $000036,x
    dex
    bpl -
    rts

; SB5's own initialisation of its battery RAM ($C0:4804: signature, files and their checks; JSR'd by its boot
; check with DB = $C0, M/X 8-bit, between writes of 1 / 0 to $30:6000), then no achievement.
reset_erase:
    php
    phb
    phd
    pea $0000                       ; D = 0, as at the boot
    pld
    sep #$30
    lda #$01
    sta.l $306000
    lda #$C0
    pha
    plb
    phk                             ; its RTS lands on the RTL at $C0:47CF, which comes back here
    per .back-1
    pea $47CE
    jml $C04804
.back:
    sep #$30
    lda #$00
    sta.l $306000
    rep #$20
    lda #$0000
    sta.l !flags
    sta.l !pend
    sep #$20
    lda #$00
    sta.l !step
    jsr wr_sram
    pld
    plb
    plp
    rtl

reset_close:
    lda #$00
    sta.l !pan
    lda.l !popen
    beq +
    lda #$00
    sta.l !popen
    ldx #$04
-   lda.l !cmsave,x
    sta.l $7E0313,x
    dex
    bpl -
+   rtl

; The task sleeps: its script pointer back to this op (FF 1A FE n), resumed by the interpreter ($C2:0211)
; next frame (asm/title_anim.asm title_op .again).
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

end:
print "SYM ach_pads ", hex(ach_pads)
print "SYM ach_tick ", hex(ach_tick)
print "SYM ach_nmi ", hex(ach_nmi)
print "SYM ach_op ", hex(ach_op)
print "SYM cells_spawn ", hex(cells_spawn)
print "SYM cells_step ", hex(cells_step)
print "SYM end ", hex(end)
