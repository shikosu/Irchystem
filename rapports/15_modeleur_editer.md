# Rapport 15 : le modeleur, étape 2 « Choisir et déplacer »

> Contrat. Statut : **v0.1 — 26/12/2026**, d'après les choix de Téo du même jour (§1). Complète le [rapport 14](14_modeleur_voir.md), qui reste valable sauf ce qui est dit ici.
> Fini quand : on déforme un cube, puis on revient en arrière, sur les vraies cartes. Rien n'est enregistré sur la microSD avant l'étape 4 : ouvrir un autre objet ou fermer perd les changements.

## 1. Les choix de Téo (26/12)

| # | Choix |
|---|---|
| E1 | sélection automatique : sommet, sinon arête, sinon face |
| E2 | trois flèches de couleur à tirer ; valeur tapée au clavier |
| E3 | grille de 1 mm au départ |
| E4 | une face tordue reste une seule face |

## 2. Choisir

La sélection est un ensemble de **sommets**. Une arête est choisie si ses deux bouts le sont, une face si tous ses coins le sont.

**Clic gauche dans la vue** (à l'appui), si ce n'est pas sur une flèche (§3). Est pris, dans cet ordre :
1. le sommet le plus proche du pointeur, à **6 pixels** au plus ;
2. sinon l'arête la plus proche, à **5 pixels** au plus ;
3. sinon la face sous le pointeur ;
4. sinon rien.

En opaque, seul ce qui se voit compte : un sommet ou une arête d'une face vue, et pas cachée par une autre face sous le pointeur. En transparent et en fil de fer, tous les sommets et toutes les arêtes comptent ; la face est la plus proche de nous parmi celles qui nous regardent.

| Geste | Effet |
|---|---|
| clic | remplace la sélection ; dans le vide, la vide |
| Maj + clic | ajoute ; si tous ces sommets étaient déjà choisis, les enlève ; dans le vide, rien |
| A | tout choisir ; si tout l'était, ne plus rien choisir |
| Échap | dans l'ordre : abandonne le geste en cours, la valeur tapée, l'axe actif, la sélection |

**Affichage** : un carré orange `0xFA00` de 5 × 5 sur chaque sommet choisi (même caché) ; arête choisie en `0xFA00` ; face choisie remplie en `0xFDEC`, sans ombrage (en fil de fer, seulement ses arêtes).

Bandeau, ligne 1, quand il y a une sélection : `4 sommets choisis   centre 0,0  10,0  0,0 mm   grille 1 mm`. Le centre est le milieu de la boîte de la sélection (x, y, z ; au 1/10 de mm, arrondi vers le bas). Un seul : `1 sommet choisi`. La ligne 2 donne l'aide de l'édition.

## 3. Déplacer

**Les flèches** partent du centre de la sélection, quand il est dans la vue : X rouge `0xF800`, Y verte `0x0560`, Z bleue `0x001F`, dans le sens positif du fichier. Une flèche a la longueur de son axe vu à l'écran : 60 pixels s'il est dans le plan de l'écran, moins s'il est penché. En dessous de 15 pixels, elle n'est ni dessinée, ni à prendre. Elle finit par un carré de 7 × 7 (11 × 11 si l'axe est actif).

| Geste | Effet |
|---|---|
| tirer une flèche (à 5 pixels du trait ou moins, de 10 pixels après le départ à 8 après le bout) | la sélection se déplace sur cet axe, en suivant le pointeur. Le **déplacement** est un multiple du pas de grille |
| clic sur une flèche | l'axe devient actif |
| axe actif : chiffres, `.` ou `,`, `-` en premier, Retour arrière | tapent une valeur en mm (3 chiffres et 1 décimale au plus). `1 2 3` et `-` ne changent alors ni le rendu ni le zoom |
| Entrée | déplace de cette valeur exacte, sans grille ; l'axe reste actif |
| G | pas de grille suivant : 0,1 → 0,5 → 1 → 5 → 10 → 0,1 mm |

