# Irchystem

Un système à fenêtres et à souris pour l'IM-1, avec son propre C et de la 3D.

- **Un OS à fenêtres** : bureau, barre de menu, fenêtres que l'on déplace à la souris, plusieurs programmes qui tournent en même temps.
- **Pensé pour l'IM-1** : processeur 16 bits maison, carte graphique maison, souris USB, carte microSD.
- **Un C maison** : le compilateur `cc` est écrit dans le C qu'il compile. Il tourne sur l'IM-1 lui-même (`CC.IMX`, depuis la carte SD).
- **De la 3D en fil de fer** : une bibliothèque (`lib/trois_d.h`) et un jeu, Lune, où l'on pose un module lunaire à la souris ou au clavier. La carte graphique fait la rotation, la perspective et les lignes.
- **Un bureau complet** : gestionnaire de fichiers, réglages, moniteur système, dessin, images `.BMP`, musique `.WAV`, vidéo 640 × 360, calculatrice, jeux, modeleur 3D à 512 faces.
- **De quoi programmer sur la machine** : un shell (tubes, `if`, `while`, `for`, scripts), un éditeur avec les couleurs du C, le compilateur, et un débogueur (points d'arrêt, pas à pas, variables).
- **Tout est vérifié dans un émulateur**, souvent au pixel près, puis essayé sur les vraies cartes. Noyau `0x0F04` validé sur les cartes le 29/12/2026 ([fiche](rapports/fiche_essai_paquet2.md)).

Des captures de l'émulateur : le bureau au démarrage, le débogueur qui a trouvé un pointeur nul, et une vidéo dans sa fenêtre (*Big Buck Bunny*, © 2008 Blender Foundation, www.bigbuckbunny.org, CC BY 3.0).

![Le bureau d'Irchystem](rapports/images/bureau.png)

![Le débogueur](rapports/images/debogueur.png)

![Une vidéo IMV3](rapports/images/video_imv3.png)

## 1. Le dossier

| Dossier | Contenu |
|---|---|
| `os/` | le noyau : fenêtres, menus, événements, souris, carte SD, chargement des programmes. `gpu.c` est le seul fichier qui parle à la carte graphique. `faire.sh` fabrique tout. |
| `lib/` | ce que les programmes utilisent : `irx.h` (fenêtres, événements, dessin), `trois_d.h` (3D), `libc.*`, `dessin.*`, `crt0.s`, `irx0.s`, `police.s`. |
| `apps/` | les applications du bureau, le Terminal, l'éditeur, le débogueur, les jeux, le modeleur, et quelques petits programmes d'essai. |
| `apps/exemples/` | les deux exemples de ce README (§5). Ils ne vont pas sur la carte SD. |
| `cc/` | le compilateur `cc` et l'assembleur `as` (`cc.c`, `as.c`, `cc*.c`). |
| `outils/` | `faire.sh`, l'émulateur rapide (`emu.c`) et les tests du compilateur et du processeur. |
| `tests/` | les bancs : `c/` (programmes pour `cc`), `noyau/`, `os/`, `apps/`, `3d/`. |
| `maquettes/` | les images du bureau (`bureau.py` les redessine). |
| `rapports/` | le plan et les contrats entre les morceaux. |
| `build/` | tout ce qui est fabriqué. Ignoré par git. |

**Les contrats** sont dans `rapports/` :

| Rapport | Sujet |
|---|---|
| `00_plan.md` | le plan, les étapes, **l'état de chaque étape au §6 bis** |
| `01_souris_et_touches.md` | souris et clavier USB |
| `02_compilateur.md` | le langage C accepté et la ligne de commande de `cc` |
| `03_processeur.md` | le nouveau cœur (caches, ISA v1.2) |
| `04_lignes_3d.md` | les lignes et la 3D côté carte graphique |
| `05_noyau_et_fenetres.md` | le noyau, la table des appels, les événements |
| `06_applications.md` | les applications |
| `07_3d_et_lune.md` | la bibliothèque 3D et la Lune |
| `28_os_complet.md` | l'OS complet : ce qui a été ajouté fin décembre 2026, lot par lot, avec le rapport de chacun |

`rapports/suivi_carte_graphique.md` suit la refonte de la carte graphique (dans `~/Documents/IM-1-gfx`).

## 2. Fabriquer

Il te faut un compilateur C pour le Mac (`clang`), `python3` et `mkfs.fat`. Deux commandes, dans cet ordre, depuis ce dossier :

```
sh outils/faire.sh        # cc et as pour le Mac, et l'émulateur rapide
sh os/faire.sh            # le noyau, les applications, l'image de la carte SD
```

`outils/faire.sh` produit `build/cc.mac`, `build/as.mac` et `build/emu`. Avec l'option `vite`, il compile en `-O2`.

`os/faire.sh` produit, dans `build/os/` :

| Fichier | Rôle |
|---|---|
| `IRCHYS.IMX` | le noyau. Le moniteur le lance avec `RUN IRCHYS.IMX` |
| `*.IRX` | un programme par fichier de `apps/*.c` |
| `DEMARRE.TXT` | les programmes lancés au démarrage, une ligne `Nom=FICHIER.IRX` (copie de `os/demarre.txt`, en Latin-1). Aujourd'hui : Bureaux, Horloge, Terminal, Vague, Lune |
| `irchys.img` | l'image de la carte microSD (40 Mo, FAT32) : le noyau, `DEMARRE.TXT`, les `.IRX`, `CC.IMX`, `AS.IMX` et `lib/*.h`, `*.c`, `*.s` |

Il refait aussi `build/cc_im1.imx` et `build/as_im1.imx` (le compilateur pour l'IM-1) quand `cc/` ou `lib/` a changé.

**`IM1_DIR`** : le dossier d'une copie d'IM-1 (ses outils Python pour fabriquer l'image FAT). Par défaut `build/im1k`, et `build/im1` pour `outils/`. Ce sont des copies figées d'IM-1 faites avec `git archive HEAD`. Si elles manquent, je pense que ceci les recrée, mais je ne l'ai pas essayé :

```
mkdir -p build/im1k && git -C ~/Documents/IM-1-irchystem archive HEAD | tar -x -C build/im1k
```

Un détail : `tests/os/banc.py` a le chemin `/Users/shikosu/Documents/IM-1-irchystem` écrit en dur. Il ne lit pas `IM1_DIR`.

## 3. Essayer dans l'émulateur du Mac

Il y a une vraie fenêtre. Après `sh os/faire.sh` :

```
/Users/shikosu/Documents/IM-1/.venv/bin/python /Users/shikosu/Documents/IM-1-irchystem/outils/im1fenetre.py \
    build/os/IRCHYS.IMX --sd build/os/irchys.img --etape 10 --timing nouveau
```

- **`--timing nouveau` est obligatoire** avec ce noyau (il utilise l'ISA v1.2). Sans lui, le noyau s'arrête juste après `g 1000` et tu ne vois que le moniteur.
- Le python du venv d'IM-1 est nécessaire : celui du système n'a pas numpy.
- Au premier lancement, `im1fenetre.py` compile sa fenêtre avec `swiftc` dans `IM-1-irchystem/build/emu/`.
- Un clic dans la fenêtre capture la souris du Mac. **Ctrl + Alt** la rend.
- Le bureau met une dizaine de secondes (émulées) à se remplir : cinq programmes démarrent.

Sans fenêtre, tu peux piloter l'émulateur par un script (`--script FICHIER --vitesse 0`) : lignes `DATE souris DX DY [g d m]`, `DATE clic [g|d|m]`, `DATE touche CODE 1|0`, `DATE capture FICHIER.png`, `DATE fin`. C'est ce que font les bancs, et les exemples du §5.

**Je n'ai pas pu essayer la fenêtre elle-même** (la session n'avait pas d'écran) : seulement le mode avec script. Dans ce mode, le bureau complet est apparu comme prévu (Bureaux, Horloge, Terminal, Vague, Lune).

## 4. Lancer les bancs

Un à la fois : plusieurs bancs lancés ensemble se marchent dessus (ils partagent des dossiers `gen/`). Tous se lancent depuis ce dossier, avec :

```
export PYTHONDONTWRITEBYTECODE=1
PY=/Users/shikosu/Documents/IM-1/.venv/bin/python
```

Il faut avoir fait `sh outils/faire.sh` et `sh os/faire.sh` avant. Durées mesurées le 22/12/2026 sur ce Mac :

| # | Suite | Commande | Durée | Résultat attendu |
|---|---|---|---|---|
| 1 | le compilateur | `$PY outils/test_cc.py` | 8 s | `361/361` (avec `-r` : 3 s, `318/318`) |
| 2 | le noyau sur le Mac (clang avec contrôles) | `$PY tests/noyau/mac_essai.py` | 15 s | `20 suites sur 20 … ECHECS : 0` |
| 3 | le noyau, contrat 05 | `$PY tests/os/scenarios.py --noyau build/os/IRCHYS.IMX` | 34 s | `232/232` |
| 4 | les applications, contrat 06 | `$PY tests/apps/scenarios6.py --noyau build/os/IRCHYS.IMX --apps build/os` | 54 s | `199/199` |
| 5 | la 3D sur le Mac, contrat 07 | `$PY tests/3d/test_mac.py` | moins de 1 s | 0 échec (17 vérifications) |
| 6 | la 3D et la Lune dans l'émulateur | `$PY tests/3d/scenarios3d.py --noyau build/os/IRCHYS.IMX --apps build/os` | 8 min 30 s | `327/327` |

Les suites 3, 4 et 6 acceptent des noms de scénarios en fin de ligne (filtre par début de nom) : `… scenarios.py --noyau build/os/IRCHYS.IMX S21` ne lance que les scénarios dont le nom commence par `S21`. `--liste` les affiche. Dans la suite 6, S78 prend à lui seul environ 200 s.

D'autres vérifications existent, moins utiles au jour le jour : `tests/noyau/scenarios.py` (5 s, anciens scénarios du noyau), `outils/test_as.py`, `test_div.py`, `test_isa12.py`, `alea.py`, `perf.py`, et `outils/test_auto.py` (environ 10 minutes).

## 5. Écrire un programme

Un programme Irchystem est un fichier C qui inclut `irx.h`. Il a deux limites : 8192 mots de code, et 8192 mots pour les variables et la pile. Les programmes **se rendent la main** à chaque appel de `evenement()` : un programme qui ne l'appelle jamais bloque tous les autres.

Les points à retenir (le détail est dans les rapports 05 et 07) :

- `fenetre(titre, largeur, hauteur)` donne un numéro de fenêtre, ou `-1`. La taille est celle de la zone utile.
- **Rien n'apparaît avant `montrer(f)`.** On dessine, puis on montre.
- `evenement(f, &e)` attend un événement et rend son type : `FERMER`, `IMAGE`, `BOUGE`, `APPUI`, `LACHE`, `TOUCHE`, `ACTIVE`, `INACTIVE`. `e.x` et `e.y` sont dans la zone utile, mais le pointeur peut en sortir.
- `images(f, 1)` demande un événement `IMAGE` par image (60 par seconde).
- Couleurs : `NOIR`, `BLANC`, `GRIS`, `FOND`, `TRANSPARENT`, et `rvb(r, v, b)`.

### Un rectangle qui suit la souris : `apps/exemples/suivre.c`

```c
#include "irx.h"
enum { L = 300, H = 200, T = 24 };

int main(void) {
    struct evt e;
    int f, mx, my;
    f = fenetre("Suivre", L, H);
    if (f < 0) return 1;
    images(f, 1);
    mx = L / 2;  my = H / 2;
    for (;;) {
        if (evenement(f, &e) == FERMER) break;
        if (e.type == BOUGE) { mx = e.x;  my = e.y; }
        if (e.type != IMAGE) continue;
        /* (le vrai fichier garde ici le carré à l'intérieur de la zone) */
        effacer(f, BLANC);
        texte(f, 8, 8, "Bouge la souris", NOIR, TRANSPARENT);
        rect(f, mx - T / 2, my - T / 2, T, T, rvb(220, 30, 30));
        montrer(f);
    }
    fermer_fenetre(f);
    return 0;
}
```

Une fenêtre de 300 × 200, un texte, un carré rouge de 24 pixels qui suit le pointeur. La ligne « Fermer » du menu de la fenêtre (son bouton est en haut à gauche) envoie `FERMER` : le programme ferme sa fenêtre et sort.

### Un cube qui tourne : `apps/exemples/cube3d.c`

```c
#include "irx.h"
#include "trois_d.h"

int cube_s[24] = { -100,-100,-100,  100,-100,-100,  100,100,-100,  -100,100,-100,
                   -100,-100, 100,  100,-100, 100,  100,100, 100,  -100,100, 100 };
int cube_a[24] = { 0,1, 1,2, 2,3, 3,0,   4,5, 5,6, 6,7, 7,4,   0,4, 1,5, 2,6, 3,7 };
struct objet cube = { 8, cube_s, 12, cube_a, BLANC };   /* 8 sommets, 12 arêtes */

int main(void) {
    struct evt e;  struct camera cam;  int m[9], f, a;
    f = fenetre("Cube", 300, 300);
    if (f < 0) return 1;
    images(f, 1);
    cam.x = 0; cam.y = 0; cam.z = -600;  cam.cap = 0; cam.site = 0;
    cam.focale = 400;  cam.cx = 150; cam.cy = 150;
    a = 0;
    for (;;) {
        if (evenement(f, &e) == FERMER) break;
        if (e.type != IMAGE) continue;
        a++;                                 /* 256 pas = un tour */
        effacer(f, NOIR);
        voir(f, &cam);                       /* à refaire à chaque image */
        tourner(m, a, 2 * a, 0);
        dessiner(f, &cube, m, 0, 0, 0, &cam);
        montrer(f);
    }
    fermer_fenetre(f);
    return 0;
}
```

Les arêtes sont rangées en chemins (`0-1, 1-2, 2-3, 3-0`…) : la carte trace deux arêtes par commande. Un objet a au plus 256 sommets (au-delà, `dessiner` rend `-1`).

### Les compiler et les voir

```
sh apps/exemples/faire.sh
```

Le script compile les deux fichiers avec `build/cc.mac` et `build/as.mac`, **exactement comme `os/faire.sh` le fait pour `apps/*.c`** :

```
cc -t 0xC000 -d 0xA000 -s irx0.s -I lib -I apps -o X.s X.c
as -s -I lib X.s X.IRX
```

Il fabrique `build/exemples/` (`SUIVRE.IRX`, `CUBE3D.IRX`, un `DEMARRE.TXT` qui les lance) et `build/exemples/exemples.img`, une image de carte SD faite avec le vrai noyau `build/os/IRCHYS.IMX`. Rien dans `apps/` ni dans `build/os/` ne change. Pour les voir dans une vraie fenêtre, utilise la commande du §3 avec `--sd build/exemples/exemples.img`.

**Comment je les ai vérifiés** (22/12/2026) :

1. Compilation avec le vrai `cc` : `SUIVRE.IRX` fait 242 mots, `CUBE3D.IRX` 862 mots.
2. Lancement dans l'émulateur avec le vrai noyau, piloté par `apps/exemples/essai.txt` (9,8 s émulées) : le pointeur est amené sur la barre de titre de Suivre, la fenêtre est glissée, le pointeur la parcourt, puis un clic sur le bouton du menu ouvre le menu de la fenêtre, et un clic sur « Fermer » la ferme. Des captures sont prises à chaque étape.
3. `apps/exemples/verifier.py` relit ces captures. Il vérifie : le carré rouge fait 24 × 24 et est centré sur le pointeur à 1 pixel près, en deux endroits ; le texte est là ; le cube est en noir et blanc, et change entre deux captures ; le menu de la fenêtre s'ouvre sous son bouton avec ses deux lignes ; après la fermeture, l'emplacement de Suivre et de son menu est redevenu le fond du bureau et le cube tourne toujours. 11 vérifications, `ECHECS : 0`.

Pour le refaire : `sh apps/exemples/faire.sh`, puis

```
$PY /Users/shikosu/Documents/IM-1-irchystem/outils/im1fenetre.py build/os/IRCHYS.IMX --sd build/exemples/exemples.img \
    --etape 10 --timing nouveau --script apps/exemples/essai.txt --vitesse 0
$PY apps/exemples/verifier.py
```

Pour qu'un programme tourne au démarrage de la vraie carte, mets son `.c` dans `apps/` et une ligne dans `os/demarre.txt`. Ça change la carte SD : fais-le exprès.

## 6. Où en est le projet

État du 22/12/2026 (détail : `rapports/00_plan.md` §6 bis). Date visée : avant le 4 janvier 2027.

| Étape | État |
|---|---|
| 0, 2 | faites |
| 1 souris | **marche sur la carte** (`SOURIS.IMX` lancé depuis la microSD). Il reste quelques points de la fiche d'essai, et le port série de la carte CPU ne répond plus |
| 3 compilateur sur l'IM-1 | fait dans l'émulateur : `CC.IMX` se recompile à l'identique. **À essayer sur la carte** |
| 4 processeur et lignes | `LINE_V` fait en émulateur et en Verilog, bitstreams et fiche d'essai prêts. Nouveau cœur (caches, ISA v1.2) fait en Verilog, 30 bancs sur 30 ; suite complète, synthèse finale et fiche d'essai en cours |
| 5 noyau et fenêtres | fait dans l'émulateur (contrat v0.6 : `SWAP` sans attendre le blanking) |
| 6 applications | fait dans l'émulateur (Terminal, Horloge, Vague, Bureaux, `cc` sur la carte). En cours : démarrage automatique depuis le moniteur |
| 7 3D et Lune | fait dans l'émulateur. Avec la v0.6, Lune et Vague tournent ensemble à 44,4 images par seconde (30 avant) |

**Ce qui reste :**

- Tout essayer sur les cartes. Le vrai risque est une panne visible seulement là, comme le parasite sur `RST_N` du 21 décembre. L'émulateur ne le montre pas.
- Finir le nouveau cœur (synthèse, fiche d'essai) et le brancher.
- La carte graphique est refaite dans `~/Documents/IM-1-gfx`. Seul `os/gpu.c` lui parle : l'OS s'y adaptera quand son rapport de fin sera là. Les codes qu'elle réserve sont déjà évités.
- Si le temps manque, on coupe dans cet ordre : Lune, Bureaux, H3.
