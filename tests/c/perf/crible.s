; crible.s : crible : nombres premiers sous 4 096, écrit à la main
; R1 = compte, R2 = pointeur sur t[i], R3 = pointeur qui efface, R4 = fin, R5 = i, R7 = 1
_noyau: ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LI   R2,_t
        LI   R4,_t+4096
        LLI  R7,1
kr1:    SW   R7,0(R2)
        ADDI R2,R2,1
        CMP  R2,R4
        BNE  kr1
        LLI  R1,0
        LLI  R5,2
        LI   R2,_t+2
kr2:    LW   R3,0(R2)
        TST  R3
        BEQ  kr4
        ADDI R1,R1,1
        ADD  R3,R2,R5
        CMP  R3,R4
        BGEU kr4
kr3:    SW   R0,0(R3)
        ADD  R3,R3,R5
        CMP  R3,R4
        BLTU kr3
kr4:    ADDI R2,R2,1
        ADDI R5,R5,1
        CMP  R2,R4
        BNE  kr2
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET
