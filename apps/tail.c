/* tail.c : TAIL.IRX, la commande tail du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   tail [-n N] FICHIER : les N dernières lignes (10 par défaut). Le fichier est lu deux fois (compter, puis sauter), sans tampon de lignes.
   Une dernière ligne sans LF compte comme une ligne. */
#include "term/texte.h"

int c_tail(int n, char **a) {
    unsigned s[2];
    int i, k;
    i = fx_ht(n, a, &k);
    if (i < 0) return 2;
    if (fx_ouvre(a[i])) return 1;
    s[0] = s[1] = 0;
    while (fx_ligne(1)) fx_inc(s);          /* première lecture : on compte les lignes */
    if (fx_arret) return fx_stop(a[0]);
    if (fx_fin(a[i]) || fx_ouvre(a[i])) return 1;
    if (!s[0] && s[1] < k) s[1] = 0; else {     /* à sauter : lignes - N */
        if (s[1] < k) s[0]--;
        s[1] -= k;
    }
    while (fx_ligne(0)) {                   /* seconde lecture : on saute, puis on écrit */
        if (!fx_zero(s)) {
            if (!fx_cont) {
                if (!s[1]) s[0]--;
                s[1]--;
            }
        } else {
            ecrit(fx_l);
            if (!fx_cont) ecrit("\n");
        }
    }
    if (fx_arret) return fx_stop(a[0]);
    return fx_fin(a[i]);
}

int main(void) {
    int n;
    n = tx_args("tail");
    return tx_fin(c_tail(n, tx_mots));
}
