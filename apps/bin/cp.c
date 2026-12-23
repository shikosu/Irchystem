/* cp.c : CP.IRX, la commande cp du Terminal (rapport 08 §4.1) sortie en programme texte (décision du coordinateur, 22/12).
   cp SOURCE DEST : SOURCE est un fichier. DEST est un dossier qui existe (alors DEST/NOM) ou le nom du nouveau fichier ; s'il existe déjà, il est
   remplacé (choix T13). Copie octet pour octet, CR compris (flux du moniteur en mode 0, taille exacte par fichier_op(4)). Même fichier :
   « cp : SOURCE et DEST sont le même fichier », code 1 ; avec des chemins, « A.TXT », « ./a.txt » et « /A.TXT » sont le même fichier : on compare
   les chemins complets (cp_canon), car créer DEST viderait SOURCE. Rien n'est écrit si tout va bien. Un flux en lecture et un en écriture sont ouverts
   ensemble : le programme n'écrit rien (tampon de texte.h, jamais vidé avant la fin) tant qu'ils le sont. Si la copie échoue, ou si Échap est
   tenue, l'écriture est abandonnée (fichier_op(5), choix T22) : DEST n'est pas remplacé et rien n'est supprimé.
   SOURCE avec un joker (rapport 10 §3) : DEST doit être un dossier ; les dossiers ne sont pas copiés. */
#include "term/texte.h"

char cp_a[72], cp_b[72];

/* d <- le chemin complet de s : depuis le dossier courant si besoin, en majuscules, sans « . » ni « .. » ni « / » en double (« » pour la racine) */
void cp_canon(char *d, char *s) {
    int n, k, c;
    d[0] = 0;
    if (*s != '/') dossier_courant(d, 64);
    n = strlen(d);
    if (n == 1) n = 0;
    while (*s) {
        while (*s == '/') s++;
        for (k = 0; s[k] && s[k] != '/'; k++) ;
        if (k == 2 && s[0] == '.' && s[1] == '.') {
            while (n && d[n - 1] != '/') n--;
            if (n) n--;
        } else if (k && (k > 1 || *s != '.')) {
            d[n++] = '/';
            for (c = 0; c < k && n < 70; c++) d[n++] = fx_maj(s[c]);
        }
        s += k;
    }
    d[n] = 0;
}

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
        w = apific(9, tlire, 0, n);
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
    int r, t[3];
    if (n != 3) return fx_arg(a[0], n < 3 ? 0 : 1);
    cp_d = a[2];
    if (joker(a[1]) && ((r = fichier_op(4, cp_d, t)) || !(t[2] & 0x10))) {     /* plusieurs fichiers : DEST doit être un dossier */
        faute(cp_d, r == -1 ? -12 : r ? r : -3);
        return 1;
    }
    r = pour_tous(a[1], cp_un);
    return r == 130 ? fx_stop(a[0]) : r;
}

int main(void) {
    int n;
    n = tx_args("cp");
    return tx_fin(c_cp(n, tx_mots));
}
