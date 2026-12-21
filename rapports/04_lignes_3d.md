# Irchystem — Rapport 04 : lignes entre sommets (carte graphique)

> Contrat de l'étape 4 pour la carte graphique : H3, validé par Téo le 21/12/2026. Statut : **v1.1 — 22/12/2026** (code `0x1F`), Verilog en cours.

---

## 1. Pourquoi

Pour dessiner un triangle, la carte graphique fait déjà tous les calculs 3D : `SET_MATRIX`, `SET_VIEW`, `VERTEX`, `TRI`. Pour une **ligne**, elle ne prend que des positions à l'écran : le CPU doit tourner et projeter chaque sommet lui-même. Une nouvelle commande relie deux sommets déjà calculés par la carte.

Fenêtre « Vague » de la maquette (667 sommets, 1 282 lignes), par image :

| | Aujourd'hui | Avec H3 |
|---|---|---|
| Calcul des sommets | CPU | carte graphique |
| Mots envoyés | 1 282 × 6 = 7 692 | 667 × 5 + environ 641 × 2 ≈ 4 600 |

---

## 2. La commande `LINE_V` (code `0x1F`, 2 mots)

> **v1.1 (22/12/2026) : code `0x1F` au lieu de `0x17`.** La carte graphique est en refonte (rapport 17 d'IM-1-gfx, §5 « Codes et bits réservés ») : `0x0A`-`0x0C` et `0x17`-`0x1E` y sont attribués à d'autres commandes (`0x17` = `CALL`). `0x1F` est le premier code libre. Le rapport 17 ne touche pas à `GFX_STAT` : l'annonce reste le bit 12. `LINE_V` est à reporter sur la nouvelle carte quand elle sera prête (§3).

| Mot | Contenu |
|---|---|
| 1 | `{0x1F, i0}` |
| 2 | `{i1, i2}` |

- Trace la ligne du sommet `i0` au sommet `i1`, de la couleur de `i0`.
- Si `i2` est différent de `i1`, trace **aussi** celle de `i1` à `i2`, de la couleur de `i1`. Deux côtés pour deux mots.
- **Position** : le pixel qui contient le sommet, soit `xs >> 4` et `ys >> 4` (décalage arithmétique, le cache est en S12.4). Ensuite, exactement `LINE` : mêmes pixels, même découpage à la cible.
- **Rejet**, ligne par ligne : si l'un des deux sommets est invalide, derrière la caméra ou hors format, la ligne n'est pas dessinée et `GFX_REJ` compte 1. L'autre ligne de la commande n'est pas touchée.
- Pas de test Z, pas de transparence, pas de tramage : `SET_STATE` est ignoré, comme pour `LINE`.
- `GFX_PIX` compte les pixels écrits, comme `LINE`.

**Annonce : `GFX_STAT[12] = 1`** (masque `0x1000`). Sur une carte plus ancienne, `0x1F` est un code inconnu : il est sauté (`GFX_CERR` + 1), puis le 2e mot `{i1, i2}` est lu comme une commande, ce qui peut déclencher n'importe quoi. Un programme qui envoie `LINE_V` doit donc lire la carte avant.

- **Le choix** : le bit 12 de `GFX_STAT` (`0xF0A1`) vaut 1 si la carte connaît `LINE_V`, 0 sinon. Dans `gfx/gfx_ref.v` (ligne 690), `gfx_stat = {4'd0, late_flag, lost_flag, st_err, …}` : seuls les bits 15 à 12 lisent 0 aujourd'hui. Une carte plus ancienne répond donc « non » toute seule, sans que personne n'ait rien à changer.
- **Le bit 11 est déjà pris** : c'est `late_flag` (« une ligne d'image est arrivée en retard », collant jusqu'à une écriture de `GFX_DISP`, rapport 16). `LINE_V` n'y touche pas ; l'émulateur ne le met jamais à 1. Une première version de ce paragraphe proposait le bit 11 : c'était faux.
- **Pourquoi pas `GFX_ID`** : `GFX_ID` vaut `0x6F01` (« version 01 ») et les programmes existants (`gfx_link_test`, `gfx_2d`, `gfx_cube`, …) le comparent **exactement** : une valeur nouvelle les ferait tous refuser la carte. `GFX_ID` ne change donc pas.
- **Pourquoi pas un registre neuf** : il faudrait une entrée de plus dans le décodeur du pont (`0xF0A0`-`0xF0BF`) ; le bit libre d'un registre déjà lu à chaque démarrage suffit.
- **Les autres bits** de `GFX_STAT` ne bougent pas (le bit 12 n'est dans aucun masque des programmes existants : ils testent des bits un par un ; `gfx_link_test` et `gfx_diag` l'affichent seulement). Le bit est constant, il ne dépend ni du moteur, ni du blanking, ni du reset du bus.
- **Côté programme** : `LW R1, 1(R5)` (`GFX_STAT`), puis `AND` avec `0x1000` : zéro → écrire un message (« la carte ne connaît pas LINE_V ») et rendre la main sans envoyer `0x1F`. C'est ce que fait `exemples/gfx_fil.asm`.
- **Côté émulateur** : `GfxCard(etape=10)` (modèle `gfx_model.Moteur(ligne_v=True)`) met le bit 12 à 1 ; avant l'étape 10 il lit 0. Le cœur en C (`outils/im1rapide.c`) fait de même. Le Verilog doit donner la même lecture : bit 12 = 1, tous les autres bits comme avant (le bit 11 reste `late_flag`).

---

## 3. Contraintes

- Logique ≤ **65 %** (62,9 % aujourd'hui), aucune BSRAM de plus, aucune horloge violée, marges au moins égales à celles d'aujourd'hui moins 10 %.
- Toutes les autres commandes restent identiques, au pixel et au cycle près.
- Si la 2e ligne du mot 2 coûte trop cher en logique, la retirer et l'écrire ici.

---

## 4. Vérifications

1. `outils/gfx_model.py` et `gfx_card.py` : la commande, avec un paramètre pour l'activer, comme pour les étapes précédentes.
2. Banc écrit d'après ce contrat, par quelqu'un qui n'a pas lu le Verilog : sommets au hasard, lignes coupées par les quatre bords, sommets invalides, indices égaux, mélange avec les autres commandes.
3. Suite complète de la carte graphique.
4. Démo `exemples/gfx_fil.asm` : un cube et une grille en fil de fer, 60 images par seconde, le CPU n'envoyant qu'une matrice et des indices.
