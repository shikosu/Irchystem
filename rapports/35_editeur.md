# 35. L'éditeur : annuler, sélectionner, remplacer, couleurs du C (lots P1 et P2)

**v1.0, 29/12/2026.** Contrat. Suite du [rapport 08](08_terminal.md) §5 : tout ce qui y est écrit reste vrai, sauf ce qui change ici. Aucun changement du noyau. Il faut `version()` ≥ `0x0F01` (presse-papiers et AltGr) ; avec un noyau plus ancien, un message et la fermeture.

**Fini quand** `edit.c` lui-même s'ouvre, se modifie et s'enregistre dans l'éditeur.

## 1. Des fichiers plus longs

**832 lignes** de 255 caractères au lieu de 416 : deux caractères par mot, cases de 128 mots (mot 0 = longueur), 64 par banque, banques 0 à 12. `edit.c` a 686 lignes, `noyau.c` 760 environ. Trop grand : même message qu'avant.

## 2. Annuler et refaire

- Ctrl+Z annule, Ctrl+Y (ou Ctrl+Maj+Z) refait. Au moins **100 actions**, ou moins si elles sont grosses : la plus ancienne est alors oubliée. Une action trop grosse pour le journal vide le journal et le dit : `trop gros pour être annulé`.
- Une action : une suite de caractères tapés d'affilée sans déplacement, jusqu'à 40 ou jusqu'à Entrée ; une suite d'effacements ; un collage ; une coupe ; un remplacement de tout.
- Le curseur revient où il était avant l'action. Revenu à l'état enregistré, le texte n'est plus marqué modifié (`*`).
- Le journal garde les **différences**, pas des copies du texte, dans la banque 13 (libérée par le presse-papiers).

## 3. Sélection

- Maj + déplacement (flèches, Début, Fin, Page, Ctrl+Début, Ctrl+Fin) ; glisser à la souris, avec défilement quand le pointeur sort en haut ou en bas ; Maj + clic ; double clic : le mot ; Ctrl+A : tout.
- Affichée en blanc sur `BLEU`. Une fin de ligne prise se voit par une case de plus.
- Taper, Entrée, coller, Suppr et Retour arrière la remplacent ou l'effacent. Un déplacement sans Maj l'abandonne ; ← va au début, → à la fin.
- Tab décale les lignes prises de 4 espaces, Maj+Tab dans l'autre sens. Sans sélection, Tab reste comme avant.

## 4. Copier, couper, coller

- Ctrl+C, Ctrl+X, Ctrl+V par le **presse-papiers du système** (fonction 62). Sans sélection, Ctrl+C et Ctrl+X prennent la ligne entière, avec sa fin.
- Ctrl+K reste : coupe la ligne ; plusieurs de suite s'ajoutent.
- **Changement** : Ctrl+V colle **au curseur**. Une ligne entière copiée sans sélection se colle au-dessus de la ligne du curseur, comme avant : l'éditeur s'en souvient tant que le presse-papiers n'a pas changé.
- Plus de 8 192 caractères : `trop long pour le presse-papiers`, et rien n'est coupé ni copié.
- Coller une ligne qui dépasserait 255 caractères, ou plus de 832 lignes : refusé en entier, avec un message.

## 5. Chercher et remplacer

- Ctrl+F et F3 comme avant ; Maj+F3 : vers le haut. La sélection sur une ligne est proposée.
- Ctrl+R : `remplacer : ` puis `par : `, dans la ligne d'état. Ensuite, sur chaque réponse trouvée : `o` remplace, `n` passe, `t` tout le reste, Échap arrête. À la fin : `N remplacés`. Un remplacement qui dépasserait 255 caractères s'arrête sur la ligne et le dit. Un texte de remplacement qui contient le texte cherché ne boucle pas.

## 6. Couleurs du C

Pour `.C` et `.H` : mots du langage en bleu foncé, chaînes et caractères en rouge sombre, commentaires en vert sombre, `#` et sa directive en violet, nombres en brun ; le reste en noir. Pour `.S` et `.ASM` : commentaires (`;`), chaînes. Ailleurs : tout en noir.

- Un commentaire sur plusieurs lignes est juste partout, même après un saut : l'éditeur garde un bit par ligne (« commence dans un commentaire ») et ne relit que ce qui change.
- **La frappe ne ralentit pas** : un caractère tapé se voit à l'image suivante ou à celle d'après, sur un texte de 800 lignes, avec Lune ouverte ; Entrée, qui fait descendre tout le bas de l'écran, en 4 images au plus.
- F8 : couleurs, oui ou non.
- Maj+F6 (depuis le [rapport 38](38_debogueur.md)) : enregistre, compile avec `CCG.IMX` et `ASG.IMX`, puis ouvre le débogueur. Une erreur se montre comme avec F5.

## 7. Fenêtre et confort

- La fenêtre s'étire (`TAILLE`, rapport 30), au moins 328 × 132 ; à l'ouverture, 648 × 500 comme avant.
- Entrée garde le retrait ; après `{`, il en ajoute 4 ; `}` tapé en premier sur sa ligne l'en retire.
- La ligne d'état montre le nombre de caractères choisis.
- F1 : la liste des touches, dans la même fenêtre ; une touche la referme.
- F5 : après une erreur, F4 va à la ligne de l'erreur suivante si l'outil en a écrit plusieurs.

## 8. Place

`EDIT.IRX` : 4 318 mots sur 8 192, 3 103 de variables. Estimation : 3 000 mots de plus. S'il dépasse 7 600, deux banques ([rapport 16](16_deux_banques_de_code.md)), les questions et le chargement dans la seconde.

## 9. Vérifications

- Suites au hasard de frappes, sélections, coupes, collages, annuler et refaire (2 000 gestes), contre un modèle Python ; le fichier enregistré relu par `mtools`.
- Couleurs au pixel près, contre un modèle ; commentaires ouverts et fermés au hasard dans 800 lignes.
- Bancs S87 (`scenarios8e.py`) : les seuls changements permis viennent des §1 et §4.

## 10. Résultat (29/12/2026)

- Deux banques de code : `EDIT.IRX` 7 953 mots (239 libres), `EDIT.BK2` 3 076. La deuxième banque partage `banque(13)` avec le journal, réduit à 4 352 mots : un collage de 8 192 caractères reste annulable.
- Bancs `tests/apps/scenarios_edit.py`, écrits sans lire le programme : 28 scénarios, 667 vérifications justes sur 668, dont 2 000 gestes au hasard. L'échec était le délai d'Entrée (3 à 4 images), accepté au §6.
- `edit.c` (680 lignes) s'ouvre dans l'éditeur. **`noyau.c` ne tient plus** : il a grandi à plus de 900 lignes. Il ne se compile de toute façon pas sur l'IM-1, faute de place pour ses noms dans `CC.IMX`.
- Entrée est une action à elle seule pour « annuler » ; refaire met le curseur à la fin du texte remis. Le retrait après « { » vaut dans tous les fichiers.
