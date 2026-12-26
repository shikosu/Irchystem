# Rapport 10 : le Terminal confortable, et de la place dans le noyau

> Statut : **v1.2 — 26/12/2026.** 1.0 et 1.1 (`cp` et `mv` demandent avant de remplacer) : essayées sur la carte le 26/12, tout est bon ([fiche_essai_terminal.md](fiche_essai_terminal.md) §6). 1.2 (flèches ← et →, §2 bis) : essayée sur la carte le 26/12, tout marche. 1.3 (Retour arrière tenu, Suppr, Début, Fin) : dans l'émulateur, à essayer. Choix N1 à N9 validés par Téo le 26/12 (§5).

## 0. Ce que Téo a décidé le 23/12

- D'abord libérer environ 2 000 mots dans le noyau, sans rien changer à l'écran.
- Puis un Terminal plus confortable : revenir en arrière dans le texte (Page haut), finir un nom avec Tab, les jokers `*` et `?`. Pas de changement dans la façon dont les programmes parlent au noyau : `version()` reste 0x0902.
- `rm` avec un joker demande avant d'effacer. `rm -f` s'en passe (pour les scripts).
- Ensuite, à la relecture du choix N7 : `cp` et `mv` avec un joker demandent aussi avant de remplacer.
- Pour les choix imprévus : prendre le plus prudent, et le noter ici.

## 1. Page haut, Page bas

| Touche | Effet |
|---|---|
| Page haut | remonte de 20 lignes (une ligne reste en commun) |
| Page bas | redescend de 20 lignes |
| toute autre touche, ou une sortie qui arrive | revient en bas ; la touche est prise |

- 448 lignes sont gardées. La 449e efface la plus vieille. `efface` vide l'écran, mais pas le texte gardé.
- Le curseur n'est pas dessiné tant qu'on est remonté.
- Cela marche aussi pendant qu'un programme attend une ligne, ou pendant un script.

**Comment.** La ligne en cours est dans `ici[]`. Quand elle finit, `a_la_ligne()` la range dans un anneau :

```
 ligne r (0 à 447)  ->  banque en plus  1 + r / 112,  adresse  0xA000 + 73 * (r % 112)
                        (4 banques de SDRAM du Terminal, 112 lignes de 73 caractères dans chacune)
```

`voir(v)` redessine les 21 lignes, remontées de `v` lignes. Pour copier un mot d'une banque à l'autre, `BANK0` change deux fois : la pile, qui est dans `BANK0`, disparaît pendant ce temps. Les deux routines gardent donc tout dans les registres, y compris R6 (la pile), rangé dans une variable et repris à la fin. C'est permis parce que l'IM-1 n'a pas d'interruption.

## 2. Tab

Le dernier mot tapé est complété :

| Mot | Cherché dans |
|---|---|
| le premier de la ligne, sans `/` | les commandes du Terminal, puis les `.IRX` du dossier courant, de `/BIN` et de la racine (sans leur extension) |
| les autres, ou un mot avec `/` | les fichiers et les dossiers |

- Tab ajoute ce que toutes les réponses ont en commun. S'il n'y a qu'une réponse, il ajoute aussi une espace, ou `/` après un dossier.
- S'il n'y a rien à ajouter et plusieurs réponses, elles s'affichent et la ligne revient dessous.
- Le nom est ajouté en minuscules, sauf si une majuscule est déjà tapée dans le mot.
- Si le curseur est au milieu de la ligne, Tab complète le mot qui est juste avant lui.

## 2 bis. Flèches gauche et droite (1.2, demandées par Téo le 26/12)

- ← et → déplacent le curseur dans la ligne tapée. Sur un caractère, le curseur est ce caractère en blanc sur noir.
- Ce que l'on tape s'insère à cet endroit ; Retour arrière efface le caractère d'avant ; Entrée envoie toute la ligne.
- Une flèche **tenue** se répète : un pas tout de suite, puis, après 400 ms, un tous les 40 ms environ, jusqu'au relâchement ou à une autre touche.
- **1.3** : Retour arrière tenu se répète comme les flèches ; Suppr (tenue aussi) efface le caractère sous le curseur ; Début et Fin vont au début et au bout de ce qui est tapé.
- Cela marche aussi dans la ligne d'entrée d'un programme. S'il écrit pendant la saisie, le curseur retourne au bout, et ← comme Retour arrière s'arrêtent à son texte (avant, Retour arrière l'effaçait à l'écran). Ce que l'on avait tapé avant ce texte ne se corrige plus, mais part bien avec Entrée. Limite : la comparaison se fait caractère par caractère ; si le texte du programme finit comme la ligne tapée, ← peut y entrer.

