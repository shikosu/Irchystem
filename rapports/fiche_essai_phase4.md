# Fiche d'essai : la phase 4 (dossiers, `/BIN`, carte pleine) sur la vraie carte

Cette fiche vient **après** `fiche_essai_os.md` (le bureau, les fenêtres, le Terminal de base marchent déjà), avec le cœur du CPU **corrigé une troisième fois** (`livraison3`, fiche CPU) : avec celui d'avant, l'assembleur peut perdre une écriture en mémoire, et `cc` dans un dossier (§3) échouerait pour une raison qui n'a rien à voir avec la phase 4. Elle essaie ce que la phase 4 du contrat 08 ajoute : les sous-dossiers (`cd`, `pwd`, `mkdir`, `rmdir`, `mv` d'un dossier), `cc` dans un dossier, les commandes dans `/BIN`, et la carte pleine (l'ancien fichier ne doit **jamais** être abîmé).

C'est toi qui lances toutes les commandes. Claude n'en lance aucune.

Les commandes se tapent dans un Terminal du Mac :

```
cd ~/Documents/Irchystem
```

**À ne pas oublier** : cette fiche écrit sur la microSD. La §0 en fait une **image complète** avant tout : si quelque chose tourne mal, on remet la carte comme elle était.

## 0. D'abord : une image complète de la microSD (avant de copier quoi que ce soit)

*Si tu as déjà fait cette §0 et la §1 en suivant `fiche_essai_os.md` (§0), ne les refais pas : garde l'image et la valeur de **C**, et passe à la §2.*

Mets la microSD dans le Mac, puis repère son disque :

```
diskutil list
```

Cherche la ligne `(external, physical)` dont la **taille** est celle de ta carte (par exemple `*31.9 GB`) et dont une partition s'appelle `IM1` (ou le nom de ta carte). Son identifiant est `disk` suivi d'un numéro : `disk4`, par exemple. Note-le. Le disque interne du Mac est `disk0` (et `disk1`, `disk3`… pour ses volumes) : **ce n'est jamais celui-là**.

> **Vérifie deux fois le numéro du disque.** Relance `diskutil list`, retire la carte, relance-le encore : la ligne doit disparaître. Remets la carte : elle revient avec le même numéro. Une erreur de numéro avec `dd` écrase un autre disque, sans retour possible. Au moindre doute, arrête-toi et demande à Claude.

Dans les commandes qui suivent, remplace `N` par ce numéro (par exemple `4`). Démonte la carte (sans l'éjecter) :

```
diskutil unmountDisk /dev/diskN
```

Fais l'image, dans un dossier où il y a de la place (elle fait **la taille de la carte** : vérifie avec `df -h ~` qu'il y a assez de place) :

```
sudo dd if=/dev/rdiskN of=~/Documents/IM1_avant_phase4.img bs=4m status=progress
```

(Si `status=progress` est refusé, enlève-le : appuie sur Ctrl+T pendant la copie pour voir où elle en est. Compte quelques minutes.)

Vérifie que l'image est bonne : les deux empreintes (la deuxième peut prendre quelques minutes) doivent être **identiques** :

```
shasum -a 256 ~/Documents/IM1_avant_phase4.img
sudo shasum -a 256 /dev/rdiskN
```

Garde l'image. **Pour remettre la carte comme elle était** (seulement si tout est à refaire ; re-vérifie le numéro du disque avant) :

```
diskutil unmountDisk /dev/diskN
sudo dd if=~/Documents/IM1_avant_phase4.img of=/dev/rdiskN bs=4m status=progress
diskutil eject /dev/diskN
```

Pendant que la carte est démontée, regarde l'état de son système de fichiers et **note les deux nombres** qui servent à la §5 :

```
sudo /opt/homebrew/sbin/fsck.fat -n -v /dev/rdiskNs1
```

Ce que tu dois voir : aucune erreur, une ligne `… bytes per cluster` (la taille d'un cluster ; appelle-la **C**) et une ligne `used/total clusters`. Si `fsck.fat` n'existe pas : `brew install dosfstools`. S'il signale quelque chose, **n'écris rien sur la carte** et préviens Claude.

**À noter pour Claude** : la valeur de C, et la taille de la carte.

## 1. Mettre les fichiers de la phase 4

*Au 26/12, les fichiers sont déjà sur la carte (version du Terminal confortable, rapport 10) : passe à la §2.*

Remonte la carte (débranche et rebranche-la, ou `diskutil mountDisk /dev/diskN`). Elle apparaît sous un nom (ici `IM1` : remplace-le par le vrai nom).

Les fichiers de la phase 4 sont dans `build/carte_sd/`, avec leurs empreintes dans `build/carte_sd.sha256` (Claude les fait avec `sh os/faire.sh` puis `sh os/carte_mac.sh`). Par rapport à la phase 2, il y a en plus :
- un dossier `BIN/` avec `WC`, `HEAD`, `TAIL`, `GREP`, `HEXDUMP`, `DF`, `CP`, `MV`, `HEURE`, `AIDE`, et ce que Claude y ajoute (`MKDIR`, `RMDIR`, `PS`, `KILL`, `MEM`, `UPTIME`, `VERSION`, `CARTE`, `BUREAU`) ; tous en `.IRX` ;
- `EDIT.IRX` et `AIDE.TXT` à la racine ;
- le noyau `IRCHYS.IMX` qui rend la version `0x0902` (`0x0802` avant les médias, rapport 09).

Vérifie les empreintes, puis copie **à la racine** (`BIN` est un dossier : `cp -R` ; `-X` pour ne pas copier les attributs du Mac), sans toucher aux fichiers que tu as déjà sur la carte :

```
cd build/carte_sd && shasum -a 256 -c ../carte_sd.sha256 && cd ../..
cp -RX build/carte_sd/ /Volumes/IM1/
dot_clean /Volumes/IM1
sync
ls -R /Volumes/IM1 | head -60
```

(Chaque ligne de `shasum` doit finir par `OK`. Sinon, ne copie rien.) Tu dois voir `BIN/` avec ses programmes, et **aucun** `WC.IRX`, `HEAD.IRX`, `CP.IRX`… à la racine (ils sont dans `BIN/` maintenant). S'il en reste à la racine d'une ancienne copie : efface-les (`rm /Volumes/IM1/WC.IRX`, etc.).

`dot_clean` peut écrire `Failed trying to change dir to .Spotlight-V100` et `.Trashes` (`Operation not permitted`) : c'est normal. Ces deux dossiers cachés appartiennent à macOS, qui refuse qu'on y entre ; `dot_clean` les saute et nettoie le reste. Ce qui compte, ce sont les `OK` de `shasum`.

Éjecte la carte (`diskutil eject /dev/diskN`), mets-la dans l'IM-1, appuie sur S1. Le bureau doit apparaître comme à la fiche précédente.

## 2. Les dossiers dans le Terminal

Clique dans le Terminal. Tape chaque commande suivie d'Entrée :

| Tape | Ce que tu dois voir |
|---|---|
| `pwd` | `/` |
| `mkdir essai` | rien (`echo $?` écrit `0`) |
| `ls` | `ESSAI/` apparaît (en majuscules, avec `/` ou `<dossier>` selon le format) |
| `cd essai` | l'invite devient `irchystem /ESSAI>` |
| `pwd` | `/ESSAI` |
| `mkdir sous` puis `cd sous` | l'invite devient `irchystem /ESSAI/SOUS>` |
| `cd ..` | `irchystem /ESSAI>` |
| `cd ../..` ou `cd /` ou `cd` | `irchystem>` (la racine) |
| `cd absent` | `absent : dossier introuvable` |
| `cd aide.txt` | `aide.txt : ce n'est pas un dossier` |
| `mkdir essai` (il existe) | `essai : existe déjà` |
| `rmdir essai` (il y a `SOUS` dedans) | `… : dossier pas vide` |
| `rmdir essai/sous` | rien ; `ls essai` ne montre plus `SOUS` |
| `cd essai` puis `rmdir /essai` | refusé : on est dedans (« occupé » ou « impossible ») |
| `cd /` puis `mkdir deux` puis `mv essai deux` | rien ; `ls deux` montre `ESSAI/` ; `ls` ne le montre plus |
| `mv deux/essai /` | `ESSAI/` revient à la racine |
| `mv deux deux/essai` | refusé (un dossier dans lui-même) |

Pour voir la limite de la ligne (T3) : descends de quatre niveaux (`mkdir a`, `cd a`, `mkdir b`, `cd b`, `mkdir c`, `cd c`, `mkdir d`, `cd d`) : l'invite devient `irchystem /A/B/C/D>`, et une ligne de 60 caractères est coupée à **52**.

**Si ça rate** : note la commande, ce qui s'affiche (photo) et le dossier où tu étais. Ne cherche pas à « réparer » dans le Terminal : on reprendra avec `fsck.fat` à la §6.

## 3. `cc` dans un dossier

(La carte a `SUIVRE.C` à la racine, comme à la fiche précédente.)

| Tape | Ce que tu dois voir |
|---|---|
| `cd /` puis `mkdir ex` | |
| `cp suivre.c ex/suivre.c` | rien ; `ls ex` montre `SUIVRE.C` |
| `cd ex` | `irchystem /EX>` |
| `cc suivre.c` | le compilateur tourne quelques secondes (note le temps), puis une ligne `… mots, … de variables` ; l'invite `irchystem /EX>` revient |
| `ls` | `SUIVRE.C`, `SUIVRE.S` et `SUIVRE.IRX` : **tous dans `/EX`** |
| `suivre` | la fenêtre « Suivre » s'ouvre (le programme est trouvé dans le dossier courant) |
| `cd /` puis `ls` | **pas** de `SUIVRE.IRX` à la racine |
| `cc ex/suivre.c` (depuis la racine) | compile aussi ; le résultat est dans `/EX` |
| `ex/suivre` | la fenêtre s'ouvre |

Ouvre le menu du fond (clic droit) : il ne regarde que la racine, donc le `SUIVRE` de `/EX` n'y est pas. Note ce que tu vois.

**Si ça rate** : recopie ce que `cc` écrit (photo) ; si le bureau se fige, attends 30 secondes avant S1.

**À noter pour Claude** : le temps de `cc`, et où sont `SUIVRE.S` et `SUIVRE.IRX` (`ls` et `ls /`).

## 4. `/BIN`

Les commandes `wc`, `head`, `tail`, `grep`, `hexdump`, `df`, `cp`, `mv`, `heure`, `aide` (et les autres) sont dans `/BIN`. Pour un nom sans « / », le Terminal cherche : le dossier courant, puis `/BIN`, puis la racine.

| Tape | Ce que tu dois voir |
|---|---|
| `ls /bin` | les `.IRX` de `/BIN` |
| `cd /ex` | `irchystem /EX>` |
| `wc suivre.c` | une ligne : lignes, mots, octets, `SUIVRE.C` (trouvé dans `/BIN` depuis `/EX`) |
| `head -n 3 suivre.c` | les trois premières lignes |
| `grep int suivre.c` | les lignes qui contiennent `int` |
| `df` | `carte SD : … Ko libres sur … Ko` |
| `aide ls` | l'aide de `ls` (lue dans `/AIDE.TXT`) |
| `/bin/wc suivre.c` | pareil qu'avec `wc` |
| `cd /` puis `wc aide.txt` | marche aussi depuis la racine |
| `mkdir p` puis `cd p` puis `lune` | la fenêtre **Lune** s'ouvre : un programme de la racine se lance depuis un sous-dossier |

Ferme Lune (menu de sa fenêtre, « Fermer »).

Le menu du fond (clic droit) ne montre **pas** WC, HEAD, TAIL, GREP, HEXDUMP, DF, CP, MV, HEURE, AIDE : ils sont dans `/BIN`. Il montre toujours Bureaux, Horloge, Terminal, Vague, Lune, SUIVRE (à la racine) et « Quitter Irchystem ».

Un programme du dossier courant passe avant celui de `/BIN` : `cd /p` ; `cp /ex/suivre.c wc.irx` (un faux `WC.IRX`) ; `wc suivre.c` : le Terminal essaie de lancer **le faux** : le noyau refuse un fichier qui n'est pas un programme (son premier mot n'est pas 0xC000), et le Terminal écrit `WC.IRX : pas de place` ; il n'utilise pas `/BIN/WC.IRX`. Le message n'est pas juste, mais rien ne se lance. Puis `rm wc.irx` et `wc /ex/suivre.c` remarche.

**Si ça rate** : note la commande et le message.

## 5. La carte pleine : l'ancien fichier ne doit jamais être abîmé

C'est l'essai le plus important de la phase 4 : quand il manque de la place pour réécrire un fichier qui existe, il doit y avoir **un message d'erreur**, et l'**ancien fichier doit rester tel quel, octet pour octet**, sans cluster perdu.

Reprends la valeur de **C** de la §0 (par exemple `32768`). Ces commandes se tapent dans le Terminal du Mac, **carte dans le Mac, pas dans l'IM-1** :

```
C=32768                      # ← ta valeur
cd /Volumes/IM1
yes "ligne de OLD.TXT" | head -c $((2*C)) > OLD.TXT       # l'ancien fichier : 2 clusters
yes "ligne de SRC.TXT" | head -c $((6*C)) > SRC.TXT       # la source : 6 clusters
yes "petit" | head -c $((C/2)) > PETIT.TXT                # un petit fichier : 1 cluster
sync
shasum -a 256 OLD.TXT SRC.TXT PETIT.TXT > ~/Documents/empreintes_avant.txt
cat ~/Documents/empreintes_avant.txt
```

Garde ces trois empreintes. Remplis la carte pour qu'il ne reste que **3 clusters libres** :

```
LIBRE=$(df -k /Volumes/IM1 | awk 'NR==2{print $4}')       # Ko libres
dd if=/dev/zero of=/Volumes/IM1/PLEIN.BIN bs=$C count=$(( LIBRE*1024/C - 3 ))
sync
df -k /Volumes/IM1
```

Sur une carte de plusieurs Go cette copie prend du temps (une dizaine de minutes pour 32 Go ; Ctrl+T pour voir où elle en est) : **une carte de 2 Go ou moins est bien plus rapide**. `df -k` doit afficher environ `3 × C / 1024` Ko libres.

Éjecte la carte, mets-la dans l'IM-1, S1, puis dans le Terminal (les essais qui échouent d'abord : les deux derniers changent le fichier) :

