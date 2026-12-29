# 28. Le modeleur : 512 faces

**v1.0, 29/12/2026.** Contrat (§1 à 7) accepté par Téo avant le code : ses trois réponses sont les conseils du §7. Codé, essayé dans l'émulateur (§8), puis **par Téo sur les vraies cartes le 29/12/2026 : « tout est bon »** ([fiche](fiche_essai_512.md)). Suite des rapports [22](22_plus_de_faces.md), [23](23_tirer_plus_vite.md) et [24](24_traits_choisis.md). Aucun changement du noyau, de la carte graphique, de `cc` ni de `as`.

**Fini quand** le personnage réduit à environ 500 triangles s'ouvre dans le modeleur, se modifie, s'annule et s'enregistre, et que tous les bancs d'avant passent.

[M] mesuré dans l'émulateur, [C] calculé, [E] estimé.

## 1. Les limites

| | Aujourd'hui | Ce contrat | Plus tard, si besoin (§6) |
|---|---|---|---|
| Faces | 256 | **512** | 1 024 |
| Sommets | 384 | **512** | 1 024 |
| Coins de faces, en tout | 1 280 | **2 048** | 4 096 |
| Triangles des faces concaves | 256 | 256 | |
| Coins par face | 64 | 64 | 64 |

La première limite atteinte arrête l'objet. 2 048 coins font 512 faces à quatre coins, ou 512 triangles (1 536 coins). Une surface fermée faite seulement de triangles a deux fois plus de faces que de sommets, environ : 512 triangles n'ont donc besoin que d'environ 260 sommets.

`PERSO.OBJ` (3 999 triangles) et `ORIGINE.OBJ` restent refusés : ils se regardent dans VOIR.

## 2. Ce que Téo verra

- Mêmes touches, mêmes gestes, mêmes messages, mêmes fichiers `.OBJ`. Un objet de plus de 256 faces est refusé par un modeleur d'avant.
- **Un quatrième fichier à copier** : `MODELE.BK4`, avec `MODELE.IRX`, `.BK2` et `.BK3`. S'il manque ou vient d'une autre fabrication, le modeleur le dit au départ.
- **Annuler** : toujours 35 niveaux au plus, mais moins pour un gros objet (§4).

| Objet | Rotation | Tirer un sommet | Tirer tout |
|---|---|---|---|
| Aujourd'hui, 172 à 240 faces | 60 [M] | 42 à 48 [M] | 25 à 30 [M] |
| Même objet, après | 60, exigé | pas plus de 10 % en moins, exigé | pareil |
| 512 faces, fermé | 60 [M, prototype sans édition] | 20 à 25 [E] | 10 à 15 [E] |
| 512 faces, ouvert (un personnage) | environ 30 [C] | 15 à 25 [E] | 10 à 15 [E] |

En images par seconde. Un objet ouvert montre aussi ses faces de dos, d'où la moitié. Les vraies valeurs seront mesurées et écrites ici.

## 3. Où ranger

La banque de variables est pleine (7 835 mots sur 8 192, pile à part) et la banque 1 n'a plus que 146 mots. Les outils lisent surtout `S`, `C`, `FD` et `sel` : **ces quatre tableaux restent à leur place**, donc presque tout le code des outils aussi. Ce qui ne sert qu'à l'affichage part dans une nouvelle banque, avec le code qui s'en sert.

```
 avant                                   après
 variables  S C FD sel tampon fond       variables  S C FD sel tampon fond      (deux fois plus grands)
            FN FT FC T ordre prof
 banque 1   boucle, affichage, sélection banque 1   boucle, sélection, tirage, annuler
 banque 2   outils, assembler            banque 2   outils
 banque 3   fichiers, placer, traits     banque 3   fichiers, placer, assembler
                                         banque 4   affichage, normales, traits + FN FT FC T ordre prof
                                         données    la table des traits (2 048 mots)
 annuler    12 banques                   annuler    10 banques
```

Une banque de code peut contenir des tableaux que **son propre code** lit aussi vite que des variables ordinaires (12,2 cycles par tour de boucle dans les deux cas [M]). Les autres banques y passent par une fonction.

