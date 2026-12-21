/* unsigned : division, décalage, comparaison */
#include "libc.h"
unsigned u = 50000, v = 3;
int n = -1;
int main(void) {
    printf("%u %u %u\n", u / v, u % v, u + 20000);
    printf("%u %u %u\n", u >> 4, u << 1, -u);
    printf("%d %d %d %d\n", u > v, u > 40000, u < 0x8000, n > 0);
    printf("%d %d\n", u > n, v > n);       /* n devient 65535 */
    printf("%u %d\n", n / v, n / 3);
    printf("%d %d\n", 40000 > 1, 0xFFFF == n);
    return 0;
}
