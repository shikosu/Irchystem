# Rapport 11 : éteindre Irchystem sans rien perdre

> Statut : **v1.1 — 26/12/2026, fait et essayé sur la carte** (Téo : « tout marche, l'arrêt et les touches sont ok »), d'après ses choix du même jour (§1). Fiche : [fiche_essai_arret.md](fiche_essai_arret.md).

## 0. Ce qui est en danger, et ce qui ne l'est pas

- Le noyau écrit tout de suite sur la microSD : il ne garde aucune donnée en attente d'un appel à l'autre (`os/fat.c`).
- **Danger 1** : couper le courant ou retirer la carte **pendant** une écriture (`cp`, `cc`, un enregistrement).
- **Danger 2** : perdre un texte pas enregistré dans l'éditeur. « Quitter Irchystem » laisse 1 seconde à l'éditeur, puis le ferme de force.
- L'IM-1 ne peut pas couper son alimentation : « éteindre » amène à un état où débrancher ne risque rien.

## 1. Les choix de Téo (26/12)

| # | Choix |
|---|---|
| E1 | « Éteindre » dans le menu du fond **et** une commande `eteindre` |
| E2 | un texte pas enregistré : l'éditeur demande, l'arrêt **attend** la réponse ; Échap annule l'arrêt. « Quitter Irchystem » fait pareil |
| E3 | à la fin : un écran d'arrêt ; plus rien n'accède à la microSD ; S1 redémarre |
| E4 | retirer la microSD sans éteindre (`ejecter`, `monter`) : pas maintenant |

## 2. La fonction 59 : `int arret(int quoi)`

`version()` rend **0x0B01**.

| `quoi` | Effet | Rend |
|---|---|---|
| 0 `ARRET_ANNULE` | annule l'arrêt demandé, à l'étape 1 (§3), ou à l'étape 2 si un programme marqué la retient | 0, ou −10 s'il n'y a rien à annuler |
| 1 `ARRET_ETEINT` | demande d'éteindre ; rend la main tout de suite, l'arrêt commence à l'image suivante | 0, ou −9 si un arrêt est déjà à l'étape 2 |
| 2 `ARRET_RETIENS` | « j'ai un travail pas enregistré » : une marque sur la place de l'appelant ; sans effet s'il n'a pas de fenêtre (il ne pourrait rien demander) | 0 |
| 3 `ARRET_LAISSE` | enlève cette marque | 0 |
| autre | rien | −10 |

La marque disparaît avec le programme (fin normale ou forcée), ou quand il ferme sa dernière fenêtre.

## 3. Le déroulement

Le même pour « Éteindre », `eteindre` et « Quitter Irchystem » ; seule la fin change.

1. **Étape 1 : les programmes marqués.** S'il y en a, le noyau en prend un, va sur le bureau de sa fenêtre, la met devant et active, et lui envoie `FERMER`. Il attend **sans limite de temps** : pendant ce temps, le bureau marche normalement et aucun autre programme n'est fermé. Quand ce programme est fini ou n'est plus marqué, il passe au suivant. Redemander l'arrêt pendant cette étape renvoie `FERMER` au programme attendu ; si l'une des deux demandes est « Quitter » et l'autre « Éteindre », la dernière compte.
2. **Annulation** : `arret(0)` remet tout comme avant la demande. Aucun programme n'a été fermé, sauf ceux auxquels Téo a déjà répondu.
3. **Étape 2 : tous les autres.** `FERMER` à toutes les fenêtres, 60 images pour finir, puis arrêt forcé, comme aujourd'hui. On ne peut plus lancer de programme (`lancer`, `outil`, `plein`). Si un programme pose sa marque à ce moment-là (une touche tapée juste avant), le noyau l'attend aussi, sans limite, et `arret(0)` annule encore ; les autres programmes sont alors déjà fermés.
4. **Une écriture en cours** (flux d'écriture du moniteur encore ouvert) est **abandonnée** proprement, comme `fichier_op(5)` (rapport 08, T22) : l'ancien fichier reste entier.
5. **Fin.** « Quitter » : retour au moniteur, comme aujourd'hui. « Éteindre » : l'écran d'arrêt.

**L'écran d'arrêt** : 1280 × 720, fond `FOND_`, deux lignes centrées en noir : `Irchystem est arrêté.` et `Tu peux débrancher l'IM-1 ou retirer la microSD. S1 : redémarrer.` Pas de fenêtre ni de pointeur. Il ne s'affiche qu'une fois la dernière écriture finie (la carte ne répond plus « occupée »). Ensuite le noyau ne touche plus jamais à la microSD. Il a remis à 0 `SD_OK` et `FS_OK` du moniteur, qui les garde après un reset : une carte retirée puis remise est ainsi réinitialisée quand on appuie sur S1.

## 4. Le menu et la commande

- Menu du fond : `Éteindre` sur une ligne de plus, **après** `Quitter Irchystem`. Toujours 16 programmes au plus.
- `/BIN/ETEINDRE.IRX` : `eteindre`, sans argument, sinon « trop d'arguments » et code 2. Elle appelle `arret(1)`, n'écrit rien et rend 0.
- `aide` : `eteindre` dans la liste courte, une section `@eteindre` dans `os/aide.txt`.

## 5. L'éditeur

- Il pose la marque quand son texte devient modifié, et l'enlève quand il est enregistré.
- `FERMER` avec un texte modifié : `Enregistrer ? o / n / Échap`, comme aujourd'hui.
- `o` : enregistre et finit ; si l'enregistrement échoue (carte pleine), il reste ouvert et appelle `arret(0)`. `n` : finit. Échap : `arret(0)`, et l'on revient au texte.
- Fermé par le menu de sa fenêtre, sans arrêt demandé : rien ne change (`arret(0)` rend −10, sans effet).

## 6. Limites

- Débrancher ou appuyer sur S1 **sans** éteindre reste risqué pendant une écriture : aucun programme ne peut l'empêcher.
- `cc`, `as` et `cp` gardent la machine : le menu ne s'ouvre qu'une fois la compilation ou la copie du fichier finie. Un `cp` n'est donc jamais coupé au milieu d'un fichier par l'arrêt.
- Si la microSD reste « occupée » sans fin (en panne), l'écran d'arrêt ne s'affiche pas : il ne doit jamais dire à tort qu'on peut la retirer.

## 7. Bancs (S100 à S103)

| Banc | Contenu |
|---|---|
| S100 | « Éteindre » par le menu et par `eteindre` : écran d'arrêt exact, tous les programmes finis, plus aucun accès à la microSD ensuite, reset : Irchystem repart ; `fsck.fat -n` propre |
| S101 | éditeur modifié : l'arrêt attend (plus de 60 images), les autres fenêtres restent ; Échap annule ; `n` ; `o`, et le fichier est enregistré ; éditeur sur un autre bureau ; deux éditeurs ; carte pleine |
| S102 | « Quitter Irchystem » : même attente, puis retour au moniteur |
| S103 | arrêt pendant un `cp` d'un gros fichier vers un fichier qui existe : ancien fichier intact, `fsck.fat -n` propre ; les codes de retour de `arret()` |

## 8. Résultats (26/12, dans l'émulateur)

- Régression complète sur les quatre cartes (9, 10, v2, v2 avec `LINE_V`) : 73 lancements, tous bons. S100 à S103 : 536/536 et S95 à S99 : 275/275 sur chaque carte.
- **Contrôles négatifs** (le banc échoue, comme voulu) : sans la remise à 0 de `SD_OK` et `FS_OK`, Irchystem ne repart pas avec une carte retirée puis remise (S100g) ; sans l'attente des programmes marqués (S101, S102, S103b) ; sans l'abandon d'une écriture ouverte, 9 clusters perdus (S103d à f) ; sans l'annulation à l'étape 2 (S103h).
- S87e vérifiait l'ancienne règle (« Quitter » fermait l'éditeur modifié sans demander) : réécrit d'après E2.
- `arret()` est dans `lib/arret.h`, à inclure après `irx.h` : le Terminal a déjà une variable de ce nom.
- **Pas vérifié** : S1 ou une coupure de courant pendant une écriture.
