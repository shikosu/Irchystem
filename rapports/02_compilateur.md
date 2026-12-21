# Irchystem — Rapport 02 : le compilateur C (`cc`) et l'assembleur (`as`)

> Contrat de l'étape 3. Demande de Téo : un C **maison**, compilé **sur l'IM-1**, **optimisé au mieux** pour son processeur et sa carte graphique.
> Statut : **v1.1 — 21/12/2026** (v1.0 corrigée après l'écriture de `cc` et `as` : voir les « Écart » ci-dessous). Remplace la partie C du rapport 08 d'IM-1, sauf la liste du langage (§5.1), étendue ici.

---

## 1. La chaîne

```
 HELLO.C ──► cc ──► HELLO.S ──► as ──► HELLO.IMX
```

- `cc.c` et `as.c` sont écrits dans le C qu'ils compilent. **Le même source** marche sur le Mac (compilé par `clang`) et sur l'IM-1, avec la même sortie octet pour octet.
- Sur l'IM-1 : `run cc.imx hello.c`, puis `run as.imx hello.s`. Sur le Mac : `cc hello.c`, `as hello.s`.
- `cc [-c] [-t code] [-d variables] [-s depart.s] [-I dossier] prog.c [prog.s]` ; `as [-s] [-I dossier] prog.s [prog.imx]` (`-s` : table des étiquettes ; `-I` sur le Mac seulement). Noms de fichiers 8.3 sur l'IM-1.
- **Écart** : `cc.c` est coupé en plusieurs fichiers inclus (`cclex.c ccexp.c ccgen.c ccopt.c ccreg.c ccsor.c ccdecl.c`) ; `commun.c` (lecture, noms, erreurs, fichiers) sert à `cc` et à `as`.
- Le texte `.S` reste lisible, avec chaque ligne de C en commentaire (option `-c`).
- **Preuve finale** : dans l'émulateur, `CC.IMX` et `AS.IMX` se recompilent et donnent des fichiers identiques.

---

## 2. Le langage

Tout ce que liste le rapport 08 §5.1, et en plus :

| Ajout | Pourquoi |
|---|---|
| `enum`, tableaux à 2 dimensions, déclarations n'importe où dans un bloc, `for (int i = 0; …)` | écrire `cc.c` et l'OS proprement |
| `#ifdef` / `#ifndef` / `#else` / `#endif` | même source pour le Mac et l'IM-1 (`cc` définit `IM1`) |
| initialisation des variables globales (tableaux, chaînes, `struct`) | tables, polices, menus |
| pointeurs de fonction | événements des fenêtres |
| `const`, `static`, `volatile`, `register` acceptés | `static` limite au fichier, les autres sont ignorés |

Pas de `float`, `long`, `union`, champs de bits, `goto`, macros à paramètres.

**Écart (limites)** : dans une initialisation imbriquée, les accolades intérieures sont obligatoires ; un type, une `struct` ou une `enum` déclarés dans une fonction restent connus jusqu'à la fin du fichier ; une fonction a au plus 512 registres virtuels, 832 instructions et 500 étiquettes (environ 70 lignes de C dense : la plus grande fonction de `cc.c` en prend 40 %), sinon « fonction trop grande » : la couper en deux.

**Tout fait 16 bits** : `sizeof(char) == sizeof(int) == sizeof(int *) == 1`. `char` est **non signé** (0 à 65 535). `>>` est arithmétique sur `int`, logique sur `unsigned`. La division suit l'ISA v1.1 (arrondi vers 0).

### Fonctions intégrées

| Écriture | Code produit |
|---|---|
| `mulh(a, b)`, `mulhu(a, b)` | une instruction `MULH` / `MULHU` |
| `gfx(m0, m1, …)` | calcule tous les mots, puis un `SW` par mot vers `GFX_CMD` (`0xF0A3`), sans boucle ni appel ; ne vérifie **pas** la place dans la FIFO (c'est le rôle de la bibliothèque) |
| `asm("…");` | insère l'assembleur tel quel |

**Écart** : `gfx()` calcule d'abord les mots qui contiennent un appel de fonction ; les autres sont calculés chacun juste avant son `SW` (moins de registres, même résultat sauf si un mot lit une case que le précédent `SW` change, ce qui n'arrive pas avec `GFX_CMD`).

Un accès par pointeur se fait toujours vraiment et dans l'ordre : `*(int *)0xF020` relit `TIMER_MS` à chaque fois. Seules les variables locales dont on ne prend pas l'adresse vivent dans des registres.

---

## 3. Convention d'appel

| Registre | Rôle |
|---|---|
| R1, R2, R3 | arguments 1 à 3 (de gauche à droite), libres pour l'appelé ; R1 = valeur rendue |
| pile | arguments 4 et suivants : l'argument 4 est en `0(R6)` à l'entrée de l'appelé ; l'appelant les retire |
| R4, R5 | sauvegardés par l'appelé s'il s'en sert |
| R6 | pile, descend |
| R7 | adresse de retour ; une fonction qui en appelle une autre la sauve, et peut alors se servir de R7 comme registre de travail |

**Écart** : `as` allonge les branchements trop longs en passant par R7 (§5). Une fonction de plus de 250 mots (majorant calculé par `cc`) sauve donc toujours R7 ; au-dessous, aucun saut ne peut être allongé et R7 est un registre comme un autre.

C'est la convention du moniteur (rapport 01 d'IM-1 §8) : une routine en assembleur s'appelle directement depuis le C. **Pas de pointeur de cadre** : les locales sont repérées depuis R6.

