/* 300 lignes envoyées à la carte graphique */
#include "perf.h"
int p[602];
void noyau(int *p, int n, int c);

#ifdef ASM
asm(".include \"lignesgfx.s\"");
#else
void noyau(int *p, int n, int c) {
    int libre;
    libre = 0;
    for (; n; n--) {
        if (libre < 6) while ((libre = *(int *)0xF0A2) < 6) ;
        libre -= 6;
        gfx(0x0400, p[0], p[1], p[2], p[3], c);
        p += 2;                    /* le point suivant : ligne brisée */
    }
}
#endif

int main(void) {
    int i;
    for (i = 0; i < 602; i++) p[i] = hasard() % 700;
    CHRONO = 1;
    noyau(p, 300, 0x7FFF);
    CHRONO = 0;
    printf("fini\n");
    return 0;
}
