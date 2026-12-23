# Fiche d'essai : `gif` et `play` depuis Irchystem

Cette fiche essaie le rapport 09 sur la vraie machine : jouer un GIF et une vidéo en plein écran depuis le Terminal, puis retrouver le bureau (§1 à §3), et la fenêtre « Médias » (§4). Dans l'émulateur, tout passe. Trois choses ne se voient que sur les cartes : **le son**, **l'image de `GIF` et `PLAY` avec le CPU en `vid0`**, et une vidéo jusqu'au bout.

C'est toi qui lances toutes les commandes. Claude n'en lance aucune.

**Cartes chargées** : celles de `fiche_essai_os.md` §0 (`es_souris.fs`, `gfx_v2_lignev_720.fs`, `cpu_rapide_vid0.fs`). Rien de nouveau à charger.

## 0. Mettre les fichiers sur la microSD

> **Le `GIF.IMX` de la carte doit être remplacé.** L'ancien écrase Irchystem et la machine redémarre. La copie ci-dessous le remplace. Elle garde tes `.IMA` et tes `.IMV`.

Mets la microSD dans le Mac (remplace `IM1` par le nom de ta carte si besoin) :

```
cd ~/Documents/Irchystem
cd build/carte_sd && shasum -a 256 -c ../carte_sd.sha256 && cd ../..
cp -RX build/carte_sd/ /Volumes/IM1/
dot_clean /Volumes/IM1
cd /Volumes/IM1 && shasum -a 256 -c ~/Documents/Irchystem/build/carte_sd.sha256; cd ~/Documents/Irchystem
ls /Volumes/IM1 | grep -i "\.im[av]"
diskutil eject /Volumes/IM1
```

- Les deux vérifications doivent finir par `OK` à chaque ligne. Si la première a une erreur, ne copie rien.
- `dot_clean` peut se plaindre de `.Spotlight-V100` et `.Trashes` : c'est normal.
- Le `ls` montre tes GIF et tes vidéos. Note les noms : sers-t'en à la place de `femme.ima`, `jami.imv` et `jami2.imv` si les tiens s'appellent autrement.

Remets la carte dans l'IM-1 et appuie sur S1.

## 1. Un GIF

Dans le Terminal :

| Tape | Tu dois voir |
|---|---|
| `version` | `noyau 0902`. Sinon, c'est l'ancien `IRCHYS.IMX` : refais la §0 |
| `gif femme.ima` | le GIF en plein écran, en boucle, sans déchirure |
| une touche (Espace) | le bureau revient avec ses fenêtres, et le Terminal écrit `FEMME.IMA : … 0 en retard (arrete)` |
| `gif femme.ima` encore, puis une touche | pareil |

## 2. Une vidéo avec le son

| Tape | Tu dois voir et entendre |
|---|---|
| `play jami.imv` | la vidéo en plein écran **avec le son** |
| une touche après une minute | le son s'arrête, le bureau revient, `0 en retard, 0 coupure(s) du son (arrete)` |
| `play jami2.imv` | la même chose en 65 536 couleurs (c'est `FILM.IMX` qui joue) |
| une touche | le bureau revient |

Quand tu as le temps, laisse une vidéo aller jusqu'au bout sans rien toucher : le bureau doit revenir tout seul.

## 3. Le bureau après

1. Tape `horloge &` puis `carre &` dans le Terminal (deux fenêtres s'ouvrent ; clique sur le titre du Terminal pour y revenir), puis lance `gif femme.ima` et arrête-le. Les deux fenêtres doivent être à leur place, et l'horloge repart.
2. Déplace une fenêtre à la souris, puis tape `ls`. Tout doit répondre.
3. `play femme.ima` doit répondre que ce n'est pas une vidéo, sans quitter le bureau.

## 4. La fenêtre « Médias » (partie B)

Refais d'abord la §0 : il faut le nouvel `IRCHYS.IMX` et `MEDIAS.IRX`.

| Fais | Tu dois voir |
|---|---|
| Clic sur le fond, puis `MEDIAS` dans le menu | une fenêtre avec tes dossiers, tes GIF et tes vidéos |
| Clic sur `FEMME.IMA` | une 2e fenêtre à côté ; les images défilent pendant le chargement (2 s dans l'émulateur), puis le GIF joue à sa vitesse |
| Déplace la fenêtre du GIF, tape `ls` dans le Terminal | tout répond pendant que le GIF joue |
| Clic sur une vidéo | plein écran avec le son ; une touche, et le GIF reprend dans sa fenêtre |
| Clic sur un GIF long (plus de 50 images) | la fenêtre dit qu'il est trop long ; un clic dedans le joue en plein écran |
| Échap dans la fenêtre du GIF | elle se ferme, la liste reste |
| `medias femme.ima &` dans le Terminal | le GIF seul, dans sa fenêtre |

Note le temps de chargement de `FEMME.IMA` si tu peux : la vraie microSD peut être plus lente que celle de l'émulateur.

## 5. Si quelque chose ne va pas

| Ce que tu vois | À faire |
|---|---|
| L'écran reste **noir** pendant `gif` ou `play jami.imv`, mais `play jami2.imv` marche | Le miroir de l'image en `vid0` est en cause. Recommence avec `cpu_rapide_vid1.fs` (fiche OS, §7) et dis-moi si l'image paraît |
| L'image est là, mais **pas de son** | Essaie la même vidéo au moniteur : Échap au démarrage, puis `RUN PLAY.IMX JAMI.IMV`. Dis-moi si le son y est |
| La machine **redémarre** après un GIF | L'ancien `GIF.IMX` est encore sur la carte : refais la §0 |
| L'écran reste **figé** après une touche | Note la dernière image et ce que tu as tapé, puis recharge les deux cartes, la graphique d'abord (fiche OS, §0) : après un blocage, S1 ne suffit pas |

## À renvoyer à Claude

- §1, §2, §3, §4 : OK ou non, et les lignes de bilan (`… en retard, … coupure(s) du son`).
- Le nom des fichiers essayés, et si une vidéo est allée jusqu'au bout.

## Résultats du 23/12 (d'après les messages de Téo)

| Partie | Résultat |
|---|---|
| A (§1 à §3) : plein écran | « tous les tests ont l'air bons » |
| B (§4) : fenêtre « Médias » | chaque ligne du tableau est bonne |
| Chargement de `FEMME.IMA` en fenêtre | « presque instantané » (2 s dans l'émulateur) ; pas chronométré |
| Vidéo jusqu'au bout, avec le son | bon, pas de souci |

Les noms des vidéos et les lignes de bilan n'ont pas été notés.
