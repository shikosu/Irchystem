/* cp.c : CP.IRX, la commande cp du Terminal (rapport 08 §4.1) sortie en programme texte (décision du coordinateur, 22/12).
   cp SOURCE DEST : SOURCE est un fichier. DEST est un dossier qui existe (alors DEST/NOM) ou le nom du nouveau fichier ; s'il existe déjà, il est
   remplacé (choix T13). Copie octet pour octet, CR compris (flux du moniteur en mode 0, taille exacte par fichier_op(4)). Même fichier :
   « cp : SOURCE et DEST sont le même fichier », code 1. Rien n'est écrit si tout va bien. Un flux en lecture et un en écriture sont ouverts
   ensemble : le programme n'écrit rien (tampon de texte.h, jamais vidé avant la fin) tant qu'ils le sont. Si la copie échoue, le fichier
   commencé est supprimé. Échap : le Terminal arrête le programme (le fichier commencé reste, fermé ou non). */
#include "term/texte.h"

int c_cp(int n, char **a) {
    int r, w, t[3];
    char *d;
    if (n != 3) return fx_arg(a[0], n < 3 ? 0 : 1);
    if (fx_ouvre(a[1])) return 1;
    d = a[2];
    if (!fichier_op(4, d, t) && t[2] & 0x10) {     /* DEST est un dossier : DEST/NOM */
        fx_dans(d, a[1]);
        d = fx_p;
    }
    if (fx_meme(a[1], d)) {
        strcpy(fx_l, a[1]);
        fx_cat(fx_l, " et ");
        fx_cat(fx_l, d);
        fx_cat(fx_l, " sont le m\xEAme fichier");
        faute_txt(a[0], fx_l);
        return 1;
    }
    r = fichier_op(2, d, 0);
    if (r) {
        faute(d, r);
        return 1;
    }
    w = 0;
    while ((n = fx_bloc())) {
        w = apific(9, tlire, 0, n);
        if (w) break;
    }
    r = apific(10, 0, 0, 0);       /* ferme le fichier écrit, quoi qu'il arrive */
    if (fx_arret) {                /* Échap : la copie commencée n'est pas gardée */
        fichier_op(3, d, 0);
        return fx_stop(a[0]);
    }
    if (w || r || fx_err) {
        r = w ? w : r;
        faute(d, fx_err ? -8 : r == 0x1004 || r == 0x1005 ? -7 : -8);
        fichier_op(3, d, 0);       /* la copie ratée n'est pas gardée */
        return 1;
    }
    return 0;
}

int main(void) {
    int n;
    n = tx_args("cp");
    return tx_fin(c_cp(n, tx_mots));
}
