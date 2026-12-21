# Irchystem — Rapport 06 : les applications (Terminal, Horloge, Vague, Bureaux) et le démarrage

> Contrat de l'étape 6. Statut : **v0.1 — 22/12/2026, écrit pendant la nuit, à valider par Téo** (choix au §8).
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
| 33 | `void envoyer(int f, int n)` | met la fenêtre *f* (de n'importe quel programme) sur le bureau *n* |

**Quatre bureaux** : une fenêtre appartient à un bureau. Elle naît sur le bureau affiché. On ne voit et ne touche que les fenêtres du bureau affiché.

## 2. `outil()` : `cc` et `as` depuis Irchystem

`CC.IMX` occupe toute la RAM (`0x1000`-`0x7BFF`) : le noyau se met de côté le temps qu'il tourne.

1. Le noyau recopie `0x1000`-`0x7BFF` dans ses banques 32-35, puis saute à un **relais** rangé dans la banque 36. Le relais s'exécute **en SDRAM** (par `BANK1`, H2).
2. Le relais efface l'écran texte (`0x8000`), écrit la ligne dans la ligne du moniteur (`0x0F10`, comme « run cc.imx vague.c »), charge `CC.IMX` en `0x1000` par l'API `0x15` (op. 1 et 3), puis l'appelle.
3. `crt0` rend `BANK1` telle qu'il l'a reçue : le retour revient dans le relais. Le relais relit l'écran texte (ce que `cc` a écrit), remet la RAM du noyau, et revient dans `outil()`.

Pendant ce temps, l'écran garde la dernière image et la souris ne bouge pas. Compter 12 s pour compiler `cc.c` lui-même ; un programme de 100 lignes, environ 1 s.

## 3. Terminal

- **Zone utile** de 600 × 340, dessinée comme `terminal()` de `bureau.py` : fond `BLANC`, marge grise de 10 px avec un trait noir, texte noir 8 × 16 à partir de x = 15.
- Invite `irchystem> `. Curseur : un pavé noir de 8 × 15. Quand l'écran est plein, tout remonte d'une ligne (`copie()`, puis la dernière ligne effacée).
- **Édition** : caractères Latin-1, ← efface, Entrée valide, ↑ et ↓ rappellent les 8 lignes d'avant.

| Commande | Effet |
|---|---|
| `ls` | les fichiers, nom et taille, comme la maquette |
| `cat NOM` | affiche un fichier texte |
| `rm NOM` | supprime |
| `cc NOM.C`, `as NOM.S` | `outil()` ; affiche ce que l'outil a écrit |
| `NOM` ou `NOM &` | lance `NOM.IRX` (les deux font pareil : le Terminal n'attend pas) |
| `heure` / `heure HH:MM` | affiche, ou règle l'horloge |
| `efface`, `aide` | |

## 4. Horloge

Zone utile de 170 × 170, dessinée comme `horloge()` de `bureau.py` : 12 traits bleus, aiguilles noires, plus une trotteuse rouge. Elle se redessine quand la seconde change (`images(f, 1)`, puis rien tant que `heure()` donne la même seconde).

## 5. Vague

- Zone utile de 520 × 520 ; grille de 28 × 22 sommets, z = A·sin(…) qui ondule, vue penchée comme `vague()` de `bureau.py`.
- **Par la carte** : `matrice()`, `sommet()` et `lignes()` (`LINE_V`). Les sinus viennent d'une table de 256 valeurs, en entiers.
- But : **30 images/s** en 1280 × 720 (rapport 00 §4 : ≈ 13 ms de carte par image).

## 6. Bureaux

Zone utile de 200 × 118, comme `bureaux()` de `bureau.py` : quatre carrés, les fenêtres de chaque bureau en petits rectangles blancs bordés de noir, le bureau affiché en `GRIS` et les autres en `SOMBRE`.
- Clic dans un carré : `aller_bureau()`.
- Glisser un petit rectangle dans un autre carré : `envoyer()`.
- Elle se redessine deux fois par seconde.

## 7. Démarrage automatique

Le moniteur est en ROM dans le bitstream de la carte CPU, qu'on refait de toute façon pour le nouveau cœur.

- Au reset, le moniteur lance `IRCHYS.IMX` s'il est sur la carte SD, **sauf** si Échap est tenue ou si un octet arrive sur l'UART dans la première seconde (pour garder la main avec `im1send.py`).
- `DEMARRE.TXT` de la maquette : `Bureaux=BUREAUX.IRX`, `Horloge=HORLOGE.IRX`, `Terminal=TERMINAL.IRX`, `Vague=VAGUE.IRX`.
- Ce changement touche le moniteur d'IM-1 (`mk_monitor_uart.py` ou l'extension `0x9000`) : il passe par la suite complète d'IM-1 avant d'aller sur la carte.

## 8. Choix faits sans Téo (à valider)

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