| Tape | Ce que tu dois voir |
|---|---|
| `df` | environ 3 clusters libres |
| `cat src.txt > old.txt` | un message qui dit « carte pleine » ; `echo $?` écrit `1` |
| `wc old.txt` | **la même taille qu'avant** : `2 × C` octets (65 536 pour C = 32 768) |
| `cat old.txt` | toujours « ligne de OLD.TXT » |
| `cp src.txt old.txt` | un message « carte pleine » ; code 1 |
| `wc old.txt` | toujours `2 × C` octets |
| `cp src.txt neuf.txt` | « carte pleine » ; `ls` ne montre **pas** `NEUF.TXT` |
| `echo xxx >> src.txt` | « carte pleine » (le fichier de 6 clusters est recopié en entier : pas assez de place) ; `wc src.txt` : toujours `6 × C` octets |
| `cp petit.txt ok.txt` | **marche** : `ls` montre `OK.TXT` |
| `cp petit.txt old.txt` | **marche** (le nouveau tient) : `old.txt` fait `C/2` octets |

**L'éditeur** : `edit src.txt` (le fichier de 6 clusters), tape une lettre au début, puis **Ctrl+S**. La ligne d'état doit dire `erreur : carte pleine`, et le texte reste marqué modifié (`*` dans le titre). Quitte l'éditeur sans enregistrer, puis `wc src.txt` : toujours `6 × C` octets.

