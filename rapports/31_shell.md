# 31. Le shell : enchaîner, décider, répéter, tubes (lots S2 et S3)

**v1.2, 29/12/2026** (précisions du §9). Contrat. Suite du [rapport 08](08_terminal.md) §3, qui reste vrai sauf ce qui est écrit ici. Dans le Terminal seulement : ni le noyau ni `cc` ne changent. Le code va dans la deuxième banque du Terminal (lot S1).

**Règle d'or : un script ou une ligne d'aujourd'hui donne exactement le même résultat**, sauf s'il contient `;`, `|`, `&&` ou un des nouveaux mots hors des guillemets.

## 1. Enchaîner

| Écriture | Sens |
|---|---|
| `a ; b` | `a`, puis `b` |
| `a && b` | `b` seulement si `a` rend 0 |
| `a \|\| b` | `b` seulement si `a` ne rend pas 0 |
| `a \| b` | la sortie de `a` devient l'entrée de `b` (§4) |

- `&&` et `||` ont la même priorité, de gauche à droite ; `;` vient après. Pas besoin d'espaces autour. Entre guillemets, ce sont des caractères ordinaires.
- `a & b` : `&` seul garde son sens (lancer sans attendre) et finit la commande, comme un `;`.
- `$?` est à jour entre deux commandes. Les variables et les jokers sont remplacés **au moment où chaque commande part** : `N=3 ; echo $N` écrit 3. Un `;` venu d'une variable est un caractère ordinaire.
- Échap arrête toute la ligne (130), pas seulement la commande en cours.
- Une redirection vaut pour sa commande : au plus une par commande.

## 2. Décider et répéter

```
if LISTE               while LISTE            for X in MOTS...
  ...                    ...                    ...
elif LISTE             done                   done
  ...
else
  ...
fi
```

- `LISTE` : une ou plusieurs commandes du §1. C'est le code de la dernière qui compte.
- `then` après `if` et `elif`, `do` après `while` et `for` : acceptés, à la fin de la ligne après un `;` ou seuls sur la ligne suivante, **mais pas obligatoires si on passe à la ligne**. Sur une seule ligne, ils le sont : `if test -f A.C; then cc A.C; fi`.
- Marchent dans un script et à l'invite. À l'invite, tout tient sur une ligne ; un bloc pas fermé donne l'erreur du §6 et rien n'est fait.
- `for` : les mots sont remplacés (variables, jokers) une fois, au départ. Aucun mot : zéro tour. Un joker sans réponse : zéro tour.
- `break` et `continue` agissent sur la boucle la plus proche.
- 8 blocs l'un dans l'autre au plus. Zéro tour ou aucune branche prise : code 0.
- Une boucle rend la main au bureau à chaque commande : la souris et les autres programmes vivent, et Échap tenue l'arrête toujours, même `while true` vide.

## 3. Commandes nouvelles

