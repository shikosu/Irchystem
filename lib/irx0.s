; irx0.s : départ d'un programme .IRX d'Irchystem (rapport 05 §9), en 0xC000.
;
; Le noyau y entre au premier tour de la tâche, avec BANK1 = banque de code, BANK0 = banque de données.
; Le départ recopie les données de leur image (dans la banque de code, après les constantes) vers
; 0xA000, met les variables à zéro, met la pile en 0xBFFF, appelle main, puis quitter() avec le code
; rendu. Il ne revient jamais.

        LI   R6,0xBFFF
        LI   R1,__ldata         ; image des données
        LI   R2,__data          ; 0xA000
        LI   R3,__bss
        CMP  R1,R2
        BEQ  izero
        B    icopt
icop:   LW   R4,0(R1)
        SW   R4,0(R2)
        INC  R1
        INC  R2
icopt:  CMP  R2,R3
        BNE  icop
izero:  LI   R2,__end           ; variables à zéro
        B    izerot
izeros: SW   R0,0(R3)
        INC  R3
izerot: CMP  R3,R2
        BNE  izeros
        CALL __start
        LI   R2,0x1051          ; quitter() : n° 17 de la table, avec le code rendu (R1)
        LW   R2,0(R2)
        JALR R7,R2,0
