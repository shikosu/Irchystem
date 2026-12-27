# 23. Le modeleur : tirer plus vite, et 384 sommets

**v0.1, 27/12/2026.** Étapes A et B du [rapport 22](22_plus_de_faces.md), acceptées par Téo le 27/12. Aucune touche ni aucun fichier ne change ; tout ce que disent les rapports 14 à 21 reste vrai, sauf les limites du §1.

## 1. Les limites

| | Avant | Maintenant |
|---|---|---|
| Sommets | 256 | **384** |
| Coins de faces, en tout | 1 024 | **1 280** |
| Faces | 256 | 256 |
| Niveaux d'annulation | 35 | 35 |

Les messages de refus sont les mêmes. Un `.OBJ` de plus de 256 sommets est refusé par un modeleur d'avant.

## 2. Images par seconde pendant un tirage

Émulateur, modeleur seul à l'écran, images réellement montrées.

| Objet | Un clic, avant | Un clic | Tout, avant | Tout |
|---|---|---|---|---|
| `PIECE.OBJ`, 50 faces | 29 | **59** | non mesuré | 60 |
| Personnage, 256 sommets, 172 faces | 17 | **44** | 14 | 29 |
| Sphère, 226 sommets, 240 faces | 15 | **58** | 13 | 36 |

La rotation reste à 60 sur ces objets et sur un objet de 288 sommets. Les « 27 à 32 » des rapports 16, 20 et 21 comptaient des pas de calcul, deux par image environ.

## 3. Ce qui change dans le programme

- `boite()` : une seule racine carrée, celle du sommet le plus loin, au lieu d'une par coin.
- `main()` : un tirage n'est calculé qu'une fois par image, avec la dernière position de la souris ; il est toujours fini avant un autre événement.
- `trier()` : les faces cachées d'un objet fermé sont écartées avant le tri. Tri par tranches de profondeur, exact dans chaque tranche.
- `face()` : jusqu'à 255 sommets, chacun part une seule fois vers la carte, qui en garde 256 ; le dernier sert de coin coloré. Au-delà, chaque face envoie ses coins, comme avant.
- `compte_aretes()` : les coins d'un même sommet sont chaînés. L'ancienne façon rangeait deux numéros de sommets dans un mot : 256 au plus.
- Annuler : la couleur est rangée avec le premier coin de la face. Un état prend 2 692 mots au lieu de 2 308 pour 384 sommets ; il en tient toujours trois par banque.
- Les variables propres aux banques 2 et 3 sont **au bout de leur banque de code** : 624 mots de variables gagnés. `charge()` met à zéro tout ce qui suit le code, sinon un second lancement y trouverait les restes du premier.

Le noyau lit et écrit alors un fichier dans un tampon placé en `0xC000`. C'est permis : il remet `BANK1` avant de toucher au tampon, et il charge déjà les programmes de cette façon.

| | Code | Libre |
|---|---|---|
| Banque 1 | 7 746 mots | 446 |
| Banque 2 | 7 918, plus 48 de variables | 226 |
| Banque 3 | 5 374, plus 576 de variables | 2 242 |
| Variables et pile | 7 833 | 359, dont 159 de pile au plus dans les parcours mesurés |

## 4. Essais

Émulateur, noyau `0x0D01`. Tous les bancs du modeleur, avec leurs cas de limite portés à 384 sommets et 1 280 coins : 4 319 cas, ECHECS : 0. En plus :

- Cinq `PIECE.OBJ` dans un objet : 320 sommets, 560 arêtes, 250 faces, fermé ; tourner, agrandir, tirer, annuler, enregistrer. La sixième est refusée : `trop de faces`.
- Contre la version d'avant, 24 vues par objet sur 284 160 pixels : 2 pixels différents au pire pour la pièce, 102 pour le personnage, 3 pour la sphère. Ce sont des faces à égalité de profondeur, tracées dans un autre ordre. Tout choisi : 228 au pire, sur les traits orange.
- Lancé sur une mémoire remplie de restes : résultats identiques.
- Essayé par Téo sur les vraies cartes le 27/12 ([fiche](fiche_essai_tirer.md)) : tout est bon.
