# Fiche d'essai : Irchystem sur les cartes

Cette fiche vient **après** les deux autres, dans cet ordre :

1. `~/Documents/IM-1-irchystem/build/irchystem/fiche_cpu_rapide.md`, étapes 1 à 4 et 3 bis : le nouveau cœur du CPU (`cpu_rapide_vid0.fs`, **livraison 3 du 23/12**, le fichier par défaut depuis le 23/12).
2. `~/Documents/IM-1-irchystem/build/irchystem/fiche_gfx_lignev.md` : la carte graphique avec `LINE_V`. Elle a été faite le 22/12, puis la v2 avec `LINE_V` a été essayée : à ne pas refaire. Il suffit de charger `gfx_v2_lignev_720.fs` (§0 ci-dessous).
3. Celle-ci : le bureau d'Irchystem.
4. Ensuite `rapports/fiche_essai_phase4.md` : les dossiers, `/BIN` et la carte pleine.

Irchystem a besoin du nouveau cœur : avec l'ancien, il s'arrête dès le départ (il se sert des instructions de l'ISA v1.2). Il faut un fichier de la livraison 3 (23/12). **Depuis le 23/12, c'est `cpu_rapide_vid0.fs`** (choix de Téo) : le réglage d'Irchystem, avec le cache de données, et l'image ne sort que par la carte graphique. `cpu_rapide_vid1.fs` reste le secours (§7) : il garde le HDMI de la carte CPU. Avec la livraison 1 (`538b7742`, celle du 22/12), le bureau marche, mais une écriture en RAM interne peut se perdre : c'est ce qui faisait rater `cc suivre.c` et `as suivre.s` (voir les résultats du 22/12, en bas). Pour vérifier le fichier :

```
shasum -a 256 ~/Documents/IM-1-irchystem/build/irchystem/cpu_rapide_vid0.fs
```

Il doit afficher `f4e91eae1dc93170503a207a136784ab5f1d3339611d07dc8ecb4dbe91e22d48`. Pour `cpu_rapide_vid1.fs`, le secours, l'empreinte est `50bfac1a2d38e838ba5e90e6425acc725e9f5e99a184e9d73587ea21afeab09e`. Il marche avec l'ancienne carte graphique comme avec la nouvelle. Sans `LINE_V`, le CPU calcule lui-même la 3D, un peu moins vite.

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
| Graphique | `gfx_v2_lignev_720.fs`, la v2 avec `LINE_V` : c'est la carte d'Irchystem depuis le 22/12 (commande ci-dessous). L'ancienne `gfx_lignev_720.fs` marche aussi. |
| CPU | `cpu_rapide_vid0.fs` de la livraison 3 du 23/12 (fiche CPU, §1). Le HDMI de la carte CPU reste noir : tout s'affiche sur l'écran de la carte graphique. Secours : `cpu_rapide_vid1.fs` (§7) |

Pour charger les cartes, la graphique d'abord, puis la CPU :

```
openFPGALoader -b tangnano20k --ftdi-serial 685377B6BD4D -m ~/Documents/IM-1-irchystem/build/irchystem/gfx_v2_lignev_720.fs
openFPGALoader -b tangnano20k --ftdi-serial 7488A869497B -m ~/Documents/IM-1-irchystem/build/irchystem/cpu_rapide_vid0.fs
```

Empreintes sha256 : `gfx_v2_lignev_720.fs` commence par `1f13c83e`, et `cpu_rapide_vid0.fs` par `f4e91eae`. Après un blocage, S1 ne suffit pas : il faut recharger les deux cartes, dans cet ordre.

**Les fichiers** sont prêts dans `build/carte_sd/` : 32 à la racine et 19 dans le dossier `BIN/`.
- le noyau `IRCHYS.IMX` (version `0x0802`), `DEMARRE.TXT` et `AIDE.TXT` ;
- les programmes `.IRX` du bureau, le Terminal et l'éditeur `EDIT.IRX` ;
- dans `BIN/`, les commandes en programmes : `WC`, `HEAD`, `CP`, `MKDIR`, `PS`… ;
- le compilateur `CC.IMX` et l'assembleur `AS.IMX`, avec les fichiers de `lib/` ;
- `SUIVRE.C`, un exemple à compiler sur la carte.

Ils viennent du commit `fbc47e1` (contrat 08, phase 4), vérifiés sur une copie propre. Toutes les suites de bancs passent sur les quatre cartes graphiques de l'émulateur (9, 10, v2, v2 avec `LINE_V`), avec l'émulateur réglé comme la livraison 3.

**Avant de copier, fais une image complète de la microSD.** Suis la §0 de `rapports/fiche_essai_phase4.md` : `diskutil list`, vérifier deux fois le numéro du disque, `dd`, comparer les empreintes, puis `fsck.fat -n -v`, et note **C**. Si quelque chose tourne mal, cette image remet la carte comme elle était.

Puis suis la §1 de la même fiche : vérifier les empreintes, copier avec `cp -RX build/carte_sd/ /Volumes/IM1/`, puis `dot_clean`. Voici ses commandes (remplace `IM1` par le vrai nom de la carte) :

```
cd build/carte_sd && shasum -a 256 -c ../carte_sd.sha256 && cd ../..
cp -RX build/carte_sd/ /Volumes/IM1/
dot_clean /Volumes/IM1
sync
diskutil eject /Volumes/IM1
```

Chaque ligne de `shasum` doit finir par `OK`. Sinon, ne copie rien et préviens Claude. La copie remplace `AS.IMX` : celui de la carte est aujourd'hui le `PACKD` de l'essai du 22/12, et il doit être remplacé. Les fichiers de diagnostic du 22/12 ne gênent rien : `ASD.IMX`, `PACK….IMX`, `DUMP…`, les `.BIN`… N'efface ce qui n'est pas dans `build/carte_sd/` qu'après avoir regardé la liste (`ls /Volumes/IM1`).

`dot_clean` peut écrire `Failed trying to change dir to .Spotlight-V100` et `.Trashes` (`Operation not permitted`) : c'est normal. Ces deux dossiers cachés appartiennent à macOS, qui refuse qu'on y entre ; `dot_clean` les saute et nettoie le reste. Ce qui compte, ce sont les `OK` de `shasum`.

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

1. **Déplacer** : appuie sur la barre de titre d'une fenêtre et glisse. La fenêtre suit, puis reste où tu la lâches. Essaie aussi vite que tu peux, sur la Vague : elle doit suivre sans « décrocher ». **Seuil de 3 px** (23/12) : clique sur une barre de titre, puis bouge la souris tout de suite après avoir lâché. La fenêtre ne doit pas bouger. Si tu appuies, tires de 1 ou 2 px puis lâches, elle ne doit pas bouger non plus.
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

Le module fait environ 25 px de large, à l'échelle du sol (105 px dans la maquette). **Téo a confirmé cette taille le 22/12, après l'avoir vue sur la carte** (choix L6).

## 6. Quitter

Clic droit sur le fond, puis « Quitter Irchystem ». Les fenêtres se ferment, et en une seconde au plus le moniteur revient avec `>`. Tape `LS` : il doit répondre normalement, et `SUIVRE.IRX` doit être dans la liste.

## 7. (Secours) Avec `cpu_rapide_vid1.fs`

Depuis le 23/12, la fiche se fait avec `vid0`. Si une section rate, recharge la carte CPU avec `vid1` (cache d'instructions seulement ; la carte CPU retrouve sa sortie HDMI), puis refais cette section :

```
openFPGALoader -b tangnano20k --ftdi-serial 7488A869497B -m ~/Documents/IM-1-irchystem/build/irchystem/cpu_rapide_vid1.fs
```

Si elle passe en `vid1` et pas en `vid0`, la panne vient du cache de données, ou de l'image passée par la carte graphique : note-le pour Claude. Avant le 23/12, cette section essayait `vid0`, et le reste de la fiche se faisait en `vid1` (voir les résultats plus bas).

## 8. Avec la carte graphique v2

C'est la carte refaite (rapport 18 d'IM-1-gfx), qui a déjà tourné sur tes cartes le 22/12 avec ses propres programmes. Ici, c'est Irchystem qui tourne dessus. Le noyau la reconnaît tout seul (registre `GFX_CAPS`) et envoie alors son texte en 1 mot par caractère au lieu de 7 (`GLYPH`). Cette v2 n'a pas `LINE_V` : la 3D de Vague et de Lune passe par le repli du noyau, plus lent (Lune et Vague ensemble : environ 24 images par seconde au lieu de 45, mesuré dans l'émulateur sur l'ancienne carte sans `LINE_V` ; pas encore mesuré sur la v2).

La carte CPU, la carte E/S et la microSD ne changent pas. Charge seulement la carte graphique, puis vérifie son empreinte (elle doit commencer par `f483b67d`) :

```
openFPGALoader -b tangnano20k --ftdi-serial 685377B6BD4D -m /Users/shikosu/Documents/IM-1-gfx/build/syn17/v2_720/gfx/impl/pnr/v2_720.fs
shasum -a 256 /Users/shikosu/Documents/IM-1-gfx/build/syn17/v2_720/gfx/impl/pnr/v2_720.fs
```

Puis appuie sur S1 (reset de la carte CPU) : Irchystem repart tout seul, comme au §1. Refais les §1 à §5.

**Ce qui doit être pareil qu'avec l'ancienne carte, au pixel près** : les titres des fenêtres (en gras pour la fenêtre active), les deux menus et leur ligne surlignée, le texte du Terminal, les accents (« Mettre en arrière », « Carré »). Pousse une fenêtre à moitié hors de l'écran, à gauche puis à droite : son titre doit être coupé net au bord, sans lettre qui manque ni lettre en trop.

**Ce qui change** : Vague et Lune plus lentes, et le départ un peu plus rapide (les polices ne sont plus coloriées au départ).

**Pour revenir à l'ancienne carte** : recharge `gfx_lignev_720.fs` comme dans la fiche graphique, §2.

**À noter pour Claude** : un titre ou un menu sans texte, des lettres décalées ou en double, des taches de couleur près des lettres, un bureau qui ne s'affiche pas.

## À renvoyer à Claude

- `PAIRA` et `PAIRES` (fiche CPU, § 3 bis) : la dernière ligne de chacun.
- Pour chaque section : OK, ou ce que tu as vu (photo de l'écran si possible).
- Le temps de `cc suivre.c`.
- Les deux chutes de Lune chronométrées (avec et sans la Vague).

## Résultats du 22/12 (`cpu_rapide_vid1.fs` corrigé, `gfx_lignev_720.fs`)

| Section | Résultat |
|---|---|
| CPU : `LIGNES`, `CODESDR` | OK |
| 1 à 3 : bureau, fenêtres, menu de fenêtre, menu du fond | OK |
| 3D | OK |
| 4 : `cc suivre.c` | **raté** : `SUIVRE.S:890: valeur hors limites` (voir plus bas) |
| 5 : Lune | OK ; taille du module gardée |
| 6 : Quitter | OK, le moniteur revient |
| 7 : `vid0` | le bureau et le Terminal marchent ; `cc suivre.c` est raté autrement |
| 8 : carte graphique v2 (`v2_720.fs`) et v2 avec `LINE_V` (`gfx_v2_lignev_720.fs`) | OK : texte, menus, titres coupés au bord, 3D ; un seul blocage, après un clic sur le fond, débloqué par S1 et pas revu ensuite |

**La panne de `cc`** vient du processeur, pas du compilateur. Le même `CC.IMX` donne le bon `SUIVRE.S` dans l'émulateur. Sur la carte, la faute revient à coup sûr, et toujours au même endroit :
- **en `vid1`**, 6 constantes de comparaison perdent leur bit 15 (`-1` devient `32767`) ;
- **en `vid0`**, les deux lignes `ADDI Rd,R0,-1` perdent leur retour à la ligne, puis `AS` se trompe dès la ligne 2.

Après la panne de `vid0`, il a fallu recharger la carte graphique, puis la CPU.

**Réparé par la livraison 3 (23/12).** Le défaut a été trouvé grâce à `PAIRA`. Un `SWX` dans la RAM interne ne s'écrivait pas du tout quand le port de la BSRAM passait d'une lecture dans la moitié haute (la pile) à une écriture dans la moitié basse, au même front. Chaque écriture part maintenant un front plus tard (rapport 03, §1). En simulation du Verilog, `cc suivre.c` et `as suivre.s` donnent le bon résultat (« 242 mots, 0 de variables »), en `vid1` comme en `vid0`, et aucune écriture ne part plus pendant que l'adresse change. Sur la carte, c'est confirmé le 23/12, en `vid1` comme en `vid0` (résultats plus bas).

**Les limites.** Avec 3 Vagues ouvertes, l'affichage commence à ralentir. Le CPU calcule chaque Vague à chaque image. Au-delà de 6 Vagues, on ne peut plus en ouvrir : les surfaces des fenêtres occupent environ 2 millions de mots de la carte graphique, et une Vague de 520 × 520 en prend environ 290 000. Avec 6 Vagues, ça ralentit, mais tout tourne.

## Résultats du 23/12 (livraison 3 : `cpu_rapide_vid1.fs` `50bfac1a`, puis `cpu_rapide_vid0.fs` `f4e91eae` ; `gfx_v2_lignev_720.fs`)

Le noyau du seuil de 3 px (`IRCHYS.IMX`, sha256 `de767046…`, commit `dda6747`) a été copié sur la microSD. Son empreinte a été relue sur la carte : elle est juste.

| Essai | Résultat |
|---|---|
| CPU : `PAIRA`, `PAIRES` (fiche CPU, § 3 bis) | OK |
| 4 : `cc suivre.c` | **passe** (raté le 22/12) ; durée non mesurée |
| Le reste de la fiche | « tout a l'air de marcher », d'après Téo, sans détail section par section |
| 2 : seuil de 3 px, point par point | OK : la souris bougée après le lâcher ne déplace pas la fenêtre ; 1 ou 2 px tirés non plus ; le glisser normal, même rapide, marche |
| 5 : chutes de Lune chronométrées | pas mesurées |
| `vid0` (livraison 3) | `PAIRA` et `PAIRES` OK ; **`cc suivre.c` passe** (raté autrement le 22/12) ; `SDRAMTST` : `RESULTAT : OK`, durée 0x2207 ms, soit 8 711 ms |

La panne de `cc` du 22/12 est donc réparée par la livraison 3, en `vid1` comme en `vid0`. Pour `SDRAMTST`, on n'a pas de durée de référence (ni en `vid1`, ni avec l'ancien cœur). Le chiffre reste plausible : les deux passages font 16,8 millions d'accès à la SDRAM (8 Mo écrits puis relus, deux fois), soit environ 520 ns par accès, une douzaine de cycles à 25,2 MHz, boucle comprise.

Après ces essais, Téo a choisi `vid0` comme fichier par défaut des fiches ; `vid1` reste le secours (§7).
