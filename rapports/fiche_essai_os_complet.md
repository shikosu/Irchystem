# Fiche d'essai : l'OS complet (rapports 28 à 38)

**Essayé par Téo sur les vraies cartes le 29/12/2026 (noyau `0f03`) : les trois séries sont bonnes**, résultats à la fin. Compte 45 minutes, en trois fois si tu veux : A est le plus important, B et C peuvent attendre.

**Seuls les fichiers de la microSD changent.** Les trois cartes gardent leurs bitstreams : `cpu_rapide_vid0.fs`, `es_molette.fs`, `gfx_v2_lignev_720.fs`.

## 0. Fabriquer et copier

> Tout se fabrique dans un **dossier à part** (`Irchystem-complet`) : ton dossier `Irchystem` n'est pas touché. Le modeleur à 512 faces ([rapport 28](28_modeleur_512.md)) est dedans.

**Le plus court : le paquet `Irchystem-carte.zip`** (donné par Claude avec cette fiche, pas dans le dépôt). `eteindre` sur l'IM-1, microSD dans le Mac, puis, dans le dossier décompressé :

```bash
sh installer.sh
```

Il sauvegarde toute la carte, copie, garde ton modeleur, vérifie et éjecte. S'il écrit « C'EST BON », passe directement au tableau A. Le reste de cette partie fait la même chose à la main.

Sur le Mac. Récupère cette version à part, et donne-lui les outils de l'IM-1 :

```bash
git clone -b claude/friendly-albattani-k2lesl https://github.com/shikosu/Irchystem ~/Documents/Irchystem-complet
```

```bash
mkdir -p ~/Documents/Irchystem-complet/build && ln -s ~/Documents/IM-1-irchystem ~/Documents/Irchystem-complet/build/im1k
```

Puis fabrique tout. La dernière ligne donne la liste des fichiers à enlever de la racine de la microSD.

```bash
cd ~/Documents/Irchystem-complet && sh outils/faire.sh vite && sh os/faire.sh && sh os/carte_mac.sh
```

Sur l'IM-1 : `eteindre`, attends l'écran d'arrêt, mets la microSD dans le Mac. **Garde une copie de la carte telle qu'elle est** : c'est ton retour en arrière.

```bash
cp -RX /Volumes/IM1 ~/Documents/IM1-sauvegarde
```

Copie les nouveaux fichiers :

```bash
cp -RX ~/Documents/Irchystem-complet/build/carte_sd/ /Volumes/IM1/
```

Enlève les huit programmes qui ont changé de place, sinon ils paraissent deux fois dans le menu :

```bash
cd /Volumes/IM1 && rm -f BRIQUES.IRX CARRE.IRX COMPTEUR.IRX ECHO.IRX FIL.IRX GRAND.IRX MINES.IRX SERPENT.IRX
```

Vérifie. Chaque ligne doit finir par `OK`.

```bash
dot_clean /Volumes/IM1; cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem-complet/build/carte_sd.sha256; cd ~
```

Puis éjecte :

```bash
diskutil eject /Volumes/IM1
```

> **Les `.BK2`, `.BK3` et `.BK4` vont toujours avec leur `.IRX`** (`TERMINAL`, `FICHIERS`, `EDIT`, `DESSIN`, `DEBUG`, `MODELE`). S'il en manque un, le programme le dit et ne plante pas.

## A. L'essentiel (15 minutes)

