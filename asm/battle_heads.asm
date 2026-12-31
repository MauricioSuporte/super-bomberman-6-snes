; The heads of Battle Mode's score bar (tools/sb6/features/battle_heads.py): one sheet with every character's SB6 head, 16x16,
; 8 a row; SB5's objects show its first mapping ($14: tiles 0-1 / 16-17) of the character's own place in it.
asar 1.90
hirom
org !ORG

; $C5:129B `LDA $C21470,X : PLX : JSL $C011EC`, $C2:14DC `LDA $C21470,X : JSL $C011EC` (M/X 8, X = character, Y = object)
head:
    lda.l places,x
    clc
    adc $073F,y
    sta $073F,y
    lda $0740,y
    adc #$00
    sta $0740,y
    lda #$14
    jsl $C011EC
    rtl

; $C3:049E `LDA $1D43 : STA $0348` (an enemy's OBJ palette slots): in a battle the seats own 1-5, the castle's foes take 6 / 7
foepal:
    lda $1D43
    sta $0348
    lda.l $7E1031
    cmp #$74
    bne +
    lda #$C0
    sta $0348
+   rtl
places:
    incbin "!PLACES"
end:
print "SYM head ", hex(head)
print "SYM foepal ", hex(foepal)
print "SYM end ", hex(end)
