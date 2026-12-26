# Fiche d'essai : le modeleur, étape 3 « Créer » (rapport 17)

Compte vingt minutes. Il faut le noyau `0x0C01` ou `0x0C02`. Aucun fichier n'est écrit : ce que tu crées est perdu à la fermeture (l'enregistrement est l'étape 4).

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : quatre fois `OK`. `MODELE.IRX` et `MODELE.BK2` vont toujours ensemble.

## 1. Les outils, un par un

Lance `modele` dans le Terminal, puis N avant chaque ligne du tableau, sauf où c'est écrit « sans N ».

| Fais | Attendu |
|---|---|
| **B**, Entrée | une boîte grise de 20 mm, choisie |
| sans N : Échap, clic sur la face du dessus, **E**, tire la flèche **jaune** | la face monte par pas de 1 mm, avec quatre côtés ; sans sélection : `12 sommets   20 arêtes   10 faces   fermé` |
| **C**, `6` Tab `10` Tab `20` Entrée | un cylindre à 6 côtés |
| **B** Entrée, Échap, clic sur la face avant, **K**, `50` Entrée | refusé : `largeur trop grande` ; la saisie reste ouverte |
| sans N : Échap, **K**, `3` Entrée | le tour de la face est coupé à 45° |
| **B** Entrée, Échap, clic sur une face, **X** | elle disparaît, le bandeau (sans sélection) dit `ouvert` |
| **P**, quatre clics, puis un clic sur le premier point (vert) | une face, choisie ; **E** `5` Entrée en fait un volume |
| sans N : **Ctrl+Z** plusieurs fois, **Ctrl+Y** | un outil à la fois |

## 2. La pièce de référence, sans fichier

1. **N**, puis **P**.
2. Tape les 16 points : X, Tab, Y, Entrée. Une erreur : Retour arrière enlève le dernier point.

| Point | X | Y | Point | X | Y |
|---|---|---|---|---|---|
| 1 | `-16,4` | `58,8` | 9 | `16,4` | `-58,8` |
| 2 | `16,4` | `58,8` | 10 | `-16,4` | `-58,8` |
| 3 | `19,5` | `56,0` | 11 | `-19,5` | `-56,0` |
| 4 | `19,5` | `32,5` | 12 | `-19,5` | `12,9` |
| 5 | `32,5` | `25,8` | 13 | `-32,5` | `19,2` |
| 6 | `32,5` | `19,2` | 14 | `-32,5` | `25,8` |
| 7 | `19,5` | `12,9` | 15 | `-19,5` | `32,5` |
| 8 | `19,5` | `-56,0` | 16 | `-19,5` | `56,0` |

3. **Entrée** ferme le contour. Attendu : `16 sommets choisis`.
4. **E**, `14`, Entrée.
5. **K**, `4`, Entrée : le chanfrein de devant.
6. Échap jusqu'à ne plus rien choisir. Tourne la pièce au bouton droit pour voir l'arrière, clique la grande face, puis **K**, `4`, Entrée.
7. Échap. **Attendu : `64 sommets   112 arêtes   50 faces   fermé`.**

## 3. À me renvoyer

```
1) B :      C :      E à la flèche :      K :      X :      P à la souris :
2) la pièce : sommets :      arêtes :      faces :      fermé ou ouvert :
3) Ctrl+Z / Ctrl+Y :
4) fermer le contour sur le point vert est-il facile ? la flèche jaune ?
5) une attente ou une image bizarre :
```
