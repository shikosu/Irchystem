# 36. Dessin, Images, Réglages, Système (lots A2, A3 et A4)

**v1.2, 29/12/2026** (fonction 66, mémoire de Dessin, bureau vivant, §8). Contrat. Quatre programmes. Il faut `version()` ≥ `0x0F01`, et `0x0F02` pour Système ; sinon, un message et la fermeture. Fenêtres étirables quand c'est écrit (rapport 30 §2). Règles communes : [rapport 32](32_calcul_et_jeux.md) §1 (aspect, rien au repos).

## 1. Le format des images : `.BMP`

Le format de Windows, pour que les dessins s'ouvrent sur un Mac ou un PC, et l'inverse.

| | Écrit | Lu |
|---|---|---|
| Pixels | 16 bits RGB565 (`BI_BITFIELDS`, masques `F800 07E0 001F`), lignes de bas en haut | 1, 4, 8 bits avec palette ; 16 bits 555 et 565 ; 24 et 32 bits ; lignes de haut en bas (hauteur négative) aussi |
| Compression | aucune | aucune ; RLE : `format non reconnu` |
| Taille | celle du dessin | 1 280 × 1 280 au plus |

En-têtes de 40, 56, 108 et 124 octets lus ; 14 + 40 + 12 octets écrits. Couleur 8 bits → RGB565 par troncature, comme `rvb()`. Chaque ligne est complétée à 4 octets. Fichier coupé ou faux : un message, jamais de plantage, et ce qui était ouvert reste.

Code commun aux deux programmes dans `apps/images/bmp.c`.

## 2. `IMAGES.IRX`, la visionneuse

- `images [FICHIER.BMP]`, sinon la première image du dossier courant. Étirable ; 520 × 400 à l'ouverture.
- L'image garde ses proportions et tient dans la fenêtre, sans jamais être agrandie ; `1` : taille réelle, que l'on déplace en glissant ; `0` : ajustée. `+`, `−` et la molette : ½, 1, 2, 4 fois autour du pointeur.
- ← et → (ou Page haut, Page bas) : image d'avant et d'après du dossier, par ordre alphabétique, en boucle. Le titre donne `NOM  L×H  (3/12)`.
- Pendant une lecture longue, l'avancement en % ; une autre touche ou Échap l'arrête. Le bureau reste vivant : jamais plus de 0,1 s d'affilée, pour lire comme pour redessiner.
- `F` : présentation, une image toutes les 5 secondes, jusqu'à une touche.

## 3. `DESSIN.IRX`

```
+------+---------------------------------------+
|outils|                                       |
| [ ]  |            la feuille                 |
| [ ]  |                                       |
|traits|                                       |
+------+---------------------------------------+
| palette de 16 couleurs + couleur au choix    |
+----------------------------------------------+
```

- Feuille de 400 × 300 au départ ; `nouveau` demande la taille, 640 × 480 au plus. Elle défile si la fenêtre est plus petite.
- Outils : crayon, gomme, ligne, rectangle, ellipse (vides ou pleins), remplir, pipette, texte (une ligne, police 8 × 16), choisir un rectangle pour le déplacer, le copier ou l'effacer. Traits de 1, 2, 4 et 8 px. Bouton droit : la deuxième couleur.
- **Le crayon ne laisse pas de trous**, même à la souris rapide : chaque relevé est relié au précédent.
- Une forme se voit pendant qu'on la tire. Maj : ligne à 45°, carré, cercle.
- Ctrl+Z et Ctrl+Y : au moins **3 niveaux** quand chaque action couvre toute une feuille de 400 × 300, et 10 pour des actions ordinaires (un quart de la feuille au plus). **Dessin ne prend jamais plus de 800 000 mots de mémoire graphique**, feuille comprise, pour laisser vivre les autres fenêtres ; s'il en reste moins, il garde moins de niveaux. Une feuille de 640 × 480 a au moins 1 niveau.
- Remplir n'utilise pas de récursion et ne fige pas le bureau plus de 0,3 s d'affilée.
- Ctrl+S, Ctrl+O, Ctrl+N ; `dessin NOM.BMP`. Travail non enregistré : la question de l'éditeur (`o`, `n`, Échap), et `arret()`. **Lire et enregistrer avancent par tranches, le bureau vivant**, avec l'avancement en % : la lecture par secteurs sans flux ouvert (comme `medias.c`), l'écriture comme `FICHIERS.IRX` (rapport 34 §4). Enregistrer passe par un fichier fermé juste ou abandonné : l'ancien n'est jamais perdu.

