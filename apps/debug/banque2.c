/* banque2.c : la deuxième banque de code du débogueur (rapport 16) : l'interpréteur (interp.s), le chargement du programme, de ses
   symboles et de ses sources, l'exécution (points d'arrêt, pas), la pile des appels, les valeurs.
   Elle n'a AUCUNE variable à elle : toutes sont dans la banque 1 (vars.h), sauf l'état du programme essayé, que l'interpréteur garde dans
   son code. Ses chaînes sont dans son code : elles ne vont à la banque 1 que recopiées dans une variable. */
#define LIBC                       /* pas libc.h : ses variables sont celles de la banque 1 ; ses fonctions en assembleur : libc.s */
#define NULL 0
int strlen(char *s);
char *strcpy(char *d, char *s);
int strcmp(char *a, char *b);
void *memcpy(void *d, void *s, int n);
int apific(int op, int *adr, int mode, int n);
extern int nbfic;
#include "irx.h"
#include "banques.h"
#define G extern
#include "debug/vars.h"
#include "debug/appels.h"
#include "debug/commun.c"

/* ---- l'interpréteur (interp.s) : son état, un mot par case ---- */
extern int et[], p_ici[], pontfin[];
int interp(int pas);
enum { E_QUANTUM = -19, E_D = 8, E_F, E_MIN = 13, E_P, E_TOP, E_PROF = 34, E_PC, E_INFO, E_DN, E_B0, E_B1,
       PA0 = 0xDE00, PA1 = 0xE000, ARRET = 0x9BBB, RESERVE = 0xFFFF,
       COMPTE = 250 };             /* sauts entre deux regards à l'horloge */

int lis1(int b, int a) { int v; lire_banque(b, a & 0x1FFF, &v, 1); return v; }
void ecris1(int b, int a, int v) { ecrire_banque(b, a & 0x1FFF, &v, 1); }

/* Un mot de la mémoire du programme : ses données, ou ses constantes ; un registre d'E/S et le reste ne se lisent pas (0) */
int lit_mem(int a) {
    unsigned h;
    h = (unsigned)a >> 13;
    return h == 5 ? lis1(bk[B_D], a) : h == 6 ? lis1(bk[B_P], a) : 0;
}
void met_mem(int a, int v) { if ((unsigned)a >> 13 == 5) ecris1(bk[B_D], a, v); }
int registre(int r) { return et[r]; }
void met_registre(int r, int v) { if (r) et[r] = v; }

#include "debug/charge.c"
#include "debug/marche.c"
#include "debug/valeur.c"
asm(".include \"libc.s\"");
int main(void) { return 0; }       /* cc en veut un ; jamais appelé */
