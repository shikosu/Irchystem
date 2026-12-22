; irx_table.s : la table des fonctions du noyau, en 0x1040 (rapport 05 §6). Les numéros sont
; définitifs : on ajoute à la fin, on ne déplace jamais. 192 places ; les libres valent 0.
        .word _n_version        ; 0
        .word _n_fenetre        ; 1
        .word _n_fermer_fenetre ; 2
        .word _n_titre          ; 3
        .word _n_placer         ; 4
        .word _n_evenement      ; 5
        .word _n_images         ; 6
        .word _n_montrer        ; 7
        .word _n_effacer        ; 8
        .word _n_rect           ; 9
        .word _n_ligne          ; 10
        .word _n_texte          ; 11
        .word _n_copie          ; 12
        .word _n_cible          ; 13
        .word _n_place          ; 14
        .word _n_ms             ; 15
        .word _n_lancer         ; 16
        .word _n_quitter        ; 17
        .word _n_banque         ; 18
        .word _n_ecran_large    ; 19
        .word _n_ecran_haut     ; 20
        .word _n_carte          ; 21
        .word _n_sommets        ; 22
        .word _n_matrice        ; 23
        .word _gsommet          ; 24 : n_sommet appelle gsommet ; repli3d.s le fait directement
        .word _glignes          ; 25 : de même pour n_lignes
        .word _n_dossier        ; 26 : rapport 06
        .word _n_outil          ; 27
        .word _n_heure          ; 28
        .word _n_regler_heure   ; 29
        .word _n_bureau         ; 30
        .word _n_aller_bureau   ; 31
        .word _n_fenetres       ; 32
        .word _n_envoyer        ; 33
        .word _n_tenue          ; 34 : rapport 07
        .word _n_souris         ; 35
