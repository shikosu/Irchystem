# Irchystem — Rapport 07 : la bibliothèque 3D en C, et Lune

> Contrat de l'étape 7. Statut : **v0.2 — 22/12/2026, écrit pendant la nuit, à valider par Téo** (choix au §6). v0.2 : conventions exactes (repère, matrices, caméra, `LINE_V`), deux fonctions du noyau pour les touches et les boutons tenus, règles de Lune chiffrées, d'après les bancs écrits sans lire le code.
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
| Limites | angle de −32 à +32 pas ; le module ne sort pas de la zone sur les côtés (vitesse horizontale mise à 0 au bord) |
| Se poser | les pieds touchent **l'aire**, avec une vitesse verticale et horizontale de moins de **2 unités/s** chacune, et un angle de **7 pas** au plus : « Posé ! +N », N = 100 + carburant / 10, ajouté au score |
| S'écraser | ailleurs, ou trop vite, ou trop penché : « Écrasé », et le score revient à 0 à la partie suivante |
| Fin de partie | le texte s'affiche à la place de celui du départ (centré, y = 46) ; un bouton, Espace ou Entrée lance la partie suivante |

**Le tableau de bord**, comme la maquette :
- `Carburant` : barre de 160 × 16 bordée de noir, intérieur blanc de 158 × carburant / 1 000 px ;
- `Altitude  0412` : altitude des pieds au-dessus de l'aire, en unités, 4 chiffres (0 au plus bas) ;
- `Vitesse  -0018` : vitesse verticale en unités/s, signe puis 4 chiffres (`+` en montée, `-` en descente) ;
- `Score  0`.

**Calcul** : en virgule fixe, au choix de l'auteur, **un pas de jeu toutes les deux images** (`IMAGE` à 60 par seconde, donc 30 pas par seconde). Le temps ne dépend que du nombre de pas, pas de l'horloge.

## 4. Mesures

Dans l'émulateur, nouveau cœur et carte de l'étape 10 :
- temps du CPU et de la carte par image, pour Lune seule puis avec Vague à côté ;
- nombre de mots envoyés par image, avec et sans `LINE_V`.

**Seuil** : Lune seule fait ses 30 pas par seconde, sans en sauter, mesuré sur 10 s. Avec Vague : mesure seulement.

## 5. Vérifications

- `trois_d.c` sur le Mac (`clang`) contre un calcul en flottants : sinus, matrices, caméra, une projection de cube ; écart ≤ 1 pixel, et ≤ 8 en Q14 sur les matrices.
- Dans l'émulateur : l'image d'un cube vu sous 8 angles, comparée au pixel près à `gfx_model.py` qui reçoit les mêmes commandes ; Lune jouée par script (descente libre → « Écrasé » au bout de 30 s ± 1 s ; descente pilotée → posé, score).
- Bancs écrits par quelqu'un qui n'a pas lu le code, comme aux rapports 05 et 06.

## 6. Choix faits sans Téo (à valider)

| # | Choix | Autre possibilité |
|---|---|---|
| L1 | Lune = un jeu d'alunissage, comme la maquette | une simple vue 3D de paysage |
| L2 | souris **et** clavier | seulement le clavier |
| L3 | fil de fer seulement, sans faces cachées | faces pleines avec Z (`TRI`, rapport 16) : plus beau, plus lent |
| L4 | le jeu se passe dans un plan (gauche, droite, haut, bas) | un vrai vol en 3D (plus dur à piloter à la souris) |
| L5 | deux fonctions de plus dans le noyau (`tenue`, `souris`) pour les touches et boutons tenus | des événements `LACHE` pour le clavier |
