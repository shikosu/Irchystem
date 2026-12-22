/* kill.c : KILL.IRX (/BIN), la commande kill du Terminal (rapport 08 §4.2, choix T12) sortie du Terminal faute de place (lot 4B, §7).
   kill [-9] N : terminer(N, 0) (FERMER à ses fenêtres) ; -9 : tout de suite. kill [-9] NOM : toutes les places de ce nom (avec ou sans .IRX).
   Rien n'est écrit si tout va bien. Erreurs : « kill : N : pas de programme », « NOM : pas de programme », « kill : c'est le Terminal lui-même »
   (le parent de kill : on le ferme par exit) : code 1. kill ne se compte pas parmi les programmes qu'il cherche. */
#include "term/texte.h"

int c_kill(int n, char **a) {
    int dr, i, p, e, nb, soi, num, me, par, t[5];
    char nom[16], *s;
    i = option(a, n, "9", &dr);
    if (i < 0) return 2;
    if (i >= n || n - i > 1) return fx_arg(a[0], i >= n ? 0 : 1);
    s = a[i];
    num = *s != 0;                            /* un numéro de place, sinon un nom (avec ou sans .IRX) */
    for (p = 0; s[p]; p++) if (s[p] < '0' || s[p] > '9') num = 0;
    p = atoi(s);
    fx_p[0] = 0;
    if (strlen(s) < 20) {
        strcpy(fx_p, s);
        for (e = 0; s[e] && s[e] != '.'; e++) ;
        if (!s[e]) fx_cat(fx_p, ".IRX");
    }
    me = ma_place();
    info_place(me, nom, t);
    par = t[3];
    nb = soi = 0;
    for (e = 0; e < 16; e++)
        if (e != me && info_place(e, nom, t) == 1 && (num ? e == p : fx_meme(nom, fx_p))) {
            if (e == par) soi = 1;
            else {
                terminer(e, dr & 1);
                nb++;
            }
        }
    if (soi) faute_txt(a[0], "c'est le Terminal lui-m\xEAme");
    else if (!nb && num) {
        strcpy(fx_l, s);
        fx_cat(fx_l, " : pas de programme");
        faute_txt(a[0], fx_l);
    } else if (!nb) faute_txt(s, "pas de programme");
    return soi || !nb;
}

int main(void) {
    int n;
    n = tx_args("kill");
    return tx_fin(c_kill(n, tx_mots));
}
