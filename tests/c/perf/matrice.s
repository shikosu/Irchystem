; matrice.s : produit de deux matrices 8 x 8 (Q14), écrit à la main
; R1 = a[i][k], R2 = b[k][j], R3 = somme, R4 et R5 = travail, R7 = compteur k ; 0(R6) = case de c
_noyau: ADDI R6,R6,-4
        SW   R4,1(R6)
        SW   R5,2(R6)
        SW   R7,3(R6)
        LI   R4,_c
        SW   R4,0(R6)
        LI   R1,_a
ma1:    LI   R2,_b
ma2:    LLI  R3,0
        LLI  R7,8
ma3:    LW   R4,0(R1)
        LW   R5,0(R2)
        MULH R4,R4,R5
        ADD  R3,R3,R4
        ADDI R1,R1,1
        ADDI R2,R2,8
        ADDI R7,R7,-1
        BNE  ma3
        ADD  R3,R3,R3           ; le « << 2 » peut attendre la fin
        ADD  R3,R3,R3
        LW   R4,0(R6)
        SW   R3,0(R4)
        ADDI R4,R4,1
        SW   R4,0(R6)
        ADDI R1,R1,-8
        LLI  R4,63
        SUB  R2,R2,R4           ; colonne suivante
        LI   R4,_b+8
        CMP  R2,R4
        BNE  ma2
        ADDI R1,R1,8
        LI   R4,_a+64
        CMP  R1,R4
        BNE  ma1
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,3(R6)
        ADDI R6,R6,4
        RET
