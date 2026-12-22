/* BOUCLE.c : écrit sans fin les lettres a, b, c... z, a, b... un caractère par appel de vers_parent. Attaché, il attend (état 2) quand sa sortie est pleine.
   NON attaché il ne rendrait jamais la main (vers_parent jette tout et revient) : il se contente alors de rendre 0 tout de suite. */
#include "irx8.h"
int main() {
    int i = 0;
    int t[5];
    char c[1]; char nm[20];
    NK->info_place(NK->ma_place(), nm, t);
    if (t[3] < 0) return 0;
    while (1) {
        c[0] = 97 + i % 26;
        NK->vers_parent(c, 1);
        i++;
    }
}
