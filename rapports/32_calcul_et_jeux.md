# 32. Calculatrice, casse-briques, serpent, démineur (lots A2 et J2, une partie)

**v1.0, 29/12/2026.** Contrat. Quatre programmes d'un fichier chacun, avec `irx.h` seulement : fenêtres de taille fixe, aucune fonction nouvelle du noyau. Ils marchent donc avec un noyau `0x0501` et au-dessus.

## 1. Règles communes

- Moins de 4 000 mots de code et 2 000 de variables chacun. Aspect du bureau : gris, clair, sombre, police 8 × 16.
- Un programme qui n'a rien à dessiner ne demande pas d'`IMAGE` et ne coûte rien. Un jeu se met en **pause tout seul** quand sa fenêtre perd le clavier.
- Les jeux avancent au **temps réel** (`ms()`), pas au nombre d'images : même vitesse avec d'autres programmes ouverts. Après un blocage, ils rattrapent 4 pas au plus.
- `P` : pause ; `N` : nouvelle partie ; Échap ou « Fermer » : quitter.
- Le hasard part de l'horloge au premier geste du joueur ; un nombre en argument (`serpent 7`) fixe la graine, pour les essais.
- Le meilleur score reste tant que le programme est ouvert. Rien n'est écrit sur la carte SD.

## 2. `CALC.IRX`, la calculatrice

Fenêtre « Calculatrice » : un écran à droite, des touches à la souris, et le clavier.

- Entiers de **32 bits signés**, en **décimal, hexadécimal ou binaire** (`F2`, `F3`, `F4`, ou un bouton) ; changer de base garde le nombre. En hexadécimal et en binaire, le nombre s'écrit en complément à deux.
- `+ − × ÷ %` (reste), `& | ^ ~ << >>` (décalage arithmétique), changement de signe, effacer le dernier chiffre, `C`, `AC`, mémoire `M+ MR MC`.
- Calcul **dans l'ordre des touches**, comme une calculatrice simple : `2 + 3 × 4 =` donne 20. `=` répété refait la dernière opération.
- Dépassement de 32 bits ou division par zéro : `Erreur`, jusqu'à `C`. Une saisie qui dépasserait est refusée, chiffre par chiffre. Le quotient s'arrondit vers zéro, le reste a le signe du dividende.
- Les touches qui ne servent pas dans la base choisie sont grisées et sans effet.

## 3. `BRIQUES.IRX`, casse-briques

- 480 × 400. Raquette à la souris (le pointeur, dans la zone utile) ou aux flèches. Clic ou Espace : lancer la balle.
- 5 rangées de 10 briques, 3 vies, niveaux de plus en plus rapides (+10 % jusqu'à deux fois la vitesse de départ).
- L'angle de départ dépend de l'endroit touché sur la raquette ; jamais plus plat que 20° sur l'horizontale.
- La balle ne traverse **jamais** une brique, un mur ou la raquette, même à la vitesse la plus haute.

## 4. `SERPENT.IRX`

- 30 × 20 cases de 16 px. Flèches ; demi-tour impossible, même avec deux touches rapides entre deux pas (deux directions gardées d'avance).
- Un fruit : +1 case et un point ; la vitesse monte tous les 5 fruits. Le fruit n'apparaît jamais sur le serpent. Un mur ou soi-même : perdu. Avancer dans la case que la queue quitte au même pas est permis. Toute la grille remplie : gagné.

## 5. `MINES.IRX`, le démineur

- Trois grilles : 9 × 9 et 10 mines, 16 × 16 et 40, 30 × 16 et 99 (touches 1, 2, 3 ; la fenêtre se recrée à la bonne taille).
- Clic gauche : ouvrir ; droit : drapeau ; milieu, ou gauche sur un chiffre : ouvrir les voisines si le compte de drapeaux est bon.
- **Le premier clic et ses voisines ne sont jamais minés.** Une case à 0 ouvre toute sa zone, sans récursion (la pile est petite).
- Compteur de mines restantes, chronomètre en secondes. Perdu : toutes les mines se montrent, et les drapeaux faux sont barrés.

## 6. Vérifications

Captures comparées ; parties entières jouées par script contre un modèle Python, à graine fixe ; 2 000 calculs au hasard dans les trois bases, bords de 32 bits compris ; balle suivie à chaque pas à vitesse maximale ; quatre jeux ouverts ensemble.
