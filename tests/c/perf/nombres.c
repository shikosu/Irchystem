/* 300 nombres écrits en décimal dans un tampon */
#include "perf.h"
char *noyau(char *d, unsigned v);

#ifdef ASM
asm(".include \"nombres.s\"");
#else
char *noyau(char *d, unsigned v) {
    char t[6];
    char *p;
    p = t;
    do {
        *p++ = '0' + v % 10;
        v /= 10;
    } while (v);
    while (p != t) *d++ = *--p;
    *d++ = ' ';
    return d;
}
#endif

char tampon[1900];
int main(void) {
    int i;
    char *d;
    d = tampon;
    for (i = 0; i < 300; i++) {
        CHRONO = 1;
        d = noyau(d, graine);
        CHRONO = 0;
        hasard();
    }
    *d = 0;
    printf("%x\n", somme(tampon, d - tampon));
    return 0;
}
