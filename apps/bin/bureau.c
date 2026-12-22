/* bureau.c : BUREAU.IRX (/BIN), la commande bureau du Terminal (rapport 08 §4.2, choix T15) sortie du Terminal faute de place (lot 4B, §7).
   bureau : écrit « bureau N » (N de 1 à 4) ; bureau N : va sur ce bureau. Hors de 1-4 : « bureau : de 1 à 4 », code 2. */
#include "irx.h"

char a[8];

int main(void) {
    int n, i;
    n = lire_arguments(a, 8);
    if (!n) {
        printf("bureau %d\n", bureau() + 1);
        return 0;
    }
    for (i = 0; a[i] && a[i] != ' '; i++) ;
    if (a[i]) {
        puts("bureau : trop d'arguments");
        return 2;
    }
    if (a[1] || a[0] < '1' || a[0] > '4') {
        puts("bureau : de 1 \xE0 4");
        return 2;
    }
    aller_bureau(a[0] - '1');
    return 0;
}