**Carte entièrement pleine (zéro cluster libre)** : sur le Mac, carte remontée, efface `PLEIN.BIN` et recrée-le sans le `-3` :

```
rm /Volumes/IM1/PLEIN.BIN
LIBRE=$(df -k /Volumes/IM1 | awk 'NR==2{print $4}')
dd if=/dev/zero of=/Volumes/IM1/PLEIN.BIN bs=$C count=$(( LIBRE*1024/C ))
sync
```

(`No space left on device` à la fin est normal.) Dans l'IM-1 : `cp src.txt old.txt`, `cat src.txt > old.txt`, puis `edit src.txt` + une lettre + Ctrl+S : même résultat (message « carte pleine », ancien fichier intact).

**Si ça rate** : note le message exact (photo), puis `wc old.txt`. Si le fichier a changé de taille, **ne touche plus à la carte** : éjecte-la, passe à la §6, garde l'image de la §0.

## 6. Vérifier la carte depuis le Mac (`fsck.fat -n`)

Éjecte la carte de l'IM-1, mets-la dans le Mac et **démonte-la sans l'éjecter** :

```
diskutil unmountDisk /dev/diskN
sudo /opt/homebrew/sbin/fsck.fat -n -v /dev/rdiskNs1
```

(`-n` ne change rien sur la carte.) **Ce que tu dois voir** : pas de ligne d'erreur, pas de `Lost cluster`, pas de `Free cluster summary wrong`, et dans le résumé le nombre de clusters libres (3 après la §5 « presque pleine », 0 après la carte pleine). Les clusters d'un essai raté ont été rendus.

