# Les choix faits sans toi : pour, contre, et ce que je conseille

Pendant la nuit, j'ai dû trancher 16 points pour avancer. Ils sont dans les contrats 05 (§13), 06 (§8) et 07 (§6). Pour chacun, tu as ici ce qu'il fait gagner, ce qu'il coûte, et mon conseil. Réponds point par point quand tu veux. Un « ok » garde le choix ; sinon, dis lequel tu préfères.

**Décidé par Téo le 22/12/2026 :**
- C2 et C3 sont changés : un petit menu « Mettre en arrière », « Fermer » sur le bouton de la fenêtre, et les autres `.IRX` de la carte dans le menu du fond (contrat 05 v0.7) ;
- L6 : le module de Lune garde ses 25 px ;
- tous les autres choix sont gardés, comme conseillé.

---

## Le noyau et les fenêtres (contrat 05)

### C1. Fenêtres de taille fixe ; les coins sont dessinés, mais on ne peut pas les tirer

- **Pour** :
  - La surface d'une fenêtre est prise une fois, à sa création, dans la mémoire de la carte graphique. Elle ne bouge plus.
  - Les programmes restent simples : ils connaissent leur taille dès le départ.
  - Les cinq programmes de la maquette ont tous une taille fixe. Vague, par exemple, est réglée sur 520 × 520 pour tenir ses 30 images/s.
- **Contre** :
  - On ne peut pas agrandir le Terminal pour voir plus de lignes.
  - Les coins ont l'air de servir, mais ils ne font rien.
  - L'ajouter plus tard change l'API : il faudra un événement « nouvelle taille », et chaque programme devra savoir se redessiner à une autre taille.
- **Conseil** : garder pour la v1. Ajouter le redimensionnement plus tard, pour le Terminal seulement si besoin.

### C2. Le bouton à gauche du titre ferme la fenêtre

- **Pour** :
  - Un clic suffit, et c'est facile à comprendre.
  - Le code est court.
- **Contre** :
  - Dans OPEN LOOK, ce bouton ouvre un menu : Fermer, Mettre en arrière, Plein écran. Ce n'est donc pas fidèle au style.
  - La fenêtre se ferme dès l'appui, sans confirmation : un clic de travers ferme un programme.
  - Il n'y a aucun moyen de passer une fenêtre derrière les autres.
- **Conseil** : passer au vrai petit menu. Il réutilise le menu du fond (déjà fait), et il protège d'une fermeture par erreur. Il faut compter environ une heure de mon côté, avec les bancs.

### C3. Les programmes du menu viennent de `DEMARRE.TXT`

- **Pour** :
  - Tu choisis le nom affiché (« Horloge » au lieu de `HORLOGE.IRX`) et l'ordre.
  - Le même fichier sert au démarrage.
- **Contre** :
  - Un programme compilé sur l'IM-1 (`cc suivre.c`) n'apparaît pas dans le menu. Il faut le lancer depuis le Terminal ou modifier `DEMARRE.TXT`, et il n'y a pas d'éditeur de texte sur l'IM-1.
  - L'argument d'origine ne tient plus : il fallait une opération « dossier » du moniteur, et elle existe maintenant (`dossier()`, contrat 06).
- **Conseil** : garder `DEMARRE.TXT` pour le démarrage et le haut du menu, puis ajouter en dessous les autres `.IRX` de la carte. C'est peu de code.

### C4. Double tampon : deux écrans de 1280 × 720

- **Pour** :
  - On ne voit jamais une fenêtre à moitié dessinée, ni de scintillement.
  - C'est ce qui permet au processeur et à la carte de travailler en même temps : 45 images/s au lieu de 30 pour Lune et Vague.
- **Contre** :
  - Les deux écrans prennent 1 843 200 mots, 44 % de la mémoire de la carte graphique. Il en reste assez pour les fenêtres de la maquette, mais pas pour des dizaines de grandes fenêtres.
  - Chaque zone qui change est recopiée deux fois, une fois dans chaque écran.
- **Conseil** : garder. Un seul écran se verrait tout de suite à l'œil.

### C5. 16 programmes au plus, 16 banques de SDRAM chacun

- **Pour** :
  - Chaque programme a son code (8 192 mots), ses données et sa pile (8 192 mots), et jusqu'à 14 banques de plus à sa demande : 114 688 mots.
  - Les places sont fixes : pas de mémoire morcelée, rien à déplacer.
- **Contre** :
  - C'est une limite dure : un 17e programme reçoit « pas de place ».
  - Un programme qui voudrait plus de 14 banques ne peut pas les avoir, même si les autres places sont vides.
  - Les places prennent 256 des 512 banques. Il en reste 184 libres, pour l'instant sans usage.
- **Conseil** : garder. 16 programmes ouverts à la fois sur un écran de 1280 × 720, c'est déjà beaucoup. Les 184 banques libres pourront servir plus tard à un programme qui en demande plus.

### C6. Les programmes d'Irchystem s'appellent `.IRX`

- **Pour** :
  - Le moniteur ne les lance pas par erreur. Un `.IRX` lancé par `RUN` planterait, car il a besoin du noyau.
  - On voit tout de suite dans `ls` ce qui est un programme d'Irchystem.
- **Contre** :
  - Cela fait deux formats à connaître (même contenu, adresses différentes).
- **Conseil** : garder.

### C7. Texte sur fond transparent : la couleur `TRANSPARENT` (0xF81F, un magenta)

- **Pour** :
  - `texte()` garde ses 6 arguments.
  - C'est la même couleur que la clé des `BLIT` : une seule règle à retenir.
