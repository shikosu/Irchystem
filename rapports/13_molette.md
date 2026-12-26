# Rapport 13 : la molette

> Contrat. Statut : **v0.1 — 26/12/2026**, d'après les choix de Téo du même jour (§1). Le matériel est décrit au rapport 01 (v1.2).

## 1. Les choix de Téo (26/12)

| # | Choix |
|---|---|
| R1 | la molette va à la fenêtre **sous le pointeur**, même si le clavier est à une autre ; elle ne l'active pas et ne la met pas devant |
| R2 | elle sert dans l'éditeur, le Terminal, Médias et Lune (zoom) |
| R3 | **3 lignes** par cran ; les crans se cumulent |
| R4 | tirer la molette vers soi **descend** dans le texte (sens classique) |

## 2. L'événement `MOLETTE` = 9

`version()` rend **0x0C01**.

| Champ | Valeur |
|---|---|
| `type` | `MOLETTE`, 9 (`lib/irx.h`) |
| `f`, `x`, `y` | la fenêtre et le pointeur dans sa zone utile, comme `BOUGE` |
| `boutons` | les boutons tenus |
| `touche` | les crans, avec leur signe : **+ = vers l'avant (on remonte)**, − = vers soi (on descend) ; jamais 0 |
| `mods` | 0 |

- Le noyau lit `SOU_Z` (`0xF006`) avec `SOU_X` et `SOU_Y`, et calcule la différence modulo 65 536. L'ancienne carte E/S y rend toujours 0 : aucun événement, rien d'autre ne change.
- Le déplacement et les appuis du même relevé passent **avant** : la molette vise la fenêtre sous la nouvelle position.
- Pointeur hors d'une zone utile (fond, cadre, titre) : rien. Menu ouvert, ou fenêtre en train d'être glissée : rien. Ces crans sont perdus, ils ne ressortent pas plus tard.
- **File** : si le dernier événement de la file est un `MOLETTE` avec les mêmes boutons, les crans s'**ajoutent** au sien et les coordonnées sont remplacées ; une somme nulle retire l'événement. Sinon il est ajouté s'il reste au moins 17 places, comme `BOUGE` ; à défaut, il est jeté.
- Au retour d'`outil()` et d'un plein écran, `SOU_Z` est relu sans produire d'événement.
- Un programme d'avant ignore ce type.

## 3. Les programmes

| Programme | Effet de `n` crans |
|---|---|
| Éditeur | la vue bouge de 3·n lignes, bornée entre la première ligne et la dernière page. Le **curseur ne bouge pas** et peut sortir de la vue ; il n'est alors pas dessiné. Une touche ramène la vue sur lui, puis agit. Un clic place le curseur dans la vue affichée, sans saut. Pendant une question ou une saisie dans la barre d'état : sans effet. La molette ne rend pas le texte « modifié » |
| Terminal | comme Page haut et Page bas, de 3·n lignes : `voir(vue + 3 * n)`. Vaut aussi quand un programme attaché tourne |
| Médias | la première ligne montrée bouge de 3·n ; la ligne choisie ne change pas. Sans effet pendant un GIF |
| Lune | zoom, pendant le jeu comme avant : vers l'avant rapproche. La focale change de 30 par cran, entre 220 et 620 (310 au départ). Le centre vertical suit pour que l'aire reste au même endroit de l'écran. Le jeu, lui, ne change pas. Le zoom reste d'une partie à l'autre |

Rien n'est redessiné si la vue est déjà au bord.

## 4. Limites

- En protocole *boot*, une souris a le droit de ne pas envoyer sa molette (rapport 01 §2). Si celle de Téo ne l'envoie pas, il faudra lui laisser son protocole normal et lire son descripteur de rapport.
- `TERMINAL.IRX` fait 7 901 mots sur 8 192.

## 5. Bancs (S104 et suivants)

Écrits d'après ce contrat. Au moins : cible sous le pointeur et fenêtre non activée ; fond, cadre, menu ouvert, glisser ; cumul, somme nulle et file presque pleine ; débordement de `SOU_Z` ; ancienne carte E/S (`SOU_Z` fixe) ; retour d'`outil()` ; les quatre programmes aux deux bornes ; éditeur : curseur hors de la vue, puis touche, puis clic ; Terminal pendant un programme attaché.
