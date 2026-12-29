# 16. Deux banques de code dans un programme

**v1.0, 26/12/2026.** Le modeleur ([rapport 15](15_modeleur_editer.md) §7) remplit sa banque de code : 7 837 mots sur 8 192. Téo a choisi une deuxième banque. Ce rapport dit comment, **sans changer ni le noyau, ni `cc`, ni `as`**.

État : le passage marche **sur les vraies cartes** (`deuxb`, quatre lignes `OK`, 26/12). Le modeleur est découpé (§6), essayé dans l'émulateur seulement.

## 1. Pourquoi le noyau n'a pas à changer

Le rapport 15 prévoyait une petite fonction dans la RAM du noyau, à cause de la règle du rapport 03 §3 : « `BANK1` : à changer seulement depuis du code en RAM ou en ROM ». La raison de cette règle : dès que `BANK1` change, l'instruction suivante est lue dans l'autre banque.

Si le passage est **écrit à la même adresse, mot pour mot, dans les deux banques**, l'instruction suivante est la même des deux côtés :

```
adresse   banque 1 (64+16p)        banque 2 (66+16p)
0xC001    SW R4,1(R6)              SW R4,1(R6)
  ...     ...                      ...
0xC007    SW R4,0(R5)  BANK1 += 2 ─┐
0xC008                             └► LW R4,1(R6)     même mot des deux côtés
  ...                              JALR vers la fonction demandée
```

Dans `im1_ref.v`, le cache d'instructions compare l'étiquette à `{bank1, f_a[12:3]}` pendant le cycle où l'instruction sort : il ne peut pas rendre un mot de l'ancienne banque pour la nouvelle. Une ligne en cours de lecture garde l'étiquette de la banque pour laquelle elle a été demandée (`r_l`).

**Exception à la règle du rapport 03**, acceptée par Téo le 26/12, l'essai sur les cartes (§5) ayant réussi : `BANK1` peut aussi être changé depuis la SDRAM, par `passage.s` seulement.

## 2. Contrat