## 4. `REGLAGES.IRX`

- Fond : 12 couleurs toutes prêtes et trois curseurs rouge, vert, bleu ; vu tout de suite sur le bureau. Souris : un curseur de lente à rapide, avec une zone d'essai. Heure : `HH:MM`, réglable à la molette ou au clavier.
- **Enregistrer** écrit `REGLAGES.TXT` (rapport 30 §3) en gardant les lignes inconnues et les commentaires. **Annuler**, ou fermer sans enregistrer : tout revient comme à l'ouverture, sauf l'heure.
- `heure=` n'est écrite que si on coche « heure de départ » : sans horloge gardée par une pile, elle est fausse à chaque démarrage.

## 5. `SYSTEME.IRX`, le moniteur

- Une ligne par programme : nom, place, processeur en % sur la dernière seconde (barre ; `temps_place()`, fonction 66 du noyau `0x0F02`, jamais une lecture de la mémoire du noyau), fenêtres, taille du code. Plus une ligne pour le noyau et l'attente, si on sait la mesurer ; sinon, le contrat est complété par ce qui se mesure vraiment.
- En bas : places, fenêtres, mémoire graphique (total et plus grand morceau), pile du noyau, durée depuis le départ, version, carte.
- Un clic choisit un programme ; « Fermer » lui envoie `FERMER` ; « Arrêter » demande, puis l'arrête de force (`terminer`). On ne s'arrête pas soi-même par ce bouton.
- Une mise à jour par seconde, moins de 2 % du processeur.

## 6. Vérifications

- `.BMP` : aller-retour avec la bibliothèque Pillow dans tous les formats, tailles impaires, largeurs de 1 à 9 ; 500 fichiers abîmés au hasard sans plantage ni lecture hors des tableaux.
- Dessin : chaque outil contre un modèle Python au pixel près ; annuler et refaire au hasard ; remplir un labyrinthe de 400 × 300 ; carte pleine à l'enregistrement.
- Réglages : `REGLAGES.TXT` relu par le noyau au démarrage suivant. Système : comparé à `ps` et `mem`.

## 7. Écarts et mesures (29/12/2026)

- **Dessin** : 799 232 mots de mémoire graphique au plus. Annuler : 4 niveaux plein cadre en 400 × 300, 14 pour un quart de feuille, 1 en 640 × 480. Fenêtre fixe de 592 × 450 : l'étirer perdrait la feuille, gardée dans la mémoire de la carte.
- **Remplacer un fichier** fige le bureau à la fermeture, le temps que le noyau rende l'ancienne chaîne de clusters : 0,16 s en 400 × 300, 0,6 s en 640 × 480. Supprimer un fichier de 614 Ko coûte autant. Accepté ici ; à découper dans le noyau si un autre programme en souffre.
- Lire une image de 640 × 480 en 24 bits : 2,5 s, bureau vivant.
- « Fermer » pendant un enregistrement attend la fin. Une réduction prend le pixel le plus proche, sans moyenne.
- Dans Dessin, Copier se fait par Ctrl au lâcher du rectangle choisi. La gomme peint avec la deuxième couleur.
- Réglages laisse intact un `REGLAGES.TXT` de plus de 2 500 octets, et le dit.

## 8. Après les bancs (29/12/2026)

`tests/apps/scenarios_images.py`, écrit sans lire les programmes : 44 scénarios, 810 vérifications justes, 8 échecs.

- **Temps d'affilée permis** : 0,1 s pour lire, enregistrer un fichier neuf et redessiner ; **0,2 s** au lancement d'un programme ; **0,3 s** pour une action de Dessin demandée d'un geste sur une grande surface (remplir, grand rectangle, annuler, refaire).
- **« Fermer » pendant un enregistrement** : retenu, et fait à la fin de l'enregistrement. Il était oublié.
- **Images** : une lecture arrêtée par Échap ou par une touche laisse la fenêtre vide avec `lecture arrêtée` ; la touche suivante d'affichage (`0`, `1`, zoom) ou un étirement **relit** l'image, au lieu de rester sur le vide.
- 555 vers 565 : le sixième bit de vert est libre.
