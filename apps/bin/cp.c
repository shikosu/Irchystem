/* cp.c : CP.IRX, la commande cp du Terminal (rapport 08 §4.1) sortie en programme texte (décision du coordinateur, 22/12).
   cp [-f] SOURCE DEST : SOURCE est un fichier. DEST est un dossier qui existe (alors DEST/NOM) ou le nom du nouveau fichier ; s'il existe déjà, il est
   remplacé (choix T13). Copie octet pour octet, CR compris (flux du moniteur en mode 0, taille exacte par fichier_op(4)). Même fichier :
   « cp : SOURCE et DEST sont le même fichier », code 1 ; avec des chemins, « A.TXT », « ./a.txt » et « /A.TXT » sont le même fichier : on compare
   les chemins complets (cp_canon), car créer DEST viderait SOURCE. Rien n'est écrit si tout va bien. Un flux en lecture et un en écriture sont ouverts
   ensemble : le programme n'écrit rien (tampon de texte.h, jamais vidé avant la fin) tant qu'ils le sont. Si la copie échoue, ou si Échap est
   tenue, l'écriture est abandonnée (fichier_op(5), choix T22) : DEST n'est pas remplacé et rien n'est supprimé.
   SOURCE avec un joker (rapport 10 §3) : DEST doit être un dossier ; les dossiers ne sont pas copiés. S'il y a des fichiers à
   remplacer, elle les compte et demande « remplacer 3 fichiers ? o/n » avant de copier quoi que ce soit (choix N7 de Téo) ; -f s'en passe. */
#include "term/texte.h"
#include "term/remplace.c"

char *cp_d;                        /* DEST */

int cp_un(char *src) {
    int n, r, w, t[3];
    char *d;
    if (fx_ouvre(src)) return 1;
    d = cp_d;
    if (!fichier_op(4, d, t) && t[2] & 0x10) {     /* DEST est un dossier : DEST/NOM */
        fx_dans(d, src);
        d = fx_p;
    }
    cp_canon(cp_a, src);
    cp_canon(cp_b, d);
    if (!strcmp(cp_a, cp_b)) {
        strcpy(fx_l, src);
        fx_cat(fx_l, " et ");
        fx_cat(fx_l, d);
        fx_cat(fx_l, " sont le m\xEAme fichier");
        faute_txt("cp", fx_l);
        return 1;
    }
    r = fichier_op(2, d, 0);
    if (r) {
        faute(d, r);
        return 1;
    }
    w = 0;
    while ((n = fx_bloc())) {
        w = ecrire_carte(tlire, 0, n);
        if (w) break;
    }
    if (w || fx_err || fx_arret) {   /* écriture ratée, lecture ratée ou Échap : on abandonne (fichier_op(5), choix T22), sans op 10 ni suppression : */
        fichier_op(5, d, 0);         /* l'ancien DEST reste intact, les clusters déjà pris sont rendus ; s'il n'y en avait pas, rien n'est créé */
        if (fx_arret) return 130;
        faute(d, fx_err ? -8 : w == 0x1004 || w == 0x1005 ? -7 : -8);
        return 1;
    }
    r = apific(10, 0, 0, 0);       /* tout va bien : on ferme (c'est là que la nouvelle chaîne remplace l'ancienne) */
    if (r) {
        faute(d, r == 0x1004 || r == 0x1005 ? -7 : -8);
        return 1;
    }
    return 0;
}

int c_cp(int n, char **a) {
    int i, r, dr, t[3];
    i = option(a, n, "f", &dr);
    if (i < 0) return 2;
    if (n - i != 2) return fx_arg(a[0], n - i < 2 ? 0 : 1);
    cp_d = a[i + 1];
    if (joker(a[i])) {
        r = fichier_op(4, cp_d, t);
        if (r || !(t[2] & 0x10)) {     /* plusieurs fichiers : DEST doit être un dossier */
            faute(cp_d, r == -1 ? -12 : r ? r : -3);
            return 1;
        }
        r = dr ? 1 : remplace(a[i], cp_d, "copi\xE9");
        if (r != 1) return r ? fx_stop(a[0]) : 1;
    }
    r = pour_tous(a[i], cp_un);
    return r == 130 ? fx_stop(a[0]) : r;
}

int main(void) {
    int n;
    n = tx_args("cp");
    return tx_fin(c_cp(n, tx_mots));
}
