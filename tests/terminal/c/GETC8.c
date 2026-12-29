/* GETC8.c : lit son entrée par getchar() (lib/irx.h) jusqu'à la fin et écrit « car=N lig=M som=S » (caractères, LF, somme des caractères sur 16 bits). Avec l'argument
   « p » : ne lit que 3 caractères, écrit « p=abc » et part sans lire le reste (« programme qui ne lit pas tout »). Sert au banc du shell (rapport 31 §4). */
#include "irx.h"
char arg[8];
int main() {
    int c, i;
    unsigned n = 0, l = 0, s = 0;
    NOYAU->lire_arguments(arg, 8);
    if (arg[0] == 112) {
        printf("p=");
        for (i = 0; i < 3; i++) { c = getchar(); if (c >= 0) putchar(c); }
        putchar(10);
        return 0;
    }
    while (1) {
        c = getchar();
        if (c < 0) break;
        n++;
        s += c;
        if (c == 10) l++;
    }
    printf("car=%u lig=%u som=%u\n", n, l, s);
    return 0;
}
