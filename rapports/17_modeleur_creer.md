# 17. Le modeleur, étape 3 : créer

**v0.2, 26/12/2026**, accepté par Téo. Suite du [rapport 15](15_modeleur_editer.md). Contrat, écrit avant le code. Tout ce que disent les rapports 14 et 15 reste vrai, sauf ce qui est au §9.

Choix de Téo (26/12) : contour dessiné à plat, un clic par point sur la grille ; extruder comme Blender ; chanfrein du tour d'une face entière à 45°, largeur tapée ; boîte et cylindre à facettes.

**Fini quand** la pièce de référence est refaite sans fichier : contour de 16 points, extrusion de 14 mm, chanfrein de 4 mm devant, puis derrière. Résultat : 64 sommets, 112 arêtes, 50 faces, volume fermé, cotes de `PIECE.OBJ` à 0,1 mm près.

## 1. Les touches

| Touche | Action | Il faut |
|---|---|---|
| **N** | nouveau : objet vide, nommé `SANS NOM` | |
| **B** | boîte | |
| **C** | cylindre à facettes | |
| **P** | contour, point par point | |
| **E** | extruder | une ou plusieurs faces choisies |
| **K** | chanfrein | une seule face choisie |
| **X** ou Suppr | supprimer | une sélection |

Quand il manque la sélection, le bandeau le dit et rien ne change. Chaque opération est **un seul niveau** de `Ctrl+Z`. Une forme nouvelle s'ajoute à l'objet présent, sans se souder à lui, en gris, et devient la sélection : on la place avec les flèches de l'étape 2.

## 2. Taper des cotes

B, C et K ouvrent une ligne de saisie dans le bandeau, déjà remplie :

```
Boîte      X 20,0   Y 20,0   Z 20,0 mm
Cylindre   côtés 16   rayon 10,0   hauteur 20,0 mm
Chanfrein  largeur 1,0 mm
```

- Taper remplace la valeur active. **Tab** passe à la suivante, **Entrée** valide, **Échap** abandonne.
- Limites : côtés de 3 à 64 ; cotes de 0,1 à 999,9 mm.
- La boîte et le cylindre sont centrés sur l'origine ; l'axe du cylindre est Z (vers nous).

## 3. Dessiner un contour (P)

- La vue passe de face et à plat (plan XY, z = 0). L'objet présent reste visible. Molette et bouton du milieu marchent ; la rotation est arrêtée.
- **Clic gauche** : un point, sur la grille (G la change). Le bandeau donne la position du pointeur en mm et le nombre de points. Un trait suit le pointeur.
- **Point exact** : taper `16,4` Tab `58,8` Entrée pose le point X, Y. Il le faut pour des cotes que la grille de 1 mm n'a pas.
- **Retour arrière** enlève le dernier point. **Échap** abandonne tout.
- **Fermer** : cliquer sur le premier point (à 6 pixels près, ou là où la grille y ramène), ou Entrée sans rien taper. De 3 à 64 points.
- Refusé, avec un message : un point déjà posé, un trait qui en coupe un autre.
- Le résultat est **une face**, tournée vers nous quel que soit le sens du dessin, et choisie. On peut l'extruder tout de suite.

## 4. Extruder (E)

