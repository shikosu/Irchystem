; lignesgfx.s : 300 lignes envoyées à la carte graphique, écrit à la main
; R1 = p, R2 = n, R3 = couleur, R4 = 0xF0A3, R5 = libre, R7 = travail
_noyau: TST  R2
        BEQ  lg4
        ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LI   R4,0xF0A3
        LLI  R5,0
lg1:    ADDI R5,R5,-6
        BGE  lg3
lg2:    LW   R5,-1(R4)
        ADDI R5,R5,-6
        BLT  lg2
lg3:    LI   R7,0x0400
        SW   R7,0(R4)
        LW   R7,0(R1)
        SW   R7,0(R4)
        LW   R7,1(R1)
        SW   R7,0(R4)
        LW   R7,2(R1)
        SW   R7,0(R4)
        LW   R7,3(R1)
        SW   R7,0(R4)
        SW   R3,0(R4)
        ADDI R1,R1,2
        ADDI R2,R2,-1
        BNE  lg1
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
lg4:    RET
