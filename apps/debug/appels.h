/* appels.h : les fonctions appelées d'une banque de code à l'autre (rapport 16 ; relie.py lit cette liste). Trois arguments au plus ; jamais
   l'adresse d'une chaîne, d'un tableau const ou d'une fonction : elle ne vaut que dans sa banque. */
/* vers la banque 2 */
int charge_prog(void);
int charge_sym(void);
int charge_src(void);
int lit_ligne(int i, int n, int col);
void depart(void);
int registre(int r);
void met_registre(int r, int v);
int lit_mem(int a);
void met_mem(int a, int v);
int avance(void);
void releve(void);
void debut_pas(int quoi);
int bascule(int l);
void pose_points(void);
int ligne_de(int a);
int nom_fonction(int a);
int locales(void);
int val_expr(int mode);
int val_loc(int k, int mode);
int change(void);
/* vers la banque 1 */
void souffle(int pct);