**Comment.** `ap` est le nombre de caractères après le curseur ; `col` reste la fin de la ligne, donc le texte passé et le défilement ne changent pas. Le noyau n'envoie qu'un événement par appui (rapport 05) : pour la répétition, le Terminal demande des `IMAGE` tant que la flèche est tenue, et la regarde avec `tenue()`. Le noyau ne change pas ; les autres touches et les autres programmes ne se répètent pas.

## 3. Les jokers

`*` : zéro caractère ou plus. `?` : un seul. Dans le dernier nom d'un chemin seulement (`JEUX/*.C`), sans tenir compte des majuscules.

| Commande | Avec un joker |
|---|---|
| `ls` | tous les noms qui répondent, dossiers compris |
| `cat`, `wc`, `grep` | chaque fichier ; `grep` met `NOM:` devant ; son MOTIF n'est jamais un joker |
| `cp`, `mv` | SOURCE seulement ; DEST doit être un dossier qui existe. S'il y a des fichiers à remplacer : `remplacer 3 fichiers ? o/n` ; `o` ou `O` fait tout, toute autre réponse ne fait rien et rend 1 |
| `rm` | compte, puis demande `effacer 12 fichiers ? o/n` ; `o` ou `O` efface, toute autre réponse n'efface rien et rend 1 |

- Rien ne répond : `Z* : fichier introuvable`, code 1. Le dossier n'existe pas : `dossier introuvable`.
- À part `ls`, aucune commande ne prend les dossiers.
- **C'est la commande qui cherche les fichiers, pas le shell.** Un programme ne reçoit que 63 caractères d'arguments : le shell ne pourrait pas lui donner 40 noms. `apps/term/joker.c` sert au Terminal et aux programmes de `/BIN`.
- `rm -f`, `cp -f` et `mv -f` ne demandent rien.
- `cp` et `mv` ne posent pas de question s'il n'y a rien à remplacer, ni sans joker (choix T13). Un dossier du même nom et un fichier copié sur lui-même ne sont pas comptés.
- Lancées avec `&`, ces commandes n'ont pas d'entrée : là où elles demanderaient, elles ne font rien.
- Avec `>`, la question part dans le fichier et ne se voit pas : utiliser `-f`.

## 4. La place

**Noyau.** La police (2 048 mots) est copiée au départ dans la banque 44 de SDRAM, réservée au noyau et vide jusque-là. Sa place en RAM devient le tampon `tdem` (2 048 mots aussi). `gcolorie()`, seule à lire la police, la prend dans la banque.

| | Avant | Après |
|---|---|---|
| Fin des variables du noyau | 0x7AEB | 0x7313 |
| Pile du noyau | 277 mots | 2 285 mots |
| Jamais touchés après une session avec Médias (`mem`) | 146 | 2 154 |

**Terminal.** En 1.3 : 7 901 mots de code sur 8 192, il en reste 291. En 1.0 : 7 528 mots (6 941 avant), 6 753 de variables. Sur les 1 439 mots de pile, 811 n'ont jamais été touchés pendant l'essai. L'ancien seuil d'alerte était de 7 200 mots : il est dépassé, et il reste 664 mots. Pour tenir, `rm` est devenu `/BIN/RM.IRX`, et la liste courte d'`aide` est passée dans `/BIN/AIDE.IRX`.

**Vitesse** (émulateur) : `cat` de 500 lignes prend 87 images, comme avant.

## 5. Les choix faits sans toi

