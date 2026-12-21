/* crible : nombres premiers sous 4 096 */
#include "perf.h"
int t[4096];
int noyau(void);

#ifdef ASM
asm(".include \"crible.s\"");
#else
int noyau(void) {
    int i, j, n;
    for (i = 0; i < 4096; i++) t[i] = 1;
    n = 0;
    for (i = 2; i < 4096; i++) if (t[i]) {
        n++;
        for (j = i + i; j < 4096; j += i) t[j] = 0;
    }
    return n;
}
#endif
int main(void) {
    int n;
    CHRONO = 1;
    n = noyau();
    CHRONO = 0;
    printf("%d %x\n", n, somme(t, 4096));
    return 0;
}