- Un axe reste actif après un tirage, jusqu'à Échap ou un nouveau choix.
- Bandeau : pendant un tirage, `X : +3,0 mm` s'ajoute à la ligne 1 ; pendant la frappe, `X : 12,5_ mm` ; axe actif sans frappe, `X : _ mm`. La ligne est coupée à 78 caractères.
- Un sommet ne sort jamais de ± 999,9 mm : à la souris, le déplacement s'arrête au bord ; au clavier, il est refusé (`au-delà de 999,9 mm`, à la place de l'aide de la ligne 2, jusqu'à la touche suivante).
- Pendant un tirage, le reste de l'objet **ne bouge pas à l'écran** (à 2 pixels près), même quand sa boîte change (tant que P reste entre 5 et 800 pixels, dx et dy entre −900 et 900). Le centre de rotation, lui, suit la boîte. Le pourcentage de zoom change donc en même temps que la taille de l'objet ; un cran de zoom va au niveau voisin de la table du rapport 14 §4.
- Pendant un tirage, seule la touche Échap agit : tout revient comme avant le tirage.
- D remet la vue de départ, cadrée sur l'objet tel qu'il est maintenant.

**Une face tordue** (coins pas dans un même plan) reste une face : dessinée en triangles, d'une seule teinte, celle de sa direction moyenne.

## 4. Annuler

`Ctrl+Z` annule le dernier déplacement (un tirage entier, ou une valeur), `Ctrl+Y` le refait. Au moins **38** niveaux (40 avant le [rapport 16](16_deux_banques_de_code.md)), gardés dans les banques de SDRAM du programme. La sélection et l'angle de la vue ne changent pas. Un nouveau déplacement efface ce qui pouvait être refait. Un tirage revenu à zéro ne compte pas.

Quand l'objet diffère du fichier par au moins un déplacement, une étoile suit son nom dans le bandeau : `CUBE.OBJ *`.

## 5. Changements au rapport 14

- Le bouton gauche ne fait plus « rien » (§4 du rapport 14).
- Le noyau `0x0C01` est nécessaire (événement `MOLETTE`).
- Les faces concaves de 4 coins ne comptent plus dans la limite de 256 triangles.

## 6. Réalisé (26/12), dans l'émulateur

`apps/modele/edition.c` : sélection, flèches, annuler. `MODELE.IRX` : **7 837 mots de code sur 8 192**, 6 728 de variables.

| Tirage, images appliquées par seconde | une face, ou un sommet | tout l'objet |
|---|---|---|
| Pièce (64 sommets) | 60 | 60 |
| Sphère (226 sommets, 240 faces) | 26 | 20 |

- Seules les faces dont une partie des coins bouge sont recalculées (direction, triangles).
- (Chiffres d'avant le découpage en deux banques, rapport 16.) Annuler : 42 états en rond, trois par banque de SDRAM, 2 308 mots chacun.
- Bancs : `tests/modele/banc_editer.py`, écrit d'après ce contrat sans lire le code (287 cas, dont une suite au hasard de 50 opérations) ; `banc_modele.py` (208) et `banc_piece.py`. ECHECS : 0, avec le noyau `0x0C01`.
- Limite : au-delà de 256 triangles de faces concaves de plus de 4 coins, une face qui **devient** concave est mal remplie ; ses arêtes restent justes.

## 7. La place pour les étapes 3 et 4

Il reste 355 mots. L'estimation faite avant l'étape 2 (1 100 mots) était fausse : elle en a pris environ 2 700. Une estimation refaite sur cette base donne 3 000 à 4 000 mots pour les étapes 3 et 4. **Il faut une deuxième banque de code, ou un deuxième programme.**

| Solution | Pour | Contre |
|---|---|---|
| **A. 2e banque de code** : une fonction de quelques mots dans la RAM du noyau change `BANK1`, appelle, puis la remet | 8 192 mots de plus ; tout reste dans un programme et une fenêtre ; sert ensuite aux autres programmes (le Terminal est à 7 901 mots) | noyau, `cc` ou `as`, et chargement des `.IRX` à étendre ; noyau à réessayer sur les cartes |
| B. Deux programmes, qui se passent l'objet par un fichier | aucun changement du noyau | on quitte la fenêtre pour changer d'outil ; code en double ; annulation perdue au passage |
| C. Réduire : textes rangés à deux caractères par mot, options enlevées | aucun changement du noyau | gagne quelques centaines de mots, pas 3 000 |

**Choix de Téo (26/12) : A.** Le [rapport 16](16_deux_banques_de_code.md) montre qu'on peut le faire sans changer le noyau, `cc` ni `as` : les « contre » de A ci-dessus ne valent plus. Essayé sur les cartes, puis le modeleur a été découpé.
