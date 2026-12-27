# Fiche d'essai : le modeleur, étape 5a (rapport 20)

Compte vingt minutes. Il faut le noyau `0x0C01` ou plus récent.

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 MODELE.BK3 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : cinq fois `OK`.

## 1. Copie, morceau, couleur (`modele` dans le Terminal)

| | Fais | Attendu |
|---|---|---|
| a | **N**, **B**, Entrée | une boîte, choisie |
| b | **Ctrl+D** | une deuxième boîte, 10 mm à droite, choisie |
| c | clic sur la flèche rouge, tape `20`, Entrée | elle s'écarte de la première |
| d | Échap jusqu'à ne plus rien choisir, clic sur une face de cette boîte, **L** | `8 sommets choisis` : cette boîte seulement |
| e | **T**, puis clic sur `3 rouge` | elle devient rouge ; plus rien n'est choisi |
| f | clic sur une face de l'autre boîte, **T**, puis la touche `4` | cette face devient bleue |
| g | **Ctrl+Z** plusieurs fois, puis **Ctrl+Y** | un outil à la fois |

## 2. Symétrie

| | Fais | Attendu |
|---|---|---|
| a | **N** (réponds `n`), **B**, Entrée, **M**, **X** | refusé : `la sélection traverse le miroir` |
| b | Échap, clic sur la flèche rouge, tape `10`, Entrée, **M**, **X** | une seule boîte, deux fois plus large : `8 sommets   12 arêtes   6 faces   fermé` sans sélection |
| c | **Ctrl+Z** deux fois, clic sur la flèche rouge, tape `30`, Entrée, **M**, **X** | deux boîtes séparées |

## 3. La pièce avec 10 points

1. **N** (réponds `n`), puis **P**.
2. Tape les 10 points : X, Tab, Y, Entrée.

| Point | X | Y | Point | X | Y |
|---|---|---|---|---|---|
| 1 | `0` | `58,8` | 6 | `32,5` | `19,2` |
| 2 | `16,4` | `58,8` | 7 | `19,5` | `12,9` |
| 3 | `19,5` | `56,0` | 8 | `19,5` | `-56,0` |
| 4 | `19,5` | `32,5` | 9 | `16,4` | `-58,8` |
| 5 | `32,5` | `25,8` | 10 | `0` | `-58,8` |

3. **Entrée** ferme le contour. **M**, **X** : `16 sommets choisis`, sans ligne au milieu.
4. **E**, `14`, Entrée. **K**, `4`, Entrée.
5. Échap, tourne la pièce au bouton droit, clique la grande face arrière, **K**, `4`, Entrée, Échap.
6. **Attendu : `64 sommets   112 arêtes   50 faces   fermé`.**
7. Mets une couleur, **Ctrl+S**, `demi`, Entrée, ferme, puis `modele demi` : la couleur est toujours là.

## 4. À me renvoyer

```
1) a à g :
2) a à c :
3) la pièce : sommets :      arêtes :      faces :      la couleur après réouverture :
4) quelque chose de bizarre :
```
