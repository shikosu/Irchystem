; banques.s : copier des mots entre ma banque de données (BANK0) et une autre banque de SDRAM (rapport 08 §5.4).
; as ne garde que les fonctions citées par le programme.
;
; void lire_banque(int b, int adr, int *dst, int n)    : n mots de la banque b, à partir de 0xA000 + adr, vers dst
; void ecrire_banque(int b, int adr, int *src, int n)  : n mots de src vers la banque b, à partir de 0xA000 + adr
;
; dst et src sont dans ma banque de données (celle que BANK0 désignait à l'appel) ; b est un numéro de banque absolu,
; comme celui que rend banque(). adr + n ne doit pas dépasser 8 192. n <= 0 : rien n'est fait.
;
; ATTENTION : tant que BANK0 n'est pas la banque de données, la pile et les variables du programme ne se lisent pas.
; Dans la boucle, BANK0 vaut b pendant un seul LW (ou un seul SW) ; toute l'information qui sert à ce moment-là est dans
; des registres : R1 = b, R2 = adresse dans la banque b, R3 = adresse dans ma banque, R4 = 0xF060 (BANK0), R5 = ma banque
; (BANK0 à l'appel), R7 = le mot en transit. La fin du bloc (adresse de fin) est relue dans la pile quand BANK0 est remise.
; Pas d'interruption sur l'IM-1 : rien ne peut s'intercaler. BANK0 est toujours remise avant de sortir.
; R4, R5 et R7 sont sauvés : R7 sert de registre de travail (fonction courte : aucun saut n'est allongé).

.func _lire_banque
        ADDI R6,R6,-4
        SW   R4,1(R6)
        SW   R5,2(R6)
        SW   R7,3(R6)
        LW   R7,4(R6)           ; n (quatrième argument : dans la pile)
        TST  R7
        BEQ  bqlf               ; n = 0
        BLT  bqlf               ; n < 0
        ADD  R7,R7,R2           ; adr + n
        LI   R4,0xA000
        ADD  R2,R2,R4           ; début dans la banque b
        ADD  R7,R7,R4           ; fin
        SW   R7,0(R6)
        LI   R4,0xF060
        LW   R5,0(R4)           ; ma banque
bqlb:   SW   R1,0(R4)           ; BANK0 = b : plus de pile ni de variables jusqu'à la remise
        LW   R7,0(R2)
        SW   R5,0(R4)           ; BANK0 = ma banque
        SW   R7,0(R3)
        INC  R2
        INC  R3
        LW   R7,0(R6)           ; la fin du bloc
        CMP  R2,R7
        BNE  bqlb
bqlf:   LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,3(R6)
        ADDI R6,R6,4
        RET

.func _ecrire_banque
        ADDI R6,R6,-4
        SW   R4,1(R6)
        SW   R5,2(R6)
        SW   R7,3(R6)
        LW   R7,4(R6)           ; n
        TST  R7
        BEQ  bqef
        BLT  bqef
        ADD  R7,R7,R2           ; adr + n
        LI   R4,0xA000
        ADD  R2,R2,R4           ; début dans la banque b
        ADD  R7,R7,R4           ; fin
        SW   R7,0(R6)
        LI   R4,0xF060
        LW   R5,0(R4)           ; ma banque
bqeb:   LW   R7,0(R3)           ; le mot, lu dans ma banque
        SW   R1,0(R4)           ; BANK0 = b : plus de pile ni de variables jusqu'à la remise
        SW   R7,0(R2)
        SW   R5,0(R4)           ; BANK0 = ma banque
        INC  R2
        INC  R3
        LW   R7,0(R6)           ; la fin du bloc
        CMP  R2,R7
        BNE  bqeb
bqef:   LW   R4,1(R6)
        LW   R5,2(R6)
        LW   R7,3(R6)
        ADDI R6,R6,4
        RET
