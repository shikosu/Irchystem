/* plus de trois arguments, appels dans les arguments */
#include "libc.h"
int f(int a, int b, int c, int d, int e, int g, int h) { return a + b * 2 + c * 3 + d * 4 + e * 5 + g * 6 + h * 7; }
int g4(int a, int b, int c, int d) { d += a; a = b; b = d; return f(a, b, c, d, a, b, c); }
int moi(int n) { return n; }
int main(void) {
    printf("%d\n", f(1, 2, 3, 4, 5, 6, 7));
    printf("%d\n", g4(1, 2, 3, 4));
    printf("%d\n", f(moi(1), moi(2), moi(3), moi(4), moi(5), f(1, 1, 1, 1, 1, 1, 1), moi(7)));
    printf("%d %d %d %d %d %d\n", 1, 2, 3, 4, 5, 6);
    return 0;
}
