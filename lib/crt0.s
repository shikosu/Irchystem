; crt0.s : départ d'un programme C sur l'IM-1, sous le moniteur (run prog.imx).
;
; Le programme a sa propre pile, juste sous les tampons du moniteur (0x7C00). Il rend au
; moniteur R4, R5, sa pile et les deux banques de SDRAM comme il les a reçus.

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
        LI   R1,__ldata         ; données chargées ailleurs que là où elles servent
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
zero:   LI   R2,__end           ; variables à zéro
        B    zerot
zeros:  SW   R0,0(R3)
        INC  R3
zerot:  CMP  R3,R2
        BNE  zeros
        CALL __start
_exit:  LI   R6,0x7BFF          ; exit(code) : le code revient dans R1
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
