# Fiche d'essai : le prototype 3D (rapport 12, étape 0)

Compte dix minutes. Le programme n'écrit aucun fichier et ne change rien à Irchystem. Aucun bitstream à charger : garde `cpu_rapide_vid0.fs`, `gfx_v2_lignev_720.fs` et ta carte E/S actuelle.

## 0. Copier un seul fichier

`build/carte_sd` n'est pas refait : la molette est en cours dans une autre session. microSD dans le Mac (remplace `IM1` si besoin) :

```
cd ~/Documents/Irchystem/build/proto3d
cp -X MODELE.IRX /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/proto3d/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : `MODELE.IRX: OK`.

## 1. Lancer

Démarre Irchystem, ferme **Vague** et **Lune** (elles prennent du temps de carte), puis tape `modele` dans le Terminal. **Attendu** : la pièce verte tourne, environ 60 images/s, `perdus 0`, `inconnus 0`.

## 2. Le contrôle (le plus important)

Appuie sur **C**. L'écran se fige environ 4 secondes : c'est normal, le programme relit tous les pixels. **Attendu** :

`controle  1: C8B5 OK  2: 98F3 OK  3: 273C OK`

Les trois sommes viennent de l'émulateur. `OK` partout veut dire que ta carte dessine la même image, au pixel près. En cas de `ECHEC`, note les nombres et refais C deux fois : disent-ils toujours la même chose ?

## 3. Le reste

| Fais | Attendu |
|---|---|
| 1, 2, 3 (avec ou sans Maj) | peintre, tampon Z, transparent. En 2, quelques traits cachés peuvent dépasser : c'est la limite connue |
| Espace | la rotation s'arrête, puis repart |
| glisser, bouton gauche tenu | la pièce suit la souris |
| clic sans bouger, sur une face | elle devient orange ; son numéro et la durée s'affichent (12 ms dans l'émulateur) |
| + et − | zoom |
| molette | zoom, **seulement** avec la nouvelle carte E/S ; sinon rien |
| N, trois fois | 4, 8, puis 16 pièces ; note les images/s |

Rouvre ensuite Vague et Lune à côté : environ 28 images/s dans l'émulateur avec les cinq programmes du démarrage. Si la fenêtre dit « Pas assez de memoire », ferme une grande fenêtre et relance.

## 4. À me renvoyer

```
1) images/s, 1 pièce :          perdus :      inconnus :
2) contrôle :  1:          2:          3:
3) glisser :        clic, durée :        zoom :        molette :
4) 16 pièces, images/s en mode 1 :        2 :        3 :
5) avec Vague et Lune, images/s :
6) quelque chose de bizarre :
```
