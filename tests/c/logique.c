/* && || ! ?: s'arrêtent dès que le résultat est connu */
#include "libc.h"
int n;
int f(int r) { n++; return r; }
int main(void) {
    int a;
    a = f(0) && f(1); printf("%d %d\n", a, n); n = 0;
    a = f(1) && f(5); printf("%d %d\n", a, n); n = 0;
    a = f(2) || f(0); printf("%d %d\n", a, n); n = 0;
    a = f(0) || f(0); printf("%d %d\n", a, n); n = 0;
    a = f(1) ? f(7) : f(8); printf("%d %d\n", a, n); n = 0;
    if (!(f(0) || f(1) && !f(0))) puts("faux"); else puts("vrai");
    printf("%d\n", n);
    a = 5;
    a > 3 && (a = 9);
    a < 3 || (a += 1);
    printf("%d %d\n", a, a > 9 ? a < 11 ? 1 : 2 : 3);
    return 0;
}
