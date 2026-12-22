/* mkdir.c : MKDIR.IRX (/BIN), la commande mkdir du Terminal (rapport 08 §4.4, lot 4B), sortie du Terminal faute de place (§7).
   mkdir CHEMIN : crée un dossier ; le dossier qui le contient doit exister (pas de -p), un seul dossier à la fois. Le chemin part du dossier
   courant du Terminal (le programme prend celui de son lanceur, §6.3). Rien n'est écrit si tout va bien. Codes : 0, 1 (échec), 2 (mauvais appel). */
#include "term/texte.h"

int c_mkdir(int n, char **a) {
    int r;
    if (n != 2) return fx_arg(a[0], n < 2 ? 0 : 1);
    r = creer_dossier(a[1]);
    if (r) {
        faute(a[1], r == -1 ? -12 : r);
        return 1;
    }
    return 0;
}

int main(void) {
    int n;
    n = tx_args("mkdir");
    return tx_fin(c_mkdir(n, tx_mots));
}
