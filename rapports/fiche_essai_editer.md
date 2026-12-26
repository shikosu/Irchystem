# Fiche d'essai : le modeleur, étape 2 « Choisir et déplacer » (rapport 15)

Compte dix minutes. Il faut le noyau de la molette (`0x0C01`), déjà sur ta carte. Aucun fichier n'est écrit : les changements sont perdus à la fermeture (l'enregistrement est l'étape 4).

## 0. Copier

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : quatre fois `OK`. `MODELE.IRX` et `MODELE.BK2` vont toujours ensemble : si l'un des deux est ancien ou absent, la fenêtre le dit.

## 1. Choisir (`modele cube` dans le Terminal)

| Fais | Attendu |
|---|---|
| clic au milieu de la face avant | elle devient orange, trois flèches ; `4 sommets choisis   centre 0,0  0,0  10,0 mm   grille 1 mm` |
| clic sur un coin, puis sur une arête | `1 sommet choisi`, puis `2 sommets choisis` |
| Maj + clic sur un autre coin | il s'ajoute |
| A, puis Échap | tout, puis rien |

## 2. Déplacer

| Fais | Attendu |
|---|---|
| choisis la face avant, tire la flèche **verte** | la face monte par pas de 1 mm ; le reste ne bouge pas |
| clic sur la flèche **rouge**, tape `12,5` puis Entrée | la face part de 12,5 mm vers X |
| tire un seul coin | les faces se tordent, sans trou |
| G, puis tire | le pas change : 5, 10, 0,1, 0,5, 1 mm |
| Échap pendant un tirage | tout revient |
| **Ctrl+Z** plusieurs fois, puis **Ctrl+Y** | retour au cube de départ, puis de nouveau les changements |
| D | la vue se recadre sur l'objet |

Refais un tirage sur `piece` : est-ce fluide ?

## 3. À me renvoyer

```
1) choisir :  face :      coin :      arête :      Maj :
2) tirer :  X :      Y :      Z :        valeur tapée :
3) Ctrl+Z jusqu'au début :        Ctrl+Y :
4) les flèches sont-elles faciles à attraper ? 6 pixels pour un coin, est-ce bien ?
5) quelque chose de bizarre :
```
