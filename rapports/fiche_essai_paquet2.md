# Fiche d'essai : le second paquet (noyau `0f04`)

**Essayé par Téo sur les vraies cartes le 29/12/2026 : « tout est bon ».**

Seulement les nouveautés, 10 minutes. Les trois séries de la [première fiche](fiche_essai_os_complet.md) sont réussies en `0f03`. **Seuls les fichiers de la microSD changent**, aucun bitstream.

## 0. Installer

`eteindre`, microSD dans le Mac, puis dans le dossier décompressé :

```bash
sh installer.sh
```

Il sauvegarde toute la carte dans un **nouveau** dossier de `Documents`, copie, vérifie, éjecte. Attends « C'EST BON ». Le modeleur à 512 faces fait maintenant partie du paquet.

## 1. Les corrections

| # | Fais | Attendu |
|---|---|---|
| 1 | `version` | `noyau 0f04` |
| 2 | `edit suivre.c`, garde ↓ puis → appuyées | après une demi-seconde environ, le curseur file ; il **s'arrête net** quand tu lâches |
| 3 | Dans l'éditeur, garde une lettre, puis Retour arrière | les lettres s'ajoutent, puis s'effacent |
| 4 | Fichiers : `+Doss.`, tape `ESAI`, ← deux fois, `S`, Entrée | `ESSAI` |
| 5 | `+Doss.`, `ESSAI_TEST`, Entrée | le message dit la règle : 8 lettres, puis .ABC ; Échap |
| 6 | Dessin, Ctrl+S : écris un nom, bouge avec ← et → | le curseur bouge |
| 7 | Lune et le serpent, une touche tenue | comme avant |

## 2. La vidéo en vrai 640 × 360

Deux films de quelques secondes sont dans `/FILMS` : `TEXTE.IMV` et `LAPIN.IMV` (extrait de *Big Buck Bunny*, © Blender Foundation, CC BY 3.0).

| # | Fais | Attendu |
|---|---|---|
| 8 | `medias films/texte.imv &` | un texte **net** qui défile, avec le son |
| 9 | `medias films/lapin.imv &` | l'extrait, sans saccade ni trou dans le son |
| 10 | Le même, avec Lune, Vague et Horloge ouvertes | quelques images sautées au plus, son sans trou |
| 11 | `play films/lapin.imv` | il te renvoie à `medias` |
| 12 | Une de tes anciennes vidéos | comme avant |

**9 et 10 sont les plus importants** : l'émulateur compte trop peu de temps pour les copies de la carte graphique.

Pour convertir ta propre vidéo, sur le Mac, depuis le dépôt :

```bash
python3 outils/mkimv3.py film.mp4 FILM.IMV --duree 30
```

## 3. À me renvoyer

Les numéros qui ne vont pas. Pour 9 et 10 : fluide, un peu saccadé, ou très saccadé ; le son coupe, ou non.
