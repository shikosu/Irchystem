# Fiche d'essai : Irchystem sur les cartes

Cette fiche vient **après** les deux autres, dans cet ordre :

1. `~/Documents/IM-1-irchystem/build/irchystem/fiche_cpu_rapide.md`, étapes 1 à 4 : le nouveau cœur du CPU (`cpu_rapide_vid1.fs`).
2. `~/Documents/IM-1-irchystem/build/irchystem/fiche_gfx_lignev.md` : la carte graphique avec `LINE_V` (`gfx_lignev_720.fs`).
3. Celle-ci : le bureau d'Irchystem.

Irchystem a besoin du nouveau cœur : avec l'ancien, il s'arrête dès le départ (il se sert des instructions de l'ISA v1.2). Il marche avec l'ancienne carte graphique comme avec la nouvelle. Sans `LINE_V`, le CPU calcule lui-même la 3D, un peu moins vite.

Rien ne passe par le port série de la carte CPU : tout se fait par la microSD, le clavier et la souris.

Les commandes se tapent dans un Terminal du Mac :

```
cd ~/Documents/Irchystem
```

## 0. Préparer la microSD

**Les cartes** :

| Carte | Ce qui est chargé |
|---|---|
| E/S | `es_souris.fs`, comme aujourd'hui, avec le clavier et la souris branchés dessus |
| Graphique | `gfx_lignev_720.fs` (fiche graphique, §2) |
| CPU | `cpu_rapide_vid1.fs` (fiche CPU, §1) |

**Les fichiers** sont prêts dans `build/carte_sd/`. Il y en a 28 :
- le noyau `IRCHYS.IMX` et `DEMARRE.TXT` ;
- les programmes `.IRX` ;
- le compilateur `CC.IMX` et l'assembleur `AS.IMX`, avec les fichiers de `lib/` ;
- `SUIVRE.C`, un exemple à compiler sur la carte.

Ils viennent du commit `ab831f9` (menu de la fenêtre, contrat 05 v0.7), vérifié sur une copie propre : toutes les suites de bancs passent.

Vérifie qu'ils n'ont pas changé :

```
cd build/carte_sd && shasum -a 256 -c ../carte_sd.sha256 && cd ../..
```

Chaque ligne doit finir par `OK`. Sinon, ne copie rien et préviens Claude.

Mets la microSD dans le Mac. Elle apparaît sous un nom (ici `IM1` : remplace-le par le vrai nom). Copie les fichiers à la racine, à côté de ceux qui y sont déjà, puis éjecte-la :

```
cp -X build/carte_sd/* /Volumes/IM1/
diskutil eject /Volumes/IM1
```

Remets la microSD dans la carte CPU.

## 1. Le bureau apparaît

Appuie sur S1 (reset de la carte CPU) et ne touche à rien. Le moniteur écrit son message d'accueil et `>`. Une seconde plus tard, il lance Irchystem tout seul (fiche CPU, §5). Si tu restes sur `>`, tape :

```
RUN IRCHYS.IMX
```

**Ce que tu dois voir** :
- l'écran devient bleu, et le pointeur de la souris apparaît au milieu ;
- cinq fenêtres s'ouvrent l'une après l'autre, en cascade à partir du coin en haut à gauche : Bureaux, Horloge, Terminal, Vague, Lune ;
- l'Horloge donne une heure (elle part de 00:00:00, il n'y a pas de pile) et sa trotteuse rouge avance d'un cran par seconde ;
- la Vague ondule sans à-coups ;
- Lune montre son sol en fil de fer et le module en haut.

Compare avec la maquette, `maquettes/bureau_1280x720.png`. Les fenêtres ne sont pas à la même place, et c'est normal : la maquette les a rangées à la main.

**Si ça rate :**
- Écran noir ou figé, ou retour à `>` : note ce qui est à l'écran (une photo). Appuie sur S1 en tenant Échap pour revenir au moniteur. Tape `LS` pour vérifier que `IRCHYS.IMX`, `DEMARRE.TXT` et les `.IRX` sont sur la carte.
- Le bureau est bleu, mais sans fenêtre : `DEMARRE.TXT` manque ou n'est pas lu. Fais un clic droit sur le fond (§3) pour voir si le menu les propose.
- Le pointeur ne bouge pas : vérifie que `SOURIS.IMX` marche encore (fiche CPU, §2).

## 2. Les fenêtres à la souris

