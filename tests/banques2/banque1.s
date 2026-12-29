; banque1.s : départ de la banque 1 (cc -s) : passages, table des fonctions que la banque 2 peut appeler, départ normal d'un .IRX.
        B    izdep
        .include "passage.s"
        .word _fa
        .word _fb
; les relais, ici : à plus de 256 mots du passage, as allongerait leur saut en perdant R7
_g:
        ADDI R6,R6,-3
        SW   R7,0(R6)
        LI   R7,tab+0
        B    va
_boucle:
        ADDI R6,R6,-3
        SW   R7,0(R6)
        LI   R7,tab+1
        B    va
izdep:
        .include "irx0.s"
