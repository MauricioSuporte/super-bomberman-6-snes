; The arrangements in the language chosen (features/language.py).
asar 1.90
hirom

; $C0:002C (SB5's arrangement drawer): A = the arrangement's id - 1, $0340 its set -> $A5-$A7 = its parts. M/X 8-bit
org !ORG
arr_ptr:
    sta $9F
    jsl !MD_LANG
    tay
    beq .plain
    lda $0340
    cmp #!SET
    beq .ours
    cmp #$04                    ; set 4's 4: PUSH START BUTTON; $E0: STAGE  -
    bne .plain
    lda $9F
    cmp #$DF
    beq .stage
    cmp #$03
    bne .plain
    lda #!PUSH-1
    bra +
.stage:
    lda #!STAGE-1
+
    sta $9F
.ours:
    lda $9F
-   clc
    adc #!LN
    dey
    bne -
    sta $9F
    ldx #3*!SET
    bra .ptr
.plain:
    lda $0340
    asl a
    clc
    adc $0340
    tax
.ptr:
    rep #$20
    lda.l $808000,x
    sta $A5
    sep #$20
    lda.l $808002,x
    sta $A7
    rep #$30
    lda $9F
    and #$00FF
    asl a
    tay
    lda [$A5],y
    sta $A5
    sep #$30
    rtl
end:
print "SYM end ", hex(end)
