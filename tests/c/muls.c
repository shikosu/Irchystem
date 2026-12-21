/* mulh, mulhu et leurs constantes */
#include "libc.h"
int a = -30000, b = 20000;
unsigned u = 60000;
int main(void) {
    printf("%d %d %u %u\n", mulh(a, b), mulh(a, a), mulhu(u, u), mulhu(a, 2));
    printf("%d %u %d\n", mulh(-1, 1), mulhu(-1, -1), mulh(16384, 100) << 2);
    printf("%d\n", mulh(a, 16384) + mulh(16384, b));
    return 0;
}
