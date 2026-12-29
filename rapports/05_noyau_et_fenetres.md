# Irchystem — Rapport 05 : noyau, fenêtres, événements, chargement des programmes

> Contrat de l'étape 5. Statut : **v0.9 — 23/12/2026 ; choix C1-C7 validés par Téo le 22/12 ; le §10 (v2) est codé (§14), essayé dans l'émulateur sur les quatre cartes** (§13 : C2 et C3 changés par lui, les autres gardés). v0.2 : file d'événements refaite (§8) et points flous tranchés (§7 bis, §8, §9), d'après les bancs écrits sans lire le noyau. v0.3 : six derniers points (titre coupé, arrêt forcé, deux boutons, AltGr, menu de 16 lignes). v0.4 : `TRANSPARENT` = 0xF81F remplace `papier` = −1, qui se confondait avec `BLANC`. v0.5 : souris relue entre deux programmes, appui placé avant le déplacement (§8). v0.6 : `SWAP` avec p0 = 0, calcul et dessin en même temps (§7, §14). v0.7 : menu de la fenêtre et `.IRX` de la carte dans le menu du fond (C2 et C3 changés par Téo, §7 bis). v0.8 : la carte graphique v2 (rapport 18 d'IM-1-gfx) : `carte()` bit 1, texte par `GLYPH` (§10). v0.9 (choix de Téo du 23/12) : un cadre ne suit le pointeur qu'après 3 px de glissement (§1, §14).
> Fini quand : **on déplace, empile et ferme des fenêtres à la souris**, et deux programmes tournent en même temps dans leurs fenêtres.

---

## 1. Ce que l'on voit

L'écran de la [maquette](../maquettes/bureau_1280x720.png), au pixel près pour les cadres : fond bleu, fenêtres grises, pointeur noir et blanc.

- Clic n'importe où dans une fenêtre : elle passe **devant** et reçoit le clavier.
- Bouton gauche tenu sur la **barre de titre** : la fenêtre suit la souris. Elle ne sort pas de l'écran : au moins 32 pixels de barre restent visibles. Elle ne part qu'une fois le pointeur à **3 px** ou plus de l'appui, en x ou en y (v0.9) ; ensuite, elle suit le pointeur au pixel près.
- Clic sur le **bouton du menu** (le petit bouton à gauche du titre) : un petit menu s'ouvre, « Mettre en arrière » et « Fermer » (§7 bis). « Fermer » envoie `FERMER` au programme.
- Clic droit sur le **fond** : un menu « Programmes » avec les lignes de `DEMARRE.TXT` (§9), plus « Quitter Irchystem ».
- Les coins de redimensionnement sont dessinés, mais **pas encore actifs** (v1 : taille fixe).

## 2. Le matériel visé

| Carte | Version |
|---|---|
| CPU | nouveau cœur (rapport 03) : `CPU_RAPIDE = 1`, ISA v1.2, caches, `CPU_VIDEO = 0` |
| E/S | souris et touches (rapport 01) |
| Graphique | carte de l'étape 10 (rapport 16), 1280 × 720 ×1. `LINE_V` (rapport 04) si `GFX_STAT[12]` = 1. **La carte est en refonte** (rapport 17 d'IM-1-gfx) : tout ce qui parle à la carte passe par `gpu.c` (§10), seul fichier à changer pour la nouvelle |

Le noyau marche aussi sur l'**ancien cœur** compilé avec `cc -a`. Il est alors plus lent et les programmes ne peuvent pas s'exécuter en SDRAM (pas de H2) : c'est seulement pour essayer.

---

## 3. Mémoire du processeur

```
0x0000-0x0FFF  moniteur (ROM), ses variables en 0x0F00
0x1000-0x103F  départ du noyau (crt0 du noyau)
0x1040-0x10FF  TABLE DES FONCTIONS du noyau : 192 adresses, ordre fixé au §6 (on ajoute à la fin, on ne déplace jamais)
0x1100-0x7BFF  noyau : code, police, tables, fenêtres, tâches, pile du noyau
0x7C00-0x7FFF  tampons du moniteur (fichiers) : on n'y touche pas
0x8000-0x9FFF  écran texte et ROM d'extension (inchangés)
0xA000-0xBFFF  BANK0 = données du programme courant : variables, tas, pile (qui descend depuis 0xBFFF)
0xC000-0xDFFF  BANK1 = code du programme courant (exécuté en SDRAM grâce à H2), constantes, image des données
0xE000-0xEFFF  fenêtre sur la mémoire de la carte graphique
0xF000-0xF0FF  E/S
```

**Banques de SDRAM** (8 192 mots chacune, 512 en tout) :

| Banques | Pour |
|---|---|
| 0-1 | celles du moniteur au départ ; rendues telles quelles en quittant |
| 2-31 | `cc` (2-7) et `as` (8 et suivantes), plus tard lancés depuis Irchystem |
| 32-63 | le noyau : `outil()` 32-40, arguments et dossiers 41 (et, depuis le mot 2048, les lignes de `DEMARRE.TXT` du menu du fond, [rapport 33](33_menus_par_dossier.md)), sorties 42, entrées 43, police 44, clusters libres 45, files d'événements 46 ([rapport 29](29_files_en_sdram.md)), presse-papiers 47 ([rapport 30](30_presse_taille_reglages.md)) ; 48-63 libres |
| 64 + 16 k … 79 + 16 k | le programme de la place *k* (k = 0 à 15) : **code = 64 + 16 k**, **données = 65 + 16 k**, 14 banques en plus à sa demande (`banque()`) |
| 320-503 | libres |
| 504-507 | image 4 bits de la carte CPU (rapport 12), réservées |

## 4. Mémoire de la carte graphique (4 194 304 mots)

| A16 | Taille | Contenu |
|---|---|---|
| `0x000000` | 921 600 | écran A (1280 × 720) |
| `0x0E1000` | 921 600 | écran B (double tampon) |
| `0x1C2000` | 32 768 par police | polices coloriées (128 × 256), créées quand une couleur sert la 1re fois, 8 au plus |
| ensuite | | pointeur, puis les surfaces des fenêtres (distribution simple, rendues à la fermeture), jusqu'à `0x3F0000` |
| `0x3F0000` | 65 536 | réservé : le noyau n'y met pas de fenêtre (`BLOC1` de `os/gpu.c`, depuis l'étape 5) |

Une largeur de surface est toujours **paire** (arrondie au-dessus).

---

## 5. Les tâches

- **Une place par programme** (16 au plus), plus la tâche du noyau. Coopératif, **sans interruption** : un programme garde la main jusqu'à ce qu'il appelle `evenement()`.
- Changer de tâche = sauver R4, R5, R6 (pile) et R7 dans la place, changer `BANK0`/`BANK1`, recharger ceux de l'autre tâche, `RET`. C'est un appel de fonction : R1-R3 n'ont pas à être gardés. Le contexte est rangé en RAM du noyau, jamais dans une banque.
- Un programme qui ne rend jamais la main fige l'écran. On ne peut rien y faire sans interruptions ; le noyau écrit son nom sur l'UART s'il dépasse **100 ms** sans rendre la main.
- Le noyau ne garde **jamais un pointeur** vers la mémoire d'un programme (elle change avec la banque). Il **recopie** ce qu'il garde : titre, texte du menu.

### Tour de la boucle du noyau (une image)

1. Lire la souris (`SOU_X`, `SOU_Y`, `SOU_ETAT`) et le clavier (`KBD_STATUS`/`KBD_DATA`), ranger les événements (§8).
2. Donner la main, à tour de rôle, à chaque tâche qui a un événement en attente (ou `IMAGE`, §8). Chacune tourne jusqu'à son prochain `evenement()`.
3. Composer l'écran (§7), puis `SWAP`.
4. Attendre l'image suivante (`GFX_VFRAME` qui change), sauf si le tour a déjà duré plus d'une image.

---

## 6. Ce que les programmes appellent : `irx.h`

