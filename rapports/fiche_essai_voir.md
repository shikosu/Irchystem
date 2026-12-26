# Fiche d'essai : le modeleur, étape 1 « Voir » (rapport 14)

Compte dix minutes. Le programme n'écrit aucun fichier. Aucun bitstream à changer, `build/carte_sd` n'est pas refait.

> **Passée par Téo sur les vraies cartes le 26/12 : « tout est bon ».** Les images/s n'ont pas été relevées.

## 0. Copier trois fichiers

`MODELE.IRX` remplace le prototype. microSD dans le Mac (remplace `IM1` si besoin) :

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : trois fois `OK`.

## 1. Ouvrir

| Fais | Attendu |
|---|---|
| `modele` dans le Terminal | la liste : `CUBE.OBJ`, `PIECE.OBJ` |
| clic sur `PIECE.OBJ` | la pièce verte ; en bas `64 sommets  112 arêtes  50 faces  fermé   100 %` |
| O, puis Échap | la liste, puis de nouveau la pièce |
| ferme, puis `modele cube` | le cube : 8, 12, 6, `fermé` |
| ferme, puis `modele rien` | la liste, avec `RIEN.OBJ : introuvable` |

## 2. Regarder la pièce

| Fais | Attendu |
|---|---|
| glisser, bouton **droit** | la pièce suit la souris ; de haut en bas, elle s'arrête à la verticale |
| glisser, bouton du **milieu** | elle se déplace |
| Maj tenue, puis glisser avec le droit | pareil |
| + et −, puis la molette | zoom de 25 à 400 %. La molette n'agit qu'avec la nouvelle carte E/S |
| 1, 2, 3 | opaque, transparent, fil de fer |
| flèches ; D | tourne par petits pas ; revient au départ |
| Espace | elle tourne seule ; images par seconde en bas (60 dans l'émulateur, seule avec le Terminal) |
| tourne-la dans tous les sens, en opaque | aucun trait caché ne traverse une face |

## 3. À me renvoyer

```
1) ouvrir :  liste :      clic :      cube :      introuvable :
2) tourner :      milieu :      Maj + droit :      molette :
3) images/s, opaque :        transparent :        avec Vague et Lune :
4) le sens des gestes te convient-il ? la vitesse de rotation ?
5) quelque chose de bizarre :
```
