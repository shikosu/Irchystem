# Irchystem — Rapport 09 : les GIF et les vidéos (`GIF`, `PLAY`, `FILM`), puis un GIF en fenêtre

> Contrat de l'étape 9. Statut : **v1.1 — 23/12/2026. Choix M1 à M7 tranchés par Téo (§7). Partie A (plein écran, §8) et partie B (fenêtre « Médias » et GIF en fenêtre, §9) codées, essayées dans l'émulateur, puis sur la carte par Téo : les deux sont bonnes (résultats en bas de `fiche_essai_medias.md`).** (v0.1, le même jour : la proposition et le prototype du §3.)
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
| `PYRA-FLI.IMV` (`IMV1`, 144 images, **sans son** : la v0.1 disait le contraire, c'était faux), jusqu'au bout | 0 en retard | oui |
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

- Bancs S90 (`gif`), S91 (`play` : PLAY et FILM), S92 (`run` et les fautes) : images comparées au fichier, retards, son, arrêt par une touche, fichier absent ou faux, GIF trop long.
- S93, le retour, avec plusieurs programmes ouverts : l'écran, les fenêtres et les banques des programmes sont les mêmes qu'avant.
- Contrôles négatifs : `GIF` avec la banque 32, et le relais sans le code de retour, doivent faire échouer les bancs.
- S89 complète sur les quatre cartes, puis une fiche d'essai sur la carte.

## 7. Les choix de Téo (23/12 : « ok pour tout », les quatre recommandés)

| # | Choix | Options | Choisi |
|---|---|---|---|
| M1 | Comment lancer | (a) `gif NOM` et `play NOM`, où `play` lit la marque et prend `PLAY` ou `FILM` ; (b) seulement `run PROG.IMX NOM` ; (c) les deux | (c) |
| M2 | GIF trop long pour une fenêtre | (a) refuser et proposer le plein écran ; (b) ne garder qu'une image sur 2, 3… | (a) |
| M3 | Une fenêtre « Médias » qui liste les `.IMA` et `.IMV` et les lance au clic | (a) oui, et c'est elle qui joue les GIF en fenêtre ; (b) non, tout au Terminal | (a) |
| M4 | Vidéo en fenêtre | (a) pas maintenant ; (b) l'étudier dans ce contrat | (a) : le flux de la carte SD et le son demandent le CPU en continu, et les autres programmes ne pourraient plus lire de fichier |
| M5 | Où joue un GIF choisi dans « Médias » | (a) dans une 2e fenêtre ; (b) à la place de la liste | (a) |
| M6 | Ce que montre « Médias » | (a) les médias et les dossiers, un clic y entre ; (b) la racine seulement | (a) |
| M7 | Un GIF en fenêtre depuis le Terminal | (a) `medias NOM.IMA` ; (b) `gif -f NOM.IMA` ; (c) rien | (a) ; `gif` reste en plein écran |

## 8. La partie A, telle qu'elle est faite (23/12)

**Pour l'utilisateur** (Terminal) : `gif NOM.IMA`, `play NOM.IMV`, `run PROG.IMX [ARG...]`. `gif` et `play` lisent la marque du fichier, pas son extension. `play` prend `PLAY.IMX` pour `IMV1` et `FILM.IMX` pour `IMV2`. Les trois programmes sont à la racine de la microSD.

**Pour un programme** : fonction **57**, `int plein(char *ligne, char *sortie, int max)`, mêmes arguments et même résultat qu'`outil()`. `version()` rend **0x0901**. Le programme choisit lui-même la banque d'un GIF : `gif.imx NOM BANQUE`, où BANQUE = 80 + 16 × (la plus haute place prise).

| Fichier | Ce qui change |
|---|---|
| `os/outil.c` | `n_plein()` ; l'affichage rendu au moniteur avant, remis et recomposé après (§4, points 1 et 3) |
| `os/relais.s` | les 8 mots du retour, posés sur la pile du programme (§4, point 2) |
| `apps/term/shell.c` | `gif`, `play`, `run` |
| `exemples/gif.asm` (dépôt IM-1, branche `irchystem`) | un nombre après le nom = la première banque ; sans lui, 32 comme avant ; au-delà de la banque 503 : erreur `200A`, « trop d'images » |

**Depuis le 26/12 (`version()` = 0x0C02), le noyau s'en charge** : dans `outil()` et `plein()`, si le programme est `GIF.IMX` (avec ou sans chemin) et que la banque manque ou est trop basse pour les programmes ouverts, il met la première banque libre à la place. Avant, `plein("gif.imx femme.ima")` et, au Terminal, `run /gif.imx femme.ima` rangeaient les images dès la banque 32, sur la copie du noyau : l'IM-1 redémarrait. Une banque assez haute est gardée. Si la ligne devient trop longue : −1. Banc S92b (32 cas, sur les quatre cartes) ; l'ancien noyau y échoue. Essayé sur la carte le 26/12 : tout est bon. Reste possible : un autre programme qui écrirait de lui-même dans les banques 32 à 40 (`aide run` le dit).

**Attention : l'ancien `GIF.IMX` ne lit pas ce nombre.** Lancé depuis Irchystem, il écrase la copie du noyau et la machine redémarre (vu dans l'émulateur). Il faut donc remplacer celui de la carte.

