/* découpe un texte en mots et compte les mots différents */
#include "perf.h"
int vu[64];
int noyau(char *s);

#ifdef ASM
asm(".include \"hachage.s\"");
#else
int noyau(char *s) {
    int c, h, n, i;
    for (i = 0; i < 64; i++) vu[i] = 0;
    n = 0;
    while (1) {
        while (*s == ' ') s++;
        if (!*s) return n;
        h = 0;
        while ((c = *s) && c != ' ') { h = h * 5 + c; s++; }
        h &= 1023;
        if (!(vu[h >> 4] >> (h & 15) & 1)) { vu[h >> 4] |= 1 << (h & 15); n++; }
    }
}
#endif

char texte[1600];
int main(void) {
    int i, n;
    for (i = 0; i < 1599; i++) texte[i] = hasard() % 5 ? 'a' + hasard() % 4 : ' ';
    CHRONO = 1;
    n = noyau(texte);
    CHRONO = 0;
    printf("%d %x\n", n, somme(vu, 64));
    return 0;
}
