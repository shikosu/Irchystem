# 34. Le gestionnaire de fichiers : `FICHIERS.IRX` (lot A1)

**v1.0, 29/12/2026.** Contrat. Un programme de `apps/`, sans changer le noyau. Il se sert des fonctions 36, 49 à 56 et 60 ([rapport 08](08_terminal.md) §2.4), et de l'étirement ([rapport 30](30_presse_taille_reglages.md)) si `version()` ≥ `0x0F01` : sinon, même programme à taille fixe.

**Fini quand** on range toute une carte à la souris, sans jamais ouvrir le Terminal, et sans jamais perdre un fichier par un clic malheureux.

## 1. Ce que l'on voit

```
+--------------------------------------------------+
| ^  /PROJETS                                      |   le chemin ; « ^ » remonte
|--------------------------------------------------|
| [D] SAUVE                              dossier   |
| [C] CUBE.C                               1 204   |
| [P] CUBE.IRX                             1 724   |  <- ligne choisie
| ...                                              |
|--------------------------------------------------|
| Ouvrir Copier Couper Coller Renommer Suppr. +Doss|
|--------------------------------------------------|
| 3 choisis, 4 132 octets          12 Mo libres    |
+--------------------------------------------------+
```

- 440 × 380 à l'ouverture. Dossiers d'abord, puis fichiers, par ordre alphabétique. Une petite icône de 16 × 16 par genre : dossier, programme, texte, image et vidéo, objet 3D, autre.
- Tailles exactes, sur 32 bits. 400 entrées au plus par dossier ; au-delà : `400 premiers sur N`.
- `fichiers [DOSSIER]` ouvre ce dossier, sinon le dossier courant. Plusieurs fenêtres à la fois : plusieurs fois le programme.
- La place libre est comptée par tranches, sans figer la fenêtre (`place_carte`).

## 2. Choisir et ouvrir

- Clic : choisit la ligne. Ctrl + clic : ajoute ou retire. Maj + clic : jusque-là. Clic dans le vide : rien de choisi. Molette, flèches, Page haut, Page bas, Début, Fin ; Maj + flèches étend le choix ; Ctrl+A : tout.
- Double clic (deux appuis en moins de 400 ms sur la même ligne) ou Entrée : ouvre. Retour arrière : dossier parent, et le dossier que l'on quitte y est choisi.

| Fichier | Ce qui s'ouvre |
|---|---|
| dossier | ce dossier, dans la même fenêtre |
| `.IRX` | le programme, avec ce dossier pour dossier courant ; ceux de `/BIN` : refusés, `se lance depuis le Terminal` |
| `.TXT .C .H .S .SH .ASM` | `EDIT.IRX` |
| `.IMA .IMV` | `MEDIAS.IRX` |
| `.OBJ .V3D` | `VOIR.IRX` ; sans lui, `MODELE.IRX` pour un `.OBJ` |
| autre | rien : `pas de programme pour NOM` |

Programme absent ou pas de place : un message en bas, rien d'autre.

## 3. Agir

| Bouton | Clavier | Effet |
|---|---|---|
| Copier, Couper | Ctrl+C, Ctrl+X | retient le choix ; rien ne bouge avant « Coller » |
| Coller | Ctrl+V | copie ou déplace **dans le dossier montré** |
| Renommer | F2 | une seule ligne choisie ; le nom s'écrit sur la ligne ; Entrée valide, Échap annule |
| Suppr. | Suppr | demande **toujours** |
| + Doss. | F7 | nouveau dossier, nom écrit sur la ligne |
| | F5 | relit le dossier |

- La liste retenue est à cette fenêtre. Glisser un choix sur un dossier de la liste, ou sur « ^ » : le déplace. Ctrl tenue au lâcher : le copie. Le geste part après 4 px.
- **Copier un dossier** copie tout ce qu'il contient ; **supprimer un dossier plein** aussi supprime tout, après une question qui dit combien de fichiers et de dossiers. Le parcours tient dans 8 niveaux, sans récursion sur les tampons.
- **Remplacer** : si des noms existent déjà, une seule question avant de commencer : `3 fichiers existent déjà : Remplacer, Passer, Annuler`. Un dossier du même nom est complété, jamais effacé.
- Coller dans le même dossier après « Copier » : la copie s'appelle `NOM~1.EXT`, `NOM~2.EXT`… (base coupée pour tenir en 8).
- Refusé, avec un message : un dossier dans lui-même ou dans un de ses descendants ; un nom invalide ; `/BIN` et `IRCHYS.IMX` à supprimer, renommer ou déplacer sans une question de plus qui dit ce que c'est.

## 4. Ne rien perdre

