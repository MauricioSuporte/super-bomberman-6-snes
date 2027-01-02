; SB6 title music: streams a BRR recording to the SPC700 while the title is up.
;
; Hooks (bytes verified and patched by tools/sb6/features/title_music.py):
;   $C0:0CED  sound API entry (A = id, B = group). Title music request
;             (group 0, id 2) uploads the stream driver instead of starting
;             SB5's title song. While streaming, menu SFX (group 2) are
;             sent to the stream driver, which replays them (slots from
;             SFX_SLOTS, a 32-byte id -> slot table; 0 = no replay, dropped),
;             and any other request first gives the APU back to Hudson's
;             driver, then runs normally.
;   $C0:0B2C  main loop, once per frame before the wait for NMI: feeds the
;             stream.
;   $C0:0E58  end of a sample set upload, $C0:0F0A end of a song upload
;             (both still inside the upload session): the SB6 menu SFX.
;             Their three samples sit high in ARAM; a song that leaves that
;             area alone (SFX_SAFE, one byte per song) gets the samples (if
;             they are not there yet) and the SB6 definitions of SFX 1/3/4,
;             any other song gets SB5's definitions back (except one whose
;             own samples cover the SFX tables: SFX_SAFE = 2). A set upload
;             rewrites the definitions, so it is followed by the SB6 ones
;             again while they are in use.
;
; The same hooks call the in-game SFX code (asm/game_sfx.asm): GS_SOUND first
; in the sound API while Hudson's driver runs, GS_TICK every pass, GS_SET /
; GS_SONG inside the set / song upload sessions.
;
; Uploads go through the game's own routines in bank $C0 ($0F13 handshake,
; $0F62 list of [length, ARAM address, data] blocks ending in a zero length,
; $0F35 end + jump address read after the list); they end in RTS, so they are
; called with an RTL of that bank as their return address (RTL_C0).
;
; WRAM: $0100-$010D, $019A-$019B (bottom of the stack page; the stack never
; went below $01B3 in a 12000-frame run, see docs/ROM_MAP.md).
;
; Tracks: 0 = the title intro's sounds (the last chunk is silence and
; repeats until the music replaces it), 1 = the title music, 2 = the save
; file music of the Normal Game (its character selection plays it too), 3 =
; the Battle Mode menus' music, 4 = the fanfare of a battle's start (its last
; chunk is silence and repeats). The menu's sample set request (group 4, id
; SAVE_SET) asks for the menu's own Hudson song (menu_song: tools/compose_menus.py,
; an upload list of !SB1M_TABLE under the key $E0 + track): 2 in mode SAVE_MODE
; ($1031), 3 in mode BATTLE_MODE (SB5's music request there, group 0 id
; BATTLE_MUSIC, too); group 0 id BATTLE_START while 3 plays = its command 2
; (SB5's start jingle). The main-loop pass after the last SFX has ended
; releases the stream and uploads the song. While the title streams or a menu's
; song plays (!mm; modes 2-4) the menus' stop request ($10 $01) and their own
; sets (01 title, SAVE_SET) never reach Hudson; set 01 brings the title's
; stream back. Any other request ends it (the stage's song), once
; the last SFX sent (sfx_lens) has ended. Each track is a run of segments
; (SEGS file: bank, first chunk offset, end offset; a 0 bank ends the run,
; its word is the segment to loop to), so a track can use bank tails.
;
; Defines: CODE (address), L_STREAM (upload list: driver + prefill, JMP entry
; over the loader's RET; then the entry address), ENTRY (ARAM entry), L_SAMPLES / L_NEW / L_ORIG (upload lists:
; SFX samples, SB6 and SB5 SFX definitions), SFX_SAFE, NSONGS, SONG_TABLE,
; RTL_C0, SEGS (file), SEG_PRE / SEG_TITLE (offsets of each track's first segment), SAVE_SET, SAVE_MODE,
; BATTLE_MODE, BATTLE_MUSIC, BATTLE_START, L_MENU (L_NEW + the picker's color SFX),
; SFX_SLOTS (file).

asar 1.90
hirom
org !CODE

!active = $000100
!seq    = $000101
!ptr    = $000102
!bank   = $000104
!kick   = $000105       ; loader's last kick value
!frame  = $000106       ; NMI frame count at the last feed
!sfxtog = $000107       ; bit 6 toggles so repeated SFX commands differ
!sfxok  = $000108       ; 1 = the SB6 menu SFX samples are in ARAM
!sfxnew = $000109       ; 1 = Hudson's SFX 1/3/4 are the SB6 definitions
!track  = $00010A       ; music on: streaming 0 intro, 1 title; Hudson's (!mm) 2 save menu, 3 Battle menus, 4 battle start
!mm     = $00019C       ; 1 = a menu's Hudson song plays (menu_song)
!seg    = $00010B       ; word: offset in segs of the segment being sent
!pend   = $00010D       ; track (1-3) to start on a main-loop pass once the last SFX has ended, 0 = none
!auxn   = !AUXW         ; aux sample chunks still to send (lifeup; 0 = none)
!auxs   = !AUXW+1       ; 1 = command 30 sent for them
!auxp   = !AUXW+2       ; word: offset of the next one in LIFEUP_DATA
!sfxend = $00019A       ; NMI frame count when the driver's last SFX ends
!sfxon  = $00019B       ; 1 = that SFX may still play (release waits for it)
!NMI_FRAMES = $000068   ; incremented by the NMI handler ($C0:F431)
!MODE   = $7E1031       ; game mode (3 = Normal Game menu)
!song   = $0003CD       ; Hudson song currently in ARAM ($FF = none)

APUIO0 = $002140
APUIO1 = $002141
APUIO2 = $002142
APUIO3 = $002143

!LOW_FREE = 60          ; free chunks >= 60 (under ~1.6 s buffered): send 2 a frame

; Calls a routine of bank $C0 that ends in RTS (M/X 8-bit, D = 0).
macro c0call(addr)
    phk
    per ?back-1
    pea.w !RTL_C0-1
    jml <addr>
?back:
endmacro

; Uploads a list of blocks inside an open session.
macro sendlist(addr)
    lda.b #<addr>
    sta $48
    lda.b #<addr>>>8
    sta $49
    lda.b #<addr>>>16
    sta $4A
    stz $03D1
    %c0call($C00F62)
endmacro

; ---- $C0:0CED -------------------------------------------------------------
sound_hook:
    php
    rep #$30
    pha
    phx
    phy
    sep #$20
if !FD
    jsr fd_sound            ; SB1's / SB2's drivers (world map music)
    bcc +
    brl .swallow
+
endif
    lda.l !active
    bne +
    lda $06,s               ; in-game SFX (asm/game_sfx.asm) while Hudson's driver runs
    xba
    lda $05,s
    jsl !GS_SOUND
    bcc +
    brl .swallow
+   lda.l !active           ; the achievements scene (mode $0B) plays a Hudson song with no stage SFX data:
    bne +                   ; SB5's objects still running there ask for SFX $73, which ran the driver into
    lda.l $7E1031           ; its samples; only the menu SFX (ids under $20) go through
    cmp #$0B
    bne +
    lda $06,s
    cmp #$02
    bne +
    lda $05,s
    cmp #$61                ; (and its own: Unity's LifeUp.wav)
    beq +
    cmp #$20
    bcc +
    brl .swallow
+   lda $06,s               ; group
    cmp #$02
    bne .not_sfx
    lda.l !active
    bne +
    lda.l !mm
    beq ++
    jsr menu_sfx
    bcc ++
    brl .swallow
++  brl .original
+   lda $05,s               ; id
    cmp #$20
    bcc +
    brl .swallow
+   rep #$20
    and #$001F
    tax
    sep #$20
    lda.l sfx_slots,x
    beq +                   ; not replayable: dropped (port 0 is ours)
    jsr send_sfx
+   brl .swallow
.not_sfx:
    cmp #$00
    bne .other
    lda $05,s               ; id
    cmp #$02
    beq .title
    cmp #!BATTLE_MUSIC
    beq .battle
    cmp #!BATTLE_START      ; a battle starts: its fanfare follows the menus' music
    bne .other
    lda.l !mm
    beq .other
    lda.l !track
    cmp #$03
    bne .other
    lda #$04
    sta.l !track
    lda #$02                ; the song's command 2: SB5's start jingle
    jsr hudson_cmd
    brl .swallow
.battle:
    lda #$03
    jsr want
    brl .swallow
.title:
    lda.l !active           ; the title's pan sound (the intro ended or was skipped): the
    beq +                   ; music follows it, the driver (and its SFX) going on
    lda #$00
    sta.l !pend
    lda #$01
    jsr switch
    brl .swallow
+   lda.l !mm               ; from a menu: once its back sound has ended
    beq +
    lda #$01
    jsr want
    brl .swallow
+   lda #$00
    sta.l !pend
    lda #$01
    jsr start_stream
    brl .swallow
.other:
    lda.l !active           ; while the title streams or a menu's song plays (title, Normal
    ora.l !mm               ; Game menu, character selection), the next menu's stop
    bne +                   ; request and sample sets need no Hudson: the music goes on
    brl .hudson             ; until its own comes
+   lda.l !MODE
    cmp #$02
    bcc .hudson
    cmp #$05
    bcs .hudson
    lda $06,s
    cmp #$10
    bne +
    lda $05,s
    cmp #$01
    bne .hudson
    brl .swallow
+   cmp #$04
    bne .hudson
    lda $05,s
    cmp #$01                ; the title's set: back to the title (B on the
    bne +                   ; character selection)
    bra .want
+   cmp #!SAVE_SET
    bne .hudson
    lda.l !MODE
    cmp #!BATTLE_MODE
    bne +
    lda #$03
    bra .want
+   cmp #!SAVE_MODE
    bne .hudson
    lda.l $7E631A
    bne .hudson
    lda #$02
.want:
    jsr want
    brl .swallow
.hudson:
    jsr mm_leave            ; a menu's song: its last SFX ends first
    lda #$00                ; any other request cancels a pending menu music
    sta.l !pend
    lda $06,s
    cmp #$04
    bne +
    lda $05,s
    cmp #!SAVE_SET
    bne +
    lda.l !MODE
    cmp #!BATTLE_MODE       ; the Battle menus without a stream (after a battle):
    bne ++                  ; their music once the set is in
    lda #$03
    sta.l !pend
    bra +
++  cmp #!SAVE_MODE
    bne +
    lda.l $7E631A           ; back to the world map (zone done, pause menu): the menu
    bne +                   ; goes straight to the map, no save music
    lda #$02                ; Normal Game menu: the save music once the set is in
    sta.l !pend
+   lda.l !active
    beq .original
    jsr release
.original:
    rep #$30
    ply
    plx
    pla
    plp
    sta $9F                 ; replaced instructions
    xba
    cmp #$10
    jml $C00CF2
.swallow:
    rep #$30
    ply
    plx
    pla
    plp
    rtl

; A = track asked for: nothing when it is on or on its way, else for loop_hook.
want:
    pha
    lda.l !active
    ora.l !mm
    beq +
    lda.l !track
    cmp $01,s
    bne +
    lda #$00                ; it is on
    bra ++
+   lda $01,s
++  sta.l !pend
    pla
    rts

; A menu SFX goes to Hudson's driver while a menu's song plays ($07,s = its id,
; sound_hook's frame + 2): SB5's refusal 2 = the back sound; when it ends. The picker's color
; change has a command of its own (SB5's for that id is a stage SFX): C set = sent here.
menu_sfx:
    lda $07,s
    cmp #$02
    bne +
    lda #$03
    sta $07,s
+   cmp #$20
    bcs .out
    phx
    php
    rep #$30
    and #$001F
    tax
    sep #$20
    lda.l sfx_slots,x
    beq +
    rep #$20
    and #$001F
    tax
    sep #$20
    lda.l !NMI_FRAMES
    clc
    adc.l sfx_lens,x
    sta.l !sfxend
    lda #$01
    sta.l !sfxon
+   plp
    plx
    lda $07,s
    cmp #!PAL_ID
    bne .out
    lda #!PAL_CMD
    jsr hudson_sfx
    sec
    rts
.out:
    clc
    rts

; A = command for Hudson's driver, sent twice as SB5's sound API does.
hudson_cmd:
    php
    phb
    sep #$30
    pha
    lda #$80                ; (Hudson's routines use absolute $03Cx / $214x)
    pha
    plb
    lda $01,s
    %c0call($C00E7F)
    lda $01,s
    %c0call($C00E7F)
    pla
    plb
    plp
    rts

; A = SFX command, once.
hudson_sfx:
    php
    phb
    sep #$30
    pha
    lda #$80
    pha
    plb
    lda $01,s
    %c0call($C00E7F)
    pla
    plb
    plp
    rts

; A menu's song ends: the last SFX sent plays to its end.
mm_leave:
    php
    sep #$20
    lda.l !mm
    beq +
    jsr sfx_wait
    lda #$00
    sta.l !mm
+   plp
    rts

; A = track 2 / 3 (loop_hook): the stream is released, the menu's song uploaded
; with the SB6 menu SFX (its samples leave their ARAM alone) and started.
menu_song:
    php
    sep #$30
    sta.l !track
    phb
    phd
    pha
    lda.l !active
    beq +
    jsr release
+   lda #$80
    pha
    plb
    pea $0000
    pld
    pla
    clc
    adc #$E0
    cmp #$E2
    bne +
    lda.l !BRUSH            ; the Boss Rush's menus: their own (asm/modes.asm !BR)
    beq ++
    lda #$02
++  clc
    adc #$E2
+   sta $51                 ; (scratch of the upload routines)
    ldx #$00
-   lda.l !SB1M_TABLE,x
    cmp $51
    beq +
    inx
    inx
    inx
    inx
    bra -
+   jsr send_song
    lda.l !sfxok
    bne +
    %sendlist(!L_SAMPLES)
    lda #$01
    sta.l !sfxok
+   ldx #!SB1M_SONG
    jsl !GS_SONG
    %sendlist(!L_MENU)      ; after the in-game SFX's tables (instrument 31 is the cornered sound's in a stage)
    lda #$01
    sta.l !sfxnew
    stz $03D1
    %c0call($C00F35)
    lda #$FF                ; neither a song nor its sequence set of Hudson's is in ARAM
    sta $03CD
    sta $03CE
    lda #$00
    sta.l !SB1M_FLAG
    lda #$01
    sta.l !mm
    jsr hudson_cmd          ; its command 1
    pld
    plb
    plp
    rts

; World 1's SB1 music (tools/sb6/features/sb1_music.py): JML from Hudson's
; song upload $C0:0E9C (A = song, M/X 8-bit). On a stage of !SB1M_TABLE
; ([stage, upload list (long)] ..., $FF), SB5's ZONE1 samples (song
; !SB1M_SB5SONG, loaded with its sequence while the stage loads) are replaced
; by SB1's song + SB5's jingles, so music id 6 later only sends command 1. As song_hook does for a song over the menu SFX samples: SB5's
; SFX definitions back; game_sfx's gs_song = SB1M_SONG (R kept, no part B).
; The list also overwrites set !SB1M_SB5SET's sequence, which Hudson still
; counts as loaded ($03CE): !SB1M_FLAG = $A5 says so, and the next upload of
; song !SB1M_SB5SONG on another stage first sends that set again ($C0:1171
; skipped it). $03CE itself stays, or music id 6 would reload the set over
; the list.
sb1m_song:
    phy
    phx
    cmp #!SB1M_SB5SONG
    beq +
    cmp #$03                ; SB5's map song (music id 4 = set $2A song 3): the world map's own (mode 3 in the table:
    bne .orig               ; ZONE3; tools/sb6/features/sb1_music.py "w3mapm")
    pha
    lda.l !MODE
    cmp #$03
    bne .sb5
    pla
+   pha
    lda.l !MODE             ; the key: the stage; in a Battle arena the player's song (asm/arena.asm !SONGK, $D0 on),
    cmp #$74                ; at a battle's end (mode 5) its own (asm/battle_win.asm)
    beq ++
    cmp #$05
    bne +
++  lda.l $7FEF8F
+   sta.l $7FEFEB
    ldx #$00
-   lda.l !SB1M_TABLE,x
    cmp #$FF
    beq .none
    cmp.l $7FEFEB
    beq .ours
    inx
    inx
    inx
    inx
    bra -
.none:
    lda $01,s
    cmp #!SB1M_SB5SONG
    bne .sb5                ; (SB5's map song: as it is)
    lda.l !SB1M_FLAG
    cmp #$A5
    bne .sb5
    lda #$00
    sta.l !SB1M_FLAG
    lda.l $0003CE
    cmp #!SB1M_SB5SET
    bne .sb5
    phb
    pha
    lda #$80
    pha
    plb
    pla
    %c0call($C00E31)        ; Hudson's set upload (A = set)
    plb
.sb5:
    pla
.orig:
    asl
    tax
    lda #$DA
    jml $C00EA2
.ours:
    pla
    php
    phb
    sep #$30
    lda #$80                ; Hudson's routines use absolute $03Cx / $214x
    pha
    plb
    jsr send_song
    lda #$00
    sta.l !sfxok
    sta.l !sfxnew
    %sendlist(!L_ORIG)
    ldx #!SB1M_SONG
    jsl !GS_SONG            ; in-game SFX: R, tables, the cornered sample's entry
    stz $03D1
    %c0call($C00F35)        ; close it
    lda #$A5                ; set !SB1M_SB5SET's sequence is gone from ARAM
    sta.l !SB1M_FLAG
    plb
    plp
    jml $C00F10             ; PLX / PLY / RTS of the original

; X = entry of !SB1M_TABLE: opens the upload session and sends its list (M/X 8-bit, DB $80, D 0).
send_song:
    lda.l !SB1M_TABLE+1,x   ; the stage's list -> $48-$4A
    sta $48
    lda.l !SB1M_TABLE+2,x
    sta $49
    lda.l !SB1M_TABLE+3,x
    sta $4A
    %c0call($C00F13)        ; open the upload session (keeps $48-$4A)
    stz $03D1
    %c0call($C00F62)        ; send the list at [$48]
    ; the blocks it shares with other songs (stored once, sb1_music.song_list):
    ; after its end word and jump address, [length, ARAM address, ROM address
    ; (long)] ..., then a zero length; each sent with Hudson's raw mode
    ; ($03D1 = 1: $4C bytes from [$48] to ARAM $03CF), as $C0:0EF9 sends samples
    rep #$20
    lda $48
    clc
    adc #$0002
    sta $4F
    sep #$20
    lda $4A
    sta $51
.shared:
    rep #$20
    lda [$4F]
    beq .shared_end
    sta $4C
    ldy #$02
    lda [$4F],y
    sta $03CF
    ldy #$04
    lda [$4F],y
    sta $48
    sep #$20
    ldy #$06
    lda [$4F],y
    sta $4A
    lda #$01
    sta $03D1
    %c0call($C00F62)
    stz $03D1
    rep #$20
    lda $4F
    clc
    adc #$0007
    sta $4F
    bra .shared
.shared_end:
    sep #$20
    rts

; A = slot (1-31): port 0 = $80 | toggle | slot, then waits for the echo.
send_sfx:
    pha
    phx
    php
    rep #$30
    and #$001F
    tax
    sep #$20
    lda.l !NMI_FRAMES       ; when it ends (release waits for it)
    clc
    adc.l sfx_lens,x
    sta.l !sfxend
    lda #$01
    sta.l !sfxon
    plp
    plx
    lda.l !sfxtog
    eor #$40
    and #$40
    sta.l !sfxtog
    ora $01,s
    ora #$80
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    pla
    rts

sfx_slots:
    incbin "!SFX_SLOTS"
sfx_lens:                   ; frames each slot's SFX plays
    db !SFX_LENS

; ---- $C0:0B2C -------------------------------------------------------------
loop_hook:
    php
    sep #$20
    lda.l !sfxon            ; the last SFX has ended
    beq ++
    lda.l !sfxend
    sec
    sbc.l !NMI_FRAMES
    beq +
    bpl ++
+   lda #$00
    sta.l !sfxon
++  lda.l !pend             ; a menu's music asked for: when the last SFX has ended
    beq .feed
    lda.l !sfxon
    bne .feed
    lda.l !pend
    pha
    lda #$00
    sta.l !pend
    pla
    cmp #$02
    bcs .menu
    lda.l !active
    bne .on
    lda #$01
    jsr start_stream
    bra +
.on:
    lda #$01
    jsr switch
    bra +
.menu:
    jsr menu_song
    bra +
.feed:
    lda.l !active
    beq +
    jsr feed
+   jsl !GS_TICK
    plp
    lda $03BF               ; replaced instructions
    bne +
    jml $C00B31
+   jml $C00B35

; A = track, the driver running: it goes on (an SFX it plays too), its ring
; is emptied and the track's segments follow (every track has the driver's
; rate; command 31 carries the track's volumes). Same track: nothing.
switch:
    php
    sep #$30
    cmp.l !track
    beq .same
    sta.l !track
    asl
    tax
    lda.l track_vols,x
    sta.l APUIO1
    lda.l track_vols+1,x
    sta.l APUIO2
    lda.l !sfxtog
    eor #$40
    and #$40
    sta.l !sfxtog
    ora #$9F
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    rep #$30                ; (X = track * 2, its high byte 0)
    lda.l seg_start,x
    sta.l !seg
    tax
    lda.l segs+1,x
    sta.l !ptr
    sep #$20
    lda.l segs,x
    sta.l !bank
    lda.l !NMI_FRAMES
    sta.l !frame
.same:
    plp
    rts

; voice / main volume of each track (the drivers' VOL / MVOL)
track_vols:
    db !TRACK_VOLS

; JSL (M/X 8-bit, from asm/title_anim.asm): streams the title intro's pan
; sound, then silence (its last chunk repeats) until the music is asked for.
pre_start:
    php
    sep #$20
    lda.l !active
    bne +
    lda #$00
    sta.l !pend             ; (a menu's back asked for the title's music: after the intro it is asked for again;
    jsr start_stream        ; started twice, Hudson's loader would be waited for in the stream driver: a hang)
+   plp
    rtl

; A = track. Hudson's loader (port 1 = $10) <- the SFX samples (when they
; are not in ARAM), the SB6 SFX definitions, the driver (with the title's
; volumes) + prefill and a JMP entry over the loader's final RET at $1041, so
; the end of the upload runs the driver. A later track is then switched to
; (command 31 carries its volumes).
start_stream:
    php
    sep #$30
    pha
    lda #$00
    sta.l !mm
    %c0call($C00F13)
    lda.l !sfxok
    bne +
    %sendlist(!L_SAMPLES)
    lda #$01
    sta.l !sfxok
+   %sendlist(!L_NEW)
    lda #$01
    sta.l !sfxnew
    %sendlist(!L_STREAM)
    %c0call($C00F35)        ; end of upload: the loader "returns" into the driver
    lda $4B                 ; the session's last kick
    sta.l !kick
    inc a
    and #$7F
    sta.l !seq
    lda $01,s
    cmp #$02
    bcc +
    lda #$01
+   sta.l !track
    rep #$30
    and #$00FF
    asl
    tax
    lda.l seg_start,x
    sta.l !seg
    tax
    lda.l segs+1,x
    sta.l !ptr
    sep #$20
    lda.l segs,x
    sta.l !bank
    sep #$30
    lda.l !NMI_FRAMES
    sta.l !frame
    lda #$00                ; a new driver: no aux sample on its way
    sta.l !auxn
    lda #$01
    sta.l !active
    lda #$FF
    sta.l !song             ; the ring overwrites SB5's title song
-   lda.l APUIO3            ; the driver runs: from here on it reads its commands
    cmp #$5B
    bne -
    pla
    cmp #$02
    bcc +
    jsr switch
+   plp
    rts

; ---- $C0:0E58 (JSR $0F62 : JSR $0F35), M/X 8-bit --------------------------
set_hook:
    %c0call($C00F62)        ; the set
    jsl !GS_SET             ; in-game SFX tables (and their samples when missing)
    lda.l !sfxnew
    beq +
    %sendlist(!L_NEW)       ; set 1 holds SB5's definitions
+   %c0call($C00F35)
    rtl

; ---- $C0:0F0A (JSR $0F35 : STZ $03D1), M/X 8-bit, $4F = the song's record --
song_hook:
    rep #$30
    ldx #$0000
-   lda.l !SONG_TABLE,x
    cmp $4F
    beq +
    inx
    inx
    cpx.w #2*!NSONGS
    bcc -
+   txa                     ; not in the table: the entry after the last is 0
    lsr
    tax
    sep #$30
    phx                     ; song number, for gs_song
    lda.l !SFX_SAFE,x
    beq .unsafe
    cmp #$02                ; the song's samples lie over the SFX tables (boot
    bne +                   ; jingle): nothing of ours is written into them
    lda #$00
    sta.l !sfxok
    sta.l !sfxnew
    bra .end
+
    lda.l !sfxok
    bne +
    %sendlist(!L_SAMPLES)
    lda #$01
    sta.l !sfxok
+   %sendlist(!L_NEW)
    lda #$01
    sta.l !sfxnew
    bra .end
.unsafe:
    lda #$00
    sta.l !sfxok
    sta.l !sfxnew
    %sendlist(!L_ORIG)
.end:
    plx
    jsl !GS_SONG            ; in-game SFX: samples, tables
    stz $03D1
    %c0call($C00F35)
    rtl

; Stream driver -> back into Hudson's driver (see asm/spc/stream.asm).
;
; First the last SFX (sfx_wait).
release:
    php
    sep #$20
    jsr sfx_wait
    bra release_go

sfx_wait:
    lda.l !sfxon            ; an SFX of the driver still playing: it ends first
    beq .done               ; (frames counted on the vblank flag: NMI may be off)
    lda #$00
    sta.l !sfxon
    lda.l !sfxend
    sec
    sbc.l !NMI_FRAMES
    beq .done
    bmi .done
    cmp #!SFX_MAXLEN+1
    bcs .done
-   pha
--  lda.l $004212
    bmi --
--  lda.l $004212
    bpl --
    pla
    dec a
    bne -
.done:
    rts

release_go:
    lda #$80
    sta.l APUIO0
-   lda.l APUIO3
    cmp #$A5
    bne -
    lda #$00                ; ports as the loader left them
    sta.l APUIO1
    rep #$20
    lda #!ENTRY
    sta.l APUIO2
    sep #$20
    lda.l !kick
    sta.l APUIO0
-   lda.l APUIO3
    cmp #$AA
    bne -
    lda #$00
    sta.l !active
    sta.l !auxn
    lda #$FF
    sta.l !song
    plp
    rts

; ---- lifeup (JSL, any M/X): the achievements' unlock sound ----------------
; Only while a menu streams: its sample goes to the driver as aux chunks (a
; few per feed), then its SFX slot plays. Out: C set = it is on its way.
lifeup:
    php
    sep #$20
    lda.l !active
    beq .no
    lda.l !auxn
    bne .no
    lda #!LIFEUP_CHUNKS
    sta.l !auxn
    lda #$00
    sta.l !auxs
    sta.l !auxp
    sta.l !auxp+1
    plp
    sec
    rtl
.no:
    plp
    clc
    rtl

; feed, while !auxn > 0 (M 8-bit, X 16-bit): command 30, then up to 3 of the
; sample's chunks; the last one starts its SFX slot.
aux_feed:
    phb
    lda.l !auxs
    bne +
    lda #!LIFEUP_CHUNKS
    sta.l APUIO1
    lda.l !sfxtog
    eor #$40
    and #$40
    sta.l !sfxtog
    ora #$80|30
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    lda #$01
    sta.l !auxs
+   lda.b #!LIFEUP_DATA>>16
    pha
    plb
    lda #$03
    pha
.chunk:
    rep #$20
    lda.l !auxp
    clc
    adc.w #!LIFEUP_DATA
    tay
    sep #$20
    ldx.w #54
    lda.l !seq
    xba
.triple:
    lda.w $0000,y
    sta.l APUIO1
    iny
    lda.w $0000,y
    sta.l APUIO2
    iny
    lda.w $0000,y
    sta.l APUIO3
    iny
    xba
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    inc a
    and #$7F
    xba
    dex
    bne .triple
    xba
    sta.l !seq
    rep #$20
    lda.l !auxp
    clc
    adc.w #162
    sta.l !auxp
    sep #$20
    lda.l !auxn
    dec a
    sta.l !auxn
    bne +
    lda #!LIFEUP_SLOT       ; all in ARAM: play it
    jsr send_sfx
    lda #$FF                ; a song's samples there are gone
    sta.l !song
    bra ++
+   pla
    dec a
    pha
    bne .chunk
++  pla
    plb
    rts

if !FD
; ---- Super Bomberman 1's / 2's sound drivers on the world map ---------------
; ZONE1 plays SB1's map song with SB1's own driver, ZONE2 SB2's with SB2's
; (tools/sb6/features/world_map.py). The map's zone setup calls map_music
; (asm/world_map.asm wmap_op) with the zone's driver (0 = Hudson's, SB5's map
; song); SB5's map music request (group 0, id !MAP_REQ) then starts it, or,
; when the map song already plays (an L/R zone change), map_music switches
; drivers itself. Starting a driver: when Hudson's runs, its loader gets a
; stub at $1100 (mute, IPL ROM on, JMP $FFC0) and a JMP to it over the
; loader's final RET; the IPL ROM gets the driver's list (a loader at $0200,
; extra blocks, a segment table) and the loader takes the parts of the sound
; RAM image the map plays, 3 bytes per handshake (SB1 23 KB ~0.6 s, SB2 32 KB
; ~0.9 s), then jumps to the driver's cold start; then its song command. Leaving: SB1 port 0 $37, SB2
; port 1 command 6 make them jump back to the IPL ROM; then either the next
; driver or Hudson's ($C0:0CCF, SB5's own sound init at power-on: sets $58
; and $56). While a foreign driver runs, SB5's menu SFX 1 (move) and 4
; (accept) become its own (table), other SFX, data streams and driver
; commands (group $10) are dropped, and any other request first brings
; Hudson's driver back, then runs normally.
;
; fd_table, per driver (12 bytes): upload list (3), part list (3: entries
; ROM address (3), triples (2), ending with triples 0), ready values of ports
; 2 / 3, song command, echo xor of port 0, SFX move / accept.
!fdon   = $00018D           ; foreign driver running (0 = Hudson's)
!fdreq  = $00018E           ; the map's driver (set by map_music)
!fdcmd  = $00018F           ; last command on port 0
!fdp1   = $000191           ; last command on port 1
!fdtmp  = $000192           ; scratch
!mapon  = $000193           ; 1 = the map music was requested (and plays)
!fdpart = $000194           ; a part's source bank
!fdseq  = $000195           ; upload sequence

; In: [$07,s]/[$08,s] = id / group (sound_hook's frame, +2 for the JSR).
; C set = request consumed.
fd_sound:
    lda $08,s               ; group
    bne .notmap
    lda $07,s
    cmp #!MAP_REQ
    bne .notmap
    lda #$01                ; ---- the map music
    sta.l !mapon
    lda.l !fdreq
    cmp.l !fdon
    beq .same
    lda.l !fdon
    beq .from_hudson
    jsr fd_leave            ; foreign -> IPL ROM
    lda.l !fdreq
    bne +
    jsr fd_hudson           ; -> Hudson's driver, which plays the request
    clc
    rts
+   jsr fd_upload
    sec
    rts
.from_hudson:
    lda #$00
    sta.l !pend
    lda.l !active
    beq +
    jsr release
+   jsr mm_leave
    jsr fd_start
    sec
    rts
.same:
    lda.l !fdon             ; the same music again: Hudson's plays it, a foreign one is kept
    beq .pass
    sec
    rts
.notmap:
    lda.l !fdon
    bne .foreign
    lda $08,s
    bne .pass
    lda #$00                ; another song: the map is left
    sta.l !mapon
    sta.l !fdreq
.pass:
    clc
    rts
.foreign:
    lda $08,s
    cmp #$02
    beq .sfx
    cmp #$03
    beq .eat_far
    cmp #$10
    beq .eat_far
    jsr fd_leave            ; anything else: Hudson's driver back first
    jsr fd_hudson
    lda #$00
    sta.l !mapon
    sta.l !fdreq
    clc
    rts
.eat_far:
    sec
    rts
.sfx:
    lda.l !fdon
    jsr fd_x                ; X = table offset
    lda $07,s
    cmp #$01
    beq +
    cmp #$04
    bne .eat
    inx                     ; accept: the driver's own SFX plays SB6's recording, so the
                            ; song goes on (world_map.py _sb1_accept / _sb2_accept)
+   lda.l fd_table+10,x     ; the driver's own SFX
    sta.l !fdtmp
    lda.l !fdon
    cmp #$01
    bne .sfx2
    lda.l !fdp1             ; SB1: port 1, new when bit 7 changes, echoed
    and #$80
    eor #$80
    ora.l !fdtmp
    sta.l !fdp1
    sta.l APUIO1
-   cmp.l APUIO1
    bne -
    bra .eat
.sfx2:
    lda.l !fdcmd            ; SB2: port 0 (with the songs), new when it changes, echoed xor $80
    and #$80
    eor #$80
    ora.l !fdtmp
    sta.l !fdcmd
    sta.l APUIO0
    eor #$80
-   cmp.l APUIO0
    bne -
.eat:
    sec
    rts

; X = (A - 1) * 12: the driver's entry in fd_table. M 8-bit.
fd_x:
    dec a
    sta.l !fdtmp
    asl a
    clc
    adc.l !fdtmp            ; * 3
    asl a
    asl a                   ; * 12
    sta.l !fdtmp
    lda #$00
    xba
    lda.l !fdtmp
    tax                     ; (X may be 16-bit: B = 0)
    rts

; Hudson's driver (or the stream driver) -> IPL ROM -> !fdreq.
fd_start:
    php
    sep #$30
    %c0call($C00F13)        ; Hudson's loader
    %sendlist(!FD_STUB)
    %c0call($C00F35)        ; its RET is a JMP to the stub now: SPC -> IPL ROM
    jsr fd_upload
    plp
    rts

; IPL ROM -> driver !fdreq, playing its song.
fd_upload:
    php
    sep #$30
    lda.l !fdreq
    jsr fd_x
    %c0call($C00F13)        ; the IPL ROM ($AA/$BB)
    lda.l !fdreq
    jsr fd_x
    lda.l fd_table+0,x
    sta $48
    lda.l fd_table+1,x
    sta $49
    lda.l fd_table+2,x
    sta $4A
    stz $03D1
    %c0call($C00F62)        ; loader at $0200 (+ extra blocks)
    %c0call($C00F35)        ; run it
    lda.l !fdreq
    jsr fd_x
    lda.l fd_table+3,x      ; the part list (its own pointer: $48-$4A are free again)
    sta $48
    lda.l fd_table+4,x
    sta $49
    lda.l fd_table+5,x
    sta $4A
    lda #$00
    sta.l !fdseq
    rep #$10
    ldy.w #$0000
.part:
    rep #$20
    lda [$48],y             ; source offset
    tax
    iny
    iny
    sep #$20
    lda [$48],y             ; source bank
    sta.l !fdpart
    iny
    rep #$20
    lda [$48],y             ; triples (0: the end)
    beq .sent
    iny
    iny
    phy
    tay
    sep #$20
    lda.l !fdseq
    xba
    lda.l !fdpart           ; A = bank, B = sequence
    jsr fd_send
    xba
    sta.l !fdseq
    ply
    bra .part
.sent:
    sep #$30
    lda #$00                ; final kick: ports 1-3 = 0, then port 0 = 0
    sta.l APUIO1
    sta.l APUIO2
    sta.l APUIO3
    lda.l !fdseq
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    lda #$00
    sta.l APUIO0
    lda.l !fdreq
    jsr fd_x
-   lda.l APUIO2            ; ready: the driver's init writes these
    cmp.l fd_table+6,x
    bne -
    lda.l APUIO3
    cmp.l fd_table+7,x
    bne -
    lda #$00
    sta.l !fdp1
    sta.l !fdcmd
    lda.l fd_table+8,x      ; the song (0: none)
    beq +
    sta.l !fdcmd
    sta.l APUIO0
    eor.l fd_table+9,x
-   cmp.l APUIO0            ; echoed when taken
    bne -
+
    lda.l !fdreq
    sta.l !fdon
    lda #$FF
    sta.l !song             ; nothing of Hudson's is left in ARAM
    sta.l $0003CE
    lda #$00
    sta.l !sfxok
    sta.l !sfxnew
    sta.l $000188           ; asm/game_sfx.asm: R not in ARAM, idle
    sta.l $000189
    sta.l $00018B
    sta.l $00018C
    plp
    rts

; A = source bank, X = offset, Y = triples, B = sequence (kept, next); M 8-bit, X 16-bit.
fd_send:
    phb
    pha
    plb
.triple:
    lda.w $0000,x
    sta.l APUIO1
    lda.w $0001,x
    sta.l APUIO2
    lda.w $0002,x
    sta.l APUIO3
    xba
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    inc a
    xba
    inx
    inx
    inx
    dey
    bne .triple
    plb
    rts

; Foreign driver -> IPL ROM (it jumps to $FFC0 after muting).
fd_leave:
    php
    sep #$30
    lda.l !fdon
    cmp #$02
    beq +
    lda.l !fdcmd            ; SB1 (1, stage drivers 4+): port 0 command $37
    and #$80
    eor #$80
    ora #$37
    sta.l APUIO0
    bra ++
+   lda.l !fdp1             ; SB2: port 1 command 6 (its RAM copy of the IPL ROM)
    and #$80
    eor #$80
    ora #$06
    sta.l APUIO1
    eor #$80
-   cmp.l APUIO1            ; taken (the handshake below writes port 1)
    bne -
++  lda #$00
    sta.l !fdon
    plp
    rts

; IPL ROM -> Hudson's driver (SB5's power-on sound init, waits for $AA/$BB).
fd_hudson:
    php
    sep #$30
    jsl $C00CCF
    lda #$00
    sta.l $000188
    sta.l $000189
    sta.l $00018B
    sta.l $00018C
    plp
    rts

; JSL, A = the map's driver (asm/world_map.asm wmap_op, a script op: the
; screen is dark). Switches now when the map music already plays.
map_music:
    php
    phb
    phd
    sep #$30
    pha
    lda #$80
    pha
    plb
    pea $0000
    pld
    pla
    sta.l !fdreq
    lda.l !mapon
    beq .done               ; the map music request will do it
    lda.l !fdreq
    cmp.l !fdon
    beq .done
    lda.l !fdon
    beq .from_hudson
    jsr fd_leave
    lda.l !fdreq
    bne +
    jsr fd_hudson           ; back to SB5's map song
    lda #$00
    xba
    lda #!MAP_REQ
    jsl $C00CED
    bra .done
