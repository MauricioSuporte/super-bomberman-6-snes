; World 3's room enemies and their shots (asm/w3en.asm, asm/w3fx.asm): state, in $7F. Included first by asm/w24.asm
!EON  = $7FE160                 ; per actor (24): 1 once it is set up
!ET   = $7FE178                 ; per actor: frames in the part
!EK   = $7FE1A8                 ; the kind (type - !TW3, or !KMINI)
!EC   = $7FE1A9                 ; scratch: a cell, a count
!EX   = $7FE1AB                 ; the actor
!EW   = $7FE1AC                 ; the nearest player's distance: across, down
!EFX  = $7FE1AE                 ; 1 once the shots are cleared (asm/w3fx.asm)
!EB   = $7FE500                 ; (World 3's stages only, as far as $7F:E6FF; set by w3e_init)
!EM   = !EB+$00                 ; per actor: 1 = an IceTower's small one
!EV   = !EB+$18
!EA   = !EB+$30                 ; a way kept
!ESP  = !EB+$48                 ; its speed now (0: w3e_speed)
!EFR  = !EB+$60                 ; fraction of a pixel
!SPIC = !EB+$78                 ; streamed kinds: the pose being sent or shown + 1 (0 none yet)
!SCOL = !EB+$90                 ; its next column ($FE all asked, $FF shown)
!SHLF = !EB+$A8                 ; the half shown
!SPL  = !EB+$C0                 ; the pieces shown (3 bytes)
!SPH  = !EB+$D8
!SPB  = !EB+$F0
!SBL  = !EB+$108                ; its sheet's first tile
!SBH  = !EB+$120
!SQL  = !EB+$138                ; where SB5's VRAM queue must have come
!SQH  = !EB+$150
!EHP  = !EB+$168                ; its hits left when the ability began
!SPASS = !EB+$1D4               ; the pass of the last columns sent (one send a pass)
!SS   = !EB+$1D8                ; scratch words
!EAN  = !EB+$1E0                ; scratch: w3e_chase's animations

!KICE  = 9
!KMINI = 17

macro ek(tab)                   ; A = tab[kind]. Keeps X, Y
    phx
    lda.l !EK
    tax
    lda.l <tab>,x
    plx
endmacro

!FK   = !EB+$180                ; 8 places: kind (0 free)
!FW   = !EB+$188                ; way
!FXX  = !EB+$190                ; place (as an actor's $182A / $1872)
!FYY  = !EB+$198
!FT   = !EB+$1A0                ; frames (a web's: pairs)
!FS   = !EB+$1A8                ; fraction
!FO   = !EB+$1B0                ; whose
!FN   = !EB+$1B8                ; cells / 1 once it flies / 2 stopped
!FBL  = !EB+$1C0                ; its tiles, its colors
!FBH  = !EB+$1C8
!FI   = !EB+$1D0                ; the place being moved
!FC   = !EB+$1D1                ; its cell
!FRUN = !EB+$1D2                ; 0: paused, stop-watch
!FH   = !EB+$1D3                ; 1: a seat was hit