| | Aujourd'hui, libre | Après, libre [C, tailles relevées dans le programme actuel] |
|---|---|---|
| Variables, pile comprise | 357 | **357** : ce qui part paie ce qui grandit |
| Banque 1 | 146 | environ 2 200 |
| Banque 2 | 217 | environ 1 400 |
| Banque 3 | 539 | environ 800 |
| Banque 4 | | **environ 700** : la plus serrée |

Ces chiffres déplacent du code existant ; ils ne comptent pas le code nouveau : passages vers la banque 4, accès à `FC`, `FN`, `ordre` et `prof` depuis les autres banques, « annuler » à taille variable. Je l'estime entre 500 et 900 mots en tout. **Mes estimations ont souvent été trop basses** (la dernière, rapport 27 : 4 265 mots au lieu de 2 500 au plus). Si la banque 4 déborde, `choisit_ici()` (361 mots) retourne en banque 1.

## 4. Ce qui change dans le programme

| Bloc | Changement |
|---|---|
| `passage.s`, `relie.py` | la banque 4, et sa signature |
| `vars.h` | les tailles ; les tableaux d'affichage passent dans la banque 4 |
| `traits.c` | le numéro de la face voisine tient aujourd'hui sur 8 bits (255 au plus) : il passe à 10 |
| Annuler | chaque état ne prend que sa vraie taille, l'un derrière l'autre, au lieu d'une case fixe de 2 730 mots |
| Extruder | `interne()` relit toutes les faces choisies pour chaque arête : quatre fois plus long pour deux fois plus de faces. À récrire : une seconde au plus dans le pire cas |
| Boucles et morceaux de `tampon` | tous ceux qui supposent 256 ou 384 (liste dans l'étude « mémoire ») |

**Niveaux d'annulation** [C] : un état prend 3 mots par sommet, 1 par coin et 1 par face.

| Objet | Un état | Niveaux |
|---|---|---|
| Personnage actuel (256 sommets, 172 faces) | 1 630 mots | 35 |
| Plein, aux limites d'aujourd'hui | 2 692 | 29 |
| Plein, aux nouvelles limites | 4 100 | **18** |

## 5. L'ordre du travail

1. **Ranger sans agrandir** : quatre banques, limites d'aujourd'hui. L'image doit être la même pixel pour pixel, et les 50 groupes de bancs passer dans les deux modes. Une erreur se voit alors tout de suite, sans se mélanger à l'agrandissement.
2. **Agrandir** : 512, 512, 2 048, annuler à taille variable, `interne()`.
3. **Bancs nouveaux** : chaque limite, juste et dépassée d'un, avec chaque outil qui ajoute (extruder, chanfrein, copie, symétrie, insertion) ; voisines de numéro supérieur à 255 ; annuler jusqu'au bout avec des tailles mêlées ; traits comparés à un calcul fait sur le Mac ; pile ; vitesses du §2 ; quatrième fichier absent ou étranger.
4. **Essai de Téo sur les cartes**, avec une fiche et trois objets : la pièce, le personnage actuel, le personnage d'environ 500 triangles.

## 6. Pourquoi pas 1 024 tout de suite

| | 512 | 1 024 |
|---|---|---|
| `S`, `C`, `FD`, `sel` | restent des variables ordinaires | `C` et `tampon` n'y tiennent plus : une centaine d'accès à récrire dans les outils |
| Code nouveau [E] | 500 à 900 mots | 1 500 à 2 500 mots de plus |
| Rotation, objet ouvert [C] | environ 30 | environ 15 ; il faut ranger les faces dans la carte graphique pour retrouver 30 |
| Annuler, objet plein | 18 niveaux | 8 niveaux, ou une autre méthode à écrire |
| Risque | moyen : surtout du déplacement | élevé : presque tous les outils changent |

La banque 4, l'annulation à taille variable et les voisines sur 10 bits servent aussi à 1 024 : ce travail ne sera pas perdu.

**À savoir avant de décider** : le personnage réduit automatiquement à 499 triangles garde 87 % de la silhouette de l'original, contre 79 % à 250 ; il en faut 4 000 pour voir les yeux ([M], étude « ruses »). 512 faces donnent donc de la place pour **dessiner** plus de détails, pas une copie fidèle de l'original.

## 7. Questions pour Téo

1. **512 d'abord**, puis 1 024 seulement si 512 te bloque vraiment ? *Conseil : oui.*
2. **Annuler** : accepter 18 niveaux au lieu de 35 quand l'objet est plein ? *Conseil : oui, un objet moyen garde ses 35.*
3. **Pendant qu'on tire un gros objet** : garder l'image complète, même à 10 ou 15 images par seconde, ou cacher les traits noirs le temps du geste pour aller plus vite ? *Conseil : garder l'image complète, mesurer, et n'en reparler que si l'essai sur les cartes te gêne.*

## 8. Réalisé

Limites du §1 tenues : 512 faces, 512 sommets, 2 048 coins.

| Fichier de `apps/modele/` | Rôle |
|---|---|
| `banque4.c` | la quatrième banque : elle réunit les fichiers ci-dessous |
| `affiche.c` | trier, dessiner, choisir au clic (vient de `modele.c` et `edition.c`) |
| `faces.c` | normales et triangles (vient de `objet.c`) |
| `traits.c` | les marques des traits, maintenant dans une banque de données à part |
| `vue.c` | de l'objet à l'écran ; une copie en banque 1, une en banque 4 |
| `ajouts.c` | ajouter des sommets et des faces ; une copie en banque 2, une en banque 3 |

**Place**, en mots

| | Code | Libre |
|---|---|---|
| Banque 1 | 6 010 | 2 182 |
| Banque 2 | 6 647 | 1 497 |
| Banque 3 | 7 378 | **238** |
| Banque 4 | 3 515, plus 4 256 de tableaux et de variables | 421 |
| Variables | 7 835 | 357, dont 208 jamais touchés par la pile dans les parcours mesurés |

Le code a grandi de 1 780 mots en tout, copies et passages compris. J'avais estimé 500 à 900 : encore trop bas. La banque 3 est la plus serrée, et non la 4.

**Vitesses** (émulateur, images par seconde)

| Objet | Rotation | Tirer un clic | Tirer tout |
|---|---|---|---|
| `PIECE.OBJ`, 50 faces | 60 | 59 | 59 |
| Personnage actuel, 172 faces | 60 | 41 | 28 |
| Sphère, 256 faces | 60 | 44 | 31 |
| Sphère fermée, 512 faces | **49** | 26 | 16 |
| Personnage réduit, 499 triangles, ouvert | 30 | 20 | 16 |

Les trois premiers objets vont aussi vite qu'avant, à deux images près (44 au lieu de 46 pour un clic sur la sphère). Le §2 annonçait 60 pour l'objet fermé de 512 faces, d'après un prototype sans édition : la vraie valeur est 49.

**Trois choses ajoutées au contrat**
- Au-delà de 255 sommets, chaque sommet n'est envoyé à la carte graphique que la première fois qu'une face s'en sert, et non à chaque face : 46 → 49 images par seconde sur la sphère.
- Ctrl+Z et Ctrl+Y refont toujours la table des voisines. Avant, ils ne la refaisaient que si le nombre de sommets, de faces ou de coins changeait ; or une demi-boîte passée au miroir garde ses nombres avec d'autres faces.
- L'essai `tests/banques2` ne marchait plus depuis la troisième banque ([rapport 19](19_modeleur_garder.md)) : ses relais étaient trop loin du passage. Réparé. Le modeleur n'était pas touché : `relie.py` vérifie ce point.

**Annuler** : un état prend 3 mots de plus que ne le dit le §4. Mesuré : 19 niveaux sur une sphère de 512 faces, 23 à 28 sur des objets qui changent de taille, 35 sur les petits.

**Extruder** : 0,13 s pour 180 faces d'un coup. Le cas le plus lent, 80 faces sur une même arête, prend 1,4 s : le « une seconde au plus » du §4 n'est pas tenu pour ce cas-là.

**Bancs**, 0 échec
- Étape 1 : image identique au pixel près sur 104 vues de quatre objets, et de nouveau après l'étape 2.
- Les 50 groupes d'avant dans les deux modes, avec leurs cas de limite portés aux nouvelles valeurs, et les 377 cas des traits.
- `tests/modele/banc_512.py`, nouveau, 90 cas : traits, annuler relu mot pour mot, outils, extruder, miroir, pile.
- Huit fautes volontaires, toutes vues. L'une a d'abord échappé ; le banc a reçu un objet de plus.
