; proj3d.s : rotation et perspective de 200 points (Q14), écrit à la main
; R1 = p, R2 = m, R7 = e, fin en 0(R6) ; R3, R4, R5 pour les calculs
_noyau: ADDI R6,R6,-6
        SW   R4,2(R6)
        SW   R5,3(R6)
        SW   R7,4(R6)
        SW   R2,0(R6)
        MOV  R7,R3
        B    pr9
pr1:    LI   R2,_m
        LW   R5,2(R1)
        LW   R3,8(R2)
        MULH R3,R3,R5
        LW   R4,2(R2)
        MULH R4,R4,R5
        SW   R4,1(R6)
        LW   R4,5(R2)
        MULH R4,R4,R5
        SW   R4,5(R6)
        LW   R5,1(R1)
        LW   R4,7(R2)
        MULH R4,R4,R5
        ADD  R3,R3,R4
        LW   R4,1(R2)
        MULH R4,R4,R5
        LW   R5,1(R6)
        ADD  R5,R5,R4
        SW   R5,1(R6)
        LW   R5,1(R1)
        LW   R4,4(R2)
        MULH R4,R4,R5
        LW   R5,5(R6)
        ADD  R5,R5,R4
        SW   R5,5(R6)
        LW   R5,0(R1)
        LW   R4,6(R2)
        MULH R4,R4,R5
        ADD  R3,R3,R4
        LI   R4,500
        ADD  R3,R3,R4           ; z
        LW   R4,0(R2)
        MULH R4,R4,R5
        LW   R2,3(R2)
        MULH R5,R2,R5
        LW   R2,1(R6)
        ADD  R4,R4,R2           ; x
        LW   R2,5(R6)
        ADD  R5,R5,R2           ; y
        LLI  R2,100
        MUL  R4,R4,R2
        DIV  R4,R4,R3
        MUL  R5,R5,R2
        DIV  R5,R5,R3
        LI   R2,640
        ADD  R4,R4,R2
        SW   R4,0(R7)
        LI   R2,360
        SUB  R5,R2,R5
        SW   R5,1(R7)
        ADDI R7,R7,2
        ADDI R1,R1,3
pr9:    LW   R2,0(R6)
        CMP  R1,R2
        BNE  pr1
        LW   R4,2(R6)
        LW   R5,3(R6)
        LW   R7,4(R6)
        ADDI R6,R6,6
        RET
