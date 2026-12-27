# Fiche d'essai : tirer plus vite, 384 sommets (rapport 23)

Compte dix minutes.

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 MODELE.BK3 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cp -X ~/Documents/Irchystem/build/exemples/modele_3D/lowpoly/PERSO_D.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : cinq fois `OK`.

## 1. La fluidité

| | Fais | Attendu |
|---|---|---|
| a | `modele perso_d`, puis tourne avec le bouton droit | fluide, comme avant |
| b | clic sur une face, puis tire une flèche | nettement plus fluide qu'avant |
| c | relâche, puis **Ctrl+Z** | la face revient exactement à sa place |
| d | **A**, puis tire une flèche | tout suit, un peu moins vite que b ; **Ctrl+Z** |

## 2. Plus de sommets

| | Fais | Attendu |
|---|---|---|
| a | **O**, `PIECE.OBJ` ; si une question vient, `n` | la pièce |
| b | **I**, `PIECE.OBJ`, quatre fois | les quatre passent |
| c | Échap jusqu'à ne plus rien choisir | `320 sommets   560 arêtes   250 faces   fermé` |
| d | **I**, `PIECE.OBJ` encore une fois, puis Échap | refusé : `trop de faces` ; l'objet est intact |
| e | clic sur une face, tire une flèche, **Ctrl+Z** | tout marche comme sur un petit objet |
| f | **Ctrl+Maj+S**, `cinq`, Entrée ; ferme | `enregistré : CINQ.OBJ` |
| g | **relance** `modele cinq` | le même objet : c'est aussi l'essai du second lancement |

## 3. À me renvoyer

```
1) a à d :
2) a à g :
3) quelque chose de bizarre :
```
