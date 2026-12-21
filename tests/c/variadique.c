/* fonction à arguments variables */
#include "libc.h"
int somme(int n, ...) {
    int *p, s;
    p = &n + 1;
    for (s = 0; n; n--) s += *p++;
    return s;
}
int main(void) {
    printf("%d %d %d\n", somme(0), somme(1, 5), somme(6, 1, 2, 3, 4, 5, 6));
    return 0;
}
