; pont.s : le pont entre l'interpréteur et le noyau (rapport 38 §1). Inclus en 0xC001 dans la banque de l'interpréteur (DEBUG.BK2), et
; recopié à la même adresse dans la banque de code du programme essayé : ses 25 premiers mots sont le départ irx0.s, que le débogueur
; fait lui-même et où plus personne ne passe. Quand BANK1 change, l'instruction suivante est donc la même des deux côtés (rapport 16).
; À l'arrivée : R5 = la banque de code du programme, R1 à R4 et R6 = ceux du programme, BANK0 = sa banque de données. La fonction appelée
; tourne donc avec la mémoire, la pile et les banques du programme ; si elle rend la main, le noyau garde et rend ces banques-là.
pont:   LI   R7,0xF060
        SW   R5,1(R7)           ; BANK1 = le programme : la suite est lue dans sa banque
        LI   R7,p_cible
        LW   R7,0(R7)
        JALR R7,R7,0
        LI   R7,0xF060
        LI   R5,p_ici
        LW   R5,0(R5)
        SW   R5,1(R7)           ; BANK1 = l'interpréteur
        LI   R7,n_retour
        JALR R0,R7,0
p_cible: .word 0                ; la fonction à appeler (écrite dans la banque du programme avant chaque appel)
_p_ici:
p_ici:  .word 0                 ; la banque de l'interpréteur
_pontfin:
pontfin:
