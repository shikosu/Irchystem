# Irchystem — Rapport 07 : la bibliothèque 3D en C, et Lune

> Contrat de l'étape 7. Statut : **v0.1 — 22/12/2026, écrit pendant la nuit, à valider par Téo** (choix au §5).
> Fini quand : **un nouvel objet 3D s'ajoute en quelques lignes de C**, et l'on pose le module de Lune à la souris ou au clavier.

---

## 1. `lib/trois_d.h` : la bibliothèque

Tout en entiers. Angles sur 256 pas par tour. Sinus et cosinus en Q14 (16 384 = 1), table de 256 valeurs. La carte fait les produits par la matrice, la projection et le tracé (`SET_MATRIX`, `VERTEX`, `LINE_V`, rapport 16 §11 et rapport 04).

```c
struct objet {                 /* un objet en fil de fer */
    int n;  int *xyz;          /* n sommets : x, y, z à la suite (unités de l'objet) */
    int na; int *aretes;       /* na arêtes : deux numéros de sommets à la suite */
    int couleur;
};
struct camera { int x, y, z, cap, site, focale; };   /* position, angles, focale en pixels */

void tourner(int *m9, int ax, int ay, int az);       /* m9 = Rz·Ry·Rx, en Q14 */
void composer(int *m9, int *a9, int *b9);            /* m9 = a9·b9 */
void voir(int f, struct camera *c);                  /* SET_VIEW : centre de la zone utile, focale */
void dessiner(int f, struct objet *o, int *m9, int x, int y, int z, struct camera *c);
int  sinus(int a);  int cosinus(int a);
```

- `dessiner()` met l'objet dans le repère de la caméra (`SET_MATRIX` = rotation de la caméra × rotation de l'objet, translation = position de l'objet vue de la caméra), envoie les sommets (`VERTEX`), puis les arêtes, **deux par `LINE_V`** quand elles se suivent (a→b, b→c). Plus de 256 sommets : par paquets.
- Sans `LINE_V` (carte plus ancienne) : même dessin, par le repli du noyau (rapport 05 §6, n° 25).
- **Un cube** = 8 sommets, 12 arêtes, deux tableaux et une ligne `struct objet cube = { 8, cube_s, 12, cube_a, BLANC };`. C'est le critère de fin.

## 2. Lune

Zone utile de 700 × 356, dessinée comme `lune()` de `bureau.py` :
- **le sol** : grille de 18 × 18 en fil de fer, des bosses, et **une aire plate** de 3 × 3 cases ;
- **le module** : octaèdre et quatre pieds ;
- **le tableau de bord** : 72 px en bas, carburant (barre), altitude, vitesse et score, en texte.

| Règle | Valeur |
|---|---|
| Départ | « Un bouton de la souris pour commencer » |
| Moteur | bouton gauche tenu ou ↑ : poussée vers le haut du module, 1 unité de carburant par image |
| Tourner | souris à gauche ou à droite du module, ou ← et → : 8 pas d'angle par image, 45° au plus de chaque côté |
| Gravité | constante, en Q8 (à régler pour qu'une descente dure environ 30 s sans moteur depuis le départ) |
| Se poser | sur l'aire, vitesse verticale < 2 unités, angle < 10° : score + carburant restant, nouvelle partie |
| S'écraser | ailleurs, ou trop vite : « Écrasé », un bouton pour recommencer |

Le calcul est en Q8, à 30 images/s (`IMAGE` tous les deux).

## 3. Mesures

Dans l'émulateur, nouveau cœur et carte de l'étape 10 :
- temps du CPU et de la carte par image, pour Lune seule puis avec Vague à côté ;
- nombre de mots envoyés par image, avec et sans `LINE_V`.

## 4. Vérifications

- `trois_d.c` sur le Mac (`clang`) contre un calcul en flottants : matrices, sinus, une projection de cube ; écart ≤ 1 pixel.
- Dans l'émulateur : l'image d'un cube vu sous 8 angles, comparée au pixel près à `gfx_model.py` qui reçoit les mêmes commandes ; Lune jouée par script (descente libre → « Écrasé » ; descente pilotée → posé, score).
- Bancs écrits par quelqu'un qui n'a pas lu le code, comme aux rapports 05 et 06.

## 5. Choix faits sans Téo (à valider)

| # | Choix | Autre possibilité |
|---|---|---|
| L1 | Lune = un jeu d'alunissage, comme la maquette | une simple vue 3D de paysage |
| L2 | souris **et** clavier | seulement le clavier |
| L3 | fil de fer seulement, sans faces cachées | faces pleines avec Z (`TRI`, rapport 16) : plus beau, plus lent |
