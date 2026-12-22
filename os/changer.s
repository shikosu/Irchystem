; changer.s : changement de tâche (rapport 05 §5).
;
; void changer(int *de, int *vers) : range R4, R5, R6, R7, BANK0 et BANK1 dans de[0..5], puis
; reprend ceux de vers[0..5] et RET : on revient là où l'autre tâche avait appelé changer().
; C'est un appel de fonction : R1 à R3 n'ont pas à être gardés. de et vers sont dans la RAM du
; noyau : rien n'est lu dans une banque, et la pile ne sert pas entre le changement de BANK0 et
; celui de R6.
.func _changer
        SW   R4,0(R1)
        SW   R5,1(R1)
        SW   R6,2(R1)
        SW   R7,3(R1)
        LI   R3,0xF060
        LW   R4,0(R3)
        SW   R4,4(R1)
        LW   R4,1(R3)
        SW   R4,5(R1)
        LW   R4,4(R2)
        SW   R4,0(R3)
        LW   R4,5(R2)
        SW   R4,1(R3)
        LW   R4,0(R2)
        LW   R5,1(R2)
        LW   R6,2(R2)
        LW   R7,3(R2)
        RET
