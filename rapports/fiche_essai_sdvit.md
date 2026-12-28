# Fiche d'essai : la vitesse de ta microSD

Contrat : [26_video_en_fenetre.md](26_video_en_fenetre.md) §3. Compte cinq minutes. `sdvit` **lit seulement** : il ne change rien sur la carte. Les bitstreams ne changent pas.

## 1. Copier le programme

Au Terminal d'Irchystem : `eteindre`. Attends l'écran d'arrêt, puis mets la microSD dans le Mac :

```
cp -X ~/Documents/Irchystem/build/video/SDVIT.IRX /Volumes/IM1/
diskutil eject /Volumes/IM1
```

Il faut aussi une grosse vidéo sur la carte, à la racine : `JAMI2.IMV` ou une autre de plus de 2 Mo.

## 2. Mesurer

Remets la carte, démarre l'IM-1, puis au Terminal :

| # | Tape | Attendu |
|---|---|---|
| 1 | `sdvit jami2.imv` | le bureau se fige environ 8 s (plus si ta carte est lente), puis 10 lignes s'affichent |
| 2 | la même chose, une 2e fois | des chiffres proches |
| 3 | `sdvit teto2.imv` (si tu l'as) | pareil, à un autre endroit de la carte |

Si tu lis `la carte ne repond pas comme prevu`, note le numéro de la faute.

## 3. Ce que donne l'émulateur, pour comparer

| | Carte presque sans délai | Carte lente simulée |
|---|---|---|
| D'un trait | 662 Ko/s | 242 Ko/s |
| Attente par secteur | 5 µs | 1 375 µs |
| Rafale de 16 | 659 Ko/s, 13 ms | 242 Ko/s, 33 ms |
| Rafale de 1 | 616 Ko/s, 1 ms | 236 Ko/s, 3 ms |

Les attentes en µs sont justes à environ 7 % près.

## 4. À me renvoyer

Une photo de l'écran après chaque mesure, ou les 10 lignes recopiées. Tu peux ensuite effacer le programme : `rm sdvit.irx`.

| Essai | D'un trait (Ko/s) | Attente moyenne / max (µs) | Secteurs à plus de 650 µs | Rafale de 16 (Ko/s, ms) |
|---|---|---|---|---|
| 1 (27/12, `jami44.imv`) | 663 | 2 / 343 | 0 | 644, 13 ms |
| 2 | | | | |
| 3 | | | | |