| # | Choix fait | Pour | Contre | Pour changer |
|---|---|---|---|---|
| N1 | 448 lignes gardées | 21 écrans ; 4 des 14 banques en plus du Terminal | un long `cat` perd son début | facile : jusqu'à 1 456 lignes |
| N2 | `efface` garde le texte passé | on ne perd rien par erreur | on ne peut pas le vider | une ligne |
| N3 | une sortie qui arrive ramène en bas | on ne rate pas un message | on ne peut pas lire le passé pendant qu'un programme écrit sans arrêt | facile |
| N4 | Tab complète en minuscules | comme on tape d'habitude | l'écran montre `alpha.txt` pour `ALPHA.TXT` | une ligne |
| N5 | `cp A B C DOSSIER` (plusieurs noms écrits) reste refusé : « trop d'arguments » | aucun risque de se tromper de destination | il faut un joker ou plusieurs `cp` | une dizaine de lignes par commande |
| N6 | les jokers ne prennent pas les dossiers, sauf `ls` | `rm *` et `mv *` ne touchent jamais un dossier | un dossier se déplace par son nom | facile |
| N7 | **changé par Téo le 23/12** : `cp` et `mv` avec un joker demandent avant de remplacer, comme `rm` ; `-f` s'en passe | on n'écrase plus plusieurs fichiers par erreur | une question de plus ; c'est tout ou rien, pas fichier par fichier | — |
| N8 | `head`, `tail`, `hexdump`, `cc` et `edit` ne prennent pas les jokers | ils n'acceptent qu'un fichier | message « introuvable » | — |
| N9 | `rm` et `aide` sont lus sur la microSD | de la place dans le Terminal | ils ne marchent plus si `/BIN` manque ; avec `>`, les erreurs de `rm` vont dans le fichier | — |

**Validés par Téo le 26/12** : tous gardés, N7 dans sa nouvelle forme.

## 6. Vérifications

`tests/terminal/scenarios10.py`, sur l'écran relu caractère par caractère et la carte relue par mtools :

| Banc | Contenu |
|---|---|
| S95 | chaque page exacte, retour au pixel près, anneau plein, programme attaché, script |
| S96 | Tab : fichiers, dossiers, commandes, chemins, liste, ligne pleine, ligne vide |
| S97 | jokers de `ls`, `cat`, `cp`, `mv`, `wc`, `grep` ; 30 fichiers déplacés sans en oublier |
| S98 | `rm`, `cp` et `mv` : question, `o`, `n`, Entrée, Ctrl+D, `-f`, script, `&` ; le compte des fichiers à remplacer |

Contrôles négatifs : une version sabotée doit faire échouer son banc.

| Sabotage | Résultat |
|---|---|
| l'anneau ne se sert que d'une banque | S95b échoue |
| Tab ne regarde plus la longueur de la ligne | S96b échoue |
| `mv` ne regarde pas si le fichier est encore là | S97b échoue (`mv` ne finit pas) |
| `rm` compte aussi les dossiers | S98a échoue ; un premier essai passait, le cas `rm jeux/*` a été ajouté pour cela |
| `rm` ne recule pas dans la liste après un effacement | **S98 passe quand même** : `lister()` garde un curseur. Le recul sert quand un autre programme lui fait perdre ce curseur ; aucun banc ne le montre |
| `cp *.C .` compte les fichiers copiés sur eux-mêmes | S98c échoue |
| un dossier du même nom est compté comme un fichier à remplacer | S98c échoue |
| une autre touche n'arrête pas la flèche tenue | S99 échoue |
| Tab ne tient pas compte du curseur | S99 et S99c échouent |
| ← ne compare plus l'écran à la ligne tapée | S99b échoue |

**Régression du 23/12**, sur les quatre cartes émulées (9, 10, v2, v2 avec `LINE_V`) : 41 suites, toutes passent. S95 à S98 : 116/116 sur chaque carte.

- Au premier passage, `tests/apps` échouait sur les quatre cartes (5 vérifications) : la carte SD de ce banc n'avait ni `rm` ni `aide`, devenus des programmes. Le banc les y met maintenant, et passe (210/210). Les vérifications n'ont pas changé.
- Le noyau allégé a aussi été essayé seul, avec l'ancien Terminal : `noyau`, `os`, `apps` et S90 à S94 passent sur les quatre cartes.
- Version 1.1 (`cp` et `mv` demandent) : seuls `CP.IRX`, `MV.IRX`, `RM.IRX` et `AIDE.TXT` changent ; le noyau et le Terminal sont les mêmes, octet pour octet. Les suites qui s'en servent ont été refaites sur les quatre cartes : S82 à S86, S88, `tests/apps` (210/210), S95 à S98 (145/145).
- Version 1.2 (flèches) : seuls `TERMINAL.IRX` et `AIDE.TXT` changent. Suites refaites sur les quatre cartes : `tests/os`, `tests/apps`, S82 à S88, S90 à S94, S95 à S99 (226/226). S99 : flèches, insertion, touche tenue ; S99b : un programme écrit pendant la saisie ; S99c : Tab et la marge. Le défaut de S99c ne se voyait pas à l'écran : la case lue par erreur valait 0, le banc doit y mettre une lettre.
