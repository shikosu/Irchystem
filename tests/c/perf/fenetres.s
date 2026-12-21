; fenetres.s : quelle fenêtre est sous la souris ? (liste chaînée, 200 essais), écrit à la main
; R1 = f, R2 = x, R3 = y ; R4, R5 = travail
_noyau: TST  R1
        BEQ  fe3
        ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
fe1:    LW   R4,1(R1)
        SUB  R4,R2,R4           ; x - f->x, sans signe : un seul test pour les deux bords
        LW   R5,3(R1)
        CMP  R4,R5
        BGEU fe2
        LW   R4,2(R1)
        SUB  R4,R3,R4
        LW   R5,4(R1)
        CMP  R4,R5
        BLTU fe4
fe2:    LW   R1,0(R1)
        TST  R1
        BNE  fe1
fe4:    LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
fe3:    RET