| # | Fais | Attendu |
|---|---|---|
| 1 | Allume | le bureau arrive comme avant, avec Bureaux, Horloge, Terminal, Vague et Lune |
| 2 | Terminal : `version` | `noyau 0f03` |
| 3 | `mem` | note les mots de pile du noyau jamais touchés (environ 4 000 dans l'émulateur) |
| 4 | **AltGr** avec 2 3 4 5 6 7 8 9 0 `)` `=` | ``~ # { [ | ` \ ^ @ ] }``. Dis si ton clavier est un Apple : la disposition est celle d'un PC |
| 5 | Déplace des fenêtres, vite, une vingtaine de fois, avec Lune et Vague ouvertes | la fenêtre se laisse prendre **à chaque fois** |
| 6 | Clic droit sur le fond, puis `JEUX >`, puis `< JEUX` | le menu s'ouvre du premier coup et reste ouvert ; les pages changent au même endroit |
| 7 | `fichiers`, tire son coin en bas à droite | un contour noir suit la souris sans laisser de trace, puis la fenêtre prend la taille |
| 8 | Dans Fichiers : + Doss. `ESSAI`, copie-y un gros fichier, et étire la fenêtre pendant la copie | l'avancement continue, le bureau vit, la copie finit |
| 9 | Supprime `ESSAI` | il demande avant ; le dossier part |
| 10 | `eteindre`, microSD dans le Mac, puis la commande ci-dessous | aucune erreur |

```bash
diskutil verifyVolume /Volumes/IM1
```

## B. Programmer (15 minutes)

| # | Fais | Attendu |
|---|---|---|
| 1 | `sh exemple.sh Téo` | l'exemple du shell va au bout ; Espace dans `more`, un nom et Entrée à la fin |
| 2 | `ls \| grep IRX \| wc` | trois nombres |
| 3 | `edit suivre.c` | le C est en couleurs |
| 4 | Change une ligne, Ctrl+Z, Ctrl+Y ; choisis du texte à la souris, Ctrl+C, Ctrl+V | rien ne se perd |
| 5 | F5 | `SUIVRE.IRX fait` |
| 6 | `ccd suivre.c`, puis `debug suivre` | le débogueur s'arrête sur la première ligne de `main` |
| 7 | F10 plusieurs fois, un clic dans la marge pour un point d'arrêt, F5 | il s'arrête dessus ; les variables changent |
| 8 | F6 pendant que le programme tourne | il s'arrête tout de suite |

## C. Le reste (15 minutes)

| # | Fais | Attendu |
|---|---|---|
| 1 | Réglages : change le fond, la vitesse de la souris, Enregistrer, puis S1 | tout est comme tu l'as réglé au redémarrage |
| 2 | Dessin : dessine, Ctrl+S, puis ouvre le `.BMP` sur le Mac | la même image |
| 3 | Copie une photo en `.BMP` (640 × 480 au plus) sur la carte ; Images | elle s'affiche, le bureau vit pendant la lecture |
| 4 | Copie un `.WAV` ; `musique` avec Lune ouverte, 2 minutes | **aucune coupure**, pas de grésillement ; `kill -9 musique` coupe le son |
| 5 | Les trois jeux, et la calculatrice en HEX | |
| 6 | Une vidéo, un GIF, le modeleur, VOIR | comme avant |
| 7 | Système, avec beaucoup de fenêtres | les pourcentages bougent ; « Fermer » ferme |

Pour le meilleur son, prépare le `.WAV` sur le Mac :

```bash
afconvert -f WAVE -d LEI16@15750 -c 1 morceau.mp3 MORCEAU.WAV
```

## Résultats sur les vraies cartes (Téo, 29/12/2026)

**Série A : tout marche.** Noyau `0f03` ; pile du noyau : 3 837 mots jamais touchés (3 905 dans l'émulateur) ; 1 691 520 mots graphiques libres ; AltGr juste ; `fsck` : code 0.

- A7 : les flèches ne bougeaient pas le curseur dans un nom, et « nom invalide » n'expliquait rien. Corrigé ([rapport 34](34_gestionnaire_de_fichiers.md) §9), pas encore essayé sur les cartes.
- A8 : quelques à-coups en étirant la fenêtre pendant une copie. À mesurer.
- A10 : `Free space in FSInfo block is unset` est normal : le noyau efface exprès ce compteur, qui n'est qu'une aide, dès qu'il écrit.

**Série B : tout marche** (shell, éditeur, `cc`, débogueur). B3 : les flèches ne se répétaient pas quand on restait appuyé. Corrigé dans le noyau `0f04` (`repetition()`, [rapport 05](05_noyau_et_fenetres.md) §6), pas encore essayé sur les cartes.

**Série C : « tout est bon »** (images, musique, réglages, Dessin, calculatrice, jeux, vidéo, GIF, modeleur).

## Si ça ne va pas

- **Une panne qu'on ne voit pas dans l'émulateur** est le vrai risque. Note le numéro de la ligne, ce que tu as fait juste avant, ce qui tournait à côté, et prends une photo de l'écran.
- L'écran se fige : dis si le pointeur bouge encore, et ce que montre le port série. S1 relance.
- **Retour en arrière** : remets sur la microSD le contenu de `~/Documents/IM1-sauvegarde`.

## Pas dans cet essai

La vidéo en vrai 640 × 360 (`IMV3`, rapport 39), encore en travaux.
