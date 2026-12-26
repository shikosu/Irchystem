/* appels.h : les fonctions appelées d'une banque à l'autre (relie.py lit cette liste). Trois arguments au plus ; jamais l'adresse d'une
   chaîne, d'un tableau const ou d'une fonction : elle ne vaut que dans sa banque. */
/* vers la banque 2 */
void debut(void);
void montre_liste(void);
void choisit(int i);
void touche_liste(int t);
void dessine_liste(void);
/* vers la banque 1 */
void prepare(int k);
void boite(void);
void depart(void);
