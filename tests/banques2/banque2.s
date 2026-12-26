; banque2.s : tête de la banque 2 : elle n'est jamais lancée (HALT), puis passages et table des fonctions que la banque 1 peut appeler.
        HALT
        .include "passage.s"
        .word _g
        .word _boucle
