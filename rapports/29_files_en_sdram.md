# 29. Les files d'événements en SDRAM (lot S0)

**v1.0, 28/12/2026.** Contrat du lot S0 du [rapport 28](28_os_complet.md). But : rendre de la place au noyau, **sans aucun changement pour les programmes**.

**Fini quand** `__end` a baissé d'au moins 4 500 mots, et que toute la régression donne les mêmes résultats qu'avant.

## 1. Ce qui change

| Point | Règle |
|---|---|
| Place | les événements (7 mots) et leur numéro d'ordre vont dans la **banque 46**, fenêtre *f* en `256 f` : 32 places de 8 mots. 5 120 mots sur 8 192 |
| Accès | par `BANK1`, comme la banque 45 (`os/fat.c`) : l'ancienne valeur est remise avant de sortir de la fonction, et avant tout appel qui peut rendre la main |
| Reste en RAM | par fenêtre : le nombre d'événements, `plein`, et ce qui évite de lire la SDRAM à chaque tour (au moins le numéro d'ordre du plus ancien, pour `cherche`) |
| Forme | file circulaire conseillée : retirer le plus ancien ne doit plus recopier la file |

## 2. Ce qui ne change pas

Toutes les règles du rapport 05 §8 et du rapport 13 §2 : 32 places ; ordre d'arrivée, entre les fenêtres d'un programme aussi ; un seul `IMAGE` en attente ; un `BOUGE` remplace celui qui est **en dernier** dans la file s'il a les mêmes boutons, et prend un nouveau numéro d'ordre ; les crans de `MOLETTE` s'ajoutent de la même façon, et une somme nulle retire l'événement ; un `BOUGE` ou un `MOLETTE` qui ne remplace rien n'entre que s'il reste 17 places ; « file pleine » écrit une fois sur l'UART, puis de nouveau seulement après que la file s'est vidée en entier (`plein`) ; un `FERMER` en attente protège un programme du ralenti (rapport 26 §4.3). `version()` reste `0x0E01`, et la table des fonctions ne bouge pas.

## 3. Pièges connus

- Les fonctions `n_…` tournent sur la pile **du programme**, dans sa banque de données (`BANK0`) : l'événement rendu s'écrit donc par `BANK0` pendant que la file se lit par `BANK1`. Ne pas toucher à `BANK0`.
- Une chaîne passée par un programme peut être dans sa banque de code : ne pas la lire pendant que `BANK1` désigne la banque 46.
- Au départ, la SDRAM contient n'importe quoi : une file ne se lit que d'après le compte gardé en RAM.
- `outil()` et `plein()` mettent le noyau de côté : vérifier que `CC.IMX`, `AS.IMX`, `GIF.IMX`, `PLAY.IMX` et `FILM.IMX` n'écrivent pas dans la banque 46. Sinon, la file se perd au retour.
- `tests/noyau/mac_essai.c` lit `fens[k].ev` directement : il doit continuer à compiler, avec un tableau ordinaire à la place de la banque hors de l'IM-1.

## 4. Vérifications

- Un modèle Python de la file, écrit d'après ce contrat, comparé au noyau sur des suites au hasard : `BOUGE`, `APPUI`, `LACHE`, `TOUCHE`, `MOLETTE`, `IMAGE`, sur plusieurs fenêtres d'un même programme, avec un programme lent.
- File pleine, puis vidée ; fenêtre fermée avec des événements en attente, puis son numéro repris ; événements en attente pendant un `cc`.
- Bancs du lot : `tests/os/scenarios_files.py`, F01 à F07, 134 vérifications, 0 échec sur le noyau d'avant ; trois fautes volontaires (ordre inversé, `IMAGE` en double, seuil 16) sont détectées.
- Régression : `outils/bancs_par.py`.
- Temps : images par seconde de Lune et Vague ensemble, avant et après.
