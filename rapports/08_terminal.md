# Irchystem — Rapport 08 : un Terminal complet (commandes, shell, éditeur, sous-dossiers)

> Contrat de l'étape 8. Statut : **23/12/2026 — choix T1 à T22 tranchés par Téo (§0, §11) ; phases 1 à 4 codées et essayées dans l'émulateur sur les quatre cartes (§12). Sur la carte : `cc suivre.c` passe en `vid1` et en `vid0` (23/12, livraison 3 du CPU) ; la fiche de la phase 4 reste à passer.** (v0.1 du 22/12 : la proposition, avant tout code.)
> Fini quand : sur l'IM-1, on range ses fichiers dans des dossiers, on écrit un programme C avec `edit`, on le compile (`cc`, ou F5 dans l'éditeur), on le lance depuis le Terminal et il y écrit avec `printf`. Un script `sh` refait tout cela. D'abord dans l'émulateur, puis sur la carte quand le processeur est réparé.
> S'appuie sur les rapports 05, 06 et 07 : même table du noyau, numéros à la suite (36 et plus), rien n'est renuméroté.

Les tailles viennent des fichiers `.sym` de `build/os/` (22/12). Les places libres du moniteur viennent de l'inventaire du FAT32 fait le même jour (lecture des `.lst`). Les autres chiffres sont des calculs, dits comme tels.

---

## 0. Ce que Téo a décidé le 22/12

