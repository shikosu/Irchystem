/* pointeurs, ++ et --, différence, pointeur de pointeur */
#include "libc.h"
int t[5] = { 10, 20, 30, 40, 50 };
void echange(int *a, int *b) { int x = *a; *a = *b; *b = x; }
int main(void) {
    int *p, *q, **pp, x, y;
    p = t;
    printf("%d ", *p++); printf("%d ", *p); printf("%d ", *++p); printf("%d ", (*p)++); printf("%d ", *p);
    printf("%d\n", --*p);
    q = &t[4];
    printf("%d %d %d\n", q - p, q > p, q[-1]);
    x = 1; y = 2;
    echange(&x, &y);
    printf("%d %d\n", x, y);
    pp = &p; **pp = 99; *pp = t + 1;
    printf("%d %d %d\n", t[2], *p, p[-1]);
    p = 0;
    printf("%d %d\n", !p, p == 0);
    return 0;
}
