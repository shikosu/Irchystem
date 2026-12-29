# 33. Le menu du fond : un sous-menu par dossier (lot S7)

**v1.0, 29/12/2026.** Contrat. Le menu du fond s'arrête à 16 programmes. Avec les quatre programmes du [rapport 32](32_calcul_et_jeux.md), il est plein, et `VIDEO` n'y paraît plus.

**Fini quand** tout programme de la carte rangé à la racine ou dans un dossier de la racine se lance depuis le menu, quel que soit leur nombre.

## 1. Ce que l'on voit

```
 Menu du fond            après un clic sur « JEUX > »
+--------------------+   +--------------------+
|Bureaux             |   |< JEUX              |
|...                 |   |BRIQUES             |
|JEUX              > |   |LUNE                |
|OUTILS            > |   |MINES               |
|Suite...            |   |SERPENT             |
|Quitter Irchystem   |   +--------------------+
|Éteindre            |
+--------------------+
```

- L'ordre : les lignes de `DEMARRE.TXT`, les autres `.IRX` de la racine (comme avant), puis les **dossiers de la racine qui contiennent au moins un `.IRX`**, dans l'ordre de la carte. `BIN` n'y est jamais : ses programmes écrivent dans un Terminal.
- Un clic sur un dossier **remplace** le menu par le sien, au même coin haut gauche (décalé s'il le faut pour rester à l'écran). « `< NOM` » revient au menu du fond. Pas de dossier dans un dossier.
- **16 lignes** au plus, sans compter « Quitter Irchystem » et « Éteindre », ni « `< NOM` ». S'il y en a plus, la 16e est « `Suite...` » et montre les suivantes ; la dernière page en a une aussi, qui revient à la première. Avec 16 ou moins, rien ne change.
- Un programme d'un dossier part avec **son dossier comme dossier courant** : il y trouve ses fichiers (`.BK2`, objets). Ceux de la racine partent de la racine, comme avant ; les lignes de `DEMARRE.TXT` aussi, même si leur fichier est dans un dossier, comme au démarrage.
- Appuyer, glisser, lâcher : lâcher sur un dossier, « `<` » ou « Suite » ouvre la page et la laisse ouverte, comme un clic. Échap et un clic ailleurs ferment tout.
- La carte est relue à chaque page. Une carte illisible : les lignes de `DEMARRE.TXT` seulement, comme avant.

## 2. Rangement de la carte

`os/faire.sh` et `os/carte_sd.py` : les programmes d'essai du noyau (`CARRE`, `COMPTEUR`, `ECHO`, `FIL`, `GRAND`) vont dans `/ESSAIS` ; `BRIQUES`, `SERPENT`, `MINES` dans `/JEUX`. `LUNE` reste à la racine, car `DEMARRE.TXT` la lance ; `CALC` aussi. Les fichiers fabriqués dans `build/os/` ne changent pas de place : les bancs les prennent là. `os/carte_mac.sh` suit, et enlève de la racine d'une carte déjà faite les fichiers déplacés, et eux seuls.

## 3. Place et temps

Moins de 500 mots dans le noyau. Ouvrir une page prend moins de 0,3 s sur l'image des bancs. Un dossier de 200 fichiers sans `.IRX` ne ralentit pas les suivants : à mesurer, et à dire.

## 4. Vérifications

0, 15, 16, 17, 32 et 33 lignes ; dossiers vides, sans `.IRX`, nommés `BIN`, dans un dossier ; lancement depuis chaque page ; dossier courant vu par le programme ; glisser-lâcher ; bords de l'écran ; Échap sur chaque page ; S07, S23a et S6m inchangés.

## 5. Écarts et mesures (29/12/2026)

- S07b, S23b et S100e attendaient l'ancienne limite (16 programmes, les suivants perdus) : adaptés à « `Suite...` ».
- 481 mots dans le noyau. Dans l'émulateur v2lv : la racine s'ouvre en 7,8 ms, `/JEUX` en 2,5 ms. Un dossier de 200 fichiers sans `.IRX` ajoute 14,6 ms à chaque page de la racine qui l'examine.
- Le « > » est dessiné au bord droit : il ne fait pas partie du texte de la ligne. « `< NOM` » revient à la première page du fond. Un dossier devenu illisible : retour à la racine.
- `DEMARRE.TXT` garde 16 lignes au plus, comme avant : il y a 16 places de programme.
- La liste des programmes rangés dans `/ESSAIS` et `/JEUX` est dans `os/ranger.sh`. `os/carte_mac.sh` écrit à la fin les fichiers à enlever de la racine d'une microSD déjà faite ; sinon ils paraissent deux fois.
- **Clic pendant la lecture de la carte.** Si le bouton est déjà lâché quand le menu est prêt, c'était un clic : le menu reste ouvert, même si le pointeur est déjà parti. Avant, un menu lent à s'ouvrir se refermait aussitôt. Banc M18.
- Bancs : `tests/os/scenarios_menus.py`, M01 à M18.
