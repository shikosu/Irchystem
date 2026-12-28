# Rapport 26 : la vidéo dans une fenêtre

> Contrat. Statut : **v0.2, 27/12/2026 : choix V1 à V7 et P1 à P5 validés par Téo (« ok pour tout »). Mesure de la microSD faite sur la vraie carte (§3) : étape A sans matériel.** Rouvre le choix M4 du rapport 09. Rien n'est codé, sauf le programme de mesure `SDVIT` (§3).
> Fini quand : une vidéo joue avec le son dans une fenêtre de 640 × 360, sur les vraies cartes, pendant que le bureau répond.

## 1. Les choix de Téo (27/12)

| # | Sujet | Choix |
|---|---|---|
| V1 | Taille de l'image | 640 × 360 |
| V2 | Ordre | mesurer la microSD, puis **A** (les `.IMV` actuels, agrandis 2 fois), puis **C** (nouveau format en vrai 640 × 360) |
| V3 | Programmes en arrière-plan | ralenti automatique : normal, 1 tour sur 4, 1 sur 8, pause en dernier recours |
| V4 | Commande longue (`cc`, `cp`, `cat`…) pendant une vidéo | pause propre, puis reprise au même endroit |
| V5 | Fenêtre entièrement cachée, ou sur un autre bureau | la vidéo se met en pause |
| V6 | Matériel | modifiable si le gain est réel, donc après les mesures |
| V7 | Format | reconversion permise ; les `.IMV` actuels doivent toujours se lire |

## 2. Ce que les études ont montré

Tout vient de l'émulateur, de simulations ou de calculs. Seule la vitesse de la microSD est mesurée sur la vraie carte (§3).

| Sujet | Résultat |
|---|---|
| CPU, `IMV2` en plein écran | 42 à 53 % en moyenne, 57 % au pire ; les trois quarts ou plus sont la lecture de la microSD |
| Débit des vidéos `IMV2` | 345 Ko/s au plus sur une seconde |
| File de son | 1 024 mots, soit 130 ms (le commentaire « 260 ms » de `film.asm` est faux) |
| Carte graphique, 30 images/s, bureau compris | A : environ 21 ms sur 33 ; C : environ 20 ms |
| Lune et Vague à pleine vitesse en plus | 30 images/s ne tiennent pas : d'où V3 |
| Fidélité à l'original (PSNR), même budget | A : 29 à 33 dB ; C : 34 à 39 dB |
| 480 × 270 agrandi | écarté : 82 % de la carte graphique, 0 à 1 dB de mieux que A |

**L'émulateur sous-estime les `BLIT` pendant que le bureau s'affiche** (Lune et Vague : environ 8 ms, contre 12,6 en simulation du Verilog). Un « 0 image en retard » dans l'émulateur ne suffit donc pas.

## 3. Étape 0 : mesurer la microSD

`sdvit FICHIER` (`tests/video/sdvit.c`) lit 2 Mo d'un trait, puis par rafales de 32 à 1 secteurs. Il n'écrit rien. Fiche : [fiche_essai_sdvit.md](fiche_essai_sdvit.md).

La part du CPU prise par la lecture est environ 345 / débit. Le décodage et le son demandent encore 5 à 25 %.

| Débit mesuré | Lecture seule, au pire | Suite |
|---|---|---|
| 550 Ko/s ou plus | 63 % ou moins | A sans matériel |
| de 400 à 550 Ko/s | 63 à 86 % | A possible, mais serré : microSD à 12,6 MHz conseillée |
| moins de 400 Ko/s | plus de 86 % | le matériel d'abord (DMA de la microSD vers la SDRAM) |

Ces bornes sont calculées. Quelques secteurs très lents ne gênent pas si le tampon du §4 est plein.

**Résultat sur la carte de Téo (27/12, `JAMI44.IMV`, un essai) : A sans matériel.**

