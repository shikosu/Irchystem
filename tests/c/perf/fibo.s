; fibo.s : appels récursifs : fibonacci(16), écrit à la main
_noyau: ADDI R0,R1,-2
        BLT  fi1
        ADDI R6,R6,-2
        SW   R7,0(R6)
        ADDI R1,R1,-1
        SW   R1,1(R6)
        CALL _noyau
        LW   R2,1(R6)
        SW   R1,1(R6)
        ADDI R1,R2,-1
        CALL _noyau
        LW   R2,1(R6)
        ADD  R1,R1,R2
        LW   R7,0(R6)
        ADDI R6,R6,2
fi1:    RET
