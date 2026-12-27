# Rapport 12 : un mini modeleur 3D sur l'IM-1

> Statut : **v0.3 — 26/12/2026, plan et choix du §6 validés par Téo. Étape 0 finie : le contrôle du prototype est juste sur les vraies cartes. Étape 1 écrite ([rapport 14](14_modeleur_voir.md)), essayée sur les vraies cartes le 26/12 : tout est bon.**
> But : créer et modifier de petits objets 3D à la souris, dans une fenêtre d'Irchystem. Pièce de référence : la plaque verte à deux pointes (capture de Téo).
> Fini quand : **la pièce de référence est refaite de zéro sur l'IM-1, enregistrée, puis rouverte à l'identique.**

## 1. Réponse courte

**Oui, c'est possible, avec le processeur et la carte graphique actuels.** Un prototype jetable affiche la pièce à 60 images/s et retrouve la face cliquée. Il a tourné dans l'émulateur, puis sur les vraies cartes (26/12) : les trois sommes de contrôle de l'image sont les mêmes.

![Six angles, faces opaques](../maquettes/modeleur_essai_opaque.png)
![Faces transparentes, toutes les arêtes visibles](../maquettes/modeleur_essai_transparent.png)

La pièce, relevée sur la capture : un contour de 16 points, répété sur 4 niveaux. Cela fait 64 sommets, 112 arêtes et 50 faces (Euler : 64 − 112 + 50 = 2, le volume est bien fermé), soit 124 triangles. **Les proportions sont lues à l'œil et l'épaisseur est inventée** : la vue de face ne la montre pas.

## 2. Mesures (émulateur, fenêtre de 640 × 480, seule à l'écran)

| Scène | Triangles | Images/s | Mots envoyés par image |
|---|---|---|---|
| 1 pièce, opaque, tampon Z | 124 | 60,0 | 1 257 |
| 1 pièce, opaque, peintre (§4) | 124 | 60,0 | 1 110 |
| 1 pièce, transparente | 124 | 60,0 | 1 347 |
| 4 pièces, opaque | 496 | 60,0 | 4 867 |
| 8 pièces, opaque | 992 | 53,0 | 9 622 |
| 8 pièces, transparentes | 992 | 46,0 | 10 301 |
| 16 pièces, opaque | 1 984 | 36,5 | 19 137 |

- Une image à 60 par seconde dispose de 1 237 500 cycles de la carte. Effacer la vue et la copier à l'écran en prend 682 600 ; la pièce, environ 201 000.
- Retrouver la face cliquée : 11 ms (un essai). Chaque face est dessinée avec son numéro comme couleur dans une image cachée, et l'on relit le pixel sous le pointeur.
- **Défaut de l'émulateur rapide, corrigé le 26/12** (`im1rapide.py`, `_gfx_prochain`). Quand une commande de la carte finissait moins d'un cycle après la lecture (6 574 981,88 pour une lecture en 6 574 981), l'échéance était arrondie vers le bas puis jetée : l'émulateur croyait que rien ne changerait plus et sautait trop loin, parfois de plus d'une seconde. Elle est maintenant arrondie vers le haut. Le défaut ne dépendait pas de la carte v2. Test ajouté à la série 4 de `test_rapide_emu.py` : 41 cas faux sur 200 avant, 0 après. Les mesures ci-dessus ont été faites raccourci coupé.

## 3. Ce qui existe, ce qui manque

| Besoin | État |
|---|---|
| Rotation, projection, triangles, transparence, arêtes | **la carte le fait** (`SET_MATRIX`, `VERTEX`, `TRI`, `SET_STATE`, `LINE_V`) |
| Accès aux triangles depuis un programme | **existe** : `cible()` puis `gfx()`, sans changer le noyau |
| Images cachées dans la carte | **existe** : `cacher()` |
| Vue sans perspective (comme la capture) | **obtenue** : 3e ligne de la matrice divisée par 16 |
| Souris, 3 boutons, touches tenues | **existe** ; molette en cours, par Téo (§6, Q4) |
| Fichiers | **existe** |
| Multiplication | **existe** : `MUL`, `MULH`, 1 cycle |
| Nombres à virgule, racine carrée | **absents** : virgule fixe et une fonction à écrire |
| Édition (sélection, extrusion, chanfrein, annuler) | **tout est à écrire** |

**Dans le processeur, il ne manque rien d'indispensable.** Une unité à virgule serait confortable, mais la carte graphique fait déjà le gros du calcul.

## 4. Les limites

| Limite | Valeur | Conséquence |
|---|---|---|
| Code d'un programme | 8 192 mots | **la plus gênante.** `EDIT` fait 4 197 mots pour 666 lignes, soit 6,3 mots par ligne : environ 1 300 lignes de C au plus. Si ça déborde : sortir l'export dans un programme à part, ou ajouter au noyau une 2e banque de code. **Atteinte à l'étape 2** (7 837 mots), puis réglée par une 2e banque sans changer le noyau : il reste 1 970 mots dans la première et 6 012 dans la seconde ([rapport 16](16_deux_banques_de_code.md)) |
| Variables et pile | 8 192 mots | assez pour un objet ; `banque()` en donne 14 × 8 192 de plus (autres objets, annulations) |
| Sommets dans la carte | 256 à la fois | un objet plus gros part en paquets. Une couleur par face oblige à répéter des sommets : la pièce en prend 160, arêtes noires comprises (méthode du peintre) |
| Mémoire d'images | 2,02 M mots pour toutes les fenêtres | 640 × 480 avec 3 images cachées passe (1,23 M) ; **1000 × 620 avec 3 images cachées ne passe pas** (2,48 M, essayé) |
| Coordonnées | entiers de 16 bits | en 1/10 de mm : ± 3,2 m ; en 1/100 de mm : ± 32 cm |
| Angles de `trois_d.h` | 256 pas par tour | 1,4° par pas : suffisant pour tourner la vue, trop grossier pour une cote d'angle |
| Arêtes cachées | `LINE_V` ignore la profondeur | voir ci-dessous |

