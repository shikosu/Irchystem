# Suivi de la refonte de la carte graphique (IM-1-gfx)
> Écrit automatiquement par l'agent de veille (Haiku), toutes les 30 min. Le plus récent en haut.
Dernière vérification : 22/12 01:52 — changement signalé (voir ci-dessous)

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