- Quatre familles de commandes : fichiers (`cp`, `mv`, `wc`, `head`, `tail`, `grep`, vidage hexadécimal, `df`) ; programmes et système (`ps`, `kill`, `mem`, `uptime`, `version`, `carte`, `bureau n`) ; un éditeur (`edit fichier.c`) ; le shell (`echo`, `>` et `>>`, `sh fichier.txt`, variables simples).
- Des sous-dossiers : `cd`, `mkdir`, `rmdir`, des chemins.
- Rangement mixte : les petites commandes dans `TERMINAL.IRX`, les grosses (l'éditeur au moins) dans des programmes à part.
- Des noms Unix. `aide`, `heure`, `efface`, `ls`, `cat`, `rm`, `cc`, `as` gardent leurs noms.

---

## 1. Vue d'ensemble

### 1.1 Les morceaux

| Morceau | Où | Fichiers | Lot (§9) |
|---|---|---|---|
| Fonctions 36 à 48 du noyau : programmes, arguments, sorties, mémoire, temps | `IRCHYS.IMX` | `os/noyau.c`, `os/lancer.c`, `os/gpu.c`, `os/irx_table.s`, `lib/irx.h`, `lib/libirx.c` | 1A |
| Fonctions 49 à 56 du noyau : fichiers et dossiers sur la carte SD | `IRCHYS.IMX` | `os/sd.c`, `os/fat.c` (nouveau), `os/moniteur.h` (nouveau), `lib/libc.c` | 1B puis 4A |
| Le shell et les petites commandes | `TERMINAL.IRX` | `apps/terminal.c`, `apps/term/*.c` (nouveau dossier) | 2A, 2B, 4B |
| L'aide détaillée | `AIDE.TXT` sur la carte | `os/aide.txt` | 2B |
| L'éditeur | `EDIT.IRX`, programme à part | `apps/edit.c`, `lib/banques.s`, `lib/banques.h` | 3A |
| Les bancs | émulateur | `tests/terminal/` (nouveau) | 1C, 2C, 3B, 4C |

Les morceaux du Terminal sont dans `apps/term/` et non dans `apps/` : `os/faire.sh` fait un `.IRX` de chaque `apps/*.c`. `terminal.c` les inclut (`#include "term/shell.c"`).

### 1.2 Ce qui ne change pas

- Le moniteur, sa ROM et le `.fs` de la carte CPU (voie conseillée, §6.1).
- La règle d'`irx.h` : **pas d'`evenement()` avec un fichier ouvert**. Le moniteur n'a qu'un flux de lecture et un flux d'écriture pour tout le monde. Elle vaut aussi pour les nouvelles fonctions qui peuvent rendre la main : `vers_parent()` et `lire_parent()` (§2.3).
- Une commande du Terminal se fait **en entier dans un seul tour** du Terminal, comme `cat` aujourd'hui. L'écran se met à jour à la fin. Échap tenue l'arrête (§3.8).
- Le Terminal garde sa zone de 600 × 340, ses 21 lignes de 73 colonnes et son dessin (rapport 06 §3).
- `dossier()` (n° 26) garde son contrat : les fichiers de la racine. Le menu du fond s'en sert toujours.

### 1.3 Ce qui est nouveau pour un programme

- Il peut recevoir des **arguments** : `edit bonjour.c` lance `EDIT.IRX` avec `bonjour.c`.
- Lancé depuis le Terminal, il peut y **écrire** (`printf`) et y **lire** (`getchar`) : ce sont des programmes texte, sans fenêtre (choix T5).
- Il a un **dossier courant** et peut donner des **chemins** à `ouvrir()`, `creer()`, `supprimer()` et `lancer()` (lot 4).

---

## 2. Le noyau : fonctions 36 à 56

### 2.1 La table

On ajoute à la fin de `irx_table.s`. Les numéros deviennent définitifs quand le lot 1 est livré.

| N° | Fonction | Rôle | Lot |
|---|---|---|---|
| 36 | `int lancer_avec(char *nom, char *ligne, int lien)` | lance un `.IRX` avec une ligne d'arguments (63 caractères au plus). `lien` = 1 : le programme est **attaché** à l'appelant (§2.2). Rend la place, ou −1 | 1A |
| 37 | `int lire_arguments(char *d, int max)` | mes arguments dans `d` (`max` − 1 caractères au plus, puis 0) ; rend leur longueur, 0 s'il n'y en a pas | 1A |
| 38 | `int ma_place(void)` | ma place, de 0 à 15 | 1A |
| 39 | `int info_place(int p, char *nom, int *t)` | la place *p* : rend 0 si elle est libre, −1 hors de 0-15, sinon 1. `nom` : le nom du fichier (12 caractères au plus, puis 0). `t[0]` fenêtres ; `t[1]` secondes de processeur depuis le lancement ; `t[2]` mots de code lus au lancement ; `t[3]` place du parent, −1 s'il n'est pas attaché ; `t[4]` état (0 prêt, 1 attend un événement, 2 attend de pouvoir écrire, 3 attend son entrée, 4 fini, code pas encore lu) | 1A |
| 40 | `int terminer(int p, int force)` | arrête la place *p*. `force` = 0 : `FERMER` à chacune de ses fenêtres ; s'il n'en a pas, il est arrêté tout de suite. `force` = 1 : arrêté tout de suite. Rend 0, −1 (place libre ou hors limites), −2 (c'est l'appelant : qu'il appelle `quitter()`) | 1A |
| 41 | `int memoire_libre(int *t, int max)` | `t[0]` places libres (sur 16) ; `t[1]` fenêtres libres (sur 20) ; `t[2]` blocs de 64 mots libres dans la carte graphique ; `t[3]` le plus grand morceau libre, en blocs ; `t[4]` mots de la pile du noyau jamais touchés. Rend le nombre de mots écrits (`max` au plus) | 1A |
| 42 | `void depuis_depart(int *t)` | temps depuis le départ du noyau : `t[0]` jours, `t[1]` heures, `t[2]` minutes, `t[3]` secondes. `regler_heure()` n'y touche pas | 1A |
| 43 | `int vers_parent(char *s, int n)` | écrit *n* caractères dans ma sortie (§2.3) ; rend *n* | 1A |
| 44 | `int lire_enfant(int p, char *d, int max)` | lit la sortie de l'enfant attaché *p* ; rend le nombre de caractères (0 : rien pour l'instant), −1 si *p* n'est pas un enfant attaché de l'appelant | 1A |
| 45 | `int vers_enfant(int p, char *s, int n)` | met des caractères dans l'entrée de l'enfant attaché *p* ; rend le nombre accepté (la place peut manquer), −1 comme 44. `n` = −1 : fin de l'entrée | 1A |
| 46 | `int lire_parent(char *d, int max)` | lit mon entrée ; attend qu'il y ait au moins un caractère ; rend leur nombre, 0 à la fin de l'entrée (ou si je ne suis pas attaché) | 1A |
| 47 | `int fin_enfant(int p, int *code)` | 1 si l'enfant attaché *p* est fini **et** que sa sortie a été lue jusqu'au bout : `*code` reçoit son code, et la place est libérée. 0 sinon. −1 comme 44 | 1A |
| 48 | `void detacher(int p)` | l'enfant attaché *p* continue seul : sa sortie est jetée, son entrée est finie, sa place se libère à sa fin | 1A |
| 49 | `int fichier_op(int op, char *chemin, int *t)` | op 1 : ouvrir en lecture (flux du moniteur) ; op 2 : créer en écriture (flux) ; op 3 : supprimer un fichier ; op 4 : décrire, `t[0]` taille haute, `t[1]` taille basse, `t[2]` attributs FAT (0x10 = dossier). Rend 0 ou un code du §2.5 | 1B |
| 50 | `int lister(char *chemin, int n, char *nom, int *t)` | *n*-ième entrée (0, 1…) du dossier `chemin` (`""` : le dossier courant) : fichiers **et** dossiers. `t` comme l'op 4. Rend 1, 0 après la dernière, ou un code négatif | 1B |
| 51 | `int renommer(char *de, char *vers)` | renomme ou déplace un fichier ou un dossier, sans recopier le contenu | 1B (racine), 4A (dossiers) |
| 52 | `int place_carte(int *t)` | place libre sur la carte : `t[0]`-`t[1]` Ko libres (haut, bas), `t[2]`-`t[3]` Ko en tout, `t[4]` secteurs par cluster. Compte au plus 256 secteurs de FAT par appel : rend 1 tant que ce n'est pas fini (rappeler), 0 avec le résultat, ou un code négatif | 1B |
| 53 | `int changer_dossier(char *chemin)` | change mon dossier courant (`cd`) | 4A |
| 54 | `int dossier_courant(char *d, int max)` | mon dossier courant, chemin complet : `/` ou `/PROJETS/ESSAIS` ; rend sa longueur | 4A |
| 55 | `int creer_dossier(char *chemin)` | `mkdir` | 4A |
| 56 | `int enlever_dossier(char *chemin)` | `rmdir` : le dossier doit être vide | 4A |

Les noms évitent ceux qu'on trouve déjà dans `apps/`, `cc/` et `os/` (`sortie`, `entree`, `fin` et `fichier` y servent).

Au lot 1, les fonctions 53 à 56 sont dans la table et rendent −11 (« pas encore »). Elles ne valent jamais 0 : un appel à l'adresse 0 relancerait le moniteur.

### 2.2 Programmes : précisions

- **Nom** pour `lancer()` et `lancer_avec()` : tel quel, `.IRX` compris. Sans `/`, il est cherché dans le dossier courant de l'appelant, puis à la racine. Avec `/`, c'est un chemin (§6.2). Au lot 1, il n'y a que la racine. Un programme lancé par le menu du fond ou par `DEMARRE.TXT` a la racine pour dossier courant. Un programme lancé par un autre prend le dossier courant de celui-ci.
- **Arguments** : copiés par le noyau dans sa banque 41 au lancement (§2.7). Une ligne de plus de 63 caractères : `lancer_avec()` rend −1 et ne lance rien.
- **Attaché** (`lien` = 1) : le parent lit la sortie de l'enfant, remplit son entrée, et reçoit son code de fin. Quand un enfant attaché finit (`quitter()`, ou sortie de `main`), ses fenêtres se ferment, mais sa place reste prise (état 4) jusqu'à ce que le parent ait lu sa sortie et appelé `fin_enfant()`. Si le parent finit avant, ses enfants sont détachés : ceux qui sont déjà finis libèrent leur place.
- **Code** d'un programme arrêté par `terminer()` ou par le noyau (« Quitter Irchystem ») : −1.
- **Temps de processeur** (`t[1]` de `info_place`) : le temps de ses tours, tel que `tours()` le mesure déjà, sans le temps passé dans `outil()`.
- **Pile du noyau jamais touchée** (`t[4]` de `memoire_libre`) : au départ, `main` remplit la pile libre (de `__end` jusqu'à 64 mots sous sa propre pile) d'un motif ; on compte les mots qui l'ont encore, depuis le bas.

### 2.3 Programmes texte : sortie et entrée

**Où va ce qu'écrit un programme.** Chaque place a dans le noyau une **sortie** de 512 caractères et une **entrée** de 256, en SDRAM (banques 42 et 43). `vers_parent()` ajoute à la sortie :
- pas attaché : les caractères sont jetés ;
- attaché, sortie pleine : le programme **attend** (il rend la main, état 2) que le parent lise. Rien n'est perdu.

`lire_parent()` attend (état 3) qu'il y ait au moins un caractère ou la fin de l'entrée.

**Règle.** Ces deux fonctions peuvent rendre la main, comme `evenement()`. Un programme ne doit donc pas les appeler avec un fichier ouvert, sauf s'il sait que sa sortie tient dans 512 caractères non lus. On pourra lever cette règle plus tard (§10).

**La libc des programmes .IRX** (lot 1A) : `irx.h` met `#define putchar putchar_irx` et `#define getchar getchar_irx` **avant** d'inclure `libc.h`. `libirx.c` les définit :
- `putchar_irx(c)` : `vers_parent(&c, 1)` ; `\n` reste `\n` ;
- `getchar_irx()` : un caractère de `lire_parent()`, ou −1 à la fin.

`puts()` et `printf()` passent par `putchar()` : un programme compilé avec `irx.h` écrit donc dans le Terminal qui l'a lancé. `_putchar` et `_getchar` de `libc.s` ne sont plus cités, donc plus gardés. Les programmes `.IMX` (`cc`, `as`) ne changent pas. Aujourd'hui, un `.IRX` qui appelle `getchar()` lit le clavier lui-même et fige Irchystem : ce n'est plus possible.

**Côté Terminal** : voir §3.6.

### 2.4 Fichiers et dossiers : codes et règles

Codes rendus par les fonctions 49 à 56 :

| Code | Sens | Message du Terminal (§3.9) |
|---|---|---|
| 0 | fait | |
| −1 | introuvable (le fichier, ou un dossier du chemin) | `NOM : fichier introuvable` ou `NOM : dossier introuvable` |
| −2 | c'est un dossier, on attendait un fichier | `NOM : c'est un dossier` |
| −3 | ce n'est pas un dossier | `NOM : ce n'est pas un dossier` |
| −4 | existe déjà | `NOM : existe déjà` |
| −5 | dossier pas vide | `NOM : dossier pas vide` |
| −6 | nom ou chemin invalide (8.3, caractères interdits, plus de 63 caractères, plus de 8 niveaux) | `NOM : nom invalide` |
| −7 | carte pleine | `NOM : carte pleine` |
| −8 | erreur de la carte SD (lecture ou écriture refusée) | `NOM : erreur de la carte SD` |
| −9 | occupé : un fichier est ouvert en écriture, ou le dossier est le dossier courant d'un programme | `NOM : occupé` |
| −10 | impossible : déplacer un dossier dans lui-même, enlever ou renommer `/` | `NOM : impossible` |
| −11 | pas encore (noyau 0x0801, fonctions 53-56) | `NOM : pas encore` |

`fichier_op()` traduit les codes du moniteur : `E_NOTF` → −1, `E_ISDIR` → −2, `E_NAME` → −6, `E_FULLD` et `E_FULLC` → −7, les autres → −8.

**Règles** :
- `lister()` : mêmes entrées que `dossier()`, plus les dossiers ; sans « . » ni « .. ». Ordre du répertoire. Nom en majuscules, comme `dossier()`. Taille exacte sur 32 bits (`dossier()` plafonne à 65 535). Appels avec *n* = 0, 1, 2… : chaque appel reprend où le précédent s'est arrêté, comme `dossier()`.
- `renommer(de, vers)` : si `vers` est un dossier qui existe, `de` va dedans sous son nom. Si `vers` existe et est un fichier : −4 (le Terminal efface d'abord, selon le choix T13). Le dossier de `vers` doit exister.
- `fichier_op(4, "/", t)` : un dossier de taille 0.
- Les fonctions qui écrivent sur la carte (`renommer`, `creer_dossier`, `enlever_dossier`, et `fichier_op` 2 ou 3) rendent −9 si un flux d'écriture du moniteur est ouvert (`X_WON` = 1).
- Elles ne gardent rien d'un appel à l'autre : le moniteur a pu écrire entre-temps.
- Une fonction qui lit toute la FAT (`place_carte`) ou qui remplit un cluster de zéros (`creer_dossier`) garde la main pendant ce temps (§7).

### 2.5 Mémoire du noyau

- Depuis le rapport 10, `tdem` occupe la place de la police, copiée en SDRAM au départ.
- Le tampon de `DEMARRE.TXT` (`tdem`, 2 048 mots) ne sert qu'au départ. Le lot 1B peut y prendre son tampon de secteur de FAT (256 mots), à condition de le dire dans le code.
- **Les fonctions `n_…` tournent sur la pile du programme** (rapport 05, en-tête de `noyau.c`). Les tampons de secteur sont donc des variables globales, jamais des variables locales.
- Les chaînes passées par un programme peuvent être dans sa banque de code : le noyau les recopie avant de changer `BANK1` (comme `lancer()` aujourd'hui).

### 2.6 Banques de SDRAM du noyau

| Banque | Contenu |
|---|---|
| 32-35, 36, 37-40 | comme aujourd'hui (`outil()`) |
| 41 | place *p* : arguments en `128 p` (64 mots), chemin du dossier courant en `128 p + 64` (64 mots) |
| 42 | place *p* : sortie, 512 caractères en `512 p` |
| 43 | place *p* : entrée, 256 caractères en `256 p` |
| 44 | la police (2 048 mots), depuis le rapport 10 |
| 45-63 | libres |

Le noyau y accède par `BANK1`, le temps d'une copie, comme `lancer()`. Les index de lecture et d'écriture des sorties et des entrées restent en RAM (4 mots par place).

### 2.7 Version

`version()` rend **0x0801** à la fin du lot 1 (fonctions 36 à 52), puis **0x0802** à la fin du lot 4 (53 à 56, et les chemins partout). Le rapport 09 ajoute les fonctions 57 (**0x0901**) et 58 (**0x0902**). Un programme qui veut `changer_dossier()` vérifie `version() >= 0x0802`.

---

## 3. Le shell du Terminal

### 3.1 La ligne

- Invite à la racine : `irchystem> `, comme aujourd'hui. Dans un dossier : `irchystem /PROJETS> ` (choix T3).
- On tape au plus `72 − longueur de l'invite` caractères, et 60 au plus : la ligne tient sur une ligne de l'écran.
- Édition comme aujourd'hui : Retour arrière, ↑ et ↓ (8 commandes), ← et → sans effet.
- La ligne **développée** (variables remplacées) fait au plus 120 caractères ; au-delà : `ligne trop longue`, code 2.

### 3.2 Les mots

- Les mots sont séparés par des espaces.
- **Guillemets doubles** (choix T6) : `"a  b"` est un seul mot, espaces gardés. Pas d'échappement. Un guillemet non fermé : `guillemet non fermé`, code 2.
- `#` au début d'un mot : la suite de la ligne est un commentaire.
- 16 mots au plus par ligne, 63 caractères au plus par mot.
- Le premier mot (la commande) est mis en minuscules, comme aujourd'hui. Les noms de fichiers sont mis en majuscules par le noyau.

### 3.3 Les variables

- `NOM=valeur`, seul sur la ligne, sans espace autour de `=` (choix T7). La valeur peut être entre guillemets.
- `$NOM` est remplacé partout, entre guillemets aussi, comme dans `sh`. Le nom s'arrête au premier caractère qui n'est ni une lettre, ni un chiffre, ni `_`. Une variable inconnue vaut `""`.
- Noms : 8 caractères au plus, lettres, chiffres et `_`, sans chiffre en tête ; majuscules et minuscules confondues.
- 16 variables au plus, valeurs de 40 caractères au plus.
- Variables spéciales : `$?` (code de la dernière commande), `$0` à `$9` (dans un script : son nom et ses arguments ; hors script : vides).
- `set` liste les variables, une par ligne, `NOM=valeur`, dans l'ordre de création. `unset NOM` en retire une.
- Erreurs : `NOM : variable invalide` (2), `trop de variables (16 au plus)` (1), `NOM : valeur trop longue (40 au plus)` (2).

### 3.4 Les redirections

- `commande … > FICHIER` crée ou remplace `FICHIER`. `>> FICHIER` ajoute à la fin, et crée le fichier s'il n'existe pas. Le nom peut être collé (`>LOG.TXT`).
- **Une seule** redirection par ligne, à n'importe quelle place ; une deuxième : `une seule redirection`, code 2.
- Ce qui va dans le fichier : ce que la commande écrit avec `ecrit()` (§4.6). **Les messages d'erreur vont toujours à l'écran.**
- Le fichier est créé même si la commande échoue (vide pour `>`).
- Une cible qui est un dossier : `NOM : c'est un dossier`, la commande ne part pas, code 1.
- **Deux façons de faire**, à cause des deux flux du moniteur :
  - commandes ordinaires (`ls`, `cat`, `echo`, `grep`, `ps`…) : le fichier est ouvert avant la commande et écrit au fil de l'eau, sans limite. Pour `>>`, l'ancien contenu est d'abord recopié dans le nouveau flux (le moniteur n'a pas d'« ouvrir pour ajouter » ; l'ancien contenu reste lisible jusqu'à la fermeture) ;
  - commandes qui se servent elles-mêmes des fichiers ou des outils (`cc`, `as`, `cp`, `mv`, `rm`, `mkdir`, `rmdir`, `cd`) et **programmes lancés** : la sortie est gardée en mémoire, puis écrite à la fin. Pour `cc` et `as`, c'est le tampon `sortie` d'`outil()` (1 600 caractères) ; pour les programmes lancés, c'est la banque `banque(0)` du Terminal (8 000 caractères, depuis la phase 2). Au-delà : `NOM : sortie coupée à 8000 caractères` (ou `1600` pour `cc` et `as`) à l'écran, et le reste est perdu.
- `sh … > F` : refusé, `sh : pas de redirection`, code 2.

### 3.5 Codes de retour

| Code | Quand |
|---|---|
| 0 | réussi |
| 1 | échec : fichier introuvable, carte pleine, pas de place, `grep` qui ne trouve rien… |
| 2 | mauvaise utilisation : argument manquant, option inconnue, nombre invalide ; erreur de `grep` |
| 127 | commande inconnue |
| 130 | arrêtée par Échap (commande, script ou programme attaché) |
| code du programme | programme attaché : ce que rend son `main` ou `quitter()` ; −1 s'il a été arrêté par `kill` |
| 0 | programme détaché (`&`, ou qui a ouvert une fenêtre) dont le lancement a réussi |

`cc` rend le code de `cc`, ou celui de `as` si `cc` a réussi ; −1 si l'outil n'a pas été lancé.

### 3.6 Lancer un programme

`NOM [ARG…]` et `NOM [ARG…] &` :
- les commandes du Terminal passent d'abord : un programme `LS.IRX` se lance par `ls.irx` ;
- le fichier est `NOM.IRX` si `NOM` n'a pas de point, sinon `NOM` ; il est cherché comme au §2.2 ;
- introuvable : `NOM : commande inconnue`, code 127 ; pas de place : `NOM.IRX : pas de place`, code 1 ; arguments de plus de 63 caractères : `NOM : arguments trop longs (63 au plus)`, code 2.

Sans `&` (choix T4, conseil) : le programme est **attaché**. Le Terminal attend, et :
- à chaque `IMAGE` (il met `images(f, 1)` le temps de l'attente), il écrit la sortie du programme à l'écran (`\n` passe à la ligne, `\r` ignoré, tabulation = une espace) ;
- les touches tapées vont à son entrée, ligne par ligne : le Terminal les écrit et gère Retour arrière ; Entrée envoie la ligne et `\n`. Ctrl+D envoie la fin de l'entrée. Si l'entrée est pleine, le Terminal garde la ligne et la renvoie à l'image suivante ;
- Échap l'arrête (`terminer(p, 1)`), écrit `NOM.IRX : arrêté` et donne le code 130 ;
- **si le programme ouvre une fenêtre**, le Terminal le détache (`detacher()`) et l'invite revient : `vague` rend la main presque tout de suite, comme aujourd'hui ;
- à sa fin, l'invite revient et `$?` reçoit son code. Rien n'est écrit.

Avec `&` : lancé non attaché, l'invite revient tout de suite, rien n'est écrit (comme aujourd'hui), `$?` = 0.

`edit FICHIER` n'est pas une commande du Terminal : c'est `EDIT.IRX` lancé avec `FICHIER` en argument. Il ouvre une fenêtre, donc l'invite revient.

### 3.7 Scripts : `sh`

`sh FICHIER [ARG…]` :
- le fichier est lu en entier (2 048 caractères au plus), puis fermé ; trop long : `sh : trop long (2048 caractères au plus)`, code 1 ;
- les lignes se font dans l'ordre, **une par tour du Terminal** : l'écran se met à jour entre deux lignes, et Échap tenue arrête le script (`sh : arrêté (ligne N)`, code 130) ;
- les lignes ne sont pas écrites à l'écran, seulement ce qu'elles font écrire ;
- les touches tapées pendant le script sont ignorées, sauf Échap (et celles d'un programme attaché par le script) ;
- `$0` est le nom du script, `$1` à `$9` ses arguments ; ils sont remis comme avant à la fin ;
- les variables sont celles du Terminal : un script peut en laisser derrière lui ;
- une ligne qui lance un programme attaché : le script attend sa fin ;
- **une erreur** (code ≠ 0) arrête le script (choix T8) : `sh : FICHIER ligne N : arrêt (code C)`, et `$?` = C. `exit [N]` finit le script avec le code N (0 par défaut) ;
- pas de `sh` dans un script : `sh : pas de sh dans un script`, code 2.

Hors script, `exit [N]` ferme le Terminal (`quitter(N)`).

### 3.8 Interrompre : Échap

Pendant une commande, le Terminal regarde `tenue(0x129)` (Échap, code HID 0x29) avant chaque ligne qu'il lit ou écrit, et toutes les 256 lectures de mots pour `cp`, `wc` et `hexdump`. Un programme texte attaché voit les touches tenues de la fenêtre de son parent (le noyau le permet depuis la phase 2) : `wc`, `cp`, `grep`, `head`, `tail`, `hexdump` regardent eux-mêmes Échap à chaque bloc de 256 mots lus, et `df` entre deux appels de `place_carte`. Échap tenue : la commande s'arrête, ferme ses fichiers, écrit `CMD : arrêté` et rend 130. Il n'y a pas de Ctrl+C (choix T9) : `tenue()` ne lit pas Ctrl.

### 3.9 Messages d'erreur du shell

Ils vont tous à l'écran. Ceux d'aujourd'hui ne changent pas (`NOM : commande inconnue`, `NOM : fichier introuvable`, `NOM.IRX : pas de place`, `CMD : il manque le nom du fichier`, `heure : de 00:00 à 23:59`). En plus :

| Message | Code |
|---|---|
| `CMD : il manque un argument` | 2 |
| `CMD : trop d'arguments` | 2 |
| `CMD : option inconnue -X` | 2 |
| `CMD : nombre invalide` | 2 |
| `ligne trop longue`, `guillemet non fermé`, `une seule redirection` | 2 |
| les messages du §2.4 et du §3.3 | 1 ou 2 |
| `CMD : arrêté` | 130 |

`as` ne regroupe pas les chaînes identiques (rapport 02 §141) : chaque morceau de message (« : fichier introuvable ») est **une seule** chaîne du Terminal, partagée.

---

## 4. Les commandes

### 4.0 Où vit chaque commande

T = `TERMINAL.IRX`. Les nombres sont écrits sans espace entre les milliers, comme `ls` aujourd'hui.

| Commande | Syntaxe | Où | Lot |
|---|---|---|---|
| `aide` | `aide [CMD]` | **`AIDE.IRX`** (+ `AIDE.TXT` pour `aide CMD`), depuis le rapport 10 | 2A |
| `efface` | comme aujourd'hui | T | 2A |
| `heure` | comme aujourd'hui | **`HEURE.IRX`** | 2A |
| `echo` | `echo [MOT…]` | T | 2A |
| `set`, `unset`, `NOM=valeur` | §3.3 | T | 2A |
| `sh`, `exit` | §3.7 | T | 2A |
| `cc`, `as` | comme aujourd'hui, et dans un dossier (§6.5) | T + `CC.IMX`, `AS.IMX` | 2A, 4B |
| `NOM [ARG…] [&]` | §3.6 | T + `NOM.IRX` | 2A |
| `ls` | `ls [-l] [CHEMIN]` | T | 2B |
| `cat` | `cat FICHIER…` | T | 2B |
| `rm` | `rm [-f] FICHIER…` | **`RM.IRX`**, depuis le rapport 10 | 2B |
| `cp` | `cp [-f] SOURCE DEST` | **`CP.IRX`** | 2B |
| `mv` | `mv [-f] SOURCE DEST` | **`MV.IRX`** | 2B |
| `wc` | `wc FICHIER…` | **`WC.IRX`** | 2B |
| `head`, `tail` | `head [-n N] FICHIER` | **`HEAD.IRX`**, **`TAIL.IRX`** | 2B |
| `grep` | `grep [-i] [-n] [-v] [-c] MOTIF FICHIER…` | **`GREP.IRX`** | 2B |
| `hexdump` (choix T11) | `hexdump [-n N] FICHIER` | **`HEXDUMP.IRX`** | 2B |
| `df` | `df` | **`DF.IRX`** | 2B |
| `ps`, `kill`, `mem`, `uptime`, `version`, `carte`, `bureau` | §4.2 | **`PS.IRX`**, **`KILL.IRX`**… (phase 4) | 2B, 4B |
| `cd`, `pwd` | §4.4 | T | 4B |
| `mkdir`, `rmdir` | §4.4 | **`MKDIR.IRX`**, **`RMDIR.IRX`** | 4B |
| `edit` | `edit FICHIER` | **`EDIT.IRX`** | 3A |

Les options se donnent avant les noms ; plusieurs lettres peuvent se suivre (`-in`). `-n N` prend un nombre de 0 à 32767.

En gras : les commandes sorties du Terminal en programmes texte à la phase 2, parce que `TERMINAL.IRX` dépassait 8 192 mots (§12). Elles se tapent pareil ; elles iront dans `/BIN` à la phase 4 (choix T21).

### 4.1 Fichiers

**`ls [-l] [CHEMIN]`**
- Sans `-l` : comme aujourd'hui, deux entrées par ligne, nom sur 12 colonnes à gauche, taille sur 6 colonnes à droite, 3 espaces entre les deux. Taille plafonnée à 65535 comme aujourd'hui. **Un dossier** : son nom suivi de `/`, et ` <DOS>` à la place de la taille (choix T10). Exemple : `PROJETS/     <DOS>   VAGUE.IRX     3970`.
- `-l` : une entrée par ligne, nom sur 12 colonnes, une espace, taille exacte sur 10 colonnes à droite, ou `<dossier>` sur 10 colonnes.
- Ordre du répertoire, sans tri. « . » et « .. » ne sont pas montrés.
- `CHEMIN` : un dossier (son contenu) ou un fichier (sa seule ligne). Introuvable : `CHEMIN : dossier introuvable`, code 1.

**`cat FICHIER…`** : les fichiers l'un après l'autre, comme aujourd'hui (ligne de plus de 73 colonnes continuée sur la suivante). Un fichier introuvable : message, puis le suivant ; code 1 à la fin. Un dossier : `NOM : c'est un dossier`.

**`rm FICHIER…`** : comme aujourd'hui, plusieurs noms. Un dossier : `NOM : c'est un dossier` (il faut `rmdir`).

**`cp SOURCE DEST`**
- `SOURCE` est un fichier. `DEST` est un dossier qui existe (alors `DEST/NOM`), ou le nom du nouveau fichier.
- Copie **octet pour octet**, CR compris : lecture en mode 0 du moniteur, écriture en mode 0 avec le nombre exact d'octets (la taille vient de `fichier_op(4)`).
- `DEST` existe déjà : il est remplacé (choix T13). Même fichier : `cp : SOURCE et DEST sont le même fichier`, code 1.
- Rien n'est écrit si tout va bien.

**`mv SOURCE DEST`** : `renommer()`. Fichiers et dossiers. Rien n'est recopié : c'est rapide même pour un gros fichier. `DEST` fichier existant : remplacé (choix T13). Rien n'est écrit si tout va bien.

**`wc FICHIER…`** : une ligne par fichier, `%7u %7u %7u NOM` : lignes (nombre de LF), mots (suites de caractères sans espace, tabulation, CR ni LF), octets (la taille du fichier). Nombres sur 32 bits ; plus de 7 chiffres : la colonne s'élargit. Plus d'un fichier : une ligne `total` à la fin.

**`head [-n N] FICHIER`** : les N premières lignes (10 par défaut). **`tail [-n N] FICHIER`** : les N dernières ; le fichier est lu deux fois (compter, puis sauter), sans tampon. Une dernière ligne sans LF compte comme une ligne.

**`grep [-i] [-n] [-v] [-c] MOTIF FICHIER…`**
- `MOTIF` est une **chaîne fixe** (pas d'expression régulière). Entre guillemets si elle a des espaces.
- `-i` : majuscules et minuscules confondues (ASCII et lettres Latin-1). `-n` : numéro de ligne. `-v` : les lignes qui ne contiennent pas le motif. `-c` : seulement le nombre de lignes choisies.
- Sortie : la ligne ; avec `-n`, `N:ligne` ; avec plus d'un fichier, `NOM:` devant. Avec `-c` : `N`, ou `NOM:N`.
- Une ligne est comparée et écrite sur ses 200 premiers caractères.
- Code 0 si au moins une ligne est choisie, 1 sinon, 2 en cas d'erreur.

**`hexdump [-n N] FICHIER`** : 16 octets par ligne, 73 colonnes tout juste :
```
000000  48 65 6C 6C 6F 20 49 72 63 68 79 73 74 65 6D 0A  Hello Irchystem.
```
Position sur 6 chiffres hexadécimaux (majuscules), 2 espaces, 16 octets séparés par une espace, 2 espaces, puis les caractères : de 32 à 126 tels quels, les autres en `.`. La dernière ligne garde l'alignement (espaces à la place des octets absents). `-n N` : les N premiers octets. Fichier vide : rien.

**`df`** : `carte SD : LIBRE Ko libres sur TOTAL Ko`. Le Terminal rappelle `place_carte()` à chaque `IMAGE` tant qu'elle rend 1 : l'écran vit et Échap arrête.

### 4.2 Programmes et système

**`ps`** (choix T10) : une ligne d'en-tête, puis une ligne par place prise, dans l'ordre des places.
```
  N  NOM          FEN  MOTS  TEMPS  PARENT
  0  BUREAUX.IRX    1   520   0:04
* 3  TERMINAL.IRX   1  6012   0:31
  5  BONJOUR.IRX    0   230   0:00  3
```
Colonne 0 : `*` pour le Terminal qui écrit, sinon une espace. Puis `%2u  %-12s %3u %5u %3u:%02u`, et `  %u` si le programme a un parent. TEMPS : minutes et secondes de processeur (`info_place`).

**`kill [-9] N`** et **`kill [-9] NOM`** (choix T12) : `terminer(N, 0)`, ou `terminer(N, 1)` avec `-9`. `NOM` (avec ou sans `.IRX`) : toutes les places de ce nom. Rien n'est écrit si tout va bien. Erreurs : `kill : N : pas de programme` (1), `NOM : pas de programme` (1), `kill : c'est le Terminal lui-même` (1 ; on ferme le Terminal par `exit`).

**`mem`** :
```
programmes       5 sur 16
fenêtres         7 sur 20
carte graphique  2088704 mots libres, plus grand morceau 2088704
pile du noyau    2310 mots jamais touchés
```
Les places et fenêtres prises (16 − `t[0]`, 20 − `t[1]`), les blocs × 64.

**`uptime`** : `14:03:22  en marche depuis 0 j 02:05:12, 5 programmes` (l'heure de `heure()`, puis `depuis_depart()`, puis les places prises).

**`version`** : `Irchystem 0.8, noyau 0802, Terminal 0.8` (le noyau : `version()` en 4 chiffres hexadécimaux).

**`carte`** : `carte graphique : v2 avec LINE_V (carte() = 3)`. Selon `carte()` : 0 `étape 9`, 1 `étape 10 avec LINE_V`, 2 `v2`, 3 `v2 avec LINE_V`, autre `inconnue`.

**`bureau [N]`** (choix T15, ici numéros 1 à 4) : sans argument, écrit `bureau 2`. Avec N, va sur ce bureau (`aller_bureau(N − 1)`). Hors de 1-4 : `bureau : de 1 à 4`, code 2.

### 4.3 Shell

**`echo [MOT…]`** : les mots séparés par une espace, puis `\n`. `echo` seul : une ligne vide. `echo "a  b"` garde les deux espaces.

`set`, `unset`, `NOM=valeur` : §3.3. `sh`, `exit` : §3.7.

### 4.4 Dossiers (lot 4)

- **`cd [CHEMIN]`** : `changer_dossier()`. Sans argument : `/`. L'invite change (choix T3).
- **`pwd`** : `dossier_courant()`, par exemple `/PROJETS`.
- **`mkdir CHEMIN`**, **`rmdir CHEMIN`** : un seul dossier à la fois ; le dossier parent doit exister (pas de `-p`).
- Les autres commandes prennent des chemins partout où elles prennent un nom (§6.2).

### 4.5 `aide` et `AIDE.TXT`

`aide` seul écrit une liste courte, faite dans `AIDE.IRX` (choix T14 ; dans le Terminal jusqu'au rapport 10) :
```
fichiers   : ls cat rm cp mv wc head tail grep hexdump df
dossiers   : cd pwd mkdir rmdir
programmes : ps kill mem uptime version carte bureau heure
             cc as edit ; NOM [ARG...] [&] lance NOM.IRX
médias     : gif play ; run PROG.IMX [ARG...]
shell      : echo set unset sh exit efface aide ; NOM=valeur ; > >>
noms       : * et ? (aide jokers) ; Tab, Page haut (aide touches)
aide CMD   : la syntaxe d'une commande
```
`aide CMD` lit `/AIDE.TXT` : les lignes qui suivent `@CMD` jusqu'au prochain `@`. Pas de section : `aide : pas d'aide pour CMD`, code 1. Pas de fichier : `AIDE.TXT : fichier introuvable`, code 1. `os/aide.txt` est mis sur la carte par `os/faire.sh`, en Latin-1, comme `DEMARRE.TXT`.

### 4.6 L'intérieur du Terminal (pour les lots 2A et 2B)

`terminal.c` (lot 2A) offre aux autres fichiers de `apps/term/` :
```c
void ecrit(char *s);                        /* sortie de la commande : l'écran, ou le fichier si elle est redirigée */
void ecrit_n(unsigned n, int largeur);      /* nombre décimal, à droite sur « largeur » colonnes (0 : sans espaces) */
void ecrit_32(unsigned h, unsigned l, int largeur);   /* pareil sur 32 bits */
void faute(char *nom, int code);            /* « NOM : message » à l'écran, d'après un code du §2.4 */
void faute_txt(char *nom, char *msg);       /* « NOM : msg » à l'écran */
int interrompu(void);                       /* 1 si Échap est tenue */
int option(char **a, int n, char *permises, int *drapeaux);   /* lit -x -yz ; rend l'indice du premier mot qui n'est pas une option, -1 si option inconnue (message écrit) */
```
Chaque commande est une fonction `int c_NOM(int n, char **a)` : `a[0]` est le mot tapé, `n` le nombre de mots, elle rend le code (§3.5). La table des commandes (`terminal.c`) donne pour chacune son nom, sa fonction et sa façon d'être redirigée (§3.4). Le lot 2B écrit `c_ls`, `c_cat`, `c_rm`, `c_cp`, `c_mv`, `c_wc`, `c_head`, `c_tail`, `c_grep`, `c_hexdump`, `c_df` (`apps/term/fichiers.c`) et `c_ps`, `c_kill`, `c_mem`, `c_uptime`, `c_version`, `c_carte`, `c_bureau` (`apps/term/systeme.c`). Le lot 4B ajoute `c_cd`, `c_pwd`, `c_mkdir`, `c_rmdir` (`apps/term/dossiers.c`). Une fonction C fait au plus environ 70 lignes denses (rapport 02 §1, limite de `cc`).

---

## 5. L'éditeur : `EDIT.IRX`

Un programme à part, lancé par `edit FICHIER`. Plusieurs éditeurs peuvent être ouverts à la fois (un par place).

### 5.1 Ce qu'on voit (choix T18)

- Zone utile de **648 × 500**. Fond `BLANC`, texte `NOIR`, caractères 8 × 16.
- **80 colonnes × 30 lignes** de texte : le caractère (colonne c, ligne l) est en x = 4 + 8 c, y = 2 + 16 l.
- Une **ligne d'état** en bas : bande `GRIS` de y = 484 à 500, texte noir en y = 484. À gauche : `NOM.C  ligne 12/240  col 5` ; à droite : le dernier message (enregistré, erreur, question).
- **Curseur** : pavé noir de 8 × 15, le caractère dessous en blanc.
- Titre de la fenêtre : le nom du fichier, suivi de ` *` s'il est modifié.
- Ligne de plus de 80 colonnes : tout le texte se décale de 40 colonnes quand le curseur sort à droite, et revient quand il sort à gauche.
- Une tabulation du fichier occupe **une** case (dessinée comme une espace) et reste une tabulation. La touche Tab tape 4 espaces.
- Entrée garde le retrait de la ligne d'avant (les espaces et tabulations de tête).

### 5.2 Les touches (choix T16)

| Touche | Effet |
|---|---|
| flèches, Début, Fin | déplacent le curseur ; Début et Fin dans la ligne |
| PgHaut, PgBas | 30 lignes |
| Ctrl+Début, Ctrl+Fin | début, fin du fichier |
| Retour arrière, Suppr | effacent ; en bout de ligne, collent deux lignes |
| Entrée | coupe la ligne (avec le retrait) |
| Ctrl+S ou F2 | enregistrer |
| Ctrl+Q ou F10 | quitter ; modifié : `Enregistrer ? o / n / Échap` dans la ligne d'état |
| Ctrl+F ou F3 | chercher : on tape le texte dans la ligne d'état, Entrée cherche après le curseur (casse respectée, on repart du début à la fin) ; F3 : suivant |
| Ctrl+G | aller à la ligne N |
| Ctrl+K | couper la ligne ; plusieurs Ctrl+K de suite mettent plusieurs lignes dans le presse-papiers (32 au plus) |
| Ctrl+C | copier la ligne |
| Ctrl+V | coller les lignes du presse-papiers avant la ligne du curseur |
| F5 | enregistrer et compiler (§5.5) |
| F6 | lancer `NOM.IRX` (non attaché) |
| clic gauche dans le texte | place le curseur |

Pas d'annulation (Ctrl+Z) ni de sélection à la souris en v1. Ctrl : bit 0 ou bit 4 de `mods` ; `touche` est alors la lettre (rapport 05 §8).

`FERMER` (menu de la fenêtre) fait comme Ctrl+Q. « Quitter Irchystem » laisse une seconde, puis arrête l'éditeur : ce qui n'est pas enregistré est perdu.

### 5.3 Ouvrir, enregistrer

- `edit FICHIER` : chemin relatif au dossier courant (à la racine avant le lot 4). Fichier absent : texte vide, `nouveau fichier` dans la ligne d'état ; il est créé au premier enregistrement. `edit` sans nom : la fenêtre s'ouvre avec `il manque le nom du fichier` et se ferme à la première touche.
- Le fichier est lu en entier avant la boucle d'événements (règle d'`irx.h`), avec `lire()` (les CR sont enlevés).
- Trop grand (plus de lignes ou une ligne plus longue que le §5.4) : la fenêtre montre `trop grand : ligne N` et se ferme à la première touche. Rien n'est changé.
- Enregistrer : `creer()`, chaque ligne suivie de LF (la dernière aussi), `fermer()`. Message `enregistré : N lignes`. En cas d'erreur (carte pleine) : `erreur : carte pleine`, et le texte reste marqué modifié.
- Un fichier qui avait des CRLF est enregistré en LF ; un fichier sans LF final en reçoit un (choix T18).

### 5.4 Où est le texte (choix T17)

Le texte ne tient pas dans la banque de données (8 192 mots, avec les variables et la pile). Il va dans les **banques en plus** du programme (`banque(0)` à `banque(13)`, rapport 05 §6) :
- une ligne par **case** de 256 mots : mot 0 = longueur, mots 1 à 255 = caractères (255 au plus) ;
- 32 cases par banque ; banques 0 à 12 : **416 lignes** ; banque 13 : le presse-papiers (32 lignes) ;
- dans la banque de données : la table `num[416]` (case de chaque ligne, dans l'ordre), la liste des cases libres, la ligne en cours d'édition (256 mots), la sortie d'`outil()` (800 caractères).

Insérer une ligne décale `num[]` (416 mots au plus, dans la banque de données) ; aucune ligne n'est recopiée.

Mesure du 22/12 sur les sources : le plus long fichier de `apps/` est `lune.c`, 376 lignes ; la plus longue ligne de `apps/` et `lib/` fait 169 caractères. Avec 416 × 255, tous les `.c` et `.h` d'aujourd'hui s'ouvrent. Avec des cases de 128 mots (832 lignes de 127 caractères), `lune.c` (1 ligne) et `irx.h` (3 lignes) seraient refusés.

**`lib/banques.s`** (lot 3A), déclaré dans `lib/banques.h` :
```c
void lire_banque(int b, int adr, int *dst, int n);    /* n mots de la banque b, à partir de 0xA000 + adr, vers dst */
void ecrire_banque(int b, int adr, int *src, int n);  /* l'inverse */
```
`dst` et `src` sont dans la banque de données. La routine lit ses arguments, garde `BANK0`, puis copie par les registres en changeant `BANK0` à chaque mot (ou par 4 mots) : **aucun accès à la pile** pendant que `BANK0` n'est pas la banque de données. Elle remet `BANK0` à la fin. Le C ne peut pas le faire seul : ses variables locales sont dans `BANK0`.

### 5.5 Compiler depuis l'éditeur (choix T19)

F5 (seulement pour un nom en `.C`) :
1. enregistre ;
2. `outil("cc.imx -t 0xC000 -d 0xA000 -s IRX0.S NOM.C")`, puis, s'il rend 0, `outil("as.imx NOM.S NOM.IRX")` : les mêmes lignes que le `cc` du Terminal ;
3. réussite : `NOM.IRX fait` dans la ligne d'état ;
4. erreur : la première ligne écrite par l'outil va dans la ligne d'état (`NOM.C:12: ';' attendu`). Si elle commence par `NOM.C:` suivi d'un numéro, le curseur va au début de cette ligne. Une erreur de `as` (`NOM.S:…`) est montrée sans déplacer le curseur.

Pendant `outil()`, l'écran est figé (rapport 06 §2) : environ 1 s pour 100 lignes. F6 lance ensuite `NOM.IRX`.

Enchaînement depuis le Terminal, sans F5 : `edit bonjour.c`, Ctrl+S, Ctrl+Q, `cc bonjour.c`, `bonjour`.

---

## 6. Les sous-dossiers

### 6.1 Deux voies

L'inventaire du 22/12 dit : le moniteur reconnaît l'attribut « dossier » en lecture, mais n'a ni « . », ni « .. », ni `cd`, ni renommage, ni comptage de la place libre. `dir_open` part toujours de `FS_ROOT` (0x7EA9, 2 mots, en RAM). `dir_next` suit déjà la chaîne de clusters d'un dossier. La ROM est pleine ; l'extension 0x9000-0x97FC a **474 mots** libres. `os/sd.c` du noyau lit déjà la FAT32 en SPI direct, sans le moniteur ; il ne sait pas écrire.

| | **Voie N : le noyau** (conseillée) | **Voie M : le moniteur** |
|---|---|---|
| Où | `os/sd.c` (écriture CMD24) et `os/fat.c`, en C | `outils/monitor_ext.asm` en assembleur, et une ligne de la ROM (`dir_open`) |
| `.fs` de la carte CPU | **inchangé** | à refaire : les deux `.hex`, la synthèse Gowin, la suite d'IM-1, puis l'essai sur la carte |
| Attendre la réparation du processeur | non | oui |
| Place | ≈ 1 500 mots de code du noyau (§7) ; sa pile passe d'environ 5 000 à 2 150 mots | il faut environ 500 à 600 mots (estimation) pour 474 libres : il faudrait sortir du code de l'extension (le lecteur GIF ?) |
| Une seule FAT32 qui écrit | non : le moniteur et le noyau écrivent tous deux ; il faut les tenir d'accord (§6.4) | oui |
| Le moniteur seul (invite `>`) | ne voit que la racine (son `LS` montre `<DIR>`) | peut voir les dossiers (`CD` dans `EXT_TAB`) |
| Couplage | le noyau lit et écrit 8 variables du moniteur (§6.4) ; un banc vérifie leurs adresses dans `monitor_uart.asm` | aucun |
| Essais | le code de la FAT se compile aussi sur le Mac, contre une image et `fsck.fat` | dans l'émulateur seulement |

**Conseil : la voie N.** Elle ne touche ni la ROM ni le `.fs`, elle peut avancer pendant la réparation du processeur, et elle s'essaie sur le Mac. Son prix : deux écrivains de FAT32 à tenir d'accord, et un couplage avec 8 adresses de la RAM du moniteur. Si Téo veut un jour des dossiers à l'invite `>`, la voie M pourra s'ajouter plus tard, au prochain `.fs`.

La suite du §6 décrit la voie N.

### 6.2 Les chemins

- Séparateur `/`. Un chemin qui commence par `/` part de la racine ; sinon, du dossier courant.
- Chaque morceau est un nom 8.3 (règles de `fs_pname` du moniteur : base de 8 caractères au plus, extension de 3, pas de `"*+,/:;<=>?[\]|`, ni d'espace, ni de caractère < 32), ou `.`, ou `..`. `..` à la racine reste à la racine. Plusieurs `/` de suite comptent pour un. Un `/` à la fin est permis pour un dossier.
- Majuscules et minuscules confondues ; le noyau met tout en majuscules.
- 63 caractères au plus, 8 niveaux au plus ; sinon −6.
- `dossier_courant()` rend toujours la forme propre : `/`, ou `/A/B`, en majuscules, sans `.` ni `..`.
- Les fichiers à noms longs (LFN) ne sont vus que par leur nom 8.3 (`LONGNA~1.TXT`), comme au moniteur. Les dossiers créés par un Mac ou un PC se lisent, avec leurs « . » et « .. ».

### 6.3 Le dossier courant (choix T2)

- **Un dossier courant par place**, comme sous Unix. Le noyau garde son premier cluster (2 mots en RAM) et son chemin (banque 41).
- Un programme lancé par un autre prend le dossier de son lanceur ; par le menu du fond ou `DEMARRE.TXT`, la racine.
- `enlever_dossier()` refuse (−9) le dossier courant d'un programme qui tourne, et ceux qui le contiennent.
- Toutes les fonctions qui prennent un nom (`lancer`, `lancer_avec`, 49 à 56, et `ouvrir`, `creer`, `supprimer` de la libc des `.IRX`) partent du dossier courant de l'appelant.

### 6.4 Comment le noyau s'y prend

**Les opérations sur le contenu restent au moniteur.** Pour ouvrir, créer ou supprimer `A/B/X.C`, le noyau :
1. appelle l'op 0 (monter si besoin) ;
2. cherche le dossier `A/B` lui-même (`sd.c`) ;
3. écrit son premier cluster dans **`FS_ROOT`** ;
4. appelle l'op 1 (`X.C`) puis l'op 6, 8 ou 5 ;
5. **remet `FS_ROOT` à la racine**, même en cas d'erreur.

C'est sûr parce que `dir_open` relit `FS_ROOT` à chaque opération, que `fs_ens` ne remonte la carte que si `FS_OK` = 0, et que l'op 10 retrouve l'entrée à fermer par `W_DLBA` et `W_DOFF`, gardés à l'op 8 (lu dans `fs_fragment.asm`, `fw_ent`). Le dossier de `FS_ROOT` n'a donc d'effet qu'au moment de l'op 1 à 8.

**Ce que le noyau écrit lui-même** (`fat.c`), avec CMD24 comme `sd_wrx` du moniteur :
- les entrées de FAT, **dans les deux copies** (comme `fat_set`), en gardant les 4 bits hauts d'une entrée FAT32 ; fin de chaîne 0x0FFFFFFF ;
- un cluster libre : le premier à 0 à partir de `FS_HINT`, puis `FS_HINT` avancé, comme `alloc_one` ;
- les entrées de dossier : nom 8.3, attribut 0x10 pour un dossier, premier cluster (mots 20 et 26), taille, date 0x835D comme le moniteur ;
- `creer_dossier` : un cluster mis à zéro, avec « . » (lui-même) et « .. » (le parent, 0 si c'est la racine) ;
- `enlever_dossier` : vérifie qu'il ne reste que « . », « .. », des entrées effacées et des morceaux de noms longs ; libère la chaîne ; met 0xE5 sur l'entrée ;
- `renommer` : dans le même dossier, change les 11 octets du nom ; vers un autre dossier, recopie les 32 octets de l'entrée puis met 0xE5 sur l'ancienne ; un dossier déplacé reçoit le nouveau cluster de son « .. » ;
- **agrandir un dossier** plein d'un cluster mis à zéro, chaîné au dernier. Le moniteur n'agrandit jamais un dossier (`fs_slot` rend `E_FULLD`) : le noyau s'assure donc qu'il reste au moins une entrée libre avant `fichier_op(2)`, et quatre avant `outil()`. Avec 8 secteurs par cluster, un cluster tient 128 entrées.

**Tenir les deux écrivains d'accord** (`os/moniteur.h` recopie les adresses de `fs_fragment.asm` et de `monitor_ext.asm`) :

| Variable du moniteur | Adresse | Le noyau |
|---|---|---|
| `FS_OK` | 0x7EA0 | appelle l'op 0 avant tout |
| `FS_ROOT` | 0x7EA9 (2 mots) | le pilote (étapes 3 et 5) ; la vraie racine vient du BPB (`sd.c`) |
| `FS_FSI` | 0x7EAE (2) | secteur FSInfo |
| `FS_DIRTY` | 0x7EB0 | à 0 : il écrit 0xFFFFFFFF dans FSInfo (comme `fsi_inv`), puis met 1 |
| `FS_HINT` | 0x7EB1 (2) | lu et avancé |
| `FC_LBA` | 0x7EB3 (2) | mis à 0xFFFFFFFF après chaque écriture de la FAT : le moniteur relira son secteur de FAT |
| `X_RON`, `X_WON` | 0x7E80, 0x7E87 | refuse d'écrire si `X_WON` = 1 (−9) |

Le noyau n'écrit jamais dans `SECBUF` ni dans `FATBUF`. Il ne garde rien en cache d'un appel à l'autre.

**Risque** : si on appuie sur reset pendant `outil()` dans un dossier, `FS_ROOT` reste sur ce dossier (le moniteur ne remet pas `FS_OK` à 0 au reset, `init` lu le 22/12) ; le démarrage automatique ne trouve plus `IRCHYS.IMX`. Remède à l'invite : `FS` (remonte la carte), puis `RUN IRCHYS.IMX`. Hors d'`outil()`, `FS_ROOT` n'est sur un dossier que pendant un appel du noyau, quelques millisecondes.

### 6.5 `cc` et `as` dans un dossier

- `outil()` met `FS_ROOT` sur le dossier courant de l'appelant le temps de l'outil, puis le remet à la racine. `CC.IMX` lit et écrit donc dans ce dossier.
- `cc CHEMIN/NOM.C` au Terminal : le Terminal va dans `CHEMIN` (`changer_dossier`), lance l'outil avec `NOM.C`, puis revient. `NOM.S` et `NOM.IRX` sont rangés à côté de `NOM.C`. `CC.IMX` sur l'IM-1 n'accepte que des noms 8.3 (`NFIC` = 14) : c'est le Terminal qui coupe le chemin.
- `IRX.H`, `LIBC.H`, `IRX0.S`… restent à la racine. **Recherche à la racine** dans la libc des `.IMX` (`lib/libc.c`, `#ifndef IRX_H`, lot 4A) : si `ouvrir()` ne trouve pas le fichier, elle garde `FS_ROOT`, met `FS_OK` à 0, appelle l'op 0 (la carte est remontée, `FS_ROOT` redevient la racine), réessaie, puis remet `FS_ROOT`. Un fichier du dossier passe donc avant celui de la racine. À l'invite `>`, sans Irchystem, cela ne change rien.
- Coût : environ 30 mots dans `CC.IMX` et `AS.IMX`. `CC.IMX` n'a que 256 à 277 mots libres (rapport 02) : **à faire avec l'agent du compilateur**, et à mesurer.
- À vérifier au banc S88 : que le remontage pendant une écriture ouverte (`cc` a déjà créé `NOM.S` quand il lit `IRX.H`) ne gêne pas le flux d'écriture. D'après le code, `fs_mount` ne touche pas aux variables `W_*` et `fat_set` écrit tout de suite.

### 6.6 `lancer()`, `DEMARRE.TXT`, le menu du fond

- `lancer()` (n° 16) : comme `lancer_avec(nom, "", 0)` (§2.2). Un programme de la racine se lance donc toujours par son nom.
- `DEMARRE.TXT` : une ligne peut donner un chemin, depuis la racine : `Pong=JEUX/PONG.IRX`. 24 caractères au plus (12 aujourd'hui) : `mfic` passe de 17 × 13 à 17 × 25 mots.
- Le menu du fond : inchangé. Les lignes de `DEMARRE.TXT`, puis les `.IRX` de la racine (`dossier()`).
- « Quitter Irchystem » : le noyau remet `FS_ROOT` à la racine (il l'est déjà) avant de rendre la main au moniteur.

### 6.7 Si Téo choisit la voie M

- ROM : `dir_open` lit une variable `FS_CWD` au lieu de `FS_ROOT` (même nombre de mots).
- Extension : des opérations 11 et plus (cd par cluster, mkdir, rmdir, renommer, place libre), et des chemins dans l'op 1 (`fs_pname` est dans la ROM pleine : il faut une enveloppe dans l'extension).
- Place : il faut libérer de la place dans l'extension (mesure à faire de la taille du lecteur GIF).
- Le noyau garde un dossier courant par place et écrit `FS_CWD` à chaque changement de tâche.
- Tout passe par la suite d'IM-1, puis par la carte. Les fichiers `im1_ref.v` et `sdram/` ne sont pas touchés, mais le `.fs` est refait : seulement **après** la réparation du processeur.

---

## 7. La place

Mesures : `build/os/*.sym` du 22/12. Estimations : par fonction, à partir des tailles mesurées dans `terminal.sym` (`ls` 61 mots pour 13 lignes de C, `cmd_heure` 92, `execute` 180, `touche` 208), soit 5 à 7 mots par ligne de C, plus **1 mot par caractère** de chaque chaîne.

| Morceau | Aujourd'hui | Ajout estimé | Total estimé | Limite |
|---|---|---|---|---|
| Noyau, code | 11 481 | 1A ≈ 900, 1B ≈ 900, 4A ≈ 600 | ≈ 13 900 | code + variables + pile dans 0x1000-0x7BFF : 27 648 mots |
| Noyau, variables | 11 167 | ≈ 450 (états des places 200, index des sorties 64, `mfic` 200) ; tampon de FAT pris dans `tdem` | ≈ 11 600 | |
| Noyau, pile | 4 999 (`__end` = 0x6878) | | **≈ 2 150** | les `n_…` tournent sur la pile des programmes ; le noyau en mesure le reste (`mem`) |
| `TERMINAL.IRX`, code | 2 247 | ≈ 3 700 (détail ci-dessous) | **≈ 6 000** | **8 192** ; seuil d'alerte : 7 200 |
| `TERMINAL.IRX`, variables | 2 584 | variables 800, script 2 048, ligne développée 250, tampon d'écriture de la libc 256 | ≈ 5 940 | données + pile ≤ 8 192 : pile ≈ 2 250 |
| `EDIT.IRX`, code | — | ≈ 3 000 | ≈ 3 000 | 8 192 |
| `EDIT.IRX`, variables | — | `num` et cases libres 832, ligne 256, sortie d'outil 800, divers 300 | ≈ 2 200 | 8 192 |
| `EDIT.IRX`, texte | — | banques 0-12 : 416 lignes × 255 | 106 496 mots | 14 banques |
| `CC.IMX`, `AS.IMX` | 21 320, 4 559 | ≈ 30 chacun (§6.5) | | `CC.IMX` : 256 à 277 mots libres |
| Banques du noyau | 32-40 | 41, 42, 43 | | 32-63 |
| `AIDE.TXT` | — | ≈ 4 000 octets sur la carte | | |

Détail du Terminal (mots de code ; chaînes comprises) : shell (mots, guillemets, `$`) 150 ; variables 120 ; redirections 150 ; table des commandes 60 + 150 de noms ; messages 80 + 400 ; `sh` 150 ; `cp` 90, `mv` 40, `wc` 90, `head` 60, `tail` 90, `grep` 150, `hexdump` 120, `df` 50, nombres sur 32 bits 50 ; `ps` 100, `kill` 70, `mem` 80, `uptime` 60, `version` 30, `carte` 40, `bureau` 40 ; dossiers et invite 250 ; programmes attachés 250 ; `echo` 30 ; `aide` 80 + 300 de liste ; textes des sorties ≈ 350. Total ≈ 3 700.

Si le Terminal passe 7 200 mots, `hexdump` et `grep` deviennent `HEXDUMP.IRX` et `GREP.IRX`, programmes texte attachés (§3.6). Ils s'appellent pareil ; seule la redirection de leur sortie devient limitée à 1 600 caractères (§3.4). Avec toute l'aide dans le Terminal (choix T14), il faudrait compter environ 1 500 mots de plus.

**Temps** (calculs, à mesurer) :
- `df` lit toute la FAT. Une carte de 32 Go en clusters de 32 Ko a environ 976 000 clusters, soit 7 630 secteurs de FAT à 128 entrées. À environ 1 ms par secteur (supposé), cela fait environ 8 s, en tranches de 256 secteurs par image (environ 0,25 s). Sur l'image de 40 Mo des bancs (8 secteurs par cluster) : environ 80 secteurs.
- `creer_dossier` écrit un cluster de zéros : 64 secteurs pour 32 Ko.

---

## 8. Les vérifications

D'abord **dans l'émulateur** (`cc` ne marche pas sur la vraie carte en ce moment). Comme aux rapports 05 et 06 : les bancs sont écrits **d'après ce contrat**, par un agent qui n'a pas lu le code. Nouveau dossier `tests/terminal/`, qui reprend `tests/apps/banc6.py` (carte, démarrage, OCR du Terminal par `modeles6.py`) et l'émulateur `im1rapide` en timing « nouveau ».

**Oracles indépendants du code** :
- les cartes sont faites avec **mtools** (`mmd`, `mcopy`) sur une image `mkfs.fat` ; elles sont relues avec `mdir`, `mtype`, `minfo` et `fat_img.py` ;
- **`fsck.fat -n`** sur la carte finale après **chaque** scénario qui écrit : aucune erreur, les deux FAT égales, pas de cluster perdu ;
- les formats (`wc`, `head`, `tail`, `grep`, `hexdump`, `ls -l`) sont refaits en Python à partir des octets du fichier ;
- un pilote `API8.IRX` (comme `API6`) appelle les fonctions 36 à 56 sur ordre reçu par l'UART, et peut lire un mot de la RAM (`FS_ROOT`) ;
- des programmes texte d'essai : `ECHO8` (écrit ses arguments), `COMPTE` (écrit N lignes numérotées), `LIT` (relit son entrée et la rend en majuscules), `CODE` (rend le code N), `BOUCLE` (écrit sans fin), `FENETRE` (ouvre une fenêtre puis écrit).

**Sur le Mac** : `os/fat.c` se compile aussi avec clang (comme le noyau pour `mac_essai`), avec la lecture et l'écriture de secteurs sur un fichier image. On y joue des milliers d'opérations au hasard (créer, renommer, enlever, agrandir), contrôlées par `fsck.fat -n` et `mdir` après chacune.

| Banc | Lot | Cas |
|---|---|---|
| S80 programmes | 1C | `lancer_avec("ECHO8.IRX", "a b  c", 1)` : `lire_enfant` rend exactement `a b  c\n`, puis `fin_enfant` = 1 et code 0, puis la place est libre. Ligne de 64 caractères : −1. `COMPTE 2000` lu toutes les 10 images : 2 000 lignes dans l'ordre, aucune perdue. `LIT` : `vers_enfant("abc\n")` donne `ABC\n` ; fin de l'entrée : `LIT` finit avec le code 0. Non attaché : rien n'est gardé, `getchar()` rend −1. Parent qui quitte : l'enfant continue, `t[3]` = −1, la place se libère à sa fin. `terminer` : forcé sur un programme qui attend, ses fenêtres disparaissent de `fenetres()`, code −1 au parent ; doux sur un programme à fenêtre : il reçoit `FERMER` ; `terminer(ma_place())` = −2 ; place libre : −1. `info_place` : nom, fenêtres, mots de code = taille du fichier en mots − 1, secondes de processeur d'un programme qui calcule 2 s ≥ 1. `memoire_libre` : une place et une fenêtre de moins après un lancement ; une fenêtre de 600 × 340 prend 3 188 blocs ; au départ 31 612 blocs moins ceux des fenêtres de `DEMARRE.TXT` (calcul : (0x3F0000 − 0x202100) / 64 ; les 65 536 derniers mots de la carte sont réservés, contrat 05 §4). `depuis_depart` après 3 s d'émulation : 3 s à 1 près. `version()` = 0x0801 |
| S81 fichiers à la racine | 1C | `renommer("A.TXT", "B.TXT")` : `mdir` montre `B.TXT`, `mtype` le même contenu. Vers un nom qui existe : −4 ; absent : −1 ; `TROPLONGNOM.TXT` : −6. `fichier_op(4)` sur 70 000 octets : (1, 4464) ; sur un dossier fait par `mmd` : attribut 0x10. `lister` = la liste de `mdir` (ordre du répertoire, dossiers compris, sans « . » ni « .. »). `place_carte` = la place libre de `minfo`/`mdir`, au Ko près. Écriture avec un flux ouvert : −9. Le moniteur crée un fichier (`cp` du Terminal) juste après un `renommer` du noyau : `fsck.fat` propre. FSInfo : 0xFFFFFFFF ou juste. Les adresses de `os/moniteur.h` = les `.equ` de `monitor_uart.asm` d'IM-1-irchystem |
| S82 shell | 2C | `echo a  b` → `a b` ; `echo "a  b"` → `a  b` ; `X=12` puis `echo $X$X.` → `1212.` ; `$INCONNU` → vide ; `set`, `unset` ; 17e variable, valeur de 41 caractères, nom `1X` : messages et codes. `ls > L.TXT` : rien à l'écran, `mtype L.TXT` = les lignes de `ls` (LF). `echo a >> L.TXT` deux fois. `cat ABSENT > X` : message à l'écran, `X` vide, `$?` = 1. `qqch` puis `echo $?` → 127. `cc bonjour.c > LOG.TXT` : `LOG.TXT` = la sortie de `cc`, `BONJOUR.IRX` fait. Deux redirections : code 2. Ligne développée de 121 caractères : `ligne trop longue` |
| S83 scripts | 2C | `sh S.TXT a b` avec `$0 $1 $2`, commentaires, lignes vides. Une erreur à la ligne 3 : arrêt, message exact, `$?`. `exit 4` : `$?` = 4. Script de 2 049 caractères : refusé. `sh` dans un script : refusé. Échap tenue pendant un script de 50 `echo` : arrêt, code 130. Entre deux lignes, l'écran montre la sortie de la ligne d'avant. Une ligne qui lance `COMPTE 5` : la ligne suivante attend sa fin |
| S84 commandes de fichiers | 2C | `cp` d'un fichier de 70 001 octets avec CR et octets nuls : mêmes octets (`mtype`). `cp` vers un dossier, sur lui-même, sur un fichier existant. `mv` d'un fichier et d'un dossier. `wc`, `head -n 0/3/20`, `tail -n 3` (dernière ligne sans LF), `grep -i -n -v -c` sur un et deux fichiers (codes 0, 1, 2), `hexdump` d'un fichier de 0, 1, 16, 17 et 300 octets, `hexdump -n 20` : comparés au modèle Python, caractère pour caractère. `df` contre `minfo`. `rm A B`. `ls -l` : tailles exactes au-delà de 65 535. Échap pendant `cat` d'un fichier de 200 Ko : invite, code 130 |
| S85 commandes système | 2C | `ps` contre `info_place` lue par `API8` ; `kill N`, `kill -9 N`, `kill NOM`, `kill` du Terminal lui-même. `mem` contre `memoire_libre`. `uptime` (forme exacte, secondes à 1 près). `version`. `carte` sur les **quatre cartes émulées** (0, 1, 2, 3 : quatre textes). `bureau`, `bureau 3` (puis `bureau()` = 2), `bureau 5` |
| S86 programmes texte au Terminal | 2C | `echo8 a b` écrit `a b`. `lit` : lignes tapées, Ctrl+D. Échap sur `boucle` : invite revenue, `NOM.IRX : arrêté`, place libre. `fenetre` : l'invite revient dans les 10 images, sa sortie d'après n'est pas écrite. `bonjour &` : comme aujourd'hui. `code 3` puis `echo $?` → 3. Les bancs S63, S64, S64b et S65 du rapport 06 passent toujours |
| S87 éditeur | 3B | Ouvrir un fichier : le texte à l'écran (OCR) = modèle refait d'après le §5.1. Taper, flèches, Entrée avec retrait, Retour arrière qui colle, Suppr ; enregistrer : `mtype` = le texte attendu, octet pour octet. Nouveau fichier. 417 lignes, ou une ligne de 256 caractères : refusé, fichier inchangé. `lune.c` (376 lignes) s'ouvre et se réenregistre à l'identique (aux CR et au LF final près). Ctrl+K trois fois puis Ctrl+V. Chercher, F3, Ctrl+G. F5 avec une erreur à la ligne 5 : ligne d'état `X.C:5:…`, curseur ligne 5. F5 réussi : `X.IRX` fait. Ctrl+Q modifié : la question ; `FERMER` du menu : pareil. `lire_banque` / `ecrire_banque` : 8 192 mots au hasard, aller et retour égaux, `BANK0` remis |
| S88 sous-dossiers | 4C | `mkdir A`, `cd A`, `pwd` = `/A`, `mkdir B`, `cd B`, `cd ..`, `cd /`, `cd A/B/../B/.` ; `cd FICHIER` (−3), `cd ABSENT` (−1). `fsck.fat -n` propre, « . » et « .. » justes (`mdir`). `rmdir` d'un dossier pas vide, du dossier courant d'un programme, de `/`. `mv` d'un dossier dans un autre ; dans lui-même (−10). `cp /A/X.C /B/`. `cd /P` puis `cc x.c` : `X.S` et `X.IRX` dans `/P` (`mdir`), `IRX.H` pris à la racine ; `cc /P/Y.C` depuis la racine. Lancer `p/x` depuis la racine. Dossier courant hérité (`API8` lancé depuis `/P` : `dossier_courant` = `/P`). `DEMARRE.TXT` avec `Pong=JEUX/PONG.IRX`. Après chaque appel du noyau et après « Quitter Irchystem », `FS_ROOT` = la racine (lue par `API8`), et `LS` du moniteur montre la racine. 200 fichiers créés dans `/P` (8 secteurs par cluster) : le dossier grandit, les 200 sont listés, `fsck` propre. Chemin de 64 caractères, 9 niveaux : −6. `version()` = 0x0802 |
| S89 régression | chaque lot C | `tests/os`, `tests/apps/scenarios6.py`, `tests/noyau/scenarios.py`, `mac_essai.py` passent, sur les quatre cartes émulées |

**Mesures** à rapporter : tailles (`.sym`) à chaque lot ; pile du noyau jamais touchée (`mem`) après S80 à S88 ; temps de `df` et de `mkdir` dans l'émulateur ; temps de `cc` d'un fichier de 100 lignes depuis l'éditeur.

**Sur la carte** (Téo, après la réparation du processeur) : une fiche d'essai, comme `fiche_essai_os.md`. **Avant le premier essai des écritures du noyau, faire une copie complète de la microSD** (image `dd` sur le Mac). Après l'essai, `fsck.fat -n` sur la carte, depuis le Mac.

---

## 9. Le découpage du travail

Trois agents qui codent, en parallèle dans chaque phase. Un fichier n'a qu'un seul propriétaire dans une phase. Les agents C (bancs) n'ouvrent pas le code des agents A et B.

| Phase | Lot | Fichiers (à lui seul) | Livre | A besoin de |
|---|---|---|---|---|
| 1 | **1A** noyau, programmes | `os/noyau.c`, `os/lancer.c`, `os/gpu.c`, `os/irx_table.s`, `lib/irx.h`, `lib/libirx.c` | 36 à 48 ; la table complète 36 à 56 ; `#include "fat.c"` dans `noyau.c` ; version 0x0801 ; pile peinte ; `putchar_irx`, `getchar_irx` | — |
| 1 | **1B** noyau, fichiers | `os/sd.c`, `os/fat.c` (nouveau), `os/moniteur.h` (nouveau), `lib/libc.c` | **d'abord** `fat.c` avec les huit fonctions `n_…` qui rendent −11 (pour que 1A compile) ; puis 49 à 52 à la racine ; `ouvrir`, `creer`, `supprimer` des `.IRX` par `fichier_op` ; le banc sur le Mac | les noms du §2.1 |
| 1 | **1C** bancs du noyau | `tests/terminal/banc8.py`, `sdcard8.py`, `progs8.py`, `scenarios8.py` | S80, S81, les cartes mtools, `fsck`, `API8.IRX` et les programmes texte | le contrat |
| 2 | **2A** Terminal, shell | `apps/terminal.c`, `apps/term/shell.c`, `os/faire.sh` | §3, §4.3, §4.5 (liste courte), §4.6, `cc`, `as`, lancement attaché | 1A, 1B |
| 2 | **2B** Terminal, commandes | `apps/term/fichiers.c`, `apps/term/systeme.c`, `os/aide.txt` | §4.1, §4.2, `AIDE.TXT` | §4.6, 1A, 1B |
| 2 | **2C** bancs du Terminal | `tests/terminal/scenarios8t.py`, modèles | S82 à S86, S89 | le contrat |
| 3 | **3A** éditeur | `apps/edit.c`, `lib/banques.s`, `lib/banques.h` | §5 | 1A, 1B |
| 3 | **3B** bancs de l'éditeur | `tests/terminal/scenarios8e.py` | S87 | le contrat |
| 3 | **3C** reprises | les fichiers de la phase 2 (`apps/terminal.c`, `apps/term/*.c`) | les fautes trouvées par 2C ; les mesures | 2C |
| 4 | **4A** noyau, dossiers | `os/fat.c`, `os/sd.c`, `os/lancer.c`, `os/outil.c`, `os/noyau.c`, `lib/libc.c` | 53 à 56 ; chemins et dossier courant partout ; `FS_ROOT` dans `outil()` ; `DEMARRE.TXT` ; recherche à la racine des `.IMX` (avec l'agent du compilateur) ; « abandonner » une écriture ratée et `fermer()` qui s'en sert (T22) ; version 0x0802 | 1B |
| 4 | **4B** Terminal, dossiers | `apps/terminal.c`, `apps/term/*.c` (+ `dossiers.c`) | §4.4, invite, `cc`/`as` dans un dossier, chemins dans les commandes | 4A (stubs suffisent pour commencer) |
| 4 | **4C** bancs des dossiers | `tests/terminal/scenarios8d.py` | S88, S89, la fiche d'essai sur la carte | le contrat |

- **Ordre** : phase 1, puis 2, puis 3, puis 4, comme demandé. Avec la voie N, la phase 4 ne touche pas au `.fs` et n'attend pas la réparation du processeur. Avec la voie M, elle l'attend.
- 1B et 4A écrivent sur la carte SD : ce sont les lots délicats. Leur banc sur le Mac (milliers d'opérations, `fsck.fat` après chacune) passe avant l'émulateur.
- `lib/libc.c` est aussi lu par `CC.IMX` et `AS.IMX` : le lot 4A en parle avec l'agent du compilateur avant d'y toucher (place de `CC.IMX`).
- `os/faire.sh` refait `cc_im1.imx` quand `lib/` change : c'est attendu.
- Chaque lot finit par sa ligne dans un §12 « Écarts et mesures » de ce rapport (écrit par le coordinateur), comme au rapport 05 §14.

---

## 10. Pas dans ce contrat (plus tard)

- Les tubes `|` (il faudrait des fichiers de passage), `;` et `&&`, `if` et les boucles.
- Les jokers `*` et `?` (choix T20) : **faits le 23/12**, [rapport 10](10_terminal_confortable.md).
- Lever la règle « pas d'`evenement()` avec un fichier ouvert » : le noyau garderait l'état des flux du moniteur (0x7E80-0x7E9B et les `W_*`) pour chaque place, à chaque changement de tâche. Environ 1 000 cycles par changement (calcul) ; il faut d'abord savoir exactement quelles variables appartiennent à chaque flux.
- `more`, historique gardé sur la carte. (Page haut et Tab : faits, [rapport 10](10_terminal_confortable.md).)
- Un Terminal plus grand (la maquette fixe 600 × 340 ; C1 du rapport 05).
- Annulation et sélection à la souris dans l'éditeur ; couleurs du C.
- Noms longs, dates justes (pas d'horloge, A3 du rapport 06), droits.
- Un script lancé au démarrage du Terminal.

---

## 11. Les choix ouverts pour Téo

Les arguments sont courts ; je les détaillerai dans `choix_pour_contre.md` si tu veux. Un « ok » garde le conseil.

**Téo a répondu le 22/12 : « ok pour tout, lance la phase 1 ».** Les 20 conseils sont gardés. Les sous-dossiers suivent donc la voie N, par le noyau.

| # | Choix | Autres possibilités | Pour | Contre | Conseil | Décision de Téo |
|---|---|---|---|---|---|---|
| T1 | Sous-dossiers par le **noyau** (voie N, §6.1) | par le moniteur (voie M) | pas de ROM ni de `.fs` ; en C ; n'attend pas la réparation ; s'essaie sur le Mac | deux écrivains de FAT32 ; couplage avec 8 adresses du moniteur ; l'invite `>` ne voit pas les dossiers | voie N | ok, conseil gardé (22/12) |
| T2 | Un dossier courant **par programme**, hérité du lanceur | un seul pour tout Irchystem ; seulement dans le Terminal | comme Unix ; un programme compilé dans `/P` y trouve ses fichiers ; deux Terminaux indépendants | un peu plus de noyau (≈ 40 mots, banque 41) | par programme | ok, conseil gardé (22/12) |
| T3 | L'invite montre le dossier hors de la racine : `irchystem /JEUX> ` | toujours `irchystem> ` ; `pwd` pour savoir | on voit où l'on est | la place pour taper diminue : 52 caractères dans `/A/B/C/D` au lieu de 60 | montrer le dossier | ok, conseil gardé (22/12) |
| T4 | `NOM` attend la fin du programme, ou qu'il ouvre une fenêtre ; `NOM &` n'attend pas | n'attend jamais (aujourd'hui) ; attend toujours, même `vague` | `printf`, codes de retour et scripts marchent ; `vague` rend la main comme avant | un programme sans fenêtre qui tourne longtemps bloque le Terminal (Échap ou `&`) | attendre jusqu'à la fin ou la fenêtre | ok, conseil gardé (22/12) |
| T5 | Les programmes écrivent et lisent dans le Terminal (`printf`, `getchar`, fonctions 43 à 48) | pas de programmes texte : ils doivent ouvrir une fenêtre | « bonjour monde » en C comme partout ; plus de `getchar()` qui fige tout ; permet de sortir `grep` du Terminal si la place manque | 6 fonctions de plus ; la règle des fichiers ouverts s'étend à `printf` au-delà de 512 caractères | oui | ok, conseil gardé (22/12) |
| T6 | Guillemets doubles `"…"` seulement | aucun ; `"…"` et `'…'` | `grep "int main"`, `echo "a  b"` | ≈ 30 mots | `"…"` seulement | ok, conseil gardé (22/12) |
| T7 | Variables `NOM=valeur`, `$NOM`, `set` pour lister | `set NOM valeur` | comme `sh` | l'erreur `NOM= valeur` (espace) surprend | `NOM=valeur` | ok, conseil gardé (22/12) |
| T8 | Un script s'arrête à la première commande qui rend un code ≠ 0 | il continue, comme `sh` | sans `if`, c'est la seule garde : un `cc` raté n'est pas suivi du lancement de l'ancien `.IRX` | `grep` qui ne trouve rien (code 1) arrête aussi | s'arrêter | ok, conseil gardé (22/12) |
| T9 | Échap tenue interrompt | Ctrl+C | `tenue()` le lit déjà, même pendant une commande | pas l'habitude d'Unix ; Ctrl+C demanderait de lire Ctrl hors des événements (noyau) | Échap | ok, conseil gardé (22/12) |
| T10 | Les formats d'affichage du §4 : `ls` avec `NOM/` et ` <DOS>`, `ls -l`, `ps`, `mem`, `uptime`, `df`, `hexdump` | à ton goût | tiennent dans 73 colonnes ; les bancs en ont besoin au caractère près | — | ceux du §4 | ok, conseil gardé (22/12) |
| T11 | Le vidage hexadécimal s'appelle `hexdump` | `xxd` ; `od` ; `xd` | nom Unix connu | 7 lettres à taper ; le format n'est pas exactement `hexdump -C` (73 colonnes) | `hexdump` | ok, conseil gardé (22/12) |
| T12 | `kill N` et `kill NOM` ; doux par défaut (`FERMER`), `-9` force | numéro seul, toujours forcé | on ferme proprement un programme à fenêtre ; `kill vague` sans `ps` | un peu plus de code (≈ 30 mots) | numéro et nom, doux puis `-9` | ok, conseil gardé (22/12) |
| T13 | `cp` et `mv` remplacent un fichier qui existe | refuser (`existe déjà`) | comme Unix et comme `>` | on peut écraser par erreur, sans corbeille | remplacer | ok, conseil gardé (22/12) |
| T14 | `aide` : liste courte dans le Terminal, détail dans `AIDE.TXT` | toute l'aide dans le Terminal | ≈ 1 500 mots de moins dans `TERMINAL.IRX` ; aide modifiable sans recompiler | sans `AIDE.TXT` sur la carte, pas de détail | `AIDE.TXT` | ok, conseil gardé (22/12) |
| T15 | `bureau N` compte de 1 à 4 | de 0 à 3, comme `bureau()` | plus naturel à taper | différent des numéros du noyau | 1 à 4 | ok, conseil gardé (22/12) |
| T16 | Touches de l'éditeur : Ctrl+S, Ctrl+Q, Ctrl+F, Ctrl+G, Ctrl+K/C/V, et F2, F3, F5, F6, F10 (§5.2) | celles de `nano` (Ctrl+O, Ctrl+X, Ctrl+W, Ctrl+K, Ctrl+U) | habitudes du Mac et de Windows ; F écrites dans la ligne d'état | Ctrl+C copie une ligne, pas une sélection | celles du §5.2 | ok, conseil gardé (22/12) |
| T17 | Texte de l'éditeur dans les banques : **416 lignes de 255** caractères | 832 lignes de 127 ; ou 6 000 caractères sans banques (plus simple, mais `terminal.c` et `lune.c` ne s'ouvrent pas) | tous les `.c` et `.h` d'aujourd'hui s'ouvrent | un fichier de plus de 416 lignes est refusé | 416 × 255 | ok, conseil gardé (22/12) |
| T18 | Ce qu'on voit dans l'éditeur : 80 × 30, ligne d'état, décalage de 40 colonnes, tabulation d'une case, Tab = 4 espaces, retrait automatique, enregistré en LF (§5.1, §5.3) | numéros de ligne à gauche ; Tab = tabulation ; garder les CRLF | simple ; `cc` lit LF et CRLF | les tabulations d'un fichier du Mac paraissent étroites | celui du §5 | ok, conseil gardé (22/12) |
| T19 | F5 compile depuis l'éditeur (curseur sur la 1re erreur), F6 lance | compiler seulement au Terminal | écrire, compiler, corriger sans changer de fenêtre | ≈ 150 mots ; l'écran figé pendant `cc` | F5 et F6 | ok, conseil gardé (22/12) |
| T20 | Jokers `*` et `?` | pas de jokers dans ce contrat | `rm *.S`, `grep x *.C` | ≈ 200 mots ; `cp` et `mv` devraient accepter plusieurs sources vers un dossier | plus tard, après la phase 4 | ok, conseil gardé (22/12) ; fait le 23/12 (rapport 10) |
| T21 | Les commandes sorties du Terminal en programmes texte (`GREP.IRX`, `WC.IRX`, `CP.IRX`…, phase 2, faute de place) vont dans **`/BIN`** à la phase 4 : le shell les y cherche, le menu du fond ne les montre plus | extension `.CMD` ; les laisser dans le menu | comme Unix ; pas de nouvelle extension | visibles dans le menu jusqu'à la phase 4 | `/BIN` | **`/BIN`, décidé par Téo le 22/12** |
| T22 | Une écriture ratée (carte pleine) ne remplace plus le fichier : `fermer()` n'appelle pas l'op 10 du moniteur après une erreur, mais une nouvelle opération du noyau, « abandonner », qui libère dans la FAT les clusters déjà écrits (chaîne de `W_FC`) et remet `X_WON` à 0 ; l'ancienne entrée du dossier n'est pas touchée (phase 4, lot 4A, version 0x0802) | B : l'éditeur seul écrit `EDIT.TMP`, puis supprime et renomme ; C : le laisser et le documenter | corrige d'un coup l'éditeur, `>`, `cp` et tout programme ; l'ancien fichier reste intact | ≈ 80 à 120 mots de noyau | A, au noyau | **A, décidé par Téo le 22/12** |

---

## 12. Écarts et mesures

### Phase 1 (22/12/2026) : le noyau, fonctions 36 à 56

**Vérification du coordinateur**, faite sur deux copies propres de l'arbre de travail :

| Suite | Carte 9 | Carte 10 | v2 | v2 avec `LINE_V` |
|---|---|---|---|---|
| `tests/noyau` (scénarios, `mac_essai`) | 0 échec | 0 échec | 0 échec | 0 échec |
| `tests/os` | 407/407 | 407/407 | 416/416 | 416/416 |
| `tests/apps` | 210/210 | 210/210 | 210/210 | 210/210 |
| `tests/3d` | 268/268 | 327/327 | 268/268 | 327/327 |
| exemples | | 0 échec | | |
| S80 et S81 (`tests/terminal`) | | 390/390 | | 390/390 |

**Les tailles** :
- le noyau fait 15 492 mots de code et 11 145 de variables, contre 11 481 et 11 167 avant ;
- `__end` vaut 0x780D, donc la pile dispose de 1 010 mots ;
- après les essais, `memoire_libre` donne `t[4]` = 875 mots jamais touchés, que le scénario écrive beaucoup ou non ;
- `CC.IMX` et `AS.IMX` sont identiques octet pour octet à ceux d'avant ;
- les `.IRX` ne changent pas.

**Lot 1A** (programmes) :
- 36 à 48, la table 36 à 56, la version 0x0801, la pile peinte et `putchar`/`getchar` des `.IRX` sont faits ;
- `courante` est remontée avant les `#include` : `fat.c` s'en sert ;
- dans `irx.h`, la table et les prototypes sont maintenant sous `#ifndef IRX_NOYAU` ;
- le lot fait environ 1 250 mots de code, au lieu des 900 estimés au §7.

**Lot 1B** (fichiers) :
- 49 à 52 écrivent vraiment sur la carte, à la racine ; 53 à 56 rendent −11 jusqu'au lot 4A ;
- `sd.c` sait maintenant écrire un secteur (CMD24) ;
- le tampon de secteur `sdb` et les petits tampons de `fat.c` sont rangés dans `tdem`, mots 0 à 370 : il ne sert qu'au départ. **Si le lot 4A réutilise `tdem` après le départ, il faut remettre `sdok = 0`** ;
- `fat.c` fait environ 2 340 mots de code ;
- le banc sur le Mac a joué 6 250 opérations au hasard sur 5 géométries de carte, avec `fsck.fat -n` après chacune : 0 échec. Il a aussi passé 11 cas dirigés, et attrapé 13 des 14 mutants : le seul raté ne change que la vitesse ;
- moniteur et noyau écrivant sur la même carte, dans l'émulateur : 0 échec.

**Lot 1C** (bancs) : S80 a 225 cas, S81 en a 165. `API8` et 10 programmes d'essai sont dans `tests/terminal/c/`.

**Écarts au contrat, et ce qui a été tranché** :
1. **Blocs libres au départ** : 31 612, et non 32 636. Le noyau ne met pas de fenêtre au-dessus de 0x3F0000 (`BLOC1`). Le §8 et le contrat 05 §4 sont corrigés.
2. **`cc.mac`** : ses tables de noms sont plus grandes sur le Mac (4 000 noms, 16 000 mots de texte), sinon le noyau ne compile plus. Les limites de l'IM-1 ne changent pas (commit b3da44b).
3. **Les bancs S14 et S79** acceptent 0x0801 et 0x0802.
4. **Ce que le contrat ne disait pas.** Le coordinateur garde le comportement du noyau :
   - `lire_arguments` rend la longueur copiée ;
   - `vers_enfant` vers un enfant fini rend n, et le texte est jeté ;
   - `terminer` sur une place `FINI` rend 0 ;
   - `info_place` sur une place libre n'écrit rien ;
   - `lancer_avec` sans `.IRX` rend −1.
5. **Les écritures du noyau sont plus prudentes que le contrat.** Le noyau :
   - efface aussi les noms longs quand il renomme, déplace ou supprime ;
   - refuse (−4) un nom pris par un fichier caché ;
   - écrit toutes les copies de la FAT ;
   - ne touche à rien si la géométrie a changé (−8) ;
   - prend une chaîne abîmée pour −8, sans rien écrire ;
   - accepte `renommer(f, f)` (0) pour un fichier, et le refuse (−10) pour un dossier.
6. **`depuis_depart`** compte sur `TIMER_MS` en 16 bits, relu à chaque image. Une `outil()` de plus de 65 s lui fait perdre du temps, comme à l'heure.

**Risques pour la vraie microSD** :
- une écriture qui rate au milieu d'une opération laisse au pire un cluster perdu, ou deux entrées pendant un déplacement ;
- le noyau ne voit pas une carte changée à chaud par une carte de même géométrie ;
- avant le premier essai sur la carte de Téo, il faut faire **une image complète de la microSD** (`dd`).

### Phase 2 (22/12/2026) : le Terminal, le shell et les commandes

**Vérification du coordinateur**, faite sur deux copies propres de l'arbre de travail :

| Suite | Carte 9 | Carte 10 | v2 | v2 avec `LINE_V` |
|---|---|---|---|---|
| `tests/noyau` (scénarios, `mac_essai`) | 0 échec | 0 échec | 0 échec | 0 échec |
| `tests/os` | 407/407 | 407/407 | 416/416 | 416/416 |
| `tests/apps` | 210/210 | 210/210 | 210/210 | 210/210 |
| `tests/3d` | 268/268 | 327/327 | 268/268 | 327/327 |
| exemples | | 0 échec | | |
| S80 et S81 | | 390/390 | | 390/390 |
| S82 à S86 | | 609/609 | | 609/609 |
| S85c (`carte`) | 4/4 | 4/4 | 4/4 | 4/4 |

Deux cas de S84a (`cp A.TXT SOUS`) sont mis à part : le Terminal répond « pas encore », ils attendent la phase 4.

**Les tailles** (mots de code, puis de variables) :
- `TERMINAL.IRX` : 7 183 et 6 584. La limite est 8 192 et l'alerte 7 200 : il reste **17 mots**. La phase 4 (`cd`, `pwd`, `mkdir`, `rmdir`, l'invite avec le dossier, `/BIN`) devra sortir encore une commande ou gagner de la place ;
- le noyau : 15 527 et 11 145 (35 mots de plus que la phase 1, pour `tenue`) ;
- `CC.IMX` et `AS.IMX` sont identiques octet pour octet à ceux d'avant ;
- les programmes texte : `WC.IRX` 1 143, `HEAD.IRX` 1 201, `TAIL.IRX` 1 267, `GREP.IRX` 1 359, `HEXDUMP.IRX` 1 279, `DF.IRX` 781, `CP.IRX` 1 121, `MV.IRX` 762, `HEURE.IRX` 435, `AIDE.IRX` 649.

**Lot 2A** (Terminal et shell) : `apps/terminal.c` réécrit, `apps/term/shell.c` (mots, guillemets, variables, `$?`, `$0` à `$9`, `#`, `>` et `>>`, `sh`, programmes attachés, `&`), `apps/heure.c`, `apps/aide.c`, et `AIDE.TXT` mis sur la carte par `os/faire.sh`. `trouve_prog()` est le seul endroit où ajouter `/BIN` à la phase 4.

**Lot 2B** (commandes) : `apps/term/fichiers.c` (`ls`, `cat`, `rm`), `apps/term/systeme.c` (`ps`, `kill`, `mem`, `uptime`, `version`, `carte`, `bureau`), `apps/term/texte.h` (le socle commun des programmes texte), les huit programmes texte et `os/aide.txt`.

**Lot 2C** (bancs) : S82 à S86 (609 cas), dans `tests/terminal/scenarios8t.py`, avec les modèles de `modeles8t.py` et leurs 10 tests unitaires, le lanceur `lancer8t.sh` (et S89, la régression) et le programme d'essai `c/FENETR2.c`.

**Écarts au contrat, et ce qui a été tranché** :
1. **Des commandes sont sorties du Terminal.** Avec tout dedans, `TERMINAL.IRX` faisait 9 482 mots, au-delà de 8 192. Le coordinateur a fait sortir `hexdump`, `grep`, `wc`, `head`, `tail`, `df`, puis `cp`, `mv`, `heure` et `aide CMD` en programmes texte attachés (§3.6). Elles se tapent pareil. Elles iront dans `/BIN` à la phase 4 (choix T21) ; d'ici là elles restent à la racine. Le §4.0 est corrigé.
2. **La sortie gardée en mémoire** d'un programme lancé et redirigé est dans la `banque(0)` du Terminal : 8 000 caractères au plus, puis `NOM : sortie coupée à 8000 caractères`. `cc` et `as` gardent 1 600 caractères (`outil()`).
3. **Échap dans un programme texte.** S84h a montré qu'Échap n'arrêtait `wc` et `cp` sur un fichier de 3 Mo qu'au bout de 1 650 et 2 470 images : un programme qui n'écrit rien ne rend pas la main au Terminal. Corrigé par le coordinateur : `tenue()` du noyau répond aussi à un programme attaché quand la fenêtre active est celle de son parent ; `wc`, `cp`, `grep`, `head`, `tail` et `hexdump` regardent Échap à chaque bloc de 256 mots lus, et `df` entre deux appels de `place_carte`. Un `cp` arrêté efface sa copie. Échap arrête maintenant chacun en 5 images environ. Le §3.8 est complété.
4. **`df`** n'affiche rien avant la fin de son compte : environ 8 s sur une carte de 32 Go (calcul du §7), mais Échap l'arrête.
5. **Messages que le contrat ne donnait pas** : « trop de mots », « mot trop long », « ligne trop longue », « arguments trop longs (63 au plus) », « NOM.IRX : pas de place », « il manque le nom du fichier », « il manque un argument », « aide : pas d'aide pour CMD » (nom en majuscules).
6. **Petits écarts gardés** : `ls -l` n'écrit pas de `/` après un dossier ; `cat`, `head` et `tail` ajoutent `\n` à une dernière ligne qui n'en a pas ; `uptime` écrit « programmes » même au singulier ; le TEMPS de `ps` reste à 0:00 pour un programme qui ne rend jamais la main ; `sh` dans un script donne deux messages ; une variable qui contient `>` ou `"` est relue après l'expansion.
7. **Bancs** : S64 (`tests/apps`) reçoit `HEURE.IRX` sur sa carte, puisque `heure` est un programme. Le clavier AZERTY du moniteur n'a pas `#`, `|`, `~`, `\`, `@`, `[`, `]` : les scripts qui en ont besoin sont mis sur la carte par mtools. Quand le contrat est ambigu (§3.5 : code 1 ou 2 pour `grep` sur un fichier absent ; casse du nom dans `NOM : arrêté`), le banc accepte les deux formes et le note.

### Phase 3 (22/12/2026) : l'éditeur `EDIT.IRX`

**Vérification du coordinateur**, faite sur deux copies propres de l'arbre de travail (avec `EDIT.IRX` et `lib/banques.*`) :

| Suite | Carte 9 | Carte 10 | v2 | v2 avec `LINE_V` |
|---|---|---|---|---|
| `tests/noyau` (scénarios, `mac_essai`) | 0 échec | 0 échec | 0 échec | 0 échec |
| `tests/os` | 407/407 | 407/407 | 416/416 | 416/416 |
| `tests/apps` | 210/210 | 210/210 | 210/210 | 210/210 |
| `tests/3d` | 268/268 | 327/327 | 268/268 | 327/327 |
| exemples | | 0 échec | | |
| S80 et S81 | | 390/390 | | 390/390 |
| S82 à S86 | | 609/609 | | 609/609 |
| S85c (`carte`) | 4/4 | 4/4 | 4/4 | 4/4 |
| S87 (lot 3B) | | 389/389 | | 389/389 |

**Les tailles** :
- `EDIT.IRX` : 4 132 mots de code (3 000 estimés) et 3 102 de variables (2 200 estimés, dont 512 de tampons de la libc) ; pile mesurée 420 mots au plus (après F5, Ctrl+S, recherche, Ctrl+K/V, F6) ;
- le noyau, `TERMINAL.IRX`, `CC.IMX` et `AS.IMX` ne changent pas (octet pour octet pour les deux outils) ;
- `lib/banques.h` et `lib/banques.s` vont sur la carte avec le reste de `lib/` : un programme compilé sur l'IM-1 peut s'en servir.

**Lot 3A** (éditeur) : tout le §5 ; `lire_banque` et `ecrire_banque` (`lib/banques.s`) prennent le numéro **absolu** de la banque, celui que rend `banque(k)`, et changent `BANK0` le temps d'un seul `LW` ou `SW` ; banc à part de 708 essais, 0 faute, deux mutants attrapés. Essais de 3A dans l'émulateur (OCR) sur les cartes 10 et v2lv : 0 échec, dont 6 séquences de 400 à 700 touches au hasard comparées à un modèle, et `lune.c` rouvert et réenregistré à l'identique.

**Lot 3B** (banc S87, écrit sans lire `edit.c`) : 389 cas, 16 sous-scénarios (S87a à S87o, dont S87l2 : `edit bonjour.c`, Ctrl+S, Ctrl+Q, `cc bonjour.c`, `bonjour`), les modèles de `modeles8e.py` (14 tests unitaires), un éditeur simulé (`sim8e.py`), `c/EDITFX.c` (faux éditeur pour la lecture de l'écran) et `c/BANQ8.c` (`lire_banque`/`ecrire_banque`). Tous les échecs du premier passage venaient du banc.

**Ce que le contrat laissait ouvert, et ce qui a été gardé** (choix de 3A, vérifiés par 3B) :
1. ↑ et ↓ ne gardent pas la colonne : `cx = min(cx, longueur)` ;
2. Entrée recopie le retrait, mais pas au-delà de la colonne du curseur ;
3. Ctrl+K met le curseur en colonne 0 de la ligne suivante ; des Ctrl+K non consécutifs remplacent le presse-papiers ; la 33e ligne est refusée (« presse-papiers plein ») ; Ctrl+K sur la seule ligne la vide ;
4. Ctrl+C remplace le presse-papiers par une ligne ; après Ctrl+V, le curseur reste sur sa ligne ;
5. PgHaut et PgBas : 30 lignes ; les autres déplacements font défiler le moins possible ;
6. F5 compile `NOM.C` en majuscules ; un autre nom : « F5 : seulement un fichier .C » ;
7. le texte est traité en octets (Latin-1) : les accents UTF-8 de `lune.c` s'affichent en deux caractères, mais le fichier est réécrit à l'identique ;
8. un message s'efface à la touche suivante ; les invites Chercher et Aller à la ligne prennent toute la ligne d'état ; la colonne affichée commence à 1 ; Ctrl+G au-delà de la fin va à la dernière ligne ; Ctrl+S sur un texte non modifié réécrit le fichier.

**Mesures** : F5 sur un fichier de 12 lignes : 0,6 à 0,7 s émulée ; sur 106 lignes : 1,3 à 1,4 s. `apps/term/shell.c` (576 lignes) et `apps/edit.c` (659 lignes) dépassent 416 lignes et seraient refusés ; ils ne vont pas sur la carte.

**Défaut trouvé, corrigé en phase 4 (choix T22 de Téo)** : réécrire un fichier sur une carte presque pleine le coupait. Le moniteur écrit en « copie puis bascule » (op 8 : l'ancienne chaîne est mise de côté ; op 9 : les données vont dans une nouvelle chaîne ; op 10 : l'entrée du dossier passe sur la nouvelle chaîne, puis l'ancienne est libérée), mais `fermer()` appelait l'op 10 même après une erreur d'écriture. Mesures : 3A, fichier de 5 clusters avec 3 libres → coupé à 12 288 octets ; 3B (S87o, carte de 8 Mo, 1 secteur par cluster) → `PL.TXT` passe de 11 600 à 1 024 octets ; `fsck.fat -n` propre une fois l'écriture finie. L'éditeur, lui, fait ce qu'il doit : « erreur : carte pleine », texte gardé et marqué modifié. Dans S87o, la taille du fichier après l'échec est une mesure, pas un cas.

**Observation à suivre** : sur la carte v2lv seulement, un clic sur la barre de titre du Terminal suivi tout de suite d'un déplacement du pointeur décale la fenêtre de 12 pixels (le relâchement et le déplacement arrivent dans la même image). Le banc S87 attend 6 images après chaque clic. Les bancs S80 à S86 passent, mais leur `activer_terminal` a la même fragilité. Un seuil de déplacement avant de commencer à tirer une fenêtre réglerait aussi le cas sur la vraie souris. **Réglé le 23/12** (choix de Téo) : contrat 05 v0.9, seuil de 3 px. Un déplacement lu avec le lâcher ne fait pas partir le glisser. Vérifié sur la carte v2lv le même jour : la fenêtre ne bouge plus.

### Phase 4 (22/12/2026) : les sous-dossiers, `/BIN`, l'écriture ratée (T22)

**Vérification du coordinateur** : régression complète S89 (`tests/terminal/lancer8r.sh`) sur deux copies propres de l'arbre de travail, plus les exemples sur la carte 10 :

| Suite | Carte 9 | Carte 10 | v2 | v2 avec `LINE_V` |
|---|---|---|---|---|
| `tests/noyau` (scénarios, `mac_essai`) | 0 échec | 0 échec | 0 échec | 0 échec |
| `tests/os` | 407/407 | 407/407 | 416/416 | 416/416 |
| `tests/apps` | 210/210 | 210/210 | 210/210 | 210/210 |
| `tests/3d` (et `test_mac`) | 268/268 | 327/327 | 268/268 | 327/327 |
| exemples | | 0 échec | | |
| S80 et S81 (version 0x0802) | 390/390 | 390/390 | 390/390 | 390/390 |
| S82 à S86 | 4/4 (S85c) | 611/611 | 4/4 (S85c) | 611/611 |
| S87 | 390/390 | 390/390 | 390/390 | 390/390 |
| S88 | 590/590 | 590/590 | 590/590 | 590/590 |

S87o a été corrigé par le coordinateur après le premier passage (voir l'écart 9) ; il a été repassé seul sur les quatre cartes : 12/12.

**Repassé le 23/12, avec les émulateurs du correctif 3 du CPU.** La livraison 3 de la carte CPU (rapport 03, §1) met chaque écriture en RAM interne un front plus tard. Un `LW`, `LWX`, `SW` ou `SWX` qui suit tout de suite un `SW`/`SWX` en BSRAM attend donc 1 cycle. Les émulateurs comptent maintenant ce cycle : `outils/emu.c` (option `-c` à 10 coûts), ainsi que `im1rapide` et `im1emu.py` d'IM-1-irchystem et de `build/im1k`. La régression S89 complète a été repassée sur deux nouvelles copies propres (sources du commit `fbc47e1`, émulateurs corrigés). Résultat : **toutes les cases du tableau ci-dessus sont identiques**, sur les quatre cartes, et S87o est à 12/12. Les exemples passent sur la carte 10. Le noyau construit est identique octet pour octet. Seules les mesures de durée bougent d'environ 1 % : `HOG` est signalé à 151 ms au lieu de 150 (S15), et `place_carte` sur 630 secteurs prend 0,80 s au lieu de 0,78 (S81d2).

**Repassé encore le 23/12, avec le seuil du glisser** (contrat 05 v0.9, choix de Téo). La régression S89 complète a tourné sur deux nouvelles copies propres. Toutes les suites gardent leurs nombres, sauf `tests/os`, qui gagne S21b (13 cas) : **420/420** sur les cartes 9 et 10, **429/429** sur v2 et v2 avec `LINE_V`. Au premier passage, S24c et S24d échouaient sur les quatre cartes. Ils placent un titre au pixel près en tirant la fenêtre de 1 ou 2 px, et le seuil l'empêche désormais, comme prévu. Le geste `glisser` du banc tire maintenant 8 px plus loin, puis revient sans lâcher, comme le ferait quelqu'un à la souris. Les vérifications de S24c et S24d n'ont pas changé.

**Les tailles** (mots de code, puis de variables) :
- le noyau : 16 641 et 10 505 (phase 2 : 15 527 et 11 145) ; `__end` = 0x7A0A ; 502 mots de pile, dont **371 jamais touchés** après S80/S81 et les essais de 4A (875 en phase 2). Avec le seuil du glisser (contrat 05 v0.9, 23/12) : 16 675 et 10 508 ; `__end` = 0x7A2F ; 465 mots de pile, dont **334 jamais touchés** après S80/S81. Les tableaux du menu du fond (`mnom`, `mfic`) sont passés dans les 850 derniers mots de `tdem`, et les tampons de `fat.c` dans ses mots 384 à 703 ;
- `TERMINAL.IRX` : 6 288 et 6 504 (7 183 en phase 2) : 912 mots sous le seuil d'alerte ;
- `EDIT.IRX` : 4 154 (22 de plus, pour la libc) ;
- `CC.IMX` : 21 356 mots (+36), sha256 `82c5dbe0…` ; il lui reste 220 à 241 mots libres. `AS.IMX` : 4 595 mots (+36), sha256 `9f65ff1e…` ;
- les 19 programmes de `/BIN` : `AIDE` 650, `BUREAU` 395, `CARTE` 415, `CP` 1 256, `DF` 802, `GREP` 1 380, `HEAD` 1 222, `HEURE` 435, `HEXDUMP` 1 300, `KILL` 844, `MEM` 466, `MKDIR` 638, `MV` 783, `PS` 464, `RMDIR` 638, `TAIL` 1 288, `UPTIME` 422, `VERSION` 352, `WC` 1 164.

**Lot 4A** (noyau) : fonctions 53 à 56 ; chemins et dossier courant par place pour 49 à 52, `lancer`, `lancer_avec` et la libc des `.IRX` ; `renommer` entre dossiers (avec le « .. » d'un dossier déplacé) ; agrandir un dossier plein ; `outil()` dans le dossier courant (`FS_ROOT` remis à la racine dans tous les cas) ; `DEMARRE.TXT` avec un chemin ; recherche à la racine dans la libc des `.IMX` (`IRX.H` trouvé depuis `/P`) ; **« abandonner »** (`fichier_op(5)`, T22) ; version 0x0802. Banc Mac : 5 graines × 1 800 opérations au hasard sur 6 géométries de carte, plus les cas dirigés (T22 avec 1 et 2 FAT, 201 fichiers dans un dossier, 8 niveaux, chemins de 63 et 64 caractères), `fsck.fat -n` après chaque opération : 0 échec. Banc émulateur de 4A : 93/93 sur les cartes 10 et v2lv, dont `cc` puis `as` depuis `/P` sur `carre`, `compteur` et `lune` : `.S` et `.IRX` identiques à `cc.mac` et `as.mac`.

**« Abandonner »** (`fichier_op(5, chemin ignoré, 0)`, rend 0 ou −8) : X_WON = 0 ; la chaîne commencée en `W_FC` (0x7ED6) est libérée dans toutes les copies de la FAT ; l'entrée du dossier n'est pas touchée : l'ancien fichier reste tel quel, et un fichier neuf n'apparaît pas (le moniteur n'écrit l'entrée qu'à l'op 10). L'appellent : `fermer()` de la libc des `.IRX` après une erreur d'écriture, `outil()` si l'outil a laissé un flux ouvert, `finit()` si un programme s'arrête (fin, `terminer`, `kill`) sans fermer son fichier, et `cp` (qui écrit sans la libc) après une erreur ou Échap.

**Lot 4B** (Terminal) : `cd` et `pwd` dans le Terminal ; `mkdir`, `rmdir` et les sept commandes système (`ps`, `kill`, `mem`, `uptime`, `version`, `carte`, `bureau`) en programmes de `/BIN`, avec les dix de la phase 2 ; `apps/term/systeme.c` n'existe plus, les sources des programmes de `/BIN` sont dans `apps/bin/` ; invite avec le dossier (T3) ; `cc CHEMIN/NOM.C` ; `trouve_prog()` cherche le dossier courant, puis `/BIN`, puis la racine (un nom avec `/` est pris tel quel) ; `AIDE.TXT` à jour ; T22 dans `cp` et dans la recopie de `>>`. `os/faire.sh` fait `build/os/BIN/` ; `os/carte_sd.py` sait faire un dossier ; `os/carte_mac.sh` (coordinateur) prépare `build/carte_sd/` et ses empreintes pour la vraie microSD.

**Lot 4C** (bancs, écrits sans lire le code) : S88, 590 cas en 18 sous-scénarios (`scenarios8d.py`, `modeles8d.py` et ses 18 tests unitaires, `progs8d.py`, `c/API8D.c`, `c/LIBC8D.c` compilé avec la libc des `.IRX`, `c/CWD8.c`) ; S89 (`lancer8r.sh`) ; la fiche d'essai sur la carte (`rapports/fiche_essai_phase4.md`, reprise par le coordinateur).

**Écarts au contrat, et ce qui a été tranché** :
1. **Ordre de recherche d'un programme** (coordinateur) : le dossier courant, puis `/BIN`, puis la racine. `lune` se lance donc depuis n'importe quel dossier ; un `X.IRX` du dossier courant passe avant celui de `/BIN`.
2. **Les commandes système sorties du Terminal** : avec tout dedans, il aurait fait 7 547 mots. Elles s'appellent pareil. `ps` ne se montre pas lui-même, `mem` et `uptime` ne se comptent pas, `kill` ne vise ni lui-même ni son parent.
3. **Invite** : au-delà de 40 caractères de dossier, elle montre `...` puis la fin du chemin, pour garder 19 caractères à taper.
4. **Chemins canoniques sur le texte** : `A/..` vaut `.` même si `A` n'existe pas ; le dossier courant est gardé comme un chemin. 8 niveaux pour un dossier, 9 noms pour un fichier.
5. **−9 aussi pour `renommer`** un dossier qui est, ou contient, le dossier courant d'un programme vivant (le contrat ne le disait que pour `enlever_dossier`). `renommer(d, d)` reste −10 pour un dossier.
6. **`outil()`** cherche l'outil dans le dossier courant puis à la racine ; il rend −1 sans rien lancer si l'appelant a un fichier en cours d'écriture (l'outil lui prendrait son flux).
7. **La libc** (partie commune, donc aussi `CC.IMX` et `AS.IMX`) : après la première erreur d'écriture, plus aucune op 9 n'est envoyée et `ecrire()` rend 0 (avant, chaque tampon refaisait le tour de la FAT sur une carte pleine). `cc` et `as` ne lisent que `fermer()` : leur message ne change pas. `fermer()` des `.IMX` (sans noyau) fait toujours l'op 10 : le fichier est coupé puis effacé par `cc`/`as`, et sous Irchystem `outil()` rattrape un flux laissé ouvert.
8. **Message après une écriture abandonnée** : la libc ne garde pas le code d'erreur ; le Terminal dit donc « carte pleine » (−7), même pour une vraie erreur de la carte SD.
9. **S87o** (banc de la phase 3) attendait l'ancien comportement : le premier Ctrl+S raté coupait le fichier, ce qui libérait sa place, et le second réussissait. Avec T22, l'ancien fichier reste entier et occupe sa place ; le moniteur écrit la nouvelle version **avant** de libérer l'ancienne. Le banc vérifie maintenant que l'ancien fichier est intact (nouveau cas), puis enregistre un texte qui tient dans la place libre. Même règle pour `cp` et `>` : remplacer un fichier demande la place de la nouvelle version.
10. **`DEMARRE.TXT`** est lu sur 1 198 caractères au plus (avant : 2 048) ; déplacer un fichier efface aussi l'octet 12 de l'entrée (les drapeaux de minuscules).
11. **Bancs** : S80 attend 0x0802 par défaut ; S64 cherche `HEURE.IRX` dans `build/os/BIN/` ; quatre lignes de `scenarios8t.py` ignorent la ligne `irchystem> ls` (la liste de la racine, plus courte, tient maintenant sur l'écran).

**Risques pour la vraie microSD** :
- une écriture qui rate au milieu d'une op 9 (lien de FAT) : au pire 1 cluster perdu ; avec 2 FAT, les copies peuvent différer d'une entrée ; l'ancien fichier reste intact ;
- une coupure pendant « abandonner » : une partie de la chaîne perdue, l'ancien fichier intact ;
- la recherche à la racine des `.IMX` remonte la carte (`FS_OK` = 0) : `FS_HINT` revient à 2, l'allocation est plus lente sur une grande carte ;
- un reset pendant un outil laisse `FS_ROOT` sur le sous-dossier (§6.4 : `FS` puis `RUN IRCHYS.IMX`) ;
- **avant le premier essai, une image `dd` complète de la microSD** (fiche de la phase 4, §0).
