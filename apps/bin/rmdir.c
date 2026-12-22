/* rmdir.c : RMDIR.IRX (/BIN), la commande rmdir du Terminal (rapport 08 §4.4, lot 4B), sortie du Terminal faute de place (§7).
   rmdir CHEMIN : enlève un dossier vide, un seul à la fois. Le noyau refuse (−9, « occupé ») le dossier courant d'un programme qui tourne et ceux qui
   le contiennent, (−10) la racine, (−5) un dossier qui n'est pas vide. Rien n'est écrit si tout va bien. Codes : 0, 1 (échec), 2 (mauvais appel). */
#include "term/texte.h"

int c_rmdir(int n, char **a) {
    int r;
    if (n != 2) return fx_arg(a[0], n < 2 ? 0 : 1);
    r = enlever_dossier(a[1]);
    if (r) {
        faute(a[1], r == -1 ? -12 : r);
        return 1;
    }
    return 0;
}

int main(void) {
    int n;
    n = tx_args("rmdir");
    return tx_fin(c_rmdir(n, tx_mots));
}
