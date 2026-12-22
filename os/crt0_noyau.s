; crt0_noyau.s : départ du noyau d'Irchystem (rapport 05 §3), en 0x1000, lancé par « RUN IRCHYS.IMX ».
;
; Comme lib/crt0.s : le noyau a sa propre pile sous les tampons du moniteur (0x7C00), et rend au
; moniteur R4, R5, sa pile et les deux banques de SDRAM comme il les a reçus. Puis la table des
; fonctions en 0x1040 (192 places, irx_table.s), et le reste du noyau à partir de 0x1100.

        ADDI R6,R6,-5
        SW   R4,0(R6)
        SW   R5,1(R6)
        SW   R7,2(R6)
        LI   R3,0xF060
        LW   R1,0(R3)
        SW   R1,3(R6)
        LW   R1,1(R3)
        SW   R1,4(R6)
        MOV  R1,R6
        LI   R6,0x7BFF
        SW   R1,0(R6)           ; pile du moniteur
        LI   R1,__ldata
        LI   R2,__data
        LI   R3,__bss
        CMP  R1,R2
        BEQ  nzero
        B    ncopt
ncop:   LW   R4,0(R1)
        SW   R4,0(R2)
        INC  R1
        INC  R2
ncopt:  CMP  R2,R3
        BNE  ncop
nzero:  LI   R2,__end           ; variables à zéro
        B    nzerot
nzeros: SW   R0,0(R3)
        INC  R3
nzerot: CMP  R3,R2
        BNE  nzeros
        CALL __start
        LI   R6,0x7BFF          ; fin : retour au moniteur
        LW   R6,0(R6)
        LI   R3,0xF060
        LW   R2,3(R6)
        SW   R2,0(R3)
        LW   R2,4(R6)
        SW   R2,1(R3)
        LW   R4,0(R6)
        LW   R5,1(R6)
        LW   R7,2(R6)
        ADDI R6,R6,5
        RET
.org 0x1040
.include "irx_table.s"
.org 0x1100
