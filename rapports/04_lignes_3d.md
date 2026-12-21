# Irchystem — Rapport 04 : lignes entre sommets (carte graphique)

> Contrat de l'étape 4 pour la carte graphique : H3, validé par Téo le 21/12/2026. Statut : **v1.0 — 21/12/2026**, pas commencé.

---

## 1. Pourquoi

Pour dessiner un triangle, la carte graphique fait déjà tous les calculs 3D : `SET_MATRIX`, `SET_VIEW`, `VERTEX`, `TRI`. Pour une **ligne**, elle ne prend que des positions à l'écran : le CPU doit tourner et projeter chaque sommet lui-même. Une nouvelle commande relie deux sommets déjà calculés par la carte.

Fenêtre « Vague » de la maquette (667 sommets, 1 282 lignes), par image :

| | Aujourd'hui | Avec H3 |
|---|---|---|
| Calcul des sommets | CPU | carte graphique |
| Mots envoyés | 1 282 × 6 = 7 692 | 667 × 5 + environ 641 × 2 ≈ 4 600 |

---

## 2. La commande `LINE_V` (code `0x17`, 2 mots)

| Mot | Contenu |
|---|---|
| 1 | `{0x17, i0}` |
| 2 | `{i1, i2}` |

- Trace la ligne du sommet `i0` au sommet `i1`, de la couleur de `i0`.
- Si `i2` est différent de `i1`, trace **aussi** celle de `i1` à `i2`, de la couleur de `i1`. Deux côtés pour deux mots.
- **Position** : le pixel qui contient le sommet, soit `xs >> 4` et `ys >> 4` (décalage arithmétique, le cache est en S12.4). Ensuite, exactement `LINE` : mêmes pixels, même découpage à la cible.
- **Rejet**, ligne par ligne : si l'un des deux sommets est invalide, derrière la caméra ou hors format, la ligne n'est pas dessinée et `GFX_REJ` compte 1. L'autre ligne de la commande n'est pas touchée.
- Pas de test Z, pas de transparence, pas de tramage : `SET_STATE` est ignoré, comme pour `LINE`.
- `GFX_PIX` compte les pixels écrits, comme `LINE`.

⚠️ Sur la carte actuelle, `0x17` est un code inconnu : il est sauté, mais le 2e mot est alors lu comme une commande. Un programme doit vérifier la version de la carte. `GFX_STAT` ou `GFX_ID` devra l'annoncer sans gêner les programmes existants : à choisir en lisant le rapport 16 §6.2 d'IM-1, puis à écrire ici.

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
