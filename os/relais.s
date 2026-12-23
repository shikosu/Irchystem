; relais.s : le relais d'outil() (rapport 06 §2). outil.c le recopie dans la banque 36 et y saute : il
; s'exécute en 0xC000 par BANK1, pendant que la RAM 0x1000-0x7BFF sert à l'outil. Il n'a que des
; branchements relatifs : il tourne là où on l'a copié. Ses paramètres et ses sauvegardes sont à la fin
; de la banque 36, en 0xDFF0 (RP) :
;   RP+0 mots de l'outil (sans l'en-tête)   RP+1 1re banque où outil.c l'a lu   RP+2 pile pour l'outil
;   RP+3..6 R4 R5 R6 R7 d'outil()           RP+7 BANK0 d'outil()               RP+8 code rendu par l'outil
;   RP+9 où l'outil revient dans le relais
; La RAM du noyau est dans les banques 32-35 (outil.c l'y a recopiée) : le relais la remet, puis revient
; dans outil() par le R7 qu'il a gardé.
.equ RP, 0xDFF0

_relais_debut:
        LI   R3,RP
        SW   R4,3(R3)
        SW   R5,4(R3)
        SW   R6,5(R3)
        SW   R7,6(R3)
        LI   R1,0xF060
        LW   R2,0(R1)
        SW   R2,7(R3)
        LW   R4,0(R3)           ; mots à copier
        LW   R5,1(R3)           ; banque
        LI   R2,0x1000          ; destination
rl_b:   LI   R1,0xF060
        SW   R5,0(R1)           ; BANK0 = banque suivante de l'outil
        LI   R1,0xA000
        LI   R3,0xC000
rl_m:   TST  R4
        BEQ  rl_go
        LW   R7,0(R1)
        SW   R7,0(R2)
        INC  R1
        INC  R2
        DEC  R4
        CMP  R1,R3
        BNE  rl_m
        INC  R5
        B    rl_b
rl_go:  LI   R3,RP
        LW   R6,2(R3)           ; la pile que le moniteur avait au lancement d'Irchystem
        JAL  rl_x               ; R7 = rl_t : les 8 mots du retour ; l'outil revient par eux juste après, avec son code dans R1
rl_t:   LI   R3,0xF061          ; recopiés sur la pile de l'outil : GIF.IMX et PLAY.IMX finissent avec BANK1 = 1 (rapport 09 §2)
        LLI  R2,36
        SW   R2,0(R3)
        LI   R3,RP+9
        LW   R3,0(R3)
        JALR R0,R3,0
        LI   R3,RP
        SW   R1,8(R3)
        LLI  R5,32              ; la RAM du noyau : banques 32-35 -> 0x1000-0x7BFF
        LI   R2,0x1000
        LI   R4,0x7C00
rl_r:   LI   R1,0xF060
        SW   R5,0(R1)
        LI   R1,0xA000
        LI   R3,0xC000
rl_rm:  LW   R7,0(R1)
        SW   R7,0(R2)
        INC  R1
        INC  R2
        CMP  R2,R4
        BEQ  rl_fin
        CMP  R1,R3
        BNE  rl_rm
        INC  R5
        B    rl_r
rl_fin: LI   R3,RP
        LW   R1,7(R3)
        LI   R2,0xF060
        SW   R1,0(R2)           ; BANK0 d'outil() (la banque de données du programme)
        LW   R4,3(R3)
        LW   R5,4(R3)
        LW   R6,5(R3)
        LW   R7,6(R3)
        LW   R1,8(R3)
        RET
rl_x:   ADDI R1,R7,8            ; la suite du relais, après les 8 mots
        SW   R1,9(R3)
        ADDI R6,R6,-8
        LLI  R2,8
        MOV  R3,R6
rl_c:   LW   R1,0(R7)
        SW   R1,0(R3)
        INC  R7
        INC  R3
        DEC  R2
        BNE  rl_c
        MOV  R7,R6              ; l'outil fera RET vers la pile
        LI   R1,0x1000
        JALR R0,R1,0
_relais_fin:

; relais_saut() : BANK1 vaut déjà 36 ; saute au relais, qui revient directement dans outil() (R7).
_relais_saut:
        LI   R3,0xC000
        JALR R0,R3,0
