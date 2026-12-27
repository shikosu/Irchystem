# 27. VOIR : ouvrir aussi les `.OBJ`

**v1.0, 27/12/2026.** Contrat accepté par Téo (§5), codé, essayé dans l’émulateur (§7), puis par Téo sur les vraies cartes (« tout est bon »). Suite du [rapport 25](25_visionneuse.md). Le modeleur ne change pas.

**Fini quand** `voir piece` ouvre `PIECE.OBJ` sans passer par le Mac, avec la même image que le `.V3D` fait par `v3d.py`, et qu'un `.OBJ` de 4 000 triangles s'ouvre en moins de 10 secondes.

## 1. Comment on s'en sert

- `voir piece` cherche `PIECE.V3D`, puis `PIECE.OBJ`. `voir piece.obj` prend le `.OBJ`.
- La liste (**O**) montre les `.V3D` et les `.OBJ`, mélangés par ordre alphabétique ; 60 noms au plus.
- Pendant une longue lecture, le bandeau montre l'avancement en %. **Échap** abandonne et revient à la liste.
- Ensuite, tout est comme pour un `.V3D` : mêmes gestes, même bandeau.

## 2. Ce qui est lu

| Dans le fichier | Effet |
|---|---|
| `v x y z` | un sommet, dans n'importe quelle unité (mm, m...), `1.5e-3` accepté ; l'objet est mis à la taille de la fenêtre |
| `f` | une face de 3 à 64 coins, creuse ou non ; `a`, `a/t`, `a//n`, `a/t/n`, numéros négatifs |
| `usemtl` | les sept couleurs du modeleur ; tout autre nom : gris clair |
| le reste (`vt`, `vn`, `o`, `g`, `s`, `mtllib`...) | ignoré |

Faces unies, lumière fixée à l'objet, pas de traits noirs : les mêmes calculs que `v3d.py`.

## 3. Limites

| | Au plus | Repère : l'original du personnage |
|---|---|---|
| Triangles | 30 000 | 20 956 |
| Sommets | 16 000 | 11 683 |
| Mots dans la carte graphique | 306 000 | 139 000 |

- Trop gros, ligne illisible, sommet inconnu, aucune face : refusé, avec le numéro de ligne quand il y en a un.
- Un `.OBJ` refusé pendant la première lecture laisse l'objet d'avant en place. Pendant la seconde, l'objet d'avant est perdu : seuls Échap, une erreur de la carte SD ou « trop gros pour la carte graphique » peuvent encore arriver.
- **Temps** (mesurés au §7 ; ici, l'estimation d'avant le code, d'après le modeleur, qui lit 7 799 octets en 0,22 s) : 4 000 triangles, 111 Ko, 3 à 6 s ; l'original, 597 Ko, 17 à 35 s. Le rapport 22 disait 17 s pour 4 000 triangles, ce qui semble trop pessimiste. Pour les très gros objets, le `.V3D` reste la bonne voie.

## 4. Dans le programme

```
.OBJ ──► sommets : 12 banques de VOIR ──► chaque face : normale, couleur, triangles ──► paquets de 256 sommets ──► carte graphique
```

- Le fichier est lu deux fois : d'abord les sommets, pour connaître la taille de l'objet, puis les faces. Un fichier qui mélange `v` et `f` marche donc aussi.
- Aucune face n'est gardée : elle part dans la carte dès qu'elle est lue. Seuls les sommets restent en mémoire, 6 mots chacun.
- La découpe des faces creuses vient du modeleur. `VOIR.IRX` a 3 098 mots sur 8 192 ; j'estimais l'ajout à 1 500 à 2 500 mots ; il en a fallu 4 265.
- Les paquets seront moins serrés que ceux du Mac, qui range les faces de proche en proche : un gros `.OBJ` tournera un peu moins vite que son `.V3D`.

## 5. Choix de Téo (27/12/2026 : les trois conseils acceptés)

| | Question | Réponse |
|---|---|---|
| 1 | Un matériau inconnu, comme ceux de Blender : gris clair, ou lire ses couleurs dans le fichier `.MTL` ? | gris clair d'abord ; `v3d.py` lit déjà les `.MTL` |
| 2 | Même nom en `.V3D` et en `.OBJ` : lequel pour `voir piece` ? | le `.V3D`, plus rapide ; mais il peut être plus vieux que ton `.OBJ` |
| 3 | Garder sur l'IM-1 un `.V3D` de l'objet lu, pour l'ouvrir plus vite ensuite ? | pas maintenant ; à voir d'après les temps mesurés |

## 6. Bancs

- Les mêmes objets en `.OBJ` et en `.V3D` : même image, sous 8 vues.
- Unités très petites et très grandes, exposants, faces creuses dans les trois plans, `v` et `f` mélangés, numéros négatifs.
- Chaque refus avec sa ligne ; limites justes et dépassées d'un ; Échap pendant la lecture ; mémoire rendue à la fermeture.
- Temps d'ouverture à 172, 4 000 et 20 956 triangles. Les 144 cas de `banc_voir.py` repassés.

## 7. Réalisé

`apps/voir/obj.c` (lecture, découpe, lumière, paquets), `apps/voir/secteur.c` (lecture des secteurs, reprise de « Médias »), `voir.c` modifié. `VOIR.IRX` : 7 363 mots sur 8 192, 6 131 de variables, pile 157 mots au plus.

**Un changement par rapport au contrat.** `montrer()` ne paraît à l'écran que lorsque le programme rend la main, ce qui est interdit avec un fichier ouvert. L'avancement et Échap ne pouvaient donc pas marcher avec la lecture du moniteur. VOIR ne lui demande plus que le premier cluster et lit lui-même les secteurs, comme « Médias » (rapport 09). Il rend la main toutes les 30 ms environ : le bureau reste vivant pendant la lecture. Le message « Lecture... » des `.V3D` avait le même défaut depuis le rapport 25 : il ne se voyait jamais. Il se voit maintenant.

| Objet, dans l'émulateur | Ouverture | Rotation en `.OBJ` | Rotation en `.V3D` |
|---|---|---|---|
| `PERSO_D6`, 342 triangles | 0,3 s | 60 images/s | non mesurée |
| 3 999 triangles, 134 Ko | 2,5 s | 28 | 30 |
| 20 956 triangles, 707 Ko | 12,9 s | 11 | 12 |

- `tests/voir/banc_obj.py` : 232 cas, 0 échec. `banc_voir.py` : 144 cas, 0 échec, adapté aux nouveaux messages.
- Neuf fautes mises exprès dans `obj.c` : huit vues par le banc. La neuvième ne faisait perdre qu'un peu de précision, sans effet visible.
- `v3d.py` reconnaît aussi `rouge.001`, le nom que Blender donne à une copie, pour rester d'accord avec VOIR.

**Limites connues.** Les nombres gardent environ 7 chiffres utiles : un petit objet placé très loin de l'origine (1 m à 1 000 km) serait déformé. Un sommet qui sert avant d'être écrit dans le fichier est refusé, comme par `v3d.py`.
