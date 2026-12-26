# Fiche d'essai : le Terminal confortable

Cette fiche essaie le rapport 10 sur la vraie machine. Compte dix minutes. Dans l'émulateur, tout passe.

**Cartes chargées** : les mêmes (`es_souris.fs`, `gfx_v2_lignev_720.fs`, `cpu_rapide_vid0.fs`). Rien de nouveau à charger.

## 0. Mettre les fichiers sur la microSD

Mets la microSD dans le Mac :

```
cd ~/Documents/Irchystem
cd build/carte_sd && shasum -a 256 -c ../carte_sd.sha256 && cd ../..
cp -RX build/carte_sd/ /Volumes/IM1/
dot_clean /Volumes/IM1
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/carte_sd.sha256; cd ~/Documents/Irchystem
diskutil eject /Volumes/IM1
```

Chaque ligne des deux vérifications doit finir par `OK`. Si la première a une erreur, ne copie rien. Remets la carte dans l'IM-1 et appuie sur S1.

## 1. Le bureau est comme avant

La police du noyau a changé de place en mémoire : c'est ici qu'un défaut se verrait.

1. Ouvre deux ou trois fenêtres et fais-les se chevaucher. **Attendu** : tous les textes sont nets, même coupés par un bord.
2. Tape `mem`. **Attendu** : `pile du noyau` au-dessus de 2000 mots.

## 2. Page haut

1. Tape `cat aide.txt`. Appuie plusieurs fois sur Page haut, puis sur Page bas. **Attendu** : le texte remonte puis revient, sans trou ni ligne en double.
2. Remonte, puis tape une lettre. **Attendu** : on revient en bas, et la lettre est là.

## 3. Tab

1. `cat ai` puis Tab. **Attendu** : `cat aide.txt `
2. `hexd` puis Tab. **Attendu** : `hexdump `
3. `c` puis Tab. **Attendu** : la liste des commandes en c, puis ta ligne.

## 3 bis. Flèches gauche et droite (ajoutées le 26/12)

1. Tape `eco bonjour`, sans Entrée. Appuie sur ← : le curseur recule d'une lettre à chaque appui.
2. Reste appuyé sur ← : après un court instant, il recule tout seul et s'arrête à `irchystem>`. Reste appuyé sur → : il revient au bout.
3. Place le curseur sur le `o` de `eco`, tape `h`, puis Entrée, sans revenir au bout. **Attendu** : `bonjour`.

## 4. Les jokers, `rm` et `cp`

Dans un dossier neuf, pour ne rien risquer :

```
mkdir essai
cd essai
echo un > a1.txt
echo deux > a2.txt
echo trois > b.txt
ls a*
cat *.txt
rm a*
```

1. **Attendu** : `ls` montre `A1.TXT` et `A2.TXT` ; `cat` écrit un, deux, trois.
2. `rm` demande `effacer 2 fichiers ? o/n`. Réponds `n`, puis `ls` : les trois fichiers sont là.
3. Refais `rm a*` et réponds `o`. **Attendu** : il ne reste que `B.TXT`.
4. `cp` et `mv` demandent avant de remplacer. Tape :

```
mkdir sauve
cp *.txt sauve
cp *.txt sauve
```

   **Attendu** : la première copie ne demande rien ; la seconde demande `remplacer 1 fichier ? o/n`. Réponds `n` : `rien n'est copié`. Puis `cp -f *.txt sauve` ne demande rien.
5. Pour finir : `rm sauve/b.txt`, `rmdir sauve`, `rm b.txt`, `cd ..`, `rmdir essai`.

## 5. À me renvoyer

```
1) bureau :        2) mem, pile du noyau :
3) Page haut :     4) Tab :
5) jokers, rm, cp :  6) quelque chose de lent ou de bizarre :
7) choix N1 à N9 du rapport 10 (N7 est fait) :
```

## 6. Résultats du 26/12, sur la vraie machine

| Essai | Résultat |
|---|---|
| Version sur la microSD | `aide cp` montre `cp [-f] SOURCE DEST` : c'est la 1.1 |
| §1 Bureau | textes nets |
| §1 `mem` | 2 133 mots de pile jamais touchés (3 programmes, 4 fenêtres) |
| §2 Page haut | on remonte jusqu'en haut ; une lettre tapée ramène en bas |
| §3 Tab | bon ; environ une demi-seconde (estimée à l'œil) avant la réponse |
| §4 Jokers, `rm`, `cp` | bon, les fichiers se créent et s'effacent bien |
| §3 bis Flèches ← et → (version 1.2, même jour) | « tout marche » |

`TRASHE~4/` dans une liste : c'est `.Trashes`, un dossier caché du Mac. Il ne gêne pas.
