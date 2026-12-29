# 40. Le grand modeleur : 1 024 faces (lot J4, étape D du rapport 22)

**v1.0, 29/12/2026.** Contrat. Le modeleur s'arrête à 384 sommets et 256 faces, faute de mémoire. Le [rapport 22](22_plus_de_faces.md) §2 décrit la voie D : l'objet dans d'autres banques, et chaque face rangée une fois dans la carte graphique, rappelée par `CALL`.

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
