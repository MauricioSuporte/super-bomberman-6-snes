asar 1.90
hirom
org !ORG
; A = picture, $7FE026 = buffer. One queue entry at a time, so NMI can
; never pick up a partial entry. Only the write pointer wraps at $4000.
    phb
    asl a
    ora.l $7FE026
    asl a
    tax
    rep #$30
    jsr (poses,x)
    lda.l $7E0357
    sta.l $7FE016
    sep #$30
    plb
    rtl

poses:
    dw pose0,pose1,pose2,pose3,pose4,pose5,pose6,pose7,pose8,pose9,pose10,pose11,pose12,pose13,pose14,pose15,pose16,pose17,pose18,pose19,pose20,pose21
macro copyStream(addr)
    ldx.w #<addr>&$FFFF
?next:
    lda.l (<addr>&$FF0000)+2,x
    beq ?done
    clc
    adc.w #5                    ; payload + six header bytes - 1
    pha
    lda.l $7E0357
    ora.w #$8000
    tay
    pla
    db $54,$7E,<addr>>>16       ; MVN source bank -> WRAM
    tya
    and.w #$3FFF
    sta.l $7E0357
    bra ?next
?done:
endmacro
macro copyPose(id,addr,map)
pose<id>:
    %copyStream(<addr>)
    %copyStream(<map>)
    rts
endmacro
%copyPose(0,!P0,!M0)
%copyPose(1,!P1,!M1)
%copyPose(2,!P2,!M2)
%copyPose(3,!P3,!M3)
%copyPose(4,!P4,!M4)
%copyPose(5,!P5,!M5)
%copyPose(6,!P6,!M6)
%copyPose(7,!P7,!M7)
%copyPose(8,!P8,!M8)
%copyPose(9,!P9,!M9)
%copyPose(10,!P10,!M10)
%copyPose(11,!P11,!M11)
%copyPose(12,!P12,!M12)
%copyPose(13,!P13,!M13)
%copyPose(14,!P14,!M14)
%copyPose(15,!P15,!M15)
%copyPose(16,!P16,!M16)
%copyPose(17,!P17,!M17)
%copyPose(18,!P18,!M18)
%copyPose(19,!P19,!M19)
%copyPose(20,!P20,!M20)
%copyPose(21,!P21,!M21)
print "SYM end ", hex(pc())