Les fonctions du noyau sont appelées par la table en `0x1040` : `irx.h` déclare `struct noyau` (des pointeurs de fonction, dans l'ordre ci-dessous) et `libirx.c` des fonctions d'une ligne (`int fenetre(char *t, int l, int h) { return NOYAU->fenetre(t, l, h); }`). Les numéros sont **définitifs**.

| N° | Fonction | Rôle |
|---|---|---|
| 0 | `int version(void)` | `0x0501` pour ce contrat |
| 1 | `int fenetre(char *titre, int large, int haut)` | crée une fenêtre de cette **zone utile** (sans le cadre), placée par le noyau (§7) ; rend son numéro, ou −1 |
| 2 | `void fermer_fenetre(int f)` | |
| 3 | `void titre(int f, char *s)` | 40 caractères au plus |
| 4 | `void placer(int f, int x, int y)` | coin haut gauche du **cadre** à l'écran |
| 5 | `int evenement(int f, struct evt *e)` | rend le type du prochain événement de la fenêtre *f* (−1 : de n'importe laquelle de mes fenêtres) et le décrit dans `*e` ; **rend la main** tant qu'il n'y en a pas |
| 6 | `void images(int f, int oui)` | 1 : un événement `IMAGE` à chaque image (animations) |
| 7 | `void montrer(int f)` | la zone utile est à recopier à l'écran à la prochaine image |
| 8 | `void effacer(int f, int c)` | toute la zone utile |
| 9 | `void rect(int f, int x, int y, int l, int h, int c)` | coordonnées dans la zone utile ; la carte coupe aux bords |
| 10 | `void ligne(int f, int x0, int y0, int x1, int y1, int c)` | |
| 11 | `void texte(int f, int x, int y, char *s, int encre, int papier)` | caractères 8 × 16 ; `papier` = `TRANSPARENT` (0xF81F, la couleur `CLE` de `bureau.py`) : fond transparent ; toute autre couleur, `BLANC` compris, est opaque |
| 12 | `void copie(int f, int sx, int sy, int l, int h, int x, int y)` | à l'intérieur de la zone utile |
| 13 | `void cible(int f)` | la carte dessine maintenant dans la zone utile de *f* : après, un programme peut envoyer ses propres commandes (`gfx()` de `cc`) |
| 14 | `void place(int n)` | attend *n* places dans la file de la carte |
| 15 | `int ms(void)` | millisecondes (`TIMER_MS`) |
| 16 | `int lancer(char *nom)` | lance un `.IRX` (§9) ; rend la place, ou −1 |
| 17 | `void quitter(int code)` | ferme mes fenêtres, rend mes banques, ne revient pas. Sortir de `main` fait pareil |
| 18 | `int banque(int n)` | numéro de ma *n*-ième banque en plus (n = 0 à 13), à mettre moi-même dans `BANK0` le temps d'un calcul ; −1 si n est trop grand |
| 19 | `int ecran_large(void)`, 20 `int ecran_haut(void)` | 1280 et 720 |
| 21 | `int carte(void)` | ce que sait la carte : bit 0 `LINE_V` ; bit 1 carte v2 (`GFX_CAPS` ≥ 2, §10) ; les autres bits à 0 |
| 22 | `void sommets(int f, int vue_x, int vue_y, int focale)` | `SET_VIEW` pour la zone utile de *f* (le centre de la vue en pixels) |
| 23 | `void matrice(int *m9, int *t3)` | `SET_MATRIX` (rapport 16 §11) |
| 24 | `void sommet(int i, int x, int y, int z, int c)` | `VERTEX` |
| 25 | `void lignes(int i0, int i1, int i2)` | `LINE_V` si la carte le sait ; sinon le noyau trace les deux lignes avec `LINE` à partir des sommets qu'il a projetés lui-même |
| 26 à 61 | | rapports 06, 07, 08, 09, 11, 18 et 26 |
| 62 | `int presse(int op, int pos, int *d, int n)` | presse-papiers (version `0x0F01`, [rapport 30](30_presse_taille_reglages.md), comme les trois suivantes ; déclarées dans `plus.h`) |
| 63 | `void etirable(int f, int lmin, int hmin)` | l'utilisateur peut étirer la fenêtre par son coin bas droit ; `lmin` = 0 : non, comme à la création |
| 64 | `int redimensionner(int f, int large, int haut)` | change la zone utile, qui devient blanche ; 0 : refusé, rien n'a changé |
| 65 | `int reglage(int op, int v)` | lit ou écrit la couleur du fond et la vitesse de la souris |
| 66 | `int temps_place(int p, unsigned *t)` | temps de processeur de la place *p* depuis son lancement, en ms sur 32 bits (`t[0]` fort, `t[1]` faible) ; rend comme `info_place` (version `0x0F02`, [rapport 36](36_images_et_reglages.md) §5) |
| 67 | `int passer_devant(int f)` | ma fenêtre *f* passe devant et prend le clavier, comme par un clic sur son cadre ; 1, ou 0 si elle n'est pas à moi ou pas sur le bureau affiché (version `0x0F03`, [rapport 38](38_debogueur.md) §7) |
| 68 | `int entree_prete(void)` | le nombre de caractères que `lire_parent` rendrait sans attendre ; 0 : il attendrait ; −1 : fin de l'entrée, ou pas de parent |
| 69 | `int repetition(int f, int oui)` | dans ma fenêtre *f*, une touche tenue se répète (1) ou non (0, au départ) : après 0,4 s, puis 30 `TOUCHE` par seconde, une seule en attente ; caractères, flèches, Début, Fin, Page, Suppr, Retour arrière ; ni Entrée, ni Échap, ni F1 à F12, ni un caractère avec Ctrl ou Alt (version `0x0F04`) |

`struct evt { int type, f, x, y, boutons, touche, mods; };`

**Règles**
- Les fonctions 8 à 12 et 22 à 25 dessinent dans la **surface de la fenêtre**, pas à l'écran : rien ne paraît avant `montrer()`.
- Fichiers : les fonctions de `libc.h` (moniteur, API `0x15`). Le moniteur n'ouvre **qu'un fichier lu et un fichier écrit à la fois** : un programme ne doit **pas** appeler `evenement()` avec un fichier ouvert.

## 7. Les fenêtres

**Le cadre** : exactement celui de `fenetre()` dans `maquettes/bureau.py`. Les noms viennent de ce fichier :
- tailles : `BARRE = 22`, `BORD = 5`, cadre = `(l + 2 × BORD + 1) & ~1` × `h + BARRE + BORD` ;
- couleurs : `NOIR`, `GRIS`, `CLAIR`, `SOMBRE` ;
- les quatre coins, le bouton du menu en (8, 5), le titre centré en y = 3 ;
- un trait noir autour de la zone utile, et la zone utile en (`BORD`, `BARRE`).

La fenêtre **active** a son titre en gras (deux copies décalées d'un pixel, comme `gras=True`), les autres en simple.

**Place à la création** : en cascade depuis (40, 40), +24 en x et en y à chaque fenêtre, en revenant à (40, 40) quand le cadre sortirait de l'écran. La cascade suit **toutes les fenêtres créées depuis le départ** : fermer une fenêtre ne fait pas revenir la suivante à sa place.

**Composition, du fond vers l'avant** :
- le noyau tient une liste de **rectangles abîmés** : fenêtre créée, fermée ou déplacée (ancien et nouveau cadre), `montrer()`, titre, pointeur (ancienne et nouvelle place) ;
- pour chacun : fond `FOND`, puis chaque fenêtre qui le coupe, découpée au rectangle (cadre puis zone utile copiée depuis sa surface), puis le pointeur (`BLIT` avec clé, sprite `CURSEUR` de `bureau.py`, pointe en haut à gauche) ;
- **double tampon** : on dessine dans l'écran caché, puis `SWAP` (p0 = 0 depuis la v0.6 : la carte passe aussitôt aux dessins des programmes, et la composition suivante attend que l'échange soit pris, voir §14). Un rectangle abîmé est donc redessiné **deux** images de suite, une fois dans chaque écran.

### 7 bis. Précisions

- **Fenêtre créée** : elle passe devant et devient active. Elle reçoit `ACTIVE`, et l'ancienne active reçoit `INACTIVE`.
- **Clic dans une fenêtre** : avec n'importe quel bouton, la fenêtre passe devant et devient active. Si le clic tombe dans la zone utile, il est **aussi** livré en `APPUI`.
- **Fenêtre fermée** : la fenêtre la plus en avant qui reste devient active.
- **Déplacement par la barre** : au moins 32 px de la barre restent visibles à gauche et à droite. En haut et en bas, la barre reste **entière** à l'écran : y de 0 à 720 − 22.
- **Pointeur** : au centre (640, 360) au départ ; borné à 0-1279 × 0-719.
- **Largeur impaire** : la surface de la zone utile a la largeur paire `(l + 1) & ~1`, comme `bureau.py`. La colonne de bourrage fait partie de la surface et se voit à l'écran : `effacer()` la remplit, et le dessin du programme peut y toucher.
- **Titre trop long** : coupé au dernier caractère entier qui tient entre le bouton du menu et le coin droit (x < largeur du cadre − 13), et écrit à partir de x = 23, juste après le bouton. Sinon il est centré comme dans `bureau.py`.
- **Menu du fond** : un clic droit sur le fond l'ouvre à l'endroit du clic, décalé pour rester à l'écran. Il montre une ligne par programme, avec le nom choisi (`Nom=`) ou à défaut le nom du fichier sans `.IRX`, puis « Quitter Irchystem ». Il n'a pas de titre. Il prend les lignes de `DEMARRE.TXT`, puis (v0.7) les autres `.IRX` de la carte SD, dans l'ordre de `dossier()`, sous leur nom de fichier sans `.IRX` : ceux dont le nom de fichier est déjà dans une ligne de `DEMARRE.TXT` ne sont pas répétés. La carte est relue à **chaque ouverture** du menu : un programme compilé au Terminal y apparaît aussitôt. Si elle ne se lit pas, seules les lignes de `DEMARRE.TXT` restent. **16 lignes de programme** au plus par page : les dossiers de la racine y ont leur ligne, et « Suite... » montre les lignes suivantes ([rapport 33](33_menus_par_dossier.md)). Un clic sur une ligne la lance ; un clic ailleurs ou `Échap` le ferme sans rien faire. Son aspect exact est celui de `fenetres.c`. Les bancs vérifient les lignes et ce qu'elles font, pas les pixels du menu.
- **Menu de la fenêtre** (v0.7) : un appui, avec n'importe quel bouton, sur le bouton du menu fait passer la fenêtre devant et la rend active (comme un clic sur le cadre), puis ouvre son menu, de même aspect que le menu du fond, coin haut gauche juste sous le bouton, décalé pour rester à l'écran. Deux lignes : « Mettre en arrière », puis « Fermer ».
  - On choisit comme dans le menu du fond : un clic sur une ligne, ou appuyer sur le bouton, glisser et lâcher sur une ligne. Lâcher sans bouger (4 px au plus) le laisse ouvert. Un clic ailleurs ou `Échap` le ferme sans rien faire. Pendant qu'il est ouvert, les touches autres qu'Échap vont à la fenêtre active, et aucun événement de souris ne va aux programmes.
  - « Fermer » : le programme reçoit `FERMER`, comme avant la v0.7.
  - « Mettre en arrière » : la fenêtre passe derrière toutes les autres fenêtres affichées. La fenêtre la plus en avant devient active (`ACTIVE`, et `INACTIVE` à l'ancienne) ; si elle est seule, rien ne change.
  - Un seul menu est ouvert à la fois. Pendant qu'un menu est ouvert, **tout appui est pris par lui** : il choisit une ligne ou il ferme le menu, et rien d'autre ne se passe, même sur le bouton du menu d'une fenêtre ou par un clic droit sur le fond. Il faut un second appui pour ouvrir l'autre menu. Un menu se ferme aussi, sans rien choisir, quand on change de bureau ou quand sa fenêtre est fermée par son programme.
  - Place : coin haut gauche en (x du cadre + 8, y du cadre + 18), juste sous le bouton (x 8-21, y 5-17 du cadre), puis décalé pour rester à l'écran comme le menu du fond.

**Ce que coûte une image** : le pointeur seul qui bouge doit tenir dans **2 ms** de la carte (60 images/s sans peine), et une fenêtre de 520 × 520 qui se redessine entière dans **16 ms** de la carte.

## 8. Les événements

| Type | Valeur | Quand | Champs |
|---|---|---|---|
| `FERMER` | 1 | « Fermer » du menu de la fenêtre, « Quitter Irchystem » | `f` |
| `IMAGE` | 2 | une fois par image, si `images(f, 1)` | `f` |
| `BOUGE` | 3 | le pointeur bouge au-dessus de la zone utile, ou bouton tenu après un appui dedans | `x`, `y` dans la zone utile, `boutons` |
| `APPUI` | 4 | bouton appuyé dans la zone utile | `x`, `y`, `boutons` = celui qui vient d'être appuyé (1 gauche, 2 droit, 4 milieu) |
| `LACHE` | 5 | bouton lâché, après un appui dans la zone utile | pareil |
| `TOUCHE` | 6 | touche enfoncée, à la fenêtre active | `touche` : Latin-1, ou code ≥ 0x100 pour les touches spéciales (flèches, F1-F12 : voir plus bas ; Échap = 27, Entrée = 13, Retour arrière = 8) ; `mods` = `TOUCHES[7]` (rapport 01) |
| `ACTIVE` / `INACTIVE` | 7 / 8 | la fenêtre gagne ou perd le clavier | `f` |
| `MOLETTE` | 9 | la molette tourne, pointeur au-dessus de la zone utile (fenêtre active ou non) ; version `0x0C01`, [rapport 13](13_molette.md) | `x`, `y`, `boutons` comme `BOUGE` ; `touche` = les crans, + vers l'avant (on remonte), − vers soi (on descend), jamais 0 ; `mods` = 0 |
| `TAILLE` | 10 | l'utilisateur a étiré la fenêtre, si elle est étirable ; version `0x0F01`, [rapport 30](30_presse_taille_reglages.md) | `x`, `y` = largeur et hauteur demandées pour la zone utile ; les autres à 0 |

**La file d'attente** (une par fenêtre, 32 places ; tous les types comptent) :
- `BOUGE` : s'il y a déjà un `BOUGE` en dernier dans la file, avec les mêmes boutons, il est **remplacé** par le nouveau (nouvelles coordonnées). Sinon il est ajouté, s'il reste au moins 17 places libres ; à défaut, il est jeté.
- `MOLETTE` : s'il y a déjà un `MOLETTE` en dernier dans la file, avec les mêmes boutons, les crans s'**ajoutent** au sien et les coordonnées sont remplacées ; une somme nulle retire l'événement. Sinon, comme `BOUGE` : ajouté s'il reste au moins 17 places libres, jeté à défaut.
- `IMAGE` : **un seul** en attente à la fois. Un programme en retard reçoit un `IMAGE`, pas une rafale.
- `TOUCHE`, `APPUI`, `LACHE`, `FERMER`, `ACTIVE`, `INACTIVE`, `TAILLE` : jamais remplacés. Ils sont ajoutés **tant qu'il reste une place** sur les 32. File pleine : le nouveau est perdu, et le noyau écrit une fois `Irchystem : file pleine (NOM.IRX)` sur l'UART. Avec un programme qui lit ses événements à chaque image, il faut taper 32 touches dans la même image pour en perdre une.

**Le clavier** :
- La disposition est **celle du moniteur**, avec la même table (AZERTY). Depuis `0x0F01`, `AltGr` donne en plus les signes de la rangée des chiffres d'un clavier de PC, que la table du moniteur n'a pas : `~` (2), `#` (3), `{` (4), `[` (5), `|` (6), `` ` `` (7), `\` (8), `^` (9), `@` (0), `]` (touche `)`), `}` (touche `=`) ; `mods` garde le bit 6. Sans eux, on ne pouvait pas taper du C. Pour les autres touches, `AltGr` ne change rien : `touche` est le caractère simple et `mods` a le bit 6 (AltGr+e donne 101, mods = 64).
- Touches spéciales : `0x100` + code HID. Par exemple F1 = `0x13A`, → `0x14F`, ← `0x150`, ↓ `0x151`, ↑ `0x152`. Exceptions : Échap = 27, Entrée = 13, Retour arrière = 8, Tab = 9.
- `mods` est l'octet des modificateurs HID (`TOUCHES[7]`) : bit 0 Ctrl gauche, 1 Maj gauche, 2 Alt, 3 Cmd gauche, 4 Ctrl droit, 5 Maj droite, 6 AltGr, 7 Cmd droit.
- Avec Ctrl ou Alt, `touche` reste le caractère de la touche (Ctrl+a donne 97, mods = 1), et pas un caractère de contrôle.
- Une touche tenue donne **un seul** `TOUCHE`, sauf dans une fenêtre qui a demandé la répétition (fonction 69, version `0x0F04`).

**Les boutons** : `SOU_ETAT[6:4]` (rapport 01) dit si un bouton a été appuyé depuis la dernière lecture, pas combien de fois. Un clic plus court qu'une image n'est donc jamais perdu : il donne `APPUI` puis `LACHE`. Deux clics du **même** bouton dans la même image n'en font qu'un.

**Relevés de la souris** : le noyau lit la place (`SOU_X`, `SOU_Y`, `SOU_Z`) **avant** les boutons (`SOU_ETAT`), depuis le 29/12 : la carte E/S peut recevoir un rapport entre deux lectures, et un appui ne doit jamais être vu après son déplacement. Il relit tout à chaque image **et** chaque fois qu'un programme lui rend la main, pour que les relevés restent rapprochés quand une image dure longtemps. Un appui lu dans le même relevé qu'un déplacement est placé à la position **d'avant** le déplacement, puis le déplacement suit : un glisser rapide d'une barre de titre reste un glisser. Limite connue : la carte E/S ne dit pas si l'appui est venu avant ou après le déplacement. Si le pointeur bouge **puis** qu'on appuie entre deux relevés, l'appui est lui aussi placé à l'ancienne position. Avec des relevés toutes les 16 ms, cela ne se voit pas. Avec un programme qui garde la main 60 ms ou plus (Lune sans `LINE_V`), un clic donné juste après un geste rapide peut tomber à côté. Plusieurs boutons **différents** dans la même image : un `APPUI` par bouton, dans l'ordre gauche, droit, milieu, puis un `LACHE` par bouton relâché, dans le même ordre.

## 9. Lancer un programme

- **Format `.IRX`** : celui des `.IMX` (un mot d'adresse, ici `0xC000`, puis les mots, octet haut d'abord), compilé avec `cc -t 0xC000 -d 0xA000` et le départ `lib/irx0.s` :
  - il recopie les données de leur image vers `0xA000` et met les variables à zéro ;
  - il met la pile en `0xBFFF`, appelle `main`, puis `quitter()` avec le code rendu.
- **Code + constantes + image des données ≤ 8 192 mots** ; **données + pile ≤ 8 192 mots**. Au-delà, `banque()`.
- `lancer("VAGUE.IRX")` : le noyau prend une place libre et lit le fichier par l'API fichiers du moniteur, mot par mot, dans la banque de code de la place (par `BANK1`). Il prépare le contexte (R7 = `0xC000`, R6 = `0xBFFF`, banques), puis la tâche part à son premier tour.
- **Au départ** du noyau : `DEMARRE.TXT`, s'il existe, liste un programme par ligne (`VAGUE.IRX`, ou `Vague=VAGUE.IRX` pour choisir le nom dans le menu). Ils sont lancés dans l'ordre. Le menu du fond reprend la même liste.
- Le noyau se lance depuis le moniteur : `RUN IRCHYS.IMX`. « Quitter Irchystem » envoie `FERMER` à toutes les fenêtres et laisse aux programmes **1 seconde** (60 images, comptées à partir de l'image où part le `FERMER`) pour finir. Ceux qui restent sont arrêtés de force. Puis le noyau rend au moniteur l'état qu'il avait : banques, `GFX_DISP = 0`, `DISP_W` = 640, `DISP_H` = 360, pile, R4, R5.
- Un programme qui garde la main plus de 100 ms (§5) est nommé sur l'UART par son **nom de fichier** : `Irchystem : HOG.IRX a garde la main 151 ms`.

## 10. Le pilote de la carte graphique : `os/gpu.c`

- **Seul `gpu.c` écrit dans `GFX_CMD`** ou dans les registres de la carte (le programme qui appelle `cible()`, puis `gfx()`, est l'exception voulue).

### 10.1 Quelle carte est branchée (v0.8)

Au départ, `gdebut()` lit, dans cet ordre :

| Registre | Attendu | Sinon |
|---|---|---|
| `GFX_ID` (0xF0A0) | 0x6F01 | pas de carte : le noyau s'arrête comme aujourd'hui |
| `GFX_STAT` (0xF0A1) | auto-test fini, SDRAM prête, 720p, pas d'erreur | idem |
| `GFX_STAT[12]` | 1 : `LINE_V` (rapport 04) | 0 : repli 3D en assembleur (§14) |
| `GFX_CAPS` (0xF0B4) | ≥ 2 : carte v2 (rapport 18 d'IM-1-gfx) | 0 : carte de l'étape 9 ou 10 |

`carte()` rend bit 0 = `LINE_V`, bit 1 = v2. Les quatre cartes possibles : étape 9 (0), étape 10 (1), v2 (2), v2 avec `LINE_V` reporté (3).

**Décision de Téo (22/12) : Irchystem vise la v2 avec `LINE_V`** (`carte()` = 3). Le fichier est `gfx_v2_lignev_720.fs`, sha256 `1f13c83e…`, rangé dans `IM-1-irchystem/build/irchystem/`. Il a été essayé sur la carte le 22/12 : le texte, les menus, la 3D et la composition sont justes. Le portage reste hors de git, comme Téo l'a demandé pour tout le travail sur la v2. Deux choix de ce portage, pris par Téo le même jour, sont ceux de la carte essayée :
- le tracé d'une ligne de `LINE_V` attend la fin d'un triangle en cours (`tri_busy = 0`), comme toute commande de la v2 ;
- la carte annonce `LINE_V` par `GFX_STAT[12] = 1`, comme l'étape 10, et `GFX_CAPS` reste à 2. Le noyau ne change donc pas.

Le code 0x1F est `LINE_V` sur cette carte, et un code inconnu sur la v2 telle quelle. Il manque à la liste des codes inconnus de l'ancienne carte du rapport 18 d'IM-1-gfx (0x0A, 0x0B, 0x17, 0x18, 0x19, 0x1C). On le note ici, parce qu'IM-1-gfx est fini et qu'on n'y écrit pas. Le noyau n'envoie 0x1F que si `GFX_STAT[12] = 1`.

Les autres cartes restent reconnues et essayées, par les bancs du §12 dans l'émulateur et sur la carte : l'ancienne avec `LINE_V`, et la v2 sans `LINE_V`, plus lente pour la 3D.

Ce qui ne change pas sur la v2 : `SET_STATE` garde ses bits 6 à 15 à 0 (la v2 donne alors la même image que l'ancienne carte, au bit près) ; la composition (`FILL_RECT`, `BLIT`), `SWAP`, la 3D et le repli 3D. Le noyau n'envoie aucun des nouveaux codes ailleurs qu'au §10.2.

### 10.2 Le texte sur la v2 (v0.8)

Sur la v2, `gtexte()` (le `texte()` des programmes) et `ktexte()` (titres, menus) envoient `SET_TEXT` (5 mots : x, y, encre, papier ; p0 = 1 si le papier est `TRANSPARENT`) puis **un `GLYPH` (1 mot) par caractère**, au lieu d'un `BLIT` de 7 mots.

- `GLYPH` ne dessine un caractère que s'il est **entier** dans la cible, et il ne connaît pas le rectangle de dessin du noyau (`kx0`-`kx1`, `ky0`-`ky1`, §7). Un caractère coupé par le bord de la cible ou par ce rectangle passe donc par l'ancien chemin : `BLIT` depuis une police coloriée. Le pilote renvoie ensuite un `SET_TEXT` avant le `GLYPH` suivant, ou fait autrement s'il envoie moins de mots pour la même image.
- Encre `TRANSPARENT` : ancien chemin pour toute la chaîne (`GLYPH` peindrait le magenta).
- **L'image est la même qu'avec l'ancien chemin, au pixel près**, sur la v2 comme sur l'ancienne carte. La police de la carte (`font_ref.hex`, CP437 8 × 16) et celle du noyau (`lib/police.s`) ont été comparées le 22/12 : les 256 caractères sont identiques, ligne par ligne, bit de gauche = bit de poids fort.
- Sur la v2, les polices coloriées (§4, `0x1C2000`) ne sont plus faites au départ : chacune est faite au premier caractère coupé qui en a besoin. Sur l'ancienne carte, rien ne change (polices 0 et 1 au départ).

### 10.3 Pas encore

- `CALL` (listes en SDRAM) : d'abord mesurer, sur la v2, où passe le temps d'une image (dessin des programmes, composition). Si une liste demande une nouvelle fonction dans `irx.h`, c'est à Téo de décider.
- Textures, mélanges, étiquettes de Z, `VERTEX_TEX` : pour le moteur 3D, plus tard, avec Téo.
- 480p : le noyau refuse toujours une carte qui n'est pas en 720p.

## 11. Les fichiers

```
os/   noyau.c (boucle, tâches), fenetres.c (cadres, composition, menu), entrees.c (souris, clavier, événements),
      gpu.c (pilote), lancer.c (.IRX, DEMARRE.TXT), irx_table.s (table 0x1040), changer.s (changement de tâche),
      crt0_noyau.s, faire.sh (IRCHYS.IMX et les .IRX)
