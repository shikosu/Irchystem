/* version.c : VERSION.IRX (/BIN), la commande version du Terminal (rapport 08 §4.2) sortie du Terminal faute de place (lot 4B, §7). */
#include "irx.h"

char a[8];

int main(void) {
    if (lire_arguments(a, 8)) {
        puts("version : trop d'arguments");
        return 2;
    }
    printf("Irchystem 0.8, noyau %04x, Terminal 0.8\n", version());
    return 0;
}