| | Vraie carte | Émulateur |
|---|---|---|
| D'un trait | **663 Ko/s** | 662 Ko/s |
| Attente par secteur, moyenne / max | 2 / 343 µs | 5 / 5 µs |
| Secteurs à plus de 650 µs | 0 sur 4 096 | 0 sur 4 096 |
| Rafale de 32 | 653 Ko/s, 25 ms | 661 Ko/s, 25 ms |
| Rafale de 16 | 644 Ko/s, 13 ms | 659 Ko/s, 13 ms |
| Rafale de 8 | 625 Ko/s, 7 ms | 656 Ko/s, 7 ms |
| Rafale de 4 | 591 Ko/s, 4 ms | 650 Ko/s, 4 ms |
| Rafale de 2 | 534 Ko/s, 2 ms | 638 Ko/s, 2 ms |
| Rafale de 1 | 446 Ko/s, 2 ms | 616 Ko/s, 1 ms |

Ouvrir une rafale coûte plus cher sur la vraie carte : le lecteur prend 8 secteurs ou plus par rafale.

## 4. Étape A : lire les `.IMV` actuels en fenêtre

**Le lecteur** est un programme `.IRX` : C pour la fenêtre, assembleur pour la lecture et le décodage. À chaque tour :

```
 microSD --rafale--> tampon SDRAM --> son --> file de la carte E/S
 (CMD18...CMD12)     (avance)     \-> blocs --> image cachée 320 x 180
                                                 | agrandie 2 fois (textures)
                                                 v
                                      surface de la fenêtre --montrer()--> bureau
```

- **microSD** : la commande est toujours finie avant de rendre la main. Le moniteur ne sert qu'à trouver le premier cluster, comme dans « Médias ».
- **Mémoire graphique** : `cacher(f, 1)`, soit 460 800 mots avec la surface. Le lecteur n'écrit jamais dans l'écran, donc une fenêtre déplacée ou recouverte ne demande rien de plus.
- **Horloge** : le son. La carte graphique a son propre quartz et dériverait.
- **Retard** : on ralentit les autres, puis on ne montre pas l'image en retard. Tampon vide : arrêt net, puis reprise avec 0,5 s d'avance. Une image doit toujours être décodée, car la suivante en dépend.
- **`IMV1`** (16 couleurs) : converti par le CPU, puis agrandi. 256 × 144 donne 640 × 360 ; 256 × 192 donne 480 × 360 avec des bandes noires. Coût pas encore mesuré.

### 4.1 Ce que voit l'utilisateur (lot A1 : `IMV2`)

