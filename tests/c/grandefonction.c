/* fonction de plus de 256 mots : sauts allongés, R7 gardé */
#include "libc.h"
int g;
int f(int n) {
    int i, s;
    s = 0;
    for (i = 0; i < n; i++) {
        if (i == 5000) return -1;
        if (i % 2 == 1) s += i * 2 ^ 74; else s -= (i & 2) + 2002;
        if (i % 3 == 2) s += i * 3 ^ 111; else s -= (i & 3) + 3003;
        if (i % 4 == 3) s += i * 4 ^ 148; else s -= (i & 4) + 4004;
        if (i % 5 == 4) s += i * 5 ^ 185; else s -= (i & 5) + 5;
        if (i % 6 == 5) s += i * 6 ^ 222; else s -= (i & 6) + 1006;
        if (i % 7 == 6) s += i * 7 ^ 259; else s -= (i & 7) + 2007;
        if (i % 8 == 7) s += i * 8 ^ 296; else s -= (i & 8) + 3008;
        if (i % 9 == 8) s += i * 9 ^ 333; else s -= (i & 9) + 4009;
        if (i % 10 == 9) s += i * 10 ^ 370; else s -= (i & 10) + 10;
        if (i % 11 == 10) s += i * 11 ^ 407; else s -= (i & 11) + 1011;
        if (i % 12 == 11) s += i * 12 ^ 444; else s -= (i & 12) + 2012;
        if (i % 13 == 12) s += i * 13 ^ 481; else s -= (i & 13) + 3013;
        if (i % 14 == 13) s += i * 14 ^ 518; else s -= (i & 14) + 4014;
        if (i % 15 == 14) s += i * 15 ^ 555; else s -= (i & 15) + 15;
        if (i % 16 == 15) s += i * 16 ^ 592; else s -= (i & 16) + 1016;
        if (i % 17 == 16) s += i * 17 ^ 629; else s -= (i & 17) + 2017;
        if (i % 18 == 17) s += i * 18 ^ 666; else s -= (i & 18) + 3018;
        if (i % 19 == 18) s += i * 19 ^ 703; else s -= (i & 19) + 4019;
        if (i % 20 == 19) s += i * 20 ^ 740; else s -= (i & 20) + 20;
        if (i % 21 == 20) s += i * 21 ^ 777; else s -= (i & 21) + 1021;
        if (i % 22 == 21) s += i * 22 ^ 814; else s -= (i & 22) + 2022;
        if (i % 23 == 22) s += i * 23 ^ 851; else s -= (i & 23) + 3023;
        if (i % 24 == 23) s += i * 24 ^ 888; else s -= (i & 24) + 4024;
        if (i % 25 == 24) s += i * 25 ^ 925; else s -= (i & 25) + 25;
    }
    return s;
}
int main(void) { printf("%d %d %d\n", f(0), f(1), f(10)); return 0; }
