; nombres_v12.s : 300 nombres écrits en décimal dans un tampon, écrit à la main, ISA v1.2 (SRLI)
; R1 = destination, R2 = v, R3 = p ; R4, R5, R7 = travail
_noyau: ADDI R6,R6,-9
        SW   R4,6(R6)
        SW   R5,7(R6)
        SW   R7,8(R6)
        MOV  R3,R6
        LI   R7,0xCCCD          ; v / 10 = v * 0xCCCD >> 19
no1:    MULHU R4,R2,R7
        SRLI R4,R4,3
        LLI  R5,10
        MUL  R5,R4,R5
        SUB  R5,R2,R5
        SW   R5,0(R3)           ; « + '0' » à la recopie
        ADDI R3,R3,1
        MOV  R2,R4
        BNE  no1
        LLI  R7,48
no2:    ADDI R3,R3,-1
        LW   R5,0(R3)
        ADD  R5,R5,R7
        SW   R5,0(R1)
        ADDI R1,R1,1
        CMP  R3,R6
        BNE  no2
        LLI  R5,32
        SW   R5,0(R1)
        ADDI R1,R1,1
        LW   R4,6(R6)
        LW   R5,7(R6)
        LW   R7,8(R6)
        ADDI R6,R6,9
        RET
