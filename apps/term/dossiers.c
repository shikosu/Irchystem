/* dossiers.c : cd et pwd, les commandes de dossiers qui restent dans le Terminal (contrat 08 §4.4, lot 4B) : elles changent ou lisent le dossier
   courant du Terminal lui-même, qu'un programme lancé ne pourrait pas changer. mkdir et rmdir sont des programmes de /BIN (apps/bin/mkdir.c,
   rmdir.c) : ils prennent le dossier courant du Terminal et font creer_dossier() et enlever_dossier(). Banque de code 1 : inclus par terminal.c après les primitives du §4.6. */

/* cd [CHEMIN] : sans CHEMIN, la racine. Les erreurs : « CHEMIN : dossier introuvable » (1), « ce n'est pas un dossier » (1), « nom invalide » (1) */
int c_cd(int n, char **a) {
    int r;
    char *p;
    if (n > 2) { erreur_arg(a[0], 1); return 2; }
    p = n > 1 ? a[1] : "/";
    r = changer_dossier(p);
    if (r) {
        faute(p, r == -1 ? -12 : r);
        return 1;
    }
    return 0;
}

int c_pwd(int n, char **a) {
    char d[64];
    if (n > 1) { erreur_arg(a[0], 1); return 2; }
    dossier_courant(d, 64);
    ecrit(d);
    ecrit("\n");
    return 0;
}
