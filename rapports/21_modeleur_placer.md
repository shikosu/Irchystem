# 21. Le modeleur, étape 5b : insérer, tourner, agrandir

**v0.2, 27/12/2026**, accepté par Téo. Contrat, écrit avant le code. Suite du [rapport 20](20_modeleur_assembler.md). Tout ce que disent les rapports 14, 15, 17, 19 et 20 reste vrai, sauf le §6.

Choix de Téo : I insère un `.OBJ` dans l'objet ouvert, à ses propres coordonnées ; R tourne la sélection, axe puis angle tapé ; S l'agrandit, pourcentage tapé, sur les trois axes ou un seul ; R et S autour du centre de la sélection.

**Fini quand** cet assemblage est fait sans quitter le modeleur : ouvrir `PIECE.OBJ`, insérer `PIECE.OBJ`, tourner la deuxième de 90° autour de Z, la réduire à 50 %, l'écarter, enregistrer, rouvrir. Résultat : 128 sommets, 224 arêtes, 100 faces, fermé.

## 1. Les touches

| Touche | Action | Il faut |
|---|---|---|
| **I** | insérer un fichier | rien ; un objet vide convient |
| **R** | tourner | au moins un sommet choisi |
| **S** | agrandir ou réduire | au moins un sommet choisi |

- Sans sélection, R et S disent `choisis d'abord quelque chose`. Avec **L** avant, on tourne ou on agrandit tout un morceau.
- Chaque opération compte pour **un seul niveau** de `Ctrl+Z`. Si aucun sommet ne bouge, aucun niveau n'est pris.
- `Ctrl+S` enregistre toujours ; **S** seul agrandit.

## 2. Insérer (I)

```
Insérer un objet
clic, ou flèches puis Entrée : insérer     Échap : retour
```

- La liste est celle de **O**. Seuls les flèches, Entrée, le clic et Échap y agissent. Aucune question n'est posée : l'objet ouvert n'est pas perdu.
- Le fichier s'ajoute avec ses couleurs, **aux coordonnées écrites dedans**, sans soudure. Ce qui vient d'arriver est la sélection : flèches, R ou S le placent tout de suite.
- L'objet garde son nom ; il a l'étoile. Le fichier inséré n'est jamais modifié.
- Un fichier refusé (`BRAS.OBJ ligne 12 : ...`, `trop de sommets`...) laisse l'objet **intact**, sans niveau en plus, et la liste ouverte. Les limites portent sur le total.
- Si l'objet était vide, la vue de départ se cadre sur le fichier inséré. Sinon, ce qui était là reste à sa place à l'écran.

`PIECE.OBJ` a 64 sommets et 224 coins : il en tient **cinq** dans un objet (320 sommets, 250 faces, 1 120 coins) ; quatre avant le [rapport 23](23_tirer_plus_vite.md).

## 3. Tourner (R)

```
Tourner   axe Z   angle 45_ °
X, Y, Z : l'axe   angle en degrés, puis Entrée   Échap : abandonner
```

- L'axe est Z au départ. X, Y ou Z le change, même après avoir tapé l'angle.
- L'angle va de -360 à 360, avec une décimale. Positif : **sens inverse des aiguilles d'une montre** quand la flèche de l'axe pointe vers toi, comme dans Blender.
- La rotation se fait autour du **centre de la sélection**, le départ des flèches.
- Sans angle tapé, Entrée ne fait rien.

**Précision.** Les cotes sont arrondies à 0,1 mm.

- 90, 180 et 270° sont exacts : aucune longueur ne change, et quatre quarts de tour ramènent **exactement** au départ.
- Autre angle : chaque coordonnée est juste à 0,1 mm près jusqu'à 200 mm du centre, à 0,2 mm au-delà. L'aller et retour ne rend donc pas toujours l'objet d'origine : mieux vaut `Ctrl+Z`.
- Après un tel angle, une petite face peut être un peu tordue. K, qui veut des côtés perpendiculaires à 1° près, peut alors refuser. Il vaut mieux chanfreiner **avant** de tourner.

## 4. Agrandir (S)

```
Taille   100_ %
X, Y, Z : cet axe seulement   pourcentage, puis Entrée   Échap : abandonner
```

- De 0,1 à 999,9 %, autour du centre de la sélection. 100 ne change rien, 50 réduit de moitié, 200 double. Entrée sans rien taper garde ces 100 % et ferme la saisie.
- Au départ, les trois axes ensemble. **X**, **Y** ou **Z** n'agrandit que cet axe (`Taille   axe X   150_ %`) ; la même touche une deuxième fois revient aux trois.
- Pas de valeur négative : pour un reflet, c'est M.

