/* appels.h : les fonctions de la banque 2 que la banque 1 appelle (relie.py lit cette liste). Trois arguments au plus ; jamais
   l'adresse d'une chaîne constante : elle ne vaut que dans sa banque. La banque 2 n'appelle jamais la banque 1. */
/* vers la banque 2 */
int bm_ouvre(char *chemin);
int bm_ligne(void);
int bm_ecrit_debut(char *chemin, int l, int h);
int bm_ecrit_ligne(int y, int l);
void u_debut(void);                   /* la réserve d'annulation (anneau.c) */
void u_fin(void);
void u_echange(int i);
void u_rend(void);
void u_colle(void);
void u_charge_ligne(int y);
int u_charge_fin(int y);
void bm_texte(int c, char *d);        /* le message du code BM_... dans d */
void outils(void);
void palette(void);
void etat(void);
void dialogue(void);
void dessine_barres(void);
