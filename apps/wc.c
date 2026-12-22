/* wc.c : WC.IRX, la commande wc du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   wc FICHIER... : une ligne « %7u %7u %7u NOM » par fichier : lignes (nombre de LF), mots, octets (la taille du fichier) ; plus d'un fichier :
   une ligne total. Nombres sur 32 bits ; plus de 7 chiffres : la colonne s'élargit. */
#include "term/texte.h"

/* c[0..5] : lignes, mots, octets (des paires) */
void fx_aff(unsigned *c, char *nom) {
    int i;
    for (i = 0; i < 6; i += 2) {
        ecrit_32(c[i], c[i + 1], 7);
        ecrit(" ");
    }
    ecrit(nom);
    ecrit("\n");
}

int c_wc(int n, char **a) {
    unsigned c[6], tot[6];
    int i, o, k, m, r, nb;
    if (n < 2) return fx_arg(a[0], 3);
    r = 0;
    for (i = 0; i < 6; i++) tot[i] = 0;
    for (i = 1; i < n; i++) {
        if (fx_ouvre(a[i])) {
            r = 1;
            continue;
        }
        for (k = 0; k < 6; k++) c[k] = 0;
        c[4] = fx_rh;
        c[5] = fx_rl;
        m = 0;                     /* 1 : on est dans un mot */
        while ((nb = fx_bloc())) {
            for (o = 0; o < nb; o++) {
                k = fx_o(o);
                if (k == '\n') fx_inc(c);
                if (k == ' ' || k == '\t' || k == '\r' || k == '\n') m = 0;
                else if (!m) {
                    m = 1;
                    fx_inc(c + 2);
                }
            }
        }
        if (fx_arret) return fx_stop(a[0]);
        if (fx_fin(a[i])) {
            r = 1;
            continue;
        }
        fx_aff(c, a[i]);
        for (k = 0; k < 6; k += 2) fx_add(tot + k, c[k], c[k + 1]);
    }
    if (n > 2) fx_aff(tot, "total");
    return r;
}

int main(void) {
    int n;
    n = tx_args("wc");
    return tx_fin(c_wc(n, tx_mots));
}
