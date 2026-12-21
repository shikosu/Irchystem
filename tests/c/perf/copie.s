; copie.s : copie de 1 000 mots, écrit à la main
; R1 = destination, R2 = source, R3 = nombre
_noyau: TST  R3
        BEQ  cfin
        ADDI R6,R6,-1
        SW   R4,0(R6)
cb:     LW   R4,0(R2)
        SW   R4,0(R1)
        ADDI R2,R2,1
        ADDI R1,R1,1
        ADDI R3,R3,-1
        BNE  cb
        LW   R4,0(R6)
        ADDI R6,R6,1
cfin:   RET
