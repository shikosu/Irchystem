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
