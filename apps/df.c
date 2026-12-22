/* df.c : DF.IRX, la commande df du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   df : « carte SD : LIBRE Ko libres sur TOTAL Ko ». place_carte() lit au plus 256 secteurs de FAT par appel : on la rappelle jusqu'à 0.
   Un programme texte ne rend pas la main entre deux appels (pas de fenêtre) : sur une grosse carte, l'écran attend la fin ; Échap
   tenue l'arrête entre deux appels (rapport 08 §3.8). */
#include "term/texte.h"

int c_df(int n, char **a) {
    int r, t[5];
    if (n > 1) return fx_arg(a[0], 1);
    while ((r = place_carte(t)) > 0) if (interrompu()) return fx_stop(a[0]);
    if (r) {
        faute(a[0], r);
        return 1;
    }
    ecrit("carte SD : ");
    ecrit_32(t[0], t[1], 0);
    ecrit(" Ko libres sur ");
    ecrit_32(t[2], t[3], 0);
    ecrit(" Ko\n");
    return 0;
}

int main(void) {
    int n;
    n = tx_args("df");
    return tx_fin(c_df(n, tx_mots));
}
