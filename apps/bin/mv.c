/* mv.c : MV.IRX, la commande mv du Terminal (rapport 08 §4.1) sortie en programme texte (décision du coordinateur, 22/12).
   mv [-f] SOURCE DEST : renommer() (n° 51) : fichiers et dossiers, sans rien recopier. DEST est un dossier qui existe (SOURCE y va, sous son nom) ou
   le nouveau nom. Un fichier DEST qui existe est remplacé (choix T13) : on le supprime, puis on recommence. Rien n'est écrit si tout va bien.
   SOURCE avec un joker (rapport 10 §3) : DEST doit être un dossier ; les dossiers ne bougent pas. S'il y a des fichiers à
   remplacer, elle les compte et demande avant, comme cp (choix N7 de Téo) ; -f s'en passe. */
#include "term/texte.h"
#include "term/remplace.c"

char *mv_d;                        /* DEST */

int mv_un(char *src) {
    int r, t[3];
    char *p;
    if (interrompu()) return 130;
    r = renommer(src, mv_d);
    if (r == -4 && !fichier_op(4, src, t) && !(t[2] & 0x10)) {    /* DEST existe : un fichier prend sa place (choix T13) */
        p = mv_d;
        if (!fichier_op(4, p, t) && t[2] & 0x10) {                 /* DEST est un dossier : c'est DEST/NOM qui gêne */
            fx_dans(p, src);
            p = fx_p;
        }
        if (!fichier_op(4, p, t) && !(t[2] & 0x10) && !fichier_op(3, p, 0)) r = renommer(src, mv_d);
    }
    if (r) {
        faute(r == -1 && !fichier_op(4, src, t) ? mv_d : r == -4 ? mv_d : src, r);
        return 1;
    }
    if (!fichier_op(4, src, t)) return 0;      /* encore là (DEST est son propre dossier) : son numéro n'a pas changé */
    jk_k--;                        /* parti du dossier : le suivant a pris son numéro */
    return 0;
}

int c_mv(int n, char **a) {
    int i, r, dr, t[3];
    i = option(a, n, "f", &dr);
    if (i < 0) return 2;
    if (n - i != 2) return fx_arg(a[0], n - i < 2 ? 0 : 1);
    mv_d = a[i + 1];
    if (joker(a[i])) {
        r = fichier_op(4, mv_d, t);
        if (r || !(t[2] & 0x10)) {     /* plusieurs fichiers : DEST doit être un dossier */
            faute(mv_d, r == -1 ? -12 : r ? r : -3);
            return 1;
        }
        r = dr ? 1 : remplace(a[i], mv_d, "d\xE9plac\xE9");
        if (r != 1) return r ? fx_stop(a[0]) : 1;
    }
    r = pour_tous(a[i], mv_un);
    return r == 130 ? fx_stop(a[0]) : r;
}

int main(void) {
    int n;
    n = tx_args("mv");
    return tx_fin(c_mv(n, tx_mots));
}
