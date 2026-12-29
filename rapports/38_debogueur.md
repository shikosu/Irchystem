# 38. Le débogueur : `DEBUG.IRX` (lot P3)

**v1.0, 29/12/2026.** Contrat. Logiciel seulement : le processeur n'a ni point d'arrêt, ni pas à pas.

**Fini quand**, sur l'IM-1, on trouve sans `printf` pourquoi un programme écrit dans l'éditeur se trompe : on l'arrête sur une ligne, on lit ses variables, on avance ligne par ligne.

## 1. Le principe

`DEBUG` **interprète** le programme : il lit chaque instruction dans le `.IRX` chargé et la fait lui-même. Le programme essayé ne tourne donc jamais directement, sauf pendant ses appels au noyau. Trois conséquences :

- une boucle infinie, un saut au hasard ou une écriture hors de sa mémoire ne figent plus l'IM-1 : le débogueur les voit et s'arrête dessus ;
- un point d'arrêt ne change pas une ligne du programme ;
- il va plus lentement : **au moins 150 000 instructions par seconde** visées. C'est assez pour un programme à fenêtre simple, pas pour Lune.

Un appel au noyau (table `0x1040`) ou au moniteur est **vraiment fait**, avec la mémoire et la pile du programme essayé en place (`BANK0`, `BANK1`), puis l'interprétation reprend. Ses fenêtres s'ouvrent donc pour de bon, et appartiennent au débogueur.

## 2. Les symboles et les lignes

- Fonctions et variables globales : la table que `as -s` écrit. `cc` et `as` ne changent pas s'ils suffisent.
- Lignes du source : il faut savoir quelle instruction vient de quelle ligne. `CC.IMX` n'a que 606 mots libres : à étudier d'abord. Dans l'ordre de préférence : une option de `cc` qui écrit une marque de ligne dans le `.S` ; un second passage par un autre outil ; sinon, déboguer par fonctions et par lignes d'assembleur, et l'écrire ici.
- Variables locales : si `cc` peut dire où elles sont sans dépasser sa place ; sinon, les registres et la pile.
- Commande `ccd NOM.C`, un script ou un programme de `/BIN` : compile avec ce qu'il faut (`NOM.IRX`, `NOM.SYM`...).

### 2.1. Étude et choix (29/12/2026)

`CC.IMX` : 21 356 mots de code, 5 686 de variables ; il reste 606 mots, dont 277 pour sa pile (mesurés quand il compile `cc.c`), donc **329 vraiment libres**.

| Piste | Mesure | Verdict |
|---|---|---|
| `cc -c` (chaque ligne de C en commentaire) | aucun mot de plus, mais une fonction n'est écrite qu'à sa fin : les commentaires viennent tous avant son code | ne dit pas quelle instruction vient de quelle ligne |
| Une option de `cc`, avec lignes et variables locales | **+ 701 mots**, sans les tests de l'option | ne tient pas |
| Les lignes seules | tiendrait peut-être, mais les optimisations mélangent les lignes (calculs sortis des boucles, variables sans place fixe) | un pas à pas qui saute d'une ligne à l'autre, des variables fausses |
| **Un deuxième compilateur fait du même source** : `cc/ccg.c` = `#define DEBOG 1` + `#include "cc.c"` | `CCG.IMX` 20 097 mots et 7 064 de variables, pile 203 ; `ASG.IMX` 4 856 mots | **choisi** |

- `CC.IMX` et `AS.IMX` n'en portent **pas un mot** : ils sont identiques, octet pour octet, à ceux d'avant, comme tous les programmes du dépôt. Les morceaux propres au débogueur sont entre `#ifdef DEBOG`.
- `CCG.IMX` tient parce qu'il **ne fait pas** les passes que le débogueur ne veut pas (calculs partagés, sortis des boucles, compteurs suivis).
- Dans une fonction écrite par l'utilisateur, **chaque variable locale est en mémoire, à la même place de la pile pendant toute la fonction** : on peut la lire et l'écrire à tout moment, et rien ne passe d'une ligne à l'autre dans un registre. Une fonction de bibliothèque est compilée comme d'habitude, sans marques : on l'exécute, on n'y entre pas. « De l'utilisateur » : le `.c` donné à `ccd`, et les `.c` qu'il inclut lui-même par des `.c`.
- Le code est plus long de 3 à 27 % (Calculatrice 2 245 → 2 613 mots, Démineur 1 871 → 2 274, Musique 6 351 → 7 821).
- `ccg` met dans le `.S` des marques `;!`, qui sont des commentaires pour `as` ; `asg` les recopie dans `NOM.SYM`, à côté de `NOM.IRX`.

