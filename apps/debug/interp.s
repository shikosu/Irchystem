; interp.s : l'interpréteur du débogueur (rapport 38 §1), dans la deuxième banque de code (DEBUG.BK2).
;
; Il lit chaque instruction du programme essayé et la fait lui-même. Quatre banques de SDRAM, vues tour à tour par BANK0 :
;   F  le code à exécuter : une copie du .IRX où un point d'arrêt est écrit à la place de l'instruction, et où tout ce qui n'est pas
;      du code est rempli d'instructions réservées ;
;   P  le code tel quel : les constantes que le programme lit, et la banque BANK1 pendant ses appels au noyau ;
;   D  ses données et sa pile (0xA000-0xBFFF).
; Pendant l'interprétation :
;   R4 = l'adresse de l'instruction suivante, vue par BANK0 (0xA000-0xBFFF)    R5 = et, l'état du programme
;   R6 = 0xF060 (BANK0)      R3 = 7 au début de chaque instruction             R7 = l'instruction, puis un registre de travail
;   BANK0 = F entre deux instructions ; la pile du débogueur n'est pas visible : l'interpréteur ne s'en sert pas.
; R7 ne garde rien à travers un saut : as peut l'allonger par R7 (rapport 02 §5).
;
; int interp(int pas) : pas = 0, jusqu'à ce qu'il se passe quelque chose ; 1, une instruction, prise dans P (un point d'arrêt ne compte
; pas). Rend pourquoi il s'est arrêté (e_info : le détail ; e_pc : l'instruction fautive, ou la suivante à faire) :
.equ X_TEMPS,0                  ; le compte e_quantum est épuisé
.equ X_POINT,1                  ; un point d'arrêt : e_pc est son adresse
.equ X_PAS,2                    ; l'instruction demandée est faite
.equ X_NOYAU,3                  ; appel de la fonction e_info du noyau, que le débogueur fait lui-même ; e_pc : le retour
.equ X_APRES,4                  ; la fonction e_info du noyau vient d'être faite, et le débogueur veut le savoir
.equ X_DIV0,5                   ; division par zéro
.equ X_ACCES,6                  ; accès à e_info
.equ X_PILE,7                   ; pile pleine
.equ X_SAUT,8                   ; saut à e_info
.equ X_BANQUE,9                 ; BANK0 = e_info : une banque qui n'est pas au programme
.equ X_BANK1,10                 ; le programme change BANK1

.equ ARRET,0x9BBB               ; l'instruction réservée d'un point d'arrêt, dans F

; ---- l'état ----  et doit être un multiple de 8 (une ligne du cache). Les cases de -32 à 31 s'atteignent en une instruction.
        .word 0,0,0,0,0,0,0,0
e_c4:   .word 0                 ; -24 : R4, R5, R6, R7 et BANK0 du débogueur
        .word 0,0,0,0
e_quantum: .word 0              ; -19 : sauts qui restent avant X_TEMPS
e_apres: .word 0                ; -18 : X_NOYAU ou X_APRES pendant ces appels, 0 sinon
e_pas:  .word 0                 ; -17 : le premier mot de « suite », pendant un pas
t_mul:  .word i_mul,i_mulhu,i_mulh,i_res,i_div,i_div,i_div,i_div                  ; -16
t_alu:  .word a_add,a_sub,a_and,a_or,a_xor,a_sll,a_srl,a_sra                      ; -8
_et:
et:     .word 0,0,0,0,0,0,0,0   ; 0 : R0 (toujours 0) à R7
e_d:    .word 0                 ; 8 : BANK0 du programme : D, ou une autre des siennes (lib/banques.s)
e_f:    .word 0                 ; 9 : F
e_fx:   .word 0                 ; 10 : les drapeaux sont ceux de fx - fy (e_fo = 0) ou de fx + fy (e_fo = 1)
e_fy:   .word 0                 ; 11
e_fo:   .word 0                 ; 12
e_min:  .word 0                 ; 13 : la pile ne descend pas sous cette adresse (fin des variables)
e_p:    .word 0                 ; 14 : P
e_top:  .word 0                 ; 15 : dernier appel (pile des appels, plus bas)
t_op:   .word i_alu,i_addi,i_lw,i_sw,i_lli,i_lui,i_bcc,i_jal                      ; 16
        .word i_jalr,i_sys,i_md,i_res,i_res,i_lx,i_sh,i_res