Après R ou S, la sélection reste choisie et ce qui ne bouge pas reste à sa place à l'écran.

## 5. Refus

L'opération est refusée **en entier**, et la saisie reste ouverte :

| Cas | Message |
|---|---|
| un sommet sortirait de ± 999,9 mm | `au-delà de 999,9 mm` |
| les deux bouts d'une arête tomberaient au même endroit à cause de l'arrondi | `trop petit : des coins se confondent` |
| angle ou pourcentage hors des bornes | `de -360 à 360 degrés` ; `de 0,1 à 999,9 %` |

Pas à cette étape : tourner ou agrandir à la souris, choisir un autre centre que celui de la sélection, tourner la vue de l'objet inséré avant de le poser, souder.

## 6. Changements aux rapports précédents

- Aide sans sélection : `N nouveau  B boîte  C cylindre  P contour  O ouvrir  I insérer  Ctrl+S  Espace`. D et 1 2 3 marchent toujours.
- Aide avec une sélection : `E extruder  K chanfrein  M miroir  R tourner  S taille  T couleur  Ctrl+D X L`. Les flèches, A et G marchent toujours.
- Pendant R et S : mêmes règles que pour la boîte (rapport 17 §10). Fermer la fenêtre pendant R, S ou la liste de I abandonne, puis suit le rapport 19 §6.

## 7. Dans le programme

| Banque | Libre | Ce qui s'ajoute |
|---|---|---|
| 1 | 865 mots | les touches, l'aide, les relais |
| 2 | 281 | rien si possible |
| 3 | 4 673 | insérer, tourner, agrandir |
| Variables et pile | 1 049, dont 161 de pile mesurés | quelques mots |

Estimation : 1 200 mots. Mes estimations ont toutes été trop basses, jusqu'à plus du double ; même ainsi, la banque 3 suffit.

- La lecture d'un fichier vide aujourd'hui l'objet. Pour I, elle écrira à la suite, et un refus rendra les anciens compteurs.
- Quart de tour : quand le centre tombe entre deux dixièmes, l'arrondi se fait vers le haut ou vers le bas selon l'axe. Un arrondi ordinaire décalerait l'objet de 0,2 mm en quatre quarts de tour (essayé en Python, 3 000 formes au hasard) ; celui-ci, de 0.
- Ordre : R, S, puis I, avec une mesure après chacun.

## 8. Bancs

- R : les trois axes, les deux sens ; quarts de tour exacts et quatre de suite ; angles au hasard comparés à un calcul en virgule flottante ; volume gardé et fermé.
- S : les trois axes ensemble et un par un ; 100 %, bornes, coins confondus.
- I : objet vide ou non, numéros négatifs dans le fichier, chaque refus avec l'objet comparé avant et après, quatre pièces, une cinquième refusée.
- `Ctrl+Z`, `Ctrl+Y`, l'étoile ; suites d'opérations au hasard ; l'assemblage du début, enregistré puis rouvert.
- Tous les bancs précédents, sur le noyau actuel (`0x0D01`).

## 9. Réalisé

Essayé dans l'émulateur, noyau `0x0D01`, puis par Téo sur les vraies cartes le 27/12 ([fiche](fiche_essai_placer.md)) : tout est bon. Image : [modele_placer.png](../maquettes/modele_placer.png).

| | Avant | Après | Libre |
|---|---|---|---|
| Banque 1 | 7 327 mots | 7 330 | 862 |
| Banque 2 | 7 911 | 7 909 | **283** |
| Banque 3 | 3 519 | 5 377 | **2 815** |
| Variables | 7 143 | 7 143 | 1 049, pile comprise ; la pile en a pris 161 au plus dans les parcours mesurés, avec R, S, I, M et Ctrl+D |

- `placer.c`, dans la banque 3 : environ 1 860 mots pour 1 200 estimés.
- L'assemblage du début est fait : 128 sommets, 224 arêtes, 100 faces, fermé, pareil après réouverture.
- Tirage : pièce 60 images par seconde ; sphère de 240 faces 32 (un clic) et 27 (tout). Bureau complet avec cinq autres programmes : 30. Comme avant.
- Un angle quelconque arrondit chaque cote à 0,1 mm : le volume bouge un peu, et des rotations répétées usent la forme. Les quarts de tour sont exacts.

Essais, ECHECS : 0. `banc_placer.py`, écrit d'après ce contrat sans lire le code, puis corrigé là où il se trompait : 1 807 cas. Bancs précédents repassés sur le même programme.

Défauts trouvés et corrigés :

- Après le refus d'un fichier inséré, la liste affichait des noms abîmés.
- S puis Entrée sans rien taper laissait la saisie ouverte ; Entrée garde maintenant 100 %.
