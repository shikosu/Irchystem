# 19. Le modeleur, étape 4 : garder

**v0.2, 26/12/2026**, accepté par Téo. Contrat, écrit avant le code. Suite du [rapport 17](17_modeleur_creer.md). Tout ce que disent les rapports 14, 15 et 17 reste vrai, sauf le §8.

Choix de Téo (26/12) : une troisième banque de code ; `Ctrl+S` réécrit le fichier ouvert et demande un nom à un objet `SANS NOM` ; `Remplacer ?` si le nom tapé existe déjà ; enregistrer, ne pas enregistrer ou annuler, en fermant, avant **N** et avant d'ouvrir un autre objet.

**Fini quand** la pièce de référence, refaite de zéro, est enregistrée, l'IM-1 éteint, puis la pièce rouverte à l'identique : mêmes sommets, mêmes faces, mêmes couleurs, dans le même ordre.

## 1. Les touches

| Touche | Action |
|---|---|
| **Ctrl+S** | enregistre dans le fichier ouvert ; `SANS NOM` : demande un nom |
| **Ctrl+Maj+S** | enregistre sous un autre nom, qui devient celui de l'objet |

Sans effet pendant un outil (B, C, P, E, K), un tirage, ou dans la liste. Pendant une question ou la saisie du nom, toutes les autres touches et les clics sont sans effet ; la molette et les boutons droit et du milieu bougent encore la vue.

## 2. Le nom

```
Enregistrer sous   PIECE2_.OBJ
Entrée : enregistrer     Échap : abandonner
```

- De 1 à 8 caractères : lettres (mises en majuscules), chiffres, `_` et `-`. `.OBJ` est ajouté. Les autres caractères sont ignorés. Retour arrière enlève le dernier.
- Le fichier va dans le dossier courant du modeleur, celui que montre la liste.
- Le nom existe déjà et n'est pas celui de l'objet : `PIECE2.OBJ existe. Remplacer ? o / n`. `n` ou Échap revient à la saisie du nom.

## 3. Le fichier écrit

```
# Irchystem
v -16.4 58.8 7.0
usemtl vert
f 1 2 3 4
```

- Un `v` par sommet, même s'il ne sert à aucune face, puis les faces, dans l'ordre de la mémoire. Une décimale, un point, en mm. `usemtl` avant la première face, puis à chaque changement de couleur. Fin de ligne : `\n`.
- Rouvert, l'objet est exactement le même. Blender et les logiciels de CAO lisent ce format.
- **Ce que le modeleur ne sait pas garder** : commentaires, normales, textures, noms d'objets et de groupes, couleurs autres que les six, chiffres après 0,1 mm. Si le fichier ouvert contient l'un de ces éléments, sauf un commentaire, le premier `Ctrl+S` demande : `Une partie du fichier sera perdue. Remplacer ? o / n`. `Ctrl+Maj+S` permet de garder l'original.

## 4. Ne rien perdre

- Le nouveau fichier prend la place de l'ancien **seulement une fois écrit en entier** (`fichier_op(2)`, puis `fermer()`, rapport 08 T22). Carte pleine ou erreur : l'ancien reste intact.
- Messages : `enregistré : PIECE.OBJ` ; `erreur : carte pleine` ; `erreur : carte SD` ; `erreur : nom invalide` ; `erreur : occupé` ; `rien à enregistrer` (objet vide).
- Après une erreur, l'objet reste ouvert et modifié.

## 5. Modifié ou non

- L'étoile du bandeau, `PIECE.OBJ *`, paraît quand l'objet n'est plus celui du fichier. Elle est aussi dans le titre de la fenêtre.
- `Ctrl+S` l'enlève et **garde** les niveaux de `Ctrl+Z`. Revenir par `Ctrl+Z` ou `Ctrl+Y` à l'état enregistré l'enlève aussi. Un changement fait après être revenu en arrière la remet pour de bon.
- Un objet vide n'est jamais « à enregistrer » : fermer ne demande rien, même avec une étoile.
- Un objet qu'on vient d'ouvrir ou de commencer (N) n'a pas d'étoile.

## 6. La question

`PIECE.OBJ a changé. Enregistrer ? o / n / Échap`, comme dans l'éditeur.

| Quand | o | n | Échap |
|---|---|---|---|
| fermer la fenêtre, « Quitter », « Éteindre » | enregistre, puis ferme | ferme | reste ; l'arrêt est annulé |
| **N** ; **B**, **C** ou **P** depuis la liste, qui commencent aussi un objet vide | enregistre, puis la touche fait son effet | la touche fait son effet | reste |
| choisir un autre objet dans la liste | enregistre, puis ouvre | ouvre | retour à l'objet |

- Objet `SANS NOM` : `o` demande d'abord le nom. Abandonner la saisie vaut Échap.
- Un enregistrement raté vaut Échap, avec le message de l'erreur.
- **O** montre la liste sans rien demander : on peut toujours revenir à l'objet.
- Fermer pendant un outil ou un tirage : il est abandonné, puis la question vient s'il le faut.
- L'arrêt d'Irchystem attend la réponse (`arret()`, rapport 11) : marque posée avec l'étoile si l'objet n'est pas vide, enlevée quand elle part.

## 7. Dans le programme

| Banque | Contenu | Aujourd'hui |
|---|---|---|
| 1 | boucle, affichage, sélection, annuler | 7 092 mots |
| 2 | outils, contour | 8 069 avec ce qui part en banque 3 |
| 3 (`MODELE.BK3`) | lecture, liste, départ, qui viennent de la banque 2 ; écriture, nom, questions | environ 2 000 mots repris, puis 1 500 à 2 000 nouveaux |

