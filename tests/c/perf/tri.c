/* tri par insertion de 200 nombres */
#include "perf.h"
int t[200];
void noyau(int *t, int n);

#ifdef ASM
asm(".include \"tri.s\"");
#else
void noyau(int *t, int n) {
    int i, j, v, x;
    for (i = 1; i < n; i++) {
        v = t[i];
        for (j = i - 1; j >= 0 && (x = t[j]) > v; j--) t[j + 1] = x;
        t[j + 1] = v;
    }
}
#endif
int main(void) {
    int i;
    for (i = 0; i < 200; i++) t[i] = hasard() - 16384;
    CHRONO = 1;
    noyau(t, 200);
    CHRONO = 0;
    printf("%d %d %d %x\n", t[0], t[100], t[199], somme(t, 200));
    return 0;
}
