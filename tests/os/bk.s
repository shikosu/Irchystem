; bk.s : lire et écrire le mot 0xA000 d'une AUTRE banque sans toucher la pile (la pile est dans la banque 0 : tant que BANK0 est ailleurs,
; elle n'est plus là). Les deux fonctions sauvent R4 et R5 AVANT de changer de banque, n'utilisent que des registres, et remettent BANK0.
; (Inclus par progs.py dans le .s produit par cc : ne PAS le passer à cc, qui l'écraserait.)
.func _bk_ecrire
        ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
        LI   R3,0xF060
        LW   R4,0(R3)
        SW   R1,0(R3)
        LI   R5,0xA000
        SW   R2,0(R5)
        SW   R4,0(R3)
        LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
        RET
.func _bk_lire
        ADDI R6,R6,-2
        SW   R4,0(R6)
        SW   R5,1(R6)
        LI   R3,0xF060
        LW   R4,0(R3)
        SW   R1,0(R3)
        LI   R5,0xA000
        LW   R1,0(R5)
        SW   R4,0(R3)
        LW   R4,0(R6)
        LW   R5,1(R6)
        ADDI R6,R6,2
        RET
.func