lib/  irx.h, libirx.c, irx0.s
apps/ programmes d'essai de l'étape 5 (au moins : « Carré » qui suit la souris, « Écho » qui écrit les touches, « Compteur » animé par IMAGE)
```

`cc`, `as`, `libc` et `dessin.c` servent tels quels. Le noyau doit aussi se compiler sur le Mac avec `clang` (avec `#ifdef IM1`), pour essayer la logique des fenêtres (rectangles abîmés, ordre, découpage) sans émulateur.

## 12. Vérifications

1. **Sur le Mac** : rectangles abîmés, découpage, ordre des fenêtres, file d'événements, contre un modèle écrit à part.
2. **Dans l'émulateur** (cœur rapide en C, carte graphique de l'étape 10, nouveau cœur avec caches, carte SD en image FAT32 qui contient `IRCHYS.IMX`, `DEMARRE.TXT` et les `.IRX`) :
   - des scénarios souris et clavier joués par script : créer, activer, déplacer, empiler, fermer, menu du fond, deux programmes animés en même temps, un programme qui quitte, « Quitter Irchystem » ;
   - à chaque étape, **l'écran est comparé au pixel près** à une image refaite à part : `gfx_model.py` et les fonctions de `bureau.py`, d'après la liste des fenêtres que le test connaît ;
   - les bancs sont écrits **par quelqu'un qui n'a pas lu le noyau**, d'après ce contrat seulement.
