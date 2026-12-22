/* mv.c : MV.IRX, la commande mv du Terminal (rapport 08 §4.1) sortie en programme texte (décision du coordinateur, 22/12).
   mv SOURCE DEST : renommer() (n° 51) : fichiers et dossiers, sans rien recopier. DEST est un dossier qui existe (SOURCE y va, sous son nom) ou
   le nouveau nom. Un fichier DEST qui existe est remplacé (choix T13) : on le supprime, puis on recommence. Rien n'est écrit si tout va bien. */
#include "term/texte.h"

int c_mv(int n, char **a) {
    int r, t[3];
    char *p;
    if (n != 3) return fx_arg(a[0], n < 3 ? 0 : 1);
    r = renommer(a[1], a[2]);
    if (r == -4 && !fichier_op(4, a[1], t) && !(t[2] & 0x10)) {    /* DEST existe : un fichier prend sa place (choix T13) */
        p = a[2];
        if (!fichier_op(4, p, t) && t[2] & 0x10) {                 /* DEST est un dossier : c'est DEST/NOM qui gêne */
            fx_dans(p, a[1]);
            p = fx_p;
        }
        if (!fichier_op(4, p, t) && !(t[2] & 0x10) && !fichier_op(3, p, 0)) r = renommer(a[1], a[2]);
    }
    if (r) {
        faute(r == -1 && !fichier_op(4, a[1], t) ? a[2] : r == -4 ? a[2] : a[1], r);
        return 1;
    }
    return 0;
}

int main(void) {
    int n;
    n = tx_args("mv");
    return tx_fin(c_mv(n, tx_mots));
}
