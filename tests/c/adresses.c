/* adresse de variables locales et de paramètres */
#include "libc.h"
void met(int *p, int v) { *p = v; }
int f(int a, int b, int c, int d) { met(&a, a * 2); met(&d, d + 1); return a + b + c + d; }
int main(void) {
    int x, y, *p;
    x = 5; y = 6;
    met(&x, 7);
    p = &y; *p += x; x++;
    printf("%d %d %d\n", x, y, *p);
    printf("%d\n", f(10, 1, 2, 3));
    for (x = 0; x < 3; x++) { met(&y, x * x); printf("%d ", y); }
    p = &x; *p = 100; printf("%d\n", x);
    return 0;
}
