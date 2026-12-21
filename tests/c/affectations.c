/* affectations composées, en chaîne, virgule */
#include "libc.h"
int g[3];
int i;
int suiv(void) { return i++; }
int main(void) {
    int a, b, c;
    a = b = c = 5;
    a += 3; b -= 10; c *= -4;
    printf("%d %d %d\n", a, b, c);
    a /= 3; b %= 3; c >>= 2;
    printf("%d %d %d\n", a, b, c);
    a <<= 4; b |= 8; c ^= 3; a &= 0x3C;
    printf("%d %d %d\n", a, b, c);
    g[suiv()] += 5;
    g[suiv()]++;
    ++g[suiv()];
    printf("%d %d %d %d\n", g[0], g[1], g[2], i);
    a = (b = 3, b + 1);
    printf("%d %d\n", a, b);
    a = b++ + 10; c = --b;
    printf("%d %d %d\n", a, b, c);
    return 0;
}
