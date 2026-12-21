; hachage_v12.s : découpe un texte en mots et compte les mots différents, écrit à la main, ISA v1.2 (SRLI)
; R1 = s, R2 = c, R3 = h, R4 = n, R5 et R7 = travail
_noyau: ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LI   R3,_vu
        LLI  R4,64
ha0:    SW   R0,0(R3)
        ADDI R3,R3,1
        ADDI R4,R4,-1
        BNE  ha0
ha1:    LW   R2,0(R1)           ; espaces
ha2:    ADDI R1,R1,1
        ADDI R0,R2,-32
        BEQ  ha1
        TST  R2
        BEQ  ha6
        LLI  R3,0
        LLI  R5,5
ha3:    MUL  R3,R3,R5
        ADD  R3,R3,R2
        LW   R2,0(R1)
        ADDI R1,R1,1
        TST  R2
        BEQ  ha4
        ADDI R0,R2,-32
        BNE  ha3
ha4:    LI   R5,1023
        AND  R3,R3,R5
        SRLI R5,R3,4
        LI   R7,_vu
        ADD  R5,R5,R7           ; case
        LLI  R7,1
        SLL  R3,R7,R3           ; bit : le décalage est modulo 16
        LW   R7,0(R5)
        AND  R0,R7,R3
        BNE  ha5
        OR   R7,R7,R3
        SW   R7,0(R5)
        ADDI R4,R4,1
ha5:    ADDI R1,R1,-1
        B    ha1
ha6:    MOV  R1,R4
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET
