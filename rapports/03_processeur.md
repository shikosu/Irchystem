# Irchystem — Rapport 03 : processeur plus rapide et programmes en SDRAM (carte CPU)

> Contrat de l'étape 4 pour la carte CPU : H4 (nouveau cœur) et H2 (exécuter depuis la SDRAM). Le Verilog, les bancs et l'émulateur le suivent tous.
> Statut : **v1.0 — 21/12/2026**. Nouveau cœur validé par Téo ; cœurs et threads (§5) : idée à trancher après les mesures.

---

## 1. Ce qui change pour un programme

**Rien dans les résultats** : mêmes instructions, mêmes drapeaux, mêmes registres. Seules les durées changent.

| Instruction | Aujourd'hui | Nouveau cœur |
|---|---|---|
| ALU, `ADDI`, `LLI`, `LUI`, `MUL`, `MULH`, `MULHU` | 3 | **1** |
| `Bcc`, `JAL`, `JALR`, pris ou non | 3 | **1** (2 pour un saut pris si le timing l'impose) |
| `SW` en RAM | 3 | **1** |
| `LW` en RAM | 5 | **3** |
| Division (diviseur nul) | 20 (3) | **18** (1) |
| `LW` et `SW` en SDRAM ou vers une autre carte | 3 ou 5 + attente | 1 ou 3 + la même attente |

⚠️ **Code qui se modifie** : une instruction écrite par un `SW` n'est sûre qu'à partir de la **3e** instruction qui suit ce `SW`.

⚠️ **Attentes comptées en instructions** : une boucle d'attente sans `TIMER_MS` dure 3 fois moins longtemps. À chercher dans le moniteur et les programmes avant la mise en route.

---

## 2. Le nouveau cœur (H4)

Pendant qu'une instruction s'exécute, la mémoire lit déjà la suivante.

- `i_addr` est calculé dans le cycle d'exécution : `PC + 1`, ou la cible du saut. L'instruction sort de la mémoire au cycle suivant et s'exécute aussitôt.
- `LW` garde l'adresse dans un registre (`d_addr`), comme aujourd'hui : exécution, lecture, rangement. La suivante attend.
- `SW` pose adresse et donnée, puis la suivante s'exécute pendant l'écriture. Si la mémoire est lente (`d_ready = 0`), la suivante attend.
- **Interface de `im1r_cpu` inchangée** côté données : `d_we` et `d_re` valent 1 pendant **un cycle par accès**, `d_addr` et `d_wdata` restent stables tant que `d_ready = 0`.
- Deux `SW` de suite donnent `d_we = 1` pendant deux cycles de suite, ce qui n'arrivait jamais avant : chaque périphérique doit compter **deux** écritures. À vérifier un par un (ponts vers les deux autres cartes, SDRAM, UART, carte SD, son).
- **Noms** : le nouveau module s'appelle `im1r_cpu_rapide`, dans `im1_ref.v`. Mêmes ports que `im1r_cpu`, plus une entrée `i_ready` : au cycle qui suit `i_addr`, `i_ready = 1` dit que `i_data` est l'instruction demandée ; à 0, le cœur attend et garde `i_addr` stable. Avec de la RAM seule, `i_ready` vaut toujours 1.
- `im1r_core` et `im1r_top` choisissent le cœur par le paramètre `CPU_RAPIDE` (1 = nouveau, 0 = ancien). L'ancien module `im1r_cpu` n'est pas modifié : on peut revenir en arrière sur la carte. Le cache n'existe qu'avec `CPU_RAPIDE = 1`.
- **Durée d'un programme** : le compte part du reset et va jusqu'à `halted = 1`. Un programme réduit à `HALT` dure **2 cycles** (3 avec l'ancien cœur). Mesuré le 21/12/2026 par `tb_cpu_rapide.v` sur le premier jet du cœur : toutes les durées du §1, sauts pris en 1 cycle, et une ligne de cache absente en 10 cycles environ.

---

## 3. Exécuter depuis la SDRAM (H2)

| Point | Règle |
|---|---|
| Où | `PC` dans `0xC000`–`0xDFFF`, banque `BANK1`. Ailleurs, rien ne change |
| Cache | 2 048 mots (2 BSRAM), 256 lignes de 8 mots, une seule place possible par adresse |
| Étiquette | adresse **réelle** en SDRAM (banque comprise) : changer `BANK1` ne vide pas le cache |
| Trouvé | aucun cycle de plus |
| Absent | la ligne entière est lue, puis le programme repart. La puce rend 32 bits par lecture : en lisant 4 fois de suite dans la même page, viser 12 cycles au plus pour 8 mots |
| Écriture en SDRAM | la ligne concernée est oubliée : charger un programme ne demande aucune précaution |
| `BANK1` | à changer seulement depuis du code en RAM ou en ROM |

**BSRAM** : la carte CPU en utilise 44 sur 46. Avec `CPU_VIDEO = 0`, elle en utilise 40 : l'image ne sort alors que par la carte graphique, comme aujourd'hui sur ton bureau. C'est ce réglage qu'Irchystem prendra.

**Ensuite, si la mesure le justifie** : le même cache pour les données (1 BSRAM). Les données des applications seront en SDRAM (`0xA000`), où un `LW` coûte environ 10 cycles contre 3.

---

## 4. Vérifications

1. Programmes aléatoires comparés à un modèle du jeu d'instructions écrit à part, `d_ready` tombant au hasard, avec les durées du §1.
2. Deux écritures de suite vers chaque périphérique.
3. Cache : mêmes programmes aléatoires en SDRAM, sauts entre deux adresses qui se disputent la même ligne, changement de `BANK1`, écriture dans une ligne présente, rafraîchissement de la SDRAM pendant une lecture.
4. Suite complète d'IM-1 avec le nouveau cœur ; les bancs qui comptent les cycles prennent les durées du §1.
5. Synthèse : au moins **29 MHz** possibles pour 25,2 demandés, BSRAM ≤ 44.
6. Émulateur : mêmes durées, réglables, pour mesurer avant d'aller sur la carte.

---

## 5. Plus tard : threads ou deuxième cœur ? [IDÉE]

| | 2 threads matériels | 2e cœur |
|---|---|---|
| Principe | deux programmes se partagent le cœur ; quand l'un attend une mémoire, l'autre avance | deux programmes tournent vraiment en même temps |
| Coût | un 2e jeu de registres, aucune BSRAM | presque un CPU de plus, et surtout **sa propre mémoire** |
| Obstacle | ne gagne que les cycles d'attente | les deux ports de la RAM sont déjà pris à chaque cycle par le 1er cœur ; il reste 2 à 4 BSRAM après les caches |
| Gain | au mieux les cycles d'attente : environ 20 % sur `cube.asm`, 50 % sur `gfx_2d.asm` (calculé, avant les caches) | jusqu'à × 2, seulement si le calcul se coupe en deux |
| Logiciel | verrous sur tout ce qui est partagé (carte graphique, carte SD, mémoire) | pareil, plus l'échange de données entre les deux mémoires |

**Recommandation** : d'abord le nouveau cœur et le cache, puis mesurer sur le bureau et la 3D.
- S'il reste plus de 25 % d'attente, les threads valent le coup : peu de circuit, et un pointeur de souris fluide même quand une application calcule.
- Si c'est le calcul 3D qui manque, un petit 2e cœur de calcul, avec sa mémoire à lui, est plus intéressant.

Pour garder les deux portes ouvertes sans rien construire maintenant, `PC`, registres et drapeaux restent groupés dans le nouveau cœur.
