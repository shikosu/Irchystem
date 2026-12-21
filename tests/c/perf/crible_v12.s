; crible_v12.s : crible : nombres premiers sous 4 096, écrit à la main, ISA v1.2 (LWX, SWX : t[i] sans
; pointeur à faire avancer à côté de i)
; R1 = compte, R2 = t, R3 = j, R4 = fin, R5 = i
_noyau: ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
        LI   R2,_t
        LI   R4,_t+4096
        LLI  R1,1
kr1:    SW   R1,0(R2)
        ADDI R2,R2,1
        CMP  R2,R4
        BNE  kr1
        LLI  R1,0
        LLI  R5,2
        LI   R2,_t
        LI   R4,4096
kr2:    LWX  R3,R2,R5
        TST  R3
        BEQ  kr4
        ADDI R1,R1,1
        ADD  R3,R5,R5
        CMP  R3,R4
        BGEU kr4
kr3:    SWX  R0,R2,R3
        ADD  R3,R3,R5
        CMP  R3,R4
        BLTU kr3
kr4:    ADDI R5,R5,1
        CMP  R5,R4
        BNE  kr2
        LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
        RET
