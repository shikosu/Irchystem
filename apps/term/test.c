/* test.c : test, [ ], true et false (rapport 31 §3). Banque de code 1 : inclus par terminal.c après shell.c. */

int c_true(int n, char **a) { return 0; }
int c_false(int n, char **a) { return 1; }

/* un entier de -32768 à 32767 ; 0 si le mot n'en est pas un */
int entier(char *s, int *v) {
    int neg, d;
    unsigned u;
    neg = *s == '-';
    if (neg || *s == '+') s++;
    if (!*s) return 0;
    for (u = 0; *s; s++) {
        d = *s - '0';
        if (d < 0 || d > 9 || u > 3276) return 0;
        u = u * 10 + d;
    }
    if (u > 32767 + neg) return 0;
    *v = neg ? -u : u;
    return 1;
}

int binaire(char *s) {             /* le numéro de l'opérateur à deux opérandes : 1 à 8, 0 sinon */
    char *o[] = { "=", "!=", "-eq", "-ne", "-lt", "-le", "-gt", "-ge" };
    int i;
    for (i = 0; i < 8; i++) if (!strcmp(s, o[i])) return i + 1;
    return 0;
}

int c_test(int n, char **a) {
    char *nom;
    int neg, k, x, y, r, t[3];
    nom = a[0];
    if (*nom == '[') {
        if (n < 2 || strcmp(a[n - 1], "]")) { faute_txt(nom, "il manque ]"); return 2; }
        n--;
    }
    a++;
    n--;
    neg = 0;
    while (n > 1 && !(n == 3 && binaire(a[1])) && !strcmp(a[0], "!")) {
        neg ^= 1;
        a++;
        n--;
    }
    r = -1;                        /* mal écrit */
    if (n == 0) r = 0;
    else if (n == 1) r = *a[0] != 0;
    else if (n == 2) {
        k = a[0][0] == '-' && a[0][1] && !a[0][2] ? a[0][1] : 0;
        if (k == 'n') r = *a[1] != 0;
        else if (k == 'z') r = !*a[1];
        else if (k == 'f' || k == 'd' || k == 'e') {
            r = *a[1] && !fichier_op(4, a[1], t);
            if (r && k != 'e') r = !(t[2] & 0x10) == (k == 'f');
        }
    } else if (n == 3 && (k = binaire(a[1]))) {
        if (k < 3) r = !strcmp(a[0], a[2]) == (k == 1);
        else {
            if (!entier(a[0], &x) || !entier(a[2], &y)) { erreur_arg(nom, 2); return 2; }
            r = k == 3 ? x == y : k == 4 ? x != y : k == 5 ? x < y : k == 6 ? x <= y : k == 7 ? x > y : x >= y;
        }
    } else if (n > 3) { erreur_arg(nom, 1); return 2; }
    if (r >= 0) return !r ^ neg;
    faute_txt(nom, "expression invalide");
    return 2;
}
