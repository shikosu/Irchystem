; irx_depart.s : MON départ d'un programme .IRX, d'après le contrat 05 §9 seul.
; Données copiées de __ldata vers __data (0xA000), bss à zéro, pile en haut de la banque 0 (0xBFFF),
; main() appelé, puis quitter(valeur rendue par main, dans R1) par la table du noyau (indice 17).
        LI   R6,0xBFFF
        LI   R1,__ldata
        LI   R2,__data
        LI   R3,__bss
        CMP  R1,R2
        BEQ  zero
        B    copt
cop:    LW   R4,0(R1)
        SW   R4,0(R2)
        INC  R1
        INC  R2
copt:   CMP  R2,R3
        BNE  cop
zero:   LI   R2,__end
        B    zerot
zeros:  SW   R0,0(R3)
        INC  R3
zerot:  CMP  R3,R2
        BNE  zeros
        CALL __start
        LI   R3,0x1040
        LW   R3,17(R3)
        JALR R7,R3,0
stop:   B    stop
