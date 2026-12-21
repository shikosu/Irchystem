/* valeurs de départ : adresses, tailles comptées, zéros */
#include "libc.h"
int a = 3, *pa = &a, t[] = { 1, 2, 3, 4, 5 }, *pt = t + 2;
char *noms[3] = { "x", "yy" };
struct s { int n; int *p; char *c; } u = { 9, &t[4] };
int neg[3] = { -1, -32767, 0xFFFF };
int z[4];
int main(void) {
    int l[3] = { a, a * 2 };
    struct s v = { l[1], l, "loc" };
    struct s w = v;
    int m[2][2] = { { 1, 2 }, { 3, 4 } };
    printf("%d %d %d %d\n", *pa, *pt, sizeof(t), noms[2] == 0);
    printf("%d %d %d %s\n", u.n, *u.p, u.c == 0, noms[1]);
    printf("%d %d %d %d\n", neg[0], neg[1], neg[2], z[3]);
    printf("%d %d %d %s %d\n", l[1], l[2], v.p[0], w.c, m[1][0]);
    return 0;
}
