# Irchystem — Rapport 06 : les applications (Terminal, Horloge, Vague, Bureaux) et le démarrage

> Contrat de l'étape 6. Statut : **v0.3 — 22/12/2026, écrit pendant la nuit ; choix du §8 validés par Téo le 22/12**. v0.2 : onze points flous tranchés (§1 bis, §3, §4, §6, §7), d'après les bancs écrits sans lire le code. v0.3 : n'importe quelle touche annule le démarrage automatique (§7).
> Fini quand : **l'écran ressemble à la [maquette](../maquettes/bureau_1280x720.png)**, et l'on compile un programme C depuis le Terminal puis on le lance.
> S'appuie sur le [rapport 05](05_noyau_et_fenetres.md) : même table, numéros à la suite.

---

## 1. Fonctions du noyau ajoutées (suite du §6 du rapport 05)

| N° | Fonction | Rôle |
|---|---|---|
| 26 | `int dossier(int n, char *nom, int *taille)` | *n*-ième fichier du dossier racine de la carte SD : nom 8.3 (« VAGUE.IRX »), taille en octets (65 535 au plus, 65 535 si plus grand) ; rend 1, ou 0 après le dernier. Le noyau lit lui-même les secteurs (SPI, registres `SD_*`) et la FAT32 |
| 27 | `int outil(char *ligne, char *sortie, int max)` | lance un programme **du moniteur** (`CC.IMX`, `AS.IMX`…) comme `RUN` le ferait, avec cette ligne de commande ; rend son code ; `sortie` reçoit ce qu'il a écrit (≤ max caractères). Voir §2 |
| 28 | `void heure(int *h, int *m, int *s)` | heure du jour ; 00:00:00 au départ (pas d'horloge sauvegardée sur l'IM-1) |
| 29 | `void regler_heure(int h, int m, int s)` | |
| 30 | `int bureau(void)` | bureau affiché (0 à 3) |
| 31 | `void aller_bureau(int n)` | |
| 32 | `int fenetres(int *t, int max)` | toutes les fenêtres, 6 mots chacune : numéro, x, y, largeur et hauteur **du cadre**, bureau ; rend le nombre |
| 33 | `void envoyer(int f, int n)` | met la fenêtre *f* (de n'importe quel programme) sur le bureau *n* ; *n* = −1 : sur **tous** les bureaux |

**Quatre bureaux** : une fenêtre appartient à un bureau. Elle naît sur le bureau affiché. On ne voit et ne touche que les fenêtres du bureau affiché.

### 1 bis. Précisions

- **`dossier()`** : *n* part de **0**. Comptent les fichiers ordinaires du dossier racine, cachés et vides compris. Ne comptent pas les sous-dossiers, le nom du volume, les entrées effacées ni les morceaux de noms longs. Ordre : celui du répertoire. Nom en majuscules, `NOM.EXT`, ou `NOM` sans point s'il n'a pas d'extension.
- **Bureaux** :
  - une fenêtre envoyée sur −1 se voit sur les quatre bureaux. « Bureaux » s'y met elle-même au départ, pour qu'on puisse toujours revenir ;
  - les programmes des bureaux cachés tournent toujours et reçoivent leurs `IMAGE` ; seul l'écran ne montre pas leurs fenêtres ;
  - `aller_bureau(n)` hors de 0-3, `envoyer(f, n)` hors de −1 à 3 : rien ;
  - une fenêtre créée, même par un programme lancé depuis un autre bureau, naît sur le bureau affiché ; la cascade (rapport 05 §7) compte toutes les fenêtres, tous bureaux confondus ;
  - en changeant de bureau, la fenêtre la plus en avant parmi celles qu'on voit devient active ;
  - `fenetres()` donne les fenêtres de tous les bureaux, du fond vers l'avant ; le 6e mot vaut −1 pour une fenêtre sur tous les bureaux.

## 2. `outil()` : `cc` et `as` depuis Irchystem

`CC.IMX` occupe toute la RAM (`0x1000`-`0x7BFF`) : le noyau se met de côté le temps qu'il tourne.

1. Le noyau recopie `0x1000`-`0x7BFF` dans ses banques 32-35, puis saute à un **relais** rangé dans la banque 36. Le relais s'exécute **en SDRAM** (par `BANK1`, H2).
2. Le relais efface l'écran texte (`0x8000`), écrit la ligne dans la ligne du moniteur (`0x0F10`, comme « run cc.imx vague.c »), charge `CC.IMX` en `0x1000` par l'API `0x15` (op. 1 et 3), puis l'appelle.
3. `crt0` rend `BANK1` telle qu'il l'a reçue : le retour revient dans le relais. Le relais relit l'écran texte (ce que `cc` a écrit), remet la RAM du noyau, et revient dans `outil()`.

Pendant ce temps, l'écran garde la dernière image et la souris ne bouge pas. Les touches et les clics de ce moment sont perdus. Compter 12 s pour compiler `cc.c` lui-même ; un programme de 100 lignes, environ 1 s.

## 3. Terminal

- **Zone utile** de 600 × 340, dessinée comme `terminal()` de `bureau.py` : fond `BLANC`, marge grise de 10 px avec un trait noir, texte noir 8 × 16 à partir de x = 15.
- Invite `irchystem> `. Curseur : un pavé noir de 8 × 15. **21 lignes** de 73 colonnes (y = 2 + 16 × ligne). Quand l'écran est plein, le texte remonte d'une ligne (`copie()` de la partie à droite de la marge, puis la dernière ligne effacée) ; la marge ne bouge pas. Une ligne écrite de plus de 73 colonnes continue sur la suivante.
- **Édition** :
  - caractères Latin-1, **60 au plus** par commande (les autres sont ignorés) ; Retour arrière (8) efface ; Entrée valide ; les flèches ← et → ne font rien en v1 (depuis le 26/12, elles déplacent le curseur : rapport 10 §2 bis) ;
  - ↑ et ↓ rappellent les 8 commandes d'avant ; ↑ s'arrête sur la plus ancienne, ↓ après la plus récente donne une ligne vide ;
  - `efface` vide la zone et remet l'invite en ligne 0.
- Les commandes et les noms de fichiers s'écrivent en minuscules ou en majuscules ; le Terminal les met en majuscules pour la carte SD.

| Commande | Effet |
|---|---|
| `ls` | les fichiers dans l'ordre de `dossier()`, **deux par ligne** : nom sur 12 colonnes à gauche, taille sur 6 colonnes à droite, 3 espaces entre les deux (la maquette, à une espace près). La taille est celle de `dossier()` (65 535 pour un fichier plus grand) |
| `cat NOM` | affiche un fichier texte |
| `rm NOM` | supprime |
| `cc NOM.C` | compile **et** assemble, comme dans la maquette : `outil("cc.imx -t 0xC000 -d 0xA000 -s IRX0.S NOM.C")`, puis, s'il rend 0, `outil("as.imx NOM.S NOM.IRX")`. Affiche ce que les deux outils ont écrit |
| `as NOM.S` | `outil("as.imx NOM.S NOM.IRX")` |
| `NOM` ou `NOM &` | lance `NOM.IRX` (les deux font pareil : le Terminal n'attend pas). Rien n'est écrit si le lancement réussit |
| `heure` / `heure HH:MM` / `heure HH:MM:SS` | affiche `HH:MM:SS`, ou règle l'horloge (secondes à 0 sans `:SS`) |
| `efface`, `aide` | |

**Messages d'erreur** : `NOM : commande inconnue`, `NOM : fichier introuvable`, `NOM.IRX : pas de place` (16 programmes déjà lancés), `heure : de 00:00 à 23:59` (rien n'est changé). Quand ni la commande ni `NOM.IRX` n'existe, c'est `commande inconnue`.

**La carte SD** d'Irchystem contient, en plus des programmes, `CC.IMX`, `AS.IMX` et les fichiers de `lib/` dont ils ont besoin pour un `.IRX` (`IRX.H`, `LIBIRX.C`, `IRX0.S`, `LIBC.H`…), en majuscules : `os/faire.sh` les y met.

## 4. Horloge

Zone utile de 170 × 170, dessinée comme `horloge()` de `bureau.py` : ses **60 traits** bleus (12 longs, 48 courts) et ses deux aiguilles noires, mêmes longueurs et mêmes épaisseurs, plus une trotteuse.
- Angles : 0 = midi, sens des aiguilles d'une montre. Grande aiguille : 6° par minute (elle ne bouge pas avec les secondes). Petite : 30° par heure + 0,5° par minute.
- Trotteuse : un trait de 1 px, couleur `ROUGE` = rvb(220, 30, 30), du centre à 0,80 × r, 6° par seconde.
- Ordre du dessin : fond, traits, petite aiguille, grande, trotteuse.
- Elle se redessine quand la seconde change (`images(f, 1)`, puis rien tant que `heure()` donne la même seconde).

## 5. Vague

- Zone utile de 520 × 520 ; grille de 28 × 22 sommets, z = A·sin(…) qui ondule, vue penchée comme `vague()` de `bureau.py`.
- **Par la carte** : `matrice()`, `sommet()` et `lignes()` (`LINE_V`). Les sinus viennent d'une table de 256 valeurs, en entiers.
- But : **30 images/s** en 1280 × 720 (rapport 00 §4 : ≈ 13 ms de carte par image).

## 6. Bureaux

Zone utile de 200 × 118, comme `bureaux()` de `bureau.py` : quatre carrés, les fenêtres de chaque bureau en petits rectangles blancs bordés de noir, le bureau affiché en `GRIS` et les autres en `SOMBRE`.
- Carrés : bureau 0 en haut à gauche, 1 en haut à droite, 2 en bas à gauche, 3 en bas à droite.
- Petits rectangles : la règle de `bureaux()` (x·w/(2·W), 3 px au moins), décalée dans le carré de leur bureau, dessinés du fond vers l'avant. Les fenêtres sur tous les bureaux, « Bureaux » comprise, ne sont pas dessinées.
- Clic dans un carré : `aller_bureau()`.
- Glisser un petit rectangle dans un autre carré : `envoyer()`.
- Elle se redessine toutes les 30 images, et tout de suite après un clic ou un glisser.

## 7. Démarrage automatique

Le moniteur est en ROM dans le bitstream de la carte CPU, qu'on refait de toute façon pour le nouveau cœur.

- Au reset, le moniteur écrit son message d'accueil et son invite `>`, puis attend **1 seconde**. Il lance ensuite `IRCHYS.IMX` s'il est sur la carte SD, **sauf** si, pendant cette seconde, une touche a été appuyée, ou si Échap était déjà enfoncée, ou si un octet est arrivé sur l'UART (pour garder la main avec `im1send.py`). Sans `IRCHYS.IMX`, ou s'il ne le lance pas, il reste à l'invite comme aujourd'hui.
- **v0.3** : la touche ou l'octet qui annule n'est pas perdu : la ligne de commande le lit (un Échap seul y est ignoré). Ainsi `h` puis Entrée tapés juste après le reset affichent l'aide. Avec Échap seule, un banc d'IM-1 (`tb_top_sansusb`, qui tape sa commande dès l'invite) perdait sa commande.
- Le code est dans l'extension du moniteur (`0x9000`), appelé en `EXT_BOOT` = `0x97FD` juste après le message d'accueil : en `0x9FFD`, Gowin ne rangeait plus cette ROM dans ses 4 BSRAM (synthèse du 22/12 : 7 BSRAM au lieu de 4, et environ 1 100 LUT de plus).
- `DEMARRE.TXT` de la maquette : `Bureaux=BUREAUX.IRX`, `Horloge=HORLOGE.IRX`, `Terminal=TERMINAL.IRX`, `Vague=VAGUE.IRX`.
- Ce changement touche le moniteur d'IM-1 (`mk_monitor_uart.py` ou l'extension `0x9000`) : il passe par la suite complète d'IM-1 avant d'aller sur la carte.

## 8. Choix faits sans Téo (validés le 22/12/2026, voir [choix_pour_contre.md](choix_pour_contre.md))

| # | Choix | Autre possibilité |
|---|---|---|
| A1 | `cc` lancé depuis le Terminal en mettant le noyau de côté (§2) | compiler seulement depuis le moniteur, en quittant Irchystem |
| A2 | quatre bureaux, comme la maquette | un seul bureau, et la fenêtre « Bureaux » retirée |
| A3 | horloge à 00:00 au départ, réglée par `heure HH:MM` | lire l'heure d'un fichier, ou ajouter une puce d'horloge |
| A4 | démarrage automatique, Échap pour l'éviter | toujours taper `RUN IRCHYS.IMX` |

## 9. Vérifications

Comme au rapport 05 §12 : bancs écrits d'après ce contrat par quelqu'un qui n'a pas lu le code, écrans comparés au pixel près à un modèle refait à part. En plus :
- `outil()` : compiler `bonjour.c` depuis le Terminal dans l'émulateur, puis le lancer : le message s'affiche dans le Terminal, et le noyau continue comme avant (mêmes fenêtres, même contenu).
- `dossier()` : contre `fat_img.py`, sur des cartes avec 0, 1 et 300 fichiers, des noms effacés, et un dossier qui tient sur plusieurs clusters.

## 10. Écarts et mesures de l'étape 6 (22/12/2026)

Le noyau de `os/` et les applications de `apps/` suivent la v0.2. Ce qui suit précise ce que le contrat ne disait pas, ou s'en écarte un peu.

**Écarts**
- **`outil()`** (§2) :
  - c'est le noyau, et non le relais, qui lit l'outil, par le flux de lecture du moniteur. Il le range dans les banques 37-40 (`0x6C00` mots au plus) pendant qu'il peut encore répondre « introuvable ». Il efface aussi lui-même l'écran texte et écrit `run` + la ligne en `0x0F10`. Le relais recopie ensuite l'outil des banques 37+ vers `0x1000` et l'appelle sur la pile qu'avait le moniteur ;
  - le noyau relit ensuite l'écran texte, de la ligne 0 à la ligne du curseur, sans les espaces de fin, avec `\n` entre les lignes. Un outil qui fait défiler l'écran (plus de 30 lignes) perd donc ses premières lignes ;
  - `outil()` rend **−1** si l'outil n'est pas sur la carte, ou s'il dépasse `0x1000`-`0x7BFF`. Sinon il rend le code de l'outil (R1 au retour de son `crt0`) ;
  - le temps passé dans `outil()` ne compte pas pour « a gardé la main ». Au retour, le noyau relit la carte SD au `dossier()` suivant et oublie les touches et les clics de ce moment.
- **`CC.IMX` et `AS.IMX`** de la carte : `os/faire.sh` les refait depuis `cc/` (`build/cc_im1.imx`, `build/as_im1.imx`, ISA v1.2) quand une source est plus récente. L'ancien `build/cc_im1.imx` du 21/12 restait bloqué dans `_esttype` sur le nouveau cœur, même lancé à la main depuis le moniteur.
- **`fenetres(t, max)`** rend le nombre de fenêtres **écrites** (`max` au plus), pas le nombre total.
- **`regler_heure()`** : hors de 0-23, 0-59 ou 0-59, rien n'est changé (comme `heure 25:00` au Terminal). Sinon les millisecondes repartent de 0.
- **`envoyer()` de la fenêtre active vers un bureau caché** : la fenêtre la plus en avant parmi celles qu'on voit devient active, comme pour `aller_bureau()`.
- **Bureaux** : au lâcher, si l'appui a pris un petit rectangle et qu'on lâche dans le carré d'un autre bureau, c'est `envoyer()`. Sinon, c'est `aller_bureau()` vers le carré du lâcher.
- **`version()`** rend toujours `0x0501`.

**Mesures** (émulateur : `im1rapide` en timing « nouveau », carte de l'étape 10, 1280 × 720) :

| Ce qui tourne | Carte par image | Mots par image | Processeur par image | Images de la Vague |
|---|---|---|---|---|
| la Vague seule | 9,09 ms (au plus 9,14) | 4 719 | ≈ 9,3 ms | 60 par seconde |
| les quatre programmes de `DEMARRE.TXT` | 9,23 ms (au plus 10,8) | 4 773 | ≈ 9,5 ms | 59 sur 60 images |

Le temps du processeur est mesuré en relevant le PC toutes les 1 000 cycles, sans compter l'attente de place dans la file de la carte (`gplace`, 43 % du temps). Le but de 30 images/s est tenu avec de la marge.

**Taille** : noyau de 10 614 mots (`0x1000`-`0x3975`) plus 11 155 mots de variables (jusqu'à `0x6509`), ce qui laisse 5 878 mots de pile. Applications : `BUREAUX.IRX` 520 mots, `HORLOGE.IRX` 2 083 (dont 1 743 de tables), `TERMINAL.IRX` 2 247 (+ 2 584 de variables), `VAGUE.IRX` 1 985 (dont 1 642 de tables).