- Une copie passe par un fichier fermé juste, ou abandonné (`fichier_op(5)`) : jamais de fichier à moitié écrit sous le bon nom.
- Déplacer dans la même carte est un `renommer` : rien n'est recopié. En cas de remplacement, l'ancien n'est supprimé que juste avant.
- Un long travail avance par tranches : une barre d'avancement avec le nom, `Échap` ou « Arrêter » entre deux tranches, **le bureau vivant**. Le fichier en cours est abandonné, ceux déjà faits restent, et le message dit combien.
- Règle du système : pas d'`evenement()` avec un fichier ouvert. Un gros fichier se copie donc soit en gardant la main (moins de 0,3 s d'affilée), soit en rouvrant à la bonne place, comme `medias.c` lit ses secteurs. **À choisir après mesure**, et à écrire ici.
- **Choisi (29/12, mesuré dans l'émulateur)** : reprise au milieu d'un fichier. Le flux d'**écriture** du moniteur reste ouvert d'une image à l'autre (exception à la règle ci-dessus), et la source est lue secteur par secteur par le programme, comme `medias.c` : aucun flux de lecture ne reste ouvert. Par image : 12 ms de travail au plus.
  - Pourquoi c'est permis : tant qu'un flux d'écriture est ouvert, le noyau rend `-9` à toute autre écriture, suppression ou renommage, et `outil()` ne lance rien. Ni la source ni le dossier d'arrivée ne changent. À chaque reprise le programme vérifie que le flux est le sien (`X_WON`, `FS_LEN`, `W_FC`), sinon il s'arrête.
  - Contrepartie : pendant une copie, un autre programme qui veut écrire reçoit « occupé » (l'éditeur garde son texte) ; `cc` au Terminal ne se lance pas.
  - Mesure : 2 Mo en 17,3 s (119 Ko/s) seul, 21,3 s (96 Ko/s) avec Lune en jeu ; Lune reste à 30 images par seconde, son rythme sans copie. Garder la main pour ces 2 Mo aurait figé le bureau 17 s.
- Arrêt du système pendant un travail : `arret(ARRET_RETIENS)` ([rapport 11](11_arret.md)).
- Première erreur (carte pleine, carte retirée) : on s'arrête, on dit le fichier et la raison.

## 5. Place

Une banque de code si possible (8 192 mots) ; sinon deux ([rapport 16](16_deux_banques_de_code.md)). La liste des noms va dans une banque de données à part (`banque(0)`).

## 6. Vérifications

- Carte relue par `mtools` et `fsck.fat` après **chaque** opération, comparée à un modèle Python ; 300 opérations au hasard.
- Carte pleine au milieu d'une copie ; Échap à chaque moment ; fichiers de 0, 1, 511, 512, 513 octets et de 2 Mo ; dossiers sur 8 niveaux ; 400 et 401 entrées ; deux fenêtres sur le même dossier, dont une y supprime ce que l'autre montre.
- Chaque ligne des tableaux des §2 et §3 à la souris et au clavier. Lune ouverte pendant une copie de 2 Mo : images par seconde.

## 7. Résultat des bancs (29/12/2026)

`tests/apps/scenarios_fichiers.py`, écrit sans lire le programme : 53 scénarios, **2 816 vérifications justes sur 2 817**, carte émulée v2lv. Aucun fichier perdu, aucun fichier à moitié écrit sous son nom, y compris carte pleine, carte retirée, arrêt à chaque moment et 300 opérations au hasard.

- Copie : 2 Mo en 18 s, bureau vivant. 401 petits fichiers : 54 s ; leur suppression : 29 s.
- **Carte retirée pendant un déplacement qui remplace** : l'ancien fichier peut n'être plus que sous `~R0.TMP`, dans le dossier d'arrivée. Le message le dit.
- Une carte retirée en pleine écriture garde quelques clusters perdus : `fsck` les rend, sur le Mac.

## 9. Après le premier essai sur les vraies cartes (29/12/2026)

Deux défauts trouvés par Téo en écrivant un nom :

- **Le curseur ne bougeait pas.** ← → Début Fin le bougent ; on insère à sa place ; Retour arrière efface le caractère d'avant, Suppr celui d'après. Suppr avec le curseur à la fin efface tout, comme avant. Code commun : `lib/saisie.h`.
- **« nom invalide » ne disait pas pourquoi.** `ESSAI_TEST` a dix lettres. Message : `nom invalide : 8 lettres, puis .ABC (3 au plus)`. Il reste `nom invalide` pour un nom vide ou un caractère interdit, que l'état a déjà nommé.

Le même curseur est dans les autres champs d'une ligne : Dessin (dialogues et texte sur la feuille), Débogueur (ligne du bas), éditeur (chercher, remplacer, numéro de ligne) et le nom de fichier du modeleur, où Suppr au bout ne vide pas le nom (rapport 19). Au bout du texte, rien ne change à l'écran ; dans le texte, un trait mince.