- Une seule flèche apparaît, **jaune**, le long de la direction de la face (la moyenne s'il y en a plusieurs). On la tire, par pas de la grille, ou on tape la valeur puis Entrée. Échap abandonne. Une valeur négative creuse.
- Les faces choisies avancent, et chaque arête du bord de la sélection donne une face de côté. Plusieurs faces qui se touchent avancent ensemble, sans cloison entre elles.
- Une face **isolée** (un contour) laisse une copie d'elle-même au départ, tournée de l'autre côté : le volume est fermé.
- À zéro, rien n'est créé. Après, les faces avancées restent choisies.

## 5. Chanfrein (K)

```
      face choisie                 après, largeur d
   ┌───────────────┐                 ┌───────────┐       contour rentré de d
   │               │                ╱             ╲      une face à 45° par arête
   │               │               │               │     les anciens coins, descendus de d
```

- Le contour rentré est parallèle à l'ancien, coins rentrants compris. La face reste dans son plan ; ses anciens coins reculent de d le long de l'arête qui part vers l'arrière.
- Refusé, sans rien changer : une largeur qui retourne une arête du contour ou le fait se couper ; une profondeur qui atteint le bout d'une arête de côté ; un coin d'où ne part pas **exactement une** autre arête ; des côtés qui ne sont pas perpendiculaires à la face (à 1° près).

## 6. Supprimer (X)

- Si des faces entières sont choisies : elles disparaissent. Sinon : toutes les faces qui touchent un sommet choisi.
- Les sommets qui ne servent plus disparaissent aussi. Le volume devient « ouvert » ; l'objet peut devenir vide.

## 7. Limites

384 sommets, 256 faces, 1 280 coins (256, 256 et 1 024 avant le [rapport 23](23_tirer_plus_vite.md)), 64 coins par face, 999,9 mm. Une opération qui les dépasse est refusée **en entier** : `trop de sommets`, `trop de faces`, `trop de coins`, `au-delà de 999,9 mm`.

Pas à cette étape : percer un trou, chanfreiner une arête seule, souder deux formes, dessiner sur une face penchée.

**Rien n'est encore enregistré** : c'est l'étape 4.

## 8. Dans le programme

- Outils dans la banque 2 (6 012 mots libres), estimés à **3 000 mots** avant de coder. L'estimation de l'étape 2 était deux fois et demie trop basse : à mesurer après chaque outil.
- Ordre : boîte et cylindre, puis extruder, chanfrein, supprimer, contour. Un banc par outil avant de passer au suivant.
- Tableaux de travail dans `tampon` (1 024 mots) : il ne reste que 1 413 mots pour les variables et la pile.

## 9. Changements aux rapports 14 et 15

- Le programme démarre toujours sur la liste ; N, B, C et P y marchent aussi, et commencent un objet vide.
- L'objet peut être vide ; O garde son sens.
- Pendant une saisie, un contour ou une extrusion, les autres touches d'édition sont sans effet.

## 10. Précisions (v0.2), pour le code et pour le banc

**Le bandeau.** Ligne 1 : l'outil et ses valeurs, comme ci-dessous ; la valeur active est suivie de `_`. Ligne 2 : l'aide, ou le message d'un refus, qui s'efface à la touche ou au clic suivant.

```
Boîte   X 20,0_   Y 20,0   Z 20,0 mm
Cylindre   côtés 16_   rayon 10,0   hauteur 20,0 mm
Chanfrein   largeur 1,0_ mm
Extruder   +0,0 mm   grille 1 mm              (+3,0 pendant le tirage ; la saisie, « 14_ », quand on tape)
Contour   3 points   X 12,0   Y 5,0 mm   grille 1 mm      (la position du pointeur ; la saisie quand on tape)
```

**Valeurs de départ** : celles ci-dessus, à chaque fois. Après Entrée, une valeur hors limites garde la saisie ouverte.

Un objet sans face est « vide » dans le bandeau, au lieu de « fermé » ou « ouvert ».

**Messages** : `choisis d'abord une face` (E) ; `choisis une seule face` (K) ; `choisis d'abord quelque chose` (X) ; `tout l'objet est choisi` (E sans bord) ; `de 3 à 64 côtés` ; `de 0,1 à 999,9 mm` ; `point déjà posé` ; `ce trait en coupe un autre` ; `il faut au moins 3 points` ; `64 points au plus` ; `largeur trop grande` (en largeur comme en profondeur) ; `ce chanfrein n'est pas possible ici` (arêtes de côté absentes, multiples ou penchées) ; `faces de directions contraires` (E) ; et ceux du §7.

**Géométrie**
- Boîte : de −X/2 à X/2, etc. 8 sommets, 6 faces. Si la cote a un nombre impair de dixièmes, le dixième en trop est du côté positif.
- Cylindre à n côtés : coins à 360°·i/n depuis +X, arrondis à 0,1 mm (à 0,1 mm près) ; 2 n sommets, n + 2 faces.
- Extrusion : déplacement = valeur × direction (longueur 1), arrondi à 0,1 mm sur chaque axe. La valeur va dans le sens de la face ; pour un contour, vers nous.
- Chaque forme et chaque résultat a ses faces dans le sens du rapport 14 (vues de dehors, sens direct), même après l'extrusion négative d'un contour.

**Les modes**
- La flèche jaune (`0xE600`, 60 pixels de long quand elle est dans le plan de l'écran, comme les autres) se prend comme celles du rapport 15. Relâcher ailleurs qu'à zéro termine l'extrusion ; à zéro, on reste dans E. Les flèches X, Y et Z reviennent ensuite, sur les faces avancées.
- Boîte, cylindre, chanfrein : les clics gauches sont ignorés. Le bouton droit, le milieu et la molette bougent la vue, sauf la rotation pendant P.
- Contour : à la fin ou à l'abandon, la vue d'avant revient (angle, place, zoom). Le premier point posé est un carré vert, les autres des carrés oranges ; traits noirs ; le trait vers le pointeur est gris.
- Pour l'extrusion, le chanfrein et la suppression, le reste de l'objet ne bouge pas à l'écran (rapport 15 §3). Une forme créée dans un objet vide donne la vue de départ (D).
- Objet vide : la vue de départ montre 60 mm du milieu au rayon de 200 pixels.

**Sélection après** : boîte, cylindre, contour : la forme nouvelle ; extrusion et chanfrein : les faces avancées, la face rentrée ; suppression, N : rien. `Ctrl+Z` et `Ctrl+Y` vident la sélection quand ils changent le nombre de sommets ou de faces.

**N** : un niveau d'annulation aussi, sauf si l'objet est déjà vide ; le nom reste `SANS NOM` si on annule. Depuis la liste sans objet ouvert, rien à annuler avant.

## 11. Réalisé

![Le contour de 16 points, puis la pièce extrudée et chanfreinée](../maquettes/modele_creer.png)

Essayé dans l'émulateur, noyau `0x0C02`, puis par Téo sur les vraies cartes le 26/12 ([fiche](fiche_essai_creer.md)) : tout est bon, après la correction du §12.

**La pièce de référence** est refaite sans fichier (N, contour, E 14, K 4 devant, K 4 derrière) : 64 sommets, 112 arêtes, 50 faces, fermée, aucun écart avec `PIECE.OBJ` à 0,1 mm près.

| | Avant | Après | Libre |
|---|---|---|---|
| Banque 1 | 6 222 mots | 7 092 | 1 100 |
| Banque 2 | 2 180 | 8 069 | **123** |
| Les deux | 8 402 | 15 161 | 1 223 |

**L'étape a pris 6 759 mots, pour 3 000 estimés.** L'étape 4 (enregistrer) n'entre pas dans la banque 2 telle quelle : la place est à trouver avant de la coder.

| Fichier de `apps/modele/` | Contenu | Banque |
|---|---|---|
| `outils.c` | boîte, cylindre, extruder, chanfrein, supprimer, la saisie des cotes | 2 |
| `contour.c` | le contour point par point ; les croisements, qui servent aussi au chanfrein | 2 |
| `edition.c`, `modele.c`, `objet.c` | la flèche jaune, les touches, le bandeau, l'objet vide | 1 |

Essais, ECHECS : 0. `banc_creer.py` (écrit d'après ce contrat, sans lire le code) : 439 cas, dont des suites d'opérations au hasard. Bancs précédents : 208, 287, `banc_piece.py`, 5. Tirage : pièce 60 images par seconde, sphère de 240 faces de 27 à 31.

Pendant l'extrusion, une face vue presque de face n'a pas de flèche jaune (moins de 15 pixels, rapport 15 §3) : taper la valeur, ou tourner un peu la vue.

## 12. Objet ouvert : l'intérieur se voit

Défaut vu par Téo sur ses cartes : après la suppression d'une face, d'autres faces disparaissaient. Le programme ne dessinait jamais une face vue de dos. C'est juste pour un volume fermé, où une autre face la cache toujours, mais faux dès qu'il y a un trou.

- **Volume fermé** : rien ne change.
- **Objet ouvert, en opaque** : les faces vues de dos sont dessinées, plus sombres. Un clic les choisit, comme les autres, dans les trois rendus.
- **Tri** : une face de devant passe d'après son coin le plus proche, une face de dos d'après son coin le plus **loin**. Une face de dos est ainsi toujours dessinée avant une face de devant qui la cache.

Reste une limite du peintre : une face de dos qui en cache une autre, plus loin, peut être mal classée. Calcul contre un tampon Z, une ou deux faces retirées au hasard, vues fausses sur 250 : cube 0, cylindre 0, pièce 13, deux cubes 19, cube et cylindre 8. Avec l'ancien tri, la pièce en avait 211.

Banc : `banc_ouvert.py`.