Puis remonte la carte et compare les empreintes :

```
diskutil mountDisk /dev/diskN
cd /Volumes/IM1
shasum -a 256 SRC.TXT     # celle de ~/Documents/empreintes_avant.txt
shasum -a 256 OLD.TXT     # idem, tant que tu n'as pas fait « cp petit.txt old.txt » (ensuite : celle de PETIT.TXT)
```

`ls -lR /Volumes/IM1` montre les dossiers faits (`EX`, `P`, `ESSAI`…). `fsck.fat` vérifie aussi leurs `.` et `..`.

Pour savoir **où** un problème apparaît, fais le `fsck.fat -n` aussi après les §2, §3 et §4 : sors la carte, `diskutil unmountDisk`, `sudo /opt/homebrew/sbin/fsck.fat -n /dev/rdiskNs1`, remets la carte.

Quand tout est fini, **nettoie** : sur la carte, `rm PLEIN.BIN OLD.TXT SRC.TXT PETIT.TXT OK.TXT`, ou remets l'image de la §0.

## À renvoyer à Claude

- Pour chaque section (§0 à §6) : OK, ou ce que tu as vu (photo de l'écran si possible).
- La valeur de **C**, la taille de la carte, et la sortie de `fsck.fat -n -v` de la §0 et de la §6.
- Le temps de `cc suivre.c` dans un dossier (§3).
- Le texte exact des messages de la carte pleine (`cp`, `>`, `>>`, l'éditeur : §5).
- Les empreintes `shasum` avant et après (§5, §6).
- Tout `fsck.fat` qui n'est pas propre : la sortie complète.
