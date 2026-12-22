/* heure.c : HEURE.IRX, la commande heure du Terminal (rapport 06 §3, 08 §4.2), sortie en programme texte (§7).
   heure : écrit HH:MM:SS ; heure HH:MM[:SS] : règle l'heure (rien d'écrit). Autre chose : « heure : de 00:00 à 23:59 », code 2. */
#include "irx.h"

char a[64];

int deux(char *s, int *v) {
    if (s[0] < '0' || s[0] > '9' || s[1] < '0' || s[1] > '9') return 0;
    *v = (s[0] - '0') * 10 + s[1] - '0';
    return 1;
}

int main(void) {
    int h, m, s, k;
    k = lire_arguments(a, 64);
    if (!k) {
        heure(&h, &m, &s);
        printf("%02d:%02d:%02d\n", h, m, s);
        return 0;
    }
    s = 0;
    if ((k == 5 || k == 8) && deux(a, &h) && a[2] == ':' && deux(a + 3, &m) && h < 24 && m < 60
        && (k == 5 || a[5] == ':' && deux(a + 6, &s) && s < 60)) {
        regler_heure(h, m, s);
        return 0;
    }
    puts("heure : de 00:00 \xE0 23:59");
    return 2;
}
