# Fiche d'essai : les anciennes vidéos (`IMV1`) dans une fenêtre

Contrat : [26_video_en_fenetre.md](26_video_en_fenetre.md) §4.6. Compte dix minutes. Les bitstreams et le noyau ne changent pas.

## 1. Copier les fichiers

`eteindre`, puis la microSD dans le Mac :

```
cp -X ~/Documents/Irchystem/build/video/{VIDEO.IRX,MEDIAS.IRX,AIDE.TXT} /Volumes/IM1/
diskutil eject /Volumes/IM1
```

La version d'avant (étape A1, celle qui marche) est dans `build/video/a1/`.

## 2. Essayer

Ferme chaque vidéo (**Échap**) avant d'ouvrir la suivante.

| # | Fais | Attendu |
|---|---|---|
| 1 | `medias &`, puis un clic sur `BADAPPLE.IMV` | noir et blanc, dans une fenêtre, avec une bande noire à gauche et à droite, et le son |
| 2 | `video tetoc.imv &` | 16 couleurs par cases, bandes noires aussi |
| 3 | `video teto5.imv &`, regarde une minute | 16 couleurs, toute la fenêtre remplie, fluide, son et image ensemble |
| 4 | pendant TETO5 : `lune &`, puis `vague &` | la vidéo reste fluide |
| 5 | pendant TETO5 : `cc suivre.c` | arrêt net, puis son et image repartent ensemble |
| 6 | **Espace** deux fois, puis **F**, puis une touche | pause et reprise ; plein écran depuis le début ; retour en pause |
| 7 | `video pyra-fli.imv &` jusqu'au bout | sans son ; titre `PYRA-FLI.IMV (fini)` |
| 8 | `video jami10.imv &` | les `IMV2` marchent toujours comme avant |

## 3. À me renvoyer

- Lignes 3 et 4 : fluide, ou des à-coups ?
- Les numéros qui ne donnent pas l'attendu, avec une photo si l'image est abîmée.

## 4. Résultat du 28/12/2026

Téo, sur les vraies cartes : tout est bon. `JAMI2.IMV` n'est pas sur sa carte : ligne 8 faite avec `JAMI44` et `JAMI10`.
