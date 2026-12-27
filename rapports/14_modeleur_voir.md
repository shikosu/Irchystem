# Rapport 14 : le modeleur, étape 1 « Voir »

> Contrat. Statut : **v0.1 — 26/12/2026, essayé sur les vraies cartes le même jour : tout est bon**. Écrit d'après les choix de Téo du même jour (§1). Plan général : [rapport 12](12_modeleur_3d.md).
> But : `MODELE.IRX` ouvre un objet `.OBJ` de la microSD et le montre ; on tourne, déplace et zoome à la souris. Il **n'écrit aucun fichier**.
> Fini quand : la pièce de référence s'ouvre depuis la microSD et se tourne à la souris, sur les vraies cartes.

## 1. Les choix de Téo (26/12)

| # | Choix |
|---|---|
| V1 | format de travail : `.OBJ` directement, en mm avec une décimale ; pas de format maison |
| V2 | bouton **droit** : tourner ; bouton du **milieu**, ou **Maj + droit** : déplacer ; le gauche est réservé à l'édition (étape 2) ; molette, + et − : zoom |
| V3 | la liste des `.OBJ` du dossier courant dans la fenêtre (touche O, ou lancement sans nom) ; `modele piece.obj` dans le Terminal |

## 2. Le fichier `.OBJ`

Texte, une instruction par ligne (LF ou CR LF), mots séparés par des espaces ou des tabulations. 1 unité = **1 mm**.

