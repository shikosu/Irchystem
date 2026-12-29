/* wc.c : WC.IRX, la commande wc du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   wc FICHIER... : une ligne « %7u %7u %7u NOM » par fichier : lignes (nombre de LF), mots, octets (la taille du fichier) ; plus d'un fichier :
   une ligne total. Nombres sur 32 bits ; plus de 7 chiffres : la colonne s'élargit. */
#include "term/texte.h"

/* c[0..5] : lignes, mots, octets (des paires) */
void fx_aff(unsigned *c, char *nom) {
    int i;
    for (i = 0; i < 6; i += 2) {
        ecrit_32(c[i], c[i + 1], 7);
        if (i < 4 || nom) ecrit(" ");
    }
    if (nom) ecrit(nom);
    ecrit("\n");
}

unsigned tot[6];
int nf;                            /* fichiers demandés */

int wc_un(char *nom) {
    unsigned c[6];
    int o, k, m, nb;
    nf++;
    if (fx_ouvre(nom)) return 1;
    for (k = 0; k < 6; k++) c[k] = 0;
    if (nom) {
        c[4] = fx_rh;
        c[5] = fx_rl;
    }
    m = 0;                     /* 1 : on est dans un mot */
    while ((nb = fx_bloc())) {
        if (!nom) fx_add(c + 4, 0, nb);      /* l'entrée n'a pas de taille : on la compte */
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
    if (fx_arret) return 130;
    if (fx_fin(nom)) return 1;
    fx_aff(c, nom);
    for (k = 0; k < 6; k += 2) fx_add(tot + k, c[k], c[k + 1]);
    return 0;
}

int c_wc(int n, char **a) {
    int i, k, r;
    if (n < 2) return tx_tube & 1 ? wc_un(0) : fx_arg(a[0], 3);
    for (r = 0, i = 1; i < n; i++) {
        k = pour_tous(a[i], wc_un);
        if (k == 130) return fx_stop(a[0]);
        r |= k;
    }
    if (nf > 1) fx_aff(tot, "total");
    return r;
}

int main(void) {
    int n;
    n = tx_args("wc");
    return tx_fin(c_wc(n, tx_mots));
}
