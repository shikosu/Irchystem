/* uptime.c : UPTIME.IRX (/BIN), la commande uptime du Terminal (rapport 08 §4.2) sortie du Terminal faute de place (lot 4B, §7).
   L'heure, depuis combien de temps le noyau est en marche, le nombre de programmes (uptime ne se compte pas). */
#include "irx.h"

char a[8];

int main(void) {
    int h, m, s, d[4], t[5];
    if (lire_arguments(a, 8)) {
        puts("uptime : trop d'arguments");
        return 2;
    }
    heure(&h, &m, &s);
    depuis_depart(d);
    memoire_libre(t, 5);
    printf("%02d:%02d:%02d  en marche depuis %u j ", h, m, s, d[0]);
    printf("%02d:%02d:%02d, %u programmes\n", d[1], d[2], d[3], 15 - t[0]);
    return 0;
}
