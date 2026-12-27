# Fiche d'essai : la carte pleine sans gel, et le `GIF.IMX` en 65 536 couleurs

Contrats : [18_carte_pleine.md](18_carte_pleine.md) et [09_medias.md](09_medias.md) §10. Compte dix minutes pour la partie A. La partie B est plus longue, car il faut remplir la microSD.

**Seuls les fichiers de la microSD changent.** Les trois cartes gardent leurs bitstreams (`cpu_rapide_vid0.fs`, `es_molette.fs`, `gfx_v2_lignev_720.fs`).

## 0. Copier les fichiers

> **`IRCHYS.IMX` et `GIF.IMX` vont ensemble.** Le nouveau noyau refuse un `GIF.IMX` qui n'a pas la marque d'Irchystem. L'ancien noyau ne protège pas la mémoire de la carte graphique.

`eteindre`, attends l'écran d'arrêt, puis mets la microSD dans le Mac :

```
cd ~/Documents/Irchystem/build/carte_sd && shasum -a 256 -c ../carte_sd.sha256
cp -RX ~/Documents/Irchystem/build/carte_sd/ /Volumes/IM1/
cp -X ~/Documents/IM-1/FEMME.IMA /Volumes/IM1/FEMME16.IMA
cp -X ~/Documents/IM-1/convertis/FEMME640.IMA /Volumes/IM1/FEMME640.IMA
cp -X ~/Documents/IM-1/convertis/FEMME.IMA /Volumes/IM1/FEMMEHD.IMA
dot_clean /Volumes/IM1
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/carte_sd.sha256
cd ~ && diskutil eject /Volumes/IM1
```

Chaque ligne des deux vérifications doit finir par `OK`. Si la première a une erreur, ne copie rien. `dot_clean` peut se plaindre de `.Spotlight-V100` : c'est normal.

## A. Le GIF

| # | Fais | Attendu |
|---|---|---|
| 1 | `version` | `noyau 0d01` |
| 2 | `gif femme16.ima`, puis Espace | l'ancien format (16 couleurs) joue, puis le bureau revient |
| 3 | `gif femme640.ima`, puis Espace | 65 536 couleurs, 640 × 360 |
| 4 | `gif femmehd.ima`, puis Espace | 65 536 couleurs, 1280 × 720 ; le bureau revient, l'IM-1 **ne redémarre pas** |
| 5 | Ouvre Lune et Carré, et `femme16.ima` dans Médias (en fenêtre). Puis, au Terminal, `gif femmehd.ima` et Espace | un peu d'attente avant et après (2,6 s en tout au plus, d'après le calcul) ; puis textes, pointeur et fenêtres intacts |
| 6 | Dans Médias, joue `FEMMEHD.IMA` | il passe en plein écran ; une touche ramène le bureau |

## B. La carte pleine

Sur le Mac, comme la dernière fois :

```
cd ~/Documents/Irchystem
python3 outils/carte_pleine.py sauve
python3 outils/carte_pleine.py remplit
diskutil eject /Volumes/IM1
```

Sur l'IM-1, juste après un démarrage :

| # | Tape | Attendu | Dans l'émulateur |
|---|---|---|---|
| 1 | `cp src.txt old.txt`, puis `o` s'il demande | une **montre** à la place de la flèche, puis `OLD.TXT : carte pleine` | 13 s (avant : 84 s) |
| 2 | la même chose | le même message, presque tout de suite | moins de 1 s |
| 3 | `cat src.txt > old.txt` | pareil | moins de 1 s |
| 4 | `wc old.txt` | la même taille que celle donnée par `remplit` : l'ancien fichier est intact | |
| 5 | `cp petit.txt ok1.txt` | ça marche : un petit fichier tient encore | |
| 6 | `df` | la montre, puis la place qui reste | |
| 7 | `eteindre` | l'écran d'arrêt | |

Chronomètre la ligne 1. **N'efface rien sur l'IM-1.** Puis, sur le Mac :

```
cd ~/Documents/Irchystem
python3 outils/carte_pleine.py verifie
```

Si la fin dit `TOUT EST BON.`, et seulement dans ce cas : `python3 outils/carte_pleine.py nettoie`.

## Si quelque chose ne va pas

- `GIF.IMX : erreur, pas prevu pour Irchystem` : c'est un autre `GIF.IMX` qui est sur la carte. Refais la §0.
- L'IM-1 redémarre, ou l'écran est abîmé : photo, et note quelles fenêtres étaient ouvertes.
- La montre reste plus d'une minute : photo, puis S1.

## À renvoyer à Claude

Le numéro des lignes qui ne vont pas, l'attente de A5 et le temps de B1.