| Point | Règle |
|---|---|
| Fichiers | `NOM.IRX` (banque 1, lancé par le noyau) et `NOM.BK2` (banque 2, même format : un mot d'adresse, puis le code). Pas « .IRX » : le menu du fond ne le montre pas |
| Banques | banque 2 = `banque(0)` = `BANK1` + 2. Il reste 13 banques au programme |
| Chargement | par le programme, au départ : lecture par mots, puis `ecrire_banque()`. Fichier absent : message clair |
| Tête des banques | `0xC000` : un mot ; `0xC001` : `passage.s` (38 mots) ; puis `tab`, les adresses des fonctions que l'autre banque peut appeler |
| Appel | un relais de 5 mots par fonction, dans la banque qui appelle, **en tête de banque** : à plus de 256 mots du passage, `as` allongerait son saut en détruisant R7, qui porte le numéro de la fonction |
| Arguments | **trois au plus**, un résultat ; R4 et R5 gardés |
| Appels imbriqués | permis, dans les deux sens : 3 mots de pile par passage |
| Variables | les communes sont déclarées dans la banque 1. La banque 2 les voit par `extern`, avec leurs adresses tirées de `b1.sym` ; celles qui lui sont propres vont dans un tableau réservé de la banque 1 (`zone2`), **sans valeur de départ** : `const`, ou rien |
| Accord des deux fichiers | le premier mot de la banque 2 est la somme du code de la banque 1. Le programme la refait au départ : un fichier d'une autre fabrication est refusé avec un message, au lieu de planter |
| Chaînes, tableaux constants, adresses de fonctions | restent dans leur banque : **ne jamais les passer à l'autre banque** |
| Appels au noyau | permis depuis les deux. `changer.s` range `BANK1` par tâche, et le noyau recopie les chaînes avant de changer `BANK1` |
| Coût | environ 100 cycles par aller-retour (4 µs) : pas dans une boucle sur les sommets |

## 3. Essais

`sh tests/banques2/faire.sh`, puis :

| Banc | Ce qu'il montre | Résultat |
|---|---|---|
| `tests/banques2/verilog.py` | le vrai Verilog du processeur et du cache, 8 alignements dans la ligne ; un témoin faux | 24 passages justes ; le témoin échoue bien |
| `tests/banques2/banc.py` | sous le noyau `0x0C01` : 20 000 appels, 30 appels l'un dans l'autre, 500 images avec changement de tâche en banque 2 ; seul, puis trois exemplaires avec Vague ; fichier absent | ECHECS : 0 |

La simulation ne montre pas les délais électriques. Le chemin est celui d'un changement de banque suivi d'une lecture dans le cache, mais **seul l'essai sur les cartes le confirme** (§5).

## 4. Découpage du modeleur

| Banque 1 | Banque 2 |
|---|---|
| boucle, affichage, sélection, tirage, annuler, préparation des faces : ce qui tourne à chaque image | lecture des `.OBJ`, liste des fichiers, départ ; plus tard, les outils de l'étape 3 et l'écriture : ce qui tourne une fois par action |

- Les petites fonctions de texte (`commun.c`) sont dans les deux banques.
- **Annuler** perd une banque sur 14 : 39 états au lieu de 42, donc **38 niveaux** au lieu de 41.
- Limite à surveiller ensuite : les variables, 6 779 mots sur 8 192. Les 1 413 qui restent servent aussi à la pile.

## 5. Essai sur les cartes (deux minutes)

```
cd ~/Documents/Irchystem/build/banques2
cp -X DEUXB.IRX DEUXB.BK2 /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/banques2/DEUXB.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

Dans le Terminal de l'IM-1 : `deuxb`. **Attendu**, après une dizaine de secondes : quatre lignes `OK`. Relance-le deux ou trois fois, une fois avec Vague ouverte. Un blocage ou un `ECHEC` : on revient à la fonction dans le noyau.

**Résultat (Téo, 26/12)** : quatre lignes `OK`.

## 6. Réalisé dans le modeleur

`sh apps/modele/faire.sh` fait `MODELE.IRX` et `MODELE.BK2`.

| | Avant | Après |
|---|---|---|
| Banque 1 | 7 837 mots, 355 libres | 6 222 mots, **1 970 libres** |
| Banque 2 | | 2 180 mots, **6 012 libres** |
| Variables | 6 728 | 6 779, `zone2` (288) comprise |

| Fichier de `apps/modele/` | Contenu | Banque |
|---|---|---|
| `modele.c`, `edition.c`, `objet.c`, `calcul.c` | la boucle, l'affichage, choisir et déplacer, préparer les faces | 1 |
| `banque2.c`, `lecture.c`, `liste.c` | lire un `.OBJ`, la liste, le départ | 2 |
| `commun.c`, `vars.h`, `appels.h`, `passage.s` | petites fonctions, variables, liste des appels d'une banque à l'autre, passage | les deux |
| `relie.py` | écrit les têtes de banque et les adresses ; refuse une fabrication dangereuse ; signe `MODELE.BK2` | |

Essais, noyau `0x0C01`, dans l'émulateur : `banc_modele.py` 208 cas, `banc_editer.py` 287, `banc_piece.py`, et `banc_banques.py` (5 : `MODELE.BK2` bon, absent, vide, d'une autre fabrication, trop long). ECHECS : 0.

**Une troisième banque** existe depuis l'étape 4 ([rapport 19](19_modeleur_garder.md)) : `MODELE.BK3`, dans `banque(1)`, avec un pas de 3 au lieu de 2 (`va3`, `rev3`). Elle ne parle à la banque 2 que par la banque 1.

**Depuis l'étape 3** ([rapport 17](17_modeleur_creer.md) §11) : banque 1, 7 092 mots, **1 100 libres** ; banque 2, 8 069 mots, **123 libres**.

**Depuis l'étape 5a** ([rapport 20](20_modeleur_assembler.md) §10) : banque 1, 7 327 mots, **865 libres** ; banque 2, 7 911 mots, **281 libres** ; banque 3, 3 519 mots, **4 673 libres**.

Tirage, images par seconde : pièce 60 et 60 (un clic, tout), comme avant ; sphère de 240 faces 32 et 26, contre 26 et 20. Bureau complet avec cinq autres programmes : 30, comme avant.

**Depuis l'étape 5b** ([rapport 21](21_modeleur_placer.md) §9) : banque 1, 7 330 mots, **862 libres** ; banque 2, 7 909 mots, **283 libres** ; banque 3, 5 377 mots, **2 815 libres**.

## Le Terminal en deux banques (lot S1, 29/12/2026)

Même méthode, dans `apps/term/` (`passage.s`, `appels.h`, `banque2.c`, `relie.py`, `faire.sh`). `TERMINAL.BK2` va à la racine de la carte, avec `TERMINAL.IRX`.

| | Avant | Après |
|---|---|---|
| Banque 1 | 7 847 mots, 345 libres | 4 453 mots, **3 739 libres** : écran, saisie, redirections, programmes attachés |
| Banque 2 | | 4 209 mots, **3 983 libres** : analyse des lignes, scripts, `ls`, `cat`, jokers, Tab, `cc`, `as` |
| Ouverture, du bureau à l'invite | 149 ms | 182 ms |

- `banque(0)` porte le code ; la sortie redirigée passe en `banque(1)`, le texte passé en `banque(2)` à `banque(5)`.
- La banque 2 n'a aucune variable à elle. Ses chaînes (moins de 64 caractères) passent par la pile avant d'aller en banque 1 ; `relie.py` le vérifie.
- `ps` montre la taille de la banque 1 seule.
- Émulateur seulement ; pas encore essayé sur les vraies cartes.
