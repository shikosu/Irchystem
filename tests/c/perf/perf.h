/* perf.h : cadre commun des mesures. Chaque programme contient noyau(), en C, et une version
   assembleur dans le .s du même nom ; avec #define ASM, c'est elle qui est prise.
   outils/perf.py compile les deux, vérifie qu'elles affichent la même chose et compare. */
#include "libc.h"
#define CHRONO (*(int *)0xF0F8)    /* registre de build/emu seulement */

unsigned graine = 1;
int hasard(void) {                 /* suite pseudo-aléatoire, 0 à 32767 */
    graine = graine * 25173 + 13849;
    return graine >> 1;
}
int somme(int *p, int n) {         /* résumé d'un tableau */
    int s;
    for (s = 0; n; n--) s = s * 31 + *p++;
    return s;
}
