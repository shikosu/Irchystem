# Fiche d'essai : le modeleur à 512 faces (rapport 28)

Compte un quart d'heure. **Quatre** fichiers vont maintenant ensemble : `MODELE.IRX`, `.BK2`, `.BK3` et `.BK4`.

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 MODELE.BK3 MODELE.BK4 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cp -X ../exemples/modele_3D/lowpoly/PERSO500.OBJ ../exemples/modele_3D/lowpoly/PERSO_D6.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : six fois `OK`.

## 1. Rien n'a changé pour tes objets

| | Fais | Attendu |
|---|---|---|
| a | `modele perso_d6`, tourne avec le bouton droit | comme avant, fluide |
| b | clic sur une face, tire une flèche, **Ctrl+Z** | comme avant ; tout revient à sa place |
| c | **T** puis `3`, **Ctrl+Z**, **Ctrl+Y** | la couleur change, revient, change |

## 2. Le personnage de 499 triangles

| | Fais | Attendu |
|---|---|---|
| a | **O**, `PERSO500.OBJ` | ouvert en une demi-seconde ; `356 sommets`, `499 faces` |
| b | bouton droit, puis **Espace** | tourne à environ 30 images/s |
| c | clic sur une face, tire une flèche | environ 20 images/s : **est-ce que ça te gêne ?** |
| d | **A**, tire une flèche | environ 15 images/s : **même question** |
| e | **Ctrl+Z** plusieurs fois, puis **Ctrl+Y** autant de fois | chaque étape revient juste |
| f | **Ctrl+Maj+S**, `perso5`, Entrée | `enregistré : PERSO5.OBJ` |

## 3. Un objet plein

| | Fais | Attendu |
|---|---|---|
| a | **O**, `PIECE.OBJ` | la pièce |
| b | **I**, `PIECE.OBJ`, **sept fois** | les sept passent |
| c | Échap jusqu'à ne plus rien choisir | `512 sommets   896 arêtes   400 faces   fermé` |
| d | **I**, `PIECE.OBJ` encore une fois, puis Échap | refusé : `trop de sommets` ; l'objet est intact |
| e | clic sur une face, **T**, `3` ; puis **Ctrl+Z** | la couleur change, puis revient |
| f | **Ctrl+Maj+S**, `huit`, Entrée ; ferme la fenêtre | `enregistré : HUIT.OBJ` |
| g | `modele huit` | le même objet : c'est aussi l'essai du second lancement |
| h | ferme, puis `voir huit.obj` | la visionneuse l'ouvre aussi |

## 4. À me renvoyer

```
1) a à c :
2) a à f :            c et d : ça gêne, ou non ?
3) a à h :
4) quelque chose de bizarre :
```
