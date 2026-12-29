/* grep.c : GREP.IRX, la commande grep du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   grep [-i] [-n] [-v] [-c] MOTIF FICHIER... : MOTIF est une chaîne fixe (entre guillemets s'il a des espaces). -i : majuscules et minuscules
   confondues (ASCII et Latin-1) ; -n : N:ligne ; -v : les lignes qui ne le contiennent pas ; -c : seulement le nombre de lignes. Plus d'un
   fichier (ou un joker, rapport 10 §3) : NOM: devant. Une ligne est comparée et écrite sur ses 200 premiers caractères. Code 0 si une ligne est choisie, 1 sinon, 2 en cas d'erreur. */
#include "term/texte.h"

int fx_min(int c) {                 /* minuscule (ASCII et lettres Latin-1) */
    return c >= 'A' && c <= 'Z' || c >= 0xC0 && c <= 0xDE && c != 0xD7 ? c + 32 : c;
}

/* 1 si fx_l contient m */
int fx_trouve(char *m, int ci) {
    int i, k, x, y;
    for (i = 0; ; i++)
        for (k = 0; ; k++) {
            if (!m[k]) return 1;
            x = fx_l[i + k];
            y = m[k];
            if (!x) return 0;
            if (ci) {
                x = fx_min(x);
                y = fx_min(y);
            }
            if (x != y) break;
        }
}

char *gr_m;                        /* MOTIF */
int gr_dr, gr_noms, gr_vu;         /* les options ; 1 : NOM: devant ; 1 : une ligne a été choisie */

int grep_un(char *nom) {
    unsigned ln[2], nsel[2];
    if (fx_ouvre(nom)) return 1;
    ln[0] = ln[1] = nsel[0] = nsel[1] = 0;
    while (fx_ligne(1)) {
        fx_inc(ln);
        if (!(fx_trouve(gr_m, gr_dr & 1) ^ (gr_dr >> 2 & 1))) continue;
        fx_inc(nsel);
        if (!(gr_dr & 8)) {
            if (gr_noms) {
                ecrit(nom);
                ecrit(":");
            }
            if (gr_dr & 2) {
                ecrit_32(ln[0], ln[1], 0);
                ecrit(":");
            }
            ecrit(fx_l);
            ecrit("\n");
        }
    }
    if (!fx_zero(nsel)) gr_vu = 1;
    if (fx_arret) return 130;
    ln[0] = fx_fin(nom);
    if (gr_dr & 8) {
        if (gr_noms) {
            ecrit(nom);
            ecrit(":");
        }
        ecrit_32(nsel[0], nsel[1], 0);
        ecrit("\n");
    }
    return ln[0];
}

int c_grep(int n, char **a) {
    int i, k, err;
    i = option(a, n, "invc", &gr_dr);
    if (i < 0) return 2;
    if (i >= n) return fx_arg(a[0], 0);
    if (i == n - 1 && !(tx_tube & 1)) return fx_arg(a[0], 3);
    gr_m = a[i++];
    if (i == n) return grep_un(0) == 130 ? fx_stop(a[0]) : !gr_vu;
    gr_noms = n - i > 1 || joker(a[i]);
    for (err = 0; i < n; i++) {
        k = pour_tous(a[i], grep_un);
        if (k == 130) return fx_stop(a[0]);
        err |= k;
    }
    return err ? 2 : !gr_vu;
}

int main(void) {
    int n;
    n = tx_args("grep");
    return tx_fin(c_grep(n, tx_mots));
}