**`NOM.SYM`** : du texte, une ligne par renseignement : une adresse sur quatre chiffres hexadécimaux, un signe, la suite. Dans une fonction, les lignes sont dans l'ordre des adresses.

| Ligne | Sens |
|---|---|
| `C86C!` | fin du code, début des constantes (première ligne du fichier) |
| `C0EE _somme` | étiquette du code (une fonction), comme `as -s` |
| `C0EE"CALC.C` | cette fonction vient de ce fichier |
| `C0F7:14` | la ligne 14 du source commence là |
| `C0F7@_i 4 i` | variable locale ou paramètre `i`, au mot 4 depuis R6, du type `i` |
| `C0EE&_n A00A i` | variable `static` d'une fonction, à l'adresse `A00A` |
| `C109}1` | fin d'un bloc : une variable de moins |
| `C109#_tab A004 [10]i` | variable globale (`FFFF` : personne ne s'en sert, elle n'est pas dans le programme) |
| `C109._x 9 0 i` | la struct n° 9 a un champ `x`, au mot 0 |

Types : `i` int, `u` unsigned, `c` char, `v` void, `f` fonction, `s9` struct n° 9, `*T` pointeur vers T, `[10]T` tableau.

Essais : `outils/test_ccg.py` (les 43 programmes de `tests/c` et 300 au hasard donnent la même sortie avec `ccg` ; `CCG.IMX` et `ASG.IMX` dans l'émulateur écrivent les mêmes fichiers que sur le Mac ; forme du `.SYM`).

## 3. La fenêtre

- `debug NOM [arguments]`. Étirable. Le source avec la ligne en cours, les points d'arrêt en marge (clic) ; à côté, les registres et les variables choisies ; dessous, la pile des appels et les messages.
- `F9` point d'arrêt, `F5` continuer, `F10` ligne suivante, `F11` entrer dans la fonction, `Maj+F11` en sortir, `F6` arrêter tout de suite, `Maj+F5` recommencer.
- Variables : décimal, hexadécimal, caractère ; tableaux et chaînes ; on peut écrire une valeur. Une valeur qui vient de changer est en rouge.
- Condition d'un point d'arrêt : `NOM == nombre` (et `!= < >`), ou « au bout de N passages ».
- L'éditeur : `Maj+F6` lance le débogueur sur le fichier ouvert, si la place le permet.

## 4. Ce qu'il attrape tout seul

| Faute | Message, avec la ligne et la pile des appels |
|---|---|
| division par zéro | `division par zéro` |
| lecture ou écriture par un pointeur nul, ou hors de la mémoire du programme et des registres permis | `accès à 0xXXXX` |
| pile qui descend dans les variables | `pile pleine` |
| saut hors du code, instruction réservée | `saut à 0xXXXX` |

## 5. Limites

Pas de `outil()` ni de `plein()`, pas de deuxième banque de code (Terminal, éditeur...), pas de programme qui change lui-même `BANK0` ou `BANK1` autrement que par `lib/banques.s`. Un message clair dans chaque cas. Le temps que mesure le programme essayé (`ms()`) est le vrai.

## 6. Vérifications

- L'interpréteur contre `build/emu`, le modèle de référence : 300 programmes au hasard (`outils/alea.py`) et tous ceux de `tests/c`, mêmes registres, mémoire et drapeaux.
- Chaque faute du §4, dans une fonction, une boucle, un appel imbriqué. Pas à pas sur chaque forme d'instruction du C. 200 points d'arrêt au hasard.
- Calculatrice, Démineur et Bureaux essayés sous le débogueur : même écran que sans lui.
- `CC.IMX` se recompile toujours à l'identique.
