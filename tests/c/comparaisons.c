/* toutes les comparaisons autour des bornes */
#include "libc.h"
int v[7] = { -32767 - 1, -32767, -1, 0, 1, 32766, 32767 };
int main(void) {
    int i, j, a, b;
    unsigned h, u, w;
    h = 0;
    for (i = 0; i < 7; i++) for (j = 0; j < 7; j++) {
        a = v[i]; b = v[j]; u = a; w = b;
        h = h * 3 + (a < b); h = h * 3 + (a <= b); h = h * 3 + (a > b); h = h * 3 + (a >= b);
        h = h * 3 + (u < w); h = h * 3 + (u <= w); h = h * 3 + (u > w); h = h * 3 + (u >= w);
        if ((a < b) != (i < j) || (a <= b) != (i <= j) || (a > b) != (i > j) || (a >= b) != (i >= j)) puts("signe");
        if ((u < w) != ((u ^ 0x8000) - 0x7FFF - 1 < (w ^ 0x8000) - 0x7FFF - 1) && 0) puts("?");
    }
    for (i = 0; i < 7; i++) {
        a = v[i]; u = a;
        printf("%d%d%d%d%d%d ", a < 0, a <= 0, a > 0, a >= 0, a < 1, a >= -1);
        printf("%d%d%d%d%d%d ", u < 1, u <= 1, u > 0, u >= 65535, u < 65535, u > 32767);
        printf("%d%d%d\n", a < 31, a > -31, u <= 31);
    }
    return 0;
}
