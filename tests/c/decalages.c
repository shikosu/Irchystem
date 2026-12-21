/* décalages constants et variables, modulo 16 */
#include "libc.h"
int a = -1000;
unsigned u = 0x8001;
int main(void) {
    int i;
    for (i = 0; i < 18; i += 5) printf("%d %d %x %x / ", a >> i, a << i, u >> i, u << i & 0xFFFF);
    printf("%d %x\n", a >> 15, u >> 15);
    printf("%x %x\n", 1 << 15, (u & 0x8000) >> 8);
    printf("%d\n", (u & 0x8000) != 0);
    if (u & 0x8000) puts("bit 15");
    if (!(a & 0x8000)) puts("non"); else puts("negatif");
    return 0;
}
