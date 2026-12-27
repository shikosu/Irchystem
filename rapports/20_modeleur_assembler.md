# 20. Le modeleur, étape 5a : morceaux, copie, couleurs, symétrie

**v0.2, 27/12/2026**, accepté par Téo. Contrat, écrit avant le code ; le résultat est au §10. Suite du [rapport 19](19_modeleur_garder.md). Tout ce que disent les rapports 14, 15, 17 et 19 reste vrai, sauf le §7.

Choix de Téo : copie décalée de 10 mm vers X, déjà choisie ; symétrie qui garde l'original et ajoute son reflet, le zéro de l'axe servant de miroir ; les six couleurs actuelles ; des morceaux au lieu d'objets séparés ; insérer, tourner et agrandir viendront à l'étape 5b.

**Fini quand** la pièce de référence est refaite à partir d'une **demi-pièce** : contour de 10 points au lieu de 16, miroir, extrusion de 14 mm, chanfrein de 4 mm devant, puis derrière. Résultat : 64 sommets, 112 arêtes, 50 faces, fermé, cotes de `PIECE.OBJ` à 0,1 mm près.

## 1. Les touches

| Touche | Action | Il faut |
|---|---|---|
| **L** | choisir tout le morceau relié | au moins un sommet choisi |
| **Ctrl+D** | copier | une ou plusieurs faces choisies |
| **T** | couleur | une ou plusieurs faces choisies |
| **M** | symétrie (miroir) | une ou plusieurs faces choisies |

Une face est choisie quand tous ses sommets le sont, comme pour E. S'il manque la sélection, le bandeau le dit (`choisis d'abord quelque chose` pour L, `choisis d'abord une face` pour les autres) et rien ne change. Ctrl+D, T et M comptent chacun pour **un seul niveau** de `Ctrl+Z` ; L n'en prend pas. Dans la liste, ces touches sont sans effet.

## 2. Morceau (L)

La sélection s'étend, de face en face, à tous les sommets reliés à ceux qui sont choisis. Deux formes posées l'une contre l'autre sans être soudées restent deux morceaux.

## 3. Copie (Ctrl+D)

- Les faces choisies sont copiées avec leurs sommets et leurs couleurs, à **+10,0 mm sur X**. La copie n'est pas soudée à l'original.
- La copie devient la sélection : flèches, valeur tapée, ou encore Ctrl+D pour une rangée.

## 4. Couleur (T)

```
Couleur   1 vert   2 gris   3 rouge   4 bleu   5 jaune   6 orange   7 peau
1 à 7, ou clic sur un nom     Échap : abandonner
```

- Chaque nom est précédé d'un carré de sa couleur. Un clic sur le carré ou sur le nom choisit. Les chiffres marchent avec ou sans Maj (clavier AZERTY).
- La couleur est mise sur toutes les faces choisies, puis **la sélection est vidée** : une face choisie est dessinée en orange, on ne verrait pas sa nouvelle couleur.
- Si aucune face ne change de couleur, aucun niveau n'est empilé.

## 5. Symétrie (M)

```
Symétrie   miroir en X = 0, Y = 0 ou Z = 0
X, Y ou Z : l'axe     Échap : abandonner
```

- Les faces choisies restent. Leur reflet s'ajoute : la coordonnée de l'axe change de signe, les faces regardent toujours vers le dehors, les couleurs sont gardées.
- **Soudure.** Un sommet posé sur le miroir sert aux deux côtés.
- **Cloison.** Une face choisie qui est tout entière dans le miroir est enlevée : elle serait à l'intérieur du volume.
- **Faces qui se prolongent.** Si une face est perpendiculaire au miroir et le touche par une seule arête (deux sommets exactement, qui se suivent), elle et son reflet ne font **qu'une face**. Un sommet du miroir qui n'est plus qu'au milieu d'une ligne droite, dans toutes les faces qui s'en servent, disparaît.
- Une face de plus de 33 coins n'est pas fusionnée, car le résultat dépasserait 64 coins ; une couture reste au milieu.
- Après, les faces d'origine et leur reflet sont choisis.
- Un sommet que ces règles laissent sans face disparaît. Ceux qui ne servaient déjà à rien avant M restent.
- Refusé, sans rien changer : `la sélection traverse le miroir` (des sommets des deux côtés) ; `tout est dans le miroir`. L'outil reste ouvert : un autre axe peut convenir.

Pourquoi fusionner : sans cela, il resterait une couture au milieu de la face avant. K demande une seule face, et chanfreinerait chaque moitié avec un creux le long de la couture. Un contour à plat donne ainsi un contour entier, prêt à extruder.

La demi-pièce, dans l'ordre, à taper après **P** :