3. **Mesures** dans l'émulateur : temps de la carte par image (pointeur seul, déplacement d'une grande fenêtre, deux programmes animés), mots envoyés par image, taille du noyau.
4. **Sur les cartes** (Téo) : fiche d'essai, à écrire quand l'émulateur passe.
5. **La v2** (v0.8) : toutes les suites tournent sur quatre cartes émulées : étape 10 (aujourd'hui), étape 9 là où elle sert déjà, v2 telle quelle, v2 avec `LINE_V`. Pour un même scénario, **l'écran est le même au pixel près sur toutes**. En plus : `carte()` vaut 0, 1, 2 ou 3 selon la carte ; un titre de n caractères entiers coûte 5 + n mots sur la v2 (7 n avant) ; un caractère coupé par un bord ou par le rectangle de dessin est coupé au même pixel qu'avant ; aucune police coloriée au départ sur la v2 ; encre `TRANSPARENT` comme avant.

## 13. Choix faits sans Téo, validés par lui le 22/12

Téo a changé C2 et C3 (« ok pour C2 et C3, fais le petit menu ») et gardé les autres (« ok pour le reste des choix »). Les arguments pour et contre sont dans [choix_pour_contre.md](choix_pour_contre.md).

| # | Choix | Autre possibilité | Décision de Téo (22/12) |
|---|---|---|---|
| C1 | taille fixe en v1, coins seulement dessinés | redimensionner tout de suite (surface à refaire, plus de code) | gardé |
| C2 | le bouton du menu ferme la fenêtre | un vrai menu OPEN LOOK (Fermer, Arrière, Plein écran) | **changé (v0.7)** : un petit menu « Mettre en arrière », « Fermer » ; pas de « Plein écran », les fenêtres gardent leur taille (C1) |
| C3 | programmes lancés par `DEMARRE.TXT` et le menu du fond | lire la liste des `.IRX` de la carte SD (il faudrait une opération « dossier » du moniteur) | **changé (v0.7)** : le menu ajoute les autres `.IRX` de la carte, lus par `dossier()` |
| C4 | double tampon (2 × 921 600 mots) | un seul écran (moins de mémoire, mais on verrait les fenêtres se dessiner) | gardé |
| C5 | 16 places de programme, 16 banques chacune | | gardé |
| C6 | l'extension `.IRX` | garder `.IMX` (mais `RUN` du moniteur les lancerait par erreur) | gardé |
| C7 | papier transparent = la couleur 0xF81F (magenta, `TRANSPARENT`) | un 7e argument à `texte()`, ou une fonction `texte_transparent()` | gardé |

## 14. Écarts et mesures du noyau v1 (22/12/2026)

Le noyau de `os/` suit la v0.8. Ce qui suit précise ce que le contrat ne disait pas, ou s'en écarte un peu.

**Écarts**
- **`papier` transparent** (v0.4) : c'est `TRANSPARENT` = 0xF81F, pas −1. Sur 16 bits, −1 est `BLANC` : un compteur qui réécrit ses chiffres en `NOIR` sur `BLANC` les aurait superposés sans les effacer. La couleur 0xF81F ne peut donc pas servir de papier opaque ; c'est déjà la clé des `BLIT`.
- **Zone utile neuve** : blanche (`effacer(f, BLANC)` à la création).
- **Le cadre n'a pas de surface** : il est dessiné directement dans l'écran caché, coupé au rectangle abîmé et sans la zone utile, que la copie de la surface recouvre. L'image est la même que celle de `fenetre()` de `bureau.py`, au pixel près.
- **Rectangles abîmés** : deux rectangles dont l'union ne coûte pas plus que les deux (en cases de 16 × 16) n'en font qu'un. Les listes de cette image et de l'image d'avant sont fusionnées avant le dessin : une fenêtre glissée se redessine une fois par image, pas quatre.
- **Relevés de la souris** (v0.5, §8) :
  - le noyau relit la souris et le clavier au début de chaque image, puis après le tour de chaque programme ;
  - dans un relevé, l'ordre est : d'abord la fin d'un appui tenu, lâché puis appuyé de nouveau ; puis les nouveaux appuis, à la position d'avant ; puis le déplacement (`BOUGE`, ou le glisser d'un cadre) ; enfin les lâchers, à la position d'après ;
  - essai avec Lune en jeu et Vague, sur la carte de l'étape 9 : 3 glissers rapides de la barre de Vague sur 3 ont réussi (contre 0 sur 3 avec le noyau d'avant). L'appui et les premiers 150 px arrivent dans le même relevé, puis 150 px par image.
- **Bouton du menu** (v0.7) : le menu de la fenêtre s'ouvre à l'appui, pas au lâcher. **Glisser** : par toute partie du cadre hors de la zone utile et du bouton (barre, bords, coins), avec n'importe quel bouton.
- **Seuil du glisser** (v0.9, choix de Téo du 23/12 ; `SEUIL_GLISSE` de `os/entrees.c`) :
  - le cadre ne part qu'une fois le pointeur à 3 px ou plus de l'appui, en x ou en y, le bouton encore tenu. Il rattrape alors le pointeur d'un coup : le point saisi reste sous le pointeur ;
  - un déplacement lu dans le même relevé que le lâcher du bouton ne le fait pas partir, puisqu'on ne sait pas s'il est venu avant ou après. C'est ce qui décalait la fenêtre de 12 px sur la v2 avec `LINE_V` (rapport 08, §12, phase 3). Un glisser déjà parti reçoit, lui, ce dernier déplacement ;
  - un appui et 3 px ou plus dans le même relevé restent un glisser (le glisser rapide de la v0.5) ; un appui et 2 px, non ;
  - `souris()` rend toujours 0 pour les boutons dès l'appui sur un cadre, avant le seuil comme après ;
  - coût : 34 mots de code et 3 de variables. Bancs : S21b (13 cas, dont un contrôle négatif de chaque règle : seuil à 0, puis condition du bouton enlevée), et des pas de 3 px au plus ajoutés aux 40 suites de `mac_essai.py`. Sans le seuil, 3 des 40 suites échouent ;
  - vérifié sur la carte le 23/12 (livraison 3 du CPU en `vid1`, carte graphique v2 avec `LINE_V`) : les trois points de la fiche OS, §2, sont bons.
- **Menu du fond** :
  - un clic droit sans bouger (4 px au plus) le laisse ouvert ;
  - appuyer, glisser, puis lâcher sur une ligne la choisit aussi ;
  - les touches autres qu'Échap vont à la fenêtre active pendant qu'il est ouvert.
- **Les deux menus** (v0.7) : un seul code dans `fenetres.c` et `entrees.c` (`menu_ouvre`, `menu_ferme`, `menu_choisit`).
  - Le menu qui vient de s'ouvrir par un appui attend le lâcher de n'importe quel bouton, pas seulement de celui qui l'a ouvert.
  - La ligne sous le pointeur est surlignée (fond `SOMBRE`, texte blanc), même à l'ouverture si le menu, décalé pour rester à l'écran, est sous le pointeur.
- **Menu de la fenêtre** (v0.7) :
  - il se ferme aussi sans rien choisir quand sa fenêtre quitte le bureau affiché par `envoyer()` ;
  - « Mettre en arrière » met la fenêtre au début de la liste de `fenetres()`, derrière les fenêtres des autres bureaux aussi ;
  - « seule » veut dire seule sur le bureau affiché : les fenêtres des bureaux cachés ne comptent pas, et dans ce cas l'ordre ne change pas non plus.
- **Menu du fond, lignes de la carte** (v0.7) :
  - un fichier est pris si son nom 8.3 finit par `.IRX`. Sa ligne est ce nom sans `.IRX`, en majuscules comme le rend `dossier()` (« GRAND ») ;
  - la comparaison avec les noms de fichier de `DEMARRE.TXT` ne tient pas compte des majuscules : `vague.irx` = `VAGUE.IRX`. Une ligne de `DEMARRE.TXT` compte même si son fichier n'est pas sur la carte ;
  - la carte est relue à l'ouverture, dans le temps de l'image où arrive l'appui. Il faut le secteur 0 et le secteur de démarrage de la partition, puis un secteur par 16 entrées du dossier (et un de la FAT par cluster du dossier). Ce n'est pas fait si `DEMARRE.TXT` remplit déjà les 16 lignes.
- **Flux de lecture et menu du fond** (v0.7) : `dossier()` lit la carte lui-même (SPI, son propre tampon). Il ne passe pas par l'API du moniteur et ne touche pas à l'état du flux de lecture :
  - cet état est en `0x7E80`-`0x7E86` ;
  - l'op 7 relit son secteur à chaque appel ;
  - chaque commande SD du moniteur reprend `SD_CTRL` elle-même.

  Ouvrir le menu ne casse donc pas un fichier ouvert en lecture. Essai dans l'émulateur : un programme qui enfreint exprès la règle d'`irx.h` lit 20 000 caractères en 200 tours, et le menu est ouvert 8 fois pendant la lecture, avec 3 `.IRX` lus sur la carte à chaque fois. Tout est lu, et la somme de contrôle est la même que sans le menu.

  En revanche, **choisir une ligne** lance le programme par `lancer()`, qui se sert du flux. Témoin, dans le même essai : le programme ne lit plus que 2 048 caractères sur 20 000. La règle d'`irx.h` suffit (« pas d'`evenement()` avec un fichier ouvert ») : le noyau n'ouvre le menu et ne lance qu'entre deux tours.
