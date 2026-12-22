/* ARGS8.c : écrit sur l'UART ce que lire_arguments rend : « @ARGS8 A r hex » avec max = 100, puis « @ARGS8 B r hex suite » avec max = 5
   (suite = le mot juste après la fenêtre de 5 cases : doit rester 1 = intact). hex = les caractères, 2 chiffres chacun, « - » si vide. */
#include "irx8.h"
char buf[100];
void aff(char *tag, int r, int max) {
    int i = 0;
    ps("@ARGS8 "); ps(tag); pc(' '); pn(r); pc(' ');
    while (i < max && buf[i] != 1 && buf[i]) { ph2(buf[i]); i++; }
    if (!i) pc('-');
    pc(' '); pn(buf[max]); pc('\n');
}
int main() {
    int i, r;
    for (i = 0; i < 100; i++) buf[i] = 1;
    r = NK->lire_arguments(buf, 100);
    aff("A", r, 98);
    for (i = 0; i < 100; i++) buf[i] = 1;
    r = NK->lire_arguments(buf, 5);
    aff("B", r, 5);
    return 0;
}
