/* noms cachés dans les blocs, déclarations au milieu */
#include "libc.h"
int x = 1;
int f(int x) { { int x = 3; x++; } return x; }
int main(void) {
    printf("%d ", x);
    int x = 2;
    { int x = 5; printf("%d ", x); { char x = 'c'; printf("%c ", x); } }
    for (int x = 8; x < 9; x++) printf("%d ", x);
    printf("%d %d\n", x, f(10));
    if (x) { int y = 4; x += y; } else { int y = 6; x -= y; }
    printf("%d\n", x);
    return 0;
}
