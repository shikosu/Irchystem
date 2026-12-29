/* hexdump.c : HEXDUMP.IRX, la commande hexdump du Terminal (rapport 08 §4.1, choix T11) sortie en programme texte (§7).
   hexdump [-n N] FICHIER : 16 octets par ligne, 73 colonnes : la position sur 6 chiffres hexadécimaux, 2 espaces, 16 octets séparés par
   une espace, 2 espaces, les caractères (de 32 à 126 tels quels, les autres en « . »). La dernière ligne garde l'alignement. -n N : les N premiers octets. */
#include "term/texte.h"

void fx_hex(char *d, unsigned v, int k) {     /* les k chiffres hexadécimaux de v (majuscules) en d */
    int c;
    while (k--) {
        c = v & 15;
        d[k] = c + (c < 10 ? '0' : 'A' - 10);
        v >>= 4;
    }
}

/* Une ligne : la position (h, l), puis les k octets de b */
void fx_dump(unsigned h, unsigned l, int *b, int k) {
    int j;
    for (j = 0; j < 57; j++) fx_l[j] = ' ';
    fx_hex(fx_l, h, 2);
    fx_hex(fx_l + 2, l, 4);
    for (j = 0; j < k; j++) {
        fx_hex(fx_l + 8 + 3 * j, b[j], 2);
        fx_l[57 + j] = b[j] >= 32 && b[j] < 127 ? b[j] : '.';
    }
    fx_l[57 + k] = '\n';
    fx_l[58 + k] = 0;
    ecrit(fx_l);
}

int c_hexdump(int n, char **a) {
    unsigned p[2];
    int dr, i, o, nb, k, b[16], m, lim;
    i = option(a, n, "n", &dr);
    if (i < 0) return 2;
    lim = -1;
    if (dr & 1 && (lim = fx_nombre(a[0], n, a, &i)) < 0) return 2;
    if (i >= n && !(tx_tube & 1) || n - i > 1) return fx_arg(a[0], i >= n ? 3 : 1);
    if (fx_ouvre(a[i])) return 1;
    p[0] = p[1] = k = 0;
    m = lim;                       /* octets qu'il reste à montrer (-1 : tous) */
    while (m && (nb = fx_bloc())) {
        for (o = 0; o < nb && m; o++) {
            b[k++] = fx_o(o);
            if (m > 0) m--;
            if (k == 16) {
                fx_dump(p[0], p[1], b, 16);
                fx_add(p, 0, 16);
                k = 0;
            }
        }
    }
    if (fx_arret) return fx_stop(a[0]);
    if (k) fx_dump(p[0], p[1], b, k);
    return fx_fin(a[i]);
}

int main(void) {
    int n;
    n = tx_args("hexdump");
    return tx_fin(c_hexdump(n, tx_mots));
}
