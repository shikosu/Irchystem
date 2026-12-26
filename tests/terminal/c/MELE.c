/* MELE.c : écrit à l'écran pendant que la ligne d'entrée est à moitié tapée (banc S99b). Le noyau est coopératif : attendre, c'est écrire 513 « \r » (le Terminal
   les ignore à l'écran ; la sortie pleine rend la main, à peu près une image par appel). Sans argument : quatre tours « attendre 90 images, écrire, lire une ligne,
   la rendre entre crochets ». Argument « d » : attend Ctrl-D, écrit « XY », puis dort sans rien écrire (Échap l'arrête). */
#include "irx8.h"
char r[514], b[96], a[8];
void attend() { int i; for (i = 0; i < 90; i++) NK->vers_parent(r, 513); }
void dit(char *s) { int n = 0; while (s[n]) n++; NK->vers_parent(s, n); }
void tour(char *s) {
    int n = 0, k;
    attend();
    dit(s);
    while (n < 90) {                       /* la ligne tapée, jusqu'à son \n */
        k = NK->lire_parent(b + n, 90 - n);
        if (k <= 0) return;
        n += k;
        if (b[n - 1] == 10) break;
    }
    dit("[");
    NK->vers_parent(b, n - 1);
    dit("]\n");
}
int main() {
    struct evt e; int i;
    for (i = 0; i < 513; i++) r[i] = 13;
    NK->lire_arguments(a, 8);
    if (a[0] == 100) {
        NK->lire_parent(b, 90);
        dit("XY");
        while (1) NK->evenement(-1, &e);
    }
    tour("XY");
    tour("ZZ\n");
    tour("==================================================================");
    tour("XY");
    return 0;
}
