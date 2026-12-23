# Irchystem — Rapport 00 : le plan

> Un système à fenêtres pour l'IM-1, avec souris, compilateur C maison et 3D en fil de fer.
> Statut : **v1.0 — 21/12/2026, validé par Téo**. État des étapes au §6 bis (22/12/2026, 09 h 30).

---

## 1. Décisions prises

| Sujet | Décision |
|---|---|
| Cible visuelle | le bureau de la capture COHERENT 4.2.14 : fenêtres grises, fond bleu, 3D en fil de fer |
| Langage | C maison, compilé **sur l'IM-1** |
| « From scratch » | oui, au maximum |
| Qui écrit | Claude ; Téo valide chaque étape et fait les essais sur les cartes |
| Applications | plusieurs fenêtres, chacune **rend la main à son tour** (pas d'interruptions) |
| Matériel | modifiable si le gain est réel |
| Souris | à fil |
| Clé USB | pas disponible pendant que l'OS tourne (clavier et souris prennent les deux ports) |
| Écran | HDMI de la carte graphique seulement |
| Date visée | avant le 4 janvier 2027 |

![Maquette du bureau](../maquettes/bureau_1280x720.png)

Cette image est dessinée par le modèle exact de la carte graphique, avec ses vraies commandes ([bureau.py](../maquettes/bureau.py)). Ce qu'on y voit est donc faisable. Les noms de fichiers et les tailles dans le terminal sont inventés.

---

## 2. Décisions validées le 21/12/2026

| # | Question | Choix | Pourquoi |
|---|---|---|---|
| D1 | Taille de l'écran | **1280 × 720 sans doublage** | C'est ce qui donne les lignes fines de la capture. Comparer avec [la version 640 × 360](../maquettes/bureau_640x360.png). Prix : environ 30 images/s pour une grande fenêtre 3D (§4) au lieu de 60 |
| D2 | Le compilateur | **Écrit dans son propre C, et optimisé pour l'IM-1 et sa carte graphique** (demande de Téo) | Voir §5. Remplace la décision D1 du rapport 08 d'IM-1 (« en assembleur ») et sa méthode de génération de code (§5.4, Small-C), trop lente |
| D3 | Modifications matérielles | les **trois** du §3 | Seule la première est indispensable |
| D4 | Base de départ | `usb-natif` et `mp4-animation` fusionnées, puis une branche `irchystem` dans IM-1 (dossier `~/Documents/IM-1-irchystem`) | `usb-natif` change la ROM du moniteur ; ton dossier `IM-1` n'est pas touché |

---

## 3. Le matériel à modifier

| # | Carte | Ajout | Gain | Si on ne le fait pas |
|---|---|---|---|---|
| H1 | E/S | **Souris** USB, et **état des touches** (enfoncée ou relâchée) | indispensable au bureau ; garder une touche appuyée dans un jeu | pas d'OS à souris |
| H2 | CPU | **Exécuter du code depuis la SDRAM**, avec un petit cache | chaque application a sa propre banque de 8 K mots de code : plus de conflit d'adresses, et on change d'application en écrivant un registre | OS et applications se partagent 27 648 mots |
| H3 | Graphique | Commande **« ligne entre deux sommets »** | la carte fait elle-même la rotation et la perspective du fil de fer, qu'elle sait déjà faire pour les triangles | le CPU calcule chaque point : plus lent, mais possible |

**H1.** Registres libres en `0xF003`–`0xF00F` : ils sont déjà dans le groupe envoyé à la carte E/S, donc la carte CPU ne change pas pour la souris. Point à surveiller : l'horloge USB n'a que 1,1 ns de marge à la dernière synthèse.

**H2.** Tu n'utilises plus le HDMI de la carte CPU. La version `CPU_VIDEO = 0` existe déjà et laisse 6 blocs BSRAM libres au lieu de 2 ; le cache devrait en prendre environ 3 **[À VÉRIFIER à la synthèse]**. Cette version n'a pas encore tourné sur ta carte.

**H3.** La carte graphique est à 62,9 % de logique pour un plafond fixé à 65 %. L'ajout réutilise les lignes et la géométrie existantes ; il n'est gardé que si la synthèse tient.

**Pas retenu :**
- **Interruptions** : inutiles si chaque application rend la main. Conséquence : une application bloquée fige le bureau, et il faut appuyer sur S1.
- **Bluetooth** : il faudrait écrire toute une pile radio (dongle, connexion, appairage) pour le même résultat qu'une souris à fil.
- **Textures** : la cible est en fil de fer.


### H4 : un processeur plus rapide

Aujourd'hui, une instruction prend 3 cycles (chercher, décoder, exécuter). Le nouveau cœur cherche la suivante pendant qu'il exécute celle-ci : 1 cycle par instruction, 3 pour `LW`. Gain calculé à partir de trois programmes : × 1,8 à × 2,3, en comptant 2 cycles par saut pris. Les programmes ne changent pas. Contrat : [rapport 03](03_processeur.md), avec H2, qui touche au même endroit.

**Idée pour plus tard** (Téo) : threads matériels ou 2e cœur. À trancher après les mesures du nouveau cœur (rapport 03 §5).

---

## 4. Le système

### Mémoire

```
 0x0000  moniteur (inchangé)
 0x1000  noyau d'Irchystem + bibliothèque graphique + piles       RAM rapide
 0x8000  écran texte, ROM d'extension (inchangés)
 0xA000  données de l'application en cours      = banque SDRAM de l'application
 0xC000  code de l'application en cours         = banque SDRAM de l'application (H2)
 0xE000  fenêtre sur la mémoire graphique
```

Changer d'application = changer `BANK0` et `BANK1`. Chaque programme est compilé pour les mêmes adresses, sans conflit.

### Fenêtres

Chaque fenêtre a **sa propre image** dans la SDRAM de la carte graphique. L'application dessine dedans sans se soucier des autres fenêtres. Le système recopie ensuite les morceaux visibles à l'écran, du fond vers l'avant. La maquette, avec cinq fenêtres, occupe 2,68 des 4,19 millions de mots.

### Temps d'une image : la fenêtre « Vague » (520 × 520, 1 282 lignes)

| | 1280 × 720 | 640 × 360 |
|---|---|---|
| Travail de la carte graphique (effacer, lignes, copie) | ≈ 13 ms | ≈ 2,5 ms |
| Envoi des commandes par le bus, sans H3 | ≈ 4 ms, plus le calcul des 667 sommets | pareil |
| Envoi avec H3 | ≈ 3 ms, sans calcul | pareil |

Ce sont des **calculs**, faits avec les débits du rapport 16 et les commandes comptées dans la maquette ; à mesurer sur la carte. À 30 images/s, on dispose de 33 ms.

### Boucle d'une application

```c
int main() {
    int f = fenetre("Vague", 520, 520);
    while (evenement(f) != FERMER) {   /* rend la main au système */
        dessiner(f);
        montrer(f);
    }
}
```

---

## 5. Le compilateur

Le problème : pour tourner sur l'IM-1, le compilateur doit déjà être compilé, et aucun compilateur ne sait produire du code IM-1.

1. J'écris `cc.c` dans le C qu'il sait lui-même compiler (celui du rapport 08 §5.1).
2. Le compilateur du Mac (`clang`) le traduit **une fois**, pour avoir une première version qui tourne sur le Mac.
3. Cette version compile `cc.c` et donne `CC.IMX`, qui tourne sur l'IM-1.
4. `CC.IMX` se recompile lui-même sur l'IM-1. **Preuve de réussite : le résultat est identique, mot pour mot.**

### Optimisé pour l'IM-1

Small-C passe tout par la pile. Ici, `cc` lit une fonction entière, puis choisit les instructions :

| Particularité de la machine | Ce que fait `cc` |
|---|---|
| 7 registres, `LW` = 3 cycles, le reste = 1 | les variables les plus utilisées (celles des boucles comptent plus) restent dans des registres ; les arguments passent par R1 à R3 |
| constantes sur 6 bits, sinon 2 instructions | choisit la forme la plus courte (`ADDI`, `LLI`, puis `LLI` + `LUI`) et garde une adresse déjà chargée |
| `DIV` = 18 cycles, `MUL` = 1 (nouveau cœur, H4) | divisions et restes par une puissance de 2 remplacés par des décalages et des masques |
| branchements à ±256 mots, appels à ±2 048 | l'assembleur choisit seul la forme courte ou longue |
| pas de flottants | fonctions intégrées `mulh`, `mulhu` : un produit en virgule fixe tient en une instruction |
| carte graphique commandée mot par mot | fonction intégrée `gfx(...)` : les mots d'une commande partent à la suite, sans appel de fonction ni boucle |

Mesure : chaque programme de test est comparé, en cycles, à une version écrite à la main en assembleur.

### D'où vient le premier compilateur

`clang` sert d'échafaudage : aucun morceau de son code ne finit dans l'IM-1. En plus, le même compilateur tourne sur le Mac et sur l'IM-1, ce qui rend la mise au point bien plus rapide. L'autre voie, tout écrire en assembleur, évite `clang` mais demande un programme plus long et plus difficile à corriger.

Un assembleur `as` maison est écrit de la même façon. Les routines critiques (dessin, calculs 3D) restent en assembleur.

**Risque principal :** `CC.IMX` doit tenir dans 27 648 mots. S'il dépasse, on le coupe en deux programmes lancés l'un après l'autre.

---

## 6. Les étapes

« Mon travail » est une estimation de mon temps de calcul, bancs de test compris sauf la suite complète (44 à 63 min par passage sur ton Mac, d'après tes rapports), qui tourne pendant que j'avance.

| # | Contenu | Mon travail | Chez toi | Fini quand |
|---|---|---|---|---|
| 0 | Base stable, branche `irchystem` | ≈ 5 min | valider D4 | la suite complète passe |
| 1 | H1 : souris et touches, programme `souris` | ≈ 30 min | synthèse de la carte E/S, brancher la souris | un pointeur suit ta souris sur l'écran |
| 2 | Émulateur avec fenêtre, souris et clavier sur le Mac | ≈ 15 min | — | le programme `souris` marche dans l'émulateur |
| 3 | `cc`, `as` et la bibliothèque C | ≈ 1 h | compiler un `bonjour.c` sur la carte | `CC.IMX` se recompile à l'identique |
| 4 | H2, H3 et H4 | ≈ 45 min | synthèse des cartes CPU et graphique | un programme tourne en SDRAM ; un cube en fil de fer tourne sans calcul du CPU |
| 5 | Noyau, fenêtres, événements, chargement des programmes | ≈ 1 h | essayer le bureau | on déplace, empile et ferme des fenêtres à la souris |
| 6 | Applications : Terminal, Horloge, Vague, Bureaux ; démarrage automatique | ≈ 45 min | essayer | l'écran ressemble à la maquette |
| 7 | Bibliothèque 3D en C, et Lune | ≈ 30 min | jouer | un nouvel objet 3D s'ajoute en quelques lignes de C |

**Total : 5 à 8 h de mon côté**, tests compris. La date dépend donc surtout de tes essais : huit étapes en moins de deux semaines, c'est environ une tous les un à deux jours. Le vrai risque est une panne visible seulement sur les cartes, comme le parasite sur `RST_N` du 21 décembre.

**Si le temps manque, on coupe dans cet ordre :** Lune, Bureaux, H3.

### 6 bis. Où en est chaque étape (22/12/2026, 09 h 30)

| # | État | Rapport |
|---|---|---|
| 0 | fait | — |
| 1 | **la souris marche sur la carte** (programme `SOURIS.IMX` lancé depuis la microSD) ; il reste quelques points de la fiche d'essai, et le port série de la carte CPU ne répond plus | [01](01_souris_et_touches.md) |
| 2 | fait | — |
| 3 | fait dans l'émulateur : `CC.IMX` se recompile à l'identique ; sur la carte, `cc suivre.c` passe depuis la livraison 3 du CPU (23/12) | [02](02_compilateur.md) |
| 4 | H3 (`LINE_V`, code `0x1F`) : fait dans l'émulateur et en Verilog, bitstreams et fiche d'essai prêts (`build/irchystem/fiche_gfx_lignev.md` dans IM-1-irchystem). H2 et H4 : nouveau cœur avec caches et ISA v1.2 fait en Verilog ; suite complète d'IM-1 255/255 avec le nouveau cœur comme avec l'ancien ; bitstreams `cpu_rapide_vid0/vid1.fs` et fiche d'essai prêts (`build/irchystem/fiche_cpu_rapide.md`). Livraison 3 essayée sur la carte le 23/12, en `vid1` puis en `vid0` : `PAIRA`, `PAIRES` et `cc suivre.c` passent ; **`vid0` est le fichier par défaut** depuis (choix de Téo), `vid1` le secours. En cours : `LINE_V` porté sur la carte refaite, pour mesurer s'il y tient | [03](03_processeur.md), [04](04_lignes_3d.md) |
| 5 | fait dans l'émulateur (contrat v0.6) : fenêtres, menus, événements, chargement des programmes, souris relue à chaque passage de main, calcul et dessin en même temps, repli 3D en assembleur ; 232 bancs sur 232 | [05](05_noyau_et_fenetres.md) |
| 6 | fait dans l'émulateur (contrat v0.3) : Terminal, Horloge, Vague, Bureaux, `cc` sur la carte, démarrage automatique dans le moniteur ; 199 bancs sur 199 | [06](06_applications.md) |
| 7 | fait dans l'émulateur (contrat v0.4) : bibliothèque 3D et Lune, au temps réel ; 327 bancs sur 327. Lune et Vague ensemble : 45 images/s avec `LINE_V`, 23,6 sans | [07](07_3d_et_lune.md) |

La carte graphique est refaite en parallèle dans `~/Documents/IM-1-gfx` (son rapport 17). L'OS s'y adaptera à la fin. Seul `os/gpu.c` parle à la carte. Les codes réservés par la refonte sont évités dès maintenant ; ils ont changé depuis son rapport 17 (0x0A et 0x0B servent maintenant au texte), et c'est son .md de fin qui fera foi. La veille est dans [suivi_carte_graphique.md](suivi_carte_graphique.md).

**À essayer sur les cartes**, dans l'ordre : la fiche du CPU, celle de la carte graphique, puis [fiche_essai_os.md](fiche_essai_os.md). **À valider** : les choix faits sans toi, avec leur pour et leur contre, dans [choix_pour_contre.md](choix_pour_contre.md).

---

## 7. Qui fait quoi

Claude tient le plan, écrit les contrats entre les morceaux, relit et fusionne. Au plus **cinq sous-agents** (règle de Téo) :

| Modèle | Rôle |
|---|---|
| Haiku | lecture et recherche de fichiers, vérifications simples, résumés, messages de commit |
| Sonnet | bancs de test, relectures, programmes de complexité faible à moyenne |
| Opus | Verilog et mises au point délicates, compilateur, arbitrages |

Règle reprise d'IM-1 : **celui qui écrit un banc de test ne lit pas le code testé**, seulement le contrat.

---

## 8. À acheter ou à préparer

| Quoi | Détail |
|---|---|
| Souris USB **à fil**, modèle simple | éviter les souris de jeu et les récepteurs sans fil : ils se présentent souvent comme plusieurs appareils à la fois |
| 2e connecteur USB-A | D+ sur la broche 72, D− sur la 71 de la carte E/S |
| 2 résistances de 15 kΩ | de D+ et de D− vers la masse |
| 2 résistances de 22 à 33 Ω (conseillé) | en série sur D+ et D− |
| 5 V propre pour les deux connecteurs | broche 5 V de la carte E/S réparée (Téo, 21/12/2026) |

**En attendant le 2e connecteur**, on peut avancer : la souris sur le port 1 et le clavier depuis le Mac, par le câble série.
