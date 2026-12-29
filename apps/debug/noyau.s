; noyau.s : ce que l'interpréteur doit savoir de chaque fonction du noyau (table 0x1040, os/irx_table.s), avant de l'appeler :
;   bits 0 à 2 : R1, R2, R3 est une adresse que le noyau lit      bits 3 à 5 : R1, R2, R3 est une adresse où il écrit
;   bit 6 : le quatrième argument (dans la pile) est une adresse qu'il lit
;   bit 14 : elle est faite, puis le débogueur en est prévenu     bit 15 : le débogueur la fait lui-même
; Une adresse hors de la mémoire du programme donne « accès à 0xXXXX » au lieu de laisser le noyau s'y perdre.
.equ NFONC,69
t_noyau:
        .word 0x0000          ; 0 version
        .word 0x4001          ; 1 fenetre
        .word 0x8000          ; 2 fermer_fenetre
        .word 0x0002          ; 3 titre
        .word 0x0000          ; 4 placer
        .word 0x8000          ; 5 evenement
        .word 0x0000          ; 6 images
        .word 0x0000          ; 7 montrer
        .word 0x0000          ; 8 effacer
        .word 0x0000          ; 9 rect
        .word 0x0000          ; 10 ligne
        .word 0x0040          ; 11 texte
        .word 0x0000          ; 12 copie
        .word 0x0000          ; 13 cible
        .word 0x0000          ; 14 place
        .word 0x0000          ; 15 ms
        .word 0x0001          ; 16 lancer
        .word 0x8000          ; 17 quitter
        .word 0x8000          ; 18 banque
        .word 0x0000          ; 19 ecran_large
        .word 0x0000          ; 20 ecran_haut
        .word 0x0000          ; 21 carte
        .word 0x0000          ; 22 sommets
        .word 0x0003          ; 23 matrice
        .word 0x0000          ; 24 gsommet
        .word 0x0000          ; 25 glignes
        .word 0x0030          ; 26 dossier
        .word 0x8000          ; 27 outil
        .word 0x0038          ; 28 heure
        .word 0x0000          ; 29 regler_heure
        .word 0x0000          ; 30 bureau
        .word 0x0000          ; 31 aller_bureau
        .word 0x0008          ; 32 fenetres
        .word 0x0000          ; 33 envoyer
        .word 0x0000          ; 34 tenue
        .word 0x0030          ; 35 souris
        .word 0x0003          ; 36 lancer_avec
        .word 0x8000          ; 37 lire_arguments
        .word 0x0000          ; 38 ma_place
        .word 0x0030          ; 39 info_place
        .word 0x0000          ; 40 terminer
        .word 0x0008          ; 41 memoire_libre
        .word 0x0008          ; 42 depuis_depart
        .word 0x8000          ; 43 vers_parent
        .word 0x0010          ; 44 lire_enfant
        .word 0x0000          ; 45 vers_enfant
        .word 0x8000          ; 46 lire_parent
        .word 0x0010          ; 47 fin_enfant
        .word 0x0000          ; 48 detacher
        .word 0x0000          ; 49 fichier_op
        .word 0x0021          ; 50 lister
        .word 0x0003          ; 51 renommer
        .word 0x0008          ; 52 place_carte
        .word 0x0001          ; 53 changer_dossier
        .word 0x0008          ; 54 dossier_courant
        .word 0x0001          ; 55 creer_dossier
        .word 0x0001          ; 56 enlever_dossier
        .word 0x8000          ; 57 plein
        .word 0x0020          ; 58 cacher
        .word 0x0000          ; 59 arret
        .word 0x0001          ; 60 ecrire_carte
        .word 0x0000          ; 61 priorite
        .word 0x0000          ; 62 presse
        .word 0x0000          ; 63 etirable
        .word 0x0000          ; 64 redimensionner
        .word 0x0000          ; 65 reglage
        .word 0x0010          ; 66 temps_place
        .word 0x0000          ; 67 passer_devant
        .word 0x0000          ; 68 entree_prete
