/* head.c : HEAD.IRX, la commande head du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   head [-n N] FICHIER : les N premières lignes (10 par défaut) ; une ligne de plus de 200 caractères est écrite en entier. */
#include "term/texte.h"

int c_head(int n, char **a) {
    int i, k;
    i = fx_ht(n, a, &k);
    if (i < 0) return 2;
    if (fx_ouvre(a[i])) return 1;
    while (k > 0 && fx_ligne(0)) {
        ecrit(fx_l);
        if (!fx_cont) {
            ecrit("\n");
            k--;
        }
    }
    if (fx_arret) return fx_stop(a[0]);
    return fx_fin(a[i]);
}

int main(void) {
    int n;
    n = tx_args("head");
    return tx_fin(c_head(n, tx_mots));
}