**Fonction à arguments variables** (`printf`) : à l'entrée, elle range R1 à R3 sous les arguments de la pile ; ils se suivent alors tous en mémoire.

La fonction C `nom` s'appelle `_nom` en assembleur. Une `struct` se passe et se rend par pointeur seulement.

---

## 4. L'optimisation

Coûts **du nouveau cœur** ([rapport 03](03_processeur.md) §1), pour lequel `cc` optimise : tout 1 cycle, `LW` 3 en RAM et environ 10 en SDRAM, division 18. Sur le cœur actuel : 3, 5 et 20 ; le code reste juste, un peu moins bien réglé. `cc` lit une fonction entière, construit son arbre, puis produit le code. **Obligatoire** :

**Écart (méthode)** : l'arbre est construit pour chaque expression, pas pour la fonction entière. Chaque expression devient tout de suite des instructions sur des **registres virtuels** en nombre illimité, et c'est la liste de toute la fonction qui est optimisée puis répartie sur R1 à R5 et R7 par **coloriage de graphe** (avec rejet en pile des moins utiles, coût pondéré par la profondeur de boucle, copies fusionnées). Rien n'est écrit avant la fin de la fonction ; le résultat est meilleur que l'allocation par variable du point 2.

1. Calcul des constantes à la compilation ; `* / %` par une puissance de 2 (attention au signe pour `int`) ; division par une autre constante remplacée par `MULHU` ou `MULH` et des décalages quand c'est exact et plus court en cycles.
2. Allocation : les variables locales et paramètres les plus utilisés (une boucle multiplie le poids par 8) vont dans R4 et R5, et dans les registres d'arguments restés libres quand la fonction n'appelle personne.
3. Expressions évaluées dans les registres, sous-arbre le plus gourmand d'abord ; la pile seulement quand les registres manquent.
4. Comparaison et branchement fusionnés ; pas de `TST` quand les drapeaux viennent d'être mis par l'ALU ou `ADDI` (`LW`, `LLI`, `LUI`, `MUL` ne les touchent pas).
5. Constante la plus courte : `R0`, `ADDI` (−32 à 31), `LLI` (0 à 255), sinon `LLI` + `LUI`. Une adresse déjà dans un registre est réutilisée (registres d'E/S voisins, champs d'une `struct`, variables globales voisines).
6. Adressage `imm6(rs)` pour les champs, les indices constants et les locales.
7. Boucles `while` et `for` testées en bas.
8. Passe finale sur les instructions : copies inutiles, sauts vers un saut, code mort, `LW` juste après un `SW` au même endroit de la pile.

**En plus** (chacune se coupe sur le Mac par `cc -x masque`, pour chercher une faute) : calculs déjà faits dans le même bloc ; calculs invariants sortis des boucles, et `(x + y) + b` regroupé en `(b + y) + x` pour que `b + y` sorte ; dans une boucle intérieure, `base + i * k` (ou `i << k`) suivi par un registre qui avance avec le compteur ; `for (i = 0; i < n; i++)` dont le compteur ne sert à rien d'autre compté vers 0 (`ADDI` + `BNE`) ; `while (n--)` testé par la retenue de l'`ADDI` ; `x & 0x8000` testé par le signe ; comparaison à une petite constante (−32 à 32 selon le test) par `ADDI R0,…` ; tests de garde du début (`if (n < 2) return n;`) faits avant le prologue ; appel terminal (`return f(x);` devient un saut) ; une seule sortie quand l'épilogue est long ; une fonction appelée ne détruit que les registres qu'elle touche vraiment, et l'appelant s'en sert.

