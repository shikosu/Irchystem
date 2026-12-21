; bresenham.s : 60 lignes tracées dans une image de 128 x 96 en RAM, écrit à la main
; Dans la boucle : R1 = p, R2 = err, R3 = e2 puis libre, R4 = dy, R5 = dx, R7 = c ; en mémoire : fin 0(R6),
; sy 1(R6). Une boucle par sens de x : sx devient une constante.
_noyau: ADDI R6,R6,-5
        SW   R4,2(R6)
        SW   R5,3(R6)
        SW   R7,4(R6)
        LW   R4,5(R6)           ; y1
        LLI  R7,7
        SLL  R7,R4,R7           ; fin = img + y1 * 128 + x1
        ADD  R7,R7,R3
        LI   R5,_img
        ADD  R7,R7,R5
        SW   R7,0(R6)
        LLI  R7,7
        SLL  R7,R2,R7           ; p = img + y0 * 128 + x0
        ADD  R7,R7,R1
        ADD  R7,R7,R5
        SUB  R5,R3,R1           ; dx = x1 - x0
        MOV  R1,R7
        LLI  R7,128
        SUB  R4,R2,R4           ; dy = y0 - y1
        BLT  br4
        BEQ  br4
        NEG  R4,R4
        NEG  R7,R7
br4:    SW   R7,1(R6)
        LW   R7,6(R6)
        TST  R5
        BLT  br5
        ADD  R2,R5,R4
        B    ba2
ba1:  ADD  R3,R2,R2           ; e2
        CMP  R3,R4
        BLT  ba3
        ADD  R2,R2,R4
        ADDI R1,R1,1
ba3:  CMP  R5,R3
        BLT  ba2
        ADD  R2,R2,R5
        LW   R3,1(R6)
        ADD  R1,R1,R3
ba2:  SW   R7,0(R1)
        LW   R3,0(R6)
        CMP  R1,R3
        BNE  ba1
        B    br6
br5:    NEG  R5,R5
        ADD  R2,R5,R4
        B    bb2
bb1:  ADD  R3,R2,R2           ; e2
        CMP  R3,R4
        BLT  bb3
        ADD  R2,R2,R4
        ADDI R1,R1,-1
bb3:  CMP  R5,R3
        BLT  bb2
        ADD  R2,R2,R5
        LW   R3,1(R6)
        ADD  R1,R1,R3
bb2:  SW   R7,0(R1)
        LW   R3,0(R6)
        CMP  R1,R3
        BNE  bb1
br6:    LW   R4,2(R6)
        LW   R5,3(R6)
        LW   R7,4(R6)
        ADDI R6,R6,5
        RET
