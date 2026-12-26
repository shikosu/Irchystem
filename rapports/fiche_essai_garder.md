# Fiche d'essai : le modeleur, étape 4 « Garder » (rapport 19)

Compte un quart d'heure. Il faut le noyau `0x0C01` ou plus récent. **Le modeleur écrit maintenant sur ta microSD.** Il n'écrit que des `.OBJ`, et seulement quand tu enregistres.

## 0. Copier : un fichier de plus

```
cd ~/Documents/Irchystem/build/modele
cp -X MODELE.IRX MODELE.BK2 MODELE.BK3 PIECE.OBJ CUBE.OBJ /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/modele/MODELE.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

**Attendu** : cinq fois `OK`. Les trois fichiers `MODELE.*` vont toujours ensemble.

## 1. Enregistrer (`modele` dans le Terminal)

| Fais | Attendu |
|---|---|
| **N**, **B**, Entrée, Échap | `SANS NOM *` dans le bandeau et le titre |
| **Ctrl+S**, `essai`, Entrée | `enregistré : ESSAI.OBJ` ; l'étoile part |
| clic sur la face avant, **X** | l'étoile revient |
| **Ctrl+Z** | l'étoile repart : l'objet est de nouveau celui du fichier |
| **Ctrl+Maj+S**, `cube`, Entrée | `CUBE.OBJ existe. Remplacer ?` ; tape `n`, puis Échap |

## 2. Ne rien perdre

Pour chaque ligne, commence par changer l'objet : clic sur une face, **X**.

| Fais | Attendu |
|---|---|
| **N** | `ESSAI.OBJ a changé. Enregistrer ?` ; Échap : on reste |
| **O**, choisis `CUBE.OBJ` | la même question ; `n` : le cube s'ouvre |
| change le cube, ferme la fenêtre | la même question ; Échap : elle reste ouverte |
| « Éteindre » dans le menu du fond | l'arrêt attend ta réponse ; Échap l'annule |

## 3. La pièce, pour de vrai

1. `modele piece`, puis **Ctrl+Maj+S**, `piece2`, Entrée. (Ou refais-la de zéro avec la [fiche de l'étape 3](fiche_essai_creer.md) §2, puis **Ctrl+S**, `piece2`.)
2. « Éteindre » dans le menu du fond, attends l'écran d'arrêt, puis redémarre avec S1.
3. `modele piece2` : **`64 sommets   112 arêtes   50 faces   fermé`**.
4. Si tu veux : mets la carte dans le Mac et ouvre `PIECE2.OBJ` dans Blender.

## 4. À me renvoyer

```
1) Ctrl+S :      l'étoile :      Remplacer ? :
2) N :      ouvrir un autre :      fermer :      Éteindre :
3) la pièce après le redémarrage :
4) Blender (si essayé) :
5) quelque chose de bizarre :
```
