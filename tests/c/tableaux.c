/* tableaux à une et deux dimensions, globaux et locaux */
#include "libc.h"
int g[10];
int m[3][4] = { { 1, 2, 3, 4 }, { 5, 6 }, { 9, 10, 11, 12 } };
int main(void) {
    int l[5] = { 1, 2, 3 };
    int c[2][3];
    int i, j;
    for (i = 0; i < 10; i++) g[i] = i * i;
    printf("%d %d %d\n", g[3], g[9], *(g + 5));
    for (i = 0; i < 3; i++) { for (j = 0; j < 4; j++) printf("%d ", m[i][j]); putchar('/'); }
    printf(" %d %d %d\n", l[2], l[3], l[4]);
    for (i = 0; i < 2; i++) for (j = 0; j < 3; j++) c[i][j] = i * 10 + j;
    printf("%d %d %d\n", c[1][2], c[0][1], *(*(c + 1) + 1));
    printf("%d %d %d %d\n", sizeof(m), sizeof(m[0]), sizeof(l) / sizeof(l[0]), sizeof c);
    g[g[2]] = 77;
    printf("%d\n", g[4]);
    return 0;
}
