/* carte.c : CARTE.IRX (/BIN), la commande carte du Terminal (rapport 08 §4.2) sortie du Terminal faute de place (lot 4B, §7).
   La carte graphique reconnue par le noyau : 0 étape 9, 1 étape 10 avec LINE_V, 2 v2, 3 v2 avec LINE_V, autre : inconnue. */
#include "irx.h"

char a[8];
char *noms[4] = { "\xE9tape 9", "\xE9tape 10 avec LINE_V", "v2", "v2 avec LINE_V" };

int main(void) {
    int k;
    if (lire_arguments(a, 8)) {
        puts("carte : trop d'arguments");
        return 2;
    }
    k = carte();
    printf("carte graphique : %s (carte() = %d)\n", k >= 0 && k < 4 ? noms[k] : "inconnue", k);
    return 0;
}
