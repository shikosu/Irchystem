/* les accès par pointeur se font tous, dans l'ordre */
#include "libc.h"
int main(void) {
    int *t = (int *)0xF020;
    int a, b, n;
    a = *t;
    while (*t == a) ;                   /* le temps doit avancer */
    b = *t;
    n = 0;
    while (*(int *)0xF020 - b < 2) n++;
    printf("%d %d\n", b - a > 0, n > 10);
    int *v = (int *)0x8000;
    v[0] = 0x741; v[1] = 0x742;
    printf("%x %x\n", v[0], *(v + 1) & 0xFF);
    return 0;
}
