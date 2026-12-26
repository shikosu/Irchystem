# Fiche d'essai : la phase 4 (dossiers, `/BIN`, carte pleine) sur la vraie carte

Cette fiche vient **après** `fiche_essai_os.md` (le bureau, les fenêtres, le Terminal de base marchent déjà), avec le cœur du CPU **corrigé une troisième fois** (`livraison3`, fiche CPU) : avec celui d'avant, l'assembleur peut perdre une écriture en mémoire, et `cc` dans un dossier (§3) échouerait pour une raison qui n'a rien à voir avec la phase 4. Elle essaie ce que la phase 4 du contrat 08 ajoute : les sous-dossiers (`cd`, `pwd`, `mkdir`, `rmdir`, `mv` d'un dossier), `cc` dans un dossier, les commandes dans `/BIN`, et la carte pleine (l'ancien fichier ne doit **jamais** être abîmé).

C'est toi qui lances toutes les commandes. Claude n'en lance aucune.

Les commandes se tapent dans un Terminal du Mac :

```
cd ~/Documents/Irchystem
```

**À ne pas oublier** : cette fiche écrit sur la microSD. La §0 en fait une **image complète** avant tout : si quelque chose tourne mal, on remet la carte comme elle était.

> **Partie A (§2 à §4) passée le 26/12/2026** (Téo : « tout marche ») ; `cc suivre.c` dans `/EX` : 4,49 s. **Partie B (§5 et §6) passée le même jour** sur une carte de 7,9 Go à clusters de 4 Ko, remplie jusqu'à 0 cluster libre : fichiers intacts octet pour octet, aucun cluster perdu (`verifie` : « TOUT EST BON »). Écran figé un peu moins d'une minute au plus (relevé de Téo).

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

## 5. La carte pleine (partie B)

*Réécrite le 26/12/2026 : l'ancienne version remplissait la carte avec un seul fichier (impossible au-delà de 4 Go en FAT32) et ouvrait dans l'éditeur un fichier trop long pour lui. Le script `outils/carte_pleine.py` fait maintenant tout le travail du Mac, sans `sudo`, sans `dd` et sans numéro de disque. La sauvegarde de l'étape 5.1 remplace l'image de la §0.*

**Ce qu'on vérifie.** Quand on remplace un fichier, le noyau écrit d'abord le nouveau à côté, puis change l'entrée du dossier. Si la place manque au milieu, il rend ce qu'il avait pris, et l'ancien fichier n'a pas bougé :

```
avant        OLD.TXT ──► [ancien][ancien]        libres : ▢▢▢▢▢
pendant      OLD.TXT ──► [ancien][ancien]        [neuf][neuf][neuf][neuf][neuf]  ← plus de place !
après        OLD.TXT ──► [ancien][ancien]        libres : ▢▢▢▢▢   + « carte pleine »
```

**⚠️ L'écran se fige, c'est normal.** Pour trouver de la place, le noyau lit toute la table des clusters (la FAT) : 7 680 secteurs sur une carte de 32 Go. Pendant ce temps rien ne bouge, pas même le pointeur. Dans l'émulateur : 21 s par parcours, et 43 à 47 s pour les essais qui en font deux. Sur la vraie carte, compte jusqu'à **une minute**, un peu plus peut-être. **N'appuie pas sur S1 et ne retire pas la microSD** : attends **3 minutes** avant de conclure que c'est bloqué. C'est le nombre de clusters qui compte, pas la taille de la carte : une carte de 7,9 Go à clusters de 4 Ko a une FAT deux fois plus longue (≈ 15 000 secteurs).

### 5.1 Sur le Mac : sauvegarder

IM-1 : `eteindre`, attends l'écran d'arrêt, puis mets la microSD dans le Mac.

```
cd ~/Documents/Irchystem
python3 outils/carte_pleine.py sauve
```

Attendu : `OK : … fichiers copiés et identiques.` La copie va dans `~/Documents/IM1_sauvegarde_…`. Sinon, arrête-toi là.

### 5.2 Sur le Mac : remplir

```
python3 outils/carte_pleine.py remplit
```

Le script écrit quatre petits fichiers, puis `PLEIN1.BIN`, `PLEIN2.BIN`… jusqu'à ne laisser que 5 clusters. Il affiche le temps restant ; pour 32 Go, compte environ une demi-heure à une heure selon la carte. Empêche le Mac de se mettre en veille. Il ne remplace rien : si un de ses noms est déjà pris, il refuse de partir.

Note les tailles qu'il donne à la fin, puis :

```
diskutil eject /Volumes/IM1
```

### 5.3 Sur l'IM-1 : il reste un peu de place, mais pas assez

MicroSD dans l'IM-1, S1, ouvre un Terminal. Les nombres de `wc` sont ceux de clusters de 32 Ko (32 768 octets) ; sinon, compare avec les tailles données par le script.

| # | Tape | Ce que tu dois voir | Attente |
|---|---|---|---|
| 1 | `df` | entre 2 et 6 clusters libres, donc 64 à 192 Ko | ≈ 7 s |
| 2 | `cat src.txt > old.txt` | `OLD.TXT : carte pleine` | **jusqu'à 1 min** |
| 3 | `echo $?` | `1` | |
| 4 | `wc old.txt` | dernier nombre : `65536`, comme avant | |
| 5 | `head -n 2 old.txt` | deux fois `ligne de OLD.TXT` | |
| 6 | `cp src.txt old.txt` | `OLD.TXT : carte pleine` | **jusqu'à 1 min** |
| 7 | `cp src.txt neuf.txt` | `NEUF.TXT : carte pleine` | **jusqu'à 1 min** |
| 8 | `echo xxx >> src.txt` | `SRC.TXT : carte pleine` (`>>` recopie tout le fichier) | **jusqu'à 1 min** |
| 9 | `wc src.txt` | dernier nombre : `327680` | ≈ 3 s |
| 10 | `ls` | pas de `NEUF.TXT` | |

`ls` affiche `65535` pour tout fichier plus gros : c'est sa limite, `wc` donne la vraie taille.

### 5.4 Sur l'IM-1 : plus rien du tout

| # | Tape | Ce que tu dois voir | Attente |
|---|---|---|---|
| 11 | `cp petit.txt ok1.txt` | rien : ça marche, un petit fichier tient encore | ≈ 20 s |
| 12 | `cp petit.txt ok2.txt`, puis `ok3.txt`, `ok4.txt`… | continue jusqu'à `OKn.TXT : carte pleine` (7 au plus) | la dernière ≈ 20 s |
| 13 | `df` | `0 Ko libres` | ≈ 7 s |
| 14 | `cp src.txt old.txt` | `OLD.TXT : carte pleine` | ≈ 20 s |
| 15 | `edit mot.txt`, tape `a`, puis **Ctrl+S** | en bas : `erreur : carte pleine` ; le titre garde son étoile, `MOT.TXT *` | ≈ 20 s |
| 16 | **Ctrl+Q**, puis `n` | `Enregistrer ? o / n / Échap`, puis l'éditeur se ferme | |
| 17 | `cat mot.txt` | cinq lignes `un mot`, sans ton `a` | |
| 18 | `eteindre` | l'écran d'arrêt | |

**N'efface rien sur l'IM-1** : le Mac doit pouvoir tout vérifier.

**Si ça rate** : photo du message, `wc` du fichier, puis `eteindre` et passe à la §6 sans rien écrire d'autre.

## 6. Vérifier depuis le Mac, puis nettoyer

MicroSD dans le Mac :

```
cd ~/Documents/Irchystem
python3 outils/carte_pleine.py verifie
```

Il compare chaque fichier octet pour octet, puis fait contrôler la carte par macOS. Attendu, à la fin : `TOUT EST BON.` Une ligne `Free space in FSInfo block is unset` ou `not correct` est normale : le noyau efface exprès ce compteur, que l'on peut recalculer.

Si c'est bon, et seulement dans ce cas :

```
python3 outils/carte_pleine.py nettoie
diskutil eject /Volumes/IM1
```

Il n'efface que les fichiers de l'essai.

## À renvoyer à Claude

```
taille de la carte, taille d'un cluster (données par « remplit ») :
2)  message :                    temps d'attente :
6)  message :                    7) message :
8)  message :                    10) NEUF.TXT absent :
12) n où ça s'arrête :           13) df :
15) message de l'éditeur :
verifie : TOUT EST BON ?  (sinon, tout le texte)
```