+   jsr fd_upload
    bra .done
.from_hudson:
    lda #$00
    sta.l !pend
    lda.l !active
    beq +
    jsr release
+   jsr mm_leave
    jsr fd_start
.done:
    pld
    plb
    plp
    rtl

fd_table = !FD_TABLE
print "SYM map_music ", hex(map_music)
endif

; Sends 162-byte chunks if the ring has room: one per frame elapsed since the
; last call (the main loop runs at 60 or 30 Hz depending on the screen), plus
; one while the ring is low, never more than the free space.
feed:
    php
    phb
    sep #$20
    rep #$10
    phx
    phy
    lda.l APUIO3
    cmp #$5B
    beq +
    brl .out                ; driver not running
+
-   lda.l APUIO2
    cmp.l APUIO2
    bne -
    cmp #$00
    bne +
    brl .out
+   xba
    lda.l !auxn             ; the unlock sound first (the ring has ~2 s)
    beq +
    jsr aux_feed
    brl .out
+   xba
    pha                     ; [1,s] = free chunks, then chunks to send
    lda.l !NMI_FRAMES
    sec
    sbc.l !frame
    xba
    lda.l !NMI_FRAMES
    sta.l !frame
    xba                     ; A = frames since the last call
    cmp #$03
    bcc +
    lda #$02