| Ligne | Effet |
|---|---|
| `v x y z` | un sommet. Nombres décimaux, **arrondis au 1/10 de mm** (0,05 s'éloigne de zéro). Ce qui suit z est ignoré |
| `f a b c …` | une face, de 3 à 64 coins. Numéros à partir de 1 ; négatif : en partant du dernier sommet lu (−1). `a/t/n` : ce qui suit `/` est ignoré. Coins dans le sens inverse des aiguilles d'une montre, vus de dehors |
| `usemtl nom` | couleur des faces suivantes : `vert` (aussi celle d'avant tout `usemtl`), `gris`, `rouge`, `bleu`, `jaune`, `orange`, `peau`. Majuscules acceptées ; la suite à partir d'un point est ignorée ; nom inconnu : `gris` |
| autre chose | ignorée (`#`, `o`, `g`, `s`, `vn`, `vt`, `mtllib`, `l`, ligne vide) |

Une face peut être **concave** (découpée en triangles par la méthode des oreilles). Elle doit être plane et ne pas se couper.

| Limite | Valeur | Message |
|---|---|---|
| Sommets | 384 (256 avant le [rapport 23](23_tirer_plus_vite.md)) | `trop de sommets` |
| Faces | 256 | `trop de faces` |
| Coins de faces, en tout | 1 280 (1 024 avant) | `trop de coins` |
| Coins d'une face | 3 à 64 | `une face a de 3 à 64 coins` |
| Triangles des faces concaves | 256 | `trop de faces concaves` |
| Coordonnée | ± 999,9 mm | `au-delà de 999,9 mm` |
| Numéro de sommet inconnu | | `sommet inconnu` |
| Nombre illisible (`1e-5` compris) | | `nombre attendu` |
| Pas de face | | `aucune face` |

Le message est `NOM ligne N : message` ; sans numéro de ligne pour les messages qui valent pour tout le fichier : `NOM : aucune face`, `NOM : introuvable`, `NOM : la carte ne se lit pas`. Après un refus, plus aucun objet n'est ouvert et la liste s'affiche.

## 3. La fenêtre

Zone utile de 640 × 480 : la vue (lignes 0 à 443, fond `0xE73C`), puis un bandeau gris de deux lignes de texte (444 à 479). Titre de la fenêtre : `Modele`, puis `Modele - NOM`.

- Bandeau, ligne 1 : `NOM   64 sommets  112 arêtes  50 faces  fermé   100 %`. `fermé` si chaque arête sert à deux faces exactement, dans des sens contraires ; sinon `ouvert`. Le pourcentage est le zoom. Pendant la rotation seule, les images par seconde s'ajoutent.
- Bandeau, ligne 2 : l'aide des touches.
- La carte graphique doit connaître `LINE_V` ; sinon la fenêtre le dit et attend qu'on la ferme.

**La vue** est sans perspective. Avec *c* le milieu de la boîte de l'objet, *R* la distance du sommet le plus loin de *c*, *a* le cap et *b* le site (256 pas par tour), *P* le rayon en pixels, un sommet (x, y, z), compté depuis *c*, se dessine en (X, Y) :

```
x1 = x·cos a + z·sin a          z1 = z·cos a − x·sin a
y2 = y·cos b − z1·sin b
X  = 320 + dx + x1·P/R          Y  = 222 + dy − y2·P/R          (à 2 pixels près)
```

Vue de départ, reprise à chaque ouverture d'un objet : a = 236, b = 12, dx = dy = 0, P = 200. Le rendu, lui, reste.

| Rendu | Touche (avec ou sans Maj) | Image |
|---|---|---|
| opaque | 1 | faces vues seulement, du fond vers l'avant (peintre, rapport 12 §4), arêtes noires de ces faces ; objet ouvert : l'intérieur aussi ([rapport 17](17_modeleur_creer.md) §12) |
| transparent | 2 | toutes les faces, mélangées à 50 %, puis toutes les arêtes en noir |
| fil de fer | 3 | toutes les arêtes en noir, aucune face |

Une face est d'autant plus claire qu'elle regarde vers nous.

## 4. Les gestes

| Geste | Effet |
|---|---|
| glisser, bouton droit | 2 pixels = 1 pas : vers la droite, a augmente ; vers le bas, b augmente. b reste entre −64 et 64 |
| glisser, bouton du milieu ; ou Maj tenue au moment d'appuyer sur le droit | dx, dy suivent la souris au pixel près, entre −900 et 900 |
| molette, + (ou =) et − | vers l'avant, ou + : zoom avant ; un cran = un niveau de zoom. Niveaux : P = 200·2^(n/4), n de −8 (25 %) à 8 (400 %) ; dx et dy changent dans le même rapport (toujours entre −900 et 900) : le centre de la vue ne bouge pas |
| flèches | a ou b de ± 8 pas : → augmente a, ↓ augmente b |
| Espace | rotation seule (a augmente d'un pas par image) ; Espace ou un geste de rotation l'arrête |
| D, ou Origine | vue de départ |
| O | la liste |
| bouton gauche dans la vue | rien (étape 2) |

La molette est l'événement `MOLETTE` du rapport 13. Depuis l'étape 2, le programme demande le noyau `0x0C01` ou plus récent ; avec un plus ancien, il l'écrit dans le Terminal et finit (code 1).

Rien n'est redessiné tant que rien ne change : le programme ne prend alors ni processeur ni carte graphique.

## 5. La liste

Les 60 premiers noms par ordre alphabétique, en 3 colonnes de 20 : `Objets de /DOSSIER` en haut, le choix en vidéo inverse. Un clic sur un nom l'ouvre. Flèches, puis Entrée : pareil. Échap ou O : retour à l'objet, s'il y en a un d'ouvert. Aucun `.OBJ` : `aucun .OBJ ici`. Pas de changement de dossier (`cd` dans le Terminal avant de lancer).

Position : le nom *i* commence en x = 8 + 208·(i / 20), y = 32 + 20·(i mod 20) ; la zone à cliquer fait 208 × 20 et commence en x = 208·(i / 20), y = 30 + 20·(i mod 20). ↑ et ↓ : le nom d'avant ou d'après ; ← et → : la colonne d'à côté ; sans effet s'il n'y a pas de nom là. La liste s'ouvre toujours sur le premier nom.

Dans la ligne de commande, `modele piece` vaut `modele PIECE.OBJ` : l'extension est ajoutée s'il n'y a pas de point.

## 6. Ce qui vient avec

`PIECE.OBJ`, la pièce de référence (64 sommets, 112 arêtes, 50 faces, fermé), et `CUBE.OBJ`, un cube de 20 mm (8, 12, 6). Le prototype de l'étape 0 portait déjà le nom `MODELE.IRX` : celui-ci le remplace sur la microSD.

## 7. Réalisé (26/12), dans l'émulateur

`apps/modele/` : `modele.c` (fenêtre, vue, gestes), `objet.c` (lecture et préparation), `calcul.c` (32 bits), `objets.py` (les deux objets), `faire.sh` → `build/modele/`. `MODELE.IRX` : **5 151 mots de code sur 8 192**, 6 402 de variables ; au moins 1 358 mots de pile jamais touchés dans l'essai de la sphère.

| Mesure | Pièce (50 faces) | Sphère (240 faces, 928 coins) |
|---|---|---|
| Ouverture | 0,1 s | 1,15 s |
| Opaque, seule à l'écran | 60 images/s | 60 |
| Transparent | 60 | 48 |
| Fil de fer | | 60 |
| Opaque, avec les cinq programmes du démarrage | 30 | |

Pendant l'ouverture, tout le bureau attend.

**Tri des faces.** Le prototype triait par la moyenne des coins. Contre un tampon Z calculé sur le Mac, cette clé se trompe sur la pièce dans 50 vues sur 544 (au pire 174 pixels sur 26 016). Trier par le coin **le plus proche** de nous : 0 sur 544, et 0 aussi sur quatre prismes concaves (L, L long, U, étoile ; 288 vues chacun). Ce n'est pas une preuve : des faces très longues, ou qui se traversent, peuvent encore se tromper.

**Bancs** : `tests/modele/banc_modele.py`, écrit d'après ce contrat sans lire le code (208 cas) ; `tests/modele/banc_piece.py`, la vraie pièce sur 112 vues, un sous-dossier, une carte SD illisible. ECHECS : 0. L'événement `MOLETTE` a été essayé avec une copie du noyau `0x0C01` encore en cours d'écriture ; Téo a vérifié depuis que sa souris envoie sa molette, 1 par cran.

**Limites**
- Zoom de 400 % au plus : au-delà, des sommets sortiraient des ± 2 047 pixels de la carte, qui refuse alors leurs triangles.
- Les noms de couleurs inconnus sont affichés en gris ; l'étape 4 devra décider s'il faut les garder à l'enregistrement.
- Il reste 3 041 mots de code pour les étapes 2 à 4 : à surveiller (rapport 12 §4).
