# Suivi de la refonte de la carte graphique (IM-1-gfx)
> Écrit automatiquement par l'agent de veille (Haiku), toutes les 30 min. Le plus récent en haut.
Dernière vérification : 22/12 09:52 — v2 commitée et essayée sur les vraies cartes (voir ci-dessous)

## 22/12 09:52 — v2 commitée et essayée sur les vraies cartes
- IM-1-gfx, branche `carte-graphique` : la refonte est commitée. 2b04f9b (moteur réécrit, modèle et bancs), 0898eae (démo gfx_v2 et son test dans l'émulateur), 7137bbd (rapports 17 et 18, annonce). Hors git, il ne reste que IMAGE.F16 et PHOTO.F16.
- Essais sur les vraies cartes en 720p, le 22/12 : gfx_cube.asm, gfx_tex.asm et gfx_v2.asm finissent par RESULTAT : OK. CLEAR + 2 cubes : 186,5 images/s au lieu de 139 (×1,34). La 480p n'a pas été essayée (rapport 18 §8).
- Matériel (gfx/*.v, gfx_model.py, gfx_card.py) identique à la copie figée de 08 h 25 (build/v2_lignev/base d'IM-1-irchystem), sauf le commentaire de tri_gfx.v.
- Changé depuis : exemples/gfx_v2.asm corrigé (attente de l'émetteur UART : POP changeait les drapeaux avant BEQ, l'UART ne passait qu'un caractère sur 19) ; outils/test_gfx_v2_emu.py (UART à 115 200 bauds, compte les caractères perdus) ; rapport 18 et annonce complétés avec les résultats sur carte.
- Correction de la relève 09:22 : mon chiffre « 797 insertions / 630 suppressions » pour gfx/tri_gfx.v comparait à l'ancien commit 1d2c237, pas à la copie de 08 h 25. La comparaison avec la copie de 08 h 25 donne le bon état : commentaire seulement.

## 22/12 09:22 — 🔔 .md DE FIN SORTI
- .md de fin : `ANNONCE_CARTE_GRAPHIQUE_V2.md` (racine d'IM-1-gfx, 08 h 59) et `rapports/18_carte_graphique_v2.md` (08 h 59). Téo a confirmé vers 10 h que la carte est finie.
- Changements : ANNONCE_CARTE_GRAPHIQUE_V2.md, rapports/18_carte_graphique_v2.md (nouveau), rapports/17_ameliorations_GPU.md, gfx/tri_gfx.v, build/syn17/_src/tri_gfx_commente.v, outils/__pycache__/gfx_model.cpython-310.pyc (cache, à ignorer).
- gfx/tri_gfx.v : depuis la copie figée de 08 h 25 (build/v2_lignev/base d'IM-1-irchystem), seul le commentaire d'en-tête change (l. 47 : chiffres de la synthèse). Les 797 insertions et 630 suppressions de `git diff --stat` comptent toute la réécriture de la v2 depuis HEAD 1d2c237, déjà vue à 03:22. *Corrigé par l'agent principal après comparaison des deux arbres.*
- Git : rien n'est commité dans IM-1-gfx ; HEAD 1d2c237.
- Pour l'OS (rapport 18) : GFX_CAPS en 0xF0B4 (2 = v2, 0 = ancienne carte), GFX_ID reste 0x6F01 ; SET_TEXT 0x0A et GLYPH 0x0B pour le texte ; CALL 0x17 pour les listes en SDRAM ; GfxCard(etape=12) dans l'émulateur ; LINE_V non citée dans le rapport 18.
- Synthèse 720p (rapport 18 §8) : 12 732 cases (61,4 %) sur 20 736, marge +0,68 ns à clk_core 78,2 MHz ; 480p : 12 661 cases, marge +1,92 ns. Pas encore essayée sur la carte.

## 22/12 08:22
- HEAD : toujours 1d2c237. Hors build/, 16 fichiers suivis modifiés (inchangés depuis 03:22) et 10 non suivis (inchangés en nombre) ; aucun nouveau commit.
- Synthèse v2_720 (build/syn17/v2_720/gfx/impl/pnr/, daté 08 h 20) : v2_720.fs, .rpt.txt, .tr, .log, .timing_paths.
- Logique : 12 732 / 20 736 cases (62 %) dont 12 318 LUT/ALU (9 053 LUT, 3 265 ALU) et 69 SSRAM. Registres : 7 630 / 15 915 (48 %). BSRAM : 32 / 46 (70 %). DSP : 10 / 24 (42 %). IOLOGIC : 8 / 121.
- Fmax (rapport .tr) : clk27 272 MHz (cible 27), bus_clk 119,5 MHz (cible 25,2), clk_core 78,2 MHz (cible 74,25), clk_pix 97,3 MHz (cible 74,25). clk_ser et clk_core_n : non calculés par l'outil.
- Marge la plus mauvaise : setup 0,679 ns, chemin u_core/u_tri/fs_2_s0 → u_core/u_moteur/bmem_bmem_0_0_s (clk_core). TNS = 0 (setup et hold) : pas de violation de timing.
- Log : avertissement TA1117 (relation d'horloge clk_pix / clk_ser non calculable) et PR1014 (routage générique sur clk27_d). Pas d'erreur.
- Plafond rapport 17 §4.2 (13 478 cases logique) : 12 732 utilisées, il reste environ 746 cases (≈ 5,5 %).
- .md de fin : pas encore. Aucun nouveau bitstream dans build/bitstreams/ depuis prepare.sh (le .fs v2_720 est dans build/syn17/, pas dans build/bitstreams/).

## 22/12 05:22
- HEAD : toujours 1d2c237. `git status` : 26 entrées (inchangé).
- gfx/verif/gen_v2.py (non suivi, 413 lignes) : générateur des vecteurs des bancs tb_gv2 et tb_gv2_ale (version 2 du moteur, rapport 18). Référence lente MiniV2 écrite d'après le rapport, comparée à gfx_model.Moteur(v2=True) ; cas à la main et perspective vérifiée (check_persp). Pas de nouveau code de commande : il appelle les helpers GX (set_target, clear, set_state, tri_2d) ; aucun code nouveau n'apparaît dans le fichier.
- gfx/mutants.py (suivi, modifié) : 137 insertions, 71 suppressions (208 lignes touchées). Ajoute la série Z01 à Z26 (version 2 du moteur, bancs tb_gv2 et tb_gv2_ale) ; la ligne de description indique que gen_v2.py est lancé avant les bancs.
- Codes de commande : aucun nouveau. Pas de 0x0C, 0x1A-0x1B, 0x1D-0x1F, BLIT_SCALE, SET_PAL ni LINE_V dans ces deux fichiers.
- .md de fin : pas encore (aucun .md modifié ou nouveau dans l'arbre, hors .git et build/mut).
- Bitstreams / syn17 : aucun nouveau .fs ou .md dans build/bitstreams ou build/syn17 depuis prepare.sh.
- Lecture : ce sont des outils de vérification de la v2 (tests et mutants), pas un changement de matériel.

## 22/12 03:22
- HEAD : toujours 1d2c237 (pas bougé). Status : 26 entrées (20 fichiers suivis modifiés, 6 non suivis dont 3 dossiers/nouveautés). Le chiffre de 53 fichiers signalé par l'événement compte peut-être les fichiers dans les dossiers non suivis ; je ne peux pas le confirmer ici.
- `git diff --stat` : 16 fichiers suivis, 1 436 insertions, 839 suppressions. Modifiés : gfx/geo_gfx.v, gfx/gfx_ref.v, gfx/moteur_gfx.v, gfx/mutants.py, gfx/run_gfx_tests.sh, gfx/tri_gfx.v, gfx/verif/gen_2d.py, gen_geo.py, gen_tex.py, outils/gfx_card.py, outils/gfx_model.py, outils/test_gfx_geo/tex/transp_emu.py, tb_glink.v, tb_gtransp.v.
- Nouveaux (non suivis) : exemples/gfx_v2.asm, exemples/GFX_V2.IMX, gfx/verif/gen_v2.py, outils/gfx_v2.tpl, outils/mk_gfx_v2.py, outils/test_gfx_v2_emu.py, plus IMAGE.F16, PHOTO.F16, rapports/17_ameliorations_GPU.md, rapports/17_annexes/.
- Codes dans l'arbre principal (grep gfx/moteur_gfx.v, gfx/gfx_ref.v, outils/gfx_model.py) :
  - 0x0A SET_TEXT et 0x0B GLYPH : présents dans moteur_gfx.v (version 2, rapport 18) et gfx_model.py (C_SET_TEXT, C_GLYPH, seulement avec Moteur(v2=True)).
  - 0x17 CALL, 0x18 VERTEX_TEX, 0x19 TRI3_TEX, 0x1C SET_TEX : présents dans moteur_gfx.v et gfx_model.py (v2).
  - 0x0C, 0x1A, 0x1B, 0x1D, 0x1E, 0x1F, BLIT_SCALE, SET_PAL, LINE_V : absents des trois fichiers.
- gfx/gfx_ref.v : GFX_DISP (0xF0A9) étendu : [1:0] couche (0 hérité, 1 image F16, 2 mire), [2] ×2, [3] texte par-dessus l'image.
- `.md` de fin : pas encore. Aucun .md modifié ou nouveau dans l'arbre (hors .git et build/mut), rien de nouveau dans rapports/ (seul rapports/17_ameliorations_GPU.md et rapports/17_annexes/ sont non suivis, toujours sans statut « fini »). build/syn17/ n'a pas de .md.
- Lecture : ça ressemble à l'intégration de la v2 dans l'arbre principal (moteur, géométrie, texture, CALL, texte, nouvelle couche GFX_DISP), avec des tests (test_gfx_v2_emu.py) et un exemple (gfx_v2.asm) en cours. Ce n'est pas encore une version finale (pas de .md de fin, pas de bitstream nouveau).

## 22/12 02:52
- `build/syn17/_src/` : `v2_source.tgz` (22 Mo, 02 h 30), `mutants_v2.py` (92 Ko, 02 h 49), `tb_glink.v` (70 Ko, 02 h 35). L'archive contient gfx/ v2 (geo, gfx_ref, gfx_top480, moteur, sdram, tmds, tri, video), gw_build.sh, run_gfx_tests.sh, build_gfx*.tcl, contraintes .cst/.sdc.
- `mutants_v2.py` : fautes injectées (M, V, S, I…) pour vérifier les bancs, copie v2 de gfx/mutants.py ; `tb_glink.v` : banc de la liaison CPU↔carte.
- Sorties de synthèse (.fs, .rpt.txt, .tr) : partage_480, var_b_720, rdiv_seul, var_a_720. Aucune plus récente que prepare.sh. Pas de .md de fin.

## 22/12 01:52
- Changement dans `build/syn17/_src/v2/` (4 fichiers, datés 01:43) : `moteur_gfx.v` (50 Ko), `gfx_ref.v` (81 Ko), `geo_gfx.v` (20 Ko), `tri_gfx.v` (53 Ko). Dépôt git inchangé (HEAD 1d2c237, status identique).
- Semble être une copie de travail « v2 » des sources (FIFO + moteur 2D, référence, géométrie 3D, triangles) prête pour une synthèse ; `build/syn17/` contient aussi `prepare.sh` et `v2a.tcl` (00 h 36) et les dossiers `v2a_480` / `v2a_720`, donc une synthèse v2a est en cours ou faite.
- Pas de nouveau bitstream ni de `.md` de fin.

## Point de départ (22/12 00:21)
- Branche `carte-graphique`, HEAD 1d2c237 (« Carte graphique, étape 10 : synthèse finale, contrôle croisé, projets Gowin »).
- Modifiés non commités : `gfx/mutants.py`, `gfx/tri_gfx.v`.
- Non suivis : `IMAGE.F16`, `PHOTO.F16`, `rapports/17_ameliorations_GPU.md`, `rapports/17_annexes/`.
- Bitstreams présents dans `build/bitstreams/` : cpu_vid1, cpu_vid1_sans_fenetre, gfx_480, gfx_480_sans_filtre, gfx_720, gfx_720_sans_filtre.
- Pas encore de « .md de fin ».
