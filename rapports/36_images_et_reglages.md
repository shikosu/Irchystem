# 36. Dessin, Images, Réglages, Système (lots A2, A3 et A4)

**v1.0, 29/12/2026.** Contrat. Quatre programmes, sans changer le noyau. Il faut `version()` ≥ `0x0F01` ; sinon, un message et la fermeture. Fenêtres étirables quand c'est écrit (rapport 30 §2). Règles communes : [rapport 32](32_calcul_et_jeux.md) §1 (aspect, rien au repos).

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
- Pendant une lecture longue, l'avancement en % ; une autre touche ou Échap l'arrête. Le bureau reste vivant.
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
- Ctrl+Z et Ctrl+Y : 10 niveaux au moins sur une feuille de 400 × 300. Les copies vont dans les images cachées de la carte graphique (`cacher`) ou dans les banques, au choix après mesure.
- Remplir n'utilise pas de récursion et ne fige pas le bureau plus de 0,3 s d'affilée.
- Ctrl+S, Ctrl+O, Ctrl+N ; `dessin NOM.BMP`. Travail non enregistré : la question de l'éditeur (`o`, `n`, Échap), et `arret()`. Enregistrer passe par un fichier fermé juste ou abandonné : l'ancien n'est jamais perdu.

## 4. `REGLAGES.IRX`

- Fond : 12 couleurs toutes prêtes et trois curseurs rouge, vert, bleu ; vu tout de suite sur le bureau. Souris : un curseur de lente à rapide, avec une zone d'essai. Heure : `HH:MM`, réglable à la molette ou au clavier.
- **Enregistrer** écrit `REGLAGES.TXT` (rapport 30 §3) en gardant les lignes inconnues et les commentaires. **Annuler**, ou fermer sans enregistrer : tout revient comme à l'ouverture, sauf l'heure.
- `heure=` n'est écrite que si on coche « heure de départ » : sans horloge gardée par une pile, elle est fausse à chaque démarrage.

## 5. `SYSTEME.IRX`, le moniteur

- Une ligne par programme : nom, place, processeur en % sur la dernière seconde (barre), fenêtres, taille du code. Plus une ligne pour le noyau et l'attente, si on sait la mesurer ; sinon, le contrat est complété par ce qui se mesure vraiment.
- En bas : places, fenêtres, mémoire graphique (total et plus grand morceau), pile du noyau, durée depuis le départ, version, carte.
- Un clic choisit un programme ; « Fermer » lui envoie `FERMER` ; « Arrêter » demande, puis l'arrête de force (`terminer`). On ne s'arrête pas soi-même par ce bouton.
- Une mise à jour par seconde, moins de 2 % du processeur.

## 6. Vérifications

- `.BMP` : aller-retour avec la bibliothèque Pillow dans tous les formats, tailles impaires, largeurs de 1 à 9 ; 500 fichiers abîmés au hasard sans plantage ni lecture hors des tableaux.
- Dessin : chaque outil contre un modèle Python au pixel près ; annuler et refaire au hasard ; remplir un labyrinthe de 400 × 300 ; carte pleine à l'enregistrement.
- Réglages : `REGLAGES.TXT` relu par le noyau au démarrage suivant. Système : comparé à `ps` et `mem`.