| Commande | Rend 0 si |
|---|---|
| `test -f NOM`, `test -d NOM`, `test -e NOM` | c'est un fichier ; un dossier ; l'un des deux |
| `test -n MOT`, `test -z MOT` | le mot n'est pas vide ; est vide |
| `test A = B`, `test A != B` | mots égaux ; différents (majuscules comprises) |
| `test A -eq B`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` | comparaison d'entiers de −32 768 à 32 767 |
| `test ! ...` | le contraire |
| `[ ... ]` | comme `test`, avec des espaces autour des crochets |
| `true`, `false` | toujours ; jamais |

`test` faux : code 1. Mal écrit ou nombre invalide : message, code 2.

`let NOM=EXPRESSION` : calcul en 16 bits signés, comme les `int` de `cc` : `+ - * / %`, parenthèses, moins devant, nombres décimaux et `0x...`, noms de variables avec ou sans `$` (vide : 0). Priorités du C, division vers zéro. L'expression peut contenir des espaces. Division par zéro : message, code 1.

`read NOM` : lit une ligne au clavier et la met dans la variable (40 caractères au plus) ; code 1 si Échap ou fin de l'entrée.

## 4. Les tubes

- `a` finit **avant** que `b` commence : la sortie de `a` est gardée en mémoire (SDRAM), **16 000 caractères** au plus. Au-delà : `tube : sortie coupée à 16000 caractères` à l'écran, et la suite se fait avec ce qui est gardé.
- Plusieurs tubes sur une ligne : `ls | grep IRX | wc`. Le code est celui de la dernière commande.
- L'entrée de `b` : `cat`, `grep`, `head`, `tail`, `wc`, `hexdump`, `more` **sans nom de fichier** lisent leur entrée ; tout programme attaché la reçoit par `getchar()`, avec la fin de l'entrée à la fin. Une commande qui ne lit pas son entrée l'ignore.
- Sans tube, ces filtres sans nom de fichier gardent leur message d'aujourd'hui.
- Les messages d'erreur ne passent pas dans le tube : ils vont à l'écran.
- `cc`, `as`, `cd`, `sh`, `exit`, une affectation, un programme avec `&` ou un bloc dans un tube : `CMD : pas dans un tube`, code 2, rien n'est fait.
- `more [FICHIER]`, nouvelle commande : une page à la fois ; Espace : page suivante, Entrée : une ligne, `q` ou Échap : fin (code 0).

## 5. Scripts

- L'arrêt à la première erreur (choix T8) reste, avec la règle habituelle de `sh -e` : **ne comptent pas** comme erreurs une commande dans la `LISTE` d'un `if`, `elif` ou `while`, ni une commande qui n'est pas la dernière d'un `&&` ou d'un `||`.
- Le numéro de ligne des messages est celui de la commande fautive, dans une boucle aussi.
- `/PROFIL.SH`, s'il existe, est fait à l'ouverture de chaque Terminal, avant la première invite. Une erreur l'arrête avec son message, puis l'invite vient. Pour un Terminal lancé avec un argument, rien ne change.

## 6. Messages nouveaux (à l'écran, code 2)

`il manque fi`, `il manque done`, `MOT : pas à sa place` (`else`, `fi`, `done`, `then`, `do`, `break`... seuls, ou `&&` sans commande), `trop de blocs (8 au plus)`, `NOM : variable invalide`, `expression invalide`, `division par zéro` (code 1). Dans un script, ils suivent la forme du §3.7 du rapport 08. Un script est contrôlé **au moment où il tourne** : ce qui précède la faute a déjà été fait.

## 7. À mettre à jour

`aide` et `AIDE.TXT` (une section par commande nouvelle, plus `if`, `while`, `for`), Tab, et un exemple `EXEMPLE.SH` dans `apps/exemples/` qui se sert de tout.

## 8. Vérifications

- Modèle Python du shell écrit d'après ce contrat, comparé au Terminal sur des scripts au hasard (blocs imbriqués, `break`, `&&`, `||`, erreurs).
- `let` : 2 000 expressions au hasard, débordements compris.
- Tubes : 0, 1, 15 999, 16 000 et 16 001 caractères ; trois tubes ; chaque filtre ; programme qui ne lit pas tout.
- Régression : tous les bancs du Terminal (S80 à S103), 0 échec.

## 9. Précisions (29/12/2026)

- `|`, `[`, `]` et `#` se tapent par AltGr depuis le noyau `0x0F01` (rapport 05 §8) : avant, le clavier de l'IM-1 ne les avait pas.
- Un mot réservé (`if`, `fi`, `done`…) n'en est un qu'à la place d'une commande : `echo fi` écrit `fi`.
- Règle d'or : un `>` venu d'une variable redirige, comme aujourd'hui (`Z="> F" ; echo x $Z`). Seuls `;`, `|`, `&&` et `||` venus d'une variable sont ordinaires.
- `let` : une variable vide vaut 0, même écrite `$Z` ; un résultat nul rend le code 0.
- `for` : un joker ne prend pas les dossiers (rapport 10, choix N6) ; entre guillemets, le mot est pris tel quel.
- Échap pendant `read` : code 130, et toute la ligne ou le script s'arrête.
- Dans un script, `&&`, `||` ou `|` en fin de ligne : la commande est à la ligne suivante, comme dans `sh`. À l'invite, ou si le script finit là : `&& : pas à sa place`.
- Un bloc est lu en entier avant de commencer : un 9e niveau, ou un `fi` qui manque, et rien du bloc de départ n'est fait.
- Un corps vide est permis (`while true; do done`) : il ne fait rien, et Échap l'arrête.
- Un bloc dans un tube : le message nomme le mot qui l'ouvre ou celui qui le ferme.
- Le premier programme d'un tube garde le clavier : s'il lit son entrée, il attend, comme dans `sh`.
- `read` lit toujours le clavier, même dans un tube. `more` redirigé ou au milieu d'un tube fait comme `cat`.
- Le Terminal lit `TERMINAL.BK2` par morceaux après avoir montré l'invite : un fichier reste ouvert d'un tour à l'autre, contre la règle d'`irx.h`. Si la somme est fausse, tout est relu d'une traite.
- Place après ce lot : banque 1, 635 mots libres ; banque 2, 152 ; pile, 275 mots jamais touchés.
