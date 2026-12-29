# 28. L'OS complet : plan directeur

**v0.1, 28/12/2026.** Plan de la suite d'Irchystem, après les réponses de Téo (§1). Aucun code de ce plan n'est écrit. Les tailles « estimées » sont à mesurer après chaque lot.

## 1. Ce que Téo a décidé (28/12)

| Sujet | Décision |
|---|---|
| Ordre | socle du système, puis applications, puis outils pour programmer, puis jeux, 3D et vidéo. Tout ce qui peut servir est permis, **tant que ça marche** |
| Matériel | **logiciel seulement** : les trois bitstreams ne bougent pas, seule la microSD change |
| Avancement | tout, sans arrêt ; les choix sont notés avec leur pour et leur contre |
| Émulateur | Téo pousse la branche `irchystem` d'IM-1, avec `build/v2_lignev/im1k_v2` |

**Conséquence du « logiciel seulement »** : pas d'interruption, donc un programme qui ne rend jamais la main fige encore le bureau. S1 reste le seul recours.

## 2. Les limites mesurées

Compilé le 28/12 sur Linux avec `cc.mac` et `as.mac`, commit `d39c10a`.

| Morceau | Code | Variables | Reste |
|---|---|---|---|
| Noyau (`0x1000` à `0x7BFF`) | 18 699 | 8 108 | **840 mots, pile comprise** (`__end` = `0x78B7`) |
| `TERMINAL.IRX` | 7 847 | 6 756 | 345 de code ; 1 436 de variables et pile |
| `EDIT.IRX` | 4 318 | 3 103 | 3 874 de code |
| `CC.IMX` | 21 356 | 5 686 | 606, pile comprise |

- Le noyau n'a presque plus de place : **aucune fonction ne s'y ajoute avant le lot S0.**
- Le rapport 10 donnait 2 133 mots libres sur la carte. Les rapports 11 à 26 en ont pris depuis ; la pile vraiment utilisée est à mesurer avec `mem`.
- `fens` prend 6 260 mots. Les files d'événements en font 5 120 : `NFEN` 20 × `NEVT` 32 × 8 mots (`struct evt` 7, `seq` 1), `os/fenetres.c`.

## 3. Les lots

Un lot est fini quand ses bancs et la régression sont à 0 échec sur v2lv, avec un commit. Régression sur les quatre cartes à la fin de chaque partie.

### Partie S : le socle

| Lot | Contenu | Dépend de | Difficulté |
|---|---|---|---|
| **S0** (fait, sauf essai sur les vraies cartes) | Files d'événements en SDRAM (banques 46 et suivantes) : environ 5 000 mots rendus au noyau, moins le code d'accès | émulateur | à surveiller : temps par événement, `BANK1` remise avant de rendre la main |
| **S1** (fait, sauf essai sur les vraies cartes) | Terminal en deux banques (rapport 16) | — | sans changement visible |
| **S2** | Shell : `;`, `&&`, `\|\|`, `if`/`else`/`fi`, `while`, `for`, `test`, script au départ du Terminal | S1 | un script d'aujourd'hui doit donner le même résultat |
| **S3** | Tubes `a \| b`, par un fichier de passage | S2 | pas de flux simultanés : `a` finit avant que `b` commence |
| **S4** | Presse-papiers commun : Ctrl+C, Ctrl+X, Ctrl+V dans l'éditeur et le Terminal | S0 | une banque du noyau, deux fonctions de plus |
| **S5** | Fenêtres redimensionnables, pour les programmes qui le demandent | S0 | événement `TAILLE` ; les autres programmes gardent leur taille fixe (choix C1) |
| **S6** | `REGLAGES.TXT` : couleurs, fond, vitesse de la souris, heure de départ | S0 | un fichier absent ou faux donne les valeurs d'aujourd'hui |

### Partie A : les applications

| Lot | Contenu |
|---|---|
| **A1** | Gestionnaire de fichiers : dossiers, ouvrir au double clic, copier, déplacer, renommer, supprimer avec question |
| **A2** | Réglages, moniteur système (processeur et mémoire par programme), calculatrice (32 bits, décimal et hexadécimal) |
| **A3** | Dessin : crayon, formes, remplissage, annuler, enregistrer et rouvrir |
| **A4** | Visionneuse d'images, avec passage à la suivante |

### Partie P : programmer

| Lot | Contenu |
|---|---|
| **P1** | Éditeur : annuler et refaire, sélection au clavier et à la souris, chercher et remplacer |
| **P2** | Éditeur : couleurs du C, saut à la ligne de l'erreur |
| **P3** | Débogueur : trace, registres et variables aux points d'arrêt posés dans le source |
| **P4** | `cc` : à décider après mesure, car `CC.IMX` n'a que 606 mots libres et doit continuer à se recompiler à l'identique |

