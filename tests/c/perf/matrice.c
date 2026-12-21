/* produit de deux matrices 8 x 8 (Q14) */
#include "perf.h"
int a[8][8], b[8][8], c[8][8];
void noyau(void);

#ifdef ASM
asm(".include \"matrice.s\"");
#else
void noyau(void) {
    int i, j, k, s;
    for (i = 0; i < 8; i++)
        for (j = 0; j < 8; j++) {
            s = 0;
            for (k = 0; k < 8; k++) s += mulh(a[i][k], b[k][j]) << 2;
            c[i][j] = s;
        }
}
#endif

int main(void) {
    int i, j;
    for (i = 0; i < 8; i++) for (j = 0; j < 8; j++) { a[i][j] = hasard() - 16384; b[i][j] = hasard() - 16384; }
    CHRONO = 1;
    noyau();
    CHRONO = 0;
    printf("%x\n", somme(c[0], 64));
    return 0;
}