| Point | X | Y | Point | X | Y |
|---|---|---|---|---|---|
| 1 | `0` | `58,8` | 6 | `32,5` | `19,2` |
| 2 | `16,4` | `58,8` | 7 | `19,5` | `12,9` |
| 3 | `19,5` | `56,0` | 8 | `19,5` | `-56,0` |
| 4 | `19,5` | `32,5` | 9 | `16,4` | `-58,8` |
| 5 | `32,5` | `25,8` | 10 | `0` | `-58,8` |

Calcul fait sur ce contour : 10 points, 18 après la soudure, 16 après les deux sommets alignés, ceux de `PIECE.OBJ`.

## 6. Limites

Celles du rapport 17 §7, avec les mêmes messages et un refus en entier. Le compte est fait **avant** la fusion et la disparition des sommets : un résultat tout juste à la limite peut donc être refusé. La copie est refusée si elle dépasse 999,9 mm.

Pas à cette étape : souder deux formes qui se touchent, retourner une forme sans garder l'original, choisir un autre miroir que le zéro (il suffit de déplacer la forme d'abord), créer une couleur.

## 7. Changements aux rapports précédents

- Aide du bandeau avec une sélection : `flèches ou valeur  E extruder  K chanfrein  M miroir  T couleur  Ctrl+D  X  L`. G et A marchent toujours.
- Pendant T et M : mêmes règles que pour la boîte (rapport 17 §10), sauf le clic sur une couleur. Fermer la fenêtre abandonne l'outil, puis suit le rapport 19 §6.
- Comme pour l'extrusion, ce qui ne bouge pas reste à sa place à l'écran.

## 8. Dans le programme

| Banque | Libre | Ce qui s'ajoute |
|---|---|---|
| 1 | 931 mots | les touches, l'aide |
| 2 | 1 987 | copie, couleur, morceau, symétrie |
| 3 | 4 678 | la symétrie, si la banque 2 déborde |

Estimation : 1 500 mots. Les étapes 2 et 3 ont pris plus du double de la mienne ; dans ce cas la symétrie passe en banque 3. Ordre : L, Ctrl+D, T, M, avec une mesure après chacun.

## 9. Bancs

- Chaque outil sur boîte, cylindre, pièce, objet ouvert, une ou plusieurs faces ; sélection après ; `Ctrl+Z` et `Ctrl+Y`, l'étoile.
- Symétrie : les trois axes, des deux côtés ; soudure, cloison, fusion, coutures qui doivent rester ; volume fermé et double de la moitié ; tous les refus.
- La demi-pièce du §5, comparée à `PIECE.OBJ`.
- Limites, puis suites d'opérations au hasard contre un modèle.
- Les couleurs relues dans le fichier enregistré.

## 10. Réalisé

Essayé dans l'émulateur, noyau `0x0C02`, puis par Téo sur les vraies cartes le 27/12 ([fiche](fiche_essai_assembler.md)) : tout est bon. Image : [modele_assembler.png](../maquettes/modele_assembler.png).

| | Avant | Après | Libre |
|---|---|---|---|
| Banque 1 | 7 261 mots | 7 327 | 865 |
| Banque 2 | 6 205 | 7 911 | **281** |
| Banque 3 | 3 514 | 3 519 | **4 673** |
| Variables | 7 142 | 7 143 | 1 049, pile comprise ; la pile en a pris 161 au plus dans les parcours mesurés, sans M ni Ctrl+D |

- `assembler.c`, dans la banque 2 : environ 1 700 mots pour 1 500 estimés. La symétrie y tient ; l'étape 5b ira en banque 3.
- La demi-pièce de 10 points redonne la pièce : 64 sommets, 112 arêtes, 50 faces, fermé, cotes de `PIECE.OBJ` à 0,1 mm près.
- Tirage : pièce 60 images par seconde ; sphère de 240 faces 32 (un clic) et 27 (tout). Bureau complet avec cinq autres programmes : 30. Comme avant.

Essais, ECHECS : 0. `banc_assembler.py`, écrit d'après ce contrat sans lire le code : 569 cas. Bancs précédents repassés sur le même programme.

Défauts trouvés par ce banc et corrigés :

- M enlevait aussi les sommets sans face qui venaient du fichier.
- Depuis l'étape 2, un clic jusqu'à 8 pixels après le bout d'une arête la choisissait. Cette marge est celle des flèches (rapport 15 §3) ; `banc_editer.py` a un essai de plus pour ce cas.

## 11. Une septième couleur : peau

Demandée par Téo le 27/12, pour un personnage. Dans les fichiers : `usemtl peau`. T puis `7` (`è` sans Maj). Teinte : de (110, 75, 62) à (234, 199, 186).

- Un modeleur d'avant le 27/12 lit `peau` comme un nom inconnu : gris, avec l'avertissement habituel.
- Place : banque 1, 7 336 mots, **856 libres** ; banque 2, 7 918 mots, **274 libres** ; banque 3, 5 385 mots, **2 807 libres** ; variables 7 175, il reste 1 017 mots, pile comprise.
