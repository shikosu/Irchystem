/* gfx() : un mot par argument, appels compris */
#include "libc.h"
int n;
int f(int x) { n++; return x * 2; }
int main(void) {
    int i;
    for (i = 0; i < 3; i++) gfx(0x0400 | i, i, i * 10, f(i), f(f(7)));
    gfx(1);
    printf("%d\n", n);
    return 0;
}
