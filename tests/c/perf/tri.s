; tri.s : tri par insertion de 200 nombres, écrit à la main
; R1 = début, R2 = fin, R3 = p (case lue), R4 = v, R5 = x, R7 = place de v
_noyau: ADDI R6,R6,-3
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        ADD  R2,R1,R2
        ADDI R7,R1,1
        CMP  R7,R2
        BGEU ti4
ti1:    LW   R4,0(R7)
        ADDI R3,R7,-1
ti2:    LW   R5,0(R3)
        CMP  R4,R5
        BGE  ti3
        SW   R5,1(R3)
        ADDI R3,R3,-1
        CMP  R3,R1
        BGEU ti2
ti3:    SW   R4,1(R3)
        ADDI R7,R7,1
        CMP  R7,R2
        BLTU ti1
ti4:    LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,3
        RET