**Mesures** (v2 avec `LINE_V`) : noyau 16 775 mots et 10 509 variables, `__end` = 0x7A94 ; 363 mots de pile, dont **233 jamais touchés** après S93. `TERMINAL.IRX` 6 941 mots (alerte à 7 200).

| Essai (S90 à S93) | Résultat |
|---|---|
| `gif femme.ima`, deux fois de suite | 26 captures par tour, toutes égales au pixel près à une image du fichier ; 0 en retard |
| `gif` de 144 images avec trois programmes ouverts | pareil ; 224 images : refusé, le bureau revient |
| `play jami.imv` (`IMV1`, avec le son), 15 s | 30 captures sur 10 s, toutes égales au fichier, à 30 images/s ; 0 en retard, 0 coupure du son |
| `play` d'un film `IMV2` | l'image la plus proche du fichier avance à la bonne vitesse ; 0 en retard, 0 coupure du son |
| Retour après `gif`, `PLAY` et `FILM` | l'écran hors du Terminal est identique au pixel près, les banques des autres programmes aussi |
| Contrôles négatifs : ancien `GIF.IMX` ; relais sans les 8 mots | les bancs échouent, comme prévu |

**S89 complète** sur les cartes 9, 10, v2 et v2lv (23/12) : toutes les suites passent, dont S90 à S93 (76/76 sur chacune). Dans le dépôt IM-1 : `test_gif_emu` et `test_play_emu` 0 échec, `test_film_emu` 300 images, 0 en retard. Un test a dû être corrigé : `tests/noyau/repli3d.py` posait sa pile en 0x7A00, une adresse que les variables du noyau (jusqu'à 0x7A94) recouvrent maintenant ; il prend 0x7C00, comme le vrai noyau.

**Pas prouvé par l'émulateur** : le son par la vraie carte E/S pendant l'OS, le miroir de l'image de `GIF` et `PLAY` avec le CPU en `vid0`, et une vidéo entière. C'est l'objet de la fiche.

## 9. La partie B, telle qu'elle est faite (23/12)

**Pour l'utilisateur** : « MEDIAS » dans le menu du fond, ou `medias &` au Terminal. La fenêtre montre les dossiers, puis les `.IMA` et `.IMV`, par ordre alphabétique, avec leur taille. Un clic (ou les flèches et Entrée) entre dans un dossier, joue un GIF dans une deuxième fenêtre, ou une vidéo en plein écran. `medias NOM.IMA &` ouvre ce GIF seul ; `medias DOSSIER &` ouvre la liste de ce dossier. Échap ferme la fenêtre du GIF. L'image fait 256 × 144 : la carte ne sait pas agrandir une copie (rapport 16 d'IM-1, §10.2).

**La fonction 58**, `int cacher(int f, int n, unsigned *adr)` (`version()` = **0x0902**) agrandit vers le bas la surface de la fenêtre `f` : n images cachées, de la taille de la zone utile, à la suite.

```
        surface de la fenêtre dans la carte graphique (256 mots de large)
adr ->  +-----------------+  ligne 0
        | zone utile      |  ce que l'on voit
        +-----------------+  ligne 144
        | image 0         |  copie(f, 0, 144 * (k + 1), 256, 144, 0, 0) puis montrer(f)
        +-----------------+  ligne 288
        | image 1 ...     |
```

- Montrer une image est une commande `BLIT` : le CPU n'y passe presque plus de temps.
- La fermeture de la fenêtre rend tout, sans code de plus dans le noyau.
- Une demande plus grande que la mémoire de la carte est refusée avant de compter les blocs : le compte déborderait 16 bits (vu avec 144 images : la demande passait et écrasait les autres fenêtres).

**Le programme** `apps/medias.c` : le moniteur n'a qu'un flux de lecture et `evenement()` est interdit pendant qu'il sert (rapport 05). Le programme ne lui demande donc que l'en-tête et le premier cluster, puis lit lui-même les secteurs, pendant 8 ms par image de l'écran, et les convertit directement dans la carte graphique. Le bureau reste vivant. Les images paraissent une à une pendant ce premier passage, puis le GIF joue à sa vitesse, réglée sur `GFX_VFRAME`.

**Place** : 576 blocs de 64 mots par image. Avec le Terminal et « Médias » ouverts, `FEMME` (24 images) tient. Un GIF trop long : sa fenêtre dit combien d'images tiendraient, et un clic dedans le joue en plein écran (M2).

**Mesures** (v2 avec `LINE_V`) : `FEMME.IMA` chargé en 117 balayages, soit 2 s ; noyau : `__end` = 0x7AEB, 276 mots de pile, dont **146 jamais touchés** après S94. `MEDIAS.IRX` : 3 176 mots et 3 633 de variables.

| Banc | Ce qu'il vérifie |
|---|---|
| S94a | la liste ; chaque image vue est égale au fichier au pixel près ; un tour dure exactement la durée du GIF ; le Terminal répond pendant ce temps ; aucun tour de plus de 100 ms ; la mémoire de la carte est rendue |
| S94b | fichiers abîmés, dossiers, clavier, GIF trop long et son plein écran depuis un autre dossier |
| S94c | une vidéo pendant qu'un GIF joue ; `medias NOM` au Terminal |
| S94d | 40 fichiers : défilement, Échap, « Fermer » |
| Contrôles négatifs | sans la garde de `cacher()`, ou sans la retenue de l'adresse : les bancs échouent |

**S89 complète** sur les cartes 9, 10, v2 et v2lv (23/12) : les 37 suites passent, dont S90 à S94 (110/110 sur chacune).

**À savoir** : la pile du noyau n'a plus que 146 mots de marge. La prochaine fonction du noyau devra d'abord libérer de la place.

## 10. Le `GIF.IMX` en 65 536 couleurs (contrat, 26/12 au soir)

**Ce qui s'est passé.** IM-1 a un nouveau `GIF.IMX` (commit `660c63e`, son rapport 14 §7). Il lit deux formats : `IMA1` (256 × 144, 16 couleurs) et `IMA2` (65 536 couleurs, 1280 × 720, 640 × 360 ou 320 × 180, par la carte graphique). Il est sur la branche `mp4-animation`, qui n'a jamais eu l'argument « banque » du §4. Sous Irchystem :

1. il range images et listes dès la banque 32, même si on lui en donne une autre : la copie du noyau est écrasée et l'IM-1 redémarre ;
2. un `IMA2` écrit dans la mémoire de la carte graphique, par-dessus les polices, le pointeur et les fenêtres ;
3. le Terminal et « Médias » refusent la marque `IMA2`.

### 10.1 L'accord entre le noyau et `GIF.IMX`

Le début du programme, en RAM :

| Adresse | Contenu dans le fichier | Rôle |
|---|---|---|
| `0x1000` | un saut vers le vrai début | |
| `0x1001` | `0x4952` (« IR ») | marque : ce programme sait respecter Irchystem |
| `0x1002` | 1 | version de l'accord |
| `0x1003` | 32 | 1re banque du CPU permise |
| `0x1004` | 0 | 1re page (4 096 mots) de la carte graphique au-dessus de laquelle rien n'est à garder ; 0 : rien à garder du tout |

`outil()` et `plein()` lisent le programme dans les banques 37 à 40 avant de le lancer. Si la marque est là (**quel que soit le nom du fichier**), le noyau écrit `0x1003` = 80 + 16 × (plus haute place prise) et `0x1004` = la première page après la dernière surface de fenêtre. La ligne tapée n'est plus modifiée.

Si le programme s'appelle `GIF.IMX` et n'a **pas** la marque, il n'est pas lancé : −1, et `sortie` contient `GIF.IMX : erreur, pas prevu pour Irchystem`. L'IM-1 ne redémarre plus à cause d'un mauvais `GIF.IMX` sur la carte.

`version()` = **0x0D01** : livré en même temps que la carte pleine sans gel (rapport 18). Le contrat disait 0x0C03.

### 10.2 `GIF.IMX`

- Un seul programme pour le moniteur et pour Irchystem. Lancé par le moniteur, il fait exactement ce que fait celui de `660c63e`.
- 1re banque = la plus grande de `0x1003` et du nombre écrit après le nom, pour les images `IMA1` comme pour les listes `IMA2`. Trop pour les banques jusqu'à 503 : erreur `200A`, rien n'est écrasé.
- `IMA2`, si `0x1004` ≠ 0 : tout ce qui est entre la page `0x1C2` et la page `0x1004` est identique, mot pour mot, quand il rend la main : arrêt par une touche, ou erreur. Pour cela :
  - la réserve de blocs est placée là où elle recouvre le moins (sous `0x1C2` si elle y tient, sinon tout en haut de la mémoire) ;
  - ce qui est quand même recouvert, et cela seulement, est recopié dans les banques libres du CPU après les listes, puis remis à la fin ;
  - s'il n'y a pas assez de banques : erreur `200A`, avant d'avoir touché à la carte graphique.
- Chaîne de clusters coupée avant la fin du fichier : erreur `2005`, avant d'avoir touché à la carte graphique (ajouté le 27/12 : le banc a montré que des données absentes partaient comme des commandes).
- **Limite acceptée** : un `IMA2` de la bonne taille, mais au contenu faux, peut abîmer les polices et les fenêtres, car les commandes ne sont pas contrôlées une par une. Les banques des programmes restent intactes. S1 remet tout en ordre.
- Coût attendu : vraie carte, 0,53 M mots/s en lecture et 1,2 M mots/s en écriture (rapport 16 d'IM-1). Avec le Terminal seul et `FEMME` en 1280 × 720 : environ 60 000 mots, soit 0,17 s en tout. Avec un GIF en fenêtre, Lune et Carré ouverts en plus : 2,6 s. Ce sont des calculs, pas des mesures sur la carte. (La v0 de ce contrat annonçait « moins de 0,3 s », vrai pour le Terminal seul.)

### 10.3 Le noyau et les programmes

- Au retour, l'écran d'Irchystem est recomposé comme aujourd'hui, sans montrer d'image abîmée entre les deux. Les états de la carte que `IMA2` change sont remis.
- `gif` au Terminal accepte `IMA1` et `IMA2`. « Médias » joue un `IMA2` **en plein écran** (sa fenêtre fait 256 × 144 en 16 couleurs) ; les `IMA1` restent en fenêtre.

### 10.4 Vérifications

Bancs à part de ceux du rapport 18 : fichier `scenarios14.py`, S120 et suivants, sur les quatre cartes.

- `IMA2` dans les trois définitions, images égales au décodeur `mkanim.lire`, aucune en retard ; deux fois de suite ; depuis le Terminal, `run`, « Médias » et `plein()`.
- Avec plusieurs fenêtres ouvertes, dont un GIF en fenêtre et une fenêtre 3D : mémoire graphique entre `0x1C2` et `0x1004`, banques des programmes et bureau identiques après.
- Mémoire graphique presque pleine, mémoire du CPU trop pleine, fichiers coupés ou faux.
- `GIF.IMX` de `660c63e` tel quel : refusé avec le message ; avec le noyau `0x0C02`, le même essai redémarre (contrôle négatif).
- `IMA1` : S90, S92b et S93 passent encore. Hors d'Irchystem : `test_gif_emu.py` et `test_anim_emu.py` d'IM-1, 0 échec.

### 10.5 Résultats (27/12/2026, émulateur seulement)

- `scenarios14.py` (S120 à S129, écrit d'après ce contrat seul) : 937/937 sur les quatre cartes. Cinq erreurs mises exprès : toutes détectées. `GIF.IMX` de `660c63e` avec le noyau 0x0C02 : la machine est perdue, comme sur la carte.
- S90 à S94 : 145/145 sur les quatre cartes. IM-1 : `test_gif_emu.py`, `test_anim_emu.py` et `test_im1convert.py`, 0 échec.
- Avec 16 programmes ouverts et la mémoire graphique pleine, un `IMA2` en 1280 × 720 peut répondre `200A` : ferme une fenêtre.
- Essai sur la carte attendu : [fiche_essai_pleine_gif.md](fiche_essai_pleine_gif.md).
