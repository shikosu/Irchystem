# 25. VOIR : montrer de gros objets 3D

**v1.0, 27/12/2026** : fait (§6). Le contrat (§1 à 5) a été écrit avant le code et accepté par Téo. Étape E du [rapport 22](22_plus_de_faces.md). Un programme à part : le modeleur ne change pas.

**Fini quand** `voir perso` montre le personnage en 4 000 triangles, dans ses couleurs, à 25 images par seconde ou plus, et que l'original (20 958 triangles) s'ouvre aussi.

## 1. Comment on s'en sert

```
Mac   objet.glb ou .obj  ──►  outil  ──►  PERSO.V3D  ──►  carte SD
IM-1  voir perso         ──►  l'objet, à tourner à la souris
```

| Geste | Effet |
|---|---|
| bouton droit, milieu, molette, `+` `-`, flèches | tourner, déplacer, zoomer : comme le modeleur |
| **Espace** | tourne tout seul |
| **D** | vue de départ |
| **O** | liste des `.V3D` |

Le bandeau donne le nom, le nombre de triangles et les images par seconde. Pas de traits noirs, pas de modification.

## 2. Choix proposés

| Question | Proposition | Autre possibilité |
|---|---|---|
| Couleurs | **celles de l'original** : 65 536 possibles, une par triangle | les sept du modeleur |
| Lumière | **fixée à l'objet** : 28 images/s à 4 000 triangles | elle suit le regard : 15 |
| Aspect | à facettes ou lissé, **choisi sur le Mac** ; même vitesse | |
| Fichiers | `.V3D` d'abord, préparé sur le Mac ; un `.OBJ` du modeleur passe par le même outil | lire les `.OBJ` sur l'IM-1 : environ 17 s pour 4 000 triangles (calculé), plus tard si besoin |

L'outil réduit aussi le nombre de triangles : 1 000, 2 000, 4 000, ou aucun changement.

## 3. Limites

- 30 000 triangles au plus, à confirmer : une image cachée de 307 200 mots, environ 7 mots par triangle.
- Vitesses de l'émulateur : 47 images/s à 1 000 triangles, 37 à 2 000, 28 à 4 000, 11 pour l'original.
- Mémoire de la carte graphique : trois images de 640 × 480 en plus de la fenêtre. Si elle manque, un message, jamais un blocage.
- Fichier abîmé, trop long ou d'une autre version : refusé avec un message.
- Pas de texture : le visage de l'original n'est net qu'à partir de 4 000 triangles.

## 4. Dans le programme

`VOIR.IRX`, une banque de code (prototype : 1 414 mots). L'objet va une fois dans la carte graphique ; chaque image tient ensuite en quelques commandes (`CALL`), avec tampon Z. La liste est coupée entre deux commandes, jamais au milieu (piège trouvé au prototype).

**Premier essai sur les vraies cartes dès que l'objet s'affiche**, avant la liste et le reste : les longues listes `CALL` n'y ont jamais tourné.

## 5. Bancs

Image comparée à un calcul sur le Mac sous 16 vues ; tous les gestes ; fichiers abîmés ; mémoire pleine ; deux fenêtres ouvertes ; fermeture qui rend toute la mémoire.

## 6. Réalisé

| Fichier | Rôle |
|---|---|
| `apps/voir/v3d.py` | sur le Mac : `.glb` ou `.obj` vers `.V3D` ; `--triangles N`, `--lisse`, `--sans MOT` ; il faut numpy et Pillow |
| `apps/voir/voir.c` | le programme, 3 098 mots sur 8 192 |
| `apps/voir/faire.sh` | fabrique `build/voir/VOIR.IRX` |
| `tests/voir/banc_voir.py` | les bancs, 144 cas |

Le format `.V3D` est décrit en tête de `v3d.py` : 16 mots d'en-tête, puis la liste de commandes, avec une somme de contrôle.

**Vitesses affichées** (émulateur, une vue qui tourne) :

| Objet | Triangles | Images/s |
|---|---|---|
| cube | 12 | 60 |
| personnage, à facettes | 3 999 | 29 |
| personnage, lissé | 3 999 | 26 |
| original | 20 956 | 12 |

L'original s'ouvre en 2,1 s, le personnage en 0,4 s.

**Ce qui diffère du contrat**
- Le lissé est un peu plus lent que les facettes : plus de sommets à envoyer. Le §2 disait « même vitesse ».
- Deux images cachées au lieu de trois. L'ensemble prend tout de même 921 600 mots sur 1 819 136 libres : une seule visionneuse à la fois. La seconde affiche un message. Le modeleur peut rester ouvert.
- Zoom de 50 à 400 %, au lieu de 800 : au-delà, des sommets sortiraient des ±2 048 pixels de la carte et des triangles manqueraient.
- La limite est double : 30 000 triangles et 306 000 mots.

**Refus** : un en-tête mauvais laisse l'objet d'avant à l'écran. Une mauvaise somme ne se voit qu'après la lecture : l'objet d'avant est alors perdu, et la liste reste.

**Bancs** : 144 cas, 0 échec. L'image est refaite sur le Mac par un calcul à part ; un pixel compte comme différent s'il ne ressemble à aucun de ses 9 voisins dans l'image attendue. Au plus 0,11 % des pixels de l'objet diffèrent. Six programmes volontairement faux sont tous attrapés.

**Vraies cartes** : la première version (affichage et gestes, sans la liste) a été essayée par Téo le 27/12/2026, « tout est bon ». La version avec la liste n'a tourné que dans l'émulateur.
