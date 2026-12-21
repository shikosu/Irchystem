/* factorielle, Ackermann, tours de Hanoï, récursion croisée */
#include "libc.h"
int fact(int n) { return n < 2 ? 1 : n * fact(n - 1); }
int ack(int m, int n) { return !m ? n + 1 : !n ? ack(m - 1, 1) : ack(m - 1, ack(m, n - 1)); }
int coups;
void hanoi(int n, int a, int b, int c) { if (n) { hanoi(n - 1, a, c, b); coups++; hanoi(n - 1, c, b, a); } }
int impair(int n);
int pair(int n) { return n ? impair(n - 1) : 1; }
int impair(int n) { return n ? pair(n - 1) : 0; }
int main(void) {
    hanoi(9, 1, 2, 3);
    printf("%d %d %d %d %d\n", fact(7), ack(2, 6), coups, pair(1000), impair(1000));
    return 0;
}
