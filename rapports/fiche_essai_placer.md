# Fiche d'essai : le modeleur, étape 5b (rapport 21)

Compte quinze minutes. Il faut le noyau `0x0C01` ou plus récent.

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 MODELE.BK3 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : cinq fois `OK`.

## 1. Tourner et agrandir (`modele` dans le Terminal)

| | Fais | Attendu |
|---|---|---|
| a | **N**, **B**, Entrée | une boîte, choisie |
| b | **S**, **X**, `300`, Entrée | elle s'allonge en X seulement |
| c | **R**, `90`, Entrée | elle est debout, le long de la flèche verte |
| d | **R**, `90`, Entrée, encore quatre fois : un tour complet | elle est de nouveau debout, exactement pareille |
| e | **R**, **X**, `30`, Entrée | elle penche vers toi |
| f | **Ctrl+Z** | elle se redresse |
| g | **S**, `50`, Entrée | deux fois plus petite dans tous les sens ; le pourcentage du zoom peut changer |
| h | **S**, `0,1`, Entrée, puis Échap | refusé : `trop petit : des coins se confondent` |

## 2. L'assemblage

| | Fais | Attendu |
|---|---|---|
| a | **O**, choisis `PIECE.OBJ`, réponds `n` | la pièce |
| b | **I** | `Insérer un objet` |
| c | choisis `PIECE.OBJ` | `64 sommets choisis` ; elle est exactement sur la première |
| d | **R**, `90`, Entrée, puis **S**, `50`, Entrée | la deuxième est en travers, deux fois plus petite ; la première n'a pas bougé |
| e | clic sur la flèche bleue, tape `20`, Entrée, puis Échap jusqu'à ne plus rien choisir | elle est devant : `128 sommets   224 arêtes   100 faces   fermé` |
| f | **Ctrl+Maj+S**, `montage`, Entrée, ferme, puis `modele montage` | le même assemblage |

## 3. Trop de pièces

(Depuis le [rapport 23](23_tirer_plus_vite.md), les limites ont changé : ici, les trois passent.) Dans `montage` : **I**, `PIECE.OBJ`, trois fois. Les deux premières passent (`256 sommets`), la troisième est refusée : `PIECE.OBJ ligne 2 : trop de sommets`. Échap : l'objet est toujours là, intact.

## 4. À me renvoyer

```
1) a à h :
2) a à f :
3) :
4) quelque chose de bizarre :
```
