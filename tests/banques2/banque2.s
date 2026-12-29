; banque2.s : tête de la banque 2 : elle n'est jamais lancée (HALT), puis passages et table des fonctions que la banque 1 peut appeler.
        HALT
        .include "passage.s"
        .word _g
        .word _boucle
; les relais, ici : à plus de 256 mots du passage, as allongerait leur saut en perdant R7
_fa:
        ADDI R6,R6,-3
        SW   R7,0(R6)
        LI   R7,tab+0
        B    rev
_fb:
        ADDI R6,R6,-3
        SW   R7,0(R6)
        LI   R7,tab+1
        B    rev
