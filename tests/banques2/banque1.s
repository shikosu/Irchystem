; banque1.s : départ de la banque 1 (cc -s) : passages, table des fonctions que la banque 2 peut appeler, départ normal d'un .IRX.
        B    izdep
        .include "passage.s"
        .word _fa
        .word _fb
izdep:
        .include "irx0.s"
