# 22. Le modeleur : augmenter le nombre de faces

**v0.1, 27/12/2026**. Synthèse de quatre études (mémoire, vitesse, carte graphique, ruses). Choix de Téo, le 27/12 : A et B faits ([rapport 23](23_tirer_plus_vite.md)) ; C, le modeleur choisit les arêtes seul, avec une touche pour tout réafficher ; E avant D, le but étant surtout de **montrer** de gros objets. Études et prototypes : `build/etudes_faces/`, hors git. Tout est mesuré dans l'émulateur, rien sur les vraies cartes.

## 1. Ce qui limite

- **La mémoire** : 7 175 mots de variables sur 8 192. Un objet s'arrête à la première limite atteinte ; pour le personnage, les 256 sommets, avec 172 faces.
- **Le tirage** : 13 à 17 images par seconde réellement montrées sur la sphère de 240 faces et le personnage. La rotation est à 60. Les « 27 à 32 » des rapports 16, 20 et 21 comptent des pas de calcul, environ deux par image. Cause principale : `boite()` calcule une racine carrée par coin au lieu d'une seule.
- **La lisibilité** : avec toutes les arêtes noires, un personnage de 400 pixels de haut devient illisible au-delà de 500 à 1 000 triangles.
- **Pas la carte graphique** : environ 3 500 faces à 30 images par seconde avec les arêtes (calculé).

## 2. Les étapes possibles

| Étape | Limites | Vitesse | Place | Travail | État |
|---|---|---|---|---|---|
| **A. Tirer plus vite** | inchangées | tirer un sommet de la sphère : 15 → 58 images/s | 332 mots en banque 1 | petit | écrit à part, huit bancs à 0 échec |
| **B. Ranger serré** | **384 sommets**, 256 faces, 1 280 coins | non mesurée | 20 mots ; pile 361 mots | petit | écrit à part ; symétrie, copie, insertion à essayer |
| **C. Arêtes choisies** : contour, limite de couleur, pli marqué | inchangées | un peu mieux (supposé) | 150 à 300 mots (estimé) | petit | idée vue en simulation |
| **D. Grand modeleur** : objet dans d'autres banques, chaque face rangée une fois dans la carte (`CALL`) | **1 024 faces** et 1 024 sommets | rotation 52 à 58 images/s, prototypes sans édition | 1 500 à 2 500 mots (estimé), 3 à 4 banques | gros | deux prototypes d'affichage |
| **E. Visionneuse** à part, sans édition, tampon Z | 4 000 triangles ; 21 000 au ralenti | 28 ; 7 à 11 | programme séparé | moyen | prototype ; ne lit pas encore un `.OBJ` |

- A et B ont été essayés séparément. Ensemble, il resterait environ 500 mots en banque 1 ; A envoie les sommets une seule fois jusqu'à 256, et devra garder l'ancienne façon au-delà.
- Une marche à 512 faces existe entre B et D : 60 images par seconde sur prototype, 700 à 1 000 mots estimés.
- D oblige à garder les différences au lieu de copies entières pour « annuler » (10 niveaux sinon), à ne refaire que les faces touchées pendant un tirage, et à reprendre environ 110 accès dans les outils. Un objet ouvert montre toutes ses faces : environ la moitié de la vitesse (calculé).
- E : 11 images par seconde pour l'original avec une lumière fixée à l'objet, 7 avec une lumière qui suit le regard. Lire un `.OBJ` de 4 000 triangles prendrait environ 17 s (calculé) ; une liste préparée sur le Mac l'évite.

## 3. Écarté ou gardé pour plus tard

| Idée | Raison |
|---|---|
| 2 048 faces en édition | illisible avec les arêtes, très gros travail |
| Tampon Z dans le modeleur | pas plus rapide ; les arêtes l'ignorent |
| Lissage automatique | éloigne le personnage de l'original |
| Miroir automatique à l'affichage | bonne idée (× 2), mais inutile si D est fait |
| Modifier la carte (`VERTEX` sans division) | 3 500 → 5 500 faces à 30 images/s (calculé), 50 à 150 cases ; inutile tant que 1 024 faces suffisent |

## 4. Conseil

A et B d'abord, puis C, puis l'essai de Téo sur les cartes. Ensuite E ou D, selon ce qu'il veut : **montrer** de gros objets, ou les **modifier**.
