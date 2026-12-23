/* rm.c : RM.IRX, la commande rm du Terminal (rapport 08 §4.1), sortie du Terminal avec les jokers (rapport 10 §3).
   rm [-f] FICHIER... : dès qu'un nom a un joker, elle compte les fichiers et demande « effacer 12 fichiers ? o/n » (choix de Téo, 23/12) ; -f
   s'en passe. Toute réponse qui ne commence pas par « o » : rien n'est effacé, code 1. Lancée avec « & », elle n'a pas d'entrée : c'est non. */
#include "term/texte.h"

int rm_un(char *nom) {
    int r;
    if (interrompu()) return 130;
    r = fichier_op(3, nom, 0);
    if (r) {
        faute(nom, r == -6 ? -1 : r);
        return 1;
    }
    jk_k--;                        /* il n'est plus dans le dossier : le suivant a pris son numéro (lister() garde un curseur, mais un autre programme peut le lui faire perdre) */
    return 0;
}

int c_rm(int n, char **a) {
    char d[80];
    int i, k, dr, r, nb, jk;
    i = option(a, n, "f", &dr);
    if (i < 0) return 2;
    if (i >= n) return fx_arg(a[0], 3);
    nb = jk = 0;
    if (!dr) for (k = i; k < n; k++) {
        if (!joker(a[k])) { nb++; continue; }
        jk_debut(a[k], 1);
        while (jk_suivant(d) > 0) { nb++; jk = 1; }
    }
    if (jk) {
        ecrit("effacer ");
        ecrit_n(nb, 0);
        ecrit(nb > 1 ? " fichiers ? o/n " : " fichier ? o/n ");
        tx_vide();
        k = getchar();
        for (r = k; r >= 0 && r != '\n'; r = getchar()) ;
        if (k != 'o' && k != 'O') {
            if (k < 0) ecrit("\n");
            ecrit("rien n'est effac\xE9\n");
            return 1;
        }
    }
    for (r = 0; i < n; i++) {
        k = pour_tous(a[i], rm_un);
        if (k == 130) return fx_stop(a[0]);
        r |= k;
    }
    return r;
}

int main(void) {
    int n;
    n = tx_args("rm");
    return tx_fin(c_rm(n, tx_mots));
}