1. **Déplacer** : appuie sur la barre de titre d'une fenêtre et glisse. La fenêtre suit, puis reste où tu la lâches. Essaie aussi vite que tu peux, sur la Vague : elle doit suivre sans « décrocher ».
2. **Passer devant** : clique sur une fenêtre à moitié cachée. Elle passe devant, et son titre passe en gras (celui de l'ancienne fenêtre active redevient simple).
3. **Le menu de la fenêtre** : place Bureaux pour qu'une autre fenêtre la recouvre en partie, puis clique sur le petit bouton à gauche de sa barre de titre. Bureaux passe devant, et un petit menu s'ouvre sous le bouton, avec deux lignes : « Mettre en arrière » et « Fermer ».
   - Clique sur « Mettre en arrière » : Bureaux passe derrière les autres fenêtres, et celle qui est maintenant devant prend le titre en gras.
   - Rouvre le menu, puis clique à côté (ou appuie sur Échap) : il se ferme sans rien faire.
   - Rouvre-le encore et clique sur « Fermer » : la fenêtre disparaît.
   - Tu peux aussi appuyer sur le bouton, glisser jusqu'à une ligne et lâcher : la ligne est choisie.
4. **Changer de bureau** : dans Bureaux, si elle est encore ouverte (sinon relance-la par le menu, §3), clique sur un autre carré. Les fenêtres disparaissent ; reviens au premier carré et elles reviennent.

**À noter pour Claude** : une fenêtre qui laisse une trace en bougeant, un pointeur qui « saute », un clic qui ne fait rien.

## 3. Le menu du fond

Fais un clic droit sur le fond bleu. Un menu s'ouvre à cet endroit, ou un peu plus haut s'il ne tient pas en dessous. Il contient, dans l'ordre :
- les cinq programmes de `DEMARRE.TXT` : Bureaux, Horloge, Terminal, Vague, Lune ;
- les autres `.IRX` de la microSD, en majuscules et sans `.IRX`, dans l'ordre où ils sont sur la carte : CARRE, COMPTEUR, ECHO, FIL, GRAND, plus ceux qui y étaient déjà avant ta copie ;
- « Quitter Irchystem ».

Si une ligne au nom bizarre apparaît, comme `_CARRE~1`, c'est un fichier caché laissé par le Mac sur la carte : il ne se lance pas et ne gêne rien. Note-la pour Claude.

- Clique sur « Horloge » : une deuxième Horloge s'ouvre.
- Rouvre le menu et appuie sur Échap : il se ferme sans rien lancer.

## 4. Le Terminal

Clique dans le Terminal, puis tape ces commandes, chacune suivie d'Entrée :

| Tape | Ce que tu dois voir |
|---|---|
| `aide` | la liste des commandes |
| `ls` | les fichiers de la microSD, deux par ligne, avec leur taille |
| `heure 08:30` puis `heure` | `08:30:00` (à peu près) ; l'Horloge passe à 8 h 30 |
| `cat demarre.txt` | les cinq lignes `Nom=FICHIER.IRX` |
| `cc suivre.c` | le compilateur tourne **sur l'IM-1** pendant quelques secondes, puis une ligne comme `242 mots, 0 de variables` et l'invite `irchystem>` revient |
| `suivre` | une fenêtre « Suivre » s'ouvre : un carré rouge suit le pointeur quand il est dans la fenêtre |

Ouvre ensuite le menu du fond (clic droit sur le fond bleu) : une ligne SUIVRE y est apparue, et elle lance la même fenêtre.

`cc suivre.c` est l'essai le plus important de cette fiche : c'est le C d'Irchystem compilé sur l'IM-1 lui-même. Note le temps qu'il prend (au chronomètre, à la seconde près).

Les flèches ↑ et ↓ rappellent les commandes d'avant.

**Si ça rate :** recopie pour Claude ce que le Terminal a écrit (une photo suffit). Si le bureau se fige pendant `cc`, attends 30 secondes avant d'appuyer sur S1.

## 5. Lune

Clique sur la fenêtre Lune, puis clique dedans ou appuie sur Espace : la partie commence. Le module tombe.
- **Clavier** : ↑ ou Espace pousse, ← et → penchent le module.
- **Souris** : le bouton gauche pousse ; le module penche vers le pointeur quand il est à plus de 16 px à côté de lui.
- But : se poser sur l'aire (le carré de 3 × 3 cases) doucement, presque droit. On lit « Posé ! » ou « Écrasé ».

Avec la Vague ouverte à côté, le jeu doit aller à la même vitesse que seul : une chute sans pousser dure environ **30 secondes** du départ au sol. Chronomètre-la une fois avec la Vague et une fois sans (ferme la Vague, puis relance-la par le menu).

**Question pour toi** : le module fait environ 25 px de large, à l'échelle du sol. Dans la maquette, il en fait environ 105. Dis à Claude si tu le veux plus gros (il faudrait alors une aire plus grande ou une caméra plus proche).

## 6. Quitter

Clic droit sur le fond, puis « Quitter Irchystem ». Les fenêtres se ferment, et en une seconde au plus le moniteur revient avec `>`. Tape `LS` : il doit répondre normalement, et `SUIVRE.IRX` doit être dans la liste.

## 7. (Facultatif) Avec `cpu_rapide_vid0.fs`

C'est le réglage prévu pour Irchystem : la carte CPU n'a plus de sortie vidéo, et le cache de données est en service. Charge-le comme au §6 de la fiche CPU, puis refais les §1, §2 et §5. Tout doit être pareil, un peu plus fluide.

## À renvoyer à Claude

- Pour chaque section : OK, ou ce que tu as vu (photo de l'écran si possible).
- Le temps de `cc suivre.c`.
- Les deux chutes de Lune chronométrées (avec et sans la Vague).
- Ta réponse sur la taille du module.