e_vf:   .word 0                 ; 32 : la dernière adresse lue dans la table du noyau,
e_nf:   .word 0                 ; 33 : et son numéro
e_prof: .word 0                 ; 34 : appels en cours
e_pc:   .word 0
e_info: .word 0
e_dn:   .word 0                 ; 37 : D
e_b0:   .word 0                 ; 38 : les banques en plus du programme : de e_b0
e_b1:   .word 0                 ; 39 : à e_b1 - 1
        .word 0,0,0,0,0,0,0,0
t_bcc:  .word b_t,b_eq,b_ne,b_lt,b_ge,b_ltu,b_geu,b_gt                            ; 48

; La pile des appels : les 128 derniers appels de fonction, en rond, à la fin de la banque : adresse de retour, R6 à l'appel, adresse
; appelée, numéro d'ordre (sa profondeur). Un appel plus ancien est écrasé : son numéro d'ordre le dit.
.equ PA0,0xDE00
.equ PA1,0xE000

_interp:
        LI   R2,et
        SW   R4,-24(R2)
        SW   R5,-23(R2)
        MOV  R5,R2
        SW   R6,-22(R5)
        SW   R7,-21(R5)
        LI   R6,0xF060
        LW   R2,0(R6)
        SW   R2,-20(R5)
        LLI  R3,7
        LI   R2,e_pc
        LW   R4,0(R2)
        LI   R2,0x2000
        SUB  R4,R4,R2
        SRLI R2,R4,13
        ADDI R0,R2,-5
        BNE  depart_hors
        TST  R1
        BNE  un_pas
        LW   R1,9(R5)
        SW   R1,0(R6)
        B    suite
un_pas: LI   R2,suite           ; après une instruction, « suite » mène à la sortie
        LW   R1,0(R2)
        SW   R1,-17(R5)
        LI   R1,saut_pas
        LW   R1,0(R1)
        SW   R1,0(R2)
        LW   R1,14(R5)          ; elle est lue dans P
        SW   R1,0(R6)
        LW   R7,0(R4)
        LW   R1,9(R5)
        SW   R1,0(R6)
        INC  R4
        SRLI R1,R7,12
        ADD  R1,R1,R5
        LW   R1,16(R1)
        JR   R1
depart_hors: LI R2,0x2000
        ADD  R1,R4,R2
        J    faute_saut0

; ---- la boucle ---- (10 cycles)
suite:  LW   R7,0(R4)
        INC  R4
        SRLI R1,R7,12
        ADD  R1,R1,R5
        LW   R1,16(R1)
        JR   R1
s_pas:  LLI  R1,X_PAS
        J    sortie
saut_pas: .word 0x6000+s_pas-suite-1       ; « B s_pas », pour la place de « suite » (sortie1 remet son premier mot)

; ---- ADDI ----
i_addi: SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SLLI R2,R7,10
        SRAI R2,R2,10
addi1:  SW   R1,10(R5)          ; x + y : les drapeaux d'une addition
        ADD  R1,R1,R2
        SRLI R7,R7,9
        AND  R7,R7,R3           ; le registre reçu
        SW   R2,11(R5)
        LLI  R3,1
        SW   R3,12(R5)
        BEQ  suite1
        LLI  R3,7
        SWX  R1,R7,R5
        ADDI R0,R7,-6
        BNE  suite
        LW   R2,13(R5)          ; R6 : la pile
        CMP  R1,R2
        BGEU suite
        J    faute_pile
suite1: LLI  R3,7
        B    suite

; ---- les huit opérations de l'ALU ----
i_alu:  SRLI R2,R7,6
        AND  R2,R2,R3
        LWX  R1,R2,R5           ; x
        SRLI R2,R7,3
        AND  R2,R2,R3
        LWX  R2,R2,R5           ; y
        AND  R3,R7,R3
        ADD  R3,R3,R5
        LW   R3,-8(R3)
        JR   R3
a_add:  LLI  R3,7
        B    addi1
a_sub:  SW   R1,10(R5)
        SUB  R1,R1,R2
        SRLI R7,R7,9
        SW   R2,11(R5)
        LLI  R3,7
        TST  R7
        SW   R0,12(R5)
        BEQ  suite              ; CMP
        SWX  R1,R7,R5
        B    suite
a_and:  AND  R1,R1,R2
        B    logique
a_or:   OR   R1,R1,R2
        B    logique