- **Taille** (v0.7) : le noyau fait 11 287 mots, plus 11 167 mots de variables, soit 320 et 1 de plus qu'avant les menus (lignes de la carte : 117 mots ; menu de la fenêtre et « Mettre en arrière » : environ 150).
- **Texte sur la v2** (v0.8, §10.2) :
  - les caractères entiers dans le rectangle de dessin **se suivent toujours** : la chaîne est sur une ligne et le rectangle est d'un seul tenant. Le pilote envoie donc un seul `SET_TEXT`, avant le premier, puis un `GLYPH` par caractère. Il n'a jamais à renvoyer `SET_TEXT` ;
  - les caractères tout à fait hors du rectangle ne sont pas envoyés. Il reste au plus deux caractères coupés, un à chaque bout, par l'ancien `BLIT`. Si la chaîne ne tient pas en hauteur dans le rectangle (y < `ky0` ou y + 16 > `ky1`), toute la chaîne passe par `BLIT` ;
  - le rectangle de dessin est toujours dans la cible : les rectangles abîmés sont coupés à l'écran, et `gtexte()` prend la cible entière. Un caractère entier dans le rectangle l'est donc aussi dans la cible, et `GLYPH` le dessine ;
  - `gtexte()` (le `texte()` des programmes) passe maintenant par `ktexte()`, sur les deux cartes. Sur l'ancienne carte, les caractères tout à fait hors de la cible ne sont plus envoyés (la carte les coupait déjà) : moins de mots, même image ;
  - polices coloriées à la demande sur la v2 : dans l'essai des captures plus bas, 1 police coloriée au lieu de 3 (32 768 mots écrits par le processeur pour chacune).
