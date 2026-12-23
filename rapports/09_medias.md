# Irchystem — Rapport 09 : les GIF et les vidéos (`GIF`, `PLAY`, `FILM`), puis un GIF en fenêtre

> Contrat de l'étape 9. Statut : **v0.1 — 23/12/2026, proposition. Rien n'est codé dans le dépôt ; un prototype jetable a servi aux mesures du §3. Les choix du §7 attendent Téo.**
> Fini quand : sur l'IM-1, `gif femme.ima` et `play jami.imv` se lancent depuis le Terminal, jouent en plein écran avec le son, et le bureau revient tel qu'il était ; un GIF court se joue aussi dans une fenêtre.
> S'appuie sur les rapports 05, 06 (§2, `outil()`) et 08.

## 0. Ce que Téo a décidé le 23/12

- **Option C** : d'abord les programmes du moniteur en plein écran, puis une ou deux applications réécrites en fenêtre.
- **`PLAY` et `GIF` en priorité.**
- Toujours **pas de clé USB** pendant l'OS.

## 1. Ce qui existe

| Programme | Fichier | Image | Son | Où va l'image |
|---|---|---|---|---|
| `GIF.IMX` | `.IMA` (marque `IMA1`) | 256 × 144, 16 couleurs | non | SDRAM de la carte CPU, banques 504-507, recopiées par le miroir vers la carte graphique |
| `PLAY.IMX` | `.IMV` (marque `IMV1`) | 256 × 144 ou 256 × 192, 16 couleurs au plus | oui | pareil |
| `FILM.IMX` | `.IMV` (marque **`IMV2`**) | 320 × 180, 65 536 couleurs | oui | mémoire de la carte graphique |

Deux formats portent la même extension `.IMV` : `JAMI.IMV` et `TETO5.IMV` sont en `IMV1`, `JAMI2.IMV` et `TETO2.IMV` en `IMV2`. C'est la marque, au début du fichier, qui dit quel programme il faut.

## 2. Ce que chacun touche

| | RAM `0x1000`-`0x7BFF` | SDRAM de la carte CPU | Mémoire de la carte graphique | En partant |
|---|---|---|---|---|
| `GIF` | oui | **32 à 32 + 2N − 1** (N images), 504-507 | `0x3F0000`-`0x3F7FFF` | `RET`, mais `BANK0` = 0 et **`BANK1` = 1** |
| `PLAY` | oui | 504-507 | `0x3F0000`-`0x3F7FFF` | pareil |
| `FILM` | oui | rien | `0x000000`-`0x1483FF` | `RET`, banques intactes |
| Irchystem | noyau | 32-43 (noyau), 64-319 (programmes) | écrans `0x000000`-`0x1C1FFF`, polices et pointeur, surfaces jusqu'à `0x3EFFFF` | |

Trois conséquences :
1. **Les fenêtres ne risquent rien** dans la carte graphique : aucun des trois ne touche les polices ni les surfaces. Il suffit de recomposer l'écran au retour.
2. **`GIF` tel quel écrase la copie du noyau** (banques 32-35) et le relais (36). Avec 144 images (`PYRA-GIF.IMA`), il va jusqu'à la banque 319 et écrase aussi tous les programmes. Il faut lui donner d'autres banques.
3. **`GIF` et `PLAY` changent `BANK1`**, alors que le relais d'`outil()` s'exécute justement par `BANK1` (banque 36). Leur `RET` tombe à côté : la machine reste bloquée sur leur écran de bilan.

## 3. Le prototype (23/12)

Dans une copie jetable, carte v2 avec `LINE_V`, émulateur `im1rapide` en timing « nouveau » :

| Essai | Résultat | Retour au bureau |
|---|---|---|
| `FEMME.IMA` (24 images), arrêté par une touche | 80 images montrées, 0 en retard | oui, le Terminal continue |
| `PYRA-FLI.IMV` (`IMV1`, 144 images, son), jusqu'au bout | 0 en retard, 0 coupure du son | oui |
| `JAMI44.IMV` (`IMV2`, 300 images, son), arrêté par une touche | 100 images montrées, 0 en retard, 0 coupure du son | oui |