a_xor:  XOR  R1,R1,R2
        B    logique
a_sll:  SLL  R1,R1,R2
        B    logique
a_srl:  SRL  R1,R1,R2
        B    logique
a_sra:  SRA  R1,R1,R2
logique: SW  R1,10(R5)          ; C = V = 0 : les drapeaux de z - 0
        LLI  R3,7
        SRLI R7,R7,9
        AND  R7,R7,R3
        SW   R0,11(R5)
        BEQ  logiq1
        SWX  R1,R7,R5
logiq1: SW   R0,12(R5)
        B    suite

; ---- SLLI, SRLI, SRAI ----
i_sh:   SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SRLI R2,R7,4
        LLI  R3,3
        AND  R2,R2,R3
        BEQ  sh_g
        ADDI R0,R2,-2
        BLT  sh_d
        BNE  i_res
        SRA  R1,R1,R7           ; le décalage est dans les 4 bits bas
        B    logique
sh_g:   SLL  R1,R1,R7
        B    logique
sh_d:   SRL  R1,R1,R7
        B    logique

; ---- LLI, LUI ----
i_lli:  SLLI R1,R7,8
        SRLI R1,R1,8
range:  SRLI R2,R7,9            ; R1 va dans le registre de l'instruction R7
        AND  R2,R2,R3
        BEQ  range1
        SWX  R1,R2,R5
range1: B    suite
i_lui:  SRLI R2,R7,9
        AND  R2,R2,R3
        BEQ  range1
        LWX  R1,R2,R5
        SLLI R1,R1,8
        SRLI R1,R1,8
        SLLI R7,R7,8
        OR   R1,R1,R7
        SWX  R1,R2,R5
        B    range1

; ---- LW, LWX ----
i_lx:   SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SRLI R2,R7,3
        AND  R2,R2,R3
        LWX  R2,R2,R5
        ADD  R1,R1,R2
        AND  R2,R7,R3
        BEQ  lit
        DEC  R2
        BEQ  ecrit
i_res:  LI   R2,0x1FFF          ; instruction réservée : « saut à » son adresse
        ADD  R1,R4,R2
        J    faute_saut0
i_lw:   SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SLLI R2,R7,10
        SRAI R2,R2,10
        ADD  R1,R1,R2
lit:    SRLI R2,R1,13           ; R1 : l'adresse
        ADDI R0,R2,-5
        BNE  lit_c
        LW   R2,8(R5)
        SW   R2,0(R6)
        LW   R1,0(R1)
        LW   R2,9(R5)
        SW   R2,0(R6)
        SRLI R2,R7,9
        AND  R2,R2,R3
        BEQ  range1
        SWX  R1,R2,R5
        B    range1
lit_c:  ADDI R0,R2,-6
        BNE  lit_es
        LW   R2,14(R5)          ; une constante : dans P
        SW   R2,0(R6)
        LI   R2,0x2000
        SUB  R1,R1,R2
        LW   R1,0(R1)
        LW   R2,9(R5)
        SW   R2,0(R6)
        B    range
lit_es: LI   R3,0x1000          ; la table du noyau : 0x1040 à 0x10FF
        SUB  R2,R1,R3
        SRLI R3,R2,8
        BNE  lit_r
        ADDI R2,R2,-32
        ADDI R2,R2,-32
        BLT  accesj
        LI   R3,e_vf
        LW   R1,0(R1)
        SW   R1,0(R3)
        SW   R2,1(R3)
        LLI  R3,7
        B    range
accesj: J    faute_acces
lit_r:  LI   R3,e_ir
        SW   R7,0(R3)
        SRLI R2,R1,8            ; la ligne tapée au moniteur (0x0F10), que lit main(argc, argv)
        ADDI R0,R2,-15
        BEQ  lit_d
        LI   R3,permis_l
        CALL permis             ; R1 : l'adresse ; ne revient que si elle est permise ; R2 = adresse - 0xF060
        BEQ  lit_b0
        ADDI R0,R2,-1
        BEQ  lit_b1
lit_d:  LW   R1,0(R1)
        B    range2
lit_b0: LW   R1,8(R5)
        B    range2
lit_b1: LW   R1,14(R5)
range2: LLI  R3,7
        LI   R2,e_ir
        LW   R7,0(R2)
        J    range

