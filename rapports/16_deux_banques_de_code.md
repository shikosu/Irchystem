# 16. Deux banques de code dans un programme

**v0.1, 26/12/2026.** Le modeleur ([rapport 15](15_modeleur_editer.md) §7) remplit sa banque de code : 7 837 mots sur 8 192. Téo a choisi une deuxième banque. Ce rapport dit comment, **sans changer ni le noyau, ni `cc`, ni `as`**.

État : prouvé par un petit programme, dans l'émulateur et en simulation Verilog. **Pas encore essayé sur les vraies cartes. Le modeleur n'est pas encore découpé.**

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

**Exception à la règle du rapport 03**, acceptée par Téo le 26/12, à condition que l'essai sur les cartes (§5) réussisse : `BANK1` peut aussi être changé depuis la SDRAM, par `passage.s` seulement.

## 2. Contrat

| Point | Règle |
|---|---|
| Fichiers | `NOM.IRX` (banque 1, lancé par le noyau) et `NOM.BK2` (banque 2, même format : un mot d'adresse, puis le code). Pas « .IRX » : le menu du fond ne le montre pas |
| Banques | banque 2 = `banque(0)` = `BANK1` + 2. Il reste 13 banques au programme |
| Chargement | par le programme, au départ : lecture par mots, puis `ecrire_banque()`. Fichier absent : message clair |
| Tête des banques | `0xC000` : un mot ; `0xC001` : `passage.s` (38 mots) ; puis `tab`, les adresses des fonctions que l'autre banque peut appeler |
| Appel | un relais de quelques mots par fonction, dans la banque qui appelle |
| Arguments | **trois au plus**, un résultat ; R4 et R5 gardés |
| Appels imbriqués | permis, dans les deux sens : 3 mots de pile par passage |
| Variables | toutes déclarées dans la banque 1. La banque 2 les voit par `extern`, avec leurs adresses tirées de `b1.sym` ; elle n'en a **aucune à elle** (vérifié à la fabrication) |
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

## 4. Découpage prévu du modeleur

| Banque 1 | Banque 2 |
|---|---|
| boucle, affichage, sélection, tirage : ce qui tourne à chaque image | outils de l'étape 3, lecture et écriture des `.OBJ`, liste des fichiers : ce qui tourne une fois par action |

- `calcul.c` est en partie dans les deux banques, pour ne pas passer de l'une à l'autre dans les boucles.
- **Annuler** perd une banque sur 14 : 39 états au lieu de 42, donc **38 niveaux** au lieu de 41.
- Limite à surveiller ensuite : les variables (6 728 mots sur 8 192, la pile dans le reste).

## 5. Essai sur les cartes (deux minutes)

```
cd ~/Documents/Irchystem/build/banques2
cp -X DEUXB.IRX DEUXB.BK2 /Volumes/IM1/
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/banques2/DEUXB.sha256; cd ~
dot_clean /Volumes/IM1
diskutil eject /Volumes/IM1
```

Dans le Terminal de l'IM-1 : `deuxb`. **Attendu**, après une dizaine de secondes : quatre lignes `OK`. Relance-le deux ou trois fois, une fois avec Vague ouverte. Un blocage ou un `ECHEC` : on revient à la fonction dans le noyau.
