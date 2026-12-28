# Fiche d'essai : la vidéo dans une fenêtre

Contrat : [26_video_en_fenetre.md](26_video_en_fenetre.md) §4. Compte vingt minutes. **Les trois bitstreams ne changent pas.** Tes `.IMV` non plus.

## 1. Copier les fichiers

Au Terminal d'Irchystem : `eteindre`. Attends l'écran d'arrêt, puis mets la microSD dans le Mac :

```
cp -X ~/Documents/Irchystem/build/video/{IRCHYS.IMX,VIDEO.IRX,MEDIAS.IRX,AIDE.TXT} /Volumes/IM1/
diskutil eject /Volumes/IM1
```

Pour revenir en arrière : les mêmes fichiers d'avant, sauf `VIDEO.IRX`, sont dans `build/video/avant/`.

## 2. Essayer

`JAMI44.IMV` et `TETO10.IMV` durent 10 s ; une vidéo plus longue (`JAMI2.IMV`) est mieux pour les lignes 4 à 11.

| # | Fais | Attendu |
|---|---|---|
| 1 | `version` au Terminal | `noyau 0e01` |
| 2 | `medias &`, puis un clic sur `JAMI44.IMV` | une fenêtre de 640 × 360 s'ouvre, la vidéo part en moins d'une seconde, avec le son |
| 3 | laisse aller au bout | la dernière image reste, titre `JAMI44.IMV (fini)` ; **Espace** la relance |
| 4 | `video jami2.imv &`, regarde une minute sans rien toucher | image fluide, son sans craquement, lèvres et son ensemble |
| 5 | **Espace**, puis encore **Espace** | pause nette, puis reprise au même endroit |
| 6 | glisse la fenêtre pendant la lecture | elle suit la souris, le son continue |
| 7 | ouvre `Lune`, puis `Vague`, à côté | la vidéo reste fluide ; les deux autres peuvent ralentir |
| 8 | compile un programme au Terminal (`cc`) pendant la vidéo | la vidéo s'arrête net, puis repart au même endroit |
| 9 | recouvre toute la fenêtre avec une autre, puis découvre-la | le son s'arrête, puis tout repart |
| 10 | change de bureau, puis reviens | pareil |
| 11 | **F**, puis une touche pour sortir ; ensuite **Échap** | plein écran depuis le début ; au retour, la fenêtre est en pause où elle était ; Échap la ferme |
| 12 | `video jami44.imv &`, puis `rm jami44.imv` pendant que sa fenêtre est ouverte (ce film-là : il est dans la sauvegarde) | refusé, le fichier reste |
| 13 | clic sur la vidéo, puis **Échap** | la fenêtre se ferme, le son s'arrête |

## 3. À me renvoyer

- Lignes 4 et 7 : fluide, ou des à-coups ? Le son craque-t-il ? C'est ce que l'émulateur prédit le moins bien, car il est optimiste sur la vitesse de la carte graphique.
- Tout ce qui ne donne pas l'attendu, avec une photo si l'image est abîmée.

## 4. Résultat du 27/12/2026

Téo, sur les vraies cartes : « tout marche, la vidéo est fluide ». `JAMI2.IMV` n'est pas sur sa carte : les `IMV2` essayés durent 10 s (`JAMI44`, `JAMI10`). Un `IMV2` d'une minute ou plus reste à essayer.