- Un clic sur un `.IMV` de marque `IMV2` dans « Médias », ou `medias NOM.IMV &`, lance **`VIDEO.IRX`** (à la racine de la carte) avec le nom du fichier. On peut aussi taper `video NOM.IMV &`. Un `IMV1` reste en plein écran, par `PLAY.IMX`, jusqu'au lot A2. Sans `VIDEO.IRX` sur la carte, « Médias » joue en plein écran comme avant.
- La fenêtre a une zone utile de 640 × 360. Chaque pixel de la vidéo y fait exactement 2 × 2. Les lignes 180 à 183 du fichier ne se voient pas.
- **Titre** : le nom du fichier (sans dossier, en majuscules), puis ` (pause)`, ` (fini)` ou rien quand la vidéo joue.
- **Espace** : pause, puis reprise au même mot de son et à la même image. À la fin, la dernière image reste ; Espace repart du début. **Échap** ou « Fermer » : la fenêtre se ferme et le son s'arrête. **F** : plein écran par `FILM.IMX`, **depuis le début** (un `.IMV` ne permet pas de partir du milieu) ; au retour, la fenêtre est en pause là où elle en était, et les mots de son qui attendaient dans la file (`FILM.IMX` la vide) y sont remis.
- **Cachée** (sur un autre bureau, ou recouverte en entier par d'autres fenêtres) : la lecture s'arrête, le titre ne change pas, et elle repart seule quand un pixel de l'image redevient visible. Une pause demandée par Espace reste une pause.
- Fichier absent, d'un autre format ou deuxième vidéo : un message sur la sortie, code 1, pas de fenêtre. Fichier abîmé ou coupé : la dernière image juste reste, titre `NOM (erreur)`, le son s'arrête, l'OS n'est pas touché.

### 4.2 Le son et le temps

- Les mots de son du fichier arrivent à la carte E/S **tous, dans l'ordre, une seule fois**, quoi que fassent les autres programmes. Après un programme qui a gardé la main plus de 130 ms, il y a donc un silence, puis la suite exacte : c'est la pause propre de V4, sans rien demander au noyau. Pendant le blocage, la file a joué jusqu'à 4 images de son de plus que l'écran : le son ne repart que quand l'image l'a rattrapé.
- L'image k est due quand son premier mot de son est joué ; elle est préparée 0,3 à 1,5 balayage plus tôt, le temps que le bureau l'affiche. Deux seuils, sinon les images d'un film à 30 images/s resteraient tantôt 1, tantôt 3 balayages. Un film sans son suit l'horloge du système. En retard, les images sont décodées mais seule la dernière due est montrée.

### 4.3 Le noyau : fonction 61, `version()` = 0x0E01

`int priorite(int m, unsigned ch, unsigned cl)` : l'appelant est le lecteur de vidéo, et lit le fichier dont le premier cluster est (ch, cl).

| m | Effet sur les autres programmes |
|---|---|
| 0 | aucun |
| 1 | un tour sur 4 |
| 2 | un tour sur 8 |
| 3 | aucun tour |
| −1 | l'appelant n'est plus le lecteur |

- Rend 0 ; −9 si un autre programme est déjà le lecteur ; −10 si m est hors de −1 à 3. La fin du lecteur, normale ou forcée, vaut −1.
- **Jamais ralentis** : un programme qui a un `FERMER` en attente ; tout le monde pendant un arrêt demandé ; et, sauf pour m = 3, le programme de la fenêtre active et ses enfants attachés.
- Un tour sauté ne perd rien : les événements restent dans la file. Une commande de `/BIN` tapée au Terminal est un programme comme un autre : à m = 3 elle attend aussi.
- Tant qu'il y a un lecteur, `fichier_op(2)` (créer, remplacer) et `fichier_op(3)` (supprimer) sur **ce** fichier rendent −9, et le fichier reste intact. Le lire, le copier et le renommer restent permis.

### 4.4 Le lecteur

- Tampon : les 14 banques libres de sa place, soit 448 secteurs, environ 0,65 s au pire débit. Départ et reprise après un tampon vide : à partir de 336 secteurs, ou du fichier entier.
- Ralenti choisi à chaque tour d'après le tampon (la moitié, le quart, le huitième), et au moins 1 pendant une seconde après une image en retard ; si le retard dure, 2. Jamais 3 pour un retard : la fenêtre active n'est arrêtée que si le tampon est presque vide.
- Carte graphique : `cacher(f, 1)`. Dans l'image cachée, alignées sur une page : 2 images de travail de 512 × 184 (23 pages chacune), puis une rangée de 5 tuiles de 64 × 64 (5 pages).

### 4.5 Résultats dans l'émulateur (étape A)

`JAMI10` et `JAMI44`, chaque balayage comparé au film, au pixel près :

| Cas | Images manquées sur 281 | Son |
|---|---|---|
| Seul, microSD comme la vraie (662 Ko/s) | 0 ; 2 balayages par image | identique |
| Seul, microSD à 494 Ko/s | 0 | identique |
| Avec Lune, Vague et Horloge, 662 Ko/s | 5, cadence de 1 à 4 balayages | identique |
| Avec les trois, 494 Ko/s | 13 | identique |
| Seul, microSD à 242 Ko/s (trop lente pour ce film) | une sur trois, avec des arrêts | identique, avec des silences |

L'émulateur est optimiste sur les `BLIT` : seul l'essai sur les cartes ([fiche](fiche_essai_video.md)) dira la vraie cadence.

### 4.6 Lot A2 : les `IMV1` en fenêtre (contrat)

Format : en-tête de `outils/mkimv.py` d'IM-1 ; décodeur de référence : `read_imv()`. Tout le §4.1 à 4.3 vaut aussi pour eux, sauf ce qui suit.

- **Ouverture** : comme un `IMV2` (« Médias », `medias NOM.IMV &`, `video NOM.IMV &`). Sans `VIDEO.IRX`, « Médias » joue en plein écran par `PLAY.IMX`. **F** lance `PLAY.IMX`.
- **Formats lus** (mot 9) : 1 bit par pixel, 256 × 192 (encre et fond du mot 10) ; 1 bit avec 2 couleurs par case de 8 × 8 (bit 1) ; 4 bits par pixel, 256 × 144 (bit 2), avec ou sans palette du fichier (bit 3), avec ou sans double tampon (bit 4). Sans palette : les 16 couleurs CGA. Une couleur de 4 bits par canal `n` devient `n × 17`, puis RGB565 par troncature. Une autre combinaison ou d'autres dimensions : « pas une vidéo », code 1, pas de fenêtre.
- **Image** : 256 × 144 remplit les 640 × 360 (2,5 fois). 256 × 192 donne 480 × 360 au milieu (1,875 fois), avec 80 colonnes noires de chaque côté. Au plus proche : le pixel d'écran `x` montre le pixel `(x + 0,5) / échelle` du fichier ; à la frontière exacte entre deux pixels, l'un ou l'autre.
- **Son et temps** : l'enregistrement 0 porte le son des images 0 et 1, l'enregistrement k celui de l'image k + 1. L'image k est donc due une durée d'image avant la fin du son des enregistrements précédents ; l'image 0, au premier mot. Sans son : l'horloge du système.
- **Fichier abîmé** : un jeton qui déborde de l'image, ou un jeton de type 3 avant la fin, vaut `NOM (erreur)`.
- **Décodage** : un jeton « saute » laisse les pixels en place. En 4 bits et en 1 bit simple, les jetons s'écrivent donc droit dans l'image de travail de la carte graphique, sans copie de l'image en mémoire. Le double tampon devient les deux images de travail. En couleur par case, l'image et les couleurs sont gardées dans la 14e banque du tampon, et seules les cases touchées sont redessinées.

Sous 15 images/s, l'enregistrement d'une image ne tient plus dans la file de son : l'image peut avoir jusqu'à une durée d'image de retard, comme dans `PLAY.IMX`.

**Résultats dans l'émulateur** : 10 s des six vrais films, chaque balayage exact au pixel près ; seul, 0 image manquée ; avec Lune, Vague et Horloge, 1 à 10 images manquées sur 285. Bancs V30 à V48.

## 5. Étape C : le format `IMV3`, 640 × 360 natif

Même principe de blocs 8 × 8 qu'`IMV2`, avec 3 600 blocs numérotés sur 12 bits. Le convertisseur garde le budget actuel : 5 500 mots et 520 000 cycles par image. Les scènes très animées peuvent montrer des blocs un instant. Un contrat détaillé viendra après l'essai de A sur les cartes.

## 6. Validé par Téo (27/12, « ok pour tout »)

| # | Question | Choix |
|---|---|---|
| P1 | Comment ouvrir une vidéo en fenêtre ? | un clic dans « Médias », ou `medias NOM.IMV &` ; `play` reste en plein écran |
| P2 | Commandes dans la fenêtre | Espace : pause ; F : plein écran ; Échap : fermer |
| P3 | La fenêtre active est-elle ralentie aussi ? | non, sauf si le tampon est presque vide |
| P4 | Combien de vidéos à la fois ? | une seule, car il n'y a qu'une file de son |
| P5 | Effacer ou remplacer la vidéo en cours de lecture | refusé, avec un message |

## 7. Vérifications prévues

- Images de la fenêtre comparées au décodeur du Mac ; son sans coupure ; fenêtre déplacée, recouverte, à moitié hors de l'écran, cachée.
- Avec Lune, Vague, Horloge et un GIF ouverts ; `cc`, `cp`, `cat`, `ls` pendant la lecture ; fichiers coupés ou faux.
- Émulateur avec la latence de microSD mesurée au §3, et des `BLIT` recalés.
- Fiche d'essai sur les vraies cartes avant de commencer C.
