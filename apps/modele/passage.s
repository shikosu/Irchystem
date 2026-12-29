; passage.s : passer d'une banque de code à l'autre (rapport 16). Inclus au même endroit (0xC001) dans TOUTES les banques : quand
; BANK1 change, l'instruction suivante est la même des deux côtés.
; Banque 1 = 64 + 16 p ; banque 2 = banque(0) = 66 + 16 p : + 2 pour aller, - 2 pour revenir (va, rev).
; Banque 3 = banque(1) : + 3 et - 3 (va3, rev3) ; banque 4 = banque(2) : + 4 et - 4 (va4, rev4). Les banques 2, 3 et 4 ne s'appellent que
; par un relais de la banque 1.
; Entrée : R7 = case de la table « tab » de l'autre banque, 0(R6) = adresse de retour, 3 mots de pile déjà pris par le relais :
;     .func _f
;             ADDI R6,R6,-3
;             SW   R7,0(R6)
;             LI   R7,tab+n
;             B    va              (rev depuis la banque 2)
; Le relais doit être à moins de 256 mots de sa routine (en tête de banque) : plus loin, as allonge B en passant par R7, et le numéro de
; la fonction est perdu.
; R1 à R3 (arguments) arrivent intacts, R1 et R2 reviennent intacts ; R4 et R5 sont gardés. Trois arguments au plus : le 4e est dans
; la pile, que le relais a décalée.
va:     SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,2
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,-2
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
rev:    SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,-2
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,2
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
va3:    SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,3
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,-3
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
rev3:   SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,-3
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,3
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
va4:    SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,4
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,-4
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
rev4:   SW   R4,1(R6)
        SW   R5,2(R6)
        LI   R5,0xF061
        LW   R4,0(R5)
        ADDI R4,R4,-4
        SW   R4,0(R5)
        LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R3,0xF061
        LW   R7,0(R3)
        ADDI R7,R7,4
        SW   R7,0(R3)
        LW   R7,0(R6)
        ADDI R6,R6,3
        RET
tab:
