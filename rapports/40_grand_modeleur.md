# 40. Le grand modeleur : 1 024 faces (lot J4, étape D du rapport 22)

> **Suspendu le 29/12/2026.** Le modeleur à 512 faces ([rapport 28](28_modeleur_512.md)) existait déjà ; Téo y a accepté « 1 024 seulement si 512 bloque vraiment ». Ce contrat reste comme étude.

**v1.1, 29/12/2026** (découpé en trois lots, §8). Contrat. Le modeleur s'arrête à 384 sommets et 256 faces, faute de mémoire. Le [rapport 22](22_plus_de_faces.md) §2 décrit la voie D : l'objet dans d'autres banques, et chaque face rangée une fois dans la carte graphique, rappelée par `CALL`.

**Fini quand** un personnage de 1 000 triangles s'ouvre, se tourne à 50 images par seconde, se modifie avec tous les outils d'aujourd'hui, s'annule et s'enregistre, sur l'IM-1.

## 1. Ce que l'utilisateur gagne

| | Aujourd'hui | Ce lot |
|---|---|---|
| Sommets | 384 | **1 024** |
| Faces | 256 | **1 024** |
| Coins de faces, en tout | 1 280 | **4 096** |
| Annuler | 35 niveaux | 20 au moins, même sur un objet plein ; plus sur un petit |

**Rien d'autre ne change** : mêmes touches, mêmes outils, mêmes fichiers `.OBJ`, mêmes messages (avec les nouveaux nombres), mêmes images au pixel près pour un objet qui tenait déjà.

## 2. Vitesse (v2 avec `LINE_V`, modeleur seul)

| | Exigence |
|---|---|
| Tourner la vue, 1 000 faces, traits choisis | 50 images/s |
| Tirer un sommet ou une face, 1 000 faces | 25 |
| Tirer tout | 10 |
| Objets d'aujourd'hui (`PIECE.OBJ`, personnage de 172 faces, sphère de 240) | pas plus de 10 % plus lents qu'avant |
| Ouvrir un `.OBJ` de 1 000 faces | 5 s, avancement montré |

Sur une carte sans `CALL` (cartes 9 et 10) : tout marche, plus lentement, ou les anciennes limites avec un message. À choisir après mesure.

## 3. Comment (repris du rapport 22, à confirmer par des mesures)

- Une petite couche d'accès à l'objet (lire et écrire un sommet, une face, un coin), avec un cache dans les variables. Les quelque 110 accès des outils passent par elle. **Ce changement se fait d'abord, seul, sans changer les limites** : tous les bancs doivent rester verts avant d'aller plus loin.
- Chaque face est une petite liste de commandes dans la mémoire de la carte graphique ; à chaque image, on envoie la matrice, puis un `CALL` par face visible, dans l'ordre du peintre. Un tirage ne refait que les faces touchées.
- Annuler garde les différences, pas des copies entières.
- Mémoire graphique : le modeleur ne prend pas plus de 200 000 mots de plus qu'aujourd'hui.

## 4. Sûreté

- Un objet jamais perdu : les règles du [rapport 19](19_modeleur_garder.md) restent. Un refus (trop de faces...) laisse l'objet intact, en entier.
- Un `.OBJ` enregistré se rouvre à l'identique, et s'ouvre dans Blender ou un autre lecteur ordinaire.
- `MODELE.IRX` d'avant refuse proprement un objet trop grand : c'est déjà le cas.

## 5. Vérifications

- **Tous les bancs de `tests/modele`**, dans les deux modes de traits, avec 0 échec : à chaque étape. Seuls les cas de limite changent de nombres.
- Suites de 500 opérations au hasard sur des objets de 600 à 1 024 faces, contre un modèle Python : objet, voisines, traits, annuler jusqu'au bout puis refaire si l'outil existe, enregistrer et relire.
- Images par seconde du §2, avant et après, sur les mêmes objets.

## Résultat (29/12/2026)

**Le grand modeleur n'est pas fait.** Aucune des étapes 1 à 5 n'est écrite : le modeleur, ses limites (384 sommets, 256 faces, 1 280 coins, 35 niveaux) et les bancs sont inchangés. C'est un choix, pas une impossibilité démontrée : le lot demande de reprendre presque tous les fichiers du modeleur, et je n'ai pas jugé pouvoir le mener à 0 échec en une fois. Une version à moitié faite aurait abîmé un modeleur qui marche.

Ce qui est fait : la référence (bancs et vitesses), `tests/modele/mesure.py`, et les points ci-dessous pour le lot suivant.

### Référence

Émulateur, carte `v2lv`. « Tous les traits » : copie du modeleur avec `tous = 1` au lancement.

| Banc | Traits choisis | Tous les traits |
|---|---|---|
| banques, modele, editer, creer | 9, 212, 302, 440 | 9, 212, 302, 440 |
| garder, assembler, placer | 994, 584, 1 811 | 994, 584, 1 811 |
| traits | 377 | sans objet : il juge les traits choisis |
| piece, ouvert | 4, 9 | 4, 9 |
| ECHECS | **0** | **0** (hors traits) |

Un passage complet prend environ 1 h.

| `mesure.py`, images/s | Tourner | Tirer un choix | Tirer tout |
|---|---|---|---|
| `PIECE.OBJ`, 50 faces | 60 | 60 | 60 |
| Personnage de remplacement, 172 faces, 272 sommets | 60 | 60 | 60 |
| Sphère, 240 faces, 226 sommets | 60 | 60 | 60 |

60 est le plafond de l'écran : ces objets ne disent pas quelle marge il reste.

### Ce que le lot suivant doit savoir

- **Place** : libres en banque 1, 146 mots ; banque 2, 217 ; banque 3, 539. Variables : 7 835 sur 8 192. La quatrième banque de code est nécessaire dès l'étape 1.
- **L'étape 3 va avec l'étape 2, ou avant.** À 1 024 sommets et 4 096 coins, un état entier fait 3 072 + 4 096 + 1 025 + 3 = 8 196 mots : il ne tient plus dans une banque (calculé).
- **Annuler** : si tous les sommets bougent, garder seulement les anciennes places coûte 3 072 mots par niveau, soit 61 440 mots ou 7,5 banques pour 20 niveaux (calculé). Des 14 banques du programme, 3 vont au code et environ 3 à l'objet : il en reste 8. C'est juste.
- **`banc_traits.py` lit l'objet dans la mémoire** (`S`, `FD`, `C`, `FC`, `sel` dans la banque de données, la table des voisines au bout de la banque 3). Dès que l'objet change de banque, ses fonctions de lecture devront suivre : ce n'est pas seulement un nombre de limite.
- La table des voisines range la voisine sur 8 bits. Pour 1 024 faces, les 2 bits de plus peuvent aller aux bits 12 et 13, sans changer ceux que le banc lit.
- **`MODELE.BK4`** devra aussi être ajouté aux listes de fichiers de `banc_modele`, `banc_banques`, `banc_garder` et `banc_piece`.
- **`PERSO_D6.OBJ` manque** (`build/exemples/`, hors git) : `banc_traits.py` s'arrête sans lui. Il a tourné ici avec un objet de remplacement de 172 faces et 272 sommets.
- `banc_grand.py` (§5) reste à écrire.

## 8. Le découpage retenu

| Lot | Contenu | Fini quand |
|---|---|---|
| **J4a** | Annuler par différences, limites inchangées (384 sommets, 256 faces) | tous les bancs verts ; au moins autant de niveaux qu'aujourd'hui dans tous les cas, bien plus pour les petites actions ; de la place libérée pour J4b |
| **J4b** | Couche d'accès, objet dans d'autres banques, quatrième banque de code, limites à 1 024 | tous les bancs verts, `banc_grand.py` ; objets d'aujourd'hui pas plus de 10 % plus lents |
| **J4c** | Faces rangées dans la carte graphique, `CALL` | les vitesses du §2 |

- Chaque lot se livre et s'essaie seul : le modeleur reste utilisable entre deux.
- Les bancs peuvent changer pour suivre l'objet dans ses nouvelles banques (fonctions de lecture) et `MODELE.BK4` (listes de fichiers). **Ce qu'ils vérifient ne change pas**, sauf les nombres des limites.
- `PERSO_D6.OBJ` est hors du dépôt : `tests/modele` se sert d'un remplaçant fabriqué quand il manque.