`fsck.fat -n` ne trouve rien après chaque essai. Coût dans le noyau : **73 mots** (`__end` = 0x7A78). La pile passe de 465 à 392 mots ; il en resterait environ 260 jamais touchés (calcul, à mesurer).

Pas essayé : les cartes 9, 10 et v2, plusieurs fenêtres ouvertes, une longue vidéo, et surtout **les vraies cartes**. L'émulateur ne prouve ni le son de la carte E/S pendant l'OS, ni le miroir de l'image avec le CPU en `vid0`.

## 4. Le plein écran (partie A)

1. Avant de sauter au relais, `outil()` attend la fin des commandes de la carte et met `GFX_DISP` = 0 pour un programme plein écran. `cc` et `as` gardent le bureau affiché, comme aujourd'hui : il faut donc que l'appelant dise lequel des deux il veut.
2. **Le retour** : le relais pose 8 mots de code sur la pile du programme et lui donne cette adresse dans R7. Ce code remet `BANK1` = 36, puis revient dans le relais. Un programme qui finit par `RET` marche donc sans être modifié, quoi qu'il fasse des banques.
3. Au retour, le noyau remet `DISP_BASE` sur l'écran visible, `DISP_W`, `DISP_H` et `GFX_DISP` = 1, oublie ce qu'il croyait savoir de la carte (`ginvalide()`) et recompose tout l'écran.
4. **`GIF`** lit sa première banque au lieu de l'avoir fixée à 32. Le noyau lui donne la première banque après la dernière place prise : avec 4 programmes ouverts, 128, donc 188 images au plus. Un GIF trop long est refusé avec un message, sans rien écraser.
5. Pendant ce temps, **le reste du bureau est arrêté** : les horloges et les programmes reprennent au retour. Une touche arrête le programme ; la souris n'agit pas.

## 5. Un GIF en fenêtre (partie B)

Calculer chaque image à la volée ne va pas : 256 × 144 = 36 864 pixels, 24 fois par seconde, prendraient presque tout le CPU (environ 88 % à 25 cycles par pixel, estimation). L'idée : **convertir toutes les images une seule fois**, au chargement, dans la mémoire de la carte graphique, puis demander une copie par image. Le CPU ne fait alors presque plus rien.

- Place : 36 864 mots par image, environ 2 millions de mots libres quand aucune fenêtre n'est ouverte : **54 images au plus**, moins avec d'autres fenêtres. `FEMME` (24) tient, `PYRA-GIF` (144) non.
- Il faut une fonction du noyau pour réserver des images cachées, rendues à la fin du programme. La pile du noyau est courte (§3) : sa taille sera mesurée avant d'être gardée.

## 6. Vérifications

- Bancs S90 (GIF), S91 (PLAY), S92 (FILM) : images comparées au fichier, retards, son, arrêt par une touche, fichier absent ou faux, GIF trop long.
- Le retour, avec plusieurs programmes ouverts : l'écran, les fenêtres et les banques des programmes sont les mêmes qu'avant.
- Contrôles négatifs : `GIF` avec la banque 32, et le relais sans le code de retour, doivent faire échouer les bancs.
- S89 complète sur les quatre cartes, puis une fiche d'essai sur la carte.

## 7. Les choix ouverts pour Téo

| # | Choix | Options | Recommandé |
|---|---|---|---|
| M1 | Comment lancer | (a) `gif NOM` et `play NOM`, où `play` lit la marque et prend `PLAY` ou `FILM` ; (b) seulement `run PROG.IMX NOM` ; (c) les deux | (c) |
| M2 | GIF trop long pour une fenêtre | (a) refuser et proposer le plein écran ; (b) ne garder qu'une image sur 2, 3… | (a) |
| M3 | Une fenêtre « Médias » qui liste les `.IMA` et `.IMV` et les lance au clic | (a) oui, et c'est elle qui joue les GIF en fenêtre ; (b) non, tout au Terminal | (a) |
| M4 | Vidéo en fenêtre | (a) pas maintenant ; (b) l'étudier dans ce contrat | (a) : le flux de la carte SD et le son demandent le CPU en continu, et les autres programmes ne pourraient plus lire de fichier |
