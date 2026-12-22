# Irchystem — Rapport 07 : la bibliothèque 3D en C, et Lune

> Contrat de l'étape 7. Statut : **v0.4 — 22/12/2026, écrit pendant la nuit ; choix du §6 validés par Téo le 22/12**. v0.2 : conventions exactes (repère, matrices, caméra, `LINE_V`), deux fonctions du noyau pour les touches et les boutons tenus, règles de Lune chiffrées, d'après les bancs écrits sans lire le code. v0.3 : pas de jeu au temps réel (Lune ne ralentit plus à côté de Vague), plafond en haut, taille du module à trancher (L6). v0.4 : une seconde sans relance après la fin d'une partie.
> Fini quand : **un nouvel objet 3D s'ajoute en quelques lignes de C**, et l'on pose le module de Lune à la souris ou au clavier.

---

## 1. `lib/trois_d.h` : la bibliothèque

Tout en entiers. Angles sur **256 pas par tour**. Sinus et cosinus en Q14 (16 384 = 1), table de 256 valeurs (arrondi au plus proche). La carte fait les produits par la matrice, la projection et le tracé (`SET_MATRIX`, `VERTEX`, `LINE_V` : rapport 16 §11.1 d'IM-1, et rapport 04).

```c
struct objet {                 /* un objet en fil de fer */
    int n;  int *xyz;          /* n sommets (256 au plus) : x, y, z à la suite */
    int na; int *aretes;       /* na arêtes : deux numéros de sommets à la suite */
    int couleur;
};
struct camera { int x, y, z, cap, site, focale, cx, cy; };   /* position, angles, focale en pixels, centre de l'image dans la zone utile */

int  sinus(int a);  int cosinus(int a);              /* Q14 */
void tourner(int *m9, int ax, int ay, int az);       /* m9 = Rz(az)·Ry(ay)·Rx(ax), en Q14 */
void composer(int *m9, int *a9, int *b9);            /* m9 = a9·b9 ; m9 peut être a9 ou b9 */
void voir(int f, struct camera *c);                  /* sommets(f, c->cx, c->cy, c->focale) : SET_VIEW */
int  dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c);   /* 0, ou −1 si o->n > 256 */
```

### 1.1 Repère et matrices

- **Repère** : celui de la carte. x vers la droite, y vers le haut, z droit devant la caméra. La carte projette `xs = cx + f·xe/ze`, `ys = cy − f·ye/ze`.
- **Matrices** : 9 entiers rangés **par lignes** (`m9[3·i + j]`, ligne i, colonne j), en Q14. Avec c = `cosinus(a)` et s = `sinus(a)` :
  - `Rx(a) = [[1, 0, 0], [0, c, −s], [0, s, c]]`
  - `Ry(a) = [[c, 0, s], [0, 1, 0], [−s, 0, c]]`
  - `Rz(a) = [[c, −s, 0], [s, c, 0], [0, 0, 1]]`
- **Produit** : chaque terme est `(Σ a·b + 8192) >> 14`, la somme sur 32 bits. `tourner` fait `Rz·(Ry·Rx)` avec cette règle.

### 1.2 Caméra

- `cap` tourne autour de y : 0 regarde vers +z, un `cap` positif tourne la vue vers +x (la droite). `site` tourne autour de x : un `site` positif lève la vue.
- La caméra vaut `C = Ry(cap)·Rx(−site)`. Le monde vu de la caméra est `V = Rx(site)·Ry(−cap)`, sa transposée.
- `dessiner()` envoie `SET_MATRIX` avec la matrice `V·m9` et la translation `t = V·(x − c->x, y − c->y, z − c->z)` (même règle de produit), puis les sommets (`VERTEX`), puis les arêtes.

### 1.3 Arêtes et `LINE_V`

Les arêtes partent **dans l'ordre de la liste** :
- deux arêtes de suite qui se touchent, (a, b) puis (b, c), font **un** `LINE_V(a, b, c)` ;
- une arête seule (a, b) fait `LINE_V(a, b, b)` : la seconde ligne est le point b, déjà dessiné.

Ranger les arêtes en chemins (a-b, b-c, c-d…) divise donc par deux le nombre de commandes. Sans `LINE_V` (carte plus ancienne), le noyau fait le même dessin par son repli (rapport 05 §6, n° 25).

**Un cube** = 8 sommets, 12 arêtes, deux tableaux et une ligne : `struct objet cube = { 8, cube_s, 12, cube_a, BLANC };`. Rangé en deux carrés puis quatre arêtes verticales, il part en 8 `LINE_V`.

### 1.4 Essais sur le Mac

`trois_d.c` se compile aussi avec `clang`. Il n'appelle que `sommets`, `matrice`, `sommet` et `lignes` d'`irx.h` : un test sur le Mac peut fournir les siennes pour noter les commandes envoyées.

## 2. Deux fonctions de plus dans le noyau (suite du rapport 06 §1)

| N° | Fonction | Rôle |
|---|---|---|
| 34 | `int tenue(int code)` | 1 si la touche est enfoncée **maintenant** et que la fenêtre active est à l'appelant, sinon 0. `code` = 0x100 + code HID, comme les touches spéciales de `TOUCHE` (↑ = 0x152, ← = 0x150, → = 0x14F, Espace = 0x12C). Lu dans `TOUCHES` (rapport 01) |
| 35 | `int souris(int f, int *x, int *y)` | position du pointeur dans la zone utile de *f* (elle peut être dehors) ; rend les boutons tenus maintenant (bit 0 gauche, 1 droit, 2 milieu) si *f* est la fenêtre active, sinon 0 |

`version()` rend `0x0701` avec ces deux fonctions (`0x0601` pour le noyau de l'étape 6).

Sans la carte E/S de l'étape 1 (`TOUCHES` à 0), `tenue()` rend toujours 0 : Lune se joue alors à la souris.

## 3. Lune

Zone utile de 700 × 356, dessinée comme `lune()` de `bureau.py` :
- **le sol** : grille de 18 × 18 cases en fil de fer (19 × 19 sommets : deux objets, chacun sous 256 sommets), des bosses, et **une aire plate** de 3 × 3 cases ;
- **le module** : octaèdre et quatre pieds ;
- **le tableau de bord** : 72 px en bas.

**Le jeu se passe dans un plan** : le module monte, descend et glisse de gauche à droite, à la profondeur de l'aire. Les unités sont celles du sol : une case = 64 unités, l'aire est centrée en x = 0, et son altitude est 0.

| Règle | Valeur |
|---|---|
| Départ | « Un bouton de la souris pour commencer » (aussi Espace ou Entrée). Module à l'altitude **400**, immobile, droit. La **première** partie part juste au-dessus de l'aire ; les suivantes, à x = −320, −160, +160 ou +320 (au hasard) |
| Gravité | la chute libre depuis 400 jusqu'à l'aire dure **30 s ± 1 s** (g ≈ 0,89 unité/s²) |
| Moteur | tant que le bouton gauche est tenu, ou ↑, ou Espace (`souris()`, `tenue()`) : poussée de **2,5 g** dans l'axe du module, 1 unité de carburant par pas. **1 000** unités au départ |
| Tourner, clavier | ← ou → tenue : 8 pas d'angle par pas de jeu ; l'angle reste où il est quand on lâche |
| Tourner, souris | pointeur à plus de 16 px à gauche ou à droite du module : l'angle va vers −32 ou +32 pas (45°), 8 pas par pas de jeu ; sinon il revient vers 0 |
| Commande | le dernier des deux qui a servi (souris ou clavier) |
| Limites | angle de −32 à +32 pas ; le module ne sort pas de la zone sur les côtés (vitesse horizontale mise à 0 au bord) ni par le haut (vitesse montante mise à 0 quand le haut du module touche le haut de la zone) |
| Se poser | les pieds touchent **l'aire**, avec une vitesse verticale et horizontale de moins de **2 unités/s** chacune, et un angle de **7 pas** au plus : « Posé ! +N », N = 100 + carburant / 10, ajouté au score |
| S'écraser | ailleurs, ou trop vite, ou trop penché : « Écrasé », et le score revient à 0 à la partie suivante |
| Fin de partie | le texte s'affiche à la place de celui du départ (centré, y = 46). Pendant **1 seconde** (`ms()`), boutons et touches ne relancent rien : le joueur qui poussait au moment de se poser voit son résultat (v0.4). Ensuite, un bouton, Espace ou Entrée lance la partie suivante |

**Le tableau de bord**, comme la maquette :
- `Carburant` : barre de 160 × 16 bordée de noir, intérieur blanc de 158 × carburant / 1 000 px ;
- `Altitude  0412` : altitude des pieds au-dessus de l'aire, en unités, 4 chiffres (0 au plus bas) ;
- `Vitesse  -0018` : vitesse verticale en unités/s, signe puis 4 chiffres (`+` en montée, `-` en descente) ;
- `Score  0`.

**Calcul** : en virgule fixe, au choix de l'auteur, **30 pas de jeu par seconde de temps réel**, comptés avec `ms()`. À chaque `IMAGE`, Lune fait les pas dus depuis la dernière fois, **4 au plus**, puis dessine une fois. Avec Lune seule (60 images/s), c'est un pas toutes les deux images ; avec Vague à côté (30 images/s), un pas par image : le jeu garde sa vitesse. Sous 7,5 images/s, la limite de 4 pas fait ralentir le jeu, et c'est voulu : au-delà, le module avancerait de trop d'un coup entre deux dessins, et le joueur ne pourrait plus le piloter. La physique d'un pas ne dépend que de l'état d'avant, jamais de l'horloge.

## 4. Mesures

Dans l'émulateur, nouveau cœur et carte de l'étape 10 :
- temps du CPU et de la carte par image, pour Lune seule puis avec Vague à côté ;
- nombre de mots envoyés par image, avec et sans `LINE_V`.

**Seuil** : Lune seule fait ses 30 pas par seconde, sans en sauter, mesuré sur 10 s. Avec Vague : mesure seulement.

## 5. Vérifications

- `trois_d.c` sur le Mac (`clang`) contre un calcul en flottants : sinus, matrices, caméra, une projection de cube ; écart ≤ 1 pixel, et ≤ 8 en Q14 sur les matrices.
- Dans l'émulateur : l'image d'un cube vu sous 8 angles, comparée au pixel près à `gfx_model.py` qui reçoit les mêmes commandes ; Lune jouée par script (descente libre → « Écrasé » au bout de 30 s ± 1 s ; descente pilotée → posé, score).
- Bancs écrits par quelqu'un qui n'a pas lu le code, comme aux rapports 05 et 06.

## 6. Choix faits sans Téo (validés le 22/12/2026, voir [choix_pour_contre.md](choix_pour_contre.md))

| # | Choix | Autre possibilité |
|---|---|---|
| L1 | Lune = un jeu d'alunissage, comme la maquette | une simple vue 3D de paysage |
| L2 | souris **et** clavier | seulement le clavier |
| L3 | fil de fer seulement, sans faces cachées | faces pleines avec Z (`TRI`, rapport 16) : plus beau, plus lent |
| L4 | le jeu se passe dans un plan (gauche, droite, haut, bas) | un vrai vol en 3D (plus dur à piloter à la souris) |
| L5 | deux fonctions de plus dans le noyau (`tenue`, `souris`) pour les touches et boutons tenus | des événements `LACHE` pour le clavier |
| L6 | module à l'échelle du sol : environ 25 px de large (il tient sur l'aire de 3 × 3 cases). **Décidé par Téo le 22/12 : on garde 25 px**, le plus stable | 105 px comme la maquette : aire plus grande ou caméra plus proche |

## 7. Écarts et mesures de l'étape 7 (22/12/2026)

`lib/trois_d.h`, le noyau de `os/` et `apps/lune.c` suivent la v0.3. Ce qui suit précise ce que le contrat ne disait pas, ou s'en écarte un peu.

**Écarts**
- **`trois_d.c`** (§1) :
  - sur l'IM-1, il appelle directement la table du noyau en `0x1040` (n° 22 à 25), sans `irx.h` ; sur le Mac, il appelle `sommets`, `matrice`, `sommet` et `lignes` par leur nom (§1.4). `cc` ne connaît pas les macros à paramètres : les noms internes `td_*` sont des macros sans paramètres ;
  - l'`int` de l'IM-1 fait 16 bits et `cc` n'a pas de `long` : la somme de 32 bits du §1.1 est faite en deux moitiés (`mulh` pour le haut, retenue sur le bas). Le résultat est le même qu'avec la règle du §1.1 ;
  - `dessiner()` ne se sert pas de *f* : la cible est la zone du dernier `voir()`. Pour plus de 256 sommets, il rend −1 **sans rien envoyer**.
- **`tenue(code)`** (§2) : rend 0 hors de `0x100`-`0x17F`. Elle rend 1 seulement si la fenêtre active est à l'appelant.
- **`souris(f, &x, &y)`** (§2) :
  - si *f* n'est pas à l'appelant, elle rend 0 et ne touche pas à *x* ni à *y* ;
  - les boutons sont ceux lus à la dernière image ;
  - elle rend aussi 0 pendant qu'on fait glisser une fenêtre ou que le menu est ouvert, car ce clic est au noyau.
- **`DEMARRE.TXT`** : Lune est ajoutée en dernière ligne, après Vague (5 programmes).
- **Lune** (§3) :
  - **monde** : grille de x = −608 à 544 et de z = −160 à 992, aire de x = −96 à 96 et de z = −96 à 96. Le jeu se passe dans le plan z = 0. Caméra fixe en (0, 474, −816), cap et site à 0, focale 310, centre (350, 68) ;
  - **sol** : 19 × 19 hauteurs tirées par un générateur à graine fixe (le même sol à chaque lancement) : bruit de 0 à 24, et 18 bosses de 105 à 190, sauf autour de l'aire. Le hasard des départs reçoit `ms()` à la première partie ;
  - **sol sous le module** : moyenne des rangées 2 et 3 (z = −32 et 32), interpolée en x. Il vaut 0 hors de la grille ;
  - **module** : rayon 32, pieds 48 unités sous le centre. Le contact se teste sur les 3 pieds vus dans le plan (ceux de devant et de derrière sont confondus) ;
  - **se poser** : les **trois** pieds au-dessus de l'aire. Les vitesses sont de moins de 2 unités/s (1 092/16 384 par pas au plus). Les pieds sont alors posés sur l'aire ;
  - **calcul** : gravité de 16/16 384 d'unité par pas², donc une chute libre de 905 pas (30,2 s). Poussée de 40 (2,5 g). Vitesses limitées à ±30 000/16 384 par pas ;
  - **temps réel** (v0.3) : à chaque `IMAGE`, Lune ajoute 3 centièmes de pas par milliseconde écoulée depuis l'`IMAGE` d'avant (d'après `ms()`, une seconde au plus). Elle fait les pas entiers dus, 4 au plus : le retard au-delà est perdu. Elle ne dessine que si elle a fait au moins un pas. Au début d'une partie, le compte repart de zéro ;
  - **bords** : le centre du module reste à 350 ± 325 px (x de −856 à 856), et le module, au plus 23 px autour, reste dans la zone ;
  - le bouton ou la touche qui lance une partie **ne pousse pas** avant d'avoir été lâché ;
  - **commande** : le clavier dès que ↑, Espace, ← ou → est tenu ; la souris dès que le pointeur bouge ou que le bouton gauche pousse ;
  - **vitesse affichée** : vitesse·30/16 384, au plus proche ; `+0000` à l'arrêt ;
  - **score** : on n'ajoute plus rien dès 30 000 (entiers de 16 bits) ;
  - **dessin en jeu** : le module seul est effacé, puis tout le sol et le module sont redessinés. La zone effacée est le cadre du module à l'image d'avant : 58 unités autour du centre, aux profondeurs 784 et 848. Les 8 lignes du haut du tableau de bord sont repeintes, car les rangées de devant du sol y descendent. Les nombres ne sont réécrits que s'ils changent. L'image est la même, au pixel près, qu'en redessinant tout : 60 images comparées pendant une partie jouée près du centre, et 2 × 80 images en vol haut, vers la droite puis vers la gauche ;
  - **plafond** (v0.3) : le centre du module reste sous y = 621. Le sommet du haut (y + 32, profondeur 816) arrive alors sur la ligne 0 de la zone. Penché, son point le plus haut s'arrête jusqu'à 9 unités (4 px) plus bas.
- **`version()`** rend `0x0701`.

**Mesures** (§4, v0.3 ; émulateur : nouveau cœur, 1280 × 720, Lune en jeu, 10 s ; fenêtres aux places de la maquette, pointeur immobile ; noyau avec `SWAP` p0 = 0 et le repli 3D en assembleur, rapport 05 §14) :

| Ce qui tourne | Carte | Images par seconde | Pas de Lune par seconde | Carte par image | Mots par image | Processeur par image |
|---|---|---|---|---|---|---|
| Lune seule | étape 10 (`LINE_V`) | 50,1 | **30,0** | 4,84 ms | 1 696 | 2,7 ms |
| Vague seule | étape 10 | 60,1 | – | 9,09 ms | 4 726 | 8,2 ms |
| Lune et Vague | étape 10 | 45,1 | **30,0** | 14,04 ms | 6 598 | 11,3 ms |
| Lune seule | étape 9 (sans `LINE_V`) | 50,1 | **30,0** | 4,84 ms | 3 767 | 7,7 ms |
| Vague seule | étape 9 | 38,7 | – | 9,10 ms | 11 086 | 22,3 ms |
| Lune et Vague | étape 9 | 23,6 | **30,0** | 14,61 ms | 17 345 | 35,1 ms |

Images par seconde (et pas de Lune par seconde), d'une version du noyau à l'autre, avec la même mesure :

| Ce qui tourne | Carte | commit 3008204 | `SWAP` p0 = 0 (f70d389) | repli 3D en assembleur |
|---|---|---|---|---|
| Lune seule | étape 10 | 50,1 (30,0) | 50,1 (30,0) | 50,1 (30,0) |
| Vague seule | étape 10 | 60,0 | 60,1 | 60,1 |
| Lune et Vague | étape 10 | 30,0 (30,0) | 44,4 (30,0) | **45,1** (30,0) |
| Lune seule | étape 9 | 15,5 (30,1) | 15,5 (30,1) | **50,1** (30,0) |
| Vague seule | étape 9 | 8,6 | 9,0 | **38,7** |
| Lune et Vague | étape 9 | 5,5 (21,6) | 5,7 (22,8) | **23,6** (**30,0**) |

- **Images par seconde** : les images nouvelles montrées (un `SWAP` chacune). Lune seule n'en montre que 50 : elle ne dessine que lorsqu'un pas est dû, 30 fois par seconde, et chaque dessin passe dans les deux écrans, à deux images de suite. Quand deux `IMAGE` de suite n'apportent aucun pas, la seconde n'a rien de neuf à montrer. Mesurée à sa place de départ (v0.3, avant ce tableau), elle en montrait 60, avec 1 419 mots par image.
- **Seuil tenu** : Lune seule fait 300 pas en 10 s, sans en sauter, avec et sans `LINE_V`.
- **Lune et Vague, étape 10** : avec `SWAP` p0 = 1, 30 images par seconde. Les deux tenaient chacune sous 16,7 ms, mais la carte attendait le blanking à chaque `SWAP`, et le calcul de l'image suivante l'attendait aussi. Avec p0 = 0, 44,4 images par seconde, puis 45,1 avec le repli en assembleur (`sommet()` et `lignes()` y sont aussi plus courts). Lune fait toujours ses 30 pas par seconde : elle en fait 0, 1 ou 2 par image. La chronologie, et ce qui manque encore pour 60, sont au rapport 05 §14.
- **Sans `LINE_V`** (carte de l'étape 9, et la carte refaite d'IM-1-gfx tant qu'elle n'a pas `LINE_V`), le noyau projette lui-même les sommets (repli du rapport 05 §6, n° 24 et 25) :
  - un dessin de Lune lui prenait environ 60 ms en C ; en assembleur, environ 12 ms. Un sommet coûte 538 cycles au lieu de 3 717, un trait 74 au lieu de 118 (détail au rapport 05 §14) ;
  - Lune seule montre maintenant autant d'images qu'avec `LINE_V` (50 par seconde) ;
  - avec Vague, 23,6 images par seconde, et Lune tient ses 30 pas par seconde (22,8 avant, avec 4 pas au plus par image) ;
  - c'est encore le processeur qui limite : il travaille 35 ms par image pour les deux. De tout son temps, 54 % vont aux sommets, 14 % aux traits, et 16 % à attendre une place dans la file de la carte.
- Le temps du processeur est mesuré en relevant le PC toutes les 10 000 cycles, sans compter l'attente (`gplace`, `gattend`, `gcache`, `main`). Il est donné par image affichée.

**Taille** : `LUNE.IRX` fait 2 800 mots (dont la bibliothèque 3D et sa table de 256 sinus), plus 2 996 mots de variables (v0.4). Le noyau fait 10 967 mots, plus 11 166 mots de variables.

**Capture** : le bureau des 5 programmes, fenêtres aux places de la maquette (`build/os/capture_bureau_7.png`). Les cadres et les barres de Lune et du Terminal sont ceux de la maquette au pixel près. Le reste diffère par le contenu (heure, texte du Terminal, phase de la Vague, tableau de bord au départ) et par le titre des fenêtres inactives. Le module de Lune est à l'échelle du sol : il fait environ 25 px de large, contre 105 px dans la maquette, pour tenir sur l'aire de 3 × 3 cases.
