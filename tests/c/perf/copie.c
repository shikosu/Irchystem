/* copie de 1 000 mots */
#include "perf.h"
int a[1000], b[1000];
void noyau(int *d, int *s, int n);

#ifdef ASM
asm(".include \"copie.s\"");
#else
void noyau(int *d, int *s, int n) {
    while (n--) *d++ = *s++;
}
#endif
int main(void) {
    int i;
    for (i = 0; i < 1000; i++) a[i] = hasard();
    CHRONO = 1;
    noyau(b, a, 1000);
    CHRONO = 0;
    printf("%x\n", somme(b, 1000));
    return 0;
}
