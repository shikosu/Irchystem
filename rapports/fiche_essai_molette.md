# Fiche d'essai : la molette

Compte quinze minutes. Deux choses changent : le **bitstream de la carte E/S** (`es_molette.fs`) et les **fichiers de la microSD** (noyau `0c01`). Les cartes CPU et graphique gardent leurs bitstreams. Contrat : [13_molette.md](13_molette.md).

## 1. La souris envoie-t-elle sa molette ?

**Fait le 26/12 : oui**, rapports de 4 octets, 1 par cran, vers soi = − (`F006` = `FFFB` après environ 5 crans). Passe à la §2. Pour mémoire : Charge `es_molette.fs`, appuie sur S1 de la carte CPU, puis sur une touche dans la première seconde : tu restes au moniteur (`>`). Bouge la souris, tourne de trois crans vers l'avant, puis tape `R F006` et `R F007`.

| Ce que tu lis | Ce que ça veut dire |
|---|---|
| `F006` différent de `0000` | elle l'envoie : continue |
| `F006: 0000`, et `F007` finit par `3` | elle ne l'envoie pas dans ce mode USB : **arrête-toi là** et préviens Claude |
| `F007: 0000` | aucun rapport : bouge la souris et recommence |

**Note combien `F006` augmente pour un seul cran.** Attendu : 1. Certaines souris comptent 2 ou plus, ou l'inverse.

## 2. Les programmes

Lance Irchystem. `version` doit donner `noyau 0c01`.

| # | Fais | Attendu |
|---|---|---|
| 1 | Terminal : `aide`, puis `ls`, puis la molette vers l'avant | le texte remonte de 3 lignes par cran |
| 2 | Molette vers toi | il redescend, et s'arrête en bas |
| 3 | Remonte, puis tape une lettre | la vue revient en bas |
| 4 | `edit aide.txt`, molette vers toi | le texte descend ; le curseur reste sur sa ligne et sort de la vue |
| 5 | Tape une flèche | la vue revient sur le curseur |
| 6 | Défile, puis clique dans le texte | le curseur vient là où tu as cliqué, sans saut |
| 7 | Clique dans le Terminal, puis pose le pointeur sur l'éditeur **sans cliquer**, et tourne | l'éditeur défile, le Terminal garde le clavier |
| 8 | Pointeur sur le fond bleu, ou sur une barre de titre | rien ne bouge |
| 9 | Médias, dans un dossier qui a plus de fichiers que la fenêtre n'en montre | la liste défile, la ligne choisie ne change pas |
| 10 | Lune, molette vers l'avant puis vers toi, avant et pendant une partie | zoom, 3 crans de chaque côté ; le module et l'aire restent visibles |
| 11 | Tourne très vite dans l'éditeur | ça suit sans se bloquer |

## 3. Si quelque chose ne va pas

- La souris ou le clavier ne marchent plus : recharge `build/es/es_souris.fs` à la place de `es_molette.fs`. Irchystem marche avec les deux ; sans la nouvelle carte E/S, la molette ne fait rien.
- Le sens est inversé, ou ça va trop vite : note-le, ça se règle dans le noyau.

## 4. À me renvoyer

```
2) numéros qui ne marchent pas :
3) vitesse (3 lignes par cran) : bien / trop lent / trop vite
4) quelque chose de lent ou de bizarre :
```

**Résultat du 26/12/2026** (Téo) : « la molette marche partout, la vitesse est bien ».
