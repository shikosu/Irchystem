# Suivi de la refonte de la carte graphique (IM-1-gfx)
> Écrit automatiquement par l'agent de veille (Haiku), toutes les 30 min. Le plus récent en haut.
Dernière vérification : 22/12 02:52 — changements signalés (voir ci-dessous)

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