**Mesure** : `tests/c/perf/` contient une dizaine de programmes (boucle de copie, crible, tri, Bresenham, projection d'un point 3D, envoi de lignes à la carte graphique…), chacun avec sa version assembleur écrite à la main. Le banc affiche le rapport des cycles. **Objectif : 1,5 fois l'assembleur au plus en moyenne**, sans tricher sur les versions à la main.

---

## 5. L'assembleur `as`

- Même langage que `outils/im1asm.py` d'IM-1 (étiquettes, pseudo-instructions, `.org .word .string .equ .include`). Pour un programme sans saut trop long, **même binaire** qu'`im1asm.py`.
- En plus : `.space n` (n mots à 0) ; un `Bcc`, `B`, `J` ou `CALL` trop loin est **allongé tout seul**. La forme longue de `CALL` et `J` passe par R7 (`LLI`, `LUI`, `JALR`) ; `cc` ne garde donc rien dans R7 à travers un saut. S'il y a mieux, le compilateur et l'assembleur se mettent d'accord et ce texte est corrigé.
- **Écart (formes longues exactes)** : `B`/`J` trop loin → `JAL` (±2 048 mots, détruit R7), puis `LLI R7` / `LUI R7` / `JALR R0,R7,0` ; `Bcc` → condition inverse par-dessus la forme longue de `B` ; `CALL` → `LLI R7` / `LUI R7` / `JALR R7,R7,0`. On relit tout le texte jusqu'à ce qu'aucune étiquette ne bouge.
- **Écart (directives ajoutées)** : `.code .const .data .bss` (sections rangées dans cet ordre ; `.bss` n'est pas dans le fichier), `.dorg n` (adresse des données), `.func nom` (début d'un morceau, **supprimé si personne ne cite ses étiquettes** : c'est ainsi que les fonctions de bibliothèque jamais appelées disparaissent, §7 ; `.func` sans nom : toujours gardé), `.chars "…"` (sans 0 final), `\xHH` dans les chaînes, étiquettes fournies `__ldata __data __bss __end`.
- Sortie `.IMX` : un mot d'adresse, puis le programme, octet haut d'abord. `cc` range le code, puis les constantes, puis les variables initialisées, puis les variables à zéro, qui ne sont **pas** dans le fichier : `crt0` les efface.
- Options de `cc` : adresse du code (défaut `0x1000`) et adresse des données si elles sont ailleurs (applications de l'étape 4 : code en `0xC000`, données en `0xA000`).

---

## 6. Tenir dans l'IM-1

| Zone | Taille | Usage |
|---|---|---|
| `0x1000`–`0x7BFF` | 27 648 mots | code du compilateur, ses variables, l'arbre de la fonction en cours, sa pile |
| `0xA000`–`0xBFFF` et `0xC000`–`0xDFFF` | 2 × 8 192 mots (SDRAM, `LW` ≈ 12 cycles) | noms, symboles, types ; aucune bascule de banque nécessaire |

**Écart** : il faut des bascules de banque. `cc` : fenêtre 0 = noms (banque 2), symboles et types (3), ensembles de vie (4), graphe d'interférence (5 et 6) ; fenêtre 1 = instructions de la fonction en cours (7). `as` : son image du programme dans les banques 8 et suivantes. `crt0` rend les deux banques au moniteur comme il les a reçues.

- `cc.c` range ses grandes tables avec deux macros (une par fenêtre) : des tableaux ordinaires sur le Mac, des adresses fixes sur l'IM-1.
- **Budget : 22 000 mots de code au plus** pour chacun des deux programmes. Au-delà, prévenir : on coupera en deux passes.
- Fichiers : API `0x15` du moniteur, opérations 1 et 6 à 10 (README d'IM-1). Un seul fichier lu et un seul écrit à la fois ; il n'y a **pas** d'opération « se placer » : après un `#include`, on rouvre le fichier et on relit jusqu'au bon endroit.
- Erreur : `HELLO.C:12: ';' attendu`, arrêt à la première. Dépassement d'une table : message clair, jamais de code faux.

---

## 7. La bibliothèque

| Fichier | Contenu |
|---|---|
| `lib/crt0.s` | efface les variables, installe une pile à soi, appelle `main`, rend la main au moniteur |
| `lib/im1.h` | noms de tous les registres d'E/S, souris et touches comprises (rapport 01) |
| `lib/libc.c`, `lib/libc.s` | `putchar getchar puts printf` (`%d %u %x %c %s`), `strlen strcpy strcmp memcpy memset`, `abs`, `atoi`, fichiers en flux |
| `lib/dessin.c` | carte graphique : place dans la FIFO, surfaces, rectangle, ligne, copie, texte ; servira aux fenêtres |

`cc` n'inclut que ce que le programme demande : une fonction de bibliothèque jamais appelée ne doit pas prendre de place.

---

## 8. Tests

1. `tests/c/` : au moins 40 petits programmes avec leur sortie attendue, exécutés dans `im1emu.py`.
2. **Test aléatoire** : un générateur Python produit des fonctions (expressions, boucles, tableaux, appels) et calcule lui-même le résultat sur 16 bits ; au moins 2 000 programmes sans écart.
3. Tests d'erreur : chaque message sort avec le bon numéro de ligne.
4. `cc` et `as` compilés par eux-mêmes, dans l'émulateur : fichiers identiques.
