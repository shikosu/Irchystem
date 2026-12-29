/* appels.h : les fonctions appelées d'une banque de code à l'autre (rapport 16 ; relie.py lit cette liste). Trois arguments au plus ; jamais
   l'adresse d'une chaîne, d'un tableau const ou d'une fonction : elle ne vaut que dans sa banque.
   Un nom « x_1 » : la banque 2 appelle x() de la banque 1 par une copie de même nom (banque2.c), qui recopie d'abord dans la pile les
   chaînes écrites dans son code. */
/* vers la banque 2 */
int developpe(char *s, char *d);
int decoupe(void);
int assigne(void);
int c_set(int n, char **a);
int c_unset(int n, char **a);
int c_sh(int n, char **a);
void pas(void);
void apres(int c, int compte);
int c_break(int n, char **a);
int c_continue(int n, char **a);
int nom_valide(char *s);
int met_var(char *s, char *v);
int cherche_var(char *nom, int n);
void demarre_ligne(void);
int lance_profil(void);
void abandon(int n);
int c_ls(int n, char **a);
int c_cat(int n, char **a);
void tabulation(void);
int c_cc(int n, char **a);
int c_as(int n, char **a);
int c_gif(int n, char **a);
int c_play(int n, char **a);
int c_run(int n, char **a);
/* vers la banque 1 */
void ecrit_1(char *s);
void ecran_ecrit_1(char *s);
void faute_1(char *nom, int code);
void faute_txt_1(char *nom, char *msg);
void erreur_arg_1(char *c, int k);
void ecrit_n(unsigned n, int largeur);
void ecrit_32(unsigned h, unsigned l, int largeur);
int lance(char *src);
void invite(void);
void tape(int t);
void curseur(int oui);
void a_la_ligne(void);
void montre_cmd(char *s);
void maj_images(void);
int nom_cmd(int k, char *d);
int ouvrir(char *nom);
int lire(void);
void bk_ecrire(char *src, int dst, int n);
void bk_lire(char *dst, int src, int n);
int cat_tube(void);
void efface_ligne(void);