- **Contre** :
  - Ce magenta exact ne peut plus servir de couleur de fond opaque. Les voisins (0xF81E, etc.) restent possibles, et à l'œil c'est la même couleur.
  - C'est une valeur « magique » qu'il faut connaître.
- **Conseil** : garder.

---

## Les applications (contrat 06)

### A1. `cc` se lance depuis le Terminal ; le noyau se met de côté pendant ce temps

- **Pour** :
  - On écrit, on compile et on lance sans quitter le bureau : c'est le « fini quand » de l'étape 6.
- **Contre** :
  - Pendant la compilation, tout le bureau est figé : l'image reste, la souris ne bouge plus, les touches sont perdues. Il faut compter environ 1 s pour 100 lignes, et 12 s pour compiler `cc` lui-même.
  - Si `cc` plante, il faut appuyer sur S1 : on perd les autres programmes ouverts.
- **Conseil** : garder. Compiler depuis le moniteur coûterait de quitter et de relancer Irchystem à chaque essai.

### A2. Quatre bureaux, comme dans la maquette

- **Pour** :
  - Plus de place pour ranger les fenêtres.
  - C'est dans la maquette, et la fenêtre « Bureaux » est l'une des cinq.
- **Contre** :
  - Une fenêtre peut sembler « disparue » alors qu'elle est sur un autre bureau.
  - Il y a plus de code dans le noyau, et un programme de plus.
- **Conseil** : garder, c'est la maquette.

### A3. L'horloge part de 00:00 ; on la règle avec `heure HH:MM`

- **Pour** :
  - Pas de matériel en plus.
- **Contre** :
  - L'heure est fausse à chaque démarrage, et toute date mise sur un fichier aussi.
- **Autres possibilités** :
  - une **puce d'horloge** sur la carte E/S (DS3231 en I²C, avec une pile, quelques euros) : l'heure juste à chaque démarrage, mais du Verilog et un pilote à écrire ;
  - **régler l'heure au démarrage** par une ligne `heure=HH:MM` de `DEMARRE.TXT`, écrite depuis le Mac : pas plus juste, mais sans matériel.
- **Conseil** : garder pour la v1. Si l'heure te manque, la puce d'horloge est la seule vraie solution.

### A4. Démarrage automatique ; une touche pour l'éviter

- **Pour** :
  - Au reset, le bureau arrive seul.
  - N'importe quelle touche (ou Échap tenue) garde le moniteur.
- **Contre** :
  - Chaque reset attend 1 seconde de plus.
  - Si Irchystem plante dès son départ, chaque reset y retourne : il faut alors penser à tenir Échap, ou retirer la microSD.
- **Conseil** : garder. Le cas du plantage au départ est couvert par la touche.

---

## La 3D et Lune (contrat 07)

### L1. Lune est un jeu d'alunissage, comme dans la maquette

- **Pour** :
  - Il montre tout : la 3D par la carte, la souris, le clavier et le temps réel.
  - Il se joue, et ce n'est pas qu'une démonstration.
- **Contre** :
  - Il faut plus de code et de règles qu'une simple vue (2 800 mots).
  - Ses réglages (gravité, poussée, vitesse de pose) sont à essayer sur la vraie carte.
- **Conseil** : garder.

### L2. Lune se joue à la souris et au clavier

- **Pour** :
  - Chacun joue comme il préfère.
  - La souris suffit, sans clavier.
- **Contre** :
  - Il y a deux façons de piloter à écrire et à tester.
  - À la souris, le module penche vers le pointeur : c'est moins précis qu'avec les flèches.
- **Conseil** : garder.

### L3. Fil de fer seulement, sans faces cachées

- **Pour** :
  - C'est le style de la maquette (COHERENT).
  - C'est le plus rapide : la carte trace les traits elle-même (`LINE_V`).
- **Contre** :
  - Les traits de derrière restent visibles : un objet peut sembler « retourné » (le cube de Necker).
  - La carte sait déjà faire des triangles pleins avec Z, et on ne s'en sert pas.
- **Conseil** : garder pour Lune. Les faces pleines sont pour le moteur 3D d'après, sans changer Lune.

### L4. Le jeu se passe dans un plan : gauche, droite, haut, bas

- **Pour** :
  - On le pilote facilement à la souris.
  - La physique est simple à vérifier.
- **Contre** :
  - On sent moins la 3D : la caméra ne bouge pas.
- **Conseil** : garder.

### L5. Deux fonctions du noyau pour ce qui est tenu : `tenue(touche)` et `souris()`

- **Pour** :
  - Un jeu demande « la touche est-elle enfoncée ? » à chaque image, sans tenir de compte.
  - La file des événements (32 places) ne se remplit pas de touches relâchées.
- **Contre** :
  - Deux fonctions de plus dans l'API (n° 34 et 35).
  - Une touche appuyée puis lâchée entre deux questions n'est pas vue par `tenue()`. Elle arrive quand même en `TOUCHE` dans la file.
- **Conseil** : garder.

### L6. Le module de Lune fait environ 25 px de large

**Décidé le 22/12 : on garde 25 px.** C'est le plus stable : les règles, la pose sur l'aire de 3 × 3 cases et les 327 bancs sont faits pour cette taille. 105 px demanderait une aire quatre fois plus grande ou une caméra quatre fois plus proche, donc un autre paysage et d'autres réglages.

---

## En résumé

| Je conseille de garder | Je conseille de changer |
|---|---|
| C1, C4, C5, C6, C7, A1, A2, A3, A4, L1 à L5 | **C2** : un vrai petit menu à la place du bouton qui ferme ; **C3** : ajouter au menu les autres `.IRX` de la carte |