- **Retenue de `gcolorie()`** (faute d'avant la v0.8, corrigée le 22/12) :
  - l'adresse d'un caractère dans une police était calculée sur 16 bits sans retenue vers le mot haut. Les polices 1, 3, 5 et 7 commencent à 0xA000 dans leur banque : leurs caractères 0xC0 à 0xFF (é, è, à, É…) étaient écrits 64 K mots trop bas ;
  - pour la police 1 (blanc sur transparent), cela tombait dans les 8 192 derniers mots de l'écran B (0x1C0000-0x1C1FFF, un peu plus de 6 lignes) ; pour les polices 3, 5 et 7, sur les accents de la police d'avant. Le « é » blanc de « Carré » dans une ligne surlignée du menu du fond était donc faux sur l'étape 10 ;
  - dans les captures plus bas, c'est la seule image de l'étape 10 que la v0.8 change : elle donne maintenant le même « é » que `GLYPH` ;
  - `lib/dessin.c` (programmes sans le noyau) avait le même calcul, corrigé de la même façon. Ses polices sont placées où `gsurface()` en est (pas à 0x2000 ou 0xA000 comme dans le noyau) : `gencre()` les met en plus à un multiple de 8 mots. Sinon, les 8 pixels d'une ligne pouvaient sortir de la page de la fenêtre (0xE000-0xEFFF), et les derniers étaient écrits dans les registres du clavier et de la souris (0xF000-0xF005).
- **Taille** (v0.8) : le noyau fait 11 481 mots, plus 11 167 mots de variables, soit 194 et 0 de plus qu'en v0.7. `ktexte` 184 mots au lieu de 50 ; `gset_texte` 32 et `gglyphe` 15 ; `gtexte` 29 au lieu de 49 ; `gdebut` +11 (`GFX_CAPS`) ; `gcolorie` +11 (la retenue) ; titres et menus +11.
- **`DEMARRE.TXT`** :
  - les lignes vides et celles qui commencent par `#` sont sautées, et les espaces au bout des lignes enlevés ;
  - le fichier est lu en entier avant le premier lancement (2 048 caractères au plus) ;
  - un nom de menu fait 24 caractères au plus, un nom de fichier 12.
- **`evenement(f, e)` sur une fenêtre qui n'est pas (ou plus) à l'appelant** : rend `FERMER` tout de suite, au lieu d'attendre pour toujours. Les fonctions de dessin sur une telle fenêtre ne font rien.
- **« file pleine »** : le message est écrit une fois par fenêtre, puis à nouveau seulement après que sa file s'est vidée.
- **`mods` de `TOUCHE`** : l'octet haut de `KBD_DATA`, c'est-à-dire `TOUCHES[7]` au moment de l'appui.
- **`lancer()`** se sert du flux de lecture du moniteur : un programme ne doit pas l'appeler avec un fichier ouvert en lecture. Le nom du fichier est mis en majuscules pour les messages.
- **Banques rendues** : la place redevient libre, et le programme suivant de la place reprend ses banques telles quelles (sans remise à zéro).
- **`cible()` puis `gfx()`** : jusqu'à la fin du tour du programme, le noyau ne suppose plus rien de la cible, de la source ni de la clé de la carte. Il relit `GFX_FREE` avant chacune de ses commandes.
- **Échange des écrans** (§7, double tampon ; v0.6, 22/12/2026) : `SWAP` part avec p0 = **0** (p0 = 1 jusqu'à la v0.5).
  - Le moteur de la carte n'attend plus le blanking. Il passe tout de suite aux commandes de l'image suivante : les dessins des programmes, qui vont dans leurs surfaces.
  - Seule la composition écrit dans l'écran caché. Elle attend donc que l'échange soit pris : `gcache()` relit `DISP_BASE_L`, `DISP_BASE_H` puis `GFX_STAT`. Elle continue quand `DISP_BASE` est l'écran visible et que `GFX_STAT[3]` est à 0.
  - C'est sûr parce que `SWAP` écrit `DISP_BASE` et met `GFX_STAT[3]` à 1 au même cycle, avec p0 = 0 comme avec p0 = 1 (rapport 16 §8.4 ; `gfx_ref.v`, dans IM-1 et IM-1-gfx). `DISP_BASE` est lu en premier : si l'échange y est visible, il était déjà décodé quand `GFX_STAT` est lu.
  - L'image affichée ne change pas. Rien n'est écrit dans l'écran affiché : contrôlé à chaque trame (mesures plus bas).
- **3D** : `sommets()` envoie `SET_VIEW` avec K = 256 et NEAR = 1. Sans `LINE_V` (`carte()` bit 0 à 0), le noyau garde la matrice, la vue et les 256 sommets projetés, avec les calculs exacts du rapport 16 §11.1. Il trace par `LINE` comme `LINE_V` (§29). L'image est la même au pixel près, vérifiée sur la carte de l'étape 9 contre celle de l'étape 10.
  - **Repli en assembleur** (depuis le 22/12/2026) : `sommet()` et `lignes()` sont dans `os/repli3d.s`. Les n° 24 et 25 de la table mènent droit à `gsommet` et `glignes`, sans passer par `n_sommet` et `n_lignes`. `sommet()` envoie toujours `VERTEX`, avec ou sans `LINE_V`.
  - **Sommes de plus de 32 bits** : la somme des trois produits plus 8 192 se calcule sur 34 bits signés, sans repli, comme la carte (`gfx_model`, R24). Le repli en C d'avant la tenait sur 32 bits : il se trompait quand elle dépassait 2^31 en valeur absolue (|x|, |y| ou |z| > 16 384 avec des termes de la matrice au-delà de 1). L'essai le trouve avec la graine 1, sur une matrice tirée au hasard.
  - Pour |x|, |y|, |z| ≤ 16 384, tout tient sur 32 bits et l'assembleur fait le calcul. Au-delà, `gcoord_exact` (`gpu.c`) le fait sur 48 bits.
  - **Division** : si le mot haut du dividende est au moins ze, le quotient dépasse 65 535 et le sommet est hors format, puisque |cx| et |cy| ≤ 32 768. Sinon, 16 pas de décalage et soustraction au lieu de 32.
  - **Vérifié** par `tests/noyau/repli3d.py`, que `scenarios.py` lance aussi. Le noyau tourne dans l'émulateur, et l'essai appelle `gmatrice`, `gvue`, `gsommet`, `glignes` et la division seule. Il compare ce que le noyau retient et les mots envoyés à la carte avec `geo_transformer` et `geo_projeter` de `gfx_model`. Il couvre :
    - 4 000 sommets tirés au hasard : matrices de rotation, quelconques et extrêmes ; x, y, z jusqu'à ±32 768 ;
    - 20 000 cas limites : ze de −32 768 à 3, xs et ys juste dedans et juste dehors des 16 bits, quotient autour de 65 535 ;
    - 6 000 divisions seules ;
    - plus de 1 000 traits ;
    - le compte des places de la file après chaque appel, et aucun mot perdu.

    0 écart avec les graines 1 à 4. Quatre fautes glissées exprès sont trouvées : arrondi, borne de xs, borne de la saturation, compte de la file.
- **Fenêtres** : 20 au plus en tout, numérotées de 0 à 19 (la première place libre). Les surfaces sont prises par blocs de 64 mots à partir de 0x202100, avec une liste des blocs libres (48 morceaux), recollés quand on les rend.

**Mesures** (émulateur : `im1rapide` en timing « nouveau », carte de l'étape 10 ; `tests/noyau/scenarios.py`) :

| Ce qui bouge | Carte par image | Mots par image |
|---|---|---|
| le pointeur seul, sur le fond | 0,024 ms (au plus 0,041) | 44 |
| le pointeur seul, sur une fenêtre | 0,019 ms (au plus 0,022) | 40 |
| « Compteur » animé (240 × 96) | 0,58 ms | 79 |
| deux « Compteur » animés qui se chevauchent | 1,72 ms | 460 |
| « Grand » : 520 × 520 redessinée à chaque image | 7,46 ms (au plus 7,50) | 249 |
| « Grand » glissée en se redessinant | 10,6 ms (au plus 11,0) | 545 |
| première image (les deux écrans effacés) | 28 ms | 1 208 |

Les plafonds du §7 sont tenus : 2 ms pour le pointeur seul, 16 ms pour une fenêtre de 520 × 520.

**Calcul et dessin en même temps** (22/12/2026 ; Lune en jeu et Vague, places de la maquette, carte de l'étape 10). Chronologie relevée dans l'émulateur. Chaque commande de la carte est notée avec son début et sa fin, et le PC du processeur est relevé tous les 500 cycles. Les temps sont en ms depuis un blanking ; les blankings tombent à 16,7, 33,3, 50,0…
- **Avant** (`SWAP` avec p0 = 1) : 30 images par seconde.
  - Carte : composition de l'image N de 0 à 7,6. Puis le `SWAP` arrête le moteur jusqu'au blanking de 16,7.
  - Processeur : il commence l'image N+1 (Vague) dès 0,3. Ses commandes s'entassent derrière la composition et le `SWAP`. Dès 1,8, la file (1 024 mots) est pleine : il attend une place jusqu'à 18,7.
  - Carte : de 16,7 à 26,9, dessin des fenêtres, au rythme du processeur (Vague puis Lune). De 27,0 à 35,1, composition. Le `SWAP` est décodé à 35,1, après le blanking de 33,3 : l'image n'est montrée qu'à 50,0.
  - Une image tous les deux blankings. Par tranche de 16,7 ms : le processeur passe 10,6 ms à attendre une place et 6,0 ms à calculer. La carte reste 6,0 ms arrêtée par le `SWAP`, travaille 7,0 ms et n'a rien à faire pendant 3,7 ms.
  - **Pourquoi on rate la fenêtre** : le `SWAP` p0 = 1 bloque les dessins de l'image suivante jusqu'au blanking. Le dessin des fenêtres (10,2 ms, au rythme du processeur) commence donc au blanking, et la composition (8,1 ms) le suit : 18,3 ms, plus qu'une image.
- **Après** (`SWAP` avec p0 = 0 et la garde de `gcache()`) : 44,4 images par seconde.
  - La carte n'attend plus jamais le blanking. Elle enchaîne le dessin des fenêtres (10,2 ms), la composition (8,1 ms), puis le dessin de l'image suivante.
  - Les `SWAP` sont décodés à 22,9, 47,1, 65,6 et 89,7. Ils sont pris aux blankings de 33,3, 50,0, 66,7 et 100,0 : rien de neuf au blanking de 83,3, car le retard s'est accumulé. Sur 10 s, une image nouvelle sort à 3 blankings sur 4 environ.
  - Le processeur ne passe plus que 6,6 ms par tranche à attendre une place dans la file, et aucune à attendre le blanking ou l'échange.
- **Ce qui reste** : une image coûte toujours 10,2 + 8,1 = 18,3 ms, parce que les deux parties se suivent.
  - Pendant la composition de l'image N, les commandes de l'image N+1 remplissent la file en 0,7 ms environ, puis le processeur attend. Le calcul ne recouvre donc la composition que de 1 024 mots.
  - Pour tenir 60 images par seconde, il faudrait une composition plus courte (8 ms pour ces deux fenêtres) ou une file plus longue (dans la RAM du noyau, ou dans la refonte de la carte).
- **Contrôle de l'image** : à chaque trame, l'écran affiché est relu juste après le blanking, puis juste avant le suivant. Les deux copies sont égales dans toutes les trames :
  - Lune et Vague, carte de l'étape 10 : 120 trames, 88 échanges ;
  - Lune seule, étape 10 : 90 trames, 74 échanges ;
  - Vague seule, étape 10 : 90 trames, 89 échanges ;
  - Lune et Vague, carte de l'étape 9 : 90 trames, 9 échanges.

  Le contrôle est lui-même vérifié : sans la garde et sans l'attente de `GFX_VFRAME`, il trouve une trame où 41 pixels de l'écran affiché changent.
- **Taille** : le noyau fait 10 755 mots, plus 11 156 mots de variables, soit 34 et 1 de plus qu'avant.
- Images par seconde et pas de Lune, avant et après : rapport 07 §7.

**Repli 3D sans `LINE_V` en assembleur** (22/12/2026 ; carte de l'étape 9, places de la maquette). Les cycles sont comptés instruction par instruction dans l'émulateur, sur 4 millions de cycles, pour Lune seule, Vague seule, puis Lune et Vague (environ 960 sommets chaque fois). Les trois donnent les mêmes coûts à 1 % près.

| Par sommet (`sommet()`) | Repli en C | `repli3d.s` |
|---|---|---|
| Divisions (deux, 32 pas chacune → 16 pas) | 2 602 | 239 avec la préparation (`gs_proj`) |
| Produits par la matrice (9 `gmac`) et `gcoord` | 706 | environ 150 |
| Projection hors division (`gproj`) | 203 | (comptée dans `gs_proj`) |
| Envoi de `VERTEX`, tests, rangement (`gsommet`, `gsat`, `n_sommet`) | 206 | environ 150 |
| **Total** | **3 717** | **538** |
| Attente d'une place dans la file (`gplace`), en plus | 64 à 76 | 2 à 160 |

| Par appel de `lignes()` | Repli en C | `repli3d.s` |
|---|---|---|
| `n_lignes`, `glignes`, `gligne` (sans l'attente de `gplace`) | 223 | 142 |
| Par trait `LINE` envoyé (1,9 par appel) | 118 | 74 |

- L'attente de `gplace` augmente avec Vague parce que le processeur va maintenant plus vite que la carte, pendant la composition. Elle prend 16 % du temps du processeur pour Lune et Vague.
- **Processeur par image affichée** (rapport 07 §7) :

  | Ce qui tourne | Repli en C | `repli3d.s` |
  |---|---|---|
  | Lune seule | 63 ms | 7,7 ms |
  | Vague seule | 109 ms | 22,3 ms |
  | Lune et Vague | 172 ms | 35,1 ms |

  Avec `LINE_V` (étape 10) : 2,7, 8,2 et 11,3 ms au lieu de 3,1, 9,3 et 12,8 ms. `sommet()` et `lignes()` y sont aussi plus courts.
- **Essai sans `VERTEX`** à l'étape 9, non retenu : le contrat dit que `sommet()` envoie `VERTEX`.
  - Lune et Vague passent de 23,6 à 24,8 images par seconde, et Vague seule de 38,7 à 41,4.
  - La carte reçoit 5 mots de moins par sommet.
- **Pistes essayées sur le papier, non faites** : une division par l'inverse de ze (calculé une fois par sommet avec `DIVU`, puis Möller-Granlund), ou de Knuth en base 256 avec `DIVU`.
  - L'inverse coûte environ 85 cycles, et chaque division n'en gagne qu'environ 50. Il n'en reste que 15 à 20 cycles par sommet.
- **Taille** : le noyau fait 10 967 mots, plus 11 166 mots de variables (`vsom` remplace `vxs`, `vys`, `vcoul` et `vok` ; `vmt` : 15 mots de plus).

**Texte sur la v2, mesures** (v0.8, 22/12/2026) :
- **Sur le Mac** (`tests/noyau/mac_essai.py`, 40 suites, rejouées dans `gfx_model` sur l'ancienne carte et dans celui de la v2) : 440 chaînes entières dans leur rectangle, 2 382 caractères.

  | | Ancienne carte | v2 |
  |---|---|---|
  | Mots pour ces chaînes (cible et source comprises) | 21 020 | 6 722 |
  | Mots par caractère | 8,82 | 2,82 |
  | Mots sur les 40 suites de fenêtres, en tout | 942 500 | 847 169 |

  Sur la v2, une chaîne coûte 5 + n mots, plus la cible quand elle change. Sur les 40 suites : 29 191 mots de `SET_TEXT` et `GLYPH`, 116 592 de `BLIT` en moins.
- **Dans l'émulateur** (`im1fenetre` d'IM-1-irchystem, carte SD avec Terminal, Écho et Carré) : démarrage, Carré glissé à moitié hors de l'écran à droite, Terminal à moitié hors de l'écran à gauche, « ls » tapé, menu du fond ouvert, une de ses lignes surlignée, menu de la fenêtre de Carré. Mots envoyés à la carte, comptés dans l'émulateur de référence :

  | Code | Étape 10 | v2 |
  |---|---|---|
  | `SET_TARGET`, `SET_SOURCE` (0x01) | 1 805 | 1 540 |
  | `BLIT` (0x05) | 7 252 | 1 631 |
  | `SET_TEXT` (0x0A) | — | 585 |
  | `GLYPH` (0x0B) | — | 803 |
  | les autres (0x02, 0x03, 0x06, 0x07) | 10 496 | 10 496 |
  | **Total** | **19 553** | **15 055** (−23 %) |

  803 caractères entiers : 803 `BLIT` (5 621 mots) et 53 `SET_SOURCE` (265 mots) deviennent 117 `SET_TEXT` et 803 `GLYPH` (1 388 mots). Cela fait 7,33 mots par caractère avant et 1,73 sur la v2, avec 6,9 caractères par chaîne en moyenne.
- **Captures comparées au pixel près**, aux 7 étapes de cet essai : étape 10 (cœur en C et émulateur de référence), v2 sans `LINE_V` (référence), v2 avec `LINE_V` (cœur en C). Les 7 images sont les mêmes sur les quatre. Ce sont : le bureau, deux titres coupés par les bords de l'écran, le Terminal avec du texte, le menu du fond, une ligne surlignée et le menu de la fenêtre. Pour la v2 : le lanceur `build/v2_lignev/im1fenetre_v2.py` d'IM-1-irchystem.

**Taille du noyau** : 8 902 mots de code, constantes et données (`0x1000`-`0x32C5`), plus 10 859 mots de variables (jusqu'à `0x5D31`). La pile a donc `0x5D31`-`0x7BFF`, soit 7 886 mots. Le départ (`crt0_noyau.s`) tient sous `0x1040`.

**Vérifications faites** :
- **Sur le Mac** (`tests/noyau/mac_essai.py`, clang avec `-fsanitize`) : 40 suites au hasard de créations, fermetures, placements, glisser, clics, dessins et pointeur. Après chaque image, l'écran rejoué dans `gfx_model` est égal au pixel près à l'image refaite par `fenetre()` de `bureau.py`. Puis 40 suites de files d'événements, contre un modèle du §8 écrit d'après le contrat.
- **Dans l'émulateur**, avec le vrai moniteur (`tests/noyau/scenarios.py`) :
  - créer, activer, glisser, taper, menu du fond, deux programmes animés, fermer par le bouton, « Quitter Irchystem » ;
  - l'écran est comparé au pixel près à la même référence à 9 étapes du scénario ;
  - la 3D avec et sans `LINE_V`.
- **Les bancs indépendants** (`tests/os/scenarios.py`) passent tous.
- **La v2** (v0.8) : `mac_essai.py` rejoue aussi ses 40 suites de fenêtres et de textes dans le `gfx_model` de la v2 (`outils/gfx_model.py` d'IM-1-gfx) : 40 sur 40 au pixel près. Une faute glissée exprès dans la borne des caractères entiers (`< kx1` au lieu de `<= kx1 - 8`) y fait 5 échecs. Captures de l'émulateur : plus haut.
