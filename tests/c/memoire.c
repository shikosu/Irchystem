/* memset et memcpy de toutes les tailles */
#include "libc.h"
int a[40], b[40];
int main(void) {
    int n, i, ok;
    ok = 1;
    for (n = 0; n < 20; n++) {
        for (i = 0; i < 40; i++) { a[i] = i + 1; b[i] = 0; }
        if (memcpy(b + 3, a, n) != b + 3) ok = 0;
        for (i = 0; i < 40; i++) if (b[i] != (i >= 3 && i < 3 + n ? i - 2 : 0)) ok = 0;
        memset(b + 1, 7, n);
        for (i = 0; i < 40; i++) if (i >= 1 && i <= n ? b[i] != 7 : b[i] == 7 && i != 9) ok = 0;
    }
    printf("%d\n", ok);
    return 0;
}