### Partie J : jeux, 3D, vidéo

| Lot | Contenu |
|---|---|
| **J1** | Lecteur de musique, en fenêtre |
| **J2** | Deux ou trois jeux : casse-briques, serpent, démineur |
| **J3** | `IMV3`, 640 × 360 natif (rapport 26 §5) |
| **J4** | Grand modeleur, 1 024 faces (rapport 22, étape D) : le plus gros travail, donc en dernier |

## 4. L'organisation

- **Chef d'orchestre** : écrit les contrats, donne un lot à la fois, relit, relance lui-même les bancs, fusionne et fait le commit.
- **Sous-agents**, cinq au plus (rapport 00 §7) : Haiku pour lire et chercher, Sonnet pour les bancs et les programmes courants, Opus pour le noyau et le compilateur seulement.
- **Celui qui écrit un banc ne lit pas le code testé**, seulement le contrat.
- **Un seul agent à la fois dans `os/`.** Deux applications peuvent avancer ensemble, chacune dans son dossier.
- Les bancs partagent des dossiers `gen/` : chaque agent travaille dans sa propre copie du dépôt.

## 4 bis. Où en est chaque lot (29/12/2026)

Vérifié dans l'émulateur (v2lv), puis **par Téo sur les vraies cartes le 29/12/2026, noyau `0f03` : les trois séries sont bonnes** ([fiche_essai_os_complet.md](fiche_essai_os_complet.md)). Second paquet, noyau `0f04` (répétition des touches, curseur dans les noms, modeleur à 512 faces, `IMV3`) : **validé aussi le même jour** ([fiche_essai_paquet2.md](fiche_essai_paquet2.md)).

| Lot | État | Rapport |
|---|---|---|
| S0 à S7 (noyau, shell, menus) | faits | 29 à 31, 33 |
| A1 à A4 (Fichiers, Réglages, Système, Calculatrice, Dessin, Images) | faits | 32, 34, 36 |
| P1, P2 (éditeur) | faits | 35 |
| P3 (débogueur) | fait | 38 |
| P4 (`cc`) | rien à faire : `CC.IMX` n'a pas la place ; `CCG.IMX` sert au débogueur | 38 §2 |
| J1, J2 (musique, jeux) | faits | 32, 37 |
| J3 (`IMV3`) | fait | 39 |
| J4 (grand modeleur) | remplacé par le modeleur à 512 faces de Téo, fusionné ; 1 024 faces seulement si 512 bloque vraiment | [28_modeleur_512](28_modeleur_512.md), 40 |

## 5. La référence, avant toute modification (28/12)

Commit `d39c10a`, sur Linux, avec la branche `irchystem` d'IM-1 (`420b93b`), **carte émulée 10**.

| Vérification | Résultat |
|---|---|
| `outils/test_cc.py` | 361/361 |
| `outils/test_as.py` | 644/644 |
| `outils/test_div.py`, `outils/test_isa12.py` | 0 faux ; 300 essais justes |
| `tests/3d/test_mac.py` | 0 échec |
| `outils/bancs_par.py`, 93 scénarios : noyau | 424/424 |
| … applications | 210/210 |
| … 3D et Lune | 327/327 |
| … Terminal, S80 et S81 | 390/390 |

**La carte v2.** Ses outils d'émulation (`build/v2_lignev/im1k_v2`) ne sont pas sur GitHub. Ils ont été **reconstruits** le 29/12 à partir des branches `irchystem` et `carte-graphique` d'IM-1. Contrôle, avec le code d'avant S0, 0 échec :

| Carte | Noyau | Applications | 3D | S80 et S81 |
|---|---|---|---|---|
| v2lv | 433 | 210 | 327 | 390 |
| v2 | 433 | 210 | | |
| 10, avec les mêmes outils | 424 | | | |
| Totaux publiés le 23/12 (v2lv) | 429 | 210 | 327 | 390 |

Les 4 vérifications de plus viennent du banc, pas des outils : la carte 10 est passée de 420 à 424 depuis le 23/12, et la v2 en ajoute toujours 9. **Une réserve** : le rapport 18 d'IM-1 annonce des lignes horizontales environ 9 fois plus rapides sur la v2, et le modèle ne le montre pas. Les images sont justes ; les temps de `LINE` sont sans doute surestimés.

`tests/noyau/mac_essai.py` tourne aussi avec ces outils : 0 échec.

**Un lot n'est déclaré « fait » que vérifié sur v2lv.**
