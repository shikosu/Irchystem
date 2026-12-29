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
        .word _n_lancer_avec       ; 36 : rapport 08
        .word _n_lire_arguments    ; 37
        .word _n_ma_place          ; 38
        .word _n_info_place        ; 39
        .word _n_terminer          ; 40
        .word _n_memoire_libre     ; 41
        .word _n_depuis_depart     ; 42
        .word _n_vers_parent       ; 43
        .word _n_lire_enfant       ; 44
        .word _n_vers_enfant       ; 45
        .word _n_lire_parent       ; 46
        .word _n_fin_enfant        ; 47
        .word _n_detacher          ; 48
        .word _n_fichier_op        ; 49 : lot 1B (fat.c) ; 53 à 56 et les chemins : lot 4A, version 0x0802
        .word _n_lister            ; 50
        .word _n_renommer          ; 51
        .word _n_place_carte       ; 52
        .word _n_changer_dossier   ; 53
        .word _n_dossier_courant   ; 54
        .word _n_creer_dossier     ; 55
        .word _n_enlever_dossier   ; 56
        .word _n_plein             ; 57 : rapport 09, version 0x0901
        .word _n_cacher            ; 58 : version 0x0902
        .word _n_arret             ; 59 : rapport 11, version 0x0B01
        .word _n_ecrire_carte      ; 60 : rapport 18, version 0x0D01
        .word _n_priorite          ; 61 : rapport 26, version 0x0E01
        .word _n_presse            ; 62 : rapport 30, version 0x0F01
        .word _n_etirable          ; 63
        .word _n_redimensionner    ; 64
        .word _n_reglage           ; 65
        .word _n_temps_place       ; 66 : rapport 36, version 0x0F02
        .word _n_passer_devant     ; 67 : rapport 38, version 0x0F03
        .word _n_entree_prete      ; 68
        .word _n_repetition        ; 69 : version 0x0F04
