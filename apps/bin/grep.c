/* grep.c : GREP.IRX, la commande grep du Terminal (rapport 08 §4.1) sortie en programme texte (§7).
   grep [-i] [-n] [-v] [-c] MOTIF FICHIER... : MOTIF est une chaîne fixe (entre guillemets s'il a des espaces). -i : majuscules et minuscules
   confondues (ASCII et Latin-1) ; -n : N:ligne ; -v : les lignes qui ne le contiennent pas ; -c : seulement le nombre de lignes. Plus d'un
   fichier : NOM: devant. Une ligne est comparée et écrite sur ses 200 premiers caractères. Code 0 si une ligne est choisie, 1 sinon, 2 en cas d'erreur. */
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

int c_grep(int n, char **a) {
    unsigned ln[2], nsel[2];
    int dr, i, sel, trouve, err;
    i = option(a, n, "invc", &dr);
    if (i < 0) return 2;
    if (i >= n) return fx_arg(a[0], 0);
    if (i == n - 1) return fx_arg(a[0], 3);
    trouve = err = 0;
    for (sel = i + 1; sel < n; sel++) {
        if (fx_ouvre(a[sel])) {
            err = 1;
            continue;
        }
        ln[0] = ln[1] = nsel[0] = nsel[1] = 0;
        while (fx_ligne(1)) {
            fx_inc(ln);
            if (!(fx_trouve(a[i], dr & 1) ^ (dr >> 2 & 1))) continue;
            fx_inc(nsel);
            if (!(dr & 8)) {
                if (n - i > 2) {
                    ecrit(a[sel]);
                    ecrit(":");
                }
                if (dr & 2) {
                    ecrit_32(ln[0], ln[1], 0);
                    ecrit(":");
                }
                ecrit(fx_l);
                ecrit("\n");
            }
        }
        if (fx_arret) return fx_stop(a[0]);
        if (fx_fin(a[sel])) err = 1;
        if (dr & 8) {
            if (n - i > 2) {
                ecrit(a[sel]);
                ecrit(":");
            }
            ecrit_32(nsel[0], nsel[1], 0);
            ecrit("\n");
        }
        if (!fx_zero(nsel)) trouve = 1;
    }
    return err ? 2 : !trouve;
}

int main(void) {
    int n;
    n = tx_args("grep");
    return tx_fin(c_grep(n, tx_mots));
}