; L'adresse R1 est-elle un registre permis ? R3 : sa table (16 mots pour 0xF000-0xF0FF, puis un mot : 1 si la fenêtre 0xE000 l'est).
; Sinon, faute. Revient avec R2 = R1 - 0xF060 et ses drapeaux. (L'instruction, ou la valeur à écrire, attend dans e_ir.)
permis: LI   R2,e_ret
        SW   R7,0(R2)
        SRLI R2,R1,12
        ADDI R0,R2,-14
        BEQ  permisv
        SRLI R2,R1,8
        LLI  R7,0xF0
        CMP  R2,R7
        BNE  accesj
        SRLI R2,R1,4
        LLI  R7,15
        AND  R2,R2,R7
        LWX  R2,R2,R3
        SRL  R2,R2,R1           ; le bit de l'adresse (décalage : ses 4 bits bas)
        LLI  R7,1
        AND  R2,R2,R7
        BEQ  accesj
permisv: LI  R2,0xF060
        LI   R7,e_ret
        LW   R7,0(R7)
        SUB  R2,R1,R2
        RET
e_ir:   .word 0
e_ret:  .word 0
; registres permis en lecture : touches, image de la carte CPU, temps, LED et boutons, UART, banques, son, USB, carte graphique, lien
permis_l: .word 0xFF00,0x00FF,0xFFFF,0x0003,0x0003,0,0x0007,0x0007,0x0001,0,0xFFFF,0xFFFF,0,0,0,0x0001
; et en écriture : LED, UART, banques, son, GFX_CMD et GWIN_BANK
permis_e: .word 0,0,0,0x0001,0x0002,0,0x0003,0x0003,0,0,0x0108,0,0,0,0,0

; ---- SW, SWX ----
i_sw:   SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SLLI R2,R7,10
        SRAI R2,R2,10
        ADD  R1,R1,R2
ecrit:  SRLI R2,R7,9
        AND  R2,R2,R3
        LWX  R7,R2,R5           ; la valeur
        SRLI R2,R1,13
        ADDI R0,R2,-5
        BNE  ecr_es
        LW   R2,8(R5)
        SW   R2,0(R6)
        SW   R7,0(R1)
        LW   R2,9(R5)
        SW   R2,0(R6)
        J    suite
ecr_es: LI   R3,e_ir
        SW   R7,0(R3)
        LI   R3,permis_e
        CALL permis
        LI   R3,e_ir
        LW   R7,0(R3)
        ADDI R0,R2,0
        BEQ  ecr_b0
        ADDI R0,R2,-1
        BEQ  ecr_b1
        SW   R7,0(R1)
ecr_f:  LLI  R3,7
        J    suite
ecr_b0: LI   R2,e_dn            ; BANK0 : ses données, ou une de ses banques
        LW   R1,0(R2)
        CMP  R1,R7
        BEQ  ecr_b
        LW   R1,1(R2)
        CMP  R7,R1
        BLTU ecr_bf
        LW   R1,2(R2)
        CMP  R7,R1
        BGEU ecr_bf
ecr_b:  SW   R7,8(R5)
        B    ecr_f
ecr_bf: MOV  R2,R7
        LLI  R1,X_BANQUE
        J    faute
ecr_b1: MOV  R2,R7
        LLI  R1,X_BANK1
        J    faute

; ---- MUL et DIV ----
i_md:   SRLI R2,R7,6
        AND  R2,R2,R3
        LWX  R1,R2,R5
        SRLI R2,R7,3
        AND  R2,R2,R3
        LWX  R2,R2,R5
        AND  R3,R7,R3
        ADD  R3,R3,R5
        LW   R3,-16(R3)
        JR   R3
i_mul:  MUL  R1,R1,R2
        B    md_f
i_mulhu: MULHU R1,R1,R2
        B    md_f
i_mulh: MULH R1,R1,R2
        B    md_f
i_div:  TST  R2
        BEQ  i_div0
        LLI  R3,3
        AND  R3,R7,R3
        BEQ  i_divu
        ADDI R3,R3,-2
        BLT  i_remu
        BEQ  i_divs
        REM  R1,R1,R2
        B    md_f
i_divu: DIVU R1,R1,R2
        B    md_f
i_remu: REMU R1,R1,R2
        B    md_f
i_divs: DIV  R1,R1,R2
md_f:   LLI  R3,7
        J    range
i_div0: LLI  R1,X_DIV0
        J    faute

; ---- Bcc ----
i_bcc:  SRLI R1,R7,9            ; 48 + condition : la case de t_bcc
        LWX  R1,R1,R5
        LW   R2,12(R5)
        LW   R3,11(R5)
        TST  R2
        LW   R2,10(R5)
        BNE  bcc_a
        CMP  R2,R3
        JR   R1
bcc_a:  ADD  R0,R2,R3
        JR   R1
b_eq:   BEQ  b_t
        B    b_non
b_ne:   BNE  b_t
        B    b_non
b_lt:   BLT  b_t
        B    b_non
b_ge:   BGE  b_t
        B    b_non
b_ltu:  BLTU b_t
        B    b_non
b_geu:  BGEU b_t
        B    b_non
b_gt:   BGT  b_t
b_non:  LLI  R3,7
        J    suite
b_t:    SLLI R1,R7,7
        SRAI R1,R1,7
        ADD  R4,R4,R1
        LLI  R3,7
; R4 vient de changer : est-il dans la banque ? puis un saut de moins au compte
saute:  SRLI R2,R4,13
        ADDI R0,R2,-5
        BNE  saut_hors
saute1: LW   R1,-19(R5)
        DEC  R1
        SW   R1,-19(R5)
        BLT  fin_temps
        J    suite
fin_temps: LI R2,e_apres
        LW   R1,0(R2)           ; 0 (X_TEMPS), X_NOYAU ou X_APRES
        SW   R0,0(R2)
        J    sortie
saut_hors: LI R2,0x2000
        ADD  R1,R4,R2
        J    faute_saut0

; ---- JAL, JALR ----
i_jal:  LI   R2,0x2000
        ADD  R1,R4,R2           ; l'adresse de retour
        SW   R1,7(R5)
        SLLI R7,R7,4
        SRAI R7,R7,4
        ADD  R4,R4,R7
        CALL empile
        B    saute

; Un appel de plus dans la pile des appels : R1 = adresse de retour, R4 = la fonction. Détruit R2, R7 (gardé dans R3 : R3 = 7 au retour)
empile: MOV  R3,R7
        LW   R2,15(R5)
        ADDI R2,R2,4
        LI   R7,PA1
        CMP  R2,R7
        BNE  empil1
        LI   R2,PA0
empil1: SW   R2,15(R5)
        SW   R1,0(R2)
        LW   R1,6(R5)
        SW   R1,1(R2)
        LI   R7,0x2000
        ADD  R7,R7,R4
        SW   R7,2(R2)
        LI   R7,e_prof
        LW   R1,0(R7)
        INC  R1
        SW   R1,0(R7)
        SW   R1,3(R2)
        MOV  R7,R3
        LLI  R3,7
        RET

i_jalr: SRLI R1,R7,6
        AND  R1,R1,R3
        LWX  R1,R1,R5
        SLLI R2,R7,10
        SRAI R2,R2,10
        ADD  R1,R1,R2           ; la cible
        SRLI R7,R7,9
        AND  R7,R7,R3
        BEQ  jr
        LI   R2,0x2000
        ADD  R2,R2,R4
        SWX  R2,R7,R5           ; l'adresse de retour
        SRLI R3,R1,13
        ADDI R0,R3,-6
        BNE  noyau
        MOV  R3,R1
        MOV  R1,R2
        LI   R2,0x2000
        SUB  R4,R3,R2
        LLI  R3,7
        CMP  R7,R3
        BNE  saute1
        CALL empile
        B    saute1
jr:     SRLI R3,R1,13           ; sans adresse de retour : retour d'une fonction, ou saut
        ADDI R0,R3,-6
        BNE  noyau
jr1:    LW   R2,15(R5)          ; R1 = la cible
        LW   R3,0(R2)
        CMP  R3,R1
        BEQ  depile             ; le retour du dernier appel
        LW   R3,7(R5)
        CMP  R3,R1
        BNE  jr2                ; un saut, pas un retour : switch, appel terminal
; C'est le retour d'un appel plus ancien : ceux d'après n'étaient que des sauts trop loin pour B, que as fait par JAL.
jr_c:   LI   R7,e_prof
        LW   R7,0(R7)
        LW   R3,3(R2)
        CMP  R3,R7
        BNE  depile             ; ce numéro d'ordre n'est pas le bon : l'appel a été écrasé par de plus récents
        LI   R7,depile1         ; (R7 dit où revenir)
depile0: ADDI R2,R2,-4
        LI   R3,PA0
        CMP  R2,R3
        BGEU depil1
        LI   R2,PA1-4
depil1: SW   R2,15(R5)
        LI   R3,e_prof
        LW   R2,0(R3)
        DEC  R2
        SW   R2,0(R3)
        LW   R2,15(R5)
        JR   R7
depile1: LW  R3,0(R2)
        CMP  R3,R1
        BNE  jr_c
depile: LI   R7,jr2
        B    depile0
jr2:    LI   R2,0x2000
        SUB  R4,R1,R2
        LLI  R3,7
        B    saute1

; ---- un appel au noyau ou au moniteur ---- R1 = l'adresse appelée
noyau:  LI   R2,e_rd
        SW   R7,0(R2)
        LI   R2,e_pcn
        SW   R4,0(R2)
        SRLI R2,R1,8
        BEQ  moniteur
        LI   R3,e_vf            ; le plus souvent, l'adresse vient d'être lue dans la table
        LW   R2,0(R3)
        CMP  R2,R1
        BNE  noy_ch
        LW   R2,1(R3)
        B    noy1
noy_ch: LLI  R2,NFONC           ; sinon on la cherche
        LI   R3,0x1040
        ADD  R3,R3,R2
noy_b:  DEC  R3
        LW   R7,0(R3)
        CMP  R7,R1
        BEQ  noy_t
        DEC  R2
        BNE  noy_b
        J    faute_saut
noy_t:  DEC  R2
noy1:   LLI  R3,NFONC
        CMP  R2,R3
        BGEU noy_hs
        LI   R3,e_info
        SW   R2,0(R3)
        LI   R3,t_noyau
        LWX  R3,R3,R2           ; ce qu'il faut en savoir
        TST  R3
        BLT  noy_c              ; bit 15 : le débogueur la fait lui-même
        J    noy2
noy_hs: J    faute_saut
noy_c:  LLI  R1,X_NOYAU
        J    n_apres

; Les adresses données au noyau : bits 0 à 2, R1 à R3 sont lus ; bits 3 à 5, R1 à R3 sont écrits ; bit 6, le 4e argument est lu.
noy2:   LI   R2,e_apres
        SRLI R7,R3,14
        SLLI R7,R7,2
        SW   R7,0(R2)           ; bit 14 : X_APRES
        LI   R7,e_cible
        SW   R1,0(R7)
        LLI  R7,1
        MOV  R2,R5
noy_a:  INC  R2
        AND  R1,R3,R7
        BEQ  noy_a1
        LW   R1,0(R2)           ; lu : 0xA000 à 0xDFFF
        SRLI R1,R1,13
        ADDI R1,R1,-5
        ADDI R0,R1,-2
        BLTU noy_af             ; (retenue : R1 >= 2)
noy_a1: SLLI R7,R7,3
        AND  R1,R3,R7
        BEQ  noy_a2
        LW   R1,0(R2)           ; écrit : 0xA000 à 0xBFFF
        SRLI R1,R1,13
        ADDI R0,R1,-5
        BNE  noy_af
noy_a2: SRLI R7,R7,2
        ADDI R0,R7,-8
        BNE  noy_a
        SLLI R1,R3,9            ; bit 6
        BGE  noy3
        LW   R1,8(R5)
        SW   R1,0(R6)
        LW   R1,6(R5)
        LW   R2,0(R1)
        LW   R1,9(R5)
        SW   R1,0(R6)
        SRLI R1,R2,13
        ADDI R1,R1,-5
        ADDI R0,R1,-2
        BGEU noy3
        MOV  R1,R2
        J    faute_acces
noy_af: LW   R1,0(R2)
        J    faute_acces

moniteur: LLI R2,0x15           ; le moniteur : 0x10, 0x12, 0x13 (écran texte) et 0x15 (fichiers)
        SUB  R2,R2,R1
        BEQ  mon_f
        ADDI R0,R2,-2
        BEQ  mon_n
        ADDI R0,R2,-3
        BEQ  mon_n
        ADDI R0,R2,-5
        BEQ  mon_n
        J    faute_saut
mon_f:  LW   R2,1(R5)
        ADDI R0,R2,-7           ; lire un fichier : R4 mots en R2, dans ses données
        BNE  mon_n
        LW   R2,2(R5)
        SRLI R3,R2,13
        ADDI R0,R3,-5
        BNE  mon_a
        LW   R3,4(R5)
        LI   R7,0xC000
        SUB  R7,R7,R2
        CMP  R7,R3
        BGEU mon_n
        ADD  R2,R2,R7
mon_a:  MOV  R1,R2
        J    faute_acces
mon_n:  LI   R2,e_apres
        SW   R0,0(R2)
        LI   R7,e_cible
        SW   R1,0(R7)

noy3:   LW   R1,6(R5)           ; le noyau travaille dans la pile du programme : moins de 64 mots, il écrirait dans ses variables
        LW   R2,13(R5)
        SUB  R1,R1,R2
        SRLI R1,R1,6
        BNE  noy4
        LLI  R1,X_PILE
        J    faute
noy4:   LW   R2,14(R5)          ; l'adresse de la fonction, dans le pont recopié dans la banque du programme
        SW   R2,0(R6)
        LI   R2,p_cible-0x2000
        LI   R3,e_cible
        LW   R1,0(R3)
        SW   R1,0(R2)
        LW   R2,8(R5)           ; BANK0 : ses données ; sa pile
        SW   R2,0(R6)
        LW   R1,1(R5)
        LW   R2,2(R5)
        LW   R3,3(R5)
        LW   R4,4(R5)
        LW   R6,6(R5)
        LW   R5,14(R5)
        J    pont
n_retour: LI R5,et              ; elle est revenue
        SW   R1,1(R5)
        SW   R2,2(R5)
        SW   R3,3(R5)
        LI   R6,0xF060
        LW   R2,9(R5)
        SW   R2,0(R6)
        LLI  R3,7
        LW   R2,-19(R5)         ; elle compte pour vingt sauts
        ADDI R2,R2,-20
        SW   R2,-19(R5)
        LI   R2,e_apres
        LW   R1,0(R2)
        TST  R1
        BEQ  n_suite
n_apres: LI  R2,e_apres         ; R1 = X_NOYAU ou X_APRES : on s'arrête dès que le programme est revenu de l'appel
        SW   R1,0(R2)
        SW   R0,-19(R5)
n_suite: LW  R1,7(R5)           ; la suite est à R7 (JALR R0 : R7 était déjà l'adresse de retour)
        SRLI R2,R1,13
        ADDI R0,R2,-6
        BNE  n_hors
        LI   R2,e_rd
        LW   R2,0(R2)
        TST  R2
        BEQ  n_jr
        J    jr2
n_jr:   J    jr1
n_hors: LI   R2,e_pcn
        LW   R4,0(R2)
        J    faute_saut
e_rd:   .word 0                 ; le registre qui a reçu l'adresse de retour (0 : aucun)
e_cible: .word 0
e_pcn:  .word 0

; ---- les arrêts ----
i_sys:  LI   R1,ARRET
        CMP  R7,R1
        BNE  i_resj
        DEC  R4
        LLI  R1,X_POINT
        B    sortie
i_resj: J    i_res
faute_pile: LW R1,10(R5)        ; R6 reprend sa valeur d'avant : l'instruction n'est pas faite
        SW   R1,6(R5)
        LLI  R1,X_PILE
        B    faute
faute_acces: MOV R2,R1          ; R1 = l'adresse
        LLI  R1,X_ACCES
        B    faute
faute_saut0: LI R2,e_info       ; R1 = l'adresse où l'on est arrivé : e_pc aussi
        SW   R1,0(R2)
        SW   R1,-1(R2)
        LLI  R1,X_SAUT
        B    sortie1
faute_saut: MOV R2,R1           ; R1 = l'adresse visée ; e_pc reste à l'instruction qui saute
        LLI  R1,X_SAUT
faute:  LI   R3,e_info          ; R2 = le détail
        SW   R2,0(R3)
        DEC  R4                 ; l'instruction fautive
sortie: LI   R2,0x2000
        ADD  R4,R4,R2
        LI   R2,e_pc
        SW   R4,0(R2)
sortie1: LW  R2,-17(R5)         ; un pas interrompu : « suite » reprend son premier mot
        TST  R2
        BEQ  sorti2
        LI   R3,suite
        SW   R2,0(R3)
        SW   R0,-17(R5)
sorti2: LW   R4,-24(R5)
        LW   R2,-20(R5)
        LW   R7,-21(R5)
        SW   R2,0(R6)           ; ses banques et sa pile au débogueur
        LW   R6,-22(R5)
        LW   R5,-23(R5)
        RET
