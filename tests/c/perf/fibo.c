/* appels récursifs : fibonacci(16) */
#include "perf.h"
int noyau(int n);

#ifdef ASM
asm(".include \"fibo.s\"");
#else
int noyau(int n) {
    if (n < 2) return n;
    return noyau(n - 1) + noyau(n - 2);
}
#endif

int main(void) {
    int n;
    CHRONO = 1;
    n = noyau(16);
    CHRONO = 0;
    printf("%d\n", n);
    return 0;
}
