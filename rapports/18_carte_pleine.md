# Rapport 18 : la carte pleine sans gel

> Contrat. Statut : **v0.2 — 27/12/2026**, demandé par Téo (« corrige le gel quand la carte est pleine »), choix P1. Écrit et vérifié dans l'émulateur (§8) ; essai sur la carte attendu : [fiche_essai_pleine_gif.md](fiche_essai_pleine_gif.md).

## 1. Le problème

Pour écrire, il faut un cluster libre. Le moniteur (op 9) et le noyau (`fa_alloue`) le cherchent en lisant la FAT, secteur par secteur, depuis `FS_HINT`. `FS_HINT` revient à 2 à chaque montage.

Carte de Téo : 7,9 Go, clusters de 4 Ko, donc ≈ 1,93 million de clusters et ≈ 15 100 secteurs de FAT. Un essai qui échoue fait **deux** parcours : un pour trouver les derniers clusters libres, un pour constater qu'il n'y en a plus. Puis il rend ses clusters, et l'essai suivant recommence tout. Relevé de Téo : un peu moins d'une minute, écran figé.

Dans l'émulateur, un parcours coûte environ 2,75 ms par secteur, alors que le compte de `df` (`place_carte`) coûte 0,88 ms.

## 2. Choix de Téo

| # | Choix |
|---|---|
| P1 | pendant l'attente qui reste, le pointeur devient une **montre** ; elle ne suit pas la souris |

## 3. Ce que fait le noyau (`version()` = 0x0D01)

1. **Il cherche lui-même, vite.** Avant chaque écriture qui aura besoin d'un cluster, `FS_HINT` est placé sur un cluster libre : le moniteur le trouve au premier coup. Objectif : 1 ms par secteur au plus dans l'émulateur.
2. **Il retient ce qu'il sait.**
   - Des clusters rendus (fichier effacé, remplacé, écriture abandonnée, dossier enlevé) ramènent la recherche sur eux : ils sont trouvés tout de suite.
   - Après un parcours complet sans rien trouver, il sait exactement ce qui est libre : rien, puis ce qui est rendu ensuite. Tant que ce compte est nul, une écriture est refusée **sans lire la FAT**.
3. **Dans le doute, il oublie** et refait un parcours : carte montée de nouveau ou changée, retour d'`outil()` ou de `plein()`, erreur de lecture. Il ne refuse **jamais** une écriture qui tiendrait, et n'écrit jamais dans un cluster pris.

**Fonction 60**, `int ecrire_carte(int *adr, int mode, int n)` : l'op 9 du moniteur, mêmes arguments et même résultat, avec la recherche du noyau avant. S'il n'y a plus de place : l'erreur « carte pleine » du moniteur, sans l'appeler. La libc des `.IRX` (`videfic`), `cp` et le Terminal l'utilisent à la place d'`apific(9, …)`. Avec un noyau d'avant 0x0D01, ils gardent l'op 9.

Un programme déjà compilé marche comme avant. Il profite déjà du point 1 pour son premier cluster (le noyau place `FS_HINT` à la création du fichier), et du reste une fois recompilé.

## 4. La montre

- Pendant une recherche qui dure plus de 300 ms, le pointeur devient une montre de 12 × 17 au plus, au même endroit. La flèche revient à la fin, avec ou sans erreur.
- Rien d'autre ne change à l'écran, même si le programme était en train de dessiner. Pas de montre en plein écran.
- `df` la montre aussi : il lit la même FAT.
- Mouvements de souris et touches pendant l'attente : comme aujourd'hui.

## 5. Ce qui doit rester vrai

- T22 (rapport 08) : l'ancien fichier intact octet pour octet, aucun cluster perdu, les copies de la FAT égales.
- Les messages et les codes ne changent pas.
- Une écriture sur une carte presque vide n'est pas plus lente (5 % au plus sur `cp` d'un fichier de 256 Ko).
- Une coupure au milieu ne fait pas pire qu'avant.

## 6. Temps visés, carte de la taille de celle de Téo

| Essai | Avant (émulateur) | Visé |
|---|---|---|
| 1er refus après un démarrage | ≈ 85 s | 15 s au plus |
| refus suivants | ≈ 85 s | 1 s au plus, plus l'écriture des clusters qui restent |
| 1re écriture qui tient, place libre au bout | ≈ 41 s | 15 s au plus |

## 7. Bancs : S112 et suivants

Écrits d'après ce contrat, sur des cartes à petits et à gros clusters, avec une FAT aussi longue que celle de Téo au moins une fois. Au moins : les temps du §6 ; carte pleine, puis `rm`, puis une écriture qui tient ; pleine, puis remplacement par plus petit ; pleine, puis `mkdir` ; clusters libres éparpillés, un seul au tout début ou à la toute fin ; suites tirées au hasard de créations, effacements, remplacements et échecs, comparées à un modèle ; `cc` au milieu ; microSD changée après `eteindre` ; un programme d'avant (op 9) mêlé aux nouveaux ; la montre et son retour.

## 8. Résultats (27/12/2026, émulateur seulement)

**Écart avec le §3, accepté** : au lieu d'un compte, le noyau garde **un bit par secteur de FAT** (« ce secteur a peut-être un cluster libre »), dans la banque 45 du CPU. Un parcours ne relit donc que les secteurs utiles. Le noyau finit en `0x77EF` : environ 1 040 mots libres.

| Essai, FAT de 15 100 secteurs | Avant (0x0C02) | 0x0D01 |
|---|---|---|
| 1er refus après un démarrage | 84 s | 13,0 s |
| refus suivants | 84 s | 0,25 s (0,38 s par `cp`) |
| 1re écriture qui tient, place libre au bout | 42 s | 12,9 s |
| `cp` de 256 Ko, carte presque vide | 3,38 s | 3,40 s |

- S112 à S126 (`scenarios13.py`, écrits d'après ce contrat seul) : 852/852 sur la carte 10, 849/849 sur les cartes 9, v2 et v2 avec `LINE_V`. Treize erreurs mises exprès dans le code : toutes détectées. Avec le noyau 0x0C02, les temps et la montre échouent, l'intégrité passe.
- Régression : 105 suites sur 105 (les quatre cartes). Modeleur 3D (étape 5a) sur ce noyau : ses huit bancs à 0 échec.
- Pas vérifié : le temps sur la vraie microSD ; une coupure de courant n'est essayée qu'avec des copies de la carte émulée.
- Connu, comme avant : une microSD changée à chaud sans `eteindre` répond « erreur » jusqu'à S1.
