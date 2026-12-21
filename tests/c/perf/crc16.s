; crc16.s : CRC-16 de 500 octets, bit par bit, écrit à la main
; R1 = crc, R2 = p, R3 = n, R4 = 0x1021, R5 = travail et compteur, R7 = 8
_noyau: ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        MOV  R3,R2
        MOV  R2,R1
        LI   R1,0xFFFF
        LI   R4,0x1021
        LLI  R7,8
        TST  R3
        BEQ  cr5
cr1:    LW   R5,0(R2)
        ADDI R2,R2,1
        SLL  R5,R5,R7
        XOR  R1,R1,R5
        LLI  R5,8
cr2:    ADD  R1,R1,R1           ; le bit sorti est dans la retenue
        BGEU cr3
        XOR  R1,R1,R4
cr3:    ADDI R5,R5,-1
        BNE  cr2
        ADDI R3,R3,-1
        BNE  cr1
cr5:    LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET
