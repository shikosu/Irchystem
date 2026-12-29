# 30. Presse-papiers, fenêtres que l'on étire, réglages (lots S4, S5 et S6, côté noyau)

**v1.2, 29/12/2026** (coin sur la zone utile, fin du geste, `\r`, fenêtre toujours visible). Contrat. Codé : 1 157 mots pour l'agent, corrections comprises ci-dessous (§6). `version()` = `0x0F01`. Quatre fonctions de plus, 62 à 65 ; les autres ne changent pas. Un programme qui ne s'en sert pas ne voit aucune différence, à une exception près : le fond et la vitesse de la souris, si la carte contient un `REGLAGES.TXT`.

Déclarations dans un nouveau fichier `lib/plus.h`, à inclure après `irx.h`, sur le modèle de `lib/arret.h` : `irx.h` ne grandit pas, pour ne pas prendre la place des noms de `cc` ni celle des programmes déjà pleins.

## 1. Presse-papiers : fonction 62

`int presse(int op, int pos, int *d, int n)` : un seul texte pour tout le système, un caractère Latin-1 par mot, **8 192 au plus**, gardé dans la banque 47.

| `op` | Effet | Rend |
|---|---|---|
| 0 | rien | le nombre de caractères gardés |
| 1 | vide | 0 |
| 2 | ajoute les `n` caractères de `d` à la fin (`pos` ignoré) | le nombre de caractères ajoutés, moins que `n` si c'est plein |
| 3 | copie dans `d` au plus `n` caractères à partir de `pos` | le nombre copiés ; 0 au-delà de la fin |

- Autre `op`, `n` < 0 ou `pos` < 0 : −10, rien n'est fait.
- `d` peut être dans la banque de données du programme ou, pour `op` 2, dans sa banque de code (une chaîne constante).
- Fins de ligne : `\n` seul (10). Copier, c'est vider puis ajouter : entre les deux, le programme ne rend pas la main.
- Le texte survit à la fin du programme qui l'a copié. Il est vide au départ du noyau : le contenu de la SDRAM au démarrage ne se voit jamais.

Les raccourcis (Ctrl+C, Ctrl+X, Ctrl+V) sont l'affaire des programmes : `touche` = 99, 120 ou 118 avec le bit 0 ou 4 de `mods` (rapport 05 §8).

## 2. Fenêtres que l'on étire : fonctions 63 et 64, événement `TAILLE`

**Le principe : le noyau propose, le programme dispose.** Le noyau ne change jamais la taille tout seul ; il envoie la taille voulue, et le programme l'accepte par `redimensionner()`. Une fenêtre n'est donc jamais dans un état que son programme ignore.

`void etirable(int f, int lmin, int hmin)` : l'utilisateur peut étirer la fenêtre, jamais en dessous de `lmin` × `hmin` (zone utile). `lmin` = 0 : elle ne s'étire plus. **À la création, une fenêtre ne s'étire pas** : le choix C1 reste vrai pour tous les programmes actuels.

`int redimensionner(int f, int large, int haut)` : change la zone utile. Rend 1, ou 0 si `f` n'est pas à l'appelant, si les dimensions sont refusées (les limites de `fenetre()`) ou si la mémoire graphique manque. Après un 0, **la fenêtre garde sa taille et son image**. Après un 1 :
- la zone utile est blanche, les images cachées (`cacher`) sont rendues, le coin haut gauche ne bouge pas, sauf s'il le faut pour garder 32 px de la barre à l'écran ;
- marche aussi sur une fenêtre qui n'est pas étirable ;
- à la même taille : pareil, l'image est effacée.

**`TAILLE` = 10** : `x`, `y` = largeur et hauteur demandées, les autres champs à 0. Il se range dans la file comme `TOUCHE` : jamais remplacé, perdu seulement si la file est pleine.

**À la souris** :
- Appui avec le bouton **gauche** dans le carré de 12 × 12 du coin **bas droit** du cadre d'une fenêtre étirable (celui que `cadre` dessine en `W − 13`, `H − 13`). Partout ailleurs sur le cadre, on déplace la fenêtre, comme avant. Une fenêtre qui n'est pas étirable se déplace aussi par ce coin, comme avant.
- Ce carré recouvre 8 × 8 pixels de la zone utile. Dans une fenêtre **étirable**, il prend l'appui gauche en entier : le programme ne reçoit ni `APPUI` ni `LACHE` pour ce clic. La poignée ferait sinon 5 pixels de large. Les autres boutons, et toute fenêtre fixe, gardent leurs clics.
- Comme un clic sur le cadre : la fenêtre passe devant et devient active.
- Même seuil de 3 px que pour déplacer. Un clic sans bouger n'envoie rien.
- Pendant le geste, un **contour noir d'un pixel** montre le cadre qu'aura la fenêtre. La fenêtre elle-même ne change pas et continue de vivre. Le contour suit le pointeur (le point saisi reste sous lui), sans descendre sous `lmin` × `hmin`, sans dépasser les limites de `fenetre()`, ni sortir de l'écran à droite et en bas. Si la fenêtre dépasse déjà de l'écran, sa taille actuelle reste permise.
- Au lâcher : le contour disparaît sans laisser de trace, et le programme reçoit un `TAILLE`, sauf si la taille est la même.
- Si la fenêtre se ferme, si on change de bureau, si elle part sur un autre bureau (`envoyer`) ou si le programme appelle `redimensionner()` (même refusé) ou `etirable()` sur **cette** fenêtre pendant le geste : le geste s'arrête, sans `TAILLE`.

## 3. Réglages : fonction 65 et `REGLAGES.TXT`

`int reglage(int op, int v)` : `op` = 0 à 2 lit le réglage (`v` ignoré) ; `op` = 16 à 18 l'écrit et rend 0. Valeur ou `op` hors limites : −10, rien ne change.

| N° | Réglage | Valeurs | Défaut |
|---|---|---|---|
| 0 | couleur du fond | RGB565, toutes | `0x4518` |
| 1 | vitesse de la souris, en seizièmes | 4 à 64 (16 = comme avant) | 16 |
| 2 | **réservé** | rend −10 | |

- Le fond change à l'écran tout de suite. Lire un fond `0xFFF6` rend le même nombre qu'une erreur : un programme qui lit le réglage 0 ignore le cas d'erreur, car il n'y en a pas.
- Souris : le reste de la division est gardé d'un relevé à l'autre, par axe. À 8, vingt relevés de 1 px font 10 px, et un aller-retour ramène le pointeur au même endroit. À 16, le pointeur bouge **exactement** comme avant.
- La fonction ne touche pas à la carte SD : c'est l'application Réglages (lot A2) qui écrira le fichier.

**`REGLAGES.TXT`**, à la racine, lu une fois au départ, avant les programmes de `DEMARRE.TXT` : une ligne `nom=valeur` par réglage, sans espace. Les 1 024 premiers caractères comptent, sans les `\r` ; une ligne qui dépasse ne compte pas.

| Ligne | Valeur |
|---|---|
| `fond=RRVVBB` | six chiffres hexadécimaux, convertis comme `rvb()` |
| `souris=N` | 4 à 64 |
| `heure=HH:MM` | heure de départ, comme la commande `heure` |

Majuscules et minuscules confondues dans les noms et l'hexadécimal ; `\r\n` ou `\n` ; `#` en tête de ligne : commentaire. **Une ligne inconnue ou fausse est sautée sans rien dire**, les autres comptent. Répétée, la dernière bonne gagne. Fichier absent, vide ou illisible : les valeurs par défaut, comme avant.

## 4. Place

Le noyau a 5 900 mots libres après S0, pile comprise. Ce lot doit en prendre **moins de 1 300**.

## 5. Vérifications

- Presse-papiers : modèle Python sur des suites au hasard, entre deux programmes ; les 8 192 caractères et un de plus ; chaîne constante ; vide au départ, même avec une SDRAM remplie de hasard.
- Étirer : contour au pixel près et sans trace, pendant qu'une autre fenêtre s'anime ; minimum, bords de l'écran, coin d'une fenêtre fixe, clic simple ; mémoire pleine ; images cachées ; fenêtre fermée et bureau changé pendant le geste.
- Réglages : chaque ligne juste, fausse, répétée ; fichier absent, vide, coupé à 1 024 ; retour exact du pointeur à toutes les vitesses.
- Régression complète : 0 échec, avec les seuls changements de `version()`.

## 6. Écarts et précisions (29/12/2026)

- `pos` < 0 rend −10 même pour `op` 2. Les caractères sont gardés sur 8 bits.
- `redimensionner()` compte la place que la fenêtre rend elle-même : elle peut changer de taille quand la mémoire graphique est pleine.
- Un minimum qui ne tient pas jusqu'au bord de l'écran l'emporte : le contour déborde. `etirable()` ramène `lmin` et `hmin` aux limites de `fenetre()`.
- `outil()` et `plein()` arrêtent le geste. `heure=HH:MM:SS` est refusé dans `REGLAGES.TXT`.
- L'écran « Irchystem est arrêté » garde le bleu d'origine : son texte noir serait illisible sur un fond sombre.
- Deux défauts plus anciens corrigés au passage : une fenêtre que l'on déplaçait restait collée au pointeur si un menu s'ouvrait par un autre bouton ; un bouton relâché pendant un `cc` restait « tenu » au retour.
