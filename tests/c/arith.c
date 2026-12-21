/* opérateurs sur int */
#include "libc.h"
int a = 1000, b = -7;
int main(void) {
    printf("%d %d %d %d %d\n", a + b, a - b, a * b, a / b, a % b);
    printf("%d %d %d\n", b / 2, b % 2, b * b);
    printf("%d %d %d %d\n", a & 255, a | 7, a ^ 1023, ~a);
    printf("%d %d %d\n", a << 3, b >> 1, -a);
    printf("%d %d %d %d %d %d\n", a > b, a < b, a >= 1000, a <= 999, a == 1000, a != 1000);
    printf("%d %d %d\n", !a, !!a, !(a - 1000));
    printf("%d\n", 30000 + a * 30);
    return 0;
}
