/* LIT.c : relit son entrée (lire_parent) et la rend en majuscules (vers_parent), jusqu'à la fin de l'entrée ; rend 0.
   Sur l'UART : « @LIT R n » au premier retour de lire_parent, « @LIT FIN total » à la fin. */
#include "irx8.h"
char b[64];
int main() {
    int n, i, premier = 1, total = 0;
    while (1) {
        n = NK->lire_parent(b, 64);
        if (premier) { ps("@LIT R "); pn(n); pc('\n'); premier = 0; }
        if (n <= 0) break;
        for (i = 0; i < n; i++) if (b[i] >= 97 && b[i] <= 122) b[i] = b[i] - 32;
        NK->vers_parent(b, n);
        total += n;
    }
    ps("@LIT FIN "); pn(total); pc('\n');
    return 0;
}
