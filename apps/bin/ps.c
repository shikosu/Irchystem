/* ps.c : PS.IRX (/BIN), la commande ps du Terminal (rapport 08 §4.2) sortie du Terminal faute de place (lot 4B, §7).
   Une ligne d'en-tête, puis une ligne par place prise, dans l'ordre des places, sauf ps lui-même (qui n'existe que le temps de la commande).
   Colonne 0 : * pour le Terminal qui l'a lancé (son parent), sinon une espace. */
#include "irx.h"

char a[8];

int main(void) {
    int p, me, par, i, t[5];
    char nom[16];
    if (lire_arguments(a, 8)) {
        puts("ps : trop d'arguments");
        return 2;
    }
    me = ma_place();
    info_place(me, nom, t);
    par = t[3];
    puts("  N  NOM          FEN  MOTS  TEMPS  PARENT");
    for (p = 0; p < 16; p++) {
        if (p == me || info_place(p, nom, t) != 1) continue;
        printf("%c%2u  %s", p == par ? '*' : ' ', p, nom);
        for (i = strlen(nom); i < 12; i++) putchar(' ');
        printf(" %3u %5u %3u:%02u", t[0], t[2], t[1] / 60, t[1] % 60);
        if (t[3] >= 0) printf("  %u", t[3]);
        putchar('\n');
    }
    return 0;
}