- **Trois fichiers à copier ensemble** : `MODELE.IRX`, `MODELE.BK2`, `MODELE.BK3`. Chacun est signé ; un fichier absent ou d'une autre fabrication est refusé avec un message.
- La banque 3 ne parle qu'à la banque 1. Même passage que le rapport 16, avec un autre pas : à repasser au banc Verilog.
- **Annuler** perd une banque : 36 états, donc **35 niveaux** au lieu de 38.
- Ordre : d'abord la troisième banque, sans rien changer d'autre, tous les bancs repassés ; ensuite l'enregistrement ; enfin les questions.

## 8. Changements aux rapports précédents

- Rapport 14 : le programme écrit maintenant des fichiers ; le titre porte l'étoile.
- Rapport 17 : **N** pose d'abord la question si l'objet a changé. Il empile toujours un niveau : ensuite, un `Ctrl+Z` rend encore l'ancien objet, sans son nom, comme aujourd'hui.

## 9. Précisions, pour le code et pour le banc

**Bandeau**, deux lignes comme au rapport 17 §10 :

```
Enregistrer sous   PIECE2_.OBJ
Entrée : enregistrer     Échap : abandonner

PIECE2.OBJ existe. Remplacer ?
o : oui     n : non     Échap : non

PIECE.OBJ a changé. Enregistrer ?
o : oui     n : non     Échap : annuler

Une partie du fichier sera perdue. Remplacer ?
o : oui     n : non     Échap : non
```

- Un message (§4) paraît sur la ligne 2 et s'efface à la touche ou au clic suivant. À la saisie, Entrée sans aucun caractère ne fait rien.
- Le titre : `Modele - PIECE.OBJ`, puis `Modele - PIECE.OBJ *`.
- `Ctrl+S` sur un objet vide : `rien à enregistrer`, et aucun nom n'est demandé. `Ctrl+S` sans changement réécrit quand même.
- `Une partie du fichier sera perdue` : `n` ou Échap ne change rien. Si la question venait du §6, cela vaut son Échap. Même question pour `Ctrl+Maj+S` avec le nom du fichier ouvert ; pas pour un autre nom.
- Après un enregistrement, sous n'importe quel nom, la perte n'est plus demandée : le fichier est à nous.
- Fichier qui perd quelque chose : une ligne qui commence par autre chose que `v`, `f`, `usemtl` ou `#` ; un coin écrit `a/b` ; une couleur inconnue ; un chiffre autre que 0 après le dixième ; autre chose après les trois nombres d'un `v`.
- Choisir dans la liste un autre objet, ou le même, pose la question ; `n` sur le même le relit.
- La sélection reste après `Ctrl+S`.
- L'étoile suit l'historique, pas le contenu : déplacer un sommet puis le remettre à la main la laisse ; `Ctrl+Z` l'enlève.
- La saisie du nom part vide. `n` à « Remplacer ? » rend le nom tapé, à corriger. Un dossier qui porte ce nom : `erreur : nom invalide`.
- Fermer pendant une question ou une saisie : la question du §6 la remplace, ou le programme finit s'il n'y a rien à perdre.
- Échap à la question : on revient à l'objet, jamais à la liste.
- Sans perte : lignes vides, fins de ligne `\r\n`, majuscules ou suffixe (`usemtl Vert.001`) d'une des sept couleurs.

## 10. Bancs

- Aller-retour : objets au hasard enregistrés, relus par Python et par le modeleur ; limites (256 sommets, 256 faces, 1 024 coins).
- `Ctrl+S`, `Ctrl+Maj+S`, noms refusés, remplacer, tous les cas du §6, l'étoile après chaque `Ctrl+Z`.
- Carte pleine pendant l'écriture : ancien fichier intact, `fsck.fat -n` propre.
- « Éteindre » avec un objet modifié : l'arrêt attend ; Échap l'annule.

## 11. Réalisé

Essayé dans l'émulateur, noyau `0x0C02`, puis par Téo sur les vraies cartes le 26/12 ([fiche](fiche_essai_garder.md)) : tout est bon.

| | Avant | Après | Libre |
|---|---|---|---|
| Banque 1 | 7 092 mots | 7 261 | 931 |
| Banque 2 | 8 069 | 6 205 | **1 987** |
| Banque 3 | | 3 514, dont 1 431 nouveaux | **4 678** |
| Variables | 6 816 | 7 142 | 1 050, pile comprise ; la pile en a pris 161 au plus dans les essais |

- `garder.c` : le fichier écrit, le nom, les questions, le titre. `banque3.c` : la banque. `lecture.c` et `liste.c` y ont déménagé.
- Le passage vers la banque 3 (`va3`, `rev3`) est juste sur le Verilog du processeur ; le témoin faux échoue.
- La pièce : `PIECE2.OBJ` a les mêmes lignes que `PIECE.OBJ`, écrit en moins de 0,1 s dans l'émulateur ; une vraie microSD peut être plus lente.

Essais, ECHECS : 0. `banc_garder.py`, écrit d'après ce contrat sans lire le code : 984 cas, dont la carte pleine (ancien fichier intact, `fsck.fat` propre), « Éteindre », la pièce refaite de zéro et rouverte après un redémarrage. Bancs précédents repassés ; ils répondent maintenant `n` à la question quand ils abandonnent un objet.

Défaut trouvé par ce banc et corrigé : pendant une saisie, `Ctrl` + une lettre écrivait la lettre.