+   cmp #$00
    bne +
    inc a
+   xba
    lda $01,s
    cmp #!LOW_FREE
    xba                     ; A = per-frame count, C = ring low
    bcc +
    inc a
+   cmp $01,s
    bcc +
    lda $01,s
+   sta $01,s
.chunk:
    lda.l !bank
    pha
    plb
    rep #$20
    lda.l !ptr
    tay
    sep #$20
    ldx.w #54
    lda.l !seq
    xba                     ; B = sequence
.triple:
    lda.w $0000,y
    sta.l APUIO1
    iny
    lda.w $0000,y
    sta.l APUIO2
    iny
    lda.w $0000,y
    sta.l APUIO3
    iny
    xba
    sta.l APUIO0
-   cmp.l APUIO0
    bne -
    inc a
    and #$7F
    xba
    dex
    bne .triple
    xba
    sta.l !seq
    rep #$30                ; Y = offset after the chunk: end of the segment?
    lda.l !seg
    tax
    tya
    cmp.l segs+3,x
    bne .store
    txa
    clc
    adc #$0005
    tax
    sep #$20
    lda.l segs,x
    bne +
    rep #$20                ; end of the run: the segment it loops to
    lda.l segs+1,x
    tax
    sep #$20
    lda.l segs,x
+   sta.l !bank
    rep #$20
    txa
    sta.l !seg
    lda.l segs+1,x
.store:
    sta.l !ptr
    sep #$20
.next:
    pla
    dec a
    beq .out
    pha
    brl .chunk
.out:
    ply
    plx
    plb
    plp
    rts

; Segments of every track: bank, offset of the first chunk, offset after the
; last; a 0 bank ends a track, followed by the offset of its loop segment.
segs:
    incbin "!SEGS"
seg_start:
    dw !SEG_PRE, !SEG_TITLE

assert pc() <= !CODE_END, "title music code overflows its allocation"

print "SYM sound_hook ", hex(sound_hook)
print "SYM loop_hook ", hex(loop_hook)
print "SYM pre_start ", hex(pre_start)
print "SYM set_hook ", hex(set_hook)
print "SYM song_hook ", hex(song_hook)
print "SYM sb1m_song ", hex(sb1m_song)
print "SYM lifeup ", hex(lifeup)
print "SYM end ", hex(pc())