**Les arêtes cachées.** Avec le tampon Z, les faces sont justes, mais des arêtes situées derrière une autre partie passent au travers.

| Solution | Pour | Contre |
|---|---|---|
| **A. Peintre** : trier les faces, dessiner du fond vers l'avant, chaque face suivie de ses arêtes | aucun changement matériel ; pas de tampon Z ; juste sous les 6 angles essayés (contrôle à l’œil), puis chiffré : [rapport 14](14_modeleur_voir.md) §7 | peut se tromper avec des faces très longues ou qui se traversent |
| B. `LINE_V` avec test Z dans la carte graphique | juste dans presque tous les cas | Verilog, bancs, synthèse ; il reste 560 cases sous le plafond de 65 % (13 478 − 12 918), coût inconnu |

**Choix : A**, B seulement si A gêne en pratique.

**Jusqu'où aller :**

| Raisonnable | Difficile | À oublier |
|---|---|---|
| boîtes, prismes, cylindres à facettes ; extrusion, chanfrein d'un contour ; plusieurs objets ; environ 1 000 triangles fluides | chanfrein d'une arête quelconque ; percer un trou ; textures | opérations booléennes générales, congés arrondis exacts, sculpture, rendu réaliste, animation de personnages |

## 5. Le plan

| Étape | Contenu | Fini quand |
|---|---|---|
| 0 | corriger l'attente de l'émulateur (**fait**) ; essayer le prototype sur les vraies cartes ([fiche](fiche_essai_modele.md), `apps/proto3d/`) : **fait le 26/12**, les trois contrôles sont OK | la pièce tourne sur ton écran |
| 1 **Voir** | `MODELE.IRX` : lire un objet dans un fichier, tourner, déplacer, zoomer ; vues opaque, transparente, fil de fer. **Fait le 26/12**, sur les cartes aussi ([fiche](fiche_essai_voir.md)) | la pièce s'ouvre depuis la microSD et se tourne à la souris |
| 2 **Choisir et déplacer** | clic sur un sommet, une arête ou une face ; déplacement bloqué sur X, Y ou Z ; grille aimantée ; annuler | on déforme un cube, puis on revient en arrière. **Écrit** ([rapport 15](15_modeleur_editer.md)), essayé sur les vraies cartes le 26/12 : bon ([fiche](fiche_essai_editer.md)) |
| 3 **Créer** | boîte, prisme ; dessiner un contour ; extruder ; chanfreiner un contour ; supprimer | **la pièce de référence est refaite** : 64 sommets, 112 arêtes, 50 faces. **Écrit** ([rapport 17](17_modeleur_creer.md)), essayé sur les vraies cartes par Téo le 26/12 : tout est bon ([fiche](fiche_essai_creer.md)) |
| 4 **Garder** | enregistrer, rouvrir, demander avant de fermer (`arret()`, rapport 11) ; export selon Q2 | fichier rouvert identique. **Écrit** ([rapport 19](19_modeleur_garder.md)), essayé sur les vraies cartes par Téo le 26/12 : tout est bon ([fiche](fiche_essai_garder.md)) |
| 5a **Assembler** | morceau relié, copie, couleur, symétrie ([rapport 20](20_modeleur_assembler.md)) | la pièce refaite à partir d'une demi-pièce ; essayé sur les vraies cartes par Téo le 27/12 : tout est bon ([fiche](fiche_essai_assembler.md)) |
| 5b **Placer** | insérer un `.OBJ`, tourner, agrandir | fait, essayé sur les vraies cartes le 27/12 : [rapport 21](21_modeleur_placer.md) |
| 6 **Plus gros** | tirer plus vite, 384 sommets | fait, essayé sur les vraies cartes le 27/12 : [rapport 23](23_tirer_plus_vite.md). Suite dans le [rapport 22](22_plus_de_faces.md) |

La pièce à l'étape 3 : contour de 16 points → extrusion → chanfrein devant → chanfrein derrière. Trois opérations suffisent.

Comme pour les autres étapes : un contrat, un banc écrit sans lire le code, puis ta fiche d'essai. Les étapes 1 et 2 sont le socle ; on peut s'arrêter après chacune avec quelque chose qui marche.

## 6. Choix de Téo (26/12/2026)

| # | Question | Choix |
|---|---|---|
| Q1 | Façon de travailler : **Blender** (on tire des sommets et des faces) ou **CAO** (contour, extrusion, chanfrein) ? | les deux gestes de base, sans historique modifiable des opérations |
| Q2 | Que faire des objets : les garder sur l'IM-1, les ouvrir dans Blender (`.OBJ`), les imprimer (`.STL`) ? | `.OBJ`, simple à écrire en texte |
| Q3 | Dimensions exactes tapées au clavier, ou à l'œil avec une grille ? Si exactes : quelle unité, et quelles cotes pour la pièce ? | grille, plus une valeur tapée au clavier ; 1/10 de mm |
| Q4 | Zoom : touches + et −, ou vraie molette (modifier la carte E/S) ? | **la molette**, que Téo fait ajouter dans une autre session (événement `MOLETTE`, [rapport 13](13_molette.md)) ; les touches + et − restent, au cas où sa souris n'envoie pas la molette |
| Q5 | Priorité : avant ou après `fiche_essai_phase4.md`, encore à passer, et la date du 4 janvier ? | la fiche d'abord : **passée le 26/12** |
