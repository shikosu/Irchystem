/* for, while, do, break, continue, imbriquées */
#include "libc.h"
int main(void) {
    int i, j, s;
    for (i = 0; i < 5; i++) printf("%d ", i);
    for (i = 10; i > 0; i -= 3) printf("%d ", i);
    i = 3;
    while (i--) printf("%d ", i);
    do printf("%d ", ++i); while (i < 3);
    putchar('\n');
    s = 0;
    for (i = 0; i < 100; i++) {
        if (i % 3 == 0) continue;
        if (i > 20) break;
        s += i;
    }
    printf("%d %d\n", i, s);
    s = 0;
    for (i = 0; i < 10; i++) for (j = i; j < 10; j++) { if (j == 7) break; s++; }
    printf("%d\n", s);
    for (;;) { if (s-- < 5) break; }
    while (1) if (++s > 50) break;
    printf("%d\n", s);
    for (int k = 0, m = 9; k < m; k++, m--) printf("%d%d ", k, m);
    putchar('\n');
    for (i = 5; i < 5; i++) puts("jamais");
    return 0;
}
